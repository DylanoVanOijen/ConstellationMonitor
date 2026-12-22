"""Error classes of the request register (implementation design 5.1.2).

Hierarchy (D28 decision 97; D29 decisions 113-115; D30 decisions
117-120):

* ``RequestGateRefused``: the gate refused and committed ``not_sent``.
* ``RequestRegisterUnavailable``: a register transaction failed or its
  commit outcome is uncertain; the register is unreliable afterwards and
  refuses every further call (5.2.1, rule 5). Subclasses:
  ``RequestRegisterLockTimeout`` (SQLSTATE 55P03) and
  ``RequestRegisterInvariantError`` (an impossible state; run category
  ``internal_error``, classified by the importer before the general
  mapping, decision 117).
* ``RequestRegisterConfigurationError``: unknown account scope, no
  ``ScopeRequestPolicy``, invalid window or timeout; outside the
  ``RequestRegisterUnavailable`` hierarchy (decision 119).
* ``RequestParameterError`` and its subclasses: parameter failures,
  raised before anything is written. They derive from ``Exception``, not
  ``ValueError`` (decision 118), and never from ``ServiceValidationError``
  (decision 114), so the importer's broad ``except ValueError`` and
  record-failure handlers cannot catch them.

Messages never contain a parameter value; parameter errors name the
request type and the paths of the offending keys or values only.
"""


class RequestGateRefused(Exception):
    """The gate refused the request; its row was committed as ``not_sent``."""

    def __init__(self, reason: str, error_category: str, request_id: int):
        self.reason = reason
        self.error_category = error_category
        self.request_id = request_id
        super().__init__(
            f"Request {request_id} refused by the request gate: {reason}"
        )


class RequestRegisterUnavailable(Exception):
    """The register could not reliably record a step; nothing more may be
    planned, gated, finalised or sent for this run."""

    def __init__(self, summary: str, request_id: int | None = None):
        self.summary = summary
        self.request_id = request_id
        super().__init__(summary)


class RequestRegisterLockTimeout(RequestRegisterUnavailable):
    """A lock of a register transaction was not obtained within the
    request-governance lock timeout (SQLSTATE 55P03, decision 97)."""


class RequestRegisterInvariantError(RequestRegisterUnavailable):
    """A state the design says cannot occur (5.2.1, rule 7): a defect,
    not an ordinary database error (decision 117)."""


class RequestRegisterConfigurationError(Exception):
    """Configuration error of the register: unknown account scope, no
    ``ScopeRequestPolicy`` entry, an invalid window or an invalid
    timeout. Not a gate refusal; raised before anything is written."""

    error_category = "configuration"


class RequestParameterError(Exception):
    """Common base of the parameter errors (decisions 114, 118)."""

    def __init__(self, request_type: str | None, message: str):
        self.request_type = request_type
        super().__init__(message)


class RequestParameterNotAllowed(RequestParameterError):
    """Unknown request type, or a key outside the type's allowlist."""


class RequestParameterInvalid(RequestParameterError):
    """A value outside the allowed format."""


class SensitiveRequestParameter(RequestParameterError):
    """A key or value that looks like a credential."""
