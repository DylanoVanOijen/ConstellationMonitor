"""Credential redaction for the ingestion layer.

Two layers, structured first:

1. **Structured redaction** for data whose shape is known:
   ``redact_mapping`` (dicts/lists such as headers, parameters, parsed
   JSON error bodies), ``redact_headers`` and ``redact_url``. A value is
   replaced when its *key* is sensitive, and URLs inside values lose
   their user info and sensitive query parameters. Future API clients
   must redact through these functions before anything is logged or
   stored.
2. **Text redaction** (``redact_sensitive_text``) as a fallback for free
   text such as exception messages, where no structure is available.
   It is a safety net, not the primary protection.

``RedactingFilter`` applies text redaction to every record of the
``app.ingestion`` logger, including formatted tracebacks.

Rule for clients (phase 3.4.3 and later): credentials never go into a
URL or query string (Space-Track logs in with a POST body), and request
or response headers are never logged unredacted.
"""

import logging
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


REDACTED = "[REDACTED]"
TEXT_MAX_LENGTH = 2000

# Fragments that make a key name sensitive when they occur anywhere in
# the normalized name (lowercase, without "-", "_", "." or spaces):
# "spacetrack_password", "secret_key", "sessionid", "x-csrf-token", ...
_SENSITIVE_FRAGMENTS = (
    "password",
    "passwd",
    "passphrase",
    "secret",
    "token",
    "apikey",
    "accesskey",
    "privatekey",
    "credential",
    "authorization",
    "cookie",
    "session",
    "csrf",
    "xsrf",
    "bearer",
    "signature",
)
# Names that are sensitive only as a whole (too short or too common to
# match as a fragment).
_SENSITIVE_EXACT = frozenset({
    "auth",
    "pwd",
    "pass",
    "key",
    "identity",
    "user",
    "username",
    "login",
    "sid",
    "jwt",
})


def _normalize_key(key: str) -> str:
    return re.sub(r"[-_.\s]", "", key).lower()


def is_sensitive_key(key: str) -> bool:
    normalized = _normalize_key(key)
    return normalized in _SENSITIVE_EXACT or any(
        fragment in normalized for fragment in _SENSITIVE_FRAGMENTS
    )


# --- Structured redaction ---------------------------------------------------


def redact_url(url: str) -> str:
    """Remove user info and sensitive query parameters from a URL."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return redact_sensitive_text(url)
    if not parts.scheme or not parts.netloc:
        return redact_sensitive_text(url)

    netloc = parts.netloc
    if "@" in netloc:
        netloc = f"{REDACTED}@{netloc.rsplit('@', 1)[1]}"

    # Only rebuild the query when it holds a sensitive parameter, so a
    # harmless URL is returned unchanged (no re-encoding).
    query = parts.query
    pairs = parse_qsl(query, keep_blank_values=True) if query else []
    if any(is_sensitive_key(name) for name, _ in pairs):
        query = urlencode(
            [
                (name, REDACTED if is_sensitive_key(name) else value)
                for name, value in pairs
            ],
            safe="[]",
        )
    if netloc == parts.netloc and query == parts.query:
        return url
    return urlunsplit(
        (parts.scheme, netloc, parts.path, query, parts.fragment)
    )


_URL_IN_TEXT = re.compile(r"\b[a-zA-Z][a-zA-Z0-9+.-]*://[^\s'\"<>]+")


def _redact_value_text(value: str) -> str:
    """Redact credentials inside a string value (URLs, tokens)."""
    value = _URL_IN_TEXT.sub(lambda match: redact_url(match.group(0)), value)
    return redact_sensitive_text(value, max_length=None)


def redact_mapping(value: Any) -> Any:
    """Return a copy with sensitive values replaced.

    Keys are kept (so the shape stays debuggable); the value of every
    sensitive key is replaced as a whole, nested or not. String values
    under other keys are scanned for URLs and tokens.
    """
    if isinstance(value, Mapping):
        return {
            key: (
                REDACTED
                if isinstance(key, str) and is_sensitive_key(key)
                else redact_mapping(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list | tuple):
        return [redact_mapping(item) for item in value]
    if isinstance(value, str):
        return _redact_value_text(value)
    return value


def redact_headers(headers: Mapping[str, str]) -> dict[str, str]:
    """Redact HTTP headers: sensitive header values are fully replaced."""
    return {
        name: REDACTED if is_sensitive_key(name) else _redact_value_text(value)
        for name, value in headers.items()
    }


def find_sensitive_values(value: Any, path: str = "") -> list[str]:
    """Paths of string values that themselves contain credentials (for
    example a URL with user info), independent of their key."""
    found: list[str] = []
    if isinstance(value, Mapping):
        for key, item in value.items():
            found.extend(
                find_sensitive_values(item, f"{path}.{key}" if path else str(key))
            )
    elif isinstance(value, list | tuple):
        for index, item in enumerate(value):
            found.extend(find_sensitive_values(item, f"{path}[{index}]"))
    elif isinstance(value, str) and _redact_value_text(value) != value:
        found.append(path or "$")
    return found


def find_sensitive_keys(value: Any, path: str = "") -> list[str]:
    """Paths of all keys (at any depth) that look like credentials."""
    found: list[str] = []
    if isinstance(value, Mapping):
        for key, item in value.items():
            item_path = f"{path}.{key}" if path else str(key)
            if isinstance(key, str) and is_sensitive_key(key):
                found.append(item_path)
            found.extend(find_sensitive_keys(item, item_path))
    elif isinstance(value, list | tuple):
        for index, item in enumerate(value):
            found.extend(find_sensitive_keys(item, f"{path}[{index}]"))
    return found


# --- Text redaction (fallback) ----------------------------------------------

# Header lines whose whole value is secret, up to the end of the line.
_HEADER_LINE = re.compile(
    r"(?im)\b((?:proxy-)?authorization|cookie|set-cookie|x-api-key|"
    r"x-auth-token|x-csrf-token|x-xsrf-token)(\s*:\s*)[^\r\n]*"
)

# URL user info: scheme://user:password@host
_URL_USERINFO = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s@'\"]+@")

_KEY_FRAGMENTS = "|".join(
    [
        "password",
        "passwd",
        "passphrase",
        "secret",
        "token",
        r"api[_-]?key",
        r"access[_-]?key",
        r"private[_-]?key",
        "credential",
        "authorization",
        "cookie",
        "session",
        "csrf",
        "xsrf",
        "bearer",
        "signature",
    ]
)
_EXACT_KEYS = r"auth|pwd|pass|key|identity|user|username|login|sid|jwt"

# key=value, key: value, "key": "value", 'key': 'value', where the key
# name contains a sensitive fragment anywhere (spacetrack_password,
# secret_key, sessionid, csrftoken, ...) or is a short sensitive name.
_KEY_VALUE = re.compile(
    r"""(?ix)
    (?P<key>
        (?P<q>["']?)
        (?:
            [\w.-]*(?:""" + _KEY_FRAGMENTS + r""")[\w.-]*
            | (?<![\w.-])(?:""" + _EXACT_KEYS + r""")(?![\w.-])
        )
        (?P=q)
    )
    (?P<sep>\s*[=:]\s*)
    (?!\[REDACTED\])
    (?P<value>
        "(?:[^"\\]|\\.)*"
        | '(?:[^'\\]|\\.)*'
        | (?:bearer|basic|token|digest)\s+[^\s,;&'"}\]]+
        | [^\s,;&'"}\]]+
    )
    """
)

# Credential schemes without a key in front ("... Bearer abc.def ...").
_SCHEME_TOKEN = re.compile(
    r"(?i)\b(bearer|token|basic)\s+([A-Za-z0-9._~+/=-]{8,})"
)

# JSON Web Tokens anywhere.
_JWT = re.compile(r"\beyJ[\w-]{5,}\.[\w-]{5,}\.[\w-]{5,}")


def _replace_value(match: re.Match) -> str:
    value = match.group("value")
    quote = value[0] if value[:1] in {'"', "'"} else ""
    return f"{match.group('key')}{match.group('sep')}{quote}{REDACTED}{quote}"


def redact_sensitive_text(
    text: str,
    max_length: int | None = TEXT_MAX_LENGTH,
) -> str:
    """Remove credentials from free text and cap its length."""
    text = _HEADER_LINE.sub(lambda m: f"{m.group(1)}{m.group(2)}{REDACTED}", text)
    text = _URL_USERINFO.sub(rf"\1{REDACTED}@", text)
    text = _KEY_VALUE.sub(_replace_value, text)
    text = _SCHEME_TOKEN.sub(rf"\1 {REDACTED}", text)
    text = _JWT.sub(REDACTED, text)
    if max_length is not None and len(text) > max_length:
        text = text[: max_length - 1] + "…"
    return text


# --- Logging ----------------------------------------------------------------


class RedactingFilter(logging.Filter):
    """Redact the formatted message and traceback of every record.

    The message is rendered with its arguments and then redacted, so
    secrets passed as arguments are caught as well. Tracebacks are
    formatted once and stored redacted in ``exc_text``; formatters reuse
    ``exc_text`` instead of formatting the exception again.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # pragma: no cover - malformed log call
            message = str(record.msg)
        record.msg = redact_sensitive_text(message, max_length=None)
        record.args = None

        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(
                record.exc_info
            )
        if record.exc_text:
            record.exc_text = redact_sensitive_text(
                record.exc_text, max_length=None
            )
        if record.stack_info:
            record.stack_info = redact_sensitive_text(
                record.stack_info, max_length=None
            )
        return True


INGESTION_LOGGER_NAME = "app.ingestion"


def get_ingestion_logger(name: str = INGESTION_LOGGER_NAME) -> logging.Logger:
    """A logger with the redaction filter installed (idempotent).

    Logger filters only apply to records logged on that exact logger,
    so every ingestion module must obtain its logger through this
    function.
    """
    logger = logging.getLogger(name)
    if not any(isinstance(f, RedactingFilter) for f in logger.filters):
        logger.addFilter(RedactingFilter())
    return logger
