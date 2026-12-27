"""Request register and account request gate (phase 3.5.3, WP4).

Designed in docs/phase-3-5-3-implementation-design.md, section 5:

* ``vocabulary``: statuses, counting predicate, reasons, fixed summaries;
* ``errors``: the error classes of 5.1.2;
* ``policy``: the source ``RequestPolicy`` contract with its read-only
  hooks, ``LL2RequestPolicy`` and the scope-wide ``ScopeRequestPolicy``
  registry (5.1.1);
* ``decision``: the pure decision function ``decide()`` (5.3);
* ``liveness``: the shared stale-run predicate and the shared stale-run
  query builder, used by the gate, by stale-run recovery and by
  ``find_stale_import_runs`` (6.5; D32, decision 122);
* ``register``: ``RequestRegister`` with ``plan``, ``gate``, the
  finalisations and ``mark_not_sent`` (5.2, 5.2.1, 5.3), which return a
  ``FinishOutcome`` (D34, decision 144);
* ``run_termination``: the terminal transition guard for the completion
  and the failure of a ``running`` run (6.12.3; D33, decision 132; D34,
  decisions 141, 142);
* ``recovery``: stale-run recovery and the request backstop behind
  ``ingestion fail-stale`` (7.1-7.3; D32, decisions 122-129), the only
  writer of the reserved category ``interrupted`` (decision 129).

No module here sends HTTP requests. Recovery never calls the register
or the gate; the LL2 importer (WP6a) is their first production caller
(decision 108, met by the acceptance of WP5, decision 130).
"""

from app.ingestion.requests.errors import (
    RequestRegisterBudgetExceeded,
    RequestRegisterLockTimeout,
    RequestRegisterUnavailable,
)
from app.ingestion.requests.register import FinishOutcome

__all__ = [
    "FinishOutcome",
    "RequestRegisterBudgetExceeded",
    "RequestRegisterLockTimeout",
    "RequestRegisterUnavailable",
]
