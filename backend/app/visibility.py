"""Public visibility policy for architecture versions (phase 3.3E.9.4).

This module is the single place that decides which records the public
read API may return. The read queries in ``app.read_queries`` apply it
inside their SQL (``WHERE`` / ``JOIN``), so hidden rows are never
loaded for a public request in the first place.

Policy:

* An architecture version is public when its status is in
  ``PUBLIC_ARCHITECTURE_VERSION_STATUSES``. ``draft`` is admin-only.
  This is an allowlist: a status added later is hidden from the public
  until it is deliberately added here.
* An orbital shell follows its architecture version.
* An orbital plane follows its shell, and therefore its version.
* A satellite assignment follows the shell it references. Hiding an
  assignment never hides the satellite itself or its other assignments.
* The admin read API (``ReadScope.ADMIN``) sees every status.

A hidden record is indistinguishable from a record that does not exist:
the queries return the same 404 detail for both.
"""

from enum import Enum

from sqlalchemy import ColumnElement, true

from app.models.constellation import ArchitectureVersion


PUBLIC_ARCHITECTURE_VERSION_STATUSES: frozenset[str] = frozenset({
    "announced",
    "planned",
    "operational",
    "superseded",
})


class ReadScope(Enum):
    """Who a read query runs for. There is deliberately no default."""

    PUBLIC = "public"
    ADMIN = "admin"


def architecture_version_visible(scope: ReadScope) -> ColumnElement[bool]:
    """SQL condition on ``ArchitectureVersion`` for the given scope.

    Shells, planes and assignments are filtered by joining up to their
    architecture version and applying this same condition.
    """
    if scope is ReadScope.ADMIN:
        return true()
    if scope is ReadScope.PUBLIC:
        return ArchitectureVersion.status.in_(
            sorted(PUBLIC_ARCHITECTURE_VERSION_STATUSES)
        )
    raise TypeError(f"Unknown read scope: {scope!r}")
