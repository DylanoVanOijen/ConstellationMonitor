# Data model

This document describes the core data model of Constellation Monitor:
what each entity means, how they relate, and which rules keep them
consistent. The SQLAlchemy models in `backend/app/models/` and the
Alembic migrations in `backend/alembic/versions/` are the source of
truth; this page explains the intent behind them.

## Core concepts

| Concept | Table | Meaning |
| --- | --- | --- |
| **Constellation** | `constellations` | The overarching system, for example a navigation or broadband constellation. |
| **ArchitectureVersion** | `architecture_versions` | A snapshot of the constellation's **orbital configuration**: which orbital shells and planes exist, and when that design applies. |
| **OrbitalShell** | `orbital_shells` | A group of orbits with shared altitude and inclination within one architecture version. |
| **OrbitalPlane** | `orbital_planes` | A single orbital plane within a shell. |
| **SatelliteGeneration** | `satellite_generations` | A **technical spacecraft generation or series** of one constellation, for example a production block. It describes the spacecraft, not the orbits. |
| **Satellite** | `satellites` | An individual spacecraft (or other tracked object), identified by its NORAD catalog ID when available. |
| **SatelliteAssignment** | `satellite_assignments` | The actual or historical **placement** of a satellite in the constellation architecture: a shell (and optionally a plane) for a time period. |
| **SatelliteConstellationMembership** | `satellite_constellation_memberships` | That a satellite belongs to a constellation during a time period, independent of its orbital placement. |
| **Source** | `sources` | Where a piece of data came from. |

## Two independent branches

Orbital design and spacecraft generations are **independent
dimensions** of a constellation:

```
Constellation
├── ArchitectureVersion          (orbital design)
│   └── OrbitalShell
│       └── OrbitalPlane
└── SatelliteGeneration          (spacecraft series)
    └── Satellite
```

Neither branch is the parent of the other, and there is no foreign key
between `satellite_generations` and `architecture_versions`. Any
combination is possible:

1. A new generation replaces older satellites in **the same**
   architecture version (same orbits, new spacecraft).
2. A new generation arrives together with an expansion, which is
   modelled as a **new** architecture version.
3. An **existing** generation is deployed into a new architecture
   version.

The two branches meet only through `SatelliteAssignment`: a satellite
(with its generation) is placed in a shell and plane of some
architecture version for a period of time. A satellite keeps its
generation when its assignments move between architecture versions.

## ER diagram

```mermaid
erDiagram
    CONSTELLATION ||--o{ ARCHITECTURE_VERSION : "has orbital designs"
    ARCHITECTURE_VERSION ||--o{ ORBITAL_SHELL : contains
    ORBITAL_SHELL ||--o{ ORBITAL_PLANE : contains

    CONSTELLATION ||--o{ SATELLITE_GENERATION : "has spacecraft series"
    SATELLITE_GENERATION |o--o{ SATELLITE : "built as"

    SATELLITE ||--o{ SATELLITE_ASSIGNMENT : "placed by"
    ORBITAL_SHELL ||--o{ SATELLITE_ASSIGNMENT : "in shell"
    ORBITAL_PLANE |o--o{ SATELLITE_ASSIGNMENT : "in plane (optional)"

    SATELLITE ||--o{ SATELLITE_CONSTELLATION_MEMBERSHIP : "member via"
    CONSTELLATION ||--o{ SATELLITE_CONSTELLATION_MEMBERSHIP : "has members"

    SOURCE |o--o{ SATELLITE_GENERATION : documents
    SOURCE |o--o{ SATELLITE_ASSIGNMENT : documents
    SOURCE |o--o{ SATELLITE_CONSTELLATION_MEMBERSHIP : documents

    CONSTELLATION {
        int id PK
        string name
        string slug UK
    }
    ARCHITECTURE_VERSION {
        int id PK
        int constellation_id FK
        string name
        string status
        timestamptz valid_from
        timestamptz valid_until
    }
    ORBITAL_SHELL {
        int id PK
        int architecture_version_id FK
        string name
    }
    ORBITAL_PLANE {
        int id PK
        int shell_id FK
        int plane_number
    }
    SATELLITE_GENERATION {
        int id PK
        int constellation_id FK
        string name
        string designation
        string manufacturer
        date valid_from
        date valid_until
        int source_id FK
    }
    SATELLITE {
        int id PK
        int norad_catalog_id UK
        string name
        int generation_id FK "nullable"
    }
    SATELLITE_ASSIGNMENT {
        int id PK
        int satellite_id FK
        int shell_id FK
        int plane_id FK "nullable"
        timestamptz valid_from
        timestamptz valid_until
    }
    SATELLITE_CONSTELLATION_MEMBERSHIP {
        int id PK
        int satellite_id FK
        int constellation_id FK
        timestamptz valid_from
        timestamptz valid_until
    }
    SOURCE {
        int id PK
        string name
    }
```

## Satellite generations

### Table `satellite_generations`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `INTEGER` PK | Same key type as the other tables (see below). |
| `constellation_id` | FK → `constellations.id`, NOT NULL | `ON DELETE RESTRICT`. Cannot be changed after creation. |
| `name` | `VARCHAR(150)`, NOT NULL | Trimmed and not blank (`ck_satellite_generations_name_not_blank_and_trimmed`). |
| `designation` | `VARCHAR(100)` | Optional short code. |
| `manufacturer` | `VARCHAR(200)` | Optional. |
| `description` | `TEXT` | Optional. |
| `valid_from` | `DATE` | Optional. |
| `valid_until` | `DATE` | Optional; never earlier than `valid_from` when both are set (`ck_satellite_generations_valid_period`). Equal dates are allowed. |
| `source_id` | FK → `sources.id` | Optional, `ON DELETE RESTRICT`. |
| `created_at` | `TIMESTAMPTZ`, NOT NULL | Defaults to `now()`. |

`(constellation_id, name)` is unique
(`uq_satellite_generations_constellation_id_name`): two constellations
may use the same generation name.

### Column `satellites.generation_id`

Nullable FK to `satellite_generations.id`, with index
`ix_satellites_generation_id` and `ON DELETE RESTRICT`.

- `NULL` means "generation unknown or not recorded". It is the value for
  all satellites that existed before this feature.
- Generations are **never inferred** from satellite names or NORAD IDs,
  and seed data never assigns them. They are set explicitly.

### Constellation consistency rule

`Satellite` has no `constellation_id` column. A satellite's
constellation is **derived** from:

- `satellite_constellation_memberships.constellation_id`, and
- `satellite_assignments → orbital_shells → architecture_versions.constellation_id`.

How these links are created today:

- **Memberships have no API endpoints.** They are only written directly
  in the database (for example by scripts or imports).
- **Assignments** are registered through `POST
  /api/satellites/{satellite_id}/assignments`, or directly in the
  database.
- **Satellites** themselves are not created through the API either; the
  API only reads them and changes their generation.

When a satellite's `generation_id` is set through `PATCH
/api/satellites/{id}`, the generation's constellation must be one of the
constellations the satellite is linked to through either path (current
or historical links). The API enforces this rule (422 on a mismatch);
the database does not.

Known limitations:

- A satellite **without any membership or assignment** has no derivable
  constellation, so any existing generation is accepted.
- The check runs only when the **generation** is set. Adding a
  membership (directly in the database) or an assignment (through the
  API or the database) afterwards does not re-check an existing
  generation. Adding that check would change the semantics of
  assignment registration, so it was left out deliberately.
- Writes made directly in the database bypass the API check entirely.
- A satellite that changed constellation is accepted with a generation
  of **any** constellation it was ever linked to.

### Deletion

The API has no DELETE endpoints, by design (enforced by
`test_no_delete_endpoints_exist`, and CORS does not allow `DELETE`).
Satellite generations follow that convention.

Outside the API, a generation that satellites still reference cannot be
deleted:

- **SQL / SQLAlchemy Core** (`DELETE FROM satellite_generations ...`):
  blocked by `ON DELETE RESTRICT` on `satellites.generation_id`.
- **SQLAlchemy ORM** (`session.delete(generation)`): the relationship
  `SatelliteGeneration.satellites` uses `passive_deletes="all"`, so the
  ORM never sets `satellites.generation_id` to `NULL` before deleting.
  The `DELETE` reaches the database and is blocked by the same
  `RESTRICT` constraint; the satellites keep their generation. Without
  this setting the ORM would first null out the references and the
  delete would succeed.
- Likewise, `Constellation.satellite_generations` uses
  `passive_deletes="all"`, so deleting a constellation that still has
  generations is blocked by the database (`ON DELETE RESTRICT` on
  `satellite_generations.constellation_id`).

An unreferenced generation can be deleted directly in the database.

### API

| Method | Path | Access |
| --- | --- | --- |
| GET | `/api/satellite-generations?constellation_id={id}` | Public. The filter is optional; an unknown constellation returns 404. |
| GET | `/api/satellite-generations/{generation_id}` | Public. |
| POST | `/api/satellite-generations` | Admin (session, CSRF, Origin). |
| PATCH | `/api/satellite-generations/{generation_id}` | Admin. `constellation_id` is not accepted. |
| PATCH | `/api/satellites/{satellite_id}` | Admin. Body must be exactly `{"generation_id": <id or null>}`; `null` removes the generation. Any other field (name, NORAD ID, designator, object type, dates) is rejected with 422. |

There is no `POST /api/satellites`: creating satellites is outside the
scope of satellite generations.

Generation responses include `satellite_count`, computed with a
correlated subquery. Satellite responses include `generation_id` and a
compact `generation` summary (`id`, `constellation_id`, `name`,
`designation`). The summary never contains satellites, so serialization
cannot be circular.

Status codes: 404 for a missing constellation, source, generation or
satellite; 422 for validation errors (empty name, invalid date range,
unknown fields, constellation mismatch); 409 for a duplicate generation
name.

### Key type

The original specification asked for `BIGINT` keys. All existing tables
use `INTEGER` (`SERIAL`) keys, and `satellites.generation_id` must match
the referenced key type, so `INTEGER` is used for consistency. Moving to
`BIGINT` would be a project-wide migration.

## Ingestion foundation (phase 3.4.2)

Raw data from external API providers is stored **apart from** the
verified domain model. Nothing in these tables creates or changes
satellites, memberships or assignments; external data is not verified
domain data. Models: `backend/app/models/ingestion.py`; services:
`backend/app/services/ingestion_service.py`; adapter registry and
redaction: `backend/app/ingestion/`. There are no API endpoints, provider
clients or schedulers yet.

| Concept | Table | Meaning |
| --- | --- | --- |
| **ExternalDataSource** | `external_data_sources` | An external provider/integration, identified by a stable technical `key` (e.g. `spacetrack`, `launch_library_2`). |
| **ImportRun** | `import_runs` | One attempt to execute an import against one data source. A retry is a new run linked to the failed one. |
| **ExternalRecord** | `external_records` | The stable identity of one external object: `(data source, entity_type, external_id)`, unique. Optionally carries the `subject_external_id` it describes. |
| **ExternalRecordPayload** | `external_record_payloads` | One distinct content of a record (JSONB), stored **once** per `(record, payload_hash)`. |
| **ExternalRecordObservation** | `external_record_observations` | One observation: "this run received this content for this record at this time", with the provider's own time fields. |

`Source` and `ExternalDataSource` are different concepts: `Source` stays
the provenance reference of domain records (generations, assignments,
memberships, TLE records); `ExternalDataSource` registers an API
integration. No foreign key to `sources` was added or changed.

```mermaid
erDiagram
    EXTERNAL_DATA_SOURCE ||--o{ IMPORT_RUN : runs
    EXTERNAL_DATA_SOURCE ||--o{ EXTERNAL_RECORD : identifies
    IMPORT_RUN |o--o| IMPORT_RUN : "retried by"
    EXTERNAL_RECORD ||--o{ EXTERNAL_RECORD_PAYLOAD : "has content"
    EXTERNAL_RECORD ||--o{ EXTERNAL_RECORD_OBSERVATION : "observed as"
    EXTERNAL_RECORD_PAYLOAD ||--o{ EXTERNAL_RECORD_OBSERVATION : "seen in"
    IMPORT_RUN ||--o{ EXTERNAL_RECORD_OBSERVATION : received
```

### Content versus observation

A daily import that receives the same content again only adds a small
observation row; the JSONB content is not copied. Content that returns
to an earlier state (A → B → A) reuses the existing payload row.

The payload hash is SHA-256 of the canonical JSON: keys sorted,
separators `,` and `:` without whitespace, `ensure_ascii=False`, UTF-8,
NaN/Infinity rejected. Exactly the hashed (canonical, re-parsed) form is
stored, so the hash always matches the stored payload. Key order and
whitespace of the provider's bytes are not preserved.

### Time fields

| Field | Set by | Meaning |
| --- | --- | --- |
| `retrieved_at` | the service (clock at registration; never by the caller) | When we received this observation. Must be `>=` the run's `started_at`. |
| `source_updated_at` | the adapter | When the provider last changed the object (LL2 `last_updated`, GP `CREATION_DATE`). Nullable. |
| `source_effective_at` | the adapter | The moment the data describes (GP `EPOCH`). Nullable. |

The **current observation** of a record is the first by:

1. `source_updated_at DESC NULLS LAST`: a newer provider version always
   wins, and a known source time ranks above an unknown one;
2. observations from regular runs before those from `historical` runs;
3. `retrieved_at DESC`;
4. `id DESC`.

The service applies this order (`CURRENT_OBSERVATION_ORDER`), supported
by index `ix_external_record_observations_current` (PostgreSQL only).
As a result, a historical backfill fetched today with older content
**does not** replace newer data: its content is stored, but it does not
become current.

### Outcomes per registered payload

| Outcome | When | Counted as |
| --- | --- | --- |
| `created` | first observation of a new identity | `records_created` |
| `updated` | the new observation became current with content different from the previous current content | `records_updated` |
| `unchanged` | the current content did not change: the same content again, or older/historical content that does not supersede the current one (new content is still stored once) | `records_unchanged` |
| `duplicate` | the same record + run + payload was already observed (e.g. after a resume) | nothing stored or counted |

A failed record is counted with `register_failed_record` (only the
count plus a redacted log line; the raw input is not stored yet).

### GP element sets (Space-Track)

Each GP element set is its own record: `entity_type = "gp"`,
`external_id = GP_ID`, `subject_external_id = NORAD_CAT_ID`,
`source_effective_at = EPOCH`, `source_updated_at = CREATION_DATE`. A
satellite's element history is therefore many records with the same
subject, ordered by `list_subject_observations` (epoch, then creation
date, newest first). Index `ix_external_records_subject` supports this.
The subject of a record is set once: it may be filled in later, never
changed.

The current observation order above applies to the observations of
**one** record (one element set). The current orbit of an object is the
element set with the latest `EPOCH` (then `CREATION_DATE`), not the
result of that order. Design, usage guidelines and open assumptions
(including the uniqueness of `GP_ID`): see
[space-track-ingestion-design.md](space-track-ingestion-design.md).

### Entity types and adapters

`entity_type` is free text in a fixed format (lowercase,
`[a-z][a-z0-9_]*`, max 50) checked by the database, so a new type needs
no migration. Name the provider's own resource (`gp`, `satcat`,
`launch`, `agency`, `pad`), never a generic domain term such as
`satellite`: these are external objects, not our conclusions.

A provider adapter registers a `SourceAdapterSpec` in
`app.ingestion.registry.adapter_registry` with its `entity_types` and
optional typed Pydantic models for `configuration` and `parameters`
(`extra="forbid"`; credential-like field names are refused). When an
adapter is registered for a data source, registering an undeclared
entity type is refused, and `configuration`/`parameters` are stored only
after validation against those models. A data source without an adapter
model cannot store `configuration` at all. Adapters are registered
explicitly (`app.ingestion.sources.register_default_adapters`); the first
is Launch Library 2 (see below).

An adapter may also declare versioned **fingerprint** functions
(`fingerprints: {version: fn(entity_type, content)}`, current
`fingerprint_version`). Then, when a received content is not byte-equal
to a stored payload but its fingerprint equals that of the record's
*current* payload, the current payload is reused instead of storing an
equivalent copy (only the current payload is compared; stored payloads
are never changed and `payload_hash` always matches the stored content).
Adapters without fingerprints behave exactly as before.

### Import runs: lifecycle, resume, retry and heartbeat

- **Status transitions**: `pending → running | failed`,
  `running → completed | completed_with_warnings | failed`. Enforced by
  the service and by trigger `trg_import_runs_guard_update`, which also
  makes finished runs immutable, keeps identity columns (source,
  trigger type, run key, parameters, attempt, retry link) fixed,
  forbids decreasing counts and moving the heartbeat back. CHECK
  constraints cover matching timestamps, a failed run having an error,
  and `created + updated + unchanged + failed <= received` (equal when
  completed). A run with failed records can only end as
  `completed_with_warnings`.
- **Resume** (same process continues, e.g. after a transient error):
  look up the running run with `get_import_run_by_key` and call
  `resume_import_run`; payloads already observed in that run come back
  as `duplicate` and are not counted twice.
- **Retry** (after a failure): `retry_import_run(failed_run_id)`
  creates a new `pending` run with the same `run_key`, trigger type and
  parameters, `retry_of_import_run_id` pointing to the failed run and
  `attempt + 1`. Only a failed run can be retried, and only once
  (unique `retry_of_import_run_id`); a further retry continues from the
  latest attempt. `run_key` is unique per `(data source, attempt)`, and
  `get_import_run_by_key` returns the latest attempt. The failed run and
  its observations stay as they are.
- **Heartbeat**: `start_import_run` sets `heartbeat_at`; every
  registration and `heartbeat_import_run` move it forward.
- **Crashed process**: `find_stale_import_runs(stale_after)` lists
  running runs without a heartbeat for longer than `stale_after`;
  `fail_stale_import_runs(stale_after)` marks them `failed` with error
  category `interrupted` (row locks with `SKIP LOCKED`, so two operators
  do not conflict). Operator procedure: make sure the importing process
  is really gone, run `fail_stale_import_runs`, commit, then
  `retry_import_run` for each interrupted run that still needs data.

### Integrity, immutability and deletion

- Composite foreign keys guarantee that a payload, observation, import
  run and record of one observation all belong to the same data source,
  and that an observation's payload belongs to the observation's record.
  A retry must belong to the same data source as the run it retries.
- Payloads and observations cannot be updated, deleted or truncated (ORM
  events plus PostgreSQL triggers `trg_<table>_immutable` and
  `trg_<table>_no_truncate`).
- All foreign keys are `ON DELETE RESTRICT`, collections use
  `passive_deletes="all"`, so deleting a data source, run or record with
  history is refused by the database. There are no DELETE endpoints.
- Large collections (`import_runs`, `external_records`, `payloads`,
  `observations`) are `lazy="raise"`: use the explicit, limited service
  queries instead of loading them by attribute access.
- **Transactions** are owned by the caller; services only flush. After
  a failed batch is rolled back, record the failure with
  `fail_import_run` in a new transaction so the failed run stays
  visible.

### Credentials and error messages

- **No credentials in the database.** `configuration` and `parameters`
  reject keys and values that look like credentials; `base_url` may not
  contain user info, a query string or a fragment. Credentials belong in
  environment variables.
- Redaction (`app.ingestion.redaction`) works on structure first
  (mappings, headers, URLs, key names normalised so that `api-key`,
  `"apiKey"` and `spacetrack_password` all match) and uses text patterns
  only as a final layer for free text (error summaries, log messages).
  The `app.ingestion` logger redacts messages, arguments and tracebacks.
- Validation errors never echo input: schemas use
  `hide_input_in_errors=True`, service errors are built without
  `input`/`ctx`, and the application's 422 handler
  (`app/validation_errors.py`) returns only `type`, `loc` and `msg`.

### Migration and downgrade

Migration `d9a4f2c6b8e1` creates all ingestion tables, functions and
triggers. Its downgrade first checks that every ingestion table is
empty; otherwise it stops with `Refusing to downgrade d9a4f2c6b8e1: the
ingestion tables contain data that would be lost (...)` and changes
nothing. Export or deliberately remove the data first. Because
payloads and observations are immutable, removing them needs a conscious
manual action (e.g. dropping the triggers in a maintenance window).

### PostgreSQL tests

**All** backend tests that need PostgreSQL get their database from
`backend/tests/postgres_test_database.py`, and only from the isolated
database in `TEST_DATABASE_URL`. There is no fallback to `DB_*` or
`DATABASE_URL`: during the tests the application engine refuses to
connect at all (session fixture in `tests/conftest.py`), and a static
test refuses test modules that import `DATABASE_URL`/`SessionLocal` or
create a non-SQLite engine themselves.

Before any schema, extension or table is created or dropped:

1. no `TEST_DATABASE_URL` → the PostgreSQL tests are skipped;
2. the URL must be PostgreSQL with an explicit host and database, and may
   not override host, port or database via query parameters (`host=`,
   `hostaddr=`, `port=`, `dbname=`, `service=`);
3. the database name must end in `_test`;
4. the host must be loopback (`localhost`, `127.0.0.0/8`, `::1`), unless
   listed in `TEST_DATABASE_ALLOWED_HOSTS`;
5. the target (normalised host, port, database) may not be the `DB_*`
   development database or `DATABASE_URL`, and the name may not equal
   the development database name on any host or port;
6. after connecting, `SELECT current_database()` must match.

A failing check 2-6 fails the test run instead of skipping. Each test
module works in its own temporary schema that is dropped afterwards.
Example with a throwaway container (`DB_PASSWORD` only needs a dummy
value, because the tests never connect with it):

```bash
docker run --rm -d --name cm-test-db --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_DB=constellation_monitor_test -e POSTGRES_USER=cm_test \
  -e POSTGRES_PASSWORD=<random> -p 127.0.0.1:55432:5432 postgis/postgis:16-3.4
export DB_PASSWORD=dummy
export TEST_DATABASE_URL=postgresql+psycopg://cm_test:<random>@127.0.0.1:55432/constellation_monitor_test
cd backend && .venv/bin/python -m pytest tests test_database.py
```

## Launch Library 2 ingestion (phase 3.4.3)

Design: [ll2-ingestion-design.md](ll2-ingestion-design.md). Code:
`backend/app/ingestion/sources/launch_library_2/`. No new tables: LL2
uses the ingestion foundation above. `Source` and its relations are not
touched, and nothing is linked to satellites, constellations or
generations automatically.

| | |
| --- | --- |
| Data sources | `launch_library_2` (`https://ll.thespacedevs.com`); `launch_library_2_dev` and `launch_library_2_dev_historical` (both `https://lldev.thespacedevs.com`, refused when `APP_ENV=production`). Each key has exactly one allowed host; the dev dataset only holds recent launches, so the historical key exists to test a past NET scope (with filled payload flights) without touching `launch_library_2_dev` |
| `configuration` | `{"scope": {"net_from": "2019-01-01", "net_to": null, "include_suborbital": false}}` (typed, `extra="forbid"`) |
| Entity types | `launch`, `payload_flight` |
| `launch` | `external_id` = launch UUID (lower case); content = the complete launch object (`mode=detailed`); `source_updated_at` = `last_updated` (null when missing: warning) |
| `payload_flight` | `external_id` = `str(id)`; `subject_external_id` = launch UUID; content = the complete `rocket.payloads[]` element; `source_updated_at` and `source_effective_at` null |
| Fingerprint | version 1 (frozen projection, design section 5.2): aggregate launch/landing counters and ordinal launch counters are ignored when comparing, never removed from stored content |
| Run `parameters` | `kind` (`initial` / `incremental` / `reconciliation`), `scope`, `window_from`, `window_to`, `page_size`, `fingerprint_version`, `adapter_version` |
| `run_key` | `ll2:<kind>:<scope hash>:<window_to>` |

A launch and its payload flights are registered with one shared
retrieval time in one savepoint; a payload-flight observation belongs to
the launch observation with the same `(import_run_id,
subject_external_id, retrieved_at)`.

**Scope per data source.** The scope is fixed at registration.
`ll2-register-source` is idempotent: registering a key again with the
same scope changes nothing; a different scope is refused (nothing is
changed). A different scope therefore needs a separate data source key,
with its own runs and checkpoint, for example:

```bash
python -m app.cli ll2-register-source --source launch_library_2_dev_historical --net-from 2026-11-01 --net-to 2026-11-14
```

**Checkpoint.** Derived, never stored: the largest `window_to` of
`completed` initial/incremental runs with the same scope. Runs ending
`completed_with_warnings` or `failed`, and every reconciliation run,
never move it.

**Warnings.** A warning run stores a parseable summary in
`error_summary`:

```
ll2-warnings v1; total=<n>; categories=<category>:<count>,...
- <entity_type> <external_id> <category> [detail]
... and <m> more
```

(at most 20 items). Categories: `missing_last_updated`, `missing_id`,
`subject_conflict`, `parse_error`, `window_incomplete`,
`completeness_unverified`, `missed_by_listing`, `lookup_error`.
Reconciliation findings `not_found_at_source`, `out_of_scope` and
`payload_flight_not_listed` are informational (log and CLI output only):
nothing historical is deleted or corrected.

**Commands** (from `backend/`):

```bash
python -m app.cli ll2-register-source --source launch_library_2 [--net-from 2019-01-01] [--net-to ...] [--include-suborbital]
python -m app.cli ll2-import initial|incremental|reconcile --source launch_library_2
python -m app.cli ll2-import retry --source launch_library_2 --run-id <id>
python -m app.cli ll2-import status --source launch_library_2   # exit code 3 when the checkpoint is stuck
python -m app.cli ingestion fail-stale --stale-after-minutes 30
```

At most one run per data source is active (`pending`/`running`); a
crashed run blocks new runs until `ingestion fail-stale` marks it
`failed` (`interrupted`). Reconciliation is required weekly by procedure
(there is no scheduler yet). Settings: `LL2_*` in `.env.example`.

**Open risk.** Payload-flight extraction is tested with fixtures only;
it has not yet been validated on a real LL2 launch with a filled
`rocket.payloads` list (all launches examined so far had an empty
list). See "Open risk: payload-flight extraction not validated on real
LL2 data" in [ll2-ingestion-design.md](ll2-ingestion-design.md).

