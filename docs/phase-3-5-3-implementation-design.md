# Phase 3.5.3: implementation design and technical build plan

Status: **implementation design. WP1–WP5 and WP6a implemented, tested
and formally accepted by the owner (WP4 including D31; WP5 per D32;
WP6a including its completion round, 2026-12-23; WP6a committed as
`e3de075`). D29–D34 are decided and formally approved. The WP6b design
of 6.11.9 (WB-1 … WB-19) is **Approved — project owner decision**
(2026-12-23) and is the binding baseline for WP6b; a deviation needs
the owner's explicit permission (deviations approved 2026-12-27: WB-14
and WB-15, 6.11.9.9 and 6.11.9.10). WP6b.1 is implemented and accepted. WP6b.2 is
implemented, tested on PostgreSQL 16 and
**formally accepted by the owner** (2026-12-24; full suite 3232
passed, 0 failed, 0 errors, 1 skipped; BG-9 measured, 6.11.9.17; status
update of 2026-12-24 on the formal acceptance below). WP6b.1 and WP6b.2
are completed and committed together in
`a0ba294ee8bb504d9276ae44148443f72f9571c1`. The acceptance sets no `ε_max` (open, WP6b.5) and gives no
operational release. WP6b.3 is implemented and its agreed verification
is completed (2026-12-28; status update of that date below, record in
6.11.9.13). WP6b.3 is completed, formally accepted by the owner
(2026-12-28) and committed in
`203888d090093b0387323d7dd3e7e3b120afb881`; it is not pushed
(before 2026-12-28: not started). WP6b.4 is started, not completed and
not accepted: the test infrastructure of PG-G11 is written and two pilots
were run (6.11.9.18 (16)); no trial run and no acceptance run was made, and
its other parts are not started. WP6b.5 is not started. WP6a is not
operational before WP6b (decision 139; SU-1 active). WP7 and WP8 are
not started. PostgreSQL 16 is the only supported database version of
the first release (project owner decision, 2026-12-23; 6.10, O-30);
all WP6b acceptance tests run on PostgreSQL 16.**
*Earlier status line (WP6b.2 implemented and tested, formal acceptance
pending; kept as history):* implementation design. WP1–WP5 and WP6a implemented, tested
and formally accepted by the owner (WP4 including D31; WP5 per D32;
WP6a including its completion round, 2026-12-23; WP6a committed as
`e3de075`). D29–D34 are decided and formally approved. The WP6b design
of 6.11.9 (WB-1 … WB-19) is **Approved — project owner decision**
(2026-12-23) and is the binding baseline for WP6b; a deviation needs
the owner's explicit permission. WP6b.1 is implemented and accepted
(not committed). WP6b.2 is implemented and tested on PostgreSQL 16
(full suite 3225 passed, 0 failed; BG-9 measured, 6.11.9.17); its
formal acceptance by the owner is pending, and it is not committed
(status update of 2026-12-23 on WP6b.2 below; the owner's acceptance
decisions of 2026-12-24 on WB-6, the marker version and the BG-9
harness are processed, status update of 2026-12-24 below). WP6b.3–WP6b.5 are not
started. WP6a is not operational before WP6b (decision 139; SU-1
active). WP7 and WP8 are not started. PostgreSQL 16 is the only
supported database version of the first release (project owner
decision, 2026-12-23; 6.10, O-30); all WP6b acceptance tests run on
PostgreSQL 16.
*Earlier status line (formal approval of WB-1 … WB-19, kept as
history):* implementation design. WP1–WP5 and WP6a implemented, tested
and formally accepted by the owner (WP4 including D31; WP5 per D32;
WP6a including its completion round, 2026-12-23; WP6a committed as
`e3de075`). D29–D34 are decided and formally approved. The WP6b design
of 6.11.9 (WB-1 … WB-19) is Approved — project owner decision
(2026-12-23) and is the binding baseline for WP6b; a deviation needs
the owner's explicit permission. WP6b.1 is implemented and accepted
(not committed); WP6b.2–WP6b.5 are not started. WP6a is not operational
before WP6b (decision 139; SU-1 active). WP7 and WP8 are not started.
PostgreSQL 16 is the only supported database version of the first
release (project owner decision, 2026-12-23; 6.10, O-30); all WP6b
acceptance tests run on PostgreSQL 16.
*Earlier status line (WP6b decision round, kept as history):*
implementation design. WP1–WP5 and WP6a implemented, tested and formally
accepted by the owner (WP4 including D31; WP5 per D32; WP6a including
its completion round, 2026-12-23). D29–D34 are decided and formally
approved. WP6a is not operational before WP6b (decision 139; SU-1
active). WP6b is not started: its design is consolidated as a proposal
in 6.11.9 (WP6b decision round, decision points WB-1 … WB-19), none of
it approved. WP7 and WP8 are not started. WP6a is accepted but not yet
committed (working tree on HEAD `b6f4bb7`).
*Earlier status line (WP6a completion round, kept as history):*
implementation design. WP1–WP5 implemented, tested and formally
accepted by the owner (WP4 including D31; WP5 per D32, decisions
122–129; status update D33 below). D33 (decisions 130–140; design
document 17.28) and D34 (decisions 141–150; design document 17.29) are
decided and formally approved. WP6a is implemented and tested (WP6a.3
accepted); its formal final acceptance is pending (the completion round
after the final code audit awaits the owner's acceptance); WP6a is not
operational before WP6b (decision 139). WP6b, WP7 and WP8 are not
started. O-41 (transaction-budget technique) and the other WP6b points
stay conditional proposals. See the WP6a status update below.
*Earlier status line (D34, kept as history):* D34 decided by the owner,
its formal approval as recorded pending; WP6a and WP6b not started; WP7
and WP8 not started.
*Earlier status line (D32, kept as history):* WP1–WP4 (WP4 including
D31) implemented and formally accepted by the owner; the WP5 design
approved and documented as decision group D32; the WP5 implementation
not started and not accepted; WP6–WP8 not started.
*Earlier status line (kept as history):* WP1–WP3 implemented and accepted
(according to the owner, D28 status update); WP4 including D31 implemented and tested
in the working tree (not committed; formal acceptance by the owner pending); WP5–WP8 not started. *Original status, kept as
history:* implementation design for review, not implemented. Nothing in
this document has been built. No code, test, model, migration,
configuration or database has been changed for it. Implementation
starts only after this design is approved (design document
`docs/space-track-ingestion-design.md`, 17.3: blockers (1)–(3)).
Revised on 2026-12-22 after the owner's decisions on O-1 … O-24
(design document 17.12, D18–D20), and again after the decisions on
O-26 … O-29, O-7a, O-8a, O-11a, O-14a and O-16 (design document 17.13,
D21–D23), and after the document corrections of D24 (design document
17.14: throttle request of an ended run, atomic unblock, XID sentinel,
O-30, O-31), and after the approved direction for O-32 (design
document 17.15, D25: header deadline, scope-lock timeout, bounded
database phases, section 6.11), and after the read-only investigation
of SATCAT batching with a proposed measurement plan and its
pre-investigations (sections 10.7, 10.8 and 10.8.12, O-19 and O-32g
still open), and after ordering the remaining open points by decision
moment (section 13.1, no decision), and after a refined pilot proposal
(section 10.8.13: storage options, isolation, teardown, row categories;
not approved, nothing run), and after the owner's choice of the phased
test and measurement approach C with the existing PostgreSQL test
infrastructure as basis, recorded as D26, decision 95 (section 10.8.14;
design document 17.20; the separate pilot
environment of 10.8.13 is parked, not executed; no implementation
approval), and after a documentation round that fixes the scope and
acceptance of WP1 (section 1.1) and the two-part decision route for
the transaction budget `W` (6.11.5, 13.1.2 B2), and after a final
documentation correction of WP1 that processes the findings B1–B7 of
the independent WP1 final review (the owner's decision to remove the
`retrieved_at < run.started_at` validation, 6.7, formalised as D27,
decision 96; the lock-compatibility proof PG-L15/PG-L15n; stricter
completion criteria; sections 1.1, 6.5, 6.7, 6.8); WP1 is neither
approved nor started; see the change history
in section 16. **No PostgreSQL test
mentioned in this document has been run.**

*Status update (2026-12-22, D28).* According to the owner, WP1, WP2 and
WP3 have since been implemented and accepted; their test reports are
not part of this document, so the two sentences above describe the
state in which the design was written and are kept as history. WP4 is
**not started**. Decision group **D28** (decisions 97–111, design
document 17.23) records the owner's decisions after the two read-only
WP4 design reviews: the request-governance lock timeout (O-32d, and
O-32e in part), `DEFER` versus retries, the own-run check in the gate
only, no second finish attempt, a separate importer lock timeout, the
HTTP deadline of 190 s, the initial transaction budget `W` = 150 s, the
connect and read timeouts, the acceptance of heartbeat gaps as a
monitored risk (O-32h), and the WP4 boundaries BL-2 … BL-6. They are
worked into sections 1, 1.1, 5, 6.5, 6.11, 8.3, 13, 13.1, 14, 15 and 16.
Points that D28 leaves open are listed in section 13 (O-32i, O-36 …
O-41); no value or mechanism beyond D28 is chosen.

*Status update (2026-12-22, D29).* After a further read-only WP4 design
review the owner decided decision group **D29** (decisions 112–116,
design document 17.24): the order of the hard refusals and the policy
hook contract (O-36), zero-row updates and `RequestRegisterInvariantError`
(O-37), the parameter error classes and `RequestRegisterConfigurationError`
(O-38), the safe stop of an unreliable register, and the in-code registry
of `ScopeRequestPolicy`. With it the documentation corrections of that
review are made (lock-timeout statement and validation, WP8 dependency,
windows in `ScopeRequestPolicy`, `DEFER` wait on the database clock,
error semantics, test specifications). WP4 is still **not started** and
needs separate, explicit permission. Points left open: section 13
(O-32i, O-32c classification, O-39 … O-43).

*Status update (2026-12-22, D30).* Decision group **D30** (decisions
117–120, design document 17.25) closes the remaining WP4 design points:
`RequestRegisterInvariantError` ends a run with `internal_error` and
stays a subclass of `RequestRegisterUnavailable` (O-43); the parameter
errors derive from `Exception`, not `ValueError`;
`RequestRegisterConfigurationError` stays outside the
`RequestRegisterUnavailable` hierarchy; a failed redaction of an error
summary is replaced by the fixed text `error_summary_redaction_failed`.
WP4 remains a design only and is **not started**; it needs separate,
explicit permission. Points still open: O-32i, O-32c classification,
O-39 … O-42 and the reading of `r`.

*Status update (2026-12-22, D31).* WP4 was implemented afterwards in the
working tree with separate permission (not committed; full backend
suite 2700 passed against an isolated PostgreSQL test container). That
implementation left the retry rules of 3.4 to the database insert guard
only, which departs from decision 83 ("the register validates this
table before it inserts"). Decision group **D31** (decisions 121, 121a
and 121b, design document 17.26) closes that gap: the six retry rules
R1–R6 are validated in `RequestRegister.plan` before the insert and a
violation raises the existing `RequestParameterInvalid` (no new error
class); R6 is protected against concurrent retries by an explicit
`FOR NO KEY UPDATE` on the previous request row inside the planning
transaction, with the check for an existing follow-up **after** that
lock; a unique violation of `uq_external_api_requests_retry_of` becomes
`RequestRegisterInvariantError`. No new constraint and no migration
(5.4.1). D31 was first recorded as documentation and test specification
only; the retry validation was implemented afterwards with the owner's
explicit permission (next status update). D29 (112–116) and D30
(117–120) are unchanged.

*Status update (2026-12-22, WP4 and D31 implemented and tested).* WP4
(released by the owner) and the D31 retry validation (implemented with
the owner's explicit permission for that assignment) are implemented in
the working tree of branch `feature/ingestion-foundation`; nothing is
committed. Tests: the WP4 tests of 1.1 (D-1 … D-12, RG-1 … RG-15, the
WP4 rows of 6.6 and 6.11.7, PG-U1 … PG-U8, PG-R12 … PG-R14, RT-1 …
RT-12, PG-L16 … PG-L19) are written and pass. Full backend suite
against an isolated, disposable PostgreSQL test container: **2756
passed, 0 failed, 0 errors, 0 skipped**. Still pending: the owner's
formal acceptance of WP4; WP5–WP8 are not started and each needs
separate permission; the open points of section 13 stay open, plus the
new open point O-45 (final LL2 allowlist mapping, before the WP6
importer integration; 9.3). No decision is changed by this update.

*Status update (2026-12-22, D32: WP5 design approved).* According to
the owner, WP1–WP4 are formally accepted (WP4 including the D31 retry
validation). After two read-only WP5 design reviews the owner approved
decision group **D32** (decisions 122–129, design document 17.27): the
recovery flow of `ingestion fail-stale` with one shared stale query
builder (122), error handling and exit codes 0/4/1 (123), the lock
timeout per account scope, also for the backstop (124), reporting
(125), fixed recovery summaries (126), the backstop as part of
`ingestion fail-stale` only (127), a missing account-scope link as an
integrity finding (128) and the category `interrupted` reserved for
recovery and the backstop (129, a limited hardening of the WP4 register
inside WP5). They are worked into sections 1, 1.1, 5.1, 5.1.2, 5.2,
5.2.1, 6.4, 6.6, 6.11.2, 6.11.7, 7, 12.3, 12.6, 13, 14 and 16. **The
WP5 implementation is not started and not accepted**; it needs separate,
explicit permission. Every WP5 test in this document is **planned**,
none is written or run. WP5 adds no production caller of the
`RequestRegister` gate (decision 108 unchanged). Outside WP5 stay: the
importer integration, the heartbeat hooks in importers, O-40, the
transaction budget `W` and the WP6 classification of register errors.
D29 (112–116), D30 (117–120) and D31 (121, 121a, 121b) are unchanged.

*Status update (2026-12-23, D33: WP5 accepted, WP6 design decisions).*
The owner has formally accepted WP5: it is implemented, tested and
accepted (decision 130). The sentences "the WP5 implementation is not
started and not accepted" in the D32 status update above and in design
document 17.27 describe the state when they were written and are kept
as history; the test report of WP5 is not part of this document. With
the acceptance of WP5 the precondition of decision 108 for a production
caller of the `RequestRegister` gate is met; decision 108 itself is
unchanged, and WP6a remains the first work package that may add such a
caller. After a read-only WP6 design audit and a decision note the owner
approved decision group **D33** (decisions 130–140, design document
17.28): the completion guard with invariant A on the database level and
invariant B in-process (131), its lock order and the explicit exception
to "importer transactions never take L-scope" (132), the outcome
`internal_error` with `open_requests_at_completion` (133), the lock
timeout `L` for the completion guard as an extension of decision 97 and
an explicit exception to decision 101 (134), the handling of a
completion lock timeout without a retry and without a run-only failure
transaction (135), N3 (136), N4 (137), the transaction hygiene before
every HTTP attempt (138), no operational use of WP6a before WP6b with a
fail-closed start-up refusal (139) and `transaction_timeout` outside the
WP6 design (140). They are worked out in the new section 6.12 and in
sections 1, 6.1–6.3, 6.11.2, 9.2 and 13–16. **Not approved, proposals
for the owner:** the final LL2 allowlist and UUID rules (O-45, 9.3.1)
and the conditional WP6b design (O-41 transaction budget with S2b and
S2c, values, ingestion engine, error classification, O-40, O-39,
O-32i, O-32c; 6.11.8). New open point O-46 (the existing run-only
failure path, 6.12.6). **WP6a and WP6b are not started**; each needs
separate, explicit permission (state of D33, kept as history; see the
WP6a status update below). D29–D32 are unchanged.

*Status update (2026-12-23, D34: remaining WP6a decisions).* After the
final read-only WP6 audit the owner decided decision group **D34**
(decisions 141–150, design document 17.29): the terminal transition
guard for completion and for the ordinary failure of the LL2 importer,
including L7, with an architecture test and a limited `pending → failed`
exception (141, closes O-46); the failure-transition lock timeout `L`
and its `55P03` handling without a run-only fallback, with the original
error kept as the primary error (142, extends 134 and updates N4); the
precise wording of invariant A (143, refines 131); the `FinishOutcome`
result of the finish methods (144, works out 136; a migration-free WP4
change within WP6a); `HookResult` refusing `interrupted` (145, extends
129); controls A and B of the transaction hygiene with
`transport_error`/`possibly_delivered = false` after a failed control B
(146, works out 138); and the LL2 request policy (147–150, closes O-45):
the closed allowlist of the seven types and one central builder, the
kept UUID normalisation (the earlier proposal to refuse uppercase UUIDs
is withdrawn), `limit` ≤ 100, `offset` 0–20,000 with a paging start-up
check, and a fail-closed next-page `limit` whose LL2 contract stays an
external verification requirement. They are worked out in 6.12 and
9.3.1 and in sections 1, 1.1, 5.4.1, 6.1–6.3, 6.11.2, 6.11.3, 6.11.8 and
13–16. **D34 is recorded as decided by the owner; WP6a may be
implemented only after the owner's formal approval of D34 and separate,
explicit permission; WP6a may not be used operationally before WP6b
(decision 139).** The WP6b conditions of 6.11.8 are unchanged, except
that the scope of the proposed importer lock timeout (O-40) no longer
includes the failure path. D29–D33 are unchanged except for the
extensions and refinements named. (State when D34 was recorded, kept as
history; see the WP6a status update below.)

*Status update (2026-12-23, WP6a implementation; no decision).* D34
(decisions 141–150) is **formally approved** by the owner. WP6a was then
implemented under the owner's separate, explicit permission. Four stages
are kept apart:

1. **Implementation complete.** WP6a.1: the LL2 request policy with the
   closed allowlist of the seven types, the central builder
   (`launch_library_2/request_builder.py`), the paging start-up check of
   decision 149, `FinishOutcome` (decision 144), the `HookResult`
   refusal of `interrupted` (decision 145) and the sealing of client and
   register. WP6a.2: the terminal transition guard
   (`requests/run_termination.py`) for completion and the ordinary
   failure (decisions 131–135, 141, 142), transaction controls A and B
   and the committed heartbeat before every HTTP attempt (decision 146),
   and the fail-closed start-up refusal of decision 139. After the final
   read-only code audit (result: go with points of attention, no blocker,
   no high finding) a completion round addressed findings F-01 to F-08:
   this status, tests for the `not_executed` and `uncertain` outcomes of
   the failure transition, a sharper lock-timeout test (exactly one
   attempt), the re-check of `interrupted` when the gate processes a hook
   result and before it writes a refusal (`RequestPolicyInvariantError`,
   `internal_error`, register stays usable), best-effort report counts
   that never mask the original error, and two small clean-ups.
2. **Tests passed.** WP6a.3 (accepted by the owner): the full backend
   suite on the isolated PostgreSQL 16 test database passed with 3056
   passed, 0 failed, 0 errors, 0 skipped; without a database 1916 passed
   and the 1140 PostgreSQL tests were skipped by convention; the critical
   concurrency tests were repeated with 690 passing executions (500 +
   190) and no deadlock. The results of the completion round are in the
   change history (section 16).
3. **Formal final acceptance: pending.** WP6a is not formally closed
   until the owner accepts the completion round.
4. **Operational release: not given.** WP6a is **not operational**.
   Decision 139 is unchanged: every `ll2-import` command that starts or
   resumes a run is refused fail-closed until the WP6b conditions and
   start-up checks are met. **WP6b is not started.**

*Open external verification points* (not verified, not decided here):
(a) the LL2 next-page `limit` contract (decision 150; implemented
fail-closed); (b) `PROVEN_NOT_SENT` is empty until LL2-13 proves by test
evidence that an `httpx` exception type occurs before any byte was sent,
so every transport error before headers counts as possibly delivered;
(c) that every stored LL2 launch `external_id` is a canonical UUID
(inferred from `str(UUID)` in the parser, decision 148; a non-canonical
stored id would stop a reconciliation fail-closed with `internal_error`
before any HTTP; a read-only check by the operator is advised). This
update changes no decision; D1–D34 stand as recorded.

*Status update (2026-12-23, WP6b decision round; no decision).* The
owner has **formally accepted** WP6a including its completion round
(full suite 3067 passed, 0 failed); item 3 above ("formal final
acceptance: pending") is kept as history. WP1–WP5 and WP6a are accepted;
D29–D34 are unchanged. WP6a is still **not operational** (decision 139;
SU-1 active) and is **not committed** (HEAD `b6f4bb7`, WP6a in the
working tree). A read-only WP6b feasibility audit concluded *go with
points of attention*; its findings and the remaining WP6b choices are
consolidated in **6.11.9** as decision points WB-1 … WB-19, all
**Proposal — not approved**. **WP6b is not started.** The three external
verification points (a)–(c) stay open; 6.11.9.15 places them before the
operational release, not before the WP6b implementation or acceptance.

*Status update (2026-12-23, formal approval of WB-1 … WB-19).* The
project owner has **formally approved** the decision points WB-1 …
WB-19 of 6.11.9 (**Approved — project owner decision**). They are the
binding design baseline for WP6b; a deviation from them may be made only
with the owner's explicit permission. Their content and technical
meaning are unchanged; the labels "Proposal — not approved" and
"decision needed" in 6.11.9 and in the update above are kept as history
(see the approval note at the start of 6.11.9). The approval is not an
implementation permission: each WP6b phase needs its own. State at the
approval: WP6a committed (`e3de075`); WP6b.1 implemented and accepted,
not committed; WP6b.2–WP6b.5 not started; SU-1 active; decisions D1–D34
unchanged.

*Status update (2026-12-23, PostgreSQL 16 policy).* The project owner
has decided that **PostgreSQL 16 is the only officially supported
database version for the first release** (6.10, O-30). It replaces
PostgreSQL 13 as the minimum supported version (decision 90) and as a
test requirement: PostgreSQL 13 is not supported and no PostgreSQL 13
test environment is set up; every WP6b acceptance test, including BG-7,
BG-9, BG-13 and BG-14, runs on PostgreSQL 16. All other technical
requirements, acceptance criteria, test scenarios and decisions,
including WB-1 … WB-19, are unchanged.

*Status update (2026-12-23, WP6b.2 implementation, regression, acceptance
audit and BG-9 measurement; owner decisions A–D on BG-9 without a
decision number).* WP6b.2 was implemented under the owner's separate
permission. The stages are kept apart as for WP6a:

1. **Implementation complete** (uncommitted; working tree on HEAD
   `e3de075`). The listeners of `app/ingestion/budget.py` (statement,
   commit, executemany refusal, transaction boundaries, error marking;
   WB-1, WB-3, WB-4, WB-11), the budget settings in `app/config.py` and
   the session backstops (WB-1, WB-5), marker version 2 of the
   ingestion engine recording the budgets (`app/ingestion/engine.py`),
   `RequestRegisterBudgetExceeded` (WB-12), and in the importer the
   `_commit` and heartbeat classification, the run-creation mapping and
   the summaries (WB-6, WB-10, WB-11). Owner decisions and permissions
   taken during the implementation: the BG-6 fix, the WB-3 fallback
   (executemany refused) and the WB-4 tolerance of 50 ms (section 16).
2. **Tests passed.** The full backend suite on the isolated PostgreSQL
   16.4 test database passed on 2026-12-23, after the clock of the test
   environment was stabilised (6.11.9.17 (1)): 3225 passed, 0 failed,
   0 errors, 0 skipped. All 724 warnings are known deprecation warnings
   from libraries (SQLAlchemy `datetime.utcnow`, Starlette test client).
   BG-12 and PG-G10, which had failed intermittently before the clock
   stabilisation, each passed 40 of 40 repetitions afterwards. BG-9
   (`ε`) was measured in two runs of N = 100 (6.11.9.17). This meets
   both acceptance criteria of phase 6b.2 in 6.11.9.14: all green on
   PostgreSQL 16, and `ε` measured and reported.
3. **Read-only acceptance audit** (2026-12-23). Result: *acceptance
   under conditions*. 27 decisions and criteria were checked: 24
   conform, 2 partly conform, 0 not conform, 1 not verifiable. The open
   points it found:
   (a) **WB-6, commit phase (b) during run creation.** An uncertain
   DBAPI `COMMIT` of the run creation is reported as an `LL2ImportError`
   that states the uncertainty (`importer.py`, `_run_creation`). WB-6
   names only `55P03`, `57014` and a lost connection, and says "others
   unchanged". This mapping is therefore an interpretation that is not
   recorded as a decision. **Open: owner confirmation.**
   (b) **The BG-9 evidence.** Closed by the measurement record of
   6.11.9.17 and decisions A–D.
   (c) **This status line**, which still said "WP6b.2 not started".
   Updated by this entry.
   (d) **The marker version.** `2` is a fact of the code (6.11.9.6
   names no version number), not an approved decision. **Open.**
4. **Formal acceptance: pending.** WP6b.2 is not accepted until the
   owner accepts it. Open point (a) stays with the owner.
   *(2026-12-24: points (a) and (d) decided by the owner; see the
   status update of 2026-12-24 below. Acceptance is still pending.)*
   *(Later on 2026-12-24: WP6b.2 formally accepted by the owner; see
   the status update of 2026-12-24 on the formal acceptance below.)*
5. **Operational release: not given.** SU-1 and decision 139 are
   unchanged.

*Status update (2026-12-24, processing of the owner's acceptance
decisions on WP6b.2; owner decisions without a decision number, as for
A–D).* After the final read-only technical acceptance audit, the owner
took three decisions. They are processed as follows; WP6b.2 stays
**implemented and tested, formal acceptance pending**. *(Later on
2026-12-24: formally accepted; see the next status update. This
sentence is kept as history.)*

1. **WB-6, uncertain `COMMIT` during run creation: approved as design
   behaviour.** Open point (a) of the audit is closed. The deviation
   from the literal WB-6 text ("others unchanged") and its reason are
   recorded in 6.11.9.4 and in the WB-6 entry of 6.11.9.16.
   - The error message now names the id of the flushed run row. This
     changes only the text: no extra statement, no change of exception
     type, run status or exit code.
   - New tests: `retry` with an uncertain commit, and the refused
     follow-up attempts after a committed uncertain creation (6.11.9.13).
2. **Marker version 2: approved as an in-process contract.** Open point
   (d) of the audit is closed. The decision is recorded in 6.11.9.6. A
   new test shows that a marker with another version is refused
   fail-closed.
3. **The BG-9 harness is durable in the repository.**
   - The shared helpers and the measurement steps are in
     `backend/tests/transaction_budget_support.py`. The regular test
     keeps its small measurement.
   - The opt-in measurement `backend/tests/test_wp6b2_bg9_measurement.py`
     runs only with `CM_BG9_REPETITIONS` set.
   - The measurement files of 2026-12-23 are archived in
     `docs/measurements/bg9/` as far as they survived (6.11.9.17 (9)).
     The raw values of runs 1 and 2 and the file of P1 were lost before
     they could be taken over; they are not reconstructed.
   - No new BG-9 measurement was made, and no measured value changed.

Unchanged: `ε_max` is open (WB-2, WP6b.5). WP6b.4 and WP6b.5 remain
separate dependencies. Every budget, every timeout and the WB-4
tolerance are unchanged. No operational release is given (SU-1,
decision 139).

*Status update (2026-12-24, formal acceptance of WP6b.2; project owner
decision without a decision number, as for A–D).* **WP6b.2 is
formally accepted — project owner decision (2026-12-24).** Its status
changes from *implemented and tested, formal acceptance pending* to
**formally accepted**. WP6b.2: no Git commit made yet.

*Basis of the acceptance:*
- the targeted tests for WB-6, the marker and BG-9, passed;
- the PostgreSQL 16 tests of WP6b.1, WP6b.2, the LL2 importer and CLI
  and WP6a, passed;
- the full regression suite on PostgreSQL 16.4: 3232 passed, 0 failed,
  0 errors, 1 skipped (the opt-in BG-9 measurement, which is skipped
  unless `CM_BG9_REPETITIONS` is set);
- the recorded implementation and test documentation (the status
  updates above, 6.11.9.4, 6.11.9.6, 6.11.9.13 and 6.11.9.17).

*Accepted residual risks.* They are kept, not removed or weakened,
and they are not open acceptance blockers of WP6b.2:
1. Real network loss during the `COMMIT` is not tested; it is
   simulated by an injection into `dialect.do_commit` (6.11.9.4).
2. A concurrent second attempt while a `COMMIT` is still running is
   not tested. By code inspection it waits on the source lock for at
   most `L_imp` and then sees the real state.
3. No database constraint enforces at most one active run per source.
   The protection is the source lock plus the active-run check, as
   before WP6b.
4. After an uncertain `COMMIT` that did go through, the source can stay
   blocked for new runs until `ingestion fail-stale` handles the run
   (6.11.9.4).
5. The original raw BG-9 data of run 1, run 2 and P1 is lost and not
   reconstructed (6.11.9.17 (9)).
6. The surviving historical summaries do not replace the lost raw
   measurement data (6.11.9.17 (2), (3), (9)).

*What the acceptance does not mean:*
- `ε_max` is **not** set; it stays part of WP6b.5 (WB-2);
- **no operational release** is given (SU-1 and decision 139
  unchanged);
- **no next work package** is started or approved; WP6b.3, WP6b.4 and
  WP6b.5 each need the owner's separate permission, and WP6b.4 and
  WP6b.5 remain separate dependencies;
- **no new BG-9 measurement of N = 100 is made mandatory**.

Decisions A–D stay without decision numbers, following the existing
convention. Every budget, every timeout, the WB-4 tolerance and
D1–D34 are unchanged.

*Dependencies on later phases* (not part of the 6b.2 acceptance):
- the value of `ε_max` (WB-2) and the start-up checks (WB-17,
  including the threshold `160000`) belong to WP6b.5;
- the measured heartbeat gaps against `B_bounded` with `ε_max` (PG-G11)
  belong to WP6b.4;
- the measurement of `ε` with production values (network, storage,
  replication) is required before the operational release
  (6.11.9.2 (7), 6.12.10).

*Status update (2026-12-27, WP6b.3 design decisions; project owner
decisions without a decision number, as for A–D; documentation only).*

1. **Git state.** WP6b.1 and WP6b.2 are committed together in
   `a0ba294ee8bb504d9276ae44148443f72f9571c1`. The statements "not
   committed" and "no Git commit made yet" in the earlier status lines
   and status updates record the state at their date and are kept as
   history.
2. **Three decisions for WP6b.3**, taken after the read-only technical
   analysis of WP6b.3 and recorded in 6.11.9.9:
   (1) the watchdog shuts down a duplicate of the socket
   (`socket.dup()`), an approved deviation from the original text of
   WB-14; (2) the deadline is also checked when the transport returns
   normally; (3) the TLS test certificate is generated with OpenSSL
   during the test.
3. **Status corrections.** O-32i and O-39 were decided on 2026-12-23
   (WB-13 and WB-7); the places in the running text that still called
   them open are corrected or annotated. The summary of an expired
   deadline is `http_deadline_exceeded` (WB-16) throughout.

*Status update (2026-12-27, hard HTTP deadline for WP6b.3; project owner
decisions without a decision number; documentation only).* After a
read-only feasibility study the owner approved four design choices,
recorded in 6.11.9.9 as decisions (4)–(7):

1. DNS in a separate process that can be killed, an own `httpcore`
   network backend, and a watchdog attached before the TCP connect
   (4). WB-15 changes from Option A to Option B2, and WB-14 changes for
   the moment of registration.
2. The body heartbeats stay. The hard deadline of 190 s applies to the
   network operation, not to the return of the function (5). WB-13 is
   unchanged.
3. The deadline applies per HTTP attempt (6).
4. Proxies from environment variables are not supported (7).

The test matrix is in 6.11.9.13 (HT-1 … HT-17). The status of O-32a,
O-32b, O-32c, O-40 and O-41 is corrected where the running text still
called them open.

*Clarification (2026-12-27, project owner decision without a decision
number; documentation only).* 6.11.9.9 (5) now defines when an attempt is
on time: the last socket read needed for the complete body decides, not
the return of a heartbeat. It also fixes the precedence of errors. WB-13
and WB-16 are unchanged in substance; HT-12, HT-13 and HT-14 are aligned.

*Completion after the final design review (2026-12-27, project owner
decisions without a decision number; documentation only).* Recorded in
6.11.9.9 (8): the bounded clean-up of the DNS helper process (at most
0.20 s in total), the division of the configuration over WP6b.3 and
WP6b.5, the run-level message of an expired attempt, the relation between
the deadline check and existing exceptions, and four implementation
notes. The test descriptions in 6.11.9.13 are made more precise; the
tolerance of the deadline tests is 0.25 s.

Unchanged by the updates of 2026-12-27: WP6b.3–WP6b.5 are not started and
each needs the owner's separate permission; SU-1 and decision 139;
`ε_max` open (WP6b.5); every decided value and retry rule; D1–D34.
Changed are acceptance criteria of WP6b.3: HT-6 is extended, HT-7 is
redefined for Option B2, HT-8 … HT-17 are new, and the other HT
descriptions are more precise (6.11.9.13).

*Status update (2026-12-28, WP6b.3 implemented and verified;
documentation only).* The implementation of WP6b.3 (steps 1–5,
6.11.9.10) and the agreed verification (step 6) are completed. HT-14,
which was still unproven after step 5, is proven with real heartbeats on
PostgreSQL 16.4. The regression selection of WP6b.3 gave 1169 passed,
0 failed, 0 skipped. Test set-up, results and remaining limitations are
in 6.11.9.13 ("Verification record of WP6b.3").

This status means no more than that:

- the work is in the working tree only: **not committed and not pushed**
  (branch `feature/ingestion-foundation`, HEAD `32ffdf6`) *(state before
  the commit, kept as history; see the commit note below)*;
- WP6b.3 is formally accepted by the owner (2026-12-28);
- WP6b.4 and WP6b.5 are not started and each needs the owner's separate
  permission; SU-1 stays active, `ε_max` stays open (WP6b.5), and there
  is no operational release (decision 139).

*Commit of WP6b.3 (2026-12-28; documentation only).* WP6b.3 is
**completed, formally accepted (2026-12-28) and committed**:

- commit `203888d090093b0387323d7dd3e7e3b120afb881`;
- commit message `feat(ingestion): enforce hard HTTP deadlines for LL2`;
- predecessor `32ffdf67980e9d52b02ca07df8ab6af1f17a6906`;
- **not pushed**.

The other points above are unchanged: WP6b.4 and WP6b.5 are not started,
and there is no operational release. *(State at that commit; for WP6b.4 see
the updates below.)*

*Status update (2026-12-28, preparation of WP6b.4; documentation only).*
The owner took five decisions for WP6b.4, without decision numbers
(6.11.9.18): (A) the heartbeat points L2, L4 and L5 of 6.11.3 are not
added for LL2; (B) the runtime gap monitor is WP6 work without a
sub-phase; (C) `B_bounded` covers the normal intervals between committed
heartbeats, not the failure path; (D) PG-G11 is judged with `ε` = 0 for
the time being; (E) the formula stays in the test code. The scope of
WP6b.4, the pilot of PG-G11 and the verification of the failure path are
proposals there. At that moment WP6b.4 was not started and no test was
written or run; see the next update.
`ε_max` stays open (WP6b.5), SU-1 stays active, and there is no
operational release.

*Status update (2026-12-28, PG-G11 pilots; later the same day).* Two pilots
of PG-G11 were written and run on the isolated test database, each with the
owner's permission (6.11.9.18 (12) and (13)). They are not acceptance
evidence. "No test was written or run" above describes the state before
them. The classification and the acceptance protocol (6.11.9.18 (14), (15))
are proposals; no acceptance run was made, and the other parts of WP6b.4 are
not started. Production code is unchanged; `ε_max`, SU-1 and the operational
release are as above. *(2026-12-28, later: (14) and (15) are approved for the
measurement setup and the test code follows them; (16) gives the state and
what remains open. No trial run and no acceptance run was made. WP6b.4 is
started, not completed and not accepted.)*

Leading design source: [space-track-ingestion-design.md](space-track-ingestion-design.md)
(below "the design document"; section numbers such as "§7.1" and
decision numbers such as "D16" or "decision 59" refer to it). Where
this document and the design document differ, the design document's
approved decisions win. This document only works them out technically
and marks every remaining choice explicitly.

Every statement is marked:

* **[Existing]**: established directly in the repository at HEAD
  `5a961e1` (file and line references are to that state);
* **[Approved]**: already decided by the project owner (design
  document, decision given);
* **[Proposal]**: a concrete technical elaboration by the author of
  this document; binding only after approval of this document;
* **[To decide]**: needs an additional decision by the owner or a test
  result before it can be fixed (collected in section 13).

---

## 1. Summary and build order

Phase 3.5.3 adds a generic external request register with account
scopes, authentication events and SATCAT import records, adapts the
existing Launch Library 2 (LL2) integration to it, and builds the
SATCAT import. In build order:

| # | Work package | Main content | Depends on |
| --- | --- | --- | --- |
| WP1 | Run lock and run clock | `_lock_import_run` → `FOR NO KEY UPDATE` (D16, decision 59); all run lifecycle timestamps from `clock_timestamp()` (decisions 69, 78); central stale threshold (decision 67); `commit_heartbeat` with the XID sentinel (decisions 79, 89), not yet called by an importer; the proof and regression tests of section 1.1 | — |
| WP2 | Schema | six new tables, functions and triggers in models (DDL events) and one migration (sections 3, 4, 11) | WP1 |
| WP3 | Source registration | `create_data_source(..., account_scope_key=...)`, LL2 scope assignment, test fixtures with scopes (section 4.6) | WP2 |
| WP4 | Request register | planning, gate, finalisation, pure decision function, the generic `RequestPolicy` contract with `LL2RequestPolicy`, the scope-wide `ScopeRequestPolicy`, the shared stale-run predicate used by the gate only, the request-governance lock timeout (D28, decisions 97, 107–111; section 5), the policy hook contract and the order of the hard refusals, zero-row handling, the error classes and the safe stop, the `ScopeRequestPolicy` registry (D29, decisions 112–116; sections 5.1.1, 5.1.2, 5.2.1), the error hierarchy and the redaction fallback (D30, decisions 117–120; 5.1.2) | WP2 (with the scope fixtures of WP3) |
| WP5 | Recovery | `fail-stale` with scope → run order and request recovery, backstop (section 7); per D32 (decisions 122–129, 2026-12-22): one shared stale query builder for the candidate query and `find_stale_import_runs` (no `coalesce`), the stale re-check in SQL with `stale_run_predicate`, error handling and exit codes 0/4/1, the lock timeout per account scope (also for the backstop), reporting, fixed recovery summaries, the missing-link integrity finding, and the limited register hardening that reserves `interrupted` for recovery (decision 129; part of WP5, no separate work package). One work package with three internal parts: record the design (D32), implement, validate (1.1, 12.3, 12.6); no production caller of the gate (decision 108) | WP4 |
| WP6 | LL2 integration | registration around every HTTP attempt, D13/D14, the heartbeat hooks and the calls of `commit_heartbeat` (provided in WP1) at `before_attempt`, `on_body_progress` and the existing `on_wait`, restructured lookup batch (decision 80), start-up checks, the transaction-budget mechanism with `W` (D28, decisions 103, 107), the HTTP deadline and timeouts (decisions 102, 104, 105) and the importer lock timeout (decision 101) (sections 6.8, 6.10, 6.11, 9). Per D33 (decisions 130–140, 2026-12-23) one implementation track in two parts: **WP6a** (register and gate around every attempt, the terminal transition guard for completion and failure, transaction controls A and B, `FinishOutcome`, the `HookResult` refusal of `interrupted`, N3/N4, the LL2 request policy with one builder and the paging start-up check; D33, D34; 6.12, 9.3.1) and **WP6b** (transaction budget, importer lock timeout, HTTP watchdog and timeouts, start-up checks; 6.11.8). WP6a is not used operationally before WP6b is implemented and validated (decision 139). Both not started *(state of D33, kept as history; status 2026-12-23: WP6a accepted and committed (`e3de075`); WP6b.1 accepted, not committed; WP6b.2 implemented and tested, formal acceptance pending, not committed; WP6b.3–WP6b.5 not started; see the status updates in the introduction; 2026-12-24: WP6b.2 formally accepted by the owner, no Git commit made yet, no operational release; 2026-12-27: WP6b.1 and WP6b.2 committed together in `a0ba294`; 2026-12-28: WP6b.3 implemented and its agreed verification completed, not committed; WP6b.4 and WP6b.5 not started; later on 2026-12-28: WP6b.3 formally accepted and committed in `203888d`, not pushed; WP6b.4 started (PG-G11 test infrastructure and two pilots), not completed and not accepted)* | WP4, WP5 (accepted, decision 130) |
| WP7 | Authentication | `external_api_auth_events`, block derivation, the content of the `extra_refusal` hook for Space-Track (authentication block, one login per run), `spacetrack-auth-unblock` with the request-governance lock timeout (decision 97) (section 8) | WP4 |
| WP8 | Space-Track client and SATCAT | client, the concrete `SpaceTrackRequestPolicy` (classes, schedule, class slots) and the `ScopeRequestPolicy` of the `spacetrack` scope (account windows), parser, validation, full/control/delta import, outcomes and rejected rows (section 10) | WP4, **WP5** (decision 108: no production caller of the gate before WP5 is accepted), WP6, WP7 — see the note below the table |
| WP9 | Tests and documentation | matrix of section 12; update of `docs/data-model.md` and the LL2 design | all |

WP1 is deliberately first: it is a precondition for every register
write from a separate session (section 6), it changes the clock of
existing run writes (section 6.7), and it can be proven in isolation.
Its exact scope, acceptance tests and completion criteria are in
section 1.1. The PostgreSQL proofs of the later work packages are
assigned there to the work package that introduces the functionality
they need; all of them must pass before WP4–WP6 are accepted
(section 13).

**No production caller before WP5** [Approved, D28, decision 108]. The
register and gate of WP4 are not called from any production code path
(importer, CLI command) until WP5 has been completed and accepted.
Reason: until WP5, `ingestion fail-stale` takes no account-scope lock,
locks its candidate runs with `FOR UPDATE SKIP LOCKED` and recovers no
request rows (section 6.5, "Guarantees before and after WP5"), so the
serialisation between the gate and recovery that section 6.3 relies on
does not exist yet. WP6 already depends on WP5. The Space-Track importer
of WP8 is also a production caller of the gate, so **WP8 depends on WP5**
as well (a consequence of decision 108, recorded 2026-12-22 with D29; no
new decision).

*Status (2026-12-23, D33, decision 130).* WP5 is implemented, tested and
formally accepted by the owner, so the precondition of decision 108 is
met: the acceptance of WP5 is what makes a production caller of the gate
admissible at all. Decision 108 is unchanged. No production caller
exists yet; WP6a is the first work package that adds one, and it may
not be used operationally before WP6b (decision 139).

**WP8 and the generic parts of WP6** [Existing placement; choice open,
O-42]. The transaction-budget mechanism (6.11.3), the HTTP deadline and
its watchdog (6.11.1), the start-up checks (6.10, 6.11.5) and the calls
of `commit_heartbeat` at safe boundaries (6.8) are placed in WP6 today
(table above; 6.11.7 lists their SATCAT variants under WP8). The SATCAT
import needs the same mechanisms, so with the present placement WP8
also depends on WP6. Whether those generic parts are later moved out of
WP6 into a separate work package is **not decided** (O-42); this
document does not split them.

### 1.1 WP1: scope, acceptance and completion [Proposal, 2026-12-22; clarifies sections 1, 13 and 14]

**Status.** WP1 is **neither approved nor started**. It may start only
after the approval of this implementation design and the separate,
explicit permission to start it (design document 17.3, blockers 2 and
3). This subsection only makes its scope unambiguous. Where sections 1,
6, 12, 13 or 14 differed, this subsection applies; they were aligned
with it on 2026-12-22.

**Changes in WP1** (all in existing code; no table, column, constraint,
trigger or migration changes):

| # | Change | Approved basis | Design |
| --- | --- | --- | --- |
| W1 | `_lock_import_run` takes `FOR NO KEY UPDATE` instead of `FOR UPDATE` (`with_for_update(key_share=True)`, `populate_existing` kept) | D16, decision 59 | 6.1–6.3 |
| W2 | `_db_now` (`SELECT clock_timestamp()` after the run lock); the run lifecycle timestamps of the table in 6.7 (`started_at`, `heartbeat_at`, `completed_at`) from the database clock with the monotone rules, **including `_mark_failed`** (its `completed_at` and its `_assert_not_before_start` use the database time, also when called by `fail-stale`); the stale cutoff of the existing `find_stale_import_runs` / `fail_stale_import_runs` computed in SQL (`clock_timestamp() - :stale_after`), and the re-check of `fail_stale_import_runs` after its run locks compares against the **same** database-clock cutoff, never against a caller's `now`. The existing fallback `coalesce(heartbeat_at, started_at)` in both methods **stays unchanged** in WP1; it is removed only in WP5 (decision 68, 6.5). The validation `retrieved_at < run.started_at` in `ExternalRecordService.register_payload` is **removed** (D27, decision 96, 6.7); no other validation changes | decisions 69, 78; D27, decision 96 (6.7) | 6.7 |
| W3 | central stale threshold: the setting `ingestion_stale_after_minutes` (`INGESTION_STALE_AFTER_MINUTES`, default 30); `ingestion fail-stale` reads it through `get_settings()` and logs it; the CLI option `--stale-after-minutes` is removed (argparse error, exit code 2) | decision 67 | 6.5 |
| W4 | `commit_heartbeat` with the XID sentinel (`pg_current_xact_id_if_assigned()`) and `HeartbeatBoundaryError`, as in 6.8; it is provided and proven, but **no importer calls it yet** | decisions 79, 89 | 6.8 |
| W5 | the tests below, and the rewrite of the existing tests whose timestamp and stale assertions rely on an injected application clock, or whose expectation relies on the removed `retrieved_at` validation (table "Consequences for the existing tests" in 6.7) | decision 69; D27, decision 96 | 6.7, 12 |

**Not in WP1** (each in the work package that introduces it):

* the shared `stale_run_predicate` (a pure SQLAlchemy expression, introduced in WP4 and used there by the gate only; D28, decision 108); the use of that predicate in `fail-stale`, i.e. the missing-heartbeat rule without `coalesce` (decision 68), the per-run `fail-stale` with scope lock and request recovery: WP5. Until then the existing `coalesce(heartbeat_at, started_at)` fallback stays as it is (W2); WP1 does not remove it early;
* any `lock_timeout`, transaction budget or `statement_timeout` (6.11.2, 6.11.3): the request-governance lock timeout in WP4 (register and gate), WP5 (recovery, backstop) and WP7 (unblock) (D28, decision 97); the importer lock timeout and the transaction budget in WP6 (decisions 101, 103, 107). WP1 sets no timeout, so lock waits behave as today;
* the start-up checks of 6.10 and 6.11.5 (decisions 90, 91, 93): WP6. WP1 therefore needs **no** value for `D_h`, `L` or `W`;
* the call sites of `commit_heartbeat` (`before_attempt`, `on_body_progress`, the existing `on_wait`) and the restructured lookup batch (decision 80): WP6. Reason [Existing, 6.8]: today `on_wait` can commit inside a lookup batch with uncommitted writes; with the sentinel such a commit raises `HeartbeatBoundaryError` and fails the run, so wiring the sentinel in before the restructuring of decision 80 would change LL2 behaviour. Until WP6 the existing `on_wait` heartbeat commit stays as it is (its timestamp now from the database clock, W2);
* every schema change: WP2.

**Tests of WP1.** Each test below is executable with the existing
tables, triggers and services plus W1–W4; none needs a request row, an
account scope, the gate, the restructured `fail-stale` or the LL2
hooks.

*(1) Direct proofs of the WP1 changes:*

| Test | Proves | Why executable in WP1 |
| --- | --- | --- |
| PG-L15, PG-L15n | W1: the lock mode itself. While session A holds the run lock taken by `_lock_import_run`, a `FOR KEY SHARE` of the same row from session B succeeds and a `FOR SHARE` fails with 55P03; negative control PG-L15n: with A holding raw `FOR UPDATE`, the same `FOR KEY SHARE` fails with 55P03 (details in 6.6) | existing `import_runs` row, `_lock_import_run` and raw SQL; no request row, scope or WP3 fixture |
| PG-L2 | W1: two writers of one run stay serialised (`pg_stat_activity` proof) | two sessions calling `_lock_import_run`; existing tables |
| PG-H12 | W1: a heartbeat waits for another session holding the run row `FOR NO KEY UPDATE` (raw SQL) | heartbeat service and raw SQL on `import_runs` |
| PG-K1 | W2: `heartbeat_at` comes from `clock_timestamp()` | `heartbeat_import_run` on a running run |
| PG-K5 | W2: the never-backwards guard after a simulated clock step back | raw `INSERT` of a running run with a future heartbeat (inserts are not guarded, 6.7) |
| PG-K6 | W2: `ck_import_runs_heartbeat` and `ck_import_runs_period` hold without an injected clock | `start_import_run`, `complete_import_run`, `fail_import_run` |
| PG-K7 | W2, removed validation (D27, decision 96): `register_payload` with a caller `now` earlier than the run's `started_at` (database clock) is accepted and stores `retrieved_at` exactly as given; a run that is not `running` is still refused, and the other checks of `register_payload` stay covered by their existing tests | rewrite of `test_ingestion_postgres.py::test_retrieved_at_is_set_by_the_service` (6.7); existing services |
| LL2-I11 | W2 in the existing LL2 flow: `started_at <= heartbeat_at <= completed_at`, all from the database clock | the existing LL2 importer with the existing fake (`tests/ll2_fake.py`, fixed `NOW` earlier than the database clock, which only works because of the removed validation); repeated with the register in WP6 |
| CLI-1 | W3: `--stale-after-minutes` is refused (exit code 2) | CLI argument parsing |
| CLI-2 | W3: `ingestion fail-stale` uses and prints `INGESTION_STALE_AFTER_MINUTES` | existing `fail-stale` command |
| PG-H7 | W4: refusal after a data write and after `_lock_import_run` without a write; a read-only transaction passes | writes through the existing services (`register_payload`, `register_failed_record`) |
| PG-H8 | W4: the PostgreSQL property the sentinel relies on | plain SQL on existing tables |
| PG-H13 | W4: conservative refusal after a rolled-back savepoint write | `SAVEPOINT`, a write through an existing service, `ROLLBACK TO SAVEPOINT` |

*(2) Regression tests that must pass:* the complete existing backend
suite, SQLite and PostgreSQL (`TEST_DATABASE_URL`), with **only** the
assertion and setup rewrites listed in 6.7; expected business results
stay identical. The one intended change of behaviour is the removed
`retrieved_at` validation (D27, decision 96, 6.7): a
registration that it used to refuse is now accepted, and only the
existing test that expected the refusal is rewritten (PG-K7). Without
that removal every test that starts a run and then registers a payload
with a fixed fake clock (`NOW` = 2026-12-21 in `tests/ll2_fake.py`,
`T0` = 2026-12-01 in the ingestion tests) would fail, because
`started_at` now comes from the database clock. In particular:

* `test_ingestion_concurrency.py` (serialisation of writers of one run,
  identity-map refresh, status races, `fail-stale` skipping a run with
  an open registration): the lock-mode change must not break any of
  them;
* `test_ingestion_postgres.py`, `test_ingestion_fingerprint.py`,
  `test_ingestion_migration.py`;
* `test_ll2_importer.py` (LL2-I1: identical reports, counts, findings,
  warnings, checkpoints and outcomes), `test_ll2_client.py` (LL2-1,
  unchanged), `test_ll2_cli.py` (with `test_fail_stale` rewritten as in
  6.7);
* PG-T10 (existing flush-only tests) and `test_postgres_test_database.py`.

*(3) Tests that are only executable later* (assigned to the work
package that introduces what they need):

| Tests | Need | Work package |
| --- | --- | --- |
| PG-L1, PG-L1n | a request row for the run (`external_api_requests`) and a source with its account-scope link | WP3 (tables of WP2, fixtures with scopes of WP3); must pass before WP4 is accepted |
| PG-L3, PG-L3n, PG-L4, PG-L4n, PG-L5 … PG-L9 (PG-L9r optional), PG-U1 … PG-U8, PG-R12, PG-R13, PG-R14, RG-1 … RG-15, D-1 … D-12 | the register, the generic gate and the pure decision function (PG-R12 … PG-R14, RG-1 … RG-15 and D-1 … D-12 need no Space-Track policy; they use a test policy where a hook or window is needed; D28, decision 109; D29, decisions 112–116; sections 6.6, 12.2, 12.2.1, 12.2.2) | WP4 |
| RT-1 … RT-12, PG-L16, PG-L16r, PG-L16t, PG-L17, PG-L18, PG-L19 | retry validation R1–R6 in `plan`, the lock on the previous request row and the mapping of a retry unique violation (D31, decisions 121, 121a, 121b; sections 5.4.1, 6.6, 12.2.3); implemented with the owner's explicit permission, tests written and passed (status update WP4 and D31, section 1) | WP4 (follow-up to the implemented WP4) |
| PG-K2, PG-K3, PG-K4, PG-L10, PG-L11, PG-L12 | the missing-heartbeat predicate shared by the gate and the restructured `fail-stale`, and request recovery (PG-K2/PG-K3 compare the gate with `fail-stale` and are meaningful only once `fail-stale` uses the shared predicate; D28, decision 108) | WP5 |
| PG-K8, PG-K9, PG-L20, PG-L21a, PG-L21b, PG-L21c, PG-G13, PG-C1 … PG-C5, FS-1, CLI-4, CLI-5, CLI-6a, CLI-6b, CLI-7, RG-16 (all mandatory); PG-C6 (optional) | the restructured `fail-stale` and backstop of D32 (decisions 122–129): heartbeat races, lock compatibility with `plan`, serialisation with the gate, the lock timeout per scope, crash recovery and backstop, the shared stale query builder of `find_stale_import_runs`, reporting and exit codes, the missing-link finding, and the reserved category `interrupted` in the register (sections 6.6, 6.11.7, 7, 12.3, 12.6); **planned, none written or run** (state of D32; *status D33, 2026-12-23:* WP5 implemented, tested and formally accepted, decision 130; its test report is not part of this document) | WP5 |
| PG-H1 … PG-H6, PG-H9 … PG-H11, LL2-I3 | the LL2 hooks, the restructured lookup batch, the gate and request recovery | WP6 |
| PG-H14, PG-H15, U-G1 | the start-up checks | WP6 |
| CG-1 … CG-9, TT-1 … TT-9, N3-1 … N3-6, HK-1, HY-1 … HY-8, N4-1, SU-1, AL-1 … AL-13 | the terminal transition guard (completion and failure, architecture test), sealing, `FinishOutcome`, the hook refusal of `interrupted`, transaction controls A and B, N4, the start-up refusal and the LL2 request policy (D33, decisions 131–139; D34, decisions 141–150; 6.12.12, 9.3.1) | WP6a |
| BG-1 … BG-12, I-1 | the transaction budget, if the conditional proposal of 6.11.8 is approved (*2026-12-23: written and passed on PostgreSQL 16 in WP6b.2; BG-9 measurement record 6.11.9.17*) | WP6b |
| EN-1, BG-13, BG-14, BG-15, PG-G10r, HT-6, HT-7, SU-2 (new); BG-11, HT-3, HT-4 (redefined, conditional) | the consolidated WP6b design, if the decision points WB-1 … WB-19 are approved (6.11.9.13; *Proposal 2026-12-23, not approved; none written or run*; *approved 2026-12-23 by the project owner (WB-1 … WB-19), the redefinitions in force; EN-1 written and run in WP6b.1*; *BG-11 (redefined), BG-13, BG-14, BG-15 and PG-G10r written and passed in WP6b.2, 2026-12-23; HT-3, HT-4, HT-6, HT-7 and SU-2 (WP6b.3, WP6b.5) not written*; *2026-12-27: HT-6 extended, HT-7 redefined and HT-8 … HT-17 added for the hard deadline (WP6b.3), none written*) | WP6b |
| PG-G1a, PG-G2, PG-G3a, PG-G4a, PG-G12 | the request-governance lock timeout in the register: register behaviour, exceptions, request status, error mapping (D28, decision 97; split 2026-12-22, 6.11.7) | WP4 |
| PG-G1b, PG-G4b | backstop and recovery of the rows left by a lock timeout | WP5 |
| IC-1 … IC-4 | the importer's run classification of the register errors (D30, decisions 117–119; 12.2.2) | WP6 |
| PG-G1c, PG-G3c, PG-G4c, PG-G9 | transport behaviour (spy transport, HTTP outcomes), run classification and the transaction budget (`57014`) (D28, decisions 103, 107) | WP6 (register and importer) |
| PG-R10, PG-R11 | the concrete Space-Track policy (SATCAT slot per UTC day, 17:00 UTC) | WP8 |
| PG-G10, PG-G5 … PG-G8, PG-G11, HT-1 … HT-5 | importer lock timeout, data-transaction heartbeats, the header deadline | WP6 (LL2), WP8 (SATCAT variants) |
| PG-I4, PG-T2, PG-T7, PG-R7b … PG-R7d, MIG-* | the new schema, triggers and migration | WP2 (with fixtures of WP3 where a source is created) |
| PG-A13 … PG-A17 | authentication events and unblock | WP7 |
| PG-S*, PG-L13, PG-L14 (if accepted) | SATCAT import | WP8 |

O-10 (`FOR NO KEY UPDATE` against foreign-key checks) therefore stays
open after WP1: its decisive proofs PG-L1, PG-L1n, PG-L3 and PG-L4 need
the request register. WP1 proves the part that matters before any
register exists: writers of one run stay serialised (PG-L2, PG-H12 and
the existing concurrency tests), and the run lock is compatible with
the `FOR KEY SHARE` lock that a foreign-key check of a future request
insert takes (PG-L15, PG-L15n). Whether the foreign-key path of
`external_api_requests` really takes only that lock in this code base
is proven by PG-L1 and PG-L1n in WP3.

**Completion.** WP1 may be considered complete only when all of the
following hold:

1. only W1–W5 are implemented, with no schema change and no call of
   `commit_heartbeat` from an importer;
2. every direct proof of (1) has **run and passed** against PostgreSQL
   16 through `TEST_DATABASE_URL`;
3. the complete required backend regression suite of (2) has run and
   passed, SQLite and PostgreSQL, with no change to expected business
   results beyond the rewrites and the one intended change listed in
   6.7;
4. **zero PostgreSQL tests are skipped.** The PostgreSQL tests are
   skipped silently when `TEST_DATABASE_URL` is not set
   (`tests/postgres_test_database.py`); a skipped or otherwise not
   executed test is no evidence and does not count as passed. If any
   PostgreSQL test is skipped, WP1 is **not accepted**, whatever the
   other results;
5. the test report states the numbers of passed, failed and skipped
   tests (and of errors), for the SQLite and the PostgreSQL run, and
   the PostgreSQL server version used; zero failed, zero errors and
   zero skipped PostgreSQL tests are required;
6. if a proof fails, the affected design part is revised and presented
   again (section 13); no decision replaces that evidence;
7. the owner accepts WP1 explicitly. Acceptance of WP1 is no
   permission to start WP2.

---

## 2. Inventory of the existing implementation [Existing]

Files examined (read only): `backend/app/models/ingestion.py`,
`backend/app/models/user.py`, `backend/app/services/ingestion_service.py`,
`backend/app/schemas/ingestion.py` (outline), `backend/app/ingestion/registry.py`
(outline), `backend/app/ingestion/redaction.py` (outline),
`backend/app/ingestion/sources/launch_library_2/{client,importer,commands,config,schemas,windows}.py`,
`backend/app/cli.py`, `backend/alembic/versions/d9a4f2c6b8e1_add_ingestion_foundation.py`,
`backend/alembic/versions/b9e4c1d7a2f3_add_users_and_sessions.py` (outline),
the `down_revision` chain of all migrations, `backend/alembic/env.py`
(transaction handling), `backend/tests/{conftest,ingestion_support,postgres_test_database,ll2_fake}.py`,
`backend/tests/test_ingestion_{concurrency,postgres,units,migration}.py`
(relevant parts), `backend/tests/test_ll2_{client,importer}.py` (setup),
`backend/requirements*.txt`.

### 2.1 Models and constraints

* `ExternalDataSource` (`external_data_sources`): INTEGER PK, `key`
  VARCHAR(100) unique (`uq_external_data_sources_key`) with
  `ck_external_data_sources_key_normalized`
  (`key = lower(trim(key)) AND key <> '' AND key NOT LIKE '% %'`),
  `name` VARCHAR(150) with a trimmed/non-blank check, `base_url`,
  `description`, `is_active`, `configuration` (JSONB), `created_at`,
  `updated_at`. **No triggers** on this table; no immutability
  (`models/ingestion.py:144-207`).
* `ImportRun` (`import_runs`): INTEGER PK; FK to sources `ON DELETE
  RESTRICT`; unique constraints `uq_import_runs_id_external_data_source_id`
  (target of composite FKs), `uq_import_runs_source_run_key_attempt`,
  `uq_import_runs_retry_of_import_run_id`; composite FK
  `fk_import_runs_retry_of_same_source`; CHECKs on status, trigger type,
  error category (10 values, no `unknown_error`), attempt, counts,
  lifecycle timestamps, period, heartbeat, failed-has-error;
  partial index `ix_import_runs_running_heartbeat` on `heartbeat_at`
  where `status = 'running'` (`models/ingestion.py:210-408`).
* `ExternalRecord`, `ExternalRecordPayload`, `ExternalRecordObservation`:
  composite FKs keep record, payload, run and observation within one
  source (`fk_external_record_observations_import_run_source`:
  `(import_run_id, external_data_source_id)` → `import_runs(id,
  external_data_source_id)`), uniqueness of content per record and of
  an observation per (record, run, payload).
* Every FK is `ON DELETE RESTRICT`; every one-to-many relationship uses
  `passive_deletes="all"` and `lazy="raise"`; composite relationships
  use explicit `primaryjoin` with `foreign(...)`.
* JSON columns use `JSONB_TYPE = JSON().with_variant(JSONB(), "postgresql")`
  so the SQLite test database can create the tables
  (`models/ingestion.py:79`).
* Exclusion constraints exist only in the domain model
  (`satellite.py:107,188`, migrations `b4d7e2a9c8f1`, `c2e7a5d9b1f3`);
  none in the ingestion tables.

### 2.2 Triggers and DDL events

* `ingestion_prevent_modification()` raises with `ERRCODE =
  'restrict_violation'` (SQLSTATE 23001, so psycopg/SQLAlchemy report
  an `IntegrityError`). Used by `trg_<table>_immutable` (BEFORE UPDATE
  OR DELETE, row) and `trg_<table>_no_truncate` (BEFORE TRUNCATE,
  statement) on payloads and observations only.
* `import_runs_guard_update()` (BEFORE UPDATE): finished runs frozen,
  identity columns frozen, allowed transitions, `started_at` frozen,
  counts never decrease, heartbeat never goes back.
* ORM events additionally raise `ImmutableIngestionDataError` on
  update/delete of payloads and observations.
* The model registers the same SQL as `after_create` DDL events
  (`execute_if(dialect="postgresql")`, `%` escaped), so
  `Base.metadata.create_all` creates the triggers in the PostgreSQL
  tests; `DROP_FUNCTIONS_SQL` (with `CASCADE`) runs `after_drop` of the
  metadata. The migration holds frozen copies.

### 2.3 Services and transactions

* Services only flush; the caller owns transactions
  (`ingestion_service.py:3-18`). `_flush` turns an `IntegrityError` into
  `ServiceConflictError`.
* `_lock_import_run` (`ingestion_service.py:229-250`) runs
  `SELECT ... FOR UPDATE` with `populate_existing=True`. It is the only
  run lock of the services and is used by: `retry_import_run`,
  `start_import_run`, `resume_import_run`, `heartbeat_import_run`,
  `register_failed_record`, `complete_import_run`, `fail_import_run`
  (all via `ImportRunService._lock`) and `ExternalRecordService.register_payload`
  (directly). The lock is held until the caller commits.
* `fail_stale_import_runs` (`ingestion_service.py:619-658`) takes its
  **own** lock: `SELECT ... FOR UPDATE SKIP LOCKED` on all candidate
  runs at once, re-checks staleness, marks them failed with category
  `interrupted`; one transaction for all runs, committed by the command.
* **Staleness uses the application clock** and falls back to
  `started_at` when the heartbeat is missing:
  `coalesce(heartbeat_at, started_at) < now - stale_after`, with `now`
  from `datetime.now(timezone.utc)` (`commands.py:306`). Heartbeats are
  written with the caller's (application) clock (`_touch`).
* `start_import_run` always sets `heartbeat_at = started_at`
  (`ingestion_service.py:458-460`), so a run started through the
  service never has a NULL heartbeat while `running`; the column is
  nullable and the CHECK allows NULL.
* **The stale threshold is a CLI argument**:
  `ingestion fail-stale --stale-after-minutes N`, default 30
  (`cli.py:175-176`), not a shared setting.
* `ExternalDataSourceService.create_data_source(data)`
  (`ingestion_service.py:270-291`): duplicate-key check, configuration
  validation through the registry, insert, flush. No scope handling.

### 2.4 LL2

* `LL2Client` (`client.py`): `httpx.Client` with explicit timeouts, no
  redirects, injectable transport, `sleep`, `on_wait`, `jitter`.
  Constants: `MAX_ATTEMPTS=3`, `MAX_ATTEMPTS_ON_500=2`,
  `MAX_CONSECUTIVE_RATE_LIMITS=5`, `DEFAULT_RATE_LIMIT_WAIT_SECONDS=60`,
  `HEARTBEAT_INTERVAL_SECONDS=60`, backoff `1 s·2^(n−1) + jitter`.
* `_request` (`client.py:302-373`): per attempt `_count_request()`
  (budget, raises `LL2BudgetExceededError` before sending), then
  `self._http.get`. `httpx.TransportError` → retry up to 3 attempts,
  then `LL2NetworkError`. Other `httpx.HTTPError` subclasses (for
  example `DecodingError`) are **not caught** and propagate; the
  importer classifies them as `internal_error` and re-raises them. 429 →
  `_rate_limit_wait` (Retry-After, else `throttle_status()`, else 60 s),
  `_wait` with heartbeats, `attempt = 0`, retry; at most 5 consecutive
  429s or more than `max_rate_limit_wait_seconds` → `LL2RateLimitError`.
  502/503/504 retried, 500 once more, 400 → configuration, 401/403 →
  authentication, 3xx/other → source error.
* `throttle_status()` (`client.py:239-252`): plain `self._http.get`,
  **not budgeted**, catches `httpx.HTTPError`, returns `None` when
  unavailable.
* The client does not know a request's purpose: `list_launches(params)`
  serves window listings, counts, id lookups and scope checks; the
  purpose is only visible in the importer.
* `LL2Importer` (`importer.py`): `_lock_source` (`FOR UPDATE` on
  `external_data_sources`) only while creating/retrying a run;
  `_refuse_active_run`; one commit per window, tie page or lookup batch.
  `on_wait` heartbeats **and commits** the importer session
  (`importer.py:355-358`).
* **HTTP inside an open data transaction holding the run lock** (the
  basis of D16): in `_lookup_batch` (`importer.py:682-737`)
  `_fail_record` → `register_failed_record` (run lock) is followed by
  `client.get_launch` without a commit, and `_register_launch` →
  `register_payload` (run lock) is followed by the scope-check `_fetch`.
* `_lookup_batch` catches `LL2SourceError` and `LL2ParseError` from
  `get_launch` (`importer.py:701`) and turns them into failed records.
  **Any new error class used for gate refusals must not derive from
  those classes**, or a refusal would be swallowed as a lookup failure.
* `_classify_failure`: `LL2ClientError` → its `category`;
  `SQLAlchemyError` → `database_error`; anything else →
  `internal_error` (re-raised).
* Request purposes per call site: `_walk` → window listing;
  `_paged_pass` (re-fetch of a tie window, or the reconciliation
  "scope" pass with the base parameters only) → listing;
  `follow_next` → next page; `_count` (`mode=list`, `limit=1`) →
  count; `_lookup_batch` first fetch (`id`, `mode=detailed`, `limit`) →
  id lookup; `get_launch` (`mode=detailed`) → detail; the second
  `_lookup_batch` fetch (`id`, `mode=list`, `limit`, scope fields) →
  scope check; `_rate_limit_wait` → throttle status.
* Query keys in use: scope fields `net__gte`, `net__lte`,
  `include_suborbital` (`schemas.py:56-66`); window fields
  `last_updated__gte`, `last_updated__lte` (`windows.py:57-61`); `mode`,
  `limit`, `id`; `offset` only inside `next` URLs.
* `register_source_command` (`commands.py:69-123`) creates the source
  through `create_data_source` and commits; it catches
  `ServiceConflictError`, `ServiceValidationError` and `ValueError`, not
  `IntegrityError`.
* LL2 source keys and hosts: `launch_library_2` → `ll.thespacedevs.com`;
  `launch_library_2_dev`, `launch_library_2_dev_historical` →
  `lldev.thespacedevs.com` (`config.py:25-34`).

### 2.5 Users and actor identification

* `users` (`models/user.py`, migration `b9e4c1d7a2f3`): INTEGER PK,
  unique normalised `email`, Argon2id `password_hash`, `role`
  restricted by `ck_users_role` to `UserRole` (only `admin`),
  `is_active`, timestamps. Migration `b9e4c1d7a2f3` precedes
  `d9a4f2c6b8e1` in the chain.
* CLI commands identify users by email (`create-admin`,
  `reset-password`, `revoke-sessions` use `get_user_by_email`). There
  is **no delete path** for users.

### 2.6 Migrations

* Head: `d9a4f2c6b8e1` (ingestion foundation), down revision
  `c8d2e4f6a1b3`. `alembic/env.py` runs migrations inside
  `context.begin_transaction()`.
* Convention of `d9a4f2c6b8e1`: new tables only; frozen SQL copies;
  `downgrade()` first calls `_ensure_ingestion_tables_are_empty` and
  refuses when any of its tables has rows; then drops triggers,
  functions (`DROP FUNCTION IF EXISTS ingestion_prevent_modification()`,
  without `CASCADE`) and tables.
* Consequence: a new migration that reuses
  `ingestion_prevent_modification()` must **not** drop it in its own
  downgrade (it belongs to `d9a4f2c6b8e1`).

### 2.7 Tests

* SQLite API-test database (`tests/conftest.py:48-58`): all metadata
  tables except `satellite_constellation_memberships` and
  `satellite_assignments`.
* `tests/test_ingestion_units.py` has its own SQLite database with only
  the five foundation tables (`INGESTION_TABLES`), and inserts an
  `ExternalDataSource` directly (line 453).
* PostgreSQL tests: `postgres_test_database.temporary_postgres_schema`
  (validated `TEST_DATABASE_URL`, isolated schema); `ingestion_support.pg`
  builds the schema with `Base.metadata.create_all` (no migration, so no
  seed rows).
* `tests/test_ingestion_concurrency.py` proves lock waits
  deterministically: a background thread is confirmed waiting via
  `pg_stat_activity` before the holder commits.
* Source creation in tests: `create_data_source` in
  `test_ingestion_{concurrency,fingerprint,postgres}.py` and
  `test_ll2_importer.py`; `register_source_command` in
  `test_ll2_{cli,sources}.py`; direct ORM inserts that only flush
  (expect `IntegrityError`, no commit) at
  `test_ingestion_postgres.py:214,222`.
* LL2 tests: client tests (17) use `httpx.MockTransport`, no database,
  and assert sleeps and request counts; importer tests (20) use the
  `pg` fixture, `FakeLL2` (`ll2_fake.py`, `client(settings, on_wait)`)
  and a **fixed fake application clock** (`Clock`, `NOW`).
* Test counts: `test_ll2_*` 102, `test_ingestion_*` 122.

### 2.8 Facts that sharpen or differ from the design document

| # | Design document | Repository | Consequence |
| --- | --- | --- | --- |
| F1 | Unresolved: "same stale threshold as `fail-stale`" (D16, decision 60) | The threshold is a per-invocation CLI argument (default 30 min) | **Decided** (decision 67): one central setting, CLI option removed (section 6.5) |
| F2 | "A missing heartbeat counts as stale" (decision 60) | `fail-stale` falls back to `started_at`; runs started through the service always have a heartbeat | **Decided** (decision 68): both treat a missing heartbeat as stale; the `started_at` fallback is removed (sections 6.5, 7.1) |
| F3 | Gate reads `clock_timestamp()` after the lock (D12) | Heartbeats and staleness use the application clock | **Decided** (decision 69): heartbeats and stale decisions on the database clock; all run timestamps too (decision 78, section 6.7) |
| F4 | `fail-stale` recovers under the scope lock (D16) | `fail-stale` locks all candidate runs in one statement, `FOR UPDATE SKIP LOCKED`, one transaction | **Decided** (decision 70): one run per transaction, scope → (source) → run `FOR NO KEY UPDATE SKIP LOCKED` (section 7) |
| F5 | Uncertain HTTP-client errors conservative (D15) | Non-transport `httpx` errors escape `_request` and end the run as `internal_error` | Registration must finalise them too; their run category stays; classification by decision 71, per-type mapping an implementation and test item (section 9.4) |
| F6 | — | `_lookup_batch` swallows `LL2SourceError`/`LL2ParseError` | Gate and register errors get their own classes (section 9.6) |
| F7 | — | LL2 importer tests use a fixed fake application clock | Decided (decision 69): tests do not mix clocks; tests that assert heartbeats from a fake clock are rewritten (sections 6.7, 12.6) |
| F8 | — | `ck_import_runs_heartbeat` (`heartbeat_at >= started_at`), `ck_import_runs_period` (`completed_at >= started_at`) and `_assert_not_before_start` compare run timestamps; `started_at`/`completed_at` come from the caller's clock (LL2: a fake clock in tests) | **Decided** (decision 78): all run timestamps from the database clock, monotone rules keep the checks valid (section 6.7) |
| F9 | — | Finished runs are immutable (`import_runs_guard_update`); `fail_import_run` on a finished run raises `ServiceConflictError` (`_assert_transition`) | **Decided** (decision 81): run row unchanged, `internal_error` reported, non-zero exit (section 9.6) |
| F10 | — | The importer commits heartbeats only at its commit points; `_lookup_batch` keeps one transaction across up to 50 lookups | **Decided** (decisions 79, 80): heartbeats committed before every HTTP attempt; lookup batch restructured (section 6.8) |
| F11 | — | `ExternalRecordService.register_payload` refuses `retrieved_at < run.started_at` (`ingestion_service.py:874`); `retrieved_at` is the caller's clock, `started_at` becomes the database clock with decision 78 | **Decided** (D27, decision 96, 2026-12-22; WP1): the validation is removed, no other comparison replaces it (section 6.7) |

---

## 3. Database architecture

### 3.1 Conventions for all new tables [Proposal unless marked]

* INTEGER primary keys, `ON DELETE RESTRICT` on every FK [Approved].
* Composite FKs keep related rows within one source, following the
  observation pattern [Approved principle]. Every composite FK target
  is a UNIQUE constraint (PostgreSQL requires it).
* **Direct foreign keys to `external_api_account_scopes` are avoided on
  frequently written tables.** Reason: the gate locks the scope row
  `FOR UPDATE` [Approved]; a foreign-key check on an insert takes `FOR
  KEY SHARE` on the referenced row, which conflicts with `FOR UPDATE`.
  `external_api_requests` therefore references the scope only through
  the link table (composite FK to `external_data_source_account_scopes`),
  whose rows are never locked for update. Only link-row inserts (source
  registration, rare) reference the scope row directly.
* `external_api_requests` has **no simple FK to `external_data_sources`**:
  the source is enforced through the composite FKs to `import_runs` and
  to the link table. This avoids a `FOR KEY SHARE` wait on the source
  row while the LL2 importer holds `_lock_source` (`FOR UPDATE`) during
  run creation of the same source. The other new tables keep a simple
  source FK where no run reference exists.
* Vocabularies are CHECK constraints generated from Python tuples
  (`_in_list`), as in `models/ingestion.py`.
* Mutation protection reuses `ingestion_prevent_modification()` and the
  existing `immutable_table_trigger_sql(table)` helper for append-only
  tables. Request rows get their own guard functions.
* All functions raise with an SQLSTATE of class 23 (integrity
  constraint violation), so SQLAlchemy raises `IntegrityError` as for
  the existing triggers.
* New models live in a new module `backend/app/models/external_api.py`
  (imported from `app/models/__init__.py`), so that
  `models/ingestion.py` keeps its foundation scope. No relationship
  attribute is added to the existing `ExternalDataSource` or `ImportRun`
  classes; queries are explicit.
* Each model registers its PostgreSQL DDL as `after_create` events with
  the existing `_ddl()` helper; the migration holds frozen copies.
* Timestamps that the design requires from the database clock are set
  by the database (`clock_timestamp()` in triggers or in the SQL of the
  register), never by the application.

Counting predicate, defined once as a Python constant and used in the
gate, the partial indexes and tests [Approved semantics, §7.1 state
machine]:

```sql
status IN ('sending', 'completed', 'unknown')
OR (status = 'transport_error' AND possibly_delivered)
```

### 3.2 `external_api_account_scopes` [Approved: table, keys; Proposal: columns]

```sql
CREATE TABLE external_api_account_scopes (
    id          INTEGER PRIMARY KEY,
    key         VARCHAR(100) NOT NULL,
    name        VARCHAR(150) NOT NULL,
    description TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_external_api_account_scopes_key UNIQUE (key),
    CONSTRAINT ck_external_api_account_scopes_key_normalized
        CHECK (key = lower(trim(key)) AND key <> '' AND key NOT LIKE '% %'),
    CONSTRAINT ck_external_api_account_scopes_name_not_blank_and_trimmed
        CHECK (name = trim(name) AND trim(name) <> '')
);
-- append-only
CREATE TRIGGER trg_external_api_account_scopes_immutable
    BEFORE UPDATE OR DELETE ON external_api_account_scopes
    FOR EACH ROW EXECUTE FUNCTION ingestion_prevent_modification();
CREATE TRIGGER trg_external_api_account_scopes_no_truncate
    BEFORE TRUNCATE ON external_api_account_scopes
    FOR EACH STATEMENT EXECUTE FUNCTION ingestion_prevent_modification();
```

(In all DDL sketches `id INTEGER PRIMARY KEY` stands for
`mapped_column(Integer, primary_key=True)` as in the existing models,
which yields the same auto-incrementing INTEGER key as the existing
tables.)

* No credentials, account identity or window values [Approved, §7.3].
* Seed rows (migration only) [Approved, decision 48]:

  | key | name |
  | --- | --- |
  | `spacetrack` | `Space-Track` |
  | `launch_library_2_production` | `Launch Library 2 (production)` |
  | `launch_library_2_development` | `Launch Library 2 (development)` |

  The names are a [Proposal].
* `SELECT ... FOR UPDATE` on a row of this table is allowed by the
  immutability trigger (row locks do not fire UPDATE triggers).
* SQLAlchemy: `ExternalApiAccountScope`; no relationships; ORM
  `before_update`/`before_delete` events raise
  `ImmutableIngestionDataError` (same helpers as payloads).

| Operation | Behaviour |
| --- | --- |
| INSERT | allowed (migration, tests) |
| UPDATE / DELETE | refused by trigger (23001) and ORM event |
| TRUNCATE | refused by trigger |
| `FOR UPDATE` lock | allowed; used by gate, finalisation, recovery, unblock |

### 3.3 `external_data_source_account_scopes` [Approved: decisions 44, 45, 49; Proposal: details]

```sql
CREATE TABLE external_data_source_account_scopes (
    external_data_source_id INTEGER NOT NULL,
    account_scope_id        INTEGER NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT pk_external_data_source_account_scopes
        PRIMARY KEY (external_data_source_id),
    CONSTRAINT fk_external_data_source_account_scopes_source
        FOREIGN KEY (external_data_source_id)
        REFERENCES external_data_sources (id) ON DELETE RESTRICT,
    CONSTRAINT fk_external_data_source_account_scopes_scope
        FOREIGN KEY (account_scope_id)
        REFERENCES external_api_account_scopes (id) ON DELETE RESTRICT,
    -- target of the composite FK from external_api_requests
    CONSTRAINT uq_external_data_source_account_scopes_source_scope
        UNIQUE (external_data_source_id, account_scope_id)
);
CREATE INDEX ix_external_data_source_account_scopes_scope
    ON external_data_source_account_scopes (account_scope_id);
-- immutable (no move procedure exists yet, decision 45)
CREATE TRIGGER trg_external_data_source_account_scopes_immutable
    BEFORE UPDATE OR DELETE ON external_data_source_account_scopes
    FOR EACH ROW EXECUTE FUNCTION ingestion_prevent_modification();
CREATE TRIGGER trg_external_data_source_account_scopes_no_truncate
    BEFORE TRUNCATE ON external_data_source_account_scopes
    FOR EACH STATEMENT EXECUTE FUNCTION ingestion_prevent_modification();
```

* The existing primary-key naming of the project is implicit
  (`<table>_pkey`); whether to name it explicitly is cosmetic.
* SQLAlchemy: `ExternalDataSourceAccountScope` with
  `data_source` (many-to-one, `lazy="raise"`) and `account_scope`
  (many-to-one); ORM immutability events.
* An `UPDATE` of `external_data_sources.id` is refused by the link FK
  (default `ON UPDATE NO ACTION`); sources have no update path for `id`.

| Operation | Behaviour |
| --- | --- |
| INSERT | in the same transaction as the source (section 4); FK to an unknown scope fails immediately (23503) |
| UPDATE / DELETE / TRUNCATE | refused (trigger, ORM event) |
| DELETE of the referenced source | refused by `ON DELETE RESTRICT` (and sources have no delete path) |

### 3.4 `external_api_requests` [Approved: D2, D15 content and transitions; Proposal: DDL]

```sql
CREATE TABLE external_api_requests (
    id                       INTEGER PRIMARY KEY,
    external_data_source_id  INTEGER NOT NULL,
    import_run_id            INTEGER NOT NULL,
    account_scope_id         INTEGER NOT NULL,
    request_class            VARCHAR(50) NOT NULL,
    request_type             VARCHAR(50) NOT NULL,
    parameters               JSONB NOT NULL DEFAULT '{}'::jsonb,
    status                   VARCHAR(20) NOT NULL DEFAULT 'planned',
    planned_at               TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    sending_started_at       TIMESTAMPTZ,
    finished_at              TIMESTAMPTZ,
    class_slot               VARCHAR(50),
    http_status              SMALLINT,
    response_body_status     VARCHAR(20),                        -- decision 82, Proposal: column
    possibly_delivered       BOOLEAN,
    error_category           VARCHAR(50),
    error_summary            TEXT,
    records_received         INTEGER,
    retry_of_request_id      INTEGER,
    retry_reason             VARCHAR(30),

    CONSTRAINT uq_external_api_requests_id_source
        UNIQUE (id, external_data_source_id),          -- target: retries, auth events
    CONSTRAINT uq_external_api_requests_id_import_run
        UNIQUE (id, import_run_id),                    -- target: outcomes, rejected rows
    CONSTRAINT uq_external_api_requests_retry_of
        UNIQUE (retry_of_request_id),                  -- linear chain [Approved, decision 73]
    CONSTRAINT fk_external_api_requests_import_run_source
        FOREIGN KEY (import_run_id, external_data_source_id)
        REFERENCES import_runs (id, external_data_source_id) ON DELETE RESTRICT,
    CONSTRAINT fk_external_api_requests_source_account_scope
        FOREIGN KEY (external_data_source_id, account_scope_id)
        REFERENCES external_data_source_account_scopes
            (external_data_source_id, account_scope_id) ON DELETE RESTRICT,
    CONSTRAINT fk_external_api_requests_retry_of_same_source
        FOREIGN KEY (retry_of_request_id, external_data_source_id)
        REFERENCES external_api_requests (id, external_data_source_id) ON DELETE RESTRICT,

    CONSTRAINT ck_external_api_requests_class_format
        CHECK (request_class ~ '^[a-z][a-z0-9_]{0,49}$'),
    CONSTRAINT ck_external_api_requests_type_format
        CHECK (request_type ~ '^[a-z][a-z0-9_]{0,49}$'),
    CONSTRAINT ck_external_api_requests_parameters_object
        CHECK (jsonb_typeof(parameters) = 'object'),
    CONSTRAINT ck_external_api_requests_status
        CHECK (status IN ('planned','sending','completed','transport_error','unknown','not_sent')),
    CONSTRAINT ck_external_api_requests_http_status
        CHECK (http_status IS NULL OR http_status BETWEEN 100 AND 599),
    CONSTRAINT ck_external_api_requests_response_body_status
        CHECK (response_body_status IS NULL
               OR response_body_status IN ('complete','read_error','decode_error')),
    CONSTRAINT ck_external_api_requests_error_category
        CHECK (error_category IS NULL OR error_category IN (
            'configuration','authentication','network','rate_limit','source_error',
            'parse_error','validation_error','database_error','interrupted',
            'internal_error','unknown_error')),
    CONSTRAINT ck_external_api_requests_records_received
        CHECK (records_received IS NULL OR records_received >= 0),
    CONSTRAINT ck_external_api_requests_retry_pair
        CHECK ((retry_of_request_id IS NULL AND retry_reason IS NULL)
            OR (retry_of_request_id IS NOT NULL AND retry_reason IS NOT NULL
                AND retry_of_request_id <> id)),
    CONSTRAINT ck_external_api_requests_retry_reason
        CHECK (retry_reason IS NULL OR retry_reason IN (
            'network_error','http_5xx','after_rate_limit_wait','administrator')),
    CONSTRAINT ck_external_api_requests_lifecycle CHECK (
        (status = 'planned' AND response_body_status IS NULL
            AND sending_started_at IS NULL AND finished_at IS NULL
            AND class_slot IS NULL AND http_status IS NULL
            AND possibly_delivered IS NULL AND records_received IS NULL)
     OR (status = 'sending' AND response_body_status IS NULL
            AND sending_started_at IS NOT NULL AND finished_at IS NULL
            AND http_status IS NULL AND possibly_delivered IS NULL
            AND records_received IS NULL)
     OR (status = 'completed'
            AND sending_started_at IS NOT NULL AND finished_at IS NOT NULL
            AND http_status IS NOT NULL AND possibly_delivered IS NULL
            AND response_body_status IS NOT NULL
            AND (response_body_status = 'complete' OR records_received IS NULL))
     OR (status = 'transport_error' AND response_body_status IS NULL
            AND sending_started_at IS NOT NULL AND finished_at IS NOT NULL
            AND http_status IS NULL AND possibly_delivered IS NOT NULL
            AND records_received IS NULL)
     OR (status = 'unknown' AND response_body_status IS NULL
            AND sending_started_at IS NOT NULL AND finished_at IS NOT NULL
            AND http_status IS NULL AND possibly_delivered IS NULL
            AND records_received IS NULL)
     OR (status = 'not_sent' AND response_body_status IS NULL
            AND sending_started_at IS NULL AND finished_at IS NOT NULL
            AND class_slot IS NULL AND http_status IS NULL
            AND possibly_delivered IS NULL AND records_received IS NULL)
    )
);
```

Indexes:

```sql
-- sliding account windows (gate step 5)
CREATE INDEX ix_external_api_requests_scope_window
    ON external_api_requests (account_scope_id, sending_started_at)
    WHERE status IN ('sending','completed','unknown')
       OR (status = 'transport_error' AND possibly_delivered);
-- unresolved check and recovery
CREATE INDEX ix_external_api_requests_scope_open
    ON external_api_requests (account_scope_id, status)
    WHERE status IN ('planned','sending');
CREATE INDEX ix_external_api_requests_import_run_id
    ON external_api_requests (import_run_id);
-- class-slot backstop [Approved, decision 56]
CREATE UNIQUE INDEX ux_external_api_requests_class_slot
    ON external_api_requests (account_scope_id, request_class, class_slot)
    WHERE class_slot IS NOT NULL
      AND (status IN ('sending','completed','unknown')
           OR (status = 'transport_error' AND possibly_delivered));
```

Guard functions and triggers:

```sql
CREATE OR REPLACE FUNCTION external_api_requests_guard_insert()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status <> 'planned' THEN
        RAISE EXCEPTION 'external API requests are registered as planned, not %', NEW.status
            USING ERRCODE = 'restrict_violation';
    END IF;
    NEW.planned_at := clock_timestamp();   -- database clock, never the caller's
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION external_api_requests_guard_update()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status IN ('completed','transport_error','unknown','not_sent') THEN
        RAISE EXCEPTION 'external API request % is final and cannot be changed', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NEW.id <> OLD.id
        OR NEW.external_data_source_id <> OLD.external_data_source_id
        OR NEW.import_run_id <> OLD.import_run_id
        OR NEW.account_scope_id <> OLD.account_scope_id
        OR NEW.request_class <> OLD.request_class
        OR NEW.request_type <> OLD.request_type
        OR NEW.parameters IS DISTINCT FROM OLD.parameters
        OR NEW.planned_at <> OLD.planned_at
        OR NEW.retry_of_request_id IS DISTINCT FROM OLD.retry_of_request_id
        OR NEW.retry_reason IS DISTINCT FROM OLD.retry_reason THEN
        RAISE EXCEPTION 'identity of external API request % cannot be changed', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NOT ((OLD.status = 'planned' AND NEW.status IN ('sending','not_sent'))
         OR (OLD.status = 'sending'
             AND NEW.status IN ('completed','transport_error','unknown'))) THEN
        RAISE EXCEPTION 'external API request % cannot change from % to %',
            OLD.id, OLD.status, NEW.status
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF OLD.status = 'sending'
        AND (NEW.sending_started_at IS DISTINCT FROM OLD.sending_started_at
             OR NEW.class_slot IS DISTINCT FROM OLD.class_slot) THEN
        RAISE EXCEPTION 'start of sending of external API request % cannot be changed', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_external_api_requests_guard_insert
    BEFORE INSERT ON external_api_requests
    FOR EACH ROW EXECUTE FUNCTION external_api_requests_guard_insert();
CREATE TRIGGER trg_external_api_requests_guard_update
    BEFORE UPDATE ON external_api_requests
    FOR EACH ROW EXECUTE FUNCTION external_api_requests_guard_update();
CREATE TRIGGER trg_external_api_requests_no_delete
    BEFORE DELETE ON external_api_requests
    FOR EACH ROW EXECUTE FUNCTION ingestion_prevent_modification();
CREATE TRIGGER trg_external_api_requests_no_truncate
    BEFORE TRUNCATE ON external_api_requests
    FOR EACH STATEMENT EXECUTE FUNCTION ingestion_prevent_modification();
```

Notes:

* The insert guard is a [Proposal] beyond the approved minimum: it
  makes it impossible to insert a forged final row and pins
  `planned_at` to the database clock.
* **Linear retry chain** [Approved, decisions 73 and 83; SQL Proposal].
  `uq_external_api_requests_retry_of` (UNIQUE on `retry_of_request_id`;
  NULLs are not compared, so any number of first attempts is allowed)
  guarantees at most one direct follow-up per attempt: a second row
  referencing the same attempt fails with 23505, also when two
  processes try at the same time. The chain cannot form a cycle: the
  referenced row must already exist (FK), `ck_external_api_requests_retry_pair`
  forbids a self-reference, and the retry columns are frozen by the
  update guard. The FK keeps the chain within one source. Validation
  of the retry reason against the previous attempt:

  | `retry_reason` | Previous attempt must be | Same `import_run_id` |
  | --- | --- | --- |
  | `network_error` | `transport_error`, or `completed` with `response_body_status = 'read_error'` (body read failed after headers, decision 82; LL2 still retries it as a network error) | yes |
  | `http_5xx` | `completed` with `http_status` 500–599 | yes |
  | `after_rate_limit_wait` | `completed` with `http_status` 429 | yes |
  | `administrator` | any final status, including `unknown` and `not_sent` (an explicit administrator attempt still passes the gate, and an `unknown` row keeps counting) | no (normally a new run) |

  In every case the previous attempt must be final; a `planned` or
  `sending` row cannot be retried, and `unknown` can only be followed
  by an `administrator` attempt, so unknown requests are never retried
  automatically. The register validates this table before it inserts
  (clear error), and the **database enforces it as well** [Approved,
  decision 83] in the insert guard. *D31 (decisions 121, 121a, 121b):*
  the register's validation covers the rules R1–R6 of 5.4.1, raises
  `RequestParameterInvalid` on a violation, and runs in the planning
  transaction with an explicit `FOR NO KEY UPDATE` on the previous
  request row; the guard below stays as the database backstop:

  ```sql
  -- added to external_api_requests_guard_insert(), after the status check;
  -- the function gets: DECLARE prev external_api_requests%ROWTYPE;
  IF NEW.retry_of_request_id IS NOT NULL THEN
      SELECT * INTO prev FROM external_api_requests
       WHERE id = NEW.retry_of_request_id;       -- exists and same source: FK
      IF prev.status NOT IN ('completed','transport_error','unknown','not_sent') THEN
          RAISE EXCEPTION 'request % is not final and cannot be retried', prev.id
              USING ERRCODE = 'check_violation';
      END IF;
      IF NEW.retry_reason <> 'administrator' AND (
             prev.import_run_id <> NEW.import_run_id
          OR (NEW.retry_reason = 'network_error' AND NOT (
                  prev.status = 'transport_error'
               OR (prev.status = 'completed' AND prev.response_body_status = 'read_error')))
          OR (NEW.retry_reason = 'http_5xx' AND NOT (
                  prev.status = 'completed' AND prev.http_status BETWEEN 500 AND 599))
          OR (NEW.retry_reason = 'after_rate_limit_wait' AND NOT (
                  prev.status = 'completed' AND prev.http_status = 429))) THEN
          RAISE EXCEPTION 'retry reason % is not allowed after request % (status %)',
              NEW.retry_reason, prev.id, prev.status
              USING ERRCODE = 'check_violation';
      END IF;
  END IF;
  ```

  The referenced row is final and therefore immutable (update guard),
  so reading it without a lock has no race; the FK check already holds
  `FOR KEY SHARE` on it (D31 adds an explicit `FOR NO KEY UPDATE`
  in the register, 5.4.1; it serialises concurrent retries of the same
  attempt and does not change this argument). Branches are excluded by
  the UNIQUE constraint, not by the trigger: two concurrent follow-ups both pass
  the trigger, and the second fails at the unique index (23505). The
  FK makes the order of insertion explicit (the previous row must
  exist), so the trigger cannot be bypassed by inserting out of order.
* An update that keeps the status (for example `planned → planned`) is
  refused by the transition rule: every update is exactly one approved
  transition.
* "Key" columns in PostgreSQL's row-lock sense are the columns of
  non-partial unique indexes usable by FKs: `id`,
  `(id, external_data_source_id)`, `(id, import_run_id)`,
  `retry_of_request_id`. The register's updates never touch them, so
  they take `FOR NO KEY UPDATE` row locks and do not conflict with the
  `FOR KEY SHARE` locks of FK checks from outcome, rejected-row and
  retry inserts. The partial unique index on the class slot does **not**
  count as a key (PostgreSQL ignores partial indexes for this).
* No CHECK on the ordering of `planned_at`, `sending_started_at` and
  `finished_at`: all three come from `clock_timestamp()` in different
  transactions, and a clock step backwards must not make a final
  transition fail (and so leave a `sending` row unfinished)
  [Proposal; O-12].
* SQLAlchemy: `ExternalApiRequest`; relationships `import_run`
  (many-to-one, `primaryjoin="ImportRun.id == foreign(ExternalApiRequest.import_run_id)"`,
  `viewonly=True`), `retry_of` (self, viewonly). The register writes
  with Core statements (`insert`, `update ... where status = :expected`),
  not through ORM attribute changes.

| Operation | Behaviour |
| --- | --- |
| INSERT | only `planned`; `planned_at` forced to `clock_timestamp()`; FKs check run (same source), link (same source and scope), retry (same source) |
| UPDATE | exactly one allowed transition; identity frozen; final rows frozen; lifecycle CHECK on the result |
| DELETE / TRUNCATE | refused |
| Counting | per counting predicate (section 3.1) |

### 3.5 `external_api_auth_events` [Approved: D4, decision 63; Proposal: DDL]

```sql
CREATE TABLE external_api_auth_events (
    id                       INTEGER PRIMARY KEY,
    external_data_source_id  INTEGER NOT NULL
        CONSTRAINT fk_external_api_auth_events_source
        REFERENCES external_data_sources (id) ON DELETE RESTRICT,
    import_run_id            INTEGER,
    external_api_request_id  INTEGER,
    event_type               VARCHAR(30) NOT NULL,
    reason_category          VARCHAR(50) NOT NULL,
    reason                   TEXT,
    actor_type               VARCHAR(20) NOT NULL,
    actor_user_id            INTEGER
        CONSTRAINT fk_external_api_auth_events_actor_user
        REFERENCES users (id) ON DELETE RESTRICT,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT fk_external_api_auth_events_import_run_source
        FOREIGN KEY (import_run_id, external_data_source_id)
        REFERENCES import_runs (id, external_data_source_id) ON DELETE RESTRICT,
    CONSTRAINT fk_external_api_auth_events_request_source
        FOREIGN KEY (external_api_request_id, external_data_source_id)
        REFERENCES external_api_requests (id, external_data_source_id) ON DELETE RESTRICT,
    CONSTRAINT ck_external_api_auth_events_event_type CHECK (event_type IN (
        'auth_success','auth_failure_confirmed','auth_failure_unknown',
        'auth_block_activated','auth_block_cleared')),
    CONSTRAINT ck_external_api_auth_events_actor CHECK (
        (actor_type = 'system' AND actor_user_id IS NULL)
     OR (actor_type = 'administrator' AND actor_user_id IS NOT NULL)),
    CONSTRAINT ck_external_api_auth_events_shape CHECK (
        (event_type IN ('auth_success','auth_failure_confirmed',
                        'auth_failure_unknown','auth_block_activated')
            AND actor_type = 'system'
            AND import_run_id IS NOT NULL AND external_api_request_id IS NOT NULL)
     OR (event_type = 'auth_block_cleared'
            AND actor_type = 'administrator'
            AND import_run_id IS NULL AND external_api_request_id IS NULL
            AND reason IS NOT NULL AND trim(reason) <> '')),
    CONSTRAINT ck_external_api_auth_events_reason_category CHECK (   -- [Approved rules, decision 76]
        (event_type = 'auth_failure_confirmed' AND reason_category IN (
            'whoami_logged_in_false','whoami_http_401_403','login_http_401_403'))
     OR (event_type = 'auth_failure_unknown' AND reason_category IN (
            'login_unexpected_http_status','whoami_unexpected_http_status',
            'whoami_body_not_json_object','whoami_logged_in_not_boolean',
            'unrecognized_auth_outcome'))                -- catch-all, decision 85
     OR (event_type = 'auth_block_activated' AND reason_category IN (
            'confirmed_failure','second_consecutive_unknown_outcome'))
     OR (event_type = 'auth_block_cleared' AND reason_category = 'administrator_unblock')
     OR (event_type = 'auth_success' AND reason_category = 'whoami_logged_in_true')  -- decision 85
    ),
    CONSTRAINT ck_external_api_auth_events_reason_length CHECK (
        reason IS NULL OR char_length(reason) <= 1000)
);
CREATE INDEX ix_external_api_auth_events_source_type
    ON external_api_auth_events (external_data_source_id, event_type, id);
-- append-only
CREATE TRIGGER trg_external_api_auth_events_immutable
    BEFORE UPDATE OR DELETE ON external_api_auth_events
    FOR EACH ROW EXECUTE FUNCTION ingestion_prevent_modification();
CREATE TRIGGER trg_external_api_auth_events_no_truncate
    BEFORE TRUNCATE ON external_api_auth_events
    FOR EACH STATEMENT EXECUTE FUNCTION ingestion_prevent_modification();
```

* **Three fields, three meanings** [Approved, decision 76]:
  `event_type` is what happened, `reason_category` why (a closed list
  per event type, enforced by the CHECK above), `reason` an optional
  sanitised explanation (mandatory and non-empty only for
  `auth_block_cleared`). `reason` passes `redact_sensitive_text` and
  never contains a response body, the `whoami` identity, credentials,
  cookies or headers; for system events it holds at most a short
  description such as the HTTP status or the JSON type found.
* **Category per outcome** (classification order, design document
  8.1): status first, then body.

  | Request and observation | `event_type` | `reason_category` |
  | --- | --- | --- |
  | `login` answered 401/403 | `auth_failure_confirmed` | `login_http_401_403` |
  | `login` answered with another non-200 status | `auth_failure_unknown` | `login_unexpected_http_status` |
  | `whoami` answered 401/403 | `auth_failure_confirmed` | `whoami_http_401_403` |
  | `whoami` answered with another non-200 status | `auth_failure_unknown` | `whoami_unexpected_http_status` |
  | `whoami` 200, body not a JSON object | `auth_failure_unknown` | `whoami_body_not_json_object` |
  | `whoami` 200, JSON object, `logged_in` missing or not a JSON boolean (including `"true"`, `1`, `null`) | `auth_failure_unknown` | `whoami_logged_in_not_boolean` |
  | `whoami` 200, `logged_in: false` | `auth_failure_confirmed` | `whoami_logged_in_false` |
  | `whoami` 200, `logged_in: true` | `auth_success` | `whoami_logged_in_true` |
  | `login` or `whoami` with a complete response that no row above describes | `auth_failure_unknown` | `unrecognized_auth_outcome` (catch-all) |
  | `whoami` 200 whose body could not be read or decoded (`response_body_status` `read_error` or `decode_error`) | no event (treated like a transport error: no complete response) | — |
  | gate refusal, register or database failure, internal client error, request status `unknown` | no event (not an authentication outcome) | — |
  | block after a confirmed failure | `auth_block_activated` | `confirmed_failure` |
  | block after the second consecutive unclear outcome | `auth_block_activated` | `second_consecutive_unknown_outcome` |
  | unblock command | `auth_block_cleared` | `administrator_unblock` |
  | transport error on `login` or `whoami` | no event (request row only) | — |

  [Approved, decision 85]. The classifier is one function that returns
  either an authentication outcome (event type and category) or "not
  an authentication outcome". The catch-all is its last branch for a
  complete response (headers and a completely read body, or a status
  that decides on its own); it is recorded as `auth_failure_unknown`
  and counts towards the series like every unclear outcome. Failures
  without a complete response or outside the authentication exchange
  never reach the classifier's catch-all, so they are never recorded as
  unknown authentication failures. The status is classified first: a
  401/403 or another non-200 status decides the outcome even when the
  body is unreadable.
* With `MATCH SIMPLE` (PostgreSQL's default) a composite FK with a NULL
  column is not checked, so `auth_block_cleared` without run and
  request is valid.
* The FK to `users` takes `FOR KEY SHARE` on the user row; updates of
  users (`last_login_at`, password) are no-key updates and do not
  conflict. Users have no delete path; `RESTRICT` keeps actors
  resolvable.
* `auth_block_activated` references the request whose outcome caused
  it (same transaction, section 8).
* SQLAlchemy: `ExternalApiAuthEvent`, ORM immutability events, no
  relationships besides viewonly ones.

### 3.6 `external_catalog_import_outcomes` [Approved: D9, D11; Proposal: DDL]

```sql
CREATE TABLE external_catalog_import_outcomes (
    id                       INTEGER PRIMARY KEY,
    external_data_source_id  INTEGER NOT NULL,
    import_run_id            INTEGER NOT NULL,
    external_api_request_id  INTEGER NOT NULL,
    import_kind              VARCHAR(20) NOT NULL,
    rule_set_version         SMALLINT NOT NULL,
    rule_1 VARCHAR(15) NOT NULL, rule_2 VARCHAR(15) NOT NULL,
    rule_3 VARCHAR(15) NOT NULL, rule_4 VARCHAR(15) NOT NULL,
    rule_5 VARCHAR(15) NOT NULL, rule_6 VARCHAR(15) NOT NULL,
    rule_7 VARCHAR(15) NOT NULL, rule_8 VARCHAR(15) NOT NULL,
    outcome_case             SMALLINT NOT NULL,
    baseline_status          VARCHAR(15) NOT NULL,
    records_received         INTEGER,
    records_validated        INTEGER,
    records_rejected         INTEGER,
    metadata_total           BIGINT,
    metadata_returned_rows   BIGINT,
    metadata_limit           BIGINT,
    metadata_limit_offset    BIGINT,
    data_length              INTEGER,
    extra_metadata_keys      JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    -- one outcome per request [Approved, §6.1 A.6]
    CONSTRAINT uq_external_catalog_import_outcomes_request UNIQUE (external_api_request_id),
    CONSTRAINT fk_external_catalog_import_outcomes_import_run_source
        FOREIGN KEY (import_run_id, external_data_source_id)
        REFERENCES import_runs (id, external_data_source_id) ON DELETE RESTRICT,
    CONSTRAINT fk_external_catalog_import_outcomes_request_run
        FOREIGN KEY (external_api_request_id, import_run_id)
        REFERENCES external_api_requests (id, import_run_id) ON DELETE RESTRICT,

    CONSTRAINT ck_external_catalog_import_outcomes_kind
        CHECK (import_kind IN ('first_baseline','control')),
    CONSTRAINT ck_external_catalog_import_outcomes_rule_set_version
        CHECK (rule_set_version >= 1),
    CONSTRAINT ck_external_catalog_import_outcomes_rule_values CHECK (
        rule_1 IN ('passed','failed','not_evaluated') AND rule_2 IN ('passed','failed','not_evaluated')
        AND rule_3 IN ('passed','failed','not_evaluated') AND rule_4 IN ('passed','failed','not_evaluated')
        AND rule_5 IN ('passed','failed','not_evaluated') AND rule_6 IN ('passed','failed','not_evaluated')
        AND rule_7 IN ('passed','failed','not_evaluated') AND rule_8 IN ('passed','failed','not_evaluated')),
    CONSTRAINT ck_external_catalog_import_outcomes_baseline CHECK (
        (baseline_status = 'validated' AND outcome_case = 4
         AND rule_1 = 'passed' AND rule_2 = 'passed' AND rule_3 = 'passed' AND rule_4 = 'passed'
         AND rule_5 = 'passed' AND rule_6 = 'passed' AND rule_7 = 'passed' AND rule_8 = 'passed')
     OR (baseline_status = 'not_validated' AND outcome_case IN (1,2,3))),
    CONSTRAINT ck_external_catalog_import_outcomes_case_1 CHECK (
        outcome_case <> 1 OR (
            (rule_1 = 'failed' OR rule_2 = 'failed')
            AND rule_3 = 'not_evaluated' AND rule_4 = 'not_evaluated'
            AND rule_5 = 'not_evaluated' AND rule_6 = 'not_evaluated'
            AND rule_7 = 'not_evaluated' AND rule_8 = 'not_evaluated'
            AND records_received IS NULL AND records_validated IS NULL
            AND records_rejected IS NULL AND data_length IS NULL)),
    CONSTRAINT ck_external_catalog_import_outcomes_case_2 CHECK (
        outcome_case <> 2 OR (
            rule_1 = 'passed' AND rule_2 = 'passed'
            AND 'failed' IN (rule_3, rule_4, rule_5, rule_6)
            AND rule_7 = 'passed' AND rule_8 = 'passed')),
    CONSTRAINT ck_external_catalog_import_outcomes_case_3 CHECK (
        outcome_case <> 3 OR (
            rule_1 = 'passed' AND rule_2 = 'passed'
            AND (rule_7 = 'failed' OR rule_8 = 'failed'))),
    CONSTRAINT ck_external_catalog_import_outcomes_rule_dependencies CHECK (
        (rule_1 <> 'failed' OR rule_2 = 'not_evaluated')
        AND (rule_3 <> 'failed' OR (rule_4 = 'not_evaluated'
             AND rule_5 = 'not_evaluated' AND rule_6 = 'not_evaluated'))),
    CONSTRAINT ck_external_catalog_import_outcomes_counts CHECK (
        outcome_case = 1 OR (
            records_received IS NOT NULL AND records_validated IS NOT NULL
            AND records_rejected IS NOT NULL AND data_length IS NOT NULL
            AND records_received >= 0 AND records_validated >= 0 AND records_rejected >= 0
            AND records_validated + records_rejected = records_received
            AND records_received = data_length)),
    CONSTRAINT ck_external_catalog_import_outcomes_metadata_non_negative CHECK (
        (metadata_total IS NULL OR metadata_total >= 0)
        AND (metadata_returned_rows IS NULL OR metadata_returned_rows >= 0)
        AND (metadata_limit IS NULL OR metadata_limit >= 0)
        AND (metadata_limit_offset IS NULL OR metadata_limit_offset >= 0)),
    CONSTRAINT ck_external_catalog_import_outcomes_extra_keys_array
        CHECK (jsonb_typeof(extra_metadata_keys) = 'array')
);
CREATE INDEX ix_external_catalog_import_outcomes_validated
    ON external_catalog_import_outcomes (external_data_source_id, id)
    WHERE baseline_status = 'validated';
CREATE INDEX ix_external_catalog_import_outcomes_import_run_id
    ON external_catalog_import_outcomes (import_run_id);
-- append-only
CREATE TRIGGER trg_external_catalog_import_outcomes_immutable ...;    -- immutable_table_trigger_sql
CREATE TRIGGER trg_external_catalog_import_outcomes_no_truncate ...;

-- "validated only with a completed run, in the same transaction" [Approved, §6.1 A.6]
CREATE OR REPLACE FUNCTION external_catalog_import_outcomes_check_run()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    run_status     text;
    request_status text;
BEGIN
    SELECT status INTO run_status FROM import_runs WHERE id = NEW.import_run_id;
    SELECT status INTO request_status FROM external_api_requests
        WHERE id = NEW.external_api_request_id;
    IF request_status IS DISTINCT FROM 'completed' THEN
        RAISE EXCEPTION 'catalog import outcome % needs a completed request', NEW.id
            USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.baseline_status = 'validated'
        AND run_status NOT IN ('completed','completed_with_warnings') THEN
        RAISE EXCEPTION 'validated catalog import outcome % needs a completed run at commit', NEW.id
            USING ERRCODE = 'check_violation';
    END IF;
    IF NEW.baseline_status = 'not_validated' AND run_status <> 'failed' THEN
        RAISE EXCEPTION 'not validated catalog import outcome % needs a failed run at commit', NEW.id
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NULL;
END;
$$;
CREATE CONSTRAINT TRIGGER trg_external_catalog_import_outcomes_check_run
    AFTER INSERT ON external_catalog_import_outcomes
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION external_catalog_import_outcomes_check_run();
```

* `UNIQUE (external_api_request_id)` is the constraint that prevents a
  request from getting more than one outcome row [Approved principle].
* The FK pair (run, source) + (request, run) guarantees that the
  outcome, its run and its request belong together; the request's own
  FK guarantees that its run belongs to its source.
* The "not validated → failed run" check follows the approved outcome
  cases (cases 1–3 end `failed`, §6.1 A.5; covered by decision 23,
  O-20).
* Whether `request_type = 'satcat_full'` is checked in the database is
  left to the application: this table is generic (other catalog
  sources later) and must not hard-code a Space-Track type [Proposal].
* Rule dependencies: rules 4–6 use the metadata validated by rule 3;
  rules 3–8 are not evaluated in case 1 (approved example, §6.1 A.6).

### 3.7 `external_catalog_rejected_records` [Approved: D8, decision 64; Proposal: DDL]

```sql
CREATE TABLE external_catalog_rejected_records (
    id                       INTEGER PRIMARY KEY,
    external_data_source_id  INTEGER NOT NULL,
    import_run_id            INTEGER NOT NULL,
    external_api_request_id  INTEGER NOT NULL,
    row_position             INTEGER NOT NULL,
    norad_cat_id_raw         VARCHAR(50),
    rejection_category       VARCHAR(40) NOT NULL,
    description              TEXT NOT NULL,
    row_excerpt              JSONB NOT NULL,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_external_catalog_rejected_records_request_position
        UNIQUE (external_api_request_id, row_position),
    CONSTRAINT fk_external_catalog_rejected_records_import_run_source
        FOREIGN KEY (import_run_id, external_data_source_id)
        REFERENCES import_runs (id, external_data_source_id) ON DELETE RESTRICT,
    CONSTRAINT fk_external_catalog_rejected_records_request_run
        FOREIGN KEY (external_api_request_id, import_run_id)
        REFERENCES external_api_requests (id, import_run_id) ON DELETE RESTRICT,
    CONSTRAINT ck_external_catalog_rejected_records_position CHECK (row_position >= 0),
    CONSTRAINT ck_external_catalog_rejected_records_category CHECK (rejection_category IN (
        'missing_norad_cat_id','invalid_norad_cat_id','duplicate_norad_cat_id','row_not_object')),
    CONSTRAINT ck_external_catalog_rejected_records_description
        CHECK (trim(description) <> ''),
    CONSTRAINT ck_external_catalog_rejected_records_excerpt CHECK (
        jsonb_typeof(row_excerpt) = 'object'
        AND octet_length(row_excerpt::text) <= 8192)                 -- cap: implementation detail, O-15
);
CREATE INDEX ix_external_catalog_rejected_records_import_run_id
    ON external_catalog_rejected_records (import_run_id);
-- append-only: immutable_table_trigger_sql('external_catalog_rejected_records')
```

* For a row that is not a JSON object, the excerpt is an object such as
  `{"json_type": "array"}` [Proposal]; for an object row, its own
  fields with string values truncated (for example to 200 characters)
  until the cap is reached. Never the full response.
* `norad_cat_id_raw`: the value as found, converted to text and
  truncated to 50 characters; NULL when absent.
* Every occurrence of a duplicate NORAD ID is one row with category
  `duplicate_norad_cat_id` [Approved, decision 64].
* Used for full imports and deltas [Approved, §6.1 A.7].

### 3.8 What does not change [Approved, §12.1]

* `external_data_sources`: columns, keys, constraints, data and
  existing triggers unchanged. The only addition is the deferred
  constraint trigger of section 4 (decision 45).
* `import_runs`, `external_records`, payloads, observations: no DDL
  change (no new column, constraint, index or trigger). The CHECK
  `ck_import_runs_error_category` stays without `unknown_error`.
* Code changes to existing modules (not table changes) are listed in
  section 14.

---

## 4. Deferred constraint trigger for account scopes

### 4.1 Requirements [Approved, decisions 44, 45, 49, 50]

Link in `external_data_source_account_scopes`; `external_data_source_id`
is its primary key; `account_scope_id` required; link table immutable;
one deferred constraint trigger on `external_data_sources` (`AFTER
INSERT`, `DEFERRABLE INITIALLY DEFERRED`); source and link in one
transaction; existing sources migrated explicitly; no default scope;
the migration fails on any source without an explicit assignment.

### 4.2 Function and trigger [Proposal: exact code]

```sql
CREATE OR REPLACE FUNCTION external_data_sources_require_account_scope()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    -- A source inserted and removed again in the same transaction needs no link.
    IF EXISTS (SELECT 1 FROM external_data_sources WHERE id = NEW.id)
       AND NOT EXISTS (SELECT 1 FROM external_data_source_account_scopes
                       WHERE external_data_source_id = NEW.id) THEN
        RAISE EXCEPTION 'external data source % (%) has no account scope at commit',
            NEW.id, NEW.key
            USING ERRCODE = 'integrity_constraint_violation',
                  CONSTRAINT = 'trg_external_data_sources_require_account_scope';
    END IF;
    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER trg_external_data_sources_require_account_scope
    AFTER INSERT ON external_data_sources
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW
    EXECUTE FUNCTION external_data_sources_require_account_scope();
```

* SQLSTATE 23000 (`integrity_constraint_violation`) → SQLAlchemy
  `IntegrityError` [Proposal; O-21]. `CONSTRAINT =` names the trigger in
  the error, so callers can recognise it.
* The function only reads; it never writes. It has no `SECURITY
  DEFINER`.
* The second `EXISTS` uses the primary-key index of the link table.

### 4.3 Timing and transaction semantics

* **Queueing.** Each inserted source row queues one trigger event at the
  end of its `INSERT` statement; because the trigger is `INITIALLY
  DEFERRED`, the event is executed at `COMMIT` (or `PREPARE`), inside
  the committing transaction, and sees every row the transaction wrote,
  including link rows inserted later.
* **Failure.** If the function raises during `COMMIT`, the commit fails
  and the whole transaction is rolled back (PostgreSQL turns the failed
  `COMMIT` into a rollback). The source is never committed without its
  link.
* **Rollback.** A `ROLLBACK` discards the queued events: nothing is
  checked and nothing remains.
* **Savepoints.** An event queued inside a savepoint that is rolled
  back is discarded with it (`begin_nested()` in SQLAlchemy). A source
  inserted in a released savepoint is checked at commit like any other.
* **Explicit timing changes.** `SET CONSTRAINTS
  trg_external_data_sources_require_account_scope IMMEDIATE` (or `SET
  CONSTRAINTS ALL IMMEDIATE`) executes the pending events of the
  transaction at that moment and checks later inserts at the end of
  their statement. A pending source without a link then fails at the
  `SET CONSTRAINTS` statement; a source whose link already exists
  passes. With immediate timing, inserting a source before its link
  fails, so the creation path must not switch the timing [Approved
  nuance, §7.3]. `SET CONSTRAINTS ... DEFERRED` restores deferral for
  the rest of the transaction. No production code sets the timing
  [Proposal].
* **Updates.** The trigger fires on `INSERT` only. Changing a source's
  `id` is refused by the link FK (no `ON UPDATE CASCADE`); other updates
  (name, description, `is_active`) are irrelevant to the invariant.

### 4.4 Consequences of the cases asked for

| Case | Outcome |
| --- | --- |
| Several sources in one transaction, each with its link | one event per source row; every event finds its link at commit; commit succeeds |
| Several sources in one transaction, one without a link | the event of that source raises at commit; the **whole** transaction (all sources and links) is rolled back |
| Several changes in one transaction (insert source, update its name, insert link) | one event (from the insert); update fires nothing; passes at commit |
| Link missing at commit | commit fails with `IntegrityError` (23000, constraint name = trigger name); nothing committed |
| Invalid scope FK (link to a scope id that does not exist) | the link `INSERT` fails **immediately** with a FK violation (23503; the FK is not deferrable); the transaction is aborted; at rollback the queued source event is discarded |
| Link to a source id that does not exist | immediate FK violation (23503) |
| Second link for the same source | immediate primary-key violation (23505) |
| Rollback after inserting source and link | everything discarded, no check executed |
| `SET CONSTRAINTS ... IMMEDIATE` before the link exists | the check runs now and fails; transaction aborted |
| `SET CONSTRAINTS ... IMMEDIATE` after the link exists | the check runs now and passes |
| Source inserted and deleted again in the same transaction, no link | passes (the source no longer exists at commit) |
| Existing sources (before the migration) | no event (the trigger did not exist when they were inserted); covered by the migration's backfill and completeness check (section 11) |

### 4.5 SQLAlchemy integration [Proposal]

* The DDL is registered as `after_create` events of the **link table**
  (`ExternalDataSourceAccountScope.__table__`): first the function, then
  the `CREATE CONSTRAINT TRIGGER ... ON external_data_sources`. The link
  table is created after `external_data_sources` (FK dependency), so the
  referenced table exists. This keeps the trigger definition in the new
  module instead of the foundation model.
* `DROP_FUNCTIONS_SQL` gets the new functions (with `CASCADE`) for the
  test metadata drop.
* Insert order inside one flush: SQLAlchemy's unit of work orders the
  link after the source because of the FK; the service flushes
  explicitly anyway (section 4.6).
* A failed deferred check surfaces from `Session.commit()` as
  `sqlalchemy.exc.IntegrityError`, not from `flush()`. The service's
  `_flush` cannot convert it. Because the creation path looks up the
  scope before inserting anything (section 4.6), this error can only
  come from a programming error (a source inserted outside
  `create_data_source`). How callers report it is an implementation detail (O-13);
  proposal: `register_source_command` additionally catches
  `IntegrityError` at commit, rolls back and returns an error message,
  without retry.

### 4.6 Source creation with the required `account_scope_key` [Approved, decision 50; Proposal: code]

```python
def create_data_source(self, data: ExternalDataSourceCreate, *,
                       account_scope_key: str) -> ExternalDataSource:
    # 1. existing duplicate-key check (unchanged)
    # 2. scope lookup BEFORE any insert; no lock (the link FK takes KEY SHARE)
    scope_id = self.db.scalar(select(ExternalApiAccountScope.id)
                              .where(ExternalApiAccountScope.key == account_scope_key))
    if scope_id is None:
        raise ServiceValidationError(f"Unknown account scope '{account_scope_key}'")
    # 3. existing configuration validation, insert source, _flush (unchanged)
    # 4. insert link, _flush
    self.db.add(ExternalDataSourceAccountScope(
        external_data_source_id=source.id, account_scope_id=scope_id))
    _flush(self.db, "External data source account scope")
    return source
```

* `account_scope_key` is keyword-only and has no default: a call
  without it is a `TypeError`.
* The link insert's FK check takes `FOR KEY SHARE` on the scope row; if
  a gate currently holds that scope row `FOR UPDATE`, registration
  waits until the gate commits (milliseconds). No deadlock: the gate
  never waits for anything a registration holds.
* LL2: `config.py` gets a fixed mapping [Proposal for the location;
  approved content, decision 48]:

  ```python
  ACCOUNT_SCOPE_KEYS: dict[str, str] = {
      PRODUCTION_SOURCE_KEY: "launch_library_2_production",
      DEVELOPMENT_SOURCE_KEY: "launch_library_2_development",
      DEVELOPMENT_HISTORICAL_SOURCE_KEY: "launch_library_2_development",
  }
  ```

  `register_source_command` passes `ACCOUNT_SCOPE_KEYS[source_key]`; its
  arguments, checks and results stay as they are. A key without a
  mapping cannot occur (the command refuses unknown keys already), and
  an import-time assertion checks that the mapping covers `SOURCE_KEYS`.
* Space-Track registration passes `"spacetrack"`.
* Tests: the `pg` fixture (or a helper in `ingestion_support.py`)
  inserts the three production scopes plus a scope `test_scope`; the
  generic tests pass `account_scope_key="test_scope"`.

### 4.7 PostgreSQL tests for the trigger

See section 12.1, tests PG-T1 … PG-T10.

---

## 5. Request registration and request gate

### 5.1 Components [Proposal]

New package `backend/app/ingestion/requests/`:

| Module | Content |
| --- | --- |
| `vocabulary.py` | statuses, counting statuses, error categories, retry reasons, `COUNTING_PREDICATE_SQL` (reuses the existing `COUNTING_PREDICATE` of `backend/app/models/external_api.py`, WP2 [Existing], instead of a second definition) |
| `policy.py` | [Approved scope, D28, decision 109; contract D29, decisions 112 and 116] the generic, source-specific `RequestPolicy` contract and the scope-wide `ScopeRequestPolicy` with its in-code registry, both specified in **5.1.1** (the one place for the hooks, their result and their order); the concrete `LL2RequestPolicy` and the `ScopeRequestPolicy` entries of the two LL2 scopes (WP4). Not in WP4: the concrete `SpaceTrackRequestPolicy` (WP8, section 10.1), the `ScopeRequestPolicy` entry of `spacetrack` (WP8) and the authentication content of `extra_refusal` (authentication block, one login per run; WP7, section 8.3) |
| `decision.py` | pure function `decide(now, request, policy, facts) -> GateDecision` (no database access; facts are the rows read by the gate) |
| `register.py` | `RequestRegister`: `plan`, `gate`, `finish_completed`, `finish_transport_error`, `finish_unknown`, `mark_not_sent`; owns one dedicated session. [Approved, D32, decision 129; WP5] `mark_not_sent`, `finish_completed` and `finish_transport_error` refuse a caller-supplied category `interrupted` before any database access with `RequestParameterInvalid`; the register stays reliable |
| `recovery.py` | stale-run request recovery and backstop (section 7; WP5). [Approved, D32, decisions 122–129] the **only** authorised writer of `error_category = 'interrupted'` on request rows (decision 129): the account-scope lock and the request updates of the per-run recovery transaction (7.1), the per-scope backstop (7.2), the set `timed_out_scopes` of one invocation (decision 124) and the test step hooks `recovery:after_candidates`, `recovery:after_scope_lock`, `recovery:after_run_lock`, `recovery:before_commit`, `backstop:after_scope_lock`, `backstop:before_commit` [Proposal: hook names; `backstop:after_scope_lock` added in the WP5 implementation; default `None`, no effect outside tests]; writes with Core statements, never through `RequestRegister` methods |
| `errors.py` | the error classes of **5.1.2**: `RequestGateRefused` (with a reason code), `RequestRegisterUnavailable` with its subclasses `RequestRegisterLockTimeout` (SQLSTATE `55P03`) [Approved, D28, decision 97] and `RequestRegisterInvariantError` [Approved, D29, decision 113], `RequestRegisterConfigurationError` [Approved, D29, decision 114], and `RequestParameterError` with `RequestParameterNotAllowed`, `RequestParameterInvalid` and `SensitiveRequestParameter` [Approved, D29, decision 114] |
| `liveness.py` | `stale_run_predicate(now, stale_after)`: the one SQL expression for "run is stale" (section 6.5). [Approved, D28, decision 108] introduced in WP4 as a pure SQLAlchemy helper and used there by the gate only; `fail-stale` reuses it in WP5. [Approved, D32, decision 122] in WP5 it is used by the gate, by the stale re-check of recovery (evaluated in SQL against the locked run row, with the `now` read after both locks) and, through one shared query builder, by the recovery candidate query and `find_stale_import_runs` |

The register is bound to one run: `RequestRegister(session_factory,
source_id, import_run_id, policy)`. It resolves the account scope once
(link row, no lock; links are immutable) and opens **its own session**
from the session factory, separate from the importer's session
[Approved: separate transactions, §7.1 step 2]. Every operation runs in
its own short transaction (`with session.begin():`). A run therefore
uses two database connections. The register receives the stale
threshold from the central setting (section 6.5); it has no default of
its own. Every register transaction first sets the transaction-local
lock timeout from the setting `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`
[Approved, D28, decision 97; statement and validation: 6.11.2]:

```sql
SELECT set_config('lock_timeout', :lock_timeout_ms, true);  -- true: local to this transaction
```

`:lock_timeout_ms` is the setting converted to whole milliseconds and
passed as text (for example `'10000'`). PostgreSQL does not accept a
bind parameter in `SET` / `SET LOCAL`, and psycopg 3 binds parameters on
the server, so the form `SET LOCAL lock_timeout = :param` is not usable;
`set_config(..., true)` has the same effect as `SET LOCAL` [documented
PostgreSQL behaviour; proven by RG-5, 12.2.2].

When the register is created it resolves the account scope and looks up
the scope's `ScopeRequestPolicy` in the registry of 5.1.1; an unknown
scope or a scope without an entry raises
`RequestRegisterConfigurationError` before anything is written
[Approved, D29, decision 116].

#### 5.1.1 Policy contract, hook results and order [Approved, D29, decisions 112 and 116; D28, decisions 109 and 111; signatures Proposal]

This subsection is the one place where the hooks, their result and their
order are specified; 5.3, 8.3, 10.1 and the design document refer to it.

**Source policy `RequestPolicy`** (one per source kind; LL2 in WP4,
Space-Track in WP8):

| Member | Purpose | Neutral behaviour (source does not use it) |
| --- | --- | --- |
| `request_class_for(type)` | the request class of a request type | — (required) |
| `validate_parameters(type, params)` | allowlist of keys and value formats per type (5.5); raises the parameter errors of 5.1.2 | — (required) |
| `extra_refusal(db, request, now)` | source-specific refusals that need to read the register (Space-Track: authentication block, one login per run; WP7) | allowed |
| `schedule_allows(class, now)` | schedule windows (Space-Track SATCAT: not before 17:00 UTC; WP8) | allowed |
| `class_slot(class, now)` | the slot key of a class with a "once per slot" rule (Space-Track SATCAT: the UTC day; WP8), or none | no slot |

**Hook result** [Approved, decision 112]. Each of the three checks is
delivered to the decision function as a structured result with at least:
`outcome` (`allowed` or `refused`), a stable `reason` code, and an
`error_category` from the request error categories
(`EXTERNAL_API_REQUEST_ERROR_CATEGORIES`, `backend/app/models/external_api.py`
[Existing]); for an allowed result `reason` and `error_category` are
empty. Categories [Approved, decision 112]:

| Refusal | `reason` | `error_category` |
| --- | --- | --- |
| authentication block (WP7) | `auth_blocked` | `authentication` |
| second login of a run (WP7) | `login_already_attempted` | `authentication` |
| outside the schedule window | `schedule` | `rate_limit` |
| class slot already taken | `class_slot` | `rate_limit` |
| configuration problem found by a hook (for example a request class the policy does not know) | `configuration` | `configuration` |

**Hook `configuration` refusal versus a missing policy** [Approved, D30,
decision 119]. Two different situations:

1. an **existing** policy hook deliberately returns `refused /
   configuration / configuration`: an ordinary gate refusal; the request
   row becomes `not_sent` with `error_category = 'configuration'`, the
   gate commits and raises `RequestGateRefused("configuration")`;
2. **no** policy exists for the scope, or the account scope is unknown:
   `RequestRegisterConfigurationError` (5.1.2), raised when the register
   is created, before any gate transaction and before anything is
   written; it is **not** a gate refusal and writes no `not_sent`.

Neither situation can lead to HTTP: (1) commits `not_sent`, (2) never
reaches a gate.

**Who runs the hooks** [Approved, decision 112]. The register runs the
hooks inside the gate transaction, after the scope lock and after
reading `now`. The hooks **only read**: they make no database change (no
`INSERT`, `UPDATE`, `DELETE`, no explicit lock); a hook that writes is a
programming error. The database does not enforce this [Proposal:
read-only is checked by code review; RG-13 (12.2.2) tests when and with
which arguments the register calls the hooks]. For
`class_slot` the policy returns only the slot key; the register reads
under the scope lock whether a counting row with the same `(scope,
class, slot)` exists and forms the result `refused / class_slot /
rate_limit` or `allowed` (with the slot key to store). The pure function
`decide()` receives all results as data and performs no database action.

**Order** [Approved, decisions 111 and 112]: the first applicable check
decides, a refusal always takes precedence over a deferral:

1. own request still `planned`;
2. own `ImportRun` `running`, else `import_run_not_running`;
3. no unresolved request in the scope, else `unresolved_request` (D13);
4. hard refusals of the source policy, in this order:
   (a) `extra_refusal`, (b) `schedule_allows`, (c) `class_slot`;
5. account-wide windows of the scope's `ScopeRequestPolicy`: `DEFER`.

**Run classification** [Existing, checked 2026-12-22]: `authentication`,
`rate_limit` and `configuration` are categories of both the request rows
and `import_runs` (`IMPORT_RUN_ERROR_CATEGORIES`,
`backend/app/models/ingestion.py`), so the refusal categories do not
introduce a category that a run could not carry. How a refused request
becomes a run outcome stays per source: LL2 9.6 (D13 → `rate_limit`;
own run → `internal_error`); Space-Track WP7/WP8.

**Scope-wide `ScopeRequestPolicy`** [Approved, D28, decision 111; D29,
decision 116]: the account windows `(w, N)` and the request classes that
do not count towards them, defined **once per account scope** in an
explicit **in-code registry** keyed by the scope key (not in the database:
3.2; not in a source policy). Configuration conditions: every window has
`N ≥ 1` and `w > 0`; a scope may have no windows. An unknown scope or a
scope without a registry entry fails closed with
`RequestRegisterConfigurationError` (category `configuration`). Entries:
the two LL2 scopes (no windows; `ll2_throttle_status` does not count;
decision 58) in WP4; `spacetrack` (20 per 60 s, 200 per 3,600 s over
all its classes) in WP8.

#### 5.1.2 Error classes and run classification [Approved, D29, decisions 113–115; D30, decisions 117–120; D28, decision 97]

| Class | Derives from | Raised when | Run category (importer, WP6/WP8) |
| --- | --- | --- | --- |
| `RequestGateRefused(reason)` | — | the gate refused and committed `not_sent` | per source (9.6) |
| `RequestRegisterUnavailable` | `Exception` | a register transaction failed or its commit outcome is uncertain; the register is unreliable afterwards (5.2.1, rule 5) | `database_error` (9.6, `LL2RequestRegisterError`) |
| `RequestRegisterLockTimeout` | `RequestRegisterUnavailable` | `55P03` (decision 97) | `database_error`, summary `account_scope_lock_timeout` (6.11.2) |
| `RequestRegisterInvariantError` | `RequestRegisterUnavailable` (kept, so the register stops fail-closed, 5.2.1 rule 5) | a state the design says cannot occur: an invalid programmatic status transition (5.2.1, rule 7); a unique violation (23505) of `uq_external_api_requests_retry_of` in `plan`, which the lock protocol of 5.4.1 excludes [Approved, D31, decision 121b] | **`internal_error`** [Approved, D30, decision 117], summary `register_invariant_violation`; classified **before** the general mapping of `RequestRegisterUnavailable` |
| `RequestRegisterConfigurationError` | `Exception`, **outside** the `RequestRegisterUnavailable` hierarchy [Approved, D30, decision 119]: a missing policy or unknown scope is a configuration error, not a failed database operation | unknown account scope, no `ScopeRequestPolicy` entry, a window with `N < 1` or `w ≤ 0` | `configuration` (decisions 114, 119) |
| `RequestParameterError` | `Exception`, **not** `ValueError` [Approved, D30, decision 118] | common base of the three below | `internal_error` (decision 114) |
| `RequestParameterNotAllowed` | `RequestParameterError` | unknown request type, or a key outside the allowlist | `internal_error` |
| `RequestParameterInvalid` | `RequestParameterError` | a value outside the allowed format; a retry that violates one of the rules R1–R6 (5.4.1) [Approved, D31, decision 121]; a caller-supplied `error_category = 'interrupted'` in `mark_not_sent`, `finish_completed` or `finish_transport_error`, checked before any database access [Approved, D32, decision 129; WP5] | `internal_error` |
| `SensitiveRequestParameter` | `RequestParameterError` | `find_sensitive_keys` or `find_sensitive_values` returns a path | `internal_error` |

* **Not `ServiceValidationError`** [Approved, decision 114]. None of these
  classes derives from `ServiceValidationError`. Reason [Existing]: that
  class is a `ValueError` mapped to HTTP 422 (`backend/app/services/errors.py`),
  and the LL2 importer catches it as a **record** failure
  (`importer.py`, `_register_launch`). A parameter error must end the run
  with `internal_error` and is never counted as a record failure. The
  base `Exception` instead of `ValueError` [Approved, D30, decision 118]
  keeps the existing broad `except ValueError` blocks of the importer
  from catching it as a record failure (tested by RG-12).
* **Safe messages** [Approved, decision 114]: messages and logs of the
  parameter errors name the request type and the **paths** of the
  offending keys or values only, never a value (as
  `validate_non_sensitive_mapping` in `backend/app/schemas/ingestion.py`
  does today [Existing]); every summary written to a row or a run passes
  `redact_sensitive_text`.
* **Redaction failure** [Approved, D30, decision 120]: when the
  redaction of an error summary fails (for a request row, a run row, a
  report or a log line), the original error text is **never** stored or
  logged. Only the fixed, safe fallback **`error_summary_redaction_failed`**
  is used: no exception message, no exception arguments, no field values,
  no traceback, and no second attempt to store the original text in
  another form. The log line for it contains only that fixed text and
  the non-sensitive identifiers (request id, run id); it is written
  without exception information (no `logger.exception`, no `exc_info`).
  If even the record with the fallback cannot be written, the write
  failure is handled like any other register or run write failure: for
  a register write `RequestRegisterUnavailable` with the uncertain
  outcome of 5.2.1 (no second attempt; the row stays `planned` or
  `sending` and is recovered by WP5); for a run write the run stays
  `running` and `fail-stale` fails it later (6.11.3, L7). In no case is
  anything unredacted written as a way out.
* **Where the run category is set**: by the importer (LL2: WP6; SATCAT:
  WP8). The existing `_classify_failure` of the LL2 importer maps an
  unknown exception to `internal_error` and re-raises [Existing]; WP6
  adds the mappings for the register classes above, in this order
  [Approved, D30, decision 117]: `RequestRegisterInvariantError` →
  `internal_error` **before** the general `RequestRegisterUnavailable`
  (including `RequestRegisterLockTimeout`) → `database_error`;
  `RequestRegisterConfigurationError` → `configuration`;
  `RequestParameterError` → `internal_error`. WP4 only raises the
  classes.
* **Run classification and register safety are separate** [Approved,
  D30, decision 117]: the class hierarchy decides the register's safety
  behaviour (every `RequestRegisterUnavailable`, including the invariant
  error, makes the register unreliable, 5.2.1 rule 5); the importer's
  mapping decides the run category. An invariant error therefore stops
  the register like any `RequestRegisterUnavailable` and still ends the
  run with `internal_error`.
* A parameter or configuration error is raised **before anything is
  written** and does not make the register unreliable; the run ends
  anyway with the category above. A retry violation (R1, R2, R4, R5,
  R6 of 5.4.1) is found inside the planning transaction after reading
  the previous row; the transaction is rolled back before the insert
  (an ordinary, known rollback, 5.2.1), so nothing is written and the
  register stays usable [Approved, D31, decision 121].
* **Reserved category `interrupted`** [Approved, D32, decision 129;
  implemented in WP5]: `error_category = 'interrupted'` on a request row
  is written only by stale-run recovery and the backstop
  (`requests/recovery.py`, 7.1, 7.2). `mark_not_sent`, `finish_completed`
  and `finish_transport_error` refuse it as a caller value **before any
  database access** with `RequestParameterInvalid` (message: the
  operation and the refused category only); nothing is written and the
  register stays usable (decisions 114, 115). `finish_unknown` is not
  changed (fixed category `unknown_error`). This makes the proven
  recovery of rule 7 (5.2.1; D29, decision 113) unambiguous; decision
  113 itself is unchanged. No general validation of the other categories
  is added by this decision.
* **No translation of database errors into parameter errors** [Approved,
  D31, decision 121b]: only the checks of 5.4.1 raise
  `RequestParameterInvalid`. A database error during planning keeps the
  fail-closed mapping: 23505 on `uq_external_api_requests_retry_of` →
  `RequestRegisterInvariantError`; any other `IntegrityError`, including
  an unexpected 23503 (retry foreign key) or 23514 (insert guard), and
  every other database error → `RequestRegisterUnavailable` (`55P03` →
  `RequestRegisterLockTimeout`). In all these cases the register is
  unreliable afterwards (5.2.1, rule 5). The run classification of WP6
  is unchanged (decisions 114, 117).

### 5.2 Transitions

| Transition | Transaction | Locks taken | Timestamps set | Immutable afterwards | Counts for limits | On exception / crash |
| --- | --- | --- | --- | --- | --- | --- |
| (insert) → `planned` | `plan`: one `INSERT`, commit; for a retry the validation of 5.4.1 in the same transaction before the insert | `FOR KEY SHARE` on the run row, the link row and (retry) the previous request row, from the FK checks; no explicit lock for a first attempt; for a retry additionally an explicit `FOR NO KEY UPDATE` on the previous request row (L-prev), taken after the first, unlocked read and before the follow-up check [Approved, D31, decision 121a] | `planned_at = clock_timestamp()` (insert trigger) | identity columns (source, run, scope, class, type, parameters, `planned_at`, retry pair) | no | insert fails → nothing registered → the client sends nothing (`RequestRegisterUnavailable`). Commit fails or its outcome is unknown → the row may or may not exist; nothing is sent; a row that does exist stays `planned` and is recovered to `not_sent` (5.2.1). Crash after commit → row stays `planned`, recovered to `not_sent` (section 7). `plan` does not check the run status (D28, decision 99) |
| `planned` → `sending` | `gate` (5.3), commit | scope row `FOR UPDATE`; own request row (`UPDATE`, no-key) | `sending_started_at = now` read with `clock_timestamp()` after the scope lock; `class_slot` where the class has slots | `sending_started_at`, `class_slot` | **yes** from now on | error before commit → rollback, row stays `planned`, nothing sent. Commit fails or its outcome is unknown → nothing is sent (D28, decision 110); the row may be `planned` or `sending`; a `sending` row counts conservatively and is recovered to `unknown` once the run has ended or is stale (5.2.1). Crash after commit before or during HTTP → row stays `sending` → unresolved once the run is stale or ended → recovered to `unknown` |
| `planned` → `not_sent` | the refusing `gate` transaction, or `mark_not_sent`, or recovery | scope row `FOR UPDATE`; request row | `finished_at = clock_timestamp()`; `error_category`: `rate_limit` for a refusal because of an unresolved request or a window (D13), `authentication` for an auth block or a second login, `internal_error` with summary prefix `import_run_not_running` when the own run is no longer `running` [Approved, decision 74], `interrupted` for recovery only (reserved, D32 decision 129; `mark_not_sent` refuses it as a caller value); recovery summary `Recovered by fail-stale: import run {id} was stale` (stale path) or `Recovered by the backstop: import run {id} had already ended` (backstop) [Approved, D32, decision 126] | everything (final) | no | rollback → stays `planned` |
| `sending` → `completed` | `finish_completed`, commit, as soon as response headers were received (decision 82) | scope row `FOR UPDATE` (Proposal O-25); request row | `finished_at = clock_timestamp()`; `http_status`; `response_body_status` (`complete`, `read_error`, `decode_error`); optional `error_category` (`network` for `read_error`, `parse_error` for `decode_error`), `error_summary` (redacted, exception type), `records_received` (only with a complete body) | everything (final) | yes | failure to write or to commit → the outcome is **uncertain**: the row is either still `sending` or already final (a failed commit does not prove that the change was not stored); no second finish attempt (D28, decision 100); a row left in `sending` is unresolved after the run ends or stalls and the backstop of WP5 makes it `unknown`; the client raises `RequestRegisterUnavailable` after the HTTP result is known (section 9.4) |
| `sending` → `transport_error` | `finish_transport_error`, commit, only when no response headers were received | as above | `finished_at`; `possibly_delivered` (true unless non-delivery is proven for that exception type, decision 72); `error_category = 'network'`; redacted summary | everything (final) | only if `possibly_delivered` | as above |
| `sending` → `unknown` | `finish_unknown` by the client for an error it cannot classify [Approved, decision 71], or recovery (section 7) | client: scope row `FOR UPDATE`, request row; recovery: scope row, then the run (stale path) | `finished_at`; client: `error_category = 'unknown_error'`, summary with the exception type only; recovery: `error_category = 'interrupted'` (reserved for recovery, D32 decision 129), summary naming the recovery path: `Recovered by fail-stale: import run {id} was stale` or `Recovered by the backstop: import run {id} had already ended` [Approved, D32, decision 126] | everything (final) | yes | rollback → unchanged; a client row left in `sending` is recovered |

Every update statement names its expected old status
(`UPDATE ... WHERE id = :id AND status = :expected`) and checks the row
count. A zero-row update is handled by re-reading the row in the same
transaction and classifying it as an expected interruption (a proven
recovery) or an invariant violation [Approved, D29, decision 113; rule 7
of 5.2.1]. A gate that changes no row never permits HTTP (decision
110). *History:* the earlier proposal ("log a warning for a
finalisation, raise for a gate") is replaced by rule 7; O-37 is
closed.

#### 5.2.1 Failure semantics: fail closed, no automatic retries [Approved, D28, decisions 97–100 and 110; D29, decisions 113–115; mechanisms Proposal where marked]

**Principle.** HTTP is sent only after a gate call that returned
`ALLOW` without an exception **and** whose commit of `planned →
sending` is confirmed. Whenever it is not established with certainty
that a registration (`plan`) or the gate transaction was completed and
committed successfully, no HTTP request is sent (decisions 94, 110).

**Categories** (decision 110 requires them to be kept apart):

| Category | Examples | Outcome |
| --- | --- | --- |
| parameter error (a programming error of the caller, 5.5) | unknown request type or key, invalid value, sensitive key or value found | raised before anything is written; nothing sent; `RequestParameterNotAllowed`, `RequestParameterInvalid`, `SensitiveRequestParameter` (5.1.2, decision 114); run `internal_error`; never a record failure; the register stays reliable |
| configuration error | unknown account scope, no `ScopeRequestPolicy` entry, invalid window | raised before anything is written; `RequestRegisterConfigurationError` (outside the `RequestRegisterUnavailable` hierarchy), run `configuration` (decisions 114, 116, 119); not a gate refusal. A hook that returns `configuration` is a gate refusal instead (5.1.1) |
| explicit gate outcome | `REFUSE(reason)` (row `not_sent`, committed), `DEFER(until)` (no write) | not an error of the register; `RequestGateRefused` or a returned `DEFER` |
| known concurrency conflict | a row already finalised by recovery; the class-slot unique violation of 5.3; a second follow-up of the same attempt (23505) | handled as specified (5.3, 3.4); zero-row updates by rule 7 |
| invariant violation | a state the design says cannot occur (rule 7) | `RequestRegisterInvariantError`, a subclass of `RequestRegisterUnavailable` (decision 113); register unreliable; run `internal_error` (decision 117) |
| lock timeout | `55P03` on any lock of a register transaction | `RequestRegisterLockTimeout` (decision 97) |
| unexpected database error | any other `DBAPIError`, an unexpected `IntegrityError` | `RequestRegisterUnavailable` |
| uncertain commit outcome | the `COMMIT` itself fails, for example because the connection breaks | `RequestRegisterUnavailable`; treated as "may have been stored" |

An **invariant violation** (a state that the design says cannot occur,
for example a gate update that changes no row although the gate read
its own row as `planned` under the scope lock) is distinguished from an
**expected interruption** (lock timeout, lost connection, a row already
recovered by `fail-stale`). Both fail closed; the distinction is made in
the exception class (`RequestRegisterInvariantError`) and the summary,
so that an invariant violation is reported as a defect. The mapping per
case is rule 7 (decision 113).

**Rules:**

1. **Lock timeout** (decision 97). `SET LOCAL lock_timeout` applies per
   lock acquisition, not as a deadline of the whole transaction
   (6.11.2). A timeout raises `RequestRegisterLockTimeout`, a subclass of
   `RequestRegisterUnavailable`. There is no automatic retry of the
   gate or of any other register transaction. How the importer handles
   it (run outcome, summary) is decided in WP6; the proposal is in
   6.11.2.
2. **`DEFER` is not a retry** (decision 98). `DEFER(until)` is a regular
   gate outcome: the caller waits until `until`, then calls the gate
   again for the **same** `planned` row, which re-evaluates the current
   state; no new row is planned and no `retry_of_request_id` is set. An
   automatic retry after a database error, a lock timeout or any other
   failure is not allowed.
3. **Own run** (decision 99). Only the gate checks that the own
   `ImportRun` is `running` (5.3; reason `import_run_not_running`,
   decision 74). `plan` does not check it; a `planned` row of a run that
   has already ended is refused at its gate or recovered to `not_sent`.
4. **No second finish attempt** (decision 100). If `finish_completed`,
   `finish_transport_error` or `finish_unknown` fails, the register
   does not try again. The outcome is uncertain: a failed
   commit does not prove that the change was not stored. A row that is
   still `sending` counts conservatively, is unresolved once its run
   has ended or become stale, and is recovered to `unknown` by the
   backstop or stale-run recovery of WP5 (sections 7.1, 7.2). Decision
   100 names the finish operations only; a failed `mark_not_sent`
   (a row that never reached `sending`) falls under rule 5.
5. **Safe stop after `RequestRegisterUnavailable`** (decisions 110,
   115). After `RequestRegisterUnavailable` (including its subclasses
   `RequestRegisterLockTimeout` and `RequestRegisterInvariantError`) the
   register is treated as **unreliable and is not used again**: no
   further request of that run is planned, gated, finalised or sent;
   the importer ends the run (section 9.6). Mechanism [Approved,
   decision 115]: the register marks itself unreliable, closes its
   session and refuses every further `plan`, `gate`, `finish_*` and
   `mark_not_sent` call with `RequestRegisterUnavailable`, without a
   database access. A parameter or configuration error (5.1.2) does not
   make the register unreliable, because nothing was attempted against
   the database. *Note:* a gate with a committed `sending` is always
   followed by exactly one finish attempt (rule 4), and a failure of that
   finish is the last register action of the run.
6. **Session state.** These rules do not depend on the session becoming
   unusable. In SQLAlchemy, leaving `with session.begin():` with an
   exception rolls the transaction back, after which the session can
   in principle be used again; when the DBAPI connection was lost,
   SQLAlchemy invalidates that connection and a later use of the session
   obtains a new one from the pool. A rollback restores usability, not
   certainty: it does not tell whether an earlier `COMMIT` reached the
   database. Rule 5 therefore forbids further register actions of the
   run regardless of whether the session itself could still be used.
   An ordinary, known rollback does not make a session unusable
   (decision 115).
7. **Zero-row updates** (decision 113). Every status update checks its
   row count. Before the update the gate reads its own row under the
   scope lock (check 1 of 5.3). Every writer of a request status (gate,
   `finish_*`, `mark_not_sent`, stale-run recovery, backstop) holds the
   scope lock, so after that read only an invariant violation can change
   the row. On zero rows, and when check 1 finds the own row not
   `planned`, the register re-reads the row in the same transaction. A
   **proven recovery** is a row that stale-run recovery or the backstop
   finalised: status `not_sent` (from `planned`) or `unknown` (from
   `sending`) with `error_category = 'interrupted'` (7.1, 7.2).
   *Addition (D32, decision 129, WP5):* `interrupted` is reserved for
   stale-run recovery and the backstop; the register's own methods refuse
   it as a caller value (5.1.2), so only those two paths can produce a
   proven recovery. The definition of decision 113 is unchanged.

   | Operation | Row found | Kind | Result |
   | --- | --- | --- | --- |
   | gate (check 1, before any update) | `not_sent` or `unknown` with `interrupted` | expected interruption | no write, no HTTP; `RequestRegisterUnavailable`, summary `request_already_recovered`; safe stop (rule 5) |
   | gate (check 1) | `sending`, `completed`, `transport_error`, `not_sent` or `unknown` without `interrupted`; row missing | invariant violation | `RequestRegisterInvariantError`; no HTTP |
   | gate `UPDATE` (to `sending` or `not_sent`) changes 0 rows after check 1 read `planned` | any | invariant violation (cannot occur under the scope lock) | `RequestRegisterInvariantError`; no HTTP |
   | `finish_*` changes 0 rows | `unknown` with `interrupted` | expected interruption (recovery overtook the finish) | log a warning and return normally; no second finish attempt (rule 4); the row keeps counting conservatively |
   | `finish_*` changes 0 rows | `planned` (finish without a committed gate); `completed`, `transport_error`, `not_sent` or `unknown` without `interrupted` (double finish or a writer outside the design); row missing | invariant violation | `RequestRegisterInvariantError` |
   | `mark_not_sent` changes 0 rows | `not_sent` with `interrupted` | expected interruption (same outcome already recorded) | log a warning and return normally (the principle of decision 113 applied to `mark_not_sent`) |
   | `mark_not_sent` changes 0 rows | any other status; row missing | invariant violation | `RequestRegisterInvariantError` |

   An **uncertain commit** is not a zero-row case: it stays
   `RequestRegisterUnavailable` and is never treated as a successful gate
   (decisions 110, 113).

**Four situations kept apart** (decisions 110, 113, 115):

| Situation | How it arises | Database state | Session | Register |
| --- | --- | --- | --- | --- |
| ordinary, known rollback | an error before `COMMIT` (lock timeout, refused statement, exception in the transaction) | known: unchanged | usable again after the rollback | unreliable when the error is `RequestRegisterUnavailable` or a subclass (rule 5); not after `RequestGateRefused`, `DEFER`, a parameter or a configuration error |
| uncertain commit | `COMMIT` fails or its outcome is unknown | unknown: may have been stored | may need a new connection | `RequestRegisterUnavailable`; unreliable; never `ALLOW` |
| invariant violation | rule 7 | known, but impossible by design | usable | `RequestRegisterInvariantError`; unreliable; reported as a defect |
| unreliable register | after an uncertain commit, an invariant violation or any other `RequestRegisterUnavailable` (including a lock timeout) | — | closed by the register | every further call refused without database access (rule 5) |

**Rows left open and how they are resolved:**

| Left behind | When | Resolved by |
| --- | --- | --- |
| `planned` | crash or uncertain commit after `plan`; gate lock timeout; gate failure | refused at a later gate of the same run, or recovered to `not_sent` (stale-run recovery or backstop, WP5) |
| `sending` | uncertain gate commit; crash after the gate; failed or uncertain finalisation | counts in the windows; unresolved once the run has ended or is stale (blocks the scope, D13); recovered to `unknown` by WP5; never resent (decision 61) |

Until WP5 is accepted there is no recovery of request rows (section
6.5); this is why the register gets no production caller before then
(decision 108, section 1).

### 5.3 The gate [Approved order, §7.1, D28 (decision 111) and D29 (decision 112); Proposal: SQL]

The SQL below is a design sketch, not existing code. "Step" refers to
the gate steps of design document §7.1 (transaction, lock, clock, …,
commit, send); "check" refers to the precedence of 5.1.1 and below.

```sql
BEGIN;                                                   -- §7.1 step 1
SELECT set_config('lock_timeout', :lock_timeout_ms, true);
  -- transaction-local; INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS in ms (decision 97, 5.1, 6.11.2)
-- §7.1 step 2: the account-scope lock
SELECT id FROM external_api_account_scopes WHERE id = :scope_id FOR UPDATE;
-- §7.1 step 3: the database clock, after the lock
SELECT clock_timestamp() AS now;
-- checks 1 and 2: own request and run (no extra lock: the scope lock serialises every writer of request status)
SELECT r.status, r.request_class, r.request_type, r.error_category, ir.status AS run_status
  FROM external_api_requests r JOIN import_runs ir ON ir.id = r.import_run_id
 WHERE r.id = :request_id;
-- check 3: unresolved requests in the scope (definition, section 6.5)
SELECT r.id FROM external_api_requests r JOIN import_runs ir ON ir.id = r.import_run_id
 WHERE r.account_scope_id = :scope_id AND r.status = 'sending'
   AND (ir.status <> 'running' OR ir.heartbeat_at IS NULL
        OR ir.heartbeat_at < :now - :stale_after)
 LIMIT 1;
-- check 4: hard refusals; the register runs the read-only hooks in the order
--          (a) extra_refusal, (b) schedule_allows, (c) class_slot (5.1.1; neutral for LL2);
--          for (c) it reads whether a counting row holds (scope, class, slot)
-- check 5: per account window (w, N) of the scope's ScopeRequestPolicy (none for the LL2 scopes in 3.5.3)
SELECT count(*) FROM external_api_requests
 WHERE account_scope_id = :scope_id
   AND (<counting predicate>)
   AND request_class <> ALL(:non_counting_classes)
   AND sending_started_at > :now - :window;          -- strict lower bound (decision 111)
-- only when count >= N: the (count - N + 1)-th oldest start of sending in that window
SELECT sending_started_at FROM external_api_requests
 WHERE <the same conditions>
 ORDER BY sending_started_at, id
 OFFSET :count - :limit LIMIT 1;                       -- until = this value + window
-- §7.1 step 6 (allowed):
UPDATE external_api_requests
   SET status = 'sending', sending_started_at = :now, class_slot = :slot
 WHERE id = :request_id AND status = 'planned';
-- or (final refusal):
UPDATE external_api_requests
   SET status = 'not_sent', finished_at = clock_timestamp(),
       error_category = :category, error_summary = :summary
 WHERE id = :request_id AND status = 'planned';
-- both updates check their row count (rule 7 of 5.2.1)
COMMIT;   -- §7.1 step 7; §7.1 step 8 (HTTP) only after a confirmed commit of 'sending'
```

The order of checks inside the transaction is fixed [Approved, D28,
decision 111; D29, decision 112; also in 5.1.1]; the first check that
applies decides, and a refusal always takes precedence over a deferral:

1. **own request status**: the own row is still `planned`; otherwise
   rule 7 of 5.2.1 (a proven recovery is an expected interruption, any
   other status an invariant violation);
2. **own `ImportRun` status**: still `running`, else refuse with reason
   `import_run_not_running`, category `internal_error` [Approved,
   decision 74]; this check is made by the gate only, not by `plan`
   (decision 99);
3. **unresolved requests** in the scope (section 6.5): refuse, D13
   reason `unresolved_request`, category `rate_limit`;
4. **hard refusals** of the source policy, in this order [Approved,
   decision 112]: (a) `extra_refusal`, (b) `schedule_allows`,
   (c) `class_slot`; each delivers the structured result of 5.1.1
   (`outcome`, `reason`, `error_category`); the first refusal decides.
   None of them applies to LL2 in 3.5.3;
5. **account-wide windows** of the scope's `ScopeRequestPolicy`: `DEFER`.

Because the own-run check comes before the unresolved check, a process
whose run was recovered by `fail-stale` gets `import_run_not_running`,
never the D13 refusal caused by its own leftover rows. The step numbers
of the design document §7.1 (limits as step 4, unresolved requests as
step 5) list the steps of the gate; they are not a precedence rule (its
own-run check, D19, is also listed within step 5). The precedence is the
one above (design document 17.23, 17.24).

**Account windows** [Approved, D28, decision 111]. For each window `w`
with limit `N` of the scope (configuration conditions `N ≥ 1` and
`w > 0`, checked when the registry entry is used; a violation raises
`RequestRegisterConfigurationError`, 5.1.1):

* the count `c` covers the rows of all sources of the scope that satisfy
  the counting predicate (section 3.1), whose class is not one of the
  scope's non-counting classes, and whose `sending_started_at > now −
  w`; the lower bound is **strict**, so a row with `sending_started_at =
  now − w` is outside the window;
* `c ≥ N` means `DEFER`; `c < N` allows the window;
* with the counted rows ordered by `(sending_started_at, id)` as
  `t_1 ≤ … ≤ t_c`, the next permitted time is `until = t_(c−N+1) + w`;
  this also holds when `c > N` (several rows must expire); `min(...)`
  would only be correct for `c = N`;
* at `now = until` the row `t_(c−N+1)` is outside the window (strict
  bound), the count is `N − 1`, and the gate may return `ALLOW`;
* with several windows `until` is the maximum over the windows that
  defer;
* `now` is always `clock_timestamp()` read after the scope lock
  (decision 69); `until` is a database time, and the re-evaluation at
  the next gate call uses a fresh database time;
* **wait time on the database clock** [correction 2026-12-22, follows
  from decision 69]: the gate returns `DEFER` with `until` and the `now`
  of the same gate transaction; the caller waits the duration
  `until − now`, both database times, measured with its monotonic
  clock. The caller never compares `until` with the application clock
  (`datetime.now()` or an injected clock) to decide how long to wait. A
  wait that ends slightly early only leads to another `DEFER`.

*Example* [illustration]: `N = 2`, `w = 60 s`, counted rows at 10:00:05,
10:00:20, 10:00:30 and 10:00:50 (`c = 4`), `now` = 10:00:55. `c ≥ N` →
`DEFER`; `c − N + 1 = 3`, `t_3` = 10:00:30, so `until` = 10:01:30. At
10:01:30 only the row of 10:00:50 lies after 10:00:30: count 1 < 2 →
`ALLOW`.

**Scope-wide configuration** [Approved, D28, decision 111; D29,
decision 116]. The windows and the non-counting classes are part of a
`ScopeRequestPolicy`, one per account scope, held in an explicit in-code
registry keyed by the scope key (5.1.1), so that two sources of one
scope can never use different values for the same account-wide limit
(D12). They are not stored in the database (section 3.2: no window
values in `external_api_account_scopes`) and not part of a source
policy. For the two LL2 scopes: no windows; `ll2_throttle_status` does
not count (decision 58; design document 7.2 item 3). The `spacetrack`
values (20 per 60 s, 200 per 3,600 s) belong to WP8 (section 10.1). An
unknown scope or a scope without an entry fails closed with
`RequestRegisterConfigurationError` (category `configuration`).
The rows read are passed to `decision.decide(now, ...)`, which returns
one of:

| Decision | Effect in the gate transaction | Client behaviour |
| --- | --- | --- |
| `ALLOW` | `planned → sending`, commit | send |
| `REFUSE(reason)` | `planned → not_sent` with category and summary, commit | raise `RequestGateRefused(reason)`; reasons: `unresolved_request` (D13), `import_run_not_running` (decision 74), and the hook reasons of 5.1.1 (`auth_blocked`, `login_already_attempted`, `schedule`, `class_slot`, `configuration`) with their categories |
| `DEFER(until)` | no change, commit | wait (heartbeats) for `until − now`, both from the gate's database clock, and call `gate` again for the same `planned` row, which re-evaluates the current state; deferral is not a retry, creates no new row and sets no retry reference [Approved, §6.6; D28, decision 98]. Not to be confused with an automatic retry after a failure, which is not allowed (5.2.1) |

`DEFER` never occurs for LL2 in 3.5.3 (no windows, decision 58).

If the class-slot backstop index raises a unique violation on the
`UPDATE` (only possible if the gate logic were wrong), the transaction
is rolled back, the row is moved to `not_sent` in a new gate
transaction with category `rate_limit`, and the client raises
`RequestGateRefused("class_slot")` [Proposal]. The class-slot mechanism
(assigning `class_slot`, checking whether the slot is taken under the
scope lock, this unique-violation path) is generic and belongs to WP4;
the concrete slots (SATCAT per UTC day) belong to WP8 [Approved, D28,
decision 109].

### 5.4 Retries

* Every HTTP attempt has exactly one row [Approved, decision 52].
* A new attempt's row sets `retry_of_request_id` to the previous
  attempt's row and `retry_reason` [Approved, decision 53]:

  | Cause of the new attempt | `retry_reason` |
  | --- | --- |
  | transport error (LL2 in-client retry) | `network_error` |
  | HTTP 500/502/503/504 (LL2 in-client retry) | `http_5xx` |
  | request repeated after a 429 wait (LL2) | `after_rate_limit_wait` |
  | explicit administrator attempt (Space-Track, new run) | `administrator` |

* The FK keeps the chain within one source; it may cross runs only for
  `administrator` (a new run) [Proposal]. The chain is linear: at most
  one direct follow-up per attempt (decision 73; constraint and
  validation in section 3.4).
* The register passes the previous attempt only once it is final; the
  client keeps the handle of the last attempt and uses it as
  `retry_of` for the next one.
* Uncertain requests (`unknown`, possibly delivered `transport_error`)
  are never resent automatically by the register, the client (for
  Space-Track) or recovery [Approved, §6.6, decision 61]. LL2's own
  in-client retries stay as they are and are each registered [Approved,
  decision 58].

#### 5.4.1 Retry validation in `plan` and protection of R6 [Approved, D31, decisions 121, 121a and 121b, 2026-12-22; implemented and tested in WP4, not committed]

`RequestRegister.plan(request_type, parameters, retry_of=previous,
retry_reason=reason)` validates a retry before it inserts. The previous
attempt is identified by `retry_of.id` only; every other fact is read
from the database, never taken from the handle. The rules restate the
approved table of 3.4 (decisions 73, 83):

| Rule | Content | Where checked |
| --- | --- | --- |
| R1 — source | the previous request exists and belongs to the same external data source as the register | step 3 (first read) |
| R2 — final | the previous request is final: `completed`, `transport_error`, `unknown` or `not_sent` | step 3 |
| R3 — complete pair | `retry_of` and `retry_reason` are both given or both absent; the reason is one of `RETRY_REASONS` | step 1 (local, no database access) |
| R4 — run | without the reason `administrator`, the previous request belongs to the same `ImportRun` | step 3 |
| R5 — reason and status | `network_error` after `transport_error`, or after `completed` with `response_body_status = 'read_error'`; `http_5xx` after `completed` with `http_status` 500–599; `after_rate_limit_wait` after `completed` with `http_status` 429; `administrator` after any final status, also in another run (3.4) | step 3 |
| R6 — one follow-up | the previous request has no direct follow-up yet | step 5, **after** the lock of step 4 |

Every violation raises **`RequestParameterInvalid`** [Approved,
decision 121]; there is no new error class. These are input validation
errors of the caller: not gate refusals and not database availability
errors. The message names the request type, the id of the previous
request, the rule (R1 … R6) and the retry reason code only, never a
parameter value (decision 114). WP6 classifies the run `internal_error`
without counting a record failure (decisions 114, 117; unchanged by
D31).

**Order and transaction boundaries** [Approved, decision 121a]:

1. Before the transaction: R3 and the other purely local parameter
   checks of 5.5 (allowlist, value formats, sensitive keys and values).
   A violation raises before any database access.
2. Start the planning transaction and set the transaction-local lock
   timeout (`SELECT set_config('lock_timeout', :ms, true)`, 5.1).
3. Read the previous request **without a lock**:
   `SELECT external_data_source_id, import_run_id, status, http_status,
   response_body_status FROM external_api_requests WHERE id = :prev`.
   Check R1, R2, R4 and R5. On a violation: rollback,
   `RequestParameterInvalid`. A row that is not final is therefore never
   locked by `plan`.
4. Lock the previous request row: `SELECT id FROM external_api_requests
   WHERE id = :prev FOR NO KEY UPDATE`. In SQLAlchemy this is
   `with_for_update(key_share=True)` (without `read=True`); the plain
   `with_for_update()` would render `FOR UPDATE` and must not be used.
   RT-8 asserts the rendered SQL. The row is final and therefore
   immutable (update guard), so the facts read in step 3 stay valid. If
   the lock returns no row, `RequestRegisterInvariantError`.
5. **After** the lock, check R6:
   `SELECT EXISTS (SELECT 1 FROM external_api_requests WHERE
   retry_of_request_id = :prev)`. On a hit: rollback,
   `RequestParameterInvalid`.
6. Only when no follow-up exists: the `INSERT` of the new row.
7. `COMMIT`. A failing or uncertain commit stays
   `RequestRegisterUnavailable` (5.2.1).

Steps 3–6 run in **one** transaction. The first read and the lock are in
the same transaction, and the R6 check is a separate statement that runs
only after the lock is held. Under READ COMMITTED each statement takes a
new snapshot, so a transaction B that waited in step 4 for transaction A
sees in step 5 the follow-up that A committed. A check before the lock
would miss it. The register's step hook points `plan:after_lock` and
`plan:after_insert` let the tests pause a transaction at these places.

**Lock mode** [Approved, decision 121a]. `FOR NO KEY UPDATE` conflicts
with itself, so two retries of the same attempt are serialised. It does
not conflict with `FOR KEY SHARE`, so the FK checks of other inserts
that reference the previous row (rejected rows, outcomes, auth events,
another register's insert) do not wait. `FOR KEY SHARE` and `FOR SHARE`
would not serialise two retries (each is compatible with itself);
`FOR UPDATE` would block those FK checks (PG-L4n). The new lock is
called **L-prev** (6.1).

**Behaviour of two transactions A and B retrying the same attempt**:

| Situation | A | B |
| --- | --- | --- |
| A commits | inserts its follow-up and commits | waits in step 4 (bounded by the lock timeout); then step 5 finds A's row → `RequestParameterInvalid`, nothing written, B's register stays usable |
| A rolls back | — | waits in step 4; then step 5 finds nothing → inserts and commits; B's retry succeeds |
| A holds L-prev longer than the lock timeout | — | `RequestRegisterLockTimeout` (`55P03`) after about `L`; B's register is unreliable (5.2.1, rule 5) |

Retries of **different** previous requests lock different rows and
insert different keys of the unique index; they take `FOR KEY SHARE` on
the same run row, which is compatible: no wait.

**Database backstop and error mapping** [Approved, decision 121b]. The
existing `uq_external_api_requests_retry_of` stays the backstop; no new
constraint and no migration are needed. Under the lock protocol a
23505 on that constraint cannot occur; if it does, a writer bypassed the
register protocol or an invariant is broken, and the register raises
**`RequestRegisterInvariantError`** (fail closed, register unreliable),
not `RequestParameterInvalid`. The constraint is recognised by its name
(`diag.constraint_name`). Any other database error keeps the mapping of
5.1.2: an unexpected 23503 or 23514 (the Python validation and the
insert guard drifted apart) and every other `IntegrityError` →
`RequestRegisterUnavailable`; `55P03` → `RequestRegisterLockTimeout`.

**Deadlock argument** (to be proven by PG-L16 … PG-L19). Order in a
retrying `plan`: L-prev, then KS-run, KS-link, KS-req (the row already
held stronger by the same transaction) and the unique-index entry from
the insert. `plan` never takes L-scope, L-source or L-run.

* Importer data transactions hold L-run (`FOR NO KEY UPDATE`) and take
  KS-req on request rows: both pairs are compatible with what `plan`
  holds or requests, so neither waits for the other.
* Gate, finalisation, stale-run recovery and the backstop take L-scope
  and then L-req on rows that are `planned` or `sending`. L-prev is
  taken only on a final row (step 3), which none of them locks, so they
  never wait for `plan`, and `plan` never waits for L-scope.
* The terminal transition guard of WP6a (completion: Approved, D33,
  decisions 131, 132; failure: Decided, D34, decision 141; 6.12) takes
  L-scope, then L-run in `FOR NO KEY UPDATE` (compatible
  with the KS-run of a planning insert), and reads request rows without
  a lock. It never waits for `plan`, and `plan` never waits for it;
  `plan` is unchanged (decision 131).
* Two retries of the same attempt take the same first lock (L-prev) and
  queue on it; two retries of different attempts share no conflicting
  lock.
* A raw `FOR UPDATE` on the run row (the existing `fail-stale` before
  WP5) makes the insert of `plan` wait for KS-run while it holds L-prev;
  no holder of that run lock waits for L-prev, so this is a bounded wait
  (lock timeout), not a cycle (as PG-L3n).

**Not in D31**: the HTTP client and importer integration (WP6), the
Space-Track administrator flow (WP8), the run classification (WP6),
recovery (WP5). D31 changes no HTTP code.

### 5.5 Parameters and secrets

* Every source policy validates parameters against a per-type
  allowlist of keys and value formats before `plan` (LL2: section 9.3;
  Space-Track: section 10.3). Parameters are built by code from already
  validated run parameters, so an unknown request type or key, or an
  invalid value, is a **programming error** of the caller; it raises
  before anything is written [Approved, D29, decision 114]:
  `RequestParameterNotAllowed` (unknown type or key) or
  `RequestParameterInvalid` (value format), both subclasses of
  `RequestParameterError` and **not** of `ServiceValidationError`
  (5.1.2). The run ends with `internal_error`; it is never counted as a
  record failure.
* Defence in depth: `find_sensitive_keys` and `find_sensitive_values`
  from `app.ingestion.redaction` must return nothing for the
  parameters; otherwise `plan` raises `SensitiveRequestParameter`
  (decision 114) before anything is written.
* Safe messages [Approved, decision 114]: the messages and logs of these
  errors name the request type and the paths of the offending keys or
  values only, never a value; credential-like data never reaches an
  exception message, a log line, a row or a run summary.
* A failure of `redact_sensitive_text` itself is not a parameter error.
  The summary it was redacting is replaced by the fixed fallback
  `error_summary_redaction_failed`; the original text, its exception
  message and arguments, field values and tracebacks are never stored or
  logged, and no second attempt stores the original text [Approved, D30,
  decision 120; details in 5.1.2]. The outcome being recorded (request
  status, run status and category) is not changed by the redaction
  failure.
* Never stored [Approved]: credentials, API keys, cookies, CSRF or
  session tokens, `Authorization`/`Set-Cookie` headers, base URLs,
  hosts, complete URLs, raw query strings, request or response bodies,
  the `whoami` identity. `error_summary` always passes
  `redact_sensitive_text`.

---

## 6. Locking and concurrency

### 6.1 Lock inventory

| Lock | Mode | Taken by | Held |
| --- | --- | --- | --- |
| L-scope | row lock on the scope row, `FOR UPDATE` [Approved] | gate, finalisation (Proposal), recovery, unblock; the WP6 terminal transition guard: completion [Approved, D33, decisions 131, 132] and failure [Decided, D34, decision 141]; 6.12 | one short register transaction; for the terminal transition guard one short transaction in the importer's session |
| L-source | row lock on the source row, `FOR UPDATE` [Existing] | LL2 importer `_lock_source` (run creation/retry); Space-Track importer the same way [Proposal] | run-creation transaction only |
| L-run | row lock on the run row, `FOR NO KEY UPDATE` [Approved, decision 59] | `_lock_import_run` (importer data transactions, heartbeat, completion, failure; from WP6a the completion and the failure of a `running` run go through the terminal transition guard, which takes L-run **after** L-scope, D33 decision 132, D34 decision 141); `fail-stale` with `SKIP LOCKED` [Approved, decision 70] | until the importer commits (can span HTTP calls, `_lookup_batch`) |
| KS-run | `FOR KEY SHARE` on the run row | FK checks of request, outcome, rejected-row and auth-event inserts | the inserting transaction |
| KS-link | `FOR KEY SHARE` on the link row | FK check of request inserts | the inserting transaction |
| KS-scope | `FOR KEY SHARE` on the scope row | FK check of link inserts (source registration) | registration transaction |
| L-req | row lock on a request row, implicit `FOR NO KEY UPDATE` from `UPDATE` | gate, finalisation, recovery | one register transaction |
| KS-req | `FOR KEY SHARE` on a request row | FK checks of outcome, rejected-row, auth-event and retry inserts | the inserting transaction |
| L-prev | row lock on the **previous** (final) request row of a retry, explicit `FOR NO KEY UPDATE` [Approved, D31, decision 121a] | `plan` of a retry, after the unlocked first read and before the R6 check (5.4.1) | the planning transaction |
| KS-source | `FOR KEY SHARE` on the source row | FK checks of auth-event inserts and link inserts; also [Existing, added 2026-12-22, 10.8.12.1] FK checks of the inserts into `external_records`, `external_record_payloads`, `external_record_observations` and `import_runs` (importer data transactions and run creation) | the inserting transaction (for a storage batch: until its commit) |
| KS-record, KS-payload | `FOR KEY SHARE` on a record or payload row [Existing, added 2026-12-22] | FK checks of payload and observation inserts | the inserting transaction |
| S-user | row lock on the actor's `users` row, `FOR SHARE` [Approved, decision 88] | `spacetrack-auth-unblock` only | the unblock transaction |

PostgreSQL row-lock conflicts (documented behaviour; the relevant cells
must be proven in this code base, section 6.6):

| held \ requested | FOR KEY SHARE | FOR SHARE | FOR NO KEY UPDATE | FOR UPDATE |
| --- | --- | --- | --- | --- |
| FOR KEY SHARE | – | – | – | conflict |
| FOR NO KEY UPDATE | – | conflict | conflict | conflict |
| FOR UPDATE | conflict | conflict | conflict | conflict |

### 6.2 Lock order

The approved global order is **account scope → source (if needed) →
ImportRun** [Approved, decision 61]. Applied:

* The gate takes only L-scope (and the implicit L-req of its own row,
  which no other transaction can hold without L-scope).
* Finalisation: L-scope, then L-req; Space-Track auth events then take
  KS-req, KS-run and KS-source (FK checks).
* Recovery (stale path): L-scope, then L-run (`SKIP LOCKED`), then L-req
  rows of that run.
* Backstop: L-scope, then L-req rows; no run lock (finished runs are
  immutable).
* Unblock: L-scope, then S-user (`FOR SHARE` on the actor's `users`
  row) [Approved, decision 88]; KS-source and KS-user from the event
  insert (KS-user is compatible with the S-user lock the same
  transaction holds). No other transaction that takes L-scope locks a
  `users` row, and the transactions that write `users` rows (login,
  password reset, session handling, `create-admin`) never take L-scope,
  so this order cannot form a cycle.
* Run creation (LL2, Space-Track): L-source, inserts into `import_runs`;
  no scope lock.
* Importer data transactions: L-run, inserts of payloads, observations,
  rejected rows (KS-run, KS-req), outcome (KS-req); never L-scope. The
  only exception is the terminal transition guard below [Approved, D33,
  decision 132; Decided, D34, decision 141].
  [Existing, added 2026-12-22] The record, payload and observation
  inserts also take KS-source, KS-record and KS-payload, so the order of
  a storage transaction is run → source (KS) → record → payload, the
  reverse of run creation on the pair run/source (10.8.12.1).
* Terminal transition guard (WP6a): completion [Approved, D33,
  decisions 131–135] and failure of a `running` run [Decided, D34,
  decisions 141, 142]; 6.12.3: in the importer's session, in one
  transaction that holds nothing before it starts: the transaction-local lock timeout `L` (decision 134), then
  L-scope (`FOR UPDATE`), then L-run (`FOR NO KEY UPDATE`, through
  `_lock_import_run`, a real wait bounded by `L`), then unlocked reads of
  the run's request rows (completion only), then the run's status
  transition (`completed`/`completed_with_warnings`; `failed` with
  `internal_error` for open requests at completion; `failed` with the
  classified original category for a failure); no request row is
  written and no L-req is taken. This is the order scope → ImportRun of decision 61,
  the same order as stale-run recovery (decision 122); the order of
  recovery, the backstop, the gate, finalisation and unblock is not
  changed.
* Planning: only KS-run, KS-link, KS-req (inserts); no explicit lock
  for a first attempt. A retry first takes L-prev on the final previous
  row, then the same KS locks from its insert [Approved, D31, decision
  121a; argument in 5.4.1].

No transaction acquires L-scope after L-source or L-run, and no
transaction acquires a second scope lock while holding one. "Source (if
needed)": no register transaction needs L-source; if a future
transaction needs both, it must take L-scope first [Approved order].

### 6.3 Why there is no deadlock and no hidden wait (argument to be proven)

1. **Planning never waits for the importer.** Planning takes KS-run.
   The importer holds L-run in `FOR NO KEY UPDATE`, which does not
   conflict with `FOR KEY SHARE`. Before WP1 the importer held `FOR
   UPDATE`, which conflicts: this is the hang D16 removes.
2. **Planning never waits for run creation.** Requests have no simple
   FK to the source (section 3.1), so L-source is never requested.
3. **Planning never waits for the gate.** Planning references the scope
   only through the link row (KS-link); links are never locked for
   update. Without that design choice every planning insert would wait
   for the scope's `FOR UPDATE`. D33 keeps this choice: the completion
   guard does not make `plan` wait (decision 131; the consequence, a
   late `planned` row that the database does not prevent, is accepted
   there).
4. **The importer never waits for register transactions.** It never
   takes L-scope; its FK checks on request rows (outcome, rejected
   rows) take KS-req, compatible with L-req (`FOR NO KEY UPDATE`)
   because register updates never change key columns (section 3.4).
   *Exception [Approved, D33, decisions 132, 134; Decided, D34,
   decisions 141, 142; 6.12]:* the terminal transition guard of WP6a
   (completion and failure of a `running` run) takes L-scope and can therefore wait for a
   register, recovery, backstop or unblock transaction of the same
   scope. That wait is deliberate (it is what makes invariant A hold),
   happens at most once per run, holds nothing before it (the guard is
   the first statement of a new transaction, 6.12.3) and is bounded by
   `L`.
   No other importer transaction takes L-scope.
5. **Register transactions wait only for each other at L-scope.** They
   are short (no HTTP inside), so waits are bounded.
6. **Recovery vs importer.** Recovery requests L-run with `SKIP
   LOCKED`: if a live importer holds L-run, the run is skipped, as
   today.
7. **No cycle.** A deadlock needs two transactions that each wait for a
   lock the other holds. Transactions holding L-scope can only wait for:
   another L-scope (serialised, no further locks held by the waiter
   that the holder needs), L-req of a row (only held by other L-scope
   holders, which take it after their own L-scope, so they are not
   waiting on this one), KS/L-source from FK checks (L-source holders
   never request L-scope), and L-run, which they request only with
   `SKIP LOCKED` (never a wait). Transactions without L-scope never
   request it. Hence no cycle can form.
   *Terminal transition guard [Approved, D33, decision 132; Decided,
   D34, decision 141; argument to be proven, CG-5, CG-6, TT-4, TT-6 in
   6.12.12]:* the guard is the one L-scope holder
   that requests L-run **with** a wait. A cycle would need a holder of
   L-run that waits for the guard's L-scope. The holders of L-run are:
   recovery, which takes L-scope first and therefore cannot hold L-run
   of a run in this scope while the guard holds L-scope; the importer's
   own heartbeat and data transactions, which run in the same session as
   the guard and have committed or been rolled back before it starts
   (6.12.3, decision 138);
   and no other writer, because a run has one importer process. None of
   these requests L-scope while holding L-run. The importer's register
   session holds no open transaction once the client and register are
   sealed (decision 131), so no in-process wait between the two sessions
   can arise either; such a wait would not be detected by PostgreSQL as
   a deadlock, and would only end through `L`.
8. **Several scopes.** A transaction holds at most one scope lock;
   recovery handles one run (one scope) per transaction (section 7).
   Two `fail-stale` workers therefore cannot lock scopes in opposite
   orders.

9. **Importer data transactions vs run creation of the same source**
   [Existing analysis, added 2026-12-22, 10.8.12.1]. KS-source of an
   open storage transaction conflicts with L-source: a run-creation or
   retry attempt waits until the storage transaction ends, and a
   storage transaction waits while an attempt holds L-source. This is a
   wait, not a cycle: run creation refuses an active run before it
   locks any run row, and no path takes `FOR UPDATE` on the source after
   L-run. Both are invariants of the code, not of the database, and the
   Space-Track importer must keep them. The waits are not bounded in
   time today (Q9 of 10.8.11).

Points 1, 3, 4 and 6 rest on PostgreSQL's documented lock
compatibility and are treated as **properties to prove** with the
tests of section 6.6, including negative controls that show the tests
would detect a conflict.

### 6.4 Scenarios

| Scenario | Behaviour |
| --- | --- |
| Two sources of one scope gate at the same time | both request L-scope; the second waits until the first commits; each reads `clock_timestamp()` after obtaining the lock; counts include the other's committed `sending` row |
| Two scopes gate at the same time | different scope rows; no wait |
| Gate while the same run's importer holds L-run in an open data transaction | the gate reads the run row without a lock (no wait) and updates only the request row |
| Planning while the importer holds L-run (`_lookup_batch`) | no wait (point 1) |
| Request registration while another process finalises the run (`complete_import_run` holds L-run) | planning: no wait; gate: reads run status; if the run is no longer `running` it refuses with `import_run_not_running` (`internal_error`, decision 74) |
| `fail-stale` while a live run holds L-run | run skipped (`SKIP LOCKED`), as today |
| `fail-stale` marks a run failed while its (presumed dead, actually alive) process is in the middle of an HTTP call | the `sending` row becomes `unknown`; the process's later finalisation updates 0 rows (logged); its next gate refuses because the run is not `running` (`import_run_not_running`); its next run write fails as today (run already failed) |
| Two `fail-stale` workers | both iterate candidates; per run each takes L-scope (blocking) then L-run `SKIP LOCKED`; the second finds the run already failed or locked and skips; idempotent |
| Gate while recovery holds L-scope | waits; afterwards sees the recovered rows |
| Source registration while a gate holds L-scope of the target scope | the link insert waits for KS-scope until the gate commits |
| *Added with D32 (decisions 122–129, WP5; planned, tests not written):* | |
| Gate of a stale but still `running` run commits `sending` first, recovery waits for L-scope | recovery then makes that row `unknown` (`interrupted`) and fails the run; the client's later `finish_*` updates 0 rows, logs a warning and returns normally (rule 7); no HTTP beyond the one already allowed (PG-L21a) |
| Recovery commits first, the gate of the same run's `planned` row waits for L-scope | the gate finds its row `not_sent` with `interrupted`: `RequestRegisterUnavailable` (`request_already_recovered`), safe stop, no HTTP (PG-L21b); a row planned after the recovery is refused with `import_run_not_running` (PG-L21c) |
| A heartbeat is committed between the recovery candidate query and the locks | the re-check under the locks with a fresh `clock_timestamp()` finds the run no longer stale; nothing changes (PG-K8) |
| A heartbeat starts while recovery holds L-run | the heartbeat waits for L-run; after the recovery commit it finds the run `failed` and raises `ServiceConflictError` (PG-K9) |
| `plan` (first attempt or retry) while recovery holds L-run | no wait: `FOR KEY SHARE` (FK check) is compatible with `FOR NO KEY UPDATE` (PG-L20) |
| Recovery or backstop meets a lock timeout on scope S | that transaction is rolled back; S enters `timed_out_scopes`; the remaining stale-run candidates of S and the backstop of S are skipped for the rest of the invocation and reported; other scopes are processed; exit code 4 unless code 1 applies (decisions 123, 124; PG-G13) |
| A stale-run candidate has no account-scope link | integrity finding `missing_account_scope_link`; the run is not changed and the link is not repaired; the other candidates are processed; exit code 1 (decision 128; CLI-7) |

### 6.5 Definition of an unresolved request [Approved, decisions 60, 67–69; Proposal: SQL]

A request **blocks** the gate of its account scope only when

```sql
r.status = 'sending'
AND (ir.status <> 'running'                         -- run ended or was failed
     OR ir.heartbeat_at IS NULL                     -- missing heartbeat counts as stale
     OR ir.heartbeat_at < :now - :stale_after)      -- stale heartbeat
```

with `:now` the gate's `clock_timestamp()` read after the scope lock and
`:stale_after` the stale threshold. A `sending` row of a running run
with a recent heartbeat is in flight: it counts in the windows but does
not block. `planned` rows never block.

Decided points [Approved, D18]:

* **One threshold (decision 67).** [Proposal for name and location]:
  a new field `ingestion_stale_after_minutes` of the existing
  application settings (`Settings` in `backend/app/config.py`, read
  with `_parse_positive_int` from the environment variable
  `INGESTION_STALE_AFTER_MINUTES`, default **30**, the existing
  default). Both users read it through `get_settings()`:
  `ingestion fail-stale` passes it to the recovery service, and the
  importers pass it to `RequestRegister` (LL2: `LL2Importer._execute`;
  Space-Track: its importer). The CLI option `--stale-after-minutes` is
  **removed**; passing it is an argparse error (exit code 2). No code
  path accepts a threshold from a CLI argument. Both log the value they
  use. Residual risk [Existing nature of environment configuration]:
  two processes started with different environments would use
  different values; this is an operational misconfiguration, made
  visible by the logged value.
* **Missing heartbeat (decision 68).** The predicate above is the only
  definition. `fail-stale` drops `coalesce(heartbeat_at, started_at)`
  and uses the same predicate. This removal belongs to **WP5**, together
  with the restructured `fail-stale` (section 7.1); WP1 keeps the
  existing fallback unchanged (section 1.1, W2). Recovery of such a run: it is a
  candidate as soon as it is `running` without heartbeat, it is locked
  and re-checked like any stale run (section 7.1), failed with
  `interrupted` and its request rows are recovered. Through the service
  this state does not occur (`start_import_run` sets the heartbeat in
  the same transaction as `running`); it is covered by PG-K4.
* **One clock (decision 69).** `:now` is always `clock_timestamp()`,
  read in the deciding transaction after its locks: in the gate after
  the scope lock, in `fail-stale` after the scope and run locks.
  Heartbeats are written with the database clock (section 6.7).

The predicate is defined once in Python and used by both paths:

```python
def stale_run_predicate(now, stale_after: timedelta):
    # now: a SQL expression or bound value holding clock_timestamp()
    return or_(ImportRun.heartbeat_at.is_(None),
               ImportRun.heartbeat_at < now - stale_after)
```

(Design sketch, not existing code.) The comparison is strict: a
heartbeat exactly at `now − stale_after` is not stale, as in the
existing `fail-stale` cutoff (`< cutoff`).

**Division between WP4 and WP5** [Approved, D28, decision 108]:

* WP4 introduces `stale_run_predicate` in `liveness.py` as a pure
  SQLAlchemy helper and uses it **only in the gate**, with the central
  threshold `ingestion_stale_after_minutes` passed to the register and
  `now` = `clock_timestamp()` after the scope lock;
* the existing `fail-stale` (`fail_stale_import_runs` with
  `coalesce(heartbeat_at, started_at)`, as left by WP1) is **not**
  changed in WP4; WP5 reuses or refactors the predicate for
  `fail-stale` and adds recovery and its serialisation with the gate
  (section 7);
* PG-K2 and PG-K3 (gate and `fail-stale` agree) belong to WP5; the gate
  alone is tested in WP4 (PG-U1 … PG-U6);
* no production caller of the gate before WP5 is accepted (section 1).

**Guarantees before and after WP5** [Existing code and analysis; no
guarantee is claimed beyond this table]:

| Interaction | WP4 with the existing `fail-stale` | After WP5 |
| --- | --- | --- |
| gate versus `fail-stale` | no shared lock: the gate may read its run as `running`, after which `fail-stale` commits `failed` before the gate commits; `sending` can then be committed for a failed run | `fail-stale` takes the scope lock first (7.1): either the gate sees `failed` and refuses (`import_run_not_running`), or recovery sees `sending` and makes it `unknown` |
| `plan` versus `fail-stale` | the existing `fail-stale` locks its candidates `FOR UPDATE SKIP LOCKED`, which conflicts with the `FOR KEY SHARE` of the request insert: `plan` waits, bounded by the register lock timeout (decision 97) | `FOR NO KEY UPDATE SKIP LOCKED`: no wait (6.3, point 1) |
| open rows of a run failed by `fail-stale` | stay `planned`/`sending`; a `sending` row blocks the scope (D13) | recovered in the same transaction; backstop for ended runs |
| heartbeat `NULL` | gate: stale; existing `fail-stale`: falls back to `started_at` | both stale (decision 68) |

### 6.6 PostgreSQL concurrency test matrix

All tests use `TEST_DATABASE_URL` (never the development database),
separate sessions on separate connections, and the existing
`pg_stat_activity` technique to prove that a session is waiting
(`wait_event_type = 'Lock'`). "Proves no wait" means: the second
session runs with `SET LOCAL lock_timeout = '2s'` and must succeed;
every such test has a **negative control** that replaces the lock mode
with the conflicting one and must fail with `LockNotAvailable`
(SQLSTATE 55P03). This turns the documented compatibility into a
tested property.

| ID | Prepared | Sessions | Lock / constraint tested | Expected | Prevents |
| --- | --- | --- | --- | --- | --- |
| PG-L1 | running run | A: `_lock_import_run` (open tx); B: insert a request for that run | L-run (`FOR NO KEY UPDATE`) vs KS-run | B commits within the lock timeout while A still holds its lock | the D16 hang |
| PG-L1n | as PG-L1 | A: `SELECT ... FOR UPDATE` on the run (raw SQL); B: same insert | negative control | B fails with 55P03 | a test that cannot detect the conflict |
| PG-L2 | running run | A and B both call `_lock_import_run` | L-run vs L-run | B waits (proven via `pg_stat_activity`) until A commits; counters correct afterwards | loss of serialisation between writers of one run |
| PG-L3 | LL2-like flow | A: importer session registers a failed record (holds L-run); B: register plans, gates, finalises a request | all register transactions vs L-run | B completes all three transactions without waiting | the hang in `_lookup_batch` |
| PG-L3n | running run; a second request already `sending` (committed before A starts) | A: raw `SELECT ... FOR UPDATE` on the run row (open tx; the lock the existing `fail-stale` takes before WP5); B: the register with a small test `L`: (1) `plan` of a new request, (2) `gate` of an existing `planned` row, (3) `finish_completed` of the `sending` row | register error mapping on `55P03`; KS-run vs `FOR UPDATE` | (1) fails after about `L` with `RequestRegisterLockTimeout` (cause SQLSTATE `55P03`), nothing inserted; (2) and (3) succeed without waiting (they take no run lock and change no foreign-key column); WP4 | a register that does not map `55P03`, and a PG-L3 that cannot detect a run-lock conflict |
| PG-L4 | revised 2026-12-22; details below the table | A: real register `finish_completed` held open before its commit; B: real FK path (rejected-row insert) | KS-req vs L-req (`FOR NO KEY UPDATE` of the register's `UPDATE`) | B's insert succeeds while A is open; B's `FOR SHARE` fails with `55P03` | importer FK inserts blocked by register updates |
| PG-L4n | as PG-L4 | A: raw `SELECT ... FOR UPDATE` on the request row; B: the same rejected-row insert | negative control | B fails with `55P03` | a PG-L4 that cannot detect a stronger request lock |
| PG-L5 | two sources in one scope, each with a running run | A and B gate at the same time (threads) | L-scope `FOR UPDATE` | the second waits for the first (proven via `pg_stat_activity`); its `now` is later than the first's commit; counts include the first request. Serves as the negative control of PG-L6 (same harness, same scope instead of two): the former L6n is merged here and into the timeout variant of PG-G2 | lost updates in window counts |
| PG-L6 | two sources in two scopes | A and B gate at the same time | separate scope rows | no wait; its negative control is PG-L5 (same harness) | cross-scope coupling |
| PG-L7 | A holds L-scope in an open tx and reads `clock_timestamp()` just before its commit | B: gate of the same scope, started (first statement executed) **before** A commits | clock after lock | **precondition** (the former L7n): B's transaction start time (`now()` of B) is earlier than A's last `clock_timestamp()`, so a `now()`-based gate would fail this test; then B's `sending_started_at` ≥ A's last `clock_timestamp()` | `now()`-based window bugs |
| PG-L8 | scope with configured window 2/min (test policy) | three gates concurrently | window count under lock | exactly two `sending`, one `DEFER` | exceeding account windows |
| PG-L9 | source being created | A: gate holds L-scope; B: `create_data_source` for that scope | KS-scope vs L-scope | B waits until A commits, then succeeds | — (documents the bounded wait) |
| PG-L9r (optional) | source being created | A: `create_data_source` for the scope with its link insert held open longer than `L` (KS-scope); B: gate of that scope with a small test `L` | gate lock timeout against a real KS-scope holder | B fails after about `L` with `RequestRegisterLockTimeout`; the request row stays `planned` (no `not_sent`, no `sending`); WP4 | an unbounded gate wait behind a source registration |
| PG-L10 | stale run with `sending` row | A: importer-like session holds L-run on it; B: `fail-stale` | `SKIP LOCKED` | run skipped, request untouched | recovering a live run |
| PG-L11 | stale run | A and B run `fail-stale` concurrently | L-scope then `SKIP LOCKED` | the run is failed exactly once; requests recovered once; no deadlock | double recovery |
| PG-L12 | two stale runs in two scopes | A and B run `fail-stale` with opposite candidate orders | one scope per transaction | both finish, no deadlock (`deadlock_timeout` not hit) | cross-scope deadlock |
| PG-L15 | running run (WP1; details below the table) | A: `_lock_import_run` in an open tx; B, each step in its own tx with `SET LOCAL lock_timeout = '2s'`: (1) `SELECT id FROM import_runs WHERE id = :id FOR KEY SHARE`, (2) the same `FOR SHARE` | L-run is `FOR NO KEY UPDATE` | (1) returns the row while A still holds its lock; (2) fails with 55P03 | an unproven lock mode (W1) |
| PG-L15n | as PG-L15 | A: raw `SELECT ... FOR UPDATE` on the run; B: step (1) of PG-L15 | negative control | B fails with 55P03 | a test that cannot detect `FOR UPDATE` |
| PG-U1 | scope with a `sending` row of a running run with fresh heartbeat | gate of another source in the scope | unresolved definition | `ALLOW` | spurious D13 refusals |
| PG-U2 | as PG-U1, heartbeat older than the threshold | gate | stale heartbeat | `REFUSE(unresolved)` | sending into an unreliable count |
| PG-U3 | as PG-U1, run `failed` | gate | run not running | `REFUSE(unresolved)` | — |
| PG-U4 | as PG-U1, run `completed` (backstop case) | gate | run not running | `REFUSE(unresolved)` | — |
| PG-U5 | running run with `heartbeat_at = NULL` (inserted with raw SQL) and a `sending` row | gate | missing heartbeat | `REFUSE(unresolved)` | — |
| PG-U6 | `planned` row of a dead run | gate | planned never blocks | `ALLOW` | — |
| PG-U7 | as PG-U1, heartbeat at `clock_timestamp() - (threshold - 1 min)` and, in a second case, `- (threshold + 1 min)` | gate only (WP4; the comparison with `fail-stale` is PG-K2/PG-K3, WP5) | threshold boundary of `stale_run_predicate` | first case `ALLOW`, second case `REFUSE(unresolved_request)` | an off-by-one or wrong threshold in the gate |
| PG-U8 | two scopes; a `sending` row of a failed run in scope X | gate of a request in scope Y | unresolved rows are per scope | `ALLOW` in Y; a gate in X refuses (`unresolved_request`) | an unresolved row blocking another account scope |
| PG-L16 | a final previous request P (for example `transport_error`) of a running run (D31) | A: `plan` retrying P, paused with L-prev held and not committed, in two variants: (a) at `plan:after_lock`, before its R6 check and its insert; (b) at `plan:after_insert`, after its insert and before its commit; B: `plan` retrying P with the same reason | L-prev vs L-prev; R6 after the lock | in both variants: B waits (`pg_stat_activity`, `wait_event_type = 'Lock'`, B's query is the `FOR NO KEY UPDATE` of P, not the insert); after A commits, B raises `RequestParameterInvalid` (R6); exactly one follow-up of P (A's); B's register stays usable | two follow-ups of one attempt; a R6 check before the lock |
| PG-L16r | as PG-L16 | as PG-L16 variant (b) (`plan:after_insert`), but A **rolls back**: after its release the test hook raises an exception, so A's transaction is rolled back (an ordinary, known rollback) and A's register stays usable | rollback of the first retry | B waits, then **succeeds**: B's follow-up is the only follow-up of P, with B's `retry_reason`; B's register stays usable | a retry lost after a failed concurrent attempt |
| PG-L16t | as PG-L16 | A, paused at `plan:after_lock`, holds L-prev longer than B's small test `L` | lock timeout on L-prev | B raises `RequestRegisterLockTimeout` after about `L`; B inserted nothing; B's register is unreliable | an unbounded wait behind a retry |
| PG-L17 | two final previous requests P1, P2 of the same run | A retries P1 and is paused after its insert; B retries P2 with a small test `L` | different L-prev rows; shared KS-run | B completes without waiting; both follow-ups exist | retries of different attempts coupled by a lock |
| PG-L18 | a final previous request P | a raw session inserts a follow-up of P (no L-prev) and keeps it uncommitted; the register retries P (it takes L-prev, compatible with the raw session's KS-req, finds no committed follow-up, its insert waits on the unique index); the raw session commits | backstop and mapping (decision 121b) | the register raises `RequestRegisterInvariantError` (cause 23505, constraint `uq_external_api_requests_retry_of`), **not** `RequestParameterInvalid`; the register is unreliable; exactly one follow-up (the raw one) | a bypassing writer hidden as an input error |
| PG-L19 | as PG-L16 with A paused after its insert | while A holds L-prev: (1) a rejected-row insert referencing P (KS-req) and (2) `_lock_import_run` on the run, each with `SET LOCAL lock_timeout = '2s'` | L-prev vs KS-req; KS-run vs L-run | both succeed while A is open | L-prev blocking importer FK inserts or the run lock |
| PG-K1 | running run | `heartbeat_import_run` | heartbeat source | `heartbeat_at` equals a `clock_timestamp()` read in the same transaction (between a value read before and after the call), not the value passed by the caller | application clock in heartbeats |
| PG-K2 | running run, heartbeat set to `clock_timestamp() - (threshold + 1 min)` | `fail-stale` and gate | one threshold, one clock | both treat the run as stale | gate and recovery disagreeing |
| PG-K3 | as PG-K2 with `threshold - 1 min` | `fail-stale` and gate | — | neither treats the run as stale | — |
| PG-K4 | `running` run with `heartbeat_at = NULL` (raw SQL) | `fail-stale` | missing heartbeat | run failed `interrupted`, requests recovered, even when `started_at` is recent | `started_at` fallback |
| PG-K5 | running run with a heartbeat later than `clock_timestamp()` (raw SQL, simulating a clock step back) | `heartbeat_import_run` | `heartbeat never goes back` guard | no error; heartbeat unchanged (the service only advances it) | guard violation after a clock step |
| PG-K6 | run started through the service (O-26 resolved as proposed) | `start_import_run`, `complete_import_run`, `fail_import_run` | run timestamps on one clock | `ck_import_runs_heartbeat` and `ck_import_runs_period` hold without an injected clock | constraint violations from mixed clocks |
| PG-K7 | running run started through the service (`started_at` from the database clock) | `register_payload` with a fixed caller `now` earlier than `started_at`, then without `now` | no comparison of `retrieved_at` with `started_at` (D27, decision 96, 6.7) | both registrations succeed; `retrieved_at` equals the given `now`, and lies between two `datetime.now(timezone.utc)` reads without `now`; a run that is not `running` is still refused (`ServiceConflictError`) | valid registrations refused by a clock difference |
| PG-K8 (WP5, D32) | stale running run R (heartbeat `clock_timestamp() - (threshold + 1 min)`, raw insert) with one `sending` row | `fail-stale` paused at `recovery:after_candidates` (R selected, no lock yet); session B commits `heartbeat_import_run(R)`; `fail-stale` resumes | re-check under the locks with a fresh `clock_timestamp()` and the locked, refreshed run row (decision 122) | R stays `running` with B's heartbeat; the row stays `sending`; report counts R as "no longer stale"; exit code 0 | failing a run whose heartbeat arrived after the candidate query |
| PG-K9 (WP5, D32) | stale running run R | `fail-stale` paused at `recovery:before_commit` (holds L-scope and L-run); session B calls `heartbeat_import_run(R)` | heartbeat vs L-run of recovery | B waits (`pg_stat_activity`, `wait_event_type = 'Lock'`); after the recovery commit B raises `ServiceConflictError` ("not running"); R `failed`/`interrupted`, `heartbeat_at` unchanged | a heartbeat that revives or corrupts a recovered run |
| PG-L20 (WP5, D32) | stale running run R with one final request P (`transport_error`) | `fail-stale` paused at `recovery:after_run_lock` (holds L-run `FOR NO KEY UPDATE`); session B, with `lock_timeout = '2s'`, (1) `plan` of a first attempt for R, (2) `plan` retrying P with `administrator` (takes L-prev) | KS-run (FK check) vs L-run of recovery | both `plan` calls commit without waiting while recovery holds L-run; while recovery is paused the new rows are committed `planned`; after the pause recovery's request update (READ COMMITTED) also covers them, so they end `not_sent` with `interrupted` and the stale-path summary (report `not_sent=2`), and P stays `transport_error`; negative control: PG-L3n (raw `FOR UPDATE` blocks `plan`) | the pre-WP5 `FOR UPDATE` wait of `plan` behind `fail-stale` |
| PG-L21a (WP5, D32) | details below the table | gate first, recovery waits | L-scope serialises gate and recovery | details below | `sending` committed for a failed run without recovery |
| PG-L21b (WP5, D32) | details below the table | recovery first, gate waits | as PG-L21a | details below | HTTP after recovery |
| PG-L21c (WP5, D32) | details below the table | `plan` and gate after the recovery commit | own-run check (decision 74) | details below | a new request of a recovered run being sent |

**PG-K2, PG-K3 and PG-L21 in detail** [Approved scope, D32, decisions
122–129; Proposal: setup details; WP5; **planned, not written or run**].
Common setup (committed before the sessions start): one test account
scope S (no windows, test policy), sources A and B both linked to S; the
stale threshold `T` is passed explicitly to the register and to
recovery; heartbeats are set relative to `clock_timestamp()`. "Holds S"
means: holds the account-scope row `FOR UPDATE` (L-scope). The gate
always handles **its own** request; recovery handles the requests of the
**stale run** it fails.

*PG-K2 (stale: gate and recovery agree).* Run RA of source A, inserted
with raw SQL as `running` with `heartbeat_at = clock_timestamp() - (T +
1 min)`; request QA of RA planned and gated through a register of RA
(the gate allows: own run `running`, no `sending` row in S yet), so QA
is `sending`. Run RB of source B started through the service (fresh
heartbeat); request QB of RB `planned`.

| Step | Transaction (holds S) | Processes | QA before → after | QB before → after | RA / RB after | Application outcome |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | gate of RB's register (holds S during its transaction) | its own QB | `sending` → `sending` | `planned` → `not_sent` (`rate_limit`, `unresolved_request`) | `running` / `running` | `RequestGateRefused("unresolved_request")` |
| 2 | `fail-stale` (holds S, then L-run of RA) | the requests of stale RA | `sending` → `unknown` (`interrupted`, `Recovered by fail-stale: import run {RA} was stale`) | unchanged | `failed` (`interrupted`) / `running` | report: recovered RA, requests `not_sent=0 unknown=1`; RB not a candidate; exit code 0 |
| 3 | gate of RB's register (holds S) | its own new request QB2 (`planned`) | unchanged (`unknown` does not block) | QB2 `planned` → `sending` | unchanged | `allow`: the recovered row no longer blocks the scope |

*PG-K3 (fresh: neither treats the run as stale).* As PG-K2, but RA's
heartbeat is `clock_timestamp() - (T - 1 min)`. Step 1: the gate of RB
for QB returns `allow` (QB `planned` → `sending`; QA stays `sending`, in
flight, not unresolved). Step 2: `fail-stale` selects no candidate; QA,
QB stay `sending`, RA and RB stay `running`; report "recovered 0";
exit code 0.

*PG-L21a (gate first).* Run RA of source A, raw `running`,
`heartbeat_at = clock_timestamp() - (T + 1 min)`; request QA of RA
`planned` (committed).

| Step | Transaction | Holds S | QA | RA | Application outcome |
| --- | --- | --- | --- | --- | --- |
| 1 | G: gate of RA's register for its own QA, paused at `gate:after_update` | G | `planned` → `sending` (uncommitted) | `running` | — |
| 2 | R: `fail-stale` started in a second thread | G (R waits; `pg_stat_activity` shows R on the scope `FOR UPDATE`) | committed: `planned` | `running` | — |
| 3 | G commits | — then R | committed `sending` | `running` | gate returns `allow` (the own run is `running`; the gate does not judge its own run's staleness, 5.3) |
| 4 | R: L-run of RA (`SKIP LOCKED`), fresh clock, re-check, request updates, run failed, commit | R | `sending` → `unknown` (`interrupted`) | `failed` (`interrupted`) | report: recovered RA, `unknown=1` |
| 5 | client: `finish_completed(QA)` | its own transaction | unchanged (`unknown`, `interrupted`) | `failed` | zero rows, re-read finds a proven recovery: warning logged, normal return (rule 7); no second finish attempt |

*PG-L21b (recovery first).* Same setup as PG-L21a.

| Step | Transaction | Holds S | QA | RA | Application outcome |
| --- | --- | --- | --- | --- | --- |
| 1 | R: `fail-stale`, paused at `recovery:before_commit` | R (and L-run of RA) | `planned` → `not_sent` (`interrupted`, uncommitted) | `failed` (uncommitted) | — |
| 2 | G: gate of RA's register for its own QA, second thread | R (G waits on the scope `FOR UPDATE`, proven) | committed: `planned` | committed: `running` | — |
| 3 | R commits | — then G | committed `not_sent` (`interrupted`) | committed `failed` | report: recovered RA, `not_sent=1` |
| 4 | G: check 1 reads QA | G | unchanged | unchanged | `RequestRegisterUnavailable` (`request_already_recovered`); no write by G; register unreliable (rule 5); no HTTP |

*PG-L21c (planned after the recovery).* Continues from PG-L21b with a
new register of RA (the first is unreliable). `plan` of QA2 for RA
commits `planned` (decision 99: `plan` does not check the run status).
The gate of QA2 (holds S) finds RA `failed`: QA2 `planned` → `not_sent`
with `internal_error` and the summary prefix `import_run_not_running`;
`RequestGateRefused("import_run_not_running")`. QA and RA unchanged.

**PG-L15 and PG-L15n in detail** [Proposal, WP1; not written or run].
They give W1 a direct proof without any table, fixture or service of a
later work package.

* *Table and fixtures.* Only the existing `import_runs` table. The
  existing `pg` fixture of `tests/ingestion_support.py`
  (`TEST_DATABASE_URL`, one temporary schema per test through
  `temporary_postgres_schema`) and the existing helpers create a data
  source with the existing `create_data_source` signature (no account
  scope) and start a run through `start_import_run`; the setup is
  committed before the sessions start.
* *Independent sessions.* A and B are two `Session` objects on two
  separate connections from the test engine, as in the existing
  `test_ingestion_concurrency.py`. A runs in the test thread and keeps
  its transaction open; B runs its steps one by one, each in a new
  transaction that starts with `SET LOCAL lock_timeout = '2s'` and is
  rolled back afterwards (a 55P03 aborts it).
* *PG-L15.* A calls `_lock_import_run(db, run_id)` and does not commit.
  B step (1), `FOR KEY SHARE`, must return the run row within the lock
  timeout while A's transaction is still open (asserted before A
  rolls back). B step (2), `FOR SHARE`, must fail with
  `LockNotAvailable` (SQLSTATE 55P03). A then rolls back.
* *PG-L15n (negative control).* A takes the row with raw
  `SELECT id FROM import_runs WHERE id = :id FOR UPDATE` and does not
  commit; B step (1) must fail with 55P03. Without this control a
  passing PG-L15 could not be distinguished from a test that cannot
  see the conflict.
* *Why this proves the lock mode* [PostgreSQL row-lock conflict table,
  to be confirmed by the test]: `FOR KEY SHARE` conflicts only with
  `FOR UPDATE`; `FOR SHARE` conflicts with `FOR NO KEY UPDATE` and
  `FOR UPDATE`. Step (1) succeeding excludes `FOR UPDATE`; step (2)
  failing shows that A holds a lock at least as strong as
  `FOR NO KEY UPDATE` (it excludes no lock, `FOR KEY SHARE` and
  `FOR SHARE`). Together they identify `FOR NO KEY UPDATE`, the mode of
  W1. PG-L15n shows that the same steps detect the old `FOR UPDATE`.
  PG-L2 and PG-H12 prove serialisation, which `FOR UPDATE` also gives;
  they cannot tell the two modes apart.
* *Why no request registration or scope table is needed.* A foreign-key
  check of an insert into a referencing table takes `FOR KEY SHARE` on
  the referenced row; that is the lock a future request insert would
  take on the run row (KS-run, 6.1). PG-L15 takes that lock mode
  explicitly with raw SQL instead of through a real foreign key, so it
  needs neither `external_api_requests` nor the scope tables of WP2/WP3.
  It does not prove that the real foreign-key path behaves the same in
  this code base; that stays for PG-L1 and PG-L1n (WP3, O-10).

**PG-L4 in detail** [revised 2026-12-22; Proposal, WP4; written and
passed in WP4, including the gate variant]. *The original version gave insufficient proof:* A held L-scope in
a gate of **another** row, so nobody locked the referenced `completed`
row and B could never wait, whatever the lock modes; and a real outcome
insert cannot be used while a finish is open, because the outcome
trigger needs a committed `completed` request and, at commit, a final
run (`external_catalog_import_outcomes_check_run`,
`backend/app/models/external_api.py`).

* *Setup* (committed before the sessions start): a source with its
  scope link and a running run; one request planned and gated through
  the register, so it is `sending`.
* *A* calls the real register `finish_completed` for that row; a test
  hook in the register pauses it after its `UPDATE ... SET status =
  'completed' ... WHERE id = :id AND status = 'sending'` and before its
  commit (no hand-written copy of the statement, which could drift from
  the code). The test asserts that A is open: `pg_stat_activity` shows
  A's backend `idle in transaction` with a transaction id.
* *B (1), the real foreign-key path*: in its own transaction with `SET
  LOCAL lock_timeout = '2s'`, B inserts a row into
  `external_catalog_rejected_records` referencing `(request_id,
  import_run_id)` of that request (foreign key
  `fk_external_catalog_rejected_records_request_run`, which takes `FOR
  KEY SHARE` on the request row; the table has no status trigger). It
  must succeed while A is still open; B rolls back.
* *B (2), proof that A really locks the row*: `SELECT id FROM
  external_api_requests WHERE id = :id FOR SHARE` in a new transaction
  with the same lock timeout must fail with `55P03`. Without this step a
  passing (1) could mean that A held no lock at all.
* *Variant for the gate*: the same three steps with A paused in the
  gate's `UPDATE` `planned → sending` of a row whose test policy assigns
  a non-empty `class_slot`; it shows that the partial unique index
  `ux_external_api_requests_class_slot` does not turn the update into a
  `FOR UPDATE` lock (PostgreSQL counts only non-partial unique indexes as
  key columns; to be confirmed by the test).
* *End*: A rolls back (or commits) after B's assertions; afterwards the
  request row is unchanged (rollback) or `completed` (commit), and no
  rejected row from B remains (B rolled back).
* *Negative control PG-L4n*: A takes raw `SELECT ... FOR UPDATE` on the
  request row; B (1) must fail with `55P03`.

Heartbeats in PG-U tests are set relative to the database clock
(`clock_timestamp() - interval ...`), never with a fake application clock (F7, decision 69).

### 6.7 Database clock in the services [Approved, decisions 69 and 78; Proposal: code]

* A helper `_db_now(db) -> datetime` runs `SELECT clock_timestamp()` in
  the caller's transaction. It is called **after** the run lock in
  every service method that writes a run timestamp, so the value is
  read while the writer holds the run lock and serialised writers
  cannot interleave their clocks.
* **All run lifecycle timestamps from the database clock** [Approved,
  decision 78]:

  | Method | Writes | Rule |
  | --- | --- | --- |
  | `start_import_run` | `started_at`, `heartbeat_at` | both `= _db_now` (one value) |
  | `resume_import_run`, `heartbeat_import_run`, `register_failed_record`, `ExternalRecordService.register_payload` | `heartbeat_at` | `_touch`: `heartbeat_at = max(heartbeat_at, _db_now)` (only forward) |
  | `complete_import_run`, `fail_import_run`, `_mark_failed` (also used by `fail-stale`) | `completed_at` | `completed_at = max(_db_now, started_at, heartbeat_at)` |

  **Existing checks stay valid**, also if the database clock steps
  back: `ck_import_runs_heartbeat` (`heartbeat_at >= started_at`) holds
  because the first heartbeat equals `started_at` and heartbeats only
  move forward; `ck_import_runs_period` (`completed_at >= started_at`)
  holds because of the `max`; the heartbeat guard of
  `import_runs_guard_update` (never backwards) holds because of
  `_touch`. `_assert_not_before_start` can no longer fail through a
  clock difference and stays as a defensive check. No table,
  constraint or trigger changes.
* The `now` parameters of these methods no longer influence any run
  timestamp. They stay only for business values: `retrieved_at` of
  observations (a fact of the retrieval, caller's clock), and in the LL2
  importer the windows, checkpoints and the clock-skew check against
  the server's `Date`. No `now` parameter is used for a run timestamp,
  a heartbeat or a stale decision.
* **No comparison of `retrieved_at` with `started_at`** [Approved, D27,
  decision 96, 2026-12-22; finding B1 of the WP1 final review; design
  document 17.1, 17.22]. Today `register_payload` refuses
  `retrieved_at < run.started_at` with `ServiceValidationError`
  (`ingestion_service.py:874`). Decision text (identical in design
  document 17.22):

  > **D27 (decision 96): no comparison of `retrieved_at` with
  > `run.started_at`.** After WP1 `started_at` comes from the PostgreSQL
  > database clock (decision 78), while `retrieved_at` stays a time
  > supplied by the caller. These clocks can legitimately differ, and
  > the comparison must not refuse a valid registration. Therefore:
  >
  > 1. the validation in `ExternalRecordService.register_payload` that
  >    refuses `retrieved_at < run.started_at` is removed;
  > 2. `retrieved_at` is kept as the provenance time of the
  >    observation;
  > 3. no alternative comparison between the application clock and the
  >    database clock is introduced;
  > 4. all other validations and the registration behaviour stay
  >    unchanged;
  > 5. the affected tests are adapted so that they prove this
  >    semantics; the corresponding test expectation is proven by PG-K7;
  > 6. the test consequences are recorded in the regression table of
  >    the implementation design 6.7 and in the WP1 acceptance criteria
  >    of its 1.1.
  >
  > No other validation rule changes.

  Elaboration [Proposal]: `retrieved_at` stays the caller's clock, or
  the service's application clock when no `now` is passed, as today;
  the alternative comparison is introduced neither in `register_payload`
  nor elsewhere; the unchanged validations and behaviour are the run
  lock, the `running` check, the entity-type check, hashing, record and
  payload reuse, observations, counters and `_touch`. PG-K7 and the
  table below give the test consequences.
* `find_stale_import_runs`/`fail_stale_import_runs` compute the cutoff
  in SQL (`clock_timestamp() - :stale_after`), not in Python (WP1). The
  re-check of `fail_stale_import_runs` after its run locks uses the
  **same** database-clock cutoff, not a caller's `now`, and the runs it
  fails go through `_mark_failed`, whose `completed_at` (and its
  `_assert_not_before_start`) use `_db_now` as in the table above. The
  existing fallback `coalesce(heartbeat_at, started_at)` stays in both
  methods until WP5 (decision 68, 6.5); it is not removed in WP1. The
  per-run `fail_stale_import_run` with the shared `stale_run_predicate`
  replaces them in WP5 (section 7.1). *D32 (decision 122):* the
  per-run method replaces `fail_stale_import_runs`;
  `find_stale_import_runs` is kept as a read-only diagnostic and uses
  the same shared query builder, without `coalesce`. In WP5 the stale
  re-check reads a fresh `clock_timestamp()` after the scope and run
  locks instead of the WP1 cutoff.
* The ingestion services are only used against PostgreSQL (the SQLite
  tests in `test_ingestion_units.py` do not call them), so
  `clock_timestamp()` needs no SQLite variant.

**Consequences for the existing tests** [Approved rule, decision 69:
no decision combines a fake application clock with the database clock]:

| Test file | Today | Consequence |
| --- | --- | --- |
| `test_ll2_importer.py` (20) | passes `now=self.clock()` (fixed `NOW` = 2026-12-21 12:00 UTC) to start, heartbeat, complete and fail; asserts reports, counts, findings, warnings, checkpoints, not run timestamps (no `started_at`/`completed_at`/`heartbeat_at` assertion in any `test_ll2_*.py`) | expected results unchanged; the fake clock keeps driving windows, checkpoints and `retrieved_at`; run timestamps become real database times. This holds **only because the `retrieved_at` validation is removed**: `NOW` lies before the database time of `started_at`, so with the validation every `register_payload` of these tests would raise `ServiceValidationError` (also LL2-I1 and LL2-I11). WP1: no setup change. WP6: the register fake and the heartbeat hook of section 6.8. The order of HTTP calls in a lookup batch is unchanged, so `FakeLL2` response sequences stay valid |
| `test_ll2_cli.py::test_fail_stale` | backdates a run with `start_import_run(now=NOW - 2 h)` and calls `fail_stale_command(db, timedelta(minutes=30), now=NOW)` | rewritten: a stale `running` run is prepared with a raw `INSERT` (`started_at = heartbeat_at = clock_timestamp() - interval '2 hours'`; inserts are not guarded, while an `UPDATE` may not move a heartbeat back); `fail_stale_command(db)` without threshold or `now`, threshold from test settings; the asserted texts stay |
| `test_ll2_cli.py` status tests | `status_command(..., now=NOW)` for checkpoint ages | unchanged (business clock) |
| `test_ll2_client.py` (17) | no database | unchanged in WP1; the heartbeat hook fake comes with WP6 |
| `test_ingestion_postgres.py`, `test_ingestion_concurrency.py`, `test_ingestion_fingerprint.py` | 23 lines assert `started_at`, `heartbeat_at` or `completed_at` against injected times (for example `test_ingestion_postgres.py:299, 350, 637, 648`; `test_ingestion_concurrency.py:182, 212, 216, 219, 241`); `fail_stale_import_runs(..., now=...)` at `test_ingestion_postgres.py:668` and `test_ingestion_concurrency.py:338` | rewritten: values are asserted against `clock_timestamp()` read in the test before and after the call (and ordering), stale runs are prepared by raw `INSERT` relative to `clock_timestamp()` |
| `test_ingestion_postgres.py::test_retrieved_at_is_set_by_the_service` | creates a run with `started_at = at(10)` and expects `ServiceValidationError` for `register_payload(..., now=at(5))` ("before the run started"); then checks `retrieved_at == at(11)` and the default clock | rewritten as **PG-K7**: the run is started through the service (database clock); `register_payload(..., now=...)` with a fixed time earlier than `started_at` must **succeed** and store exactly that `retrieved_at`; the default-clock part stays. This is the only existing expectation that changes from a refusal to an acceptance |
| tests in `test_ingestion_postgres.py`, `test_ingestion_concurrency.py`, `test_ingestion_fingerprint.py` that start a run and register payloads with `T0`-based times (`T0` = 2026-12-01) | `retrieved_at` later than an injected `started_at` | no rewrite for the registration itself: with the validation removed the registrations pass although `started_at` is now a later database time; their assertions on `retrieved_at`, observations, counters and payload reuse stay as they are. Only their run-timestamp assertions are rewritten (row above) |

A helper in `tests/ingestion_support.py` (for example
`insert_running_run(db, source_id, heartbeat_age)`) prepares runs with
database-relative timestamps. Pure time rules (17:00 UTC, UTC-day slot,
windows) are tested through `decision.decide` with explicit times.

### 6.8 Committed heartbeats before long HTTP waits [Approved, decisions 79 and 80; Proposal: code]

**Work-package split** [Proposal, section 1.1]. This section describes
the target state after WP6. In **WP1** only `commit_heartbeat` with the
XID sentinel and `HeartbeatBoundaryError` is introduced and tested on
its own (PG-H7, PG-H8, PG-H13); no importer calls it. The heartbeat
hooks `before_attempt` and `on_body_progress`, and every real call of
`commit_heartbeat` from the LL2 importer (including from the existing
`on_wait`), are wired in only in **WP6**. Until WP6 the existing
`on_wait` heartbeat commit stays unchanged (only its timestamp now
comes from the database clock, W2). The existing problem that `on_wait`
can commit inside a lookup batch with uncommitted writes is solved only
by the restructured lookup batch of decision 80 in WP6; wiring the
sentinel in before that would turn such a commit into a run failure.
Where the text below says "the importer's structure guarantees" or
"now with the boundary check", it means the state after WP6.

**Problem (fact).** The gate and `fail-stale` read the committed
`heartbeat_at`. Today a heartbeat is written only when the importer
writes data (`register_payload`, `register_failed_record`) or waits
(`on_wait`), and becomes visible only at the next commit. In
`_lookup_batch` (up to 50 lookups, each up to three attempts with a
60-second read timeout) no heartbeat is committed between the batch's
start and its commit, and window splits and counts write nothing at
all. A live run can therefore look stale.

**Rule.** A heartbeat is committed by the importer's own session
before every HTTP attempt, periodically while a response body is read,
and (as today) while waiting. It is never written by a second session:
while the importer holds the run lock (`FOR NO KEY UPDATE`, from a
data write), an `UPDATE` of the run row from another session would
wait for the importer itself, a hang PostgreSQL cannot detect.

**Safe commit boundary** [Approved requirement, decision 79]. A
heartbeat may only be committed at a safe transaction boundary: the
importer's transaction must contain no uncommitted data and hold no
row lock. After WP6 the importer's structure guarantees this (every
heartbeat point lies after a commit, section 6.8 phases), and a database
**sentinel** checks it as a conservative, fail-closed guard, because
flushed writes are invisible to `Session.new`/`dirty`:

```python
def commit_heartbeat(
    db: Session,
    run_id: int,
    registry: AdapterRegistry | None = None,
) -> None:
    xid = db.scalar(text("SELECT pg_current_xact_id_if_assigned()"))
    if xid is not None:              # a transaction id was assigned at some point in this transaction
        raise HeartbeatBoundaryError(run_id)   # fail closed: never risk committing half a batch
    # Same constructor as today: ImportRunService(db, registry=None)
    # falls back to the module's adapter_registry.
    ImportRunService(db, registry).heartbeat_import_run(run_id)   # run lock, _touch(_db_now)
    db.commit()
```

The function lives next to the existing services in
`backend/app/services/ingestion_service.py` (section 14). Unlike the
services, which only flush, it commits on purpose: it is called only by
the importer at a safe boundary in its own session (WP6), never by a
service method. `registry` is optional and passed through to the
existing `ImportRunService` constructor; the LL2 importer passes the
registry it already uses.

**Semantics of the sentinel** [Clarified, decision 89; PostgreSQL
behaviour to be proven]:

* `NULL` means that **no transaction id has been assigned** in the
  current transaction. PostgreSQL assigns one at the first row write
  and at the first row lock (`SELECT … FOR UPDATE / FOR NO KEY UPDATE /
  FOR SHARE / FOR KEY SHARE`, which set `xmax`), also when that
  happens inside a savepoint (the top-level transaction then gets an
  id as well). Plain reads assign none. So `NULL` implies that the
  transaction has written no row and taken no row lock, which is what
  the boundary needs.
* A non-`NULL` result does **not** prove that uncommitted writes or
  relevant locks exist *now*. An id, once assigned, stays assigned for
  the rest of the transaction: for example after a write inside a
  savepoint that was rolled back (`ROLLBACK TO SAVEPOINT`), the write
  is gone, its row locks are released, and the id remains.
* The sentinel does **not** detect locks that assign no transaction
  id, such as table-level locks (`LOCK TABLE`) or advisory locks; the
  importer takes neither, and they are not relevant to the boundary
  (the run-row lock is a row lock).
* It is therefore **not** an exact detector of uncommitted writes or
  locks. It is used only as a conservative guard: `NULL` → the
  heartbeat may be committed; non-`NULL` → refuse, even when the
  transaction would in fact have been safe to commit. A refusal raises
  `HeartbeatBoundaryError` (category `internal_error`): nothing is
  committed, the importer rolls back its transaction and fails the run
  with `internal_error`, as for any internal error. In the designed
  flow a refusal does not occur, because every heartbeat point follows
  a commit or a rollback (which start a new transaction without an
  id); a refusal therefore signals a code path that violates the
  boundary, or a false positive such as a rolled-back savepoint write
  without a following commit. Both are made visible instead of being
  committed.

The behaviour (id assignment by writes and row locks, persistence after
a savepoint rollback, `NULL` after plain reads and after a new
transaction) is a PostgreSQL property that is **to be proven** by
PG-H7, PG-H8 and PG-H13 in this code base. The function requires
PostgreSQL 13 or later (O-30, section 6.10; it is available on the
supported PostgreSQL 16, see the PostgreSQL 16 policy there). The heartbeat itself
takes the run lock in the importer's own session and releases it at
the commit, so it never competes with a lock the importer holds.

**Hooks in the client** (WP6; both call `commit_heartbeat`):

| Hook | When | Pacing |
| --- | --- | --- |
| `before_attempt` | before `plan` of every HTTP attempt (data requests and `/api-throttle/`) | every attempt |
| `on_body_progress` | while a streamed body is read (section 9.4) | at most every `HEARTBEAT_INTERVAL_SECONDS` (60 s), measured with a monotonic process clock; it decides only *when* to write, never whether a run is stale |
| `on_wait` (existing) | during rate-limit waits | every 60 s chunk, as today; from WP6 through `commit_heartbeat` with the boundary check (unchanged until then) |

The maximum gap between two committed heartbeats and the start-up
check against the stale threshold are worked out in section 6.10 (O-31).
(The earlier estimate of about 130 s in this section was too low: it
left out the pool and write timeouts and the backoff; see 6.10.)

**Restructured lookup batch** [Approved, decision 80; WP6]. Every other LL2
HTTP call already happens with no uncommitted writes (`_walk` and
`_paged_pass` commit after every page; counts and window splits write
nothing). `_lookup_batch` is the only call site with writes before
further HTTP calls. It becomes:

| Phase | HTTP | Database | Transaction state |
| --- | --- | --- | --- |
| A | id lookup; one detail request per missing id (`launch_detail`) | none; lookup failures and `NOT_FOUND_AT_SOURCE` findings collected in memory | no writes (heartbeat commits allowed) |
| B | none | in the original order: failed records for lookup failures, then `_register_launch` for every returned launch (savepoint per launch, as today); scope candidates and `OUT_OF_SCOPE` (`net`) findings determined from the registration results (as today) | one data transaction, then **commit** |
| C | scope check (`launch_scope_check`) for the candidates | none; `MISSED_BY_LISTING` warnings and `OUT_OF_SCOPE` (`listing_filter`) findings in memory | no writes |

Explicit change of transaction semantics: phase B commits **before**
phase C; today the batch commits after the scope check. A failure of
the scope-check request now leaves the batch's registrations, payloads
and failed records committed in the failed run, exactly as windows and
batches committed earlier already stay today; a retry run sees them as
`duplicate`. Unchanged: the HTTP calls and their order and parameters,
the candidate set (still decided after registration, because a launch
whose registration fails is not a candidate), registration order,
counters, findings and warnings and their order, checkpoints, run
outcomes. Integrity of collected data: observations and payloads are
written only in phase B, each launch in its own savepoint as today, and
committed together; no heartbeat commit can fall inside phase B,
because the boundary check would refuse it.

The existing `on_wait` commit is covered by the same rule: after the
restructuring no wait happens with uncommitted writes, and the
boundary check turns any future violation into a loud error. This
removes an existing case in which a 429 wait during a lookup batch
committed half a batch.

**Space-Track.** The same hooks and boundary apply: login, `whoami`,
`satcat_full` (a large streamed body) and logout happen with no
uncommitted data writes; the SATCAT storage batches (section 10.2)
write and commit after the HTTP exchange; a heartbeat is committed
before the in-memory validation step.

**Own run ended.** `heartbeat_import_run` refuses a run that is no
longer `running` (`ServiceConflictError`). Raised from
`before_attempt`, `on_body_progress` or `on_wait`, it is mapped to the
outcome of decision 81 (section 9.6): no request is planned or sent,
`internal_error` with `import_run_not_running`, run unchanged,
non-zero exit.

### 6.9 PostgreSQL tests for heartbeat visibility (O-27; none run yet)

Tests use small settings with the production ratio (for example
threshold 6 s, heartbeat interval 0.5 s, read timeout 1 s), a
`MockTransport` whose handler can block on an event (to keep an HTTP
call open), and real time; heartbeats and staleness use the database
clock only.

| ID | Prepared | Sessions / threads | Tested | Expected | Prevents |
| --- | --- | --- | --- | --- | --- |
| PG-H1 | reconciliation run with a lookup batch of many missing ids; transport delays each detail request so the batch lasts longer than the threshold | importer thread; observer session | long batch, heartbeats committed | the observer sees `heartbeat_at` advance during phase A; its age never exceeds the bound of section 6.8 | a live run looking stale |
| PG-H2 | as PG-H1; transport blocks one detail request until released | observer reads `heartbeat_at` while the request is blocked | heartbeat visible before the wait | the committed heartbeat is newer than the start of that request's attempt, and older than the threshold | uncommitted heartbeats |
| PG-H3 | as PG-H2; a second source in the same scope with a running run | second source's register gates a request while the first run's request is `sending` and blocked | gate judges the first run alive | `ALLOW` (not D13); the first run's row counts but does not block | spurious D13 refusals |
| PG-H4 | as PG-H2 | `fail-stale` runs while the importer holds **no** run lock (phase A) | heartbeat, not the lock, protects | run not failed, request untouched | `fail-stale` interrupting a healthy run |
| PG-H5 | as PG-H2, at a moment the importer holds the run lock (phase B) | `fail-stale` | `SKIP LOCKED` | run skipped, no wait, no deadlock | — |
| PG-H6 | importer stopped mid-batch (thread abandoned with a request `sending`, session closed without commit) | after the threshold: gate of the second source, then `fail-stale`, then the gate again | real stale run | first gate refuses (D13); `fail-stale` fails the run (`interrupted`) and makes the row `unknown`; second gate `ALLOW` | unrecovered dead runs |
| PG-H7 | importer session after a data write (insert) and after `_lock_import_run` without a write | `commit_heartbeat` | boundary check | `HeartbeatBoundaryError`, nothing committed (negative controls); a read-only transaction passes | half-committed batches |
| PG-H8 | session that only ran `SELECT` / that ran `SELECT ... FOR NO KEY UPDATE` / `FOR SHARE` / `FOR KEY SHARE` / a write inside a savepoint that was released; and a new transaction after `COMMIT` and after `ROLLBACK` | `pg_current_xact_id_if_assigned()` | the PostgreSQL property the sentinel relies on | NULL / not NULL / not NULL / not NULL / not NULL; NULL after `COMMIT` and after `ROLLBACK` | a sentinel that misses row locks or savepoint writes |
| PG-H9 | two `fail-stale` workers and a live importer heartbeating, plus a really stale run in the same scope | concurrent threads | concurrent recovery | the stale run is failed once, the live run never; no deadlock (no `deadlock_timeout` error), no wait longer than the lock timeout | deadlocks, double recovery |
| PG-H10 | as PG-H1; the scope-check request fails (transport) after phase B | importer | changed commit point | the batch's registrations and failed records are committed, the run is `failed`; a retry run records them as `duplicate` | undocumented semantics |
| PG-H11 | run failed by `fail-stale` while the importer is in phase A | next `before_attempt` | own run ended | no request row planned; `internal_error`, `import_run_not_running`; run row unchanged; non-zero exit | heartbeats on ended runs |
| PG-H12 | importer heartbeat and a concurrent `complete_import_run`-like writer of the same run (raw SQL holding `FOR NO KEY UPDATE`) | heartbeat waits | serialisation | heartbeat waits until the holder commits (proven via `pg_stat_activity`), then proceeds | lost updates of the run row |
| PG-H13 | importer session: `SAVEPOINT`, insert (for example a failed record), `ROLLBACK TO SAVEPOINT`, no commit | `commit_heartbeat` | conservative refusal of the sentinel (decision 89) | `pg_current_xact_id_if_assigned()` is not NULL although the write was rolled back and no row lock is held; `commit_heartbeat` raises `HeartbeatBoundaryError`; nothing is committed (the heartbeat value is unchanged when read from another session); after the importer's rollback the run fails with `internal_error`. The test documents this false positive as expected behaviour | a sentinel presented as exact |
| PG-H14 | server version reported below / at / above `130000` (version check function fed with the value read from `current_setting`, plus one real call against the test database) | start-up check (O-30) | minimum version | refuse with `configuration` error below 13; pass at 13 and on the test database (PostgreSQL 16) | running on a server without `pg_current_xact_id_if_assigned()` |
| PG-H15 | settings with `stale threshold < 2 · B` (for example read timeout 900 s with the default threshold) and with the defaults | start-up check (O-31) | margin rule | refuse with `configuration` error naming the values; defaults pass and the assumptions warning is logged | silently accepting an unsafe configuration |

### 6.10 Start-up checks: PostgreSQL version and heartbeat margin (O-30, O-31)

**O-30, minimum PostgreSQL version** [Decided, decision 90].

Facts from the repository: the development database is
`postgis/postgis:16-3.4` (`docker-compose.yml`), and the documented
PostgreSQL test database uses the same image (`docs/data-model.md`,
"PostgreSQL tests"). That is PostgreSQL 16. No other version is named
anywhere in the repository documentation or configuration, and **no
general minimum PostgreSQL version of the project is declared**; no
production database version is recorded.

Choice: the new ingestion register requires **PostgreSQL 13 or
later**, the version that provides `pg_current_xact_id_if_assigned()`.
No compatibility implementation with the deprecated
`txid_current_if_assigned()` is built, because no supported
environment older than 13 is documented. This sets a requirement for
this feature; it does not claim an existing project-wide minimum
version. **Start-up check** [Proposal: code]: before an importer
(LL2 or Space-Track) creates or starts a run, it reads
`current_setting('server_version_num')::int` and refuses with a
`configuration` error below `130000`, naming the found version. The
check runs once per process, in its own read-only transaction. If a
deployment older than 13 must be supported later, that is a new
decision (compatibility implementation or upgrade).

**PostgreSQL 16 policy** [**Approved — project owner decision**,
2026-12-23; replaces decision 90 as the supported-version statement;
design document 17.31]. PostgreSQL 16 is the **only officially supported
database version for the first release** of Constellation Monitor.
(1) PostgreSQL 16 stays the primary development and test environment.
(2) No compatibility with several PostgreSQL major versions is
guaranteed. (3) PostgreSQL 13 is not a supported version and is not set
up as a test environment; "PostgreSQL 13 or later" above and the
PostgreSQL 13 references elsewhere in this document are history as a
support or test requirement. (4) Every WP6b acceptance test runs on
PostgreSQL 16, including BG-7, BG-9, BG-13 and BG-14. (5) A future move
to a newer PostgreSQL version gets a separate compatibility check at
that time. (6) The code keeps to standard SQL and common PostgreSQL
functionality where reasonably possible, so later upgrades are not made
harder than necessary. *Availability is not support:* that
`pg_current_xact_id_if_assigned()` exists from PostgreSQL 13 on is a
fact about the function (it is available on PostgreSQL 16 and is still
used, unchanged); it is not a requirement to support PostgreSQL 13. The
start-up check described above (threshold `130000`, PG-H14, 6.11.9.12)
is unchanged by this policy: it guards the availability of the
function; whether its threshold should also enforce the PostgreSQL 16
policy is an open point for the owner, not decided here.

**O-31, heartbeat margin** [Decided structure, decision 91; values
below are from the repository; the bound is conditional, O-32].

Values from the repository:

| Value | Source | Default |
| --- | --- | --- |
| connect timeout | `LL2Settings.connect_timeout_seconds` (`LL2_CONNECT_TIMEOUT_SECONDS`) | 10 s |
| read timeout | `LL2Settings.read_timeout_seconds` (`LL2_READ_TIMEOUT_SECONDS`) | 60 s |
| write and pool timeout | `httpx.Timeout(read_timeout, connect=connect_timeout)` in `LL2Client` sets write and pool to the read value (httpx semantics; to be confirmed by a unit test that reads the client's `timeout`) | 60 s each |
| heartbeat interval, wait chunk | `HEARTBEAT_INTERVAL_SECONDS` in `client.py`; `_wait` calls `on_wait` before each chunk of at most that length | 60 s |
| backoff before attempt 2 / 3 | `BACKOFF_BASE_SECONDS · 2^(n−1) + jitter`, `jitter = random.random()` (< 1 s), `MAX_ATTEMPTS = 3` | < 2 s / < 3 s |
| longest rate-limit wait | `max_rate_limit_wait_seconds` | 3,600 s, but split into 60 s chunks with a heartbeat each |
| stale threshold | central setting (decision 67) | 30 min = 1,800 s |

Gap components between two committed heartbeats of a live run:

| Phase | Bound from configuration | Default |
| --- | --- | --- |
| before headers (heartbeat at `before_attempt`, then `plan`, gate, send) | pool + connect + write + read timeout, **assuming the headers arrive within one read operation** | 190 s |
| during a streamed body | heartbeat interval + read timeout (one chunk read after the last progress heartbeat) | 120 s |
| during a rate-limit wait | wait chunk | 60 s |
| between a failed attempt and the next `before_attempt` | maximum backoff | < 3 s |

Configured bound `B = max(before headers, body, wait) + maximum backoff`
= 190 s + 3 s = **193 s** with the defaults. **Start-up validation**:
the importer refuses to start (`configuration` error naming the values)
unless `stale threshold ≥ 2 · B`; defaults: 1,800 s ≥ 386 s, satisfied
with a wide margin. `B` is computed from the client's actual timeout
object and constants, so changed environment values (for example
`LL2_READ_TIMEOUT_SECONDS=900`) are checked as well. The same rule
applies to the Space-Track client once its timeouts exist; no
Space-Track values are assumed here.

**Why `B` is not a proven maximum (O-32, open).** The repository does
not allow a reliable upper bound:

1. httpx timeouts apply **per operation**, not per request: the read
   timeout limits each wait for data, so a server that sends header
   bytes slowly, each within the read timeout, can keep the phase
   before headers going longer than `B`. During the body this is
   covered by the progress heartbeat; before the headers no hook runs.
2. The register transactions before sending (`plan`, the gate) wait
   for the account-scope lock without a lock timeout; their duration is
   bounded only by the other register transactions of the scope.
3. Database work between heartbeats (lookup-batch phase B, SATCAT
   storage batches, in-memory validation) has no configured bound; no
   database margin value exists in the repository, and none is
   invented.

Therefore the start-up validation does **not** declare a configuration
safe. It refuses every configuration that fails even the conditional
bound, and on every start it logs that the check rests on assumptions
1–3 (until O-32 is decided). In addition [Proposal], the importer
measures with a monotonic process clock the time since its last
committed heartbeat; when a gap exceeds half the stale threshold it
logs an error with run id and gap, so a violated assumption becomes
visible. *(2026-12-28: this runtime gap monitor is WP6 work without a
sub-phase; not in WP6b.4 and not assigned to WP6b.5; 6.11.9.18 (2).)* Possible ways to close O-32, each a separate decision because
it changes behaviour: a total deadline per attempt until the headers
arrive; a lock timeout for register transactions; a heartbeat inside
long database phases.

The approved direction for O-32 (design document 17.15, D25) combines
all three; the bounds, the recomputed gap and the refined start-up
acceptance are worked out in 6.11, which takes precedence over this
paragraph where they differ.

### 6.11 Bounded heartbeat gap (O-32) [Approved direction, D25, decisions 92–94; values of `L`, `D_h`, `W`, connect and read timeout and the handling of `P` Approved by D28; other mechanisms Proposal or open]

**Approved direction** (design document 17.15, decision 92): the gap
between two committed heartbeats is bounded by the combination of
(1) a total HTTP deadline until the response headers arrive, (2) a
bounded wait for the account-scope lock, and (3) bounded database
phases with heartbeats at safe transaction boundaries; the maximum gap
is recomputed from these bounds (6.11.4), and the start-up check
accepts a configuration only when the relevant bound demonstrably fits
the stale threshold with the approved margin of factor 2 (decision 93,
6.11.5). A refused or timed-out lock always fails closed: no HTTP
request without a successfully committed gate (decision 94). The
request status semantics (decisions 71, 72, 82), the retry rules
(decisions 52, 53, 58, 73, D6), D13, D14 and D21–D24 are unchanged.

**Values and choices decided by D28** (design document 17.23,
2026-12-22) [Approved]:

| # | Decision | Replaces in this section |
| --- | --- | --- |
| 97 | request-governance lock timeout `L` = `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, default 10 s, configurable, **per lock acquisition** (not a transaction deadline), in WP4 (register, gate), WP5 (recovery, backstop) and WP7 (unblock); fail closed, no automatic gate retry, `RequestRegisterLockTimeout` | the proposal and "To decide" of 6.11.2 (O-32d; O-32e in part) |
| 101 | the importer's own transactions get their **own**, independently configurable lock-timeout setting, not derived from `L`; name and value are **open** (O-40; *decided since, 2026-12-23, WB-5: `INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS`, 30 s*) | the last paragraph of 6.11.2 ("the same `lock_timeout` is set in the importer's own transactions") |
| 102 | total HTTP deadline `D_h` = **190 s, including the watchdog** | "Value [To decide, O-32b]" of 6.11.1 |
| 103 | initial transaction budget `W` = **150 s**; an initial operational bound, not an empirically proven optimum; WP6 may evaluate it after measurements and propose a change, which needs an explicit decision | "Transaction budget [To decide, O-32f]" of 6.11.3 and route (a) of 6.11.5 |
| 104 | connect timeout = **10 s**; it bounds only the establishment of the connection (code **O-32j**) | — (equals the existing LL2 default) |
| 105 | read timeout = **30 s**; the total deadline of 190 s including the watchdog stays leading (code **O-32k**; applicability O-39) | `r` = 60 s (Existing) in 6.11.4 |
| 106 | heartbeat gaps are accepted as a **monitored operational risk** (O-32h): a missing heartbeat is stale; the watchdog bounds the HTTP call at 190 s; a process crash or a long database blockage can temporarily leave an unresolved `sending` registration, which the WP5 backstop recovers; no guarantee is claimed that gaps cannot occur | the open choice of O-32h (6.11.4, 6.11.5) |
| 107 | the transaction-budget mechanism and PG-G9 are not part of WP4 but of WP6; `W` is fixed before WP6 (by decision 103) | the WP4 placement of PG-G9 and of the budget hook (1.1, 14) |

**Points where D28 and this section do not yet line up** (recorded,
not resolved here; section 13):

* *Codes.* In this document O-32a is the **mechanism** of the header
  deadline and O-32c the **classification** of an expired deadline
  (6.11.6). The owner recorded the connect timeout under the label
  O-32a and the read timeout under the label O-32c. Decisions 104 and
  105 are recorded by content. *Coding (2026-12-22, D29 round):* to
  avoid two meanings per code, the decided connect timeout is **O-32j**
  (decision 104) and the decided read timeout **O-32k** (decision 105);
  O-32a and O-32c keep this document's meaning; no decision is
  renumbered. That the deadline includes a watchdog is
  part of decision 102; the concrete watchdog technique (socket shutdown
  through the httpcore `trace` extension, 6.11.1) stays a proposal to be
  proven by HT-1, HT-2 and HT-4. The classification of an expired
  deadline (this document's O-32c) is **not** decided by D28 and stays a
  proposal to confirm. *Decided since:* the technique by WB-14
  (2026-12-23, amended 2026-12-27) and the classification by WB-16
  (2026-12-23); 6.11.9.9.
* *Scope of the watchdog* (O-32i). Decisions 102 and 106 speak of the
  watchdog bounding the **total runtime of the HTTP call**. 6.11.1 and
  HT-3 bound the time **until the response headers** and leave the body
  to the per-chunk read timeout and progress heartbeats. Which of the
  two is meant is open. *Resolved (2026-12-23, WB-13):* for LL2 the
  whole call including the body (6.11.9.9); Space-Track is outside WP6.
* *Read timeout and existing defaults* (O-39). The existing LL2 default
  is `read_timeout_seconds = 60.0` (`launch_library_2/config.py`), and
  the client builds `httpx.Timeout(read, connect=connect)`, so the pool
  and write timeouts equal the read timeout (6.10). Whether decision 105
  changes the LL2 default (a behaviour change in WP6), applies to the
  Space-Track client, and also changes the pool and write timeouts is
  open. *Resolved (2026-12-23, WB-7):* the LL2 default becomes 30 s and
  write and pool follow it (6.11.9.5); Space-Track is outside WP6.
* *The symbol `r`.* In 6.11.4 `r` is the read timeout per chunk. The
  owner's derivation of `W` uses `r` = 60 s as a safety margin. With
  the decided read timeout of 30 s the formula of 6.11.4 gives a larger
  admissible maximum (`W ≤ 170 s`); `W` = 150 s satisfies both readings
  (6.11.4).

Facts used below [Existing, HEAD `92633a0`]:

* `LL2Client` (`client.py`) builds one `httpx.Client` with
  `httpx.Timeout(read_timeout_seconds, connect=connect_timeout_seconds)`
  (httpx 0.28.1, `backend/requirements.txt`); there is no total
  deadline. `_request` uses `self._http.get`, which reads the whole
  body; retries: `TransportError` and 502/503/504 up to
  `MAX_ATTEMPTS = 3`, 500 up to `MAX_ATTEMPTS_ON_500 = 2`, backoff
  `BACKOFF_BASE_SECONDS · 2^(n−1) + random.random()`; the backoff calls
  no hook.
* No `lock_timeout` or `statement_timeout` is set anywhere in the
  application code; only tests set `lock_timeout = '15s'`
  (`backend/tests/test_ingestion_concurrency.py`). The driver is
  psycopg 3.3.10 with SQLAlchemy 2.1.10.
* Size limits in the code: `MAX_PAGE_SIZE = 100` (`config.py`, the
  page size can only be lowered), `LOOKUP_BATCH_SIZE = 50`
  (`importer.py`), `tie_window_max_passes = 3`,
  `max_requests_per_run = 200`. The number of payload flights and
  issues per launch is **not** limited by the code.
* The importer commits once per page (`_walk`, `_paged_pass`), once per
  lookup batch (`_reconcile`), once at completion (`_complete`), and in
  the failure path (`fail_import_run`); `register_payload` and
  `register_failed_record` touch the heartbeat inside the data
  transaction (`ingestion_service.py`, `_touch`).

#### 6.11.1 Total deadline until response headers [Proposal; value Approved, D28 decision 102; scope for LL2 Approved, WB-13 (O-32i): the whole call, 6.11.9.9]

The timeouts of one attempt, in the order they can occur:

| Timeout | What it limits (httpx semantics) | Today | Bounds the attempt? |
| --- | --- | --- | --- |
| pool | waiting for a free connection from the client's pool | 60 s (= read) | per wait; the client sends one request at a time, so normally no wait |
| connect | establishing TCP and TLS | 10 s | per connection attempt |
| write | each wait until request bytes can be written | 60 s (= read) | per write operation, not in total |
| read | each wait for response bytes | 60 s | per read operation, not in total: a server that sends one byte every 59 s never triggers it |
| **header deadline** (new) | total elapsed time from the start of `send` until the response headers have been parsed | none | **yes**, in total |
| body (after headers) | each chunk wait: read timeout; overall: no deadline | — | covered by the progress heartbeat (6.8), not by a deadline |

**Rule** [Proposal]: every attempt has a total header deadline `D_h`,
measured with a monotonic clock from just before `send` until `send`
returns (headers received). The deadline stops at that moment; the body
is read afterwards under the per-chunk read timeout with progress
heartbeats, exactly as section 9.4 describes. The deadline exists only
to stop a server that answers slowly but always just in time from
stretching the phase before the headers without bound; a body cannot
stretch the gap, because every chunk is followed by a progress
heartbeat once the interval has passed.

**Mechanism** [Proposal, to be proven; O-32a]: httpx 0.28 offers only
per-operation timeouts in the synchronous client. Proposed: a watchdog
timer, started immediately before `send` and cancelled as soon as `send`
returns. The client passes an httpcore `trace` extension with the
request, which reports the connection's network stream once the
connection is established; on expiry the watchdog shuts that socket
down (`shutdown(SHUT_RDWR)`), which makes the blocked read or write in
the client raise a transport exception; the client records that the
watchdog fired and treats the exception as "header deadline exceeded".
Whether shutting the socket down reliably interrupts every blocking
phase (connect, TLS handshake, write, header read) on the supported
platform is **to be proven** (HT-1, HT-2, HT-4). Alternatives, each a
separate choice: (a) `httpx.AsyncClient` under an `anyio.fail_after`
scope (a cancellable total deadline, but a larger change of the client
and importer); (b) a pool timeout lowered so that pool + connect +
write + read itself is the bound (does not help: write and read stay
per operation); rejected: running `send` in a thread that is abandoned
on expiry (the request would continue in the background, possibly
being delivered after the row was finalised).
*Status:* this paragraph is the original proposal, kept as history. The
technique was approved as WB-14 (2026-12-23) and amended on 2026-12-27:
a DNS helper process and an own network backend that registers the
socket before the connect (6.11.9.9, 6.11.9.10). Alternative (a) is no
alternative for the hard deadline: it does not stop a hanging DNS lookup
(measured, 6.11.9.10).

**Value** [Approved, D28, decision 102]: `D_h` = **190 s, including the
watchdog**. Whether the watchdog stops at the response headers (this
subsection, HT-3) or bounds the total runtime of the HTTP call (the
wording of decisions 102 and 106) is open (O-32i; *proposal 2026-12-23,
not approved:* for LL2 the whole call including the body, 6.11.8 (8);
*approved 2026-12-23 as WB-13, 6.11.9.9*).
The configuration
name for LL2 is `LL2_HTTP_DEADLINE_SECONDS` (WB-17, 6.11.9.5); a separate
value for Space-Track is not decided. *Historical proposal (superseded as to the
value and the name):* by default `D_h` = pool + connect + write + read
of the same client (190 s with the defaults), configurable per client
(`LL2_HEADER_DEADLINE_SECONDS`; Space-Track gets its own value with its
own timeouts). Reason: this is exactly the conditional bound of 6.10,
so no attempt that today receives its headers within one read operation
of each phase is cut off, and the deadline only removes the unbounded
case. A smaller value shortens the gap but can stop slow but healthy
requests; that is the owner's choice. The start-up check (6.11.5)
refuses `D_h ≤ 0` and every value for which the margin rule fails.

**When the deadline expires** [Proposal, consistent with decisions 72,
82 and the retry rules; O-32c, approved 2026-12-23 as WB-16]:

| Question | Answer |
| --- | --- |
| possibly sent? | yes: the deadline can expire after request bytes were written (the gate already committed `sending`); no stage is assumed |
| request status | `transport_error` (no headers received, decision 82), `possibly_delivered = true`, `error_category = 'network'`, summary `http_deadline_exceeded` (WB-16; without the exception type); never `not_sent` (design document 7.1) and never `transport_error` with `possibly_delivered = false`, because non-delivery is not proven (decision 72) |
| counts for rate limiting? | yes, through the counting predicate (`transport_error` with `possibly_delivered`) |
| retry? | LL2: handled exactly like any `httpx.TransportError` before headers today (a `ReadTimeout` that ends a slow header trickle is retried as a network error): a new attempt with its own row, `retry_reason = 'network_error'`, up to `MAX_ATTEMPTS`, with the existing backoff [Approved, decision 58; unchanged]. Space-Track: no automatic retry (D6). No retry rule changes; treating the deadline differently from a read timeout would be a separate decision |
| run outcome | as for a transport error today: after the last attempt `LL2NetworkError` → run `failed`, `network` |
| `unknown`? | only if the client cannot classify the exception (decision 71); a watchdog expiry it caused itself is classified, so it is not `unknown` |

#### 6.11.2 Bounded wait for the account-scope lock [Approved, D28 decisions 97 and 101; completion guard Approved, D33 decisions 134, 135; failure transition Decided, D34 decision 142; effect on the run otherwise Proposal]

**Who takes L-scope** [from 6.1, 6.2]: the gate (and the refusing gate
that writes `not_sent`), `mark_not_sent`, every finalisation
(`finish_completed`, `finish_transport_error`, `finish_unknown`, with
the auth events for Space-Track), stale-run recovery, the backstop, and
the unblock; from WP6a also the terminal transition guard in the
importer's session: completion [Approved, D33, decisions 132, 134] and
failure [Decided, D34, decisions 141, 142]; 6.12. Lock order unchanged:
account scope → source (not needed by register transactions) →
ImportRun; unblock: scope → user row; terminal transition guard: scope → run.

**Who can hold it, and for how long**: only these short register,
recovery, unblock and (from WP6a) terminal-transition-guard transactions (no
HTTP inside any of them); in
addition, a source-registration transaction holds `FOR KEY SHARE` on
the scope row (FK check of the link insert), which conflicts with the
gate's `FOR UPDATE` until that transaction commits; and the downgrade
migration takes `ACCESS EXCLUSIVE` on the request tables (section 11),
blocking every register transaction while it runs. None of these is
bounded in time by the code today.

**Rule** [Approved, D28, decision 97]: every register (WP4), recovery and
backstop (WP5) and unblock (WP7) transaction starts with the
transaction-local lock timeout `L` from
`INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, set with
`SELECT set_config('lock_timeout', :lock_timeout_ms, true)` (5.1; `SET
LOCAL lock_timeout = :param` is not usable, because PostgreSQL accepts
no bind parameter in `SET` and psycopg 3 binds on the server).
*Extension [Approved, D33, decision 134; Decided, D34, decision 142]:*
the completion-guard transaction (decision 134) and the failure
transition (decision 142) of WP6a (6.12) are added to this list. It starts with the
same transaction-local `L`, which then bounds each of its lock
acquisitions (L-scope and L-run).
`L` limits **each lock acquisition**; it is **not** a deadline for the
whole transaction (that is the transaction budget `W` of 6.11.3, WP6). PostgreSQL applies
`lock_timeout` **per lock acquisition attempt**, separately for each
lock a statement waits for (documented behaviour; to be proven, PG-G12).
The bound per register **operation** follows from the lock structure:
a register transaction can wait at most for L-scope, because every
other lock it needs (L-req of its own row, the FK `FOR KEY SHARE`
locks) is either held only by L-scope holders or compatible with
everything the importer holds (6.3, to be proven); so one operation
waits at most `L`. If PG-G12 shows a second wait, the bound per
operation becomes `k · L` with the proven `k`, or the register uses
the transaction budget of 6.11.3 (which bounds the whole operation);
the budget exists only from WP6 (decision 107), so in WP4 a failing
PG-G12 leads to `k · L` or to a revised design, presented again.
Planning (`plan`) takes no explicit lock and should never wait (6.3,
point 1); it gets the same `lock_timeout` as a backstop.

**Lock timeout versus database error** [exception Approved, D28,
decision 97; summaries and run category Proposal]: a lock timeout is
SQLSTATE `55P03` (`lock_not_available`, psycopg
`errors.LockNotAvailable`, wrapped in SQLAlchemy `OperationalError`);
the register checks `orig.sqlstate == '55P03'` and raises
`RequestRegisterLockTimeout` (a subclass of `RequestRegisterUnavailable`,
summary `account_scope_lock_timeout`). A statement or transaction-budget
timeout is `57014` (`query_canceled`, summary `transaction_budget_exceeded`,
6.11.3); everything else stays a database error. Run category in all
three cases: `database_error` (existing category; no new `ImportRun`
category); the summaries keep them apart. A
`RequestRegisterInvariantError` is not a database error: it ends the run
with `internal_error` and is classified before the general
`RequestRegisterUnavailable` mapping (D30, decision 117; 5.1.2).

**What a lock timeout does** [fail closed and no automatic retry
Approved, decisions 94 and 97; the importer's handling (run outcome) is
decided in WP6, the entries below are the proposal]:

| Operation | On lock timeout | HTTP? |
| --- | --- | --- |
| `plan` | rollback; nothing registered | no |
| gate | rollback; the row stays `planned`; `RequestRegisterLockTimeout`; the run fails `database_error`; the row becomes `not_sent` (`interrupted`) through the backstop once the run has ended (section 7.2); no `mark_not_sent` attempt, because it would need the same lock | **never**: sending requires the committed `sending` transition |
| finalisation | rollback; the row stays `sending` (counts conservatively); the client raises the register error after the HTTP result is known (9.4, unchanged); the backstop later makes it `unknown` | the attempt was already sent; no further attempt |
| stale-run recovery / backstop | rollback of that run's or scope's transaction; the command continues with the next candidate and reports the skipped one; the next `fail-stale` run retries. *Refined by D32 (decisions 123, 124; Approved):* the scope enters the invocation's `timed_out_scopes`; the remaining stale-run candidates of that scope **and** the backstop of that scope are skipped for the rest of the invocation (no second wait of `L` on the same scope) and reported; other scopes are processed; the command ends with exit code 4 unless exit code 1 applies; nothing was written for the skipped work, so the next invocation selects it again | no |
| unblock | refuse with a clear message; nothing written (8.3) | no |
| completion guard (WP6a) [Approved, D33, decision 135; 6.12.5] | the whole completion transaction is rolled back; nothing written; **no** retry and **no** second, run-only transaction that fails the run; the run stays `running` for the time being; the CLI reports a completion lock timeout and that the run status is not yet final, exit code 1; `ingestion fail-stale` recovers the run later in the order scope → run once it is stale | no: the client and register were sealed before the guard (decision 131) |
| failure transition (WP6a) [Decided, D34, decision 142; 6.12.5] | full rollback; nothing written; **no** run-only fallback transaction and no second attempt; the run stays `running`; the original error stays primary in report, log and exit code; the report states separately that the terminal transition was not completed; exit status non-zero; `ingestion fail-stale` recovers the run later in the order scope → run | no: the client is no longer used on the failure path |

A lock timeout never leads to a retry of the HTTP request and never to
an HTTP request without a committed gate. Retrying the **gate
transaction** for the same row after a timeout was the alternative to
O-32e; it is **rejected**: there is no automatic gate retry after a
lock timeout (D28, decision 97). A gate call after a `DEFER` is not
such a retry (decision 98, 5.2.1).

**Value** [Approved, D28, decision 97]: one setting
`INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, default **10 s**,
configurable, for all register, gate, recovery, backstop and unblock
transactions (section 8.3 uses it as well), and from WP6a for the
completion-guard transaction (D33, decision 134) and the failure
transition (D34, decision 142).

**Unit and validation** [correction 2026-12-22; parser Existing]: the
unit is **seconds**, a **strictly positive integer**. It is read like
`INGESTION_STALE_AFTER_MINUTES` with the existing `_parse_positive_int`
of `backend/app/config.py`: unset or empty gives the default 10; a value
that is not an integer (for example `abc` or `1.5`), zero or negative
raises `ConfigurationError` at start. Zero is refused in particular
because `lock_timeout = 0` disables the timeout in PostgreSQL. The
register converts it to milliseconds (`seconds · 1000`) and passes it as
text to `set_config`. Tests that need a timeout below one second inject
the value into the register directly; they do not go through the
setting (6.11.7). The downgrade lock timeout
of section 11 (30 s, Proposal) is not a request-governance lock and is
not affected.

**Importer transactions** [Approved, D28, decision 101]: the importer's
own transactions (heartbeat, data, completion) wait only for L-run,
held by a `fail-stale` transaction or a writer of the same run. They get
their **own**, independently configurable lock-timeout setting, which
is **not** derived from `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`. Its
name and value were left open by D28 (O-40) and are decided since
(2026-12-23, WB-5; built in WP6b.2):
`INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS`, default 30 s. The summary
`import_run_lock_timeout` (`database_error`) for such a timeout was a
proposal at D28 and is part of the approved design (6.11.9.4). Q9 (run
creation, L-source) is not covered by D28; it is decided by WB-5 and
WB-6.
*Exception [Approved, D33, decision 134; extended by D34, decision
142]:* from WP6a the completion and the failure of a `running` run are
done by the terminal transition guard (6.12.3), which takes L-scope
before L-run. Those transactions use `L` (decision 97, extended),
**not** the importer lock timeout: they are the only importer
transactions that hold the account-scope lock, so they are bounded like
every other holder of that lock. Decision 101 and O-40 keep applying to
all other importer transactions (heartbeat, data, and, if the owner
approves the proposal of 6.11.8, run creation). *History:* the D33
version of this paragraph listed the failure path of 6.11.3 L7 under
O-40; D34 (decision 142) moved it to `L`.

#### 6.11.3 Database phases: inventory, heartbeats and bounds [Proposal; `W` Approved, D28 decision 103; budget mechanism in WP6 (decision 107), technique Approved, WB-1 … WB-4 (O-41), built in WP6b.2; O-32g open]

Phases between two committed heartbeats. "HB" is `commit_heartbeat`
(6.8) in the importer's session; "budget" is the transaction budget
`W` below.

| # | Phase | Writes | Safe heartbeat point | Committed before the next phase | If the next phase fails | Size limit | Bound |
| --- | --- | --- | --- | --- | --- | --- | --- |
| L1 | LL2 run creation and start (`run`, `retry`) | run (L-source) | the start sets `heartbeat_at`; the first HB follows at `before_attempt` | run `running` | run fails as today | 1 run | budget |
| L2 | listing page: parse JSON, register up to `page_size` launches (savepoint per launch, payload flights, failed records), commit (`_walk`, `_paged_pass`) | payloads, observations, failed records, run counters | **new** HB after JSON parse and before the data transaction; no HB inside it | the page | earlier pages stay committed; the failed page is rolled back; run `failed` (today's semantics) | ≤ 100 launches per page; payload flights per launch **not limited** | budget |
| L3 | window splits, counts, completeness and recount checks | none | HB before every attempt (exists) | — | — | — | HTTP only |
| L4 | lookup batch phase A (HTTP), B (data, commit), C (HTTP) (decision 80) | phase B only | HB before every attempt in A and C; **new** HB before phase B | phase B | phase C failure leaves phase B committed (decision 80, unchanged) | ≤ 50 ids | budget for B |
| L5 | reconciliation reads: `current_launch_summaries` (twice) and the payload-flight scan | none | **new** HB before each read query (reads assign no transaction id, so the sentinel allows it) | — | — | grows with the source's records | budget per query |
| L6 | completion `_complete`: run lock, `complete_import_run`, commit; from WP6a the completion guard (scope lock, run lock, open-request check, transition; D33, 6.12) | run final | **new** HB before it | run final | rollback; failure path (L7); after a completion lock timeout **no** failure path (decision 135) | 1 run | budget; lock waits `L` |
| L7 | failure path: rollback, `fail_import_run`, commit; from WP6a the failure transition of the terminal transition guard (scope lock, run lock, status check, `failed` with the original category; D34, decisions 141, 142; 6.12.3) | run final | none needed (a new transaction) | run `failed` | if this fails too (including a `55P03` of the guard), the run stays `running` and `fail-stale` fails it later (`interrupted`); the original error stays primary (decisions 137, 142) | 1 run | budget; lock waits `L` |
| L8 | rate-limit waits (`on_wait`), backoff | heartbeat | every chunk (exists); backoff ends at the next `before_attempt` | heartbeat | — | chunk 60 s; backoff < 3 s | constant |
| S1 | SATCAT run creation and start | run | as L1 | run | — | 1 run | budget |
| S2 | `login`, `whoami`, `logout`: register finalisations with auth events | request rows, auth events (register session) | HB before every attempt (exists) | rows, events | auth failure ends the run (section 8) | — | budget, L |
| S3 | `satcat_full` / `satcat_delta` body read | none | progress HB (exists) | — | — | streamed | HTTP |
| S4 | JSON decoding of the SATCAT body | none | HB before and after; **none possible inside one decoding call** | — | — | body size not limited | **not bounded** (O-32h) |
| S5 | validation of rules 1–8 and duplicates, in memory (step 6) | none | **new** HB between rows whenever the interval has passed (pure code, no transaction id) | — | — | — | per row: CPU, conditional |
| S6 | observation batches (step 7), one commit per batch | payloads, observations, run counters | **new** HB before each batch | each batch | earlier batches stay committed as observations of a run that will fail; never a baseline (decision 66, section 10.3) | batch size To decide (O-32g) | budget |
| S7 | rejected-row batches (step 8) | rejected rows, failed records, counters | **new** HB before each batch | each batch | as S6 | batch size (O-32g) | budget |
| S8 | final transaction (step 9): run lock, outcome row, complete or fail | outcome, run final | **new** HB before it | outcome and run status together | no outcome row; failure path (L7); deferred trigger guarantees no `validated` outcome without a completed run | 1 row | budget |
| S9 | delta: bookmark query and "latest validated baseline" lookup (reads) | none | HB before each | — | — | indexed reads | budget per query |

*Note 2026-12-28 (project owner decision):* the new heartbeat points of
L2, L4 and L5 are not added in the present LL2 implementation. The rows
above stay as the original design; reasons and conditions for
reconsidering are in 6.11.9.18 (1). L6 is implemented.

Baseline comparisons: phase 3.5.3 performs none. `missing_from_latest_baseline`
exists only in the future comparison (D5, section 10.5); the only
baseline-related reads are the latest-validated lookup and the delta
bookmark (S9).

**Why the new heartbeat points do not change transaction semantics**:
each new HB lies where the importer's transaction has just committed or
has only read, so it commits nothing but the run's `heartbeat_at`. The
data transactions keep their boundaries (one per page, one per lookup
phase B, one per SATCAT batch, one final transaction), their order,
their savepoints and their content. Preserved invariants: a baseline
exists only through an outcome row written in the same transaction as
the completed run (deferred trigger, section 10.3); checkpoints are
derived from completed runs only; partially stored observations of a
failed run keep their meaning (observations of that run, never a
baseline, decision 66); one row per HTTP attempt; no HTTP without a
committed gate; no heartbeat inside a data transaction (sentinel, 6.8).
Implementation note to verify: a heartbeat commit expires the
session's ORM instances (`expire_on_commit`), so code after a new HB
must reload what it uses (the run is re-read in `_execute` already).

**Transaction budget** [existence and initial value Approved, D28, decisions 103 and 107; technique O-41, Approved as WB-1 … WB-4, 6.11.9.2; the text below is the earlier proposal]. A size limit alone
does not bound time: a page can hold any number of payload flights, and
a statement can be slow. PostgreSQL 13–16 has no per-transaction
timeout (`transaction_timeout` exists only from PostgreSQL 17, above
the decided minimum, decision 90; *2026-12-23:* above the supported
PostgreSQL 16, see the PostgreSQL 16 policy in 6.10). Options:

1. **Client-side transaction budget** (recommended): every importer
   data, heartbeat and completion transaction and every register
   transaction has a budget `W`. A SQLAlchemy `before_cursor_execute`
   hook measures the time since the transaction began (monotonic) and,
   before each statement, sets `SET LOCAL statement_timeout` to the
   remaining budget, or aborts with `transaction_budget_exceeded` if
   nothing remains. PostgreSQL then cancels any statement (including
   its lock waits) when the budget is used up (`57014`). Python work
   between two statements is checked at the next statement, so the
   overshoot is that work (conditional, see 6.11.4). Cost: one extra
   round trip per statement.
2. Fixed `statement_timeout` per statement plus a proven maximum number
   of statements per transaction: not usable for pages, because the
   statement count per page is not bounded (payload flights).
3. No hard bound: keep the conditional bound and the gap monitor of
   6.10.

Options 1 and 2 add a **new failure cause**: a slow but healthy database
makes the run fail with `database_error` (`transaction_budget_exceeded`)
where today it would finish. That is a behaviour change and therefore a
separate decision (O-32f). Splitting a page or a lookup phase B into
smaller commits would also bound the time, but changes the commit
semantics (a partly stored page) and is **not** proposed; if it is ever
wanted, it is its own decision. Value of `W`: none in the repository;
the admissible maximum follows from 6.11.4.

*Status after D28.* A transaction budget exists with the initial
operational value **`W` = 150 s** (decision 103), so option 3 ("no hard
bound") is not taken and decision 93 stays fail-closed. 150 s is an
initial operational bound, not an empirically proven optimum; WP6 may
evaluate it after measurements and propose a change, which needs an
explicit decision; the value is never changed silently. The budget
mechanism, PG-G9 and the `57014` part of PG-G3 belong to **WP6**, not to
WP4 (decision 107); from WP6 on it applies to the importer's and the
register's transactions as listed under option 1. Whether the technique
is option 1 as described was not separately decided by D28 (O-41;
*decided since, 2026-12-23: WB-1 … WB-4, 6.11.9.2*).
The new failure cause (`transaction_budget_exceeded`) is accepted with
the budget.

*Status after D33 (2026-12-23), kept as history.* O-41 is still open. A conditional
proposal (S2b: statement and commit listener with a server-side rest;
S2c: `idle_in_transaction_session_timeout`; a separate lazy ingestion
engine; `W_stmt` = 140 s and `I_idle` = 10 s within `W` = 150 s) is
worked out in 6.11.8; it is not approved and depends on the checks
listed there. *(2026-12-23: superseded by 6.11.9, approved by the
project owner as WB-1 … WB-3; the checks are BG-6, BG-7, I-1 and BG-9
there.)* Its precondition, the transaction hygiene before every
HTTP attempt, is approved (D33, decision 138; 6.12.9).

**SATCAT batch size** [To decide, O-32g = O-19; no value approved or
proposed]: no value exists in the repository or in an approved
decision. The earlier figures (1,000 rows per commit, 100 rows per
batch) were never decisions and are withdrawn. With the budget of
option 1 the batch size decides whether a storage transaction can hit
the budget, not whether the gap stays bounded. Findings, options and
risks: section 10.7; measurement plan, including which parts of a
storage transaction can be bounded at all: section 10.8 (10.8.6).

#### 6.11.4 Recomputed maximum heartbeat gap

Symbols and values:

| Symbol | Meaning | Value | Status |
| --- | --- | --- | --- |
| `r` | read timeout (per chunk) | 30 s (decided); 60 s today | Approved, D28 decision 105 (Existing LL2 default 60 s; applicability to LL2 Approved, WB-7, O-39) |
| `c`, `w`, `p` | connect, write, pool timeout | 10, 60, 60 s today | `c` = 10 s Approved (D28 decision 104, equals the Existing default); write and pool = read today (httpx semantics, unit test), for LL2 they follow the read timeout of 30 s (Approved, WB-7; O-39) |
| `I` | heartbeat interval, wait chunk | 60 s | Existing |
| `b` | longest backoff | < 3 s | Existing |
| `T` | stale threshold | 1,800 s | Existing (central setting, decision 67) |
| `D_h` | HTTP deadline, including the watchdog | 190 s | Approved, D28 decision 102 (scope for LL2: the whole call, Approved, WB-13; O-32i) |
| `L` | request-governance lock timeout per acquisition | 10 s (default of `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`) | Approved, D28 decision 97 |
| `W` | budget of one database transaction (register, heartbeat, data, completion), including its lock waits (`L ≤ W`) | 150 s | Approved as initial operational value, D28 decision 103 (mechanism WP6) |
| `P` | Python work outside database transactions between two points (JSON decoding of a body, validation of one row) | not bounded | accepted as a monitored risk, D28 decision 106 (O-32h) |

Segments, from the commit of one heartbeat to the commit of the next
(the committed value is the database time of the heartbeat's `UPDATE`,
at most the start of its transaction's commit):

| Segment | Path | Bound |
| --- | --- | --- |
| G1 | `before_attempt` HB → `plan` → gate → send without headers (deadline) → `finish_transport_error` → backoff → next `before_attempt` HB | `W + W + D_h + W + b + W` = `4W + D_h + b` |
| G2 | `before_attempt` HB → `plan` → gate → headers → first progress HB | `max(I, 2W + D_h) + r + W` |
| G3 | progress HB → next progress HB | `I + r + W` |
| G4 | last progress HB (or headers) → end of body → finalisation → JSON parse → HB before the data transaction | `max(I, 2W + D_h) + r + W + P + W` |
| G5 | HB → data transaction (page, lookup phase B, SATCAT batch, final transaction; heartbeat touched inside it, committed at its end) | `W + W` |
| G6 | rate-limit or `DEFER` wait chunk | `I + W` |
| G7 | HB → one reconciliation or SATCAT read query → HB | `W + W` |
| G8 | validation (S5): HB → rows until the interval has passed → HB | `I + P + W` |

`B_bounded` = the maximum of G1–G8 with `P = 0`. With the proposed
values (`D_h = 190`, `b = 3`) it is G4 = G2 + W =
`max(60, 2W + 190) + 60 + 2W` = `4W + 250` (G1 = `4W + 193`, G3 =
`W + 120`, G5, G7 = `2W`, G6 = `W + 60`). The margin rule
`T ≥ 2 · B_bounded` gives `4W + 250 ≤ 900`, so **`W ≤ 162 s`** with
`T = 1,800 s`. For example `W = 30 s` gives `B_bounded = 370 s`
(`2 · B = 740 s ≤ 1,800 s`).

**With the values decided by D28** [computation from the formulas
above; no new decision]. `D_h` = 190 s, `W` = 150 s, `I` = 60 s,
`b` < 3 s, `T` = 1,800 s:

| Reading of `r` | Admissible maximum `W ≤ (T/2 − D_h − r)/4` | G4 = `B_bounded` | `2 · B_bounded` | Allowance `T/2 − B_bounded` for `P` |
| --- | --- | --- | --- | --- |
| `r` = 60 s (the owner's derivation, decision 103: `4W + D_h + r ≤ T/2` with `r` = 60 s) | 162.5 s, so 162 s in whole seconds | 850 s | 1,700 s ≤ 1,800 s | 50 s |
| `r` = 30 s (the decided read timeout, decision 105, as `r` is defined in this table) | 170 s | 820 s | 1,640 s ≤ 1,800 s | 80 s |

`W` = 150 s satisfies the margin rule in both readings (12.5 s below the
162.5 s of the owner's derivation). The other segments with `r` = 30 s:
G1 = 793 s, G2 = 670 s, G3 = 240 s, G5 = G7 = 300 s, G6 = G8 (with
`P = 0`) = 210 s. *Proposal 2026-12-23 (not approved):* with O-39 (`r` = 30 s) and O-32i
(LL2 watchdog over the whole call) `B_bounded` becomes 793 s (G1);
computation and the effect of ε in 6.11.8 (10). *(Approved 2026-12-23
with WB-7, WB-13 and WB-17; computed from the actual settings,
6.11.9.11.)*
Which reading the start-up check uses follows from
its rule 3 ("the client's actual timeout object"), that is the read
timeout actually configured (O-39); this table does not decide that.
The allowance for `P` is small; decision 106 accepts the residual risk
as monitored, without a guarantee that gaps cannot occur.

*Note 2026-12-28 (project owner decision):* `B_bounded` covers the normal
intervals between committed heartbeats. The failure path (L7) is computed
and verified separately: `5(W + ε) + D_h + b`, 6.11.9.18 (3) and (8).

Classification:

| Kind | Components |
| --- | --- |
| **Proven bound** (once the mechanism exists and its test passes) | `D_h` (watchdog; for the network operation, every phase: HT-1 … HT-4 and HT-6 … HT-17, 6.11.9.13), `L` (PostgreSQL `lock_timeout`, PG-G1, PG-G12), `W` (budget, PG-G9), `r`, `I`, `b` and the wait chunk (code constants and httpx timeouts, existing tests) |
| **Conditional bound** | the overshoot of a transaction budget by Python work between two statements, and the time of `COMMIT` itself and of the client round trip, which `statement_timeout` is not proven to cover (to be measured, PG-G9, PG-G11); the progress-heartbeat pacing relies on the monotonic process clock, while the gap is judged on the database clock (rate difference assumed negligible) |
| **Not yet bounded** | `P`: JSON decoding of a whole response body in one call (S4; for SATCAT the body size is not limited) and the per-row validation time (S5); a heartbeat from a second session is excluded by decision 79 and is not a way out |

#### 6.11.5 Start-up validation [Approved rule, decision 93; Proposal: code]

Replaces the acceptance part of 6.10 (decision 91 is refined, not
dropped): the importer starts only when

1. every bounded component has a configured, positive, finite value and
   its mechanism is active: `D_h` (watchdog enabled), `L`, `W`; a
   missing component makes the check refuse instead of assuming a
   value;
2. `L ≤ W` and `D_h ≥ c` (otherwise the connect timeout can never act);
3. `2 · B_bounded ≤ T`, computed from the client's actual timeout object
   and constants and the actual settings (G1–G8 with `P = 0`).

Otherwise it refuses with a `configuration` error naming the values and
the failing segment. It does not declare the unbounded component `P`
safe: on every start it logs `B_bounded`, the remaining allowance
`T/2 − B_bounded` for `P` and the conditional parts, and the runtime
gap monitor of 6.10 logs an error when a measured gap exceeds `T/2`.
Whether accepting with a declared, monitored `P` is enough, or whether
the start must be refused until `P` is bounded, was the owner's decision
(O-32h); it is decided: heartbeat gaps are accepted as a monitored
operational risk (D28, decision 106), so the check accepts with a
declared and logged allowance and does not refuse because of `P`. `W`
is decided (150 s, decision 103), so rule 1 can be met once the
mechanism exists (WP6).

*Note 2026-12-28:* the runtime gap monitor named above is not part of the
start-up validation and has no sub-phase yet (6.11.9.18 (2)).

**Route to `W`** [Proposal for the decision route; the rule above is
Approved, decision 93, and is not weakened]. O-32f is decided in two
parts (13.1.2, B2). *Status (D28):* part (a) is taken: `W` = 150 s,
initial operational value (decision 103); the technique of the
mechanism is O-41 (decided since: WB-1 … WB-4); part (b) stays open:

* **(a) First operational value** of `W`, with the mechanism. It is
  needed before this start-up check becomes active, that is before WP6
  (section 14), and it is decided explicitly by the owner before WP6
  starts. It is **not** presented as a measured or proven value. It
  does not wait for phase 3 or for the SATCAT measurements of D26.
* **(b) Definitive, empirically supported value.** It is decided after
  the measurements needed for it (D26, steps 5 and 6 of 10.8.14.7; for
  capacity, phase 3 only if D26 item 5 applies). It replaces (a) by a
  new explicit decision.

Rule 1 stays fail-closed in both parts: without a configured `W` the
importer refuses to start. If O-32f were decided as "no hard bound"
(6.11.6), rule 1 would refuse permanently, so that alternative would
require an explicit change of decision 93; it is not a silent way out.
WP1 needs no `W` (section 1.1).

*Addition (D33, 2026-12-23).* Decision 93 stays leading. Until the WP6b
mechanisms exist and pass this check, the `ll2-import` commands that
start or resume a run refuse to start, fail closed (decision 139,
6.12.10). The proposed additions to rules 1–3 for the budget split,
`I_idle` and the importer lock timeout are in 6.11.8 (10).

#### 6.11.6 Decision points arising from O-32

| Point | Question | Proposal | Alternatives | Effect on existing semantics |
| --- | --- | --- | --- | --- |
| O-32a | mechanism of the header deadline | watchdog with socket shutdown via the httpcore `trace` extension, to be proven | `AsyncClient` with `anyio.fail_after` | none (classification unchanged) |
| O-32b | value of `D_h` | `p + c + w + r` of the client (190 s), configurable | a smaller value | new failure cause only for requests whose headers take longer than `D_h` |
| O-32c | classification of an expired deadline | `transport_error`, possibly delivered, `network`, LL2 retried as a network error, Space-Track not | treating it differently from a read timeout (would change retry rules) | none: follows decisions 58, 72, 82 |
| O-32d | value of `L` and where it applies | 10 s in all register, recovery, unblock and importer transactions | per-transaction values | — |
| O-32e | effect of a lock timeout | run fails `database_error` (`account_scope_lock_timeout`, `import_run_lock_timeout`); no HTTP | retry the gate transaction for the same row within the run, with heartbeats | **new failure cause** where today the run would wait |
| O-32f | bound of database phases | client-side transaction budget `W` (≤ 162 s with the defaults) | fixed `statement_timeout`; no hard bound | **new failure cause** (`transaction_budget_exceeded`); commit boundaries unchanged |
| O-32g | SATCAT batch size (same question as O-19) | none; options A–F in 10.7.6; measurement plan 10.8 | — | depends on the option; A–C keep all approved semantics |
| O-32h | Python work that cannot be interrupted (`P`) | accept with declared allowance and monitor | refuse until bounded (body-size limit, streaming JSON parser) | a body-size limit would be a new failure cause for SATCAT |

*Status after D28, updated 2026-12-27 with the approvals of WB-1 … WB-19*
(design document 17.23, 17.30; the table above keeps the original
proposals):

| Point | Status |
| --- | --- |
| O-32a | a watchdog is part of the deadline (decision 102); the technique is **decided** by WB-14 (2026-12-23), amended 2026-12-27 (6.11.9.9). *Before:* a proposal to be proven (HT-1, HT-2, HT-4). The owner's label O-32a was used for the connect timeout, now coded **O-32j** (decision 104, 10 s) |
| O-32b | **decided**: 190 s including the watchdog (decision 102); scope for LL2 **decided** 2026-12-23: the whole call (WB-13; O-32i); name `LL2_HTTP_DEADLINE_SECONDS` (WB-17) |
| O-32c | **decided** by WB-16 (2026-12-23): `network`, `http_deadline_exceeded`, possibly delivered (6.11.9.9). *At D28:* not decided, proposal to confirm. The owner's label O-32c was used for the read timeout, now coded **O-32k** (decision 105, 30 s) |
| O-32d | **decided**: 10 s, `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, per acquisition, in register, gate, recovery, backstop and unblock (decision 97); the importer gets a separate setting (decision 101; O-40, decided since by WB-5: `INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS`, 30 s) |
| O-32e | **decided in part**: fail closed, no automatic gate retry (the alternative is rejected), dedicated `RequestRegisterLockTimeout` (decision 97); the run outcome when the importer handles it is decided in WP6 (proposal: `database_error`, `account_scope_lock_timeout`) |
| O-32f | (a) **decided**: `W` = 150 s, initial operational value (decision 103), mechanism in WP6 (decision 107); technique O-41, decided by WB-1 … WB-4 and built in WP6b.2; (b) definitive value open |
| O-32g | open (B1) |
| O-32h | **decided**: accepted as a monitored operational risk (decision 106) |

#### 6.11.7 Tests for the bounded gap (WP4 rows PG-G1a, PG-G2, PG-G3a, PG-G4a and PG-G12 written and passed in WP4; all other rows none run yet)

Types: **PG** = PostgreSQL integration test (real database, several
sessions or threads); **HTTP-server** = a local test HTTP server on the
loopback interface started by the test itself (needed where bytes must
trickle over a real socket; no external request); **Mock** =
`httpx.MockTransport` (enough where the response is produced by a
handler or a streamed body generator); **Unit** = no database, no
socket. Small settings with the production ratios are used (for
example `r = 1 s`, `D_h = 3 s`, `L = 0.5 s`, `I = 0.5 s`, `T = 20 s`).
*2026-12-27:* for WP6b.3 the HT rows are read together with the test
matrix of the hard deadline (HT-1 … HT-17) in 6.11.9.13, which is leading.
The Space-Track parts of HT-1 and HT-5 are not part of WP6b.3; they follow
with the Space-Track client (WP8).

| ID | Type | Prepared | Tested | Expected |
| --- | --- | --- | --- | --- |
| HT-1 | HTTP-server | server accepts, then sends the status line and header bytes one at a time, each within `r`, for longer than `D_h` | header deadline against slow headers | negative control without deadline: no exception before `D_h` (proves per-operation timeouts do not fire); with deadline: the attempt ends within `D_h` plus tolerance; row `transport_error`, `possibly_delivered = true`, `network`, summary `http_deadline_exceeded`; LL2 retries as `network_error` with a new row per attempt up to `MAX_ATTEMPTS`; Space-Track client: no retry |
| HT-2 | HTTP-server | server accepts the connection and reads the request, never answers | deadline before headers | ends at `D_h` (not at `r` per read if `r > D_h` in a variant); same classification as HT-1; the socket is closed; no later delivery possible from the client |
| HT-3 | HTTP-server (HTTPS) | headers at once, then a body that is streamed slower than `D_h` in total, or stops | the whole call including the body is bounded (WB-13) | the attempt ends at `D_h` plus tolerance; row `completed`, `read_error`, `network`, `http_deadline_exceeded`; at least one `on_body_progress` heartbeat committed before it. *Before WB-13, history:* type Mock; prepared: headers at once, then a streamed body whose generator yields a chunk every `0.9 · r` for longer than `D_h`; tested: body after headers; expected: no deadline expiry (the deadline stopped at the headers); `on_body_progress` commits at most once per `I`; row `completed`, `complete` |
| HT-4 | HTTP-server (HTTPS) | two consecutive attempts; the first runs into the deadline | every attempt has its own connection and deadline (keep-alive off, WB-14) | each attempt opens a new connection; expiry of the first never touches the second; the second succeeds. *Before WB-14, history:* prepared: two consecutive attempts on one keep-alive connection; the first receives its headers just before `D_h`; tested: watchdog cancelled after headers; expected: the watchdog of the first attempt never shuts down the reused connection; the second attempt succeeds |
| HT-5 | Unit | deadline expiry injected through the client's watchdog hook | retry rules unchanged | same retry decision, backoff and `retry_reason` as a `ReadTimeout` before headers (LL2-1 rules); Space-Track: no retry |
| PG-G1a (WP4) | PG | session X holds an LL2 scope row `FOR UPDATE` longer than `L` (test value injected into the register) | gate after a refused lock: register behaviour | the gate raises `RequestRegisterLockTimeout` (cause `55P03`) after about `L`, not before; the row stays `planned` (no `sending`, no `not_sent`); the register is unreliable afterwards (rule 5 of 5.2.1: a further `gate` call raises `RequestRegisterUnavailable` without database access) |
| PG-G1b (WP5) | PG | as PG-G1a, then the run ends | backstop | the backstop sets the left `planned` row to `not_sent` (`interrupted`); summary `Recovered by the backstop: import run {id} had already ended` (D32, decision 126); report: backstop `not_sent=1`, exit code 0 |
| PG-G1c (WP6) | PG | as PG-G1a, through the LL2 client with a spy transport | transport and run outcome | the spy transport received no request; the run fails `database_error`, summary `account_scope_lock_timeout` |
| PG-G2 | PG | two runs of two sources in the same scope plan one request each and gate concurrently | concurrent registrations | the second gate waits (proven via `pg_stat_activity`, `wait_event_type = 'Lock'`) and, when the first commits within `L`, is decided with the first row counted; variant: the first holds the lock longer than `L` → the second times out, nothing sent, no deadlock |
| PG-G3a (WP4) | PG | the register meets `55P03` (held lock) and a broken connection (backend terminated with `pg_terminate_backend` from a second session during a register transaction) | register error mapping | `55P03` → `RequestRegisterLockTimeout`; broken connection → `RequestRegisterUnavailable` (not the lock-timeout subclass) carrying the exception type only; in both cases no `ALLOW` is returned and the register is unreliable afterwards |
| PG-G3c (WP6) | PG | as PG-G3a plus `57014` (`pg_sleep` beyond the budget), through the importer | run classification | three different summaries (`account_scope_lock_timeout`, `transaction_budget_exceeded`, database error with the exception type); run category `database_error` in all three; never an HTTP request |
| PG-G4a (WP4) | PG | a `sending` row; session X holds the scope lock longer than `L` during `finish_completed` | finalisation lock timeout: register behaviour | `RequestRegisterLockTimeout`; the row stays `sending` and keeps counting (PG-R12 predicate); exactly one finish attempt (no second `UPDATE` issued); the register is unreliable afterwards |
| PG-G4b (WP5) | PG | as PG-G4a, then the run ends | backstop | the backstop makes the row `unknown` (`interrupted`), backstop summary (decision 126); the row keeps counting; report: backstop `unknown=1`, exit code 0 |
| PG-G13 (WP5, D32) | PG | scope S with two stale runs RS1, RS2 (one `sending` row each) and one ended run with a `planned` row (backstop case); scope T with one stale run RT (one `sending` row); session X holds S `FOR UPDATE` longer than a small test `L` injected into recovery; then a second invocation after X released S | own lock timeout of recovery and backstop (decisions 123, 124) | first invocation: one wait of about `L` (on RS1); RS1 and RS2 reported as "skipped (scope lock timeout)", the backstop of S skipped and reported once as a skipped scope (not counted again per row), nothing written in S; RT recovered (`unknown=1`); exit code 4. Variant: the timeout first occurs in the backstop of S (no stale runs in S): S is added to `timed_out_scopes`, reported once, exit code 4. Second invocation: S fully recovered (RS1, RS2 `failed`, their rows `unknown`, the backstop row `not_sent`); exit code 0 |
| PG-G4c (WP6) | PG | as PG-G4a through the LL2 client, headers received | client behaviour | the client raises the register error after the HTTP result; no further HTTP attempt; run `database_error` |
| PG-G5 | PG | SATCAT storage of a validated array that needs two batches; observer session; a hook pauses between the batches | heartbeat between two batches | the observer sees the committed heartbeat newer than batch 1's commit, sees all batch-1 rows and no batch-2 rows at that moment; same for LL2 between two pages |
| PG-G6 | PG | as PG-G5, batch 2 fails (injected database error) | failed batch after a committed batch | batch-1 observations stay committed, batch-2 rows absent; no outcome row; run `failed` (`database_error`); no baseline; LL2 variant: page 1 committed, page 2 absent, run `failed`, checkpoint not moved |
| PG-G7 | PG | final transaction fails (injected error after the outcome insert, and a variant where the deferred trigger refuses) | failed run finalisation | no outcome row, run failed in the failure-path transaction; when the failure path also fails (injected), the run stays `running` and `fail-stale` later fails it (`interrupted`); never a `validated` outcome; earlier batches unchanged |
| PG-G8 | PG | a full LL2 reconciliation run and a full SATCAT import with a statement listener that runs `pg_current_xact_id_if_assigned()` at every heartbeat point; plus a forced heartbeat call inside a data transaction after a flushed write | no heartbeat commits an unfinished data transaction | the sentinel is `NULL` at every designed heartbeat point; the forced call raises `HeartbeatBoundaryError` and nothing of the data transaction is visible from another session |
| PG-G9 | PG | budget `W` small; a data transaction runs `pg_sleep(2 · W)`; a variant waits for a lock longer than `W` | transaction budget | the statement is cancelled at about the remaining budget (`57014`), the transaction rolled back, the run `failed` with `transaction_budget_exceeded`; measured overshoot recorded (conditional part of 6.11.4) |
| PG-G10 | PG | session X holds the run row `FOR NO KEY UPDATE` longer than `L` | importer lock timeout | `commit_heartbeat` fails with `55P03` → `database_error`, `import_run_lock_timeout`; nothing committed; no HTTP request after it |
| PG-G11 | PG | a reconciliation run and a SATCAT import with small settings; observer polls the committed `heartbeat_at` | measured gap | the largest observed age stays below `B_bounded` computed by the start-up formula for the same settings (plus a measured tolerance) |
| PG-G12 | PG | a statement that has to wait for two row locks one after the other, each held slightly shorter than `L` | `lock_timeout` per acquisition | the statement succeeds after waiting nearly `2 · L` (proves per-acquisition semantics); in the register, L-req and the FK locks never wait while L-scope is held (proves `k = 1`) |
| U-G1 | Unit | settings with `W` missing, `L > W`, `D_h < c`, `2 · B_bounded > T`, and the chosen defaults | start-up rule (decision 93) | refuse with `configuration` naming the values and the segment in the first four cases; accept the defaults and log `B_bounded`, the allowance for `P` and the conditional parts |

*Note 2026-12-28 on PG-G11:* the SATCAT part belongs to WP8 (1.1). For LL2
the limit is computed with `ε` = 0 for the time being, in the test code;
the proposed settings, protocol and pilot are in 6.11.9.18 (4)–(7).
*(2026-12-28, later: results of two pilots, classification, acceptance
protocol and state in 6.11.9.18 (12)–(16).)*

**Work packages after D28** (section 1.1 is leading; split of PG-G1,
PG-G3 and PG-G4 on 2026-12-22): PG-G1a, PG-G2, PG-G3a, PG-G4a and
PG-G12 in WP4 (register behaviour, exceptions, request status, error
mapping; decision 97); PG-G1b and PG-G4b in WP5 (backstop); PG-G1c,
PG-G3c, PG-G4c, PG-G9, PG-G11 and U-G1 in WP6 (transport, run
classification, HTTP outcomes, budget; decision 107); the importer lock-timeout
test PG-G10 in WP6, once the setting of decision 101 is named and
valued (O-40; done: WB-5, written and passed in WP6b.2). The "chosen defaults" of U-G1 are now `L` = 10 s,
`D_h` = 190 s and `W` = 150 s (decisions 97, 102, 103).
*Addition (D32, 2026-12-22):* PG-G13 in WP5 (own lock timeout of
recovery and backstop, decisions 123, 124); planned, not written or run.

#### 6.11.8 WP6b: conditional design of the transaction budget and the remaining WP6b points [Proposal, 2026-12-23; **not approved**; O-41, O-40, O-39, O-32i, O-32c]

*Note (2026-12-23):* the approved WP6b design is 6.11.9 (WB-1 … WB-19,
**Approved — project owner decision**); where it differs from this
subsection, 6.11.9 applies and this subsection is history.

**Status.** Everything in this subsection is a proposal for the owner,
except where a decision is named. Approved and unchanged: `W` = 150 s
(decision 103), the budget mechanism in WP6 (decision 107), the margin
rule and start-up refusal (decision 93), and from D33: transaction
hygiene (decision 138), no operational use of WP6a before WP6b
(decision 139) and `transaction_timeout` outside the WP6 design
(decision 140). O-41 stays **open**; the design below is **conditional**:
it is only to be approved together with the technical checks of (2), and
if one of them fails the design goes back to the owner.

**(1) Technique (O-41): S2b plus S2c** [Proposal].

*Facts behind it* (read-only inspection of the installed SQLAlchemy
2.1.10 and psycopg 3.3.10, 2026-12-23; nothing run):

* `ConnectionEvents.before_cursor_execute` is dispatched inside the
  `try` of `Connection._exec_single_context`; a DBAPI error raised in a
  listener is therefore wrapped by SQLAlchemy as a `DBAPIError` with
  `orig.sqlstate`.
* `COMMIT` does **not** pass through `before_cursor_execute`:
  `Connection._commit_impl` dispatches the `commit` event before and
  outside its `try`, then calls `dialect.do_commit`, which calls the
  psycopg connection's `commit()`, which sends `COMMIT` as its own
  command. A budget listener on statements alone therefore does not
  bound `COMMIT`, and an error raised inside a `commit` listener reaches
  the caller as a raw `psycopg.Error`, not wrapped by SQLAlchemy.
* PostgreSQL 13–16 has no per-transaction timeout (`transaction_timeout`
  exists only from PostgreSQL 17; decision 140).

*Design:*

* **S2b, statement and commit listener.** On the ingestion engine only
  ((3) below), a `before_cursor_execute` listener sets, through the raw
  DBAPI cursor it receives (no SQLAlchemy event, so no recursion),
  `SELECT set_config('statement_timeout', <rest_ms>, true)` with the
  rest computed **on the server**:
  `greatest(1, W_stmt_ms − extract(epoch FROM clock_timestamp() − now()) · 1000)`.
  `now()` is the start of the transaction; psycopg sends `BEGIN`
  immediately before the first statement, so the budget runs from the
  first statement and includes every later lock wait, statement and
  idle gap. When the rest is used up, the listener produces a
  deterministic `57014` (`set_config('statement_timeout', '1', true)`
  followed by `pg_sleep(0.005)`), so a fast next statement cannot slip
  through. A `commit` event listener sets the rest once more
  immediately before `COMMIT`. Difference from option 1 of 6.11.3: the
  elapsed time is measured on the database clock from the transaction
  start, not on a client monotonic clock, and `COMMIT` is covered.
* **S2c, idle bound.** The ingestion engine opens its connections with
  `idle_in_transaction_session_timeout = I_idle` (connection option
  `-c idle_in_transaction_session_timeout=…`). It bounds every idle
  period inside a transaction, including Python work between two
  statements and before `COMMIT`; when it fires, the server ends the
  session (SQLSTATE `25P03`, a FATAL error; how psycopg reports it at
  the next use is to be proven, BG-2b), the transaction is rolled back
  and the pool replaces the connection.
* **What it bounds**: statements, lock waits, idle periods and, if BG-6
  passes, `COMMIT` including deferred triggers. **What it does not
  bound**: the part of `COMMIT` after the commit record (WAL flush,
  waiting for synchronous replication), the latency of the cancel and
  the network. That remainder is called ε.
* **Precondition**: decision 138. With a transaction left open across an
  HTTP call, S2c would end the connection after `I_idle` and S2b would
  find the budget used up at the next statement.

**(2) Values and conditions** [Proposal; `W` Approved, decision 103].

| Setting | Proposed value | Meaning |
| --- | ---: | --- |
| `W` | 150 s | the approved transaction budget (decision 103), unchanged |
| `W_stmt` | 140 s | budget of the statement and commit listener, derived as `W − I_idle` |
| `I_idle` | 10 s | `idle_in_transaction_session_timeout` of the ingestion engine |

Explicitly: **with these values PostgreSQL 13–16 does not guarantee an
exact upper bound of 150 s for a whole transaction.** The bound is
`W + ε`. Computation (no decision): segment G1 of 6.11.4 contains four
budgeted transactions, so the owner's derivation of decision 103
(`4W + D_h + r ≤ T/2` with `r` = 60 s) keeps holding while `ε ≤ 12.5 s`
per transaction, and the margin rule of decision 93 with the proposals
O-39 and O-32i below keeps holding while `ε ≤ 26 s` (see (10)).
Conditions before O-41 can be approved as designed:

| Check | Must show | If it fails |
| --- | --- | --- |
| BG-6 | a `COMMIT` whose deferred trigger runs longer than the rest is cancelled with `57014` and nothing is committed (disposable test schema with a scratch table and a `DEFERRABLE INITIALLY DEFERRED` constraint trigger that sleeps) | `COMMIT` is not bounded: design back to the owner |
| BG-7 | `set_config` assigns no transaction id: with the listener active `pg_current_xact_id_if_assigned()` stays `NULL` and `commit_heartbeat` works on the ingestion engine | the sentinel (decisions 79, 89) would refuse every heartbeat: design back to the owner |
| I-1 (idle measurement) | the longest legitimate Python pause between two statements of one transaction (an LL2 page of 100 detailed launches with all payload flights; lookup phase B; the completion guard) stays well below 10 s | `I_idle` or the split changes: back to the owner |
| BG-9 | measured ε (cancel latency, commit tail) | if ε threatens the margins of (10): back to the owner |

**(3) Separate, lazy ingestion engine** [Proposal]. A function
`create_ingestion_engine(settings)` creates, on first use and not at
import time, a second engine with the same URL and `hide_parameters`,
the S2c connection option and the S2b listeners. It is used **only** by
`ll2-import initial`, `ll2-import incremental`, `ll2-import reconcile`
and `ll2-import retry`; the `RequestRegister` sessions created by the
importer use the importer's session factory and therefore the same
engine. `ll2-import status`, `ll2-register-source`, `ingestion
fail-stale` (recovery and backstop, bounded by `L` only), the API and
the admin commands stay on the existing engine (`app.database.engine`,
`SessionLocal`), unchanged and without a budget. The installer refuses
any engine not created by `create_ingestion_engine`, in particular the
general engine; the CLI disposes the ingestion engine in a `finally`.
Tests: a fixture `ingestion_pg` with a second engine on the same test
schema (`search_path` and the S2c option in the connection options);
the existing tests and their statement counters stay on `pg`.

**(4) Error classification** [Proposal].

*Register.* A new subclass `RequestRegisterBudgetExceeded` of
`RequestRegisterUnavailable`, summary `transaction_budget_exceeded`,
raised by `_transaction` only for `57014` in the **statement** path. A
failing `COMMIT` stays "commit outcome uncertain"
(`RequestRegisterUnavailable`), whatever its SQLSTATE, because the
client cannot prove the outcome. The register becomes unreliable as for
every `RequestRegisterUnavailable` (decision 115). This changes accepted
WP4 code (`errors.py`, `vocabulary.py`, `register._transaction`) and
needs the owner's approval; the alternative without a WP4 change is to
recognise `57014` in the importer through `__cause__.orig.sqlstate`.

*Importer.* Order in `_classify_failure`: (1) `RequestRegisterInvariantError`
→ `internal_error` (decision 117); (2) `RequestRegisterLockTimeout` →
`database_error`, `account_scope_lock_timeout`; (3)
`RequestRegisterBudgetExceeded` → `database_error`,
`transaction_budget_exceeded`; (4) other `RequestRegisterUnavailable` →
`database_error`; (5) a database error from the importer's own session,
wrapped (`DBAPIError.orig`) or raw (`psycopg.Error`, for example from
the commit listener), by SQLSTATE and connection state:

| SQLSTATE or state | Run category | Summary (proposal) | Why |
| --- | --- | --- | --- |
| `57014` (on the ingestion engine) | `database_error` | `transaction_budget_exceeded` | the budget fired |
| `55P03` | `database_error` | `import_run_lock_timeout` | importer lock timeout (O-40) |
| `25P03` | `database_error` | `idle_in_transaction_timeout` | S2c ended the session |
| class `08` (connection exception), `57P01`–`57P03` (shutdown, crash), class `53` (insufficient resources), class `58` (system error), `40001`, `40P01` (serialization failure, deadlock), class `XX` (internal error of the server) | `database_error` | `database_error` (existing) | infrastructure or concurrency; not a defect of the code |
| no SQLSTATE and the connection is closed or broken (psycopg `Connection.closed` / `broken`; attribute to be verified) | `database_error` | `database_connection_lost` | the connection was lost |
| class `42` (syntax, undefined object, privilege), `22` (data exception), `23` (integrity constraint), `0A`, `25` except `25P03` (for example `25P02` in a failed transaction), `3D`, `3F`, `P0` (raised by a trigger such as the run or request guards) | `internal_error` | the class, never the message | a programming, schema or invariant error; must not be hidden as a database error |
| no SQLSTATE, connection intact (`ProgrammingError`, `InterfaceError` and other `psycopg.Error`) | `internal_error` | the exception type | a programming error |
| any SQLSTATE not listed | `internal_error` | the class | conservative: an unknown error is not presented as an ordinary database error |

Consequence: today every `SQLAlchemyError` becomes `database_error`
(`_classify_failure`, importer). With this table the classes 22, 23, 42
and similar become `internal_error`, a change of the existing run
classification that existing tests may assert. Alternative: apply the
table only to raw `psycopg.Error` and keep `SQLAlchemyError →
database_error`. Either way only safe text is stored (decision 120).

**(5) PostgreSQL 17** [Approved, D33, decision 140]: `transaction_timeout`
is not part of the WP6 design; the minimum of PostgreSQL 13 (decision
90) is unchanged. *(2026-12-23: the supported version is now PostgreSQL
16 only, PostgreSQL 16 policy in 6.10; `transaction_timeout` stays
outside the WP6 design, because PostgreSQL 16 does not provide it.)*

**(6) O-40, importer lock timeout** [Proposal; decision 101 Approved].
Name `INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS`, seconds, a strictly
positive integer parsed like `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`.
Proposed value **30 s**. Reasoning: an ordinary importer transaction can
wait for L-run held by a recovery transaction, which itself waits at
most `L` per lock and then writes a few rows, and for L-source or
KS-source held by run creation or source registration (short). The
value must exceed `L`, so that an importer transaction outlasts a
recovery transaction that waited `L`, and must not exceed `W_stmt`,
otherwise the budget always fires first and the setting has no effect.
Proposed start-up rule: `L < L_imp ≤ W_stmt`. Scope: heartbeat and
data transactions, and **run creation**
(Q9: `_lock_source`). On a timeout in a data or heartbeat transaction:
run `failed`, `database_error`, `import_run_lock_timeout`. On a timeout
in run creation no run exists: the command refuses with a message that
differs from the "active run" refusal (proposal: "source lock not
obtained within N s: another run creation or a source registration is in
progress"), exit code 1, nothing written. Not covered: the terminal
transition guard, completion and failure (`L`, decisions 134, 142;
*update D34:* the failure path was removed from this scope).

**(7) O-39, read timeout** [Proposal; decision 105 Approved]. The LL2
default of `LL2_READ_TIMEOUT_SECONDS` changes from 60 s to **30 s**; the
write and pool timeouts keep following the read timeout (30 s). No
concrete argument for a different write or pool value was found: the
client sends one request at a time, so a pool wait is normally zero, and
a write wait is per operation and small for GET requests. The
Space-Track client is outside WP6. Consequence: a slow but healthy LL2
response that pauses longer than 30 s between bytes now fails as a
network error (existing retry rules, unchanged).

**(8) O-32i, scope of the watchdog** [Proposal; decision 102 Approved].
For LL2 the watchdog of `D_h` = 190 s covers the **whole** HTTP call,
from just before `send` until the response body is completely read (or
the response is closed), following the wording of decisions 102 and
106. Progress heartbeats during the body (6.8) stay; they commit inside
the watchdog period. If the watchdog fires before the headers: (9). If
it fires after the headers: the row is `completed` with the HTTP status,
`response_body_status = 'read_error'`, `error_category = 'network'`,
summary `http_deadline_exceeded` (9.4, "headers received, reading the
body fails"; decision 82), retried as a network error like any body
failure today. Space-Track streaming stays outside these WP6 changes; its
watchdog scope is decided with WP8. 6.11.1 (watchdog until the headers)
then describes the Space-Track variant only.

**(9) O-32c, an expired deadline before the headers** [Proposal to
confirm; decisions 58, 72, 82]: `transport_error`,
`possibly_delivered = true`, `error_category = 'network'`, summary
`http_deadline_exceeded`; LL2 retries it as a network error with
`retry_reason = 'network_error'` up to `MAX_ATTEMPTS`; no retry rule
changes.

**(10) Consequences for `B_bounded` and the start-up check**
[computation and Proposal; decision 93 Approved and leading].

With O-32i as proposed the LL2 body is inside `D_h`, so for LL2 the
segments G2 and G4 of 6.11.4 become `4W + D_h + P` (before-attempt
heartbeat, `plan`, gate, the whole call, finalisation, JSON parse,
heartbeat), and G3 stays `I + r + W` inside it. With `W` = 150 s,
`D_h` = 190 s, `r` = 30 s (O-39), `I` = 60 s, `b` < 3 s, `T` = 1,800 s:

| Segment | Formula | Value |
| --- | --- | ---: |
| G1 | `4W + D_h + b` | 793 s |
| G2, G4 (LL2, `P` = 0) | `4W + D_h` | 790 s |
| G3 | `I + r + W` | 240 s |
| G5, G7 | `2W` | 300 s |
| G6 | `I + W` | 210 s |

`B_bounded` = 793 s, `2 · B_bounded` = 1,586 s ≤ 1,800 s, allowance
`T/2 − B_bounded` = 107 s for `P`. With ε per budgeted transaction:
`4(W + ε) + D_h + b ≤ T/2` holds while `ε ≤ 26 s`; the owner's
derivation of decision 103 (`r` = 60 s) holds while `ε ≤ 12.5 s`.
Without O-32i the table of 6.11.4 stays (`B_bounded` = 820 s with
`r` = 30 s).

Start-up check (6.11.5, decision 93), additions proposed for WP6b:
rule 1 also requires that the budget listeners are installed on the
engine the importer uses, that `I_idle` is configured and active on its
connections, and that the watchdog covers the whole call for LL2;
rule 2 is extended with `0 < I_idle < W`, `L ≤ W_stmt` and, with O-40,
`L < L_imp ≤ W_stmt`; rule 3 computes `B_bounded` from the client's
actual timeouts and the watchdog scope. Until WP6b exists, the start-up
refusal of decision 139 applies (6.12.10).

**(11) Tests** [Proposal; none written or run]: BG-1 (a statement
longer than the rest gets `57014`), BG-2 (idle time counts: Python
pause longer than the rest, next statement `57014`), BG-2b (pause longer
than `I_idle`: session ended, `25P03` or a broken connection, the pool
recovers), BG-3 (lock wait: `55P03` if the rest exceeds the lock
timeout, else `57014`), BG-4 (no effect on the general engine and on
recovery; the installer refuses the general engine), BG-5 (a register
operation over budget: `RequestRegisterBudgetExceeded` or
`RequestRegisterUnavailable`, register unreliable, row stays `planned`,
no HTTP), BG-6, BG-6b (the value set before `COMMIT` equals the rest),
BG-7, BG-8 (no `statement_timeout` leaks after commit, rollback or
`57014`), BG-9 (measurement of ε), BG-10 (heartbeat waiting for
recovery's L-run), BG-11 (every statement is preceded by `set_config`:
ORM flush with `insertmanyvalues`, savepoints, lazy loads), BG-12
(`57014` in a data transaction: run `failed`, `database_error`,
`transaction_budget_exceeded`, no HTTP afterwards), I-1 (idle
measurement). The existing PG-G9 and PG-G11 are realised by BG-1,
BG-2, BG-6 and BG-9.

#### 6.11.9 WP6b decision round: consolidated design and owner decisions [**Approved — project owner decision**, 2026-12-23 (recorded first as Proposal, not approved); O-41, O-40, O-39, O-32i, O-32a, O-32c; decision points WB-1 … WB-19]

**Approval (2026-12-23).** The project owner has formally approved
WB-1 … WB-19 (6.11.9.16) and with them the design of this subsection
(6.11.9.1 … 6.11.9.15) to which they refer. It is the binding design
baseline for WP6b; a deviation may be made only with the owner's
explicit permission. Content, values and technical meaning are
unchanged. The labels PROPOSAL, "not approved" and DECISION NEEDED below
record the state before the approval and are kept as history; where
6.11.9 differs from 6.11.8, 6.11.9 is the approved design and 6.11.8 is
history. What the approved decisions themselves leave conditional stays
conditional, exactly as written: the value of `ε_max` is set by the
owner after BG-9 (WB-2; *BG-9 measured 2026-12-23, record in
6.11.9.17; the value is still open*); the executemany fallback of 6.11.9.2.1 is
chosen by the owner if BG-14 shows it is needed (WB-3; *chosen
2026-12-23: refusal on the ingestion engine, 6.11.9.2.1*); Option B1 is
only the fallback of Option A (WB-15; *replaced 2026-12-27 by Option
B2, 6.11.9.10*). The conditional redefinitions of
BG-11, HT-3 and HT-4 (WB-3, WB-13, WB-14) are now in force; their
earlier texts stay as history. WB-19 has been carried out (WP6a
committed as `e3de075`). The decision points keep their identifiers
WB-1 … WB-19. The approval is not an implementation permission; every
WP6b phase needs the owner's separate permission.
*2026-12-27 (owner decision):* one deviation is approved, for the socket
registration of WB-14; it and two additions for WP6b.3 are in 6.11.9.9.
*2026-12-27 (owner decisions on the hard deadline):* WB-14 is amended a
second time and WB-15 changes to Option B2; decisions (4)–(7) in
6.11.9.9 and the note in 6.11.9.10.


**Status and boundaries.** Documentation only. This subsection
consolidates 6.11.8 and the read-only WP6b feasibility audit (result:
*go with points of attention*) into one design and lists the decisions
the owner still has to take (WB-1 … WB-19, 6.11.9.16). **Nothing in it
is approved.** Every choice is a **Proposal — not approved** until the
owner approves it explicitly; where it differs from 6.11.8, this
subsection is the newer proposal and 6.11.8 stays as history. No
existing decision changes: D29–D34, R1–R6 (5.4.1), recovery (§7,
decisions 122–129), the terminal transition guard (6.12), the heartbeat
(decisions 79, 89, 146), transaction hygiene (decision 138), SU-1 and
decision 139 (6.12.10) stand as recorded. **WP6b is not started**; SU-1
stays active until every WP6b condition is implemented and tested.
Git state when written: branch `feature/ingestion-foundation`, HEAD
`b6f4bb7`; WP6a (accepted by the owner) is in the working tree, **not
committed** (18 modified files, including the two design documents,
and 9 untracked files); nothing in the working tree was changed except these two
documents.

Labels: **FACT** (checked in the repository or the installed
libraries: SQLAlchemy 2.1.10, psycopg 3.3.10 with libpq 5.18,
httpx 0.28.1, httpcore 1.0.9), **INFERENCE** (reasoning or PostgreSQL
behaviour still to be proven by the named test), **PROPOSAL** (not
approved), **DECISION NEEDED**.

Symbols (values as proposed): `W` = 150 s (decision 103, Approved),
`W_stmt` = 140 s, `I_idle` = 10 s, `L` = 10 s
(`INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, decision 97), `L_imp` =
30 s, `D_h` = 190 s (decision 102), `c` = 10 s (decision 104), `r` =
30 s (decision 105, O-39), `I` = 60 s (heartbeat and body-progress
interval, code constant), `T` = `INGESTION_STALE_AFTER_MINUTES · 60`
(default 1,800 s, configurable), `ε` = the part of a budgeted
transaction that the server-side timeouts cannot bound, `ε_max` = the
owner-approved bound for `ε`.

##### 6.11.9.1 Current code (FACT, the basis of every proposal)

| Point | Where | State |
| --- | --- | --- |
| general engine | `backend/app/database.py` | created at import; `RuntimeError` without `DB_PASSWORD`; only `hide_parameters`; no pool, connect, keepalive or server options |
| CLI | `backend/app/cli.py`, `main`, `run_ingestion_command` | every command uses `SessionLocal` (or the injected `session_factory`); for `ll2-import` other than `status`: LL2 settings, then `run_start_refusal()` (SU-1), then `import_command` |
| SU-1 | `launch_library_2/commands.py`, `WP6B_START_CONDITIONS`, `run_start_refusal` | static tuple of four conditions; always refuses |
| importer sessions | `launch_library_2/importer.py` | one long session `db`; the register gets the same `session_factory` (separate session B); `_stored_status` and count reads use further sessions |
| importer lock waits | `importer.py` `_lock_source` (`FOR UPDATE` on the source), `commit_heartbeat`, data and lookup transactions | **no `lock_timeout` and no `statement_timeout`**: lock waits are unbounded today; only the guard (`TerminalTransitionGuard`, `L`) and the register (`_transaction`, `L`) set `lock_timeout` |
| run creation error path | `LL2Importer.run` / `retry`; `commands.import_command` | an `OperationalError` before `_execute` is caught by neither; the session context rolls back; the exception leaves `main` as a traceback |
| importer classification | `importer.py` `_classify_failure` | `LL2ClientError` → its category; `RequestRegisterConfigurationError` → `configuration`; `SQLAlchemyError` → `database_error`, summary `Database error (<type>)`; anything else → `internal_error` and re-raised |
| register mapping | `register.py` `_transaction`; `client.py` `_governed` | statement path: `55P03` → `RequestRegisterLockTimeout`, other `DBAPIError`/`SQLAlchemyError` → `RequestRegisterUnavailable`; commit failure → `Unavailable` "commit outcome uncertain"; register unreliable in all three; the client maps `Unavailable` to `LL2RequestRegisterError` (`database_error`), the invariant error to `internal_error` |
| SQLAlchemy events | `sqlalchemy/engine/base.py` | `before_cursor_execute` runs inside the `try` of `_exec_single_context` and of the insertmanyvalues loop (once **per batch**), so an exception raised in it is wrapped by `_handle_dbapi_exception`; the `commit` event runs in `_commit_impl` **before** the `try` around `do_commit`, so an exception raised in it reaches the caller unwrapped; `do_rollback_to_savepoint` and `do_savepoint` execute statements through `connection.execute` (`default.py`), so the cursor listener sees them |
| disconnects | `sqlalchemy/dialects/postgresql/psycopg.py` `is_disconnect` | true when the psycopg connection is `closed` or `broken`; SQLAlchemy then sets `DBAPIError.connection_invalidated` and invalidates the pooled connection |
| savepoints after errors | `backend/app/services/ingestion_service.py` (record and payload registration) | `begin_nested()` with `IntegrityError` handling: the transaction is aborted (`INERROR`) until `ROLLBACK TO SAVEPOINT` |
| deferred trigger | account-scope link (`tests/ingestion_support.py`, `pg` fixture) | refused at `COMMIT`: a real deferred trigger exists for BG-6 |
| HTTP client | `client.py` `LL2Client.__init__`, `_transport` | `httpx.Timeout(read, connect=connect)`: write and pool equal read (default 60 s, `LL2_READ_TIMEOUT_SECONDS`), connect 10 s (`LL2_CONNECT_TIMEOUT_SECONDS`); keep-alive on (httpx default); no total deadline; before headers a `TransportError` → `transport_error`, possibly delivered (`PROVEN_NOT_SENT` empty); during the body → `completed`, `read_error`, `network`; any other exception before headers → `finish_unknown` |
| httpcore | `httpcore/_sync/connection.py`, `_backends/sync.py` | a new connection emits the trace event `connection.connect_tcp` with the network stream as return value; `socket.create_connection(address, timeout)` resolves the host name inside the connect call |
| test isolation | `tests/postgres_test_database.py` `temporary_postgres_schema` | builds an engine with `connect_args={"options": "-csearch_path=<schema>"}` |

##### 6.11.9.2 O-41: transaction budget (S2b + S2c) [PROPOSAL]

1. **Clock and start.** The budget is measured with the PostgreSQL
   clock only: `now()` (= `transaction_timestamp()`, fixed at the start
   of the transaction) and `clock_timestamp()` (the current time).
   psycopg sends `BEGIN` immediately before the first statement of a
   transaction (INFERENCE, BG-8), so the transaction start is the start
   of its first statement, which is the listener's own statement. No
   client clock and no clock skew are involved.
2. **Remaining statement time.** Before every budgeted statement the
   listener runs, on the raw DBAPI cursor, one statement:
   `SELECT set_config('statement_timeout', greatest(1, :w_stmt_ms -
   floor(extract(epoch FROM clock_timestamp() - now()) * 1000))::bigint::text,
   true)`. The setting is transaction-local (`is_local = true`) and is
   read by PostgreSQL when the next statement starts, so it applies to
   the user statement that follows. The listener statement also returns
   the computed remainder. When the remainder is already used up
   (`≤ 0`), a value of `1` ms alone is not deterministic (a trivial
   statement can finish within 1 ms); the listener therefore keeps the
   rule of 6.11.8 (1): it then runs `SELECT pg_sleep(0.005)` under the
   1 ms timeout, which ends with `57014` before the user statement is
   sent (BG-1).
3. **Idle time** counts automatically: the remainder is computed from
   `now()`, so Python pauses between statements consume it.
   `idle_in_transaction_session_timeout = I_idle` is set per connection
   through the libpq `options` parameter
   (`-c idle_in_transaction_session_timeout=10000`) by the ingestion
   engine (6.11.9.6) and verified at the first connection
   (6.11.9.12). A pause longer than `I_idle` inside a transaction ends
   the session (FATAL `25P03`; BG-2b).
4. **Session backstops.** The same `options` also set
   `statement_timeout = W_stmt` and `lock_timeout = L_imp` at session
   level (6.11.9.4), so a statement that bypasses the listener (a skip
   case of 6.11.9.2.1, a path not yet known) is still bounded per
   statement.
5. **COMMIT.** A `commit` engine event runs the same `set_config`
   statement immediately before the DBAPI `COMMIT`, so `COMMIT` gets
   the remainder (BG-6b). Under the timeout (cancellable, INFERENCE,
   BG-6): deferred constraints and deferred triggers, other
   pre-commit work. **Not** under the timeout: once PostgreSQL writes
   the commit record (WAL insert and flush with
   `synchronous_commit`, a synchronous-replication wait) interrupts
   are held; a cancel during a synchronous-replication wait only
   produces a WARNING ("already committed locally"), not an error.
   *Corrected 2026-12-23 after BG-6 (FACT, PostgreSQL 16; project
   owner permission for the fix, 2026-12-23): `statement_timeout` does
   **not** bound deferred work that runs inside `COMMIT` itself (the
   server stops the statement timer before the commit processing; a
   deferred trigger of 10 s ran 3–4 s past the remainder and committed).
   The inference above is therefore withdrawn. The commit listener
   runs, after its `set_config` and on the same raw cursor, the
   statement `SET CONSTRAINTS ALL IMMEDIATE`. PostgreSQL then runs all
   pending deferred constraint work (deferred constraint triggers,
   deferred foreign keys, deferrable unique and exclusion constraints,
   chained deferred actions) inside that statement, under the
   remainder; `COMMIT` itself only writes the commit record. The
   setting applies to the running transaction only, assigns no XID and
   costs about 0.3 ms. The BG-6 requirement is unchanged: `57014`, and
   nothing is committed.*
6. **Outside `W` (part of `ε`).** WAL flush and fsync of the commit
   record; synchronous-replication waits; the latency between a
   timeout and the next interrupt check (`CHECK_FOR_INTERRUPTS`);
   network round trips of the last statement and of `COMMIT`; a dead
   network while the client waits (bounded only by the client-side TCP
   settings of 6.11.9.5); the client's own Python time after the last
   statement up to `I_idle`. **There is no exact 150 s guarantee.**
   The bound the design claims is: a budgeted transaction stays open
   at most `W_stmt + I_idle + ε = W + ε`, with `ε ≤ ε_max` only as
   far as BG-9 has measured it and the TCP settings bound the network
   part.
7. **Measuring ε (BG-9).** On the isolated test database (PostgreSQL 16;
   *before the PostgreSQL 16 policy of 2026-12-23: PostgreSQL 13 and 16*): (a) `COMMIT` round trip with `synchronous_commit = on`,
   with and without a deferred trigger, many repetitions; (b) the
   overshoot of a `57014` beyond the set remainder (statement, lock
   wait, `COMMIT` with a slow deferred trigger); (c) the overshoot of
   `25P03` beyond `I_idle`; (d) the listener overhead per statement.
   The report gives maximum and high percentiles per case. Production
   values (network, storage, replication) must be measured again before
   the operational release (6.12.10).
   *2026-12-23: measured on PostgreSQL 16 in two runs of N = 100 per
   case. The method above is unchanged. The repetition count, the
   recording of individual values and the measurement conditions of
   those runs are in the measurement record 6.11.9.17 (decision D).*
   *2026-12-24: the steps of this method are shared by the regular test
   and the opt-in measurement with N repetitions (6.11.9.17 (9)); the
   method is unchanged.*
8. **Accepting ε.** `ε_max` is approved by the **owner** (WB-2), based
   on BG-9. Hard ceiling from the margin rule with the default values:
   `2 · (4(W + ε) + D_h + b) ≤ T` gives `ε ≤ 26 s` for `T` = 1,800 s
   (6.11.8 (10)). Proposal: `ε_max` = 5 s unless BG-9 shows more; never
   above the ceiling computed for the actual settings (6.11.9.11).
9. **Budget exceeded.** Statement path: `57014`, wrapped by SQLAlchemy
   as `OperationalError`; the transaction is rolled back (known); in the
   register `RequestRegisterBudgetExceeded` (6.11.9.8); in the importer
   run `failed`, `database_error`, summary `transaction_budget_exceeded`
   through the terminal transition guard (in a new transaction with a
   fresh budget); no further HTTP; exit code 1. `COMMIT` path: outcome
   uncertain (6.11.9.7). A guard transition that itself fails keeps the
   D34 outcomes (`not_executed`, `uncertain`, run stays `running`,
   fail-stale resolves it later).
10. **Attribution of `57014`** (WB-4). `57014` is also the code of an
    operator's `pg_cancel_backend`. Proposal: the summary is
    `transaction_budget_exceeded` when the listener's last remainder
    was at most the elapsed time (the listener keeps it per connection);
    otherwise `statement_cancelled`. Category `database_error` in both.
    *Tolerance approved 2026-12-23 (project owner): the comparison is
    `remainder ≤ elapsed + 50 ms` (`WB4_CLOCK_TOLERANCE_MS` = 50, one
    central constant in `app/ingestion/budget.py`). Reason: the
    remainder is computed with the server clock, the elapsed time with
    the client's monotonic clock; on PostgreSQL 16 in the test
    environment they differ by about ±1 ms per statement, so a real
    budget cancel was attributed to `statement_cancelled` about once in
    15. The tolerance is used **only for the attribution** of a `57014`;
    `W`, `W_stmt`, `I_idle`, `L`, `L_imp` and every timeout the server
    applies are unchanged, and it is not execution time. Bounds of the
    rule: all signals are required (SQLSTATE `57014`; a remainder and a
    start mark that the listener set for the cancelled statement and
    that every transaction boundary clears); a cancel that arrives more
    than 50 ms before the remainder (an operator's `pg_cancel_backend`,
    any other cancel) stays `statement_cancelled`; an operator cancel
    within the last 50 ms of the remainder is attributed to the budget,
    an inherent limit of a time-based rule. Other SQLSTATEs and the
    commit phases (a)/(b) are classified as before; a commit-listener
    `57014` uses the same rule.*

###### 6.11.9.2.1 Listener rule: INERROR, savepoints, commit [PROPOSAL; BG-13, BG-14]

* **Transaction status.** The listener reads
  `connection.connection.dbapi_connection.info.transaction_status`
  (psycopg `pq.TransactionStatus`: `IDLE`, `ACTIVE`, `INTRANS`,
  `INERROR`, `UNKNOWN`).
* **Apply** in `IDLE` (the first statement; its `set_config` starts the
  transaction) and `INTRANS`.
* **Skip** in `INERROR`: every statement except `ROLLBACK` and
  `ROLLBACK TO SAVEPOINT` fails there with `25P02`, so a `set_config`
  would fail *before* the savepoint rollback and break the idempotent
  insert path of `IngestionService` (FACT, 6.11.9.1). After
  `ROLLBACK TO SAVEPOINT` the status is `INTRANS` again and the next
  statement gets a fresh remainder. The skipped statement runs under the
  last remainder set (bounded) and the session backstop.
* **Skip** in `UNKNOWN` (a broken connection): the statement fails with
  a connection error and is classified as such (6.11.9.7).
* **Statement types.** Identified by the compiled construct, not by
  text: `RollbackToSavepointClause` is always skipped (it is the
  recovery step); `SavepointClause` and `ReleaseSavepointClause` are
  budgeted like any statement in `INTRANS`.
* **insertmanyvalues.** The listener fires once per batch (FACT); every
  batch gets the then-current remainder (BG-14). **executemany**
  (`ExecuteStyle.EXECUTEMANY`, e.g. ORM updates of several rows) fires
  the listener once for the whole call: whether PostgreSQL applies the
  timeout per pipelined statement or to the whole call is not proven
  (INFERENCE); BG-14 measures it. If the total can exceed the
  remainder, the fallback is DECISION NEEDED (WB-3): refuse
  `EXECUTEMANY` on the ingestion engine (`do_executemany` event raising
  a defect error) or accept the per-statement backstop. *(Still open
  after the approval of WB-3, as the approved rule says: the owner
  chooses the fallback when BG-14 shows it is needed.)*
  *Decided 2026-12-23 (project owner, after BG-14 on PostgreSQL 16):
  the fallback is needed and is **refusal**. BG-14 measured 8 pipelined
  statements of 600 ms each completing in 4.8 s under a remainder of
  3 s: `statement_timeout` bounds each statement of an executemany, not
  the call, so the total can exceed the remainder. The ingestion engine
  therefore refuses every DBAPI executemany in a `do_executemany`
  listener, before the dialect sends any statement of the batch; no
  partial batch can arise and SQLAlchemy does not fall back to another
  route. The error is `IngestionExecutemanyRefused`, deliberately not a
  `SQLAlchemyError` (a defect of the calling code; the database executed
  nothing): the importer classifies it as `internal_error`
  ("Unexpected error (IngestionExecutemanyRefused)"), the request
  register rolls back and propagates it unchanged (6.11.9.7); never
  `57014` or `transaction_budget_exceeded`. Ordinary `execute` and
  insertmanyvalues stay allowed (one `do_execute` per batch, each with a
  fresh remainder). FACT (SQLAlchemy 2.1, psycopg dialect):
  insertmanyvalues is used for INSERT … RETURNING only
  (`use_insertmanyvalues_wo_returning` is false); a multi-row INSERT
  without RETURNING is an executemany and is refused like any other;
  so is an ORM flush of several new objects with explicit primary keys
  and nothing to fetch (the ORM then omits RETURNING). No current
  ingestion path uses executemany (BG-11 importer run: 0
  calls; the PostgreSQL 16 regression). The restriction applies to the
  ingestion engine only: the listener is an event of that engine's own
  dialect, and the general engine and all non-ingestion database paths
  are unchanged.*
* **Listener failure.** Inside `before_cursor_execute`, an error is
  wrapped by SQLAlchemy (FACT) and is a statement-path error.
* **Commit listener.** Skips in `INERROR` and `UNKNOWN` (PostgreSQL turns
  `COMMIT` of an aborted transaction into a rollback; the outcome is
  classified as commit phase (b), 6.11.9.7). Otherwise it marks the
  connection's commit phase `preparing`, runs `set_config`, then marks
  `dbapi_commit`. An error of its own statement is caught and re-raised
  as `IngestionCommitPreparationError` (a `SQLAlchemyError` subclass
  carrying the original error), because the `commit` event is outside
  SQLAlchemy's wrapping (FACT); the phase marker proves that the DBAPI
  `COMMIT` was not sent.
  *Extended 2026-12-23 (BG-6 fix, owner permission): in `INTRANS` the
  listener runs, on one raw cursor and in this order, (1) `set_config`
  with the remainder (with `SELECT pg_sleep(0.005)` when it is used up,
  as in 6.11.9.2 point 2) and (2) `SET CONSTRAINTS ALL IMMEDIATE`, and
  marks `dbapi_commit` only after (2) succeeded. An error of (1) or (2)
  (the budget `57014`, a refused deferred constraint such as
  `23503`/`23505`/`23514`, a lost connection) is phase (a): the listener
  first rolls the server transaction back itself (the DBAPI connection's
  `rollback()`; if that fails, the connection is invalidated), then
  raises `IngestionCommitPreparationError`. FACT (SQLAlchemy 2.1): when
  the `commit` event raises, SQLAlchemy deactivates the transaction
  without a rollback and the pool skips its reset, so without this
  step an aborted connection would reach the next checkout; BG-13 and
  the phase (a) tests check that the next checkout is `IDLE`. In
  `INERROR`, `UNKNOWN` and `IDLE` nothing is run (unchanged).*
* **BG-11 refined (conditional on WB-3):** "every statement in `IDLE` or
  `INTRANS` except `ROLLBACK TO SAVEPOINT` is preceded by `set_config`"
  (6.11.8 (11) stays as history).

##### 6.11.9.3 XID and heartbeat [INFERENCE; BG-7]

| Operation | Assigns an XID? |
| --- | --- |
| `set_config(…, true)`, `now()`, `clock_timestamp()` | no (configuration and clock functions) |
| `pg_current_xact_id_if_assigned()` | no (unlike `pg_current_xact_id()`); available from PostgreSQL 13, so on the supported PostgreSQL 16 (availability, not a support requirement; 6.10) |
| `SELECT` without lock | no |
| row locks `FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, `FOR KEY SHARE` | yes (the lock is recorded in the row) |
| `INSERT`, `UPDATE`, `DELETE` | yes |
| `SAVEPOINT`, `RELEASE`, `ROLLBACK TO SAVEPOINT` | not by themselves; a write inside a savepoint assigns a sub-XID and the top-level XID, which stays assigned after `ROLLBACK TO SAVEPOINT` |
| `COMMIT`, `ROLLBACK` | end the transaction; the next one starts without an XID |

The sentinel of `commit_heartbeat` (the importer transaction holds no
XID when the heartbeat starts, D34 decision 146) therefore stays
correct with the listener: the only statements the listener adds before
it are `set_config` reads of the clock. The sentinel query itself is
preceded by `set_config` (BG-11). Transaction controls A and B (FACT,
WP6a) keep the importer session outside a transaction during HTTP, so
`I_idle` does not end it while a request is in flight; `on_body_progress`
and `on_wait` heartbeats open and commit their own short transactions.
BG-7 must show on PostgreSQL 16 that a transaction with only listener
statements has `pg_current_xact_id_if_assigned() IS NULL` (*before the
PostgreSQL 16 policy of 2026-12-23: on PostgreSQL 13 and 16*).
Heartbeat frequency and stale semantics are unchanged; no separate
decision is needed.

##### 6.11.9.4 O-40: importer lock timeout [PROPOSAL; WB-5, WB-6]

* Setting `INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS`, default 30 s,
  positive integer, independent of `L` (decision 101); start-up rule
  `L < L_imp ≤ W_stmt` (10 < 30 ≤ 140).
* **Mechanism, recommended: connection option.** The ingestion engine
  sets `-c lock_timeout=<L_imp ms>` at session level. Every transaction
  on that engine starts with `L_imp`: run creation (`_lock_source`,
  `FOR UPDATE` on the source row), `commit_heartbeat` (run row), data,
  lookups, count reads. The register's `_transaction` and the guard
  already set `L` transaction-locally as their first statement (FACT),
  which overrides `L_imp` for that transaction only and reverts at its
  end: request governance and the guard keep `L` (decisions 97, 134,
  142) without any change.
* **Alternative: `after_begin` session event** on the importer's
  sessions only (`set_config('lock_timeout', L_imp, true)` at the start
  of every importer transaction). Advantage: no session-level default
  on register connections. Disadvantages: one more statement per
  transaction; a session created by another path (count read,
  `_stored_status`) is not covered unless it is registered too; a
  forgotten session is unbounded. Both are bounded by `W_stmt` anyway.
* **`L_imp` is per lock acquisition**; a transaction with several lock
  waits is bounded in total by `W_stmt` (lock waits count towards
  `statement_timeout`).
* **55P03 during run creation, before `_execute`** (FACT today: an
  unhandled `OperationalError`, traceback). Proposal: `run` and `retry`
  catch `DBAPIError` with SQLSTATE `55P03` around the creation
  transaction, roll back (the session's whole transaction: no run row is
  created, no `retry` attempt row exists, nothing was planned or sent),
  and raise `LL2ImportError("Source lock not obtained within <L_imp> s;
  no import run was created and nothing was sent. Try again later.")`;
  `import_command` reports `Error: …` with exit code 1. No second
  attempt, no partial fallback. The D33/D34 rules (full rollback, no
  run-only fallback, no second attempt, original error primary, a
  `running` run left to fail-stale) apply unchanged to the guard paths
  after `_execute`; before `_execute` no run exists yet, so there is no
  `running` row to leave behind. The same mapping is proposed for
  `57014` and a lost connection during creation (summaries of
  6.11.9.7); other database errors keep today's behaviour (WB-6).
* **Uncertain `COMMIT` of the run creation (commit phase (b), WB-11)
  [Approved — project owner decision, 2026-12-24, no decision number].**
  *Behaviour.* `run` and `retry` map `ImporterCommitUncertain` from the
  creation commit to `LL2ImportError`. The message says that the
  outcome is uncertain, that an import run (with the id of the flushed
  run row) may have been created and started, and that nothing was
  sent. It points to `ll2-import status` and to `ingestion fail-stale`.
  `import_command` reports `Error: …` with exit code 1.

  *Invariants, kept and tested:*
  - no `_execute` after an uncertain commit, so no register, no client
    and no HTTP request;
  - no duplicate run: a committed run is `running`, and every follow-up
    attempt is refused by the source lock and the active-run check
    until fail-stale handles it;
  - no wrong failure status: the importer writes nothing to that run;
  - the message never claims that no run was created.

  *Deviation from WB-6.* This deviates from the literal WB-6 text, which
  names only `55P03`, `57014` and a lost connection and says "others
  unchanged" (that is, the error would propagate unchanged).
  *Reason:* the specific handling is more conservative. An unchanged
  propagation would leave a traceback that does not say whether a run
  exists. The mapping states the uncertainty and the way to resolve it,
  and it adds no second attempt and no automatic correction.
  Every other database error during run creation keeps today's
  behaviour, as WB-6 says.

  *The run id in the message.* It is known before the commit, because
  the row is flushed, so naming it needs no extra statement. A row
  with that id exists only if the commit went through. The id was
  added on 2026-12-24 after a check that it changes only the text.

  *Tests:*
  - `test_run_creation_commit_phase_b_is_uncertain_and_says_so`
    (`run`);
  - `test_retry_creation_commit_phase_b_is_uncertain_and_says_so`
    (`retry`);
  - `test_follow_up_after_a_committed_uncertain_run_creation_is_refused`.
* **55P03 inside `_execute`:** heartbeat → `database_error`,
  `import_run_lock_timeout` (PG-G10, unchanged); data or lookup
  transaction → `database_error`, `importer_lock_timeout`; register →
  `RequestRegisterLockTimeout` (unchanged).

##### 6.11.9.5 O-39: timeouts per layer [PROPOSAL; WB-7, WB-8]

| Phase | Controlled by | Setting (proposal) | Notes |
| --- | --- | --- | --- |
| DB pool checkout | SQLAlchemy `QueuePool` | `pool_timeout` = 30 s, `pool_size` = 3, `max_overflow` = 2 | the importer uses at most three connections at once (`db`, register session B, one diagnostic session); a leak becomes a pool timeout, not a hang |
| DB DNS and TCP connect | libpq | `connect_timeout` = 10 s | libpq applies it per host address attempt; without it libpq waits indefinitely (INFERENCE) |
| DB TLS | libpq, `sslmode` from `DB_SSLMODE` | inside `connect_timeout` | unchanged |
| DB dead peer during a statement or `COMMIT` | libpq socket options, Linux kernel | `keepalives=1`, `keepalives_idle=10`, `keepalives_interval=5`, `keepalives_count=3`, `tcp_user_timeout=20000` (ms) | a client waiting for a result of a live but busy server gets no false error (the kernel answers keepalives); a dead peer is detected after about 25 s of silence, or 20 s with unacknowledged data; `tcp_user_timeout` exists on Linux only (libpq ignores it elsewhere), `keepalives_*` are partly platform-dependent; the installed libpq (5.18) supports all of them (FACT) |
| SQL statement | PostgreSQL | remainder of `W_stmt` (listener) and backstop `W_stmt` | 6.11.9.2 |
| lock wait | PostgreSQL | `L_imp` (importer), `L` (register, guard) | inside `statement_timeout` |
| `COMMIT` | PostgreSQL + network | remainder; the commit record and the network are outside | part of `ε` |
| idle in transaction | PostgreSQL | `I_idle` = 10 s | FATAL `25P03` |
| HTTP DNS | the OS resolver in a helper process (WB-15, Option B2, 2026-12-27) | the remaining deadline | killed at the deadline; 6.11.9.10. *Before: `socket.create_connection` in the client, no provable bound* |
| HTTP TCP connect | the own network backend (2026-12-27) | `connect` = 10 s (decision 104) | per address, limited by the remaining deadline |
| HTTP TLS | httpcore | under `connect`/`read` per operation | inside `D_h` |
| HTTP write / read / pool | httpx | 30 s each (decision 105; O-39) | per socket operation; httpx pool wait irrelevant with keep-alive off and one request at a time |
| HTTP total | the watchdog | `D_h` = 190 s | one monotonic end time per HTTP attempt over the whole network operation including DNS and the body (6.11.9.9) |
| HTTP keep-alive | `Limits` on the own transport (6.11.9.9 (8)) | `max_keepalive_connections=0` | every attempt opens a new connection (WB-14) |

Space-Track stays outside WP6 (6.11.8 (7)). Proposed setting names
(all positive integers, parsed like the existing settings):
`INGESTION_TRANSACTION_BUDGET_SECONDS` (`W`, 150),
`INGESTION_STATEMENT_BUDGET_SECONDS` (`W_stmt`, 140),
`INGESTION_IDLE_IN_TRANSACTION_TIMEOUT_SECONDS` (`I_idle`, 10),
`INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS` (`L_imp`, 30),
`INGESTION_COMMIT_EPSILON_SECONDS` (`ε_max`, set after WB-2),
`INGESTION_DB_CONNECT_TIMEOUT_SECONDS` (10),
`INGESTION_DB_POOL_TIMEOUT_SECONDS` (30),
`INGESTION_DB_TCP_USER_TIMEOUT_MS` (20,000), the keepalive values as
fixed constants, `LL2_HTTP_DEADLINE_SECONDS` (`D_h`, 190; implemented in
WP6b.3, 6.11.9.9 (8)); the default of
`LL2_READ_TIMEOUT_SECONDS` becomes 30.

##### 6.11.9.6 Separate ingestion engine [PROPOSAL; WB-9; EN-1]

* **Module** `backend/app/ingestion/engine.py`:
  `create_ingestion_engine(settings, *, url=None, extra_options=())`
  builds the URL with `app.database.build_database_url` (the password
  from `DB_PASSWORD`, as today), `hide_parameters=settings.is_production`,
  the pool settings and `connect_args` of 6.11.9.5, and `options`
  composed of `-c statement_timeout=…`, `-c lock_timeout=…`,
  `-c idle_in_transaction_session_timeout=…` plus `extra_options` (the
  test schema's `search_path`). It then calls
  `install_transaction_budget(engine, budgets)` (the listeners of
  6.11.9.2) and, **as the very last step**, sets the marker
  `engine.info["cm.wp6b.ingestion_engine"]` to an immutable record of the
  budgets it was built with. Any exception before that leaves no marker
  and the engine is disposed.
* **The installer refuses** the general engine (`app.database.engine`)
  and an engine already carrying the marker (BG-4).
* **CLI.** `run_ingestion_command` builds the engine lazily, only for
  `ll2-import initial|incremental|reconcile|retry`, after the settings
  and start-up checks (6.11.9.12) and before `import_command`; a
  `sessionmaker(bind=engine, autoflush=False)` is passed as the
  importer's `session_factory`; `engine.dispose()` runs in `finally`
  (also after `LL2ImportError`, a configuration error or an unexpected
  exception, which keeps its present propagation). `status`,
  `ll2-register-source`, `ingestion fail-stale` and the API keep the
  general engine. Test seam: `main(…, ingestion_engine_factory=…)`
  receiving a function that must itself call `create_ingestion_engine`
  (no way to mark an arbitrary engine).
* **Importer check.** `import_command` and `LL2Importer.run`/`retry`
  verify, before `_lock_source`, that `session_factory.kw["bind"]`
  carries the marker and that its budgets equal the current settings;
  otherwise `ConfigurationError` (exit 1, "Configuration error: …"),
  before any run row or HTTP.
* **The marker as a contract [Approved — project owner decision,
  2026-12-24, no decision number].**
  - `cm.wp6b.ingestion_engine` is an in-process contract between the
    engine configuration (`create_ingestion_engine`) and the importer
    boundary (`check_ingestion_session_factory`). It is never stored or
    sent anywhere.
  - **Version 2** (`MARKER_VERSION`) records the engine options (WB-8)
    and the budgets (WB-1, WB-5). It is set as the very last step,
    after the configuration is complete.
  - The boundary accepts only the current version with matching
    options, matching budgets and installed listeners; anything else is
    refused fail-closed with `ConfigurationError`.
  - There is no backward compatibility with version 1, the WP6b.1
    marker without budgets. Version 1 was never committed or stored.
  - Any change to the content or the meaning of the marker requires a
    version increase and an entry in this section.
  - Tests:
    `test_marker_version_2_records_the_budgets_and_listeners_come_first`
    and `test_importer_boundary_compares_the_budgets`; since 2026-12-24
    also `test_a_marker_with_another_version_is_refused_fail_closed`
    (versions 1 and 3; the boundary, `run` and `retry`).
* **Tests.** A fixture `ingestion_pg` (next to `pg` in
  `tests/ingestion_support.py`) builds the engine with
  `create_ingestion_engine` on the temporary schema; every test that
  runs the importer moves to it (part of WP6b.1). Unit tests without a
  database keep their fakes where they never construct `LL2Importer`.
* **INFERENCE:** importing `app.database` creates the general engine as
  a side effect (no connection is opened); acceptable for the CLI. An
  alternative is to move `build_database_url` to a side-effect-free
  module (small refactor, WB-9).

##### 6.11.9.7 SQLSTATE classification and COMMIT semantics [PROPOSAL; WB-10, WB-11]

**Principle:** existing categories are kept. No class that is
`database_error` today becomes `internal_error` (the broad
`22`/`23`/`42` → `internal_error` mapping of 6.11.8 (4) is withdrawn
as a proposal). New are only more precise **summaries** and the
handling of the commit phase and of run creation. There is no rule
"every `psycopg.Error` is `database_error`": an unwrapped non-SQLAlchemy
exception keeps today's `internal_error` with re-raise, except the
commit-listener error, which is wrapped deliberately (6.11.9.2.1).

**Commit phases.** (a) *Before the DBAPI `COMMIT`*: flush statements
(statement path) and the commit listener's `set_config`
(`IngestionCommitPreparationError`, phase marker `preparing`). The
`COMMIT` was provably not sent; with an intact connection the
following rollback is known. *Extended 2026-12-23 (BG-6 fix, owner
permission): phase (a) also covers the enforcement of the deferred
constraints by the commit listener's `SET CONSTRAINTS ALL IMMEDIATE`
(6.11.9.2.1). A deferred constraint refused there is an ordinary
statement error, not an uncertain commit: in the importer category
`database_error` with the safe summary `Database error
(IngestionCommitPreparationError)`; a `57014` of the remainder there is
`transaction_budget_exceeded` (WB-4 attribution as for any statement).
A failure of the DBAPI `COMMIT` itself stays phase (b), always
uncertain (WB-11). The register and the guards keep their own
semantics: every failure of their commit step, phase (a) included,
keeps their agreed uncertain outcome (decision 115, D34).* (b) *During the DBAPI `COMMIT`* (phase
marker `dbapi_commit`, SQLAlchemy wraps the error): **always uncertain**,
whatever the SQLSTATE and the connection state (recommended, WB-11).
INFERENCE: an ErrorResponse to `COMMIT` means PostgreSQL did not commit
(the commit record cannot raise an ERROR), so the alternative "ERROR
with SQLSTATE and intact connection = known rollback" would be
technically defensible after BG-6; it is not recommended, because the
gain is a summary text and the risk is treating a lost response as a
rollback. (c) *After a successful DBAPI `COMMIT`* (refresh, logging,
report): the commit is known; an error there is classified on its own
and never treated as a rollback or as uncertain.

The register keeps its semantics: every failure in its commit step is
"commit outcome uncertain", register unreliable (decision 115); phase
(a) is **not** downgraded in the register (no exception proposed). The
importer gets a helper `_commit(db)` around its own commits (pages,
lookup phase B, run creation, heartbeat): phase (a) → the statement
classification below; phase (b) → `ImporterCommitUncertain`
(`database_error`, summary `commit_outcome_uncertain`, classified in
`_classify_failure` before the `SQLAlchemyError` branch). An uncertain
data commit is harmless for correctness (page processing is idempotent,
a retry re-imports) but is reported as such.

**Decision matrix** (connection: *intact* = `connection_invalidated` is
false and psycopg `closed`/`broken` false; *lost* = otherwise;
*register* = consequence when the error occurs in a register
transaction; *importer* = consequence in an importer transaction; *in-run
retry* = whether the importer repeats the database step: never; R1–R6 for
HTTP retries are unchanged; *run retry* = `ll2-import retry` allowed once
the run is final):

| # | SQLSTATE / signal | Phase | Connection | Commit outcome | Register | Importer (category, summary) | In-run retry | Run retry |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | any, in the commit listener | commit (a) | intact | not committed, known | uncertain, unreliable (unchanged) | statement classification of the original error (rows 3–12) | no | yes |
| 2 | any, during DBAPI `COMMIT` | commit (b) | intact or lost | **uncertain** | `Unavailable` "commit outcome uncertain", unreliable | `database_error`, `commit_outcome_uncertain` | no | yes |
| 3 | `57014` | statement | intact | rolled back, known | `RequestRegisterBudgetExceeded`, unreliable | `database_error`, `transaction_budget_exceeded` (or `statement_cancelled`, WB-4) | no | yes |
| 4 | `55P03` | statement | intact | rolled back, known | `RequestRegisterLockTimeout`, unreliable (unchanged) | `database_error`, `import_run_lock_timeout` (heartbeat) / `importer_lock_timeout` (other); before `_execute`: `LL2ImportError`, no run (6.11.9.4) | no | yes |
| 5 | `25P03` (or its FATAL seen as a lost connection) | between statements | lost | rolled back by the server; the client cannot prove it → treat as row 13 | `Unavailable`, unreliable | `database_error`, `idle_in_transaction_timeout` when the SQLSTATE is visible, else row 13 | no | yes |
| 6 | `40001` | statement | intact | rolled back, known | `Unavailable`, unreliable | `database_error`, `Database error (<type>)` (unchanged) | no | yes |
| 7 | `40P01` | statement | intact | rolled back, known | `Unavailable`, unreliable | `database_error`, unchanged | no | yes |
| 8 | class `08` | any | lost | statement: rolled back by the server, unprovable; commit: uncertain | `Unavailable`, unreliable | `database_error`, `database_connection_lost` | no | yes |
| 9 | `53`, `57P01`–`57P03`, `58`, `XX` | any | intact or lost | as rows 3/13 by connection state | `Unavailable`, unreliable | `database_error`, unchanged summary; `database_connection_lost` if lost | no | yes |
| 10 | `22`, `23`, `42`, `0A`, `25` (other than `25P03`), `3D`, `3F`, `P0` | statement | intact | rolled back, known | `Unavailable`, unreliable (unchanged) | **unchanged**: handled where the service catches them (`IntegrityError` → `ServiceConflictError`, record failures), otherwise `database_error`, `Database error (<type>)` | no | yes |
| 11 | unknown SQLSTATE | statement | intact | rolled back, known | `Unavailable`, unreliable | `database_error`, unchanged | no | yes |
| 12 | no SQLSTATE, `SQLAlchemyError` | statement | intact | rolled back, known | `Unavailable`, unreliable | `database_error`, unchanged; a non-SQLAlchemy exception stays `internal_error`, re-raised (unchanged) | no | yes (after the defect is understood) |
| 13 | no SQLSTATE | any | lost (`connection_invalidated`) | statement: unprovable; commit: uncertain | `Unavailable`, unreliable | `database_error`, `database_connection_lost` (commit phase: row 2) | no | yes |

The run category reaches the run row through the terminal transition
guard (D34), in a new transaction on a new or still valid connection;
its own failure keeps the D34 outcomes. Exit code 1 in every row (no
change: only `completed`/`completed_with_warnings` exit 0). The
`sending` request rows and `possibly_delivered` are never changed by this
classification; `interrupted` stays with recovery.

##### 6.11.9.8 `RequestRegisterBudgetExceeded` [PROPOSAL; WB-12]

* `class RequestRegisterBudgetExceeded(RequestRegisterUnavailable)`,
  sibling of `RequestRegisterLockTimeout`; summary constant
  `transaction_budget_exceeded`; raised in `_transaction` on the
  statement path for SQLSTATE `57014` (attribution rule of WB-4), after
  the `55P03` check; never on the commit path (row 2).
* Register unreliable afterwards (rule 5 of 5.2.1, unchanged); the
  planned row stays `planned` if the gate did not run (BG-5).
* Client: `_governed` maps it like every `Unavailable` to
  `LL2RequestRegisterError` (`database_error`), message "Request register
  unavailable (transaction_budget_exceeded)"; no change to the mapping
  order (the invariant error first).
* Importer: run `failed`, `database_error` through the guard; exit 1;
  no further HTTP. R1–R6 untouched.
* Exported from `app/ingestion/requests/__init__.py` like the siblings.

##### 6.11.9.9 HTTP watchdog: O-32i and O-32a [PROPOSAL; WB-13, WB-14, WB-16]

* **Scope (O-32i):** for LL2 the deadline `D_h` covers the whole call:
  DNS, TCP connect, TLS, request write, response headers, body
  streaming and reading, until the last socket read needed for the
  complete body (6.11.9.9 (5); *wording before 2026-12-27: "until
  `_read_body` returns", which also covered the heartbeats inside that
  function*). Body-progress heartbeats stay (they keep the stale clock
  fresh).
* **Mechanism (O-32a):** per attempt a deadline object (start =
  `monotonic()` before `build_request`), a `threading.Timer(D_h)` and a
  lock. The request carries `extensions={"trace": …}`; on
  `connection.connect_tcp.complete` the callback registers
  `return_value.get_extra_info("socket")`. When the timer fires it sets
  `expired = True` and, under the lock, calls
  `socket.shutdown(SHUT_RDWR)` on the registered socket; when the socket
  registers after expiry it is shut down at once. The blocked `recv`/
  `send` returns and httpcore raises a `TransportError` (`ReadError`,
  `WriteError`, `RemoteProtocolError` or `ConnectError`); TLS works on
  the same file descriptor (INFERENCE, HT-1/HT-2). The timer is
  cancelled in `finally` after `response.close()`.
  *2026-12-27 (owner decisions):* this bullet is the original text of
  WB-14, kept as history. Two parts of it are replaced: the registered
  socket is a duplicate (decision (1) below), and the timer is stopped
  before the database finalisation (decision (2) below).
  *2026-12-27 (hard deadline):* a third part is replaced: the own
  network backend registers the socket before the connect, not the
  trace callback after it (decision (4) below).
* **Keep-alive off** (`max_keepalive_connections=0`): every attempt opens
  a new connection, so `connect_tcp` always runs and the watchdog
  always finds the socket (HT-6; since 2026-12-27 through the own
  backend). Cost: one TCP+TLS handshake per
  request, negligible at 15 requests per hour.
* **Concurrent heartbeat.** `on_body_progress` runs on the worker thread
  between chunk reads; the timer may shut the HTTP socket meanwhile; the
  heartbeat's database transaction is unaffected (another socket) and
  finishes within `W + ε`; the next read raises. *2026-12-27:* a next
  read is needed only if the body is not complete yet, and it can also
  end as a normal, truncated return; the rule of decision (5) decides.
* **Client disposal.** The shut connection is discarded by httpcore;
  `client.close()` at run end is unchanged; timer threads are daemon
  threads and are cancelled in `finally` (HT-5 checks no thread is left).
* **Retries.** Each attempt has its own deadline; the retry decision is
  unchanged (O-32c, row "before headers"; LL2-1, HT-5).
* **Rejected:** an abandoned worker thread for the HTTP call (6.11.8);
  *since 2026-12-27* also the `AsyncClient` with `anyio.fail_after`. It
  is no alternative for a hard deadline: DNS still runs in a thread that
  cannot be stopped (measured, 6.11.9.10), and it adds a second I/O model
  to a synchronous code base. *(Before: "stays the alternative".)*

**Outcome mapping (D19/D34 kept: never `not_sent` after `sending`,
`possibly_delivered` conservative, `interrupted` only by recovery):**

| Situation | Row | Category / summary | Retry |
| --- | --- | --- | --- |
| deadline before headers (any phase including DNS, connect, TLS, write) | `transport_error`, `possibly_delivered = true` | `network`, `http_deadline_exceeded` (O-32c) | LL2: as a network error (`retry_reason = 'network_error'`, `MAX_ATTEMPTS`) |
| deadline after headers, during the body | `completed`, `http_status`, `body_status = 'read_error'` | `network`, `http_deadline_exceeded` | as today for a body read error |
| heartbeat confirms run not running (`LL2ImportRunNotRunningError`) during the body | `completed`, `read_error` | `internal_error`, `import_run_not_running` (existing branch) | none (LL2-15) |
| rate-limit wait (`on_wait`) | no HTTP in flight, no deadline | a heartbeat failure there → `LL2ImportRunNotRunningError` (unchanged) | unchanged |
| other transport error, deadline not expired | unchanged | unchanged (`network`, exception type) | unchanged |
| non-transport exception | unchanged (`finish_unknown` before headers; `read_error`/`unknown_error` after) | unchanged | unchanged |

**Precedence when watchdog and heartbeat fail almost together**
(owner's preference, WB-16): a *confirmed* run-not-running error wins,
because the run row is already final and no retry may follow; then the
deadline (`http_deadline_exceeded`); then any other transport error. In
code this falls out of the order: an exception raised by the heartbeat
propagates first and is handled by the existing branch; a read error
raised first while `expired` is set is a deadline, and a run that is no
longer running is then found by the next `before_attempt` before any
further HTTP.
*Clarified 2026-12-27:* the complete order, including other heartbeat
errors, is in decision (5) below ("Precedence of errors").

**HT-3 and HT-4 (conditional redefinition, if WB-13 and WB-14 are
approved):** HT-3 today asserts that the deadline stops at the headers
and HT-4 that a reused keep-alive connection survives; both contradict
the proposal. New definitions: **HT-3**: headers at once, a body
streamed slower than `D_h` in total → deadline after headers, row
`completed`/`read_error`/`network`/`http_deadline_exceeded`, at least one
`on_body_progress` heartbeat committed before it. **HT-4**: two
consecutive attempts each open a new connection (no reuse); expiry of
the first never touches the second; the second succeeds. The present
texts stay as history.

**Owner decisions for WP6b.3** [**Approved — project owner decision**,
2026-12-27; no decision numbers]. They follow the read-only technical
analysis of WP6b.3. They were not part of the approval of 2026-12-23.

**(1) Socket registration through `socket.dup()`: approved deviation
from WB-14.**

*Reason* [FACT]. WB-14 registers the socket object that
`connection.connect_tcp.complete` returns. When TLS starts,
`ssl.SSLContext.wrap_socket` moves the file descriptor to a new
`SSLSocket` and detaches the original object. In a loopback probe
(2026-12-27; Python 3.12.3, httpx 0.28.1, httpcore 1.0.9) the shutdown
of the registered object then failed with `EBADF` and the call ran on;
with a duplicate the call ended at the deadline, during the handshake,
the wait for headers and the body. LL2 uses HTTPS only. The inference
"TLS works on the same file descriptor" holds for the descriptor, not
for the registered Python object.

*Decision:*
- The watchdog registers a duplicate, made with `socket.dup()` from the
  socket that `connect_tcp.complete` returns, and uses it to break the
  underlying connection.
- The HTTP client stays the owner of its own socket and TLS state. The
  watchdog never manipulates the TLS state of the client's socket
  object directly.
- Both the original and the duplicated socket are guaranteed to be
  cleaned up.
- The solution must demonstrably work during the TCP connect, the TLS
  handshake, the wait for the response headers and the download of the
  response body.
- The implementation contains tests that show this under HTTPS.

*Unchanged from WB-14* (at this decision; the trace registration is
replaced by decision (4)): the trace extension, the timer per attempt, the
shutdown at once of a socket that registers after expiry, and
keep-alive off.

*Open for the owner: evidence for the TCP connect* (**resolved
2026-12-27 by decision (4)**; the text is kept as history). The trace delivers
the socket only after the connect has succeeded (6.11.9.10, FACT), so
during the connect there is nothing to duplicate or shut down. That
phase is bounded by the connect timeout `c` per connect attempt; a
socket that arrives after expiry is shut down at once. Whether a test
of this behaviour satisfies the condition "during the TCP connect" is
not decided here.

**(2) The deadline is also checked on a normal return.**

*Reason* [FACT]. After the shutdown the HTTP library does not always
raise: in the same probe a body without `Content-Length` and without
chunked encoding ended as a normal, truncated return.

*Decision:*
- An attempt whose HTTP deadline has expired is never recorded as
  successfully completed, also when the HTTP library raised no
  exception. *(2026-12-27: "expired" is defined in decision (5): the body
  was not read completely in time. The watchdog having fired is not
  enough by itself.)*
- The deadline status is determined, and the timer is stopped, before
  the database finalisation begins.
- The classification follows the WB-16 table above: a normal return has
  received headers, so the row "deadline after headers, during the
  body" applies (`completed`, `http_status`, `read_error`; `network`,
  `http_deadline_exceeded`).
- The retry rules, the semantics of `possibly_delivered` and the
  precedence of WB-16 are unchanged.

*Accepted consequence:* a response that arrives completely just around
the deadline can be treated conservatively as a deadline expiry and be
fetched again.

**(3) TLS test certificate through OpenSSL.**

- The certificate and the private key of the local HTTPS test server
  are generated with OpenSSL during the test.
- No private key and no generated certificate is added to Git.
- No new Python dependency is needed.
- The test environment must provide OpenSSL. When it is missing, this
  is reported clearly as an environment problem; the TLS test is never
  skipped silently.

**Owner decisions on the hard deadline for WP6b.3** [**Approved — project
owner decision**, 2026-12-27; no decision numbers]. They follow a
read-only feasibility study and continue the numbering above; the
owner's brief calls them decisions 1–4. Decisions (1)–(3) stay in force,
with the moment of registration in (1) replaced by (4).

**(4) Hard deadline: DNS helper process, own network backend, watchdog
before the connect** (owner's decision 1; amends WB-14, replaces Option A
of WB-15 by Option B2).

*Decision:*
- Every HTTP attempt has **one monotonic end time**, 190 s (`D_h`) after
  its start. It covers the complete network operation: DNS, TCP connect,
  TLS, sending, response headers and response body. It is not replaced
  by separate timeouts per phase. Those stay, but inside the deadline.
- The watchdog must be able to actually break off every phase.
- **DNS** runs in a separate helper process that can be killed
  (6.11.9.10).
- **TCP** goes through an own `httpcore` network backend. It creates the
  socket, registers a duplicate (`socket.dup()`) with the watchdog
  **before** `connect()`, and only then connects. With several
  addresses, every address gets at most the smaller of the connect
  timeout (10 s) and the remaining deadline.
- **TLS, sending, headers and body** are broken off by a shutdown of the
  same duplicate. TLS keeps using the original host name for SNI and
  the certificate check.
- Ownership stays as in decision (1): the HTTP client owns its socket and
  its TLS state, and the watchdog only touches its duplicate.
- The HTTP trace may stay for logging. It no longer registers sockets.
- Cleaning up sockets, descriptors, timer threads and child processes is
  part of the acceptance.

*Integration with httpx* [FACT, httpx 0.28.1, httpcore 1.0.9].
`httpcore.ConnectionPool` accepts a network backend, but
`httpx.HTTPTransport` has no public setting to pass one on. The
implementation therefore uses a small transport class for this
integration, which relies on an internal attribute of httpx. A test must
detect an unexpected change of that internal integration (HT-17).

*Meaning of "hard".* The network operation is broken off at the deadline
plus a small processing time, as long as the operating system runs the
process. No software solution can guarantee this on a suspended or frozen
machine.

*Evidence so far: a prototype, not production code* [FACT,
2026-12-27]. It ran outside the repository on Linux (WSL2) with Python
3.12.3, in an isolated network namespace, with deadlines of 0.4 s to 2 s
instead of 190 s.

| Phase or case | Behaviour without the new design | Prototype, deadline 2 s |
| --- | --- | --- |
| DNS hangs | 10.0 s with one name server; 56.1 s for a bare `getaddrinfo` with three name servers and a search domain | ended at 2.00 s |
| TCP connect hangs | bounded per address only | ended at 2.00 s |
| six unreachable addresses | 6.0 s with a connect timeout of 1 s | ended at 2.00 s in total |
| TLS handshake hangs; sending stalls; headers absent or trickling; body trickling | not measured in this series | each ended at 2.00 s |
| truncated body with a normal return | no exception | ended at 2.00 s, recognised as a deadline |
| simulated heartbeat of 2 s, started just before the deadline | — | network broken off on time; function returned at 3.54 s |

Other prototype results:
- 40 responses around the deadline: 20 complete, 20 deadline, none
  recorded as complete after the deadline. The prototype read the clock
  when it stopped the timer, which is stricter than the rule of decision
  (5). This result does not prove that rule.
- 20 hanging DNS lookups and 30 absent responses with a deadline of
  0.4 s: at most 3 ms late.
- No descriptors, threads or child processes were left behind.
- The helper process cost about 26 ms per attempt (median).

*Still to be proven in the production code* (6.11.9.13):
- the integration with the LL2 client, the register and the retries, with
  the classification of WB-16;
- real database heartbeats instead of a simulated delay;
- the rule for an attempt that is on time (decision (5)), with the moment
  of the last socket read;
- the helper process ending itself when the parent process is gone;
- an environment of the helper process without secrets;
- a crash or a failed start of the helper process;
- cleaning up over many repetitions in the real client.

**(5) Heartbeats stay; what the deadline does and does not bound**
(owner's decision 2; WB-13 unchanged).

- The database heartbeats during the reading of the body stay.
- The hard deadline applies to the **network operation**. It is **not** a
  hard upper bound for the return of the whole function.
- The function can take longer than 190 s when a database heartbeat or
  the database finalisation is still running. That time is bounded by the
  transaction budget (`W + ε` per transaction), not by `D_h`.
- When the deadline passes during a heartbeat, the network connection is
  broken off on time. The attempt is classified after the heartbeat has
  returned, with the rule and the precedence below.
- The margin formula of 6.11.9.11 is unchanged. It already counts the
  full `D_h`, and the database transactions separately.

*When an attempt is on time* [**Approved — project owner decision**,
2026-12-27; no decision number; clarifies WB-13, WB-16 and decision (2)].

- The deadline applies until the complete response body has been read
  from the network, according to the HTTP framing.
- An attempt is on time only if both conditions hold:
  (a) the HTTP library has confirmed the end of the body according to its
  framing;
  (b) the last socket read needed for that returned before the deadline.
- The moment of (b) counts, not the later moment at which the client
  establishes (a).
- In every other case in which the deadline has passed before the body
  was complete, the attempt is expired (`http_deadline_exceeded`, WB-16).
  How this relates to exceptions is in decision (8), V4: a non-transport
  exception keeps its existing classification.
- Data that had arrived at the operating system but had not been read by
  the client does not count as read.
- A database heartbeat never pauses, extends or disables the watchdog.
  Its duration counts towards the deadline as long as the body is not
  complete.
- A heartbeat that ends after the deadline does not make an attempt that
  was on time expired, even if the watchdog has fired in the meantime.
- The status is determined, the timer stopped and the connection closed
  before the database finalisation begins. The finalisation cannot
  change the network status that has been determined.

*Why the moment of the last read is needed* [FACT, `client.py`, httpcore
1.0.9, h11 0.16.0]. A heartbeat runs between two blocks of the body. Only
after it does the client ask for the next block and learn that there is
none. The clock at that point therefore includes the heartbeat. The own
network backend records the time after every socket read, also after the
change to TLS.

| Framing of the body | Can the end be confirmed without a new socket read? |
| --- | --- |
| `Content-Length` | yes, once the last byte has been read |
| chunked | only if the final chunk has already been read as well |
| end by closing the connection | no; a shutdown by the watchdog can look like a normal end, but that read returns after the deadline, so the attempt is expired |

*Precedence of errors* [approved with the rule above; the categories,
summaries and retry rules of WB-16 are unchanged]:

1. A confirmed run-not-running error of a heartbeat comes first, as in
   WB-16: `internal_error`, `import_run_not_running`, no retry.
2. Any other heartbeat error, such as a lock timeout or a lost database
   connection, keeps its existing classification, also when the deadline
   has passed. It never leads to a network retry, so that a database
   problem is not hidden.
3. Without a heartbeat error, `http_deadline_exceeded` applies when the
   deadline passed before the body was read completely. It comes before
   any other transport error (WB-16), but not before a transport error
   that occurred before the deadline, nor before a non-transport
   exception (decision (8), V4).
4. Without a heartbeat error, a body that was read completely in time is
   a successful network attempt (`completed`, `complete`), also when a
   heartbeat returned after the deadline.

*Replaced text, kept as history (2026-12-27, earlier the same day):* "the
attempt lasts until `_read_body` returns. If the last body heartbeat runs
past the deadline, the attempt is treated as expired, even if the last
byte had arrived in time."

**(6) One deadline per HTTP attempt** (owner's decision 3).

- Every HTTP attempt has its own deadline of 190 s; a retry starts with a
  new one.
- The retry rules are unchanged.
- One common deadline over all retries together is not allowed.

**(7) No proxy support** (owner's decision 4).

- The own transport does not support proxies from environment variables
  (such as `HTTP_PROXY`, `HTTPS_PROXY` and `ALL_PROXY`). FACT: httpx
  ignores these variables when a transport is passed to the client; the
  present client does follow them.
- *Operational consequence:* LL2 must be directly reachable from the
  machine that runs the import, with working DNS and outgoing HTTPS. In
  an environment that only allows traffic through a proxy the import does
  not work. Proxy support would need a new decision.

*Unchanged by (4)–(7):* WB-7 (all timeout values), WB-13, WB-16 with its
table, precedence and `possibly_delivered`, the retry rules, the OpenSSL
test certificate, and the database and transaction bounds. An expired
deadline during DNS therefore also stays `possibly_delivered = true`,
although no request was sent. Changing that needs a separate decision.

**(8) Completion after the final design review** [**Approved — project
owner decision**, 2026-12-27; no decision numbers]. V1 … V4 are the
labels of the review.

*V1. Bounded clean-up of the DNS helper process.*

- The helper is first asked to end normally (`SIGTERM`), with a bounded
  wait. If it is still there, it is ended by force (`SIGKILL`), again with
  a bounded wait.
- No wait and no join in the clean-up is unlimited. This also holds for
  the timer thread.
- A helper that is left behind never blocks the network deadline or the
  return of the attempt. The clean-up adds at most 0.20 s to the return.
- The same clean-up runs on every way out: an answer, an error, an expired
  deadline and an interruption (Ctrl-C).
- A clean-up that fails or is late is logged, without secrets.
- What is left behind is cleaned up as well as possible afterwards.
- The result of the attempt does not depend on the clean-up. An expired
  deadline stays `http_deadline_exceeded`, and a usable answer stays
  usable.

*Time limits and later clean-up* [approved by the owner; not measured
yet, shown by HT-7]. The limits are upper bounds: every step ends as soon
as the process or thread has ended.

| Step | At most |
| --- | ---: |
| wait after `SIGTERM` | 0.05 s |
| wait after `SIGKILL` | 0.10 s |
| join of the timer thread after its cancellation | 0.05 s |
| **all steps together** | **0.20 s** |

- Together they stay below the approved test tolerance of 0.25 s
  (6.11.9.13). The helper installs no handler for `SIGTERM`, so it normally ends
  at once and the waits are almost zero.
- The steps start when the lookup ends, or at the deadline. The network
  operation itself is not extended by them.
- They are fixed constants in the code, not settings.
- The parent closes its end of the pipe at once, whatever the helper does.
- A helper that is still there after `SIGKILL` is kept in a list. The
  client checks that list without waiting before the next DNS lookup and
  in `client.close()`. If the import process ends first, the operating
  system takes over.
- `B_bounded` is unchanged: at most 0.20 s per attempt falls within the
  existing allowance of the margin rule (6.11.8 (10)).

*V2. Configuration and runtime indicator.*

- WP6b.3 implements `LL2_HTTP_DEADLINE_SECONDS` (default 190, a positive
  integer, parsed like the existing LL2 settings) and
  `client.watchdog_active`, which tells whether the client works with an
  active watchdog.
- WP6b.5 stays responsible for the checks between settings (such as
  `c ≤ D_h`, `r ≤ D_h` and the margin rule), the start-up checks, and the
  refusal to start under invalid operational conditions. SU-1 stays
  active until then.

*V3. Run-level message.* After the last attempt the run-level message
shows `http_deadline_exceeded`, in the place where it shows the exception
type today, in both of these cases:

- a normal return that the deadline check finds to be expired, also when
  there was no exception at all;
- an `httpx.TransportError` that V4 classifies as an expired deadline:
  it was demonstrably caused by the watchdog, or it occurred after the
  deadline had passed.

*Demonstrably* means that the attempt recorded the intervention before the
network operation failed: the watchdog shut the socket down or ended the
DNS helper, or a time limit derived from the remaining deadline expired.
A recorded intervention is sufficient for `http_deadline_exceeded`, but
not necessary (V4). The request row and the run-level message use the same
determination, so they do not contradict each other. The underlying
exception may be kept in the technical log. The run category stays
`network`. A transport error that occurred before the deadline, without an
intervention as its cause, keeps its exception type in the message.
Decoding errors, Ctrl-C and heartbeat errors keep their classification and
precedence (V4, decision (5)).

*V4. Deadline check and existing exceptions.* The WB-16 table above stays
leading for exceptions. The deadline check does not override the existing
classification of a non-transport exception or of a heartbeat error. For
the network operation the deadline itself decides, not the question
whether the watchdog has recorded an intervention [clarified by the
project owner, 2026-12-27]:

- A network operation that was completed in time (decision (5)) keeps its
  existing outcome, also when the watchdog fires afterwards.
- A network operation that was not completed before the deadline is
  `http_deadline_exceeded`, also when the watchdog has not been able to
  record an intervention yet.
- A transport error that occurred before the deadline keeps the existing
  network classification, also when the client handles it after the
  deadline.
- A transport error demonstrably caused by the watchdog (V3) is
  `http_deadline_exceeded` as well.

*The moment of a transport error* is the moment at which the network
operation failed, on the real monotonic clock (note 4). The own backend
and the DNS step record it for an operation that fails there. If no failed
operation was recorded, for example with an injected test transport or an
error that the HTTP library raises itself, the moment at which the client
receives the exception counts. At or after the deadline is "not before the
deadline".

| What the client sees | Classification |
| --- | --- |
| normal return, body not read completely in time | `http_deadline_exceeded` (`completed`, `read_error`, `network`) |
| normal return, body read completely in time | successful |
| `httpx.TransportError` that occurred after the deadline had passed, with or without a recorded intervention | the deadline rows of the WB-16 table: `http_deadline_exceeded` |
| `httpx.TransportError` demonstrably caused by the watchdog (V3) | the deadline rows of the WB-16 table: `http_deadline_exceeded` |
| `httpx.TransportError` that occurred before the deadline, not caused by the watchdog | the existing WB-16 row: `network`, exception type |
| other exception that does not come from a heartbeat, such as a decoding error or Ctrl-C | the existing row "non-transport exception", also after the deadline |
| heartbeat error | the precedence of decision (5) |

*Implementation notes* [required for WP6b.3; they change no decision]:

1. **Check the deadline again directly after `connect()`.** If the timer
   fires between the registration and `connect()`, the shutdown fails,
   because the socket is not connected yet. The backend therefore checks
   the deadline again as soon as `connect()` returns. If it has passed,
   the backend records the intervention, closes the socket and does not
   start TLS.
2. **Start the DNS helper as a fresh program**, not as a copy (`fork`) of
   the import process. A copy would inherit its memory, including the API
   key. The environment is a fixed allowlist with only what the
   interpreter and the resolver of the operating system need, for example
   `PATH`, `LANG`, `RES_OPTIONS` and `LOCALDOMAIN`. Every other variable
   is left out.
3. **Switch keep-alive off on the transport itself**
   (`max_keepalive_connections=0`). FACT (httpx 0.28.1): `httpx.Client`
   ignores its own `limits` when a transport is passed to it.
4. **Use the real monotonic clock for the deadline** (`time.monotonic`),
   for the start, the timer and the moment of every socket read, never
   the injectable clock of the client. That clock stays for the pace of
   the heartbeats; existing tests let it jump. *Explicit fallback:* an
   injected test transport such as `MockTransport` records no socket
   read. Only there the moment at which the end of the body is confirmed
   counts, on the real monotonic clock. With the own transport a missing
   read moment means "not on time". The fallback is no evidence for
   HT-12 … HT-14.

##### 6.11.9.10 DNS [Approved — project owner decision, WB-15: Option B2 since 2026-12-27 (2026-12-23 until then: Option A, Option B1 only as fallback); HT-7, HT-8, HT-16]

**Current design (owner decision, 2026-12-27): Option B2, DNS in a helper
process.** It replaces Option A, which gives no bound and so does not
meet the hard deadline of 6.11.9.9 (4).

*Why a process and not a thread* [FACT, measurements of 2026-12-27]:
- With DNS in a thread (Option B1) the caller returned after 2 s, but the
  thread ran on until 10 s. A thread cannot be stopped from outside.
- `AsyncClient` with `anyio.fail_after` has the same limit: the error came
  after 2 s, but `asyncio.run` finished only after 10.1 s.
- A Python signal handler in the main process ran only after
  `getaddrinfo` had returned.

*Requirements:*
- The helper process resolves one name for one attempt, with the resolver
  of the operating system, and returns only the addresses.
- The parent ends it at the deadline, first normally and then by force,
  with bounded waits (6.11.9.9 (8), V1). In normal operation no process is
  left behind; a failed clean-up is logged and tried again later.
  *(Replaced 2026-12-27: "always waits for its end", which had no limit.)*
- It has its own end at the remaining deadline, enforced by the operating
  system. When the parent is gone it therefore ends itself, at the latest
  at the deadline of the attempt.
- It receives **no API key and no database password**, neither in its
  environment nor in its arguments or input. It is started as a fresh
  program with an allowlist of environment variables (6.11.9.9 (8),
  note 2).
- A failed start, a crash, an unusable answer and a DNS error are
  handled as an ordinary network error: `transport_error`,
  `possibly_delivered = true`, `network`, with the existing retry rules.
  This holds for a failure before the deadline; an expired deadline gives
  `http_deadline_exceeded` (6.11.9.9 (8), V4).
- It needs a POSIX system on which the importer may start a process.

*Implementation of the DNS step* [WP6b.3, step 3; used by the client since
step 5; `dns_helper.py`, `dns_resolver.py`]:

- *Start.* A fresh interpreter by its absolute path (`-I -S`) runs the
  helper file by its absolute path; it uses the standard library only.
- *Input.* Host, port and the absolute deadline on the system-wide
  monotonic clock, as arguments. Start-up time therefore never extends
  the deadline.
- *Environment.* The allowlist is `RES_OPTIONS` and `LOCALDOMAIN`,
  nothing else. This settles the examples in 6.11.9.9 (8), note 2: `PATH`
  is not needed with an absolute path, and `LANG` is not needed because
  the answer holds only addresses or an error number.
- *Answer.* One JSON object on the standard output, at most 64 KiB, valid
  only after the end of the stream. The deadline is checked before it is
  used, and again after the clean-up.
- *Own end.* `SIGALRM` with its default action at the deadline, armed
  before the lookup starts.

*Accepted residual risk* [**project owner**, 2026-12-27; no decision
number]: the start of the helper process itself cannot be forcibly broken off.
In exceptional cases the operating system can delay or block it. The
deadline keeps running during the start and is checked as soon as the
start returns; the helper is then ended and no DNS result is used. This is
an operational assumption about the operating system, like the meaning of
"hard" in 6.11.9.9 (4), and no guarantee that a process start can always
be broken off.

*Exact clean-up of the helper* (V1), after every outcome, including Ctrl-C:

1. The moment of a failure is recorded before the clean-up starts.
2. The parent registers the helper as not yet cleaned up and closes its
   end of the pipe.
3. `SIGTERM`, then a wait of at most 0.05 s.
4. If it is still there: `SIGKILL`, then a wait of at most 0.10 s.
5. If it is still there: it stays registered and is logged with its
   process id and without host or secrets. Before the next lookup and at
   close, it gets `SIGKILL` again and is checked without waiting.

The remaining 0.05 s of the 0.20 s of V1 is the join of the timer thread.

*Ctrl-C around the start.* The helper object registers itself before the
process is started, so an interruption during or directly after the start
still ends the process. *Residual risk:* an interruption between the
moment the operating system has created the process and the moment Python
has stored its process id cannot be excluded. That process then ends
itself, at the latest at the deadline.

*Implementation of the transport and the network backend* [WP6b.3, step 4;
used by the client since step 5; `http_transport.py`]:

- *Order per address.* Create the socket, set its timeout, register the
  duplicate, `connect()`, check the deadline, and only then TLS. The time
  limit of a connect is the smallest of 10 s (decision 104), the
  configured connect timeout and the remaining deadline.
  `LL2_CONNECT_TIMEOUT_SECONDS` can therefore only lower the maximum of
  10 s per address, never raise it; a higher value is not refused.
- *Ownership.* The client side owns the socket and its TLS state. The
  duplicate belongs to a guard; whoever takes it out of the guard under
  its lock is the only owner and shuts it down or closes it outside the
  lock. It is closed exactly once, and a descriptor number that is in use
  again is never hit.
- *TLS.* Python's `wrap_socket` skips the handshake for a socket that is no
  longer connected, and the result would send plain text (FACT, Python
  3.12.3). Before every read and write the stream therefore checks that a
  TLS session exists. The transport refuses every scheme but `https`.
- *After the deadline* no read or write is started any more; what the
  operating system still holds counts as not read (6.11.9.9 (5)).
- *Pool.* The own pool has keep-alive off, HTTP/1.1 only, no retries and no
  proxy.
- *Test seam for HT-9* [approved by the project owner, 2026-12-27]: the time
  limit of a connect is one method that only a subclass in the tests
  overrides. There is no argument, setting or environment variable for it.

*Implementation in the client* [WP6b.3, step 5; `client.py`]:

- *One attempt.* Begin the attempt (own deadline and watchdog), send, read
  the body, determine the network status, stop the watchdog, close the
  connection, and only then finalise the request row.
- *Closing* [approved by the project owner, 2026-12-28; no decision
  number]. An error while closing the response is logged with its type
  only. It changes no network status, prevents no finalisation and causes
  no retry. FACT: httpx closes a response by itself at the end of its body;
  the client postpones that until the status is determined.
- *Ctrl-C while closing* is raised after the finalisation.
- *Life cycle.* `client.close()` closes the transport and with it the
  backend and the DNS resolver.
- *`client.watchdog_active`* is true when the client works with
  `DeadlineTransport` and false for any other injected transport. Nothing
  is refused on it here; that is WP6b.5.

The text below is the comparison of 2026-12-23, kept as history. Its
recommendation (Option A) no longer applies.


FACT: `socket.create_connection` resolves the name inside the connect
call; the watchdog's socket exists only after it. INFERENCE: neither the
connect timeout nor the watchdog interrupts a blocking `getaddrinfo`;
resolver timeouts depend on the platform (`resolv.conf`, NSS modules,
container DNS). No hard DNS bound is claimed.

| | Option A: accept and monitor | Option B: bounded resolution in a custom httpcore network backend |
| --- | --- | --- |
| What | the deadline flag is set; the call returns when the resolver returns; the connect phase duration is logged from the trace events `connect_tcp.started`/`complete`; a resolver hang is a documented residual risk | `connect_tcp` of a custom `NetworkBackend` resolves with `getaddrinfo` in a helper thread (B1) or a helper process (B2) under the remaining deadline, then connects to the address; TLS still uses the original host name (SNI and certificate check unchanged) |
| Complexity | none | B1 moderate; B2 high |
| Reliability | bound depends on the OS resolver | B1: the worker is bounded, a hung resolver thread is abandoned (no socket, no request sent); B2: hard bound by killing the process |
| Platform | resolver-specific | B1 portable; B2 process start cost, platform-specific start methods |
| Worker impact | may block up to the resolver's own timeouts | B1 one leaked thread per hang (a run is failed after it); B2 none |
| Testability | HT-7 with a blocking resolver stub documents the overshoot | HT-7 asserts the bound |
| Safety consequence | a hang happens after the gate wrote `sending`; if it exceeds the heartbeat margin, fail-stale recovers the row as `interrupted` (decision 122 ff.): conservative and correct, but noisy | none beyond Option A |

Recommendation: **Option A for WP6b**, with HT-7 and the monitoring log,
because the outcome of a DNS hang is already safe (recovery owns it), LL2
sends 15 requests per hour, and B adds code in the most delicate path;
**Option B1** is the fallback if HT-7 or production monitoring shows
resolver hangs longer than the margin allows.

##### 6.11.9.11 Bounded importer call and the margin rule [computation and PROPOSAL; WB-17]

Timeline of a run (sequential unless marked as overlapping):

1. **Run creation** (one transaction, `≤ W + ε`; lock waits `≤ L_imp`
   each, inside `W_stmt`), commit, first heartbeat at `start_import_run`.
2. **Per attempt** (sequential): before-attempt heartbeat (`≤ W + ε`) →
   `plan` (`≤ W + ε`) → gate (`≤ W + ε`) → HTTP call (`≤ D_h`; connect
   `c`, per-operation `r`, TLS and body **inside** `D_h`, not added) →
   finalisation (`≤ W + ε`) → parsing `b`. Body-progress heartbeats run
   inside `D_h` and refresh the stale clock. *2026-12-27:* `D_h` bounds
   the network operation; a heartbeat that is running at the deadline can
   delay the return of the function by at most its own transaction
   (6.11.9.9 (5)).
3. **Retries** (`MAX_ATTEMPTS` = 3, two for 500, five consecutive 429
   waits): each attempt starts with its own heartbeat, so they are
   separate segments, not a sum.
4. **Rate-limit waits** (up to `max_rate_limit_wait_seconds` = 3,600 s):
   heartbeats every `I`; segment `I + W + ε`.
5. **Data and lookup transactions** between attempts: `≤ W + ε` each,
   followed by a heartbeat.
6. **Completion**: seal, read, heartbeat, guard (`L`, `≤ W + ε`).

The run length is not bounded (heartbeats keep it alive); what is bounded
is the **gap between two committed heartbeats**. Overlaps that must not
be added: `c` and `r` inside `D_h`; `L_imp` and `L` inside `W_stmt`;
`I_idle` and `W_stmt` inside `W`; body-progress heartbeats inside `D_h`.

`B_bounded = max(4(W + ε) + D_h + b, I + r + W + ε, 2(W + ε), I + W + ε)`
(segments G1, G3, G5/G7, G6 of 6.11.8 (10), with `ε` per budgeted
transaction). With the defaults and `ε = ε_max`: `B_bounded = 793 + 4ε`
s; the rule `2 · B_bounded ≤ T` holds for `T` = 1,800 s while
`ε ≤ 26 s`. Because `T`, `W`, `D_h` and `r` are configurable, the check
is computed **at start-up from the actual settings** (6.11.9.12), never
from constants; an unsafe combination is refused.

*Note 2026-12-28:* this subsection does not formally replace 6.11.3; for
the heartbeat points L2, L4 and L5 see 6.11.9.18 (1). The formula covers
the normal intervals, not the failure path (6.11.9.18 (3)). In step 2 the
parsing of an answer is the unbounded Python work `P` of 6.11.4; `b` in
the formula is the backoff.

##### 6.11.9.12 Start-up conditions replacing `WP6B_START_CONDITIONS` [PROPOSAL; WB-17]

| Moment | Checks | Failure |
| --- | --- | --- |
| settings validation (`Settings.from_env`, `LL2Settings.from_env`) | all new values positive integers; `W_stmt + I_idle ≤ W`; `0 < I_idle < W_stmt`; `L < L_imp ≤ W_stmt`; `0 < ε_max`; pool and connect timeouts positive; `c ≤ D_h`, `r ≤ D_h` | `ConfigurationError`, exit 1, before any engine |
| margin rule (same moment, pure function `wp6b_margin(settings, ll2_settings)`) | `2 · B_bounded ≤ T` with `ε_max` and the actual `T` | `ConfigurationError` naming the segment and the values (U-G1) |
| engine initialisation (`create_ingestion_engine`) | connect args and `options` composed; listeners installed; marker last | exception, engine disposed, no marker |
| importer initialisation (`import_command`, `LL2Importer.run`/`retry`) | the bind carries the marker with the current budgets; the client factory produces a client with an active watchdog (`client.watchdog_active`) and keep-alive off | `ConfigurationError`, before run creation or HTTP |
| first database connection of a run (before `_lock_source`) | `server_version_num ≥ 130000`; `SHOW idle_in_transaction_session_timeout`, `statement_timeout`, `lock_timeout` equal the configured values | `ConfigurationError`, before run creation |
| per run | the margin rule again with the settings in force (no cached values) | as above |

*2026-12-27 (6.11.9.9 (8), V2):* WP6b.3 provides
`LL2_HTTP_DEADLINE_SECONDS` and `client.watchdog_active`; the checks of
this table that use them belong to WP6b.5.

`run_start_refusal()` becomes the composition of these checks; SU-1
keeps refusing until WP6b.5 is accepted (decision 139 unchanged); SU-2
tests every check negatively.

##### 6.11.9.13 Consolidated WP6b test matrix [PROPOSAL; none written or run]

Existing IDs keep their meaning unless marked *redefined*
(conditional, the old text stays as history). New IDs were checked to
be unused in both documents and in `backend/tests`.

| ID | Status | Content | Phase |
| --- | --- | --- | --- |
| EN-1 | new | ingestion engine: lazy (no engine for `status`, `fail-stale`, `ll2-register-source` or the API), only the four run actions, marker set last and matching the budgets, the general engine refused by the installer and by the importer, `dispose` in `finally` on every exit path, `pool.checkedout() == 0` after a run, the test seam cannot mark a foreign engine | 6b.1 |
| BG-4 | existing | no effect on the general engine and on recovery; the installer refuses the general engine | 6b.1/6b.2 |
| BG-1, BG-2, BG-2b, BG-3, BG-5, BG-6, BG-6b, BG-8, BG-9, BG-10, BG-12, I-1 | existing | budget behaviour as in 6.11.8 (11); BG-9 also measures the listener overhead and the cases of 6.11.9.2 (7) | 6b.2 |
| BG-7 | existing | no XID from the listener statements, on PostgreSQL 16 (*before 2026-12-23: 13 and 16*) | 6b.2 |
| BG-11 | redefined (WB-3) | every statement in `IDLE`/`INTRANS` except `ROLLBACK TO SAVEPOINT` preceded by `set_config` | 6b.2 |
| BG-13 | new | `IntegrityError` inside `begin_nested()` → `ROLLBACK TO SAVEPOINT` succeeds, no `25P02`, the next statement gets a fresh remainder; the commit listener in an aborted transaction does not run `set_config`; a failing commit-listener statement raises `IngestionCommitPreparationError` with phase `preparing` | 6b.2 |
| BG-14 | new | insertmanyvalues: one `set_config` per batch, decreasing remainders, a batch beyond the remainder gets `57014`; executemany: measured total against the remainder (decides the WB-3 fallback) | 6b.2 |
| BG-15 | new | the classification matrix of 6.11.9.7, one case per row, register and importer side; summaries; register reliability; exit code | 6b.2 |
| PG-G9, PG-G3c | existing | budget `57014` in a data transaction / three summaries through the importer | 6b.2/6b.4 |
| PG-G10 | existing | heartbeat `55P03` → `import_run_lock_timeout` (now with `L_imp`) | 6b.2 |
| PG-G10r | new | `55P03` on the source lock during run creation, before `_execute` (and for `retry`): no run row, no attempt row, no request row, no HTTP, `LL2ImportError` text, exit 1, the failed run of a retry unchanged | 6b.2 |
| HT-1, HT-2 | existing | deadline against slow headers / no answer | 6b.3 |
| HT-3, HT-4 | redefined (WB-13, WB-14) | 6.11.9.9 | 6b.3 |
| HT-5 | existing | retry rules unchanged; no timer thread left | 6b.3 |
| HT-6 | new | keep-alive off: every attempt opens a new connection, `connect_tcp` fires, the watchdog registers the socket; TLS server (local test certificate): shutdown ends a blocked TLS read. *Extended 2026-12-27:* the backend registers the socket before the connect; a hanging TLS handshake is broken off (matrix below) | 6b.3 |
| HT-7 | redefined 2026-12-27 (WB-15, Option B2) | a hanging DNS lookup ends at the deadline; the helper process is gone (matrix below). *Before:* resolver stub blocking `getaddrinfo` beyond `D_h`: Option A documents the overshoot, the flag and the classification `http_deadline_exceeded`; Option B asserts the bound | 6b.3 |
| HT-8 … HT-17 | new 2026-12-27 | the hard deadline (matrix below) | 6b.3 |
| LL2-1, LL2-13 | existing | 17 client scenarios with the new defaults (`r` = 30); transport exception types before headers stay possibly delivered | 6b.3 |
| U-G1 | existing | start-up rule with the margin computed from the actual settings | 6b.5 |
| PG-G1c, PG-G4c, PG-G11 | existing | transport and run outcome with the register lock timeout; measured heartbeat gap below the computed `B_bounded` | 6b.4 |
| SU-1 | existing | refusal stays until WP6b.5 is accepted | 6b.5 |
| SU-2 | new | each check of 6.11.9.12 negative, in isolation, with no run row, no request row and no HTTP | 6b.5 |

Every PostgreSQL test of 6b.2 runs on PostgreSQL 16, the only supported
version (PostgreSQL 16 policy, 6.10), including BG-7, BG-13 and BG-14;
no PostgreSQL 13 test container is required. *Earlier text, kept as
history:* "Every PostgreSQL test of 6b.2 runs on PostgreSQL 13 and 16
(decision 90); a PG13 test container is a prerequisite of acceptance,
not of the start of WP6b.2." The tests themselves and their criteria
are unchanged.

*Status 2026-12-23 (the heading's "none written or run" is kept as
history):*
- the rows of phase 6b.1 (EN-1, BG-4) and of phase 6b.2 are written and
  pass on PostgreSQL 16;
- the rows of phase 6b.2 are BG-1 … BG-15, I-1, PG-G9, PG-G3c, PG-G10
  and PG-G10r, together with BG-4;
- the BG-9 measurement record is in 6.11.9.17;
- the rows of phases 6b.3–6b.5 are not written *(2026-12-28: the rows of
  6b.3 are written and run, see "Verification record of WP6b.3" below;
  those of 6b.4 and 6b.5 are not)*.
- *2026-12-28:* the scope of phase 6b.4 is worked out as a proposal in
  6.11.9.18 (9). The proposed test PG-G14 (failure path) is not part of
  this matrix yet.

See the status update of 2026-12-23 on WP6b.2 in the introduction.

*Additions 2026-12-24 (owner decisions on WB-6 and the marker; no new
test ID):*
- WB-6 phase (b):
  `test_retry_creation_commit_phase_b_is_uncertain_and_says_so` and
  `test_follow_up_after_a_committed_uncertain_run_creation_is_refused`
  (6.11.9.4);
- EN-1 marker version:
  `test_a_marker_with_another_version_is_refused_fail_closed`
  (6.11.9.6);
- BG-9: the opt-in measurement `test_wp6b2_bg9_measurement.py`, which
  shares its steps with `test_bg9_measure_epsilon` (6.11.9.17 (9)).

*Additions 2026-12-27 (owner decisions for WP6b.3, 6.11.9.9; no new test
ID; nothing written or run):*
- the tests of WP6b.3 show under HTTPS that the watchdog works with the
  duplicated socket in the phases named in decision (1);
- the local test certificate of HT-6 is generated with OpenSSL during
  the test; a missing OpenSSL is reported as an environment problem and
  never skipped silently (decision (3)).

**Test matrix of the hard deadline (WP6b.3)** [required by the owner's
decisions of 2026-12-27, 6.11.9.9 (4)–(7); none written or run at that
time; written and run since, see the verification record below]. The
existing IDs HT-1 … HT-7 are kept where they fit. HT-8 … HT-17 are new and
were checked to be unused in `docs` and `backend`.

Every test of an expired deadline checks three things:
- the operation ends within the deadline plus a tolerance of 0.25 s
  (approved by the owner, 2026-12-27), with small test deadlines;
- the classification is that of WB-16;
- no extra descriptors, threads or child processes are left.

| # | Situation | Must show in addition | ID |
| --- | --- | --- | --- |
| 1 | DNS hangs | the helper process no longer exists. Variants: a helper that ignores `SIGTERM` is ended by `SIGKILL`; a simulated helper that does not end at all does not block the return, is logged and is checked again, without waiting, before the next DNS lookup and in `client.close()`. In every variant the clean-up takes at most 0.20 s and the attempt returns within the deadline plus 0.25 s (6.11.9.9 (8), V1) | HT-7 (redefined) |
| 2 | the parent process disappears during DNS; what the helper receives | the helper ends itself, at the latest at the deadline; no API key or database password in its environment, arguments or input; its environment holds only variables of the allowlist | HT-8 |
| 3 | the TCP connect hangs (full accept queue) | the running connect is broken off; no socket of the attempt left in `SYN_SENT`. Variant: the socket timeout of the connect is longer than the deadline, so that only the watchdog can break it off. Variant: the deadline passes between the registration and the end of `connect()`; the check after `connect()` stops the attempt before TLS | HT-9 |
| 4 | several unreachable addresses | one total deadline, not one per address; the connect timeout per address is limited by the remaining time. The addresses come from a substitute list, for example `127.0.0.1` … `127.0.0.6` on one port with a full accept queue; connect timeout × number of addresses is larger than the deadline | HT-10 |
| 5 | the TLS handshake hangs | the server sees the end of the connection; the connect timeout in the test is longer than the test deadline, so that the watchdog ends the handshake | HT-6 (extended) |
| 6 | sending stalls | the client stops while the server reads nothing. Tested at transport level with a large artificial request: a real LL2 request is a small `GET` that fits in the socket buffer | HT-11 |
| 7 | headers absent or trickling | the server sees the end; row `transport_error`. HT-2 also with a request for `/api-throttle/`: same row, "throttle status unavailable" and the existing default wait. After the last attempt of a data request the run-level message shows `http_deadline_exceeded`, although an exception was raised | HT-1, HT-2 |
| 8 | body hangs or trickles | the server sees the end; row `completed`/`read_error`; the heartbeat interval is made smaller in the test, so that a heartbeat falls within the test deadline | HT-3 |
| 9 | truncated body with a normal return | never recorded as `complete`; `http_deadline_exceeded`; also when a heartbeat runs past the deadline; after the last attempt the run-level message shows `http_deadline_exceeded`. The outcome does not depend on a recorded intervention of the watchdog | HT-12 |
| 10 | response around the deadline, repeated | never `complete` when the body was not read in time; correct classification on both sides. The outcome is compared with the recorded moment of the last needed socket read, or of the failed operation, not with the clock of the test. This includes transport errors just before the deadline (existing network classification) and after it (`http_deadline_exceeded`) | HT-13 |
| 11 | a database heartbeat is running at the deadline | the network stops on time, although the function returns later; the four variants below | HT-14 |
| 12 | three attempts in a row | every attempt has its own deadline and connection; retry decision, backoff, `retry_reason` and `MAX_ATTEMPTS` unchanged | HT-4, HT-5 |
| 13 | tens of repetitions, with and without expiry | the numbers of descriptors, threads and processes stay constant. Also with an interruption (Ctrl-C) during DNS, before the headers and during the body: everything is cleaned up and the existing classification of the interruption stays | HT-15 |
| 14 | DNS error; the helper process crashes, gives an unusable answer or does not start | when it happens before the deadline: an ordinary network error, not a deadline and not `unknown`; existing retry rules; the run-level message keeps the exception type | HT-16 |
| 15 | integration with httpx | fails when the internal httpx integration changes unexpectedly or the own backend is not used; proxy variables in the environment are ignored. A real request to a local HTTPS server must demonstrably go through the own backend, also with proxy variables that point to an unreachable address | HT-17 |

*Variants of HT-14* (6.11.9.9 (5); in each one a database heartbeat runs
past the deadline):

| Variant | Situation | Expected |
| --- | --- | --- |
| 1 | the body was read completely in time | successful: `completed`, `complete`; no retry because of the deadline. For `Content-Length`, and for chunked with the final chunk already read |
| 2 | the body was not read completely in time | expired: `completed`, `read_error`, `network`, `http_deadline_exceeded`; existing retry rules. Case (a): the rest has not been sent yet; case (b): the rest is only in the buffer of the operating system, including a chunked body of which only the final chunk is missing. The same result when the next read raises a transport error instead of returning normally |
| 3 | the heartbeat finds that the run is no longer active | the existing error comes first: `completed`, `read_error`, `internal_error`, `import_run_not_running`; no retry |
| 4 | the heartbeat fails with another database error | the existing classification of that error stays; no `http_deadline_exceeded`, no network retry |

Rows 1–14 are the matrix of the feasibility study; the criteria of
HT-12, HT-13 and HT-14 were aligned with 6.11.9.9 (5) on 2026-12-27. The check of the
secrets in row 2 and row 15 follow from the requirements of 6.11.9.9 (4),
(7) and 6.11.9.10.

Test method:
- Rows 5–11 run over HTTPS with the OpenSSL certificate of decision (3).
  HT-12 … HT-14 need a real socket, because `MockTransport` has no socket
  read whose moment can be recorded.
- HT-14 uses real heartbeats (`commit_heartbeat`) on PostgreSQL 16. For
  example, a second session holds the run row until after the deadline;
  for variant 4 it holds the row until the lock timeout.
- Where a test must prove the watchdog, the timeouts per operation are
  longer than the test deadline. Otherwise they could end the phase first.
- The existing test fixtures refuse a client without an injected
  transport. That protection stays. The HTTPS tests inject the own
  transport with the generated test certificate as trusted certificate.
- For DNS a substitute helper process that hangs on purpose is
  recommended, because it works everywhere. A test with the real resolver
  in an isolated network is an optional extra.
- HT-3 and HT-4 keep their definitions of 6.11.9.9. HT-5 stays a unit
  test with an injected expiry. It also shows that a decoding error after
  the deadline keeps its classification (6.11.9.9 (8), V4), and it covers
  both sides for a transport error: one that occurred after the deadline
  without a recorded intervention is `http_deadline_exceeded`; one that
  occurred before the deadline but is handled after it keeps its exception
  type. In every case the request row and the run-level message agree, and
  the retry decision is the same.
- Tests with an injected transport use the fallback of 6.11.9.9 (8),
  note 4.
- The Space-Track parts of HT-1 and HT-5 (6.11.7) are not part of WP6b.3.

**Verification record of WP6b.3** [2026-12-28; HEAD `32ffdf6`, WP6b.3
uncommitted in the working tree].
*(State at the time of the verification; committed later on 2026-12-28 in
`203888d`.)*

*HT-14, set-up* (`backend/tests/test_ll2_ht14_postgres.py`). One chain,
with nothing under test replaced: `LL2Importer.run("initial")`, the
request register, `commit_heartbeat`, `DeadlineTransport` with its
watchdog, TLS over loopback sockets, and PostgreSQL 16.4 (isolated test
database, a temporary schema per test, fixture `pg` with
`budget_engine`). Only the LL2 data comes from a local test server.

- The injectable client clock is used only to make a heartbeat due after
  every body block. The deadline and the watchdog stay on the real
  `time.monotonic`. The test deadline is 1 s (10 s in HT14-A, where it
  must not expire).
- The order is forced, not timed: the server waits for the heartbeat; a
  separate session reads the committed `heartbeat_at` and the row version
  (`xmin`); a lock wait is proven with `pg_blocking_pids`; the lock is
  released only after the recorded intervention or deadline. A test whose
  starting situation is not reached fails.
- The request rows and the stored run are checked separately in
  PostgreSQL. Any other server version than 16 fails the tests.

*HT-14, results.* "Variant" refers to the variants of HT-14 above.

| Test | Situation | Result (request row; run) |
| --- | --- | --- |
| A (addition: heartbeats before the deadline) | body in five blocks; four heartbeats, each proven committed before the next block is sent | `completed`, `complete`; no intervention, no retry; run `completed` |
| B1 (variant 1), `Content-Length` and chunked | the last needed read is in time; the heartbeat after it waits for the run row past the deadline | order proven: last read < deadline < intervention < return of the heartbeat; still in time: `completed`, `complete`, no retry; run `completed` |
| B2 (addition: late finalisation) | network complete and watchdog stopped in time; the finalisation waits for the account-scope lock past the deadline | the outcome does not change: `completed`, `complete`, no intervention, no retry; run `completed` |
| C1 (addition: no heartbeat running at the deadline) | two of three parts of the body, each followed by a committed heartbeat; the rest never comes, in every attempt | three rows `completed`, `read_error`, `network`, `http_deadline_exceeded`; `retry_reason` `network_error` on the second and third; run `failed`, `network`, `Launch Library 2 unreachable (http_deadline_exceeded)` |
| C2-a (variant 2, case (a)) | the heartbeat runs past the deadline; the rest is never sent | first row `completed`, `read_error`, `network`, `http_deadline_exceeded`; one retry (`network_error`), which succeeds; run `completed` |
| C2-b (variant 2, case (b)) | as C2-a; the rest is unread in the buffer of the operating system | as C2-a; the buffered data does not count as read |
| C2-c (variant 2, case (b)) | as C2-b, chunked: all data is read, only the final chunk is still in the buffer | as C2-a |
| D (variant 4) | the heartbeat ends with `55P03` after `L_imp` (2 s in the test), after the intervention | `completed`, `read_error`, `unknown_error`, `OperationalError`; no retry; run `failed`, `database_error`, `import_run_lock_timeout: Database error (OperationalError)` |
| E (variant 3) | another session ends the run; it commits after the intervention, while the heartbeat waits | `completed`, `read_error`, `internal_error`, `import_run_not_running`; no retry; the stored run stays exactly as the other session left it |

`possibly_delivered` is `NULL` in all these rows: headers were received,
so the row is `completed`, for which the schema allows no value.

*HT-14, runs.* These are ten test cases (B1 has two, C2 three). Each new
case was first run alone and then three times in a row, all passed after
one correction: the first run of C1 failed on a wrong assumption in the
test. After the watchdog's shutdown the waiting read returns without
data, and that moment is recorded as a read too; the classification was
right. All ten passed again on PostgreSQL 16.4 in the final regression.

*Transport test made stable.* `test_many_attempts_leave_nothing_behind`
(`test_ll2_http_transport.py`) failed intermittently. A garbage
collection of Python took 46–73 ms there, longer than the test deadline
of 0.05 s, so that an attempt could expire before its connection was
made. The only change is that deadline: 0.05 s → 0.25 s. The assertions,
the number of attempts and the checks on descriptors, threads and
processes are unchanged. The whole file then ran five times in a row, not
in parallel: 89 passed, 0 failed, 0 skipped each time. Observed separately
after that: all 15 expiring attempts were ended by the watchdog, the 16
normal ones had no intervention, and no watchdog was left.

*Final regression* (2026-12-28, PostgreSQL 16.4): **1169 passed, 0 failed,
0 skipped**. The selection: the LL2 client, configuration, deadline,
transport, DNS, importer, policy, source, window, parser and fingerprint
tests, HT-14, the request register, WP6a, WP6b.1 and WP6b.2 tests, and the
ingestion and recovery tests on PostgreSQL.

*Remaining limitations:*

- The regression is a selection, not the full backend suite. The
  migration tests and the CLI tests were not run in this verification.
- The production values (`LL2_HTTP_DEADLINE_SECONDS` 190, heartbeat
  interval 60 s) were not tested in real time, and no real LL2 request
  was made.
- HT-14 uses fixed addresses instead of the DNS helper process, which has
  its own tests, and skips the waiting time between retries; the number
  and the order of the retries are checked.
- C2-c covers a final chunk that has arrived but was not read. A final
  chunk that is never sent has no HT-14 case of its own.
- A lost database connection during a heartbeat in a body is not covered.
- HT-14 was not run against deliberately broken production code.
- The HT-14 tests read internal fields of `HttpAttempt` and
  `DeadlineTransport`, and change with them.

##### 6.11.9.14 WP6b phasing [PROPOSAL]

The five phases are kept; no dependency forces a change. WP6b.3 depends
on none of WP6b.1/6b.2 and may run in parallel; the order stays.

| Phase | Scope | Decisions first | Order | Tests | Acceptance | Risks | Out of scope |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **6b.1** engine, marker, CLI | `app/ingestion/engine.py`, settings parsing of the DB options, CLI wiring, `ingestion_pg`, importer tests moved to it, importer marker check | WB-8, WB-9 | settings → engine with marker (listeners added in 6b.2; SU-1 keeps refusing until 6b.5 in any case) → CLI → fixtures | EN-1, BG-4, full regression | regression unchanged; EN-1 green | test migration size; `options` composition with `search_path` | listeners, watchdog |
| **6b.2** budget, XID, `L_imp`, classification | listeners, INERROR rule, commit phases, `L_imp` option, `RequestRegisterBudgetExceeded`, `_commit` helper, matrix summaries, run-creation mapping | WB-1, WB-2 (method), WB-3, WB-4, WB-5, WB-6, WB-10, WB-11, WB-12 | listeners → BG-7/BG-13/BG-14 → classification → importer | BG-*, I-1, BG-15, PG-G9, PG-G3c, PG-G10, PG-G10r | all green on PostgreSQL 16 (*before 2026-12-23: on PG13 and PG16*); `ε` measured and reported | savepoint path; executemany (*PG13 container: dropped 2026-12-23, PostgreSQL 16 policy, 6.10*) | HTTP |
| **6b.3** watchdog, HTTP timeouts | deadline object, DNS helper process, own network backend with registration before the connect, small transport class, no proxy support (*2026-12-27, 6.11.9.9 (4)–(7); before: trace registration*), keep-alive off, timeouts 30/30/30/10, `LL2_HTTP_DEADLINE_SECONDS`, `client.watchdog_active`, mapping, precedence | WB-7, WB-13, WB-14, WB-15, WB-16, WB-17 (setting name) | unit seam → local HTTP/TLS server tests → mapping | HT-1 … HT-17, LL2-1, LL2-13 | all green; tolerance of the deadline tests 0.25 s; no leaked thread, socket, descriptor or child process | internal httpx integration; process start per attempt (*before 2026-12-27: TLS shutdown behaviour; DNS residual*) | Space-Track client |
| **6b.4** integration, bounded call | importer and guard under the budget; measured heartbeat gaps | — (uses 6b.2/6b.3) | integration → gap measurement | PG-G1c, PG-G4c, PG-G11, full regression, concurrency | measured gaps below `B_bounded` with `ε_max` | measured `ε` above the proposal | start-up |
| **6b.5** start-up, regression | real checks replacing the tuple, including the checks on `LL2_HTTP_DEADLINE_SECONDS` and `client.watchdog_active`, margin function, version and `SHOW` checks; SU-1 release only after acceptance | WB-2 (value), WB-17, WB-18 | settings checks → engine/importer checks → first-connection checks | U-G1, SU-1, SU-2, full regression on PostgreSQL 16 (*before 2026-12-23: PG13 and PG16*) | everything green; owner's acceptance; operational release still separate (6.12.10, 6.11.9.15) | configuration drift between environments | operational release |

*Note 2026-12-28 on 6b.4 (project owner decisions, 6.11.9.18):* the phases
and the acceptance criterion are unchanged. Until `ε_max` is set in 6b.5,
the measured gaps are judged against `B_bounded` with `ε` = 0, which is
stricter for the same settings. The runtime gap monitor is in none of
these phases.

##### 6.11.9.15 External verification points

| Point | Before WP6b implementation | Before WP6b acceptance | Before operational release |
| --- | --- | --- | --- |
| LL2 next-page `limit` contract (decision 150; implemented fail-closed) | no | no | **yes** |
| `PROVEN_NOT_SENT` / LL2-13 (empty set is conservative; WP6b relies on `possibly_delivered = true`) | no | no (LL2-13 stays green with the empty set) | optional; only needed to make the classification less conservative |
| canonical UUIDs in stored LL2 launch ids (read-only operator check) | no | no | **yes** |

No real API request is made for any of them in this round.

##### 6.11.9.16 Owner decision table (WB-1 … WB-19)

Every entry: existing decision or open point; FACT; PROPOSAL (not
approved); alternatives; pros and cons; residual risk; test;
dependencies; **DECISION NEEDED**. *All nineteen entries are
**Approved — project owner decision** (2026-12-23): the PROPOSAL of each
entry is the approved choice, the alternatives are not chosen; the
labels are kept as history.*

* **WB-1 Budget mechanism (O-41).** Decisions 103, 107. FACT: no budget
  today. PROPOSAL: S2b + S2c, `W_stmt` 140, `I_idle` 10, session
  backstops. Alt.: PG17 `transaction_timeout` (outside the PG13 minimum;
  since 2026-12-23 outside the supported PostgreSQL 16,
  decision 140, future option only); client-side timer with
  `pg_cancel_backend` (more moving parts). Pro: server clock, PG13
  (since 2026-12-23: works on the supported PostgreSQL 16).
  Con: one extra statement per statement. Residual: `ε`. Tests: BG-*.
  Dep.: WB-9. **Approved — project owner decision** (2026-12-23; before: decision needed).
* **WB-2 `ε` measurement and `ε_max`.** Decision 103 derivation. FACT:
  not measured. PROPOSAL: method of 6.11.9.2 (7); `ε_max` 5 s unless
  BG-9 shows more, ceiling from the margin rule; owner approves the
  value. Alt.: no explicit `ε` (claims an exact `W`: rejected). Residual:
  production differs from the test database. Test: BG-9, PG-G11. Dep.:
  WB-1. **Approved — project owner decision** (2026-12-23; the method; the value of `ε_max` after BG-9, as stated; before: decision needed).
  *2026-12-23: BG-9 measured, two runs of N = 100 on PostgreSQL 16;
  record and owner decisions A–D in 6.11.9.17. The value of `ε_max`
  is not set (open, WP6b.5).*
* **WB-3 Listener rule (INERROR, savepoints, commit listener,
  executemany fallback).** FACT: 6.11.9.1. PROPOSAL: 6.11.9.2.1. Alt.:
  string matching of statements (fragile). Residual: executemany
  semantics. Test: BG-11 (redefined), BG-13, BG-14. Dep.: WB-1.
  **Approved — project owner decision** (2026-12-23; before: decision needed).
* **WB-4 Attribution of `57014`.** PROPOSAL: budget vs
  `statement_cancelled` by the last remainder. Alt.: always
  `transaction_budget_exceeded` (simpler, can mislabel an operator
  cancel). Test: BG-15. **Approved — project owner decision** (2026-12-23; before: decision needed).
  *2026-12-23: tolerance of 50 ms for the attribution only (6.11.9.2
  point 10), approved by the owner.*
* **WB-5 `L_imp` (O-40).** Decision 101. FACT: importer lock waits
  unbounded. PROPOSAL: `INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS` = 30,
  session option. Alt.: `after_begin` event. Pro: covers every importer
  session by construction. Con: a default also on register connections
  (always overridden by `L`). Test: PG-G10, PG-G10r, BG-3. Dep.: WB-9.
  **Approved — project owner decision** (2026-12-23; before: decision needed).
* **WB-6 Run creation errors before `_execute`.** FACT: unhandled
  `OperationalError` today. PROPOSAL: `55P03`, `57014`, lost connection →
  `LL2ImportError`, exit 1; others unchanged. Alt.: map every database
  error there. Test: PG-G10r. **Approved — project owner decision** (2026-12-23; before: decision needed).
  *2026-12-24 (owner decision, no decision number):* an uncertain
  `COMMIT` of the run creation (commit phase (b)) maps to
  `LL2ImportError` with a message that states the uncertainty and names
  the run id. This is approved as design behaviour, a recorded
  deviation from "others unchanged" because it is more conservative
  (6.11.9.4). The rest of WB-6 is unchanged.
* **WB-7 HTTP timeouts (O-39).** Decisions 104, 105. FACT: 60/60/60/10.
  PROPOSAL: 30/30/30/10 for LL2. Alt.: keep write/pool at 60 (no
  effect with keep-alive off). Test: LL2-1, U-G1. **Approved — project owner
  decision** (2026-12-23; before: decision needed).
* **WB-8 Database connection settings.** FACT: none set. PROPOSAL:
  `connect_timeout` 10, `pool_timeout` 30, pool 3+2, keepalives
  10/5/3, `tcp_user_timeout` 20 s. Alt.: no TCP settings (unbounded
  network part of `ε`). Residual: Linux-only `tcp_user_timeout`. Test:
  EN-1, BG-9. **Approved — project owner decision** (2026-12-23, the values; before: decision needed).
* **WB-9 Separate lazy ingestion engine.** Decision 138. PROPOSAL:
  6.11.9.6 including the fixture migration; optional extraction of
  `build_database_url`. Alt.: listeners on the general engine (rejected:
  affects API and recovery, BG-4). Test: EN-1. **Approved — project owner decision** (2026-12-23; before: decision needed).
* **WB-10 Classification: keep existing categories, new summaries
  only.** FACT: `SQLAlchemyError` → `database_error`. PROPOSAL: matrix
  of 6.11.9.7; the 6.11.8 (4) `internal_error` mapping withdrawn. Alt.:
  6.11.8 (4) (changes existing behaviour). Test: BG-15, PG-G3c.
  **Approved — project owner decision** (2026-12-23; before: decision needed).
* **WB-11 COMMIT semantics.** Decision 115 (register). PROPOSAL: phase
  (b) always uncertain in register and importer; phase (a) known only by
  the phase marker, and only in the importer. Alt.: ERROR at `COMMIT`
  with intact connection = known rollback. Test: BG-6, BG-13, BG-15.
  **Approved — project owner decision** (2026-12-23; before: decision needed).
* **WB-12 `RequestRegisterBudgetExceeded`.** Decisions 97, 115, 117.
  PROPOSAL: 6.11.9.8. Alt.: no subclass, summary text only. Test: BG-5,
  BG-15. **Approved — project owner decision** (2026-12-23; before: decision needed).
* **WB-13 Watchdog scope (O-32i).** Decisions 102, 106. PROPOSAL: whole
  call for LL2; HT-3 redefined. Alt.: headers only (6.11.1). Residual:
  DNS (WB-15). **Approved — project owner decision** (2026-12-23; before: decision needed).
  *2026-12-27:* unchanged and confirmed, including the body heartbeats:
  the deadline bounds the network operation, not the return of the
  function (6.11.9.9 (5)). The DNS residual is removed by WB-15,
  Option B2.
  *2026-12-27, clarification:* unchanged in substance; the scope ends
  with the last socket read needed for the complete body, not with the
  return of `_read_body` (6.11.9.9 (5)). Test: HT-12 … HT-14.
* **WB-14 Watchdog technique (O-32a).** PROPOSAL: trace + socket
  shutdown + keep-alive off; HT-4 redefined. Alt.: `AsyncClient` +
  `anyio.fail_after`. Test: HT-1, HT-2, HT-6. **Approved — project owner decision** (2026-12-23; before: decision needed).
  *2026-12-27 (owner decision, no decision number):* approved deviation
  from the original text: the watchdog registers and shuts down a
  duplicate of the socket (`socket.dup()`), because the registered
  socket object is detached when TLS starts (6.11.9.9, decision (1)).
  The rest of WB-14 is unchanged.
  *2026-12-27, second amendment (owner decision, no decision number):*
  an own `httpcore` network backend registers the duplicate before
  `connect()`; the trace is for logging only. `socket.dup()`, the timer
  per attempt, the ownership and keep-alive off stay (6.11.9.9 (4)).
  Tests: also HT-9 … HT-15 and HT-17.
* **WB-15 DNS.** PROPOSAL: Option A with HT-7 and monitoring; B1 as
  fallback. **Approved — project owner decision** (2026-12-23; before: decision needed).
  *2026-12-27 (owner decision, no decision number):* **Option A is
  replaced by Option B2**, DNS in a helper process that can be killed,
  because Option A gives no bound and a thread (B1) cannot be stopped
  (6.11.9.10). Tests: HT-7 (redefined), HT-8, HT-16. The clean-up of the
  helper is bounded (6.11.9.9 (8), V1).
* **WB-16 Deadline classification (O-32c) and precedence.** Decisions 58,
  72, 82. PROPOSAL: 6.11.9.9 table; confirmed run-not-running first.
  Test: HT-1, HT-3, HT-5, LL2-15. **Approved — project owner decision** (2026-12-23; before: decision needed).
  *2026-12-27 (owner decision, no decision number):* addition: the
  deadline is also checked on a normal return, before the database
  finalisation, and is then classified by the same table (6.11.9.9,
  decision (2)). The table and the precedence are unchanged.
  *2026-12-27, clarification (owner decision, no decision number):* the
  moment of the last needed socket read decides whether an attempt is on
  time, and a heartbeat error other than run-not-running also comes
  before the deadline, without a network retry (6.11.9.9 (5)).
  Categories, summaries and retry rules are unchanged. Test: HT-14.
  *2026-12-27, final review (owner decision, no decision number):* the
  table stays leading for exceptions. The run-level message shows
  `http_deadline_exceeded` for an expired normal return and for a
  transport error demonstrably caused by the watchdog (6.11.9.9 (8), V3
  and V4). Test: HT-1, HT-2, HT-5, HT-12, HT-16.
  *2026-12-27, clarification of V4 (owner decision, no decision number):*
  "deadline not expired" in the table refers to the moment at which the
  transport error occurred. A network operation not completed before the
  deadline is `http_deadline_exceeded`, also without a recorded
  intervention of the watchdog. The table, the precedence and the retry
  rules are unchanged. Test: HT-5, HT-12, HT-13, HT-14.
* **WB-17 Start-up checks and the runtime margin rule.** Decisions 93,
  139. PROPOSAL: 6.11.9.11–6.11.9.12, setting names of 6.11.9.5. Test:
  U-G1, SU-2. **Approved — project owner decision** (2026-12-23; before: decision needed).
  *2026-12-27:* `LL2_HTTP_DEADLINE_SECONDS` and `client.watchdog_active`
  are implemented in WP6b.3, the checks on them in WP6b.5 (6.11.9.9 (8),
  V2).
* **WB-18 Phasing.** PROPOSAL: 6.11.9.14. **Approved — project owner decision** (2026-12-23; before: decision needed).
* **WB-19 Committing the accepted WP6a before WP6b starts** (process,
  no design change). FACT: WP6a uncommitted. PROPOSAL: the owner commits
  WP6a first, so that WP6b is reviewable on its own. **Approved — project owner
  decision** (2026-12-23; carried out: WP6a committed as `e3de075`;
  before: decision needed, the owner's own action).

##### 6.11.9.17 BG-9 measurement record (WP6b.2) and owner decisions A–D [FACT: measurements of 2026-12-23; **Approved — project owner decision**: A–D, 2026-12-23]

This subsection records the BG-9 measurement of `ε` for WP6b.2 (method
6.11.9.2 point 7; WB-2). It is added after the approval of 6.11.9 and
changes nothing in 6.11.9.1–6.11.9.16.

- The two acceptance runs of N = 100 are recorded separately. **Run 2
  is a new measurement run and does not replace run 1.**
- The earlier preliminary measurements are kept as history in (6).
- `ε_max` is **not** set here: that is an owner decision (WB-2),
  taken in WP6b.5.
- No budget, timeout, WB-4 tolerance, test or code was changed for
  these measurements.

Labels: **FACT** (measured), **INFERENCE** (interpretation),
**Approved** (owner decision), **OPEN** (still to verify).

**(1) Common setup of runs 1 and 2 [FACT].**

*Normative reference.* The test
`backend/tests/test_wp6b2_transaction_budget.py::test_bg9_measure_epsilon`.

*Harness.* A temporary harness outside the repository, chosen by the
owner. It imports every helper, constant and fixture of that test
unchanged: `MEASURE_ENV`, `budget_engine`, `_deferred_trigger`,
`create_scratch`, `held`, `backend_pid`, the `pg` fixture and the
autouse fixture `no_real_client`, with `tests/conftest.py` loaded.
The SQL, the marked ingestion engine with the budget listeners, the
temporary schema, the order and nesting of the steps and the overshoot
formulas are therefore those of the test.

Differences from the test, all required by the owner:
- 100 repetitions per case instead of 40/4/3/3/1;
- every individual value is recorded;
- each sample is classified valid, failed or invalid instead of
  aborting at the first unexpected outcome;
- no retries, and no value removed.

The harness file was identical in both runs (sha256 checked). It is
not part of the repository. *(2026-12-24: it is now archived unchanged
in `docs/measurements/bg9/`, and its durable successor is the opt-in
test of (9).)*

*Settings and environment.*

| Item | Value |
| --- | --- |
| Budgets of the measurement | `MEASURE_ENV`: `W` 3 s, `W_stmt` 2 s, `I_idle` 1 s, `L_imp` 2 s, `L` 1 s. The production defaults (150/140/10/30/10 s) were not used and are unchanged |
| WB-4 tolerance | 50 ms (unchanged; it plays no part in BG-9) |
| Database | Isolated test container `cm-test-db` (`postgis/postgis:16-3.4`, PostgreSQL 16.4, `server_version_num` 160004; data directory on tmpfs; 127.0.0.1:55432) under Docker Desktop on WSL2 |
| Software | Python 3.12.3, SQLAlchemy 2.1.10, psycopg 3.3.10, libpq 18.0.7 |
| Clock of the test environment | Before both runs the owner disabled Ubuntu `systemd-timesyncd` in the WSL distribution (2026-12-23). It had stepped `CLOCK_REALTIME` by about 0.45–0.64 s every about 33 s, while WSL's own `chronyd` also adjusted the clock. PostgreSQL uses that clock for its timeouts, so timeouts fired early in real time. Afterwards a 60 s measurement showed no steps. During both runs `systemd-timesyncd` stayed `inactive`/`disabled`, and the `boot_id` and the host–container offset were constant before and after |

*Cases.* Values in ms. Percentiles use the index rule of the test's
`_summary`, `ordered[max(0, int(n·q) − 1)]`, which is the nearest-rank
rule for n = 100.

| Case | What is measured |
| --- | --- |
| (a) | `COMMIT` round trip, including the commit listener, without a trigger and with a fast deferred trigger |
| (b) | Overshoot of `57014`. Statement: client time minus `W_stmt`. Lock wait: client time minus (`W_stmt` − 0.5 s), where 0.5 s is the preceding `pg_sleep`. `COMMIT` with a slow deferred trigger: client time minus (`W_stmt` − server time already elapsed) |
| (c) | Overshoot of `25P03`: time until the backend disappears from `pg_stat_activity`, polled every 10 ms from a second session, minus `I_idle` |
| (d) | Listener overhead per statement: the mean over 200 statements on the ingestion engine minus that on the general engine, one sample per pair |

**(2) Run 1 [FACT].**

*Time.* 2026-12-23, 21:31:59–21:44:06 UTC; pytest exit 0, 727.6 s.

*Conditions.* The setup of (1). Frontend, backend, other applications
and the load on WSL were not checked or recorded for this run. The
development database container was running.

| Case | Valid / failed / invalid | min | median | p95 | p99 | max |
| --- | --- | --- | --- | --- | --- | --- |
| (a) `COMMIT`, no trigger | 100 / 0 / 0 | 0.885 | 1.076 | 1.942 | 2.408 | 3.112 |
| (a) `COMMIT`, fast deferred trigger | 100 / 0 / 0 | 0.934 | 1.021 | 1.377 | 1.502 | 1.588 |
| (b) `57014` overshoot, statement | 100 / 0 / 0 | 1.535 | 1.714 | 2.069 | 2.249 | 2.271 |
| (b) `57014` overshoot, lock wait | 100 / 0 / 0 | −95.403 | −0.425 | 0.637 | 25.691 | 38.151 |
| (b) `57014` overshoot, `COMMIT` with slow deferred trigger (all outcomes `57014`) | 100 / 0 / 0 | 0.872 | 1.357 | 1.860 | 2.022 | 2.137 |
| (c) `25P03` overshoot | 100 / 0 / 0 | 0.826 | 6.580 | 12.329 | 13.000 | 13.223 |
| (d) listener overhead per statement | 100 / 0 / 0 | 0.237 | 0.396 | 0.467 | 0.475 | 0.522 |
| (d) statement, ingestion engine | 100 / 0 / 0 | 0.736 | 0.787 | 0.872 | 0.901 | 0.906 |
| (d) statement, general engine | 100 / 0 / 0 | 0.369 | 0.392 | 0.454 | 0.523 | 0.575 |

*Anomalies.*
- **Lock wait.** 94 of 100 values lie within ±3 ms. The six outside are
  samples 28 (−4.54), 62 (+11.01), 72 (−95.40), 74 (−95.27), 75
  (+25.69) and 76 (+38.15), counted from 0 in measurement order. The
  extremes form one consecutive block, samples 72–76.
- **`25P03`.** 15 of 100 values lie above 10 ms.
- The largest maximum, 38.151 ms, is far below the ceiling of 26 s
  (6.11.9.2 point 8).

**(3) Run 2, the controlled re-measurement [FACT].**

*Time.* 2026-12-23, 21:51:03–22:03:10 UTC; pytest exit 0, 726.8 s.

*Conditions*, set by the owner for this run and checked before, during
(30 samples, every 20 s) and after it:

1. Frontend off: no development server; ports 3000 and 5173 free.
2. Backend off: no uvicorn; port 8000 free.
3. No other users of the test database: 0 client sessions before the
   run. During the run the count was a constant 3, which matches the
   harness's own connections (ingestion engine, general test engine,
   lock holder). Application names were not recorded per sample, so
   this match is inferred, not proven.
4. Only PostgreSQL and the test environment: **not strictly met.** By
   the owner's choice the run went ahead while the development database
   container `constellation-monitor-db` and three IDE extension
   processes ran idle. The development container was at 0 % CPU except
   for short peaks of 5.3–7.6 % in 3 of 30 samples.
5. No heavy work in WSL: CPU 88.9–99.0 % idle, load average 0.3–0.6.

| Case | Valid / failed / invalid | min | median | p95 | p99 | max |
| --- | --- | --- | --- | --- | --- | --- |
| (a) `COMMIT`, no trigger | 100 / 0 / 0 | 0.889 | 1.068 | 1.740 | 2.188 | 2.292 |
| (a) `COMMIT`, fast deferred trigger | 100 / 0 / 0 | 0.952 | 1.037 | 1.290 | 1.615 | 1.698 |
| (b) `57014` overshoot, statement | 100 / 0 / 0 | 1.532 | 1.748 | 2.067 | 2.358 | 2.435 |
| (b) `57014` overshoot, lock wait | 100 / 0 / 0 | −1.517 | −0.458 | 0.531 | 0.587 | 0.616 |
| (b) `57014` overshoot, `COMMIT` with slow deferred trigger (all outcomes `57014`) | 100 / 0 / 0 | 1.002 | 1.337 | 2.042 | 2.120 | 2.633 |
| (c) `25P03` overshoot | 100 / 0 / 0 | 0.703 | 6.160 | 12.957 | 13.157 | 13.384 |
| (d) listener overhead per statement | 100 / 0 / 0 | 0.326 | 0.384 | 0.434 | 0.461 | 0.473 |
| (d) statement, ingestion engine | 100 / 0 / 0 | 0.724 | 0.768 | 0.818 | 0.862 | 0.882 |
| (d) statement, general engine | 100 / 0 / 0 | 0.360 | 0.384 | 0.421 | 0.459 | 0.489 |

*Anomalies.* No lock-wait value lies outside ±3 ms: all 100 lie between
−1.517 and +0.616 ms. All 9 series have 100 of 100 valid samples.

**(4) Differences between runs 1 and 2 [FACT].**
- **Lock wait.** Range −95.403 … +38.151 ms in run 1 against
  −1.517 … +0.616 ms in run 2. The median is almost equal (−0.425
  against −0.458). The p99 fell from 25.691 to 0.587 ms.
- **The other cases.** The median and the p99 differ by at most
  0.42 ms between the runs (the largest is the median of `25P03`:
  6.580 against 6.160).
- **The largest single difference elsewhere** is the maximum of (a)
  without a trigger: 3.112 against 2.292 ms.
- **The conditions differ**: run 2 was checked and sampled, run 1 was
  not, see (2) and (3).

**(5) Interpretation [INFERENCE].**
- **The lock-wait formula assumes the remainder.** It assumes the
  remainder is exactly `W_stmt` − 0.5 s. A client-side delay between the
  `pg_sleep(0.5)` and the lock statement therefore appears as a
  negative value, although the server behaved correctly.
- **The `COMMIT` case does not have this weakness**, because it uses
  the server time already elapsed.
- **Run 1's outliers point to the environment.** The consecutive block
  in run 1, its absence in run 2 under checked conditions, and the
  matching medians are consistent with a short disturbance of the
  environment during run 1, not with a property of the lock timeout or
  of the budget. **The cause was not established (OPEN).**
- **The resolution of the `25P03` overshoot** is limited by the 10 ms
  polling. The true overshoot is probably smaller.
- **All measured values are milliseconds**, far below the ceiling of
  26 s.

**(6) Earlier preliminary measurements [FACT, kept as history; not
acceptance evidence].** These used the unchanged test with its own
repetition counts.
Times are when the results were written, 2026-12-23.
- **P1** (16:50 UTC) and **P2** (17:25 UTC) were taken during the
  WP6b.2 implementation, before the clock stabilisation of (1) and
  before the WB-4 tolerance. The tolerance plays no part in BG-9. The
  exact code state at those moments is not recorded beyond this.
- **C** (21:27 UTC) was a control run of the unchanged test after the
  clock stabilisation.
- The read-only acceptance audit judged these measurements
  insufficient as acceptance evidence: too few repetitions, kept only
  outside the repository, P1 and P2 taken before the clock
  stabilisation. That judgement led to runs 1 and 2.

Maxima in ms; n in brackets.

| Case | P1 | P2 | C |
| --- | --- | --- | --- |
| (a) `COMMIT`, no trigger | 1.82 (40) | 1.47 (40) | 1.39 (40) |
| (a) `COMMIT`, fast deferred trigger | 2.09 (40) | 2.18 (40) | 1.93 (40) |
| (b) statement | 1.89 (4) | 2.15 (4) | 1.70 (4) |
| (b) lock wait | 0.49 (3) | 0.58 (3) | −0.53 (3) |
| (b) `COMMIT`, slow deferred trigger | 2.57 (3) | 1.48 (3) | 1.70 (3) |
| (c) `25P03` | 7.37 (3) | 6.09 (3) | 10.72 (3) |
| (d) listener overhead (one value) | 0.436 | 0.43 | 0.447 |

**(7) Owner decisions A–D (Approved — project owner decision,
2026-12-23).** No decision numbers, following 17.31 of the design
document; numbering is left to the owner.

* **A. Run 1 is kept.** Run 1 stays part of the measurement history.
  Its lock-wait outliers are not removed afterwards.
* **B. Run 2 is the controlled re-measurement.** It was made under the
  stricter conditions of (3) and shows no lock-wait outliers.
* **C. The runs are interpreted together.** Run 2 gives a much more
  stable picture of the measured values. The agreement of its other
  cases with run 1 supports the reproducibility of those cases.
  No further conclusion is drawn. In particular, one clean run does not
  prove that the system is free of lock contention or of environment
  disturbances under all conditions.
* **D. The measurement conditions are recorded reproducibly.** A
  comparable BG-9 run uses the method of 6.11.9.2 point 7 unchanged,
  with:
  - at least 100 repetitions per case and the individual values
    recorded;
  - samples classified valid, failed or invalid, with no retries and no
    removal;
  - conditions 1–5 of (3), checked and sampled during the run, with any
    deviation recorded (as for condition 4 of run 2);
  - the clock of the test environment checked before and after the run.

  The definitions of the cases are not changed by this decision.

**(8) Limitations and open points [OPEN].**
- **The test database is not production-like.** It runs on tmpfs, so
  WAL flush and fsync cost almost nothing and the `COMMIT` round trips
  underestimate production. There is no network, no replication, and
  the budgets are small. The measurement with production values before
  the operational release (6.11.9.2 point 7, 6.12.10) is still
  required.
- **The cause of run 1's lock-wait outliers** is not established.
- **The resolution of `25P03`** is about 10 ms.
- **The harness and the raw values are not in the repository.** They
  are kept in a temporary location only, so the tables above are the
  durable record. Whether the repetition count or the harness should
  become part of the repository test is for the owner to decide; not
  decided. *(2026-12-24: decided by the owner and processed in (9).
  The raw values of runs 1 and 2 were lost before the takeover, so the
  tables above remain the only record of them.)*
- **The value of `ε_max`** (WB-2) is open and belongs to WP6b.5.

**(9) Durable record and the opt-in measurement [owner decision,
2026-12-24, no decision number; FACT for the archive].**

*Archive.* The measurement files of 2026-12-23 are in
[`docs/measurements/bg9/`](measurements/bg9/README.md). Its
`MANIFEST.json` records, per measurement:
- the provenance and the sha256 values recorded on 2026-12-23;
- the git HEAD `e3de075` and the checksums of the eight relevant code
  and test files;
- the settings, N and the number of observations;
- the conditions, the clock checks and the times;
- the summary statistics.

Metadata that is not available is marked `UNAVAILABLE`.

The originals were kept in a temporary scratchpad. A WSL restart on
2026-12-24 cleared it before the takeover.
- **Archived, byte-identical** (sha256 equal to the value recorded on
  2026-12-23, checked before and after copying): the harness of runs
  1 and 2, P2 and C. The three files were found unchanged in the
  session transcripts of 2026-12-23.
- **Lost, not reconstructed:** the raw files of run 1 and run 2 (900
  values each), the file of P1, and the environment samples and the
  clock-check file of run 2. Their sha256 values stay in the manifest.
  - The summaries in (2) and (3) remain the record of runs 1 and 2.
    They were printed from the original raw files at the time and match
    the manifest.
  - The clock checks of runs 1 and 2 are in the manifest from tool
    output recorded at the time.
  - Of P1 only the BG-9 section remains, re-serialised.

*Shared method.* The helpers and the measurement steps (a)–(d) are in
`backend/tests/transaction_budget_support.py`. Both use them:
- the regular test `test_bg9_measure_epsilon`, with unchanged
  repetition counts 40 / 4 / 3 / 3 / 1 and unchanged assertions;
- the opt-in measurement `backend/tests/test_wp6b2_bg9_measurement.py`.

No test imports private names of another test module any more.

*Opt-in measurement.* It is skipped unless `CM_BG9_REPETITIONS` (N) is
set, and it needs `CM_BG9_OUTPUT` (the JSON result file) and the
isolated PostgreSQL 16 test database (`TEST_DATABASE_URL`). With
N = 100 it takes about 12 minutes. It records every value with its
classification (valid, failed or invalid), the summary, and the
metadata of the archive format (git HEAD, working-tree changes, file
checksums, database target, versions and budgets).

The procedure of decision D is in
[`docs/measurements/bg9/README.md`](measurements/bg9/README.md): the
conditions 1–5, the clock checks before and after, the environment
samples, and where results and hashes are recorded. That README also
lists the differences from the archived harness. The SQL, the budgets,
the order, the formulas and the classification are unchanged.

No new BG-9 measurement was made for this step. No value in (1)–(8)
was changed. `ε_max` stays open.

##### 6.11.9.18 WP6b.4: owner decisions A–E, scope and preparation of PG-G11 [decisions A–E **Approved — project owner decision**, 2026-12-28; scope, pilot and failure path PROPOSAL]

Recorded 2026-12-28 after two read-only studies of the scope of WP6b.4.
Documentation only at that moment: nothing of (1)–(11) was written as a test
or run. Every next step needs the owner's separate permission. For the
present state see the note below and (16).

The decisions have no decision numbers. They are called "WP6b.4 decision
A … E" and are not the BG-9 decisions A–D of 6.11.9.17. Labels: **FACT**
(read in the code at HEAD `203888d`), **INFERENCE** (reasoning, still to be
shown), **PROPOSAL**, **OPEN** (to be decided by the owner).

*Note 2026-12-28 (later):* (1)–(11) are kept as written before the pilots.
Since then two PG-G11 pilots were run, (12) and (13); (14) and (15) hold the
classification and the acceptance protocol, approved for the measurement
setup, and (16) the state and the open points. The other parts of WP6b.4 are
not started.

**(1) Decision A: the heartbeat points L2, L4 and L5 are not added for LL2
[Approved].**

- 6.11.9.11 does **not** formally replace 6.11.3. The rule in the
  introduction of 6.11.9 gives 6.11.9 precedence over 6.11.8 only. The
  text of L2, L4 and L5 stays in 6.11.3 as the original design.
- The present LL2 implementation does not get these three points: before
  the data transaction of a page (L2), before lookup phase B (L4) and
  before each reconciliation read (L5).
- This is a **deliberate, documented deviation** from 6.11.3 and from the
  `importer.py` row of section 14. It is not a silent withdrawal, and it
  was not part of the original design. The SATCAT rows S1–S9 are not
  affected.

*Reasons.*

- FACT: a page and lookup phase B update `heartbeat_at` inside their data
  transaction; it becomes visible with that commit. A transaction that
  registers nothing executes no statement and leaves the heartbeat as it
  is.
- FACT: the reconciliation reads share one transaction, and so one budget,
  with the heartbeat that follows them (before the next attempt or before
  the completion). Reads assign no transaction id, so the sentinel of 6.8
  allows this.
- INFERENCE: the longest path to the next committed heartbeat therefore
  contains four budgeted transactions with or without the three points:
  `plan`, gate, finalisation, and then either the next heartbeat, the data
  transaction, or the reads with their heartbeat. The maximum stays
  `4(W + ε) + D_h + b` (G1), so the points would not lower `B_bounded`.
- INFERENCE: they would not close the gap of the failure path either (3).
- *Accepted consequence:* 6.11.3 (L5) describes a budget per read query.
  In the code the reads and the next heartbeat share one budget, and
  Python work between them counts for `I_idle`. A large source reaches the
  budget earlier than L5 suggests; the run then fails closed.

*Reconsider* when one of these occurs:

- PG-G11 shows a gap above the computed bound, or a gap that the segments
  in (6) do not explain;
- a data transaction, lookup phase B or the reconciliation reads exceed
  `W_stmt` or `I_idle` with realistic data, in a test or in operation;
- the code changes so that more than four budgeted transactions can lie
  between two committed heartbeats;
- `W`, `D_h` or `T` changes, or the Python work `P` before a data
  transaction becomes significant.

**(2) Decision B: the runtime gap monitor is unassigned WP6 work
[Approved].**

- The runtime gap monitor of 6.10 and 6.11.5 belongs to **WP6** (section
  14, `importer.py` row). It has **no sub-phase yet**. It is not part of
  WP6b.4, and it is **not** assigned to WP6b.5 by implication.
- FACT: it does not exist in the code, and no test ID describes it.
- It is registered as a separate open item of WP6: "runtime gap monitor;
  sub-phase, exact behaviour and test OPEN".

Three things that must not be confused:

| | Purpose | Moment | Effect | Place |
| --- | --- | --- | --- | --- |
| start-up validation | refuse an unsafe configuration (decision 93) | start-up, and per run with the settings in force | `ConfigurationError`, no run | WP6b.5 (6.11.9.12, WB-17) |
| runtime gap monitor | make a gap visible that exceeds `T/2` | during a run, on the monotonic process clock | an error in the log with run id and gap; no abort is designed | WP6, sub-phase OPEN |
| measurement afterwards | compare measured gaps with `B_bounded` | in a test, from a separate session, on the database clock | evidence for acceptance | WP6b.4 (PG-G11) |

The "runtime margin rule" of WB-17 is the start-up validation repeated per
run, not the gap monitor. PG-G11 does not need the monitor.

**(3) Decision C: what `B_bounded` covers [Approved].**

`B_bounded` covers the **normal** bounded intervals between two committed
heartbeats of a running run. The failure path is **not** automatically
inside it, because it ends with a terminal status and not with a
heartbeat.

*Failure path* [computation]. The longest one starts at the last committed
heartbeat: `plan` → gate → HTTP call up to the deadline → finalisation →
backoff → a heartbeat that fails at the end of its budget → failure
transition. That is five budgeted transactions:

`B_fail = 5(W + ε) + D_h + b`

| Values | `B_bounded` | `B_fail` | `T/2` | `T` |
| --- | --- | --- | --- | --- |
| defaults, `ε` = 0 | 793 s | 943 s | 900 s | 1,800 s |
| defaults, with `ε` | `793 + 4ε` s | `943 + 5ε` s | 900 s | 1,800 s |

- `B_fail` below `T` means that `fail-stale` does not take the run for
  stale during this path. It does **not** show that `B_fail` is below
  `T/2`: with the defaults it is above it, also with `ε` = 0. The margin
  of factor 2 of decision 93 therefore does not hold for the failure path.
- `P` is not included (decision 106). When the failure transition itself
  fails or times out, the run stays `running` until `fail-stale` recovers
  it (decision 142); that case has no bound and is designed so.
- Decision 93, the rule `2 · B_bounded ≤ T` and every value are unchanged.
  Whether the start-up validation must say something about `B_fail` is
  **OPEN** and belongs to WP6b.5.

The failure path is verified separately, see (8): the last successful
heartbeat, the failed heartbeat, the status transition of the run, the
final database commit, no success recorded by mistake, and correct
recovery.

**(4) Decision D: PG-G11 is judged with `ε` = 0 for the time being
[Approved].**

- WP6b.4 uses `B_bounded` with `ε` = 0 as the provisional limit.
- *Why this is stricter.* Every term of the formula of 6.11.9.11 grows
  with `ε` (coefficients 4, 1, 2 and 1), so their maximum does too:
  `B_bounded(0) < B_bounded(ε_max)` for every `ε_max > 0`. A gap below the
  limit with `ε` = 0 is therefore, **for the same settings**, also below
  the limit with any positive `ε_max`. This holds only while the formula
  is monotonic in `ε`; a changed formula needs a new check.
- The acceptance criterion of 6.11.9.14 ("measured gaps below `B_bounded`
  with `ε_max`") is unchanged and is met through the stricter limit.
- The measurement uncertainty is determined separately and is added to the
  measured upper bound (6). It is never booked as `ε` and never widens the
  limit.
- `ε_max` gets **no** value here; it stays part of WP6b.5 (WB-2).

**(5) Decision E: the formula stays in the test code [Approved].**

WP6b.4 computes `B_bounded` in its test code only, from the settings the
test uses. The production function `wp6b_margin` is not brought forward;
it and the formal validation of the settings stay in WP6b.5. U-G1 can then
compare the production function with the values recorded here.

**(6) PG-G11: measurement protocol [PROPOSAL; not written or run].**

*Note 2026-12-28 (later):* used for the pilots (12) and (13). For the
acceptance run (13)–(15) replace E1, the evidence per segment, the outcomes
and their names (`within_limit`, `exceeded`, `inconclusive`) and the rules for
an invalid run; this text is kept as history.

*Pilot and acceptance run are different things.*

| | Pilot | Acceptance run |
| --- | --- | --- |
| Purpose | show that the harness works; find the polling uncertainty, the clock behaviour and the effect of the delays | evidence for PG-G11 |
| Parameters | the proposals below, may be adjusted afterwards | fixed by the owner before the run, not adjusted afterwards |
| Result | reported, **never** acceptance evidence | pass, undecided or fail |
| Data | kept | kept |

*Settings.*

| Symbol | Proposed | Source | Configurable |
| --- | --- | --- | --- |
| `W`, `W_stmt`, `I_idle` | 5, 3, 2 s | the existing test settings `SMALL` | yes, whole seconds |
| `L_imp`, `L` | 2, 1 s | `SMALL` | yes, whole seconds |
| `D_h` | 3 s | `LL2_HTTP_DEADLINE_SECONDS` | yes, whole seconds |
| `r`, `c` | 1, 1 s | `LL2_READ_TIMEOUT_SECONDS`, `LL2_CONNECT_TIMEOUT_SECONDS` | yes, whole seconds |
| `T` | 60 s | `INGESTION_STALE_AFTER_MINUTES` = 1 | yes, whole minutes; 60 s is the smallest value |
| `I` | 1 s | `HEARTBEAT_INTERVAL_SECONDS` in `client.py` (60) | **no**: code constant, needs an override in the test |
| `b` | 1.5 s after the first attempt, 2.5 s after the second | `BACKOFF_BASE_SECONDS · 2^(n−1)` + jitter; jitter fixed at 0.5 s | base: no, code constant; jitter: through the existing `jitter` argument of `LL2Client`, used by tests only |

- The example values of 6.11.7 (`L` = 0.5 s, `I` = 0.5 s, `T` = 20 s) name
  no `W` and cannot all be set through the configuration; they stay there
  as history.
- The override of `I` is limited to the test process (a test already
  replaces this constant, `test_ll2_client_deadline.py`). It never becomes
  a setting or an environment variable. The formula uses the same value.
  FACT: the constant is defined in `client.py` only, and no setting reads
  it. The harness sets it explicitly, checks it before the run, records it
  and restores it afterwards.
- With the real jitter (0 ≤ jitter < 1 s) `b` lies in [1, 2) after the first
  attempt and in [2, 3) after the second. A fixed jitter makes the exact
  limit known before the run; production keeps the random jitter.

*The settings fit together* (the relations of 6.11.9.12, checked by hand):

| Relation | Values | Holds |
| --- | --- | --- |
| `W_stmt + I_idle ≤ W` | 3 + 2 ≤ 5 | yes, exactly equal, as with the defaults |
| `0 < I_idle < W_stmt` | 2 < 3 | yes |
| `L < L_imp ≤ W_stmt` | 1 < 2 ≤ 3 | yes |
| `c ≤ D_h`, `r ≤ D_h` | 1 ≤ 3 | yes |
| `2 · B_bounded ≤ T` | 2 · 26 ≤ 60 | yes |

*Limit with `ε` = 0* [computation]:

| Term | Formula | Exact, `b` = 2.5 s | Conservative, `b` = 3 s | Conservative, `I` = 60 s |
| --- | --- | ---: | ---: | ---: |
| G1 | `4W + D_h + b` | **25.5 s** | **26 s** | 26 s |
| G3 | `I + r + W` | 7 s | 7 s | **66 s** |
| G5, G7 | `2W` | 10 s | 10 s | 10 s |
| G6 | `I + W` | 6 s | 6 s | 65 s |
| `B_bounded` | maximum | **25.5 s** | **26 s** | 66 s |

- The gap between the first and the second attempt has `b` = 1.5 s, so its
  own exact limit is 24.5 s.
- A gap is judged against the **exact** limit, the lower one. The
  conservative value is what the start-up formula gives (`b` < 3 s) and is
  reported next to it.
- With the defaults and the real jitter the exact value lies in
  [792, 793) s; 793 s is its conservative bound.

Without the override the maximum would come from G3, and the test would
say nothing about the longest path. With it the terms have the same order
as with the defaults (G1 > G5/G7 > G3 > G6), and `2 · 26 ≤ 60` holds.

*Observer.*

- Its own database connection, on the general test engine: no transaction
  budget, no ingestion marker, no row lock. It runs in its own thread, from
  before the run until after the terminal status.
- Each sample is one plain `SELECT` in a new transaction: run status,
  `heartbeat_at`, `completed_at`, `xmin`, `statement_timestamp()` and
  `clock_timestamp()`. It sees committed data only.
- Around each sample the observer records the monotonic process time before
  sending (`m0`) and after receiving (`m1`).
- The importer runs unchanged on the marked ingestion engine with real
  sleeping and real clocks. The harness records its own list of heartbeats,
  transactions and delays on the monotonic clock.

*Computation*, for each observed heartbeat value `h`:

- *Upper bound of its age:* `clock_timestamp()` of the first sample that
  shows a newer value or a terminal status, minus `h`.
- *Lower bound of its age:* `statement_timestamp()` of the last sample that
  still shows `h`, minus `h`. INFERENCE, to be checked in the pilot: this
  time lies before the snapshot of the sample. If that is not certain, the
  `clock_timestamp()` of the sample before it is used.
- *Polling uncertainty:* upper bound minus lower bound.
- *Clock correction:* a sample places the difference between the database
  clock and the monotonic clock in the interval
  `[clock − m1, clock − m0]`. The largest backward shift that these
  intervals allow between the start and the end of a gap is added to the
  upper bound.
- *Conservative upper bound:* the upper bound plus the clock correction.
  Only this value is compared with the limit.
- A heartbeat replaced between two samples is not seen. The maximum stays
  valid, because the upper bound of the previous value covers that time.
  Only the assignment to a segment can be lost; the comparison with the
  harness's own list shows it.
- *Age and interval.* The formula runs from commit to commit (6.11.4). The
  observed age also contains the time between reading the clock for
  `heartbeat_at` and the commit of that heartbeat. That part is recorded
  separately. The delays below are placed **before** that clock reading,
  so that a delay is not counted twice.

*Clock steps and drift.*

- *Step:* the difference intervals of two consecutive samples do not
  overlap. The run is then invalid. This needs no chosen threshold.
- *Gradual drift:* the shift of the intervals over the whole run is
  reported, and its effect is in the clock correction. A maximum allowed
  drift is OPEN.
- Before and after a run the clock of the test environment is checked as in
  6.11.9.17 (decision D and the common setup).

*Scenarios.*

| # | Scenario | Path in the code | Own limit |
| --- | --- | --- | --- |
| A | normal reconciliation without delays, with a page, lookup phases A, B and C, the reads and the completion | all | `B_bounded` |
| B | longest path: attempts that reach the deadline before the headers, with backoff | attempt → next attempt (G1) | `4W + D_h + b` |
| C | slow answer and slow data transaction (page and lookup phase B) | attempt → data commit | `4W + D_h` |
| D | slow answer and slow reconciliation reads | attempt → reads with the next heartbeat | `4W + D_h` |
| E1 | a body in blocks that lasts longer than `I` | body heartbeat → body heartbeat (G3) | `I + r + W` |
| E2 | HTTP 429 with a wait of several blocks | wait block (G6) | `I + W` |
| N | negative control: the heartbeats before the second and third attempt are suppressed in the harness | three attempts in one gap | must **exceed** `B_bounded` |

- The limits of C and D follow from decision A: there is no separate
  heartbeat before the data transaction or the reads. `P` is measured and
  reported, not bounded.
- Every segment is compared with its own limit as well. The maximum alone
  would hide a fault in a shorter segment. A gap above its own limit but
  below `B_bounded` is reported to the owner.
- Scenario B needs the real transport and the local HTTPS server of
  WP6b.3, because an injected mock transport has no watchdog. The server
  sends header bytes with pauses shorter than `r`; otherwise the read
  timeout ends the attempt before `D_h`.
- N runs at delay level 2 only. Expected gap [computation]:
  `2 · (3 · 2.25 + 3) + 1.5 + 2.5 + 3 · 2.25 + 2.25` = 32.5 s, above the
  conservative limit of 26 s and below `T`. At level 1 it would be 25 s,
  which proves nothing.
- Expected gap in B between the second and third attempt [computation]:
  11.5 s at level 1 and 14.5 s at level 2. The difference must be the four
  extra pauses (3 s).

*Delays.* A test hook runs as the first statement of a chosen transaction:
`pg_sleep`, optionally followed by a pause in Python. It is the
`after_begin` event of the test's own session factory, for the root
transaction only (the event also fires for savepoints). It assigns no
transaction id and runs before any lock is taken, so a delay makes no other
session wait. Lock waits are not used as delays, because they end at `L` or
`L_imp`.

| Delay | Where | Length | Limits that apply | Room left |
| --- | --- | --- | --- | --- |
| level 1 | in the transaction, **inside** a statement | 1.5 s | `W_stmt` 3 s | 1.5 s |
| level 2, part 1 | in the transaction, **inside** a statement | 1.5 s | `W_stmt` 3 s | 1.5 s |
| level 2, part 2 | in the transaction, **between** two statements | 0.75 s | `I_idle` 2 s; it also counts for `W_stmt` | 1.25 s; 0.75 s of `W_stmt` |
| slow headers, C and D | outside every transaction | 2.25 s, a byte every 0.5 s | `r` 1 s, `D_h` 3 s | 0.5 s; 0.75 s |
| headers that never end, B | outside every transaction | until `D_h`, a byte every 0.5 s | reaches `D_h` **on purpose** | 0.5 s to `r` |
| body blocks, E1 | outside, except the body heartbeats | 2.25 s, a block every 0.5 s | `r`, `D_h` | 0.5 s; 0.75 s |
| 429 wait, E2 | outside, except the heartbeats between blocks | 4 s in blocks of `I` | none | — |
| backoff | outside every transaction | 1.5 and 2.5 s | none | — |
| heartbeat that must fail, (8) | in the transaction, **inside** a statement | 4 s | exceeds `W_stmt` **on purpose** | cancelled after 3 s |

- FACT: the listener computes the remaining statement time from the start
  of the transaction. A pause between two statements therefore uses
  `W_stmt` as well as `I_idle`.
- *Correction of the first version of this proposal:* 2 s plus a pause of
  1 s used exactly `W_stmt` (3 s), so the next statement would have been
  cancelled with `57014`; 2 s was also equal to `L_imp` and `I_idle`.
  Level 2 now uses 2.25 s of the 3 s.
- `L` and `L_imp` limit lock waits only. `pg_sleep` waits for no lock, so
  neither can end a delay. No delay equals `L`, `L_imp`, `I_idle`,
  `W_stmt` or `W`.
- The body heartbeats of E1 are not delayed, because their time counts
  inside `D_h`.

*Measurement parameters.*

| Parameter | Proposal for the pilot | Reason | Status |
| --- | --- | --- | --- |
| delay per transaction, level 1 | `pg_sleep` of 1.5 s | half of `W_stmt`, equal to no other limit | PROPOSAL |
| delay per transaction, level 2 | level 1 plus a pause of 0.75 s | also uses idle time; 0.75 s of `W_stmt` left; the gap must grow accordingly | PROPOSAL |
| polling interval | 100 ms | ten times shorter than `I`, 7.5 times shorter than the smallest delay step (0.75 s); not measured | PROPOSAL; final value OPEN |
| repetitions | 3 valid runs per scenario and level | the number BG-9 used for its slow cases; enough to test the harness, not a statistical basis | PROPOSAL for the pilot; acceptance run OPEN |
| allowed gradual drift | none proposed | no measurement exists | OPEN |
| largest acceptable polling uncertainty | none proposed | follows from the pilot | OPEN |

*Outcome of a valid run* (scenarios A–E; "the limit" is the exact one):

- **pass:** the conservative upper bound is below the limit;
- **undecided:** the conservative upper bound is not below the limit, but
  the lower bound is; put to the owner, not accepted;
- **fail:** the lower bound is at or above the limit.

*Invalid run:* a clock step; a planned delay that was not executed or fell
in another transaction; an observer that stopped or started late; a run
status other than the scenario expects; another user of the test database;
other settings than recorded. An exceeded limit is never by itself a reason
to call a run invalid. Invalid and failed runs are kept with their reason,
are not removed and are not silently repeated.

*Raw data kept per run:* all samples with their monotonic times; the
harness's list of heartbeats, transactions and segments; planned and real
delays; settings and overrides; commit hash and state of the working tree;
versions of PostgreSQL, Python and the libraries; clock checks and
environment state. No database URL, password or API key.

*Statistics:* the numbers of valid, failed and invalid runs; per scenario
and segment the minimum, median and maximum of the lower and the
conservative upper bound, the own limit and the remaining margin; polling
uncertainty (median and maximum); clock correction and drift; the time
between `heartbeat_at` and its commit. Percentiles only when the number of
values supports them.

*What the result does not show:* the gap with the default values in real
time, `ε` in production, or a bound for `P`. The measurement checks how the
gap is composed, with small settings on the test database.

**(7) Open measurement decisions [OPEN].** Before the pilot: approval of
the settings, the override of `I`, the fixed jitter of 0.5 s, the delay
hook, the two delay levels, 100 ms and three repetitions. After the pilot and before the acceptance
run: the polling interval, the number of repetitions, the allowed drift,
the largest acceptable polling uncertainty, and where the raw data is
stored.
*(2026-12-28, later: the points before the pilot were approved with the
permission for it; those after it are fixed in (15). The raw data of the
pilots is archived locally and is not part of the repository commit, see (16).)*

**(8) Separate verification of the failure path [PROPOSAL; proposed ID
PG-G14, unused in both documents and in `backend/tests`; not written, not
added to the test suite].**

*Common trigger.* Settings as in (6), jitter 0.5 s, delay level 1. Two
attempts in a row reach the deadline before the headers and are finalised.
After the second backoff (2.5 s) the heartbeat before the third attempt
gets a `pg_sleep` of 4 s and is cancelled after `W_stmt` (3 s). The cases
differ only in what happens to the failure transition after that.

| | F1: transition succeeds | F2: transition exceeds its budget | F3: transition has an uncertain commit |
| --- | --- | --- | --- |
| Trigger in the transition | `pg_sleep` of 1.5 s | `pg_sleep` of 4 s as its first statement | an injected error in its DBAPI `COMMIT` |
| Expected database error | `57014` in the heartbeat; none in the transition | `57014` in the heartbeat and in the transition | `57014` in the heartbeat; `OperationalError` without SQLSTATE from the `COMMIT` |
| Outcome of the guard | `failed` | `not_executed` | `uncertain` |
| Stored run status | `failed` | `running`, then `failed` by `fail-stale` | F3a `failed`; F3b `running`, then as F2 |
| Stored category and summary | `database_error`, `transaction_budget_exceeded: …` | none; after recovery `interrupted` | F3a as F1; F3b as F2 |
| Report | `failed`, original error, exit code 1 | the same, plus a note that the failure could not be recorded | the same, plus a note that the outcome is uncertain |
| Commit | one commit; status, `completed_at`, category and summary appear together | rolled back; nothing of the transition is visible | exactly one attempt, never repeated |
| Recovery | `fail-stale` finds nothing; a retry is accepted | `fail-stale` after the run is stale; then a retry is accepted | F3a as F1, F3b as F2 |
| Time limit from the last committed heartbeat | terminal status within `B_fail` | the importer has returned within `B_fail`; the status `running` has no bound | as F1 or F2; the importer has returned within `B_fail` |

*Limits* [computation]. `B_fail` with `ε` = 0 is `5 · 5 + 3 + 2.5` =
**30.5 s** exact and **31 s** conservative. Both are above `T/2` (30 s) and
below `T` (60 s), as with the defaults. Expected times:

- F1: `3 · 1.5 + 3 + 2.5 + 3 + 1.5` = 14.5 s;
- F2: `3 · 1.5 + 3 + 2.5 + 3 + 3` = 16 s;
- F3: as F1.

The results are reported apart from PG-G11 and never against `B_bounded`.

*Heartbeat invariant, all cases.* `heartbeat_at` keeps the value of the
heartbeat before the second attempt. The cancelled heartbeat, the failure
transition and `fail-stale` do not change it.

*Other invariants, all cases.*

- The run never becomes `completed` or `completed_with_warnings`, and gives
  no checkpoint.
- Exactly two request rows: `transport_error`, `possibly_delivered` true,
  `network`, `http_deadline_exceeded`; the second is a retry of the first.
  No third row is planned and no third HTTP request is sent.
- Once terminal, a run row does not change again; `completed_at` is not
  before `heartbeat_at`.

*How F3 simulates an uncertain commit.* The fault is injected in
`dialect.do_commit` of the budget engine, armed by the guard's existing
step hook `failure:before_commit`, so only that one commit fails. This is
the technique of the existing helper `CommitFault`. At that moment the
commit listener has finished, so it is commit phase (b) of 6.11.9.7.

- **F3a, committed:** the real `COMMIT` runs, then the error is raised (the
  answer is lost).
- **F3b, not committed:** the server transaction is rolled back, then the
  same error is raised.

The importer sees the same error in both and must report the same. The
guard also reports `uncertain` for an error in commit phase (a), where the
`COMMIT` was not sent (6.11.9.7); that is not F3 and is not repeated here.

*How the final outcome is determined.* Not from the report, which rightly
does not know it:

1. the step hook reads the transaction id and the backend id of the failure
   transition before the commit;
2. after the importer has returned, a separate session on the general test
   engine asks `pg_xact_status` for that id: `committed` in F3a, `aborted`
   in F3b. `in progress` means wait, not decide;
3. the same session reads the run row. Its status must agree with step 2;
4. in F3a the `xmin` of the row is that transaction id; in F3b it is not.

*Recovery check of F2 and F3b.* Recovery runs on the general engine, as in
production. A threshold above the age of the heartbeat changes nothing. A
threshold below that age fails the run once with `interrupted`; both
request rows are already final and stay as they are. A second call does
nothing. The threshold is a parameter of the recovery class, so no clock
and no row has to be changed.

*Measurement points.* The observer of (6), and the harness's times of: the
last successful heartbeat (value and commit), the end of each HTTP attempt
and its finalisation, the start and the cancellation of the failed
heartbeat, the start and the end of the failure transition, and the return
of the importer.

*Existing coverage.* `test_f02_failure_transition_not_executed` and
`test_f02_failure_transition_uncertain` (both outcomes) prove the reports
for another original error, with injected Python errors, the default budgets
and without a failed heartbeat. New in PG-G14 are the real `57014` in both
transactions, the whole path with its time, the database's own answer about
the commit, and the recovery afterwards.

**(9) Scope of WP6b.4 [PROPOSAL; refines 6.11.9.14, changes no phase].**

1. PG-G1c.
2. PG-G4c.
3. The terminal transition guard under the budget of the ingestion engine,
   for completion and failure, including a guard that exceeds its budget.
4. The concurrency tests CG-5a/b, CG-6 with TT-6, TT-1 and TT-2 of
   6.12.12 on the ingestion engine; coverage and advice in (11). The
   selection is OPEN until the owner approves it.
5. PG-G11 for LL2, after the open decisions of (7): pilot, owner's
   decision, acceptance run.
6. The separate verification of the failure path (8).
7. The full regression, including the migration and CLI tests that were
   not run in WP6b.3, and the measurement report.

Production code is expected to stay unchanged. If a test shows a defect,
the work stops and the defect is put to the owner first.

*Not in WP6b.4:*

- `ε_max` and its setting (WP6b.5);
- the production margin function and the start-up validation (WP6b.5);
- the runtime gap monitor (WP6, sub-phase OPEN);
- replacing `WP6B_START_CONDITIONS`, SU-2 and the release of SU-1 (WP6b.5);
- operational imports and the operational release (decision 139);
- the SATCAT variants of PG-G11 (WP8);
- measurements with production values (before the operational release,
  6.11.9.2 (7));
- changes of production timeouts, retry rules or transaction budgets.

**(10) Consistency.** D1–D34, WB-1 … WB-19, every value, the phases of
WB-18, the WP6b.3 record, SU-1 and decision 139 are unchanged. The only
deviation from the earlier design text is decision A. The acceptance of
WP6b.4 does not release SU-1.

**(11) Concurrency tests: coverage and advice [PROPOSAL; nothing written
or run].**

FACT: all five cases exist and are in `test_wp6a_guard_postgres.py`. There
the guard and the register use the `pg` fixture, that is the general
engine: no transaction budget, no `I_idle`, no `L_imp`, no commit listener.
In production they run on the ingestion engine, while `fail-stale` runs on
the general engine.

| Test | Scenario | Invariants | Covered now (general engine) | Missing | Advice |
| --- | --- | --- | --- | --- | --- |
| CG-5a | the guard holds the scope lock; `fail-stale` waits | one terminal transition; recovery overwrites nothing | completion and failure (with TT-4a) | guard with a budget against recovery without one; the stored status after a completion is not asserted | include |
| CG-5b | `fail-stale` holds the scope lock; the guard waits | the guard writes nothing after recovery; `interrupted` stays | completion and failure (with TT-4b) | the wait of the guard inside its budget, with `L` instead of `L_imp` | include |
| CG-6, TT-6 | two sources of one scope: completion, failure, a gate and recovery at the same time | no deadlock (`40P01`); each run ends once; the gate is allowed or refused, never half | one combined test, and five rounds without recovery | the same race with the extra listener statements and the mixed engines | include as one test |
| TT-1 | the gate holds the scope lock; the failure transition waits | the run becomes `failed` with the original category; the `sending` row stays until recovery | yes, including the backstop | gate and guard both on the ingestion engine | include |
| TT-2 | the failure transition holds the scope lock; the gate waits | the gate refuses with `import_run_not_running`; the row never becomes `sending` | yes | the same | include |

*Why the budget engine.* It adds statements before every statement and
before the `COMMIT`, ends idle transactions and has another default lock
timeout. INFERENCE: the lock order does not change, because the listeners
take no locks of their own. These tests have to show that.

*Conditions for the tests:*

- `fail-stale` stays on the general engine, as in production;
- the budgets are the defaults, not the small ones: a paused transaction is
  idle, and with `I_idle` = 2 s the pause itself could end it (`25P03`).
  The budget overrun is tested separately (item 3 of (9) and F2);
- a pause ends as soon as the waiting session is seen in
  `pg_stat_activity`;
- the pool of the ingestion engine allows five connections; the largest
  test needs three there;
- the existing tests stay as they are; the new ones reuse their helpers.

**(12) PG-G11 pilot: result of 2026-12-28 [MEASURED; a pilot, not
acceptance evidence].**

Run as described in (6), with the approved settings, on the isolated test
database (PostgreSQL 16.4), HEAD `203888d` with an uncommitted working tree.
Test code only: `backend/tests/pg_g11_support.py` and
`backend/tests/test_wp6b4_pg_g11_pilot.py` (opt-in through
`CM_PG_G11_PILOT_OUTPUT`). `I` = 1 s was set in the test by replacing
`HEARTBEAT_INTERVAL_SECONDS` in the client module; the production constant
is still 60.

*Delay levels against the budgets, checked before the measurement.* The
budget engine sets `statement_timeout` before every statement and at the
commit to what is left of `W_stmt` since the start of the transaction. A
pause between statements therefore uses `W_stmt` as well. `I_idle` limits
each single pause.

| Delay | Used | Left of `W_stmt` (3 s) | Longest pause against `I_idle` (2 s) | Outcome |
| --- | ---: | ---: | --- | --- |
| level 1, three times | 1.503–1.504 s | 1.497–1.498 s | none | committed |
| level 2, three times | 2.253–2.254 s | 0.747–0.748 s | 0.75 s | committed |
| withdrawn level 2 (2 s + 1 s) | — | none | 1 s | `57014` |

*Runs.* 33 counted runs, three for each of 11 combinations: 33 valid, 0
invalid. One earlier round (11 runs) tested the harness and is not counted;
a first attempt at that round stopped in the preparation, before any
measurement, on a wrong host name in the test. After the uncounted round
only the analysis of gaps with a missed heartbeat was extended.

Largest gap per run, minimum / median / maximum of three runs, in seconds.
The exact limit is 25.5 s and the conservative one 26 s; the margin is the
exact limit minus the largest conservative upper bound.

| Scenario, level | Lower bound | Conservative upper bound | Margin | Outcome |
| --- | --- | --- | ---: | --- |
| A | 0.096 / 0.172 / 0.174 | 0.196 / 0.273 / 0.275 | 25.2 | pass |
| B, 1 | 11.508 / 11.527 / 11.535 | 11.608 / 11.628 / 11.636 | 13.9 | pass |
| B, 2 | 14.527 / 14.530 / 14.535 | 14.629 / 14.631 / 14.637 | 10.9 | pass |
| C, 1 | 8.370 / 8.372 / 8.375 | 8.471 / 8.474 / 8.476 | 17.0 | pass |
| C, 2 | 11.375 / 11.375 / 11.376 | 11.476 / 11.476 / 11.476 | 14.0 | pass |
| D, 1 | 8.252 / 8.264 / 8.269 | 8.353 / 8.365 / 8.369 | 17.1 | pass |
| D, 2 | 11.251 / 11.263 / 11.285 | 11.352 / 11.364 / 11.386 | 14.1 | pass |
| E1 | 1.474 / 1.475 / 1.476 | 1.575 / 1.576 / 1.576 | 23.9 | pass |
| E2, 1 | 2.500 / 2.501 / 2.504 | 2.600 / 2.601 / 2.605 | 22.9 | pass |
| E2, 2 | 3.247 / 3.248 / 3.261 | 3.348 / 3.349 / 3.362 | 22.1 | pass |
| N, 2 | 32.673 / 32.675 / 32.676 | 32.774 / 32.774 / 32.775 | −7.3 | exceeds, as required |

- B agrees with the expected 11.5 and 14.5 s, and the levels differ by 3 s.
  N lies above both limits with its lower bound, as expected (32.5 s).
- *Own limits.* Every segment that was seen apart stayed below its own
  limit: B first gap at most 13.577 s of 24.5 s; C and D as above, of 23 s;
  429 wait at most 3.349 s of 6 s.
- *Own limits, not decided by the observer.* In C and D at level 2 (nine
  gaps) and in N (three) polling missed the heartbeat after the long
  segment. Such a gap also contains a short segment with a limit of 10 s,
  and exceeds that value as a whole. The harness's own list shows the parts:
  for C 11.37–11.39 s (limit 23 s) and about 0.006 s (limit 10 s); for D
  11.30 s and the time to the terminal status, which the harness did not
  time separately.
- ***Correction (2026-12-28, after the second pilot).*** The last statement
  is wrong. The harness did record the terminal transaction, and the
  observer `completed_at`; only the analysis did not use them. Computed from
  the unchanged raw data with the method of (13): in D at level 2 the segment
  attempt → reads takes 11.297–11.308 s (limit 23 s) and the segment last
  heartbeat → terminal status 0.007–0.017 s (limit 10 s). At level 1 the
  latter is 0.007–0.019 s. All twelve gaps above can be judged per segment in
  this way: the nine of C and D are within their limits, and in the three of
  N only the suppressed segment exceeds its limit. The table and the outcome
  per scenario do not change.

*Measurement quality.*

| Quantity | Result |
| --- | --- |
| samples; polls a whole interval late | 6,032; 0 |
| polling uncertainty per gap (257 gaps), median / maximum | 0.100 / 0.177 s |
| clock correction, maximum | 0.003 s |
| clock steps | 0 |
| drift per run (database clock against the monotonic clock) | −110 to 0 µs, error at most about 1 ms, so not distinguishable from zero |
| time from `heartbeat_at` to its commit, median / maximum | 0.003 / 0.014 s |
| heartbeats missed by polling | 129 of 414 (31 %), all short intervals |
| `pg_sleep` longer than planned (204 delays), maximum | 0.004 s |
| other sessions on the test database | 0 |

The INFERENCE in (6) on `statement_timestamp()` held: in 252 transitions no
sample showed an old value after the next heartbeat was committed. The
fallback was not needed.

*Findings.*

1. **E1 does not measure what it was meant for.** With a body of 2.25 s and
   a block every 0.5 s the first body heartbeat comes after 1.5 s, and only
   0.75 s are left, less than `I`. All three runs had one body heartbeat,
   so the segment body → body (G3, limit 7 s) did not occur. The setup was
   not changed during the pilot. A longer body that stays below `D_h` is
   needed. OPEN.
   *(2026-12-28, later: solved in the second pilot, (13).)*
2. Polling at 100 ms is enough for the maximum, but not to see the short
   segments (0.006–0.1 s) apart. OPEN whether the harness's list is accepted
   for those.
   *(2026-12-28, later: the second pilot adds a trigger as independent
   evidence, (13), and (14) uses it to judge every segment.)*
3. The runs show how the gap is composed. They do not approach the limit:
   the delays use at most 2.25 s of the 5 s of `W` per transaction.

*Raw data.* One JSON file per run, outside Git, without URL or password;
the place to keep them is OPEN. SHA-256 of the manifest of all files:
`434b64e64fb0896c23ceefa72101fcfefab2e959252d7c851b85c7815cd12317`.
*(2026-12-28, later: archived unchanged in `docs/measurements/pg-g11/`, with
inventory and README. The test code of this pilot is in
`docs/measurements/pg-g11-pilot-2/code/pilot-1/`. Both archives are local
and not part of the repository commit, see (16).)*

**(13) PG-G11 second pilot: result of 2026-12-28 [MEASURED; a pilot, not
acceptance evidence].**

Run after the owner's permission, with the settings, delays and limits of
(6), on the isolated test database (PostgreSQL 16.4), HEAD `203888d` with an
uncommitted working tree. Raw data and test code:
`docs/measurements/pg-g11-pilot-2/` *(a local archive, not part of the
repository commit, see (16))*.

*What changed in the setup.*

| Subject | First pilot (12) | Second pilot |
| --- | --- | --- |
| E1 | body 2.25 s, a block every 0.5 s | body 2.7 s, blocks at 0, 0.4, 0.8, 1.2, 1.6, 2.0, 2.4 and 2.7 s |
| Committed heartbeats | the harness's list only | also a trigger on `import_runs`, only in the disposable schema of the test |
| Verdict per segment | only when the observer saw it apart | every segment, from commit to commit |
| Validity | among others the number of delays | order of all transactions, place of every delay, required segments, trigger against harness and samples, sessions during the whole run |
| Repetitions | 3 | 5 |

- *Why E1 had one body heartbeat.* FACT: the client looks at the interval
  only when a block arrives, and starts it again after the commit of the
  heartbeat. Blocks at multiples of `I` therefore race with it. The new
  moments leave about 0.2 s on both sides of each threshold.
- *Trigger and commit.* The trigger stores its own running time, not the
  commit. That another session can read the row proves the commit; the row
  lock keeps the order within a run. A rolled-back transaction leaves no row.
- *Bounds of a segment* from heartbeat `a` to `b`, on the database clock:
  lower `heartbeat_at(b) − end(a)`, upper `end(b) − heartbeat_at(a)`. `end`
  is the harness's time after `COMMIT` returned. For the terminal status
  `completed_at` replaces `heartbeat_at(b)`.

*Runs.* 55 counted runs, five for each of 11 combinations: **53 valid, 2
invalid**, not repeated. Fourteen control runs are not counted. `A-L0-run3`
and `C-L1-run2` had a segment uncertainty of 0.058 s and 0.179 s, above the
provisional 0.05 s. In C the time lay between the last heartbeat value and
the end of its commit: a slow transaction, not a clock error; its cause is
not known. All segments of both runs were below their limits. The tables
include both runs.

Largest gap per run, minimum / median / maximum of five runs, in seconds;
margin as in (12).

| Scenario, level | Lower bound | Measured upper bound | Margin | Outcome |
| --- | --- | --- | ---: | --- |
| A | 0.115 / 0.161 / 0.228 | 0.215 / 0.262 / 0.327 | 25.2 | within |
| B, 1 | 11.521 / 11.527 / 11.533 | 11.622 / 11.630 / 11.634 | 13.9 | within |
| B, 2 | 14.522 / 14.529 / 14.534 | 14.626 / 14.631 / 14.637 | 10.9 | within |
| C, 1 | 8.372 / 8.374 / 8.474 | 8.472 / 8.475 / 8.575 | 16.9 | within |
| C, 2 | 11.368 / 11.373 / 11.410 | 11.469 / 11.474 / 11.511 | 14.0 | within |
| D, 1 | 8.265 / 8.285 / 8.297 | 8.365 / 8.386 / 8.398 | 17.1 | within |
| D, 2 | 11.253 / 11.280 / 11.303 | 11.354 / 11.381 / 11.404 | 14.1 | within |
| E1 | 1.164 / 1.171 / 1.174 | 1.265 / 1.271 / 1.274 | 24.2 | within |
| E2, 1 | 2.480 / 2.494 / 2.498 | 2.581 / 2.594 / 2.598 | 22.9 | within |
| E2, 2 | 3.255 / 3.260 / 3.263 | 3.356 / 3.361 / 3.461 | 22.0 | within |
| N, 2 | 32.674 / 32.766 / 32.770 | 32.775 / 32.867 / 32.871 | −7.4 | exceedance, as required |

*Segments*, lowest lower bound to highest upper bound, in seconds. The
column of the first pilot was computed on 2026-12-28 from its unchanged raw
data with the method of the second one. It has no trigger data, so it rests
on the harness's list alone.

| Segment | First pilot | Second pilot | Own limit |
| --- | --- | --- | ---: |
| attempt with first backoff (B), level 1 | 10.535–10.557 | 10.538–10.552 | 24.5 |
| the same, level 2 | 13.538–13.555 | 13.536–13.550 | 24.5 |
| attempt with second backoff (B), level 1 | 11.542–11.561 | 11.538–11.552 | 25.5 |
| the same, level 2 | 14.542–14.553 | 14.539–14.551 | 25.5 |
| attempt → data transaction (C), level 1 | 8.355–8.419 | 8.358–8.546 | 23 |
| the same, level 2 | 11.354–11.389 | 11.362–11.453 | 23 |
| attempt → reads (D), level 1 | 8.292–8.310 | 8.293–8.328 | 23 |
| the same, level 2 | 11.297–11.308 | 11.297–11.312 | 23 |
| attempt → first body heartbeat (E1) | 1.521–1.529 | 1.220–1.232 | 23 |
| body → body (E1) | did not occur | **1.196–1.204** | 7 |
| 429 wait block (E2), level 1 | 2.506–2.514 | 2.505–2.516 | 6 |
| the same, level 2 | 3.256–3.267 | 3.256–3.266 | 6 |
| two database transactions, all scenarios | 0.003–0.043 | 0.003–0.184 | 10 |
| last heartbeat → terminal status, all scenarios | 0.007–0.030 | 0.007–0.031 | 10 |
| suppressed heartbeats (N) | 32.734–32.765 | 32.726–32.790 | 25.5 |

- *E1:* two body heartbeats in every run, at 1.2005–1.2006 s and
  2.4004–2.4005 s. The body ended within 2.705 s, below `D_h`.
- *Evidence:* of 695 segments 323 were seen apart by the observer; 372 rest
  on trigger and harness, which agreed in number, value and order. 690 are
  within their limit; the other five are the suppressed segments of N.

*Measurement quality.*

| Quantity | First pilot | Second pilot |
| --- | --- | --- |
| valid / invalid runs | 33 / 0 | 53 / 2 |
| observer uncertainty, median / maximum | 0.100 / 0.177 s | 0.100 / 0.196 s |
| segment uncertainty, median / maximum | 0.007 / 0.036 s (computed afterwards) | 0.008 / 0.179 s |
| of which clock conversion, both ends, at most | 0.007 s | 0.015 s |
| clock steps | 0 | 0 |
| drift per run, largest | 0.11 ms | 0.12 ms |
| heartbeats missed by polling | 129 of 414 (31 %) | 224 of 695 (32 %) |
| negative control above both limits | 3 of 3 runs | 5 of 5 runs, for observer and segment |

*Cost of the trigger*, 300 heartbeat transactions with and 300 without it:
median 5.63 against 5.49 ms (+0.14 ms), 95th percentile 6.69 against 6.58 ms
(+0.12 ms). A level-2 transaction leaves about 0.74 s of `W_stmt` in both
cases. The effect is not material.

**(14) Classification of a measurement [approved for the measurement setup,
2026-12-28].**

*Note 2026-12-28 (later):* first written as a proposal with the outcome names
`pass`, `fail` and `undecided`. The owner's instructions for steps 5 and 6 of
WP6b.4 set the names, limits and rules below; no decision number. (6), (12)
and the raw data of both pilots keep the old names as history. "Approved for
the measurement setup" is about these rules only. It is **no formal
acceptance** of the test code, of a measurement result or of PG-G11.

*Terms.*

| Term | Meaning | Test settings | Defaults |
| --- | --- | ---: | ---: |
| `B_bounded`, exact limit | normal intervals between committed heartbeats, `ε` = 0, fixed jitter (`b` = 2.5 s) | 25.5 s | [792, 793) s with the real jitter |
| `B_bounded`, conservative limit | the same with the bound `b` = 3 s of the start-up formula | 26 s | 793 s |
| `B_fail` (3) | failure path only; PG-G14, never PG-G11 | 30.5 s exact, 31 s conservative | 943 s |
| own limit of a segment | the terms of (6), `ε` = 0 | 6–25.5 s | not measured |
| measured lower and upper bound | the interval that contains the true duration | per run | not measured |
| measurement uncertainty | measured upper minus lower bound; never booked as `ε`, never widens a limit | per run | not measured |

"Conservative upper bound" in (6) and (12) is the *measured* upper bound with
the clock correction, not the conservative *limit* of 26 s. From here on:
"measured upper bound" and "conservative limit". The value and the formal
role of `ε_max` stay with WP6b.5. The test settings say nothing about the
gap in production.

*Three outcomes*, for every segment against its own limit and for the
largest gap of a run against the exact limit:

| Outcome | Condition | Old name |
| --- | --- | --- |
| `within_limit` | measured upper bound < limit | `pass` |
| `exceeded` | measured lower bound ≥ limit | `fail` |
| `inconclusive` | lower bound < limit ≤ upper bound | `undecided` |

- The three exclude each other and leave no case out. A lower bound exactly
  on the limit is an exceedance, as in (6): the criterion is "below".
- *Outcome of a run:* `exceeded` if one part is, otherwise `inconclusive` if
  one part is, otherwise `within_limit`. For N the intended exceedance is
  judged apart from its other segments.
- A gap in which polling missed a heartbeat gets no verdict per segment from
  the observer. That is not `inconclusive`: trigger and harness judge its
  segments, and the gap itself still counts for the largest gap.
- *Uncertainty* does not decide by itself. A wide interval that lies wholly
  below the limit is `within_limit`; one that contains it is `inconclusive`.

*Technically invalid* is not an outcome but the statement that the method did
not work. The run then proves nothing in favour of PG-G11:

1. a clock step, or a drift or clock conversion above its maximum;
2. an observer that failed, started late or stopped early, or an observer
   uncertainty above its maximum;
3. trigger, harness and samples that contradict each other;
4. another order of transactions, a missing required segment, or a delay
   that is missing, too short or in another transaction;
5. another database session, or other settings or test code than recorded;
6. a run or analysis that broke off, or another run status than expected.

*Never a reason for "invalid":* `exceeded`, `inconclusive`, a slow
transaction or commit, or a long time between a heartbeat value and its
commit. These are reported and count.

*E1.* Two separately committed body heartbeats are required; without them the
required segment is missing (point 4). A heartbeat at another block than
expected is recorded as a remark and is no fault, because a slow commit alone
can cause it.

- *Separation needed.* The segment uncertainty has two parts: the clock
  conversion (an error of the method) and the time from the heartbeat value
  to the end of its commit (behaviour of the system, seen by the harness).
  The provisional 0.05 s judged the sum and so rejected two slow runs. Now
  only the first part can make a run invalid. Both parts stay inside the
  measured bounds, and together they are exactly the segment uncertainty.
- With this rule both runs would be valid and within the limit. That is an
  observation; their status in the archive stays "invalid".
- *A possible defect of the application:* another run status (for example
  after `57014`), another path, an analysis that failed or a run that broke
  off. The run is invalid for PG-G11 and **blocks the series** until it has
  been assessed; it is not replaced automatically.

*Unfavourable results must not disappear.*

- The plan with every run number is stored before the first run. Each start
  is recorded before the run begins, so a broken-off run stays visible.
- Nothing is overwritten or removed. Valid, invalid and broken-off runs are
  archived with reason, raw data and checksums, and their sum must equal the
  number of started runs.
- The bounds of an invalid run are computed and reported when possible. If
  they are `exceeded` or `inconclusive`, or cannot be computed, the run is no
  formal exceedance, but it **blocks the series** until a separate assessment
  with name and reason is recorded. The intended exceedance of N is no such
  signal. The run stays invalid and visible after the assessment, which names
  the technical cause and never changes or removes the signal; what follows
  is in (15).
- *Clock fault* (step, drift or clock conversion above its maximum). The
  wall-clock bounds can then be too short and hide an exceedance, so the run
  is judged a second time on the monotonic times of the harness alone: per
  segment from commit to commit, with the same limits. Validity, outcome and
  this **signal** are three separate statements:

  | Wall clock and monotonic times | Signal | Series |
  | --- | --- | --- |
  | both `within_limit` | none | replacement allowed |
  | one of them `exceeded` | unfavourable: `exceeded` | blocked |
  | one of them `inconclusive`, none `exceeded` | unfavourable: `inconclusive` | blocked |
  | one of them without an outcome, none `exceeded` | `unknown` | blocked |

  Monotonic times that are missing, contradict each other or cover a time in
  which the system was suspended have no outcome; nothing is corrected. They
  never lift a signal of the wall clock, and never change a valid run.
- *Raw data* is written to its own file while the run is going on, and never
  overwritten. When the run or its completion breaks off, what was collected
  stays, without reconstruction. The register says whether nothing was
  collected (`none`), the measurement broke off (`incomplete`), only the
  completion failed (`complete`), or no file exists (`missing`). Without
  complete raw data a run is never valid, and it blocks the series.
- *Integrity.* The checksum of every line of the register is also kept in a
  checkpoint **outside** the directory of the series. If checkpoint,
  register, plan and run files do not agree, or one of them is gone, the
  status is `integrity_lost`: nothing is started, assessed or repaired, the
  checkpoint is not made again from the directory, and no new series can take
  the same name. A later plan names the lost series. What to do then is a
  separate decision.
- A replacement gets a new number and refers to the run it replaces; both are
  kept and reported. Only a technically invalid run **without** an
  unfavourable or unknown signal can be replaced; never a run, valid or
  invalid, that is `exceeded`, `inconclusive` or `unknown`.
- Tables give minimum, median and maximum with and without invalid runs.

**(15) Acceptance protocol for PG-G11, LL2 part [approved for the measurement
setup, 2026-12-28; no acceptance run was made].**

*Note 2026-12-28 (later):* approved with (14). The column "Judgement" says how
well a value was supported by the pilots; the values are fixed for the setup,
and prove nothing about production or statistical reliability. As in (14),
this is no formal acceptance of the test code or of any result.

Settings, scenarios, levels, delays, limits and computation: (6), with E1,
the trigger and the segment bounds of (13) and the classification of (14).

| Parameter | Value | Basis | Judgement |
| --- | --- | --- | --- |
| polling interval | 100 ms | no heartbeat that lasted 0.1 s or longer was missed in either pilot; the shortest segments last about 6 ms, so faster polling would not show them either; the trigger covers them | sufficiently supported |
| drift per run | 5 ms | largest value 0.12 ms, error about 0.5 ms; 5 ms is 0.2 % of the smallest margin of a segment (2.73 s, 429 wait); steps are checked apart | sufficiently supported |
| observer uncertainty | 0.25 s | expected value one interval; largest 0.196 s, so little room; small against the margin of 10.9 s of the largest gap | provisional |
| segment uncertainty, clock conversion of both ends | 0.05 s | largest value 0.015 s | provisional; new meaning |
| segment uncertainty, value → commit | no maximum; report above 0.05 s | a system property; three of 695 segments were above it | the old rule was not suitable |
| repetitions | 5 valid runs per combination | see below | provisional support; five fixed by the owner |

*Repetitions.*

- Five runs do not show that an exceedance is rare. With no exceedance in
  `n` independent runs, the 95 % upper bound of its probability is
  `1 − 0.05^(1/n)`: 45 % for 5, 26 % for 10, 5 % for 59 runs [computation].
- The protocol does not need that claim. The limit is a computed worst case;
  the measurement checks that each gap is built up as the formula says. The
  path of each scenario is fixed, and the order of transactions was the same
  in every run.
- The largest gap of one combination varied by at most 0.11 s between runs,
  against a margin of at least 10.9 s. Repetition shows that the result is
  reproducible and gives stalls a chance to appear.
- *Fixed:* five valid runs per combination, about 18 minutes for the series.
  Runs of the pilots do not count. (Ten was the alternative considered, for
  more chance of seeing stalls, at about 35 minutes.)

*Before the run:* the owner fixes the parameters; the adapted test code is
approved and its checksums are fixed, preferably in a commit; the preflight
checks (delay levels, trigger) pass; the plan is stored. Nothing is changed
during the series; a change ends it, and a new series starts at zero.

*Acceptance.* PG-G11 (LL2) can be proposed for acceptance only if:

1. every combination has the fixed number of valid runs, and all started
   runs are accounted for;
2. in A–E every segment and every largest gap is within its limit;
3. no exceedance occurred in A–E, also not in a technically invalid run and
   whatever its assessment says; the same holds for the segments of N that
   must stay within their limits;
4. in every valid run of N the lower bounds of both the observer and the
   suppressed segment are at or above the conservative limit of 26 s, and
   its other segments are within their limits;
5. no combination is left with an `inconclusive` run or an `unknown` signal
   that was not followed by a new, complete series, and no block is left
   without an assessment.

*An unfavourable signal is final for its series* [owner's instruction,
2026-12-28; no decision number]. Technical validity, outcome, signal and
assessment are recorded apart. A series with one signal `exceeded`,
`inconclusive` or `unknown` never meets the criteria (`criteria_met`), also
not after a replacement run or an assessment. The register keeps the list of
these signals, and the plan of a later series beside it repeats them.

| Signal | In a valid run | In a technically invalid run, after the block and the finding "measurement fault" |
| --- | --- | --- |
| `exceeded` | the series stops | the series stops; no replacement |
| `inconclusive` | combination closed; needs a new, complete series | the same; no replacement |
| `unknown` | does not occur | combination closed; needs a new, complete series; no replacement |
| none | the run counts | replacement within the limits below |

With the finding "confirmed" the series always stops. A run that broke off
has the signal `unknown`, so it always costs a new series for its combination.

- **`inconclusive` is not `within_limit`.** The combination gets no further
  runs in this series and needs a **new, complete series** of its own; this
  is no replacement run. The other combinations may go on. The result stays
  in the register and in the report, and PG-G11 stays open until then.
- **`exceeded` in A–E** means that PG-G11 is not met. It is not repeated
  away: the series stops and the owner decides (decision A, "Reconsider").
- *Negative control:* a valid run of N that does not show the exceedance also
  stops the series: the method then cannot be trusted.
- *Replacement runs:* **at most one per combination and three per series**,
  only for a run without an unfavourable or unknown signal, for a fault of
  the measurement itself or after an assessment that found one. The third may
  still be made. When one more would be needed, for
  the combination or for the series, the series stops and a separate decision
  is needed.
- The owner decides on the acceptance; a series that meets every criterion is
  not an acceptance by itself.

*What acceptance would not show:* that the limit is approached (the longest
gap uses 57 % of it, and a delayed transaction 2.25 s of the 5 s of `W`), the
gap with production values, `ε`, or a bound for `P`. SU-1 and decision 139
are not affected.

**(16) State of the PG-G11 work and open points [2026-12-28].**

*Four things that must not be confused.*

| | What it is | What it shows | State |
| --- | --- | --- | --- |
| Measurement setup | the rules of (14) and (15) | how a result will be judged | approved 2026-12-28; no acceptance of code or results |
| Test infrastructure | code for measurement, classification, plan and register, with synthetic tests | that the code follows (14) and (15) | written and reviewed, and committed in `1a5bb86`; the shortcomings found in the reviews are corrected, see below; the additions for the trial run are committed in `50297a3`; **not formally accepted** |
| Trial run | every combination once with the final code on the test database, in a mode of its own, never counted | that measurement and register work together under the tested conditions | **not made**; needs separate permission |
| Formal acceptance | one series with a fixed plan, then the owner's decision | evidence for PG-G11 (LL2) | **not made**; needs separate permission |

The two pilots (12) and (13) used earlier versions of the code. They are not
the trial run and not acceptance evidence.

*Archives of the pilots.* `docs/measurements/pg-g11/` and
`docs/measurements/pg-g11-pilot-2/` are **not included in the repository
commit**. They exist only in the owner's working copy, unchanged, each with a
`MANIFEST.sha256`. The tables in (12) and (13) are the record in this
document; the raw data cannot be checked from the repository alone. Whether
and where the archives are published is OPEN.

*Files* (all in `backend/tests/`): `pg_g11_support.py` (harness, computation,
classification), `pg_g11_series.py` (plan, register, replacement and block),
`pg_g11_trial.py` (comparison and checks for the trial run),
`test_wp6b4_pg_g11_pilot.py` (measurement; pilot, trial and acceptance test,
all opt-in), and `test_wp6b4_pg_g11_protocol.py` and
`test_wp6b4_pg_g11_trial.py` (synthetic tests). The acceptance test is
skipped unless `CM_PG_G11_ACCEPTANCE_SERIES` is set, and the trial test unless
`CM_PG_G11_TRIAL_SERIES` is set. Both fail before any measurement when the
directory they name has no plan.

*Shortcomings found in the review of 2026-12-28, corrected the same day* and
tested on synthetic data only:

1. *Register.* The removal of the last lines together with their run files was
   not noticed. Now the checkpoint of (14) shows it.
2. *Raw data.* An interrupted run, or an error after the measurement, lost the
   samples. Now they are written during the run.
3. *Clock fault.* A step back could hide an exceedance of a segment's own
   limit, after which the run was replaced. Now the monotonic times are judged
   too, and an unknown signal blocks.
4. *Criterion 3 of (15)*, found when the commit was prepared. After an
   assessment as a measurement fault an invalid run with an exceedance could
   be replaced, and the series could then still meet the criteria. Now the
   signal is final, see (15).

Also: the check that the trigger is only created in a disposable schema no
longer depends on `assert`, so it holds under `python -O`; and the checksums
in the plan cover the whole application and every test module that a
measurement loads.

*Found and corrected later the same day, while the trial mode was written:*
the writer of the raw data could hang while it was being closed, when an item
was offered at that moment. Such an item is now counted as too late and the
writer ends. This is a correction of the test infrastructure, tested on
synthetic data only. It does not show that every possible problem at shutdown
is excluded.

*What remains:*

- A directory and its checkpoint that are changed **together** are not
  noticed. Only a copy elsewhere shows that: a commit, or a note of
  `journal_head`, which the status command prints.
- A process that is killed between the write to the register and the write to
  the checkpoint also gives `integrity_lost`, although nothing is missing.
  This is not repaired automatically.
- A kill of the process or a loss of power can lose the items that were not
  yet on disk (normally the last moments). The rows of the trigger are only
  read at the end of the run, so a killed process leaves none.
- A pause of the whole virtual machine can stop the monotonic clock without
  a trace. The wall clock then steps forward; an exceedance it shows blocks.
- *Hard stop.* A process that is killed need not leave a result file. The mode
  can then still stand in the plan, the journal and the checkpoint, and in the
  raw file if that was already made. A missing result file is never evidence
  of a successful run: the run stays open, and the next start in the same mode
  registers it as broken off, which blocks the series.
- *Other database sessions.* The check of the environment before or after a
  run is a snapshot: it says nothing about the time in between. Without
  sufficient database privileges it can miss sessions of other roles, and so
  can the watch on sessions during a run. That neither finds another session
  is therefore no guarantee that there was none.
- The final code has not made a real run. Whether writing during the run
  influences the measurement must be looked at in the trial run; the
  comparison for it is written and not run, see below.

*The trial run: mode, diagnosis and limits* [added 2026-12-28 at the owner's
instruction; no decision number]. Three labels keep apart what is what:

- **EXISTING REQUIREMENT**: a rule of (14) or (15). It holds unchanged for an
  acceptance series, and also in a trial, except for the number of runs and
  the replacement.
- **IMPLEMENTED**: present in the test code and tested on synthetic data
  only.
- **TRIAL ARRANGEMENT**: new, for the trial run only. It adds nothing to the
  acceptance protocol and changes nothing in it.

*(a) Separation from the formal acceptance run* [TRIAL ARRANGEMENT;
IMPLEMENTED].

- Every series has a mode, `trial` or `acceptance`, that is fixed when it is
  made. It stands in the plan, the journal (the register), the checkpoint,
  the raw data and the result of a run, as far as these files were made; see
  the hard stop under "What remains".
- An acceptance series follows the numbers of runs and the replacement rules
  of (14) and (15): five valid runs per combination [EXISTING REQUIREMENT].
  The plan of a trial has one run for each of the 11 combinations. A plan
  whose runs or parameters do not belong to its mode gives `integrity_lost`.
- The name of a trial series begins with `trial-`. No other series may have
  such a name.
- The acceptance test refuses the plan of a trial, and the trial test that of
  an acceptance series. The refusal comes before a database connection is
  asked for and before anything is written.
- A trial never gets `criteria_met`, also not when every run is valid and
  within its limits.
- A trial cannot continue, follow or replace an acceptance series, and no
  acceptance series can follow a trial. Its runs never count for one. The
  plan of a later series beside it in the same parent directory names the
  trial with its mode, status and signals; a series elsewhere does not, so a
  report must then name it.
- Limits, outcomes, signals, blocks and integrity checks are those of (14)
  and (15) [EXISTING REQUIREMENT]. Only the number of runs and the replacement
  differ. The replacement rules do not apply to a trial: it replaces
  **nothing**, and a technical fault stops it as the table below says. For an
  acceptance series they stay as they are.

What an unfavourable or undecided run does to a trial:

| Run in the trial | Status of the trial | What follows |
| --- | --- | --- |
| valid, `exceeded` in A–E or in another segment of N | `stopped` | no further run; reported, not repeated away |
| valid run of N that does not show the exceedance | `stopped` | no further run; the method cannot be trusted |
| valid, `inconclusive` | `needs_new_series` at the end | the other combinations go on; for a trial it means a new trial, not a follow-up series |
| invalid, with a signal `exceeded`, `inconclusive` or `unknown`, or a possible defect of the application | `blocked` | nothing starts until it is assessed; an assessment never makes a replacement possible here |
| invalid by a fault of the measurement, without a signal | `stopped` (`replacement_limit`) | no replacement, no further run |
| broken off | open, then `blocked` with the signal `unknown` | registered at the end of the run, or after a kill at the next start in the same mode |

Every signal stays in the register, as in (15). A trial that ends in one of
these ways has not shown that the measurement works. Its data is kept, and
no trial run is left out of a report.

*(b) Statistics of the raw data's writer* [IMPLEMENTED; diagnosis only]. The
result of a run holds:

| Statistic | Meaning |
| --- | --- |
| `writes`, `failed_writes`, `error` | attempts to write, one per batch of waiting items; how many failed; the kind of error |
| `total_s`, `longest_s` | duration of all attempts together and of the longest one, with the conversion to JSON and the sync to disk |
| `longest_queue` | the most items that waited together |
| `items_accepted`, `items_stored`, `items_not_stored` | offered; stored; not stored for certain |
| `items_too_late` | offered after the file was closed; part of `items_not_stored` |
| `reference_s`, `writes_above_reference` | the reference of 100 ms, and how many attempts took longer |

- No statistics at all means "not measured". After a hard stop there may be no
  result file, and then there are no statistics; that is expected in fault
  trial F2 and is not a finding there. In the main trial run it is a
  deviation. A value 0 is a measured zero. `longest_s` is empty when nothing
  was written.
- A technically valid run can still have a failed write or items that were not
  stored: when only the sync of the last batch failed, or when the items came
  after the measuring phase. The statistics are in the result file of each run
  only, not in the journal or `SUMMARY.json`, so they are read for every run;
  see (f).
- The statistics decide nothing about validity, outcome or signal. The rule
  that a run without complete raw data is never valid is older and stands
  apart from them [EXISTING REQUIREMENT, (14)].
- *Comparison with and without the writer* [written, **not run**]: 300
  heartbeat transactions of each kind, in 20 blocks in the order on, off,
  off, on. An incomplete comparison gives no figures. The transactions follow
  each other without a pause, a heavier load for the writer than a run is
  expected to give.
- **5 ms (extra median), 20 ms (extra p95) and 100 ms (one write) are
  reference values for diagnosis. They are no new formal acceptance criteria
  of PG-G11**, and no code rejects a run or the writer's comparison because of
  them. The preflight check of the *trigger* keeps its own 5 and 20 ms.

*(c) Overlap of the two clocks* [IMPLEMENTED; diagnosis only]. For every
segment from the commit of heartbeat *a* to that of *b*, both clocks give an
interval that should contain the true duration:

- database clock: `[value(b) − end(a), end(b) − value(a)]`, with `end`
  converted to the database clock by the nearest sample of the observer, the
  latest possible moment each time. For the last segment `value(b)` is the
  completion time;
- monotonic clock: `[written(b) − end(a), end(b) − written(a)]`, with
  `written` the moment right after the update of the heartbeat. The lower
  bound is at least 0. Without `written` the begin of the transaction is
  used, which only makes the interval wider.

*Distance* = the higher of the two lower bounds − the lower of the two upper
bounds. *Allowance* = the drift measured in that run plus its error, and
never more than the existing maximum of 5 ms per run.

| Result | Condition |
| --- | --- |
| `overlap` | distance ≤ 0; intervals that touch overlap |
| `within_uncertainty` | 0 < distance ≤ allowance |
| `contradiction` | distance > allowance |
| `missing` | bounds are absent or unusable, the clocks do not show the same segment, or the intervals lie apart and the drift is not known; never read as agreement |

A run gets the most serious result of its segments, in the order
`contradiction`, `missing`, `within_uncertainty`, `overlap`.

- It is **diagnosis only**: no fault, no signal, no outcome and no new clock
  criterion. A `contradiction` or `missing` is reported and investigated
  before the final judgement of the main trial run; see (f). `overlap` and
  `within_uncertainty` say only that no contradiction was found, and are never
  presented as independent evidence that the clocks are right. The clock rules
  of (14) and (15) alone decide about a run.
- It is **no formal proof of independent clock measurements**. Both intervals
  use the same `end` times of the harness, and the test database normally
  runs on the same computer.
- `overlap` does not show that the clocks are right. A shift that is small
  against the intervals stays unseen; `unseen_shift_s` gives its largest size
  per segment. A pause that stops or shifts both clocks alike stays unseen
  too.
- *Computation on the archived runs of both pilots (read only, 2026-12-28):*
  all 1,109 segments of 88 runs overlap. Those runs have no `written`, so the
  largest unseen shift is 2.4 s: a weak check, and no evidence for PG-G11.

*(d) What a successful trial run allows as a conclusion.* It shows only that
the measurement infrastructure works under the tested conditions. It

- is **no acceptance evidence for PG-G11**, and its runs are never added to
  those of an acceptance series;
- shows nothing about the reliability of production or about the gap with
  production values;
- does **not lift SU-1**, and changes neither decision 139 nor any condition
  of the operational release;
- gives **no permission for operational imports**, and none for the
  acceptance run;
- says nothing about `ε`, `ε_max` or `B_fail`.

*(e) Not done yet* [state 2026-12-28].

- The new code that needs a database has **not been tested against
  PostgreSQL**: the comparison with and without the writer, the collection of
  the facts of the environment, and the trial test. The synthetic tests do
  not show that it works there.
- The fault trials F1–F4 are described in (h) and have **not been run**. Each
  would use a throwaway trial series of its own: a valid run first, then one
  that is disturbed on purpose.

  | | Disturbance |
  | --- | --- |
  | F1 | the measurement is interrupted (Ctrl-C) |
  | F2 | the process is killed; this can leave its test schema behind |
  | F3 | the database connection of the importer is broken |
  | F4 | the database connection of the observer is broken |

  In all four the disturbed run may never be valid. They test whether the
  measurement notices a disturbance; they do not replace PG-G14 (8).
- The trial run itself still needs the owner's separate permission. The fault
  trials, and any cleaning up after them such as the removal of a schema that
  F2 left, must **each be approved separately**. This text gives none of these
  permissions.

*(f) When the main trial run is successful* [TRIAL ARRANGEMENT; approved by
the owner, 2026-12-28; no decision number]. All of these hold:

1. the status is `complete`, and all 11 planned runs were started, finished
   and technically valid;
2. the list of signals is empty; in A–E the `outcome` of every run is
   `within_limit`;
3. for N, `unexpected` is `within_limit` and `control_shown` is true. The
   intended exceedance of N is no unfavourable signal. An exceedance in A–E,
   or in another segment of N, always is;
4. the stored data is intact, shown by three separate checks:
   - *register:* checkpoint, journal and plan agree, and the SHA-256 of every
     raw file and result file is the one in the journal;
   - *raw file:* the state of every raw file is `complete`: whole, readable
     lines with unbroken numbering, the header first, at least one collected
     item, and the mark that the measuring phase ended;
   - *content:* the command `raw` gives `ok` for every run. It compares the
     collected items with those in the result file by number, order and value:
     samples, delays, events, blocks, rows of the trigger, transactions and
     the suspended time. A transaction that never ended is compared only by
     its session and begin;
5. every run has writer statistics, with `failed_writes` 0, `error` empty and
   `items_not_stored` 0. This is needed beside point 4: when only the sync of
   the last batch failed, the file can still be read in full and pass all
   three checks. The statistics are the only record of that error;
6. all preflight checks passed, and the comparison with and without the writer
   is usable;
7. the checks of the environment before and after are complete and agree with
   (g);
8. every `contradiction` or `missing` of the clock overlap was investigated,
   and the owner decided about it.

- The comparison of point 4 is one of content, not byte for byte. It does not
  compare the header, the server failures in the raw file, the faults, the
  judgement or the analysis, and computes nothing again. Both files come from
  the same collected items, so it shows that these were stored alike, not that
  the measurement was right. A `failed_writes` of 0 says that the system
  reported no error, not that the hardware kept the data.
- A deviation from point 5 is investigated. An explanation does not make it
  acceptable: the trial run is not successful, although the run itself may
  stay technically valid. What follows is a separate decision.
- `stopped`, `blocked`, `needs_new_series` and `integrity_lost` each mean: not
  successful. Nothing is replaced, repeated or repaired within the trial.
- Values above 5, 20 or 100 ms are reported and do not decide.
- These are conditions for the trial run only. They are no acceptance criteria
  of PG-G11.

*(g) Reference environment and conditions before the start* [TRIAL
ARRANGEMENT; approved by the owner, 2026-12-28; no decision number]. The
reference is that of both pilots: PostgreSQL 16.4 and Python 3.12.3 (recorded
with their runs), and the exact package versions of `backend/requirements.txt`
and `backend/requirements-dev.txt`.

- *Checked by the command `environment`:* PostgreSQL major version 16, the
  pinned packages, `fsync`, `synchronous_commit`, that asserts are on, that
  `openssl` is present, that it is a test database with a disposable schema,
  and that the facts are present. It stops nothing by itself.
- *Recorded, judged by hand:* the exact PostgreSQL and Python versions, the
  number of other sessions, and whether the role may see all sessions.
- *Recorded separately by hand:* the versions of the unpinned packages and of
  OpenSSL, the container and its storage, and the state of the time
  synchronisation.
- *Cannot be established:* that no other session existed, and what load other
  programs gave during a run.

A deviation from the reference is judged separately before the start. Without
the owner's explicit decision the main trial run is not started, and another
environment is never silently taken as equivalent. The same holds when the
check is incomplete, when the role may not see all sessions, or when an
unexpected session is there. No session that does not belong to the tests is
ended.

*(h) Fault series F1–F4* [TRIAL ARRANGEMENT; approved by the owner,
2026-12-28; no decision number]. Four separate diagnostic series, never part
of the main trial run.

- Each uses the existing trial plan of 11 runs; no other form of plan is made.
  Only two runs are started: A, which must be valid, and then B at level 1,
  which is disturbed. The other nine are never started, so the series is
  incomplete on purpose.
- The disturbance: F1, SIGINT while the first request waits for HTTP; F2,
  SIGKILL during the open transaction of the first `finish`; F3, the
  importer's connection ended during its delayed heartbeat after the first
  wait; F4, the observer's connection ended while the first request waits.
- A fault series shows what it should only if run A stays valid and unchanged,
  the disturbed run is invalid with the intended fault, and the series is
  `blocked`. The intended fault is `interrupted` for F1 and F2,
  `unexpected_status` for F3 and `observer_failed` for F4. It is checked by
  hand: `check_interruptions` accepts every invalid run.
- Other faults may stand beside it if they follow from the disturbance, and
  each is explained: for example `analysis_failed` in F4, where the end of the
  run was not observed, or `other_session` in F3 and F4, because the control
  script connects to the database itself. They never replace the intended
  fault.
- *Registration of F2:* only after a check that exactly this run is open. Then
  `start` in the trial mode registers it as broken off and starts nothing.
  Without an open run the same call would start a new one, so it is not made.
- These series are **not assessed** with `assess`. They stay `blocked` and are
  never continued or counted.
- A disturbance that came at the wrong moment is undecided. A new attempt
  needs a new series and a separate decision.
- The control script is a separate preparatory step, outside the measurement
  code. It must check that the test process does not ignore SIGINT, and is
  tested without a database first. Writing it, running the fault series and
  removing a schema that F2 left each need separate permission.

*(i) Changes within and between series* [TRIAL ARRANGEMENT; approved by the
owner, 2026-12-28; no decision number].

*Within a series.* Any change of the configuration or of a file in the
checksums of the plan ends the series, also a change of a comment only
[EXISTING REQUIREMENT]. `start` refuses while there is a difference, but does
not remember one: a file that was changed and put back does not reopen the
series. After the last run the command `code` is given once more, because no
later start compares. During a series of the trial, F1–F4 included, no commit
is made and no other tracked file is changed; `start` does not notice either.

*What the checksums do not show.* They cover every project module that a
measurement loads, its test data and the requirements. They do not cover the
two files with synthetic tests, the documentation, other files of the
repository, `.env` or the environment. The plan records HEAD and the names of
changed files, not their content, and nothing compares them automatically. So
every series of the trial, F1–F4 included, starts without changes in tracked
files; the only untracked files are the known archives and the output of the
trial. For an acceptance series (15) stays as it is.

*Check between two series,* by hand, with the output kept as (j) says:

1. the command `code` on the earlier series;
2. HEAD now against `git.head` in the earlier plan. Another HEAD is no
   deviation in itself, and the same HEAD is no proof that nothing changed;
3. `git diff --no-renames` from the earlier HEAD to the working tree, first
   with `--name-status`, then in full. This includes commits, staged and
   unstaged changes;
4. `git status --porcelain=v1 --untracked-files=all`, and with `--ignored` for
   `backend`, for files that the diff does not show; `git ls-files -v` for
   files whose changes Git was told to ignore;
5. the two results against each other. A file that `code` names must be
   explained by step 3 or 4. If it is not, or if the earlier series did not
   start as described above, the difference cannot be established and a
   complete new trial run is made;
6. the environment, separately, see (g). Git and the checksums say nothing
   about it. Whether `.env` or a variable of the environment was changed is
   noted by hand, without its content.

*Classification.* Every changed file is named and its whole difference is
read. A file with changes of more than one kind gets the heaviest one; the
name of a file alone decides nothing.

| Change after a successful trial run | How it is recognised | Needed |
| --- | --- | --- |
| documentation only | only in the diff; no code or configuration | nothing |
| synthetic tests only | in the diff; in `code` only if they are in a covered file | the synthetic tests, and the reason recorded |
| comments only | the full diff shows no changed statement, value or used text | the synthetic tests, and the reason recorded |
| analysis only, same data collected | in `code` and the diff | the synthetic tests and a new computation on all data of the trial run, with every difference explained |
| check of the environment only | in `code` and the diff | the synthetic tests and one new check |
| application code that the importer does not use | in the full Git diff; not necessarily in `code` | proof that the measurement does not use it |
| measurement: observer, trigger, scenarios, writer, storage, register, timing, heartbeats, transactions, connections, configuration, importer or its models | in `code` and the diff | a complete new trial run |
| environment: another version of PostgreSQL, Python, SQLAlchemy or psycopg, or another computer | the comparison of (g); a changed requirement also in `code` | a complete new trial run |
| environment: anything else | the comparison of (g), or by hand | the owner's decision before the start, see (g) |

In doubt a complete new trial run is made. A change of a limit, the
classification or the validity is always a separate design decision.

*(j) Archive* [TRIAL ARRANGEMENT; approved by the owner, 2026-12-28; no
decision number]. `docs/measurements/pg-g11-trial-1/`, outside Git like the
archives of the pilots; `.gitignore` does not protect it, so files are only
staged by name.

- `README.md`, `environment/`, `preflight/`, `series/` (`trial-main`,
  `trial-f1` … `trial-f4`, each with its checkpoint beside it),
  `interruptions.jsonl`, `deviations.md`, `tools/`, `logs/` and, last,
  `MANIFEST.sha256`.
- After every series `journal_head` is noted outside the archive, and at the
  end the checksum of the manifest too. Then all files are made read-only.
- The manifest check reports files that are not listed without rejecting them;
  for this archive that list must be empty.
- Later analysis, and the output of a check between series that is made after
  the archive was closed, goes to
  `docs/measurements/pg-g11-trial-1-analysis/`. The original data is never
  changed.
- No password, database address or private key is stored. The temporary
  directory of the tests stays outside the archive.

*Open:*

1. Permission for the trial run; separately for the fault trials F1–F4 and
   for any cleaning up after them; and separately for the acceptance run.
2. The archive of the acceptance run (proposal:
   `docs/measurements/pg-g11-acceptance/`, with the checkpoint beside it), and
   whether the archives of the pilots are added to the repository. The plan is
   preferably made after the commit of the test code, so that it refers to a
   fixed version.
3. A new series for one combination has no negative control of its own. Whether
   the control of the first series is enough, is not decided.
4. **Not approved, proposal only:** that a successful main trial run is
   required before the formal acceptance run.
5. **Not approved, proposal only:** that successful fault series F1–F4 are
   required before the formal acceptance run.

Points 4 and 5 are no existing conditions of (15) and are not to be read as
such. Each needs its own decision.

*Dependencies, no decision here:* `ε_max`, the start-up validation and the
question whether it covers `B_fail` (WP6b.5); PG-G14 (8); the concurrency
selection (11); the sub-phase of the runtime gap monitor (2); the SATCAT part
of PG-G11 (WP8).

### 6.12 Terminal transition guard, finish outcomes, transaction hygiene and failure reporting (WP6a) [Approved, D33, decisions 131–139; Decided, D34, decisions 141–146; implementation details Proposal where marked]

Recorded 2026-12-23: D33 after the read-only WP6 design audit and the
owner's decision note; D34 after the final read-only WP6 audit
(terminal transitions, finish outcomes, transaction controls, LL2
policy). Decision numbers refer to design document 17.28 (D33) and
17.29 (D34). *Implementation status:* implemented in WP6a and tested
(module `requests/run_termination.py`, LL2 client and importer); formal
final acceptance pending; not operational before WP6b (decision 139);
see the WP6a status update in the introduction. *(2026-12-23: WP6a
formally accepted by the owner; "final acceptance pending" kept as
history; still not operational, decision 139.)* (Recorded first as
"Nothing here is implemented; WP6a is not started", kept as history.)

#### 6.12.1 Two invariants [Approved, D33, decision 131; invariant A formulated precisely by D34, decision 143]

* **Invariant A, on the database level** [D34, decision 143]: *after a
  run has become terminal, no new request gate for that run can move a
  request to `sending`; a run may move to `completed` or
  `completed_with_warnings` only when no open request exists.* It holds
  because a request can only become `sending` in a gate transaction that
  holds L-scope and reads the run status (5.3, decision 99), and every
  production transition of a `running` run to a terminal status takes
  the same L-scope first (the terminal transition guard, 6.12.3,
  decision 141). A gate that committed `sending` before the guard took
  L-scope is seen by the guard; a gate after the guard waits for
  L-scope, then reads a run that is no longer `running` and refuses with
  `import_run_not_running` (no HTTP).
* **Limit of invariant A** [D34, decision 143]: a request that was
  already `sending` before a terminal failure transition (or before
  recovery) can still be in transport, or be sent after that transition.
  The guard cannot exclude that without waiting for HTTP, which it does
  not do. Such a request stays registered conservatively (`sending`,
  then its finalisation or `unknown` through recovery) and is never
  treated afterwards as `not_sent`; recovery and the backstop remain
  responsible for open requests left behind. A `completed` run never has
  such a request, because completion requires zero open requests.
  *Earlier wording (D33, kept as history):* "after the completion of a
  run, no HTTP request is sent for that run"; D34 refines it, decision
  131 is not replaced.
* **Invariant B, in-process** [D33, decision 131, unchanged]: at the
  moment of the transition the run has no `planned` or `sending` request
  created by the importer. It holds because the importer seals its
  client and register before the completion transaction (6.12.2);
  sealing stays mandatory for the importer's own registers.
* **Accepted on the database level** [D33, decision 131, unchanged]:
  `plan` is unchanged (decision 99 and 6.3 point 3 unchanged): it takes
  no scope lock, does not check the run status and does not wait for the
  guard. A `planned` row inserted by another actor after the guard's
  check, or after its commit, is therefore possible and deliberately
  allowed: it never becomes `sending` (the gate refuses transport for a
  run that is not `running`, `not_sent` with `internal_error`,
  `import_run_not_running`), it does not count and does not block the
  scope (6.5), and if no gate is ever called the recovery backstop makes
  it `not_sent` with `interrupted` (decision 127).

#### 6.12.2 Sealing the client and the register [Approved, D33, decision 131; mechanism Proposal]

Before the completion transaction begins, the importer seals the LL2
client and its `RequestRegister`. After sealing:

* no new request can be planned (a `plan` call is refused in-process,
  before any database access; proposal: a dedicated in-process error,
  classified `internal_error`);
* no new transport action can be started;
* every action already started is finished (every handle has had its
  finalisation, or the register became unreliable and the run takes the
  failure transition instead of completion);
* no register transaction is open (the register's session holds no
  transaction).

Sealing is part of the importer's normal completion; when the register
is unreliable (decision 115) the run does not reach the completion
flow. On the failure path the client is no longer used (the exception
has propagated out of it), so no own HTTP is in flight.

#### 6.12.3 Terminal transition guard: completion and failure [Approved, D33, decision 132 (completion); Decided, D34, decision 141 (failure and scope of the guard); step-hook names and module placement Proposal]

**Scope** [D34, decision 141]. Every production transition of a
`running` run to a terminal status that can compete with request
governance uses the same order: *scope `FOR UPDATE` → run `FOR NO KEY
UPDATE` → status check → status transition*. This applies to:

* completion (`completed` and `completed_with_warnings`);
* the ordinary failure (`failed`) of the LL2 importer, including the
  existing failure path 6.11.3 L7.

Stale-run recovery keeps its own approved implementation (scope lock,
run lock with `SKIP LOCKED`, the stale re-check; decision 122). The
service primitives `complete_import_run` and `fail_import_run` stay
usable, but production code may call them for these `running`
transitions **only** from the terminal transition guard. A mandatory
WP6a architecture test detects direct production calls outside the
guard (TT-9 in 6.12.12).

*Facts (2026-12-23):* the only production callers today are
`LL2Importer._complete` (`complete_import_run`) and the failure path of
`LL2Importer._execute` (`fail_import_run`), both with L-run only;
recovery calls `fail_stale_import_run` under the scope lock; the API,
the admin code and the CLI commands make no run transition of their
own.

**Limited exception: `pending → failed`** [D34, decision 141]. This
transition may stay outside the guard as long as no production caller
performs it for a request-gated run and the gate never admits a pending
run (decision 99: the gate admits only `running`). Today it has no
production caller (run creation and start are one transaction). It is a
narrow, explicit exception, not a general exemption for terminal
transitions.

The guard runs in the importer's session (session A), in a new
transaction that holds no lock when it starts: for completion directly
after a committed heartbeat, for failure directly after the rollback of
the failed work. Proposed placement: one module in
`app/ingestion/requests/` (for example `run_termination.py`), following
the pattern of recovery (decision 122): the requests package owns the
scope lock and the request check, `ImportRunService` the run part
(`complete_import_run` and `fail_import_run` re-lock the run already
held, which does not wait).

```text
Completion (D33, decisions 132, 133)        Failure (D34, decision 141)
0  client and register sealed; A outside    0  failed work rolled back; A outside
   a transaction                               a transaction
1  BEGIN (autobegin)                        1  BEGIN (autobegin)
2  set_config('lock_timeout', :L_ms, true)  2  set_config('lock_timeout', :L_ms, true)   -- decisions 134, 142
3  scope FOR UPDATE                         3  scope FOR UPDATE
4  _lock_import_run (FOR NO KEY UPDATE)     4  _lock_import_run (FOR NO KEY UPDATE)
5  status ≠ running → ROLLBACK, no write,   5  status ≠ running (already terminal, or
   decision 81 report                          recovered) → ROLLBACK, no second
                                               transition, decision 81 report
6  count planned / sending (no lock)        6  fail_import_run(run, <original category>,
7  none → complete_import_run                  <original safe summary>)
8  some → fail_import_run(internal_error,   7  COMMIT
   'open_requests_at_completion: …')
9  COMMIT
```

* In both flows the check and the transition are under the same locks
  in one transaction.
* The failure transition keeps the original error category and safe
  error information of the classified failure; it does not check for
  open requests (they are left to the backstop) and never writes a
  request row or `interrupted`.
* The order is scope → run (decision 61), as in recovery (decision 122);
  the lock order of recovery, the backstop and the request-governance
  transactions is unchanged (6.2).
* Proposed step hooks: `completion:after_scope_lock`,
  `completion:after_check`, `completion:before_commit`,
  `failure:after_scope_lock`, `failure:before_commit`.
* An uncertain `COMMIT` is not retried; it is reported as an uncertain
  outcome (decision 137).

#### 6.12.4 Open requests at completion [Approved, D33, decision 133]

If step 6 of the completion flow finds `planned` or `sending` rows, the
run becomes `failed` with `error_category = 'internal_error'` and the
safe summary `open_requests_at_completion: planned=N sending=M` (counts
only), in the same transaction as the check. No new run category is
introduced; it is an invariant violation of the importer, by analogy
with decision 117. The guard writes no request outcome and does not use
`interrupted`; the open rows are handled later by the existing recovery
backstop (decision 127): `planned` → `not_sent`, `sending` → `unknown`,
both with `interrupted`. **A `sending` row counts conservatively and can
keep the account scope blocked (D13, the unresolved-request rule of 6.5)
until `ingestion fail-stale` has recovered it as `unknown`**; the CLI
report of such a run says so and advises running `ingestion
fail-stale`.

#### 6.12.5 Lock timeout (`55P03`) of the guard [Approved, D33, decisions 134, 135 (completion); Decided, D34, decision 142 (failure)]

Both flows use `L` (`INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`) as their
transaction-local lock timeout: decision 97 is extended with the
completion guard (decision 134) and with the failure transition
(decision 142); both are explicit exceptions to decision 101, which with
O-40 keeps applying to every other importer transaction (6.11.2).

*Completion* (decision 135): (1) full rollback; (2) no second, run-only
transaction; (3) the run stays `running`; (4) the CLI reports a
completion lock timeout and exits with code 1; (5) the message states
that the run status is not yet final (proposal: "Completion lock
timeout: the account-scope lock was not obtained within N s; import run
{id} is still running and its status is not final; `ingestion
fail-stale` will recover it once it is stale"); (6) `ingestion
fail-stale` recovers the run later in its order scope → run (decision
122). The timeout does not enter the failure transition.

*Failure transition* (decision 142): (1) full rollback; (2) no run-only
fallback transaction; (3) the run stays `running`; (4) no second
attempt within the same failure handling; (5) the original error stays
the primary error (report, log, exit code); (6) the report states
separately that the terminal status transition could not be completed
(proposal: "The failure of import run {id} could not be recorded: the
account-scope lock was not obtained within N s; the run is still
running and will be recovered by `ingestion fail-stale` once it is
stale"); (7) the exit status stays non-zero (the code of the original
error; an original `internal_error` is still re-raised); (8) later
handling is done by `ingestion fail-stale`. The original error category
is **not** replaced by `interrupted` in the primary diagnostics (report
and log), even though recovery may end the run as `interrupted` later;
the run row then carries `interrupted`, the original category stays in
the importer's report and log.

**Why a run-only status transition is unsafe.** A gate transaction holds
L-scope, reads the run status without a run lock (5.3) and, if it reads
`running`, commits `sending`. A transaction that changes the run with
only L-run does not wait for that L-scope (the gate's update of its
request row does not change a foreign-key column, so it takes no lock on
the run row; to be proven by TT-1n). It can therefore commit the
terminal status after the gate has read `running` and before the gate
commits; the gate then commits `sending` for a run that has already
ended. Only a transition under L-scope excludes that interleaving.

**Consequences accepted with decisions 135 and 142.** The importer
process ends after the report, so the run receives no further heartbeat
and becomes stale after `T` (`INGESTION_STALE_AFTER_MINUTES`, 30 min);
only then can `fail-stale` recover it (`failed`, `interrupted`). Until
then the "active run" refusal blocks new runs of the source, and
`ll2-import retry` needs the run to have failed. Data committed by the
run stays stored as observations of a run that will fail; no checkpoint
is derived from it. Under persistent contention on the scope the run
row ends with `interrupted` instead of the original category; the
original category stays in the report and log of the importer.

#### 6.12.6 O-46: the run-only failure path [Closed by D34, decision 141]

The audit of 2026-12-23 confirmed that the existing failure path (6.11.3
L7: `fail_import_run` with L-run only) can commit `failed` between a
foreign gate's read of `running` and its `sending` commit. D34 closes
O-46 by moving the failure of a `running` run into the terminal
transition guard (6.12.3) with the timeout handling of 6.12.5. The
retry rules (decision 58, D31) and the error classification of the run
(6.11.2, decisions 114, 117) are unchanged.

#### 6.12.7 Finalisation overtaken by recovery (N3) and `FinishOutcome` [Approved, D33, decision 136; contract Decided, D34, decision 144]

Decision 113 is unchanged: a finalisation that recovery has demonstrably
overtaken logs a warning, returns normally and makes no second attempt.
When that happens, the importer stops further processing of the run,
reports according to decision 81 and does not try to finalise the
request again (decision 136).

*Contract* [D34, decision 144]. The finish methods of `RequestRegister`,
`finish_completed`, `finish_transport_error`, `finish_unknown` and
`mark_not_sent`, return:

```python
class FinishOutcome(str, Enum):
    FINISHED = "finished"
    ALREADY_RECOVERED = "already_recovered"
```

* `FINISHED`: the update changed exactly one row.
* `ALREADY_RECOVERED`: the update changed no row, and the row, re-read
  in the same transaction under the scope lock, has the recovery status
  of the method (`unknown` for the three `finish_*` methods, `not_sent`
  for `mark_not_sent`) **and** `error_category = 'interrupted'`. That
  pair is a proof of recovery because only recovery writes `interrupted`
  (decision 129, extended by decision 145) and `finish_unknown` always
  writes `unknown_error`.
* Database errors, uncertain commits and unexpected zero-row updates
  stay **exceptions** (`RequestRegisterLockTimeout`,
  `RequestRegisterUnavailable`, `RequestRegisterInvariantError`; the
  register becomes unreliable, decision 115); a caller-supplied
  `interrupted` stays `RequestParameterInvalid` before any database
  access (decision 129). An unreliable register is never reported
  through a normal return value.
* This is a limited, migration-free change of accepted WP4 code
  (`register.py`, the package exports), carried out within WP6a. Recovery
  (WP5) is not affected; it does not call the finish methods. Existing
  tests that ignore the return value keep working; RG-10 and RG-11 are
  kept.

*Fact (2026-12-23, history):* before D34, `_finish` and the four public
methods returned `None` in both cases; the overtaken case was visible
only in the warning log.

#### 6.12.8 No masking of the original error (N4) [Approved, D33, decision 137; updated by D34, decision 142]

* A failure during the failure transition never masks the original
  error: the original exception stays the one that determines the
  report and exit code.
* On `ServiceConflictError`, a lock timeout of the failure transition
  (6.12.5), a run that recovery has already ended, or an uncertain
  commit, the report says explicitly that the terminal status transition
  was not completed, that its outcome is uncertain or that it was
  decided by another transaction; it claims neither success nor failure.
* The original error category stays available in the report and the
  log (only safe text, decision 120), also when recovery later ends the
  run as `interrupted`.
* No HTTP traffic is started again automatically.

#### 6.12.9 Transaction hygiene before every HTTP attempt [Approved, D33, decision 138; worked out by D34, decision 146]

**Heartbeat** [D34, decision 146]. `commit_heartbeat` (WP1, decisions
79, 89) runs before **every** HTTP attempt, including in-client retries
and the attempt after a rate-limit wait. It commits completely before
`plan` and the gate. A heartbeat failure (`HeartbeatBoundaryError`,
`ServiceConflictError` for a run that is no longer running, decision 81,
or a database error) stops the attempt before any request is planned.
*Fact:* today `commit_heartbeat` has no caller; the LL2 client calls only
`on_wait` during rate-limit waits, so WP6a adds the `before_attempt`
call.

**Control A, before `plan`** [D34, decision 146]. Order per attempt:

1. execute and commit the heartbeat;
2. check that the importer's session (session A) has no open transaction
   (`Session.in_transaction()` is false);
3. if it has: stop fail-closed with `internal_error`; no request is
   planned and no HTTP is sent;
4. only then call `plan`.

A failed control A therefore leaves no orphaned `planned` row.

**Control B, after the gate commit and before transport** [D34,
decision 146]:

1. check that session A has no open transaction;
2. check that the register operation has finished completely and the
   register's session has no open transaction;
3. if a check fails: no HTTP is sent;
4. the request (already `sending`) is finalised with
   `finish_transport_error(possibly_delivered=False, category="internal_error",
   summary="transport_not_started")`;
5. the importer stops fail-closed with `internal_error`.

`not_sent` and `finish_unknown` are **not** used here: the row is already
`sending`, and the approved state machine forbids `sending → not_sent`
(design document 7.1; the database guard refuses it), while the approved
D19 rule records a `sending` row whose request provably did not leave
the client as `transport_error` that was not delivered. That row does
not count as possibly delivered and never uses `interrupted`. The check
is placed after the gate has returned, so the register's own committed
gate transaction is never taken for an open transaction.

*Why the transaction budget needs this rule.* `W` bounds the duration of
a database transaction (6.11.3). A transaction left open during an HTTP
call (for example a read, or an ORM lazy load after the expiry of a
heartbeat commit, that autobegins a transaction) would spend the HTTP
time inside its budget, and with the idle bound of 6.11.8 its connection
would be ended after `I_idle`. *Facts:* today a transaction is open
during HTTP in `_reconcile` (reads before `_lookup_batch`) and in
`_lookup_batch` (writes before `get_launch` and the scope check);
decision 80 (phases A/B/C) removes the latter, and the heartbeat before
every attempt commits any open read transaction.

```text
importer (session A)          client                          register (session B)
[no transaction open]          _count_request()
                               before_attempt:
  commit_heartbeat(A) ───────    sentinel → heartbeat → COMMIT (closes a read tx)
                                 run not running → decision 81, no row
                               CONTROL A: not A.in_transaction()  → else internal_error, no row
                               plan()  ───────────────────────────► BEGIN; INSERT planned; COMMIT
                               gate()  ───────────────────────────► BEGIN; scope FOR UPDATE; … sending; COMMIT
                               CONTROL B: A and B outside a tx    → else finish_transport_error(
                                                                     possibly_delivered=False,
                                                                     internal_error, transport_not_started)
                               send / read body (no database work; progress heartbeats)
                               finish_*()  ───────────────────────► BEGIN; scope FOR UPDATE; UPDATE; COMMIT
                                                                   → FinishOutcome
```

#### 6.12.10 WP6a not operational before WP6b [Approved, D33, decision 139]

* WP6a and WP6b belong to the same implementation track.
* WP6a may, after implementation and tests, **not** be used
  operationally.
* Operational use is allowed only after WP6b is implemented and its
  start-up checks and technical validations (6.11.5, 6.11.8) have
  passed.
* The production-readiness check of decision 93 stays leading.
* **Future implementation requirement:** an explicit, fail-closed
  start-up refusal. The `ll2-import` commands that start or resume a run
  (`initial`, `incremental`, `reconcile`, `retry`) refuse to start with a
  `configuration` error naming the missing conditions as long as the
  WP6b conditions are not met (watchdog active, `L` and `W` configured
  and the budget mechanism active, the margin rule satisfied). In WP6a,
  where these mechanisms do not exist yet, the refusal therefore always
  applies. Tests exercise the importer below that start-up check; there
  is no environment switch that production could set to bypass it
  (Proposal). *Implemented in WP6a:* `run_start_refusal()` in
  `launch_library_2/commands.py`, applied by `cli.py` after the
  configuration check for every run command; `status` is not refused;
  test SU-1. (Recorded first as "Not implemented now", kept as history.)
* Separate from it, and part of WP6a, is the paging start-up check of
  decision 149 (9.3.1 (7)).

#### 6.12.11 Policy hooks cannot produce `interrupted` [Decided, D34, decision 145; extends decision 129]

* `HookResult` does not accept the category `interrupted`. A hook can
  therefore not produce `not_sent` with `interrupted`, or any other
  combination with it; only the central recovery code
  (`requests/recovery.py`) writes `interrupted`.
* The validation happens when the hook result is constructed, before
  the gate writes anything: it uses the existing validation convention
  of `HookResult` (D29, decision 112; an invalid result raises at
  construction). The gate transaction is rolled back without a write
  (the register treats it as a defect of the hook and stays usable,
  decision 115); the importer ends the run with `internal_error`; the
  `planned` row is later recovered by the backstop.
* *Fact (2026-12-23):* before D34 `HookResult` accepted every request
  error category and `_write_refusal` wrote the hook's category
  unchecked; this was the only ordinary register path that could write
  `interrupted`. The other paths cannot: `plan` writes no category, the
  fixed gate refusals use `internal_error` or `rate_limit`,
  `finish_unknown` uses `unknown_error`, and `mark_not_sent`,
  `finish_completed` and `finish_transport_error` refuse `interrupted`
  (decision 129).

#### 6.12.12 Tests for 6.12 [Proposal; none written or run]

Common setup: scope S without windows, sources X and Y in S, run R
`running` with a fresh heartbeat, a register of R with a small `L`
(2 s), the step hooks of 6.12.3, waits proven with
`wait_until_lock_waiter` (`tests/request_register_support.py`), a spy
transport where a client takes part.

| ID | Proves |
| --- | --- |
| CG-1 | completion: gate paused after its scope lock or guard paused at `completion:after_check`; the later gate refuses (`not_sent`, `internal_error`, `import_run_not_running`); spy zero |
| CG-1n | negative control: a raw-SQL completion without L-scope lets the gate commit `sending` |
| CG-1b-i, CG-1b-ii | a row planned before / after the check: `open_requests_at_completion` respectively the accepted window of 6.12.1 |
| CG-2, CG-3, CG-4 | gate commits `sending` before the guard → run `failed`; finalisation versus guard in both orders; two guards of one run |
| CG-5a/b, CG-6 | guard versus `fail-stale` in both orders; guard, gate of source Y and recovery together without `40P01` |
| CG-7 | completion lock timeout: `55P03`, nothing written, run `running`, no failure transition, exit 1 and the message of 6.12.5 |
| CG-8 | lock modes of the guard (`FOR UPDATE` on the scope, `FOR NO KEY UPDATE` on the run) |
| CG-9 | sealing: `plan` after the seal is refused in-process |
| TT-1 | gate wins the scope lock (paused at `gate:after_update`); the failure transition waits; after the gate commits `sending`, the run becomes `failed` with the original category; the row is later `unknown` through the backstop |
| TT-1n | negative control: a run-only failure (raw SQL) does not wait and the gate commits `sending` after `failed` |
| TT-2 | the failure transition wins (paused at `failure:before_commit`); the gate waits, then refuses with `import_run_not_running`; spy zero |
| TT-3 | completion versus failure of the same run: one terminal transition, the other writes nothing and reports according to decision 81 |
| TT-4a/b | failure transition versus `fail-stale` in both orders: no deadlock; `failed` with the original category, respectively `interrupted` with a decision 81 report |
| TT-5 | failure-transition lock timeout: `55P03`, full rollback, run `running`, no second transaction or attempt, original error primary, separate message, exit non-zero |
| TT-6 | two sources of one scope: completion of X, failure of Y, a gate and recovery together; no `40P01` |
| TT-7 | the failure transition keeps the original category and safe summary |
| TT-8 | `pending → failed` stays allowed for a pending run (limited exception) |
| TT-9 | architecture test (mandatory): no production call of `complete_import_run` or `fail_import_run` outside the terminal transition guard |
| N3-1 | normal finish → `FINISHED` (all four methods) |
| N3-2 | finish after recovery → `ALREADY_RECOVERED`, row unchanged, warning logged, register usable |
| N3-3 | unexpected zero-row → `RequestRegisterInvariantError` (RG-11 kept) |
| N3-4 | database error → exception, register unreliable |
| N3-5 | uncertain commit → `RequestRegisterUnavailable`, register unreliable |
| N3-6 | RG-10 and RG-11 unchanged and passing |
| HK-1 | `HookResult` with `interrupted` is refused at construction; in a gate: no write, row stays `planned`, register usable, run `internal_error` |
| HY-1, HY-2 | control A passes; control A fails: no row, `internal_error`, spy zero |
| HY-3, HY-4 | control B passes; control B fails: `transport_error`, `possibly_delivered = false`, `internal_error`, `transport_not_started`, not counted, spy zero |
| HY-5 | no open transaction during HTTP (spy transport checks `in_transaction()` of both sessions) |
| HY-6 | heartbeat before every attempt, including a network retry, a 5xx retry and the attempt after a 429 wait |
| HY-7 | a lazy load after the heartbeat is caught by control B |
| HY-8 | a heartbeat failure stops the attempt before `plan` |
| N4-1 | a `ServiceConflictError` or lock timeout in the failure transition keeps the original error and reports an uncertain or incomplete transition |
| SU-1 | the WP6b start-up refusal of 6.12.10 for `initial`, `incremental`, `reconcile` and `retry`; `status` is not refused |
| AL-1 … AL-13 | the LL2 policy of 9.3.1: each of the seven types with required, optional and forbidden keys; UUID normalisation in the parser and canonical-only builder; `offset` 0, 20,000 and 20,001; the paging start-up check; builder round trip; stored parameters equal to sent parameters (spy); a `next` URL never followed literally; a deviating next-page `limit` fail-closed |

---

## 7. Recovery and `fail-stale`

### 7.1 Stale-run recovery [Approved, decisions 61, 68, 70; flow, reporting and errors Approved, D32, decisions 122–129; Proposal: code]

`ingestion fail-stale` is restructured so that each stale run is
handled in its own transaction. *The sketch and the bullets directly
below are the original design, kept as history; where they differ, the
"Flow after D32" at the end of this subsection, 7.2 and 7.3 apply
(D32, decisions 122–129).*

```text
stale_after = get_settings().ingestion_stale_after_minutes              -- decision 67
candidates = SELECT ir.id, l.account_scope_id
               FROM import_runs ir
               JOIN external_data_source_account_scopes l
                 ON l.external_data_source_id = ir.external_data_source_id
              WHERE ir.status = 'running'
                AND (ir.heartbeat_at IS NULL                              -- decision 68
                     OR ir.heartbeat_at < clock_timestamp() - :stale_after)  -- decision 69
              ORDER BY ir.id                                              -- no lock
for each (run_id, scope_id):
    BEGIN
      SELECT ... FROM external_api_account_scopes WHERE id = :scope_id FOR UPDATE
      -- source row: not locked in 3.5.3 (no step needs it); if a later step
      -- needs it, it is locked here, between scope and run (decision 70)
      SELECT ... FROM import_runs WHERE id = :run_id
             FOR NO KEY UPDATE SKIP LOCKED                                -- decision 70
      now := clock_timestamp()                                            -- after the locks
      if no row (locked by a live writer), or status <> 'running',
         or NOT stale_run_predicate(now, stale_after): ROLLBACK; continue
      UPDATE external_api_requests
         SET status = 'not_sent', finished_at = clock_timestamp(),
             error_category = 'interrupted', error_summary = :summary
       WHERE import_run_id = :run_id AND status = 'planned'
      UPDATE external_api_requests
         SET status = 'unknown', finished_at = clock_timestamp(),
             error_category = 'interrupted', error_summary = :summary
       WHERE import_run_id = :run_id AND status = 'sending'
      _mark_failed(run, 'interrupted', <existing summary>)               -- unchanged text
    COMMIT
```

* The candidate query is only a pre-selection; the decision is the
  re-check under the locks with a fresh `clock_timestamp()` (decisions
  69, 70). `_mark_failed` sets `completed_at` from the same `now`
  (consistent with O-26 as proposed).
* The service keeps "caller owns the transaction": a new method
  `ImportRunService.fail_stale_import_run(run_id, scope_id, stale_after,
  now)` does one run and flushes; the command loops and commits per
  run. The existing `fail_stale_import_runs` is replaced (its callers:
  `fail_stale_command` and tests). *D32 (decision 122):*
  `find_stale_import_runs` is **kept** as a read-only diagnostic and
  uses the same shared query builder as the candidate query.
* Output of the command: unchanged text plus the threshold used and the
  number of recovered request rows. *Superseded by decision 125 (7.3).*
* CLI: `python -m app.cli ingestion fail-stale` (no options). The module
  docstring example in `cli.py` is updated.
* Every per-run transaction of the loop (and every per-scope transaction
  of the backstop, 7.2) starts with the transaction-local lock timeout
  from `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, set with
  `set_config('lock_timeout', :lock_timeout_ms, true)` as in 5.1 and
  6.11.2 [Approved, D28, decision 97];
  on a timeout that run or scope is rolled back and skipped, as in the
  table of 6.11.2. *Refined by decision 124: the whole scope is skipped
  for the rest of the invocation, also in the backstop.*

**Flow after D32** [Approved, D32, decisions 122, 124, 126, 128;
Proposal: code; WP5, not implemented]:

```text
T = get_settings().ingestion_stale_after_minutes                         -- decision 67
L = get_settings().ingestion_register_lock_timeout_seconds               -- decision 97
timed_out_scopes = {}                                                    -- decision 124, one set per invocation

-- (a) candidates: one shared query builder, also used by find_stale_import_runs (decision 122)
candidates = SELECT ir.id, l.account_scope_id
               FROM import_runs ir
               LEFT JOIN external_data_source_account_scopes l          -- decision 128: never an INNER JOIN
                      ON l.external_data_source_id = ir.external_data_source_id
              WHERE ir.status = 'running'
                AND stale_run_predicate(clock_timestamp(), T)            -- no coalesce(heartbeat_at, started_at)
              ORDER BY ir.id                                             -- no lock

for each (run_id, scope_id) in candidates:
    if scope_id IS NULL:                                                 -- decision 128
        report integrity finding (run_id, 'missing_account_scope_link'); continue
    if scope_id in timed_out_scopes:                                     -- decision 124
        report skipped (scope lock timeout) (run_id); continue
    BEGIN                                                                -- one transaction per candidate
      SELECT set_config('lock_timeout', :L_ms, true)                     -- (1)
      SELECT ... FROM external_api_account_scopes WHERE id = :scope_id FOR UPDATE      -- (2)
      SELECT ... FROM import_runs WHERE id = :run_id
             FOR NO KEY UPDATE SKIP LOCKED                               -- (3), refreshed from the locked row (4)
      no row  → ROLLBACK; report skipped (locked) (run_id); continue
      now := clock_timestamp()                                           -- (5) after both locks
      status <> 'running' → ROLLBACK; count not running; continue        -- (6)
      SELECT stale_run_predicate(:now, T) for the locked row             -- (7) in SQL, the gate's expression
      false → ROLLBACK; count no longer stale; continue
      UPDATE external_api_requests SET status = 'not_sent', finished_at = clock_timestamp(),
             error_category = 'interrupted',
             error_summary = 'Recovered by fail-stale: import run {run_id} was stale'
       WHERE import_run_id = :run_id AND status = 'planned'              -- (8)
      UPDATE external_api_requests SET status = 'unknown',  (same columns and summary)
       WHERE import_run_id = :run_id AND status = 'sending'
      _mark_failed(run, 'interrupted', <summary of decision 126>, current = now)  -- (9), (10)
    COMMIT                                                               -- (11)
    on 55P03: ROLLBACK; timed_out_scopes += scope_id; report; continue   -- decisions 123, 124
    on any other error or a failed COMMIT: stop the command (7.3)        -- decision 123
```

* **Lock order** (decision 61): account scope → (source: not locked in
  3.5.3) → run → the request rows of that run. Request rows that are
  `planned` or `sending` are only ever locked by holders of L-scope
  (6.3), so the only lock recovery can wait for is L-scope; the run is
  requested with `SKIP LOCKED` and never waited for.
* **Refresh** (4): the run row is read with the values of the locked
  row (`populate_existing` as in `_lock_import_run`, or a Core read
  after the lock), never from an earlier identity-map state.
* **Stale re-check** (7): evaluated in SQL with `stale_run_predicate`
  (`liveness.py`), the same expression the gate uses, with the `now` of
  step (5); a missing heartbeat is stale, the comparison is strict
  (6.5). No Python re-implementation and no `started_at` fallback.
* **Run timestamps** (10): `completed_at = max(now, started_at,
  heartbeat_at)` (the existing monotone rule of `_completion_time`,
  decision 78), from the same `now`; `_mark_failed` gets an optional
  `current` argument for it [Proposal: signature].
* **Summaries** [Approved, D32, decision 126]: the run gets
  `No heartbeat since {heartbeat_at} (stale after N s); the process was
  presumably interrupted` when a heartbeat exists, and `No heartbeat
  recorded (stale after N s); the process was presumably interrupted`
  when `heartbeat_at` is `NULL`; no other timestamp is used as a
  fallback. Request rows of the stale path get `Recovered by fail-stale:
  import run {id} was stale`.
* **Code placement** [Proposal]: `ImportRunService.fail_stale_import_run`
  does the run part (3)–(10) and returns its outcome;
  `app/ingestion/requests/recovery.py` takes the scope lock, writes the
  request rows (the only writer of `interrupted`, decision 129), runs the
  backstop and owns the step hooks; the command owns the transactions.
  *As implemented in WP5 (WP5 final review, 2026-12-22):* the run part is
  split over three `ImportRunService` methods that only handle the run
  row and flush: `lock_import_run_skip_locked(run_id)` (steps (3), (4):
  `FOR NO KEY UPDATE SKIP LOCKED` with `populate_existing`; `None` when a
  live writer holds the lock), `stale_recheck(run, stale_after)` (steps
  (5)–(7): `now := clock_timestamp()` after both locks, status check,
  `stale_run_predicate` in SQL on the locked row) and
  `fail_stale_import_run(run, stale_after, now)` (steps (9), (10): the
  summaries of decision 126, `_mark_failed(..., current=now)`).
  `StaleRunRecovery` in `requests/recovery.py` owns the transactions and
  the coordination of one invocation: the candidate query, the lock
  timeout, the scope lock, the request updates (step (8)), commit or
  rollback per candidate and per backstop scope, `timed_out_scopes`, the
  three transaction states and the step hooks. `fail_stale_command` only
  formats the report and maps it to the exit code.
* **Interactions** (checked in the D32 review; to be proven by the tests
  of 6.6, 6.11.7 and 12.3): the gate and recovery are serialised by
  L-scope (PG-L21a … c); `plan`, including a retry that holds L-prev
  (D31), never waits for recovery's L-run (PG-L20), and recovery never
  locks a final row, so it never waits for L-prev; recovery never
  creates a retry (decision 61), and a recovered row can only be retried
  with `administrator` (R5, 5.4.1); a heartbeat committed before the
  locks makes the run "no longer stale" (PG-K8), a heartbeat during
  recovery waits for L-run and is refused afterwards (PG-K9); two
  invocations are serialised per scope and the second counts the run as
  "not running" (PG-L11).

### 7.2 Recovery backstop [Approved, decision 62; placement, scope timeout and reporting Approved, D32, decisions 124, 125, 127; Proposal: code]

Runs after the stale-run loop, in the same command:

```text
scopes = SELECT DISTINCT r.account_scope_id
           FROM external_api_requests r JOIN import_runs ir ON ir.id = r.import_run_id
          WHERE r.status IN ('planned','sending')
            AND ir.status IN ('completed','completed_with_warnings','failed')
for each scope_id:
    BEGIN
      SELECT ... FROM external_api_account_scopes WHERE id = :scope_id FOR UPDATE
      UPDATE external_api_requests r
         SET status = CASE r.status WHEN 'planned' THEN 'not_sent' ELSE 'unknown' END,
             finished_at = clock_timestamp(),
             error_category = 'interrupted',
             error_summary = 'Recovered by the backstop: import run ' || r.import_run_id
                             || ' had already ended'
        FROM import_runs ir
       WHERE ir.id = r.import_run_id
         AND r.account_scope_id = :scope_id
         AND r.status IN ('planned','sending')
         AND ir.status IN ('completed','completed_with_warnings','failed')
      RETURNING r.id
    COMMIT
```

* Final rows are untouched (the `WHERE` names only open statuses; the
  guard trigger would refuse anyway).
* No run lock is needed: finished runs are immutable
  (`import_runs_guard_update`).
* Audit: nothing is deleted; the recovery is visible from the final
  status, `finished_at`, `error_category = 'interrupted'` and the
  summary. The command prints the recovered ids. *Superseded by
  decision 125: counts `not_sent` and `unknown` and the run ids, no
  request ids (7.3).*
* Whether the backstop also has its own command (for example
  `ingestion recover-requests`) is an implementation choice; proposal:
  part of `ingestion fail-stale` only. *Decided by D32 (decision 127):
  part of `ingestion fail-stale` only; no separate command.*

**Backstop after D32** [Approved, D32, decisions 124, 125, 127; WP5,
not implemented]:

* **Order** (decision 127): (1) the stale-run loop of 7.1; (2) the
  backstop; (3) reporting and the exit code (7.3). The backstop is not
  run after a stop of the command (decision 123).
* **Scope source**: the backstop takes the scope from
  `external_api_requests.account_scope_id` of the open rows themselves,
  not from the source link (decision 128); a missing link does not hide
  a backstop case.
* **Scope timeout** (decision 124): a scope already in
  `timed_out_scopes` (from the stale-run loop) is skipped and reported
  once as a skipped backstop scope; a lock timeout that first occurs in
  the backstop rolls back that scope's transaction, adds the scope to
  `timed_out_scopes` and is reported once. Rows of a skipped scope are
  not counted as recovered or as skipped individually, so no count is
  doubled.
* **Snapshot**: the scope lock is a separate statement before the
  `UPDATE ... FROM import_runs`, so the `UPDATE` reads the run status
  committed at that moment [Proposal: to be confirmed by PG-C3/PG-G1b].
* **Summary** (decision 126): `Recovered by the backstop: import run
  {id} had already ended`. `RETURNING r.import_run_id, r.status` gives
  the counts per new status and the run ids for the report.
* **Separate section** in the output (decision 125, 7.3), distinct from
  the per-run recovery of 7.1: the stale-run loop recovers the run
  **and** its rows; the backstop only closes open rows of runs that had
  already ended and never changes a run.

### 7.3 Double recovery, crashes, several workers

* **Idempotent**: every update filters on the open status and is
  re-checked under the scope lock; running the command twice changes
  nothing the second time.
* **Crash during recovery**: the transaction of the current run or
  scope is rolled back; earlier runs are committed; rerunning continues.
* **Several workers**: serialised per scope by L-scope; runs locked by
  another worker are skipped (`SKIP LOCKED`); the run status and
  staleness are re-checked after the locks, so the second worker finds
  the run already `failed` and its requests already final, and changes
  nothing; one scope per transaction prevents deadlocks (PG-L11,
  PG-L12). Whether PostgreSQL behaves exactly like this is still to be
  proven by those tests.
* **Never retried**: recovered `unknown` rows keep counting; nothing is
  resent [Approved, decision 61].

**Error handling, reporting and exit codes** [Approved, D32, decisions
123, 125; Proposal: exact wording of the output; WP5, not implemented]:

* **Three states per transaction** (decision 123). Every per-run and
  per-scope transaction ends in exactly one of: **committed** (the
  `COMMIT` returned without an error), **outcome uncertain** (the
  `COMMIT` itself failed or its result is unknown: the change may or may
  not be stored) or **not executed** (rolled back before the commit, or
  never started). The report never states that an uncertain transaction
  failed or succeeded; it names the run or scope as "outcome uncertain"
  and advises the operator to run `ingestion fail-stale` again. A rerun
  is safe: the run is then `failed` and, in a sequential rerun, no longer
  selected as a candidate (the candidate query selects only `running`
  runs), or it is still `running` and stale and is recovered; only an
  invocation that selected the run concurrently, before the commit,
  reports it as "not running" (PG-L11). Every update filters on the open
  status (idempotent). *Corrected after the WP5 final review
  (2026-12-22); the earlier text said the rerun counts the run as "not
  running".*
* **Lock timeout** (`55P03`): rollback of that transaction (not
  executed), the scope enters `timed_out_scopes` (decision 124), the
  command continues with the other scopes.
* **Stop**: any other database error, an uncertain commit or an
  unexpected exception stops the command at once: the backstop is not
  run, and the report lists the runs and backstop scopes that are
  **committed**, the one transaction whose outcome is **uncertain** (if
  any) and the candidates and scopes **not processed**.
* **Safe messages**: only the exception type, the run or scope id and
  fixed texts; no traceback, SQL text, parameters, credentials or the
  original exception message (consistent with decision 120).
* **Exit codes**: `0` completed, also when runs were skipped because a
  live writer held their lock; `4` incomplete because of a lock timeout;
  `1` stopped, or an integrity finding (decision 128). Precedence
  `1` > `4` > `0`. Checked on 2026-12-22 against the existing CLI: `0`
  and `1` (all commands), `2` (argparse) and `3` (`EXIT_STUCK`,
  `ll2-import status`, stuck checkpoint) are in use; `4` was free.
* **Reporting** (decision 125), in two sections ("Stale runs" and
  "Backstop (ended runs)"), after the threshold line that exists today:
  counts of recovered, skipped (locked), no longer stale, not running,
  skipped (scope lock timeout) and integrity findings; run ids for
  recovered, locked, timed-out and integrity cases; recovered request
  rows as counts `not_sent` and `unknown` per run and for the backstop;
  no request ids; id lists capped at a fixed limit, as the existing
  `STATUS_RUN_LIMIT` of the status command [Proposal: the value].
  Example [illustration]:

  ```text
  Stale threshold: 30 min (INGESTION_STALE_AFTER_MINUTES)
  Stale runs: recovered 2, skipped (locked) 1, no longer stale 0, not running 1,
              skipped (scope lock timeout) 0, integrity findings 0
    #41 (launch_library_2): failed (interrupted); requests not_sent=1 unknown=1
    #57 (launch_library_2_dev): failed (interrupted); requests not_sent=0 unknown=0
    locked: #63
  Backstop (ended runs): requests not_sent=0 unknown=1 in 1 scope; runs #38
  ```

---

## 8. Authentication and audit events

### 8.1 Rules [Approved, D4, §8.1, decision 63]

Event types `auth_success`, `auth_failure_confirmed`,
`auth_failure_unknown`, `auth_block_activated`, `auth_block_cleared`;
append-only; administrator actor = existing `users.id` and a reason;
block status and series derived from the events; a confirmed failure
blocks immediately; the second consecutive unclear outcome blocks; a
transport error neither counts nor resets; only an explicit unblock
with a reason lifts a block.

### 8.2 Derivation [Proposal: SQL]

Event ids are assigned while L-scope is held (all auth writes take it),
so id order equals commit order per scope.

```sql
-- blocked?
SELECT coalesce(max(id) FILTER (WHERE event_type = 'auth_block_activated'), 0)
     > coalesce(max(id) FILTER (WHERE event_type = 'auth_block_cleared'), 0)
  FROM external_api_auth_events WHERE external_data_source_id = :source_id;

-- length of the series of unclear outcomes
SELECT count(*) FROM external_api_auth_events
 WHERE external_data_source_id = :source_id
   AND event_type = 'auth_failure_unknown'
   AND id > coalesce((SELECT max(id) FROM external_api_auth_events
                       WHERE external_data_source_id = :source_id
                         AND event_type IN ('auth_success','auth_block_activated',
                                            'auth_block_cleared')), 0);
```

### 8.3 Transactions and locks

* **Login gate** (Space-Track policy `extra_refusal`), inside the gate
  transaction under L-scope: refuse `login` when blocked, or when the
  run already has a `login` row in any status (one login per run).
  Category `authentication`, row → `not_sent`.
* **Finalising `whoami` or `login`**, one transaction under L-scope:
  finalise the request row; classify (section 8.1 of the design
  document); insert `auth_success`, `auth_failure_confirmed` or
  `auth_failure_unknown` (system actor, run and request set); for a
  confirmed failure, or when the derived series reaches 2 including
  the new event, insert `auth_block_activated` referencing the same
  request; commit. Then the run is failed (`authentication`) in the
  importer session. A transport error writes only the request row.
* **Why two workers cannot derive a wrong status**: reading the block
  status and series and writing new events happen only under L-scope,
  which serialises every gate and every finalisation of the scope. A
  login can only pass a gate after all earlier auth finalisations of
  the scope have committed (PG-A5).
* **Unblock** [Approved rules, decision 75; syntax Proposal]:

  ```text
  python -m app.cli spacetrack-auth-unblock --admin-email <email> --reason <text>
  ```

  * `--admin-email` (required): identifies the actor as the existing
    user commands do (`get_user_by_email`, normalised email). Refused
    when no user exists, when the user's role is not `admin`, or
    [Approved, decision 85] when the user is not active. No new user, role or
    permission structure.
  * `--reason` (required): trimmed, must not be empty, at most 1,000
    characters, stored after `redact_sensitive_text`.
  * No `--source` option in 3.5.3: the only Space-Track source key is
    `spacetrack` [Proposal].
  * **One atomic transaction** [Approved, decision 88; SQL Proposal].
    Checking the actor and registering the event happen in the same
    transaction, with the actor's row locked, so the administrator
    cannot be deactivated or lose the role between the check and the
    event:

    ```sql
    BEGIN;
    SELECT set_config('lock_timeout', :lock_timeout_ms, true);  -- INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS, default 10 s, in ms, transaction-local (D28, decision 97; 6.11.2)
    SELECT id FROM external_api_account_scopes
     WHERE id = :scope_id FOR UPDATE;                                 -- 1. L-scope
    SELECT id, role, is_active FROM users
     WHERE email = :normalised_email FOR SHARE;                       -- 2. S-user
    -- 3. refuse (ROLLBACK) when no row, role <> 'admin' or NOT is_active
    -- 4. derive the block status (section 8.2); refuse when not blocked
    INSERT INTO external_api_auth_events (... 'auth_block_cleared',
           'administrator_unblock', :reason, 'administrator', :user_id ...);
    COMMIT;                                                           -- 5. releases both locks
    ```

    * `FOR SHARE` conflicts with every `UPDATE` of that row (an
      `UPDATE` takes `FOR NO KEY UPDATE` or `FOR UPDATE`), so a
      concurrent deactivation or role change waits until the unblock
      commits; an `UPDATE` committed before the lock is seen, because
      under `READ COMMITTED` a locking read returns the newest committed
      version after any wait. The event therefore always records an
      actor who was an active administrator when the event was
      committed. `FOR SHARE` does not block other readers or other
      `FOR SHARE`/`FOR KEY SHARE` lockers (for example the FK check of
      the event insert).
    * Repository facts the design relies on: `users` has `role`
      (`ck_users_role`, only `admin` today) and `is_active`
      (`backend/app/models/user.py`); the existing user commands look
      users up by normalised email (`get_user_by_email`); no row lock on
      `users` is used anywhere today; login updates `last_login_at`
      (`backend/app/auth/router.py`), so a login of the same
      administrator during the unblock waits a few milliseconds for it.
      There is **no** code path today that changes `is_active` or
      `role` (only direct SQL or a future command); the lock protects
      against those as well. No new field, role or authorization model
      is introduced.
    * Lock order: account scope first, then the user row, consistent
      with the global order (account scope → source → `ImportRun`,
      decision 61; the user row is not part of that chain and is only
      locked here). Holding the scope lock while waiting for the user
      row can delay gates of the `spacetrack` scope by at most the
      duration of a concurrent `users` transaction; the lock timeout
      bounds it and refuses the unblock instead (repeatable).
    * The `actor_user_id` foreign key (`ON DELETE RESTRICT`) keeps the
      actor resolvable afterwards; users have no delete path.
  * Prints the event id, the actor's user id and "block cleared"; never
    the reason's redacted parts, credentials or the `whoami` identity.
    Exit codes follow the existing CLI conventions (0 success, non-zero
    refusal with a message).
  * Never updates or deletes an event; the earlier
    `auth_block_activated` and failure events stay, and the block
    history remains derivable. Starts no run and no login.

---

## 9. LL2 integration

### 9.1 Principle [Approved, D10, decisions 57, 58]

Registration only; retry limits, backoff, 429 waits, heartbeats, the
per-run budget, checkpoints, findings and run outcomes stay. No LL2
windows. `/api-throttle/` registered, not budgeted.

### 9.2 Wiring [Proposal]

* `LL2Client.__init__` gets a required keyword argument
  `register: LL2RequestRegistrar` (a small protocol: `plan`, `gate`,
  `finish_completed`, `finish_transport_error`, `finish_unknown`). Production code always
  passes the real register; unit tests pass an in-memory fake (tests
  only).
* `ClientFactory` becomes `Callable[[Callable[[], None],
  LL2RequestRegistrar], LL2Client]`; `LL2Importer._execute` creates a
  `RequestRegister(self.session_factory, source_id, run_id,
  LL2RequestPolicy())` and passes it. Test factories (`ll2_fake.client`)
  change their signature accordingly (setup only).
* `list_launches(params, *, request_type)` and `follow_next(url,
  original_params)` (type `launch_next_page`) carry the type; the
  importer passes it at each call site.
* [Approved, D33, decisions 131, 138] Before the completion the importer
  seals the client and the register (6.12.2); before every attempt the
  client runs the committed `before_attempt` heartbeat and checks that
  the importer's session is outside a transaction (6.12.9). Every
  request is built by one parameter builder (D34, decision 147; 9.3.1).

### 9.3 Types, call sites and parameter allowlist [Approved, decision 57; mapping Proposal]

*Open point O-45 (WP6; added 2026-12-22):* the mapping below is a
[Proposal], not a definitively approved decision. *Update 2026-12-23:*
the final mapping, the UUID rules and one parameter builder are worked
out in 9.3.1; *update D34:* decided (decisions 147–150), the table below
stays the provisional WP4 mapping until WP6a implements 9.3.1. WP4 implements it
provisionally in `LL2RequestPolicy`; WP6 must review and record it
explicitly before the LL2 importer integration relies on it (section 13).

| Type | Class | Call site | Stored parameters (allowlist) |
| --- | --- | --- | --- |
| `launch_window_list` | `ll2_api` | `_walk` → `_fetch`; `_paged_pass` re-fetch of a tie window; reconciliation scope pass (`label="scope"`, no window keys; a listing operation, decision 84) | `mode`, `limit`, `net__gte`, `net__lte`, `include_suborbital`, `last_updated__gte`, `last_updated__lte` (the last two absent for the scope pass) |
| `launch_count` | `ll2_api` | `_count` | `mode`, `limit`, `net__gte`, `net__lte`, `include_suborbital`, `last_updated__gte`, `last_updated__lte` |
| `launch_next_page` | `ll2_api` | `follow_next` | `limit`, `offset` (parsed from the validated URL with `parse_qsl`), plus the original filter keys and values |
| `launch_id_lookup` | `ll2_api` | `_lookup_batch` first `_fetch` | `mode`, `limit`, `ids` (JSON array of the public launch UUIDs) |
| `launch_scope_check` | `ll2_api` | `_lookup_batch` scoped `_fetch` | `mode`, `limit`, `net__gte`, `net__lte`, `include_suborbital`, `ids` |
| `launch_detail` | `ll2_api` | `get_launch` | `launch_id`, `mode` |
| `throttle_status` | `ll2_throttle_status` | `throttle_status` | none (`{}`) |

Value rules: `mode` ∈ {`list`, `detailed`}; `limit`, `offset` decimal
digits; datetimes in the `format_api_datetime` format;
`include_suborbital` ∈ {`true`, `false`}; ids and `launch_id` UUID
format, at most 50 ids (`LOOKUP_BATCH_SIZE`). The comma-joined `id`
query value is stored as a JSON array, not as text.

Types follow the HTTP operation, not the run kind [Approved, decision
84]: a reconciliation run uses `launch_window_list`/`launch_next_page`
for its listings, `launch_count` for counts, `launch_id_lookup`,
`launch_detail` and `launch_scope_check` in its lookup batches. There
is no reconciliation type; the run kind is visible through the run.

#### 9.3.1 LL2 request policy: allowlist, builder, UUIDs and paging bounds (O-45) [Decided, D34, decisions 147–150; implementation WP6a]

**Status.** Decided by the owner in the D34 decision round (2026-12-23),
after the read-only WP6 audit that verified the earlier proposal against
the LL2 client, parser, fixtures and tests. Decision 57 (classes, types,
the principle of an allowlist, public launch UUIDs stored) is unchanged.
This replaces the provisional WP4 mapping of 9.3 once WP6a implements
it. One point is **not** an established fact and stays an external
verification requirement: that LL2 keeps the requested `limit` in every
real `next` URL (decision 150, (6)).

*Facts (read-only, 2026-12-23):* `LL2_REQUEST_TYPES` in
`requests/policy.py` lists the allowed keys per type, without required
keys or combination rules; `limit` and `offset` accept any digit string;
ids must be lowercase hyphenated UUIDs. `split_launch` validates every
launch through `LaunchCore` (`id: UUID`) and uses `str(UUID)`, so a
launch id is normalised to the canonical lowercase hyphenated form and
an invalid id makes the launch a failed record (`LaunchParseError`);
`_identifier` only supplies the raw id for that failure and for the
tie-pass key `_raw_key` (lowercased). `test_launch_core_is_tolerant`
asserts the normalisation of an uppercase id. Failed records create no
`ExternalRecord`, so every stored launch `external_id`, and therefore
every lookup candidate, comes from `str(UUID)` (inference; a read-only
check of the stored data is left to the operator). The client sends
`id` (comma-joined) where the policy stores `ids`, sends the launch id
as a path segment where the policy stores `launch_id`, and follows a
validated `next` URL as a whole URL. The API key travels only in the
`Authorization: Token …` header. `validate_next_url` refuses another
host, scheme, path, port, credentials, fragment, repeated keys, changed
or missing filters and non-digit `limit`/`offset`, but accepts a changed
`limit`. `follow_next` is used only in the paged pass of an
unsplittable (tie) window. There is no `max_pages` setting;
`_count_request` counts every attempt, retries included, against
`LL2_MAX_REQUESTS_PER_RUN` (default 200, configurable without an upper
bound); `LL2_PAGE_SIZE` is at most 100. `throttle_status` sends one
`GET /api-throttle/` without a retry and does not count.

**(1) Classes and types** [Decided, D34, decision 147; decision 57
unchanged]: class `ll2_api` for `launch_window_list`, `launch_count`,
`launch_next_page`, `launch_id_lookup`, `launch_scope_check` and
`launch_detail`; class `ll2_throttle_status` for `throttle_status`. No
other type, no other class. The allowlist is closed and explicit: every
key not listed below is refused.

**(2) Parameters per type** [Decided, D34, decision 147]. All values are
strings in the stored JSON object, except `ids` (a JSON array of
strings). "Fixed" means exactly that value.

| Type | Required | Optional | Combination rules | Sent to LL2 (derived from the stored parameters) |
| --- | --- | --- | --- | --- |
| `launch_window_list` | `mode` (fixed `detailed`), `limit`, `net__gte`, `include_suborbital` | `net__lte`; `last_updated__gte` with `last_updated__lte` | the two `last_updated` keys both or neither (window pass: both; reconciliation scope pass: neither) | `GET /launches/` with exactly these keys and values |
| `launch_count` | `mode` (fixed `list`), `limit` (fixed `1`), `net__gte`, `include_suborbital` | `net__lte`; `last_updated__gte`; `last_updated__lte` | `last_updated__lte` only together with `last_updated__gte`; `last_updated__gte` alone is allowed (the "after" count of the completeness check) | `GET /launches/` with exactly these keys and values |
| `launch_next_page` | `limit`, `offset`, and every key of the original `launch_window_list` request with the same value | none | `limit` equal to the original `limit` ((6)); no key beyond the original keys plus `offset` | `GET /launches/` rebuilt from the stored parameters, **never** the received `next` URL |
| `launch_id_lookup` | `mode` (fixed `detailed`), `limit`, `ids` | none | `limit` equals the number of ids | `GET /launches/` with `id` = the ids joined with `,` in stored order, `mode`, `limit` |
| `launch_scope_check` | `mode` (fixed `list`), `limit`, `ids`, `net__gte`, `include_suborbital` | `net__lte` | `limit` equals the number of ids; no `last_updated` keys | `GET /launches/` with `id` joined as above, plus the other keys |
| `launch_detail` | `launch_id`, `mode` (fixed `detailed`) | none | — | `GET /launches/{launch_id}/` with `mode` |
| `throttle_status` | none | none | empty object | `GET /api-throttle/` without query |

Retry behaviour is unchanged (decision 58): `MAX_ATTEMPTS` = 3 for
network errors and retryable 5xx, two attempts for HTTP 500, waits after
429; every attempt is a new row with the **same** stored parameters and
the retry reference of D31.

**(3) Value rules** [Decided, D34, decisions 147, 149]:

| Key | Rule |
| --- | --- |
| `limit` | canonical decimal integer (no sign, no leading zero), 1 ≤ `limit` ≤ 100 (`MAX_PAGE_SIZE`); fixed values per type as above |
| `offset` | canonical non-negative decimal integer (`0` or no leading zero), 0 ≤ `offset` ≤ **20,000** |
| `net__gte`, `net__lte`, `last_updated__gte`, `last_updated__lte` | the existing `format_api_datetime` format (`YYYY-MM-DDTHH:MM:SSZ`, a valid date) |
| `include_suborbital` | `true` or `false` |
| `mode` | fixed per type (table (2)) |
| `ids` | JSON array of 1 to 50 (`LOOKUP_BATCH_SIZE`) canonical UUIDs (5), without duplicates, order kept |
| `launch_id` | one canonical UUID |

A value outside these rules is refused fail-closed
(`RequestParameterInvalid`, run `internal_error`, decisions 114, 118).

**(4) Refused and never stored** [Decided, D34, decision 147; the
sensitive-value detection of the register, decision 114, unchanged]:

* unknown keys (for example `search`, `ordering`, `format`, `offset` on a
  type other than `launch_next_page`) → `RequestParameterNotAllowed`;
  a missing required key, a broken combination rule or an invalid value
  → `RequestParameterInvalid`; both classified `internal_error`, never a
  record failure;
* credentials and API keys: never a parameter; the key travels only in
  the `Authorization` header, which is never stored;
* full URLs: never stored and never followed literally ((6));
* request bodies, headers and cookies: not stored; LL2 requests are
  `GET` without a body;
* `retry_of_request_id` and `retry_reason` are register columns (5.4,
  D31), not parameters, and are never sent to LL2; no request-id header
  or query parameter is sent.

**(5) UUID rules** [Decided, D34, decision 148]:

* The existing behaviour is kept: `LaunchCore.id` is parsed as a UUID
  and normalised to the canonical lowercase hyphenated form (36
  characters, `0-9a-f`, 8-4-4-4-12). Normalisation never merges two
  different external identities (one 128-bit value, one string).
* The builder accepts only canonical UUIDs for `ids` and `launch_id`.
* Invalid identifiers are refused before `RequestRegister.plan`: an
  invalid launch id in a response is a launch parse failure (failed
  record, as today); an id that still reaches the builder in a
  non-canonical or invalid form raises `RequestParameterInvalid` before
  `plan` (no row, no HTTP).
* **Withdrawn:** the earlier proposal of this subsection (2026-12-23,
  D33 round) to refuse uppercase or other valid notations instead of
  normalising them. It rested on the incorrect statement that the
  parser accepts any string as a launch id, and it would have changed
  existing parser behaviour and the existing test.

**(6) One central builder** [Decided, D34, decisions 147, 150]. One
builder derives, from the same validated representation of a request:
(1) the stored request parameters (`ExternalApiRequest.parameters`),
(2) the HTTP path and (3) the HTTP query parameters. It validates before
`RequestRegister.plan`, and the client sends exactly the path and query
of that representation, so what is registered cannot differ from what is
sent. The only differences between stored and sent are fixed and
reversible: `ids` (array) ↔ `id` (comma-joined), and `launch_id` → path
segment. Retries reuse the same validated representation. Round-trip
tests cover both directions (stored → HTTP → stored).

*Next page.* The builder keeps the original validated `limit`. A received
`next` URL is validated (as today) and is **never followed literally**:
its `offset` is taken, checked against (3), and the next page is rebuilt
from the original validated parameters plus that `offset`. A `next` URL
whose `limit` differs from the original `limit` is treated fail-closed
(the attempt is not planned; run `internal_error`). **External
verification requirement:** that LL2 returns the same `limit` in every
real `next` URL is **not** established by the audit (no external call
was made; only the test fake does so). It is recorded as an external
contract point to verify, not as an LL2 fact; until verified, a
deviation stops the run instead of being followed.

**(7) Start-up check for paging** [Decided, D34, decision 149; part of
WP6a]. The LL2 importer refuses to start, fail-closed with a
`configuration` error, unless
`(LL2_MAX_REQUESTS_PER_RUN − 1) × LL2_PAGE_SIZE ≤ 20,000`. Assumptions:
every page costs one counted request; the first page of a pass has no
offset (0); a pass restarts at offset 0; so with the configured budget no
legitimate `next` page can exceed `(LL2_MAX_REQUESTS_PER_RUN − 1) ×
LL2_PAGE_SIZE`; with the defaults (200, 100) that is 19,900. The check
keeps the fixed policy bound consistent with the configured paging; it
is separate from the WP6b start-up refusal of decision 139.

**(8) Code changes implied** (described only; nothing changed):

| File | Change |
| --- | --- |
| `backend/app/ingestion/requests/policy.py` | `LL2_REQUEST_TYPES` with required and optional keys, fixed values per type and combination rules; canonical integers, `limit` ≤ 100, `offset` 0–20,000; duplicate-free `ids` |
| `backend/app/ingestion/sources/launch_library_2/client.py` (and a new builder module) | requests built only by the builder; `follow_next` validates the `next` URL, refuses a deviating `limit` and sends the rebuilt request; `get_launch` builds `launch_detail`; retries reuse the representation |
| `backend/app/ingestion/sources/launch_library_2/parser.py`, `schemas.py` | unchanged (the `LaunchCore` normalisation stays) |
| `backend/app/ingestion/sources/launch_library_2/importer.py` | call sites pass builder values |
| `backend/app/ingestion/sources/launch_library_2/config.py` (or the start-up check) | the paging check of (7) |

### 9.4 Registration points and outcome classification in `_request`

**Classification** [Approved, decisions 71, 72 and 82]. Per attempt
that reached `sending`:

| Observation | Request status | `response_body_status` | `possibly_delivered` | Request `error_category` |
| --- | --- | --- | --- | --- |
| headers received, body read completely | `completed` with `http_status` | `complete` | — | per status (for example `rate_limit` for 429, `source_error` for 5xx), else empty |
| headers received, reading the body fails (an `httpx.TransportError` such as `ReadTimeout` or `RemoteProtocolError` during the body) | `completed` with `http_status` | `read_error` | — | `network` |
| headers received, decoding the body fails (for example `httpx.DecodingError`) | `completed` with `http_status` | `decode_error` | — | `parse_error` |
| headers received, body reading stopped because `on_body_progress` found that the own run has ended (`LL2ImportRunNotRunningError`, decision 81) | `completed` with `http_status` | `read_error` | — | `internal_error`, summary `import_run_not_running` |
| headers received, another exception while reading the body | `completed` with `http_status` | `read_error` | — | `unknown_error` |
| response finalised, later processing fails (invalid JSON, schema errors, `LL2ParseError`) | stays `completed` (already final) | `complete` | — | unchanged; the failure is recorded on the run as today |
| transport failure (an `httpx.TransportError` subclass) **before** headers | `transport_error` | — | `true`, unless the exception type is proven (by test evidence) to occur only before any byte was sent | `network` |
| header deadline expired before headers (O-32c, Approved as WB-16, 6.11.9.9; after the headers the row "reading the body fails" applies, with the same summary) | `transport_error`, summary `http_deadline_exceeded` | — | `true` (no stage assumed) | `network`; LL2 retries it as a network error, unchanged |
| any other exception before headers that the client cannot classify (another `httpx.HTTPError` subclass, an unexpected exception, `KeyboardInterrupt`) | `unknown` | — | — | `unknown_error` |
| the process dies | stays `sending` → recovery → `unknown` | — | — | `interrupted` |

The body failure is recorded **separately** from the status (decision
82): `response_body_status` says whether the body was read, and the
error category and redacted summary say why not. The summary is the
exception type, or `http_deadline_exceeded` when the HTTP deadline has
expired (WB-16, 6.11.9.9).
`records_received` is only set with a complete body.

`not_sent` never results from an exception after the gate commit
(design document 7.1); it only results from a refusal or abort before
it. No exception type is assumed to be harmless: an unlisted type falls
into the `unknown` row, never into `transport_error` with
`possibly_delivered = false`.

**Exception-type mapping** [To verify, decision 72]: which `httpx`
exception types can be proven to occur before any byte of the request
was sent (candidates: `httpx.ConnectError` on a new connection,
`httpx.ConnectTimeout`, `httpx.UnsupportedProtocol`) is an
implementation and test item. Until a type is proven, it is recorded as
possibly delivered. The table of proven types lives in one place in the
code and is covered by tests that raise each type from a
`MockTransport` (LL2-13).

**Headers before body** [Approved principle, decision 82; mechanism
Proposal]: `self._http.get()` reads the whole body before returning, so
it cannot tell whether headers had arrived. The client sends with
`self._http.send(request, stream=True)`, notes that headers were
received, then reads the body in chunks (`response.iter_bytes()`),
calling `on_body_progress` (section 6.8) between chunks, and closes the
response before the database finalisation (6.11.9.9 (5); *before
2026-12-27: in `finally`, after it*). The LL2 behaviour stays identical: the same
timeouts, the same retry decisions (a `TransportError` during the body
is still retried as a network error), the same exceptions propagated;
verified by the unchanged client tests (LL2-1).

```text
attempt = 0; rate_limited = 0; previous = None; reason = None
while True:
    attempt += 1
    self._count_request()                      # unchanged; budget exceeded → no row, nothing sent
    self.before_attempt()                      # committed heartbeat (6.8); run ended → decision 81
    handle = register.plan(type, stored_params, retry_of=previous, retry_reason=reason)
    register.gate(handle)                      # RequestGateRefused / RequestRegisterUnavailable
    response = None
    try:
        response = self._http.send(request, stream=True)    # headers received when this returns
        body = read_body(response, on_progress=self.on_body_progress)
    except httpx.TransportError as exc:
        <determine the deadline status, stop the watchdog, close the response>
        reason_text = "http_deadline_exceeded" if expired else type(exc).__name__
        if response is None:                   # before headers
            register.finish_transport_error(handle, possibly_delivered=not proven_not_sent(exc),
                                            category="network", summary=reason_text)
        else:                                  # during the body (decision 82)
            register.finish_completed(handle, http_status=response.status_code,
                                      body_status="read_error", category="network",
                                      summary=reason_text)
        ... unchanged logging, MAX_ATTEMPTS check, backoff ...
        previous, reason = handle, "network_error"; continue
    except BaseException as exc:
        <stop the watchdog, close the response>
        if response is None:
            register.finish_unknown(handle, summary=type(exc).__name__)
        elif isinstance(exc, httpx.DecodingError):
            register.finish_completed(handle, http_status=response.status_code,
                                      body_status="decode_error", category="parse_error",
                                      summary=type(exc).__name__)
        else:
            register.finish_completed(handle, http_status=response.status_code,
                                      body_status="read_error", category="unknown_error",
                                      summary=type(exc).__name__)
        raise                                  # unchanged propagation (importer: internal_error)
    <determine the deadline status, stop the watchdog, close the response>   # 6.11.9.9 (5)
    if expired:                                # normal return, body not complete in time
        register.finish_completed(handle, http_status=response.status_code,
                                  body_status="read_error", category="network",
                                  summary="http_deadline_exceeded")
        ... as for a transport error during the body ...
        previous, reason = handle, "network_error"; continue
    register.finish_completed(handle, http_status=response.status_code, body_status="complete",
                              category=<rate_limit for 429, source_error for 5xx, ...>)
    ... unchanged status handling ...
    on 429:   ... unchanged wait (throttle_status may be called) ...; previous, reason = handle, "after_rate_limit_wait"
    on 5xx retry:  previous, reason = handle, "http_5xx"
```

* *2026-12-27:* the sketch above shows the order of WP6b.3: the
  connection is closed before every finalisation. Until WP6b.3 the code
  has no deadline and closes the response in `finally`. `expired` is the
  determination of 6.11.9.9 (8), V4, not merely "the watchdog has fired";
  the run-level message after the last attempt uses it as well (V3).
* Every send is preceded by exactly one `plan` + `gate` and followed by
  exactly one finalisation: one row per HTTP attempt.
* A `TransportError` raised while reading the body after the headers
  makes the row `completed` with `read_error` (decision 82), never
  `transport_error`; the client still retries it as a network error,
  and the new attempt references that row with `network_error`, which
  the database retry rule allows (section 3.4).
* `before_attempt` runs before `plan`, so when the run has ended no row
  is planned at all (decision 81).
* The 429 response itself is `completed` with `http_status = 429`
  [Approved, §7.2 item 4]; the next attempt after the wait is a new row
  with `after_rate_limit_wait`.
* `_count_request` stays before `plan`: the budget semantics and
  `request_count` are unchanged, and a refused budget creates no row.
* `records_received` stays NULL for LL2 rows [Proposal, O-17].
* If a finalisation itself fails, the row stays `sending` (recovered
  later), and the client raises `LL2RequestRegisterError`
  (`database_error`) after the HTTP result is known, except that an
  exception already propagating is not replaced.

### 9.5 `/api-throttle/` [Approved, D14, decisions 58, 81 and 87]

**Decision logic** [Approved, decision 87]. D14 applies **only** to a
gate refusal of the throttle request while the own run is still
`running`. When the own run has ended, the outcome is always decision
81 (`LL2ImportRunNotRunningError`, `internal_error`,
`import_run_not_running`), never "throttle status unavailable" and
never the default wait:

| Situation | Detected by | Result | D14? |
| --- | --- | --- | --- |
| own run ended | `before_attempt` (heartbeat refused) | `LL2ImportRunNotRunningError` propagates; no row planned; no HTTP; no wait | no |
| own run ended | gate, reason `import_run_not_running` (run ended between heartbeat and gate) | row `not_sent` (`internal_error`); `LL2ImportRunNotRunningError` raised; no HTTP; no wait | no |
| own run ended | `on_body_progress` while the throttle body is read | row `completed`, `read_error`, `internal_error` (section 9.4); `LL2ImportRunNotRunningError` propagates; no wait | no |
| own run `running`, gate refuses for another reason (for LL2 in 3.5.3: an unresolved request in the scope) | gate | row `not_sent` (`rate_limit`); `throttle_status()` returns `None`; existing default wait (60 s) with heartbeats; the next actual request passes the gate again (D13 if refused for the same reason) | **yes**, unchanged |
| register cannot be written or read | plan / gate / finalisation | `LL2RequestRegisterError` (`database_error`) propagates | no (§7.2 items 6 and 9) |
| HTTP outcome of an allowed throttle request | send | classified as in section 9.4 (D22); an `httpx.HTTPError` still means "throttle status unavailable" as today | — |

```text
def throttle_status(self):
    self.before_attempt()                      # run ended → LL2ImportRunNotRunningError, propagates
    handle = register.plan("throttle_status", {})
    try:
        register.gate(handle)
    except RequestGateRefused as refusal:
        if refusal.reason == "import_run_not_running":
            raise LL2ImportRunNotRunningError(refusal.summary)   # decision 87: never None, no wait
        return None                            # D14, own run running: "throttle status unavailable"
    try:
        response = <send THROTTLE_PATH with headers before body, as in 9.4>
    except httpx.HTTPError as exc:           # unchanged: today every HTTPError means "unavailable"
        <classified as in 9.4: before headers transport_error / unknown,
         after headers completed with read_error or decode_error>; return None
    except BaseException:                    # including LL2ImportRunNotRunningError from on_body_progress
        <classified as in 9.4>; raise
    register.finish_completed(handle, http_status=response.status_code, body_status="complete")
    ... unchanged parsing ...
```

* `LL2ImportRunNotRunningError` derives from `LL2ClientError`, not
  from `httpx.HTTPError`, so the `except httpx.HTTPError` branch can
  never turn it into a missing throttle status; `_rate_limit_wait`
  does not catch it either, so no default wait starts.
* Not counted in `request_count` (no `_count_request`), as today.
* `RequestRegisterUnavailable` is **not** caught: a register that
  cannot be written ends the run with `database_error` (§7.2 items 6
  and 9); its subclass `RequestRegisterInvariantError` ends it with
  `internal_error` (D30, decision 117; 5.1.2).
* The throttle row has no retry reference.
* D13 and D14 are unchanged in content; decision 87 only states that
  D14's "throttle status unavailable" never covers a run that has
  already ended (design document 17.14).

### 9.6 Gate refusals and run outcomes [Approved, D13, D14]

New client errors, both deriving **directly** from `LL2ClientError`
(never from `LL2SourceError`/`LL2ParseError`, F6):

| Error | `category` | Raised when | Run outcome |
| --- | --- | --- | --- |
| `LL2RequestGateRefusedError` | `rate_limit` | the gate refuses a data request because a request in the account scope is unresolved | run `failed`, `rate_limit` (D13) |
| `LL2ImportRunNotRunningError` | `internal_error` | the gate refuses because the request's own run is no longer `running` (reason `import_run_not_running`) [Approved, decision 74] | outcome `internal_error`; see below for the run row |
| `LL2RequestRegisterError` | `database_error` | planning, gate or finalisation cannot be written or read | run `failed`, `database_error` (§7.2 item 6) |

Error summary for the D13 case [Approved content; Proposal wording]:

> Request refused by the internal request gate: a request in account
> scope '<scope key>' is unresolved (possibly a 'sending' request of an
> interrupted run). This is not an HTTP 429 from Launch Library 2. Run
> 'ingestion fail-stale' to recover, then retry this run.

No credentials, headers, URLs or response content. `_classify_failure`
needs no change (`LL2ClientError` → `category`, `str(exc)`).

**Register errors that are not a database failure** [Approved, D30,
decisions 117–119; mapping code WP6]: the LL2 client and importer map
`RequestRegisterInvariantError` to `internal_error` **before** the
general mapping of `RequestRegisterUnavailable` to `LL2RequestRegisterError`
(`database_error`); `RequestRegisterConfigurationError` to
`configuration`; `RequestParameterError` and its subclasses to
`internal_error`, never to a record failure. The order and categories
are those of 5.1.2; the concrete client error classes for them are
chosen in WP6.

**Own run already ended** [Approved, decisions 74 and 81; mechanism
Proposal]. Error summary [Proposal wording]:

> import_run_not_running: import run <id> is no longer running (stored
> status '<status>'). No request was sent. This is not a rate limit and
> not an HTTP 429.

Detection points and what happens:

| Detected by | Request registration | HTTP |
| --- | --- | --- |
| the gate (own-run check, section 5.3) | the planned row becomes `not_sent`, `error_category = 'internal_error'`, summary as above | none |
| `before_attempt`, `on_body_progress` or `on_wait` (the heartbeat refuses a run that is not `running`, section 6.8) | before `plan`: no row; during a body read: the row is finalised by the normal classification of that attempt (the response is already arriving) and the client stops after it | none further |

In both cases the client raises `LL2ImportRunNotRunningError`
(category `internal_error`). The importer:

* does **not** call `fail_import_run`: the run row is already final
  (`completed`, `completed_with_warnings` or `failed`, usually `failed`
  with `interrupted` by `fail-stale`) and stays **unchanged**
  (`import_runs_guard_update` would refuse a change anyway);
* rolls back its open data transaction (there is none at the detection
  points, by the boundary rule of section 6.8);
* fills its `ImportReport` with `status = failed`,
  `error_category = internal_error`, the summary, and the stored run
  status (a new report field, so the output never suggests that the
  run row was changed), and logs the same;
* returns the report instead of re-raising: this is a detected
  condition, not an unexpected exception. `import_command` already
  returns `EXIT_ERROR` (1) for a failed report, so the CLI exits
  non-zero and prints the report.

D13 and D14 are unaffected: D13 (`rate_limit`) is only raised for an
unresolved request while the own run is still `running`; a refused
`/api-throttle/` request means "throttle status unavailable" only
while the own run is `running` (D14); when the run has ended, whether
detected by the heartbeat, by the gate or during the body, this
paragraph applies and no default wait starts (decision 87, section
9.5).

### 9.7 What stays identical

`MAX_ATTEMPTS`, `MAX_ATTEMPTS_ON_500`, `MAX_CONSECUTIVE_RATE_LIMITS`,
`DEFAULT_RATE_LIMIT_WAIT_SECONDS`, backoff and jitter, `_wait` with
heartbeats every 60 s, `max_requests_per_run`, `_check_clock`, windows,
tie passes, checkpoints, findings, warnings, run kinds, run outcomes
and error categories of every existing scenario. The importer's commit
pattern is unchanged (decision 59 makes that possible).

---

## 10. SATCAT import

### 10.1 Package and policy [Proposal]

`backend/app/ingestion/sources/space_track/` with `config` (credentials
from `SPACETRACK_IDENTITY`/`SPACETRACK_PASSWORD`, `repr=False`), `client`
(cookie jar in memory, host pinned, no redirects), `policy`
(`SpaceTrackRequestPolicy`), `query` (allowlisted paths), `satcat`
(parser and validation, pure functions), `importer`, `commands`,
`adapter` (entity type `satcat`).

Request classes and types: `auth` (`login`, `session_check`, `logout`),
`satcat` (`satcat_full`, `satcat_delta`) [Approved examples, §7.1].
Source- and request-specific rules of `SpaceTrackRequestPolicy`
[Approved, §7; hooks and order 5.1.1, decision 112]:

* `extra_refusal`: auth block and one login per run (section 8; content
  WP7; category `authentication`);
* `schedule_allows`: class `satcat` refused before 17:00 UTC (reason
  `schedule`, category `rate_limit`);
* `class_slot`: class `satcat` one slot per UTC day, `class_slot =
  to_char(now AT TIME ZONE 'UTC', 'YYYY-MM-DD')`, shared by full and
  delta (reason `class_slot`, category `rate_limit`);
* no automatic retries (D6).

Account-wide rules of the `spacetrack` scope, **not** part of
`SpaceTrackRequestPolicy` but of the scope's `ScopeRequestPolicy` entry
in the in-code registry (5.1.1; D28, decision 111; D29, decision 116;
WP8): account windows 20 per 60 s and 200 per 3,600 s over all classes
of the `spacetrack` scope (login, `whoami`, logout included); no
non-counting class.

### 10.2 Flow of a full import (first baseline or control) [Approved rules, §6.1 A]

| Step | Transaction(s) | Writes |
| --- | --- | --- |
| 1 | run creation: L-source, refuse active run, create and start (`trigger_type` `manual`/`scheduled`, parameters incl. `import_kind`) | run |
| 2 | `login`, `session_check` (`whoami`): plan / gate / send / finalise each; auth events in the finalisation (section 8) | request rows, auth events |
| 3 | `satcat_full`: plan; gate (slot free, after 17:00 UTC, windows, no block, no unresolved); send; read the whole body | request row (`sending`) |
| 4 | finalise `satcat_full` as `completed` (any HTTP status), `records_received` = length of a usable `data` array or NULL | request row final |
| 5 | `logout` (failure ends nothing) | request row |
| 6 | **validation in memory, no database writes**: rules 1–8, per-row NORAD canonical value, duplicate detection over the **whole** array (every occurrence of a duplicate is rejected), outcome case | — |
| 7 | store individually valid unique rows as observations (`register_payload`, entity `satcat`, `external_id` = canonical NORAD); [Proposal] in batches, one commit per batch, batch size and batching method open (O-19, O-32g, section 10.7) | payloads, observations, run counters |
| 8 | store rejected rows: `external_catalog_rejected_records` + `register_failed_record` per row; [Proposal] in batches as step 7 | rejected rows, run counters |
| 9 | **final transaction**: `_lock_import_run`; insert the outcome row; complete (`completed`/`completed_with_warnings`) or fail the run; commit | outcome, run final |

* Heartbeats and bounds of steps 6–9 (decoding, validation, batches,
  final transaction): section 6.11.3, phases S4–S8; batching and batch
  size are not approved (O-19, O-32g, section 10.7).
  The step order and commit boundaries above are unchanged.
* Case 1 (no usable `data`): steps 7–8 write nothing; step 9 inserts the
  outcome (rules 3–8 `not_evaluated`, counts NULL) and fails the run.
* Category of a failed run: the lowest-numbered failed rule decides —
  `source_error` for rules 1, 2, 3, 6; `validation_error` for 4, 5, 7, 8
  [Approved mapping, §6.1 A.5; tie-breaking rule Proposal].
* A non-200 status or unusable body is case 1 (rules 1–2 fail).
* `not_sent`, `transport_error` or `unknown` for `satcat_full`: no
  outcome row; the run fails (`network`, `rate_limit`, `interrupted`)
  [Approved, §6.1 A.6]; an `unknown` recorded by the client
  (`unknown_error`) ends the run with `internal_error` (D6), and a
  refusal with `import_run_not_running` is handled as in section 9.6
  (decision 81).

### 10.3 Transaction boundaries and why a partial import is never a baseline

* Everything that decides the baseline (the eight rules and the outcome
  case) is computed **before** any row is written (step 6). Writes in
  steps 7–8 never influence that decision.
* Individually valid rows may be committed before the outcome is
  written, also for imports that end up failed [Approved, §6.1 A.4/A.5,
  decision 66]: they are observations of a run, never a baseline.
* A baseline exists **only** as an outcome row with `baseline_status =
  'validated'` [Approved]. That row is inserted in the same transaction
  as the run's final status, and the deferred trigger of section 3.6
  refuses the commit unless the run is `completed`/`completed_with_warnings`
  at that moment. A crash between steps 7 and 9 leaves observations, no
  outcome row, and a `running` run that `fail-stale` later fails:
  no baseline, no bookmark movement (the bookmark uses completed runs
  only).
* An earlier baseline is never touched: outcomes are append-only; a
  failed import only adds a `not_validated` row.
* "Latest validated baseline": `SELECT ... WHERE external_data_source_id
  = :s AND baseline_status = 'validated' ORDER BY id DESC LIMIT 1`
  (index `ix_external_catalog_import_outcomes_validated`); members: the
  observations with that outcome's `import_run_id`.
* `UNIQUE (external_api_request_id)` prevents two outcome rows for one
  request; the request is `completed` and immutable, so a repeated final
  transaction fails with 23505 instead of creating a second baseline.

### 10.4 Delta [Approved, §6.1 C]

* Refused unless a validated outcome row exists.
* Bookmark: highest `FILE` among `satcat` observations of SATCAT runs
  that ended `completed`/`completed_with_warnings` (JSONB value parsed
  as integer); stored in run and request parameters.
* Request `class/satcat/FILE/>N`, type `satcat_delta`, same slot as the
  full import: a control import that already used the day's slot makes
  the delta's gate refuse, and vice versa [Approved, decision 66].
* Only received rows are processed; no status or finding for absent
  objects; rejected rows in `external_catalog_rejected_records`; no
  outcome row for deltas in 3.5.3.

### 10.5 What is never done

No `Satellite`, membership, generation or assignment change [Approved];
no statement about missing objects in 3.5.3 — `missing_from_latest_baseline`
exists only in the future comparison (D5) and is not written anywhere
in this phase.

### 10.6 Space-Track parameters allowlist [Proposal]

| Type | Stored parameters |
| --- | --- |
| `login`, `session_check`, `logout` | none |
| `satcat_full` | `{"metadata": true, "format": "json"}` |
| `satcat_delta` | `{"file_gt": N, "format": "json"}` |

Never the identity, password, cookie or the URL.

### 10.7 SATCAT batch processing: findings and options (O-19, O-32g) [To decide; no value approved]

**Status.** There is **no approved SATCAT batch size**. Earlier versions
of this document named 1,000 rows per commit (O-19) and later 100 rows
per batch (O-32g); neither was a decision of the owner, and both are
withdrawn as values. O-19 and O-32g are the same question and stay
open until there is enough technical evidence and the owner has chosen.
This section collects the findings of a read-only investigation
(repository at HEAD `d4196be`; no code run, no database used) and the
options. It does not choose. The measurement plan that should provide
the evidence is section 10.8 (proposal, nothing measured).

#### 10.7.1 What the existing code does [Existing]

No SATCAT importer exists yet (`backend/app/ingestion/sources/` holds
only `launch_library_2`). What a SATCAT importer would reuse:

* **Per-record storage path**: `ExternalRecordService.register_payload`
  (`backend/app/services/ingestion_service.py:845-972`). For every row
  it: locks the run row (`_lock_import_run`, `SELECT … FOR UPDATE` with
  `populate_existing`, line 229; D16 changes the mode to `FOR NO KEY
  UPDATE`); computes the canonical JSON and SHA-256 in Python and parses
  the canonical text back (`json.loads`); looks the record up
  (`_find_record`) and, if new, inserts it inside a savepoint
  (`get_or_create_record`, lines 798-843); for an existing record reads
  the current observation with payload and run (`get_current_observation`);
  looks up the payload by hash (`_find_payload`) and, if new and not
  fingerprint-equivalent, inserts it inside a savepoint
  (`_get_or_create_payload`, lines 1159-1192); for an existing payload
  checks for a duplicate observation of the same run; inserts the
  observation; updates `first_seen_at` / `last_seen_at`, the run counters
  and `heartbeat_at` (`_touch`) and flushes.
* **Statements per row, counted from the code (not measured)**: about
  12 database round trips for a row whose record and payload are new
  (lock, record lookup, savepoint + insert + release for the record,
  payload lookup, savepoint + insert + release for the payload,
  observation insert, updates of record and run), and about 8 for an
  existing record with unchanged content (lock, record lookup, current
  observation, payload lookup, duplicate check, observation insert,
  updates). A first baseline of a source mostly takes the first path,
  later control imports mostly the second. If the SATCAT importer wraps
  each row in its own savepoint as LL2 does per launch
  (`importer.py:593`), add two statements per row.
* **Rejected rows**: `register_failed_record` (lines 505-526) locks the
  run and updates its counters per row; the new
  `external_catalog_rejected_records` insert (section 3.7) adds one
  statement per row.
* **Transaction boundaries today**: the services never commit ("caller
  owns the transaction"); the LL2 importer commits once per listing page
  (at most `MAX_PAGE_SIZE = 100` launches, `config.py:50`, each with an
  unlimited number of payload flights), once per lookup batch
  (`LOOKUP_BATCH_SIZE = 50`, `importer.py:103`), once at completion and
  in the failure path. These are the largest data transactions the code
  runs today; they were sized for LL2 paging and lookups, not measured
  for duration.
* **Session**: `SessionLocal` uses `autoflush=False` and the default
  `expire_on_commit=True` (`backend/app/database.py:40`); objects added
  in a transaction stay referenced by the session until it commits.
* **Size of a full response, from the one documented sample** (design
  document 16.11): 71,702 rows in one `data` array, file size 33.6 MB,
  24 fields per row. Future sizes are not known; the catalogue grows.
* **No measurement exists** in the repository of the duration of one
  `register_payload` call, of a commit, or of the memory needed for a
  parsed full response.

#### 10.7.2 What is already approved [Approved]

* Validation of rules 1–8 and of duplicates over the **whole** array
  happens **before** any row is written, in memory (design document
  §6.1 A, decisions 64, 66; section 10.2 step 6).
* Individually valid rows of a failed full import may be stored as
  observations; they are never a baseline; a baseline exists only as an
  outcome row written in the same transaction as the completed run
  (§6.1 A.4–A.6, decision 66, D9, D11).
* Heartbeats are committed only at safe transaction boundaries, never
  inside a data transaction (decision 79, sentinel decision 89); the
  heartbeat gap must be bounded and the stale threshold must be at
  least twice that bound (decisions 91–93).
* The design document does **not** prescribe batches or a batch size
  for SATCAT storage. "In batches, one commit per batch" in section
  10.2 steps 7 and 8 is a proposal of this document (see the note
  there).

#### 10.7.3 Proposals elsewhere in this document that touch the question [Proposal]

* Heartbeat before each storage transaction (6.11.3, S6–S8).
* A client-side transaction budget `W` (O-32f, option 1), with an
  admissible maximum of about 162 s under the proposed values of 6.11.4.
* With such a budget, a storage transaction that runs longer than `W`
  is cancelled and the run fails (`database_error`,
  `transaction_budget_exceeded`): the batch size then decides whether
  that failure can happen, not whether the gap stays bounded.

#### 10.7.4 Unknown after the investigation

* The duration of one stored row on the target PostgreSQL (new versus
  existing record, with or without a fingerprint comparison), and its
  spread under load.
* The cost of a commit (WAL flush) on the target environment.
* The memory footprint of the parsed full response in Python (the
  33.6 MB of JSON text become 71,702 dictionaries of 24 string values;
  the factor is not measured), and the growth of the session's unit of
  work per stored row.
* The future size of a full response.
* The effect of many savepoints in one transaction: PostgreSQL keeps up
  to 64 subtransaction ids per backend in shared memory and falls back
  to `pg_subtrans` lookups for concurrent snapshots beyond that
  (documented behaviour; its practical effect here is not measured;
  LL2 pages already exceed 64 savepoints). The cache size is not a
  limit; what an overflow can cause and how to measure it: 10.8.7.

#### 10.7.5 Is a fixed batch size necessary?

* **Some bound on the duration of each storage transaction is
  necessary**: with heartbeats only at transaction boundaries, the time
  of one storage transaction is part of the heartbeat gap (segment G5
  in 6.11.4). Storing all rows in one transaction would put the whole
  storage phase into one gap; with 71,702 rows and 8–12 statements per
  row (about 0.6–0.9 million round trips) that phase is very unlikely
  to fit any admissible `W`, but this is an estimate, not a
  measurement.
* **A fixed row count is not by itself a time bound**: the duration per
  row is unknown and varies (first baseline versus control import,
  database load). Only a time-based mechanism (the budget of O-32f, or
  a batch that closes on elapsed time) bounds the time.
* **Memory does not argue for a particular batch size**: the approved
  whole-array validation needs the complete parsed array in memory
  before the first write, whatever the batch size. The batch size only
  changes the session's per-transaction state, which is small compared
  with the parsed array. Bounding peak memory is a question of the body
  and its decoding (O-32h), not of O-19.
* **The repository gives no basis for a substantiated default**: there
  is no measured per-row duration; the LL2 limits (100, 50) were set for
  paging and lookups and are not evidence for SATCAT.

#### 10.7.6 Options

| Option | Description | Advantages | Disadvantages |
| --- | --- | --- | --- |
| A. Fixed row count | commit after every `N` rows; `N` chosen by the owner, ideally from a measurement (rows per second × a fraction of `W`) | simple, deterministic, easy to test and to reason about partial results | not a time bound on its own; a value without measurement is a guess; the right value differs between first baseline and control imports |
| B. Time-based batches | close the batch (commit) when the elapsed time in the transaction reaches a fraction of `W` (for example half), with a maximum row count as a safety cap | bounds the transaction duration directly, adapts to database speed and record type; makes a budget failure (O-32f) unlikely | batch boundaries are not reproducible between runs; needs a monotonic clock check per row; the cap still needs a value |
| C. Fixed count plus transaction budget | option A, with O-32f option 1 as the hard bound | the hard bound comes from the budget, `N` only tunes commit frequency | a too large `N` turns slow storage into run failures (`transaction_budget_exceeded`) |
| D. One storage transaction | all valid rows in one transaction, then the final transaction | fewest commits; all or nothing for the observations | conflicts with the bounded heartbeat gap unless measured to fit `W`; longest run-row lock; largest rollback; largest unit of work |
| E. Memory-derived limit | choose `N` from the memory per row | — | does not bound memory, because the whole array is already in memory (10.7.5) |
| F. Bulk registration path | batched inserts with `ON CONFLICT DO NOTHING` and one run lock per batch, as considered for GP history (design document §6.5) | far fewer round trips per row | changes the per-record service semantics (outcome counters, fingerprint equivalence, current observation); a separate design decision, outside O-19 |

Options A–C keep every approved semantic: commit boundaries between
batches, never a heartbeat inside a batch, valid rows of a failed
import stay observations, the baseline only in the final transaction.

#### 10.7.7 Risks by batch size

| Larger batches | Smaller batches |
| --- | --- |
| a longer transaction between two committed heartbeats (gap G5); risk of exceeding `W` and failing the run; longer hold of the run-row lock (`fail-stale` skips the run, the run's own heartbeat waits); a larger rollback when one row fails with a database error; a larger unit of work in the session; more savepoints per transaction | more commits (71,702 / `N`, each with a WAL flush) and, with a heartbeat before each batch, about twice as many transactions; longer total run time; more run-row updates; the same approved partial-result semantics, only at a finer granularity |

Partial imports behave the same under every option: when batch `k`
fails, batches `1 … k−1` stay committed as observations of a run that
ends `failed`, the failed batch is rolled back, no outcome row with a
baseline is written (decision 66, 10.3); after a crash the open batch is
rolled back and `fail-stale` fails the run.

#### 10.7.8 Evidence that would support a choice [Proposal]

Before the owner chooses, measure on PostgreSQL 16 (the documented
environment) with the real storage path and a full-size array (for
example the 71,702-row sample, design document 16.11): the duration per
stored row for a first baseline and for a control import; the commit
cost; peak memory of decoding and validating the array; and, for
option B, how the elapsed-time check behaves. These are measurements to
be planned with the implementation; they are not part of this
investigation and add no test to the test plan. The measurement plan is
worked out in section 10.8.

### 10.8 Measurement plan: SATCAT storage and batching (O-19, O-32g) [Proposal; nothing measured]

**Status.** This section is a **proposal for a measurement plan**. No
measurement, test or benchmark has been run for it, no database has
been created or connected to, no API has been called, and no code,
configuration or migration has been changed. Every value, grid point,
repetition count and threshold below is a **proposed test
configuration**, not an approved decision and not a candidate value for
O-19/O-32g. **No batch size and no time limit is chosen here.** O-19
and O-32g stay **To decide** until the measurements of this plan have
been run and assessed by the owner (10.8.10). Investigation basis:
repository at HEAD `3444cce`, read only.

Markers used in this section, in addition to those of the document
header: **[To measure]**: an assumption or effect that only a
measurement can settle.

#### 10.8.1 Existing storage route and its transactions

**Facts from the code** [Existing, HEAD `3444cce`]:

| # | Fact | Source |
| --- | --- | --- |
| F-M1 | Services never commit; the caller owns transactions (module docstring). The LL2 importer commits per listing page, per lookup batch, at completion and in the failure path | `backend/app/services/ingestion_service.py:3-18`; `backend/app/ingestion/sources/launch_library_2/importer.py:3-7, 316-318, 381-388, 429, 480, 502, 662` |
| F-M2 | `register_payload` per row: run lock (`SELECT … FOR UPDATE`, `populate_existing`), status and time checks, adapter entity-type check, `canonical_payload_json` (recursive value check + `json.dumps` with sorted keys), SHA-256, `json.loads` of the canonical text, `get_or_create_record`, for an existing record `get_current_observation` (join with payload and run), `_get_or_create_payload`, for an existing payload a duplicate-observation lookup, observation insert, `first_seen_at`/`last_seen_at`, run counter and `_touch`, flush | `ingestion_service.py:845-970` |
| F-M3 | `get_or_create_record` and `_get_or_create_payload` insert inside `db.begin_nested()` (SQL `SAVEPOINT` … `RELEASE SAVEPOINT`), only when the record or payload does not exist yet | `ingestion_service.py:798-843, 1159-1192` |
| F-M4 | The canonicalisation, hashing and `json.loads` run in Python **inside** the open data transaction, after the run lock was taken | `ingestion_service.py:866-886` |
| F-M5 | Every `register_payload` call that is not a `DUPLICATE` updates the run row (counters, `heartbeat_at`) and flushes; a `DUPLICATE` updates `heartbeat_at`. So one transaction with `N` rows issues about `N` updates of the **same** `import_runs` row | `ingestion_service.py:921-922, 962-967` |
| F-M6 | `register_failed_record` per rejected row: run lock, counter update, `_touch`, flush; no savepoint | `ingestion_service.py:505-526` |
| F-M7 | `heartbeat_import_run`: run lock, `_touch`, flush (no commit) | `ingestion_service.py:493-503` |
| F-M8 | `fail_stale_import_runs` locks candidates `FOR UPDATE SKIP LOCKED`: a run whose row is locked by an open importer transaction is skipped, whatever its committed heartbeat | `ingestion_service.py:619-658` |
| F-M9 | The equivalence check through a fingerprint only runs when the source's adapter spec declares fingerprints; without a registered spec there is no fingerprint and no entity-type check | `ingestion_service.py:1096-1157` |
| F-M10 | Payloads and observations are immutable (ORM events and PostgreSQL triggers); `external_records`, `external_record_payloads`, `external_record_observations` have foreign keys to `external_data_sources`, to each other and (observations) to `import_runs`, all `ON DELETE RESTRICT` | `backend/app/models/ingestion.py:411-700, 740-874` |
| F-M11 | `SessionLocal`: `autoflush=False`, default `expire_on_commit=True`; `app.database` raises at import when `DB_PASSWORD` is not set and builds its engine from `DB_*` | `backend/app/database.py:24-44` |
| F-M12 | `backend/alembic/env.py` calls `load_dotenv(PROJECT_ROOT / ".env")` and then uses `app.database.engine`: a migration run picks up `DB_*` from the project's `.env` for every variable that is not already set in the process environment | `backend/alembic/env.py:7-13, 31` |
| F-M13 | No `lock_timeout`, `statement_timeout` or client-side budget exists in application code (6.11) | 6.11 facts |
| F-M14 | No SATCAT adapter, parser, importer or registry entry exists; `backend/app/ingestion/sources/` holds only `launch_library_2` | repository tree |
| F-M15 | The PostgreSQL test helper accepts only a `TEST_DATABASE_URL` whose database name ends in `_test`, on a loopback host, not equal to the development target, verified with `current_database()` after connecting | `backend/tests/postgres_test_database.py:1-27, 128-230` |
| F-M16 | Development and tests document `postgis/postgis:16-3.4` with a named volume (`docker-compose.yml`); no production environment is documented in the repository | `docker-compose.yml`; 6.10 |

**Derived consequences, counted from the code, not measured** [Existing
reasoning]:

* Statements per row: about 12 for a new record with a new payload,
  about 8 for an existing record with unchanged content (10.7.1). WP1
  adds one `SELECT clock_timestamp()` per row (`_touch` with `_db_now`,
  6.7) and changes the run lock to `FOR NO KEY UPDATE` (D16).
* After WP1 every batch commit also commits a heartbeat: `_touch` inside
  `register_payload` writes `max(heartbeat_at, _db_now)`, so the committed
  value after a batch is the database time of the batch's last row
  (6.7). Before WP1 `_touch` uses the caller's `now`; if the importer
  passed one retrieval time for all rows, a batch commit would not move
  the heartbeat.
* Foreign-key checks of the record, payload and observation inserts take
  `FOR KEY SHARE` on the referenced rows, among them the
  `external_data_sources` row (PostgreSQL referential-integrity
  behaviour). That conflicts with `FOR UPDATE`, which `_lock_source`
  takes during run creation and retry
  (`importer.py:741-755`; the Space-Track importer is proposed to do the
  same, 6.1 L-source). The lock inventory of 6.1 listed KS-source only for
  auth-event and link inserts. The code analysis of 10.8.12.1 shows that
  a storage transaction and a concurrent run-creation attempt of the
  same source can wait for each other, without a deadlock cycle in the
  existing code paths; 6.1–6.3 have been completed accordingly. The
  PostgreSQL behaviour it rests on is still **[To measure]** (10.8.12.1,
  point 6).

**Earlier design decisions that apply** [Approved]: validation over the
whole array before any write (§6.1 A, decisions 64, 66); valid rows of a
failed import may stay committed as observations, never a baseline
(decision 66, 10.3); a baseline only as a `validated` outcome row in the
same transaction as the completed run (D9, D11, 10.3); heartbeats only at
safe transaction boundaries (decisions 79, 89); gap bounded, threshold ≥
2 × bound (decisions 91–93); commit boundaries of the importer unchanged
unless decided separately (D25, "kept unchanged"); a new full attempt
after a failure only on a later allowed UTC day (§6.1 A.2); entity
`satcat`, `external_id` = canonical NORAD, payload = the complete row as
received, `source_updated_at` and `source_effective_at` NULL (§4;
fingerprint v1 for `satcat` = the complete content is marked as a
proposal there).

**Assumptions to be tested** [To measure]:

| # | Assumption | Why it matters |
| --- | --- | --- |
| A-M1 | The duration per stored row is roughly constant within one transaction | F-M5: `N` updates of one run row in one transaction create `N` row versions that cannot be pruned before the commit; the run-lock lookup and the update may get slower with the position in the batch |
| A-M2 | A commit costs about the same whatever the batch size | a commit flushes WAL and records every subtransaction id of the transaction (10.8.7) |
| A-M3 | Savepoints and subtransaction-cache overflow have no measurable effect on the importer or on concurrent sessions | 10.8.7 |
| A-M4 | The Python work per row (F-M4) is small compared with the database round trips | decides whether a statement-based budget (O-32f) sees most of the transaction time |
| A-M5 | The control import (mostly existing records) is faster per row than the first import | 10.7.6 option A: the right `N` may differ per scenario |
| A-M6 | Memory is dominated by the decoded array, not by the session's unit of work | 10.7.5 |
| A-M7 | A rollback of a failed batch is fast and leaves only dead tuples | PostgreSQL rolls back without undo; the dead tuples are vacuum work |
| A-M8 | Concurrent run-creation attempts and `fail-stale` cause no relevant wait in a storage transaction | 10.8.6 |

#### 10.8.2 Measurement environment [Proposal]

A fully isolated, disposable PostgreSQL 16 environment, created for one
measurement session and removed afterwards:

| Aspect | Proposal |
| --- | --- |
| Server | one throwaway container from the image of `docker-compose.yml` (`postgis/postgis:16-3.4`, digest recorded), its own container name (not `constellation-monitor-db`), no `restart` policy, started with `--rm` |
| Storage | an **anonymous** data volume on disk, removed with the container; **not** `tmpfs`, because a RAM disk hides the commit cost (WAL flush) that is one of the quantities to measure; never the named volume `postgres_data` |
| Network | port published on `127.0.0.1` only, on a free non-default port (never 5432), or the harness in the same container network without a published port; no outbound connection is needed |
| Credentials | a random password generated for the session and held only in the harness process environment; never read from or written to `.env`; no Space-Track or LL2 credential is set (`SPACETRACK_*`, `LL2_*` unset; the harness refuses to start when one is present) |
| Database name | ends in `_test` and differs from `constellation_monitor` (the rules of `postgres_test_database.py`, F-M15, are applied before any DDL, including `SELECT current_database()` and the server address after connecting) |
| Code | an export of the commit under test (`git archive`) into a scratch directory outside the repository: it contains no `.env` and no untracked files, so `alembic/env.py` (F-M12) cannot load the development configuration; in addition every `DB_*` variable and `DB_PASSWORD` is set explicitly to the throwaway target, so `app.database` (F-M11) can only ever point there |
| Schema | `alembic upgrade head` from that export against the throwaway database, then `alembic current` must report head; no `create_all` (the migration is the real setup, including triggers) |
| Server settings | image defaults, all recorded (10.8.8); measurement-only settings that change statistics and logging, not behaviour: `shared_preload_libraries = pg_stat_statements`, `track_io_timing = on`, `log_lock_waits = on`, `log_checkpoints = on`, `log_autovacuum_min_duration = 0`; one control repetition without them to estimate their overhead |
| Observer | a separate read-only connection that samples statistics (10.8.8); it never writes |
| Teardown | stop the container (removes it and its anonymous volume), verify with `docker ps -a` and `docker volume ls` that nothing with the session's name or label remains, delete the scratch export and the scratch copy of the sample; keep only the result files |

*Refined by 10.8.13 (2026-12-22):* storage location (options O1, O2a, O2b), network isolation without any published port (Unix socket, `--network none`), labelled named volumes instead of anonymous ones so that teardown can be verified, and integrity checks of the protected resources. Where they differ, 10.8.13 is the current proposal.

*Superseded by 10.8.14 (D26, decision 95, 2026-12-22):* the separate pilot environment of 10.8.13 is parked. The measurement environment is now a disposable PostgreSQL test container on the basis of the existing test infrastructure (10.8.14.3), preferably with a size-limited `tmpfs` instead of a disk volume. The objection above against `tmpfs` (it hides the commit cost) still holds as a fact: under 10.8.14 commit and flush costs are explicitly **not** measured on this machine (10.8.14.4). The code-export and `alembic upgrade head` route in the table above is one candidate for building the schema, not a chosen route (10.8.14.5, A8). Where this subsection and 10.8.14 differ, 10.8.14 applies.

What has to be approved before the plan can run (not done here): using
Docker on the measuring machine, and fetching the image if it is not
already present locally (a network action, but no Space-Track or LL2
request).

#### 10.8.3 Test data and database setup [Proposal; availability Existing]

**Sample.** The operator's 71,702-row response (design document 16.11)
is **available locally, outside the repository**: file
`metadata_true_response.json`, 33,643,402 bytes (equal to 16.11), SHA-256
`da955d3d73830ab078a815fd5498dea0109534e8efaf55518c1723195f6c849b`
(computed during this investigation; the file content was not parsed or
changed). It is not in the repository (`data/*` is git-ignored) and must
not be added to it (terms of use, design document section 10). Proposed
handling: copy it read-only into the scratch directory, verify size and
SHA-256 before every measurement session, never modify it, delete the
copy at teardown. Result files contain timings and counts, no row
contents.

**Existing database setup needed.** The migrated schema (10.8.2), one
`external_data_sources` row for `spacetrack` created through
`ExternalDataSourceService.create_data_source` (after WP3 with its
account scope, 4.6), and runs created and started through
`ImportRunService`. Only the services of the commit under test are
used; no table is filled by hand except where a scenario says so
explicitly.

**What is missing today** (no substitute is generated):

| Missing | Effect on the plan |
| --- | --- |
| SATCAT adapter spec (entity `satcat`, fingerprint v1), parser and validation (WP8) | without a registered spec the service runs without fingerprint and entity check (F-M9), so the per-row cost would be too low for rows whose content changed. The storage measurements run only once the adapter spec exists, or with a measurement-only spec that reproduces the documented mapping exactly; results from such a spec are marked as such and repeated with the real adapter |
| WP1 (run lock `FOR NO KEY UPDATE`, `_db_now`, `commit_heartbeat`) | changes the statements per row and the heartbeat behaviour; measurements are taken on a commit with WP1 in place. A measurement before WP1 is only a reference and is labelled as such |
| WP2 schema (`external_catalog_import_outcomes`, `external_catalog_rejected_records`, request register) and step 9 (final transaction) | scenario D's baseline checks and the cost of rejected-row storage (S7) cannot be measured before WP2; until then only the observation part of scenario D runs |
| transaction budget mechanism (O-32f) | strategy C (hard budget) can only be measured with the mechanism; until then the harness records the duration that would have been compared with `W` |
| rejected rows in the sample | 16.11 found none (unique, valid NORAD ids); the rejected-row path is measured with the derived variant of scenario C, not with invented rows |
| a representative full LL2 page | `backend/tests/fixtures/ll2/` holds small fixtures only; the LL2 part of 10.8.6 cannot be measured at full page size with local data |

**Derived data for scenario C** [Proposal]. The imported array is
always the **unchanged** sample. "New", "changed" and "unchanged" are
produced by preparing the **stored state** before the measured run,
through the real service path in an earlier run:

* *unchanged*: the row was stored before with exactly the same content;
* *new*: the row was not stored before (left out of the preparing run);
* *changed*: the row was stored before with a modified copy of its
  content. The genuine row of the sample then has a different canonical
  hash, so it is stored as a new payload and becomes `updated`. **Which
  modification is used is open** (10.8.12.2): lowering `FILE` (the
  earlier proposal) is assessed there as a *synthetic content
  difference* that exercises the storage path, **not** as an
  established realistic change; a realistic changed set needs a second
  genuine full response, which is not available.

The canonicalisation, hash and fingerprint functions are not touched;
only the prepared history differs. Results of the changed class are
labelled with the modification used. The selection of rows per class is
deterministic (a recorded seed over the NORAD ids). Proposed mixes, as
test configurations only: about 15 % changed (the share named in the
documented best practice, design document §6.1 facts), a small share
of new rows, the rest unchanged; plus one mix with a much higher
changed share to show the sensitivity. For the rejected-row variant a
recorded set of positions is marked as rejected by the harness and sent
through `register_failed_record` (and, after WP2, the rejected-row
insert) instead of `register_payload`; the rows themselves are not
altered. The prepared state is saved once as a template database
(`CREATE DATABASE … TEMPLATE …`) inside the throwaway server, so every
repetition starts from an identical state.

#### 10.8.4 Scenarios [Proposal]

Common to all scenarios: the full decoded and validated array is in
memory before the first write (approved order); storage uses
`register_payload` per row under the strategy being measured
(10.8.5); a heartbeat transaction (`commit_heartbeat`, 6.8, or before
WP1 `heartbeat_import_run` + commit) precedes each batch as proposed in
6.11.3 S6; measured quantities per scenario are those of 10.8.8.

| Scenario | Prepared state | Run | Specific questions |
| --- | --- | --- | --- |
| **A. First import** | migrated schema, source, no SATCAT records | one run storing all 71,702 rows | per-row duration of the `CREATED` path and its trend within a transaction (A-M1); savepoints per row (10.8.7); WAL volume; growth of tables and indexes; transaction ids consumed |
| **B. Unchanged repeat** | template after one complete scenario-A run (run completed) | one new run storing the same 71,702 rows | per-row duration of the `UNCHANGED` path (one observation insert per row, no payload, no savepoint in the service); the `first_seen_at`/`last_seen_at` updates; comparison with A (A-M5) |
| **C. Mixed import** | template prepared as in 10.8.3 | one new run with the full sample | per-row duration per outcome (`CREATED`, `UPDATED`, `UNCHANGED`) and the fingerprint comparison on changed rows; rejected-row variant (S7) |
| **D. Failure during storage** | template of A or C; for the baseline part (after WP2) a template with one earlier `validated` outcome | a run in which batch `k` (not the first) fails | see below |

**Scenario D variants** (fault injection only inside the throwaway
database or the harness):

| Variant | Injected fault | Expected under the approved rules (to be confirmed) |
| --- | --- | --- |
| D1 | database error in batch `k`: a temporary trigger in the throwaway database raises on the insert of a chosen observation | batches `1 … k−1` committed (records, payloads, observations, counters); every row of batch `k` absent, including records and payloads created in its savepoints and its counter and heartbeat changes; failure path in a new transaction; run `failed`, `database_error`; no outcome row |
| D2 | Python exception after row `j` of batch `k` (harness hook) | as D1; run `failed` with the category the SATCAT importer maps an unexpected error to (`internal_error` in the LL2 analogue, `importer.py:411-416`) |
| D3 | connection of the importer terminated during batch `k` (`pg_terminate_backend` from the observer) | batch `k` absent; failure path on a new connection; if that also fails, the run stays `running` and `fail-stale` fails it later (`interrupted`) |
| D4 | harness process killed during batch `k` | batch `k` absent; run `running` with an ageing committed heartbeat; `fail-stale` (with a small test threshold) fails it `interrupted`; no outcome row |
| D5 (after WP2) | D1 with an earlier `validated` outcome present | as D1; the earlier outcome stays the latest validated baseline; no `validated` outcome for the failed run; the delta bookmark unchanged (it uses completed runs only) |

Recorded for every variant: which rows exist per table afterwards
(compared with what batches `1 … k−1` should contain), the run status,
category and counters, `records_received` against the committed
observation count, the presence of outcome rows, the time from the
fault to the run's final status, the rollback duration, and the dead
tuples left by the rolled-back batch (A-M7). The result is compared with
decision 66, 10.3, PG-G6, PG-G7, PG-S5 and PG-S6; any difference is
reported as a design finding, not adjusted in the harness.

#### 10.8.5 Batch strategies compared [Proposal; no strategy chosen]

Strategies A–D below correspond to options A–D of 10.7.6. "Max
transaction duration" in strategy C is read as a **hard** budget that
aborts the transaction (O-32f, option 1); a **soft** limit that closes
the batch early and commits is strategy B with a row cap.

| | A. Fixed batch size `N` | B. Time-based batches with row cap | C. Fixed `N` plus maximum transaction duration (hard) | D. One storage transaction |
| --- | --- | --- | --- | --- |
| Advantages | simplest; deterministic batch boundaries; partial results reproducible between runs | bounds the transaction time directly; adapts to scenario, cache state and load | hard bound from the budget, `N` only tunes commit frequency; deterministic boundaries while the database is healthy | fewest commits and heartbeat transactions; observations all or nothing |
| Disadvantages | not a time bound; one `N` may be too large for A and needlessly small for B (A-M5) | boundaries differ between runs; one clock check per row; the cap still needs a value; harder to compare runs | a slow but healthy database fails the run (`transaction_budget_exceeded`), a **new failure cause**; needs the budget mechanism | conflicts with the bounded gap unless the whole storage phase fits `W`; longest hold of the run-row lock; largest unit of work and row-version chain on the run row (F-M5) |
| Heartbeat and stale detection | gap of one batch = `N` × per-row time + commit: bounded only if per-row time is bounded; batch commits carry the heartbeat after WP1 | gap ≈ time limit + one row + commit: closest to a bound, still conditional on the last row and the commit | gap ≤ `W` + overshoot (conditional, 6.11.4); exceeding it ends the run instead of stretching the gap | whole storage phase in one gap; while the transaction is open `fail-stale` skips the run (F-M8), but the committed heartbeat ages and the gap monitor (6.10) reports it |
| Total processing time | `71,702 / N` commits and heartbeat transactions; falls with `N` until per-row effects (A-M1) dominate | depends on the limit; similar to A at the same mean batch size | as A; failed runs waste their whole work | shortest if A-M1 holds, otherwise possibly longest |
| Database load | many small transactions: more commits, WAL flushes and run-row updates across transactions | as A | as A | one long transaction: long-lived snapshot (holds back vacuum horizon), long subtransaction list, long run-row version chain |
| Rollback on a failure | at most one batch of `N` rows | at most one time slice | at most one batch | all stored rows of the run |
| Implementation and recovery | trivial loop; recovery unchanged (`fail-stale`, new attempt on a later day) | monotonic clock check per row plus cap; recovery unchanged | depends on O-32f; recovery unchanged; distinguishing `57014` budget from other errors (6.11.2) | trivial; recovery unchanged, but a crash loses all storage work |

Under every strategy the approved semantics hold: no heartbeat inside a
batch, valid rows of a failed run stay observations, no baseline before
the final transaction (10.7.6). A bulk path (10.7.6 option F) is outside
this comparison and needs its own design decision (10.8.9, criterion 5).

#### 10.8.6 Heartbeat bounds per component [Proposal; no bound calculated]

Starting point: 6.11, in particular segment G5 (HB → data transaction →
commit) and G8 (validation), and the classification of 6.11.4. The table
says which part of one storage transaction can be bounded, by what, and
what a measurement can and cannot contribute.

| Component | Mechanism that could bound it | Status | Kind of bound |
| --- | --- | --- | --- |
| Lock waits in a storage transaction (run row: L-run held by `fail-stale` or another writer of the run; source row: KS-source versus L-source of a concurrent run creation, 10.8.1; unique-index waits for a concurrent insert of the same key) | `lock_timeout = L` per acquisition (O-32d), cancelled with `55P03` | no `lock_timeout` today (F-M13); the source-row pair is not in the lock inventory | **conditional**: bounded by `k · L` once configured and PG-G12 shows `k`; a measurement shows observed waits under the tested contention only |
| SQL execution per statement | `statement_timeout` set from the remaining budget `W` (O-32f option 1) | no mechanism today | **conditional** on O-32f and PG-G9; measured statement durations give a distribution, not a bound |
| Python work between statements: canonicalisation, SHA-256, `json.loads` (F-M4), ORM flush bookkeeping, result objects; the importer's own per-row code | none can interrupt it; a budget only notices it at the next statement | — | **no reliable bound**; per-row maxima can be measured (overshoot of 6.11.4) |
| `COMMIT` | not shown to be covered by `statement_timeout`; depends on WAL flush, storage and the number of subtransaction ids | — | **no reliable bound**; conditional on the storage; measured per batch size |
| Client–server round trips | no client-side timeout for result waits today; TCP keepalive or `tcp_user_timeout` would only end a dead connection | — | **no bound today**; measured as the difference between client-side and server-side statement time |
| JSON decoding of the SATCAT body (S4) | none inside one decoding call; body size not limited | O-32h | **no reliable bound**; the duration for the 33.6 MB sample can be measured, it does not bound future, larger bodies |
| Per-row validation (S5) | heartbeat between rows when the interval has passed | proposal 6.11.3 | **measured value per row**, not a guarantee; G8 = `I + P_row + W` stays conditional |
| LL2: JSON decoding of a page body (G4) and `split_launch` per launch **inside** the page transaction (`importer.py:577-646`), with an unlimited number of payload flights per launch | none | — | **no reliable bound**; cannot be measured at full page size with local data (10.8.3) |

**No guaranteed maximum heartbeat gap is calculated in this plan.** A
measured maximum is an observation under the recorded conditions, never
an upper bound. The formula of 6.11.4 stays the only place where a bound
is computed, and only from components that are proven bounds.

#### 10.8.7 PostgreSQL subtransactions and savepoints [Proposal; effects To measure]

**How many savepoints a SATCAT import can create** (counted from the
code; not measured):

| Path | Service savepoints per row (F-M3) | With a per-row savepoint in the importer (as LL2 per launch) | Full sample |
| --- | --- | --- | --- |
| new record, new payload (scenario A) | 2 | 3 | 143,404 or 215,106 per first import |
| existing record, changed content | 1 | 2 | per changed row |
| existing record, unchanged | 0 | 1 | 0 or 71,702 per control import |
| rejected row (`register_failed_record`) | 0 | 0 or 1 | per rejected row |

Each savepoint costs two extra statements (`SAVEPOINT`, `RELEASE
SAVEPOINT`). Whether the SATCAT importer wraps each row in a savepoint
is itself not decided; what the existing savepoints are for, which
errors need isolation and the consequences of each savepoint strategy
are analysed in 10.8.12.3.

**Relevant PostgreSQL mechanisms** (documented behaviour of PostgreSQL;
how they show up in this code base is [To measure]):

* A subtransaction gets its own transaction id when it first writes or
  locks a row; its parent subtransactions then get one too. Released
  savepoints keep their id until the top-level transaction ends. Every
  such id consumes transaction-id space (relevant for freeze and
  wraparound vacuum, not a limit for the import).
* Each backend caches up to 64 subtransaction ids in shared memory
  (`PGPROC_MAX_CACHED_SUBXIDS`). Beyond that the backend's cache is
  marked as overflowed. This is **not a limit**: the transaction
  continues normally. The consequence is that other sessions taking a
  snapshot while that transaction is open get a "suboverflowed"
  snapshot and, for visibility checks of transaction ids in the
  affected range, look up `pg_subtrans` (an SLRU cache) instead of the
  snapshot array. Under concurrent reads this can cause extra SLRU
  reads and lightweight-lock waits; without concurrent snapshots it
  has little effect. With hot-standby replicas the effects are known to
  be larger; no replica is documented for this project.
* At commit, the status of every subtransaction id is recorded in the
  commit log and the commit record lists them, so commit work grows with
  their number (A-M2).
* Locking the same row (for example the source or run row through
  foreign-key checks, or the run row through `_lock_import_run`) from
  different subtransactions of one transaction can create MultiXacts;
  whether and how often this happens here is unknown.

**With the counts above**, a transaction of scenario A passes 64
subtransaction ids after a few dozen rows; so any batch beyond a few
dozen rows overflows the cache, as LL2 pages already can (10.7.4). Whether
that matters is exactly what has to be measured; it is not assumed to
be a problem.

**Possible effects to investigate, and how** [Proposal]:

| Effect | Measured through |
| --- | --- |
| suboverflowed snapshots in concurrent sessions | the observer and a deliberate concurrent read workload (several sessions running simple reads on the ingestion tables), each with and without an open storage transaction past 64 ids; their query latency compared |
| `pg_subtrans` SLRU activity | `pg_stat_slru` (row for the subtransaction SLRU; name as shown by PostgreSQL 16) deltas per batch: blocks hit/read/written |
| lightweight-lock waits | `pg_stat_activity.wait_event_type = 'LWLock'` sampled by the observer, wait events of the subtransaction SLRU |
| commit cost versus ids per transaction | commit duration per batch against the number of subtransaction ids in it (batch size × savepoints per row) |
| MultiXact creation | `pg_stat_slru` rows of the MultiXact SLRUs; `mxid_age(datminmxid)` before and after |
| transaction-id consumption | transaction id before and after a run (read in separate transactions; their own consumption subtracted) |
| per-row cost of the savepoint statements | statement timings of `SAVEPOINT`/`RELEASE` from the statement listener and `pg_stat_statements` |

Only measurements can establish: whether overflow slows the importer or
other sessions here; whether the commit cost grows noticeably with the
id count; whether MultiXacts appear; and whether a per-row importer
savepoint is affordable. A comparison of batch sizes on both sides of
the overflow point, with and without the concurrent read workload, is
part of the grid (10.8.8).

#### 10.8.8 Measurement protocol [Proposal]

**Variables per scenario**

| Group | Variables |
| --- | --- |
| Per row | client-side duration of `register_payload` (monotonic clock, nanoseconds), outcome, position in its batch; split into Python time before the first statement (F-M4), time per statement (SQLAlchemy cursor-execute events), Python gaps between statements |
| Per transaction | duration from the first statement to before `COMMIT`; `COMMIT` duration; rows; savepoints and subtransaction ids; WAL bytes (LSN difference); duration of the preceding heartbeat transaction; for strategy B the time at which the batch was closed |
| Per run | total storage time; total run time including decoding and validation; JSON decoding time; validation time and per-row maximum; observed heartbeat gaps (observer polling the committed `heartbeat_at` at a fixed short interval) |
| Database load | container CPU time; `pg_stat_database` deltas (commits, rollbacks, blocks read/hit, tuples inserted/updated, temp files); `pg_stat_wal`; `pg_stat_io`; `pg_stat_statements` per statement; `pg_stat_slru`; sampled lock waits (`pg_locks`, `pg_stat_activity`); size of tables and indexes before and after; `n_dead_tup` and HOT updates of `import_runs` (F-M5); checkpoints and autovacuum runs during the measurement (server log) |
| Memory | peak RSS of the harness process; RSS after decoding, after validation and per batch; size of the session's identity map per batch; memory of the PostgreSQL backend (container) |

**Grid** (test configurations, **not** candidate values): strategy A and
C at batch sizes spaced geometrically over the whole range from one row
to all rows (for example a factor of about 3 between neighbours), with
extra points on both sides of the subtransaction-overflow point derived
from 10.8.7; strategy B at a few time limits spaced geometrically, each
with a row cap equal to the largest grid size; strategy D once per
scenario with a stop after a recorded maximum duration. First a coarse
pass with one repetition per point, then the full repetitions for every
point; points are never dropped because of their result.

**Repetitions.** Per configuration and scenario: one discarded warm-up
run, then at least 5 measured warm runs; at least 3 cold runs for
scenarios A and B. If the coefficient of variation of the total storage
time exceeds 10 % or the per-repetition maximum transaction duration
differs by more than 25 %, increase to 10. The order of configurations
is randomised per round (seed recorded) to spread drift over the grid.

**Cold and warm cache.** *Cold*: the container restarted (empty shared
buffers) and, where the host allows it, the operating-system page cache
dropped; recorded whether this was possible (in WSL2 the page cache
belongs to the virtual machine). *Warm*: the same template restored and
the same run repeated directly after the warm-up. Before each repetition:
the template copied to a fresh database, `CHECKPOINT`, statistics
counters reset, and a recorded wait for autovacuum to be idle.
`VACUUM (ANALYZE)` after preparing a template is part of the template
and recorded; one variant without it shows the effect of fresh
statistics.

**Reproducibility.** All parameters in one configuration file stored
with the results; the sample's SHA-256 checked; the commit under test
and the harness version recorded; deterministic data derivation
(seeded); templates instead of re-preparing; raw per-row and
per-transaction data kept (not only summaries), with a summary script
that recomputes every reported number from the raw data.

**Environment record.** Git commit and whether the export was clean;
harness version; Python and package versions; PostgreSQL `version()`,
image digest and every non-default setting plus `shared_buffers`,
`work_mem`, `wal_level`, `synchronous_commit`, `fsync`,
`full_page_writes`, `wal_buffers`, `max_wal_size`, `checkpoint_timeout`,
autovacuum settings; host CPU model and cores, RAM, operating system,
kernel, WSL2 and Docker versions, storage type and file system of the
data volume; other load on the host; date and time; client–server
round-trip time measured with a trivial query.

**Outliers.** Nothing is deleted. A value above the third quartile plus
three interquartile ranges is flagged and checked against the server
log and the samples (checkpoint, autovacuum, host activity). A
repetition with an identified external disturbance may be repeated, but
both are kept and reported. Maxima are never discarded for the
heartbeat analysis, because the gap concerns the worst case. Results
from this environment hold for this environment: the production
environment is not documented (F-M16), so conclusions are stated as
measured here and repeated on production-like hardware when it becomes
known. Which conclusions the WSL2 development machine can and cannot
support, and the proposed phasing, are in 10.8.12.4.

#### 10.8.9 Decision criteria [Proposal; thresholds To decide before measuring]

The owner fixes the thresholds below **before** the measurements run, so
that the result cannot shape the criterion: `W` (O-32f) or, while it is
open, the admissible maximum of 6.11.4; a fraction `f` of `W` that one
storage transaction may use under normal conditions; the acceptable
total storage time `T_store` of a full import; and the acceptable
database load (for example no lock wait above `L` for other sessions,
no measurable slowdown of concurrent reads).

1. **A fixed row limit is necessary** when strategy D (or a very large
   `N`) exceeds `f · W` in any scenario or cache state, or when the
   measurements show a cost that grows with the rows per transaction
   (A-M1, run-row versions, commit cost per id count, rollback dead
   tuples, session memory) independently of time.
2. **A time limit is necessary** when no single `N` keeps the maximum
   transaction duration of every scenario and cache state below `f · W`
   while staying within `T_store`, or when the ratio of the maximum to
   the median transaction duration at a fixed `N` is so large that a row
   count cannot keep the margin.
3. **Both are necessary** when criterion 2 holds and, in addition, a
   row cap is needed for a reason of criterion 1 that time alone does
   not cover (rollback size, subtransaction ids, run-row versions,
   memory).
4. **The existing storage service stays suitable** when, for at least
   one configuration of strategies A–C: the per-row cost does not grow
   with the position in the batch beyond a stated tolerance; the total
   storage time of scenarios A, B and C is within `T_store`; the
   database-load thresholds hold; the observed heartbeat gap during
   storage stays below the gap allowance that 6.11.4 leaves for G5; and
   scenario D behaves exactly as the approved rules say.
5. **A separate bulk storage strategy should be considered** (10.7.6
   option F; its own design decision) when criterion 4 fails for every
   configuration, in particular when `T_store` cannot be met or round
   trips dominate the per-row time. Such a strategy must keep the
   approved semantics: per-row outcomes and counters, fingerprint
   equivalence against the current payload, immutability, one
   observation per record and run, partial results only as observations
   of a failed run, and the baseline only in the final transaction.

Constraints on every option [Approved]: the service does not commit (the
caller owns transactions); observations committed before a later
failure stay; a failed full import produces no baseline; only a fully
validated import can replace the valid baseline; existing commit
boundaries (LL2 pages, lookup phase B, the SATCAT final transaction) are
not changed implicitly by any choice made for SATCAT storage.

#### 10.8.10 Results needed before O-19 and O-32g can be closed

1. The thresholds of 10.8.9 fixed by the owner before measuring, and
   the choices that change what is measured: the *changed* modification
   of scenario C (Q6), the savepoint strategy or the strategies to be
   compared (Q7), and the handling of unstorable valid rows (Q8).
2. Scenarios A, B and C measured on a commit with WP1 in place and with
   the real SATCAT adapter spec (or a marked measurement spec repeated
   later), over the full grid, with the repetitions and environment
   record of 10.8.8; timing results that decide capacity (comparison
   with `W`, `T_store`, commit cost) from phase 3 of 10.8.12.4 (a
   production-like environment), unless the owner explicitly accepts
   another environment as representative.
3. Per configuration: the distribution of per-row duration per outcome,
   its trend within a batch, the maximum transaction and commit
   durations, total storage time, database load and peak memory.
4. The savepoint and subtransaction measurements of 10.8.7, with and
   without concurrent reads.
5. Scenario D1–D4 results compared with the approved rules, and D5 once
   WP2 exists; every deviation resolved as a design finding.
6. The observed heartbeat gaps during storage compared with the
   allowance of 6.11.4, together with the decision on O-32f (the budget
   decides whether strategy C exists and what `W` is).
7. An assessment against criteria 1–5 of 10.8.9, presented to the owner
   with the raw data; then the owner's choice of strategy and value(s).

Until all seven exist, O-19 and O-32g stay **To decide**, and no batch
size or time limit appears in code, configuration or this document as a
decided value.

#### 10.8.11 Open questions arising from this plan [To decide]

Status after the pre-investigations of 10.8.12 (read-only; nothing
decided). The column "Ordered in" refers to the primary entry in 13.1,
which orders all open points by decision moment; Q3 and Q4 are no
longer separate questions (13.1.5).

| # | Question | Status | Ordered in |
| --- | --- | --- | --- |
| Q1 | Is the WSL2 development host acceptable as measuring machine? | **resolved in part by D26** (decision 95, items 4 and 5): phases 1 and 2 on a disposable PostgreSQL test container on this host, logical results and indicative timings only; phase 3 only if the results give cause. Remaining: what "production-like" means (B9, Q10), and any explicit statement that another environment is representative (A7). *Earlier status:* investigated (10.8.12.4) | A7, B9 |
| Q2 | May the harness register a measurement-only SATCAT adapter spec before WP8? | **superseded by D26** (decision 95, item 3): SATCAT measurements are prepared only after the real adapter and importer exist (WP8), so no measurement-only spec is used. The fingerprint question stays open separately as Q11. *Earlier status:* open, not investigated | — (was A4) |
| Q3 | Does the SATCAT importer wrap each row in its own savepoint? | **investigated** (10.8.12.3): not required by any approved rule, under conditions; the choice stays open (Q7) | B6 (as Q7) |
| Q4 | Can a storage transaction wait for a concurrent run-creation attempt through the source row? | **answered from the code** (10.8.12.1): yes, in both directions, without a deadlock cycle in the existing paths; 6.1–6.3 completed; the PostgreSQL behaviour still to be proven (PG-L13, PG-L14 proposed) | B5 (proofs only) |
| Q5 | Thresholds of 10.8.9 (`f`, `T_store`, load criteria) and their owner | open | A6 |
| Q6 | Which modification produces the *changed* class of scenario C? | **new** (10.8.12.2): `FILE` lowering only as a labelled synthetic difference, a rename variant, or wait for a second genuine response; owner choice | A5; C1 |
| Q7 | Savepoint strategy of the SATCAT importer (S0, S1, S2 of 10.8.12.3) | **new**; open | B6 |
| Q8 | How is a validated row handled that cannot be stored, e.g. a NUL character or a non-finite number that rules 1–8 do not catch (10.8.12.3)? | **new**; no approved rule covers it; extending the rejection categories would change the approved rule set and the proposed CHECK list of 3.7 | B7; C6 |
| Q9 | Does run creation (L-source) get a lock timeout or `NOWAIT`, and which message and category does a timeout produce instead of the "active run" refusal (10.8.12.1)? | **new**; 6.11.2 does not list run creation | B5 |
| Q10 | Description of the target production environment (host, storage, PostgreSQL configuration, client placement) | **new** (10.8.12.4); missing in the repository | B9 |
| Q11 | Definition of the `satcat` fingerprint v1: the design document (§4) proposes "the complete content", which was never approved; whether provenance such as `FILE` belongs in it decides what a `FILE`-only difference means (Q6) | **new** (13.1, 2026-12-22); open until enough real data exists (C1, C2); synthetic changes do not settle it | A4 (provisional); C1, C2 |

#### 10.8.12 Pre-investigations before the benchmarks (read-only, 2026-12-22) [Existing analysis unless marked]

Basis: repository at HEAD `44765a9` (code identical to `3444cce`; only documentation changed in between), read only. No test, measurement,
benchmark, database, container or API action was carried out; no code,
configuration, migration or the SATCAT sample was changed. Statements
are marked as in the document header; "[To verify]" marks PostgreSQL or
SQLAlchemy behaviour that still has to be shown in this code base.

##### 10.8.12.1 Locks and concurrency around storage

**Locks per code path, in acquisition order** [Existing, from the code;
lock modes of FK checks: see point 6]:

| Path | Locks, in order | Held until |
| --- | --- | --- |
| P1 run creation, LL2 `run` (`importer.py:276-319`) | 1. L-source `FOR UPDATE` (`_lock_source`, `importer.py:741-755`); 2. plain reads (`_refuse_active_run`, `find_checkpoint`); 3. `INSERT import_runs` → KS-source (covered by its own L-source); 4. `start_import_run`: `_lock_import_run` on its own new row, `UPDATE` | commit (`importer.py:318`); on refusal the exception leaves the session block and the session closes, which rolls back and releases L-source |
| P2 retry, LL2 `retry` (`importer.py:321-345`) | L-source; `_refuse_active_run`; `retry_import_run`: L-run `FOR UPDATE` on the **failed** run (`ingestion_service.py:393`); `INSERT` of the new attempt → KS-source and KS on the failed run (FK `fk_import_runs_retry_of_same_source`); `start_import_run` on the new row | commit |
| P3 storage per row, `register_payload` (`ingestion_service.py:845-970`) | L-run (`FOR UPDATE` today, `FOR NO KEY UPDATE` after WP1); new record: `SAVEPOINT`, `INSERT external_records` → KS-source, `RELEASE`; new payload: `SAVEPOINT`, `INSERT external_record_payloads` → KS-record (composite FK) and KS-source, `RELEASE`; `INSERT external_record_observations` → KS-record, KS-run (own L-run is stronger), KS-payload, KS-source; `UPDATE external_records` (`first_seen_at`/`last_seen_at`, no key column) → implicit `FOR NO KEY UPDATE` on the record row; `UPDATE import_runs` (counters, heartbeat; no key column) | end of the caller's transaction (batch or page commit, or rollback) |
| P4 rejected row, `register_failed_record` (`ingestion_service.py:505-526`); after WP2 plus the rejected-row insert (3.7) | L-run; `UPDATE import_runs`; [WP2] `INSERT external_catalog_rejected_records` → KS-run, KS-req (3.7 has no FK to the source) | as P3 |
| P5 heartbeat (`heartbeat_import_run` + commit; after WP1 `commit_heartbeat`, 6.8) | L-run; `UPDATE import_runs` | its own short commit |
| P6 completion and failure (`complete_import_run`, `fail_import_run`; SATCAT step 9 adds the outcome insert: KS-run, KS-req) | L-run; `UPDATE import_runs` | commit |
| P7 `fail-stale` today (`ingestion_service.py:619-658`, `commands.py:296-308`) | one statement locks all candidates `FOR UPDATE SKIP LOCKED`, then `UPDATE` per run | one transaction |
| P7′ `fail-stale` proposed (7.1) | L-scope `FOR UPDATE`; L-run `FOR NO KEY UPDATE SKIP LOCKED`; `UPDATE` request rows; `UPDATE import_runs`; no source lock in 3.5.3 | one transaction per run |
| P8 source registration (`create_data_source`; after WP3 with its link, 4.6) | plain read of the key; `INSERT external_data_sources` (a **new** row); [WP3] link insert → KS on its own new source row, KS-scope; deferred trigger at commit reads only (4.2) | commit |
| P9 register transactions (section 5) | plan: `INSERT` request → KS-run, KS-link, KS-req; gate and finalisation: L-scope, `UPDATE` request (L-req) | short, no HTTP inside |
| P10 reads (admin API, `find_stale_import_runs`, status) | no row lock (MVCC snapshot) | — |

No application code updates or deletes an `external_data_sources` row
(search of `backend/app`, HEAD `44765a9`); the only `FOR UPDATE` on that
row is `_lock_source`.

**Lock matrix** (pairs of concurrent transactions; "same source" unless
stated):

| Pair | Shared row | Held mode → requested mode | Conflict? | Who waits | Deadlock cycle in existing paths? |
| --- | --- | --- | --- | --- | --- |
| P3/P4 holds, P1/P2 requests | source row | KS-source (P3, from its first FK check in the transaction) → `FOR UPDATE` | **yes** | P1/P2 waits until the storage transaction ends (up to one batch; strategy D: the whole storage phase), only to be refused afterwards (`_refuse_active_run`) | no: P1/P2 holds nothing while waiting |
| P1/P2 holds, P3 requests | source row | `FOR UPDATE` → KS-source | **yes** | P3 waits for the rest of P1/P2 (reads and refusal; no HTTP), holding its L-run | no: P1/P2 never requests the running run's row (it refuses first; P2 locks only a *failed* run, after the refusal check) |
| P3 holds, P7 requests | run row | L-run → `FOR UPDATE` / `FOR NO KEY UPDATE` with `SKIP LOCKED` | yes | nobody: P7 skips the run (`SKIP LOCKED`) | no |
| P7 holds, P3/P5 requests | run row | `FOR UPDATE` / `FOR NO KEY UPDATE` → L-run | yes | P3/P5 waits until P7 commits, then finds the run `failed` and raises `ServiceConflictError` (existing test `test_registration_waiting_for_a_failing_run_is_refused`) | no: P7 never waits for the run |
| P3 holds, P9 plan requests | run row | L-run → KS-run | today yes (`FOR UPDATE`), after WP1 no | today the plan would wait (the D16 hang); during SATCAT storage the importer itself plans no request | no |
| P3 holds, P8 requests | — | P8 inserts a new source row; the existing source row is not locked | no | — | — |
| P3 (source A) vs anything of source B | — | different source and run rows | no | — | — |
| P3 vs P5, P6 of the same run | — | same session, sequential | — | — | — |
| P3 vs a second P3 of the same source | record and payload rows, unique indexes | KS compatible; unique-key insert races resolved in savepoints | possible | excluded by "one active run per source", which is checked in code under L-source, not by a database constraint | not analysed further (excluded) |

**Answers.**

1. *Locks per path*: table above.
2. *Order*: run creation takes **source → (failed run) → new run**;
   storage takes **run → source (KS) → record → payload**. The orders
   are opposite on the pair run/source, but run creation never locks the
   row of the *running* run, and storage never requests `FOR UPDATE` on
   the source, so no cycle forms. This relies on two invariants of the
   existing code that the Space-Track importer must keep: (a) run
   creation checks for an active run (`_refuse_active_run`) before it
   locks any run row; (b) no path takes `FOR UPDATE` on the source after
   it holds L-run. Neither invariant is enforced by the database.
3. *Blocking and deadlock*: blocking yes (pairs above); a deadlock cycle
   is not possible in the existing paths under invariants (a) and (b).
   PostgreSQL would detect a deadlock and abort one transaction
   (documented), but that is a detection, not a design guarantee.
4. *Can storage wait for a run-creation attempt?* Yes. A storage
   transaction waits when a run-creation or retry attempt for the same
   source holds L-source at the moment the storage transaction first
   checks a foreign key to the source; the wait lasts for the rest of
   that attempt (database work only, short, but without a time bound
   today). The reverse is the longer wait: the attempt waits for the
   whole open storage transaction before it can even refuse. Who can
   cause it: an operator or scheduler starting a second run or a retry
   of the same source, for example a scheduled SATCAT delta while a
   control import is storing (run creation, step 1 of 10.2, precedes
   the gate).
5. *Effect on heartbeat and stale detection*: a storage transaction
   that waits on L-source makes segment G5 longer by that wait, and the
   committed heartbeat ages meanwhile; `fail-stale` cannot fail the run
   during the wait, because the waiting storage transaction holds L-run
   (`SKIP LOCKED`), so there is no false recovery; the gap monitor of
   6.10 may still report the gap. The waiting run-creation attempt does
   not affect the storing run's heartbeat. With a lock timeout on run
   creation (not listed in 6.11.2) the attempt would end with `55P03`
   instead of the "active run" refusal; message and category are not
   designed (Q9). With strategy D the attempt blocks for the whole
   storage phase.
6. *Documented facts versus behaviour to verify*:

   | Statement | Status |
   | --- | --- |
   | The four row-lock modes and their conflict table; row locks held until the end of the transaction; `SKIP LOCKED` and `NOWAIT` semantics | documented (PostgreSQL manual, "Explicit Locking", row-level locks; `SELECT … FOR UPDATE`) |
   | An `UPDATE` that changes no column of a unique index usable by a foreign key takes `FOR NO KEY UPDATE`; `DELETE` and key-changing updates take `FOR UPDATE` | documented (same chapter) |
   | A lock acquired after a savepoint is released when the transaction rolls back to that savepoint | documented (same chapter) |
   | `lock_timeout` applies per lock acquisition attempt; deadlocks are detected after `deadlock_timeout` and one transaction is aborted | documented (configuration and locking chapters) |
   | Foreign-key checks on `INSERT` lock the referenced row `FOR KEY SHARE` | PostgreSQL implementation behaviour (referential-integrity triggers); **[To verify]** in this code base |
   | A second `FOR KEY SHARE` on a row that the same transaction (or one of its released subtransactions) already locks does not wait | **[To verify]** |
   | Whether a new `FOR KEY SHARE` request from another transaction queues behind a waiting `FOR UPDATE` request | **[To verify]**; relevant only for third sessions |
   | Whether locks taken by different subtransactions on the same row create MultiXacts here | **[To verify]** (10.8.7) |
   | `Session.close()` after an exception rolls back and releases L-source | SQLAlchemy documented behaviour; relied on by P1/P2 refusals |

**Proposed PostgreSQL proofs** [Proposal; none written or run]: PG-L13:
session A opens a storage transaction (one `register_payload`), session
B runs LL2 `run` for the same source → B waits (`pg_stat_activity`,
`wait_event_type = 'Lock'`) until A commits, then refuses with the
active-run message; negative control with a different source (no
wait). PG-L14: session B holds L-source in an open transaction, session
A stores a row → A waits until B ends; no deadlock in either order;
with `lock_timeout` set, the waiting side fails with `55P03`. They join
the matrix of 6.6 and the WP1 proofs only if the owner accepts them.

##### 10.8.12.2 Mixed SATCAT test data: which fields can change

**Classification of the 24 `satcat` fields** (16.4; status marker per
statement):

| Class | Fields | Basis |
| --- | --- | --- |
| Record identity | `NORAD_CAT_ID` (canonical value = `external_id`, §4) | [approved] mapping |
| Alias of the identity | `OBJECT_NUMBER` (nullable; must not be used as fallback identity) | [modeldef], 16.4; equality observed in all 71,702 rows [response] |
| International designator and its parts | `INTLDES`, alias `OBJECT_ID`; `LAUNCH_YEAR`, `LAUNCH_NUM`, `LAUNCH_PIECE` | aliases observed equal [response]; that the three parts derive from `INTLDES` is inferred from the observed values, not documented |
| Provenance / delivery metadata | `FILE` (upload file number, the documented delta key), `CURRENT` (vestigial flag, all `"Y"`) | [doc-auth], [modeldef], 16.4 |
| Event dates (not change timestamps) | `LAUNCH`, `DECAY` | [modeldef]; `satcat` has **no** change timestamp |
| Name | `SATNAME`, alias `OBJECT_NAME` | renaming after positive identification is documented as a kind of change of object names (FAQ, 16.7) [doc-auth] |
| Descriptive and orbital values | `OBJECT_TYPE`, `COUNTRY`, `SITE`, `PERIOD`, `INCLINATION`, `APOGEE`, `PERIGEE`, `COMMENT`, `COMMENTCODE`, `RCSVALUE`, `RCS_SIZE` | [modeldef] only; **no documented change semantics** in the repository |

The documentation in the repository states that records change ("the
15% of records that have changed") and that `FILE` is the key for
fetching them, but not which fields change, how often, or whether every
change raises `FILE` (§6.1, [assumption]).

**Answers.**

1. *Is lowering `FILE` in the stored copy a semantically valid change?*
   It is a valid **content difference** for the storage code (the
   canonical hash differs, so a new payload is stored and the outcome is
   `updated`). It is **not an established realistic change**: the
   stored copy then says "the same row, identical except that it was
   delivered in an earlier file". Whether Space-Track delivers unchanged
   rows again under a new `FILE` is not documented (the 36,650 rows with
   `FILE` 9552 in 16.11 are an observation without conclusion), and
   `FILE` is provenance, precisely the kind of field a future
   fingerprint might exclude; then the same test would measure the
   fingerprint-equivalence path (`unchanged`) instead. Conclusion:
   usable only as a labelled synthetic difference.
2. *Fields suitable for a realistic changed-record test*: on the
   evidence in the repository, **no semantically substantiated field
   change can be established** apart from the *kind* "rename" (`SATNAME`
   together with `OBJECT_NAME`, keeping the observed alias equality), and
   for a rename neither frequency nor values are known, so its values
   would be synthetic as well. No other change scenario is assumed here.
   A realistic changed set requires a second genuine full response of a
   later day (not available; obtaining one is an operator action within
   the one-request-per-day rule, outside this plan).
3. *Identity, provenance, timestamps, derived metadata*: table above.
   Fields that must never be modified in a prepared copy: the identity
   and its alias (a different `NORAD_CAT_ID` makes a different record,
   not a changed one), and one side of an alias pair or a derived part
   alone (that produces combinations never observed).
4. *Preparing a mixed set without changing the sample*: the imported
   array is always the byte-identical sample (size and SHA-256 checked
   before and after each session, 10.8.3); differences exist only in the
   **prepared stored state** inside the throwaway database, written
   through the real service path in a preparing run; the modified
   copies are produced in memory or in scratch files, never in the
   original file.
5. *Reproducible classification*: a manifest assigns every canonical
   NORAD id to *new*, *unchanged* or *changed* by a deterministic
   function of the id and a recorded seed (for example a SHA-256 of seed
   and id compared with the class shares); the manifest is stored with
   its SHA-256. After each run the per-record outcome (`created`,
   `updated`, `unchanged`, from observations and payloads per record)
   is reconciled with the manifest; any difference invalidates the
   repetition.
6. *Effects on fingerprints and payload deduplication*: payloads are
   deduplicated per record by `(external_record_id, payload_hash)`, so
   a modified copy never collides with another record. With the
   proposed `satcat` fingerprint v1 (complete content, §4) the
   equivalence check runs for every changed row (it is evaluated only
   when no payload with the exact hash exists), computes two
   fingerprints and never matches; the row gets a new payload (one
   savepoint) and `updated` (no `source_updated_at`, later
   `retrieved_at`, same trigger type). Any modification of a field that
   the fingerprint includes exercises the same path at almost the same
   payload size, so for the storage measurement the field choice
   matters only through the fingerprint definition. If a preparing run
   is completed with an outcome row (after WP2), it creates a validated
   baseline of prepared data in the throwaway database: it must be
   labelled, or the state is prepared without an outcome row; the
   derived delta bookmark changes only if every row with the highest
   `FILE` is modified.

##### 10.8.12.3 Savepoints and error isolation

**Existing service guarantees** [Existing, docstrings and code]: the
caller owns the transaction (services only flush); identity creation is
idempotent; a concurrent insert of the same record or payload is
resolved inside a savepoint (`IntegrityError` → re-read); content is
stored once per record and hash; the same content of a record observed
again in the same run is a `DUPLICATE` and not counted. **Not
guaranteed** (no docstring or test states it): that a failing call
leaves no write behind. The two service savepoints exist for the
unique-key race, not for error isolation. The LL2 importer adds its own
savepoints per launch and per payload flight to isolate
`ServiceValidationError` and `SubjectConflictError` per flight and per
launch (`importer.py:593-633`).

**Where `register_payload` can fail, relative to its writes** [Existing,
code order; SQLAlchemy and PostgreSQL behaviour as noted]:

| Failure | Raised | Writes of this call before it | Transaction afterwards |
| --- | --- | --- | --- |
| run missing / not running (`ServiceNotFoundError`, `ServiceConflictError`) | at or after the run lock | none (only the row lock) | usable |
| `ServiceValidationError`: retrieval before start, undeclared entity type, unknown fingerprint version, payload not an object, non-finite number, NUL character, non-string key | after the run lock, before the first write | none | usable |
| `SubjectConflictError` | before any write of this call (existing record), or after a rolled-back savepoint (race) | none persisted | usable |
| `ServiceConflictError` from `_flush` (an `IntegrityError` on the observation insert or the final flush) | after the record and payload inserts (released savepoints) | record and payload rows of this call | **aborted** in PostgreSQL; the session must roll back (SQLAlchemy documented behaviour): the whole transaction is lost |
| other database errors (connection loss, `55P03`, `57014`, `restrict_violation` from `import_runs_guard_update`) | anywhere | possibly some | **aborted** |
| a Python exception between two writes (a bug, `MemoryError`) | possibly after the inserts | possibly record or payload without observation | not aborted in PostgreSQL, but holding a partial row |

"Usable" here follows from the code order at HEAD `44765a9`; it is not
a documented contract.

**Approved SATCAT rules relevant to isolation** [Approved]: row-level
rejections (missing, invalid or duplicate `NORAD_CAT_ID`, row not an
object) are decided in step 6, **before** any write, and stored through
the rejected-row path, not through `register_payload` (§6.1 A.5, A.7);
field anomalies are warnings on a valid row; a run-level failure rolls
back the current transaction and leaves earlier committed observations
(decision 66); the outcome's counts equal what is registered as
observations and rejected rows (§6.1 A.6).

**Answers.**

1. *Savepoints per path today*: new record 1, new payload 1, so 2 for a
   new record with new content, 1 for a changed existing record, 0 for
   an unchanged one and for `register_failed_record` (10.8.7).
2. *Errors to isolate per record*: only the approved row-level
   rejections, and they are isolated **before** storage, not by a
   savepoint. **Gap**: a row that passes rules 1–8 but cannot be
   canonicalised (a NUL character in a string, or `NaN`/`Infinity`,
   which Python's decoder accepts by default) is covered by no approved
   rule and by none of the rejection categories proposed in 3.7 (Q8).
3. *Errors that must roll back the whole storage transaction*: every
   database error (the transaction is aborted anyway), a run that is no
   longer `running`, lock and budget timeouts (6.11.2), a
   `SubjectConflictError` (impossible under the mapping subject =
   identity, so an invariant violation) and every unexpected exception.
   A valid row cannot silently disappear from a completing run, because
   of the count equality of §6.1 A.6. For database errors the rollback
   follows from PostgreSQL (the transaction is aborted) unless a
   savepoint isolates the row; that the whole batch is rolled back in
   every case, and that no partial storage within a failed batch is
   accepted, is a **Proposal, not approved** (working hypothesis of
   13.1.2).
4. *Is a separate savepoint per SATCAT row necessary?* Not for any
   approved rule: all approved row-level isolation happens before
   storage. It becomes necessary only if a new rule says that a
   storage-time failure of a valid row is isolated and the batch
   continues (category, counting and outcome effect would all have to
   be decided), or if the importer is meant to catch unexpected
   exceptions per row and continue. Both are implementation or design
   choices, not decided.
5. *Can `register_payload` be used safely without an extra savepoint?*
   Yes, if the caller treats **every** exception from it as fatal for
   the transaction (rollback, then the failure path), or accepts as
   non-fatal only the pre-write errors of the table above and either
   relies on the code order (then that order must become a stated and
   tested property of the service) or prevents those errors by step 6.
   Under these conditions no partial row can be committed: an aborted
   transaction cannot commit, and a Python exception leads to a
   rollback.
6. *Consequences of the savepoint strategies* (none chosen):

   | | S0: no importer savepoint, every exception fatal for the batch | S1: one savepoint per row (as LL2 per launch) | S2: S0, plus pre-write errors prevented or explicitly classified in step 6 |
   | --- | --- | --- | --- |
   | Error isolation | none at storage; batch rollback, run failed (decision 66) | row atomicity; continuing the batch needs a new rule (Q8) | as S0; fewer storage-time failures |
   | Subtransactions | 2 / 1 / 0 per row (scenarios A / changed / B) | +1 per row in every scenario; scenario B goes from 0 to one id per row, so the 64-id cache overflows after 64 rows of a control import | as S0 |
   | Transaction duration | baseline | +2 statements per row (`SAVEPOINT`, `RELEASE`) and the subtransaction bookkeeping; size **[To measure]** | as S0, plus validation work in step 6 (outside the transaction) |
   | Database load | baseline | more subtransaction ids per commit, possibly more `pg_subtrans` and MultiXact activity under concurrent reads **[To measure]** | as S0 |
   | Partially stored observations | only whole batches (approved semantics) | if rows were skipped and the batch committed, a batch would hold an incomplete set; the run could then not complete with a baseline without a new rule | only whole batches |

##### 10.8.12.4 Measurement environment: WSL2 or production-like

**The current development host** [Existing, read-only inspection on
2026-12-22, no container or database action]: WSL2, kernel
`6.18.58.1-microsoft-standard-WSL2`; 12 logical CPUs (AMD Ryzen 5 2600,
6 cores with SMT); 7.7 GiB memory for the WSL2 virtual machine, about
5 GiB of it page cache at inspection time; root file system ext4 on the
WSL2 virtual disk; the Windows drive `C:` mounted through 9p at
`/mnt/c`, 99 % full (about 9.7 GB free), and the SATCAT sample lies on
it; Python 3.12.3. Not checked, because it would need a container
action: whether Docker runs inside WSL2 or as Docker Desktop, where its
data lives, and whether the image is present. *Established later by
read-only inspection (10.8.13.1):* Docker Desktop, with its data disk
on `C:`; the image is present locally.

| Aspect | WSL2 development host | Production-like Linux environment |
| --- | --- | --- |
| PostgreSQL version and configuration | the image of `docker-compose.yml` (PostgreSQL 16) with image defaults; can match a planned configuration, but none is documented | PostgreSQL 16 with the configuration planned for production (Q10) |
| Storage and commit behaviour | virtual disk on the Windows host; whether flushes from the VM reach stable storage, and how fast, depends on Hyper-V and host caching, not verified; Docker storage may add a layer; `C:` almost full | the storage class of production with verified flush behaviour; commit cost representative |
| CPU and memory | shared with Windows and its background load, dynamic frequency, SMT; 7.7 GiB for the VM, shared by PostgreSQL, harness and page cache | dedicated or known-shared resources of the production size |
| Container and virtualisation | Hyper-V VM, possibly a second Docker VM, port forwarding | as production (bare metal, VM or container, as deployed) |
| Network and round trips | loopback inside the VM, or a forwarded port: round trips smaller than or different from production; client placement in production unknown | client and server placed as in production |
| Cache behaviour | page cache inside the VM can be dropped as root, but the host may cache the virtual disk too: "cold" is not fully cold | cold and warm states controllable as documented |
| Reproducibility | noisy (host activity, power management); repeatable within a session at best | repeatable with a dedicated machine |

**What each environment can support.**

* *WSL2, can support*: correctness of scenario D; logical quantities
  that do not depend on speed: statements per row, savepoints and
  subtransaction ids per transaction, MultiXact occurrence, rows and
  index growth, WAL bytes per row (with the same `full_page_writes` and
  checkpoint state), row versions on the run row; Python memory of
  decoding and validation; trends within one environment (per-row cost
  versus position in the batch, relative order of strategies and batch
  sizes, ratio between scenarios, overhead of a per-row savepoint) as
  **indicative** results.
* *WSL2, cannot support*: absolute durations to compare with `W` or
  `T_store`; commit cost; heartbeat-gap compliance in production;
  capacity statements; any value for O-19/O-32g that depends on time.
* *Production-like, can support*: the capacity conclusions above,
  provided its configuration and placement are recorded and match the
  production description.

**Proposed phasing** [Proposal]:

| Phase | Where | Content | Status of results |
| --- | --- | --- | --- |
| 0 | — | prerequisites: thresholds of 10.8.9 (Q5), description of the production environment (Q10), WP1, adapter spec (Q2; superseded by D26: the real adapter of WP8), choices Q6–Q8 | decisions, no measurement |
| 1 | WSL2 | logical and correctness measurements (scenario D; counts, ids, WAL bytes, growth, memory) | valid as logical facts |
| 2 | WSL2 | coarse timing grid of 10.8.8 to locate trends and to discard strategies that fail on logical grounds | **indicative only** |
| 3 | production-like Linux | full grid with repetitions for the remaining strategies, cold and warm | **definitive** for capacity, for that environment |
| 4 | — | assessment against 10.8.9 by the owner; O-19 and O-32g decided only then | decision |

Without a production description (Q10), phase 3 cannot be defined, and
O-19 and O-32g cannot be closed on capacity grounds unless the owner
explicitly declares another environment representative. Practical
points for phases 1 and 2: copy the sample from `/mnt/c` (9p) into the
Linux file system before a session (reading only; the original is not
changed), and check the free space of the drive that holds the Docker
data before creating any volume. *Correction (10.8.13.1):* the WSL2
Linux file system is itself a virtual disk stored on `C:`, so copying
into it does not move data off `C:`.

*Update (10.8.14, D26, decision 95, 2026-12-22):* phases 1 and 2 are now planned on a
disposable PostgreSQL test container on the basis of the existing test
infrastructure, not in a separate WSL distribution (10.8.13 parked).
They run only after the SATCAT adapter and importer exist (10.8.14.7).
Phase 3 is considered only if the results of phases 1 and 2 give cause.
The status of the results in the table above is unchanged; with
`tmpfs` storage, commit and flush costs are not measured at all in
phases 1 and 2 (10.8.14.4).

#### 10.8.13 Pilot proposal: storage location, isolation, teardown [Parked, 2026-12-22: not executed; replaced by the phased approach C/B of 10.8.14, D26 (decision 95)]

> **Parked / not executed / replaced by the phased approach C/B
> (10.8.14).** On 2026-12-22 the owner chose the phased approach C
> with the existing PostgreSQL test infrastructure as basis, recorded
> as D26, decision 95 (item 6: O2b parked, not executed, replaced). The
> separate pilot environment described below (storage option O2b: a
> second WSL distribution on `E:` with its own Docker Engine; also
> O1, O2a and O3) is **not set up and not executed** within the
> current scope. Its subsections are kept as the historical record of
> the investigation and as the explanation of why it was parked
> (10.8.14.2). They are **no longer a next step to approve** and **not
> a mandatory preparation** for phase 3.5.3: the disk-space threshold
> of 24 GB (10.8.13.5), the stop conditions PS1–PS10 (10.8.13.8), the
> proofs P1–P8 (10.8.13.9) and the approval scope of 10.8.13.10 no
> longer apply as conditions. Parts of it may serve as a reference when
> the measurement set-up of 10.8.14 is designed (A1). Still valid as
> findings: the host inventory (10.8.13.1) and the row categories
> R1–R3 (10.8.13.7), which remain the reference for B7 and C6. Parking
> is not a decision never to use a separate environment (D26 item 8,
> 10.8.14.1).

**Original status (historical).** This is a proposal for the pilot of 13.1 (phases 1 and 2 of
10.8.12.4). Nothing in it is run before the owner explicitly approves
the pilot (A1, A2). A pilot approval is not an implementation approval
(13.1): it gives no permission for WP1 or phase 3.5.3. No batch size,
transaction time limit, savepoint strategy or heartbeat bound is
chosen. O-19 = O-32g and every other open point stay open. The proposal
refines 10.8.2; where the two differ, this subsection is the current
proposal. It is based on a read-only inventory at HEAD `13f8e36`. The
working tree held uncommitted changes to the two design documents only.
No container, distribution, database or connection was created, no
setting was changed, and no `.env` file or credential was read.

##### 10.8.13.1 Inventory of the development host [Existing, read-only, 2026-12-22]

| Item | Finding |
| --- | --- |
| WSL | WSL 3.0.5.0, kernel 6.18.58.1, Windows 10.0.19045. Two distributions: `Ubuntu-24.04` (default, running) and `docker-desktop` (running). No `.wslconfig`, so default NAT networking and default limits apply. `systemd=true` in Ubuntu's `wsl.conf`. All WSL2 distributions run in one utility VM and share its 12 logical CPUs, 7.7 GiB memory and 2 GiB swap. |
| Docker | Docker Desktop 29.10.1 (engine name `docker-desktop`, engine ID `991abaf2-…`, containerd snapshotter, data root `/var/lib/docker` inside Docker Desktop's own disk). WSL integration: `EnableIntegrationWithDefaultWslDistro: true` and no other distribution listed. Only the key names and these values were read from `settings-store.json`. |
| Physical storage | Ubuntu's `ext4.vhdx` (12.9 GB) and Docker Desktop's `docker_data.vhdx` (4.0 GB) are both on `C:`. `C:` is an NTFS volume on a SATA SSD with 9.9 GB free (99 % full). The 946 GB that `/` reports inside WSL2 is the virtual size, **not** physical space. A2 option (a), "the WSL2 Linux file system", therefore does not keep data off `C:`. `E:` is an NTFS volume on disk 1, a **SATA HDD**, with 155.2 GB free. `F:` and `G:` each have 38 GB free. |
| Protected resources | Container `constellation-monitor-db`: Id `39005d2a6b8c…`, image `sha256:44126d87…`, created 2026-12-09, running and healthy, 0 restarts, published on `0.0.0.0:5432` and `[::]:5432`, health check `pg_isready` every 10 s. Volume `constellation_monitor_postgres_data`: created 2026-12-09, compose labels. Networks: `bridge`, `host`, `none`, `constellation_monitor_default`. |
| Image | `postgis/postgis@sha256:44126d872ac91993766c341e369c539e8196614321765d36a6f1bab0419a5fa5` (PostgreSQL 16.4-1.pgdg110+2, PostGIS 3.4.3+dfsg-2.pgdg110+1), present locally in Docker Desktop. |
| Network | `Ubuntu-24.04` has only `lo` and `eth0` (172.22.175.18/20), with the default route via 172.22.160.1. No Docker bridge exists in its namespace. `/mnt/wsl` is shared between distributions and holds Docker Desktop's `shared-sockets` and `cli-tools`. |
| Code and sample | `backend/requirements.txt` pins versions without hashes. The only extension the migrations create is `btree_gist`. The sample is unchanged (size and SHA-256 as in 10.8.3). |

##### 10.8.13.2 Storage options [Proposal; owner choice under A2]

| Option | Content | For | Against |
| --- | --- | --- | --- |
| O1 | Docker Desktop with the local image; space freed on `C:` beforehand | little preparation; same engine and image as `docker-compose.yml` | `C:` is below the threshold of 10.8.13.5. Growth of `docker_data.vhdx` stays after teardown until the disk is compacted, which touches the development environment. Teardown cannot be proven complete in terms of space. |
| O2a | A separate WSL distribution on `E:` with **native** PostgreSQL 16 | no Docker inside the pilot | the package version differs from 16.4 and the image configuration; not the documented server setup |
| **O2b** | A separate WSL distribution on `E:` with **Docker Engine** inside it and PostgreSQL 16 in a container from the recorded digest | everything on `E:`; same image digest as the development setup; removable as a whole (`wsl --unregister`); Docker Desktop untouched | downloads during preparation (WSL root file system, Docker Engine packages, image, Python packages; none from Space-Track or LL2); see the uncertainties in 10.8.13.3 |
| O3 | Move Docker Desktop's disk location to `E:` | — | changes the development environment and moves the development database; **not recommended** |

O2b is the variant investigated as the preferred one. If it proves
infeasible, that is recorded as an open point; O2a is **not** chosen
automatically.

**Hardware and what the results mean** [Existing for the hardware;
Proposal for the status of results, consistent with 10.8.12.4 and A7]:

* `E:` is an NTFS volume on a **SATA HDD** (disk 1, `ST2000DM001`), not
  on an SSD. Under O2 the pilot's database files and WAL are on that
  HDD.
* **Phase 1** is logical verification. Its results do not depend on
  speed and stay valid as logical facts:
  * statements, savepoints and subtransaction ids per row;
  * WAL bytes and growth;
  * scenario D outcomes;
  * the R1 and R2 counts of 10.8.13.7.
* **Phase 2** gives **indicative timing on this hardware only**: trends
  within one environment and relative comparisons.
* **Absolute durations are not representative.** Transaction and commit
  durations, per-row times and storage totals measured on this HDD,
  under WSL2 and Hyper-V, are not representative of an SSD environment
  or of production. Commit and flush costs on a rotating disk differ
  fundamentally from both. They are not compared with `W` or `T_store`
  and support no capacity statement.
* **Definitive capacity conclusions** need phase 3 in a production-like
  environment that is still to be determined (B9, Q10).
* The storage type is recorded with every run.

##### 10.8.13.3 O2b: Docker Engine in a separate WSL distribution

**Set-up** (illustrative; `<ID>` is a fresh UUID per pilot; nothing has
been done):

1. Use the directory `E:\satcat-pilot\<ID>\` for the distribution
   disk, downloads and results. Download an official Ubuntu WSL root
   file system there and record its checksum.
2. Run `wsl --import satcat-pilot-<ID> E:\satcat-pilot\<ID>\distro
   <rootfs> --version 2`. The distribution is never made the default.
   Docker Desktop's integration is not enabled for it, and no Docker
   Desktop setting is changed.
3. Configure `/etc/wsl.conf` of the pilot distribution in two stages:
   * *preparation*: `systemd=true`, automount on, so the sample and the
     code export can be copied in;
   * *measurement*: additionally `[interop] enabled=false`,
     `appendWindowsPath=false` and `[automount] enabled=false`,
     activated by `wsl --terminate` and a restart. No Windows executable
     (such as `docker.exe`, `wsl.exe` or `powershell.exe`) and no
     Windows drive is reachable from inside the distribution then.
4. Install Docker Engine from a recorded package source, with recorded
   versions. Use this `daemon.json`:
   `{"hosts": ["unix:///var/run/docker.sock"], "bridge": "none",
   "iptables": false, "ip6tables": false}`. That means no TCP socket, no
   default bridge and no firewall rules created by the pilot engine
   (see 10.8.13.4 for why).
5. Pull the image in the pilot engine **by digest**:
   `docker pull postgis/postgis@sha256:44126d87…`. The engine verifies
   the content against the digest. Alternative: `docker save` from
   Docker Desktop (a read-only use of it) into `E:`, then `docker load`,
   then compare as below.
6. Build the harness image from the code export and a Python 3.12 base
   image pinned by digest, with the versions of `requirements.txt`.
   Because that file has no hashes, record the hashes of the installed
   distributions.

All downloads happen in preparation; none happen during measurements.

**Evidence for each required property.** If a check fails, the pilot
stops before the next step.

| Property | Evidence |
| --- | --- |
| Docker Engine runs only inside the pilot distribution | Inside the distribution: `docker info` shows engine name = the pilot host name, operating system = Ubuntu, and an engine ID that differs from Docker Desktop's `991abaf2-…`. `docker context ls` shows only `default` → `unix:///var/run/docker.sock`. `DOCKER_HOST` and `DOCKER_CONTEXT` are unset. `command -v docker` resolves to the package binary (`dpkg -S`), not to `/mnt/wsl/docker-desktop/cli-tools`. The socket belongs to the `dockerd` of the distribution's systemd. From `Ubuntu-24.04`, Docker Desktop shows none of the pilot's containers, volumes, networks or images. |
| Docker data and volumes are on `E:` | The read-only registry query `reg.exe query HKCU\Software\Microsoft\Windows\CurrentVersion\Lxss /s /v BasePath` shows the pilot distribution under `E:\satcat-pilot\<ID>\distro`, and its `ext4.vhdx` exists there. `docker info` reports `/var/lib/docker`, and `findmnt -T /var/lib/docker` shows the distribution's root device with no other mount. Volume mount points lie under it. Sizes are recorded before and after the image pull and every run: the pilot `ext4.vhdx` on `E:` grows; the two `.vhdx` files on `C:` and the free space of `C:` do not change because of the pilot. Changes from ordinary development use are recorded, not interpreted on their own. |
| Docker Desktop is neither used nor changed | Hash of `settings-store.json` before and after, plus Docker Desktop's engine ID and version; `docker-desktop` in `wsl -l -v` not stopped or restarted by the pilot. From `Ubuntu-24.04`, only read-only listings are made against Docker Desktop. Inside the pilot, no Docker Desktop binary or socket is used (interop off, engine ID check). |
| Existing resources and the development database are untouched | 10.8.13.6 |
| The image matches the recorded digest exactly | `RepoDigests` contains `postgis/postgis@sha256:44126d87…5fa5`. `PG_VERSION` and `POSTGIS_VERSION` in the image are equal to the inventory. The container's `Config.Image` is the digest reference, not a tag. `SELECT version()` reports 16.4. The record states whether the image ID is the index digest (containerd image store) or the config digest (classic store). |

**Feasibility** [Assessment from documentation and the read-only
inventory]: O2b appears feasible, for four reasons:

* the installed WSL version supports `wsl --import`, WSL2 and systemd;
* `E:` is NTFS with ample space;
* Docker Desktop integrates only with the default distribution;
* the current distribution has no Docker bridge that a second engine
  would collide with.

**Not provable without running it** [To verify during preparation]:

* that `dockerd` starts with `bridge: none` and `iptables: false` under
  this WSL version and kernel;
* that a newly imported distribution is not integrated by Docker
  Desktop automatically (checked by the absence of Docker Desktop's CLI
  and of `/mnt/wsl/docker-desktop-bind-mounts` entries for it);
* that WSL2 distributions share one network namespace [Assumption];
* whether `/mnt/wsl`, which is shared, can be unmounted inside the
  pilot distribution's mount namespace;
* whether Docker Hub still serves the digest. If it does not, the
  `docker save`/`docker load` route applies.

A failure of any of these is recorded as an open point.

##### 10.8.13.4 Isolation in three separate layers [Proposal]

**(a) Network isolation.** It has two parts, with different strength.
Only part A1 is claimed as enforced isolation.

*A1. Measurement containers (harness and PostgreSQL): enforced by the
kernel and Docker, not by Python.*

* Both containers run with `--network none`. Each has only a loopback
  interface in its own network namespace, no other interface and no
  route, so **neither container has any TCP network access**.
* PostgreSQL runs with `listen_addresses = ''`, so it has no TCP
  listener at all.
* The containers communicate **only** through a shared Unix socket, on
  a labelled named volume `satcat-pilot-<ID>-sock` mounted in both.
  This is the only connection between harness and pilot database.
* Forbidden for both containers, and checked before every run:
  `--network host`, published ports, privileged mode, host bind mounts
  and a mounted Docker socket.
* Checks before every run (stop on failure):
  * `docker inspect` of both containers shows `NetworkMode = none`, no
    `PortBindings`, only the pilot volumes as mounts, not privileged,
    and capabilities dropped for the harness;
  * `SHOW listen_addresses` returns an empty string;
  * inside each container, `/sys/class/net` holds only `lo` and
    `/proc/net/route` has no entry;
  * one negative probe from the harness container: a TCP connect to
    `192.0.2.1:9` (TEST-NET-1, a documentation address with no real
    host) must fail at once with "network unreachable". No probe goes
    to a real address, and none ever goes to port 5432.

*A2. The WSL distribution and its Docker Engine: no intended outbound
traffic during measurements; full isolation **not proven** and **not
claimed**.*

* *Downloads.* They are allowed **only** in the separate preparation
  phase: the WSL root file system, the Docker Engine packages, the
  image, the base image and the Python packages. None of them comes
  from Space-Track or LL2.
* *During measurements*, no outbound traffic is intended or needed:
  * no image is pulled (the pilot engine's `docker events` shows no
    `pull`);
  * no package is installed;
  * interop and automount are off (10.8.13.3, step 3);
  * the pilot engine has `bridge: none` and no firewall management, so
    no container can be given a network.
* *Why the distribution itself is not cut off from the network.* The
  distribution and `dockerd` keep the VM's network: WSL2 distributions
  are assumed to share one network namespace [Assumption, to verify].
  No firewall rule is set in the pilot distribution, because in a
  shared namespace it would also apply to `Ubuntu-24.04` and the
  development work.
* *What remains possible.* A process in the distribution, or `dockerd`
  itself, could still reach the network.
* *What cannot be shown.* Absence of traffic at the level of the
  distribution or the VM cannot be shown without a packet capture.
  **The pilot therefore does not claim that the WSL distribution is
  network-isolated.** What it records is that no pull, installation or
  other network action was started during measurements.

The isolation that must be **proven before the first measurement** is
listed in 10.8.13.9.

**(b) Database identity, before every DDL action and every storage
transaction.**

* *Markers recorded when the pilot server is created:*
  * `cluster_name = satcat-pilot-<ID>`;
  * `pg_control_system().system_identifier`;
  * `pg_postmaster_start_time()`;
  * `data_directory`;
  * `version()`;
  * `current_database()`, which ends in `_test`;
  * `inet_server_addr() IS NULL`, which proves a Unix socket
    connection;
  * the extension set, which is only `plpgsql`, `btree_gist` and
    `pg_stat_statements`.
* *When they are checked.* The markers are compared on every new
  connection (pool checkout). They are compared again as the **first
  statement of every transaction** that runs DDL or storage:
  * migration;
  * template creation;
  * fault-injection triggers;
  * every batch transaction;
  * heartbeat transactions;
  * the failure path.

  Inside one open transaction the server backend cannot change, and a
  lost connection aborts the transaction. So one check per transaction
  covers each of its statements. The extra statement per transaction is
  recorded; it is the same in every variant.
* *On failure* (mismatch, error or NULL): the harness raises **before**
  the action, rolls back, writes an anomaly, exits non-zero and does not
  retry. The rules of `validate_test_database_url` (F-M15) also apply.

**(c) Process environment.**

* *How the harness container starts.* It gets an explicit list of
  variables only: `DB_*` with the host set to the socket directory, a
  random `DB_PASSWORD`, `PILOT_*`, and `PGPASSFILE=/dev/null` and
  `PGSERVICEFILE=/dev/null`. No `--env-file` is used.
* *What the harness refuses at start.* It refuses to run if any of
  these is present: `SPACETRACK_*`, `LL2_*`, `DATABASE_URL`, or a
  `TEST_DATABASE_URL` that does not point to the pilot database.
* *Image contents.* The image contains only the code export:
  `find / -name '.env*'` returns nothing.
* *Container restrictions.* The container runs with a read-only root
  file system, a non-root user, `--cap-drop ALL`,
  `--security-opt no-new-privileges` and no host mounts.

The three layers are independent. A failure in any of them stops the
pilot before the action concerned (stop conditions PS3, PS4 and PS8
of 10.8.13.8).

##### 10.8.13.5 Disk-space threshold [Parked with 10.8.13; was: Proposal, pilot safety threshold, never approved]

*Parked:* the 24 GB threshold belonged to the O2b pilot and is not a
condition under 10.8.14. A `tmpfs` measurement database has a size
limit instead (10.8.14.3, condition 5).

* *Threshold.* At least **24 GB** free on the physical drive that holds
  the pilot's virtual disk: `E:` under O2, `C:` under O1.
* *When it is checked.* Before **every** measurement round, and sampled
  during the round.
* *Who checks.* The check runs outside the pilot distribution (with
  `Get-Volume`, called from `Ubuntu-24.04`), because interop is off
  inside it.
* *Below 24 GB.* The current round stops (the harness container is
  stopped), the round is recorded as aborted and not used as a D4
  result, and no further round starts.
* *`C:` under O2.* `C:` is watched as well. A decrease attributable to
  the pilot means stop and investigate.
* *Current state.* On 2026-12-22, `E:` (155.2 GB free) meets the
  threshold and `C:` (9.9 GB free) does not.

##### 10.8.13.6 Teardown and integrity checks [Proposal]

**Protected existing resources** (Docker Desktop; read-only snapshots
from `Ubuntu-24.04` before and after the pilot):

| Resource | Compared | Expected |
| --- | --- | --- |
| Container `constellation-monitor-db` | `Id`, `Image`, `Created`, `State.StartedAt`, `Status`, `Health`, `RestartCount`, mounts, port bindings | identical; healthy |
| Volume `constellation_monitor_postgres_data` | `Name`, `CreatedAt`, `Driver`, `Mountpoint`, labels; mounted by the same container Id; size from `docker system df -v` for information only (it changes with development use) | identical except the size |
| Networks | the full list (ID, name, driver), and the containers attached to `constellation_monitor_default` | identical |
| Images | the full Docker Desktop list (ID, repository, digest), in particular `sha256:44126d87…` | identical; no new image (under O2b the pilot pulls into its own engine) |
| Docker Desktop itself | engine ID, version, hash of `settings-store.json` | identical |

**Background activity versus damage.** A read-only `docker events`
observer runs against Docker Desktop from `Ubuntu-24.04` for the whole
pilot. It is filtered on the protected container, volume and networks,
and written to the results.

* *Allowlist* (normal background activity): `exec_create`,
  `exec_start` and `exec_die` of the health check, and
  `health_status: healthy`. About 85 health-check cycles per 30 minutes
  were observed on 2026-12-22.
* *Any other event* is not automatically treated as damage, but the
  pilot stops and the event is investigated before anything continues.
  Examples: `die`, `kill`, `stop`, `restart`, `destroy`, `oom`,
  `health_status: unhealthy`, a volume `unmount` or `destroy`, a network
  `disconnect`. The investigation establishes whether the event came
  from Docker Desktop or the user (for example an update), or from the
  pilot.
* *Any unexpected difference in the snapshot table above* likewise
  means stop and investigate.

**Development volume: protection versus integrity.** Two different
things are involved, and only the first one is ensured.

*Protection* [Proposal; ensured by the set-up and checked]:

* the pilot never mounts the existing development volume
  `constellation_monitor_postgres_data`;
* the pilot Docker Engine cannot reach it: the volume belongs to Docker
  Desktop's engine, and the pilot engine has a different engine ID, no
  access to Docker Desktop's socket and interop off;
* neither the existing development container nor Docker Desktop is
  changed. Only read-only listings and the read-only event observer are
  used against Docker Desktop.

*Integrity proof: deliberately limited.* For safety, all of these are
excluded:

* a connection to the development database;
* `docker exec` into its container;
* mounting the development volume;
* hashes of live database files.

**The content-level, byte-identical integrity of the development
volume is therefore not proven.** This is a deliberate safety
limitation, not a proven integrity guarantee. What the pilot can show
is limited to three things:

* the volume's metadata and its attachment to the same container are
  unchanged;
* the event log shows no event on it outside the allowlist;
* the pilot had no path to it.

A content check, such as row counts or a dump comparison, would need a
connection to the development database. It is outside the pilot and
only possible as a separate action of the owner.

**Pilot resources** (removed, then verified):

1. Export the results to the approved location and verify them against
   their manifest.
2. Remove all containers, volumes and networks labelled
   `satcat.pilot=<ID>`. Afterwards both the filtered and the unfiltered
   lists of the pilot engine are empty, apart from its built-in `host`
   and `none` networks.
3. Stop `dockerd`, then run `wsl --terminate` and
   `wsl --unregister satcat-pilot-<ID>`.
4. Verify the distribution is gone:
   * `wsl -l -v` no longer lists it;
   * no `Lxss` registry entry points to `E:\satcat-pilot\<ID>`;
   * the directory `E:\satcat-pilot\<ID>\distro` (with its `ext4.vhdx`)
     no longer exists.
5. Delete downloads: the root file system and any image archive.
6. Compare free space. `E:` is back at its starting value, give or take
   the size of the results. `C:` has not decreased because of the
   pilot.
7. Recompute the original sample's SHA-256; it is unchanged.
8. Repeat the snapshot comparison of the protected resources.

The results are the only thing left behind; whether they are kept, and
where, is the owner's choice.

##### 10.8.13.7 Rows that are not stored, and which open decision each measurement serves [Analysis; no decision; still valid under 10.8.14]

*Still valid:* the categories R1–R3 do not depend on the measurement
environment; under 10.8.14 "the pilot" in the table below means the
measurements of step 5 of 10.8.14.7.

A pilot measurement must not be read as "B7 = counting rows that
cannot be canonicalised". Three categories are distinguished, in the
terms of 10.8.12.3 and 13.1.2.

**Definitions** [Proposal for terms; the rule status per category is
given in the table]:

* **R1**: rows that are **invalid under the external source schema**
  and are rejected **before** storage.
* **R2**: rows that are **valid under the external source schema**,
  but that the **current storage implementation cannot process before
  its first database write**.
* **R3**: rows for which an **error occurs during database storage**.

| Category | In this code base | Rule status | What the pilot measures | Serves |
| --- | --- | --- | --- | --- |
| R1 | the row-level rejections of the approved validation in step 6, before any write: missing, invalid or duplicate `NORAD_CAT_ID`, or a row that is not an object (§6.1 A.3–A.7, decisions 64 and 66). Stored through the rejected-row path, not through `register_payload`. Field anomalies are warnings on a valid row, not R1 | **Approved**; not part of B7 | their count in the sample, as a logical check (16.11 found none); the cost of storing rejected rows through the derived variant of scenario C, that is phase **S7 of 6.11.3** (rejected-row batches, step 8; complete only after WP2). This "S7" is the heartbeat phase of 6.11.3, **not** a stop condition | B1 (cost per outcome) and B8; no open handling question |
| R2 | rows that pass the approved validation (rules 1–8) but that `register_payload` refuses with `ServiceValidationError` **before its first write**: a NUL character, a non-finite number, or a non-string key (table in 10.8.12.3) | **no approved rule** (Q8) | phase 1: a read-only count in the sample, made with the measurement spec and without a database. A count of zero does not close B7 (C6) | **B7 (Q8)** directly; C6 |
| R3 | valid rows (not R1, not R2) whose storage meets an error **during database storage**: database errors, connection loss, lock or budget timeouts, or an exception inside the open storage transaction. The cause need not lie in the row itself | the run-level failure is **Approved** (decision 66); whole-batch rollback and no partial storage are a **Proposal** (working hypothesis 2 and 3 of 13.1.2) | scenarios D1–D4 under savepoint variants S0 and S1: what remains per table, rollback duration, dead tuples; under S1, whether isolating a single row is technically possible | the working hypothesis and the options of **B7**; S0 versus S1 costs for **B6 (Q7)**, decided only after B7; D5 after WP2 |

The overhead of S0 against S1 in scenarios A and B (savepoints,
subtransaction ids, overflow under concurrent reads) is evidence for
B6, not for B7.

##### 10.8.13.8 Stop conditions [Parked with 10.8.13; not a condition under 10.8.14]

**Numbering.** The stop conditions are numbered **PS1–PS10** ("pilot
stop"). In the first version of this subsection, PS1–PS9 were numbered
S1–S9. They were renamed because S1–S9 already name the heartbeat
phases of 6.11.3 (S7 = rejected-row batches) and S0–S2 the savepoint
strategies of 10.8.12.3. Apart from the name:

* PS1–PS9 are unchanged in content;
* PS4 only refers more precisely to 10.8.13.4 A1;
* PS10 is **new** (10.8.13.9).

| # | Condition | Checked | If it fails |
| --- | --- | --- | --- |
| PS1 | free space below 24 GB on the drive of the pilot disk (10.8.13.5) | before every round, sampled during it | do not start, or stop the round; record it |
| PS2 | the Docker storage location is unknown or not on the chosen drive | 10.8.13.3 | do not start; O2b failure as an open point |
| PS3 | doubt about database identity | 10.8.13.4 (b) | stop before the action |
| PS4 | any connection other than harness ↔ pilot socket; any change to a protected resource | 10.8.13.4 (a) A1, 10.8.13.6 | stop; investigate; no repair attempt on a protected resource |
| PS5 | sample size or checksum differs | before copying, after copying, after the pilot | do not start; results invalid if found afterwards |
| PS6 | a pilot resource cannot be enumerated or removed | labels and prefixes, 10.8.13.6 | do not start; pilot not complete while anything remains |
| PS7 | memory pressure or swap in the shared VM | before and during every run | stop the run; record it |
| PS8 | `.env` or a secret in the code export or harness image; a forbidden variable present | 10.8.13.4 (c) | do not start |
| PS9 | image digest or server version differs from the record | 10.8.13.3 | do not start |
| PS10 | a mandatory pre-start proof of 10.8.13.9 is missing or not convincing | before the first measurement; P1–P3 again before every round | **hard stop**: the pilot does not start, or stops; no workaround |

##### 10.8.13.9 Isolation that must be proven before the first measurement [Parked with 10.8.13; not a condition under 10.8.14]

Each item must be shown and recorded, not assumed, before the first
measurement starts. If **container isolation** (P1–P3) or the
**separation from Docker Desktop** (P4–P6) cannot be demonstrated
convincingly, a **hard stop** applies (PS10). The pilot does not start,
and no weaker substitute is accepted.

| # | Must be proven | Evidence (10.8.13.3, 10.8.13.4) |
| --- | --- | --- |
| P1 | Neither measurement container has TCP network access | `NetworkMode = none`; only `lo`; empty routing table; the negative probe to `192.0.2.1:9` fails with "network unreachable" |
| P2 | The only connection between harness and database is the shared Unix socket | `listen_addresses = ''`; `inet_server_addr() IS NULL`; only the pilot volumes mounted; no published port |
| P3 | No forbidden container option | not `host` network, not privileged, no host bind mount, no Docker socket; capabilities dropped for the harness |
| P4 | Docker Engine runs only inside the pilot distribution and is not Docker Desktop | engine ID ≠ `991abaf2-…`; only the `default` context to the distribution's own socket; package binary, not Docker Desktop's CLI; interop off |
| P5 | Pilot data and volumes are on `E:`, not on `C:` | `Lxss` `BasePath`; `DockerRootDir` on the distribution's root device; `.vhdx` sizes and free space before and after |
| P6 | Docker Desktop and the protected resources are unchanged at the start | snapshot of 10.8.13.6 taken; `settings-store.json` hash recorded; event observer running |
| P7 | Database identity and process environment | markers of 10.8.13.4 (b) recorded; environment check of 10.8.13.4 (c) passed |
| P8 | Image and sample are the recorded ones | PS9 and PS5 checks passed |

**Not part of the mandatory proofs, because they cannot be proven:**

* full network isolation of the WSL distribution and its Docker Engine
  (10.8.13.4, A2);
* byte-identical integrity of the development volume (10.8.13.6).

Neither is claimed.

##### 10.8.13.10 Scope of a future pilot approval [Parked with 10.8.13; no longer a step to approve]

*Parked:* the approval scope below concerned the O2b pilot only. It is
not requested any more; the approval steps of the phased approach are
in 10.8.14.7. The limits stated below (no permission for WP1, phase
3.5.3 or any value) apply unchanged to every measurement approval
under 10.8.14.

This subsection keeps every approval boundary of 13.1 and A1–A7. A
future pilot approval, given explicitly by the owner, can **only**
cover:

1. storage option **O2b** (10.8.13.3);
2. at least **24 GB** free on `E:`, checked before every round
   (10.8.13.5);
3. preparing the isolation and verifying it (10.8.13.4, 10.8.13.9),
   including the downloads of the separate preparation phase;
4. **phases 1 and 2** of 10.8.12.4 (logical verification; indicative
   timing on this hardware);
5. **no change** to the existing development environment (Docker
   Desktop, its settings, `constellation-monitor-db`, its volume and
   networks, `Ubuntu-24.04`, `.wslconfig`);
6. teardown and its verification afterwards (10.8.13.6).

The limits of such an approval:

* **This document is not that approval.** Nothing is run before the
  owner gives it explicitly.
* If isolation or the separation from Docker Desktop cannot be
  demonstrated convincingly (10.8.13.9), the pilot does not start, even
  with the approval.
* A pilot approval gives **no** permission for WP1 or phase 3.5.3
  (design document 17.3, blockers 2 and 3), for phase 3, or for any
  choice of batch size, time limit, savepoint strategy or heartbeat
  bound.
* O-19 = O-32g and every other unapproved design decision stay open.

#### 10.8.14 Phased approach C with the existing PostgreSQL test infrastructure as basis [Approved, D26, decision 95, 2026-12-22; nothing run]

**Status.** On 2026-12-22 the owner chose **option C**: a phased
approach with the existing PostgreSQL test infrastructure (option B)
as basis. The choice is recorded formally as **D26 (decision 95)** (design
document 17.1 and 17.20). The separate pilot environment of 10.8.13
(option A, storage option O2b) is parked. The choice rests on a
read-only investigation of the test infrastructure at HEAD `79b3ac9`.
That investigation took no database, container, test or API action and
read no `.env` file.

What D26 is, and what it is not:

* It is an approved **choice of test and measurement approach**. It
  introduces no new technical choice, and it changes no approved
  architecture or governance decision.
* It is **not** an implementation approval (design document 17.3,
  blockers 2 and 3). It is not a measurement approval either. Nothing
  in this section is prepared, run or implemented until the owner
  approves each step explicitly (10.8.14.7).
* No batch size, time limit, transaction budget, savepoint strategy,
  lock timeout or heartbeat bound follows from it.

##### 10.8.14.1 Decision D26 (decision 95) [Approved]

**D26 (decision 95): Phased SATCAT test and measurement approach (option C, with
option B as basis).** The wording is identical to the design document,
17.1 and 17.20.

1. The existing PostgreSQL test infrastructure remains the basis for
   technical correctness.
2. For now, no separate WSL distribution or Docker Engine is set up for
   the SATCAT measurement pilot.
3. SATCAT-specific measurements are prepared only after the relevant
   adapter and importer exist.
4. The measurements use a temporary, disposable PostgreSQL test
   environment on the basis of the existing test infrastructure, with
   the additional safety conditions of the implementation design, 10.8.14.3.
5. A production-like capacity measurement is considered only if the
   results give cause.
6. The original O2b pilot is parked, not executed, and replaced by this
   phased approach.
7. D26 gives no permission for implementation, database actions,
   tests, benchmarks or starting a measurement environment.
8. A separate environment remains possible if it later turns out that
   a concrete research question cannot be answered with the existing
   infrastructure.

**Decision boundaries.** D26 closes no open decision. In particular,
the following stay open:

* O-19 = O-32g: batch strategy and batch size;
* O-32f: transaction budget;
* O-32h: heartbeat gap;
* O-32a, O-32b, O-32c: HTTP deadline and watchdog;
* O-32d, O-32e: lock timeout and error handling;
* Q7: savepoint strategy;
* Q8: handling of valid records that cannot be stored;
* a possible separate bulk storage path.

No batch size of 100 or 1,000 rows is set.

**What item 1 covers** [Existing]:

* `backend/tests/postgres_test_database.py`;
* the fixtures `pg` (`tests/ingestion_support.py`) and
  `postgres_constraint_database` (`tests/conftest.py`);
* the disposable test container described in `docs/data-model.md`
  ("PostgreSQL tests").

Item 3 refers to the SATCAT adapter and importer of WP8. Item 5 refers
to phase 3 of 10.8.12.4.

**On item 8.** Parking the separate environment is not a decision
never to use one. That infrastructure is not set up **now**, because
at this point it answers no necessary additional research question
(10.8.14.2). If a later question can only be answered in a separate
environment, it is proposed again, with that question named.

##### 10.8.14.2 Why the O2b pilot is parked [Analysis]

The O2b pilot had three motives (10.8.13.2). Each is covered as
follows under C/B:

| Motive for O2b | Under C/B |
| --- | --- |
| Keep database files and WAL off `C:`, which is 99 % full (10.8.13.1) | A disposable container whose data directory is a size-limited `tmpfs` writes no database files to disk. Indirect growth of Docker Desktop's disk (for example container logs) is checked at teardown [Assumption, to verify] |
| Leave Docker Desktop and the development environment untouched | A `--rm` container from the image that is already present locally, under its own name and on its own loopback port. Never the development container, its volume or port 5432. Teardown is verified (10.8.14.3) |
| Measure on a real disk | O2b's disk is a SATA HDD under WSL2 and Hyper-V. 10.8.13.2 already states that the absolute durations and commit costs measured there are not representative and support no capacity statement |

**What only O2b could answer.** The only research question that O2b
answers and C/B does not: *what are the commit and flush costs on a
disk volume of this machine?* That result does not help close O-19,
O-32g or O-32f (10.8.12.4). Option A therefore adds nothing that is
necessary now.

**What is kept.** The findings of 10.8.13.1 (host inventory) and
10.8.13.7 (row categories R1–R3) stay valid.

##### 10.8.14.3 Safety conditions

**(a) Current protection of the existing test helper** [Existing, HEAD
`79b3ac9`]:

* Six checks run before any DDL (F-M15):
  1. without `TEST_DATABASE_URL` the PostgreSQL tests are skipped;
  2. the URL is a PostgreSQL URL with an explicit host and no
     target-changing query parameters;
  3. the database name ends in `_test`;
  4. the host is loopback, unless it is allowlisted;
  5. the target is not the `DB_*` or `DATABASE_URL` target, and the
     database name differs from the development name on any host;
  6. `current_database()` is checked after connecting.
* A session fixture refuses every connection of the application
  engine during the tests (`tests/conftest.py`).
* A static test refuses test modules that use the development
  database (`test_no_test_module_uses_the_development_database`).
* Every test works in its own schema, which is dropped afterwards
  (`temporary_postgres_schema`).
* The documented test container (`docs/data-model.md`) runs with
  `--rm`, `--tmpfs` for the data directory, `127.0.0.1:55432` and
  `postgis/postgis:16-3.4`.

**Limits of that protection for a measurement set-up** [Existing]:

* The helper accepts a `*_test` database **on the same server as the
  development database** (`test_different_database_on_the_same_server_is_allowed`).
  It does not prove that the server is a disposable one.
* Isolation is per schema. The template databases of 10.8.3
  (`CREATE DATABASE … TEMPLATE …`) are not supported.
* Alembic is not covered: `alembic/env.py` loads the project's `.env`
  and uses the development engine (F-M11, F-M12; 10.8.14.5).
* The documented container has no size limit on its `tmpfs` and does
  not load `pg_stat_statements`.

The helper is therefore usable, but it is **not automatically
sufficient** for every future measurement set-up.

**(b) Additional conditions for future SATCAT measurements** [Approved:
part of D26 (decision 95), item 4; how each is implemented is To decide,
A1, A2, A8]:

1. No measurement on the development or production database.
2. The existing development container `constellation-monitor-db` is
   never used as the measurement database. Its volume
   `constellation_monitor_postgres_data`, port 5432, any other existing
   Docker volume and any development data are never accessed.
3. Each measurement session gets its own disposable PostgreSQL
   container, from the image of `docker-compose.yml`, with its digest
   recorded.
4. The container uses a non-default loopback port, published on
   `127.0.0.1` only.
5. The container has its own temporary storage, preferably `tmpfs` with
   an explicit size limit. The value of the limit is To decide (A2). It
   is checked against the memory of the WSL2 VM before the session:
   7.7 GiB, shared with Docker Desktop, the harness and the page cache
   (10.8.12.4).
6. No connection to Space-Track, LL2 or any other external API during
   storage measurements. No Space-Track or LL2 credential is present
   in the process environment.
7. The database identity is verified before every DDL action and before
   storage:
   * the rules of F-M15;
   * a check that the server is the disposable measurement server and
     not the development server.

   Which markers are used is To decide (A1). Examples are the port,
   `pg_control_system().system_identifier` and `cluster_name`;
   10.8.13.4 (b) can serve as a reference.
8. No unguarded Alembic run through the existing `alembic/env.py`
   (10.8.14.5).
9. The schema is built by an explicit, safe route that is fixed before
   the measurement (10.8.14.5, A8).
10. Teardown afterwards, then verification that the temporary
    environment is gone: the container, any volume, and the scratch
    copies of the sample and of the code. The sample's size and
    SHA-256 are checked before and after (10.8.3).

The conditions of the parked O2b pilot are **not** mandatory
preparation under C/B: the three isolation layers (10.8.13.4), the
24 GB threshold (10.8.13.5), PS1–PS10 (10.8.13.8) and P1–P8
(10.8.13.9). They may serve as a reference when the measurement set-up
is designed (A1).

##### 10.8.14.4 Technical correctness and performance are separate goals

**A. Technical correctness** [Approved, D26 item 1; existing coverage
Existing]. The existing PostgreSQL test infrastructure is used for:

* transactions;
* savepoints;
* rollback;
* locks;
* concurrency;
* `fail-stale`;
* immutable tables and triggers;
* error handling;
* status transitions.

Existing coverage is in:

* `tests/test_ingestion_postgres.py`;
* `tests/test_ingestion_concurrency.py`, which uses lock waits verified
  through `pg_stat_activity` and covers `fail-stale` with `SKIP LOCKED`
  during an open registration;
* `tests/test_ingestion_migration.py`;
* `tests/test_ll2_importer.py`, which covers savepoints per launch,
  run-level failure with earlier commits kept, and a concurrent run
  start.

New SATCAT-specific tests are added only once the relevant importer
exists, within the test plan of section 12. This section does not
approve them.

**B. Performance measurements** [Proposal; after the adapter and the
importer exist]. These use the existing 71,702-row sample (10.8.3,
SHA-256 recorded there). Possible measurements:

* storage of new records;
* storage of unchanged records;
* transaction duration;
* commit duration;
* heartbeat intervals;
* savepoints and subtransaction ids;
* WAL bytes;
* database load;
* Python memory;
* cost per record and behaviour with larger batches.

The scenarios, protocol and criteria of 10.8.4–10.8.10 stay the
reference, adapted to this environment.

| A `tmpfs` measurement database **can** deliver | A `tmpfs` measurement database **cannot** reliably deliver |
| --- | --- |
| logical counts and database activity (statements, round trips, tuples, row versions); relative differences between scenarios and strategies; statement and savepoint counts, subtransaction ids; WAL generation in bytes (with recorded `full_page_writes` and checkpoint state); Python memory use; transactional correctness (scenarios D1–D4) | physical disk and flush costs; representative absolute commit performance; definitive production capacity |

Commit duration and transaction duration can be recorded, but only as
relative, environment-bound values. They are never compared with `W`
or `T_store`. A production-like measurement remains a separate, later
phase: phase 3 of 10.8.12.4, step 7 of 10.8.14.7.

##### 10.8.14.5 Schema build and migrations [To decide, A8; no solution chosen]

**Facts** [Existing]:

* The PostgreSQL tests build their schema with
  `Base.metadata.create_all()` (`ingestion_support.pg`,
  `conftest.postgres_constraint_database`).
* The ingestion model carries the triggers and functions as DDL events,
  as "frozen copies" of the migration SQL (`app/models/ingestion.py`,
  PostgreSQL triggers section).
* `tests/test_ingestion_migration.py` runs the `upgrade()` and
  `downgrade()` of one migration in a temporary schema. The full Alembic
  chain is not run by pytest.
* `create_all()` is therefore **not the same** as the full migration
  chain.
* `alembic/env.py` loads the project's `.env` and then uses
  `app.database.engine` (F-M11, F-M12). Every `DB_*` variable that is
  not set in the process falls back to `.env`, which means the
  development database.

**To be fixed before any measurement runs** (by the measurement set-up,
for approval under A8):

1. whether `create_all()` is sufficient for the specific measurement;
2. whether the real migration chain is necessary, for example for WP2
   tables or objects that exist only in migrations;
3. how a migration can be run safely on the disposable test database;
4. how to show that the resulting schema matches the intended version.

An unguarded existing Alembic route that could reach the development
database unnoticed is **not** used. The candidate of 10.8.2 (a code
export without `.env` plus explicit `DB_*` variables) is one possible
route; it is not chosen. No implementation solution is chosen here.

##### 10.8.14.6 Open decisions [unchanged]

The following stay **open**:

* O-19 = O-32g: batch strategy and batch size;
* O-32f: transaction budget;
* O-32h: the heartbeat gap and its acceptance;
* O-32a, O-32b, O-32c: HTTP deadline and watchdog;
* O-32d, O-32e: lock timeout and how a timeout is handled;
* Q7: savepoint strategy;
* Q8: how valid records that cannot be stored are handled;
* a possible separate bulk storage path (10.7.6 option F).

What is ruled out:

* No fixed batch size of 100 or 1,000 rows is introduced; both figures
  stay withdrawn as values (10.7).
* No transaction budget and no heartbeat guarantee is derived from the
  new test approach.

| Meaningful only after implementation and measurements | To be worked out independently of the measurements |
| --- | --- |
| O-19 = O-32g (B1); the definitive value of `W` under O-32f (B2 (b)); O-32h and the acceptance of the gap (B3); Q7 savepoint strategy (B6, after B7); Q8 (B7; the R2 count of 10.8.13.7 needs no database); existing storage service or bulk path (B8) | O-32a/b/c (B4, HTTP tests); O-32d/e including Q9 (B5, PG-G tests; legitimate waits also seen in contention variants); the budget **mechanism** and the **first operational value** of O-32f (B2 (a), before WP6, 6.11.5); thresholds of 10.8.9 (A6, Q5); measurement conditions and the `tmpfs` limit (A1, A2); schema route (A8); description of the production environment (B9, Q10; only needed for step 7); Q6 and Q11 (group C, real data) |

*Status (D28, 2026-12-22; section 13):* decided since: O-32h (B3),
O-32b and the connect and read timeouts (part of B4), O-32d and O-32e
in part (B5, without Q9 and the importer lock timeout), and the first
operational value of `W` (B2 (a)). The rest of this table is unchanged.

##### 10.8.14.7 Phased follow-up [Order of steps following from D26; every step needs its own explicit approval (D26 item 7)]

1. Keep the existing PostgreSQL test infrastructure for technical
   correctness.
2. Design and implement the necessary ingestion parts (WP1 and the
   other work packages of section 1), each under its own explicit approval
   (design document 17.3, blockers 2 and 3).
3. Build the SATCAT adapter and importer (WP8).
4. Prepare a safe, disposable measurement set-up on the basis of the
   existing PostgreSQL test infrastructure: the conditions of
   10.8.14.3, the schema route of 10.8.14.5 (A1, A2, A8).
5. Run the technical and relative performance measurements with the
   real SATCAT sample (phases 1 and 2 of 10.8.12.4).
6. Assess the results; only then treat O-19, O-32g, O-32f and the
   related choices (13.1.2).
7. Only if necessary, prepare a production-like capacity measurement
   (phase 3 of 10.8.12.4; requires B9).

**Approval boundary.** This section changes design documentation only.
It grants **no** permission for step 2 or any later step. In
particular, it grants no permission for:

* a measurement environment, container, database or harness;
* a test or benchmark;
* any change to code, tests or configuration.

---

## 11. Migration and downgrade plan [Proposal; Approved content where marked]

One revision, `down_revision = "d9a4f2c6b8e1"`, executed in the single
migration transaction of `alembic/env.py`:

1. Create `external_api_account_scopes`.
2. Create `external_data_source_account_scopes` (FKs, unique, index).
3. Create `external_api_requests` (constraints; indexes after the
   table).
4. Create `external_api_auth_events`, `external_catalog_import_outcomes`,
   `external_catalog_rejected_records`.
5. Create functions: `external_data_sources_require_account_scope()`,
   `external_api_requests_guard_insert()`,
   `external_api_requests_guard_update()`,
   `external_catalog_import_outcomes_check_run()`. Reuse
   `ingestion_prevent_modification()` (exists since `d9a4f2c6b8e1`).
6. Seed the three scopes [Approved, decision 49] with explicit `INSERT`
   statements.
7. Backfill [Approved]:

   ```sql
   INSERT INTO external_data_source_account_scopes (external_data_source_id, account_scope_id)
   SELECT s.id, sc.id
     FROM external_data_sources s
     JOIN (VALUES ('launch_library_2',                'launch_library_2_production'),
                  ('launch_library_2_dev',            'launch_library_2_development'),
                  ('launch_library_2_dev_historical', 'launch_library_2_development'),
                  ('spacetrack',                      'spacetrack'))
          AS m(source_key, scope_key) ON m.source_key = s.key
     JOIN external_api_account_scopes sc ON sc.key = m.scope_key;
   ```

8. Completeness check [Approved]: `SELECT key FROM external_data_sources
   s WHERE NOT EXISTS (SELECT 1 FROM external_data_source_account_scopes
   l WHERE l.external_data_source_id = s.id)`; if any row, raise
   `RuntimeError` listing the keys (keys are not secret). The migration
   transaction rolls back completely. No default scope.
9. Create all triggers: the deferred constraint trigger on
   `external_data_sources` (decision 45), immutability and TRUNCATE
   triggers on scopes, links, auth events, outcomes, rejected rows;
   request guards; the outcome constraint trigger. Triggers are created
   **after** the backfill, so the backfill insert into the link table is
   not affected by immutability triggers and the deferred source
   trigger only applies to sources inserted later.

Compatibility: existing ingestion data is read only (backfill). No
existing table, column, constraint, index or trigger changes, except the
one added trigger on `external_data_sources`.

Downgrade [Approved rules, decision 77; exact SQL Proposal]. Seed data
are the three scope rows inserted in step 6 (`spacetrack`,
`launch_library_2_production`, `launch_library_2_development`);
operational data are every row in the five other new tables and every
scope row with another key. Foreign-key dependencies of the new tables:

| Table | References (FK) | Referenced by |
| --- | --- | --- |
| `external_catalog_rejected_records` | `import_runs`, `external_api_requests` | — |
| `external_catalog_import_outcomes` | `import_runs`, `external_api_requests` | — |
| `external_api_auth_events` | `external_data_sources`, `import_runs`, `external_api_requests`, `users` | — |
| `external_api_requests` | `import_runs`, `external_data_source_account_scopes`, itself | rejected records, outcomes, auth events, itself |
| `external_data_source_account_scopes` | `external_data_sources`, `external_api_account_scopes` | `external_api_requests` |
| `external_api_account_scopes` | — | `external_data_source_account_scopes` |

The existing tables (`external_data_sources`, `import_runs`, `users`)
are only referenced, never changed; dropping the referencing tables
removes the FKs and leaves their rows untouched.

Steps, all in the single migration transaction (a failure rolls back
everything):

1. **Lock** [Approved, decision 86; SQL Proposal]:

   ```sql
   SET LOCAL lock_timeout = '30s';
   LOCK TABLE external_catalog_rejected_records,
              external_catalog_import_outcomes,
              external_api_auth_events,
              external_api_requests,
              external_data_source_account_scopes,
              external_api_account_scopes
         IN ACCESS EXCLUSIVE MODE;
   ```

   One statement, locks taken in the listed order: referencing tables
   before the tables they reference (the reverse of the FK direction).
   `ACCESS EXCLUSIVE` conflicts with every other lock mode, including
   the `ROW EXCLUSIVE` lock of an `INSERT` and the `ROW SHARE` lock of
   an FK check. Transactions that already hold such a lock make the
   downgrade wait until they end, so their rows are visible to the
   check; transactions that start later wait for the downgrade, and
   after its commit the tables no longer exist, so their inserts fail
   and nothing is written. No row can therefore appear during or after
   the check. Locking children before parents avoids deadlocks with
   plain inserts (an insert holds the child's lock and only briefly
   needs the parent for its FK check). A transaction that writes a
   parent and then a child (for example the auth finalisation: request
   update, then auth event) can still deadlock with the downgrade;
   PostgreSQL detects that and aborts one of the two, and if it is the
   downgrade, the whole migration transaction is rolled back with
   nothing changed and can be repeated (preferably in a maintenance
   window). The lock timeout makes the downgrade fail
   instead of hanging behind a long transaction. Existing tables are
   not locked here; `external_data_sources` is locked only by the
   `DROP TRIGGER` of step 3, after the check.
2. **Emptiness check**: count the rows of
   `external_data_source_account_scopes`, `external_api_requests`,
   `external_api_auth_events`, `external_catalog_import_outcomes` and
   `external_catalog_rejected_records`, and list the scope keys outside
   the seed set. If any count is non-zero or any such key exists, raise
   `RuntimeError` naming the tables, counts and keys (keys are not
   secret), as `_ensure_ingestion_tables_are_empty` does. In practice
   every installation with a registered source refuses, because every
   source has a link.
3. Drop `trg_external_data_sources_require_account_scope` on
   `external_data_sources`, the only object this migration added to an
   existing table.
4. Drop the triggers on the new tables: request guards and no-delete /
   no-truncate triggers, `trg_external_catalog_import_outcomes_check_run`,
   and the immutability and no-truncate triggers of scopes, links, auth
   events, outcomes and rejected records.
5. **Remove the seed scopes explicitly**: `DELETE FROM
   external_api_account_scopes WHERE key IN (<three seed keys>)`, then
   verify that the table is empty (it must be, after step 2). Only rows
   created by this migration are removed.
6. Drop indexes and tables in dependency order:
   `external_catalog_rejected_records`, `external_catalog_import_outcomes`,
   `external_api_auth_events`, `external_api_requests`,
   `external_data_source_account_scopes`, `external_api_account_scopes`.
7. Drop this migration's functions:
   `external_catalog_import_outcomes_check_run()`,
   `external_api_requests_guard_update()`,
   `external_api_requests_guard_insert()`,
   `external_data_sources_require_account_scope()` (without `CASCADE`;
   their triggers are gone). **Not** dropped:
   `ingestion_prevent_modification()` and `import_runs_guard_update()`,
   which belong to `d9a4f2c6b8e1` and are dropped only by its own
   downgrade (which then succeeds, because no trigger of this migration
   uses the function any more).

Existing ingestion tables, their constraints, triggers and data are not
touched by any step.

Migration tests: section 12.4.

---

## 12. Test strategy

Conventions: PostgreSQL tests only against `TEST_DATABASE_URL`
(isolated schema, existing guards); no production API requests;
MockTransport or a fake Space-Track server. Concurrency tests: section
6.6 (PG-L*, PG-U*).

### 12.1 PostgreSQL: schema, trigger, immutability

| ID | Prepared | Sessions | Tested | Expected | Prevents |
| --- | --- | --- | --- | --- | --- |
| PG-T1 | scopes seeded | 1 | source + link in one tx via `create_data_source` | commit succeeds; one link | broken creation path |
| PG-T2 | — | 1 | ORM insert of a source without link, commit | `IntegrityError` at commit; no source afterwards | sources without scope |
| PG-T3 | — | 1 | two sources, both linked, one tx | commit succeeds | per-row events |
| PG-T4 | — | 1 | two sources, one linked | commit fails; neither committed | partial commits |
| PG-T5 | — | 1 | link with unknown `account_scope_id` | immediate FK error (23503) on flush | invalid scope FK |
| PG-T6 | — | 1 | source without link, then `ROLLBACK` | no error, nothing stored | — |
| PG-T7 | — | 1 | source without link, `SET CONSTRAINTS ... IMMEDIATE` | error at the `SET` statement | timing changes |
| PG-T8 | — | 1 | source + link, then `SET CONSTRAINTS ... IMMEDIATE` | passes | — |
| PG-T9 | — | 1 | source inserted in a savepoint that is rolled back, outer commit | commit succeeds | savepoint semantics |
| PG-T10 | — | 1 | existing flush-only tests (`test_ingestion_postgres.py:214,222`) | unchanged results | regression |
| PG-I1 | scope, link | 1 | UPDATE, DELETE, TRUNCATE on scopes and links | refused (23001) | silent re-scoping |
| PG-I2 | events | 1 | UPDATE, DELETE, TRUNCATE on auth events, outcomes, rejected rows | refused | audit loss |
| PG-I3 | requests | 1 | DELETE, TRUNCATE on requests | refused | register loss |
| PG-I4 | — | 1 | `TRUNCATE external_data_sources` and `... CASCADE` | refused (FK / downstream TRUNCATE triggers) — **verifies the assumption** of §7.3 | O-9 |
| PG-I5 | — | 1 | `create_data_source` with unknown `account_scope_key` | `ServiceValidationError`, nothing inserted | default scopes |

### 12.2 PostgreSQL: request lifecycle and slots

| ID | Tested | Expected |
| --- | --- | --- |
| PG-R1 | insert with status other than `planned` | refused |
| PG-R2 | `planned_at` supplied by the client | replaced by `clock_timestamp()` |
| PG-R3 | each allowed transition with the required fields | accepted |
| PG-R4 | each forbidden transition (`planned→completed`, `sending→not_sent`, `sending→planned`, any change of a final row, same-status update) | refused |
| PG-R5 | change of identity columns or of `sending_started_at` while `sending` | refused |
| PG-R6 | lifecycle CHECK violations (for example `completed` without `http_status`, `transport_error` without `possibly_delivered`) | refused |
| PG-R7 | retry pair: only one of the two set; reason outside the list; retry to a request of another source | refused |
| PG-R7b | linear chain: a second follow-up for the same attempt (also from two sessions concurrently) | second refused (23505); exactly one follow-up stored |
| PG-R7c | retry rules in the database (decision 83), inserted with raw SQL so the register validation is bypassed: automatic reason after `unknown`, after `planned`/`sending`, after a row of another run; `http_5xx` after a non-5xx row; `after_rate_limit_wait` after a non-429 row; `network_error` after `completed` with `complete` body | refused by the insert guard (23514) |
| PG-R7d | allowed combinations: `network_error` after `transport_error` and after `completed`/`read_error`; `http_5xx` after 503; `after_rate_limit_wait` after 429; `administrator` after `unknown` in another run | accepted |
| PG-R15 | `response_body_status` lifecycle: `completed` without it; another status with it; `records_received` with `read_error` | refused (CHECK) |
| PG-R8 | class-slot backstop: two counting rows with the same (scope, `satcat`, date) via direct updates bypassing the gate | second refused (23505) |
| PG-R9 | slot freed by a `transport_error` with `possibly_delivered = false` | a new row may take the slot |
| PG-R10 | two concurrent processes request SATCAT on the same UTC day (gate) | one `sending`, one `not_sent` (`rate_limit`) |
| PG-R11 | SATCAT before 17:00 UTC (decision function with a supplied time; PostgreSQL test only for "the gate passes its `clock_timestamp()` to the function") | refused |
| PG-R12 | window counting: `planned`/`not_sent` and undelivered transport errors do not count; `sending`, `completed`, `unknown`, possibly delivered transport errors count | as stated |
| PG-R13 | gate when the own run is not `running` | refused, `not_sent`, `internal_error`, summary starting with `import_run_not_running`; the run row unchanged (status, `completed_at`, error fields) |
| PG-R14 | gate when the own run is not `running` **and** the scope has an unresolved request | `import_run_not_running`, not the D13 refusal |

#### 12.2.1 Unit tests of the decision function `decide()` (WP4) [Proposal, 2026-12-22; follows D28 decision 111 and D29 decision 112; written and passed in WP4]

Pure tests without a database: `decide(now, request, policy results,
facts)` with constructed facts and hook results. Each precedence test
sets **both** conditions of its pair so that the higher check must win.

| ID | Tested | Expected |
| --- | --- | --- |
| D-1 | own row not `planned` together with each later condition (run not running, unresolved row, each hard refusal, a full window) | the own-row outcome of rule 7 (5.2.1); never `ALLOW` |
| D-2 | run not `running` together with an unresolved row, each hard refusal and a full window | `REFUSE(import_run_not_running)`, `internal_error` |
| D-3 | unresolved row together with each hard refusal and a full window | `REFUSE(unresolved_request)`, `rate_limit` |
| D-4 | `extra_refusal` refused together with `schedule_allows` refused and the slot taken | the `extra_refusal` result (for example `auth_blocked`, `authentication`) |
| D-5 | `schedule_allows` refused together with the slot taken | `REFUSE(schedule)`, `rate_limit` |
| D-6 | each hard refusal alone together with a full window | that refusal, never `DEFER` |
| D-7 | strict window bound: a counted row at exactly `now − w`, and one at `now − w + 1 µs` | the first is outside the window, the second inside |
| D-8 | `c = N − 1`, `c = N`, `c = N + 2` | `ALLOW`; `DEFER(t_1 + w)`; `DEFER(t_3 + w)` (`until = t_(c−N+1) + w`); ties at `t_(c−N+1)` give the same `until` |
| D-9 | `now = until` of D-8, and `now = until − 1 µs` | `ALLOW`; `DEFER` |
| D-10 | two windows, both deferring with different `until`; one deferring and one not | `until` is the maximum of the deferring windows; a non-deferring window does not change `until` |
| D-11 | rows of a non-counting class (`ll2_throttle_status`) inside a full window; an empty list of non-counting classes | not counted; with the empty list every class counts |
| D-12 | hook results: allowed results have empty `reason` and `error_category`; a refused result's `reason` and `error_category` reach `REFUSE` unchanged; `DEFER` carries `until` and the gate's `now` | as stated; no database access during `decide()` |

#### 12.2.2 Register tests (WP4) [Proposal, 2026-12-22; D28 decisions 97, 98, 110; D29 decisions 112–116; D30 decisions 117–120; written and passed in WP4 (RG-6 as a unit test)]

PostgreSQL tests against `TEST_DATABASE_URL` unless marked Unit; a test
policy and a test `ScopeRequestPolicy` entry where a hook or window is
needed; no HTTP and no importer (those parts are WP6).

| ID | Type | Tested | Expected |
| --- | --- | --- | --- |
| RG-1 | PG | `DEFER` re-evaluation (decision 98): a full test window, gate → `DEFER`; after `until − now` the gate is called again for the same row | the second call uses the **same request id**; no new row exists for the run; `retry_of_request_id` and `retry_reason` stay `NULL`; the second call returns `ALLOW` once the window has room |
| RG-2 | PG | safe stop (decisions 110, 115): provoke `RequestRegisterUnavailable` (lock timeout), then call `plan`, `gate`, `finish_completed` and `mark_not_sent` | each raises `RequestRegisterUnavailable` without any database statement (statement listener counts zero) |
| RG-3 | PG | uncertain gate commit: a commit proxy lets the real `COMMIT` of `planned → sending` succeed and then raises | the gate raises `RequestRegisterUnavailable`, never returns `ALLOW`; afterwards the row is `sending` in the database (it counts, PG-R12 predicate); the register is unreliable |
| RG-4 | PG | uncertain `plan` commit: the same proxy on the insert | `RequestRegisterUnavailable`; the row exists as `planned` but no gate is called; the register is unreliable |
| RG-5 | PG | lock timeout is transaction-local: inside a register transaction `current_setting('lock_timeout')` equals the configured value in ms (proves the `set_config(..., true)` statement under psycopg 3); after the commit and after a rollback the **same pooled connection** shows the server default | no leak to a reused pool connection |
| RG-6 | Unit | `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS` = `0`, `-5`, `abc`, `1.5`; unset; empty | `ConfigurationError` for the first four; 10 for unset and empty |
| RG-7 | PG | registry (decision 116): register for a source whose scope has no `ScopeRequestPolicy` entry; an unknown scope key; an entry with `N = 0` or `w = 0` | `RequestRegisterConfigurationError` before anything is written (no row inserted); the exception is **not** an instance of `RequestRegisterUnavailable` (decision 119) |
| RG-8 | PG | O-37 gate, expected interruption: the own `planned` row is set to `not_sent` / `interrupted` (raw SQL, as recovery would) before the gate | `RequestRegisterUnavailable`, summary `request_already_recovered`; no `ALLOW`; the row unchanged; register unreliable |
| RG-9 | PG | O-37 gate, invariant: the own row is `sending`, `completed` or `not_sent` without `interrupted` (raw SQL); and a zero-row gate `UPDATE` forced by a test hook that changes the row between check 1 and the update in the same transaction | `RequestRegisterInvariantError` in every case, and an instance of `RequestRegisterUnavailable` (decisions 113, 117); no `ALLOW`; register unreliable |
| RG-10 | PG | O-37 finish, expected interruption: the `sending` row is set to `unknown` / `interrupted` (raw SQL) before `finish_completed`; the same for `mark_not_sent` with `not_sent` / `interrupted` | a warning is logged; the call returns normally; exactly one `UPDATE` was issued (no second attempt); the row unchanged |
| RG-11 | PG | O-37 finish, invariant: `finish_completed` on a `planned` row, on a `completed` row, on a missing id; `mark_not_sent` on a `sending` row | `RequestRegisterInvariantError`; the row unchanged |
| RG-12 | PG | O-38: unknown request type, key outside the allowlist, invalid value format, sensitive key, sensitive value (value text is a recognisable marker) | `RequestParameterNotAllowed`, `RequestParameterNotAllowed`, `RequestParameterInvalid`, `SensitiveRequestParameter` (twice); explicitly: none is an instance of `ValueError` (decision 118: base `Exception`) and none of `ServiceValidationError` (decision 114); `issubclass(RequestParameterError, ValueError)` is false; the message names the path, never the marker value (also not in captured logs); no row inserted; the register stays usable (a following valid `plan` succeeds) |
| RG-13 | PG | hook calls (decision 112): a spy policy records the calls | each hook is called at most once per gate call, after the scope lock, with the gate's `now`, in the order `extra_refusal`, `schedule_allows`, `class_slot`; the result is the first refusal (whether later hooks are skipped is an implementation detail, since hooks only read); with a slot key the register reads the slot occupancy; LL2 policy: all three neutral |
| RG-14 | PG | redaction fallback (decision 120): `redact_sensitive_text` is replaced by a test double that raises with a message containing a marker; (1) `finish_transport_error` with a summary containing a second marker; (2) the same with the database write of the fallback made to fail | (1) the row's `error_summary` is exactly `error_summary_redaction_failed`; neither marker appears in the row, in captured logs or in any exception message; no log record carries exception information (`exc_info`) or a traceback; exactly one finish `UPDATE`; the request status is the one being recorded (`transport_error`). (2) `RequestRegisterUnavailable`; no second write attempt; neither marker appears anywhere; the row stays `sending` |
| RG-15 | PG | hook `configuration` refusal versus missing policy (decision 119): (1) a test policy whose `extra_refusal` returns `refused / configuration / configuration`; (2) a source whose scope has no `ScopeRequestPolicy` entry | (1) the gate commits `not_sent` with `error_category = 'configuration'` and raises `RequestGateRefused("configuration")`; the register stays usable. (2) `RequestRegisterConfigurationError` when the register is created; no gate transaction, no row inserted or changed, not an instance of `RequestRegisterUnavailable` or `RequestGateRefused`. In neither case is `ALLOW` returned |
| RG-16 (WP5, D32; planned, not written or run) | PG | reserved category (decision 129): `mark_not_sent(category="interrupted")` for a `planned` row, `finish_completed(..., category="interrupted")` and `finish_transport_error(..., category="interrupted")` for a `sending` row; then a valid call of each | each refused call raises `RequestParameterInvalid` before any statement (statement counter: zero statements), the rows are unchanged and the register stays usable; the valid calls afterwards succeed |

**Importer classification of register errors (WP6)** [Proposal,
2026-12-22; D30, decisions 117–119; none written or run]. Executable
only with the LL2 integration of WP6 (and for SATCAT in WP8); listed
here because they belong to the error classes of 5.1.2:

| ID | Tested | Expected |
| --- | --- | --- |
| IC-1 | the register raises `RequestRegisterInvariantError` during an LL2 run | run `failed`, `internal_error`, summary `register_invariant_violation`; **not** `database_error` (the specific mapping precedes the general one); no further HTTP request |
| IC-2 | the register raises `RequestRegisterLockTimeout` and a plain `RequestRegisterUnavailable` | run `failed`, `database_error` with the summaries of 6.11.2 |
| IC-3 | `RequestRegisterConfigurationError` when the importer creates the register | run `failed`, `configuration`; no request row; no HTTP |
| IC-4 | a `RequestParameterError` raised by `plan` inside a page or lookup | run `failed`, `internal_error`; `records_failed` unchanged (not counted as a record failure); no HTTP |

#### 12.2.3 Retry validation tests (WP4 follow-up) [Approved scope, D31, decisions 121, 121a, 121b, 2026-12-22; written and passed in WP4]

PostgreSQL tests against `TEST_DATABASE_URL` unless marked Unit; previous
requests are brought to their final status through the register or with
raw SQL that passes the real update guard. The concurrency tests are
PG-L16 … PG-L19 in 6.6.

| ID | Type | Tested | Expected |
| --- | --- | --- | --- |
| RT-1 | Unit/PG | R3: `retry_of` without reason; reason without `retry_of`; reason outside `RETRY_REASONS` | `RequestParameterInvalid`; no database statement (statement listener counts zero); the register stays usable |
| RT-2 | PG | R1: previous id that does not exist; previous request of another source | `RequestParameterInvalid` (R1); no row inserted; no `FOR NO KEY UPDATE` issued; register usable |
| RT-3 | PG | R2: previous request `planned`; previous request `sending` | `RequestParameterInvalid` (R2); the previous row is not locked (no `FOR NO KEY UPDATE` statement) and unchanged |
| RT-4 | PG | R4: `network_error`, `http_5xx`, `after_rate_limit_wait` after a request of another run of the same source | `RequestParameterInvalid` (R4) |
| RT-5 | PG | R5, each invalid combination: `network_error` after `completed`/`complete`, after `unknown`, after `not_sent`; `http_5xx` after `completed` 200, after 429, after `transport_error`; `after_rate_limit_wait` after `completed` 503, after `transport_error` | `RequestParameterInvalid` (R5) for each |
| RT-6 | PG | every valid combination: `network_error` after `transport_error` (possibly delivered true and false) and after `completed`/`read_error`; `http_5xx` after 500, 503 and 599; `after_rate_limit_wait` after 429; `administrator` after `completed`, `transport_error`, `unknown` and `not_sent`, in the same and in another run | row inserted as `planned` with the retry pair |
| RT-7 | PG | R6 sequentially: a second follow-up of the same previous request (also with another valid reason) | `RequestParameterInvalid` (R6); exactly one follow-up |
| RT-8 | PG | order and transaction boundaries: statement listener on a valid retry | in one transaction, in this order: `set_config`, the unlocked read of the previous row, its `FOR NO KEY UPDATE` (the rendered SQL contains `FOR NO KEY UPDATE`, not `FOR UPDATE`), the follow-up check, the insert, commit; a test hook at `plan:after_lock` shows from a second session that a `FOR SHARE` of the previous row fails with `55P03` while a `FOR KEY SHARE` succeeds |
| RT-9 | PG | no lock or setting leaks: after a `RequestParameterInvalid` from step 3 and from step 5 | the same pooled connection holds no row lock (`pg_locks` for its pid shows no lock on `external_api_requests`) and shows the server default `lock_timeout` |
| RT-10 | PG | real database error during a retrying `plan`: backend terminated (`pg_terminate_backend`) at `plan:after_lock` | `RequestRegisterUnavailable` (not `RequestParameterInvalid`, not the lock-timeout subclass); register unreliable; no row |
| RT-11 | PG | drift between validation and guard: the Python validation replaced by a test double that accepts an invalid R5 combination | the insert guard refuses (23514) → `RequestRegisterUnavailable`, **not** `RequestParameterInvalid`; register unreliable; no row |
| RT-12 | Unit | no HTTP during validation: `app.ingestion.requests` imports no HTTP client, and an HTTP transport double that fails on any call is installed during RT-1 … RT-7 | no call; no import of an HTTP client module |

### 12.3 PostgreSQL: recovery, auth, SATCAT atomicity

*Recovery rows PG-C1 … PG-C6 (D32, 2026-12-22):* assigned to **WP5**;
PG-C1 … PG-C5 are mandatory, PG-C6 is optional; **planned, none written
or run**. With D32 their expectations are made precise: PG-C1/PG-C2
also check the stale-path summaries of decision 126 and the report
counts; PG-C3/PG-C4 check the backstop summary, that the backstop never
changes a run and that the second invocation reports zero counts with
exit code 0; PG-C5 forces an exception at `recovery:before_commit` for
the second of two stale runs: the first run stays committed, the second
is unchanged, the command stops with exit code 1, lists the first run
as committed and the second as not executed, does not run the backstop,
and a second invocation without the hook recovers the second run with
exit code 0 (decision 123).

| ID | Tested | Expected |
| --- | --- | --- |
| PG-C1 | crash after `planned` (row left, run stale) → `fail-stale` | row `not_sent`, run `failed`/`interrupted` |
| PG-C2 | crash after `sending` → `fail-stale` | row `unknown`, never `not_sent`; still counts |
| PG-C3 | backstop: run `completed` with a `sending` row | row `unknown`; final rows untouched |
| PG-C4 | backstop twice | second run changes nothing |
| PG-C5 | failure inside the recovery transaction (forced) | nothing changed; rerun succeeds |
| PG-C6 (WP5, optional; D32) | a real broken connection during the recovery `COMMIT` (`pg_terminate_backend` from a second session) | as CLI-6b (12.6): exit code 1, the run reported as "outcome uncertain" with the advice to rerun; the rerun is safe and idempotent. Optional because the timing is race-prone; CLI-6b is the mandatory, reproducible proof |
| PG-A1 | `auth_failure_confirmed` | `auth_block_activated` in the same tx |
| PG-A2 | two consecutive `auth_failure_unknown` | block after the second |
| PG-A3 | unknown, transport error, unknown | block (transport error neither counts nor resets) |
| PG-A4 | unknown, success, unknown | no block |
| PG-A5 | two workers finalise unknown outcomes concurrently | exactly one block event; series consistent |
| PG-A6 | unblock without user / without reason / when not blocked | refused |
| PG-A7 | unblock with user and reason | `auth_block_cleared` with `actor_user_id`; series restarts; no run started |
| PG-A8 | administrator event with `actor_user_id` NULL or unknown user id | refused (CHECK / FK) |
| PG-A9 | each (event type, reason category) pair of section 3.5, including `whoami_logged_in_true` and the catch-all `unrecognized_auth_outcome`, and pairs outside the list | listed pairs accepted, all others refused (CHECK) |
| PG-A10 | unblock with an inactive administrator (decision 85). The role check cannot be exercised today, because `ck_users_role` allows only `admin`; it is kept for future roles and covered by a unit test of the command with a stub user | refused, no event |
| PG-A11 | an unrecognised complete authentication outcome, twice in a row | two `auth_failure_unknown` events with `unrecognized_auth_outcome`; block after the second |
| PG-A12 | `whoami` 200 with a body read error / decode error; a transport error; a gate refusal of `login` | no auth event; the series is neither counted nor reset |
| PG-A13 | unblock transaction paused after locking the user row `FOR SHARE`; second session runs `UPDATE users SET is_active = false` for that user | the update waits (proven via `pg_stat_activity`, `wait_event_type = 'Lock'`) until the unblock commits; the event exists with that `actor_user_id`; afterwards the user is inactive |
| PG-A14 | second session has deactivated the user in an open transaction; the unblock then locks the row | the unblock waits; after the second session commits, the unblock sees `is_active = false`, refuses, writes no event |
| PG-A15 | as PG-A14, but the second session rolls back | the unblock proceeds and writes the event |
| PG-A16 | negative control: the same scenario as PG-A13 with a plain `SELECT` instead of `FOR SHARE` | the update does **not** wait (with `lock_timeout = '2s'` it succeeds), proving that PG-A13 detects the lock |
| PG-A17 | unblock waiting for the user row while a gate of the `spacetrack` scope and a login of the same user (update of `last_login_at`) run | no deadlock; the gate waits at most until the unblock ends; the login waits until the unblock commits or the unblock's lock timeout refuses it |
| PG-A18 | role check | not executable today (`ck_users_role` allows only `admin`); covered by the unit test of PG-A10 |
| PG-S1 | outcome `validated` with run left `running` at commit | commit refused |
| PG-S2 | outcome `validated` and run completed in one tx | commit succeeds |
| PG-S3 | outcome `not_validated` with run completed | commit refused |
| PG-S4 | second outcome for the same request | refused (23505) |
| PG-S5 | crash between observations and final tx (simulate) | observations exist, no outcome; latest baseline unchanged |
| PG-S6 | failed control import after a baseline | previous validated outcome stays the latest |
| PG-S7 | duplicate NORAD ids | every occurrence rejected; only unique valid rows stored; counts balance |
| PG-S8 | delta without validated outcome | refused before any request |

### 12.4 Migration

| ID | Tested | Expected |
| --- | --- | --- |
| MIG-1 | revision chain | `down_revision == "d9a4f2c6b8e1"` |
| MIG-2 | upgrade on an empty installation | six tables, functions, triggers, three seed scopes |
| MIG-3 | upgrade with the three LL2 sources present | each linked to its approved scope |
| MIG-4 | upgrade with an unknown source key | migration fails, nothing changed |
| MIG-5 | downgrade on an empty installation (only seed scopes) | succeeds; seed scopes removed; `ingestion_prevent_modification()` and `import_runs_guard_update()` still exist; foundation downgrade succeeds afterwards |
| MIG-6 | downgrade with a registered source | refused, nothing changed |
| MIG-6b | downgrade with an extra, non-seed scope row and no other data | refused, the key named in the error |
| MIG-6c | downgrade with one row in each operational table in turn | refused for each, table and count named |
| MIG-6d | downgrade while a second session holds an open transaction that inserted a link row (decision 86) | the downgrade waits at the lock (proven via `pg_stat_activity`); after that session commits, the downgrade refuses (row visible); if that session rolls back instead, the downgrade succeeds |
| MIG-6e | a second session tries to insert into a new table while the downgrade holds its locks | the insert waits; after the downgrade commits it fails (table gone); nothing written |
| MIG-7 | deferred trigger present after upgrade, absent after downgrade | `pg_trigger` check |
| MIG-8 | existing `d9a4f2c6b8e1` tests | still pass |

### 12.5 SQLite

| ID | Tested | Expected |
| --- | --- | --- |
| SQ-1 | `tests/conftest.py` excludes the six new tables | API-test database has none of them; creation succeeds |
| SQ-2 | full existing SQLite suite | unchanged results |
| SQ-3 | `test_ingestion_units.py` own database | unchanged (only foundation tables) |

### 12.6 LL2

Client tests (MockTransport, in-memory fake register):

| ID | Tested | Expected |
| --- | --- | --- |
| LL2-1 | all 17 existing client scenarios | identical assertions on request counts, sleeps, waits and errors |
| LL2-2 | per scenario: number of registrations | exactly one plan + gate + finalisation per HTTP attempt |
| LL2-3 | network retries | chain with `network_error`; final `transport_error` rows |
| LL2-4 | 502/503/504 and 500 | `completed` rows with status; chain with `http_5xx` |
| LL2-5 | 429 with `Retry-After` | 429 row `completed`; next row `after_rate_limit_wait` |
| LL2-6 | 429 without `Retry-After` | a `throttle_status` row (class `ll2_throttle_status`), `request_count` unchanged |
| LL2-7 | D14: throttle gate refused | no throttle HTTP request; wait 60 s; next actual request planned and gated |
| LL2-8 | D13: data request refused | no HTTP request; `LL2RequestGateRefusedError`, category `rate_limit` |
| LL2-9 | register unavailable at plan / gate / finalisation | no (further) HTTP request; `LL2RequestRegisterError`, `database_error` |
| LL2-10 | `DecodingError` while reading a body whose headers were received (decision 82) | row `completed` with the status, `decode_error`, `parse_error`; exception propagates as before (run `internal_error`) |
| LL2-10c | `ReadTimeout` while reading a body whose headers were received | row `completed`, `read_error`, `network`; retried as before; the new row references it with `network_error` |
| LL2-10b | an unexpected exception before headers (raised from the transport, not an `httpx.TransportError`) | row `unknown`, `unknown_error`; exception propagates as before |
| LL2-11 | parameters | match the allowlist per type; no key, header, host or URL |
| LL2-12 | budget exceeded | no row for the refused attempt |
| LL2-13 | each `httpx` exception type raised from a `MockTransport` (decision 72) | `transport_error` possibly delivered unless the type is in the proven-not-sent table; never `not_sent`; unlisted types `unknown` |
| LL2-14 | own run not `running` at a data request, detected by the gate / by `before_attempt` | no HTTP request; `not_sent` row / no row; `LL2ImportRunNotRunningError`, `internal_error`, summary `import_run_not_running`; not `rate_limit` |
| LL2-15 | own run ended before or during a throttle request (detected by `before_attempt`, by the gate with `import_run_not_running`, or by `on_body_progress`) | always `LL2ImportRunNotRunningError`: no throttle HTTP request (or none further), no `None` returned, no default wait; `internal_error`, `import_run_not_running` (decision 87) |
| LL2-15b | own run `running`, throttle request refused because of an unresolved request | `None`, default wait of 60 s with heartbeats, next data request gated again (D14 unchanged) |
| LL2-17 | heartbeat hooks | `before_attempt` once per attempt; `on_body_progress` at most once per interval during a slow streamed body; `on_wait` as before |
| LL2-18 | request types in a reconciliation run | listings `launch_window_list`/`launch_next_page`, counts `launch_count`, lookups `launch_id_lookup`, `launch_detail`, `launch_scope_check`; no other type (decision 84) |
| LL2-16 | retry chain | every follow-up references the immediately preceding attempt; no attempt has two follow-ups |

Importer tests (PostgreSQL, real register):

| ID | Tested | Expected |
| --- | --- | --- |
| LL2-I1 | all 20 existing importer scenarios | identical reports, counts, findings, warnings and their order, checkpoints, outcomes (run timestamps are no longer compared, section 6.7) |
| LL2-I2 | rows per run | equals the HTTP attempts of the fake, all final |
| LL2-I3 | reconciliation with failed lookups (`_lookup_batch`) | completes without lock waits (enabled by WP1; executable with the register, WP6, section 1.1) |
| LL2-I4 | D13 end to end: a `sending` row of a failed run in the scope | run `failed`, `rate_limit`, summary as in section 9.6 |
| LL2-I5 | rolled-back window | request rows of that window remain |
| LL2-I6 | two development sources running at once (healthy) | no refusal (decision 60) |
| LL2-I7 | `fail-stale` on an LL2 run with open rows | rows recovered |
| LL2-I8 | CLI register / sources tests | unchanged output; link row present |
| LL2-I9 | importer run whose run row was failed by `fail-stale` mid-run | report `failed`, `internal_error`, `import_run_not_running`, stored run status shown; CLI exit code 1; run row keeps `failed`/`interrupted` (decision 81) |
| LL2-I10 | lookup batch with lookup failures, registrations and a scope check | phase order A → B → C; one commit after phase B; HTTP calls and their order identical to today; failure of the scope check leaves phase B committed (PG-H10) |
| LL2-I11 | every timestamp of a completed and of a failed LL2 run | `started_at <= heartbeat_at <= completed_at`, all from the database clock (decision 78) |
| CLI-1 | `ingestion fail-stale --stale-after-minutes 5` | argparse error, exit code 2 (option removed, decision 67) |
| CLI-2 | `ingestion fail-stale` with `INGESTION_STALE_AFTER_MINUTES` set | uses that value and prints it |
| CLI-3 | `spacetrack-auth-unblock` without `--reason`, with a blank reason, with an unknown email, when not blocked | refused, no event |
| CLI-4 (WP5, D32) | `ingestion fail-stale` with a mix: one stale run with a `planned` and a `sending` row, one stale run whose lock is held by a live session, one ended run with an open row (backstop) | sections "Stale runs" and "Backstop (ended runs)"; counts and run ids as in decision 125; `not_sent`/`unknown` counts per run and for the backstop; no request ids; id lists capped; exit code 0 (a locked run does not change the exit code) |
| CLI-5 (WP5, D32) | as PG-G13, first invocation, through `cli.main` | exit code 4; the timed-out scope and its candidates reported once each |
| CLI-6a (WP5, D32) | unit test of the command: a database error that is not `55P03` injected for the second of three stale runs | the command stops at once; exit code 1; output names the first run as committed, the second as not executed and the third as not processed; only the exception type is shown (no traceback, SQL, parameters or exception message); the backstop is not run |
| CLI-6b (WP5, D32; mandatory, the reproducible form of the uncertain commit) | the recovery `COMMIT` of a stale run really succeeds, after which the test wrapper raises an `OperationalError` from the commit call; then a second invocation | first invocation: exit code 1; the run is reported as "outcome uncertain" with the advice to rerun `ingestion fail-stale`, never as failed or succeeded; the backstop is not run; in the database the run is `failed`/`interrupted` and its rows final. Second invocation: the run is no longer `running` and is therefore not selected as a candidate (`recovered 0`, `not running 0`); nothing changes; exit code 0 ("not running" is only reported when a concurrent invocation selected the run before the commit, PG-L11; corrected after the WP5 final review, 2026-12-22) |
| CLI-7 (WP5, D32) | stale run RY of a source **without** an account-scope link (created in the disposable test schema with the deferred link trigger disabled for that insert, then re-enabled [Proposal: technique]) and, with a higher id, stale run RX of a linked source with a `sending` row; `ingestion fail-stale` through `cli.main` | RY unchanged (`running`, `heartbeat_at` and `completed_at` unchanged); still no link row for RY's source (no automatic repair or guess); RX `failed`/`interrupted` and its row `unknown` (the command continued after the finding); the backstop section is present; output names RY with `missing_account_scope_link` and RX as recovered; exit code 1 |
| FS-1 (WP5, D32) | `find_stale_import_runs` with a `running` run with `heartbeat_at = NULL` and a recent `started_at`, a fresh run and a run at `T + 1 min` | returns the `NULL` and the `T + 1 min` runs, not the fresh one; changes nothing (read-only); uses the shared query builder of decision 122 |
| *Rewrites (WP5)* | `test_fail_stale`, `test_stale_running_runs_are_detected_and_failed`, `test_stale_handling_skips_a_run_that_is_registering` (existing) | adapted to the new output, the shared predicate and the per-run transactions; business outcomes unchanged; CLI-1 and CLI-2 unchanged |

*CLI-4, CLI-5, CLI-6a, CLI-6b, CLI-7 and FS-1 are mandatory WP5 tests
(RG-16 is in 12.2.2); planned, none written or run (D32, 2026-12-22).
LL2-I7 above stays in WP6: it needs the importer to call the register.*

Clock rule for these tests [Approved, decision 69]: heartbeats and
gate decisions use the database clock; the importer's fake application
clock only drives business values (windows, checkpoints,
`retrieved_at`) and never a heartbeat or stale decision. Tests that
depend on staleness set heartbeats relative to the database clock, or
test `decision.decide` with explicit times (section 6.7).

---

## 13. Status of the design points

Status after the twelfth step of the design document (17.15, D25); the
decisions added since are D26 and D27 (17.16–17.19 and 17.21 decide
nothing; 17.20 records D26 (decision 95), the test and measurement
approach of 10.8.14, which closes no point in this table; 17.22 records
D27 (decision 96), the removal of the `retrieved_at` validation, a
detail of O-26; 17.23 records D28 (decisions 97–111), which decides
O-32b, O-32d, O-32f (a) and O-32h, O-32a and O-32e in part, and the WP4
boundaries, and opens O-32i and O-36 … O-41; 17.24 records D29
(decisions 112–116), which decides O-36, O-37 and O-38, codes the
decided timeouts as O-32j and O-32k, and opens O-42 and O-43; 17.25
records D30 (decisions 117–120), which decides O-43 and the class
hierarchy and redaction fallback of the register errors; 17.26 records
D31 (decisions 121, 121a, 121b), which decides O-44; 17.27 records D32
(decisions 122–129), the WP5 recovery specification, which opens and
closes no O-point but makes O-2 and O-4 precise and adds WP5 tests to
them, see the row "D32" in the table, after O-44; 17.28 records D33
(decisions 130–140, 2026-12-23), the acceptance of WP5 and the WP6
design decisions, which closes no O-point, records proposals for O-32c,
O-32i, O-39, O-40, O-41 and O-45 without deciding them, and opens O-46,
see the rows "D33" and "O-46"; 17.29 records D34 (decisions 141–150,
2026-12-23), which decides O-45 and O-46 and the N3 contract, see the
row "D34"). The open
points are ordered by decision moment in 13.1. The sentence that follows
describes the state when this table was written; WP1–WP3 have since
been accepted by the owner (status update at the top). **No PostgreSQL test in this table has been run.**
"Decided" means approved by the owner; "covered" means already settled
by an earlier approved decision; "implementation detail" means it is
approved together with this implementation design and needs no
separate decision; "to decide" needs an explicit owner decision. A
PostgreSQL test in the fifth column is evidence that is still missing;
the decision does not replace it.

| O | Subject | Decision or status | Design reference | PostgreSQL test still needed | Further owner approval |
| --- | --- | --- | --- | --- | --- |
| O-1 | One stale threshold | **Decided**: one central setting, default 30 min, `--stale-after-minutes` removed (6.5) | D18, decision 67 | PG-K2, PG-K3 | name and location of the setting, with this design |
| O-2 | Missing heartbeat | **Decided**: stale in gate and `fail-stale`, no `started_at` fallback (6.5, 7.1); made precise by D32 (decisions 122, 126): one shared query builder for the recovery candidates and `find_stale_import_runs`, the re-check in SQL with `stale_run_predicate`, fixed run summary without a fallback timestamp | D18, decision 68; D32 | PG-K4, PG-U5; WP5: FS-1, PG-K8 | no |
| O-3 | One clock | **Decided**: `clock_timestamp()` for heartbeats and stale decisions; tests do not mix clocks (6.7) | D18, decision 69; decision 40 | PG-K1, PG-K5, PG-L7 | no (consequence: O-26) |
| O-4 | `fail-stale` locks | **Decided**: scope → (source) → run `FOR NO KEY UPDATE SKIP LOCKED`, re-check after locks, one run per transaction (7.1, 7.3); flow, lock timeout per scope and error handling made precise by D32 (decisions 122–124) | D18, decision 70; decision 61; D32 | **PG-L10, PG-L11, PG-L12**; WP5: **PG-K9, PG-L20, PG-L21a … c, PG-G13** | no, unless a test fails |
| O-5 | Classification of request outcomes | **Decided** principle (9.4) | D19, decisions 71, 72 | — (client tests LL2-10, 10b, 13) | no |
| O-6 | Request category for non-transport client errors | **Covered** by decisions 71/72: `unknown`/`unknown_error`; decoding after headers `completed`/`parse_error` (9.4) | D19; D6 | — | no |
| O-7 | Unblock command | **Decided** rules; syntax `--admin-email`, `--reason` is a proposal (8.3) | D20, decision 75; D4, decision 63 | PG-A6, PG-A7 | syntax, with this design |
| O-7a | Must the administrator be active | **Decided**: existing and active administrator, reason required, both append-only (8.3) | D23, decision 85 | PG-A10 | no |
| O-8 | Downgrade | **Decided** rules; order and SQL in 11 | D20, decision 77 | MIG-5, MIG-6, MIG-6b, MIG-6c | no |
| O-8a | Lock the new tables before the downgrade check | **Decided**: one `LOCK TABLE … ACCESS EXCLUSIVE` in fixed order, children first (11 step 1) | D23, decision 86 | MIG-6d, MIG-6e | no |
| O-9 | TRUNCATE protection of `external_data_sources` | **Open, test evidence**; no extra trigger proposed | design doc 7.3 assumption | **PG-I4** | only if PG-I4 fails (then a separate decision on an extra trigger) |
| O-10 | `FOR NO KEY UPDATE` vs FK checks; partial unique indexes not counted as keys | **Open, test evidence**; the lock mode itself and its compatibility with `FOR KEY SHARE` are proven earlier by PG-L15/PG-L15n (WP1, section 1.1), the real foreign-key path only by the tests in the next column | D16, decision 59 | **PG-L1, PG-L1n, PG-L3, PG-L4** | only if a test fails (redesign) |
| O-11 | Retry chain | **Decided**: unique `retry_of_request_id`, linear, validation table (3.4, 5.4) | D19, decision 73; decisions 52, 53 | PG-R7, PG-R7b, PG-R7c | no |
| O-11a | Retry rules in the database | **Decided**: insert guard checks the previous attempt per reason; UNIQUE excludes branches (3.4) | D22, decision 83 | PG-R7b, PG-R7c, PG-R7d | no |
| O-12 | No CHECK on request timestamp ordering | Implementation detail (3.4); consistent with decision 69 | D15 | — | no |
| O-13 | Reporting a deferred-trigger failure at commit | Implementation detail (4.5) | decision 45 | PG-T2 | no |
| O-14 | Auth reason categories | **Decided** rules and the categories of the existing flow (3.5) | D20, decision 76 | PG-A9 | no |
| O-14a | `auth_success` category and catch-all | **Decided**: `whoami_logged_in_true`, catch-all `unrecognized_auth_outcome` (counts towards blocking); non-authentication failures produce no event (3.5) | D23, decision 85 | PG-A9, PG-A11, PG-A12 | no |
| O-15 | Size cap of rejected-row excerpts | Implementation detail: 8 KiB, 200 characters per value (3.7) | D8, decision 64 | constraint test in PG-S7 | no |
| O-16 | LL2 request types in reconciliation | **Decided**: types by HTTP operation; scope pass `launch_window_list`; no reconciliation type (9.3) | D22, decision 84 | — (LL2-18) | no |
| O-17 | `records_received` for LL2 | Implementation detail: NULL (design doc 7.1: "when available") | D15 | — | no |
| O-18 | LL2 account identities | Outside 3.5.3; provisional scopes stay | D17, decision 48 | — | not for 3.5.3 |
| O-19 | SATCAT storage batch size | **To decide**: no approved value; the earlier "1,000 rows per commit" was never a decision and is withdrawn; same question as O-32g; findings and options in 10.7; measurement plan (proposal, not run) in 10.8; pre-investigations (locks, test data, savepoints, environment) in 10.8.12 with open questions Q1–Q11 (10.8.11); ordered as B1 in 13.1; stays open until the results of 10.8.10 exist and the owner has assessed them | D1, decision 66 (partial storage), D25 (gap bound) | — (measurements, 10.8); PG-L13, PG-L14 proposed (10.8.12.1) | **yes** |
| O-20 | `not_validated` outcome requires a failed run | **Covered**: outcome cases 1–3 end `failed` | decision 23, design doc 6.1 A.5 | PG-S3 | no |
| O-21 | SQLSTATEs of trigger errors | Implementation detail | — | PG-T2, PG-R1 | no |
| O-22 | Dedicated register session per run | **Covered** by separate register transactions; the second session is an implementation detail | D2, design doc 7.1 step 2 | PG-L3 | no |
| O-23 | Gate tests and fake clocks | **Covered** by decision 69 (6.7) | D18 | PG-K1…K6 | no |
| O-24 | Own run not running | **Decided**: no HTTP, `not_sent`, `internal_error`, `import_run_not_running`; D13 separate (5.3, 9.6) | D19, decision 74; D13, D14 | PG-R13, PG-R14 | no (recording: O-28) |
| O-25 | Finalisation takes the scope lock | Implementation choice, approved with this design (5.2) | D16; design doc 8.1 for auth | PG-L5, PG-A5 | with this design |
| O-26 | All run timestamps on the database clock | **Decided**; monotone rules keep the checks valid; test consequences in 6.7; the validation `retrieved_at < run.started_at` is removed (D27, decision 96, 6.7, F11) | D21, decision 78; D27, decision 96 | **PG-K6**, **PG-K7**, LL2-I11 | no |
| O-27 | Heartbeat visibility | **Decided**: committed heartbeats before every attempt, during body reads and waits, at safe boundaries; restructured lookup batch (6.8) | D21, decisions 79, 80 | **PG-H1 … PG-H12** | no |
| O-28 | Own run already ended | **Decided**: no HTTP, registration finalised, `internal_error` / `import_run_not_running`, run unchanged, exit code 1 (9.6) | D22, decision 81 | PG-R13, PG-H11, LL2-I9 | no |
| O-29 | `completed` once headers are received | **Decided**; body failure recorded in `response_body_status` plus category; streamed reading is the mechanism (9.4) | D22, decision 82 | PG-R15 (client tests LL2-1, LL2-10, LL2-10c) | column and mechanism with this design |
| O-30 | Minimum PostgreSQL version | **Decided**: PostgreSQL 13 or later for this feature, start-up check `server_version_num >= 130000`, no compatibility implementation; repository documents only PostgreSQL 16 (development and tests) and declares no project-wide minimum (6.10) **Replaced 2026-12-23 by the PostgreSQL 16 policy** (Approved — project owner decision): PostgreSQL 16 is the only supported version of the first release; all WP6b acceptance tests on PostgreSQL 16; start-up check threshold unchanged, raising it is an open owner point (6.10). | D24, decision 90 | PG-H8, PG-H14 | no |
| O-31 | Start-up check of the heartbeat margin | **Decided**: refuse unless threshold ≥ 2 · B, B from the configured timeouts and constants (193 s with the defaults); assumptions logged; runtime gap warning (6.10) *(2026-12-28: the gap warning is WP6 work without a sub-phase, 6.11.9.18 (2))* | D24, decision 91 | PG-H15, PG-H1 | no |
| O-32 | A reliable upper bound for the heartbeat gap | **Direction decided**: header deadline + bounded scope-lock wait + bounded database phases with heartbeats at safe boundaries; gap recomputed; start-up accepts only a demonstrable fit (6.11); status of the parts in the rows below (still open: O-32f (b) and O-32g) | D25, decisions 92–94 | PG-G1 … PG-G12, HT-1 … HT-17, U-G1 | via O-32a … O-32h |
| O-32a | Mechanism of the header deadline | **Decided** (WB-14, 2026-12-23; amended 2026-12-27: DNS helper process, own network backend, duplicate registered before the connect; 6.11.9.9). *Before: decided in part* (D28, decision 102): the deadline includes a watchdog; the technique (socket shutdown via the httpcore `trace` extension; alternative `AsyncClient` with `anyio.fail_after`) stays a proposal to be proven (6.11.1). The owner's label O-32a was used for the connect timeout, now coded **O-32j** (decision 104; no decision renumbered) *Consolidated 2026-12-23 in 6.11.9 (not approved): WB-14 (trace + socket shutdown, keep-alive off; HT-4 redefined, HT-6); decision needed.* **Approved — project owner decision** (2026-12-23, WB-14; 6.11.9). | D25; D28 | HT-1 … HT-4, HT-6 … HT-17 | only if these tests fail |
| O-32b | Value of the HTTP deadline `D_h` | **Decided**: 190 s including the watchdog (D28, decision 102); configuration name `LL2_HTTP_DEADLINE_SECONDS` (WB-17, 2026-12-23; before: not decided); per HTTP attempt; scope see O-32i | D25; D28 | U-G1 | no |
| O-32c | Classification of an expired deadline | **Decided** (WB-16, 2026-12-23). *Before: proposal, to confirm* (not decided by D28): `transport_error`, possibly delivered, `network`; LL2 retried as a network error, Space-Track not; no retry rule changed (6.11.1). The owner's label O-32c was used for the read timeout, now coded **O-32k** (decision 105; no decision renumbered) *Status 2026-12-23:* still to confirm; proposal unchanged, summary `http_deadline_exceeded` (6.11.8 (9)). *Consolidated 2026-12-23 in 6.11.9 (not approved): WB-16 (`http_deadline_exceeded`, possibly delivered, `network`; confirmed run-not-running takes precedence); decision needed.* **Approved — project owner decision** (2026-12-23, WB-16; 6.11.9). | decisions 58, 72, 82; D6; D28 | HT-1 … HT-5, HT-12 … HT-14, HT-16 | no |
| O-32d | Lock timeout `L` and where it applies | **Decided**: `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, default 10 s, configurable, per lock acquisition (not a transaction deadline), in register and gate (WP4), recovery and backstop (WP5), unblock (WP7) (D28, decision 97). The importer's transactions get a separate setting (decision 101; O-40) | D25, decision 94; D28 | PG-G1, PG-G2, PG-G12 (WP4); PG-G10 (WP6, after O-40) | no |
| O-32e | Effect of a lock timeout | **Decided in part** (D28, decision 97): fail closed, no HTTP when registration or gate is not confirmed, no automatic gate retry (the alternative is rejected), dedicated `RequestRegisterLockTimeout`; the run outcome when the importer handles it is decided in WP6 (proposal: `database_error`, `account_scope_lock_timeout`, 6.11.2) | D25, decision 94; D28 | PG-G1, PG-G3, PG-G4 | the run outcome, with WP6 |
| O-32f | Time bound of database phases | **(a) Decided**: transaction budget with initial operational value `W` = 150 s (D28, decision 103; within `4W + D_h + r ≤ T/2`, 6.11.4); not empirically proven; WP6 may propose a change, never silently; mechanism and PG-G9 in WP6 (decision 107); technique O-41 (decided: WB-1 … WB-4). **(b) Open**: definitive value after the measurements | D25; D28 | PG-G9, PG-G11 (WP6) | (b) **yes**; O-41 |
| O-32g | SATCAT storage batch size | **To decide**: no approved or proposed value (the earlier "100 rows" is withdrawn); same question as O-19; options in 10.7; measurement plan (proposal, not run) in 10.8; pre-investigations in 10.8.12; ordered as B1 in 13.1 (one question with O-19); stays open until the results of 10.8.10 exist and the owner has assessed them | D25 | PG-G5, PG-G6 (independent of the value); measurements of 10.8 | **yes** |
| O-32h | Python work that cannot be interrupted (JSON decoding, per-row validation) | **Decided**: heartbeat gaps are accepted as a monitored operational risk; a missing heartbeat is stale; the watchdog bounds the HTTP call at 190 s; a crash or long database blockage can leave an unresolved `sending` row, recovered by the WP5 backstop; no guarantee that gaps cannot occur (D28, decision 106; 6.11.4, 6.11.5) | D25, decision 93; D28 | U-G1, PG-G11 | no |
| O-32i | Scope of the 190 s watchdog | **Decided** for LL2 (2026-12-23, WB-13): the whole call including the body; Space-Track outside WP6. *Before (new, D28; open until 2026-12-23):* decisions 102 and 106 speak of the total runtime of the HTTP call; 6.11.1 and HT-3 bound the time until the response headers and leave the body to the read timeout and progress heartbeats *Proposal 2026-12-23 (not approved):* for LL2 the watchdog covers the whole call until the body is read; Space-Track outside WP6 (6.11.8 (8)). *Consolidated 2026-12-23 in 6.11.9 (not approved): WB-13 (whole LL2 call; HT-3 redefined) and WB-15 (DNS, Option A recommended, HT-7); decision needed.* **Approved — project owner decision** (2026-12-23, WB-13, WB-15; 6.11.9). *2026-12-27:* the scope is unchanged; WB-15 now is Option B2, so that DNS is bounded too; the deadline bounds the network operation, not the return of the function (6.11.9.9 (5)). | D28; 6.11.1 | HT-1 … HT-17 | no |
| O-32j | Connect timeout | **Decided**: 10 s, bounds only the establishment of the connection (D28, decision 104; recorded by the owner under the label O-32a; code introduced 2026-12-22) | D28 | LL2-1, U-G1 | no |
| O-32k | Read timeout | **Decided**: 30 s; the total HTTP deadline of 190 s including the watchdog stays leading (D28, decision 105; recorded by the owner under the label O-32c; code introduced 2026-12-22). Applicability to LL2 and Space-Track, and to pool and write: O-39 (decided for LL2, WB-7) | D28 | LL2-1, U-G1 | no |
| O-33 | Throttle request when the own run has ended | **Decided**: always `LL2ImportRunNotRunningError`, never D14 (9.5) | D24, decision 87 | — (LL2-15, LL2-15b) | no |
| O-34 | Race between the active-administrator check and the unblock event | **Decided**: one transaction, scope lock then `FOR SHARE` on the user row (8.3) | D24, decision 88 | **PG-A13 … PG-A17** | no |
| O-35 | Semantics of the XID sentinel | **Decided**: conservative fail-closed guard, not an exact detector (6.8) | D24, decision 89 | **PG-H7, PG-H8, PG-H13** | no |
| O-36 | Mutual order of the hard refusals in gate check 4 and the hook contract | **Decided** (D29, decision 112): `extra_refusal` → `schedule_allows` → `class_slot` → account-wide windows; first applicable refusal decides; structured hook result (`outcome`, `reason`, `error_category`); hooks run by the register, read-only; `decide()` pure; categories `authentication`, `rate_limit`, `configuration` (5.1.1, 5.3) | D28, decision 111; D29 | D-1 … D-12, RG-13 | no |
| O-37 | Zero-row gate update and zero-row finalisation | **Decided** (D29, decision 113): variant A — re-read in the same transaction; a proven recovery (`not_sent`/`unknown` with `interrupted`) is an expected interruption; any impossible state is `RequestRegisterInvariantError` (subclass of `RequestRegisterUnavailable`); an uncertain commit stays `RequestRegisterUnavailable`; a finish overtaken by recovery logs a warning and returns normally, no second attempt (5.2.1, rule 7) | D28, decisions 100, 110; D29 | RG-8 … RG-11 | no (run category of the invariant error decided by D30, decision 117: `internal_error`) |
| O-38 | Exception classes for parameter, allowlist and sensitive-value failures | **Decided** (D29, decision 114): `RequestParameterError` with `RequestParameterNotAllowed`, `RequestParameterInvalid`, `SensitiveRequestParameter`, not subclasses of `ServiceValidationError`; run `internal_error`, never a record failure; only safe paths in messages and logs; `RequestRegisterConfigurationError` (`configuration`) for a missing policy or unknown scope (5.1.2, 5.5). Base class `Exception`, not `ValueError` (D30, decision 118); the configuration error outside the `RequestRegisterUnavailable` hierarchy, distinct from a hook's `configuration` refusal (D30, decision 119); redaction failure → fixed `error_summary_redaction_failed` (D30, decision 120) | D28, decision 110; D29; D30 | RG-7, RG-12, RG-14, RG-15; IC-3, IC-4 (WP6) | no |
| O-39 | Applicability of the read timeout of 30 s | **Decided** for LL2 (2026-12-23, WB-7): read, write and pool 30 s; Space-Track outside WP6. *Before (new, D28; open until 2026-12-23):* whether decision 105 changes the existing LL2 default (`read_timeout_seconds = 60.0`), applies to the Space-Track client, and also changes the pool and write timeouts that today equal the read timeout *Proposal 2026-12-23 (not approved):* LL2 read timeout 30 s, write and pool follow it; Space-Track outside WP6 (6.11.8 (7)). *Consolidated 2026-12-23 in 6.11.9 (not approved): WB-7 (LL2 30/30/30/10) and WB-8 (database connect, pool and TCP settings); decision needed.* **Approved — project owner decision** (2026-12-23, WB-7, WB-8; 6.11.9). | D28, decision 105 | LL2-1, U-G1 (WP6) | no |
| O-40 | Importer lock timeout: setting name and value | **Decided** (WB-5, WB-6, 2026-12-23) and built in WP6b.2. *Before: open* (new, D28): a separate, independently configurable setting (decision 101); not derived from `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`; no default assumed *Proposal 2026-12-23 (not approved):* `INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS` = 30 s, `L < L_imp ≤ W_stmt`, including run creation (Q9); the completion guard uses `L` instead (D33, decision 134) (6.11.8 (6)). *Consolidated 2026-12-23 in 6.11.9 (not approved): WB-5 (30 s as session option of the ingestion engine; `after_begin` as alternative) and WB-6 (`55P03` during run creation, PG-G10r); decision needed.* **Approved — project owner decision** (2026-12-23, WB-5, WB-6; 6.11.9). *2026-12-24: the uncertain `COMMIT` of the run creation is approved as design behaviour, a recorded deviation from WB-6 "others unchanged" (6.11.9.4).* | D28, decision 101 | PG-G10 (WP6) | no |
| O-42 | WP8 and the generic parts of WP6 | **Open** (new, 2026-12-22): budget mechanism, deadline/watchdog, start-up checks and `commit_heartbeat` call sites are placed in WP6; with that placement WP8 depends on WP6 (section 1). Whether these generic parts move to a separate work package is not decided; no split is made in this document | D28, decision 108 | — | before WP8 |
| O-45 | Final LL2 parameter allowlist mapping (9.3: request types, call sites, stored keys per type, value rules) | **Open** (new, 2026-12-22; WP6): the mapping of 9.3 is marked [Proposal] and is **not** a definitively approved decision; decision 57 is not changed by this entry. WP4 implements the proposed mapping provisionally in `LL2RequestPolicy`, unused by the importer. WP6 must review and record the mapping explicitly before the LL2 importer integration relies on it *Proposal 2026-12-23 (not approved):* required and optional keys per type, `limit` ≤ 100, `offset` ≤ 20,000, canonical lowercase UUIDs, non-canonical ids refused before `plan`, one parameter builder (9.3.1). **Decided** (D34, decisions 147–150, 2026-12-23): closed allowlist of the seven types with required, optional and forbidden keys; one central builder; the `LaunchCore` UUID normalisation kept (the refusal proposal withdrawn); `limit` ≤ 100, `offset` 0–20,000 with the paging start-up check; a deviating next-page `limit` fail-closed, the LL2 `limit` contract an external verification requirement (9.3.1). | 9.3; WP4 implementation report 2026-12-22 | — (WP6 specifies the tests) | no (decided; implementation WP6a) |
| O-44 | Retry validation in `plan`: error class and protection of R6 against concurrent retries | **Decided** (D31, decisions 121, 121a, 121b): R1–R6 before the insert, `RequestParameterInvalid`, no new class; L-prev `FOR NO KEY UPDATE` after the unlocked first read, R6 check after the lock, one transaction; 23505 on `uq_external_api_requests_retry_of` → `RequestRegisterInvariantError`; other database errors fail closed; no new constraint, no migration (5.4.1) | D31 | **RT-1 … RT-12, PG-L16 … PG-L19** | no; implemented with the owner's explicit permission and tested (2026-12-22, not committed; formal acceptance of WP4 pending) |
| D32 | WP5 recovery specification (no O-point) | **Decided** (D32, decisions 122–129, 2026-12-22): recovery flow with one shared stale query builder; errors and exit codes 0/4/1 (`4` checked as free); lock timeout per scope, also for the backstop; reporting without request ids; fixed summaries; backstop only in `ingestion fail-stale`; missing link = integrity finding `missing_account_scope_link`, exit code 1; `interrupted` reserved for recovery and the backstop (7.1–7.3, 5.1.2, 5.2.1) | D32; design doc 17.27 | **PG-K2 … PG-K4, PG-K8, PG-K9, PG-L10 … PG-L12, PG-L20, PG-L21a … c, PG-G1b, PG-G4b, PG-G13, PG-C1 … PG-C5**; CLI-4 … CLI-7 (CLI-6a, CLI-6b), FS-1, RG-16; PG-C6 optional | no; WP5 implementation needs separate, explicit permission (not started) *Status D33 (2026-12-23):* WP5 implemented, tested and formally accepted (decision 130). |
| D33 | WP5 acceptance and WP6 design decisions (no O-point) | **Decided** (D33, decisions 130–140, 2026-12-23): WP5 implemented, tested and accepted (precondition of decision 108 met); completion guard with invariant A on the database level and B in-process (seal), `plan` unchanged; scope → run lock order of the guard as an explicit exception for importer transactions; open requests → `failed`/`internal_error`/`open_requests_at_completion: planned=N sending=M`; `L` for the guard (decision 97 extended, exception to 101); completion lock timeout: rollback, no retry, no run-only failure transaction, run stays `running`, exit 1, `fail-stale` later; N3 with decision 113 unchanged; N4; transaction hygiene before every HTTP attempt; WP6a not operational before WP6b with a fail-closed start-up refusal; `transaction_timeout` outside WP6 (6.12, 6.11.2, 6.2, 6.3) | D33; design doc 17.28 | CG-1 … CG-9, HY-1, HY-2, N3-1, N4-1, SU-1 (6.12.12; 6.12.11 before D34) | no; WP6a implemented and tested (formal final acceptance pending); WP6b not started and needs separate, explicit permission |
| O-46 | Run-only failure path versus a foreign gate | **Open** (new, 2026-12-23, D33): the existing failure path (6.11.3 L7) fails a run with L-run only; by the reasoning of decision 135 a gate of another actor that has read `running` under L-scope could still commit `sending` afterwards. For the importer's own requests invariant B excludes it. Whether the failure path should also take L-scope first, or the window is accepted, is not decided (6.12.6) **Decided** (D34, decision 141, 2026-12-23): the failure of a `running` run goes through the terminal transition guard (scope → run, `L`, no run-only fallback); architecture test; limited `pending → failed` exception (6.12.3, 6.12.5, 6.12.6). | D33, decisions 131, 135 | — | no (decided; implementation WP6a) |
| D34 | Remaining WP6a decisions (O-45, O-46, N3) | **Decided by the owner and formally approved** (D34, decisions 141–150, 2026-12-23; the formal approval was pending when recorded): terminal transition guard for completion and failure including L7, architecture test, limited `pending → failed` exception (141); failure-transition lock timeout `L`, `55P03` without run-only fallback, original error primary (142); precise invariant A (143); `FinishOutcome` (144); `HookResult` refuses `interrupted` (145); controls A and B, `transport_error`/`possibly_delivered = false` after a failed control B, heartbeat before every attempt (146); LL2 request policy and builder (147), UUID normalisation kept (148), `limit`/`offset` bounds and paging start-up check (149), next-page `limit` fail-closed with an external verification requirement (150) (6.12, 9.3.1) | D34; design doc 17.29 | CG-*, TT-1 … TT-9, N3-1 … N3-6, HK-1, HY-1 … HY-8, N4-1, SU-1, AL-1 … AL-13 (6.12.12) | no; WP6a implemented and tested under separate permission (WP6a status update in the introduction); formal final acceptance pending; not operational before WP6b (decision 139). *2026-12-23: WP6a formally accepted by the owner; still not operational (decision 139); WP6b design consolidated in 6.11.9, not approved.* |
| O-43 | Run category of `RequestRegisterInvariantError` | **Decided** (D30, decision 117): `internal_error`, summary `register_invariant_violation`; the class stays a subclass of `RequestRegisterUnavailable` (fail-closed safe stop); WP6 classifies it before the general `RequestRegisterUnavailable` mapping; run classification and register safety are separate aspects (5.1.2, 9.6) | D29, decision 113; D30 | RG-9 (WP4, hierarchy); IC-1 (WP6, run category) | no (mapping code in WP6) |
| O-41 | Technique of the transaction budget | **Decided** (WB-1 … WB-4, 2026-12-23) and built in WP6b.2; only the value of `ε_max` is open (WP6b.5). *Before: open* (new, D28): `W` is decided (decision 103); whether the mechanism is option 1 of 6.11.3 (client-side `before_cursor_execute` hook setting `statement_timeout` to the remaining budget) is not separately decided *Conditional proposal 2026-12-23 (not approved):* S2b + S2c on a separate lazy ingestion engine, `W_stmt` = 140 s, `I_idle` = 10 s within `W` = 150 s; ε not bounded; conditions BG-6, BG-7, I-1, BG-9 (6.11.8 (1)–(4)). Precondition approved: decision 138. *Consolidated 2026-12-23 in 6.11.9 (not approved): WB-1 (S2b + S2c, session backstops), WB-2 (`ε` method and `ε_max`), WB-3 (INERROR and savepoint rule, BG-13, BG-14), WB-4; decision needed.* **Approved — project owner decision** (2026-12-23, WB-1 … WB-4; 6.11.9). *2026-12-23: implemented and tested in WP6b.2 (formal acceptance pending; *formally accepted 2026-12-24*); BG-9 measured, record and owner decisions A–D in 6.11.9.17; the value of `ε_max` (WB-2) stays open for WP6b.5.* | D28, decisions 103, 107 | PG-G9 (WP6) | only the value of `ε_max` (WB-2), in WP6b.5 |

**PostgreSQL proofs that must pass before the register and the LL2
integration are accepted** (none of them has been run): PG-L1 with
negative control PG-L1n, PG-L2, PG-L3, PG-L4 (O-10); PG-L10, PG-L11,
PG-L12 (O-4); PG-L15 with negative control PG-L15n (W1, O-10); PG-I4
(O-9); PG-K1, PG-K2, PG-K4, PG-K5, PG-K6 and PG-K7 (O-3, O-26); PG-H1 … PG-H12 (O-27, in particular PG-H7, PG-H8 and PG-H13 for
the sentinel); PG-H14, PG-H15 (O-30, O-31); PG-A13 … PG-A17 (O-34);
PG-G1 … PG-G12 and the HTTP tests HT-1 … HT-17 (O-32; HT-6 … HT-17 added
since, 6.11.9.13); PG-R7b, PG-R7c,
PG-R7d (O-11a); MIG-6d, MIG-6e (O-8a); PG-T2 and PG-T7 (deferred
trigger at commit and under `SET CONSTRAINTS`). **They are not all part
of WP1.** Section 1.1 assigns each to the work package that introduces
the functionality it needs: WP1 proves PG-L15, PG-L15n, PG-L2, PG-K1,
PG-K5, PG-K6, PG-K7, PG-H7, PG-H8, PG-H12 and PG-H13 (plus LL2-I11,
CLI-1, CLI-2 and the regression suite, with zero skipped PostgreSQL
tests, section 1.1); the others follow in WP2–WP8. If one of them fails,
the affected design part is revised and presented again; no decision in
this table replaces that evidence.

Not decided here and not invented: the account identities behind the
LL2 scopes; the real behaviour of PostgreSQL locks in this code base;
the per-type exception mapping; the extra TRUNCATE protection of
existing tables.

### 13.1 Open points ordered by decision moment [Ordering, 2026-12-22; no decision]

**Status.** This subsection only **orders** the points that are still
open, by the moment at which they can responsibly be decided. It
decides nothing, changes no approved decision, and chooses no value,
strategy or mechanism. It was prepared read-only from both documents
at HEAD `6d41bef` (working tree clean) and sharpened at HEAD `13f8e36`
(approval boundaries, A3, synthetic versus real changes, error
semantics, V2). Every open point has **one
primary entry** below; other places refer to it. Neither 100 nor 1,000
rows per batch is approved: both earlier figures are withdrawn as
values (10.7) and may at most appear as measurement points. No
guaranteed heartbeat gap is claimed (6.11.4, 10.8.6).

**Update 2026-12-22 (10.8.14, D26, decision 95).** The owner chose the phased approach C
with the existing PostgreSQL test infrastructure as basis (D26). The separate
pilot environment of 10.8.13 (O2b) is parked: not executed, replaced
by C/B. The term "pilot" is kept in this subsection so that the
group labels and references stay stable, but it now means the
measurements of step 5 of 10.8.14.7 on a disposable PostgreSQL test
container (10.8.14.3). They run only after the SATCAT adapter and
importer exist. Rows A1–A4 and the order in 13.1.4 are updated
accordingly. A8 (schema route) is new. Text that refers to O1, O2a,
O2b, the 24 GB threshold, PS1–PS10 or 10.8.13.10 describes the parked
pilot and is no longer a condition.

**Update 2026-12-22 (D28, decisions 97–111; design document 17.23).**
Decided since: B5 (O-32d; O-32e in part: lock timeout 10 s per
acquisition, `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, fail closed, no
automatic gate retry, `RequestRegisterLockTimeout`; Q9 excluded; the
importer lock timeout separate and still open, O-40); B4 in part (O-32b:
190 s including the watchdog; connect 10 s and read 30 s, recorded by
the owner under the labels O-32a and O-32c; the classification of an
expired deadline, the watchdog technique and its scope (O-32i) stay
open); B2 (a) (`W` = 150 s, initial operational value; technique
O-41); B3 (O-32h: gaps accepted as a monitored risk). B2 (b), B1, B6,
B7, B8, B9 and group C are unchanged. The rows below keep their
original wording; this note and section 13 give the current status.
*(2026-12-23: the scope of the watchdog, O-32i, is decided by WB-13.)*
*(2026-12-27: also decided since 2026-12-23 are O-40 (WB-5, WB-6), the
watchdog technique O-32a (WB-14, amended 2026-12-27), the classification
O-32c (WB-16) and O-41 (WB-1 … WB-4).)*

**Update 2026-12-22 (D29, decisions 112–116; design document 17.24).**
O-36, O-37 and O-38 are decided; WP4 still needs separate, explicit
permission. *Update (D30, decisions 117–120; 17.25):* O-43 is decided
(`internal_error`); the base class of the parameter errors, the position
of the configuration error and the redaction fallback are decided.
Where the rest of this D29 note names O-43 as open, that is the state
before D30. New open points: O-42 (generic WP6 parts and WP8) and O-43
(run category of an invariant error). Still open before WP6: O-32i,
the classification of an expired deadline (O-32c), O-39, O-40, O-41,
O-43 and the reading of `r` (6.11.4). The connect and read timeouts are
coded O-32j and O-32k. *(2026-12-23: O-32i is decided by WB-13, O-39
by WB-7, O-32c by WB-16, O-40 by WB-5 and WB-6, and O-41 by WB-1 …
WB-4.)*

**Terms used here** [Proposal; updated by 10.8.14]: the **pilot** is the technical
measurement of phases 1 and 2 of 10.8.12.4 (originally WSL2 and the
disposable environment of 10.8.2; now the disposable test container of
10.8.14.3; logical results and indicative timings). The
**definitive measurement** is phase 3 (production-like environment).
"After the pilot" therefore means "after the pilot, and for capacity
questions after phase 3". The PostgreSQL proofs of section 13 (assigned per work package in section 1.1) are
implementation tests, not part of the pilot.

Markers: **[Existing]** fact from code or documents; **[Approved]**
decision of the owner; **[Proposal]**; **[Assumption]** not proven.

**Approval boundaries** [Proposal for how approvals are separated; the
requirement of the implementation approval itself is Approved, design
document 17.3]. Two approvals are distinct and neither replaces the
other:

* **Pilot approval** (A1, A2) covers only: the concrete disposable
  environment of 10.8.2; using Docker and downloading the PostgreSQL
  image; the storage location and the disk-space check; a measurement
  harness outside the repository; a code export without `.env`; the
  check that the pilot database is isolated (test-database rules of
  F-M15, `current_database()` and server address verified before any
  DDL); teardown and its verification. *Under 10.8.14* the pilot
  approval (A1, A2, A8) covers the disposable measurement container and
  the conditions of 10.8.14.3, the schema route of 10.8.14.5 and steps
  4 and 5 of 10.8.14.7. It can be requested only once the SATCAT
  adapter and importer exist. *Historical:* 10.8.13 had refined the
  pilot approval with a storage option, three isolation layers,
  integrity checks and stop conditions PS1–PS10, limited by 10.8.13.10
  (O2b, 24 GB on `E:`). That refinement is parked and is no longer
  requested.
* **Implementation approval** (design document 17.3, blockers 2 and 3)
  consists of the separate approval of this implementation design and
  the separate, explicit permission to start WP1 and phase 3.5.3.

**A pilot approval never implies an implementation approval**: it
permits no change to production code, models, migrations,
configuration or tests in the repository, and no start of WP1.

#### 13.1.1 Group A: decide before the pilot

*A-safety: necessary before anything is run.*

| # | What has to be decided | Why before the pilot | Options and consequences | Kind |
| --- | --- | --- | --- | --- |
| A1 | Whether the measurement set-up may be prepared and run, and how each condition of 10.8.14.3 (b) is implemented: own disposable container from the recorded image, non-default loopback port, identity markers checked before DDL and storage (including proof that it is not the development server), no external API and no credentials, the measurement harness and where it lives, teardown verified (the full list of the pilot approval above). *Historical:* originally the conditions of 10.8.2 and 10.8.13 | nothing in the plan may run without it; every task so far excluded harnesses, containers and databases; under 10.8.14 it can only be requested once the SATCAT adapter and importer exist (step 4 of 10.8.14.7) | (a) approve a concrete set-up that meets 10.8.14.3; (b) approve with changes; (c) postpone: no measurement, O-19/O-32g stay open without evidence | safety condition |
| A2 | Storage of the measurement database | `C:` (SSD) is 99 % full (9.9 GB free) and holds the sample, the WSL2 disk of `Ubuntu-24.04` and Docker Desktop's data disk (10.8.13.1, 2026-12-22) [Existing]. Decision D26 (item 4; 10.8.14.3 condition 5) prescribes own temporary storage, preferably `tmpfs` with an explicit size limit [Approved, D26] | open: the value of the `tmpfs` size limit and the memory check against the WSL2 VM (7.7 GiB shared); whether any disk-backed storage is needed at all (it would bring back the `C:` question). *Parked:* the options O1, O2a, **O2b** and O3 of 10.8.13.2 and the 24 GB threshold of 10.8.13.5 (10.8.14.2) | safety condition |
| A8 | Schema route for the measurement database (new, 10.8.14.5) | the existing tests use `create_all()`, which is not the full migration chain; `alembic/env.py` loads `.env` and uses the development engine (F-M11, F-M12) [Existing] | to be fixed before the measurement: whether `create_all()` suffices for the measurement; whether the real migration chain is necessary; how a migration runs safely on the disposable database; how the schema is shown to match the intended version. The export route of 10.8.2 is one candidate, not chosen. An unguarded Alembic run through the existing `alembic/env.py` is excluded [Approved, D26 item 4 with 10.8.14.3 condition 8] | safety condition |

*A-basis and A-scope: needed to define the pilot; may be decided
provisionally and labelled, and investigated during the pilot.*

| # | What has to be decided | Why before the pilot | Options and consequences | Kind |
| --- | --- | --- | --- | --- |
| A3 | Code basis of the pilot. **Status: resolved by D26** (decision 95, item 3): the measurements wait for WP1 and the SATCAT adapter and importer, so the code basis is the code after WP8; option (a) is not part of the current scope | the statements per row and the run-lock mode differ before and after WP1 (10.8.1, 10.8.3) [Existing]; WP1 requires approval of this design and of the start of phase 3.5.3 (design document 17.3, blockers 2 and 3) [Approved rule] | *Under 10.8.14* measurements wait for the SATCAT adapter and importer (D26 item 3), so option (b) is the course and option (a) is not part of the current scope (parked, not excluded for later). Original options: (a) pre-WP1 reference on the existing code: **only a technical reference measurement**; the code version (commit, export checksum) and the database version (`version()`, image digest) are recorded **before** it starts; results labelled "reference" and repeated after WP1; it gives **no** permission for WP1 or for any implementation of phase 3.5.3; (b) wait for WP1: representative code, but WP1 may start only after the separate explicit approval of this implementation design and of the start of phase 3.5.3 (design document 17.3) | practical condition; option (b) depends on the implementation approval |
| A4 | SATCAT adapter spec and fingerprint used in the pilot (**Q2**; fingerprint: **Q11**, primary entry in 10.8.11). **Status: the spec part is resolved by D26** (item 3: the real adapter of WP8; Q2 superseded); **Q11 (fingerprint v1) stays open** | without a spec the service skips the fingerprint and entity checks (F-M9), so the changed-row path would be measured too cheaply | *Under 10.8.14* the real adapter (WP8) is used (D26 item 3); option (a) is not part of the current scope. Q11 (the fingerprint v1 itself) stays open. Original options: (a) measurement-only spec reproducing §4 with the **proposed** fingerprint v1 (complete content), labelled, never an approval of v1; (b) wait for WP8 | architecture-related; provisional choice possible |
| A5 | Scope of the pilot: scenarios, batch strategies, savepoint strategies to compare, and the *changed* modification of scenario C (**Q6**, primary entry in 10.8.11) | the harness and the data preparation depend on it | scenarios A, B, D1–D4 are possible now; D5 only after WP2 [Existing, 10.8.3]; batch strategies A–D of 10.8.5 (C only as a recorded duration while O-32f has no mechanism); savepoint strategies S0 and S1 of 10.8.12.3 as **measurement variants**, not as a choice of Q7; for the changed class: (i) lower `FILE`, labelled synthetic; (ii) a rename with synthetic values, labelled; (iii) no changed class in the pilot; (iv) wait for real data (group C). (i) and (ii) depend on Q11: if a future fingerprint excluded the modified field, the class would measure the `unchanged` path instead. **Synthetic changes** (i, ii) serve only to test storage and fingerprint behaviour; they are **no evidence** of how Space-Track records really change. **Real changes** are only those observed between successive genuine Space-Track responses (C1, C2) | practical; investigation choice |
| A6 | When the thresholds of 10.8.9 are fixed (**Q5**) | 10.8.9 requires thresholds before the measurements that are assessed against them | (a) before the pilot: strict pre-registration; pilot results can feed the assessment; (b) after the pilot, before phase 3: the pilot results are then only orientation and not used for the decision. The thresholds can be stated as fractions of `W` while O-32f is open | methodological condition |
| A7 | Phasing and the status of WSL2 results (remaining part of **Q1**). **Status: phasing resolved by D26** (items 4 and 5); open: only an explicit statement that another environment is representative, if phase 3 is not run | the pilot must not be read as a capacity result | *Under 10.8.14:* phases 1 and 2 on the disposable test container; with `tmpfs`, commit and flush costs are not measured at all (10.8.14.4); phase 3 only if the results give cause (D26 item 5). Original options: (a) accept the phasing of 10.8.12.4 (WSL2 indicative, phase 3 definitive); (b) the owner declares another environment representative (explicitly, with its limits) | methodological condition |

#### 13.1.2 Group B: decide after the pilot (and, for capacity, after phase 3)

| # | Primary question | Evidence needed | Scenarios / tests | Criteria to fix beforehand | Decision possible only then |
| --- | --- | --- | --- | --- | --- |
| B1 | **O-19 = O-32g**: SATCAT storage batch strategy and value(s) | 10.8.10 items 1–7: per-row duration per outcome and its trend in a batch, maximum transaction and commit durations, total storage time, database load, peak memory, observed gaps | scenarios A, B, C, D1–D4 (D5 after WP2) over the grid of 10.8.8; capacity values from phase 3 | 10.8.9 thresholds (A6), `W` (B2) | choice of strategy A–D of 10.8.5 and of any value |
| B2 | **O-32f**: transaction budget (maximum transaction duration): mechanism and `W`, decided in two parts (6.11.5). **(a) First operational value**, with the mechanism: decided explicitly by the owner **before WP6** (the start-up check of decision 93 refuses without `W`); independent of phase 3 and of the SATCAT measurements; labelled "initial operational value, not empirically supported". **(b) Definitive value**: after the measurements | (a) minimum basis: the chosen mechanism (6.11.6); the decided `D_h` (B4) and `L` (B5); the admissible maximum computed with the formula of 6.11.4 for the actual settings (`W ≤ 162 s` with the current defaults and `T = 1,800 s`); `L ≤ W`; a written statement of the consequence of a too small `W` (runs fail closed with `transaction_budget_exceeded`, no data loss, the run stays visible as failed) and of a too large one (bounded by rule 3 of 6.11.5); which importers it applies to (LL2 in WP6; Space-Track separately before WP8 acceptance). (b) statement, commit and Python-overshoot durations (10.8.6); PG-G9 (budget cancels at the remaining budget), PG-G11 (observed gap) | (a) none required beforehand; PG-G9 and PG-G11 in WP6 (D28, decision 107) check the mechanism and record the overshoot. (b) PG-G9, PG-G11; scenarios A–C (D26, steps 5 and 6); commit cost only from phase 3, if D26 item 5 applies | (a) the admissible maximum from 6.11.4, which depends on `D_h` (B4) and `L` (B5). (b) as (a), plus the thresholds of 10.8.9 (A6) | (a) mechanism and first value; re-assessed when `D_h`, `L` or `T` change, when PG-G9/PG-G11 show a relevant overshoot, when `transaction_budget_exceeded` occurs in operation, and at the latest at (b). (b) definitive value, by a new explicit decision. Whether a budget exists at all: under decision 93 "no hard bound" would require changing that decision |
| B3 | **O-32h** and the start-up acceptance of the gap (O-32, decision 93): what to do with work that cannot be interrupted | decoding and validation times of the sample (S4, S5) as indicators; PG-G11; U-G1 | pilot phase 1/2 for indicators; phase 3 for values | the allowance `T/2 − B_bounded` (6.11.5) | accept with declared and monitored allowance, or refuse until bounded; **no guaranteed gap** while `P` and the commit are not bounded |
| B4 | **O-32a, O-32b, O-32c**: header deadline mechanism, value, classification | HT-1 … HT-5 (watchdog interrupts every phase; no expiry after headers; retry rules unchanged) | HTTP tests, independent of the SATCAT pilot | — | mechanism (O-32a) after HT-1/2/4; value (O-32b) and confirmation (O-32c) can be decided in parallel, the value influences `W`'s admissible maximum |
| B5 | **O-32d, O-32e** (including **Q9**, run creation): lock timeout `L`, where it applies, and the effect of a timeout | PG-G1, PG-G2, PG-G3, PG-G4, PG-G10, PG-G12; PG-L13, PG-L14 if accepted (10.8.12.1); how often legitimate waits occur (pilot contention variants) | PG tests; pilot variants with a concurrent run-creation attempt | which waits are acceptable as failures (a new failure cause) | value and scope of `L`, behaviour on timeout, message for run creation |
| B6 | **Q7** (Q3 merged into it): savepoint strategy of the SATCAT importer | S0 versus S1: per-row overhead, subtransaction ids, overflow effects with concurrent reads, commit cost (10.8.7) | scenarios A and B with both variants; concurrent read workload | depends on **B7** (whether a row may be skipped) | S0, S1, S2 or another strategy |
| B7 | **Q8**: a validated row that cannot be stored (NUL character, non-finite number) | category R2 of 10.8.13.7 (valid under the source schema, but not processable by the current storage implementation before its first write): a read-only count in the sample (phase 1, no database; zero does not close B7); category R3 (error during database storage): D1–D4 under savepoint variants S0 and S1 show which handling options are technically possible; future frequency from group C (C6). R1 (invalid under the source schema, rejected **before** storage) follows approved rules and is not part of B7 | phase 1 count (R2); scenarios D1–D4 (R3) | — | run-fatal handling, or a change of the approved rejection categories (a change of §6.1 A.7 and of the proposed CHECK list of 3.7, owner approval) |
| B8 | Whether the existing storage service stays suitable, or a bulk path (10.7.6 option F) must be designed | criteria 4 and 5 of 10.8.9 | as B1 | 10.8.9 | keep `register_payload`, or start a separate design for a bulk path that keeps the approved semantics |
| B9 | Description of the target production environment (**Q10**) | input from the owner (host, storage, PostgreSQL configuration, client placement), not a measurement | — | — | defining phase 3; without it B1, B2 and B3 cannot be closed on capacity grounds (10.8.12.4). Under 10.8.14 phase 3 is prepared only if the results give cause (step 7 of 10.8.14.7); whether B1–B3 can then be closed without phase 3 needs the owner's explicit statement that another environment is representative (A7) |
| B10 | Implementation proofs of section 13 (O-4, O-9, O-10, O-3/O-26, O-27/O-35, O-30/O-31, O-34, O-11a, O-8a, PG-T2/PG-T7), the per-exception-type mapping (decision 72, LL2-13) and the unit test of the write and pool timeouts (6.10) | the listed tests | WP1 and the client tests, not the pilot | — | a decision is needed only if a proof fails (redesign) |

Database load and commit cost are evidence for B1 and B2, not separate
decisions.

**Order B7 before B6.** The savepoint strategy (B6, Q7) is decided only
after the handling of valid rows that cannot be stored (B7, Q8),
because B7 decides whether a row may ever be skipped inside a batch,
and only that would require a per-row savepoint (10.8.12.3, answer 4).

**Working hypothesis for the pilot** [the first point Approved; the
second and third **Proposal, not approved by the owner**]:

1. invalid rows are rejected **before** storage (step 6, §6.1 A.3–A.7,
   decisions 64 and 66) [Approved];
2. a storage error of a valid row rolls back the **whole** storage
   transaction concerned (the batch, or under strategy D the single
   storage transaction), the run fails, and earlier committed batches
   stay (consistent with decision 66) [Proposal];
3. partial storage **within** a failed batch is not accepted (consistent
   with the count equality of §6.1 A.6) [Proposal].

Points 2 and 3 describe strategy S0 of 10.8.12.3; they are used to
define the pilot and are open until B7 and B6 are decided. S0 and S1
stay **measurement variants**; no savepoint strategy is chosen.

#### 13.1.3 Group C: waiting for real Space-Track data or external confirmation

| # | Question | Established from the one sample (16.11) [Existing] | Hypothesis only [Assumption] | Evidence still missing |
| --- | --- | --- | --- | --- |
| C1 | Which SATCAT fields change, and what a representative changed record looks like (feeds A5/Q6 and Q11) | shape of one response; 24 fields; one row per NORAD; aliases equal in every row; `FILE` values 9552–9693 and their distribution; null counts; numbers as strings | which fields change and how often; that renames occur in SATCAT rows (documented only as a kind of name change, 16.7); the "15 %" of changed records (a documented best-practice statement, not measured) | a second genuine full response of a later day (and preferably several), obtained within the one-request-per-day rule; the sample shows **no** change and is not used as evidence of one; synthetic changes (A5) are no evidence either. Stays open until enough real data exists |
| C2 | Whether every change raises `FILE`, whether `FILE` rises per object, whether unchanged rows are delivered again with a new `FILE`; removals | — | all of it (§6.1 C, V7) | genuine delta responses and full responses of several days; synthetic data cannot answer it. Stays open until enough real data exists |
| C3 | Completeness of every full request; stability and meaning of `Total`, `Limit`, `LimitOffset` (V7) | one response with `ReturnedRows` = `Total` = array length | completeness and stability in general | more responses or documentation; the import already fails closed (D1, approved), so this blocks nothing |
| C4 | Future response size (V6; input for B3/O-32h) | 33,643,402 bytes, 71,702 rows on 2026-12-21 | growth | later responses |
| C5 | Throttling and maintenance responses (V12), retry counting (V10) | — | — | real account use; the design already treats them conservatively (D6, decision 72; register counting in 7.1), so they block nothing |
| C6 | Frequency of R2 rows (10.8.13.7: valid under the source schema, not processable by the current storage implementation before its first write) in future responses (feeds B7/Q8) | not checked in the sample (16.11 did not check NUL characters) | — | the pilot's phase-1 count of R2 rows in the sample and later responses |

**Outside phase 3.5.3** (listed for completeness, not grouped): LL2
account identities (O-18); the procedure for moving a source to another
scope; outcome rows for deltas; D3, V3, V5, V9, V11 (phases 3.5.4 and
3.5.5); the citation wording V13 (any public display); reuse of the
Space Fence analyst range; the design of baseline comparisons (6.7 of
the design document).

#### 13.1.4 Dependencies and proposed order of decisions [Proposal]

| Point | Requires first | Can run in parallel with | Remains dependent on |
| --- | --- | --- | --- |
| A1, A2, A8 | the SATCAT adapter and importer (steps 2 and 3 of 10.8.14.7) for the approval itself; the set-up can be designed earlier | A3–A7 | — |
| A3 | resolved by D26 (no further decision) | — | — |
| A4 (spec part resolved by D26; Q2 superseded; Q11 open) | WP8 for the real adapter spec; Q11 provisional before WP8 | A5–A7 | Q11 final: C1, C2 |
| A5 (Q6) | A4 | A6, A7 | C1 for a realistic changed class |
| A6 (Q5) | — | A3–A5 | `W` (B2) for absolute thresholds |
| A7 (Q1, phasing resolved by D26) | — | A4–A6 | B9 for phase 3 |
| B4 (O-32a/b/c) | — | everything in group A and the pilot | — |
| B10 (proofs) | per work package (section 1.1); WP1 after the approvals of 17.3 | the pilot | — |
| B7 (Q8) | pilot phase 1 | B4, B10 | C6 |
| B6 (Q7) | B7, pilot | B5 | — |
| B5 (O-32d/e, Q9) | PG-G tests; pilot contention variants (see the open point below the order) | B4 | — |
| B2 (a) (O-32f, first operational value) | B4 value, B5 value; before WP6 | — | — |
| B2 (b) (O-32f, definitive value) | B2 (a); the measurements of D26 (steps 5, 6); phase 3 only if D26 item 5 applies, otherwise an explicit statement under A7 | — | — |
| B1 (O-19 = O-32g) | A6, B2 (b), phase 3 or an explicit statement under A7 | B6, B8 | — |
| B8 | B1 evidence | — | — |
| B3 (O-32h, gap acceptance) | B2, B4, B5 (see the open point below the order) | — | C4 for future body sizes |
| C1–C6 | real data (operator action) | everything | — |

Proposed order (updated for 10.8.14; the steps refer to 10.8.14.7):

1. **Implementation, each part under its own approval** (steps 2 and
   3, implementation approval of 17.3, not a pilot approval): WP1 with
   its proofs (section 1.1), then WP2–WP8, each with the proofs of
   section 1.1 (**B10**). **B4** runs in parallel. Before WP6:
   **B2 (a)** (the start-up check of decision 93 refuses without
   `D_h`, `L` and `W`); for B5 and B3 see the open points below.
2. **Before measuring:** **A6** (thresholds), preferably before
   implementation ends; then **A1, A2, A8** (safety, storage, schema
   route; step 4) and **A5** and the remaining part of **A7** (scope;
   A3 and the spec part of A4 are resolved by D26).
3. **The pilot, phases 1 and 2** (step 5).
4. **After phase 1:** **B7**, and only then **B6**.
5. **Assessment** (step 6). Only if the results give cause: **B9** and
   phase 3 (step 7). Then **B2 (b) → B1 → B8 → B3**. Without phase 3, B1, B2 (b) and B3 can be
   closed on capacity grounds only if the owner explicitly declares
   another environment representative (A7, B9). B2 (a) never depends on
   phase 3.
6. **Group C** whenever real data becomes available, followed by a
   review of A5/Q6 and Q11.

C1, C2 and Q11 stay open until enough real data exists; synthetic
pilot data does not close them.

**Open points for the owner (not settled in this round):**

* *B5 (O-32d/e).* Decision 93 also needs `L` (and `D_h`) before WP6,
  and section 14 places the register's lock timeout in WP4. B5 still
  lists the "pilot contention variants" as a prerequisite, and under
  D26 those exist only after WP8. Whether B5, like B2, gets a first
  operational value before WP4 that is independent of those variants
  is an owner decision. Until it is taken, B5 blocks WP4 and WP6.
  *Resolved (D28, decision 97):* `L` = 10 s, independent of the
  contention variants; B5 no longer blocks WP4. Still open from B5:
  the importer lock timeout (decision 101, O-40) and Q9 (run creation),
  both before WP6 (*decided since, 2026-12-23: WB-5, WB-6*).
* *B3 (O-32h).* The start-up acceptance of 6.11.5 (decision 93) has to
  know, before WP6, whether an unbounded `P` is accepted with a declared
  and monitored allowance or refused until bounded. B3 is ordered after
  phase 3. Whether a first choice for LL2 is made before WP6, and the
  definitive one for SATCAT later, is an owner decision. *Resolved
  (D28, decision 106):* accepted as a monitored operational risk.
* *Before WP4 implementation* (from D28): O-36 (order within gate step
  4), O-37 (zero-row cases), O-38 (exception class for parameter
  failures). *Resolved (D29, decisions 112–114).* *Before WP6:* O-32i,
  O-39, O-40, O-41, the confirmation of O-32c, the reading of `r`
  (6.11.4) and Q9; *added 2026-12-22:* O-45 (final LL2 allowlist
  mapping, before the WP6 importer integration). *Resolved (2026-12-23):*
  O-32i (WB-13), O-39 (WB-7), O-40 (WB-5, WB-6), O-41 (WB-1 … WB-4) and
  O-32c (WB-16). *Before WP8:* O-42.

*Historical:* the earlier order started with **A1 → A2** for the
separate pilot environment of 10.8.13. That pilot is parked (10.8.14).

#### 13.1.5 Points no longer open as separate questions

| Point | Status |
| --- | --- |
| Q3 (per-row savepoint) | analysed (10.8.12.3); the remaining choice is Q7 (B6) |
| Q4 (wait through the source row) | answered from the code (10.8.12.1); only the proofs remain (B5) |
| Q1 (WSL2 as measuring machine) | resolved in part by D26 (decision 95, items 4 and 5); remaining: what "production-like" means (B9) and an explicit representativeness statement if phase 3 is not run (A7) |
| Q2 (measurement-only adapter spec before WP8) | superseded by D26 (decision 95, item 3); Q11 stays open separately |
| A3 (code basis of the measurements) | resolved by D26 (decision 95, item 3): the code after WP8 |
| O-1 (setting name), O-7 (syntax), O-25, O-29 (column and mechanism) | not separate decisions: approved together with this design |
| V2 | accepted under D4 [Approved]. Cookie name, failed-login response, lockout policy and the logout method remain unconfirmed in the documentation (design document 8, 15.2), but the approved design does not depend on them (no cookie name, success only on `whoami`, one login per run, no automatic retry, a failed logout ends nothing, unrecognised outcomes classified by decision 85); no design question remains open |
| V4 for `satcat` | confirmed by the sample (16.11) |
| "1,000 rows per commit" (O-19), "100 rows per batch" (O-32g) | withdrawn as values (10.7); neither is a proposal or a decision |

Kept deliberately open (state of 2026-12-22; *of the O-32 points only
O-32f (b) and O-32g are still open, see the table of section 13*):
O-19 = O-32g; O-32a … O-32f (O-32f in two
parts, 6.11.5) and O-32h; Q5–Q11; the PostgreSQL proofs; group C. No point of this subsection is
a decision of the owner.

---

## 14. Change list per file (for the implementation)

| File | Change | Kind |
| --- | --- | --- |
| `backend/app/services/ingestion_service.py` | WP1: `_lock_import_run`: `with_for_update(key_share=True)`; `_db_now`; `started_at`, `heartbeat_at` and `completed_at` from `clock_timestamp()` with monotone rules (decision 78), including `_mark_failed`; stale cutoff and the re-check after the run locks in SQL on the database clock, `coalesce(heartbeat_at, started_at)` kept until WP5; removal of the `retrieved_at < run.started_at` validation in `register_payload` (D27, decision 96, 6.7), no other validation changed; `commit_heartbeat(db, run_id, registry=None)` with the XID sentinel and `HeartbeatBoundaryError` (6.8, decisions 79, 89; not called by an importer in WP1). WP3: `create_data_source(..., account_scope_key)`. WP5: per-run `fail_stale_import_run` with scope lock, `FOR NO KEY UPDATE SKIP LOCKED`, the shared stale predicate (decision 68) and request recovery; per D32 (decisions 122, 126): one shared stale query builder used by the candidate query and by `find_stale_import_runs` (kept, read-only, no `coalesce`), the re-check in SQL with `stale_run_predicate` after both locks, `_mark_failed` with an optional `current` (the same `now`), the summaries of decision 126; module docstring updated | WP1, WP3, WP5 |
| `backend/app/config.py` | WP1: `ingestion_stale_after_minutes` (`INGESTION_STALE_AFTER_MINUTES`, default 30). WP4: the request-governance lock timeout `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, default 10, seconds, strictly positive integer parsed with the existing `_parse_positive_int` (D28, decision 97; 6.11.2). WP6: the importer lock-timeout setting (decision 101; O-40, decided by WB-5: `INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS`, 30 s) and `W` = 150 s (decision 103; `INGESTION_TRANSACTION_BUDGET_SECONDS`), both built in WP6b.2 | WP1, WP4, WP6 |
| `backend/app/models/external_api.py` (new) | six models, DDL events, ORM immutability events | WP2 |
| `backend/app/models/__init__.py` | import the new module | WP2 |
| `backend/app/models/ingestion.py` | add the new functions to `DROP_FUNCTIONS_SQL` (or a separate drop list in the new module) | WP2 |
| `backend/alembic/versions/<new>_add_external_api_register.py` (new) | migration of section 11 | WP2 |
| `backend/app/ingestion/requests/*` (new) | WP4: register, gate, pure decision function, the generic `RequestPolicy` contract with structured hook results and the hook order (5.1.1) and `LL2RequestPolicy`, the `ScopeRequestPolicy` in-code registry with the LL2 entries, `liveness.stale_run_predicate` (gate only), the transaction-local lock timeout via `set_config('lock_timeout', …, true)` from `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS` in every register transaction, the error classes of 5.1.2 (`RequestRegisterLockTimeout`, `RequestRegisterInvariantError`, `RequestRegisterConfigurationError`, `RequestParameterError` and its subclasses), zero-row handling (rule 7 of 5.2.1), the safe stop and the redaction fallback `error_summary_redaction_failed` (D28, decisions 97, 108–111; D29, decisions 112–116; D30, decisions 117–120). Follow-up (D31, decisions 121, 121a, 121b; implemented with the owner's explicit permission): retry validation R1–R6 in `plan` with L-prev and the R6 check after the lock, `RequestParameterInvalid`, and 23505 on `uq_external_api_requests_retry_of` → `RequestRegisterInvariantError` (5.4.1); no schema change. WP5: recovery and backstop with the same lock timeout. Not in WP4: the transaction-budget hook (WP6, decision 107) (6.11.2, 6.11.3) | WP4, WP5 |
| `backend/app/ingestion/sources/launch_library_2/client.py` | register hooks, request types, new error classes (`LL2ImportRunNotRunningError`), streamed body reads with `response_body_status`, heartbeat hooks `before_attempt` / `on_body_progress`; HTTP deadline of 190 s including the watchdog (decision 102; scope: the whole LL2 call, WB-13, O-32i), connect timeout 10 s (decision 104, O-32j); the read timeout of 30 s (decision 105, O-32k), which applies to LL2 (O-39, decided by WB-7): the LL2 default `LL2_READ_TIMEOUT_SECONDS` becomes 30 s in WP6b.3 (60 s until then), and pool and write follow it as today; `http_deadline_exceeded` classification (WB-16, 6.11.9.9); own transport without proxy support (6.11.9.9 (7)) | WP6 |
| new module in `backend/app/ingestion/sources/launch_library_2/` (name chosen at implementation) | deadline object per HTTP attempt, DNS helper process, own `httpcore` network backend, which also records the time after every socket read, and the small transport class (6.11.9.9 (4) and (5), 6.11.9.10) | WP6b.3 |
| `backend/app/ingestion/sources/launch_library_2/importer.py` | create and pass the register; request types at call sites; calls of `commit_heartbeat` (the function itself is WP1) at `before_attempt`, `on_body_progress` and `on_wait`; `_lookup_batch` in phases A/B/C (decision 80); own-run handling without `fail_import_run` and the stored run status in `ImportReport` (decision 81); start-up checks for the PostgreSQL version and the heartbeat margin, runtime gap warning (6.10, decisions 90, 91); `throttle_status` decision logic (9.5, decision 87); new heartbeat points at safe boundaries (before data transactions, reconciliation reads and completion) and the refined start-up acceptance (6.11.3, 6.11.5, decision 93) *(2026-12-28: for LL2 only the one before the completion is built; those before data transactions and reconciliation reads are not added, 6.11.9.18 (1); the runtime gap warning has no sub-phase, 6.11.9.18 (2))*; the transaction-budget mechanism with `W` = 150 s and PG-G9 (decisions 103, 107); the importer lock timeout (decision 101) | WP6 |
| `backend/app/ingestion/sources/launch_library_2/config.py` | `ACCOUNT_SCOPE_KEYS` | WP3 |
| `backend/app/ingestion/sources/launch_library_2/commands.py` | WP1: `fail_stale_command` takes the threshold from `get_settings()` (decision 67) instead of an argument; WP3: pass the scope key; WP5: `fail_stale_command` loop and backstop; per D32 (decisions 123, 125, 127, 128): per-transaction commit, the three states committed / outcome uncertain / not executed, stop on any non-`55P03` error, reporting in two sections, integrity findings, exit codes `0`/`4`/`1` (new constant for `4`, for example `EXIT_INCOMPLETE` [Proposal: name]) | WP1, WP3, WP5 |
| `backend/app/ingestion/requests/recovery.py` (new), `backend/app/ingestion/requests/register.py`, `backend/app/ingestion/requests/liveness.py` | WP5 (D32): `recovery.py` with the per-run request recovery, the backstop, `timed_out_scopes` and the step hooks (decisions 122, 124, 127, 129); `register.py`: refusal of a caller-supplied `interrupted` in `mark_not_sent`, `finish_completed` and `finish_transport_error` before any database access (decision 129); `liveness.py`: docstring (used by the gate and recovery) | WP5 |
| `backend/app/ingestion/sources/space_track/*` (new) | client, `SpaceTrackRequestPolicy` and the `ScopeRequestPolicy` of `spacetrack` (WP8), the authentication content of `extra_refusal` (WP7), SATCAT, importer, commands, adapter (D28, decision 109) | WP7, WP8 |
| `backend/app/cli.py` | Space-Track commands; `spacetrack-auth-unblock --admin-email --reason` (one transaction, scope lock then `FOR SHARE` on the user row, decision 88); `--stale-after-minutes` removed and the docstring example updated (decision 67, WP1); WP5 (D32, decision 123): the docstring names the exit codes of `ingestion fail-stale`, and the output stream for exit code `4` is defined (today only code `1` goes to stderr) [Proposal: stream] | WP1, WP5, WP7, WP8 |
| `backend/tests/conftest.py` | exclude the six new tables from SQLite | WP9 |
| `backend/tests/ingestion_support.py` | WP1: a helper that prepares runs with database-relative timestamps (6.7); WP3: seed scopes in `pg` | WP1, WP3 |
| `backend/tests/ll2_fake.py`, LL2 and ingestion tests | WP1: rewritten heartbeat and stale assertions that relied on an injected application clock, `test_retrieved_at_is_set_by_the_service` rewritten as PG-K7 (section 6.7), and the WP1 tests of section 1.1, including PG-L15/PG-L15n; later: setup (register fake, scope key) and the new tests of section 12, each with the work package that introduces the functionality (section 1.1); WP9: completion of the matrix | WP1, WP3–WP9 |
| `backend/tests/` (WP5 tests, D32) | the WP5 tests of 1.1 (6.6, 6.11.7, 12.2.2, 12.3, 12.6), for example in new files for recovery concurrency and the `fail-stale` command, with the support helpers they need (stale runs relative to the database clock, a run without a link in the disposable test schema for CLI-7); rewrites of `test_fail_stale`, `test_stale_running_runs_are_detected_and_failed` and `test_stale_handling_skips_a_run_that_is_registering` [Proposal: file names] | WP5 |
| WP6a and WP6b (D33, 2026-12-23; WP6a since implemented, WP6b not started) | WP6a [Approved design, D33]: a completion-guard module in `backend/app/ingestion/requests/` (for example `completion.py`) with the flow of 6.12.3; sealing of `LL2Client` and `RequestRegister`; the before-attempt `commit_heartbeat` and the session check of 6.12.9 in the client; N3/N4 handling in `importer.py` (6.12.7, 6.12.8; the return value of the finish methods only if the owner approves the proposal of 6.12.7); the completion-lock-timeout report and exit code 1 in `commands.py`; the fail-closed start-up refusal of 6.12.10 in the `ll2-import` start path; the allowlist, builder and UUID rule of 9.3.1 only once O-45 is approved. WP6b [*approved since as WB-1 … WB-19, 6.11.9, which applies where it differs; WP6b.1, WP6b.2 and (2026-12-28) WP6b.3 built, WP6b.4 and WP6b.5 not started; the list below is the proposal of 6.11.8*]: `create_ingestion_engine` and the budget listeners (new module, used by `cli.py` for `ll2-import` run commands only), `RequestRegisterBudgetExceeded` in `requests/errors.py`, `vocabulary.py` and `register._transaction`, the SQLSTATE classification in `importer._classify_failure`, `INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS` in `config.py`, LL2 timeouts in `launch_library_2/config.py`, the watchdog in `client.py`, the start-up check additions; tests 6.11.8 (11) and 6.12.12 (6.12.11 before D34) with a fixture `ingestion_pg` | WP6a, WP6b |
| WP6a additions (D34, 2026-12-23; since implemented in WP6a) | the terminal transition guard module (for example `requests/run_termination.py`) for completion **and** failure, used by `importer._complete` and the failure path of `importer._execute`; an architecture test (TT-9); `FinishOutcome` in `requests/register.py` and the package exports (decision 144, a WP4 change); the `interrupted` refusal in `HookResult` (`requests/policy.py`, decision 145, a WP4 change); controls A and B in the LL2 client with `finish_transport_error(possibly_delivered=False, internal_error, transport_not_started)` (decision 146); the LL2 policy, builder and paging start-up check of 9.3.1 (`requests/policy.py`, LL2 client, a builder module, LL2 configuration or start-up check; decisions 147–150); tests of 6.12.12 | WP6a |
| `docs/data-model.md`, `docs/ll2-ingestion-design.md` | describe the new tables and the LL2 registration | WP9 |

Configuration: `INGESTION_STALE_AFTER_MINUTES` (decision 67),
`INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS` (default 10, decision 97), the
importer lock-timeout setting (decision 101; name and value open), and the
Space-Track credentials (`SPACETRACK_IDENTITY`, `SPACETRACK_PASSWORD`,
design document §8). No new dependency is needed (`httpx`, `psycopg`,
SQLAlchemy and Alembic are present).

---

## 15. References to the design document

| Topic | Design document |
| --- | --- |
| Account scopes, link table, deferred trigger, migration | §7.3; decisions 44, 45, 48–50 (17.8, 17.11) |
| Request register, state machine, gate order | §7.1; D2, D15; decisions 51–56 |
| Run lock, unresolved requests, recovery | §7.1 "Run lock and register transactions", "Recovery"; D16; decisions 59–62 |
| LL2 | §7.2 items 1–10; D10, D13, D14, D15; decisions 46, 47, 57, 58 |
| Authentication | §8, §8.1; D4; decision 63 |
| SATCAT | §6.1 A–D; D1, D8, D9, D11; decisions 64, 66 |
| Errors and retries | §6.6; D6; decision 53 |
| Scope of the phase, acceptance criteria | §12, §12.1 |
| Stale threshold, missing heartbeat, database clock, `fail-stale` locks | §7.1 step 5 and "Recovery"; D18; decisions 67–70 (17.12) |
| Outcome classification, retry chain, own-run refusal | §7.1 "Classification of request outcomes", §7.2 items 8 and 10; D19; decisions 71–74 |
| Unblock, auth reason categories, downgrade | §7.3, §8.1; D20; decisions 75–77 |
| Run timestamps, heartbeat visibility, lookup batch | §7.1 "Run timestamps and heartbeats", §7.2 item 11; D21; decisions 78–80 (17.13) |
| Own run ended, `completed` on headers, retry rules in the database, LL2 types | §7.1, §7.2 items 2, 8, 10; D22; decisions 81–84 |
| Active administrator, final reason categories, locked downgrade | §7.3, §8.1; D23; decisions 85, 86 |
| Throttle request of an ended run, atomic unblock, XID sentinel, PostgreSQL 13, start-up margin | §7.1, §7.2 item 9, §8.1; D24; decisions 87–91 (17.14) |
| Bounded heartbeat gap: header deadline, scope-lock timeout, bounded database phases, start-up acceptance | §7.1 "Run timestamps and heartbeats"; D25; decisions 92–94 (17.15) |
| Phased SATCAT test and measurement approach (option C, with option B as basis); O2b pilot parked | D26, decision 95 (17.1, 17.20); worked out in 10.8.14 |
| Removal of the `retrieved_at < run.started_at` validation (WP1) | D27, decision 96 (17.1, 17.22); worked out in 6.7 and 1.1 |
| Request-governance lock timeout, `DEFER` versus retries, own-run check, finish failures, importer lock timeout, HTTP deadline and timeouts, `W`, heartbeat gaps, WP4 boundaries | D28, decisions 97–111 (17.1, 17.23); worked out in 1, 1.1, 5.1–5.3, 6.5, 6.11, 7.1, 8.3, 13, 14 |
| Hook order and contract, zero-row updates and invariant error, parameter and configuration error classes, safe stop, `ScopeRequestPolicy` registry | D29, decisions 112–116 (17.1, 17.24); worked out in 1, 1.1, 5.1–5.5, 6.6, 6.11, 10.1, 12.2, 13, 14 |
| Run category of the invariant error, base class of the parameter errors, configuration error outside the unavailable hierarchy, redaction fallback | D30, decisions 117–120 (17.1, 17.25); worked out in 1, 5.1.1, 5.1.2, 5.2.1, 5.5, 6.11.2, 9.4, 9.6, 12.2.2, 13, 14 |
| Retry validation R1–R6 in `plan`, L-prev and the R6 check after the lock, mapping of the retry unique violation | D31, decisions 121, 121a, 121b (17.1, 17.26); worked out in 3.4, 5.1.2, 5.2, 5.4.1, 6.1, 6.2, 6.6, 12.2.3, 13 |
| WP5 recovery specification: flow with one shared stale query builder, errors and exit codes, lock timeout per scope (also backstop), reporting, summaries, backstop placement, missing scope link, reserved category `interrupted` | D32, decisions 122–129 (17.1, 17.27); worked out in 1, 1.1, 5.1, 5.1.2, 5.2, 5.2.1, 6.4, 6.6, 6.11.2, 6.11.7, 7.1–7.3, 12.2.2, 12.3, 12.6, 13, 14 |
| WP5 acceptance; completion guard (invariants A and B, seal, scope → run, open requests, lock timeout `L`, timeout handling), N3, N4, transaction hygiene, WP6a not operational before WP6b, `transaction_timeout` outside WP6 | D33, decisions 130–140 (17.1, 17.28); worked out in 1, 6.1–6.3, 6.11.2, 6.11.3, 6.11.5, 6.12, 9.2, 13, 14; proposals (not decided) in 6.11.8 and 9.3.1 |
| Terminal transition guard for completion and failure, failure-transition lock timeout, precise invariant A, `FinishOutcome`, `HookResult` without `interrupted`, transaction controls A and B, LL2 request policy, builder, UUID normalisation, paging bounds, next-page `limit` | D34, decisions 141–150 (17.1, 17.29); worked out in 1, 1.1, 5.4.1, 6.1–6.3, 6.11.2, 6.11.3, 6.11.8, 6.12, 9.2, 9.3, 9.3.1, 13, 14 |
| Risks | §14 |

---

## 16. Change history

| Date | Change |
| --- | --- |
| 2026-12-22 | First version: inventory, six tables, deferred trigger, request lifecycle and gate, locking and test matrix, recovery, authentication, LL2 integration, SATCAT, migration, test strategy, open points O-1 … O-25. |
| 2026-12-22 | Revised after the owner's decisions on O-1 … O-24 (design document 17.12, D18–D20, decisions 67–77): central stale threshold and removal of `--stale-after-minutes` (6.5); missing heartbeat stale in both paths (6.5, 7.1); database clock for heartbeats and stale decisions, new section 6.7, clock tests PG-K1…K6; `fail-stale` lock modes (7.1, 7.3); outcome classification and exception mapping as a test item, `finish_unknown`, headers before body (5.2, 9.4, 9.5); linear retry chain with validation table (3.4, 5.4); own-run refusal with `internal_error` / `import_run_not_running`, new error class, separated from D13 (5.3, 9.6); unblock syntax (8.3); controlled reason categories (3.5); exact downgrade order and FK dependencies (11); new section 6.8 (uncommitted heartbeats); facts F8–F10; section 13 rewritten as a full status table with new points O-7a, O-8a, O-11a, O-14a, O-26 … O-29; tests and change list updated. Corrected from the first version: a decoding error after received headers is `completed`, not `transport_error`; the own-run refusal is not `rate_limit` and its request category is not `interrupted`. |
| 2026-12-22 | Revised after the decisions on O-26 … O-29, O-7a, O-8a, O-11a, O-14a and O-16 (design document 17.13, D21–D23, decisions 78–86): all run timestamps from the database clock with monotone rules and the consequences for existing tests (6.7); committed heartbeats before every HTTP attempt, during body reads and waits, with a database-checked commit boundary, and the lookup batch restructured into phases A/B/C with an explicitly changed commit point (6.8); new PostgreSQL test matrix PG-H1 … PG-H12 (6.9); own run ended handled without changing the run, with report field and exit code 1 (9.6); `completed` once headers are received, new column `response_body_status`, streamed body reads (3.4, 5.2, 9.4, 9.5); retry rules in the insert guard (3.4); active administrator (8.3); final reason categories with `whoami_logged_in_true` and `unrecognized_auth_outcome`, and the rule that non-authentication failures produce no event (3.5); downgrade lock order (11); request types by HTTP operation (9.3); tests PG-R7c/d, PG-R15, PG-A11/A12, MIG-6d/e, LL2-10c, LL2-17/18, LL2-I10/I11; section 13 updated with O-30, O-31. Corrected from the previous version: a body read failure after headers is `completed`, not `transport_error`; the own-run outcome returns a failed report instead of re-raising. |
| 2026-12-22 | Corrections D24 (design document 17.14, decisions 87–91): `/api-throttle/` with an ended own run always raises `LL2ImportRunNotRunningError`, D14 only while the run is `running`, explicit decision table (9.5, 9.4, 9.6, LL2-15/15b); unblock check and event in one transaction with the scope lock and then `FOR SHARE` on the user row, lock inventory and order, tests PG-A13 … PG-A18 (8.3, 6.1, 6.2, 12.3); XID sentinel described as a conservative fail-closed guard, savepoint test PG-H13, PG-H8 extended (6.8, 6.9); new section 6.10: PostgreSQL 13 minimum with start-up check (O-30), heartbeat-margin start-up check with repository values and the conditional bound of 193 s, new open point O-32 (O-31); section 13: O-30, O-31 decided, O-32 … O-35 added; tests PG-H14, PG-H15. Corrected: the earlier heartbeat-gap estimate of about 130 s left out pool and write timeouts and backoff. |
| 2026-12-22 | O-32 worked out after the approved direction D25 (design document 17.15, decisions 92–94): new section 6.11 with the HTTP timeouts and a total header deadline (mechanism, value, expiry classification without retry-rule change), the bounded account-scope-lock wait (holders, lock order, per-acquisition `lock_timeout`, `55P03` versus `57014` versus other database errors, fail-closed effects), the inventory of LL2 and SATCAT database phases with new heartbeat points at safe boundaries and unchanged commit semantics, the transaction budget, the recomputed gap (`B_bounded = 4W + 250 s` with the proposed values, `W ≤ 162 s`), the refined start-up acceptance and tests HT-1 … HT-5, PG-G1 … PG-G12, U-G1; 9.4 classification row for the deadline; section 13: O-32 direction decided, O-32a … O-32h open; section 14 and 15 updated. |
| 2026-12-22 | SATCAT batch processing investigated (read-only): new section 10.7 with the existing storage path and its statements per row, the approved constraints, the open proposals, the unknowns, whether a fixed batch size is necessary, options A–F and risks; O-19 and O-32g marked undecided and recognised as one question; the earlier figures 1,000 rows per commit (O-19) and 100 rows per batch (O-32g) withdrawn as values; 6.11.3, 6.11.6, 10.2 steps 7 and 8 adjusted. No other design choice changed. |
| 2026-12-22 | Measurement plan for SATCAT storage and batching (read-only investigation at HEAD `3444cce`, nothing measured): new section 10.8 with the existing storage route and its transactions (facts F-M1 … F-M16, approved rules, assumptions A-M1 … A-M8), a disposable PostgreSQL 16 measurement environment, availability of the 71,702-row sample (outside the repository, SHA-256 recorded) and what is missing (SATCAT adapter, WP1, WP2, budget mechanism), scenarios A–D, comparison of batch strategies A–D, which parts of a storage transaction can be bounded (no gap bound calculated), savepoints and subtransaction-cache overflow, measurement protocol, decision criteria and the results needed before O-19 and O-32g can be closed. All values and configurations are proposals; no batch size or time limit chosen; O-19 and O-32g stay open. References in 10.7, 6.11.3, 6.11.6 and section 13 updated. |
| 2026-12-22 | Pre-investigations before the SATCAT benchmarks (read-only, HEAD `44765a9`; nothing run, no database, container or API action): new section 10.8.12 with (1) locks per code path, a lock matrix and the finding that a storage transaction and a run-creation attempt of the same source wait for each other through KS-source/L-source without a deadlock cycle in the existing paths, documented versus to-verify PostgreSQL behaviour, proposed proofs PG-L13/PG-L14 (not added to the test plan); (2) classification of the 24 `satcat` fields and the assessment that lowering `FILE` is only a synthetic content difference, no realistic change scenario being established from the repository; (3) where `register_payload` can fail relative to its writes, which errors need isolation, the gap of valid rows that cannot be canonicalised, and savepoint strategies S0–S2 without a choice; (4) WSL2 versus a production-like environment with a phased approach. 6.1 lock inventory, 6.2 and 6.3 point 9 completed with the existing KS-source, KS-record and KS-payload locks of the ingestion inserts (facts of the code, no decision changed); 10.8.1, 10.8.3, 10.8.7, 10.8.8, 10.8.10 and 10.8.11 (now Q1–Q10) updated; section 13 rows O-19 and O-32g updated. No batch size, time limit or savepoint strategy chosen; O-19 and O-32g stay open. |
| 2026-12-22 | Remaining open points ordered by decision moment (read-only, HEAD `6d41bef`; no decision, nothing run): new section 13.1 with group A (before an isolated technical pilot: A1–A2 safety conditions, A3–A7 basis and scope), group B (after the pilot and, for capacity, after the production-like phase: B1–B10), group C (real Space-Track data or external confirmation: C1–C6), a dependency table, a proposed order of decisions, and the points that are no longer separate questions; the term "pilot" defined as phases 1 and 2 of 10.8.12.4. New open question Q11 (the `satcat` fingerprint v1 of design document §4 is a proposal that was never approved). 10.8.11 given an "Ordered in" column; section 13 header and rows O-19, O-32g refer to 13.1. No approved decision changed; no value, strategy or mechanism chosen; O-19 and O-32g stay open. |
| 2026-12-22 | Section 13.1 sharpened before a pilot approval (HEAD `13f8e36`; documentation only, nothing run): explicit approval boundaries (pilot approval versus implementation approval; the former never implies the latter); A1 names the database-isolation check; A3 states that a pre-WP1 pilot is only a technical reference measurement with code and database versions recorded beforehand and gives no permission for WP1; A5, C1, C2 and Q11 distinguish synthetic changes (storage and fingerprint tests only) from real changes observed between successive Space-Track responses, and C1, C2, Q11 stay open until enough real data exists; the order B7 before B6 made explicit; working hypothesis for the pilot recorded (rejection before storage Approved; whole-batch rollback on a storage error and no partial storage within a failed batch marked as Proposal, not approved); V2 removed from C5 (accepted under D4, no design question open). No approved decision changed; O-19, O-32g and all other unapproved choices stay open. |
| 2026-12-22 | Pilot proposal refined (HEAD `13f8e36`; documentation only, read-only inventory, nothing run, no container, distribution, database or connection created): new section 10.8.13 with the host inventory (both WSL2 disks and Docker Desktop's data on `C:`, 9.9 GB free; `E:` an HDD with 155.2 GB free), storage options O1, O2a, O2b (preferred for investigation, feasibility to be verified) and O3, the evidence that Docker Engine, data and image stay inside the pilot distribution on `E:`, three separate isolation layers (network by `--network none` and a Unix socket, database identity per transaction, process environment), the proposed pilot safety threshold of 24 GB (not approved), teardown with separate checks of protected and pilot resources, row categories R1–R3 and stop conditions S1–S9. 10.8.2, 10.8.12.4, and A2, B7, C6 and the pilot-approval boundaries in 13.1 adjusted. No approved decision changed; O-19, O-32g and all other open points stay open. |
| 2026-12-22 | Final check of the pilot proposal (HEAD `79b3ac9`, code identical to `13f8e36`; documentation only, nothing run): network isolation split into enforced container isolation (A1) and the WSL distribution and engine (A2: downloads only in preparation, no intended outbound traffic during measurements, full isolation not proven and not claimed); development volume split into protection (ensured) and integrity (byte-identical integrity deliberately not proven); definitions R1–R3; the reference "S7" in R1 clarified as phase S7 of 6.11.3; pilot stop conditions renamed PS1–PS9 (content unchanged) with new PS10; new 10.8.13.9 (mandatory proofs before the first measurement, hard stop) and 10.8.13.10 (scope of a future pilot approval, not an approval); HDD status of `E:` and the status of phase 1, 2 and 3 results made explicit. No approved decision changed; O-19, O-32g and all other open points stay open. |
| 2026-12-22 | Test and measurement approach simplified after a read-only investigation of the existing PostgreSQL test infrastructure (HEAD `79b3ac9`; documentation only, nothing run, no database, container, test or API action). The owner chose option C, a phased approach with the existing test infrastructure (option B) as basis. New section 10.8.14 covers: the direction (14.1); why the O2b pilot is parked (14.2); the current protection of the test helper versus additional conditions for SATCAT measurements (14.3); correctness versus performance and what `tmpfs` can and cannot deliver (14.4); schema build and the `alembic/env.py` finding (14.5, new open point A8); open decisions (14.6); the phased follow-up in seven steps (14.7). Section 10.8.13 is marked parked, not executed and replaced by C/B; the 24 GB threshold, PS1–PS10, P1–P8 and the approval scope of 10.8.13.10 are no longer conditions; 10.8.13.1 and 10.8.13.7 stay valid. Notes added to 10.8.2 and 10.8.12.4. In 13.1: update note and terms, approval boundaries, A1, A2, A3, A4 and A7 updated, A8 added, B9, dependencies and order updated. No approved decision changed, no decision number assigned; O-19 = O-32g, O-32a … O-32h, Q7, Q8 and a bulk path stay open; no batch size, budget or heartbeat bound introduced. |
| 2026-12-22 | Decision D26 (decision 95; first recorded under the identification "D95", corrected in the next row) recorded formally (documentation only, nothing run; no database, container, test or API action): the approved direction of 10.8.14 (option C, with option B as basis) becomes D26 (decision 95) with eight items, identical in wording to design document 17.1 and 17.20. 10.8.14 heading, status and 10.8.14.1 rewritten as the decision text with its decision boundaries. References updated in the status line, 10.8.2, 10.8.12.4, the parked notice of 10.8.13, 10.8.14.3, 10.8.14.4, 10.8.14.7, section 13, 13.1 (update note, A2, A3, A4, A7, A8) and section 15. The earlier row of this table, which says that no decision number was assigned, describes the state before D26. No existing decision number or decision changed. D26 closes no open point: O-19 = O-32g, O-32f, O-32h, O-32a/b/c, O-32d/e, Q7, Q8 and a bulk path stay open; no batch size of 100 or 1,000 rows. |
| 2026-12-22 | Numbering of the test and measurement decision corrected (documentation only, nothing run): the identification "D95" is replaced by decision group **D26** with chronological decision number **95**, in both documents. D26 is the next decision group after D25, decision 95 the next decision after 94. Content, eight items, decision boundaries and status unchanged; no other decision number changed. |
| 2026-12-22 | Documentation round after the read-only analysis of the open points (documentation only, nothing run; no decision). New section 1.1: the scope of WP1 (W1–W5), the tests that prove it directly, the regression suite, the tests that are only executable later with their work package, and the completion criteria; WP1 neither approved nor started. Sections 1, 12.6 (LL2-I3), 13 (proof paragraph; O-32f row) and 14 (ingestion service, LL2 importer and commands, CLI, tests) aligned with it: `commit_heartbeat` is provided in WP1 and called only from WP6; the central threshold, including the CLI change, and the rewrites of section 6.7 are WP1; PG-L1/L1n move to WP3. O-32f split into (a) a first operational value before WP6 and (b) a definitive value after the measurements (6.11.5, 13.1.2 B2, 13.1.4, order, 10.8.14.6); decision 93 unchanged and fail-closed. Open owner points recorded for B5 and B3. Status corrections caused by D26: A3 resolved, Q2 superseded, Q1 resolved in part; Q11 kept open (10.8.11, 13.1.1, 13.1.4, 13.1.5, phase table of 10.8.12.4, terms of 13.1). D26 and every decision number unchanged; O-19 = O-32g and all performance decisions stay open. |
| 2026-12-22 | Final documentation correction of WP1 after the independent WP1 final review (HEAD `a989741`; documentation only, nothing run; no code, test, database, container or API action). B1: the owner decided that the validation `retrieved_at < run.started_at` in `register_payload` is removed (no alternative comparison between application and database clock; `retrieved_at` stays the provenance time; no other validation changed); recorded in 6.7 (new bullet and three rows of the test-consequence table), 1.1 (W2, W5, PG-K7, regression note), 2.8 (F11), 6.6 (PG-K7), 13 (O-26) and design document 17.22, without a decision number. B2: new lock-compatibility proof PG-L15 with negative control PG-L15n in WP1 (6.6, 1.1; O-10 row). B3: completion criteria of 1.1 require that every proof has run, zero skipped PostgreSQL tests and reported counts. B4: work-package split at the start of 6.8, hook table and `on_wait` marked WP6, WP6 row of section 1 names the `commit_heartbeat` calls. B5: `commit_heartbeat(db, run_id, registry=None)` in 6.8. B6: W2 and 6.7 state that the re-check of `fail_stale_import_runs` and `_mark_failed` use the database clock and that `coalesce(heartbeat_at, started_at)` stays until WP5. B7: 6.5 assigns the removal of `coalesce` to WP5. Sections 13 (proof list, intro), 14 and 15 aligned. D26 (decision 95) and all earlier decisions unchanged; WP1 neither approved nor started. |
| 2026-12-22 | The owner's decision on B1 (removal of the `retrieved_at < run.started_at` validation), recorded in the previous row without a decision number, formalised as decision group **D27** with chronological decision number **96** (documentation only, nothing run; no code, test, database, container or API action). Its content is unchanged; the decision text is identical in 6.7 and design document 17.22, and D27 is added to the register of design document 17.1. References to D27 in 1.1 (W2, W5, PG-K7, regression note), 2.8 (F11), 6.6 (PG-K7), 6.7, 13 (intro, O-26), 14 and 15. D26 (decision 95) and all earlier decisions unchanged; WP1 neither approved nor started. |
| 2026-12-22 | Decision group **D28** (decisions 97–111, design document 17.23) recorded after the two read-only WP4 design reviews (documentation only; no code, test, configuration, migration, database, container or API action; WP4 not started). Status update at the top (WP1–WP3 accepted according to the owner). Section 1: WP4–WP8 rows, no production caller before WP5. Section 1.1: timeout placement; test assignment (PG-K2/PG-K3 to WP5; PG-R12 … PG-R14 to WP4; PG-R10, PG-R11 to WP8; PG-G9 and the `57014` part of PG-G3 to WP6). 5.1: generic `RequestPolicy` contract with neutral hooks, `LL2RequestPolicy`, scope-wide `ScopeRequestPolicy`, `RequestRegisterLockTimeout`, `liveness.py` in WP4 for the gate only. 5.2: uncertain commit outcomes; new 5.2.1 (fail-closed failure semantics, `DEFER` is not a retry, own-run check in the gate only, no second finish attempt, safe stop after `RequestRegisterUnavailable`, session state). 5.3: lock timeout, fixed order of checks, strict window bound, `c ≥ N` defers, `until = t_(c−N+1) + w`, scope-wide windows. 6.5: WP4/WP5 division and the guarantees before and after WP5. 6.11: decided values (`L` = 10 s per acquisition, `D_h` = 190 s including the watchdog, `W` = 150 s, connect 10 s, read 30 s, O-32h accepted), separate importer lock timeout, recomputed bounds, status of O-32a … O-32h, test placement. 7.1, 8.3: the register lock timeout in recovery and unblock. 10.8.14.6, 13, 13.1, 14, 15 updated. Recorded as open, not decided: O-32i (scope of the watchdog: until headers or whole call), O-36 (order within gate step 4), O-37 (zero-row cases), O-38 (exception class for parameter failures), O-39 (applicability of the read timeout, including the existing LL2 default of 60 s), O-40 (importer lock-timeout name and value), O-41 (technique of the transaction budget), the classification of an expired deadline (this document's O-32c), Q9. Label differences recorded: the owner's O-32a (connect timeout) and O-32c (read timeout) differ from this document's O-32a (deadline mechanism) and O-32c (classification). Earlier decisions D1–D27 unchanged. |
| 2026-12-22 | Decision group **D29** (decisions 112–116, design document 17.24) after the further read-only WP4 design review (documentation and test specification only; no code, test, configuration, migration, database, container or API action; WP4 not started). Status update at the top. Section 1: WP4 row; WP8 depends on WP5 (decision 108) and, with the present placement, on WP6 (O-42). Section 1.1: WP4/WP5/WP6 test assignment (RG-1 … RG-13, D-1 … D-12, PG-L3n, PG-L4n, PG-L9r, PG-U7, PG-U8; PG-G1, PG-G3 and PG-G4 split into a/b/c). 5.1: `set_config` instead of `SET LOCAL … = :param`; new 5.1.1 (policy contract, structured hook results, read-only hooks, order `extra_refusal` → `schedule_allows` → `class_slot` → windows, `ScopeRequestPolicy` registry, `N ≥ 1`, `w > 0`) and 5.1.2 (error classes and run classification). 5.2, 5.2.1: zero-row updates (rule 7), `RequestRegisterInvariantError`, safe stop decided, four situations. 5.3: SQL sketch, step/check numbering, `DEFER` wait `until − now` on the database clock. 5.5: parameter errors as programming errors (O-38). 6.6: PG-L4 revised, PG-L3n, PG-L4n, L6n merged into PG-L5, L7n as precondition of PG-L7, PG-L9r optional, PG-U7, PG-U8. 6.11: codes O-32j/O-32k; lock-timeout unit and validation; PG-G1/G3/G4 split. 7.1, 8.3: `set_config`. 10.1: windows in `ScopeRequestPolicy`. 12.2.1, 12.2.2 new. 13: O-36 … O-38 decided, O-32j, O-32k, O-42, O-43 new. 13.1, 14, 15 updated. Left open: O-32i, O-32c (classification), O-39, O-40, O-41, the reading of `r`, O-42, O-43, O-19/O-32g, Q7, Q8, Q9, group C. Earlier decisions D1–D28 unchanged. |
| 2026-12-22 | Decision group **D30** (decisions 117–120, design document 17.25), closing the WP4 design phase (documentation and test specification only; no code, test, configuration, migration, database, container or API action; WP4 not started). Status update at the top. Section 1: WP4 row. 1.1: RG-1 … RG-15 in WP4; IC-1 … IC-4 in WP6. 5.1.1: hook `configuration` refusal versus a missing policy. 5.1.2: `RequestRegisterInvariantError` → `internal_error`, classified before the general `RequestRegisterUnavailable` mapping (decision 117); run classification and register safety separate; `RequestParameterError` derives from `Exception`, not `ValueError` (decision 118); `RequestRegisterConfigurationError` outside the `RequestRegisterUnavailable` hierarchy (decision 119); redaction fallback `error_summary_redaction_failed` (decision 120). 5.2.1, 5.5, 6.11.2, 9.4, 9.6: aligned. 12.2.2: RG-7, RG-9, RG-12 sharpened; RG-14, RG-15 and IC-1 … IC-4 new. 13: O-38 updated, O-43 decided; 13.1, 14, 15 updated. Still open: O-32i, O-32c (classification), O-39, O-40, O-41, O-42, the reading of `r`, O-19/O-32g, O-32f (b), Q7, Q8, Q9, group C. Earlier decisions D1–D29 unchanged. |
| 2026-12-22 | Decision group **D31** (decisions 121, 121a and 121b, design document 17.26) after the WP4 implementation (documentation and test specification only; no code, test, configuration, migration, database, container or API action). Records that the implemented WP4 left the retry rules of 3.4 to the insert guard, contrary to decision 83. Added: status update (1); test assignment of RT-1 … RT-12 and PG-L16 … PG-L19 (1.1); D31 notes in 3.4; `RequestParameterInvalid` for R1–R6, the retry unique violation as `RequestRegisterInvariantError` and the rule that database errors are never translated into parameter errors (5.1.2); the planning row of 5.2; new 5.4.1 (rules R1–R6, order and transaction boundaries with the R6 check after the lock, lock mode, behaviour of A and B including A's rollback, backstop and error mapping, deadlock argument); L-prev in 6.1 and 6.2; PG-L16, PG-L16r, PG-L16t, PG-L17, PG-L18, PG-L19 in 6.6; new 12.2.3 (RT-1 … RT-12); O-44 decided (13); 14; 15. No new constraint, no migration. D29 (112–116) and D30 (117–120) unchanged. The retry validation is not implemented and needs separate permission. |
| 2026-12-22 | WP4 documentation completion after the read-only WP4 completion check (documentation only; no code, test, configuration, migration, database, container or API action): PG-L16 describes both pause points (`plan:after_lock`, `plan:after_insert`), PG-L16r refers to variant (b) and its rollback through the test hook, PG-L16t names `plan:after_lock` (6.6); status markers updated for the implemented and tested WP4 and D31 (status line, D31 status update and a new status update in 1; 1.1; 5.4.1; PG-L4 detail; 6.11.7; 12.2.1–12.2.3; O-44; 14; full suite 2756 passed, 0 failed, 0 errors, 0 skipped with PostgreSQL); new open point O-45, final LL2 allowlist mapping before the WP6 importer integration (9.3, 13, 13.1). No decision changed; formal acceptance of WP4 pending. |
| 2026-12-22 | Decision group **D32** (decisions 122–129, design document 17.27) after the two read-only WP5 design reviews (documentation and test specification only; no code, test, configuration, migration, database, container, API or Git action; the WP5 implementation is not started and not accepted). Status line and a new status update in 1 (WP1–WP4 formally accepted according to the owner; WP5 design approved). Section 1: WP5 row. 1.1 (3): new WP5 row (PG-K8, PG-K9, PG-L20, PG-L21a–c, PG-G13, PG-C1–C5, FS-1, CLI-4–CLI-7 with CLI-6a/CLI-6b, RG-16 mandatory; PG-C6 optional). 5.1: `register.py`, `recovery.py`, `liveness.py`. 5.1.2: `RequestParameterInvalid` row and the reserved category `interrupted`. 5.2: recovery summaries. 5.2.1 rule 7: addition on the reserved category (decision 113 unchanged). 6.4: new scenarios. 6.6: PG-K8, PG-K9, PG-L20, PG-L21a–c and the detailed setup of PG-K2, PG-K3 and PG-L21. 6.11.2: recovery row refined (decisions 123, 124). 6.11.7: PG-G1b and PG-G4b made precise, new PG-G13. 7.1: "Flow after D32" (original sketch kept as history). 7.2: "Backstop after D32". 7.3: error handling, three transaction states, reporting and exit codes 0/4/1 (exit code 4 checked as free). 12.2.2: RG-16. 12.3: PG-C1–C5 assigned to WP5 and made precise, PG-C6 optional. 12.6: CLI-4, CLI-5, CLI-6a, CLI-6b, CLI-7, FS-1 and the test rewrites. 13: D32 in the introduction, O-2 and O-4 made precise, new row D32. 14: WP5 rows. 15: D32 reference. D29 (112–116), D30 (117–120) and D31 (121, 121a, 121b) unchanged; no Approved decision changed. All WP5 tests are planned; none written or run. |
| 2026-12-23 | Decision group **D33** (decisions 130–140, design document 17.28) after the read-only WP6 design audit and the owner's decision note (documentation only; HEAD `b6f4bb7`, working tree clean before the change; no code, test, configuration, migration, database, container, API or Git action; WP6a and WP6b not started). Status line and a new status update at the top: WP5 implemented, tested and formally accepted (decision 130), the earlier "not started and not accepted" statements kept as history; decision 108 refers to that acceptance. Section 1: WP6 row (WP6a/WP6b, decision 139) and the status of decision 108. 6.1–6.3: the completion guard as the only importer transaction with L-scope (scope → run), point 4 exception and the no-cycle argument for its L-run wait; 5.4.1 bullet. 6.11.2: holders of L-scope, the extension of decision 97, the completion-guard row of the lock-timeout table, the exception to decision 101. 6.11.3 L6 and status note; 6.11.1, 6.11.4, 6.11.5 pointers. New 6.11.8: the conditional WP6b design (O-41 S2b + S2c, values `W_stmt` 140 s and `I_idle` 10 s, ε, conditions BG-6, BG-7, I-1, BG-9, ingestion engine, error classification by SQLSTATE, O-40, O-39, O-32i, O-32c, `B_bounded` and start-up check), **proposal, not approved**. New 6.12: completion guard and flow, seal, open requests, completion lock timeout without a run-only failure transaction and its reasoning, O-46, N3 (with the fact that the finish methods return `None` in both cases), N4, transaction hygiene, WP6a not operational before WP6b, tests. 9.2 wiring; new 9.3.1: the O-45 allowlist, UUID rules and one parameter builder, **proposal, not approved**. 13: rows O-32c, O-32i, O-39, O-40, O-41, O-45 annotated, new rows D33 and O-46. 14, 15 updated. D29–D32 unchanged. |
| 2026-12-23 | Decision group **D34** (decisions 141–150, design document 17.29) after the final read-only WP6 audit (documentation only; HEAD `b6f4bb7` with the uncommitted D33 documentation round in the working tree, kept; no code, test, configuration, migration, database, container, API or Git action; WP6a and WP6b not started). Status line and status update D34. Section 1 WP6 row, 1.1 test assignment, 5.4.1, 6.1–6.3: the completion guard generalised to the terminal transition guard for completion and failure. 6.11.2: holders, extension of decision 97 by decision 142, failure-transition row of the lock-timeout table, the exception to decision 101 now covering the failure transition (the D33 wording that put L7 under O-40 kept as history). 6.11.3 L7. 6.11.8 (6): the failure path removed from the proposed O-40 scope; the WP6b conditions otherwise unchanged. 6.12 rewritten: precise invariant A, terminal transition guard with completion and failure flows and the limited `pending → failed` exception, failure-transition timeout, O-46 closed, `FinishOutcome`, N4 update, controls A and B with `transport_error`/`possibly_delivered = false`, heartbeat before every attempt, the `HookResult` refusal of `interrupted`, test matrix. 9.2, 9.3; 9.3.1 rewritten as the decided LL2 request policy (the uppercase-refusal proposal withdrawn; the next-page `limit` an external verification requirement). 13: O-45 and O-46 decided, new row D34. 14, 15. D29–D33 unchanged except the named extensions and refinements. |
| 2026-12-23 | **WP6a implementation** (WP6a.1 request policy and register; WP6a.2 terminal transition guard, transaction controls and importer; WP6a.3 validation, accepted by the owner) under the owner's separate, explicit permission after the formal approval of D34 (HEAD `b6f4bb7`, uncommitted working tree; no migration, no API or frontend change, no WP6b work). WP6a.3 results on the isolated PostgreSQL 16 test database: 3056 passed, 0 failed, 0 errors, 0 skipped; without a database 1916 passed and 1140 PostgreSQL tests skipped by convention; 690 repeated concurrency executions passed (500 + 190), no deadlock. See the WP6a status update in the introduction |
| 2026-12-23 | **WP6a completion round** after the final read-only code audit (result: go with points of attention; no blocker, no high finding), findings F-01 to F-08: status of this document and of the design document corrected (F-01); tests of the `not_executed` and `uncertain` outcomes of the failure transition with `format_report` assertions (F-02); the lock-timeout test now proves exactly one attempt (F-03); `interrupted` re-checked when the gate processes a hook result and before it writes a refusal, `RequestPolicyInvariantError` (`internal_error`, rollback, register usable) (F-04, decisions 129 and 145 unchanged); best-effort report counts that never mask the original error (F-05, N4 unchanged); `commit_heartbeat` docstring and `LOOKUP_BATCH_SIZE` derived from `LL2_MAX_IDS` (F-08). Results: full backend suite on the isolated PostgreSQL 16 test database 3067 passed, 0 failed, 0 errors, 0 skipped; without a database 1918 passed and 1149 PostgreSQL tests skipped by convention; concurrency suites repeated five times, 465 executions passed, no deadlock. No decision changed; formal final acceptance of WP6a pending; WP6a not operational (decision 139); WP6b not started |
| 2026-12-23 | **WP6b decision round and design consolidation** after the read-only WP6b feasibility audit (result: go with points of attention); documentation only (HEAD `b6f4bb7`, WP6a accepted but uncommitted in the working tree and kept; no code, test, configuration, migration, database, container, API or Git action; WP6b not started). Status line and a status update in the introduction (WP6a formally accepted; earlier lines kept as history). New **6.11.9**: code basis (FACT), O-41 budget mechanics with clock, `COMMIT` coverage, `ε` measurement and owner-approved `ε_max`, no exact `W` claim; listener rule for `INERROR`, savepoints, commit listener and executemany; XID table; O-40 `L_imp` as session option (alternative `after_begin`) and `55P03` before `_execute`; O-39 timeouts per layer with database TCP settings; separate lazy ingestion engine with marker; SQLSTATE matrix keeping existing categories (the `internal_error` mapping of 6.11.8 (4) withdrawn as a proposal) and three commit phases; `RequestRegisterBudgetExceeded`; whole-call watchdog with keep-alive off and precedence rule; DNS options A/B; bounded-call timeline and runtime margin rule; start-up checks replacing `WP6B_START_CONDITIONS`; consolidated test matrix (new EN-1, BG-13, BG-14, BG-15, PG-G10r, HT-6, HT-7, SU-2; BG-11, HT-3, HT-4 redefined conditionally); phasing WP6b.1–WP6b.5; external points; decision table WB-1 … WB-19. 1.1: WP6b test row. 13: O-32a, O-32c, O-32i, O-39, O-40, O-41 and D34 rows annotated. No decision changed; nothing approved |
| 2026-12-23 | **Formal approval of WB-1 … WB-19** by the project owner (documentation only; HEAD `e3de075`, WP6b.1 implemented and accepted but uncommitted in the working tree, kept; no code, test, configuration, migration or API change; WP6b.2–WP6b.5 not started). Status line and a status update in the introduction; 6.11.9 heading and an approval note (baseline for WP6b, deviations only with the owner's explicit permission, conditional elements of WB-2, WB-3 and WB-15 unchanged, redefinitions of BG-11, HT-3 and HT-4 in force, WB-19 carried out); 6.11.9.10 heading; 6.11.9.16 markers per entry; 6.11.9.2.1 executemany fallback still open as written; notes in 6.11.1, 6.11.3 (status after D33), 6.11.4, 6.11.8 and 1.1; O-32a, O-32c, O-32i, O-39, O-40 and O-41 rows of section 13. Content and values of WB-1 … WB-19 unchanged; earlier labels kept as history |
| 2026-12-23 | **PostgreSQL 16 policy** (project owner decision; documentation only, no code, test, configuration or database change): PostgreSQL 16 is the only officially supported database version of the first release, replacing PostgreSQL 13 (decision 90) as supported minimum and as test requirement. Recorded in 6.10 (O-30, new policy paragraph), the status line and a status update in the introduction; PG13 test requirements replaced by PostgreSQL 16 in 6.11.9.2 (7) BG-9, 6.11.9.3 BG-7, 6.11.9.13 (BG-7 row and the version statement), 6.11.9.14 (6b.2 acceptance and risk, 6b.5); notes in 6.8 (XID sentinel), 6.11.3, 6.11.8 (5), the 6.11.9.3 XID table, WB-1 and the O-30 row of section 13. The availability of `pg_current_xact_id_if_assigned()` from PostgreSQL 13 is kept as a fact, not as a support requirement; the start-up check threshold `130000` is unchanged (open owner point). All tests, criteria and WB-1 … WB-19 otherwise unchanged; earlier wording kept as history |
| 2026-12-23 | **BG-6 fix: deferred constraints under the remainder** (project owner permission; part of the WP6b.2 implementation, uncommitted). BG-6 failed on PostgreSQL 16 as first implemented: `statement_timeout` does not bound deferred work inside `COMMIT`. 6.11.9.2 point 5 (inference withdrawn, fix recorded), 6.11.9.2.1 commit listener (`SET CONSTRAINTS ALL IMMEDIATE` on the same raw cursor after `set_config`, `dbapi_commit` marked after it, own rollback before `IngestionCommitPreparationError`) and 6.11.9.7 phase (a) (includes the enforcement of deferred constraints; classification). BG-6 requirement (`57014`, nothing committed), WB-1 … WB-19 and all other decisions and acceptance criteria unchanged. Tests of phase (b) by injecting a DBAPI error into `dialect.do_commit` |
| 2026-12-23 | **WB-3 executemany fallback chosen: refusal** (project owner decision after BG-14 on PostgreSQL 16; part of the WP6b.2 implementation, uncommitted). 6.11.9.2.1 (insertmanyvalues/executemany bullet: decision, reasoning, `IngestionExecutemanyRefused` and its classification, insertmanyvalues fact for psycopg, ingestion engine only) and the note on conditional elements in 6.11.9. `execute` and insertmanyvalues stay allowed; the general engine is unchanged. No other decision or acceptance criterion changed; `ε_max` still open; the start-up threshold `160000` decided for WP6b.5, not yet implemented |
| 2026-12-23 | **WB-4 attribution tolerance of 50 ms** (project owner decision; part of the WP6b.2 implementation, uncommitted). 6.11.9.2 point 10 and the WB-4 entry of 6.11.9.16: `remainder ≤ elapsed + 50 ms`, one central constant, attribution only, reason (server clock against client clock), bounds of the rule. No budget, timeout or other decision or acceptance criterion changed |
| 2026-12-23 | **BG-9 measurement record, owner decisions A–D on BG-9 and the WP6b.2 status** (documentation only; no code, test, configuration, database, migration or Git action; HEAD `e3de075`, WP6b.1 and WP6b.2 uncommitted in the working tree, kept). New 6.11.9.17: the common setup, the two BG-9 runs of N = 100 on PostgreSQL 16 recorded separately (run 1 with lock-wait outliers −95.4 … +38.2 ms, kept; run 2, the controlled re-measurement, all lock-wait values −1.5 … +0.6 ms), their conditions and differences, the interpretation, the earlier preliminary measurements P1, P2 and C as history, owner decisions A–D (no decision numbers) and the open points. A new status line (the earlier one kept as history) and a status update on WP6b.2: implementation, the full PostgreSQL 16 regression (3225 passed), the read-only acceptance audit (acceptance under conditions; open: owner confirmation of the WB-6 phase-(b) mapping, the marker version) and formal acceptance pending. Pointer notes in the 6.11.9 approval note, 6.11.9.2 point 7, the test matrix 6.11.9.13, the WB-2 entry, the WP6 row of section 1, the WP6b test rows of 1.1 and the O-41 row of section 13. The method of 6.11.9.2 point 7, `ε_max` (open), every budget and timeout, the WB-4 tolerance, WB-1 … WB-19 and D1–D34 are unchanged |
| 2026-12-24 | **Processing of the owner's WP6b.2 acceptance decisions** (owner decisions without decision numbers; code, tests and documentation, uncommitted; no migration, no database or configuration change, no new BG-9 measurement, no measured value changed). (1) WB-6: the uncertain run-creation `COMMIT` approved as design behaviour, recorded as a deviation from "others unchanged" with its reason (6.11.9.4, WB-6 entry of 6.11.9.16). The message now names the run id (text only). New tests for `retry` and for the refused follow-up attempts. (2) Marker version 2 approved as an in-process contract (6.11.9.6), with a test that refuses another version. (3) BG-9: shared helpers and steps in `backend/tests/transaction_budget_support.py`; the opt-in measurement `test_wp6b2_bg9_measurement.py` (`CM_BG9_REPETITIONS`, `CM_BG9_OUTPUT`); the archive `docs/measurements/bg9/` (harness, P2 and C byte-identical; the raw files of runs 1 and 2 and the file of P1 lost before the takeover, not reconstructed) (6.11.9.17 (1), (8), (9)). Status update of 2026-12-24 in the introduction and additions to 6.11.9.13. WP6b.2 stays implemented and tested with formal acceptance pending. `ε_max`, every budget and timeout, the WB-4 tolerance, A–D and D1–D34 are unchanged |
| 2026-12-24 | **Formal acceptance of WP6b.2** (project owner decision without a decision number; documentation only; no code, test, measurement file, manifest, hash, configuration, database, migration or Git action). New status line (the previous one kept as history), a status update on the formal acceptance in the introduction (basis: targeted WB-6, marker and BG-9 tests, the PostgreSQL 16 tests and the full suite of 3232 passed, 0 failed, 0 errors, 1 skipped; six accepted residual risks; what the acceptance does not mean), dated notes in the status updates of 2026-12-23 and 2026-12-24 and in the WP6 row of section 1. `ε_max` stays open (WP6b.5); no operational release; no next work package started; no new BG-9 measurement made mandatory; A–D stay unnumbered |
| 2026-12-27 | **WP6b.3 design decisions and status corrections** (project owner decisions without decision numbers, after the read-only technical analysis of WP6b.3; documentation only; no code, test, configuration, dependency, database or Git action; HEAD `a0ba294`). 6.11.9.9: (1) the watchdog shuts down a duplicate of the socket (`socket.dup()`), an approved deviation from the original text of WB-14, which is kept as history; (2) the deadline is also checked on a normal return, with the deadline status determined and the timer stopped before the database finalisation, classified by the unchanged WB-16 table; (3) the TLS test certificate is generated with OpenSSL during the test. Notes in the 6.11.9 approval note, 6.11.9.13 and the WB-14 and WB-16 entries of 6.11.9.16; the evidence for the TCP connect phase is recorded as open. Corrections: `header_deadline_exceeded` replaced by the approved `http_deadline_exceeded` (WB-16) in 6.11.1, HT-1 (6.11.7), 9.4 and 14; O-32i and O-39 shown as decided for LL2 since 2026-12-23 (WB-13, WB-7) in 6.11, 6.11.1, 6.11.4, 6.11.6, 13, 13.1 and 14; WP6b.1 and WP6b.2 shown as committed together in `a0ba294` (status line, status update, WP6 row of section 1). WP6b.3–WP6b.5 not started; SU-1, `ε_max` (open), every value, retry rule and acceptance criterion and D1–D34 unchanged |
| 2026-12-27 | **Hard HTTP deadline for WP6b.3** (four project owner decisions without decision numbers, after a read-only feasibility study; documentation only; no code, test, configuration, dependency, database or Git action; HEAD `a0ba294`). 6.11.9.9, decisions (4)–(7): one monotonic deadline of 190 s per HTTP attempt over DNS, TCP, TLS, sending, headers and body, with a DNS helper process, an own `httpcore` network backend and registration before the connect; body heartbeats kept, the deadline bounds the network operation and not the return of the function; no common deadline over retries; no proxy support. WB-15 changes from Option A to Option B2 (6.11.9.10); WB-14 is amended for the moment of registration; the open point on the TCP connect is resolved. 6.11.9.13: test matrix of the hard deadline, HT-6 extended, HT-7 redefined, HT-8 … HT-17 new. Notes in 1.1, 6.11.1, 6.11.4, 6.11.9.5, 6.11.9.11, 6.11.9.14, 6.11.9.16 and 14. Status corrections: O-32a (WB-14), O-32b with the name `LL2_HTTP_DEADLINE_SECONDS` (WB-17), O-32c (WB-16), O-40 (WB-5, WB-6) and O-41 (WB-1 … WB-4) shown as decided in 6.11, 6.11.1–6.11.3, 6.11.5–6.11.7, 9.4, 13, 13.1 and 14; the summary of an expired deadline is `http_deadline_exceeded` without the exception type (WB-16). WB-7, WB-13, WB-16, `possibly_delivered`, the retry rules, every value, SU-1, `ε_max` (open) and D1–D34 unchanged; WP6b.3–WP6b.5 not started |
| 2026-12-27 | **Heartbeats and the hard HTTP deadline: clarification** (project owner decision without a decision number, after a read-only study of the code and the installed libraries; documentation only; no code, test, configuration, dependency, database or Git action; HEAD `a0ba294`). 6.11.9.9 (5): an attempt is on time only if the HTTP library has confirmed the end of the body and the last socket read needed for it returned before the deadline; a heartbeat that ends later does not change this, and the status is determined before the database finalisation. This replaces the sentence, added earlier the same day, that a heartbeat running past the deadline makes the attempt expired (kept there as history). Precedence of errors: run-not-running, other heartbeat errors (no network retry), `http_deadline_exceeded`. Aligned: the scope, heartbeat and precedence texts, decision (2) and the prototype evidence in 6.11.9.9; HT-12, HT-13 and HT-14 (four variants) in 6.11.9.13, no new test ID; notes at WB-13 and WB-16 (6.11.9.16) and in 14. WB-13 and WB-16 unchanged in substance; `possibly_delivered`, the retry rules, `B_bounded`, every value and D1–D34 unchanged; WP6b.3 not started |
| 2026-12-27 | **WP6b.3: completion after the final design review** (project owner decisions without decision numbers; documentation only; no code, test, configuration, dependency, database or Git action; HEAD `a0ba294`). New 6.11.9.9 (8): V1, bounded clean-up of the DNS helper process (normal end, then by force, no unlimited wait; the time limits of 0.05, 0.10 and 0.05 s and the later clean-up are a proposal to confirm); V2, `LL2_HTTP_DEADLINE_SECONDS` and `client.watchdog_active` in WP6b.3, the checks on them in WP6b.5; V3, run-level message `http_deadline_exceeded` for an expired normal return; V4, the WB-16 table stays leading for exceptions. Corrections: 9.4 (connection closed before the finalisation; summary of an expired deadline), the introduction (changed acceptance criteria), HT-3 and HT-4 in 6.11.7, `AsyncClient` no longer an alternative (6.11.1, 6.11.9.9), HT-1 … HT-17 in 13. More precise test descriptions of HT-1 … HT-3, HT-5 … HT-7, HT-9 … HT-15 and HT-17 in 6.11.9.13; no new or changed test ID. Notes in 6.11.9.5, 6.11.9.10, 6.11.9.12, 6.11.9.14 and 6.11.9.16. Decided values, categories, retry rules, `possibly_delivered`, `B_bounded` and D1–D34 unchanged; WP6b.3 not started |
| 2026-12-27 | **WP6b.3: final additions** (project owner decisions without decision numbers; documentation only; no code, test, configuration, dependency, database or Git action; HEAD `a0ba294`). 6.11.9.9 (8): V1, the time limits of the clean-up (at most 0.05 s after `SIGTERM`, 0.10 s after `SIGKILL`, 0.05 s for the timer thread, 0.20 s in total) and the later clean-up without waiting are approved and no longer a proposal; V3, the run-level message `http_deadline_exceeded` also for a transport error demonstrably caused by the watchdog; four implementation notes (check after `connect()`, fresh helper program with an allowlist, keep-alive off on the transport, real monotonic clock with a fallback for injected test transports). 6.11.9.13: test tolerance of 0.25 s approved; HT-1, HT-2, HT-7, HT-8, HT-9 and HT-16 more precise; no new or changed test ID. Aligned: the introduction, 6.11.9.5, 6.11.9.10, 6.11.9.14, 6.11.9.16 and 9.4. The WB-16 table, the retry rules, `possibly_delivered`, `B_bounded` and D1–D34 unchanged; WP6b.3 not started |
| 2026-12-27 | **WP6b.3: clarification of V4, deadline classification** (project owner decision without a decision number; documentation only; no code, test, configuration, dependency, database or Git action; HEAD `a0ba294`). 6.11.9.9 (8), V4: the deadline itself decides for the network operation. Not completed before the deadline is `http_deadline_exceeded`, also without a recorded intervention of the watchdog; a transport error that occurred before the deadline keeps the existing network classification; the moment of a transport error is defined. *Before:* a transport error without a recorded intervention always kept its exception type. Aligned: V3 (the run-level message and the request row follow the same determination; an intervention counts as the cause only if it was recorded before the operation failed), precedence item 3 of 6.11.9.9 (5), 6.11.9.10, HT-5, HT-12, HT-13, HT-14 and HT-16 in 6.11.9.13, WB-16 in 6.11.9.16, and 9.4. V1, V2, the four implementation notes, the WB-16 table, the retry rules, `possibly_delivered` and the test IDs unchanged; WP6b.3 not started |
| 2026-12-27 | **WP6b.3, step 3: DNS helper process** (project owner acceptance without a decision number; no Git action; HEAD `32ffdf6`). 6.11.9.10: implementation of the DNS step, the accepted residual risk that the start of the helper process cannot be broken off, the exact clean-up, and the final environment allowlist (`RES_OPTIONS`, `LOCALDOMAIN`; `PATH` and `LANG` proved unnecessary). Steps 1 (configuration), 2 (deadline core) and 3 are built but not committed; of these the client uses only the timeouts of step 1; steps 4–6 are not started. V1–V4, WB-16, the retry rules, `possibly_delivered`, SU-1 and the test IDs unchanged |
| 2026-12-27 | **WP6b.3, step 4: own transport and network backend** (project owner approval of the test seam for HT-9, without a decision number; no Git action; HEAD `32ffdf6`). 6.11.9.10: implementation of the transport, the ownership of the descriptors, the TLS check before every read and write, the test seam, and the registration of the DNS helper before its start with the remaining risk of an interruption. Steps 1–4 are built but not committed; the client uses only the timeouts of step 1; steps 5 and 6 are not started. Decisions, V1–V4, WB-16, the retry rules, `possibly_delivered`, SU-1 and the test IDs unchanged |
| 2026-12-28 | **WP6b.3, step 5: integration in the LL2 client** (project owner approval of the handling of an error while closing the response, without a decision number; no Git action; HEAD `32ffdf6`). 6.11.9.10: the order of one attempt in the client, closing, Ctrl-C while closing, the life cycle and `client.watchdog_active`. The client now enforces `LL2_HTTP_DEADLINE_SECONDS`. LL2-13 written (every `httpx` exception type). Steps 1–5 are built but not committed; HT-14 (real heartbeats on PostgreSQL 16) is not proven yet. Decisions, V1–V4, WB-16, the retry rules, `possibly_delivered`, SU-1 and the test IDs unchanged |
| 2026-12-28 | **WP6b.3, step 6: verification completed** (documentation only; no code, test, configuration, database or Git action in this round; HEAD `32ffdf6`). 6.11.9.13: verification record with HT-14 (ten cases: A, B1 with `Content-Length` and chunked, B2, C1, C2-a/b/c, D, E) on PostgreSQL 16.4, the transport test made stable (test deadline 0.05 s → 0.25 s only; five runs of 89 passed), the final regression selection (1169 passed, 0 failed, 0 skipped) and the remaining limitations (among them: migration and CLI tests not run). Status line, status update in the introduction, WP6 row of section 1 and the WP6b row of section 14 aligned. WP6b.3 is implemented and its agreed verification completed, but not committed or pushed; formal acceptance is not recorded. WP6b.4 and WP6b.5 not started. Decisions, V1–V4, WB-16, the retry rules, `possibly_delivered`, SU-1, `ε_max` (open) and the test IDs unchanged |
| 2026-12-28 | **Formal acceptance of WP6b.3** (project owner decision without a decision number; documentation only; no code, test, configuration, database or Git action; HEAD `32ffdf6`). Status line and status update of 2026-12-28 in the introduction adjusted; the row of step 6 above is kept as history. WP6b.3 is not committed or pushed. No technical content, test result, design decision or limitation changed |
| 2026-12-28 | **Commit of WP6b.3 recorded** (documentation only; no code, test, configuration, database or Git action in this round; HEAD `203888d`). WP6b.3 is committed in `203888d090093b0387323d7dd3e7e3b120afb881` (`feat(ingestion): enforce hard HTTP deadlines for LL2`; predecessor `32ffdf67980e9d52b02ca07df8ab6af1f17a6906`); not pushed. WP6b.3 is completed, formally accepted (2026-12-28) and committed. Status line adjusted; commit note added to the status update of 2026-12-28 in the introduction; the statements "not committed" in earlier records are kept as history. WP6b.4 and WP6b.5 not started |
| 2026-12-28 | **WP6b.4: decisions A–E and preparation** (project owner decisions without decision numbers, after two read-only studies; documentation only; no code, test, configuration, database or Git action; HEAD `203888d`). New 6.11.9.18: (A) L2, L4 and L5 not added for LL2, a documented deviation from 6.11.3 with conditions for reconsidering; (B) runtime gap monitor registered as WP6 work without a sub-phase; (C) `B_bounded` covers the normal intervals, failure path `5(W + ε) + D_h + b` separate; (D) PG-G11 judged with `ε` = 0 for the time being; (E) formula in the test code only. Proposals there: measurement protocol and pilot of PG-G11, the failure-path verification (proposed ID PG-G14), the scope of WP6b.4. Dated notes in 6.10, 6.11.3, 6.11.4, 6.11.5, 6.11.7, 6.11.9.11, 6.11.9.13, 6.11.9.14, the O-31 row of section 13 and the `importer.py` row of section 14; status update in the introduction; time context added to the WP6 row of section 1 and to the verification record of WP6b.3. Earlier text kept. WP6b.4 and WP6b.5 not started; D1–D34, WB-1 … WB-19, every value, `ε_max` (open), SU-1 and decision 139 unchanged |
| 2026-12-28 | **WP6b.4: proposal of 6.11.9.18 completed** (documentation only; no code, test, configuration, database or Git action; HEAD `203888d`; decisions A–E unchanged). (6): fixed jitter, so `b` = 2.5 s and an exact limit of 25.5 s next to the conservative 26 s; the relations between the settings checked; delay level 2 corrected from 2 s + 1 s, which used exactly `W_stmt`, to 1.5 s + 0.75 s; level 1 from 2 s to 1.5 s; the negative control at level 2 only. (8): F1, F2 and F3 worked out separately, with the simulation of the uncertain commit and the way its outcome is determined. New (11): coverage and advice for CG-5a/b, CG-6, TT-1, TT-2 and TT-6. Everything stays a proposal; WP6b.4 not started |
| 2026-12-28 | **WP6b.4: PG-G11 pilot run** (test code and measurement on the isolated test database; no production code, configuration, migration or Git action; HEAD `203888d`; not acceptance evidence). Result in 6.11.9.18 (12): 33 valid runs of 33; scenarios A–E below the exact limit of 25.5 s (largest conservative upper bound 14.637 s); the negative control exceeds it (32.8 s); delay level 2 leaves about 0.75 s of `W_stmt`. Finding: E1 did not produce the segment body → body. Settings, decisions and open points unchanged |
| 2026-12-28 | **WP6b.4: second PG-G11 pilot recorded, acceptance protocol proposed** (documentation only in this round; no code, test, measurement, configuration, database or Git action; HEAD `203888d`; both archives unchanged). 6.11.9.18: (13) result of the second pilot (53 valid and 2 invalid runs of 55; A–E within all limits, largest measured upper bound 14.637 s; negative control 5 of 5; E1 with two body heartbeats; trigger as independent evidence) and comparison with the first; (14) proposed outcomes within the limit, exceedance and undecided, apart from technically invalid runs; (15) proposed acceptance protocol; (16) open decisions. Dated correction in (12): the time to the terminal status in D was recorded, but not used by the analysis. Archive locations and dated notes added in the introduction, 6.11.7, (6), (7) and (12). No formula, budget or design decision changed; the pilots stay pilots and no acceptance run was made |
| 2026-12-28 | **WP6b.4: PG-G11 protocol consolidated after the code review** (documentation only in this round; test code reviewed, not changed; no measurement, trial run, acceptance run, production code or Git action; HEAD `203888d`). 6.11.9.18: (14) and (15) approved for the measurement setup; outcomes named `within_limit`, `exceeded` and `inconclusive`; at most one replacement per combination and three per series; `inconclusive` needs a new, complete series for its combination while the others go on; a possible application defect, or an unfavourable, inconclusive or unknown signal in an invalid run, blocks the series until assessed; E1 requires two committed body heartbeats, another block is a remark. (16) rewritten: test infrastructure, trial run and formal acceptance kept apart, and three known limitations of the test code. Results of the pilots, formulas, budgets and decisions A–E unchanged |
| 2026-12-28 | **WP6b.4: three shortcomings of the PG-G11 test code corrected** (test code and documentation only; synthetic tests without a database; no measurement, trial run, acceptance run, production code or Git action; HEAD `203888d`). 6.11.9.18 (14): checkpoint outside the directory of a series and the status `integrity_lost`; raw data written during the run; after a clock fault a second judgement on monotonic times, with an unfavourable and an unknown signal kept apart, both blocking. (16): corrections and what remains. (14) and (15) stay approved for the measurement setup, which is no formal acceptance. The question about N in a follow-up series stays open. Formulas, budgets, results of the pilots and decisions A–E unchanged |
| 2026-12-28 | **WP6b.4: criterion 3 enforced and PG-G11 status corrected** (test code and documentation; synthetic tests without a database; no measurement, trial run, acceptance run, production code or Git action; HEAD `203888d`). 6.11.9.18 (15): a signal `exceeded`, `inconclusive` or `unknown` is final for its series, also in a technically invalid run and after an assessment; it is never replaced and rules out `criteria_met`; `exceeded` stops the series, the other two need a new, complete series for the combination. (14) aligned. (16): measurement setup, test infrastructure, trial run and formal acceptance kept apart; both pilot archives are not part of the repository commit. Status of WP6b.4: started, not completed, not accepted. Formulas, budgets, results of the pilots and decisions A–E unchanged |
| 2026-12-28 | **WP6b.4: trial mode of PG-G11 described** (documentation only in this round; no code, test, measurement, trial run, acceptance run, database, import or Git action; HEAD `1a5bb86`, with the test code of the trial mode not yet committed). 6.11.9.18 (16): the mode `trial` and its separation from an acceptance series; the handling of an unfavourable or undecided trial; the writer statistics and the overlap of the two clocks, both for diagnosis only, with 5, 20 and 100 ms as reference values and no acceptance criteria; what a successful trial run does and does not show; the code that needs a database is not tested against PostgreSQL, and the fault trials F1–F4 are not run and need separate approval. (14), (15), decisions A–E, limits, classification, replacement rules and acceptance conditions of an acceptance series, `ε`, `ε_max` and SU-1 unchanged |
| 2026-12-28 | **WP6b.4: arrangements for the PG-G11 trial run** (approved by the project owner without decision numbers; documentation only; no code, test, import, database, measurement, trial run, acceptance run or Git action; HEAD `50297a3`). 6.11.9.18 (16), six arrangements for the trial run only: (f) when the main trial run is successful, with the results of the writer that rule this out, and what happens when it stops; (g) the reference environment and the conditions before the start; (c) and (f) a `contradiction` or `missing` of the clock overlap is investigated before the final judgement; (h) the form of the fault series F1–F4; (i) changes within and between series, with a check on HEAD and the full Git difference beside the checksums; (j) the archive. (b) says that a valid run can still have a failed write or items that were not stored. These are no acceptance criteria of PG-G11 and give no permission to run anything. **Not approved, proposals only:** a successful main trial run, and successful fault series F1–F4, as conditions for the formal acceptance run. (14), (15), decisions A–E, limits, classification, replacement rules, `ε`, `ε_max` and SU-1 unchanged |
