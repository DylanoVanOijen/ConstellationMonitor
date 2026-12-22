# Phase 3.5.3: implementation design and technical build plan

Status: **implementation design for review, not implemented.** Nothing in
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
approval); see the change history in section 16. **No PostgreSQL test
mentioned in this document has been run.**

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
| WP1 | Run lock and run clock | `_lock_import_run` → `FOR NO KEY UPDATE` (D16, decision 59); all run timestamps from `clock_timestamp()` (decisions 69, 78); central stale threshold (decision 67); committed heartbeats at safe boundaries (decision 79); proof tests (sections 6.6 and 6.9, PG-L1/L1n/L2, PG-K1…K6, PG-H1…H12) | — |
| WP2 | Schema | six new tables, functions and triggers in models (DDL events) and one migration (sections 3, 4, 11) | WP1 |
| WP3 | Source registration | `create_data_source(..., account_scope_key=...)`, LL2 scope assignment, test fixtures with scopes (section 4.6) | WP2 |
| WP4 | Request register | planning, gate, finalisation, decision function, policies (section 5) | WP2 |
| WP5 | Recovery | `fail-stale` with scope → run order and request recovery, backstop (section 7) | WP4 |
| WP6 | LL2 integration | registration around every HTTP attempt, D13/D14, heartbeat before every attempt and during body reads, restructured lookup batch (sections 6.8, 9) | WP4, WP5 |
| WP7 | Authentication | `external_api_auth_events`, block derivation, `spacetrack-auth-unblock` (section 8) | WP4 |
| WP8 | Space-Track client and SATCAT | client, policy, parser, validation, full/control/delta import, outcomes and rejected rows (section 10) | WP4, WP7 |
| WP9 | Tests and documentation | matrix of section 12; update of `docs/data-model.md` and the LL2 design | all |

WP1 is deliberately first: it is a precondition for every register
write from a separate session (section 6), it changes the clock of
existing run writes (section 6.7), and it can be proven in isolation.
The PostgreSQL proofs of WP1 must pass before WP4–WP6 are accepted.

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
  decision 83] in the insert guard:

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
  `FOR KEY SHARE` on it. Branches are excluded by the UNIQUE
  constraint, not by the trigger: two concurrent follow-ups both pass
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
| `vocabulary.py` | statuses, counting statuses, error categories, retry reasons, `COUNTING_PREDICATE_SQL` |
| `policy.py` | `RequestPolicy` protocol: `request_class_for(type)`, `validate_parameters(type, params)`, `account_windows`, `non_counting_classes`, `class_slot(class, now)`, `schedule_allows(class, now)`, `extra_refusal(db, request, now)` (authentication block, one login per run); `LL2RequestPolicy`, `SpaceTrackRequestPolicy` |
| `decision.py` | pure function `decide(now, request, policy, facts) -> GateDecision` (no database access; facts are the rows read by the gate) |
| `register.py` | `RequestRegister`: `plan`, `gate`, `finish_completed`, `finish_transport_error`, `finish_unknown`, `mark_not_sent`; owns one dedicated session |
| `recovery.py` | stale-run request recovery and backstop (section 7) |
| `errors.py` | `RequestGateRefused` (with a reason code), `RequestRegisterUnavailable` |
| `liveness.py` | `stale_run_predicate(now, stale_after)`: the one SQL expression for "run is stale" shared by the gate and `fail-stale` (section 6.5) |

The register is bound to one run: `RequestRegister(session_factory,
source_id, import_run_id, policy)`. It resolves the account scope once
(link row, no lock; links are immutable) and opens **its own session**
from the session factory, separate from the importer's session
[Approved: separate transactions, §7.1 step 2]. Every operation runs in
its own short transaction (`with session.begin():`). A run therefore
uses two database connections. The register receives the stale
threshold from the central setting (section 6.5); it has no default of
its own.

### 5.2 Transitions

| Transition | Transaction | Locks taken | Timestamps set | Immutable afterwards | Counts for limits | On exception / crash |
| --- | --- | --- | --- | --- | --- | --- |
| (insert) → `planned` | `plan`: one `INSERT`, commit | `FOR KEY SHARE` on the run row, the link row and (retry) the previous request row, from the FK checks; no explicit lock | `planned_at = clock_timestamp()` (insert trigger) | identity columns (source, run, scope, class, type, parameters, `planned_at`, retry pair) | no | insert fails → nothing registered → the client sends nothing (`RequestRegisterUnavailable`). Crash after commit → row stays `planned`, recovered to `not_sent` (section 7) |
| `planned` → `sending` | `gate` (5.3), commit | scope row `FOR UPDATE`; own request row (`UPDATE`, no-key) | `sending_started_at = now` read with `clock_timestamp()` after the scope lock; `class_slot` where the class has slots | `sending_started_at`, `class_slot` | **yes** from now on | error before commit → rollback, row stays `planned`, nothing sent. Crash after commit before or during HTTP → row stays `sending` → unresolved once the run is stale or ended → recovered to `unknown` |
| `planned` → `not_sent` | the refusing `gate` transaction, or `mark_not_sent`, or recovery | scope row `FOR UPDATE`; request row | `finished_at = clock_timestamp()`; `error_category`: `rate_limit` for a refusal because of an unresolved request or a window (D13), `authentication` for an auth block or a second login, `internal_error` with summary prefix `import_run_not_running` when the own run is no longer `running` [Approved, decision 74], `interrupted` for recovery | everything (final) | no | rollback → stays `planned` |
| `sending` → `completed` | `finish_completed`, commit, as soon as response headers were received (decision 82) | scope row `FOR UPDATE` (Proposal O-25); request row | `finished_at = clock_timestamp()`; `http_status`; `response_body_status` (`complete`, `read_error`, `decode_error`); optional `error_category` (`network` for `read_error`, `parse_error` for `decode_error`), `error_summary` (redacted, exception type), `records_received` (only with a complete body) | everything (final) | yes | failure to write → row stays `sending` → unresolved after the run ends/stalls → backstop makes it `unknown`; the client raises `RequestRegisterUnavailable` (run fails `database_error`) |
| `sending` → `transport_error` | `finish_transport_error`, commit, only when no response headers were received | as above | `finished_at`; `possibly_delivered` (true unless non-delivery is proven for that exception type, decision 72); `error_category = 'network'`; redacted summary | everything (final) | only if `possibly_delivered` | as above |
| `sending` → `unknown` | `finish_unknown` by the client for an error it cannot classify [Approved, decision 71], or recovery (section 7) | client: scope row `FOR UPDATE`, request row; recovery: scope row, then the run (stale path) | `finished_at`; client: `error_category = 'unknown_error'`, summary with the exception type only; recovery: `error_category = 'interrupted'`, summary naming the recovery path | everything (final) | yes | rollback → unchanged; a client row left in `sending` is recovered |

Every update statement names its expected old status
(`UPDATE ... WHERE id = :id AND status = :expected`) and checks the row
count. Zero rows means another path (recovery) has already finalised the
row: the register logs a warning and does not raise again for a
finalisation (the outcome already counts conservatively), but does
raise for a gate (nothing may be sent) [Proposal].

### 5.3 The gate [Approved order, §7.1; Proposal: SQL]

```sql
BEGIN;
-- step 2: the account-scope lock
SELECT id FROM external_api_account_scopes WHERE id = :scope_id FOR UPDATE;
-- step 3: the database clock, after the lock
SELECT clock_timestamp() AS now;
-- own request and run (no extra lock: the scope lock serialises every writer of request status)
SELECT r.status, r.request_class, r.request_type, ir.status AS run_status
  FROM external_api_requests r JOIN import_runs ir ON ir.id = r.import_run_id
 WHERE r.id = :request_id;
-- step 5a: unresolved requests in the scope (definition, section 6.5)
SELECT r.id FROM external_api_requests r JOIN import_runs ir ON ir.id = r.import_run_id
 WHERE r.account_scope_id = :scope_id AND r.status = 'sending'
   AND (ir.status <> 'running' OR ir.heartbeat_at IS NULL
        OR ir.heartbeat_at < :now - :stale_after)
 LIMIT 1;
-- step 5b: one count per configured account window (none for LL2 in 3.5.3)
SELECT count(*), min(sending_started_at) FROM external_api_requests
 WHERE account_scope_id = :scope_id
   AND (<counting predicate>)
   AND request_class <> ALL(:non_counting_classes)
   AND sending_started_at > :now - :window;
-- step 4: source/class rules (Space-Track only): slot used? schedule? auth block? login already?
-- step 6 (allowed):
UPDATE external_api_requests
   SET status = 'sending', sending_started_at = :now, class_slot = :slot
 WHERE id = :request_id AND status = 'planned';
-- or (final refusal):
UPDATE external_api_requests
   SET status = 'not_sent', finished_at = clock_timestamp(),
       error_category = :category, error_summary = :summary
 WHERE id = :request_id AND status = 'planned';
COMMIT;   -- step 7; step 8 (HTTP) only after a successful commit of 'sending'
```

The order of checks inside the transaction is: own request still
`planned`; own run still `running` (else refuse with reason
`import_run_not_running`, category `internal_error` [Approved, decision
74]); unresolved requests (refuse, D13 reason, category `rate_limit`);
source and class rules (refuse or, for windows, defer); account windows
(defer). Because the own-run check comes first, a process whose run was
recovered by `fail-stale` gets `import_run_not_running`, never the D13
refusal caused by its own leftover rows.
The rows read are passed to `decision.decide(now, ...)`, which returns
one of:

| Decision | Effect in the gate transaction | Client behaviour |
| --- | --- | --- |
| `ALLOW` | `planned → sending`, commit | send |
| `REFUSE(reason)` | `planned → not_sent` with category and summary, commit | raise `RequestGateRefused(reason)`; reasons: `unresolved_request` (D13), `import_run_not_running` (decision 74), `class_slot`, `schedule`, `auth_blocked`, `login_already_attempted` |
| `DEFER(until)` | no change, commit | wait (heartbeats) and call `gate` again for the same row, within the run's time budget; deferral is not a retry and creates no new row [Approved, §6.6] |

`DEFER` never occurs for LL2 in 3.5.3 (no windows, decision 58).

If the class-slot backstop index raises a unique violation on the
`UPDATE` (only possible if the gate logic were wrong), the transaction
is rolled back, the row is moved to `not_sent` in a new gate
transaction with category `rate_limit`, and the client raises
`RequestGateRefused("class_slot")` [Proposal].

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

### 5.5 Parameters and secrets

* Every source policy validates parameters against a per-type
  allowlist of keys and value formats before `plan` (LL2: section 9.3;
  Space-Track: section 10.3). An unknown key or an invalid value is a
  programming error and raises before anything is written.
* Defence in depth: `find_sensitive_keys` and `find_sensitive_values`
  from `app.ingestion.redaction` must return nothing for the
  parameters; otherwise `plan` refuses.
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
| L-scope | row lock on the scope row, `FOR UPDATE` [Approved] | gate, finalisation (Proposal), recovery, unblock | one short register transaction |
| L-source | row lock on the source row, `FOR UPDATE` [Existing] | LL2 importer `_lock_source` (run creation/retry); Space-Track importer the same way [Proposal] | run-creation transaction only |
| L-run | row lock on the run row, `FOR NO KEY UPDATE` [Approved, decision 59] | `_lock_import_run` (importer data transactions, heartbeat, completion, failure); `fail-stale` with `SKIP LOCKED` [Approved, decision 70] | until the importer commits (can span HTTP calls, `_lookup_batch`) |
| KS-run | `FOR KEY SHARE` on the run row | FK checks of request, outcome, rejected-row and auth-event inserts | the inserting transaction |
| KS-link | `FOR KEY SHARE` on the link row | FK check of request inserts | the inserting transaction |
| KS-scope | `FOR KEY SHARE` on the scope row | FK check of link inserts (source registration) | registration transaction |
| L-req | row lock on a request row, implicit `FOR NO KEY UPDATE` from `UPDATE` | gate, finalisation, recovery | one register transaction |
| KS-req | `FOR KEY SHARE` on a request row | FK checks of outcome, rejected-row, auth-event and retry inserts | the inserting transaction |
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
  rejected rows (KS-run, KS-req), outcome (KS-req); never L-scope.
  [Existing, added 2026-12-22] The record, payload and observation
  inserts also take KS-source, KS-record and KS-payload, so the order of
  a storage transaction is run → source (KS) → record → payload, the
  reverse of run creation on the pair run/source (10.8.12.1).
* Planning: only KS-run, KS-link, KS-req (inserts); no explicit lock.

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
   for the scope's `FOR UPDATE`.
4. **The importer never waits for register transactions.** It never
   takes L-scope; its FK checks on request rows (outcome, rejected
   rows) take KS-req, compatible with L-req (`FOR NO KEY UPDATE`)
   because register updates never change key columns (section 3.4).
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
  and uses the same predicate. Recovery of such a run: it is a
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
| PG-L4 | request `completed` | A: register holds L-scope in an open gate tx; B: insert an outcome row referencing the request | KS-req vs L-req; no scope reference from outcomes | B does not wait | outcome writes blocked by gates |
| PG-L5 | two sources in one scope, each with a running run | A and B gate at the same time (threads) | L-scope `FOR UPDATE` | the second waits for the first (proven); its `now` is later than the first's commit; counts include the first request | lost updates in window counts |
| PG-L6 | two sources in two scopes | A and B gate at the same time | separate scope rows | no wait | cross-scope coupling |
| PG-L7 | A holds L-scope in an open tx | B: `SELECT clock_timestamp()` order | clock after lock | B's `sending_started_at` ≥ A's commit time | `now()`-based window bugs |
| PG-L8 | scope with configured window 2/min (test policy) | three gates concurrently | window count under lock | exactly two `sending`, one `DEFER` | exceeding account windows |
| PG-L9 | source being created | A: gate holds L-scope; B: `create_data_source` for that scope | KS-scope vs L-scope | B waits until A commits, then succeeds | — (documents the bounded wait) |
| PG-L10 | stale run with `sending` row | A: importer-like session holds L-run on it; B: `fail-stale` | `SKIP LOCKED` | run skipped, request untouched | recovering a live run |
| PG-L11 | stale run | A and B run `fail-stale` concurrently | L-scope then `SKIP LOCKED` | the run is failed exactly once; requests recovered once; no deadlock | double recovery |
| PG-L12 | two stale runs in two scopes | A and B run `fail-stale` with opposite candidate orders | one scope per transaction | both finish, no deadlock (`deadlock_timeout` not hit) | cross-scope deadlock |
| PG-U1 | scope with a `sending` row of a running run with fresh heartbeat | gate of another source in the scope | unresolved definition | `ALLOW` | spurious D13 refusals |
| PG-U2 | as PG-U1, heartbeat older than the threshold | gate | stale heartbeat | `REFUSE(unresolved)` | sending into an unreliable count |
| PG-U3 | as PG-U1, run `failed` | gate | run not running | `REFUSE(unresolved)` | — |
| PG-U4 | as PG-U1, run `completed` (backstop case) | gate | run not running | `REFUSE(unresolved)` | — |
| PG-U5 | running run with `heartbeat_at = NULL` (inserted with raw SQL) and a `sending` row | gate | missing heartbeat | `REFUSE(unresolved)` | — |
| PG-U6 | `planned` row of a dead run | gate | planned never blocks | `ALLOW` | — |
| PG-K1 | running run | `heartbeat_import_run` | heartbeat source | `heartbeat_at` equals a `clock_timestamp()` read in the same transaction (between a value read before and after the call), not the value passed by the caller | application clock in heartbeats |
| PG-K2 | running run, heartbeat set to `clock_timestamp() - (threshold + 1 min)` | `fail-stale` and gate | one threshold, one clock | both treat the run as stale | gate and recovery disagreeing |
| PG-K3 | as PG-K2 with `threshold - 1 min` | `fail-stale` and gate | — | neither treats the run as stale | — |
| PG-K4 | `running` run with `heartbeat_at = NULL` (raw SQL) | `fail-stale` | missing heartbeat | run failed `interrupted`, requests recovered, even when `started_at` is recent | `started_at` fallback |
| PG-K5 | running run with a heartbeat later than `clock_timestamp()` (raw SQL, simulating a clock step back) | `heartbeat_import_run` | `heartbeat never goes back` guard | no error; heartbeat unchanged (the service only advances it) | guard violation after a clock step |
| PG-K6 | run started through the service (O-26 resolved as proposed) | `start_import_run`, `complete_import_run`, `fail_import_run` | run timestamps on one clock | `ck_import_runs_heartbeat` and `ck_import_runs_period` hold without an injected clock | constraint violations from mixed clocks |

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
* `find_stale_import_runs`/`fail_stale_import_run` compute the cutoff in
  SQL (`clock_timestamp() - :stale_after`), not in Python.
* The ingestion services are only used against PostgreSQL (the SQLite
  tests in `test_ingestion_units.py` do not call them), so
  `clock_timestamp()` needs no SQLite variant.

**Consequences for the existing tests** [Approved rule, decision 69:
no decision combines a fake application clock with the database clock]:

| Test file | Today | Consequence |
| --- | --- | --- |
| `test_ll2_importer.py` (20) | passes `now=self.clock()` (fixed `NOW` = 2026-12-21 12:00 UTC) to start, heartbeat, complete and fail; asserts reports, counts, findings, warnings, checkpoints, not run timestamps (no `started_at`/`completed_at`/`heartbeat_at` assertion in any `test_ll2_*.py`) | expected results unchanged; the fake clock keeps driving windows, checkpoints and `retrieved_at`; run timestamps become real database times. Setup changes only: the register fake and the heartbeat hook of section 6.8. The order of HTTP calls in a lookup batch is unchanged, so `FakeLL2` response sequences stay valid |
| `test_ll2_cli.py::test_fail_stale` | backdates a run with `start_import_run(now=NOW - 2 h)` and calls `fail_stale_command(db, timedelta(minutes=30), now=NOW)` | rewritten: a stale `running` run is prepared with a raw `INSERT` (`started_at = heartbeat_at = clock_timestamp() - interval '2 hours'`; inserts are not guarded, while an `UPDATE` may not move a heartbeat back); `fail_stale_command(db)` without threshold or `now`, threshold from test settings; the asserted texts stay |
| `test_ll2_cli.py` status tests | `status_command(..., now=NOW)` for checkpoint ages | unchanged (business clock) |
| `test_ll2_client.py` (17) | no database | unchanged apart from the heartbeat hook fake |
| `test_ingestion_postgres.py`, `test_ingestion_concurrency.py`, `test_ingestion_fingerprint.py` | 23 lines assert `started_at`, `heartbeat_at` or `completed_at` against injected times (for example `test_ingestion_postgres.py:299, 350, 637, 648`; `test_ingestion_concurrency.py:182, 212, 216, 219, 241`); `fail_stale_import_runs(..., now=...)` at `test_ingestion_postgres.py:668` and `test_ingestion_concurrency.py:338` | rewritten: values are asserted against `clock_timestamp()` read in the test before and after the call (and ordering), stale runs are prepared by raw `INSERT` relative to `clock_timestamp()` |

A helper in `tests/ingestion_support.py` (for example
`insert_running_run(db, source_id, heartbeat_age)`) prepares runs with
database-relative timestamps. Pure time rules (17:00 UTC, UTC-day slot,
windows) are tested through `decision.decide` with explicit times.

### 6.8 Committed heartbeats before long HTTP waits [Approved, decisions 79 and 80; Proposal: code]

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
row lock. The importer's structure guarantees this (every heartbeat
point lies after a commit, section 6.8 phases), and a database
**sentinel** checks it as a conservative, fail-closed guard, because
flushed writes are invisible to `Session.new`/`dirty`:

```python
def commit_heartbeat(db: Session, run_id: int) -> None:
    xid = db.scalar(text("SELECT pg_current_xact_id_if_assigned()"))
    if xid is not None:              # a transaction id was assigned at some point in this transaction
        raise HeartbeatBoundaryError(run_id)   # fail closed: never risk committing half a batch
    ImportRunService(db, registry).heartbeat_import_run(run_id)   # run lock, _touch(_db_now)
    db.commit()
```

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
PostgreSQL 13 or later (O-30, section 6.10). The heartbeat itself
takes the run lock in the importer's own session and releases it at
the commit, so it never competes with a lock the importer holds.

**Hooks in the client** (both call `commit_heartbeat`):

| Hook | When | Pacing |
| --- | --- | --- |
| `before_attempt` | before `plan` of every HTTP attempt (data requests and `/api-throttle/`) | every attempt |
| `on_body_progress` | while a streamed body is read (section 9.4) | at most every `HEARTBEAT_INTERVAL_SECONDS` (60 s), measured with a monotonic process clock; it decides only *when* to write, never whether a run is stale |
| `on_wait` (existing) | during rate-limit waits | every 60 s chunk, as today; now with the boundary check |

The maximum gap between two committed heartbeats and the start-up
check against the stale threshold are worked out in section 6.10 (O-31).
(The earlier estimate of about 130 s in this section was too low: it
left out the pool and write timeouts and the backoff; see 6.10.)

**Restructured lookup batch** [Approved, decision 80]. Every other LL2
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
visible. Possible ways to close O-32, each a separate decision because
it changes behaviour: a total deadline per attempt until the headers
arrive; a lock timeout for register transactions; a heartbeat inside
long database phases.

The approved direction for O-32 (design document 17.15, D25) combines
all three; the bounds, the recomputed gap and the refined start-up
acceptance are worked out in 6.11, which takes precedence over this
paragraph where they differ.

### 6.11 Bounded heartbeat gap (O-32) [Approved direction, D25, decisions 92–94; mechanisms and values Proposal or To decide]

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

#### 6.11.1 Total deadline until response headers [Proposal; value To decide, O-32a, O-32b]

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

**Value** [To decide, O-32b]: no total deadline value exists in the
repository. Proposal: by default `D_h` = pool + connect + write + read
of the same client (190 s with the defaults), configurable per client
(`LL2_HEADER_DEADLINE_SECONDS`; Space-Track gets its own value with its
own timeouts). Reason: this is exactly the conditional bound of 6.10,
so no attempt that today receives its headers within one read operation
of each phase is cut off, and the deadline only removes the unbounded
case. A smaller value shortens the gap but can stop slow but healthy
requests; that is the owner's choice. The start-up check (6.11.5)
refuses `D_h ≤ 0` and every value for which the margin rule fails.

**When the deadline expires** [Proposal, consistent with decisions 72,
82 and the retry rules; confirmation O-32c]:

| Question | Answer |
| --- | --- |
| possibly sent? | yes: the deadline can expire after request bytes were written (the gate already committed `sending`); no stage is assumed |
| request status | `transport_error` (no headers received, decision 82), `possibly_delivered = true`, `error_category = 'network'`, summary `header_deadline_exceeded` plus the exception type; never `not_sent` (design document 7.1) and never `transport_error` with `possibly_delivered = false`, because non-delivery is not proven (decision 72) |
| counts for rate limiting? | yes, through the counting predicate (`transport_error` with `possibly_delivered`) |
| retry? | LL2: handled exactly like any `httpx.TransportError` before headers today (a `ReadTimeout` that ends a slow header trickle is retried as a network error): a new attempt with its own row, `retry_reason = 'network_error'`, up to `MAX_ATTEMPTS`, with the existing backoff [Approved, decision 58; unchanged]. Space-Track: no automatic retry (D6). No retry rule changes; treating the deadline differently from a read timeout would be a separate decision |
| run outcome | as for a transport error today: after the last attempt `LL2NetworkError` → run `failed`, `network` |
| `unknown`? | only if the client cannot classify the exception (decision 71); a watchdog expiry it caused itself is classified, so it is not `unknown` |

#### 6.11.2 Bounded wait for the account-scope lock [Proposal; value To decide, O-32d, O-32e]

**Who takes L-scope** [from 6.1, 6.2]: the gate (and the refusing gate
that writes `not_sent`), `mark_not_sent`, every finalisation
(`finish_completed`, `finish_transport_error`, `finish_unknown`, with
the auth events for Space-Track), stale-run recovery, the backstop, and
the unblock. Lock order unchanged: account scope → source (not needed
by register transactions) → ImportRun; unblock: scope → user row.

**Who can hold it, and for how long**: only these short register,
recovery and unblock transactions (no HTTP inside any of them); in
addition, a source-registration transaction holds `FOR KEY SHARE` on
the scope row (FK check of the link insert), which conflicts with the
gate's `FOR UPDATE` until that transaction commits; and the downgrade
migration takes `ACCESS EXCLUSIVE` on the request tables (section 11),
blocking every register transaction while it runs. None of these is
bounded in time by the code today.

**Rule** [Proposal]: every register, recovery and unblock transaction
starts with `SET LOCAL lock_timeout = :L`. PostgreSQL applies
`lock_timeout` **per lock acquisition attempt**, separately for each
lock a statement waits for (documented behaviour; to be proven, PG-G12).
The bound per register **operation** follows from the lock structure:
a register transaction can wait at most for L-scope, because every
other lock it needs (L-req of its own row, the FK `FOR KEY SHARE`
locks) is either held only by L-scope holders or compatible with
everything the importer holds (6.3, to be proven); so one operation
waits at most `L`. If PG-G12 shows a second wait, the bound per
operation becomes `k · L` with the proven `k`, or the register uses
the transaction budget of 6.11.3 (which bounds the whole operation).
Planning (`plan`) takes no explicit lock and should never wait (6.3,
point 1); it gets the same `lock_timeout` as a backstop.

**Lock timeout versus database error** [Proposal]: a lock timeout is
SQLSTATE `55P03` (`lock_not_available`, psycopg
`errors.LockNotAvailable`, wrapped in SQLAlchemy `OperationalError`);
the register checks `orig.sqlstate == '55P03'` and raises
`RequestRegisterLockTimeout` (a subclass of `RequestRegisterUnavailable`,
summary `account_scope_lock_timeout`). A statement or transaction-budget
timeout is `57014` (`query_canceled`, summary `transaction_budget_exceeded`,
6.11.3); everything else stays a database error. Run category in all
three cases: `database_error` (existing category; no new `ImportRun`
category); the summaries keep them apart.

**What a lock timeout does** [Proposal; fail closed, decision 94]:

| Operation | On lock timeout | HTTP? |
| --- | --- | --- |
| `plan` | rollback; nothing registered | no |
| gate | rollback; the row stays `planned`; `RequestRegisterLockTimeout`; the run fails `database_error`; the row becomes `not_sent` (`interrupted`) through the backstop once the run has ended (section 7.2); no `mark_not_sent` attempt, because it would need the same lock | **never**: sending requires the committed `sending` transition |
| finalisation | rollback; the row stays `sending` (counts conservatively); the client raises the register error after the HTTP result is known (9.4, unchanged); the backstop later makes it `unknown` | the attempt was already sent; no further attempt |
| stale-run recovery / backstop | rollback of that run's or scope's transaction; the command continues with the next candidate and reports the skipped one; the next `fail-stale` run retries | no |
| unblock | refuse with a clear message; nothing written (8.3) | no |

A lock timeout never leads to a retry of the HTTP request and never to
an HTTP request without a committed gate. Retrying the **gate
transaction** for the same row (no new row, no HTTP until it commits)
after a timeout, with a heartbeat in between, would keep runs alive
under contention; it is a separate decision (alternative to O-32e),
not part of this proposal.

**Value** [To decide, O-32d]: no production lock-timeout value exists
in the repository (tests use 15 s; section 8.3 proposes 10 s for the
unblock and section 11 30 s for the downgrade, both proposals of this
document). Proposal: one setting `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`
for all register, recovery and unblock transactions, default 10 s to
match the unblock proposal; the value is the owner's choice within the
admissible range of 6.11.4. The same `lock_timeout` is set in the
importer's own transactions (heartbeat, data, completion): they wait
only for L-run, held by a `fail-stale` transaction or a writer of the
same run; a timeout there is `database_error` with summary
`import_run_lock_timeout` [Proposal, part of O-32e].

#### 6.11.3 Database phases: inventory, heartbeats and bounds [Proposal; transaction budget To decide, O-32f, O-32g]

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
| L6 | completion `_complete`: run lock, `complete_import_run`, commit | run final | **new** HB before it | run final | rollback; failure path (L7) | 1 run | budget |
| L7 | failure path: rollback, `fail_import_run`, commit | run final | none needed (a new transaction) | run `failed` | if this fails too, the run stays `running` and `fail-stale` fails it later (`interrupted`), as today | 1 run | budget |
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

**Transaction budget** [Proposal; To decide, O-32f]. A size limit alone
does not bound time: a page can hold any number of payload flights, and
a statement can be slow. PostgreSQL 13–16 has no per-transaction
timeout (`transaction_timeout` exists only from PostgreSQL 17, above
the decided minimum, decision 90). Options:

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
| `r` | read timeout (per chunk) | 60 s | Existing |
| `c`, `w`, `p` | connect, write, pool timeout | 10, 60, 60 s | Existing (write and pool = read: httpx semantics, unit test) |
| `I` | heartbeat interval, wait chunk | 60 s | Existing |
| `b` | longest backoff | < 3 s | Existing |
| `T` | stale threshold | 1,800 s | Existing (central setting, decision 67) |
| `D_h` | header deadline | proposal 190 s (= `p + c + w + r`) | To decide (O-32b) |
| `L` | lock timeout per acquisition | proposal 10 s | To decide (O-32d) |
| `W` | budget of one database transaction (register, heartbeat, data, completion), including its lock waits (`L ≤ W`) | none | To decide (O-32f) |
| `P` | Python work outside database transactions between two points (JSON decoding of a body, validation of one row) | not bounded | O-32h |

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

Classification:

| Kind | Components |
| --- | --- |
| **Proven bound** (once the mechanism exists and its test passes) | `D_h` (watchdog, HT-1/HT-2), `L` (PostgreSQL `lock_timeout`, PG-G1, PG-G12), `W` (budget, PG-G9), `r`, `I`, `b` and the wait chunk (code constants and httpx timeouts, existing tests) |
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
the start must be refused until `P` is bounded, is the owner's decision
(O-32h). Until O-32f is decided there is no `W`, so under rule 1 the
check refuses: the register cannot go live before that decision.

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

#### 6.11.7 Tests for the bounded gap (none run yet)

Types: **PG** = PostgreSQL integration test (real database, several
sessions or threads); **HTTP-server** = a local test HTTP server on the
loopback interface started by the test itself (needed where bytes must
trickle over a real socket; no external request); **Mock** =
`httpx.MockTransport` (enough where the response is produced by a
handler or a streamed body generator); **Unit** = no database, no
socket. Small settings with the production ratios are used (for
example `r = 1 s`, `D_h = 3 s`, `L = 0.5 s`, `I = 0.5 s`, `T = 20 s`).

| ID | Type | Prepared | Tested | Expected |
| --- | --- | --- | --- | --- |
| HT-1 | HTTP-server | server accepts, then sends the status line and header bytes one at a time, each within `r`, for longer than `D_h` | header deadline against slow headers | negative control without deadline: no exception before `D_h` (proves per-operation timeouts do not fire); with deadline: the attempt ends within `D_h` plus tolerance; row `transport_error`, `possibly_delivered = true`, `network`, summary `header_deadline_exceeded`; LL2 retries as `network_error` with a new row per attempt up to `MAX_ATTEMPTS`; Space-Track client: no retry |
| HT-2 | HTTP-server | server accepts the connection and reads the request, never answers | deadline before headers | ends at `D_h` (not at `r` per read if `r > D_h` in a variant); same classification as HT-1; the socket is closed; no later delivery possible from the client |
| HT-3 | Mock | headers at once, then a streamed body whose generator yields a chunk every `0.9 · r` for longer than `D_h` | body after headers | no deadline expiry (the deadline stopped at the headers); `on_body_progress` commits at most once per `I`; row `completed`, `complete` |
| HT-4 | HTTP-server | two consecutive attempts on one keep-alive connection; the first receives its headers just before `D_h` | watchdog cancelled after headers | the watchdog of the first attempt never shuts down the reused connection; the second attempt succeeds |
| HT-5 | Unit | deadline expiry injected through the client's watchdog hook | retry rules unchanged | same retry decision, backoff and `retry_reason` as a `ReadTimeout` before headers (LL2-1 rules); Space-Track: no retry |
| PG-G1 | PG | session X holds the `spacetrack` (or LL2) scope row `FOR UPDATE` longer than `L`; the transport is a spy | gate after a refused lock | the gate fails after about `L` with `55P03` → `RequestRegisterLockTimeout`; the row stays `planned`; **the spy transport received no request**; the run fails `database_error`, summary `account_scope_lock_timeout`; the backstop later sets `not_sent` (`interrupted`) |
| PG-G2 | PG | two runs of two sources in the same scope plan one request each and gate concurrently | concurrent registrations | the second gate waits (proven via `pg_stat_activity`, `wait_event_type = 'Lock'`) and, when the first commits within `L`, is decided with the first row counted; variant: the first holds the lock longer than `L` → the second times out, nothing sent, no deadlock |
| PG-G3 | PG | the register meets `55P03` (held lock), `57014` (`pg_sleep` beyond the budget) and a broken connection | distinguishing errors | three different summaries (`account_scope_lock_timeout`, `transaction_budget_exceeded`, database error with the exception type); run category `database_error` in all three; never an HTTP request |
| PG-G4 | PG | headers received; session X holds the scope lock longer than `L` during `finish_completed` | finalisation lock timeout | row stays `sending` and counts; the client raises the register error after the HTTP result; no further attempt; the backstop makes the row `unknown` |
| PG-G5 | PG | SATCAT storage of a validated array that needs two batches; observer session; a hook pauses between the batches | heartbeat between two batches | the observer sees the committed heartbeat newer than batch 1's commit, sees all batch-1 rows and no batch-2 rows at that moment; same for LL2 between two pages |
| PG-G6 | PG | as PG-G5, batch 2 fails (injected database error) | failed batch after a committed batch | batch-1 observations stay committed, batch-2 rows absent; no outcome row; run `failed` (`database_error`); no baseline; LL2 variant: page 1 committed, page 2 absent, run `failed`, checkpoint not moved |
| PG-G7 | PG | final transaction fails (injected error after the outcome insert, and a variant where the deferred trigger refuses) | failed run finalisation | no outcome row, run failed in the failure-path transaction; when the failure path also fails (injected), the run stays `running` and `fail-stale` later fails it (`interrupted`); never a `validated` outcome; earlier batches unchanged |
| PG-G8 | PG | a full LL2 reconciliation run and a full SATCAT import with a statement listener that runs `pg_current_xact_id_if_assigned()` at every heartbeat point; plus a forced heartbeat call inside a data transaction after a flushed write | no heartbeat commits an unfinished data transaction | the sentinel is `NULL` at every designed heartbeat point; the forced call raises `HeartbeatBoundaryError` and nothing of the data transaction is visible from another session |
| PG-G9 | PG | budget `W` small; a data transaction runs `pg_sleep(2 · W)`; a variant waits for a lock longer than `W` | transaction budget | the statement is cancelled at about the remaining budget (`57014`), the transaction rolled back, the run `failed` with `transaction_budget_exceeded`; measured overshoot recorded (conditional part of 6.11.4) |
| PG-G10 | PG | session X holds the run row `FOR NO KEY UPDATE` longer than `L` | importer lock timeout | `commit_heartbeat` fails with `55P03` → `database_error`, `import_run_lock_timeout`; nothing committed; no HTTP request after it |
| PG-G11 | PG | a reconciliation run and a SATCAT import with small settings; observer polls the committed `heartbeat_at` | measured gap | the largest observed age stays below `B_bounded` computed by the start-up formula for the same settings (plus a measured tolerance) |
| PG-G12 | PG | a statement that has to wait for two row locks one after the other, each held slightly shorter than `L` | `lock_timeout` per acquisition | the statement succeeds after waiting nearly `2 · L` (proves per-acquisition semantics); in the register, L-req and the FK locks never wait while L-scope is held (proves `k = 1`) |
| U-G1 | Unit | settings with `W` missing, `L > W`, `D_h < c`, `2 · B_bounded > T`, and the chosen defaults | start-up rule (decision 93) | refuse with `configuration` naming the values and the segment in the first four cases; accept the defaults and log `B_bounded`, the allowance for `P` and the conditional parts |

---

## 7. Recovery and `fail-stale`

### 7.1 Stale-run recovery [Approved, decisions 61, 68, 70; Proposal: code]

`ingestion fail-stale` is restructured so that each stale run is
handled in its own transaction:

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
  `fail_stale_command` and tests).
* Output of the command: unchanged text plus the threshold used and the
  number of recovered request rows.
* CLI: `python -m app.cli ingestion fail-stale` (no options). The module
  docstring example in `cli.py` is updated.

### 7.2 Recovery backstop [Approved, decision 62; Proposal: code]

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
  summary. The command prints the recovered ids.
* Whether the backstop also has its own command (for example
  `ingestion recover-requests`) is an implementation choice; proposal:
  part of `ingestion fail-stale` only.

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
    SET LOCAL lock_timeout = '10s';                                   -- Proposal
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

### 9.3 Types, call sites and parameter allowlist [Approved, decision 57; mapping Proposal]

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
| header deadline expired before headers (6.11.1, Proposal O-32c) | `transport_error`, summary `header_deadline_exceeded` | — | `true` (no stage assumed) | `network`; LL2 retries it as a network error, unchanged |
| any other exception before headers that the client cannot classify (another `httpx.HTTPError` subclass, an unexpected exception, `KeyboardInterrupt`) | `unknown` | — | — | `unknown_error` |
| the process dies | stays `sending` → recovery → `unknown` | — | — | `interrupted` |

The body failure is recorded **separately** from the status (decision
82): `response_body_status` says whether the body was read, and the
error category and redacted summary (exception type) say why not.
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
response in `finally`. The LL2 behaviour stays identical: the same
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
        if response is None:                   # before headers
            register.finish_transport_error(handle, possibly_delivered=not proven_not_sent(exc),
                                            category="network", summary=type(exc).__name__)
        else:                                  # during the body (decision 82)
            register.finish_completed(handle, http_status=response.status_code,
                                      body_status="read_error", category="network",
                                      summary=type(exc).__name__)
        ... unchanged logging, MAX_ATTEMPTS check, backoff ...
        previous, reason = handle, "network_error"; continue
    except BaseException as exc:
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
    finally:
        <close response if opened>
    register.finish_completed(handle, http_status=response.status_code, body_status="complete",
                              category=<rate_limit for 429, source_error for 5xx, ...>)
    ... unchanged status handling ...
    on 429:   ... unchanged wait (throttle_status may be called) ...; previous, reason = handle, "after_rate_limit_wait"
    on 5xx retry:  previous, reason = handle, "http_5xx"
```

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
  and 9).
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
Policy rules [Approved, §7]:

* account windows 20/60 s and 200/3,600 s over all classes of the
  `spacetrack` scope (login, `whoami`, logout included);
* class `satcat`: one slot per UTC day, `class_slot = to_char(now AT
  TIME ZONE 'UTC', 'YYYY-MM-DD')`, shared by full and delta; schedule:
  refuse before 17:00 UTC;
* auth block and one login per run (section 8);
* no automatic retries (D6).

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
| Q1 | Is the WSL2 development host acceptable as measuring machine? | **investigated** (10.8.12.4): acceptable for logical and correctness results and for indicative timings; not for capacity conclusions. Still to decide: the phasing, and what "production-like" means, because no production environment is documented | A7, B9 |
| Q2 | May the harness register a measurement-only SATCAT adapter spec before WP8? | open, not investigated | A4 |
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
| 0 | — | prerequisites: thresholds of 10.8.9 (Q5), description of the production environment (Q10), WP1, adapter spec (Q2), choices Q6–Q8 | decisions, no measurement |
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
| O-19 = O-32g (B1); the value of `W` under O-32f (B2); O-32h and the acceptance of the gap (B3); Q7 savepoint strategy (B6, after B7); Q8 (B7; the R2 count of 10.8.13.7 needs no database); existing storage service or bulk path (B8) | O-32a/b/c (B4, HTTP tests); O-32d/e including Q9 (B5, PG-G tests; legitimate waits also seen in contention variants); the budget **mechanism** of O-32f (B2); thresholds of 10.8.9 (A6, Q5); measurement conditions and the `tmpfs` limit (A1, A2); schema route (A8); description of the production environment (B9, Q10; only needed for step 7); Q6 and Q11 (group C, real data) |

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

### 12.3 PostgreSQL: recovery, auth, SATCAT atomicity

| ID | Tested | Expected |
| --- | --- | --- |
| PG-C1 | crash after `planned` (row left, run stale) → `fail-stale` | row `not_sent`, run `failed`/`interrupted` |
| PG-C2 | crash after `sending` → `fail-stale` | row `unknown`, never `not_sent`; still counts |
| PG-C3 | backstop: run `completed` with a `sending` row | row `unknown`; final rows untouched |
| PG-C4 | backstop twice | second run changes nothing |
| PG-C5 | failure inside the recovery transaction (forced) | nothing changed; rerun succeeds |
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
| LL2-I3 | reconciliation with failed lookups (`_lookup_batch`) | completes without lock waits (WP1) |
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

Clock rule for these tests [Approved, decision 69]: heartbeats and
gate decisions use the database clock; the importer's fake application
clock only drives business values (windows, checkpoints,
`retrieved_at`) and never a heartbeat or stale decision. Tests that
depend on staleness set heartbeats relative to the database clock, or
test `decision.decide` with explicit times (section 6.7).

---

## 13. Status of the design points

Status after the twelfth step of the design document (17.15, D25); no
decision has been added since (17.16–17.19 decide nothing; 17.20
records D26 (decision 95), the test and measurement approach of 10.8.14,
which closes no point in this table). The open
points are ordered by decision moment in 13.1. **No PostgreSQL test in this table has been run.**
"Decided" means approved by the owner; "covered" means already settled
by an earlier approved decision; "implementation detail" means it is
approved together with this implementation design and needs no
separate decision; "to decide" needs an explicit owner decision. A
PostgreSQL test in the fifth column is evidence that is still missing;
the decision does not replace it.

| O | Subject | Decision or status | Design reference | PostgreSQL test still needed | Further owner approval |
| --- | --- | --- | --- | --- | --- |
| O-1 | One stale threshold | **Decided**: one central setting, default 30 min, `--stale-after-minutes` removed (6.5) | D18, decision 67 | PG-K2, PG-K3 | name and location of the setting, with this design |
| O-2 | Missing heartbeat | **Decided**: stale in gate and `fail-stale`, no `started_at` fallback (6.5, 7.1) | D18, decision 68 | PG-K4, PG-U5 | no |
| O-3 | One clock | **Decided**: `clock_timestamp()` for heartbeats and stale decisions; tests do not mix clocks (6.7) | D18, decision 69; decision 40 | PG-K1, PG-K5, PG-L7 | no (consequence: O-26) |
| O-4 | `fail-stale` locks | **Decided**: scope → (source) → run `FOR NO KEY UPDATE SKIP LOCKED`, re-check after locks, one run per transaction (7.1, 7.3) | D18, decision 70; decision 61 | **PG-L10, PG-L11, PG-L12** | no, unless a test fails |
| O-5 | Classification of request outcomes | **Decided** principle (9.4) | D19, decisions 71, 72 | — (client tests LL2-10, 10b, 13) | no |
| O-6 | Request category for non-transport client errors | **Covered** by decisions 71/72: `unknown`/`unknown_error`; decoding after headers `completed`/`parse_error` (9.4) | D19; D6 | — | no |
| O-7 | Unblock command | **Decided** rules; syntax `--admin-email`, `--reason` is a proposal (8.3) | D20, decision 75; D4, decision 63 | PG-A6, PG-A7 | syntax, with this design |
| O-7a | Must the administrator be active | **Decided**: existing and active administrator, reason required, both append-only (8.3) | D23, decision 85 | PG-A10 | no |
| O-8 | Downgrade | **Decided** rules; order and SQL in 11 | D20, decision 77 | MIG-5, MIG-6, MIG-6b, MIG-6c | no |
| O-8a | Lock the new tables before the downgrade check | **Decided**: one `LOCK TABLE … ACCESS EXCLUSIVE` in fixed order, children first (11 step 1) | D23, decision 86 | MIG-6d, MIG-6e | no |
| O-9 | TRUNCATE protection of `external_data_sources` | **Open, test evidence**; no extra trigger proposed | design doc 7.3 assumption | **PG-I4** | only if PG-I4 fails (then a separate decision on an extra trigger) |
| O-10 | `FOR NO KEY UPDATE` vs FK checks; partial unique indexes not counted as keys | **Open, test evidence** | D16, decision 59 | **PG-L1, PG-L1n, PG-L3, PG-L4** | only if a test fails (redesign) |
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
| O-26 | All run timestamps on the database clock | **Decided**; monotone rules keep the checks valid; test consequences in 6.7 | D21, decision 78 | **PG-K6**, LL2-I11 | no |
| O-27 | Heartbeat visibility | **Decided**: committed heartbeats before every attempt, during body reads and waits, at safe boundaries; restructured lookup batch (6.8) | D21, decisions 79, 80 | **PG-H1 … PG-H12** | no |
| O-28 | Own run already ended | **Decided**: no HTTP, registration finalised, `internal_error` / `import_run_not_running`, run unchanged, exit code 1 (9.6) | D22, decision 81 | PG-R13, PG-H11, LL2-I9 | no |
| O-29 | `completed` once headers are received | **Decided**; body failure recorded in `response_body_status` plus category; streamed reading is the mechanism (9.4) | D22, decision 82 | PG-R15 (client tests LL2-1, LL2-10, LL2-10c) | column and mechanism with this design |
| O-30 | Minimum PostgreSQL version | **Decided**: PostgreSQL 13 or later for this feature, start-up check `server_version_num >= 130000`, no compatibility implementation; repository documents only PostgreSQL 16 (development and tests) and declares no project-wide minimum (6.10) | D24, decision 90 | PG-H8, PG-H14 | no |
| O-31 | Start-up check of the heartbeat margin | **Decided**: refuse unless threshold ≥ 2 · B, B from the configured timeouts and constants (193 s with the defaults); assumptions logged; runtime gap warning (6.10) | D24, decision 91 | PG-H15, PG-H1 | no |
| O-32 | A reliable upper bound for the heartbeat gap | **Direction decided**: header deadline + bounded scope-lock wait + bounded database phases with heartbeats at safe boundaries; gap recomputed; start-up accepts only a demonstrable fit (6.11); the parts below are open | D25, decisions 92–94 | PG-G1 … PG-G12, HT-1 … HT-5, U-G1 | via O-32a … O-32h |
| O-32a | Mechanism of the header deadline | **To decide / prove**: watchdog with socket shutdown via the httpcore `trace` extension; alternative `AsyncClient` with `anyio.fail_after` (6.11.1) | D25 | HT-1, HT-2, HT-4 | **yes** |
| O-32b | Value of the header deadline `D_h` | **To decide**: proposal `p + c + w + r` of the client (190 s), configurable (6.11.1) | D25 | U-G1 | **yes** |
| O-32c | Classification of an expired deadline | **Proposal, to confirm**: `transport_error`, possibly delivered, `network`; LL2 retried as a network error, Space-Track not; no retry rule changed (6.11.1) | decisions 58, 72, 82; D6 | HT-1, HT-5 | **yes** (confirmation) |
| O-32d | Lock timeout `L` and where it applies | **To decide**: proposal 10 s, per acquisition, in register, recovery, unblock and importer transactions (6.11.2) | D25, decision 94 | PG-G1, PG-G2, PG-G10, PG-G12 | **yes** |
| O-32e | Effect of a lock timeout | **To decide** (new failure cause): run `database_error` with `account_scope_lock_timeout` / `import_run_lock_timeout`, no HTTP; alternative: retry the gate transaction for the same row (6.11.2) | D25, decision 94 | PG-G1, PG-G3, PG-G4 | **yes** |
| O-32f | Time bound of database phases | **To decide** (new failure cause): client-side transaction budget `W` (≤ 162 s with the defaults); alternatives fixed `statement_timeout`, no hard bound; commit boundaries unchanged (6.11.3) | D25 | PG-G9, PG-G11 | **yes** |
| O-32g | SATCAT storage batch size | **To decide**: no approved or proposed value (the earlier "100 rows" is withdrawn); same question as O-19; options in 10.7; measurement plan (proposal, not run) in 10.8; pre-investigations in 10.8.12; ordered as B1 in 13.1 (one question with O-19); stays open until the results of 10.8.10 exist and the owner has assessed them | D25 | PG-G5, PG-G6 (independent of the value); measurements of 10.8 | **yes** |
| O-32h | Python work that cannot be interrupted (JSON decoding, per-row validation) | **To decide**: accept with declared allowance and monitor, or refuse until bounded (body-size limit, streaming parser) (6.11.4, 6.11.5) | D25, decision 93 | U-G1, PG-G11 | **yes** |
| O-33 | Throttle request when the own run has ended | **Decided**: always `LL2ImportRunNotRunningError`, never D14 (9.5) | D24, decision 87 | — (LL2-15, LL2-15b) | no |
| O-34 | Race between the active-administrator check and the unblock event | **Decided**: one transaction, scope lock then `FOR SHARE` on the user row (8.3) | D24, decision 88 | **PG-A13 … PG-A17** | no |
| O-35 | Semantics of the XID sentinel | **Decided**: conservative fail-closed guard, not an exact detector (6.8) | D24, decision 89 | **PG-H7, PG-H8, PG-H13** | no |

**PostgreSQL proofs that must pass before the register and the LL2
integration are accepted** (they are the first implementation step,
WP1; none of them has been run): PG-L1 with negative control PG-L1n,
PG-L2, PG-L3, PG-L4 (O-10); PG-L10, PG-L11, PG-L12 (O-4); PG-I4 (O-9);
PG-K1, PG-K2, PG-K4, PG-K5 and PG-K6 (O-3, O-26); PG-H1 … PG-H12
(O-27, in particular PG-H7, PG-H8 and PG-H13 for the sentinel);
PG-H14, PG-H15 (O-30, O-31); PG-A13 … PG-A17 (O-34); PG-G1 …
PG-G12 and the HTTP tests HT-1 … HT-5 (O-32); PG-R7b,
PG-R7c, PG-R7d (O-11a); MIG-6d, MIG-6e (O-8a); PG-T2 and PG-T7
(deferred trigger at commit and under `SET CONSTRAINTS`). If one of
them fails, the affected design part is revised and presented again;
no decision in this table replaces that evidence.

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

**Terms used here** [Proposal; updated by 10.8.14]: the **pilot** is the technical
measurement of phases 1 and 2 of 10.8.12.4 (originally WSL2 and the
disposable environment of 10.8.2; now the disposable test container of
10.8.14.3; logical results and indicative timings). The
**definitive measurement** is phase 3 (production-like environment).
"After the pilot" therefore means "after the pilot, and for capacity
questions after phase 3". The WP1 PostgreSQL proofs of section 13 are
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
| A3 | Code basis of the pilot | the statements per row and the run-lock mode differ before and after WP1 (10.8.1, 10.8.3) [Existing]; WP1 requires approval of this design and of the start of phase 3.5.3 (design document 17.3, blockers 2 and 3) [Approved rule] | *Under 10.8.14* measurements wait for the SATCAT adapter and importer (D26 item 3), so option (b) is the course and option (a) is not part of the current scope (parked, not excluded for later). Original options: (a) pre-WP1 reference on the existing code: **only a technical reference measurement**; the code version (commit, export checksum) and the database version (`version()`, image digest) are recorded **before** it starts; results labelled "reference" and repeated after WP1; it gives **no** permission for WP1 or for any implementation of phase 3.5.3; (b) wait for WP1: representative code, but WP1 may start only after the separate explicit approval of this implementation design and of the start of phase 3.5.3 (design document 17.3) | practical condition; option (b) depends on the implementation approval |
| A4 | SATCAT adapter spec and fingerprint used in the pilot (**Q2**; fingerprint: **Q11**, primary entry in 10.8.11) | without a spec the service skips the fingerprint and entity checks (F-M9), so the changed-row path would be measured too cheaply | *Under 10.8.14* the real adapter (WP8) is used (D26 item 3); option (a) is not part of the current scope. Q11 (the fingerprint v1 itself) stays open. Original options: (a) measurement-only spec reproducing §4 with the **proposed** fingerprint v1 (complete content), labelled, never an approval of v1; (b) wait for WP8 | architecture-related; provisional choice possible |
| A5 | Scope of the pilot: scenarios, batch strategies, savepoint strategies to compare, and the *changed* modification of scenario C (**Q6**, primary entry in 10.8.11) | the harness and the data preparation depend on it | scenarios A, B, D1–D4 are possible now; D5 only after WP2 [Existing, 10.8.3]; batch strategies A–D of 10.8.5 (C only as a recorded duration while O-32f has no mechanism); savepoint strategies S0 and S1 of 10.8.12.3 as **measurement variants**, not as a choice of Q7; for the changed class: (i) lower `FILE`, labelled synthetic; (ii) a rename with synthetic values, labelled; (iii) no changed class in the pilot; (iv) wait for real data (group C). (i) and (ii) depend on Q11: if a future fingerprint excluded the modified field, the class would measure the `unchanged` path instead. **Synthetic changes** (i, ii) serve only to test storage and fingerprint behaviour; they are **no evidence** of how Space-Track records really change. **Real changes** are only those observed between successive genuine Space-Track responses (C1, C2) | practical; investigation choice |
| A6 | When the thresholds of 10.8.9 are fixed (**Q5**) | 10.8.9 requires thresholds before the measurements that are assessed against them | (a) before the pilot: strict pre-registration; pilot results can feed the assessment; (b) after the pilot, before phase 3: the pilot results are then only orientation and not used for the decision. The thresholds can be stated as fractions of `W` while O-32f is open | methodological condition |
| A7 | Phasing and the status of WSL2 results (remaining part of **Q1**) | the pilot must not be read as a capacity result | *Under 10.8.14:* phases 1 and 2 on the disposable test container; with `tmpfs`, commit and flush costs are not measured at all (10.8.14.4); phase 3 only if the results give cause (D26 item 5). Original options: (a) accept the phasing of 10.8.12.4 (WSL2 indicative, phase 3 definitive); (b) the owner declares another environment representative (explicitly, with its limits) | methodological condition |

#### 13.1.2 Group B: decide after the pilot (and, for capacity, after phase 3)

| # | Primary question | Evidence needed | Scenarios / tests | Criteria to fix beforehand | Decision possible only then |
| --- | --- | --- | --- | --- | --- |
| B1 | **O-19 = O-32g**: SATCAT storage batch strategy and value(s) | 10.8.10 items 1–7: per-row duration per outcome and its trend in a batch, maximum transaction and commit durations, total storage time, database load, peak memory, observed gaps | scenarios A, B, C, D1–D4 (D5 after WP2) over the grid of 10.8.8; capacity values from phase 3 | 10.8.9 thresholds (A6), `W` (B2) | choice of strategy A–D of 10.8.5 and of any value |
| B2 | **O-32f**: transaction budget (maximum transaction duration): mechanism and `W` | statement, commit and Python-overshoot durations (10.8.6); PG-G9 (budget cancels at the remaining budget), PG-G11 (observed gap) | PG-G9, PG-G11; scenarios A–C for commit cost (phase 3) | the admissible maximum from 6.11.4, which depends on `D_h` (B4) and `L` (B5) | whether a budget exists (a new failure cause) and its value |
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
| A3 | under 10.8.14: WP1 (approvals of design document 17.3) | A4–A7 | — |
| A4 (Q2, Q11 provisional) | under 10.8.14: WP8 | A3, A5–A7 | Q11 final: C1, C2 |
| A5 (Q6) | A4 | A6, A7 | C1 for a realistic changed class |
| A6 (Q5) | — | A3–A5 | `W` (B2) for absolute thresholds |
| A7 (Q1) | — | A3–A6 | B9 for phase 3 |
| B4 (O-32a/b/c) | — | everything in group A and the pilot | — |
| B10 (proofs) | WP1 (approvals of 17.3) | the pilot | — |
| B7 (Q8) | pilot phase 1 | B4, B10 | C6 |
| B6 (Q7) | B7, pilot | B5 | — |
| B5 (O-32d/e, Q9) | PG-G tests; pilot contention variants | B4 | — |
| B2 (O-32f) | B4 value, B5 value, phase 3 (B9) | — | — |
| B1 (O-19 = O-32g) | A6, B2, phase 3 | B6, B8 | — |
| B8 | B1 evidence | — | — |
| B3 (O-32h, gap acceptance) | B2, B4, B5 | — | C4 for future body sizes |
| C1–C6 | real data (operator action) | everything | — |

Proposed order (updated for 10.8.14; the steps refer to 10.8.14.7):

1. **Implementation, each part under its own approval** (steps 2 and
   3, implementation approval of 17.3, not a pilot approval): WP1 with
   **B10**, then WP8 with the SATCAT adapter and importer. **B4** runs
   in parallel.
2. **Before measuring:** **A6** (thresholds), preferably before
   implementation ends; then **A1, A2, A8** (safety, storage, schema
   route; step 4) and **A3, A4, A5, A7** (basis and scope).
3. **The pilot, phases 1 and 2** (step 5).
4. **After phase 1:** **B7**, and only then **B6**.
5. **Assessment** (step 6). Only if the results give cause: **B9** and
   phase 3 (step 7). Then **B5 → B2 → B1 → B8 → B3**. Without phase 3,
   B1, B2 and B3 can be closed on capacity grounds only if the owner
   explicitly declares another environment representative (A7, B9).
6. **Group C** whenever real data becomes available, followed by a
   review of A5/Q6 and Q11.

C1, C2 and Q11 stay open until enough real data exists; synthetic
pilot data does not close them.

*Historical:* the earlier order started with **A1 → A2** for the
separate pilot environment of 10.8.13. That pilot is parked (10.8.14).

#### 13.1.5 Points no longer open as separate questions

| Point | Status |
| --- | --- |
| Q3 (per-row savepoint) | analysed (10.8.12.3); the remaining choice is Q7 (B6) |
| Q4 (wait through the source row) | answered from the code (10.8.12.1); only the proofs remain (B5) |
| Q1 (WSL2 as measuring machine) | investigated (10.8.12.4); remaining: A7 and B9 |
| O-1 (setting name), O-7 (syntax), O-25, O-29 (column and mechanism) | not separate decisions: approved together with this design |
| V2 | accepted under D4 [Approved]. Cookie name, failed-login response, lockout policy and the logout method remain unconfirmed in the documentation (design document 8, 15.2), but the approved design does not depend on them (no cookie name, success only on `whoami`, one login per run, no automatic retry, a failed logout ends nothing, unrecognised outcomes classified by decision 85); no design question remains open |
| V4 for `satcat` | confirmed by the sample (16.11) |
| "1,000 rows per commit" (O-19), "100 rows per batch" (O-32g) | withdrawn as values (10.7); neither is a proposal or a decision |

Kept deliberately open: O-19 = O-32g; O-32a … O-32f and O-32h; Q2 and
Q5–Q11; the PostgreSQL proofs; group C. No point of this subsection is
a decision of the owner.

---

## 14. Change list per file (for the implementation)

| File | Change | Kind |
| --- | --- | --- |
| `backend/app/services/ingestion_service.py` | `_lock_import_run`: `with_for_update(key_share=True)`; `_db_now`; `started_at`, `heartbeat_at` and `completed_at` from `clock_timestamp()` with monotone rules (decision 78); `create_data_source(..., account_scope_key)`; per-run `fail_stale_import_run` with scope lock, `FOR NO KEY UPDATE SKIP LOCKED`, the shared stale predicate and request recovery | WP1, WP3, WP5 |
| `backend/app/config.py` | `ingestion_stale_after_minutes` (`INGESTION_STALE_AFTER_MINUTES`, default 30) | WP1 |
| `backend/app/models/external_api.py` (new) | six models, DDL events, ORM immutability events | WP2 |
| `backend/app/models/__init__.py` | import the new module | WP2 |
| `backend/app/models/ingestion.py` | add the new functions to `DROP_FUNCTIONS_SQL` (or a separate drop list in the new module) | WP2 |
| `backend/alembic/versions/<new>_add_external_api_register.py` (new) | migration of section 11 | WP2 |
| `backend/app/ingestion/requests/*` (new) | register, gate, decision, policies, recovery; `SET LOCAL lock_timeout` in every register, recovery and unblock transaction, `RequestRegisterLockTimeout` (`55P03`), transaction budget hook if O-32f is decided (6.11.2, 6.11.3) | WP4, WP5 |
| `backend/app/ingestion/sources/launch_library_2/client.py` | register hooks, request types, new error classes (`LL2ImportRunNotRunningError`), streamed body reads with `response_body_status`, heartbeat hooks `before_attempt` / `on_body_progress`; header deadline watchdog and `header_deadline_exceeded` classification (6.11.1, O-32a … O-32c) | WP6 |
| `backend/app/ingestion/sources/launch_library_2/importer.py` | create and pass the register; request types at call sites; `commit_heartbeat` with the boundary check; `_lookup_batch` in phases A/B/C (decision 80); own-run handling without `fail_import_run` and the stored run status in `ImportReport` (decision 81); start-up checks for the PostgreSQL version and the heartbeat margin, runtime gap warning (6.10, decisions 90, 91); `throttle_status` decision logic (9.5, decision 87); new heartbeat points at safe boundaries (before data transactions, reconciliation reads and completion) and the refined start-up acceptance (6.11.3, 6.11.5, decision 93) | WP6 |
| `backend/app/ingestion/sources/launch_library_2/config.py` | `ACCOUNT_SCOPE_KEYS` | WP3 |
| `backend/app/ingestion/sources/launch_library_2/commands.py` | pass the scope key; `fail_stale_command` loop and backstop | WP3, WP5 |
| `backend/app/ingestion/sources/space_track/*` (new) | client, policy, SATCAT, importer, commands, adapter | WP7, WP8 |
| `backend/app/cli.py` | Space-Track commands; `spacetrack-auth-unblock --admin-email --reason` (one transaction, scope lock then `FOR SHARE` on the user row, decision 88); `--stale-after-minutes` removed and the docstring example updated (decision 67) | WP5, WP7, WP8 |
| `backend/tests/conftest.py` | exclude the six new tables from SQLite | WP9 |
| `backend/tests/ingestion_support.py` | seed scopes in `pg` | WP3 |
| `backend/tests/ll2_fake.py`, LL2 and ingestion tests | setup (register fake, scope key); rewritten heartbeat and stale assertions that relied on an injected application clock (section 6.7); the new tests of section 12 | WP9 |
| `docs/data-model.md`, `docs/ll2-ingestion-design.md` | describe the new tables and the LL2 registration | WP9 |

Configuration: `INGESTION_STALE_AFTER_MINUTES` (decision 67) and the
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
