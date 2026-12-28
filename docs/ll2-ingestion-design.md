# Launch Library 2 ingestion: design (phase 3.4.3)

Status: **design, not implemented**. Implementation starts only after
explicit approval. The implemented foundation this design builds on is
described in [data-model.md](data-model.md) ("Ingestion foundation").

API contract source: the official OpenAPI 3.0.3 schema of LL2 2.3.0
(`https://ll.thespacedevs.com/2.3.0/schema/`), the LL2 FAQ and the
getting-started tutorial of The Space Devs. Field names below are quoted
from that schema. Anything marked *assumption* is not documented there.

## 1. Decisions

| Topic | Decision |
| --- | --- |
| Architecture | Existing ingestion foundation only: `ExternalDataSource`, `ImportRun`, `ExternalRecord`, `ExternalRecordPayload`, `ExternalRecordObservation`. No new tables, columns or migrations. |
| Data sources | `launch_library_2` (production, `https://ll.thespacedevs.com`) and `launch_library_2_dev` (`https://lldev.thespacedevs.com`, development and testing only, refused when `ENVIRONMENT=production`). |
| Entity types | `launch` and `payload_flight` only. |
| Domain effects | None: no satellites, memberships, generations or orbital assignments are created; nothing is identified automatically. |
| Entry point | CLI (`python -m app.cli ...`). No HTTP endpoints, no frontend, no scheduler, no worker leases, no Space-Track. |
| HTTP client | `httpx` becomes a runtime dependency (`requirements.txt`, same pinned version as in dev). |
| Credentials | Optional API key in `LL2_API_KEY` (environment only), sent as `Authorization: Token <key>`. Never in the database, logs or frontend. |
| Scope | `net >= 2019-01-01`, optional configurable end date, `include_suborbital=false` by default (configurable). |
| Dedup | Option B: raw storage plus equivalence with the current payload, using a versioned fingerprint (section 5). |
| Reconciliation | Weekly (operator procedure, no scheduler) and manual. |

## 2. Architecture and data flow

```mermaid
flowchart LR
    CLI["CLI ll2-import"] --> IMP["importer"]
    IMP --> WIN["window planner"]
    IMP --> CL["LL2 client (httpx)"]
    CL -->|"GET /2.3.0/launches/"| LL2[("LL2 API")]
    IMP --> PAR["parser + fingerprint"]
    IMP -->|"register_payload / register_failed_record"| SVC["ingestion services"]
    SVC --> DB[("external_records / payloads / observations / import_runs")]
```

Per launch in a response, in one savepoint and with **one shared `now`**:

1. `register_payload(launch)`: `external_id` = launch `id` (UUID, lower
   case), the complete launch object as content,
   `source_updated_at` = `last_updated` (or null, see 6.4).
2. For every entry of `rocket.payloads[]`: `register_payload(payload_flight)`:
   `external_id` = `str(id)`, `subject_external_id` = launch `id`, the
   complete payload-flight object as content, `source_updated_at` =
   **null** (a payload flight has no `last_updated` of its own),
   `source_effective_at` = null. `retrieved_at` (set by the service)
   records when it was observed.

The launch content contains `rocket.payloads[]` in full, so every stored
launch version records exactly which payload flights LL2 listed. The
payload-flight observation is linked to that launch observation by
`(import_run, subject_external_id, retrieved_at)`.

Transactions are owned by the importer: one commit per completed window
(at most 100 launches), a savepoint per launch, services only flush.

### Layers

| Layer | What | Where |
| --- | --- | --- |
| Original source content | The complete launch / payload-flight object as received; no field removed. Stored as canonical JSON (key order and whitespace of the bytes are not kept; all fields and values are). | `external_record_payloads.payload` |
| Normalisation for parsing | Typed, tolerant views (launch, status, mission, rocket configuration, pad, provider, payload flight, payload) derived when reading. | `parser.py`, not stored |
| Fingerprint for dedup | SHA-256 over a versioned projection of the content. | Computed on comparison, never stored; the version is recorded in `ImportRun.parameters` |

`payload_hash` keeps its meaning: the SHA-256 of the stored content.

## 3. Pagination: time windows

### 3.1 Principle

LL2 paginates with `limit`/`offset` (`next` is an offset URL). The
allowed `ordering` fields and the default order are not documented, so
the design depends on neither. It uses the documented filters
`last_updated__gte` / `last_updated__lte` and the envelope fields
`count` and `next`.

A window `[lo, hi]` (inclusive, whole seconds, `hi` always in the past)
is requested as
`GET /2.3.0/launches/?mode=detailed&limit=<page_size>&last_updated__gte=lo&last_updated__lte=hi`
plus the scope filters (`net__gte`, optional `net__lte`,
`include_suborbital`).

* `next` is null: the window fits in one response and is processed.
* `next` is not null: the window is too large. Its results are not
  registered; it is split into `k = max(2, ceil(count / (0.8 *
  page_size)))` equal sub-windows, which are processed recursively.
* Windows and sub-windows are processed **in ascending time order**
  (depth-first).
* Adjacent windows share their boundary second; a record seen twice in
  one run is a `duplicate` and is not counted twice.
* A request budget per run (`LL2_MAX_REQUESTS_PER_RUN`) stops a runaway
  split: the run fails (`source_error`) and the checkpoint stays.

**Guarantee (best effort).** A window answered in one response without
`next` cannot lose records by shifting offsets between pages. It does
**not** prove a transactionally consistent snapshot of LL2 (for example
if LL2 caches responses or a change is not yet visible). Missed or later
changed records are found by the overlap of the next incremental run and
by reconciliation (section 4), which is therefore required, not
optional.

### 3.2 Windows that cannot be split (identical timestamps)

A one-second window that still has more than `page_size` records is
paged with the validated `next` URL (section 7) and checked for
stability:

* Because `hi` is in the past, the set of a window can only shrink (a
  changed record gets a later `last_updated` and leaves it; see
  assumption A3).
* A pass is accepted only if `count` at the start and at the end of the
  pass is equal **and** the number of distinct ids seen in the pass
  equals that `count`.
* Otherwise another pass is made, up to `LL2_TIE_WINDOW_MAX_PASSES`
  (default 3). If no pass is accepted, the window is reported as
  **incomplete**: everything seen is stored, the run ends
  `completed_with_warnings` and the checkpoint does not move.

### 3.3 Completeness check per run

Records without `last_updated` (or with an unexpected value) can never
match a `last_updated` window. At the end of each run:

* `C_window` = `count` of the top-level window `[window_from, window_to]`;
* `C_scope` = `count` of the scope without `last_updated` filter;
* `C_after` = `count` of the scope with `last_updated__gte = window_to + 1 s`.

For an initial import or reconciliation (window from the floor), if
`C_scope - C_after > C_window` (repeated once, because the counts are not
taken at the same instant), there are scope records outside every
window. The run cannot establish completeness: warning
`completeness_unverified`, status `completed_with_warnings`.
Reconciliation then also lists the scope without `last_updated` filter
(best effort, multi-pass as in 3.2) to find those records. For an
incremental run the check is the end-of-run recount of its window
(`count_end <= distinct ids seen`); a violation is the same warning.

### 3.4 Window boundaries

* `window_to = run start - LL2_COMMIT_LAG` (default 5 minutes), fixed
  when the run is created and stored in its parameters.
* Initial import and reconciliation: `window_from = 1970-01-01T00:00:00Z`.
* Incremental import: `window_from = checkpoint - LL2_OVERLAP` (default
  15 minutes).
* Clock check: if our clock and the HTTP `Date` of the first LL2
  response differ by more than `LL2_MAX_CLOCK_SKEW` (default 5 minutes),
  the run fails (`configuration`).

## 4. The three scenarios

| | Initial import | Incremental import | Reconciliation |
| --- | --- | --- | --- |
| `parameters.kind` | `initial` | `incremental` | `reconciliation` |
| Window | `[1970-01-01, window_to]` | `[checkpoint - overlap, window_to]`; refused without checkpoint | `[1970-01-01, window_to]` |
| Scope filters | configured scope | **identical** scope | configured scope |
| Trigger type | `manual` | `manual` | `manual` (weekly by procedure) |
| Moves checkpoint | yes, to `window_to`, only when `completed` | yes, to `window_to`, only when `completed` | **never** |
| Extra | completeness check | recount check | completeness check, missing-id lookup, payload-flight comparison |

### 4.1 Reconciliation findings

All findings are **source observations, not proof of deletion**.
Nothing historical is deleted and no identification or subject is
corrected automatically.

1. **Listing.** The full scope is collected as in section 3. Every
   launch is registered normally (mostly `unchanged`).
2. **Missing launches.** Launch records of this source whose current
   content is in scope (by its stored `net`) but which were not seen in
   this run's listing are looked up by id.
3. **Id lookup without scope filters.** The id lookup uses
   `GET /2.3.0/launches/?id=<uuid,...>&mode=detailed&limit=<n>` with
   **only** `id`, `mode` and `limit`: no `net__*`, no
   `include_suborbital`, no `last_updated__*`, and never the
   `upcoming/` or `previous/` endpoints (which filter by time). Batches
   of at most 50 ids. Because the default value of `include_suborbital`
   and any other implicit default filtering are not documented, every id
   that the batch does not return is confirmed with the detail endpoint
   `GET /2.3.0/launches/{id}/`, which has no filters. The classification
   therefore does not depend on undocumented defaults.
4. **Classification:**

   | Finding | Rule | Effect |
   | --- | --- | --- |
   | `not_found_at_source` | detail endpoint answers 404 | reported; record and history unchanged; visible later through `last_seen_at` |
   | `out_of_scope` | returned, and its new `net` is outside the scope or it was excluded by the listing filter (e.g. suborbital) | new content registered; reported |
   | `missed_by_listing` | returned, in scope by `net`, yet not in the listing | new content registered; warning (`completed_with_warnings`) |
   | lookup error | other HTTP / parse failure | failed record; warning |

5. **Payload flights no longer listed.** For every launch, the
   payload-flight records with `subject_external_id` = launch id are
   compared with the ids in the current launch content's
   `rocket.payloads[]`. Records not listed any more are reported as
   `payload_flight_not_listed`. They keep their subject and history.

`not_found_at_source`, `out_of_scope` and `payload_flight_not_listed`
are informational: they are reported in the run log and the CLI output
and do not make the run a warning run. Reconciliation never moves the
checkpoint, so its status does not affect incremental imports.

## 5. Fingerprint (option B)

### 5.1 Rule

`register_payload` gets an opt-in, adapter-declared fingerprint
(`SourceAdapterSpec.fingerprint`, `fingerprint_version`). Adapters
without one behave exactly as today.

1. The current observation of the record is determined first, with the
   existing ordering (`source_updated_at DESC NULLS LAST`, regular before
   historical runs, `retrieved_at DESC`, `id DESC`).
2. If the new content's `payload_hash` equals that of an existing payload
   of the record: that payload is reused (unchanged behaviour).
3. Else, if the record has a current payload and
   `fingerprint_v(new) == fingerprint_v(current payload content)`: the
   **current payload is reused**. The observation points to it and the
   outcome is `unchanged`.
4. Else the new content is stored in full as a new payload.

Both fingerprints are computed from content at comparison time with the
same version, so no fingerprint is stored and no immutable row is ever
updated. Comparison is **only** with the current payload; an equivalent
older, non-current version is not searched for (a new payload is stored
instead).

Accepted consequence: aggregate values of an equivalent re-fetch are not
kept separately. Every substantively different source version is kept in
full.

### 5.2 Projection v1 (for review before implementation)

The projection is a deep copy of the content with the keys below
removed. Everything else, including fields unknown today, is part of the
fingerprint, so **unknown or new fields count as a change**.

**A. Removed at nesting depth >= 1** (inside any nested object or array
element, never at the top level of the stored object). These are
counters and time-dependent values that LL2 computes for *related*
objects (agencies, pads, locations, configurations, boosters,
spacecraft, astronauts, celestial bodies, landing locations, nested
launches):

| Keys | Occurs in (schema) |
| --- | --- |
| `total_launch_count`, `consecutive_successful_launches`, `successful_launches`, `failed_launches`, `pending_launches` | `AgencyDetailed`, `Pad`, `Location`, `LauncherConfigDetailed`, `LauncherConfigFamilyDetailed`, `SpacecraftConfigDetailed`, `SpacecraftConfigFamilyDetailed`, `CelestialBodyDetailed` |
| `consecutive_successful_landings`, `successful_landings`, `failed_landings`, `attempted_landings` | idem, `LauncherNormal`, `LandingLocation` |
| `successful_landings_spacecraft`, `failed_landings_spacecraft`, `attempted_landings_spacecraft`, `successful_landings_payload`, `failed_landings_payload`, `attempted_landings_payload` | `AgencyDetailed` |
| `total_landing_count` | `Location`, `LocationSerializerNoCelestialBody` |
| `total_attempted_launches`, `total_attempted_landings` | `CelestialBodyDetailed` |
| `fastest_turnaround` | `Pad`, `LauncherConfigDetailed`, `LauncherNormal`, `SpacecraftDetailed`, `SpacecraftNormal`, `SpacecraftConfigDetailed` |
| `orbital_launch_attempt_count`, `location_launch_attempt_count`, `pad_launch_attempt_count`, `agency_launch_attempt_count` and the four `*_year` variants | `Pad` (`orbital_launch_attempt_count`), nested `LaunchNormal` |
| `flights`, `last_launch_date` | `LauncherNormal` (booster) |
| `flights_count`, `mission_ends_count`, `in_space`, `time_in_space`, `time_docked` | `SpacecraftDetailed`, `SpacecraftNormal` |
| `age`, `in_space`, `time_in_space`, `eva_time`, `last_flight` | `AstronautDetailed` |
| `duration` | `SpacecraftFlightDetailedSerializerNoLaunch` (grows while a flight is under way) |

**B. Removed at the top level of a launch object:**

| Key | Reason |
| --- | --- |
| `pad_turnaround` | computed from other launches on the same pad |

**C. Decision needed: top-level ordinal counters of the launch itself**
`orbital_launch_attempt_count`, `location_launch_attempt_count`,
`pad_launch_attempt_count`, `agency_launch_attempt_count` and their
`*_year` variants. They describe this launch, but for upcoming launches
LL2 derives them from other launches, so they can change when another
launch happens without `last_updated` changing (assumption). Proposal:
**exclude** them in v1. If kept, such changes produce new versions.

**Kept on purpose:** all launch-own fields (`last_updated`, `status`,
`net`, `net_precision`, `window_start`, `window_end`, `probability`,
`weather_concerns`, `failreason`, `webcast_live`, `updates`, `timeline`,
`mission`, URLs, images), all identity and descriptive fields of related
objects (ids, names, types, status of boosters, spacecraft and
astronauts), `turn_around_time`, `launcher_flight_number`,
`previous_flight_date`, `mission_end`, and the agency `launchers` /
`spacecraft` text fields. `last_updated` stays in the fingerprint, so a
source-declared change is always a new version.

The same projection function applies to payload-flight content (rule A
applies inside `payload`, `landing`, `docking_events`; rule B and C do
not apply).

Known limitation: rule A removes by key name. A future LL2 field with one
of these names in another object would be ignored by the fingerprint (it
is still stored). This is reviewed whenever a new projection version is
made.

### 5.3 Version rules

* Every projection has an explicit integer version; v1 is the table
  above.
* A version is **frozen** once used in any run: its key sets and
  algorithm never change. A change is a new version (v2, ...); old
  versions stay in the code.
* A golden test pins each version: fixed fixture content maps to a fixed
  fingerprint, so any accidental change fails the test.
* The adapter declares its active version; each run records the version
  it used in `parameters.fingerprint_version`. A retry copies the
  parameters and therefore uses the same version, even if the default
  has moved on.

## 6. Checkpoint and error handling

### 6.1 Checkpoint

* `checkpoint(scope)` = the largest `parameters.window_to` of runs of the
  data source with status **`completed`**, `parameters.kind` in
  {`initial`, `incremental`} and exactly the same `parameters.scope`.
* `completed_with_warnings`, `failed`, `running`, `pending` and every
  `reconciliation` run never count.
* There is no mutable checkpoint state: it is derived from finished,
  immutable runs, so a partly failed run can never move it.
* An incremental run is created with `window_from = checkpoint -
  overlap`. The checkpoint only grows, so completed windows always
  connect.
* A different scope has its own checkpoint and needs its own initial
  import.

### 6.2 Run identity, retry and concurrency

* `run_key` = `ll2:<kind>:<scope hash>:<window_to ISO>`.
  `create_import_run` refuses an existing `run_key` (conflict). A failed
  run is continued only with `retry_import_run`, which creates attempt
  n+1 with the **same `run_key` and identical parameters** (same window,
  scope, page size and fingerprint version) and `retry_of_import_run_id`
  pointing to the failed attempt. The uniqueness of
  `(source, run_key, attempt)` and of `retry_of_import_run_id` prevents a
  conflicting second run or a second retry of the same attempt.
* Retries keep the original history: the failed attempt, its error and
  its observations stay unchanged; the retry adds new observations
  (mostly `unchanged`).
* A late retry is safe: its `window_to` is in the past, and everything
  changed since then falls into the next incremental window.
* **At most one active import run per data source.** Before creating,
  starting or retrying a run, the importer locks the `external_data_sources`
  row (`SELECT ... FOR UPDATE`, refreshed) and refuses when a `pending`
  or `running` run of that source exists. Runs are created and started
  in the same transaction, so a committed `pending` run does not occur.
  A crashed run blocks new runs until `ingestion fail-stale` marks it
  `failed` (`interrupted`).

### 6.3 Failure classes

| Class | Examples | Effect |
| --- | --- | --- |
| Run-level | LL2 unreachable after retries (`network`), 401/403 (`authentication`), rate-limit wait above the maximum (`rate_limit`), broken envelope or invalid JSON (`parse_error`), clock skew (`configuration`), request budget exceeded (`source_error`) | current window rolled back, `fail_import_run` in a new transaction, earlier committed windows stay, checkpoint unchanged; continue with retry |
| Record-level | launch without `id`, payload flight without `id`, payload flight whose launch conflicts with its stored subject, unparseable object | savepoint rolled back, `register_failed_record`, run continues, ends `completed_with_warnings` |
| Warning without failed record | launch without `last_updated` (6.4), incomplete tie window, completeness unverified, `missed_by_listing` | stored normally, run ends `completed_with_warnings` |

A launch without payloads (`rocket` null or `rocket.payloads` empty)
and a launch with null `mission` or `pad` are normal: stored, no
warning. Missing information stays missing.

### 6.4 Launch without `last_updated`

* Stored with its complete content; `source_updated_at` is null.
* Warning `missing_last_updated` with the launch id.
* The run cannot be fully successful: the record is outside every
  `last_updated` window, so window completeness cannot be established.
  Status `completed_with_warnings`; the checkpoint does not move.

### 6.5 Warning summary format

A warning run's `error_summary` uses a fixed, parseable, redacted format:

```
ll2-warnings v1; total=<n>; categories=missing_last_updated:1,subject_conflict:1
- launch <uuid> missing_last_updated
- payload_flight <id> subject_conflict launch=<uuid>
... and <m> more
```

At most 20 items are listed; the total and all category counts are
always included. Every warning is also logged as a structured line
(run id, entity type, external id, category). Category codes:
`missing_last_updated`, `missing_id`, `subject_conflict`, `parse_error`,
`window_incomplete`, `completeness_unverified`, `missed_by_listing`,
`lookup_error`.

### 6.6 Structurally failing records and the stuck checkpoint

* The import keeps running: every incremental run processes the window
  from the unchanged checkpoint again (idempotent), so new data keeps
  arriving. Only the window grows; at worst it costs as much as a
  reconciliation.
* `ll2-import status` always shows: the checkpoint and its **age**, the
  latest runs per `run_key` (latest attempt), their status, error
  category and counters, and the categories and external ids from the
  latest warning summaries.
* After `LL2_CHECKPOINT_STUCK_THRESHOLD` (default **3**) consecutive
  logical runs (latest attempt per `run_key`, kinds `initial` /
  `incremental`, same scope) ending `completed_with_warnings`, it
  reports "checkpoint stuck since <time>" and exits with a non-zero
  code. Failed runs are listed separately.
* Resolution: a code fix (new adapter version) lets the next run end
  `completed`, which moves the checkpoint at once. A source anomaly that
  is not a code error (for example a payload flight moved to another
  launch) stays blocking until an operator decision; recording and
  acknowledging such failures is M-2 (failed-record table), which is not
  part of this phase.

## 7. Client and security

* `httpx.Client`, injected (tests use `httpx.MockTransport`). Timeouts:
  connect 10 s; read, write and pool 30 s (write and pool follow the
  read timeout). Redirects disabled. User-Agent
  `ConstellationMonitor/<version>` without personal data.
* Retries for GET only: network errors and 502/503/504 up to 3 attempts
  with exponential backoff and jitter; 500 once; no retry on 400
  (`configuration`), 401/403 (`authentication`), 404 (`source_error`).
* 429: use `Retry-After` when present (not documented); otherwise read
  `/2.3.0/api-throttle/` (`next_use_secs`; per the FAQ it does not count
  against the limit). Wait up to `LL2_MAX_RATE_LIMIT_WAIT_SECONDS` while
  sending heartbeats; beyond that the run fails with `rate_limit`.
* `next` validation (tie windows only): scheme `https`; host equal to the
  configured host after normalisation (lower case, IDNA, no trailing
  dot); no userinfo; no other port; same path; query parameters only the
  original ones plus `limit`/`offset`. The `Authorization` header is only
  sent to the configured host.
* Base URL: `LL2_BASE_URL` must be the allowed host of the data source
  key (`ll.thespacedevs.com` for `launch_library_2`,
  `lldev.thespacedevs.com` for `launch_library_2_dev`).
* Response models validate only the fields relied on (`extra="ignore"`);
  the stored content is the received object, not a model dump.
* Logging through `get_ingestion_logger()`: method, path, status,
  duration, result count. Never headers. `error_summary` goes through
  `redact_sensitive_text`.

### Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `LL2_API_KEY` | unset | optional API key (environment only) |
| `LL2_BASE_URL` | host of the data source | allow-listed |
| `LL2_PAGE_SIZE` | 100 | at most 100 |
| `LL2_CONNECT_TIMEOUT_SECONDS` / `LL2_READ_TIMEOUT_SECONDS` | 10 / 30 | write and pool follow the read timeout |
| `LL2_HTTP_DEADLINE_SECONDS` | 190 | total deadline per HTTP attempt, from DNS to the end of the body (WP6b.3) |
| `LL2_COMMIT_LAG_MINUTES` | 5 | `window_to` margin |
| `LL2_OVERLAP_MINUTES` | 15 | incremental overlap |
| `LL2_MAX_CLOCK_SKEW_MINUTES` | 5 | clock check |
| `LL2_MAX_RATE_LIMIT_WAIT_SECONDS` | 3600 | longest single wait |
| `LL2_MAX_REQUESTS_PER_RUN` | 200 | request budget |
| `LL2_TIE_WINDOW_MAX_PASSES` | 3 | stability passes |
| `LL2_CHECKPOINT_STUCK_THRESHOLD` | 3 | stuck warning |

Non-secret import settings (scope) are the data source's typed
`configuration`; per-run values are the typed `parameters` (`kind`,
`scope`, `window_from`, `window_to`, `page_size`, `fingerprint_version`,
`adapter_version`). Both models use `extra="forbid"`.

## 8. Files

| File | Change |
| --- | --- |
| `backend/requirements.txt` | add `httpx` |
| `backend/app/ingestion/registry.py` | optional `fingerprint`, `fingerprint_version` on `SourceAdapterSpec` |
| `backend/app/services/ingestion_service.py` | opt-in reuse of the current payload on equal fingerprint (5.1) |
| `backend/app/ingestion/sources/__init__.py` | adapter registration |
| `backend/app/ingestion/sources/launch_library_2/__init__.py` | adapter specs for both data sources |
| `.../launch_library_2/config.py` | environment settings, host allow-list |
| `.../launch_library_2/schemas.py` | tolerant response models; typed configuration and parameters |
| `.../launch_library_2/client.py` | HTTP client, retries, 429, `next` validation |
| `.../launch_library_2/parser.py` | splitting into launch and payload flights, views |
| `.../launch_library_2/fingerprint.py` | frozen projection versions and fingerprint |
| `.../launch_library_2/windows.py` | window planner, tie-window stability (no I/O) |
| `.../launch_library_2/importer.py` | the three scenarios, transactions, checkpoint, warnings, reconciliation findings |
| `backend/app/cli.py` | `ll2-register-source`, `ll2-import initial|incremental|reconcile|retry|status`, `ingestion fail-stale` |
| `backend/tests/fixtures/ll2/*.json`, `backend/tests/test_ll2_*.py` | tests (hand-made fixtures following the schema, `httpx.MockTransport`, PostgreSQL only through `ingestion_support.pg`) |
| `docs/data-model.md`, `.env.example` | documentation once implemented |

## 9. Implementation order

1. `httpx` runtime dependency; `config.py`, `schemas.py` with unit tests.
2. Generic fingerprint opt-in in registry and service; PostgreSQL tests
   (equivalent content reuses the current payload, a real change stores a
   new one, comparison only with the current payload, no fingerprint =
   unchanged behaviour, existing concurrency tests stay green).
3. `fingerprint.py` with projection v1 after approval of section 5.2,
   golden tests.
4. `parser.py` with fixture tests (nothing removed from stored content,
   payload flights with null `source_updated_at`).
5. `client.py` with `MockTransport` tests (retries, 429, `next`
   validation, redaction, no redirects).
6. `windows.py`: splitting, ascending order, boundaries, tie-window
   stability and incomplete windows, against a simulated LL2 that changes
   between requests.
7. `importer.py` initial import: completeness check, transactions,
   counters, one active run per source.
8. Incremental import: checkpoint rules, overlap, partial failure plus
   retry with identical parameters.
9. Reconciliation: id lookup without scope filters plus detail
   confirmation, the four findings, no checkpoint effect.
10. CLI including `status` and the stuck warning.
11. Documentation; full backend suite on an isolated test database;
    with explicit approval, a manual trial import on
    `launch_library_2_dev`.

## 10. Assumptions and risks

### Assumptions about `last_updated` and the API

* **A1** LL2 sets `last_updated` to its current server time whenever the
  launch record itself changes.
* **A2** `last_updated` of a launch never decreases.
* **A3** LL2 does not set `last_updated` to a past value (no
  back-dating); otherwise a record can enter a past window and is only
  found by reconciliation.
* **A4** `last_updated__gte` / `__lte` are inclusive, compare in UTC and
  accept ISO-8601 with whole seconds and `Z`.
* **A5** Changes to related objects (payload flights, agencies, pads)
  may **not** change the launch's `last_updated`; reconciliation finds
  them (up to one week late).
* **A6** Visibility delay (commit or cache) at LL2 is at most
  `LL2_COMMIT_LAG` plus `LL2_OVERLAP`.
* **A7** `count` is the total number of records matching the filters.
* **A8** The `id` filter selects by launch UUID and is combined (AND)
  with other filters; therefore the id lookup sends no other filters
  and every miss is confirmed through the detail endpoint.

### Risks

* Completeness is best effort (section 3.1); reconciliation is the
  safety net and must be run weekly by procedure (no scheduler yet).
* Structural source anomalies keep the checkpoint stuck until an
  operator decision; M-2 is needed for acknowledgement.
* Option B does not keep aggregate values of equivalent re-fetches.
* Projection rule A removes by key name (section 5.2, limitation).
* Payload-flight content is stored both inside the launch content and
  as its own record (limited extra storage).
* Without an API key (15 requests per hour) an initial import or a
  reconciliation takes a few hours.
* Large groups of identical timestamps can end as incomplete windows:
  safe (checkpoint stays) but delaying.
* LL2's terms of use for storing data have not been reviewed.

### Open risk: payload-flight extraction not validated on real LL2 data

Status after the implementation and the manual trial (December 2026).

**Established findings**

* Payload-flight extraction (splitting `rocket.payloads[]` into
  `payload_flight` records linked by `subject_external_id`, including
  missing ids and subject conflicts) is tested with hand-made fixtures
  that follow the 2.3.0 schema (`backend/tests/fixtures/ll2/`) and with
  the simulated LL2 in the automated tests.
* In the trial on the development API (`lldev.thespacedevs.com`), none
  of the 19 launches examined contained payload flights: the 7 launches
  of `launch_library_2_dev` (NET 2026-12-21 to 2026-12-23) and the 12
  launches of `launch_library_2_dev_historical` (NET 2026-11-01 to
  2026-11-14) all had `rocket.payloads` as an empty list.
* One read-only check against the production API
  (`GET /2.3.0/launches/f3f201cd-0ff9-4ff7-9aaa-1d22c399c75a/?mode=detailed`)
  also returned an empty `rocket.payloads` list for that launch. The
  record was identical to the development copy (same `last_updated`).
* That production check confirms that the parser processes a real
  detailed launch response correctly (identity, `last_updated`, views,
  fingerprint v1, no issues). It does **not** validate the extraction of
  payload flights that are actually present, because there were none.

**Not established**

* It has not been shown that LL2 provides no payload flights in
  general: the checks cover 19 launches on the development API and one
  launch on the production API.
* The parser and the data model have not yet been validated against a
  real launch whose `rocket.payloads` is filled (real field shapes,
  nullability and identity of payload flights).

**Hypothesis (unverified)**

* Payload-flight data may be available for only part of the launches
  in LL2. This would explain the empty lists observed, but it has not
  been verified and must not be treated as a fact.

**Possible future validation step**

* A targeted read-only check against the production API for a launch
  with a reliable UUID whose payload flights are expected to be filled,
  and comparison of the response with the parser, the views and the
  payload-flight mapping in section 2. Until then, payload-flight
  records from real data should be reviewed before anything is derived
  from them.

## 11. Compliance with project rules

| Rule | How |
| --- | --- |
| INTEGER keys, `Source` unchanged, no new tables or migrations | no schema change |
| One ingestion architecture | only the existing models and services |
| External data separate from own conclusions; no automatic identification, membership, generation or assignment | only `launch` and `payload_flight` records; reconciliation findings are reports |
| No DELETE, no HTTP endpoints, no frontend | CLI only; nothing is deleted |
| No credentials in the database; external calls only from the backend | key in environment; typed models refuse credential fields |
| Services flush, the caller owns the transaction | importer commits per window |
| Existing behaviour unchanged | fingerprint is opt-in per adapter |
| Tests never use the development database or the real API | isolated test database helper; `httpx.MockTransport` |
| No source fields removed without decision | content stored in full; the projection only affects the fingerprint |
