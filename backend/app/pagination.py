"""Keyset pagination for collection endpoints (phase 3.3E.9.7.1).

Contract
--------
* ``limit``: 1..200, default 50.
* ``cursor``: optional, opaque. Clients pass ``next_cursor`` from the
  previous page back unchanged; its content is not part of the API.
* Response envelope: ``{"items": [...], "next_cursor": "<str>" | null}``.
  No total count. ``next_cursor`` is null on the last page.

Pagination is keyset-based on the unique, ascending primary key: a page
is ``WHERE id > <cursor id> ORDER BY id ASC LIMIT <limit + 1>``. The
extra row only tells whether a next page exists; it is never returned.
There is no OFFSET, so a page does not shift when earlier rows are
added or deleted.

Cursor encoding (version 1)
---------------------------
``base64url(ascii("v1:<id>"))`` without ``=`` padding, e.g. id 42 ->
``djE6NDI``. Decoding is strict and never touches the database:

* at most ``MAX_CURSOR_LENGTH`` characters, only the base64url
  alphabet, valid base64 and canonical (re-encoding gives the same
  string, so no padding or alternative spellings);
* ASCII payload matching ``v<version>:<id>`` exactly;
* only version 1 is supported;
* ``<id>`` is a positive integer without sign or leading zeros, within
  the range of the INTEGER primary key.

Anything else is rejected with HTTP 422, in FastAPI's usual validation
error format, before a query runs.
"""

import base64
import binascii
import re
from dataclasses import dataclass
from typing import Annotated

from fastapi import Query
from fastapi.exceptions import RequestValidationError


DEFAULT_PAGE_LIMIT = 50
MAX_PAGE_LIMIT = 200

CURSOR_VERSION = 1
MAX_CURSOR_ID = 2_147_483_647  # PostgreSQL INTEGER
MAX_CURSOR_LENGTH = 32

_BASE64URL = re.compile(r"[A-Za-z0-9_-]+")
_PAYLOAD = re.compile(r"v([1-9][0-9]{0,2}):([1-9][0-9]{0,9})")


class InvalidCursorError(ValueError):
    """The cursor is not one this API issued."""


def encode_cursor(last_id: int) -> str:
    if not 1 <= last_id <= MAX_CURSOR_ID:
        raise ValueError("cursor id out of range")
    payload = f"v{CURSOR_VERSION}:{last_id}".encode("ascii")
    return base64.urlsafe_b64encode(payload).rstrip(b"=").decode("ascii")


def decode_cursor(cursor: str) -> int:
    """Return the id after which the next page starts."""
    if not cursor or len(cursor) > MAX_CURSOR_LENGTH:
        raise InvalidCursorError("length")
    if not _BASE64URL.fullmatch(cursor):
        raise InvalidCursorError("alphabet")

    padded = cursor + "=" * (-len(cursor) % 4)
    try:
        raw = base64.b64decode(padded, altchars=b"-_", validate=True)
        payload = raw.decode("ascii")
    except (binascii.Error, ValueError) as exc:
        raise InvalidCursorError("encoding") from exc

    if base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii") != cursor:
        raise InvalidCursorError("not canonical")

    match = _PAYLOAD.fullmatch(payload)
    if match is None:
        raise InvalidCursorError("payload")
    if int(match.group(1)) != CURSOR_VERSION:
        raise InvalidCursorError("version")

    last_id = int(match.group(2))
    if last_id > MAX_CURSOR_ID:
        raise InvalidCursorError("id out of range")
    return last_id


@dataclass(frozen=True)
class PageRequest:
    limit: int
    after_id: int | None


def page_request(
    limit: Annotated[
        int,
        Query(
            ge=1,
            le=MAX_PAGE_LIMIT,
            description="Maximum number of items on the page.",
        ),
    ] = DEFAULT_PAGE_LIMIT,
    cursor: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=MAX_CURSOR_LENGTH,
            description="Opaque cursor: next_cursor of the previous page.",
        ),
    ] = None,
) -> PageRequest:
    """FastAPI dependency: validated ``limit`` and ``cursor``."""
    after_id = None
    if cursor is not None:
        try:
            after_id = decode_cursor(cursor)
        except InvalidCursorError:
            # The reason stays internal; every invalid cursor looks alike.
            raise RequestValidationError([{
                "type": "value_error",
                "loc": ("query", "cursor"),
                "msg": "Invalid cursor",
                "input": cursor,
            }]) from None
    return PageRequest(limit=limit, after_id=after_id)
