"""Errors of the Launch Library 2 client and request builder.

Every error that ends an import run derives from ``LL2ClientError``;
``category`` is an ImportRun error category. Messages never contain a
credential, a header, a full URL or response content.

The request-governance errors of WP6a (implementation design 9.6;
D13, D14, decisions 74, 81, 87, 117-119) derive **directly** from
``LL2ClientError`` (never from ``LL2SourceError`` or ``LL2ParseError``),
so no record-level handler of the importer can catch them.
"""

from __future__ import annotations


class LL2ClientError(Exception):
    """A failure that ends the import run; ``category`` is an
    ImportRun error category."""

    category = "source_error"


class LL2NetworkError(LL2ClientError):
    category = "network"


class LL2AuthenticationError(LL2ClientError):
    category = "authentication"


class LL2RateLimitError(LL2ClientError):
    category = "rate_limit"


class LL2ConfigurationError(LL2ClientError):
    category = "configuration"


class LL2ParseError(LL2ClientError):
    category = "parse_error"


class LL2SourceError(LL2ClientError):
    category = "source_error"


class LL2BudgetExceededError(LL2SourceError):
    """The request budget per run is used up (always run-level)."""


class UnsafeNextUrlError(LL2ClientError):
    category = "source_error"


class LL2NextPageLimitError(LL2ClientError):
    """A ``next`` URL whose ``limit`` differs from the original request
    (D34, decision 150): fail-closed, the attempt is not planned. That
    LL2 keeps the requested ``limit`` is an external contract point to
    verify, not an established fact."""

    category = "internal_error"


# --- Request governance (9.6) -------------------------------------------------


class LL2RequestGateRefusedError(LL2ClientError):
    """The gate refused a data request while the own run is running
    (D13: an unresolved request in the account scope)."""

    category = "rate_limit"


class LL2ImportRunNotRunningError(LL2ClientError):
    """The own run is no longer ``running`` (decisions 74, 81, 87), or a
    finalisation found its request already recovered (decision 136). The
    importer writes no run transition of its own for it."""

    category = "internal_error"


class LL2RequestRegisterError(LL2ClientError):
    """Planning, gate or finalisation could not be written or read
    (``RequestRegisterUnavailable``, decision 115; section 7.2 item 6)."""

    category = "database_error"


class LL2RequestGovernanceError(LL2ClientError):
    """A defect around request governance that is not a database
    failure: a register invariant violation (decision 117), a parameter
    error (decisions 114, 118), a sealed register (6.12.2) or a failed
    transaction control (control A or B, D34, decision 146)."""

    category = "internal_error"


class LL2RequestConfigurationError(LL2ClientError):
    """``RequestRegisterConfigurationError`` (decision 119)."""

    category = "configuration"
