# Space-Track ingestion: design (phases 3.5.1 – 3.5.2a)

Status: **design, not implemented**. Implementation starts only after
explicit approval per phase (section 12). This document supersedes the
phase 3.5.1 design report where they differ; the corrections are listed
in section 1. Phase 3.5.2a verified the open assumptions against the
login-gated documentation; its results and the resulting design changes
are in section 15 and take precedence over earlier statements marked
[unverified]. The follow-up verification against the model definitions
and a supplied API response is in section 16, which takes precedence
over section 15 where they differ. The owner's design decisions D1–D4
(phase 3.5.2a completion) are recorded in section 17; the approved
designs are in 6.1 (SATCAT), 7.1 (request register) and 8.1
(authentication). No schema, migration or code is approved by them.
Two later decisions (D10, D11, section 17.7, 2026-12-22) extend this:
from phase 3.5.3 the request register applies to **every** external
data source, including the existing Launch Library 2 integration (7.2),
and the outcome of every full SATCAT import is stored in the separate,
immutable table `external_catalog_import_outcomes` (6.1 A.6). Where
earlier text in this document differs, 17.7 takes precedence. Decision
D12 (section 17.8, 2026-12-22) introduces explicit account scopes in a
table `external_api_account_scopes`: every data source belongs to
exactly one scope, and the request gate locks the scope row (7.3).
Decision 44 (17.8) stores that relation in a separate link table
`external_data_source_account_scopes`, enforced by the database.
Decision 45 (17.8, option A of contradiction 8) confirms how: the
existing table structure, columns, keys, constraints, data and
existing triggers of `external_data_sources` stay unchanged; only one
new deferred constraint trigger is added to it (7.3). Where
earlier text speaks of the gate taking the source lock, 7.3 and 17.8
take precedence. Decisions D13 and D14 (17.9, 17.10) fix the LL2
behaviour on a gate refusal. The eighth step (17.11, 2026-12-22,
decisions D15–D17) records the remaining decisions for phase 3.5.3:
the scope keys `spacetrack`, `launch_library_2_production` and
`launch_library_2_development`, the required `account_scope_key` at
source registration, the request-register details (retry reference,
scope on the request, vocabularies, LL2 classes, types and parameter
allowlist, no LL2 windows in 3.5.3), the run lock `FOR NO KEY
UPDATE`, the definition of an unresolved request, recovery under the
lock order account scope → run including a backstop for finished
runs, the auth-event actor as a reference to `users.id`, the table name
`external_catalog_rejected_records`, and the exclusion of the new
PostgreSQL-specific tables from the SQLite API tests. Where earlier text
calls these points open, 17.11 takes precedence. The ninth step (17.12,
2026-12-22, decisions D18–D20) settles the points O-1 … O-24 of the
implementation design
([phase-3-5-3-implementation-design.md](phase-3-5-3-implementation-design.md)):
one central stale threshold, a missing heartbeat is stale, the
PostgreSQL clock for heartbeats and stale decisions, the `fail-stale`
lock modes, the conservative classification of request outcomes, a
linear retry chain, the gate refusal of a request whose own run is no
longer running, the unblock command, the auth reason categories and the
migration downgrade. The tenth step (17.13, 2026-12-22, decisions
D21–D23) settles O-26 … O-29 and the follow-up points O-7a, O-8a,
O-11a, O-14a and O-16: all run timestamps on the database clock,
committed heartbeats before potentially long HTTP waits (with an
explicit change to the LL2 lookup-batch transactions), the own-run
refusal without changing the run, `completed` as soon as response
headers are received, an active administrator for unblocking, locked
downgrade checks, retry rules in the database, the remaining auth
reason categories and LL2 request types by HTTP operation. Where
earlier text differs, 17.13 takes precedence. The eleventh step
(17.14, 2026-12-22, decision group D24) corrects the documents: a
throttle request of a run that has already ended is never a D14 case,
the unblock checks and records the administrator atomically under a
row lock, the XID check before heartbeat commits is a conservative
guard, PostgreSQL 13 is the minimum for the register (*replaced
2026-12-23: PostgreSQL 16 is the only supported version of the first
release, 17.31*), and a start-up
check compares the stale threshold with the heartbeat gap. The twelfth
step (17.15, 2026-12-22, decision group D25) sets the direction for a
reliable bound on that gap: a total HTTP deadline until the response
headers, a bounded wait for the account-scope lock and bounded database
phases with heartbeats at safe boundaries; values and mechanisms are
still open. Section 17.16 (2026-12-22) records a proposed measurement
plan for SATCAT storage batching (O-19, O-32g); it decides nothing.
Section 17.17 records the pre-investigations for that plan (locks,
test data, savepoints, measurement environment); it decides nothing
either. Section 17.18 orders the remaining open points of phase 3.5.3
by decision moment; it decides nothing. Section 17.19 records the
refined pilot proposal for the SATCAT storage measurements (not
approved, nothing run); that pilot is now parked. The thirteenth
step (17.20, 2026-12-22, D26, decision 95) records the phased test and
measurement approach with the existing PostgreSQL test infrastructure
as basis. It is no implementation approval and closes no open point.
Section 17.21 records a documentation round without a decision: the
exact scope and acceptance of WP1, the two-part decision route for the
transaction budget `W` (O-32f), and status corrections caused by D26.
Section 17.22 records the final documentation correction of WP1 after
its independent final review, including decision D27 (decision 96) to
remove the `retrieved_at < run.started_at` validation. Section 17.23
records decision group D28 (decisions 97–111) after the two read-only
WP4 design reviews: the request-governance lock timeout, `DEFER` versus
retries, the own-run check in the gate only, no second finish attempt, a
separate importer lock timeout, the HTTP deadline (190 s including the
watchdog), the initial transaction budget (150 s), the connect and read
timeouts, heartbeat gaps as a monitored risk, and the WP4 boundaries;
it lists the points D28 leaves open. Section 17.24 records decision
group D29 (decisions 112–116) after a further read-only WP4 design
review: the order of the hard refusals and the policy hook contract,
zero-row updates and the invariant error, the parameter and
configuration error classes, the safe stop of an unreliable register and
the in-code registry of the scope-wide window configuration. Section
17.25 records decision group D30 (decisions 117–120), which closes the
WP4 design phase: the run category of the invariant error, the base
class of the parameter errors, the position of the configuration error
and the fixed redaction fallback. Section 17.26 records decision group
D31 (decisions 121, 121a, 121b) after the WP4 implementation: the retry
rules R1–R6 validated in the register before the insert with
`RequestParameterInvalid`, the protection of R6 against concurrent
retries by a lock on the previous request row, and the mapping of the
retry unique violation to the invariant error. Section 17.27 records
decision group D32 (decisions 122–129) after the two read-only WP5
design reviews: the recovery flow of `ingestion fail-stale` with one
shared stale query builder, error handling and exit codes, the lock
timeout per account scope (also for the backstop), reporting, fixed
recovery summaries, the backstop as part of `ingestion fail-stale`
only, a missing account-scope link as an integrity finding, and the
category `interrupted` reserved for recovery. According to the owner,
WP1–WP4 of the implementation design are formally accepted; the WP5
design is approved, its implementation is not started (state of D32,
kept as history). Section 17.28 records decision group D33 (decisions
130–140, 2026-12-23): WP5 is implemented, tested and formally accepted,
and the WP6 design decisions on the completion guard (invariant A on the
database level, invariant B in-process, scope → run, open requests, the
lock timeout `L` and its timeout handling), N3, N4, transaction hygiene
before every HTTP attempt, no operational use of WP6a before WP6b and
`transaction_timeout` outside WP6; O-45 and O-41 are recorded as
proposals only. Section 17.29 records decision group D34 (decisions
141–150, 2026-12-23): the terminal transition guard for completion and
failure, the failure-transition lock timeout, the precise invariant A,
`FinishOutcome`, hooks without `interrupted`, transaction controls A and
B, and the LL2 request policy with one builder, kept UUID normalisation,
paging bounds and a fail-closed next-page `limit`; D34 is formally
approved by the owner. WP6a is implemented and tested (WP6a.3 accepted);
its formal final acceptance is pending, it is not operational before
WP6b (decision 139), and WP6b is not started (status update at the end
of 17.29). *Update 2026-12-23 (WP6b decision round, no decision):*
WP6a is formally accepted by the owner ("formal final acceptance is
pending" above is kept as history); it stays not operational (decision
139, SU-1 active); the remaining WP6b choices are consolidated as
proposals in section 17.30 and in 6.11.9 of the implementation design;
**WP6b is not started and nothing of it is approved.** *Update
2026-12-23 (formal approval):* WB-1 … WB-19 are **Approved — project
owner decision** and form the binding WP6b baseline (17.30); WP6a is
committed (`e3de075`); WP6b.1 is implemented and accepted, not
committed; WP6b.2–WP6b.5 are not started; SU-1 stays active.
*Update 2026-12-23 (WP6b.2; the sentence before is kept as
history):* WP6b.2 is implemented and tested on PostgreSQL 16 (full
suite 3225 passed). BG-9 was measured in two runs of N = 100, recorded
with the owner's decisions A–D in implementation design 6.11.9.17. Its
formal acceptance by the owner is pending, and it is not committed.
WP6b.3–WP6b.5 are not started, `ε_max` is open and SU-1 stays active.
*Update 2026-12-24:* the owner's acceptance decisions on WB-6 (the
uncertain run-creation `COMMIT`), the marker version and the BG-9
harness are processed. They are recorded in the implementation design:
the status update of 2026-12-24, 6.11.9.4, 6.11.9.6 and
6.11.9.17 (9). WP6b.2 stays implemented and tested, with formal
acceptance pending.
*Update 2026-12-24, formal acceptance (the sentence before is kept as
history):* WP6b.2 is **formally accepted** by the owner (project owner
decision, 2026-12-24, no decision number). No Git commit made yet. The
acceptance sets no `ε_max` (open, WP6b.5), gives no operational release
(SU-1 stays active), starts no next work package and makes no new BG-9
measurement mandatory. The basis and the accepted residual risks are
in the implementation design, status update of 2026-12-24 on the formal
acceptance.
*Update 2026-12-27:* WP6b.1 and WP6b.2 are completed and committed
together in `a0ba294ee8bb504d9276ae44148443f72f9571c1` ("not committed"
and "No Git commit made yet" above are kept as history). The owner has
taken three design decisions for WP6b.3, among them an approved
deviation from WB-14 (17.30, point 6; implementation design 6.11.9.9).
On the same date, after a feasibility study, the owner approved the hard
HTTP deadline of 190 s per HTTP attempt over the whole network operation
(17.30, point 6).
WP6b.3–WP6b.5 are not started.
This document
itself is design; the implementation status is
kept in the implementation design. *(Earlier wording, kept as history:
"formal approval of the recorded text pending. WP6a and WP6b are not
started. Everything in this document is design: no code, schema,
migration, configuration or test has been changed for it.")*

The implemented foundation this design builds on is described in
[data-model.md](data-model.md) ("Ingestion foundation"); the Launch
Library 2 adapter ([ll2-ingestion-design.md](ll2-ingestion-design.md)) is
the architectural example.

Every property of the Space-Track API below is marked:

* **[doc]**: stated in the official public documentation (section 2),
  quoted or paraphrased closely;
* **[modeldef]**: shown in the official model definition pages;
* **[unverified]**: an assumption that is not confirmed by a public
  source and must be verified before the code relies on it;
* **[doc-auth]**: stated in the login-gated part of the official
  documentation (API, How To, FAQ, Legend, ODR tabs), verified in phase
  3.5.2a (section 15);
* **[example]**: appears only in a user-contributed code example on the
  documentation page, published "as-is, with no warranty"; a hint, not a
  specification;
* **[response]**: a real API response supplied by the operator (section
  16); empirical for that response, not a guarantee.

Design statements are marked:

* **[approved]**: a design decision explicitly approved by the project
  owner (section 17);
* **[assumption]**: an unconfirmed property the design depends on;
* **[future]**: functionality outside phase 3.5.3.

## 1. Corrections to the phase 3.5.1 design

| Topic | 3.5.1 proposal | Corrected decision | Basis |
| --- | --- | --- | --- |
| Incremental GP | Poll `gp_history` by `CREATION_DATE` windows | **Removed.** Periodic import uses `gp` only (newest element set per object), at most once per hour. `gp_history` is a one-time collection per object | GP_HISTORY "1 / lifetime", "Do NOT use this class to retrieve current ephemerides" [doc] |
| Completeness of GP history | Implied complete via polling | Periodic `gp` import **does not guarantee** that every intermediate element set is collected (section 6.3) | GP is "the newest SGP4 keplerian element set" per object [doc] |
| Historical GP | API `gp_history` per NORAD/epoch window | Small, explicit per-object collection via API (once per object, ever); large datasets only through a **separate, future bulk-file path** (yearly ZIP files) | "For queries of many objects or large date ranges, download TLEs bundled as zip files by year from our cloud storage site instead." [doc] |
| SATCAT | Initial full + `satcat_change`/`satcat_debut` incremental + weekly full | **One full `satcat` download per day, after 17:00 UTC.** `satcat_debut` optional (once per day, after 17:00 UTC). `satcat_change` not used: no documented frequency or field list. 3.5.2a: a multi-request full download would exceed "once per day". 3.5.2a completion: D1 approved: full import with hard-failing validation (first baseline and operator control imports), at most one SATCAT request per UTC day, then a daily `FILE > N` delta that is not claimed to be complete (6.1, section 17) | Guideline table [doc], [doc-auth] |
| Rate limiting | Account-level only (30/min, 300/h) | Three layers: account limits, **per-class frequency guidelines enforced across runs**, and scheduling windows; the strictest applies (section 7) | [doc] |
| Test environment | "No sandbox" (R7) | A Space-Track **test server exists on request** ("please Contact Us to request access to our test server") | [doc] |
| Redistribution | "May be restricted, must be checked" | Blanket approval for transfer/redistribution of Basic SSA data **conditioned on appropriate citation**; exact citation wording not specified (section 10) | [doc] |
| GP_ID uniqueness | Assumed unique | **Not confirmed**: the model definition declares no key for any field, and the public documentation does not describe `GP_ID`. 3.5.2a: described as "unique ephemerides identifier" and used as a sequential paging key; immutability and cross-class consistency still unconfirmed (section 15, V3) | [modeldef], [doc-auth], section 9 |
| EPOCH / CREATION_DATE | Assumed always present | Both are **nullable** in the model definition; the parser must handle missing values | [modeldef] |
| Time zone | Assumed UTC | Confirmed: "All date/time data is stored, delivered, and displayed in UTC." The textual format in JSON is still [unverified] | [doc] |
| Authentication | Endpoint and fields described as fact-like assumptions | Nothing about the API login is in the public documentation (login-gated). 3.5.2a: endpoint, fields, cookie lifetime, session check and logout confirmed; cookie name, error responses and lockout remain unknown (section 8, section 15). 3.5.2a completion: these unknowns accepted under D4 (one login per run, `whoami` check, persistent block; 8.1, section 17) | [doc], [doc-auth] |

## 2. Official sources consulted (2026-12-21)

All retrieved anonymously with a plain GET; no login, no form, no API
query.

| URL | Result |
| --- | --- |
| `https://www.space-track.org/documentation` | HTTP 200, public. Sections read: API Use Guidelines (throttling and per-class table), FAQ, Alpha-5, Glossary/Legend, Basic Services (including "Redistribution of Basic SSA Information"), User Agreement, Privacy. The detailed API reference (query syntax, operators, error codes, class field tables, How To) is replaced by "Please login to view this content". |
| `https://www.space-track.org/basicspacedata/modeldef/class/gp/format/html` | HTTP 200, public. Field table (Field, Type, Null, Key, Default, Extra); no descriptions; Key and Extra empty for every field. |
| `https://www.space-track.org/basicspacedata/modeldef/class/gp_history/format/html` | HTTP 200, public. Same 40 fields; 4 type differences (section 9.1). |

Not retrieved: the off-site cloud storage link for the yearly ZIP files,
the login page, linked PDFs, the `satcat`/`satcat_debut`/`satcat_change`
model definitions (not requested; they are the next sources to check, see
section 13). The page contents were read through a fetch tool that may
summarise; field tables and quotes should be re-checked by hand before
implementation (V1).

### Key findings (quotes)

API throttling [doc]:

> Limit API queries to less than 30 requests per 1 minute(s) and 300
> requests per 1 hour(s)

> Do not use multiple space-track.org user accounts simultaneously to
> circumvent our API guidelines.

> Your space-track account may be suspended if you violate the usage
> policy by querying data too often

Per-class guidelines (table "API Use Guidelines", relevant rows) [doc]:

| Class | Rate | Guidance |
| --- | --- | --- |
| GP (aka TLEs) | 1 / hour | "Once every hour for TLEs." "Please randomly choose a minute that is not at the top or bottom of the hour". Add `/decay_date/null-val/epoch/%3Enow-10/` for propagable ephemerides of on-orbit objects |
| GP_HISTORY | 1 / lifetime | "Do NOT use this class to retrieve current ephemerides"; use yearly ZIP files for many objects or large date ranges; "Once you download an object's history, you need to store it on your own servers; do not download it again." |
| SATCAT | 1 / day | "Once per day after 1700 (UTC) for SATCAT data." |
| SATCAT_DEBUT | 1 / day | "Once per day after 1700 (UTC)"; add `/DEBUT/%3Enow-1/` for objects added since yesterday |
| DECAY | 1 / day | store decay history locally; `/MSG_EPOCH/%3Enow-1/` |
| TIP | 1 / hour | `/INSERT_EPOCH/%3Enow-0.042/` |
| SATCAT_CHANGE | — | **not listed** |

> Do not send hundreds of individual /class/gp/ or /class/satcat/
> queries to space-track.org with one request per satellite.

(Use comma-delimited lists instead.) [doc]

Other relevant statements [doc]:

* GP: "an efficient listing of the newest SGP4 keplerian element set"
  for each tracked man-made object; "GP_History has the complete set of
  historical ephemerides, totaling over 138 Million elsets."
* Formats: OMM "in canonical XML/KVN, JSON, CSV, or HTML"; the `tle`,
  `tle_latest`, `omm` API classes will be deprecated, not the formats;
  developers are recommended to migrate to OMM.
* Alpha-5: catalog numbers from 100,000 are shown as Alpha-5 only in the
  TLE/3LE formats; "All other formats are capable of handling object
  numbers up to 999,999,999"; the API filters on integer `NORAD_CAT_ID`
  only.
* `FILE`: "The unique identifying number of the source file for a
  particular object's data - higher numbers are more recent uploads."
* `CREATION_DATE`: used "to differentiate when the ephemerides was
  published" (FAQ); no formal definition.
* Times: "All date/time data is stored, delivered, and displayed in UTC."
* "A TLE AVAILABLE TO THE PUBLIC SHOULD NOT BE USED FOR CONJUNCTION
  ASSESSMENT PREDICTION."

## 3. Architecture

Unchanged from 3.5.1 except where section 1 says otherwise.

* One data source **`spacetrack`** for all API access, entity types
  `satcat` and `gp`. One account means one shared rate budget; the
  existing rule "at most one active run per data source" (lock on the
  `external_data_sources` row, as in the LL2 importer) serialises the
  runs of the source. The API traffic itself is serialised by the
  request gate on the Space-Track **account scope** row (D12, 7.3);
  Space-Track has its own account scope, independent of LL2.
* A future bulk-file import is a **separate data source**
  (`spacetrack_gp_history_files`, section 6.4): it makes no API calls,
  must not block hourly GP runs, and has its own entity type if the file
  format differs from the API representation.
* Package `app/ingestion/sources/space_track/` with the LL2 layering:
  `config`, `schemas`, `client` (with `auth` and `rate_limit`), `query`
  (whitelisted path builder), `parser` (core validation plus read views),
  `fingerprint`, `importer`, `commands`, `adapter`.
* No writes to `satellites`, `satellite_assignments`,
  `satellite_constellation_memberships`, `satellite_generations`,
  `sources` or `tle_records`. No automatic identification, no DELETE
  endpoints, INTEGER keys, `Source` relations unchanged.
* **Shared request register for all sources** [approved, D10]: the
  request register `external_api_requests`, its state machine, the gate,
  crash recovery and the mechanism for account-wide windows (7.1) are a
  generic ingestion component, not part of the Space-Track package.
  Every source client that makes external API requests uses it: the
  Space-Track client, the existing Launch Library 2 client (adapted in
  phase 3.5.3, 7.2) and every future source. Source- and class-specific
  rules (for Space-Track: class slots, schedule windows, authentication
  block) are configuration and policy of the source, evaluated by the
  same gate; they never apply to another source. Package location and
  interface of the shared component are an implementation detail
  (open).

```mermaid
flowchart LR
    CLI["CLI spacetrack-import"] --> IMP["Space-Track importer"]
    LLCLI["CLI ll2-import (existing)"] --> LLIMP["LL2 importer (existing semantics)"]
    IMP --> CL["Space-Track client: auth + Space-Track policy"]
    LLIMP --> LLCL["LL2 client: existing retries and 429 handling"]
    CL --> REG["shared request register + gate (7.1): external_api_requests"]
    LLCL --> REG
    CL -->|"POST ajaxauth/login, GET whoami, GET basicspacedata/query"| ST[("Space-Track")]
    LLCL -->|"GET launches, next pages, detail, api-throttle"| LL2[("Launch Library 2")]
    IMP --> PAR["parser + fingerprint"]
    IMP -->|"register_payload / register_failed_record"| SVC["ingestion services"]
    LLIMP --> SVC
    IMP -->|"full SATCAT import outcome (6.1 A.6)"| OUT[("external_catalog_import_outcomes")]
    SVC --> DB[("external_records / payloads / observations / import_runs")]
```

## 4. Mapping to the ingestion foundation

| Foundation | `gp` (from class `gp`, later also `gp_history`) | `satcat` |
| --- | --- | --- |
| `entity_type` | `gp` | `satcat` |
| `external_id` | `GP_ID` (as text) | `NORAD_CAT_ID` (as text) |
| `subject_external_id` | `NORAD_CAT_ID` | `NORAD_CAT_ID` |
| `payload` | the complete row as received (values not converted) | idem |
| `source_effective_at` | `EPOCH` (UTC); NULL when absent | NULL |
| `source_updated_at` | `CREATION_DATE` (UTC); NULL when absent | NULL (no documented change timestamp) |
| `retrieved_at` | service clock | service clock |
| Run `trigger_type` | `scheduled`/`manual` for `gp`; `historical` for `gp_history` | `scheduled`/`manual` |

`GP_ID` as the record identity relies on assumption V3 (uniqueness and
immutability of `GP_ID`). If V3 is refuted, the identity becomes
`NORAD_CAT_ID` + `EPOCH` + `CREATION_DATE` (+ `FILE`) as a composite
text key; that decision must be made **before** the first `gp` record is
stored, because identities are never rewritten.

Record-level rules:

| Situation | Effect |
| --- | --- |
| `gp` without `GP_ID` | failed record (`missing_gp_id`) |
| `gp` without `NORAD_CAT_ID` (NOT NULL in the model definition, so not expected) | failed record (`missing_norad_cat_id`) |
| `gp` without `EPOCH` or `CREATION_DATE` (nullable) | stored; warning `missing_epoch` / `missing_creation_date` |
| `GP_ID` whose stored subject differs | failed record (`subject_conflict`), as in LL2 |
| `satcat` without `NORAD_CAT_ID` | failed record |
| unparseable time | stored with the time NULL; warning `invalid_time` |

Fingerprint v1 (proposal): for `gp`, the content **without** the
SATCAT-derived fields (`OBJECT_TYPE`, `RCS_SIZE`, `COUNTRY_CODE`,
`LAUNCH_DATE`, `SITE`, `DECAY_DATE`) and with values compared as
received. This matters because `gp` and `gp_history` declare four of
these fields with different types [modeldef] and the SATCAT-derived
values may change after the element set was published (V5). For
`satcat`: the complete content. Golden digests pin every version.

## 5. Current versus historical orbit (decision E)

* The **current orbital state of an object** is the element set with the
  latest `EPOCH`; ties are broken by `CREATION_DATE`, then `FILE`
  (documented as "higher numbers are more recent uploads"), then
  `GP_ID`. Element sets without `EPOCH` are never current.
* The generic `CURRENT_OBSERVATION_ORDER` of the foundation orders
  **observations of one record** (one `GP_ID`). It decides which stored
  content of that element set is current; it must **not** be used to pick
  the current orbit across element sets. For `satcat` it is the right
  rule (latest catalog content of one object).
* `ExternalRecordService.list_subject_observations` already orders the
  element sets of one `NORAD_CAT_ID` by `source_effective_at` (EPOCH),
  then `source_updated_at` (CREATION_DATE), then `retrieved_at` and the
  internal record id. That matches this rule up to the last tie-breakers
  (`retrieved_at`/record id instead of `FILE`/`GP_ID`). This is
  acceptable for the first phases; a later orbital read model (section
  11) applies the full rule. No code change now.
* A new element set never overwrites an older one: every `GP_ID` is its
  own record, so history is the set of records with the same subject.

## 6. Import strategies

All queries use JSON (`format/json`, "Preferred format") and
comma-delimited NORAD lists, never one request per satellite [doc]. The
path syntax (operators `>` `<` `<>` `,` `--` `null-val` `~~` `^` `now`,
`orderby`, `limit/x,offset`, `predicates`, `metadata/true`,
`emptyresult/show`) is confirmed [doc-auth] (section 15, V6). Paging uses
a **keyset on a sequential id** (`orderby/gp_id asc` with
`gp_id/>last_id/limit/N`), not growing offsets, as the documentation
asks. Maximum URL length, maximum comma-list length and maximum response
size are **not documented**: comma lists are split into chunks of a
configurable, conservative size, and **every chunk or page is a separate
request** for all rate-limit purposes.

### 6.1 SATCAT (phase 3.5.3)

Decision D1 and its refinements are **[approved]** (section 17). The
statements below are marked by kind: facts carry their source marker,
design rules are [approved], open points [assumption] or [future].

**Facts this design rests on.**

* [doc-auth]: "1 / day … after 1700 (UTC)" and "only access the SATCAT
  API once per day"; the best practice "Download only the 15% of records
  that have changed … Use the "/file/{number}" key/value pair … use this
  URL today after the daily upload around 1700(UTC):
  …/class/satcat/file/>9250"; `metadata/true` "Includes data about the
  request (total # of records, request time, etc)".
* [modeldef] (16.4): 24 fields; `NORAD_CAT_ID` nullable, no key; `FILE`
  smallint(5) unsigned NOT NULL default 0; `CURRENT` default `'N'`;
  **no change timestamp**.
* [response], empirically observed for **one** request (16.11): one
  unfiltered request with `metadata/true` returned a JSON object with
  `request_metadata` (`Total` 71,702, `ReturnedRows` 71,702, `Limit`
  1,000,000, `LimitOffset` 1, JSON integers) and a `data` array of
  71,702 rows with the same 24 fields, unique non-empty `NORAD_CAT_ID`
  strings and `CURRENT = "Y"`. Not a guarantee for future responses.

**Not established** [assumption] (V7, 16.9): that every full request
returns the complete catalog (the `Limit` is observed, not documented);
that the metadata keeps this structure; the documented meaning of
`Total`, `Limit` and `LimitOffset`; whether every change to an existing
row raises its `FILE`, or `FILE` rises monotonically per object.

**One SATCAT request per UTC day** [approved]. Every SATCAT request,
full or delta, uses the single SATCAT class slot of that UTC day and is
only sent after 17:00 UTC (7.1). A full import and a delta never both
run on one day; nothing else is requested from `satcat` that day.

#### A. Full import: first baseline and control imports

1. **Request** [approved]: the complete `satcat` class with
   `metadata/true`, JSON, no filters, no `limit`, request type
   `satcat_full` (7.1). Never split into pages or ranges, because a
   multi-request download would exceed "once per day".
2. **When it runs** [approved]:
   * the **first** full import, while no validated baseline exists;
   * a **control import**: started manually by an operator when a
     baseline exists. It **replaces** that day's delta; it is refused if
     the day's SATCAT slot is already used, and it never adds a request.
     A control import is never a way around the frequency limits.
   * after a failed full import, a new attempt only on a later allowed
     UTC day (after 17:00 UTC), started explicitly by an operator; never
     an automatic fallback (6.6).
3. **Validation rules** [approved], applied to every full import, first
   or control. A validated full baseline is accepted only when every
   rule holds:
   1. the response body is a JSON object containing `request_metadata`
      and `data`;
   2. `data` is a JSON array;
   3. `request_metadata` contains `Total`, `ReturnedRows`, `Limit` and
      `LimitOffset`, each a valid non-negative JSON integer (booleans,
      strings, decimals and missing keys fail; the observed response had
      JSON integers);
   4. the number of elements in `data` equals `ReturnedRows`;
   5. `Total` equals `ReturnedRows`;
   6. `Limit` is at least `Total`;
   7. every row has a valid, non-empty `NORAD_CAT_ID` (a JSON string of
      ASCII digits or a JSON integer, canonical value 1–999,999,999, 9.2);
   8. `NORAD_CAT_ID` is unique within the response (compared on the
      canonical value).

   `RequestTime` and `DataSize` are not used (strings, meaning not
   documented). `LimitOffset` is checked for presence and type only.
   Extra metadata keys are reported, not rejected.
4. **Levels, never confused** [approved; the first level made explicit
   by D11]. Each level is recorded in a different place, and no level
   implies the next:
   * **received response**: the `satcat_full` request reached the final
     request status `completed` (a response with an HTTP status was
     received, 7.1). This says nothing about the content: a received
     response can be an error page or an unusable body. Recorded only in
     `external_api_requests`;
   * **received records**: every element of a usable `data` array,
     counted in the import outcome (A.6) and the run counters;
   * **individually validated and stored records**: received rows with a
     valid, unique `NORAD_CAT_ID`; field anomalies such as an unparseable
     date are warnings on an otherwise valid record (section 4, 16.6).
     Only these are registered as `ExternalRecord` observations. A stored
     valid record is **not** evidence of a baseline: a failed full import
     (cases 2 and 3 below) also stores its valid rows;
   * **validated full baseline**: a `satcat_full` request for which all
     eight rules held and whose run ended `completed` or
     `completed_with_warnings` (field warnings never replace a rule
     failure), recorded as such **only** by an outcome row in
     `external_catalog_import_outcomes` (A.6). Only a baseline enables
     the delta (C) and only two baselines can be compared (6.7).
5. **Outcome cases** [approved]. The eight rules decide about the
   baseline; whether individual rows can be processed depends only on
   whether a usable `data` array exists:

   | Case | Condition | Individual rows | Baseline | Run |
   | --- | --- | --- | --- | --- |
   | 1. No usable `data` array | rule 1 or 2 fails (body not a JSON object, no `data`, or `data` not an array) | none can be processed; nothing is registered as an observation or as a rejected row (the import outcome row, A.6, records the failed rules) | no | `failed` |
   | 2. Usable array, invalid metadata | rules 1 and 2 hold, but rule 3, 4, 5 or 6 fails | validated rows registered as observations; rejected rows registered individually (A.7) | no | `failed` |
   | 3. Usable array with invalid or duplicate rows | rule 7 or 8 fails (possibly together with case 2) | valid, unique rows registered as observations; every rejected row (invalid `NORAD_CAT_ID`, and **every** row whose `NORAD_CAT_ID` occurs more than once) registered individually | no | `failed` |
   | 4. All rules hold | rules 1–8 hold | all rows are validated and registered | **yes**, a new validated baseline | `completed` or `completed_with_warnings` |

   A failed full import (cases 1–3): may keep valid individual
   observations, which are never part of a baseline; ends `failed`
   (category `source_error` for rules 1–3 and 6, `validation_error` for
   rules 4, 5, 7 and 8); produces no new baseline; draws no conclusion
   about missing, removed, decayed or renamed objects; leaves an earlier
   validated baseline intact. The delta stays blocked only as long as no
   validated baseline exists at all (C.1).
6. **Durable import outcome: table `external_catalog_import_outcomes`**
   [approved, D9 and D11; concrete schema not approved]. Whether a full
   import produced a validated baseline must be determinable after a
   restart from the database alone; an `ImportRun` status is not enough
   (a run can be `completed` for other reasons, and completed runs carry
   no validation details), and a request row is not the place for it
   (its final state is immutable, 7.1). The outcome is therefore stored
   in a **separate, append-only, immutable table**, proposed name
   **`external_catalog_import_outcomes`** (generic, like
   `external_catalog_comparisons`, so that other catalog sources can use
   it later).

   **Relations** [approved]:
   * every outcome row references exactly one `external_api_requests`
     row (`ExternalApiRequest`): the `satcat_full` request whose response
     was validated; at most one outcome row per request;
   * every outcome row references the `import_runs` row (`ImportRun`)
     that performed the import; it must be the run of that request and
     belong to the same source (schema detail: composite foreign keys or
     an equivalent constraint, as for observations);
   * foreign keys `ON DELETE RESTRICT`; INTEGER primary key; existing
     tables (`import_runs`, `external_api_requests` once created,
     ingestion foundation tables) are **not** extended with outcome
     columns.

   **Content per full SATCAT import** [approved]:
   * the result of each of the eight validation rules (A.3) and whether
     all passed; a rule that could not be evaluated because an earlier
     rule failed (for example rules 3–8 when there is no usable `data`
     array, case 1) is recorded as not evaluated, never as passed;
   * the baseline status: whether this import produced a validated
     baseline (case 4) or not (cases 1–3);
   * the outcome case of A.5 (1–4);
   * the counts of received, individually validated and rejected rows
     (equal to what is registered as observations and rejected rows,
     A.7; empty when no usable `data` array existed);
   * the metadata values needed to re-check the validation afterwards:
     `Total`, `ReturnedRows`, `Limit`, `LimitOffset` as received (only
     when they are valid JSON integers; otherwise recorded as missing or
     invalid, never coerced) and the length of `data`;
   * relevant metadata of the import: the kind (`first baseline` or
     `control import`), the validation rule set version (so later rule
     changes stay traceable), extra metadata keys reported (names only),
     and the database time of registration.

   Never stored: the response body, `data` rows (they are observations
   or rejected rows), credentials, cookies, tokens, headers or URLs.

   **Write moment and immutability** [approved]:
   * The outcome row is inserted in the **same transaction** in which the
     importer finalises the `ImportRun` (`completed`,
     `completed_with_warnings` or `failed`), after all rows have been
     registered and after the request row reached its final status. A
     baseline status "validated" is only possible together with a run
     that ends `completed` or `completed_with_warnings` in that same
     transaction, so no run can carry a baseline while ending `failed`,
     and no baseline exists without a finalised run.
   * The request row is **never** updated afterwards to record the
     validation or baseline result: it became final (`completed`) when
     the response was received, and final request states are immutable
     (7.1).
   * The outcome table is append-only: no UPDATE, no DELETE, enforced in
     the database (constraints and a trigger, as for `import_runs` and
     the request register), not only in application code. A correction
     is never an update; whether and how a correction is recorded is
     open.

   **No outcome row** is written when there is nothing to validate or the
   importer could not finalise the run itself: a `satcat_full` request
   that ended `not_sent`, `transport_error` or `unknown`, and a run
   failed by recovery (`ingestion fail-stale`). Such an import is never a
   baseline: **only an outcome row with a validated baseline status
   counts as a baseline**; absence of an outcome row means "no
   baseline". The request register shows why.

   **Open technical details** (to be decided with the schema, not
   decided here): column list and types; whether the eight rule results
   are eight columns or a constrained structured value, and the exact
   value set (passed / failed / not evaluated); whether the outcome case
   is stored or derived; how the request–run–source consistency and
   "validated only with a completed run" are enforced (composite foreign
   key, trigger or both); indexes for "latest validated baseline per
   source"; whether the delta (`satcat_delta`) also gets an outcome row
   (not required in 3.5.3); whether a separate outcome row is ever
   written for recovered or aborted imports; the correction procedure.
7. **Rejected rows are registered individually and durably** [approved,
   D8; table name approved, D17; schema not decided]. A counter and a
   log line are not enough. Every rejected SATCAT row, of a full import
   or a delta, is recorded in the new table
   **`external_catalog_rejected_records`** next to the existing ingestion
   foundation (columns, foreign keys and constraints to be worked out in
   the implementation design; INTEGER primary key). Every occurrence of
   a duplicate `NORAD_CAT_ID` is a rejected row (case 3 of A.5).
   Functionally it holds:
   * a reference to the originating `external_api_requests` row (and so
     to the run and source);
   * the position of the row in the received `data` array;
   * the `NORAD_CAT_ID` as found, if present (raw, length-limited text);
   * a rejection category (for example missing, invalid or duplicate
     `NORAD_CAT_ID`, row not an object);
   * a sanitized description;
   * a limited excerpt of the source row, enough to investigate the
     rejection later (the row's own fields, values truncated, size
     capped); never the full HTTP response;
   * registration and processing time.

   Never stored: credentials, cookies, CSRF or session tokens,
   authentication headers, the complete response. Rejected rows are kept
   strictly separate from `ExternalRecord` observations: a rejected row
   is never registered as a valid source record, not even partly. The
   run's `records_failed` counter is still updated through
   `register_failed_record`, so foundation counters and the rejected-row
   records agree. Retention: permanent, append-only, like the request
   register.
8. Differences between the new and the stored state never change
   domain records: no `Satellite` is created, changed or deleted, and
   no membership, generation or assignment is touched [approved].

#### B. What a full import does and does not prove

A validated full import shows that **this response** was internally
consistent (metadata, row count, unique identities). It does not prove
that Space-Track's catalog had exactly these rows (the meaning of
`Total` is undocumented), and it does not prove anything about the
period between two full imports.

#### C. Daily delta (change feed, not a completeness check)

1. **Precondition** [approved]: a validated full baseline exists, that
   is, an outcome row in `external_catalog_import_outcomes` with a
   validated baseline status (A.6); stored observations alone never
   satisfy it. Until then the delta refuses to run. A later failed
   control import does not remove an existing baseline (its own outcome
   row records "no baseline", earlier rows are never changed).
2. **Request** [approved]: one per UTC day after 17:00 UTC,
   `class/satcat/FILE/>N`, JSON, request type `satcat_delta`, in that
   day's SATCAT slot.
3. **Bookmark N** [approved]: the SATCAT `FILE` bookmark, separate from
   any GP `FILE` value (different sequences, 16.4). It is derived, not
   stored as mutable state: the highest `FILE` among `satcat` rows
   observed in SATCAT runs that ended `completed` or
   `completed_with_warnings` (rows stored by failed runs do not move the
   bookmark). The value used is stored in the request parameters (7.1)
   and the run parameters at run creation, so every delta is
   reproducible.
4. **Only received rows are processed** [approved]: each received row is
   compared with its stored payload (`created`, `updated`, `unchanged`).
   An object that does **not** appear in a delta gets no new status and
   no finding; absence from a delta means nothing.
5. Rows with `FILE` ≤ N are reported as findings. An empty delta is a
   finding too (for example an upload later than the run), not an
   error; the bookmark then stays unchanged.

What the delta **can** show: the rows the source returns for
`FILE > N`, which per the documented best practice are the records of
the uploads since the bookmark.

What it **cannot** show, and why the uncertainty remains [assumption,
not resolved by the observed response]:

* that **all** changes since N are included: the documentation does not
  state that every change to an existing record raises its `FILE`;
  `FILE` defaults to 0 (a row with `FILE = 0` is never returned by
  `FILE > N`; none was observed in 16.11);
* removals: rows that disappear are never returned by a delta;
* when a row changed: `satcat` has no change timestamp, so a missed
  change cannot be detected or dated from the delta alone.

The delta is "the documented incremental feed", **never** a complete
record of catalog changes. Missed changes can only surface through a
later control import (A) and, in the future, a comparison of two
baselines (6.7).

#### D. Other SATCAT rules

* `CURRENT` is "vestigial … all valid records in this class now have
  'Y' value" [doc-auth] while the column defaults to `'N'` [modeldef]: a
  row with `'N'` is a finding (warning), not a failed record.
* `NORAD_CAT_ID` missing or invalid: failed record (section 4).
* Objects missing from a full import are **not** reported in phase
  3.5.3. The only meaning ever given to absence is
  `missing_from_latest_baseline`, and only by comparing two validated
  baselines (6.7, [future]). It is purely a comparison term: it never
  states that an object was deleted, decayed, became inactive or was
  re-catalogued. This replaces the earlier
  `not_returned_by_source` finding for SATCAT (17.5).
* `satcat_debut` is **not needed**: the full import and the delta both
  include newly cataloged objects. It is kept as an option only.
* `satcat_change` is **not used**: fields confirmed (16.2, V8), frequency
  not documented.

### 6.2 Current GP for an explicit NORAD scope (phase 3.5.4)

* At most **one `gp` query per hour**, at a minute chosen randomly once
  per installation **between 10 and 20 minutes before or after the
  hour** (allowed minutes 10–20 and 40–50): "between 10-20 minutes before
  or after the hour. For example, 09:19/09:48 is ok, but 09:00/09:30 is
  not" [doc-auth]. This replaces "not at :00/:30 with a margin".
* Query: `class/gp/NORAD_CAT_ID/<comma list>/format/json`, optionally
  with `decay_date/null-val/epoch/%3Enow-10` [doc].
* Scope: an explicit list of NORAD catalog numbers in the source
  configuration (no name patterns: an import filter is an operator
  choice, not an identification). Open question V9: whether a scope that
  needs several comma-list requests in one run counts as one "GP query"
  under the 1/hour guideline. Until answered, the scope is limited to
  what fits in **one** request (URL length, V6). 3.5.2a did not answer
  V9; the documentation only says to combine queries with comma lists
  instead of "hundreds of individual" queries [doc-auth].
* `CREATION_DATE/%3Enow-0.042` (the documented hourly delta, "now minus
  about one hour") is an option for later; it does not change the
  request count.
* No checkpoint is needed: each run fetches the current state; element
  sets already stored become `unchanged` observations, new ones `created`
  records.

### 6.3 Why periodic GP is not a complete history

`gp` returns only the newest element set per object [doc]. When an object
receives two or more element sets between two hourly runs, only the last
one is seen; the earlier ones are never collected by the periodic import.
Runs that fail or are skipped widen that gap. The periodic GP import is
therefore a **sampled** history, adequate for the current orbital state
and coarse trends, not for complete element-set histories. Completing a
history requires a one-time `gp_history` collection per object (6.4) or
the bulk files (6.5). Stored data records which run observed it, so a
gap is visible (`retrieved_at`, import runs) and never silently filled.

### 6.4 One-time per-object history via the API (phase 3.5.5, separate approval)

* `class/gp_history/NORAD_CAT_ID/<comma list>/format/json`, run with
  `trigger_type = historical`, for a **small** set of objects only.
* Each object's history is downloaded **once**: "Once you download an
  object's history, you need to store it on your own servers; do not
  download it again" [doc-auth]. Queries must combine a NORAD list **and**
  a short epoch range ("/epoch/2026-01-01--2026-01-03/") to avoid "Query
  range out of bounds" errors [doc-auth]; one object's history is
  therefore several requests, each counted by the limiter.
* **Ledger semantics (3.5.2a correction).** A ledger derived only from
  *completed* runs is unsafe: a request that succeeded while storage or
  processing failed would look "not downloaded", and a retry would
  download it again. Instead:
  1. before each request the ledger records the object(s) and epoch
     range as `requested` (committed before the request is sent);
  2. the raw response is stored durably (immutable payloads, or a raw
     response archive keyed by request) **before** the entry becomes
     `stored`;
  3. an entry left in `requested` (crash, storage error, unknown outcome)
     is **never retried automatically**; it is reported and needs an
     explicit operator decision, recorded with reason.
  The ledger needs persistent state that the current foundation does not
  have (section 15, D3); it is designed before 3.5.5, not now. D3 is an
  **open decision for phase 3.5.5** (section 17): the steps above and
  the states proposed in 16.8 are input for it, not approved design. Its
  binding constraint: once a history download may have taken place,
  that history is never downloaded again automatically. Every
  `gp_history` request also goes through the request register (7.1).
* Whether a retry after a failed request counts against "1 / lifetime"
  remains unknown (V10); the design treats any sent request as a
  download.
* Large sets (many objects or long periods) go to 6.5 instead [doc].

### 6.5 Future bulk-file path (design only, not implemented)

* Source: the yearly ZIP files on the cloud storage site linked from the
  GP_HISTORY row [doc]. Location, file format, coverage, update cadence,
  checksums and licence of these files are **[unverified]** (V11). The
  documentation calls them "TLEs bundled as zip files by year", so the
  files may be TLE/3LE text without `GP_ID`, `CREATION_DATE` or OMM
  metadata.
* Separate data source `spacetrack_gp_history_files`; no API calls, no
  shared rate budget, no blocking of hourly GP runs.
* Files are downloaded manually by an operator (not by the application),
  then registered by path, SHA-256 and size in the run parameters, so a
  run is reproducible and verifiable against the original file.
* Entity type depends on V11: if the rows are OMM with `GP_ID`, they map
  to `gp` identities (possibly in the `spacetrack` source, decided then);
  if they are TLEs, a separate entity type (e.g. `tle_history`) with a
  deterministic identity (`NORAD_CAT_ID` + epoch + line checksums). Raw
  lines are stored as received.
* Requires a **bulk registration path** (batched inserts with
  `ON CONFLICT DO NOTHING`, one run lock per batch) because
  `register_payload` costs a run lock plus several queries per record.
  At "over 220 million records" (GP_HISTORY guideline row, [doc-auth];
  the FAQ still says "over 138 Million") a full import is also a storage
  decision (order of magnitude 250–400 GB including indexes) and an
  INTEGER-key check (records and observations stay below 2.1 billion,
  but with limited margin over decades). Scope (all objects or selected
  objects and years) is a separate decision.

### 6.6 Errors, retries and recovery

**Scope** (D10, 17.7): the error and retry rules of this section are
**Space-Track rules** and apply only to requests of the Space-Track
sources. Launch Library 2 keeps its existing error mapping and its
existing in-client retry and 429 behaviour (7.2); only the recovery
rule at the end of this section and the generic register rules of 7.1
(a new attempt is a new row, `unknown` is never resent) are shared by
all sources.

**Error handling** [approved]:

* Every failure is mapped to an internal category. A failure that fits
  no known category is `unknown_error`: the current import stops
  immediately, there is no automatic retry, the description is recorded
  redacted, and an administrator reviews the failure before a new
  attempt is possible.
* Categories are recorded on the request row (7.1) and on the run. The
  existing `import_runs.error_category` allows only the foundation's
  list (`configuration`, `authentication`, `network`, `rate_limit`,
  `source_error`, `parse_error`, `validation_error`, `database_error`,
  `interrupted`, `internal_error`) and has **no** `unknown_error`.
  Decided [approved]: the existing constraint is **not** changed. The
  request row carries the precise category `unknown_error`; the run ends
  with `internal_error`. The two are linked through the request's run
  reference, so the precise cause stays traceable.
* **Request error categories** [approved, D15]: the request row uses
  exactly the run categories listed above plus `unknown_error`; no other
  value is allowed. This vocabulary is shared by all sources.

**Retries** [approved]:

* A new attempt is only made when the failure category and the
  Space-Track rules allow it, and it never bypasses a frequency limit:
  it goes through the gate (7.1) like any request.
* Every new attempt gets its own request row; earlier rows stay. The
  new row references the earlier attempt (`retry_of_request_id`) and
  states why it was made (`retry_reason`, 7.1) [approved, D15].
* **No automatic retry** after: an authentication failure or unclear
  authentication outcome (8.1); an `unknown` request or an
  `unknown_error`; a rate-limit or suspected throttling response; a
  transport error where it is unclear whether the server received the
  request.
* An administrator may explicitly start a new attempt when it is safe
  and allowed, for example a new run with `retry_import_run` (identical
  parameters, as in LL2; idempotent through record identity, payload
  hash and the `duplicate` outcome).
* **Phase 3.5.3 performs no automatic retries of Space-Track requests
  at all** [approved, final; scope clarified by D10]. A failed request is
  recorded; a new attempt requires an explicit
  administrator action, gets its own request row, and is subject to all
  rate limits and Space-Track frequency rules. No new attempt may be
  used to get around an uncertain outcome (`unknown`, a possibly
  delivered `transport_error`): those count as sent. This also covers
  the case the general rules would allow (a transport error that
  provably did not deliver the request, such as a DNS failure).
  Deferring a request that has not been sent yet until an account window
  allows it (7) is not a retry.

**Class rules apply to new attempts**: a SATCAT attempt on the same UTC
day is only possible when the earlier SATCAT request of that day is in a
non-counting state (`not_sent`, or a transport error that provably did
not deliver it). A GP attempt waits for the next allowed hour slot
(3.5.4). A new run never repeats a login automatically; it has its own
single login attempt (8.1) and is refused while an authentication block
is active. `gp_history` is never repeated automatically (6.4, D3).

**Recovery** (all sources, including LL2) [approved, D16, D18]: crashed runs
are failed with `ingestion fail-stale`; their request rows are recovered
as in 7.1 (`planned` → `not_sent`, `sending` → `unknown`), in the same
transaction that fails the run, with the lock order **account scope →
source (only if needed) → `ImportRun`** (7.1, "Recovery"). A run is
stale by one definition shared with the gate (D18): its heartbeat is
missing or older than the central stale threshold, measured with the
PostgreSQL clock. Request rows left in `planned` or
`sending` by runs that have **already ended** are recovered the same way
(the recovery backstop, 7.1). Until recovery has happened, a request
that counts as unresolved (7.1 step 5) blocks new requests of every
source of that account scope (7, 7.3). Recovered requests are never
resent automatically: an `unknown` row keeps counting, and a new
attempt is a new row under the rules above. No outcome row (6.1 A.6) is
written by recovery.

**Nothing is deleted**: element sets or catalog objects that disappear
are never removed; for SATCAT the only future meaning of absence is
`missing_from_latest_baseline` (6.7).

### 6.7 Comparison of validated baselines ([future], outside phase 3.5.3)

**Scope decision** [approved]: comparing SATCAT baselines is future
architecture. It is **not implemented in phase 3.5.3**; neither the
comparison logic nor any of its tables. Phase 3.5.3 only has to keep
what such a comparison will need: validated baselines recognisable as
such (6.1 A.4, through `external_catalog_import_outcomes`, A.6), and
every row stored as an immutable observation. How a future comparison
references its two baselines (for example through their outcome rows)
is part of its own design [future].

Approved principles for the future design:

* Every comparison uses exactly **two validated full baselines** of the
  same source; never a delta, never a failed full import, never stored
  state that did not come from a baseline.
* Three kinds of difference are distinguished: **new** objects (in the
  later baseline only), **changed** objects (in both, different content)
  and **missing** objects (in the earlier baseline only).
* A missing object only ever means `missing_from_latest_baseline`. It
  does **not** mean deleted, decayed, inactive or re-catalogued.
* No `Satellite` record is created, changed or deleted automatically,
  and no membership, generation or assignment is touched. Differences
  are input for a separate, future identification and review workflow.
* A generic table **`external_catalog_comparisons`** (name approved)
  records comparisons. Individual differences are stored separately, so
  that they can be searched by NORAD object, kind of difference and date.

Not decided [future]: columns, keys, constraints, the table for
individual differences and its name, how "changed" is defined (payload
hash or selected fields), retention, and the review workflow. These are
designed and approved in their own phase.

## 7. Rate limiting

The strictest applicable limit wins. All limits in the table below are
documented Space-Track rules (section 2, 15); no limit is invented here.
They are the **Space-Track policy** and apply only to requests of the
Space-Track sources; they are never applied to Launch Library 2 or any
other source (D10, 7.2). The generic part, shared by all sources, is the
request register, the gate and the counting rules of 7.1; every source
configures its own account windows and class rules.

| Layer (Space-Track) | Rule | Enforcement [approved] |
| --- | --- | --- |
| Account | < 30 requests per minute, < 300 per hour [doc]; configured lower (default 20/min, 200/h) for margin | Sliding windows over `external_api_requests` (7.1) of the Space-Track account scope (7.3), checked under the account-scope lock with `clock_timestamp()` in the transaction that moves a request to `sending` (the gate) |
| Class | GP 1/hour; SATCAT 1/day; SATCAT_DEBUT 1/day [doc]; `modeldef` once per script run at most [doc-auth] | Class slot and minimum interval in the same transaction (7.1); for 3.5.3 only SATCAT is used |
| Per object | GP_HISTORY: an object's history is downloaded once ("1 / lifetime") [doc] | Not a time window; part of decision D3 (phase 3.5.5) |
| Schedule | GP: random fixed minute in 10–20 or 40–50; SATCAT/SATCAT_DEBUT: after 17:00 UTC [doc-auth] | Same transaction; refuses outside the window |
| Accounts | One account; no use of several accounts to circumvent limits [doc] | One credential pair in the environment; no alternative route; one Space-Track account scope (7.3) for every Space-Track source |
| Authentication | No login while an authentication block is active (8.1) | Same transaction |

An import run is not one request: login, the session check (`whoami`),
logout, every comma-list chunk, every page and every new attempt are
separate HTTP requests and all count towards the account limits. An
in-process limiter forgets them when the process ends, and `import_runs`
has no request count, so neither can enforce "30/min, 300/h" across runs
or concurrent CLI invocations; using `import_runs` as a proxy is
rejected.

Behaviour [approved]:

* A request that would exceed a limit is **refused or deferred**. For
  account windows the client may wait until the window allows it, within
  the run's time budget; a class limit or schedule window always
  refuses (the run ends, nothing is queued).
* When earlier requests or their status cannot be determined reliably
  (an **unresolved** request as defined in 7.1 step 5: a `sending` row
  whose run is no longer `running` or has a stale or missing heartbeat,
  not yet recovered; or a failure to read the register), **no new
  request is sent**. A `sending` row of a healthy running run is in
  flight, not unresolved: it counts towards the windows but blocks
  nothing (D16).
* The response to exceeding a limit is not documented (V12): any
  unexpected throttling response ends the Space-Track run with
  `rate_limit`; no automatic retry (6.6). (LL2 keeps its own documented
  429 handling, 7.2.)

The first two behaviour rules (refuse or defer; no request while the
register is unreliable) belong to the shared gate and apply to every
source; the class, schedule and throttling rules are Space-Track
policy.

There is no scheduler; runs are started by the CLI or an external
scheduler (cron), which these checks keep within the guidelines however
often it is invoked.

### 7.1 Request register `external_api_requests` (decision D2)

**Status** [approved]: the table name, its responsibilities, relations,
invariants, state transitions and retention are approved, together
with the details decided in the eighth step (D15, D16, 17.11): the
account scope on every request, the retry reference and its reasons,
the error-category vocabulary, the class-slot backstop per account
scope, the definition of an unresolved request, the run-lock mode and
recovery including the backstop for finished runs. The concrete schema
(column types, indexes, exact constraint definitions, trigger code,
migration) is **not** approved yet; items marked "schema detail" are
still to be reviewed in the implementation design. Nothing exists in
the code base yet.

**Responsibility.** One row for every planned external API request of
any source, written before the request is sent. The register holds
request metadata only; the source data itself stays in the existing
immutable ingestion tables (`external_records`, payloads,
observations), and the validation outcome of a full catalog import in
`external_catalog_import_outcomes` (6.1 A.6). Existing tables and
`Source` relations are not changed; the one exception is the deferred
constraint trigger added to `external_data_sources` (7.3, decision 45),
which leaves its structure, columns, keys, constraints, data and
existing triggers unchanged.

**Mandatory for every external source** [approved, D10]. From phase
3.5.3 on, **no** external API request of **any** data source is sent
without a row in this register that passed the gate: Space-Track, the
existing Launch Library 2 integration (adapted in 3.5.3, 7.2) and every
future source. There is no exempt source and no exempt request kind:
auxiliary requests (login, session check, logout, rate-limit status
queries such as LL2 `/api-throttle/`), pages, follow-up URLs, detail
requests and every new attempt within a client are registered as well.
A source that does not make external API requests (for example the
operator-supplied bulk files of 6.5) has no rows.

**Shared versus source-specific** [approved, D10]:

| Shared by all sources (one implementation) | Configured or implemented per source |
| --- | --- |
| the table, its invariants, state machine, recovery and retention; the account scopes `external_api_account_scopes` (7.3); the gate (account-scope lock, `clock_timestamp()` after the lock, `planned` → `sending`, commit before sending); the counting rules per status; the refusal when the register is unreliable; the mechanism for account-wide sliding windows | the window values of each account scope; request classes and types and their parameter allowlists; class slots, minimum intervals and schedule windows; whether a request class counts towards the account windows; authentication rules; error mapping and in-client retry behaviour |

*Annotation (D28, decision 111; 17.23).* "The window values of each
account scope" and "whether a request class counts towards the account
windows" are configured once per account scope, in a scope-wide
configuration (`ScopeRequestPolicy` in the implementation design 5.3),
not per source, so that two sources of one scope cannot use different
values for the same account-wide limit; they are not stored in the
scope table. Source-specific rules (classes, types, parameters, class
slots, schedule windows, authentication rules) stay per source.

* **Account scope** [approved, D12, 7.3]: account-wide windows count
  every request in a counting state of every source assigned to the
  same account scope in `external_api_account_scopes`. Every source
  belongs to exactly one scope; several sources may share one.
  Space-Track has its own scope; its windows count only Space-Track
  requests. Each LL2 scope has its own windows (if configured),
  counting only requests of the LL2 sources in that scope. Requests of
  one scope never count towards another scope's limits.
* **Space-Track policy is never applied to another source**: the
  Space-Track account values, class slots (SATCAT per UTC day, GP per
  hour), schedule windows (after 17:00 UTC, minutes 10–20/40–50), the
  authentication block (8.1), one login per run and the "no automatic
  retries" rule of 6.6 apply only to the Space-Track sources.
* A source is assigned to its account scope explicitly (never derived
  from a URL or host), through the link table
  `external_data_source_account_scopes` (decision 44, 7.3), and
  the gate serialises a scope by locking the scope row (D12, 7.3).

**Required content** [approved]:

| Content | Requirement |
| --- | --- |
| Identity | own unique INTEGER primary key |
| Source | reference to `external_data_sources` (NOT NULL, no cascade delete) |
| Run | reference to the `import_runs` row it belongs to (NOT NULL: every request happens inside a run); the run must belong to the same source (schema detail: composite foreign key as used by observations) |
| Account scope [approved, D15] | reference to the account scope the request was gated under (NOT NULL); it must be the scope linked to the request's source in `external_data_source_account_scopes` (7.3; schema detail: composite foreign key to the link table or an equivalent constraint). Stored on the row, so the request stays attributed to the scope it was counted in |
| Request class | grouping used by the limits, e.g. `satcat`, `auth` (later `gp`, `gp_history`); for LL2 `ll2_api` and `ll2_throttle_status` (7.2) |
| Request type | the specific purpose, e.g. `satcat_full`, `satcat_delta`, `login`, `session_check`, `logout`; for LL2 the seven types of 7.2 |
| Parameters | structured JSON with **safe** values only, validated against an allowlist per request type: NORAD selections, date filters, the SATCAT `FILE` bookmark, mode flags; for LL2 the approved allowlist of 7.2 (validated filters, `limit`/`offset`, public launch UUIDs). Never credentials, API keys, cookies, tokens, headers, base URLs or hosts, complete URLs or raw query strings (also not a validated LL2 `next` URL) or bodies |
| Status | see the state machine below |
| Timestamps | creation (planning), start of sending, end (outcome known); database clock |
| HTTP status | the status code when a response was received, else empty |
| Error category | one of the approved request error categories: the run categories of 6.6 plus `unknown_error` [approved, D15] |
| Error description | short, redacted text through the existing redaction layer; never response bodies |
| Possibly delivered | for `transport_error` only: whether the request may have reached the server; decides whether the row counts (state machine below); schema detail whether column or derived |
| Retry reference [approved, D15] | `retry_of_request_id`: for a new attempt, the request row of the previous attempt (same source; schema detail: composite foreign key); an attempt has **at most one direct follow-up attempt**, so retries form a linear chain without branches [approved, D19]; the chain, the retry reason and the allowed status of the previous attempt are enforced in the database [approved, D22]; `retry_reason`: why the attempt was made, one of `network_error`, `http_5xx`, `after_rate_limit_wait`, `administrator`. Both set for a new attempt, both empty for a first attempt |
| Class slot | for classes with a "once per slot" rule (SATCAT: the UTC day), the slot the gate assigned; empty for other classes (schema detail: column or derived) |
| Records received | number of records in the response, when available, written only in the transition to the final state and never afterwards. The validation and baseline result of a `satcat_full` request is **not** stored here: it is in `external_catalog_import_outcomes` (6.1 A.6), which references the request |

Never stored [approved]: passwords, API keys, cookies, CSRF or session
tokens, authentication (`Authorization`) or `Set-Cookie` headers,
sensitive URLs (with credentials or tokens), complete request bodies
(the login body holds the password) or response bodies, the `whoami`
`identity`.

Decided in the eighth step (D15, 17.11), no longer open: the request
records its account scope; a new attempt references the previous one
with a reason from the approved list; the error categories are the run
categories plus `unknown_error`; the class-slot backstop is keyed on
the account scope (below).

Schema details still to review in the implementation design: column
types and exact constraint definitions; whether the class slot and
"possibly delivered" are columns or derived; the exact lifecycle
checks per status; response size; whether "records received" is a
column at all (it may be left to the outcome table and the run
counters); indexes; the mapping of individual HTTP-client exception
types to the outcome classes below (the classification principle is
decided by D19, "Classification of request outcomes"; the mapping per
exception type is an implementation and test item).

**State machine** [approved]:

```text
planned ──► sending ──► completed        (response received)
   │           ├──────► transport_error  (no complete response: DNS, connect, TLS, timeout, reset)
   │           └──────► unknown          (recovery: stuck in sending; or the client cannot establish the delivery status, D19)
   └──────► not_sent                     (recovery or abort before sending started)
```

| Status | Meaning | Counts for limits |
| --- | --- | --- |
| `planned` | registered, provably not yet sent | **no**, as long as sending has provably not begun |
| `sending` | sending has started; outcome not yet known | **yes** |
| `completed` | a response was received and recorded (any HTTP status; a 4xx/5xx response is `completed` with its status and an error category) | **yes** (it was sent) |
| `transport_error` | a transport failure was recorded | **yes when the request may have been delivered** (timeout or reset after writing, unknown point of failure); no when delivery provably did not happen (DNS failure, connection refused before any byte was sent) |
| `unknown` | the delivery status cannot be established reliably: after recovery (the row was stuck in `sending`), or recorded by the client when an error occurred during sending that it cannot classify (D19) | **yes** |
| `not_sent` | provably not sent | **no** |

Rules [approved]:

* The row is inserted and **committed before** the HTTP request is sent.
* No byte is sent before the transition to `sending` is committed.
* Once `sending` is recorded, the row can **never** become `not_sent`.
* Recovery of a dead process: `planned` → `not_sent`; `sending` →
  `unknown`. Recovery runs only for runs that are no longer alive (the
  stale-run rule of D18, or runs that have already ended), never for
  a live process ("Recovery" below).
* `unknown` requests are **never** repeated automatically: neither the
  client nor recovery resends the request of an `unknown` row. Whether a
  later run may request the same data is a source rule: for Space-Track
  the class slots, 6.6 and D3 decide; for LL2 a later run, started as
  before (manually or by an external scheduler), is a new run with new
  rows, not a repetition, and the `unknown` row keeps counting in the
  windows.
* A new attempt is always a **new row**; earlier rows stay as they are.
  This holds for administrator-started attempts and for the automatic
  in-client retries a source may still have (LL2, 7.2): each attempt
  passes the gate separately.
* Final statuses (`completed`, `transport_error`, `unknown`, `not_sent`)
  are immutable. The implementation must enforce the allowed transitions
  transactionally, in the database (constraints and an update trigger,
  as for `import_runs`), not only in application code. Allowed
  transitions: `planned` → `sending` or `not_sent`; `sending` →
  `completed`, `transport_error` or `unknown`; nothing else. The
  identity of a row (source, run, account scope, class, type,
  parameters, retry reference) never changes.
* **Append-only protection** [approved]: rows are never deleted;
  DELETE and TRUNCATE are refused in the database (as for the immutable
  foundation tables), not only by the absence of a delete path.
* **No unfinished registrations** [approved, D15]: every request that
  reached `sending` is finalised by the client, also when an unexpected
  error occurs between sending and recording the outcome (for example
  in a `finally` path): `completed` when a response was received,
  otherwise `transport_error`, counted as possibly delivered when it is
  not certain that nothing was delivered. A row the client could not
  finalise (process killed) is left to recovery, which makes it
  `unknown`. Refined by D19 (below): an error the client cannot
  classify at all is recorded as `unknown`.

**Classification of request outcomes** [approved, D19, 17.12]. The
client classifies every attempt conservatively:

* **`not_sent`** only when it is provable that the request was not
  sent. Because a row in `sending` can never become `not_sent` (rule
  above), this applies to rows that never reached `sending`: a gate
  refusal, an abort before the gate commit, recovery of a `planned`
  row. A row already in `sending` whose request provably did not leave
  the client is recorded as `transport_error` that was **not**
  delivered (it does not count).
* **`transport_error`** when sending may have taken place but no
  reliable response is available, that is, **before response headers
  were received** (for example a timeout or reset while sending or
  while waiting for the response), recorded as possibly delivered
  unless non-delivery is proven.
* **`completed`** as soon as the response headers (status line and
  headers) have been received [approved, D22], also when **reading or
  decoding the body fails afterwards** (for example a read timeout, a
  reset or a decoding error during the body). Such a body failure is
  recorded **separately** on the row (a body-outcome field next to the
  status, plus the error category and a redacted description) and is
  never recorded as `transport_error`; the source handles the error as
  before (an LL2 read failure is still retried as a network error,
  7.2 item 10).
* **`unknown`** when the delivery status cannot be established
  reliably: recovery of a `sending` row, or an error during sending
  that the client cannot classify.

There is no general assumption that all exceptions of the HTTP library
mean the same. An unknown exception type is never recorded as
`not_sent` and never as "not delivered". The mapping of individual
exception types to these classes is an implementation and test item
(implementation design, section 9). The classes do not change how a
source handles the error (LL2 retries and run categories, 7.2 item 10).

`failed` is **not** a request status: it is the status of an
`ImportRun`. A run that fails can contain requests in any final state.

**Retention** [approved]: rows are kept permanently. No row is deleted
or overwritten; a correction is a new row or event. No delete path
exists, and foreign keys use `ON DELETE RESTRICT`.

**Concurrency and transactions** [approved]. A check of the form "read
the last request, then send" is not safe: two processes can both read
and both send. Therefore:

The **gate** is the transition `planned` → `sending`, and it always runs
in this order [approved]:

1. Start a transaction.
2. Take the database lock on the **account scope** of the request's
   source: `SELECT … FOR UPDATE` on its row in
   `external_api_account_scopes` (D12, 7.3). Because every source of
   the scope takes the same row lock, the gate serialises all requests
   of all sources that share the scope, and not only those of one
   source. The lock lives in PostgreSQL, so it holds across processes
   and after restarts. The source's own `external_data_sources` row
   lock keeps its existing role (one active run per source, as in the
   LL2 importer); whether the gate additionally locks the source row is
   open (7.3), and if it does, always in the order scope row first,
   then source row. The gate runs in its **own** transaction, separate
   from the importer's data transactions: the importer must not hold
   the source lock or the scope lock in an open transaction while it
   calls the gate, and a rollback of imported data never removes or
   changes request rows.
3. Read the current time with `clock_timestamp()`, **after** the
   account-scope lock is held. Not `now()`: in PostgreSQL `now()`
   returns the start time of the transaction, which can be earlier than the moment the lock was
   obtained and would make the window check too lenient. Never the
   application clock.
4. Check the limits configured for this source and its account scope:
   the account windows of the **scope** (shared by all its sources) and,
   where the source defines them, the **source- and class-specific**
   rules: class limits (slot and minimum interval), schedule windows and
   an authentication block. For Space-Track these are the rules of 7 and
   8.1; for LL2 only the LL2 configuration of 7.2. A source's rules are
   never evaluated for another source, also not for another source in
   the same scope.
5. Check the registered requests of the account scope: count the rows of
   all sources of the scope in a counting state whose start of sending
   lies within each configured window (for Space-Track 60 s and
   3,600 s) of the time read in step 3, and refuse if any row of the
   scope is **unresolved**, because that makes the count unreliable (7).

   **Definition of an unresolved request** [approved, D16]: a request
   row in `sending` whose `ImportRun`
   * is no longer `running` (it ended, or was failed, while the row
     stayed `sending`), or
   * is still `running` but has a **stale heartbeat**: its last
     heartbeat is older than the stale threshold, or it has **no
     heartbeat at all** (a missing heartbeat counts as stale).

   The stale threshold is the **same threshold `ingestion fail-stale`
   uses** to decide that a run is stale: one central setting in the
   application configuration (default 30 minutes), with no
   per-invocation override [approved, D18]. Heartbeats are written with
   the PostgreSQL clock and compared with `clock_timestamp()`, so the
   gate and recovery never
   disagree about whether a run is alive. A `sending` row of a healthy
   running run (recent heartbeat) is **in flight**: it counts towards
   the account windows like every counting row, but it does **not**
   block other requests. Two healthy runs in one scope (for example the
   two LL2 development sources) can therefore send in turn without
   refusing each other. A `planned` row is never unresolved: it does not
   count and blocks nothing until recovery or its run moves it to
   `not_sent`. How the gate reads the run status and heartbeat (join in
   the gate query) is an implementation detail; it is read in the gate
   transaction after the scope lock and evaluated against the time of
   step 3.

   **Own run** [approved, D19]: in the same transaction the gate checks
   that the request's own `ImportRun` is still `running`. If it is not
   (the run has ended or was failed, for example by `fail-stale`, while
   its process continued), nothing is sent, the row becomes `not_sent`,
   and the refusal carries the reason `import_run_not_running`. This is
   an internal error of the requesting process, not a rate-limit
   refusal (7.2 item 8).
6. Set the request from `planned` to `sending`, with that time as its
   start of sending.
7. Commit.
8. Only then send the HTTP request. The lock is released at commit and
   never held during the HTTP call.

*Annotation (D28, decisions 97–99, 111; 17.23).* The step numbers above
list the parts of the gate; they are not the precedence of its checks
(the own-run check of D19 is described within step 5, yet decided first).
The precedence is fixed by decision 111: (1) own request still
`planned`; (2) own run `running`, else `import_run_not_running`; (3)
unresolved requests, else the D13 refusal; (4) hard refusals of the
source policy, in the order (a) `extra_refusal` (for Space-Track: the
authentication block and one login per run), (b) `schedule_allows`
(schedule windows), (c) `class_slot` (D29, decision 112; 17.24); (5)
account windows, `DEFER`. The first applicable check decides; a refusal always takes
precedence over a deferral. Only the gate checks the own run; planning
does not (decision 99). Every gate transaction starts with a lock
timeout per lock acquisition (decision 97); a timeout fails closed and
the gate is not retried automatically. A `DEFER` is followed by a new
gate call for the same `planned` row, which is no retry (decision 98);
the wait is `until − now`, both from the gate's database clock, never
measured against the application clock (17.24). The hooks of step 4
only read; the gate itself makes the decision (implementation design
5.1.1).

`planned` does not count; the transition to `sending` counts and is the
moment from which the request is treated as possibly sent. Because
`planned` rows do not count, planning (inserting the `planned` row) may
happen earlier in its own transaction; correctness comes from the gate,
where every counting row is visible and the account-scope lock
serialises competing processes, also across sources of the same
scope. A refused gate leaves the row `planned` (or the run moves it to
`not_sent` when it gives up), never `sending`.

**Run lock and register transactions** [approved, D16]. The register
writes its rows (planning, gate, finalisation) in short transactions of
its own, separate from the importer's data transaction (step 2). Each
insert of a request row checks its foreign key to `import_runs`, and in
PostgreSQL that check takes a `FOR KEY SHARE` lock on the run row.
Fact from the current code: the existing
`ExternalDataSourceService._lock_import_run` locks the run row with
`FOR UPDATE` and keeps it until the importer commits, and the LL2
importer makes HTTP calls after `register_payload` /
`register_failed_record` without committing first (lookup batches, the
scope check). `FOR UPDATE` conflicts with `FOR KEY SHARE`, so the
register's separate session would wait for the importer's own
transaction: a hang that PostgreSQL cannot detect as a deadlock.
Decided:

* `_lock_import_run` locks the run row with **`FOR NO KEY UPDATE`**
  instead of `FOR UPDATE` (in SQLAlchemy `with_for_update(key_share=True)`,
  an implementation detail). This is a change to existing generic
  service code, not to any table.
* `FOR NO KEY UPDATE` conflicts with itself, so writers of the **same**
  `ImportRun` (payload registration, failed records, heartbeat,
  completion, failure, `fail-stale`) stay serialised exactly as before.
* It does not conflict with `FOR KEY SHARE`, so registering requests
  from a separate session never waits for the run lock. The run's key
  is never updated, so nothing that `FOR UPDATE` protected is lost.
* The LL2 commit pattern (one commit per window or lookup batch) is not
  changed for this. It is changed separately, and only in the lookup
  batch, for heartbeat visibility (D21, 7.2 item 11).

**Run timestamps and heartbeats** [approved, D18, D21]. `started_at`,
`heartbeat_at` and `completed_at` of every `ImportRun` are set from
the PostgreSQL clock (`clock_timestamp()`), read by the writing
transaction after it holds the run lock. The existing checks stay
valid: a heartbeat only moves forward, and `completed_at` is never
earlier than `started_at` or the last heartbeat, also if the database
clock steps back. A heartbeat is **committed and visible to other
transactions before every potentially long HTTP wait**: before each
HTTP attempt, periodically while a response body is read, and while
waiting (the existing heartbeats during rate-limit waits). It is
written by the importer's **own** session and only at a safe commit
boundary: when that session has no uncommitted data and holds no row
lock, so a heartbeat commit never commits half of a data transaction
and never competes with the importer's own `ImportRun` lock. A second
session is never used to write a heartbeat while the importer may hold
the run lock (that would wait on the importer itself). The safe
boundary is guaranteed by the importer's structure and guarded in the
database by the transaction-id check `pg_current_xact_id_if_assigned()`
[approved, D24]: `NULL` means no transaction id has been assigned in
the transaction (no row written, no row lock taken), and allows the
heartbeat; any other result refuses it, conservatively. The check is
not an exact detector of uncommitted writes or locks: an id stays
assigned for example after a write that was rolled back to a
savepoint, so a safe heartbeat can be refused; a refusal stops the run
with `internal_error` instead of risking a partial commit. The
register therefore requires **PostgreSQL 13 or later**, checked at
start-up [approved, D24]; the repository documents PostgreSQL 16 for
development and tests and declares no general minimum version.
*Replaced 2026-12-23 by the PostgreSQL 16 policy (17.31): PostgreSQL 16
is the only officially supported database version of the first release;
the function is available there. Its availability from PostgreSQL 13 is
a fact about the function, not a support requirement.* The
stale threshold must be at least **twice** the configured maximum gap
between two committed heartbeats; a start-up check refuses any
configuration that does not meet this [approved, D24]. That maximum is
made reliable by three bounds [approved direction, D25]: a total
deadline per HTTP attempt until the response headers arrive (HTTP
timeouts alone apply per operation, so a server answering slowly but
always just in time could stretch the wait without limit; the body
stays covered by progress heartbeats); a bounded wait for the
account-scope lock, where a timeout fails closed and never leads to an
HTTP request; and bounded database phases, with additional heartbeats
only at safe transaction boundaries (before each data transaction,
read phase and final transaction) and without changing commit
boundaries, run outcomes, checkpoints or the meaning of partially
stored observations. The start-up check accepts a configuration only
when the bound recomputed from these parts fits half the stale
threshold. Values, mechanisms and the new failure causes they bring
(a run that fails on a lock or database time limit where it would
otherwise wait) are separate open decisions (O-32a … O-32h,
implementation design 6.11); *annotation (D28, 17.23):* decided since are
the lock timeout of 10 s per acquisition, the HTTP deadline of 190 s
including the watchdog, connect 10 s and read 30 s, the initial
budget of 150 s and the acceptance of gaps as a monitored risk; still
open are among others the scope of the watchdog (O-32i), the importer
lock timeout and the classification of an expired deadline (*decided
since, 2026-12-23: the scope, O-32i, by WB-13, the importer lock timeout,
O-40, by WB-5 and WB-6, and the classification, O-32c, by WB-16; 17.30*); Python work that cannot be interrupted,
such as decoding a large response body, is not yet bounded (accepted as
a monitored operational risk, D28 decision 106). The
PostgreSQL behaviour of the transaction-id check, of `lock_timeout` and
of the time limits is to be proven by tests.

**Recovery** [approved, D16]. `ingestion fail-stale` recovers request
rows together with their run:

1. Find a stale run and its account scope (through the source's link,
   7.3) without taking locks.
2. Lock the **account-scope row** first (`FOR UPDATE`), then the
   source row only if a future step needs it (not needed in 3.5.3),
   then the **`ImportRun`** row with **`FOR NO KEY UPDATE SKIP LOCKED`**
   [approved, D18], and check again under the locks, with a fresh
   `clock_timestamp()`, that the run is still `running` and stale (D18:
   missing heartbeat or heartbeat older than the central threshold). A
   run that is locked by a live writer, already ended, or no longer
   stale is skipped.
3. In the same transaction: fail the run (category `interrupted`, as
   today), move its `planned` rows to `not_sent` and its `sending` rows
   to `unknown`, and commit. Each run is handled in its own
   transaction.

The lock order is **account scope → source (if needed) → `ImportRun`**:
any transaction that needs more than one of these locks takes them in
this order, and the gate itself takes only the scope lock, so recovery
and the gate cannot deadlock. Double recovery is prevented because
every recovery step re-checks the run and request status under the
locks and only changes rows that are still open; two workers are
serialised per scope and skip runs locked by each other. Whether the
PostgreSQL lock interactions behave as described is still to be proven
by tests (implementation design, section 6.6).

**Recovery backstop**: request rows that are still `planned` or
`sending` although their run has **already ended** (`completed`,
`completed_with_warnings` or `failed`, for example because a process
died between finalising the run and finalising a request row) are
recovered the same way, under the scope lock: `planned` → `not_sent`,
`sending` → `unknown`. Until then such a `sending` row is unresolved
(step 5) and blocks its scope. Whether the backstop runs as part of
`ingestion fail-stale` or as its own command, and whether it also
records a summary, is an implementation detail. Recovered requests are
**never** resent automatically (6.6).

*Made precise by D32 (decisions 122–129, 17.27; WP5, not
implemented when recorded; implemented and accepted since, D33, decision
130):* the backstop is part of `ingestion fail-stale` only and
runs after the stale-run loop, with its own summary and output section;
each candidate of the stale-run loop is re-checked in SQL with the
shared stale predicate after the scope and run locks; a lock timeout on
an account scope skips that scope for the rest of the invocation, also
in the backstop; a stale run without an account-scope link is reported
as an integrity finding and left unchanged; exit codes are 0
(completed), 4 (incomplete because of a lock timeout) and 1 (stopped or
integrity finding); `error_category = 'interrupted'` on a request row
is written only by recovery and the backstop. The lock order and the
recovery rules above are unchanged.

Account-wide windows and class rules are checked **separately**: the
account windows count all request classes of the account scope (except
classes a source explicitly configures as not counting, 7.2); a class
rule only looks at its own class. Per-object rules (GP_HISTORY) are not
windows and belong to D3.

**Database backstop for class slots** [approved, D15; exact index
definition a schema detail]: a partial unique index on (**account
scope, request class, class slot**) restricted to rows in a counting
state, with the slot defined per UTC day for SATCAT (both
`satcat_full` and `satcat_delta` use the same class and slot). It is
keyed on the account scope, not on the source, because the Space-Track
frequency rules apply per account; while Space-Track has one source in
its scope the result is the same. It only
covers classes with a "once per slot" rule; it is never used for the
sliding account windows, so it cannot block all requests in a time
window. The sliding-window check itself stays the transactional gate
above. LL2 request classes have no slot and are not covered by it.

**Growth.** Space-Track: tens of requests per day, at most 300 per hour
by guideline. LL2: bounded by its per-run request budget (default 200)
and the LL2 rate limits, so at most a few thousand rows per day in
practice. Permanent retention and INTEGER keys are not a concern at
these volumes.

### 7.2 Launch Library 2 and future sources in the request register (decision D10)

**Status** [approved, D10, 17.7]: from phase 3.5.3 the existing Launch
Library 2 integration ([ll2-ingestion-design.md](ll2-ingestion-design.md))
uses the request register. LL2 is **not** exempt and is not a temporary
exception: the LL2 adaptation is part of phase 3.5.3 (12.1). The request
classes, types and parameter allowlist, the absence of LL2 windows in
3.5.3, the treatment of `/api-throttle/`, the conservative handling of
uncertain HTTP-client errors and the retry references are approved
(D15, 17.11). The concrete schema, configuration names and code are not
approved, and none of this is implemented yet.

**Principle: register, do not redesign.** The LL2 import semantics and
functionality stay as they are: source keys and their hosts, run kinds
(initial, incremental, retry), windows and window splitting, tie
passes with validated `next` URLs, detail requests, checkpoints,
fingerprints, record identities, findings, run outcomes and error
categories, the per-run request budget, the clock-skew check, and the
in-client behaviour (retries of network errors and 502/503/504 up to 3
attempts, 500 once more, backoff with jitter; 429 handling through
`Retry-After` or `/api-throttle/` with waiting up to the configured
maximum). Only what is needed to register requests correctly changes:

1. **Every LL2 HTTP request is registered and gated**: the launch list
   request, every followed `next` page, every detail request, every
   `/api-throttle/` status request and **every attempt** of an in-client
   retry or of a request repeated after a 429 wait. Each gets its own
   row, committed as `planned`, then moved to `sending` by the gate
   before any byte is sent, then finalised (`completed` with the HTTP
   status, including 429 and 5xx, or `transport_error`). Every new
   attempt references the previous attempt (`retry_of_request_id`) with
   its reason (`retry_reason`: `network_error`, `http_5xx` or
   `after_rate_limit_wait`; 7.1) [approved, D15]. The number of
   attempts, the backoff and the waits stay as they are.
2. **Request classes, types and parameters for LL2** [approved, D15]:
   two classes, **`ll2_api`** (every launch request) and
   **`ll2_throttle_status`** (`/api-throttle/`), and seven types. The
   parameters of each type are validated against this allowlist; any
   other key is refused:

   | Type | Class | Code path (current client and importer) | Parameters stored |
   | --- | --- | --- | --- |
   | `launch_window_list` | `ll2_api` | window listing | `mode`, `limit`, the scope fields, `last_updated__gte` / `last_updated__lte` |
   | `launch_count` | `ll2_api` | count request (`mode=list`, `limit=1`) | `mode`, `limit`, the scope fields, the filter used |
   | `launch_next_page` | `ll2_api` | followed `next` page | `limit` and `offset` parsed from the validated `next` URL, plus the original filters |
   | `launch_id_lookup` | `ll2_api` | lookup of launches by id (batch) | `mode`, `limit`, the list of launch ids |
   | `launch_scope_check` | `ll2_api` | scope check for candidates | `mode`, `limit`, the scope fields, the list of launch ids |
   | `launch_detail` | `ll2_api` | detail request | `launch_id`, `mode` |
   | `throttle_status` | `ll2_throttle_status` | `/api-throttle/` | none |

   The type follows the **actual HTTP operation** [approved, D22]:
   lookup by ids is `launch_id_lookup`, the scope check is
   `launch_scope_check`, a detail request is `launch_detail`, and a
   listing is `launch_window_list` (its `next` pages
   `launch_next_page`), also when the run is a reconciliation run (the
   reconciliation pass over the scope is a listing without window
   keys). There is no separate reconciliation type.

   Launch ids are the **public LL2 launch UUIDs** and are stored as
   such (no hash or count instead). **Never stored**: the API key, the
   `Authorization` header, credentials, the base URL or host, the
   complete `next` URL or raw query string, response bodies (including
   the `ident` field and the other fields of `/api-throttle/`).
3. **No LL2 windows in phase 3.5.3** [approved, D15]: LL2 is
   introduced with registration and the generic gate rules only (the
   account-scope lock, refusal while a request in the scope is
   unresolved, refusal when the register is unreliable). No LL2
   account-scope windows and no LL2 class rules are configured; LL2
   keeps relying, as now, on its own 429 responses and the per-run
   request budget. Introducing LL2 windows later needs its own decision;
   whatever is configured then must not tighten LL2 beyond what is
   needed without that decision. **`/api-throttle/`** requests are
   registered and gated, but they do **not** count towards the existing
   per-run request budget (as today), and, if LL2 windows are ever
   configured, the class `ll2_throttle_status` does not count towards
   them (per the LL2 FAQ they do not count against LL2's limit).
4. **Waiting**: a 429 wait in the LL2 client stays a wait before a
   **new** request; the request answered with 429 is final (`completed`,
   HTTP 429). Because no LL2 windows exist in 3.5.3 (item 3), the gate
   never defers an LL2 request for a full window; should LL2 windows be
   introduced later, such a deferral is the deferral of 7 and stays
   within the existing maximum wait.
5. **Transactions**: LL2 commits imported data per window or lookup
   batch, unchanged. Request rows are written in their own transactions
   (7.1 step 2), so rolling back a window never removes request rows,
   and the LL2 importer does not hold its source lock (or the scope
   lock) in an open data transaction while calling the gate. The run
   lock the importer may hold in its open data transaction is taken
   `FOR NO KEY UPDATE` (7.1, "Run lock and register transactions",
   D16), so it does not block the register's inserts.
6. **Failure of the register**: if a request row cannot be written or
   the gate cannot determine the register state, no request is sent
   and the LL2 run fails with the existing category for database errors
   (`database_error`). Together with item 8 this is one of the two
   intended changes in failure behaviour.
7. **Recovery**: `ingestion fail-stale` recovers LL2 request rows as for
   every source (6.6, 7.1 "Recovery"), including the backstop for rows
   of runs that have already ended. An **unresolved** LL2 `sending` row
   (7.1 step 5: its run is no longer `running` or has a stale or missing
   heartbeat) blocks new requests of every source in the same account
   scope until then (for the shared development scope of 7.3: both
   development sources), as a stale LL2 run already blocks new runs of
   its own source. A `sending` row of a healthy running LL2 run blocks
   nothing, so the two development sources can run at the same time.
8. **Gate refusal because of an unresolved request** [approved, D13,
   decision 46, 17.9]: when the generic request gate refuses an LL2
   request because a request in the same account scope is still
   unresolved (7.1 step 5, for example a `sending` row of a process that
   stopped and was not yet recovered), no request is sent, the request
   row never reaches `sending` (it stays `planned` or becomes
   `not_sent`), and the LL2 import run ends `failed` with the existing
   error category **`rate_limit`**. The error summary states explicitly:
   * that the refusal comes from the **internal request gate**;
   * that it is **not** an HTTP 429 from Launch Library 2;
   * that an unresolved `sending` request can be the cause;
   * that `ingestion fail-stale` may be needed to recover.

   It contains no credentials, headers, URLs or response content; the
   exact wording is an implementation detail. Unchanged: the handling
   of real HTTP 429 responses (`Retry-After`, `/api-throttle/`,
   waiting, the consecutive-429 limit, `LL2RateLimitError`), the
   retries of network errors and 5xx, the per-run budget, and the LL2
   run semantics of a failed run (the current window is rolled back,
   windows committed earlier stay, the checkpoint does not move, and
   `ll2-import retry` is available once the cause is resolved). A gate
   that cannot determine the register state at all stays
   `database_error` (item 6). A refused `/api-throttle/` request does
   **not** end the run by itself; it is handled by item 9 (D14).

   **Distinguished from a refusal because the own run is no longer
   running** [approved, D19]: when the gate refuses because the
   request's own `ImportRun` is no longer `running` (7.1, "Own run"),
   no request is sent, the row becomes `not_sent`, and the LL2 run
   outcome is **`internal_error`** with the explicit reason
   `import_run_not_running`. This refusal is never presented as an
   HTTP 429 or as a rate-limit refusal, and D13 does not apply to it.
   D13 (`rate_limit`, internal gate refusal because of an unresolved
   request in the account scope) is unchanged. The gate checks the own
   run before the unresolved requests of the scope, so a process whose
   own run was recovered gets `import_run_not_running`, not D13. The
   run row itself is already final in that case [approved, D22]: its
   status is **left unchanged**; the LL2 process reports
   `internal_error` with `import_run_not_running` in its report and
   log, the request registration is finalised (`not_sent`), and the CLI
   exits with a non-zero exit code. The same applies when the heartbeat
   before an attempt finds that the run has ended (then no request row
   is planned at all).
9. **Gate refusal of an `/api-throttle/` request** [approved, D14,
   decision 47, 17.10]: `/api-throttle/` is only requested after an HTTP
   429 without a usable `Retry-After`. When the generic request gate
   refuses that request:
   1. the throttle status is treated as **unavailable** ("throttle
      status unavailable"), exactly as when the request fails or
      returns no usable body today (`throttle_status` returns no
      status);
   2. the LL2 client uses the **existing default wait** as the fallback
      (`DEFAULT_RATE_LIMIT_WAIT_SECONDS`, 60 s in the current client),
      with the existing heartbeats and the existing maximum wait;
   3. the refusal does **not** end the `ImportRun` by itself;
   4. the next actual LL2 request after the wait passes the normal
      request gate again;
   5. if the gate refuses that actual request because a request in the
      account scope is still unresolved, D13 applies (item 8): the run
      ends `failed` with `rate_limit`, and the error summary makes clear
      that it is an internal gate refusal, not an HTTP 429.

   The refused `/api-throttle/` request is sent to nobody; its request
   row never reaches `sending`. Unchanged: the default wait, the
   handling of real HTTP 429 responses, the retries, the per-run request
   budget (`/api-throttle/` still does not count against it), the
   consecutive-429 counter and every other part of the LL2 import
   semantics. Item 6 (register cannot be written or read) is not
   changed by D14.

   **Scope of D14** [approved, D24, clarification only]: D14 applies to
   a gate refusal of the throttle request **while the own run is still
   `running`**. When the own run has already ended (detected by the
   heartbeat before the request, by the gate with
   `import_run_not_running`, or while the body is read), the throttle
   request is handled as in item 8 ("Distinguished from a refusal
   because the own run is no longer running", D22): no HTTP request,
   `internal_error` with `import_run_not_running`, no "throttle status
   unavailable" and no default wait. D14 itself is unchanged.
10. **Uncertain HTTP-client errors are handled conservatively**
    [approved, D15]: for every LL2 attempt that reached `sending`, the
    client records a final state, also when an unexpected error occurs
    (7.1, "No unfinished registrations"). An error raised before a
    response was received whose delivery status is not certain (also
    errors that are not transport errors in the HTTP library, such as a
    decoding error) is recorded as `transport_error` that **may have been
    delivered**, so it counts. Only an error that provably happened
    before any byte was sent may be recorded as not delivered. The
    in-client handling of these errors (which errors are retried, the
    run category) does not change; only their registration is added.
    The classification follows D19 and D22 (7.1, "Classification of
    request outcomes"): once the response headers are received the row
    is `completed`, even when reading or decoding the body fails
    afterwards (that failure is recorded separately); an error the
    client cannot classify is `unknown`. The in-client handling stays:
    a read failure of the body is still retried as a network error (the
    new attempt references the `completed` row with `network_error`),
    and a decoding error still propagates as before. The exact mapping of individual exception types is an
    implementation and test item of the implementation design.
11. **Heartbeats and the lookup batch** [approved, D21]: the LL2 client
    commits a heartbeat (in the importer's session) before every HTTP
    attempt and periodically while it reads a body or waits. To make
    that possible without committing half a data transaction, the
    reconciliation lookup batch is restructured: first all HTTP lookups
    of the batch (id lookup, detail requests) without database writes,
    then the batch's data writes (registered launches, payloads and
    failed records) committed in one transaction, then the scope-check
    request, which writes nothing. **Explicit change of transaction
    semantics**: the batch's writes are now committed **before** the
    scope-check request instead of after it, so a failure of that
    request leaves them committed in the failed run (as for windows
    committed earlier; a retry run recognises them as duplicates).
    Registration order, counts, findings, warnings, checkpoints and run
    outcomes are otherwise unchanged; window and page commits are not
    affected.

**Never applied to LL2**: the Space-Track account values (20/min,
200/h), class slots and the class-slot backstop, schedule windows,
authentication block and events (8.1), one login per run,
`unknown_error` → `internal_error` mapping and the "no automatic
retries" rule of 6.6. LL2 requests never count
towards Space-Track windows, and Space-Track requests never towards
LL2 windows.

**Account scopes of LL2** (D12, D17, 7.3): the two development sources
(`launch_library_2_dev`, `launch_library_2_dev_historical`) share the
scope `launch_library_2_development` for now, as a conservative interim
configuration; the production source (`launch_library_2`) gets its own
scope `launch_library_2_production`, provisionally. Both are technical
interim assignments, not a statement about LL2 account identities.
Assigning LL2 sources to scopes changes no LL2 functionality and no LL2
limit setting.

**Future sources** [approved]: every new external data source must use
the register and the gate from its first request, and is assigned to
exactly one account scope (7.3); a source without registration is not
accepted for implementation. Its limits and rules are its own
configuration, decided in its own design.

### 7.3 Account scopes `external_api_account_scopes` (decision D12)

**Status** [approved, D12, decision 44 and decision 45, 17.8]: the
table name, its role, the storage of the source–scope relation in a
separate link table, the database invariant and its enforcement with
one deferred constraint trigger on `external_data_sources` (decision
45), the locking rule, the creation and migration rules and the
interim LL2 configuration below are approved, together with the
eighth-step decisions (D17, 17.11): the scope keys `spacetrack`,
`launch_library_2_production` and `launch_library_2_development`, the
provisional own scope of `launch_library_2`, and the required
`account_scope_key` at source registration.
The concrete schema (final columns, types, constraints, indexes,
trigger code, migration code) is **not** approved; it is reviewed with
the complete schema in the implementation design. Everything marked
"open" is still to be decided.

**Purpose.** An account scope represents one external rate budget: the
provider-side account (or anonymous client) whose limits are shared by
every request sent under it. It makes explicit which sources share
account-wide limits and gives the gate one row to lock per budget. It
holds no credentials or secrets.

**Rules** [approved]:

1. **Separate table** `external_api_account_scopes`: one row per account
   scope, with its own INTEGER primary key and a stable, unique,
   human-readable **key** (approved keys below; other columns open).
   Rows are created explicitly by an administrator or a migration, never
   derived from a URL or host.

   **Approved scope keys** [approved, D17]:

   | Scope key | Sources | Nature |
   | --- | --- | --- |
   | `spacetrack` | the Space-Track source(s) (`spacetrack`, created by its own registration) | own scope (rule 7) |
   | `launch_library_2_production` | `launch_library_2` | provisional own scope of the production LL2 source |
   | `launch_library_2_development` | `launch_library_2_dev`, `launch_library_2_dev_historical` | interim shared scope (below) |

   This division is a **technical, provisional** assignment. It is not a
   determination of which external accounts the sources use: no scope
   records or implies an account identity.
2. **Every `ExternalDataSource` belongs to exactly one account scope**,
   required for every source (also for a source without external API
   requests, such as the future bulk-file source of 6.5, where the
   assignment has no effect on limits). The relation is stored in a
   **separate link table**
   **`external_data_source_account_scopes`** (decision 44, below; the
   name, provisional in decision 44, is confirmed in the eighth step,
   17.11);
   `external_data_sources` keeps its table structure, columns, keys,
   constraints, data and existing triggers; only one deferred
   constraint trigger is added to it (decision 45). A scope that has
   sources is never deleted.
3. **Several sources may share one scope.** A scope without sharing has
   exactly one source.
4. **The gate locks the account-scope row** (`SELECT … FOR UPDATE`), not
   only the source row (7.1 step 2). Every write that the gate's checks
   depend on takes the same scope lock: moving a request to `sending`,
   recovery of request rows (6.6), recording authentication events and
   activating or lifting a block (8.1). The gate finds the scope
   through the source's link row (below). Lock order, when more than
   one row is locked: scope row first, then source row.
5. **Database clock after the lock**: the limit checks use
   `clock_timestamp()`, read after the scope lock is held (7.1 step 3),
   never `now()` and never the application clock.
6. **Account-wide limits are shared within the scope**: the sliding
   windows count the counting requests of all sources in the scope.
   **Source- and API-class-specific limits** (class slots, minimum
   intervals, schedule windows, authentication block) stay bound to
   their own source and class and are checked separately, under the
   same lock; sharing a scope never makes one source's class or
   authentication rules apply to another source.
7. **Space-Track has its own account scope**, independent of every LL2
   scope. Space-Track and LL2 never share a scope, so their requests
   never count towards each other's windows and never wait for each
   other's lock.

**Link table `external_data_source_account_scopes`** [approved,
decisions 44 and 45; final columns, constraints and indexes open]:

* `external_data_sources`: the existing table structure, columns, keys,
  constraints, data and existing triggers stay **unchanged**. No column
  is added. Only **one new deferred constraint trigger** is added to it
  (decision 45, below). `external_api_account_scopes` stays the table
  of account scopes.
* Conceptual content: `external_data_source_id`, the **primary key** of
  the link table and a foreign key to `external_data_sources`; and
  `account_scope_id`, **required** (NOT NULL), a foreign key to
  `external_api_account_scopes`. Both foreign keys `ON DELETE
  RESTRICT`. Further columns (for example creation time or actor) are
  open.
* One link per source (the primary key); several links may point to the
  same scope (no uniqueness on `account_scope_id`).

**Database invariant: every data source has exactly one link**
[approved, decisions 44 and 45 (option A, final); exact trigger code
open]:

* **At most one** link per source: the primary key on
  `external_data_source_id`.
* **Valid scope**: `account_scope_id` is required (NOT NULL) and a
  foreign key to `external_api_account_scopes`; the link's
  `external_data_source_id` is a foreign key to `external_data_sources`.
* **At least one** link for every new source: a primary key, foreign
  key or CHECK cannot express this, and PostgreSQL has no `CREATE
  ASSERTION`. The solution is **one deferred constraint trigger on
  `external_data_sources`** (decision 45): `CREATE CONSTRAINT TRIGGER …
  AFTER INSERT ON external_data_sources DEFERRABLE INITIALLY DEFERRED
  FOR EACH ROW`. Its function checks at the end of the transaction (at
  commit) that a link row exists for the inserted source, and raises an
  exception otherwise.
* **Source without a link at commit**: the transaction fails and is
  rolled back as a whole, so a source without a link is never
  committed.
* **Source and link in one transaction**: because the check is
  deferred, the application first inserts the `external_data_sources`
  row and then the link row (the link's foreign key needs the source),
  in the same transaction. By default the check only runs at commit.
  A session can switch the trigger to immediate (`SET CONSTRAINTS …
  IMMEDIATE`); the check then runs earlier (at the end of the inserting
  statement, or, for events already pending, at the moment of the `SET
  CONSTRAINTS` command), and its outcome depends on the state at that
  moment:
  * if the link row does not exist yet when the check runs, the check
    fails and the transaction is aborted;
  * if the link row already exists when the check runs, the check can
    pass.

  Either way the core rule holds: the application inserts the source
  and its link in the same transaction, and a source without a link
  can never be committed.
* **Staying true afterwards**: as long as no explicit, controlled move
  procedure exists, links can be neither deleted nor changed (a BEFORE
  UPDATE OR DELETE trigger on the link table, plus a TRUNCATE block, as
  for the immutable foundation tables; these are new objects on the new
  table). Changing `account_scope_id` would move a source to another
  scope and is refused too, so the link table is effectively
  immutable. Because a link cannot be deleted, its
  `ON DELETE RESTRICT` foreign key also keeps the source from being
  deleted. Sources have no delete path anyway.
* **Existing sources** are covered by the migration (below): it links
  every existing source and verifies that none is left without a link
  before it commits. The insert trigger only fires for sources created
  afterwards.
* **Why the trigger is on `external_data_sources`** (decision 45): the
  at-least-one check must fire when a source is inserted, and a trigger
  on the link table cannot notice a source inserted without a link. In
  PostgreSQL a constraint trigger is a database object attached to that
  table (with its own `pg_constraint` entry of type trigger). It is the
  **only** addition to `external_data_sources`; it serves this check
  only, and the table structure, columns, keys, existing constraints,
  data and existing triggers stay unchanged. Enforcing the invariant
  only outside the database (option B of contradiction 8) is rejected.

**Creating a data source** [approved, decision 44]: a data source and its
link are created in **one transaction**. The only creation path is the
generic `ExternalDataSourceService.create_data_source`, used today by
`ll2-register-source`. It must insert the link in the same transaction
(otherwise the commit fails on the deferred trigger).

**Required `account_scope_key`** [approved, D17]: `create_data_source`
gets a **required** argument `account_scope_key`, without a default. In
the caller's transaction it inserts the source, looks up the scope by
that key (refusing an unknown key, so nothing is committed), and inserts
the link. Callers choose the scope explicitly, never derived from a URL
or host:

* `ll2-register-source` keeps its own arguments, checks and results; it
  passes the scope key from a fixed LL2 assignment per source key (the
  three LL2 keys to the two LL2 scopes above). An LL2 key without an
  assignment is refused. The only visible change is the extra link row;
* the Space-Track source registration passes `spacetrack`;
* generic tests that create sources with arbitrary keys pass a test
  scope explicitly.

There is no default scope. Where the fixed LL2 assignment is kept in
code or configuration, and the exact error a caller sees for an unknown
key, are implementation details. Because `create_data_source` is
existing service code, the new argument is a change to its signature;
the `external_data_sources` table itself is not changed by it.

**Migration** [approved, decisions 44 and 45; code and downgrade
open]: one migration, in one transaction. The backfill of existing
sources and the check for complete linking are **part of the
migration**:

1. create `external_api_account_scopes` and
   `external_data_source_account_scopes`;
2. create the three scope rows `spacetrack`,
   `launch_library_2_production` and `launch_library_2_development`
   (D17). No account identity is recorded or assumed for any of them;
3. **backfill**: link every existing data source **explicitly**, by
   key: `launch_library_2` → `launch_library_2_production`;
   `launch_library_2_dev` and `launch_library_2_dev_historical` →
   `launch_library_2_development`; `spacetrack`, if it already exists,
   → `spacetrack`. An existing source with any other key makes the
   migration fail. There is **no default scope** and nothing is
   assigned silently;
4. **completeness check**: verify that no data source is left without a
   link, and fail the migration otherwise;
5. create the triggers: the one deferred constraint trigger on
   `external_data_sources` (decision 45), and the guard and TRUNCATE
   block on the link table. The deferred trigger only fires for sources
   inserted afterwards, so existing sources are covered by steps 3 and
   4.

The existing LL2 sources keep their behaviour and limit settings; they
only get a link. The `spacetrack` source does not exist yet: its scope
row is created by the migration, and the source and its link are
created later by the Space-Track source registration, in one
transaction.

The **downgrade** [approved, D20]: it refuses while any operational
row exists in the new tables. The only exception to that emptiness
check are the three scope rows the migration itself seeded; any other
scope row makes it refuse. When the downgrade is allowed it removes
only those seed scopes and the objects of this migration; it never
drops shared foundation functions such as
`ingestion_prevent_modification()`, and it leaves the existing
ingestion tables and their data untouched. Before the emptiness
check it locks all new tables exclusively, in a fixed, documented
order (referencing tables first), so no row can be inserted while the
check runs or between the check and the removal [approved, D23]. In
practice every installation with a registered source refuses, because
every source has a link. The exact order and SQL are in the
implementation design (section 11).

**Test databases** [approved, D17]: the new tables are PostgreSQL-
specific (constraint triggers, partial unique indexes, JSONB, row-lock
modes). They are **excluded** from the SQLite database of the API tests,
in the same way as the two tables excluded there today; the behaviour
of the new tables is tested only against PostgreSQL. Because the
PostgreSQL tests create their schema with `create_all` and not with the
migration, the scope rows those tests need are created by the test
setup (implementation detail).

**Consistency of migration, registration and gate**: the migration
links every source that exists before it runs. Registration links every
source created afterwards, in the same transaction, guarded by the
deferred trigger. The gate therefore always finds exactly one link and
so exactly one scope row to lock. If it ever found no link, which the
invariant excludes, it would refuse the request (defensive, fail
closed).
Because links cannot change, the gate can read the link and then lock
the scope row without a race. Once a move procedure exists, it must
lock the link row and both scope rows in a fixed order so that the gate
never locks a scope that is no longer current (open).

**Interim LL2 configuration** [approved, conservative, D12 and D17]:

* `launch_library_2_dev` and `launch_library_2_dev_historical` are
  assigned to the **same** account scope, `launch_library_2_development`,
  for now.
* It is **not established** whether the two sources use the same
  external LL2 account. Their account identity is treated as
  **unknown**; the design does **not** assume two separate limit
  budgets.
* This shared assignment is the conservative choice: it may count and
  serialise more than necessary, never less. It is **not evidence**
  that both sources use the same account, and must not be cited as
  such.
* Only after the account identity has been verified may the sources be
  moved to separate scopes, by an explicit, recorded administrative
  decision (procedure open).
* The assignment changes no LL2 functionality and no LL2 limit setting.
  No LL2 windows are configured in 3.5.3 (7.2 item 3), so the shared
  scope only means shared serialisation at the gate and shared refusal
  while a request of the scope is unresolved (7.1 step 5; a request in
  flight of a healthy run does not block).
* The production source `launch_library_2` gets its **own** scope
  `launch_library_2_production`, provisionally [approved, D17]. This is
  a technical choice, not a finding that production and development use
  different accounts or budgets; LL2 account identities stay
  unverified. Should verification show a shared budget, moving the
  source needs the move procedure (open). It never shares a scope with
  Space-Track (rule 7).

**Effects.**

* Two runs of different sources in one scope may still run at the same
  time (the one-active-run rule is per source and unchanged); their
  requests are serialised and counted together at the gate.
* An unresolved request (7.1 step 5: `sending` while its run is no
  longer `running` or has a stale or missing heartbeat, not yet
  recovered) of one source blocks new requests of every source in the
  scope until `ingestion fail-stale` has recovered it. A request in
  flight of a healthy run counts but blocks nothing.

**Open schema and implementation decisions** (not decided here):

* columns of `external_api_account_scopes` other than the key (name,
  provider, description, lifecycle flags) and their constraints and
  indexes;
* where account-window values are kept: configuration per scope in the
  environment, columns of the scope row, or a separate structure;
* final columns, types, constraints and indexes of
  `external_data_source_account_scopes`, and the code of its triggers;
* the exact code, function and name of the deferred constraint trigger
  on `external_data_sources` (its existence is decided, decision 45),
  and of the guard and TRUNCATE triggers on the link table; whether
  `external_data_sources` is already protected against TRUNCATE by the
  existing foundation objects (if not, adding such protection would be
  a further change to that table and needs its own decision).
  [assumption, not verified]: a plain TRUNCATE is refused because other
  tables reference it, and `TRUNCATE … CASCADE` would reach the payload
  and observation tables, whose TRUNCATE triggers abort it; to be
  confirmed by a PostgreSQL test;
* where the fixed LL2 key-to-scope assignment is kept in code or
  configuration (the required `account_scope_key` argument itself is
  decided, D17);
* how a failure of the deferred trigger at commit is reported to the
  caller (it surfaces as an integrity error at commit, outside the
  service's own conflict errors);
* the procedure and audit for moving a source to another scope
  (actor, reason, not while a run of the source is active, effect on
  windows that contain earlier requests, lock order with the gate, and
  the effect on requests that already reference the old link); until it
  exists, links cannot be changed;
* whether the gate additionally locks the source row;
* the verification of LL2 account identities (it no longer blocks the
  migration, because every LL2 key has a decided scope).

Decided since the earlier version of this list (D15, D17, 17.11):
requests store the scope they were gated under (7.1); the scope keys
and the scope of `launch_library_2`; the required `account_scope_key`;
the downgrade rules (D20, 17.12).

## 8. Authentication

Documented [doc]:

* A valid Space-Track user account is required; one account per person
  or entity; credentials may not be shared.
* The site may use cookies (privacy statement).
* A test server is available on request for script development.

Confirmed in 3.5.2a [doc-auth] (How To, "How to login and get a cookie"):

* Login: "Scripted Application Programming Interface (API) users login
  by sending a HTTP POST request ('identity=your_username&password=your_password')
  to: https://www.space-track.org/ajaxauth/login". "Using ANY other
  access URL will cause the attempt to fail."
* Session: "space-track.org uses encrypted cookies for session handling."
* Lifetime and check: "Cookies are valid for 2 hours. To check if your
  current cookie is still valid and extend its lifetime by another 2
  hours, make a GET request to https://www.space-track.org/app/data/whoami."
  The response holds `logged_in`, `identity` ("or null if you are no
  longer logged in") and `session_expiration` ("in ISO-8601 format").
* Logout: "Logout by sending a https://www.space-track.org/ajaxauth/logout
  request"; the method is not stated in the text (the examples use GET).

Still unknown (V2, partly open):

* **Cookie name**: not stated in the visible documentation (only in an
  inactive HTML comment, with "though this can change"). The design must
  not depend on a cookie name.
* **Failed-login response**: only user-contributed examples: "we get a
  200 to say the web site got the data, not that we are logged in"; "a
  401 failure shows you have bad credentials" [example]. Not normative.
* **Lockout policy**: not documented. Only "accounts may be suspended"
  for guideline violations [doc-auth].
* **Rate-limit response** (V12): only an example comment, "If you are
  getting error 500's here, its probably the rate throttle on the site"
  [example]. Not normative.

Design (decision D4, [approved], section 17; independent of the unknown
answers above):

* Credentials only from `SPACETRACK_IDENTITY` / `SPACETRACK_PASSWORD`
  (environment or secret store), `repr=False`; never in the database,
  frontend, logs, URLs or error summaries. The registry already refuses
  credential fields in configuration models; the redaction layer already
  covers `identity`, `password`, cookies and session headers.
* Credentials are sent in a POST body only, never in a query string.
* The session cookie lives only in the in-memory cookie jar of one client
  instance; it is never persisted. Logout at the end of each run.
* **At most one login attempt per import run**, also when a session
  expires during the run (this replaces the earlier "at most one
  re-login"): an expired session ends the run. Runs are kept well under
  2 hours; no keep-alive `whoami` polling.
* The `identity` field of `whoami` is redacted like the credentials and
  never stored or logged.
* HTTPS only, host pinned to `www.space-track.org`, no redirects
  followed, explicit timeouts.
* The project owner accepted the remaining V2 unknowns under these
  conditions (D4, section 17). A production login still only happens
  inside an approved phase 3.5.3 run, never in tests.

### 8.1 Authentication procedure and authentication events (decision D4)

**Status** [approved]: procedure, outcome classes, blocking rules and
the generic table name **`external_api_auth_events`**, its
responsibilities and retention are approved, and so is the actor
reference to `users.id` (D17, 17.11); the concrete schema is **not**
approved yet (schema details below).

**Procedure per run** (every HTTP step is a row in
`external_api_requests`, 7.1):

1. The gate (7.1) refuses `login` while an authentication block is
   active, or when the run already has a `login` request (any status):
   **one login attempt per import run**.
2. `POST /ajaxauth/login` with the form fields. **HTTP 200 is not proof
   of success** (only the [example] remark that a 200 means "the web
   site got the data, not that we are logged in").
3. One `GET /app/data/whoami`. Authentication has succeeded **only**
   when the response body is a JSON object whose key `logged_in` has
   exactly the JSON boolean value `true`. A missing key, the string
   `"true"`, `1`, `null`, any other type or value, a non-JSON body or a
   non-200 status is not a success; which failures are confirmed and
   which are unclear is defined in the table below. On success an
   `auth_success` event is recorded.
4. The session is used for that run only and ended with one `logout`
   request; a failed logout ends nothing and blocks nothing.
5. Any other outcome stops the current run immediately. **No automatic
   login retry**, in this run or by an automatic follow-up run.

**Outcome classes and event types** [approved, final] (response bodies
are never stored):

| Situation | Class | Event | Run | Effect on blocking |
| --- | --- | --- | --- | --- |
| `whoami` returns HTTP 200 and a valid JSON object with exactly `logged_in: true` | success | `auth_success` | continues | resets the series of unclear outcomes |
| `whoami` returns a valid JSON object with exactly `logged_in: false` | confirmed authentication failure | `auth_failure_confirmed` | stops, category `authentication` | **block immediately** (`auth_block_activated` in the same transaction) |
| `whoami` returns HTTP 401 or 403 after a login attempt | confirmed authentication failure | `auth_failure_confirmed` | stops, category `authentication` | **block immediately** |
| login answered with HTTP 401 or 403 (meaning only hinted at by the [example]; kept from the approved D4 design because blocking is the safe direction; `whoami` is then not called) | confirmed authentication failure | `auth_failure_confirmed` | stops, category `authentication` | **block immediately** |
| any other HTTP status on login or `whoami`, a non-JSON or non-object `whoami` body, a missing or non-boolean `logged_in` (including the string `"true"`), or any other outcome that proves neither success nor rejection | unclear authentication outcome (`unknown_auth_outcome`) | `auth_failure_unknown` | stops, category `authentication` | counts towards the series: the **second consecutive** one → `auth_block_activated` |
| no complete response on login or `whoami`: DNS failure, connect timeout, TLS error, read timeout, connection reset, without any evidence of an authentication failure | transport error | none (recorded only in `external_api_requests`) | stops, category `network` | **neither counts nor resets** the series; never blocks, because it does not show that the credentials are wrong |

`auth_success` is recorded **only** after a successful `whoami` check,
never after the login request alone. A read timeout on the login POST
may mean Space-Track processed the login; the request row is "possibly
delivered" (7.1), but this is a transport error, not an authentication
outcome.

**The series of unclear outcomes** [approved, final]. The number of
consecutive unclear outcomes is derived from the events: the
`auth_failure_unknown` events after the most recent `auth_success`,
`auth_block_activated` or `auth_block_cleared` event of the source. An
`auth_success` resets the series; an `auth_block_cleared` makes the
series start again; a transport error does not change it. When a second
consecutive `auth_failure_unknown` is recorded, an `auth_block_activated`
event follows in the same transaction.

**Event types** [approved]: `auth_success`, `auth_failure_confirmed`,
`auth_failure_unknown`, `auth_block_activated`, `auth_block_cleared`.
Further event types would need a separate decision.

**Table `external_api_auth_events`** [approved principles]:

* **append-only**: events are never updated or deleted, also not by
  administrators; a correction is a new event. Retained permanently;
  foreign keys `ON DELETE RESTRICT`;
* the **current block status is derived** from the history: blocked
  when the latest `auth_block_activated` is newer than the latest
  `auth_block_cleared`;
* every event references the source and, where applicable, the import
  run and the request in `external_api_requests` that caused it;
* every event records an **actor**: `system` for automatic events; for
  administrative actions an **existing user**, recorded as a reference
  to **`users.id`** [approved, D17]. The command resolves the
  administrator given explicitly to the CLI to an existing user and
  refuses when no such user exists; an unknown or missing actor is never
  recorded as an administrator, and the actor is never stored as free
  text;
* a **reason category** from a controlled, closed list per event type
  [approved, D20], and a mandatory, redacted, non-empty free-text reason
  for every administrative action (`auth_block_cleared`). The three
  fields are distinct: `event_type` says **what** happened,
  `reason_category` **why**, and `reason` adds sanitised explanation
  (never a body, identity or credential). No free categories replace
  the list. The categories follow the outcome table above:

  | Event type | Reason categories |
  | --- | --- |
  | `auth_failure_confirmed` (confirmed authentication failure) | `whoami_logged_in_false`, `whoami_http_401_403`, `login_http_401_403` |
  | `auth_failure_unknown` (unclear authentication outcome) | `login_unexpected_http_status`, `whoami_unexpected_http_status`, `whoami_body_not_json_object`, `whoami_logged_in_not_boolean` |
  | `auth_block_activated` | `confirmed_failure`, `second_consecutive_unknown_outcome` |
  | `auth_block_cleared` | `administrator_unblock` |

  Also final [approved, D23]: `auth_success` has the category
  `whoami_logged_in_true`, and `auth_failure_unknown` has the catch-all
  `unrecognized_auth_outcome` for a complete response on `login` or
  `whoami` that none of the listed categories describes. Such an
  outcome counts towards the series of unclear outcomes like every
  `auth_failure_unknown`. **Not** authentication outcomes, and never
  recorded as `auth_failure_unknown` [approved, D23]: transport errors
  (no response headers), a `whoami` 200 response whose body could not
  be read or decoded (no complete response, treated like a transport
  error: neither counts nor resets), a gate refusal, a register or
  database failure, an internal error of the client, and a request
  whose delivery status is `unknown`. A 401/403 or another non-200
  status is classified by its status, whatever happens to the body;
* never stored: credentials, the `whoami` `identity`, cookies, tokens,
  headers, response bodies.

**Existing user and authorization architecture** (fact, corrected in
the eighth step): the application already has a `users` table with
roles (`backend/app/models/user.py`, migration
`b9e4c1d7a2f3_add_users_and_sessions`): an INTEGER primary key, a
unique normalised email, an Argon2id password hash, a `role` limited by
`ck_users_role` to the roles of `UserRole` (currently only `admin`),
and an `is_active` flag. Administrators are created with the CLI command
`create-admin`; admin-only API endpoints use these accounts with
sessions and CSRF protection. The earlier statement that the foundation
has no admin user table was wrong. The actor reference of
`external_api_auth_events` uses this table (foreign key `ON DELETE
RESTRICT`); it does not introduce a separate user model and no new
role structure (D20). The actor must be an **existing and active
administrator** (a user with the `admin` role and `is_active` true)
[approved, D23]. The CLI identifies the user by email, as the existing
user commands do (syntax in the implementation design, section 8.3).

Schema details still to review: column list and types (the
reason-category list is final, D20 and D23), the actor columns (a `system`/administrator
distinction plus the nullable reference to `users.id`, required for
administrative events) and their checks, indexes.

**Check and concurrency.** The block status and the series are read in
the gate transaction under the account-scope lock (7.1, 7.3; before
D12 this was the `external_data_sources` row lock), so no run can start
a login while another run is recording a failure. Recording a failure,
activating a block and finalising the request row happen in one
transaction under the same scope lock, before the run is marked
`failed`. The block itself stays per source (`spacetrack`); the scope
lock only serialises.

**Lifting a block** [approved, final]: only an explicit administrative
action, the CLI command **`spacetrack-auth-unblock`** (name approved; the
exact options and implementation are part of phase 3.5.3), which:

* requires a recorded actor (an existing, active administrator, given
  explicitly and resolved to an existing user in `users`) and a
  mandatory, non-empty `--reason` [approved, D20, D23]; without either
  it refuses; actor and reason are recorded append-only;
* checks the administrator and records the event **atomically**
  [approved, D24]: in one transaction it takes the account-scope lock,
  then locks the actor's `users` row with `SELECT … FOR SHARE`, checks
  `role` and `is_active` under that lock, derives the block status and
  inserts the event, then commits. A concurrent deactivation or role
  change waits for the commit (or is seen, if it committed first), so
  the recorded actor was an active administrator when the event was
  committed. Lock order: account scope, then the user row; transactions
  that write `users` rows never take the scope lock, so no deadlock
  cycle arises. To be proven by PostgreSQL concurrency tests
  (implementation design 12.3);
* refuses when no block is active;
* appends one `auth_block_cleared` event under the account-scope lock
  (7.3);
* makes the series of unclear outcomes start again;
* keeps the whole block history: no event is changed or deleted, and a
  block is never removed or reset in any other way (D20).

A block is never lifted silently or automatically: there is no API
endpoint and no expiry. Lifting **does not start a run or a login**; the
next run is started separately and deliberately.

## 9. Data model verification

### 9.1 GP and GP_HISTORY fields [modeldef]

40 fields, identical names and order in both classes (count corrected
in section 16; earlier text said 39):

| Group | Fields (type; nullable unless noted) |
| --- | --- |
| Identity | `GP_ID` int(10) unsigned **NOT NULL**; `NORAD_CAT_ID` int(10) unsigned **NOT NULL**; `OBJECT_ID` varchar(12); `OBJECT_NAME` varchar(25) |
| Times | `EPOCH` datetime(6); `CREATION_DATE` datetime |
| OMM header / metadata | `CCSDS_OMM_VERS` varchar(3), `COMMENT` varchar(33), `ORIGINATOR` varchar(7), `CENTER_NAME` varchar(5), `REF_FRAME` varchar(4), `TIME_SYSTEM` varchar(3), `MEAN_ELEMENT_THEORY` varchar(4) (all NOT NULL); `CLASSIFICATION_TYPE` char(1); `FILE` bigint(20) unsigned |
| Mean elements | `MEAN_MOTION` decimal(13,8), `ECCENTRICITY` decimal(13,8), `INCLINATION`, `RA_OF_ASC_NODE`, `ARG_OF_PERICENTER`, `MEAN_ANOMALY` decimal(7,4), `EPHEMERIS_TYPE` tinyint (default 0), `ELEMENT_SET_NO` smallint unsigned, `REV_AT_EPOCH` mediumint unsigned, `BSTAR` decimal(19,14), `MEAN_MOTION_DOT` decimal(9,8), `MEAN_MOTION_DDOT` decimal(22,13) |
| Derived by Space-Track | `SEMIMAJOR_AXIS`, `PERIOD`, `APOAPSIS`, `PERIAPSIS` double(12,3) |
| SATCAT-derived | `OBJECT_TYPE` varchar(12), `RCS_SIZE`, `COUNTRY_CODE` char(6), `LAUNCH_DATE`, `SITE` char(5), `DECAY_DATE` |
| Legacy representation | `TLE_LINE0` varchar(27), `TLE_LINE1`, `TLE_LINE2` varchar(71) |

Differences `gp` → `gp_history`: `EPHEMERIS_TYPE` tinyint(4) →
tinyint(3) unsigned; `RCS_SIZE` char(6) → varchar(6); `LAUNCH_DATE`
date → varchar(10); `DECAY_DATE` date → varchar(10).

### 9.2 Status of assumptions per field

| Field | Confirmed | Not confirmed |
| --- | --- | --- |
| `GP_ID` | integer, NOT NULL, present in both classes [modeldef]; "unique ephemerides identifier (GP_ID)"; usable as "a sequential id" for paging (`orderby/gp_id asc` with `gp_id/>last_id`) [doc-auth]; `gp_history` "uses the very same elements or "predicates" as the GP class" [doc-auth] | immutability, whether `gp` and `gp_history` return the same `GP_ID` for the same element set, never reused (V3); "unique" is a label, not a stated guarantee |
| `NORAD_CAT_ID` | integer, NOT NULL [modeldef]; "Sequential number assigned by the US Space Force as objects are cataloged"; up to 999,999,999 outside TLE formats; filters accept integers only [doc] | never reused; stability of the NORAD ↔ `OBJECT_ID` link shortly after launch |
| `OBJECT_ID` | "The CCSDS's name for International Designator" [doc]; nullable varchar(12) [modeldef] | format guarantees (e.g. `YYYY-NNNP`); values for unknown objects |
| `EPOCH` | microsecond datetime, UTC [modeldef, doc] | always present (nullable); textual format in JSON |
| `CREATION_DATE` | datetime (seconds), UTC; used to tell when an element set was published [modeldef, doc] | always present (nullable); exact semantics (creation versus publication) |
| `FILE` | "higher numbers are more recent uploads" [doc]; "sequential and incremented each time space-track receives a batch of TLEs or a single TLE. They are not unique identifiers of individual TLEs, but they can serve as a "bookmark"" [doc-auth]; documented as a predicate (`file/>N`) for `satcat` and `gp_history` deltas; delta queries "not more than once every 4 hours" [doc-auth] | never an identity |
| OMM fields | header and mean elements as in CCSDS OMM (502.0-B-3 referenced) [doc, modeldef] | representation of decimals in JSON (string or number) (V4) |
| SATCAT-derived in GP | present [modeldef] | whether `gp_history` holds values as of publication or current catalog values (V5) |
| SATCAT fields (`CURRENT`, `LAUNCH_YEAR`, `LAUNCH_NUM`, `LAUNCH_PIECE`, `DECAY`, `OBJECT_TYPE`, `RCS_SIZE`; `DEBUT` belongs to `satcat_debut` only; full list in section 16.4) | `RCS_SIZE` scaled (Small/Medium/Large); `RCSVALUE` reported as 0 for most users; `CURRENT/Y` and `DECAY/null-val` appear as predicates in a documented example; launch date `YYYY-MM-DD`; a SATCAT report format change on 28 May 2026 [doc] | the satcat field list and types (resolved in section 16.4), one or more rows per object, any change timestamp (V7, V8). Space-Track provides no operational status field according to the public pages |

Consequences:

* `external_id`/`subject_external_id` as text is required, not just
  convenient: catalog numbers can exceed 99,999 and TLE lines show them
  in Alpha-5. JSON/OMM is the only safe source representation.
  `Satellite.norad_catalog_id` (INTEGER) can hold up to 2,147,483,647,
  which covers the documented maximum of 999,999,999.
* **NORAD canonical text (3.5.2a).** Text identity and the INTEGER column
  fit together only through one canonical form: the parser accepts a
  JSON number or a string of ASCII digits, rejects anything else
  (signs, decimals, Alpha-5 letters, whitespace inside), and stores the
  decimal text without leading zeros (`"25544"`, never `"025544"`), in
  the range 1–999,999,999. Comparison with `Satellite.norad_catalog_id`
  is then exact in both directions (`str(int)` equals the stored text).
  Any future link is a governance decision, never automatic.
* **Analyst range 80,000–89,999**: "analyst numbers can be constantly
  reused for different objects" [doc-auth]. The same NORAD text in this
  range may denote different objects over time; records in this range
  must be flagged and never used as an identification basis on number
  alone.
* `TLE_LINE1`/`TLE_LINE2` are `varchar(71)` at the source; the existing
  `tle_records.line1/line2` are `String(69)`. This is one more reason to
  keep `TLERecord` out of the import (section 11).

## 10. Terms of use (Basic SSA data)

| Aspect | Official text [doc] | Consequence |
| --- | --- | --- |
| Access | "This website permits access to U.S. Government space situational awareness information to approved users only." A valid user account is required; own username and password only; no sharing of credentials | One account per operator/entity; credentials in the environment only |
| Internal use | No separate restriction found beyond the User Agreement | Storing and analysing internally is allowed for the account holder |
| Transfer / redistribution | User Agreement: no transfer of data "to any other entity without prior express approval". Basic Services: "USSPACECOM has provided express blanket approval for transfer/redistribution of basic SSA data and services accessed via www.Space-Track.org conditioned on appropriate citation." Basic SSA data are TLEs/OMMs, SATCAT, and decay/reentry data | Showing GP/SATCAT data or derived views to third parties (including a public frontend) is covered by the blanket approval **only with appropriate citation**. Non-basic data (e.g. CDMs, advanced services) is not covered |
| Citation | "Publications of analysis based on USSPACECOM data also require appropriate citations." The required wording is **not specified** | Before any public display: a visible attribution (e.g. "Source: USSPACECOM via Space-Track.org") agreed by the project owner; wording to be confirmed with Space-Track (V13) |
| Warranty / use | No warranty of accuracy or availability; "A TLE AVAILABLE TO THE PUBLIC SHOULD NOT BE USED FOR CONJUNCTION ASSESSMENT PREDICTION." Terms may change without notice; access must be renewed periodically | No conjunction features based on this data; revisit terms periodically |

3.5.2a: the ODR tab confirms the blanket approval for basic SSA data
"conditioned on appropriate citation" [doc-auth], while the Contact page
says "For permission to redistribute space-track data… submit an Orbital
Data Request". Read together: basic SSA data (GP/TLE/OMM, SATCAT,
decay) fall under the blanket approval with citation; anything else
needs an ODR. No citation wording was found in the provided pages (V13
stays open).

Remaining uncertainty: the exact citation format, whether derived
interpretations (e.g. identification candidates) count as "analysis",
and whether the "Current as of 1 August 2019" User Agreement is still
the governing version. None of these block phases 3.5.3–3.5.4, which
keep the data internal (admin/CLI only).

## 11. TLERecord

Unchanged advice from 3.5.1: keep `TLERecord` out of the Space-Track
import and do not change it. It requires a `Satellite`
(`satellite_id NOT NULL`), stores only TLE lines (`String(69)`, while the
source declares 71 characters and Alpha-5 applies above 99,999), has no
OMM fields, `GP_ID` or `CREATION_DATE`, points to `Source` instead of an
external record, and the ORM relationship cascades deletes from
`Satellite`. A future orbital read model (typed mean elements derived
from `gp` payloads, linked to `external_records`) is a separate decision.

## 12. Implementation order

The proposed order (SATCAT first, then current GP for an explicit NORAD
scope, historical GP only after a separately approved design) is
**technically sound and consistent with the usage guidelines**:

* SATCAT needs one request per day, gives the catalog identities
  (NORAD, international designator, object type, decay) that later
  identification candidates build on, and exercises authentication, the
  request register and the gate at the lowest possible API load.
* Current GP with a small explicit scope is one request per hour at
  most, is idempotent, and needs no checkpoint.
* Historical GP has the strictest rule ("1 / lifetime") and the largest
  volume; doing it last avoids wasting the one allowed download per
  object before identity (V3) and storage decisions are settled.

| Phase | Content | Acceptance criteria |
| --- | --- | --- |
| **3.5.2a Verification** (no code) — **done 2026-12-21, partly resolved** | Resolve V1–V13 using the login-gated documentation (operator logged in through the browser) and, if granted, the test server; consult the `satcat`/`satcat_debut` model definitions; confirm citation wording | Result in section 15; follow-up in section 16 (model definitions, `satcat` response: V1 and V7 field list resolved, V4 resolved for `satcat` only). Completion: D1, D2, D4, D6 and D7 approved (schema details not approved), D5 approved as future architecture, D3 open for 3.5.5 (section 17) |
| **3.5.3 SATCAT and shared request register** | Scope in 12.1: configuration and authentication, client and request lifecycle, the shared `external_api_requests` register and gate for all sources, account scopes `external_api_account_scopes` and the link table `external_data_source_account_scopes` (7.3), `external_api_auth_events`, `external_catalog_import_outcomes` and `external_catalog_rejected_records` (after schema approval), the run-lock change to `FOR NO KEY UPDATE` and the extension of `ingestion fail-stale`, gate and rate limiting, adaptation of the existing LL2 integration to the register (7.2), SATCAT parser and fingerprint, full import (first baseline and control imports), delta, errors and retries, CLI, fake Space-Track server | Tests (MockTransport, PostgreSQL) green, including the **existing LL2 test suite** (LL2 import results, findings, checkpoints, run outcomes and error categories unchanged); every LL2 HTTP request (list, `next` page, detail, `/api-throttle/`, every retry attempt and every request after a 429 wait) has its own request row committed before sending and passes the gate, with class `ll2_api` or `ll2_throttle_status`, one of the seven approved LL2 types and only allowlisted parameters (public launch UUIDs stored, no API key, header, host or URL); every LL2 retry attempt references its previous attempt with an approved `retry_reason`, and no attempt has more than one direct follow-up (D19); no LL2 windows are configured and `/api-throttle/` still does not count against the per-run request budget; an unexpected or uncertain HTTP-client error leaves no `sending` row behind and is classified per D19 (`completed` when a response was received, also if decoding fails afterwards; possibly delivered `transport_error` for transport failures before response headers unless non-delivery is proven; a body read failure after headers is `completed` with the failure recorded separately (D22); `unknown` when the delivery status cannot be established; never `not_sent` or "not delivered" for an unknown exception type); a request whose own run is no longer `running` is not sent, becomes `not_sent` and yields `internal_error` with `import_run_not_running`, never `rate_limit`; no Space-Track limit, slot, schedule window or authentication rule is applied to LL2 requests, and LL2 and Space-Track requests never count towards each other's windows; a rolled-back LL2 window leaves its request rows intact; a failing register stops the LL2 run without sending (`database_error`); a gate refusal because of an unresolved request in the account scope sends nothing and ends the LL2 run `failed` with `rate_limit` and an error summary that names the internal request gate, states that it is not an HTTP 429 from LL2, names an unresolved `sending` request as a possible cause and points to `ingestion fail-stale`, while real HTTP 429 handling is unchanged; a gate refusal of an `/api-throttle/` request after an HTTP 429 does not end the run: the client treats the throttle status as unavailable, waits the existing default wait, and the next actual LL2 request passes the gate again (and, if refused because of an unresolved request, ends the run with `rate_limit` as above), with retries, request budget and 429 counter unchanged; LL2 rows are recovered by `fail-stale` like Space-Track rows; `fail-stale` has no per-invocation threshold, locks the account scope before the `ImportRun` (`FOR NO KEY UPDATE SKIP LOCKED`, staleness re-checked after the locks, one run per transaction), moves `planned` to `not_sent` and `sending` to `unknown` in the transaction that fails the run, also recovers `planned`/`sending` rows of runs that have already ended, and never resends a recovered request; with `_lock_import_run` taking `FOR NO KEY UPDATE`, a request row can be inserted from a separate session while the importer holds the run lock in an open data transaction (no wait), and writers of the same `ImportRun` are still serialised; every data source has exactly one link in `external_data_source_account_scopes` (existing LL2 sources linked explicitly by the migration, without changing LL2 behaviour or limit settings; the migration fails on any source without a decided assignment and verifies that none is left unlinked); `external_data_sources` keeps its table structure, columns, keys, constraints, data and existing triggers, with exactly one new deferred constraint trigger (decision 45); a source and its link inserted one after the other in one transaction commit successfully, and a transaction that creates a source without its link fails at commit (7.3); `create_data_source` requires `account_scope_key` (no default; an unknown key commits nothing) and creates the source and its link in one transaction; `ll2-register-source` keeps its arguments, checks and results and links each LL2 key to its fixed scope; links cannot be deleted or changed; the gate refuses a source without a link; exactly the scopes `spacetrack`, `launch_library_2_production` and `launch_library_2_development` are created by the migration; Space-Track has its own scope `spacetrack` and shares it with no LL2 source; `launch_library_2` is linked to `launch_library_2_production`; `launch_library_2_dev` and `launch_library_2_dev_historical` are in the shared scope `launch_library_2_development`; the gate locks the scope row and reads `clock_timestamp()` after the lock; with two concurrent processes on two sources of one scope, requests are serialised and counted together in the scope's account windows, while source- and class-specific rules of one source are never applied to the other; an unresolved `sending` row of one source (run no longer `running`, or stale or missing heartbeat by the central stale threshold shared with `fail-stale`, measured with the PostgreSQL clock, D18) blocks the other sources of its scope until `fail-stale`, while a `sending` row of a healthy running run counts towards windows but blocks nothing (two healthy LL2 development runs do not refuse each other); requests in different scopes do not wait for each other's lock; authentication events and block lifting take the same scope lock; an administrative auth event references an existing `users.id` and has a non-empty reason, and the command refuses an unknown user; every full SATCAT import whose request was answered and whose run the importer finalises has exactly one outcome row in `external_catalog_import_outcomes`, written in the same transaction as the run's final status, with all eight rule results, the baseline status, the counts and the metadata values; a validated baseline status only exists with a `completed`/`completed_with_warnings` run; outcome rows cannot be updated or deleted; the request row is not changed to record the outcome; stored valid observations of a failed import never count as a baseline and the delta refuses without a validated outcome row; a second run on unchanged data creates 0 records; a second SATCAT request on the same UTC day and any SATCAT request before 17:00 UTC are refused, also with two concurrent processes and after a restart (gate under the account-scope lock, class-slot backstop); every HTTP request (login, `whoami`, data, logout, new attempt) has a request row committed before sending; `planned` and `not_sent` rows do not count, `sending`, `completed`, `unknown` and possibly delivered `transport_error` rows do; a crash after `sending` yields `unknown`, never `not_sent`; a full import that fails any validation rule ends `failed`, stores only valid unique rows as observations, counts invalid and duplicate rows as failed records, registers each of them in `external_catalog_rejected_records` and leaves an existing baseline intact; the delta refuses without a baseline, uses the derived SATCAT `FILE` bookmark and gives no status to absent objects; login succeeds only on JSON `logged_in: true`; one login per run; a confirmed rejection or the second consecutive unclear outcome activates the block, a transport error neither counts nor resets; lifting requires an existing, active administrator and a non-empty `--reason`, appends `auth_block_cleared`, keeps the block history and starts nothing; every auth event has a reason category from the controlled list, unrecognised authentication outcomes are `auth_failure_unknown` with `unrecognized_auth_outcome` and count towards blocking, and non-authentication failures produce no auth event (D20, D23); the migration downgrade locks the new tables in a fixed order, refuses while operational rows exist and removes only its seed scopes (D20, D23); run timestamps come from the PostgreSQL clock, and a heartbeat is committed before every HTTP attempt and periodically during body reads and waits, so a healthy run with a long lookup batch is never treated as stale by the gate or by `fail-stale`, while a really stopped run is recovered (D21); the LL2 lookup batch commits its writes before the scope-check request (D21); once response headers are received a request is `completed`, with a body read or decoding failure recorded separately (D22); retry rules are enforced in the database (D22); a refusal because the own run has ended leaves the run status unchanged and makes the CLI exit non-zero (D22); no automatic retries of Space-Track requests; requests, outcomes, rejected records and auth events are never updated after their final state or deleted; request error categories are limited to the run categories plus `unknown_error`; the class-slot backstop is unique per account scope, request class and slot; the new PostgreSQL-specific tables are excluded from the SQLite API-test database and tested against PostgreSQL; no credentials, cookies, tokens or `whoami` identity in DB, logs or errors; governance tables and `Satellite` records unchanged. Starts only after the blockers in 17.3 are resolved and the phase is approved |
| **3.5.4 Current GP (explicit scope)** | gp parser and fingerprint v1, `spacetrack-import gp`, random minute, scope in configuration | Guard refuses a second GP run within 60 minutes and outside minutes 10–20 / 40–50; one data request per run; repeated element sets are `unchanged`; current-orbit query follows section 5; missing EPOCH/CREATION_DATE produce warnings |
| **3.5.5 Per-object history** (separate approval) | `gp_history` for a small object set, ledger, `trigger_type = historical` | No object is downloaded twice; historical observations never become current over regular ones; same `GP_ID` from `gp` and `gp_history` yields one record (if V3 holds) |
| **Later, separate design** | baseline comparison and `external_catalog_comparisons` (6.7), bulk-file path (6.5), bulk registration service, orbital read model, identification candidates and approved identifications | Each with its own audit and approval |

### 12.1 Scope of phase 3.5.3 [approved]

In scope:

1. Space-Track configuration and secure authentication (8, 8.1).
2. API client and request lifecycle (7.1 state machine).
3. Persistent request register `external_api_requests` (7.1), after
   approval of its schema, as a **shared component for all external
   sources** (D10): mandatory for Space-Track, for the existing LL2
   integration and for every future source. This item includes the
   **adaptation of the existing Launch Library 2 integration** to the
   register and the gate (7.2): every LL2 HTTP request and attempt
   registered and gated with its own row and retry reference, the
   approved LL2 classes, types and parameter allowlist, no LL2 windows,
   `/api-throttle/` outside the per-run budget, conservative
   registration of uncertain HTTP-client errors, LL2 import semantics
   and functionality unchanged, existing LL2 tests kept green plus
   tests for the registration. It also includes the generic changes
   the register needs: `_lock_import_run` taking `FOR NO KEY UPDATE`
   (D16) and the extension of `ingestion fail-stale` with request
   recovery under the lock order account scope → run, including the
   backstop for runs that have already ended (D16), with the central
   stale threshold, the missing-heartbeat rule, heartbeats on the
   PostgreSQL clock and the removal of `--stale-after-minutes` (D18),
   all run timestamps on the PostgreSQL clock and committed heartbeats
   before potentially long HTTP waits, including the restructured LL2
   lookup batch (D21).
4. Rate limiting and concurrency protection: gate, PostgreSQL clock,
   account windows per account scope, SATCAT class slot (7, 7.1); the
   Space-Track policy configured for the Space-Track sources only. This
   includes the account scopes of D12 and decision 44 (7.3), after
   approval of their schema: the tables `external_api_account_scopes`
   and `external_data_source_account_scopes`, the database invariant
   "exactly one link per source", source creation together with its
   link in one transaction with the required `account_scope_key`, the
   migration that creates the scopes `spacetrack`,
   `launch_library_2_production` and `launch_library_2_development` and
   explicitly links every existing source, the gate lock on the scope
   row, without changes to LL2 functionality or LL2 limit settings.
5. Authentication events `external_api_auth_events` and block
   management, including the unblock command (8.1), after approval of
   its schema; administrative actors reference the existing `users`
   table.
6. SATCAT parser and fingerprint (16.4, 16.6).
7. Full SATCAT import: first baseline and operator control imports
   (6.1 A).
8. Validation of the full catalog: the eight rules, the levels and the
   outcome cases (6.1 A.3–A.5); the immutable import outcome table
   `external_catalog_import_outcomes` (6.1 A.6, D11) and the individual,
   durable registration of rejected SATCAT rows in
   `external_catalog_rejected_records` (6.1 A.7), both after approval of
   their schema.
9. Daily delta import according to the approved rules (6.1 C).
10. Error handling (6.6); no automatic retries of Space-Track requests,
    new attempts only by an explicit administrator action (LL2 keeps its
    existing in-client retries, each attempt registered, 7.2).
11. CLI integration (register source, `satcat` full/control and delta,
    unblock, recovery through the existing stale-run command).
12. Tests against a controlled environment or mocks (fake Space-Track,
    MockTransport); no production requests in tests. The new
    PostgreSQL-specific tables are excluded from the SQLite API-test
    database (D17), which is a change to the test setup only.
13. PostgreSQL tests for the database concurrency and the invariants
    (two processes at the gate, `clock_timestamp()` after the lock, slot
    backstop, immutable final states, append-only events, rejected rows
    and import outcomes, validated baseline status only with a completed
    run in the same transaction, LL2 and Space-Track requests at the
    gate concurrently without affecting each other's limits, two sources
    of one account scope serialised and counted together at the scope
    lock, recovery and authentication writes under the scope lock,
    the unresolved-request definition including a missing heartbeat,
    request inserts from a separate session while the run lock is held
    `FOR NO KEY UPDATE`, recovery lock order and backstop, the
    class-slot backstop per account scope).
14. Documentation.

Out of scope (not implemented in phase 3.5.3):

* baseline comparisons (6.7), the table `external_catalog_comparisons`
  and any table for individual baseline differences;
* GP import (3.5.4) and GP_HISTORY import (3.5.5, with D3, V3, V5, V10
  still open);
* `TLERecord` integration (section 11);
* automatic creation or change of `Satellite` records;
* memberships, generations, orbital assignments;
* automatic identification and the review workflow;
* changes to existing `Source` relations or to existing ingestion tables
  and constraints (including the `import_runs.error_category` CHECK
  constraint); the new tables are additions next to them. Existing
  ingestion tables and their constraints stay unchanged. For
  `external_data_sources` the table structure, columns, keys,
  constraints, data and existing triggers stay unchanged, and no scope
  column is added (decision 44). The **only** addition is the one
  deferred constraint trigger of 7.3 (decision 45), which serves only
  to enforce that every new source has its account-scope link at
  commit. The source–scope relation lives in the new link table. (Not
  table changes, and in scope under items 3 and 4: the lock mode of
  `_lock_import_run`, the required `account_scope_key` of
  `create_data_source`, the extension of `ingestion fail-stale`, and
  the database clock for heartbeats and the central stale threshold of
  D18, and the database clock for all run timestamps and the heartbeat
  commits of D21.);
* any change to LL2 import semantics or functionality beyond the
  register integration of 7.2 (no new LL2 features, no change of LL2
  identities, windows, checkpoints, findings or outcomes); the one
  approved exception is the commit point of the reconciliation lookup
  batch (D21, 7.2 item 11);
* LL2 rate-limit windows (7.2 item 3);
* the procedure for moving a source to another account scope (7.3);
* outcome rows for SATCAT deltas (open, 6.1 A.6).

## 13. Open assumptions to verify

Status after 3.5.2a and after the follow-up verification (section 16)
in the last two columns; details and evidence in sections 15 and 16.
Where the design accepts an unknown, the decision is in section 17.

| # | Assumption | Blocks | Status (3.5.2a) | Status (sections 16–17) |
| --- | --- | --- | --- | --- |
| V1 | Field tables and quotes in this document match the pages exactly (fetched through a summarising tool) | 3.5.3 | Partly confirmed (quotes); `gp` field table not re-checked | Confirmed: 40 fields, 4 type differences (16.3) |
| V2 | Login endpoint, form fields, cookie, logout, failed-login response, session lifetime and expiry signalling, lockout policy | 3.5.3 | Mostly confirmed; cookie name, error response, lockout unknown | Unchanged; unknowns accepted under D4 conditions (8.1) |
| V3 | `GP_ID` is unique and immutable per element set, identical in `gp` and `gp_history` | 3.5.4 | Partly confirmed; immutability and cross-class identity unknown | Unchanged; identity decision before 3.5.4 |
| V4 | JSON representation of decimals and datetimes (string or number; datetime format without zone) | 3.5.3 | UTC confirmed; representation unknown | `satcat`: confirmed by response (strings, `null`, `YYYY-MM-DD`); `gp`: unknown |
| V5 | SATCAT-derived fields in `gp_history`: historical snapshot or current values | 3.5.4 (fingerprint) | Unknown | Unknown; fingerprint exclusion kept, `OBJECT_NAME`/`TLE_LINE0` open (16.7) |
| V6 | Query syntax: operators, `orderby`, `limit`/offset, maximum URL length and response size | 3.5.3 | Syntax confirmed; URL/list/response limits unknown | Unchanged; chunking and keyset paging |
| V7 | SATCAT: field list, one or more rows per object (`CURRENT`), response size of a full download | 3.5.3 | One row per object (`CURRENT` vestigial) confirmed; field list and completeness of one request unknown | Field list confirmed (16.4). Empirically confirmed for one request (16.11): `metadata/true` response shape, `ReturnedRows` = `Total` = 71,702 rows, one row per NORAD. Not confirmed: future stability of the shape, meaning of the metadata fields, completeness of every full request, `FILE` delta behaviour; D1 validation fails closed (6.1 A.3) |
| V8 | `satcat_change`: fields, frequency guideline | not used until verified | Scope confirmed; fields and frequency unknown | Fields confirmed; frequency unknown; still not used |
| V9 | Whether several comma-list requests in one run count as one GP query under "1 / hour" | scope size in 3.5.4 | Unknown | Unknown |
| V10 | Whether a retry after a failed `gp_history` or SATCAT request counts against the class guideline | retry rules | Unknown; design treats every sent request as counted | Unknown; register treats `unknown`/`transport_error` as possibly sent (7.1) |
| V11 | Yearly ZIP files: location, format (OMM or TLE), coverage, cadence, checksums, terms | bulk path | Unknown | Unknown |
| V12 | Response to exceeding a rate limit (HTTP status, body) and to maintenance | 3.5.3 (error mapping) | Unknown (only a non-normative example: HTTP 500) | Unknown; conservative mapping |
| V13 | Required citation wording for redistribution; whether derived analyses need it | any public display | Blanket approval with citation confirmed; wording unknown | Unchanged |

## 14. Risks

* **Account suspension** when guidelines are exceeded [doc]: mitigated by
  the cross-run planning step with class slots (7.1), conservative account limits and no automatic
  retries within the same interval.
* **Irreversible "1 / lifetime" downloads**: an identity mistake (V3)
  cannot be corrected by downloading again; hence history last.
* **Incomplete periodic history** (6.3): documented, visible through
  runs, never filled by interpolation.
* **Volume of a full history** (6.5): storage and throughput decisions
  before any bulk import.
* **Terms change without notice** [doc]: review before each phase that
  exposes data.
* **SATCAT delta misses changes** (3.5.2a completion): `FILE > N` is not
  proven to capture every change and `satcat` has no change timestamp
  (6.1 C); missed changes are only found by a later verified full
  import. Documented as a limit of the strategy, never presented as
  complete.
* **No SATCAT baseline** (3.5.2a completion, updated after 16.11): the
  metadata shape of one real response is known and the validation rules
  (6.1 A.3) match it. If Space-Track changes that structure, or the
  catalog grows past the observed `Limit`, the initial import fails by
  design and SATCAT stays without a baseline until the design is
  reviewed. Accepted: failing closed is safer than an unverified
  baseline.
* **Lost class slot after a crash** (3.5.2a completion): a request in
  doubt consumes its slot (7.1); for SATCAT a crash costs that UTC day.
  Accepted in favour of never exceeding a guideline.
* **Authentication block stops all imports** (3.5.2a completion): until
  an operator releases it, no run can log in (8.1). Accepted: a stopped
  import is recoverable, a locked or suspended account may not be.
* **Requests sent but not stored** (3.5.2a): for `gp_history` an
  unrecoverable loss of the one allowed download; mitigated by the
  `requested` → `stored` ledger and manual recovery (6.4).
* **Undercounted requests** (3.5.2a): counting runs instead of HTTP
  requests would exceed "30/min, 300/h" with chunked or paged runs;
  mitigated by the request register (7.1).
* **Analyst numbers reused** (3.5.2a): NORAD 80,000–89,999 can denote
  different objects over time (9.2).
* **Regression in the existing LL2 import** (D10): integrating the
  register touches a working importer. Mitigated by the "register, do
  not redesign" rule (7.2), the unchanged LL2 test suite as an
  acceptance criterion, and registration in separate transactions.
  Accepted side effects: a database failure of the register now stops an
  LL2 run before sending (`database_error`, 7.2 item 6), and a gate
  refusal because of an unresolved request in the account scope ends an
  LL2 run with `rate_limit` (D13, 7.2 item 8). Operators can tell the
  latter from a real LL2 HTTP 429 only by its error summary, which is
  why the summary must name the internal request gate.
* **Cross-source interference** (D10, D12): a shared gate could let one
  source's rules or traffic block another. Mitigated by per-source
  policy, per-account-scope windows and one lock per account scope
  (7.3): sources in different scopes never wait for each other.
  Accepted within a scope: sources that share a scope share its
  windows, wait for one lock, and are blocked together by an
  unresolved request (7.1 step 5) of any of them.
* **Interim LL2 scopes too strict, too lenient or mistaken for
  evidence** (D12, D17): the two LL2 development sources share
  `launch_library_2_development` although their account identity is
  unknown; this can only count or serialise more than needed, never
  less. The production source has its own provisional scope
  `launch_library_2_production`; if production and development in fact
  share one LL2 budget, their requests are not serialised together.
  Accepted for 3.5.3 because no LL2 windows are configured (LL2 relies
  on its own 429 handling, 7.2 item 3), so the scopes do not undercount
  any configured limit. Both assignments are documented as technical
  and provisional, never as proof about accounts (7.3). Moving a source
  requires verification and the move procedure first.
* **Register session hangs on the run lock** (D16): with the existing
  `FOR UPDATE` run lock, inserting a request row from the register's
  separate session would wait for the importer's own open transaction,
  a hang PostgreSQL cannot detect. Mitigated by changing
  `_lock_import_run` to `FOR NO KEY UPDATE` (7.1); to be proven by a
  PostgreSQL test before the LL2 integration is accepted. Residual
  risk: any future code that locks run rows `FOR UPDATE` in an open
  transaction across HTTP calls reintroduces the hang.
* **Spurious refusals within a shared scope** (D13, D16): if every
  `sending` row blocked the scope, two healthy runs in one scope would
  fail each other with `rate_limit`. Mitigated by the definition of an
  unresolved request (7.1 step 5): only `sending` rows of runs that are
  no longer `running` or have a stale or missing heartbeat block.
  Residual risk: a run whose heartbeat lapses (for example a process
  that hangs or is suspended) blocks its scope until it heartbeats
  again or is recovered; the threshold is the central one shared with
  `fail-stale` (D18). A heartbeat written inside a long, uncommitted
  importer transaction would not be visible to the gate; this is not
  accepted as a risk: heartbeats are committed before every
  potentially long HTTP wait at safe commit boundaries (D21, 7.1), to
  be proven by the PostgreSQL tests of the implementation design
  (section 6.9).
* **Leftover request rows of ended runs** (D16): a process that dies
  after finalising its run but before finalising a request row leaves
  a `sending` row that blocks its scope. Mitigated by the recovery
  backstop (7.1); there is no database guard on `import_runs` for
  this, because that would change an existing table.
* **Database clock in tests** [recommendation; clock rule approved,
  D18]: the gate, heartbeats and `fail-stale` use `clock_timestamp()`,
  which tests cannot set, so time-dependent rules (17:00 UTC, the
  UTC-day slot, sliding windows, heartbeat staleness) are hard to test
  end to end. Tests never combine an application clock and the
  database clock in one decision (D18). Recommended for the
  implementation design: a pure decision function (time plus relevant
  rows → decision) tested with arbitrary times, plus PostgreSQL tests
  for "clock read after the lock", heartbeats relative to the database
  clock, and concurrency. Existing tests that assert heartbeat values
  from an injected application clock must be rewritten.
* **Wrong or missing scope assignment** (D12, decision 44): a source
  assigned to the wrong scope would be counted against the wrong
  budget; a source without a link could not be gated. Mitigated by
  explicit assignment per key (never derived from a URL, no default
  scope), the link table with its database invariant (including the
  deferred constraint trigger, decision 45), a migration that backfills
  explicitly and fails on any unassigned or unlinked source, links that cannot change until an
  explicit, recorded move procedure exists (open, 7.3), and a gate that
  refuses when no link is found.
* **Baseline inferred from the wrong evidence** (D11): stored valid
  observations or a `completed` request could be mistaken for a
  baseline. Mitigated by the levels of 6.1 A.4: only an outcome row with
  a validated baseline status counts.

## 15. Verification results (phase 3.5.2a, 2026-12-21)

### 15.1 Sources

The operator saved the login-gated page `https://www.space-track.org/documentation`
from a logged-in browser session on 2026-12-21 (three saves of the same
page, containing the tabs API, How To, FAQ, Legend, TLE, ODR and User
Agreement) and supplied the files. No login, API request, credential or
cookie was used for this verification. Account details visible in the
saved pages are not reproduced. Not provided and therefore not checked:
any `modeldef` page (in particular `satcat`), the cloud storage site for
the yearly ZIP files, the test server. Items marked [example] come from
user-contributed code on the page, published "as-is, with no warranty".

Status values: **confirmed** (stated in the source), **refuted** (the
source contradicts the assumption), **unknown** (not in the provided
sources; not inferred).

These verification statuses describe Space-Track facts only. Design
statuses ([approved], [assumption], [future]) are defined at the top of
this document and recorded in section 17.

### 15.2 Verification table

| Aanname-ID | Status | Vastgestelde waarde | Bron en bewijs | Gevolg voor het ontwerp | Implementatieblokkade |
| --- | --- | --- | --- | --- | --- |
| V1 | Confirmed for the quotes used here; `gp` field table not re-checked | Guideline table, FAQ and Legend quotes match; GP_HISTORY now "over 220 million records" (FAQ: "over 138 Million") | API tab, API Use Guidelines; FAQ tab | Counts updated (6.5); field table stays [modeldef] from 3.5.2 | No for 3.5.3 (SATCAT does not use the `gp` table); re-check `gp` modeldef before 3.5.4 |
| V2 login | Confirmed | `POST https://www.space-track.org/ajaxauth/login`, form fields `identity`, `password` | How To: "login by sending a HTTP POST request ('identity=your_username&password=your_password') to: https://www.space-track.org/ajaxauth/login"; "Using ANY other access URL will cause the attempt to fail." | Fixed path; POST body only (section 8) | No |
| V2 session | Confirmed | Encrypted cookie, valid 2 hours, extended by `GET /app/data/whoami` (`logged_in`, `identity`, `session_expiration`) | How To: "space-track.org uses encrypted cookies for session handling."; "Cookies are valid for 2 hours. To check if your current cookie is still valid and extend its lifetime by another 2 hours, make a GET request to https://www.space-track.org/app/data/whoami." | In-memory jar; login verified via `whoami`; `identity` redacted | No |
| V2 logout | Confirmed (endpoint); method unknown | `/ajaxauth/logout` | How To: "Logout by sending a https://www.space-track.org/ajaxauth/logout request" (examples use GET) | Logout at end of run, counted as a request | No |
| V2 cookie name | Unknown | Not in visible text | Only an inactive HTML comment, with "though this can change" | Do not depend on a name | No |
| V2 failed login | Unknown (non-normative hints only) | Example: HTTP 200 does not mean logged in; 401 for bad credentials | [example] Python: "we get a 200 to say the web site got the data, not that we are logged in"; "a 401 failure shows you have bad credentials" | Success only via `whoami.logged_in == true`; every other outcome is a generic auth failure, no retry | **Yes for 3.5.3**, unless the owner accepts the `whoami` check as sufficient |
| V2 lockout | Unknown | Not documented; only suspension for guideline violations | API tab: accounts may be suspended, permanently for repeat offenders | No automatic login retries | **Yes for 3.5.3** (owner must accept the unknown or ask Space-Track) |
| V3 | Partly confirmed | Labelled "unique ephemerides identifier"; usable as a sequential paging id; `gp_history` uses the same predicates as `gp` | API tab, GP class: "unique ephemerides identifier (GP_ID)"; "order by a sequential id and request rows beyond the last id you received (e.g. orderby/gp_id asc with gp_id/>last_id/limit/1000)"; FAQ: GP_History "uses the very same elements or "predicates" as the GP class" | `GP_ID` stays `external_id` for `gp`; keyset paging; immutability and cross-class identity not assumed | No for 3.5.3; **yes for 3.5.4 and 3.5.5** (merging `gp` and `gp_history` records) |
| V4 | Partly confirmed | All times UTC; JSON is the preferred format; number/string representation and datetime format unknown | FAQ: all times UTC; API tab: "JSON… Preferred format"; only the [example] Python code treats values as strings (`float(e['MEAN_MOTION'])`) | Parser accepts strings and numbers, keeps decimals as strings in payload, parses datetimes as naive-UTC with and without fraction; unknown shapes become findings | **Yes for 3.5.3** until one real or test-server response shape is approved (or the tolerant parser is accepted) |
| V5 | Unknown | Not stated | — | `gp_history` SATCAT-derived fields excluded from any fingerprint comparison with `gp` until known | No for 3.5.3; yes for 3.5.5 |
| V6 | Confirmed (syntax); unknown (limits) | Operators `>` `<` `<>` `,` `--` `null-val` `~~` `^` `now`; `orderby` (multiple), `limit/x,offset`, `metadata/true`, `emptyresult/show`, `format/json`; large offsets discouraged | API tab, REST operators and predicates; "To page through large result sets, do not increase the offset. Instead, order by a sequential id…"; "metadata/true Includes data about the request (total # of records, request time, etc)" | Keyset paging; configurable chunk size; every chunk/page counted | No for syntax; URL/response limits are a risk handled by chunking |
| V7 | Partly confirmed | One valid row per object (`CURRENT` vestigial); COMMENTCODE 1–5; RCSVALUE median RCS since 28 May 2026, 0 without permission; daily delta via `file/>N` ("15% of records"); field list and completeness of one full request unknown | API tab, SATCAT class: "The vestigial "CURRENT" predicate… all valid records in this class now have 'Y' value"; guideline row: "only access the SATCAT API once per day"; "Download only the 15% of records that have changed… Use the "/file/{number}" key/value pair" | Decision D1 (6.1); `metadata/true` total check; field list from `satcat` modeldef | **Yes for 3.5.3** (field list and D1) |
| V8 | Partly confirmed | ~60 days of changes for INTLDES, NORAD_CAT_ID, SATNAME, COUNTRY, LAUNCH, DECAY; not in guideline table | API tab, class list: "satcat_change \| ~60 days of history showing changes…" | Still not used | No |
| V9 | Unknown | Only "combine queries… comma-delimited list" instead of "hundreds of individual" queries | API tab, Retrieval Strategy: "Do not send hundreds of individual /class/gp/ or /class/satcat/ queries…" | Scope limited to one request per GP run | Scope limit for 3.5.4, not a blocker |
| V10 | Unknown | — | GP_HISTORY row: "do not download it again" (no retry rule) | Every sent request counts; `gp_history` never retried automatically | No for 3.5.3 (conservative rule); yes for 3.5.5 ledger design |
| V11 | Unknown | Link only | GP_HISTORY row: download yearly ZIP files "from our cloud storage site instead" | Bulk path stays design-only | No (not planned) |
| V12 | Unknown | Example comment only: HTTP 500 "probably the rate throttle" | [example] Python comment; API tab: "To avoid error messages, please limit your query frequency" | Any 429/5xx or unexpected body ends the run with `rate_limit` or `remote_error`, no retry in the same interval | No (conservative mapping), but tests can only use assumed responses |
| V13 | Partly confirmed | Blanket approval for basic SSA data conditioned on citation; ODR needed otherwise; wording not given | ODR tab: "express blanket approval for transfer/redistribution of basic SSA data… conditioned on appropriate citation"; Contact page: "For permission to redistribute space-track data… submit an Orbital Data Request"; User Agreement: "agrees not to transfer any data… without prior express approval" ("Current as of 1 August 2019") | Internal use only until wording is agreed | No for 3.5.3–3.5.5 (internal); yes for any public display |

### 15.3 Additional findings

* **GP schedule window** tightened to 10–20 minutes before or after the
  hour (6.2) [doc-auth].
* **`file/>N` deltas**: FILE is a bookmark, not an identity; "query
  space-track not more than once every 4 hours" for such deltas [doc-auth].
* **`modeldef`**: "only query the modeldef once at the start of a
  script's run" [doc-auth]; the client never calls it per request.
* **Test server**: "Contact Us to request access to our test server"
  [doc-auth]; requesting access is an operator action, recommended
  before 3.5.3 to resolve V2, V4 and V12 without touching production.
* **Analyst range** 80,000–89,999 is reused (9.2).
* **Public TLEs**: "A TLE AVAILABLE TO THE PUBLIC SHOULD NOT BE USED FOR
  CONJUNCTION ASSESSMENT PREDICTION" (User Agreement); unchanged.

### 15.4 Design checks requested in 3.5.2a

| Check | Result | Change |
| --- | --- | --- |
| Can the rate limiter count API requests across runs? | **No** with the current design: the in-process limiter forgets requests when the process ends and `import_runs` has no request count; a run is several requests (login, `whoami`, chunks, pages, logout) | Persistent request ledger (section 7); decision D2 |
| Is `gp_history` recovery safe when a request succeeded but storage or processing failed? | **No** with a ledger derived from completed runs: the object would be downloaded again, against "do not download it again" | `requested` → `stored` ledger, durable raw storage before `stored`, no automatic retry (6.4); decision D3 |
| Do the NORAD text identity and the INTEGER column fit together? | **Yes**, with a canonical decimal text without leading zeros, range 1–999,999,999 (INTEGER max 2,147,483,647); analyst range is a semantic risk | Canonicalisation rule (9.2) |
| Can a full SATCAT import be complete within the official frequency? | **Only if one request returns the whole catalog**, which is not documented; a multi-request full import on one day exceeds "once per day" | Decision D1 (6.1): one full request with `metadata/true` check, then daily `file/>N` |

### 15.5 Open decisions

| ID | Decision | Needed before | Status (section 17) |
| --- | --- | --- | --- |
| D1 | SATCAT strategy: daily full request versus initial full request plus daily `file/>N`; behaviour when one full request is incomplete | 3.5.3 | Approved (17.1): full import with hard-failing validation, control imports, daily delta not claimed complete (6.1) |
| D2 | Persistent request ledger: new table or extension of the foundation (schema change, separate approval) | 3.5.3 | Approved as `external_api_requests` (7.1); schema details and migration not approved |
| D3 | `gp_history` ledger and raw response storage (`requested`/`stored`, manual recovery) | 3.5.5 | Open for 3.5.5 |
| D4 | Accept the unknown V2 points (cookie name, error response, lockout) with the `whoami` check and no retries, or obtain clarity first (test server or Space-Track support) | 3.5.3 | Approved (17.1), with `external_api_auth_events` and block rules (8.1); schema details not approved |

## 16. Aanvullende documentatieverificatie

Follow-up verification of phase 3.5.2a, carried out on **2026-12-21**
with only the files supplied by the operator. No login, API request,
test server, credential, cookie, CSRF token or external source was used.
Account details visible in the saved pages are not reproduced. Where
this section contradicts sections 1–15, this section takes precedence;
the corrections made to earlier sections are listed in 16.10.

Evidence categories used in this section (in addition to the markers at
the top of this document):

* **[modeldef]**: official model definition page (field, type, null,
  key, default, extra);
* **[response]**: a real API response saved and supplied by the
  operator; it shows the actual representation of *that* response, not
  a documented guarantee;
* **derived**: a conclusion drawn from documentation, not stated in it;
* **not confirmed** / **contradictory**: as the words say.

### 16.1 Files examined

| File (as supplied) | Content | Origin (from the file) |
| --- | --- | --- |
| `gp_format.htm` | `gp` model definition, 40 fields | saved from `https://www.space-track.org/basicspacedata/modeldef/class/gp/format/html` |
| `gp_history.htm` | `gp_history` model definition, 40 fields | saved from `…/modeldef/class/gp_history/format/html` |
| `satcat_format.htm` | `satcat` model definition, 24 fields | saved from `…/modeldef/class/satcat/format/html` |
| `satcat_debut.htm` | `satcat_debut` model definition, 25 fields | saved from `…/modeldef/class/satcat_debut/format/html` |
| `satcat_change.htm` | `satcat_change` model definition, 13 fields | saved from `…/modeldef/class/satcat_change/format/html` |
| `json_response.json` | one JSON array with one `satcat` row (NORAD 25544); no metadata wrapper | API response supplied by the operator; the request URL is not recorded in the file |
| `spacetract_tle.html`, `spacetrack_faq.html`, `spacetrack_ssa.html` | the documentation page (same tabs and text as in 15.1), TLE, FAQ and ODR tab active | saved from `https://www.space-track.org/documentation#/tle`, `#/faq`, `#/odr` |
| `spacetrack_satcat.html` | site home page, SATCAT tab (web table, Recent ELSETs and SSR panels) | saved from `https://www.space-track.org/#/catalog`; page clock 2026-12-21 21:02 UTC |

All tables were compared programmatically (field names, order, type,
null, key, default) to rule out transcription errors. The Key and Extra
columns are empty for **every** field in all five model definitions.

### 16.2 Verification table V1–V13

| ID | Status after this verification | Established value | Source and evidence | Consequence |
| --- | --- | --- | --- | --- |
| V1 | **Confirmed** [modeldef] | `gp` and `gp_history`: **40** fields (not 39), identical names and order; exactly 4 type differences (`EPHEMERIS_TYPE`, `RCS_SIZE`, `LAUNCH_DATE`, `DECAY_DATE`); identical nullability. Field types in 9.1 are correct; the count was wrong (corrected, 16.10) | `gp_format.htm`, `gp_history.htm`; full comparison in 16.3 | No field missing from the design. Fingerprint and parser use the 16.3 table |
| V2 | Unchanged: mostly confirmed; cookie name, failed-login response and lockout **not confirmed** | No new authentication information in the supplied files | How To tab as in 15.2 (identical text in the three documentation saves) | See D4 (16.8) |
| V3 | **Partly confirmed**, unchanged in substance | `GP_ID` int(10) unsigned NOT NULL in both classes [modeldef]; no key declared (Key empty for every field, including `NORAD_CAT_ID` in `gp`, so an empty Key says nothing about uniqueness) | `gp_format.htm`, `gp_history.htm`; "unique ephemerides identifier (GP_ID)", paging example `orderby/gp_id asc` with `gp_id/>last_id` [doc-auth] | Uniqueness: labelled, not specified. Sequential/pageable: documented. Immutability: **not confirmed**. Same value in `gp` and `gp_history`: **not confirmed**. See 16.5 |
| V4 | **Confirmed for `satcat`** [response]; **not confirmed for `gp`/`gp_history`** | In the `satcat` response every non-null value is a JSON **string**, including integer and decimal columns (`"25544"`, `"92.91"`, `"422"`, `"0"`, `"9683"`); NULL columns are JSON `null`; `date` columns as `"YYYY-MM-DD"` | `json_response.json` (16.4); `satcat` has no datetime column, so no datetime format is shown | Parser rules in 16.6. `EPOCH`/`CREATION_DATE` text format and the representation of `gp` decimals remain unknown |
| V5 | **Not confirmed** | The SATCAT-derived columns in `gp`/`gp_history` come from the satellite catalog; whether `gp_history` keeps the values as of publication or shows current catalog values is not stated | API tab, GP class: "expanded elset filtering based on additional object metadata from the satellite catalog like: … (RCS_SIZE) … (OBJECT_TYPE) … (SITE) … (LAUNCH_DATE) … (DECAY_DATE) … (COUNTRY_CODE)"; nothing on time semantics | Fingerprint exclusion stays (16.7); new point: `OBJECT_NAME` and `TLE_LINE0` are also catalog-derived and change on renaming |
| V6 | Unchanged: syntax **confirmed**, limits **not confirmed** | No maximum URL length, list length, response size or server-side row limit in any supplied file | API tab, REST predicates; nothing in the model definitions | Chunking and keyset paging as in section 6; see 16.8 (D1) |
| V7 | **Field list confirmed** [modeldef]; representation confirmed [response]; completeness of one full request **not confirmed**; metadata shape **not confirmed** | 24 fields (16.4); `NORAD_CAT_ID` **nullable**; no key; no change timestamp; `FILE` smallint(5) unsigned NOT NULL default 0; `CURRENT` enum('Y','N') NOT NULL default 'N'; aliases `OBJECT_NAME`/`SATNAME`, `OBJECT_ID`/`INTLDES`, `OBJECT_NUMBER`/`NORAD_CAT_ID` carry equal values in the sample | `satcat_format.htm`; `json_response.json`; web table "Showing 1 to 10 of 71,702 entries" (`spacetrack_satcat.html`) | D1 assessment (16.8). Catalog size order of magnitude: ~72,000 rows on 2026-12-21 (web table; derived as indicator, not a documented API count) |
| V8 | **Fields confirmed** [modeldef]; frequency **not confirmed** | 13 fields: `NORAD_CAT_ID`, `OBJECT_NUMBER`, `CURRENT_`/`PREVIOUS_` pairs for NAME, INTLDES, COUNTRY, LAUNCH, DECAY, and `CHANGE_MADE` datetime; `NORAD_CAT_ID` nullable | `satcat_change.htm`; class still absent from the guideline table | Still not used (no documented frequency) |
| V9 | Not confirmed | — | No supplied file addresses several queries within one run | Scope limit for 3.5.4 unchanged |
| V10 | Not confirmed | — | GP_HISTORY row: "do not download it again"; no retry rule | Conservative rule unchanged (D3) |
| V11 | Not confirmed | Link only | GP_HISTORY row and class description: zip files "by year from our cloud storage site" | Bulk path stays design-only |
| V12 | Not confirmed | Only "To avoid error messages, please limit your query frequency" [doc-auth] and the HTTP 500 hint [example] | API tab; Python example | Conservative error mapping unchanged |
| V13 | Partly confirmed, unchanged | Blanket approval "conditioned on appropriate citation"; no wording | ODR tab (`spacetrack_ssa.html`), as in 15.2 | Internal use only until wording is agreed |

### 16.3 `gp` versus `gp_history` [modeldef]

| Field | `gp` type | `gp_history` type | Null (both) | Default | Same? |
| --- | --- | --- | --- | --- | --- |
| `CCSDS_OMM_VERS` | varchar(3) | varchar(3) | NO |  | yes |
| `COMMENT` | varchar(33) | varchar(33) | NO |  | yes |
| `CREATION_DATE` | datetime | datetime | YES |  | yes |
| `ORIGINATOR` | varchar(7) | varchar(7) | NO |  | yes |
| `OBJECT_NAME` | varchar(25) | varchar(25) | YES |  | yes |
| `OBJECT_ID` | varchar(12) | varchar(12) | YES |  | yes |
| `CENTER_NAME` | varchar(5) | varchar(5) | NO |  | yes |
| `REF_FRAME` | varchar(4) | varchar(4) | NO |  | yes |
| `TIME_SYSTEM` | varchar(3) | varchar(3) | NO |  | yes |
| `MEAN_ELEMENT_THEORY` | varchar(4) | varchar(4) | NO |  | yes |
| `EPOCH` | datetime(6) | datetime(6) | YES |  | yes |
| `MEAN_MOTION` | decimal(13,8) | decimal(13,8) | YES |  | yes |
| `ECCENTRICITY` | decimal(13,8) | decimal(13,8) | YES |  | yes |
| `INCLINATION` | decimal(7,4) | decimal(7,4) | YES |  | yes |
| `RA_OF_ASC_NODE` | decimal(7,4) | decimal(7,4) | YES |  | yes |
| `ARG_OF_PERICENTER` | decimal(7,4) | decimal(7,4) | YES |  | yes |
| `MEAN_ANOMALY` | decimal(7,4) | decimal(7,4) | YES |  | yes |
| `EPHEMERIS_TYPE` | tinyint(4) | tinyint(3) unsigned | YES | 0 | **no** |
| `CLASSIFICATION_TYPE` | char(1) | char(1) | YES |  | yes |
| `NORAD_CAT_ID` | int(10) unsigned | int(10) unsigned | NO |  | yes |
| `ELEMENT_SET_NO` | smallint(5) unsigned | smallint(5) unsigned | YES |  | yes |
| `REV_AT_EPOCH` | mediumint(8) unsigned | mediumint(8) unsigned | YES |  | yes |
| `BSTAR` | decimal(19,14) | decimal(19,14) | YES |  | yes |
| `MEAN_MOTION_DOT` | decimal(9,8) | decimal(9,8) | YES |  | yes |
| `MEAN_MOTION_DDOT` | decimal(22,13) | decimal(22,13) | YES |  | yes |
| `SEMIMAJOR_AXIS` | double(12,3) | double(12,3) | YES |  | yes |
| `PERIOD` | double(12,3) | double(12,3) | YES |  | yes |
| `APOAPSIS` | double(12,3) | double(12,3) | YES |  | yes |
| `PERIAPSIS` | double(12,3) | double(12,3) | YES |  | yes |
| `OBJECT_TYPE` | varchar(12) | varchar(12) | YES |  | yes |
| `RCS_SIZE` | char(6) | varchar(6) | YES |  | **no** |
| `COUNTRY_CODE` | char(6) | char(6) | YES |  | yes |
| `LAUNCH_DATE` | date | varchar(10) | YES |  | **no** |
| `SITE` | char(5) | char(5) | YES |  | yes |
| `DECAY_DATE` | date | varchar(10) | YES |  | **no** |
| `FILE` | bigint(20) unsigned | bigint(20) unsigned | YES |  | yes |
| `GP_ID` | int(10) unsigned | int(10) unsigned | NO |  | yes |
| `TLE_LINE0` | varchar(27) | varchar(27) | YES |  | yes |
| `TLE_LINE1` | varchar(71) | varchar(71) | YES |  | yes |
| `TLE_LINE2` | varchar(71) | varchar(71) | YES |  | yes |

Answers to the V1 questions:

* **Type differences**: only the four rows marked **no**. `LAUNCH_DATE`
  and `DECAY_DATE` are `date` in `gp` but free text `varchar(10)` in
  `gp_history`, so their content in `gp_history` is not guaranteed to be
  a valid date (derived from the type).
* **Nullable**: everything except the nine NOT NULL fields
  (`CCSDS_OMM_VERS`, `COMMENT`, `ORIGINATOR`, `CENTER_NAME`, `REF_FRAME`,
  `TIME_SYSTEM`, `MEAN_ELEMENT_THEORY`, `NORAD_CAT_ID`, `GP_ID`), in both
  classes.
* **Guaranteed present**: NOT NULL guarantees a non-null database value,
  not presence of the key in every JSON row; key presence is not
  documented (derived caution; the `satcat` sample contains every field
  including null ones).
* **`GP_ID` and `NORAD_CAT_ID`** are integer columns (`int(10) unsigned`,
  maximum 4,294,967,295) [modeldef]. In JSON they may arrive as strings
  (shown for `satcat`, 16.4); the NORAD canonical-text rule (9.2) covers
  both. A `GP_ID` above 2,147,483,647 would not fit a PostgreSQL INTEGER;
  `external_id` is text, so this is no problem for the foundation.
* **Date/time fields**: `EPOCH` datetime(6) (microseconds) and
  `CREATION_DATE` datetime (seconds), both **nullable**; `LAUNCH_DATE`
  and `DECAY_DATE` (see above). All UTC [doc].
* **Fields not in the design**: none; every one of the 40 fields is
  listed in 9.1.

### 16.4 `satcat` model definition and the supplied response

| Field | Type | Null | Default | Value in [response] (NORAD 25544) | JSON type |
| --- | --- | --- | --- | --- | --- |
| `INTLDES` | char(12) | NO |  | `"1998-067A"` | string |
| `NORAD_CAT_ID` | int(10) unsigned | YES |  | `"25544"` | string |
| `OBJECT_TYPE` | varchar(12) | YES |  | `"PAYLOAD"` | string |
| `SATNAME` | char(25) | NO |  | `"ISS (ZARYA)"` | string |
| `COUNTRY` | char(6) | NO |  | `"CIS"` | string |
| `LAUNCH` | date | YES |  | `"1998-11-20"` | string |
| `SITE` | char(5) | YES |  | `"TTMTR"` | string |
| `DECAY` | date | YES |  | `null` | null |
| `PERIOD` | decimal(12,2) | YES |  | `"92.91"` | string |
| `INCLINATION` | decimal(12,2) | YES |  | `"51.63"` | string |
| `APOGEE` | bigint(20) unsigned | YES |  | `"422"` | string |
| `PERIGEE` | bigint(20) unsigned | YES |  | `"412"` | string |
| `COMMENT` | char(32) | YES |  | `null` | null |
| `COMMENTCODE` | tinyint(3) unsigned | YES |  | `null` | null |
| `RCSVALUE` | int(11) | NO | 0 | `"0"` | string |
| `RCS_SIZE` | varchar(6) | YES |  | `"LARGE"` | string |
| `FILE` | smallint(5) unsigned | NO | 0 | `"9683"` | string |
| `LAUNCH_YEAR` | smallint(5) unsigned | NO | 0 | `"1998"` | string |
| `LAUNCH_NUM` | smallint(5) unsigned | NO | 0 | `"67"` | string |
| `LAUNCH_PIECE` | varchar(3) | NO |  | `"A"` | string |
| `CURRENT` | enum('Y','N') | NO | N | `"Y"` | string |
| `OBJECT_NAME` | char(25) | NO |  | `"ISS (ZARYA)"` | string |
| `OBJECT_ID` | char(12) | NO |  | `"1998-067A"` | string |
| `OBJECT_NUMBER` | int(10) unsigned | YES |  | `"25544"` | string |

`satcat_debut` has exactly these 24 fields with identical definitions
plus `DEBUT` datetime, nullable [modeldef]. Consequence for the design:
the field `DEBUT` does **not** exist in `satcat`; 9.2 listed it there
(corrected, 16.10).

Observations (status in brackets):

* **Identity.** `NORAD_CAT_ID` is **nullable** and no key is declared
  [modeldef]. The record rule "`satcat` without `NORAD_CAT_ID` → failed
  record" (section 4) and the duplicate-row finding (6.1) are therefore
  necessary, not just defensive. `OBJECT_NUMBER` is also nullable; it
  must not be used as a fallback identity (derived: equality with
  `NORAD_CAT_ID` is shown for one row only, not documented).
* **Aliases.** `SATNAME`=`OBJECT_NAME`, `INTLDES`=`OBJECT_ID`,
  `NORAD_CAT_ID`=`OBJECT_NUMBER` in the one sample row [response]; the
  model definition declares them as separate columns with different
  nullability. Not documented as aliases; when the values differ, the
  parser reports a finding and changes nothing.
* **`FILE`.** smallint(5) unsigned, NOT NULL, default 0 [modeldef];
  `"9683"` in the sample. In `gp`/`gp_history` `FILE` is bigint(20) and
  the documented `gp` example values are seven digits ("1339414"). The
  SATCAT file number is therefore a **separate sequence** from the GP
  file number (derived from types and examples). Bookmarks are stored
  per class and never compared across classes. A row with the default
  `FILE = 0` would never be returned by a `file/>N` delta (derived);
  such rows are reported when seen in a full download.
* **`CURRENT`.** NOT NULL with default `'N'` [modeldef], documented as
  vestigial with all valid records `'Y'` [doc-auth]. A row with `'N'`
  becomes a finding.
* **No change timestamp** in `satcat` [modeldef]: `source_updated_at`
  stays NULL (section 4 confirmed). `satcat_change.CHANGE_MADE` exists
  but that class is not used (V8).
* **Analyst objects.** "Note: There will be no SATCAT entries for analyst
  objects." The home page names two analyst ranges: "satellite numbers
  between 80000 and 89999" and, for Space Fence analyst objects,
  "satellite numbers between 270,000 and 339,999" (`spacetrack_satcat.html`,
  Recent ELSETs panel). A `gp` record in these ranges without a SATCAT
  row is expected, not a finding. Whether numbers in the Space Fence
  range are reused like the 80,000–89,999 range is **not confirmed**;
  until known, both ranges are flagged (extends 9.2).
* **Web table versus API.** The SATCAT web table loads from an internal
  endpoint (`master/loadSatCatData`), not from the API. The API overview
  says it "is identical to the data returned in the site's Graphical User
  Interface (GUI)" [doc-auth]; the count of 71,702 rows is therefore an
  indication of the expected size of a full download, not an API
  guarantee.

### 16.5 GP_ID identity (V3)

| Property | Status | Evidence |
| --- | --- | --- |
| Unique | Labelled, not specified | "unique ephemerides identifier (GP_ID)" [doc-auth]; no key in the model definition (Key empty for all fields, so no inference either way) |
| Sequential, usable for paging | Confirmed | "order by a sequential id and request rows beyond the last id you received (e.g. orderby/gp_id asc with gp_id/>last_id/limit/1000)" [doc-auth] |
| Immutable for the life of an element set | **Not confirmed** | Nothing in the supplied files |
| Same value in `gp` and `gp_history` | **Not confirmed** | Same column definition in both classes [modeldef] and "uses the very same elements or "predicates" as the GP class" [doc-auth] describe the schema, not the values |
| Safe as stable external identity | **Not confirmed** (follows from the two rows above) | — |

`GP_ID` remains the proposed `external_id` for `gp` (section 4), but the
decision must be taken explicitly before the first `gp` record is
stored (3.5.4), with the composite fallback of section 4 as the
alternative.

### 16.6 JSON representation and parser rules (V4)

Facts: the `satcat` response encodes integers and decimals as JSON
strings and empty columns as `null` [response]; no `gp`/`gp_history`
response and no datetime value were supplied. Documentation does not
specify JSON types. A parser that accepts **both** representations is
safe provided it never converts ambiguous input silently. Recommendations
(not implemented):

1. The payload stores the row exactly as received; normalisation is only
   for typed views and validation.
2. **Integer columns** (`NORAD_CAT_ID`, `GP_ID`, `FILE`, `COMMENTCODE`,
   `APOGEE`, …): accept a JSON integer or a string matching `^[0-9]+$`;
   reject booleans, floats, exponents, signs, whitespace and empty
   strings; check the declared unsigned range.
3. **Decimal columns**: accept a string matching a plain decimal
   (`^-?[0-9]+(\.[0-9]+)?$`) or a JSON number parsed as a decimal from
   the original token, never through binary floating point; reject
   exponent notation unless a real response shows it (`BSTAR` may need
   it: unknown, to be checked against the first `gp` response).
4. **Null and empty**: JSON `null` is NULL. An empty string is **not**
   silently NULL: for NOT NULL columns it is a validation error, for
   nullable columns a warning finding.
5. **Dates** (`LAUNCH`, `DECAY`, `LAUNCH_DATE`, `DECAY_DATE`): strict
   `YYYY-MM-DD`; anything else (possible in `gp_history`'s
   `varchar(10)`) is kept in the payload and reported, the typed value
   stays NULL.
6. **Datetimes** (`EPOCH`, `CREATION_DATE`, `DEBUT`, `CHANGE_MADE`):
   format unknown. Accept only the shapes seen in an approved sample;
   until then an unparseable value yields `invalid_time` (section 4), no
   guessing of zones (all UTC [doc]).
7. **Enumerations** (`CURRENT`, `RCS_SIZE`, `OBJECT_TYPE`): unknown
   values are stored and reported, never mapped.
8. **Unknown or missing keys**: unknown keys are kept in the payload and
   reported once per run; a missing NOT NULL key is a validation error.

### 16.7 SATCAT-derived fields in GP_HISTORY (V5)

Not resolved. The fingerprint v1 proposal (section 4) excludes
`OBJECT_TYPE`, `RCS_SIZE`, `COUNTRY_CODE`, `LAUNCH_DATE`, `SITE` and
`DECAY_DATE`; that remains correct because their time semantics are
unknown and `gp`/`gp_history` type them differently. New in this
verification: `OBJECT_NAME` and `TLE_LINE0` are catalog-derived too
("The common name for the object based on information from the Satellite
Catalog", TLE tab, line 0), and names change after launch ("they will
not be renamed until the 18 SDS receives positive identification", FAQ).
Whether these two fields are also excluded from the `gp` fingerprint is
an **open decision for 3.5.4** (including them records a rename as an
updated payload of the same element set; excluding them makes `gp` and
`gp_history` comparable). Not decided here.

### 16.8 Assessment of decisions D1–D4

**D1 — SATCAT strategy.**

| Element | Supported? | Basis |
| --- | --- | --- |
| At most one SATCAT data request per UTC day, after 17:00 UTC | **Yes** | "only access the SATCAT API once per day"; "Once per day after 1700 (UTC)" [doc-auth] |
| Daily delta with `file/>N` | **Yes** (documented best practice) | "Use the "/file/{number}" key/value pair … use this URL today after the daily upload around 1700(UTC): …/class/satcat/file/>9250" [doc-auth]; `FILE` field confirmed [modeldef] |
| One initial full request returns the complete catalog | **Not confirmed** | No row, size or time limit documented, none excluded; expected size ~72,000 rows (16.4) |
| Completeness check via `metadata/true` | **Partly** | Documented: "Includes data about the request (total # of records, request time, etc)" [doc-auth]. Not confirmed: the response shape with metadata (the supplied sample has none) and whether the total is the full match count regardless of limits |
| Never several full requests on one day | Required by the guideline | — |

Verdict: D1 is **compatible with the documentation and the safest
compliant option**, but it rests on one unconfirmed point (completeness
of one request) and needs the metadata shape. If the owner approves D1,
the run must fail closed: unknown metadata shape or a count mismatch
fails the run without a second request that day; completing the catalog
is a later, explicit operator decision. No alternative that sends more
than one SATCAT request per day is proposed.

**D2 — Persistent request ledger.** `ImportRun` is insufficient: it is
one row per run, has no request count or per-request timestamps, a
failed run may have sent zero or several requests, and login, `whoami`,
logout and retries happen outside any data class. Minimal requirements
for the ledger (no schema designed here):

* one row per HTTP request, written and committed **before** sending,
  updated afterwards; append-only, no deletes;
* request kind (`login`, `whoami`, `query`, `modeldef`, `logout`),
  API class, run reference (nullable), retry reference, chunk/page index;
* timestamps (intended, sent, completed), outcome (`sent`, `completed`,
  `failed`, `unknown`), HTTP status, response size;
* a redacted request descriptor: path without credentials, never request
  bodies, cookies, `identity` or session headers;
* the limiter reads it under the existing per-source lock, so concurrent
  CLI invocations count correctly; class guards and the authentication
  stop (D4) read the same rows.

**D3 — GP_HISTORY recovery** (`requested` → `sent` → `response_received`
→ `stored` → `processed`). Consistent with "do not download it again",
with two clarifications. First, an entry is committed as `requested`
before sending, and a crash can occur after the network send but before
`sent` is recorded; therefore every state from `requested` onwards
counts as possibly downloaded and is never retried automatically (V10
unknown). Second, splitting `stored` from `processed` is valuable:
processing can be repeated from the stored raw response without a new
request, which is the only automatic recovery allowed. An entry with
`response_received` but not `stored` is a lost download and needs an
operator decision (for example the bulk files, 6.5). This needs a raw
response store keyed by request, in addition to per-record payloads.

**D4 — Accepting unknown authentication behaviour.**

| Unknown | Assessment | Condition |
| --- | --- | --- |
| Cookie name | Acceptable | Cookie jar, no name dependency |
| Failed-login response | Acceptable | Success only when `whoami` returns `logged_in` JSON `true` (documented property); anything else is a generic failure |
| Session expiry signalling | Acceptable | Runs well under 2 hours; `whoami` documented; at most one re-login per run (superseded by D4: no re-login, an expired session ends the run, 8.1) |
| Lockout policy | **Acceptable only with an extra safeguard** | One attempt per run is not enough: a wrong password with an hourly GP schedule would produce 24 failed logins a day. After an authentication failure a persistent stop (from the request ledger) blocks further logins until an operator clears it |
| Rate-limit response (V12) | Acceptable | Any unexpected status ends the run, no retry in the same interval |

Using `whoami` as the only proof of a successful login relies on
documented behaviour ("logged_in: A boolean true/false indicating
whether you are authenticated or not") and is sufficient, provided the
check accepts only a JSON boolean `true`. D4 is therefore an acceptable
residual risk with the conditions above, **not a technical blocker**;
it still requires the project owner's explicit acceptance (section 8:
no production login before that).

### 16.9 Remaining uncertainties

* Completeness of every unfiltered `satcat` request and the stability
  of the `metadata/true` response shape; observed once in 16.11 (V7,
  D1).
* JSON representation of `gp`/`gp_history` values and the datetime text
  format of `EPOCH`/`CREATION_DATE` (V4).
* `GP_ID` immutability and cross-class identity (V3).
* Time semantics of catalog-derived fields in `gp_history` (V5) and the
  fingerprint treatment of `OBJECT_NAME`/`TLE_LINE0` (16.7).
* URL, list and response limits (V6); multi-request GP runs (V9); retry
  counting (V10); yearly ZIP files (V11); throttling responses (V12);
  citation wording (V13); cookie name, failed-login response and
  lockout (V2).
* Reuse of numbers in the Space Fence analyst range 270,000–339,999.

### 16.10 Consequences for the implementation phases

| Phase | Resolved by this verification | Still blocking | Can start? |
| --- | --- | --- | --- |
| **3.5.3 SATCAT** | V7 field list and types; V4 for `satcat` (strings, `null`, dates) | Owner decisions D1 (with fail-closed rule), D2 (schema change, separate approval) and D4 (including the authentication stop); one sample with `metadata/true` or acceptance that an unknown metadata shape fails the run | **No**, not yet: the documentation blockers are resolved, the owner decisions are not |
| **3.5.4 Current GP** | V1 (field table) | V3 identity decision; V4 for `gp` (one approved `gp` response, datetime format); fingerprint decision 16.7; V9 keeps the scope to one request | No |
| **3.5.5 Per-object history** | — | V3 cross-class identity; V5; V10; D3 ledger and raw response store | No |

The owner decisions D1, D2 (design) and D4 were taken after this
verification; the current blockers per phase are in 17.3.

Corrections made to earlier sections in this verification:

* Status paragraph at the top: refers to this section as well.
* Section 2 and 9.1: `gp`/`gp_history` have **40** fields, not 39 (all
  40 were already listed in 9.1; only the count was wrong).
* 9.2, SATCAT row: `DEBUT` removed from the `satcat` field list (it
  belongs to `satcat_debut`); the "model definition not yet consulted"
  note now points to this section.

### 16.11 `metadata/true` response (empirical, 2026-12-21)

**Source.** `metadata_true_response.json`, supplied by the operator after
this verification: the response to one unfiltered `satcat` request with
`metadata/true` and JSON format, retrieved by the operator on
2026-12-21 (file 33,643,402 bytes). The request URL is not recorded in
the file. No request was made for this verification; the file was read
locally and checked programmatically in full. Category [response]: this
shows what **this one response** contained, not what future responses
will contain.

**Observed structure.**

| Item | Observed value |
| --- | --- |
| Top level | JSON object with exactly two keys: `request_metadata`, `data` |
| `request_metadata` | `{"Total":71702, "Limit":1000000, "LimitOffset":1, "ReturnedRows":71702, "RequestTime":"1.3407", "DataSize":"8.0 MB"}`: the four counts are JSON integers, `RequestTime` and `DataSize` JSON strings |
| `data` | JSON array of 71,702 objects |
| Fields per row | the same 24 keys in every row, equal to the `satcat` model definition (16.4) |
| `NORAD_CAT_ID` | JSON string in every row, digits only, no empty or missing value, no duplicates; range 1–101,750 |
| `CURRENT` | `"Y"` in all 71,702 rows |
| `FILE` | JSON string in every row; values 9552–9693, no `0`; most frequent: 9552 (36,650 rows), 9693 (9,839), 9692 (8,427) |
| Numbers | every non-null numeric column is a JSON string, as in the one-row sample (16.4); `null` for empty values, no empty strings in any column |
| Nulls observed | `DECAY` 35,759; `RCS_SIZE` 13,080; `COMMENTCODE` 68,086; `COMMENT` 69,603; `PERIOD`, `APOGEE`, `PERIGEE` 2,111 each; `INCLINATION` 2,120; all other columns never null |
| Aliases | `OBJECT_ID` = `INTLDES`, `OBJECT_NAME` = `SATNAME`, `OBJECT_NUMBER` = `NORAD_CAT_ID` in every row |
| Analyst ranges | no row with NORAD 80,000–89,999 or 270,000–339,999 (consistent with "There will be no SATCAT entries for analyst objects", 16.4) |
| Size | `Total` equals the web table count of the same day ("71,702 entries", 16.4); `DataSize` "8.0 MB" differs from the 33.6 MB file, its meaning is not documented |

**What this confirms (empirically, for this request):** the response
shape with `metadata/true`; that one unfiltered request returned as many
rows as its metadata reported (`ReturnedRows` = `Total` = array length);
that the server applied a limit (`Limit` 1,000,000) far above the
catalog size; the JSON representation of all 24 fields across the whole
catalog; one row per `NORAD_CAT_ID`.

**What it does not confirm:** that future responses keep this
structure or these key names; the documented meaning of `Total`,
`Limit` and `LimitOffset` (the documentation only says "total # of
records, request time, etc"); that `Limit` is fixed or that a full
request will always fit in it; that `Total` is the full match count and
not, for example, a count after some server-side filter; anything about
`FILE > N` deltas (whether every change raises `FILE`, whether `FILE`
rises monotonically per object, removals, timing). The distribution of
`FILE` values is recorded as an observation only; no conclusion about
upload contents is drawn from it.

**Effect on the design.** D1's validation rules (6.1 A.3) are written
against this observed shape and fail closed on any deviation. This
supersedes the statements in 16.2 (V7, "metadata shape not
confirmed"), 16.8 (D1 "needs the metadata shape") and 16.10 (sample
needed) as far as the shape of *this* response is concerned; the
limits listed above remain.

## 17. Design decisions (phase 3.5.2a completion and preparation of 3.5.3, 2026-12-21)

The project owner decided on D1, D2 and D4 after the verification in
section 16 (first step), approved a set of refinements in preparation of
phase 3.5.3 (second step, 17.5), finalised the remaining open points
(third step, 17.6), took decisions D10 and D11 on 2026-12-22 (fourth
step, 17.7), decision D12 on the same day (fifth step, 17.8), and
decision D13 (sixth step, 17.9), decision D14 (seventh step, 17.10),
decisions D15–D17 (eighth step, 17.11), decisions D18–D20 (ninth
step, 17.12), decisions D21–D23 (tenth step, 17.13) and the corrections
D24 (eleventh step, 17.14), the direction D25 (twelfth step, 17.15)
and D26, decision 95 (thirteenth step, 17.20), and D27, decision 96
(the `retrieved_at` validation of WP1, 17.22).
This section records the
decisions and their status; the design itself is in the sections
referenced. Nothing is implemented. Table names and functional
requirements are approved; **no concrete schema or migration is
approved**.

### 17.1 Decision register

| ID | Decision | Status | Design in |
| --- | --- | --- | --- |
| D1 | SATCAT: full import with hard-failing validation (first baseline and operator control imports), at most one SATCAT request per UTC day after 17:00 UTC, daily delta via a separate SATCAT `FILE` bookmark only after a validated baseline | **Approved** (first step conditionally, refinements in the second step). Metadata response shape empirically checked for one request (16.11). Stated limits stay: one request is not proven to return the whole catalog; `FILE > N` is not proven to capture every change, removal or timing (no change timestamp); the full-import check and the delta are separate checks | 6.1 |
| D2 | Persistent request register `external_api_requests` | **Approved**: name, responsibilities, relations, invariants, state machine, retention, concurrency principles, gate order with `clock_timestamp()` after the lock (third step); made mandatory for every external source by D10 (fourth step). Schema details, migration and implementation **not approved** | 7, 7.1 |
| D3 | `gp_history` download administration and raw response storage | **Open, for phase 3.5.5.** Not worked out. Binding constraint for its design: once a history download may have taken place (any request that is possibly delivered, 7.1), the same history is never downloaded again automatically ("do not download it again" [doc-auth]). The state proposals in 6.4 and 16.8 are input, not decisions | 6.4 (input only) |
| D4 | Authentication: one login per run, success only on `whoami` `logged_in` JSON `true`, no automatic login retry, `auth_failure_confirmed` (whoami `logged_in: false`, whoami 401/403 after login) blocks immediately, block after two consecutive unclear outcomes, transport errors neither count nor reset, append-only `external_api_auth_events`, lifting only through `spacetrack-auth-unblock` by an explicit actor with a reason, which restarts the series and starts nothing | **Approved, final** (third step); accepts the unknown V2 points under these conditions. Schema details not approved | 8, 8.1 |
| D5 | Comparison of validated baselines, `missing_from_latest_baseline`, generic table `external_catalog_comparisons` | **Approved as future architecture**; outside phase 3.5.3; no data model decided | 6.7 |
| D6 | Errors and retries: `unknown_error` on the request, `internal_error` on the run (existing constraint unchanged), stop immediately, **no automatic retries at all in phase 3.5.3**, new attempts only by an explicit administrator action with a new request row | **Approved, final** (third step); scope clarified by D10: applies to Space-Track requests, not to LL2 (17.7) | 6.6 |
| D7 | Scope of phase 3.5.3 | **Approved**; unchanged in the third step apart from the supporting records D8 and D9 within item 8 of 12.1; extended in the fourth step by the LL2 register adaptation (item 3, D10) and the outcome table (item 8, D11) | 12.1 |
| D8 | Individual, durable registration of every rejected SATCAT row, separate from `ExternalRecord` observations | **Approved** (third step); additional schema needed; table name `external_catalog_rejected_records` decided by D17, columns not decided | 6.1 A.7 |
| D9 | Durable baseline record per `satcat_full` request (rule results, baseline flag, counts, metadata values), so a baseline is recognisable after a restart | **Approved** (third step); storage decided by D11 | 6.1 A.6 |
| D10 | Request register mandatory for **all** external data sources from phase 3.5.3, including the existing Launch Library 2 integration (adapted in 3.5.3, semantics and functionality unchanged) and every future source; generic registration, gate and account-window mechanism shared; source- and class-specific limits configured separately; Space-Track rules never applied to LL2 | **Approved** (fourth step, 2026-12-22). Account-scope model decided by D12; LL2 classes, types, parameters and the absence of LL2 windows in 3.5.3 decided by D15; schema not approved | 3, 7, 7.1, 7.2, 12.1 |
| D11 | Full SATCAT import outcomes in a separate, append-only, immutable table, proposed name `external_catalog_import_outcomes`, referencing the request and the run, written in the transaction that finalises the run; request rows never updated for it | **Approved** (fourth step, 2026-12-22); concrete schema and the open details of 6.1 A.6 not approved | 6.1 A.4, A.6, C.1 |
| D12 | Explicit account scopes in a separate table `external_api_account_scopes`; every `ExternalDataSource` belongs to exactly one scope; several sources may share a scope; the request gate locks the scope row (not only the source row) and reads `clock_timestamp()` after the lock; account-wide limits shared within a scope, source- and API-class-specific limits applied separately; Space-Track has its own scope, independent of LL2; interim: `launch_library_2_dev` and `launch_library_2_dev_historical` share one scope, conservatively, with their account identity treated as unknown | **Approved** (fifth step, 2026-12-22); relation stored in the link table `external_data_source_account_scopes` (decision 44), enforced with one deferred constraint trigger on `external_data_sources` (decision 45, option A, final); scope keys, the scope of `launch_library_2` and the required `account_scope_key` decided by D17; final columns, constraints, indexes, exact trigger code and downgrade procedure open | 7, 7.1, 7.2, 7.3, 8.1, 12.1 |
| D13 | When the generic request gate refuses an LL2 request because a request in the same account scope is still unresolved, the LL2 import run ends `failed` with error category `rate_limit`; the error summary names the internal request gate, states that it is not an HTTP 429 from Launch Library 2, names an unresolved `sending` request as a possible cause and points to `ingestion fail-stale`. Real HTTP 429 handling, waits, retries and LL2 run semantics unchanged | **Approved** (sixth step, 2026-12-22); exact message wording an implementation detail; handling of a refused `/api-throttle/` request decided by D14; distinguished from the refusal of a request whose own run is no longer `running` (`internal_error`, `import_run_not_running`, D19 decision 74) | 7.2 item 8, 12, 14 |
| D14 | A gate refusal of an LL2 `/api-throttle/` request means "throttle status unavailable": the client uses the existing default wait as the fallback, the refusal does not end the `ImportRun` by itself, the next actual LL2 request passes the normal gate again, and if that request is refused because of an unresolved request, D13 applies. Default wait, HTTP 429 handling, retries, request budget, rate-limit counters and other LL2 import semantics unchanged | **Approved** (seventh step, 2026-12-22) | 7.2 item 9, 12 |
| D15 | Request-register details for all sources: every request stores the account scope it was gated under; every new attempt is its own row with `retry_of_request_id` and `retry_reason` (`network_error`, `http_5xx`, `after_rate_limit_wait`, `administrator`); request error categories are the run categories plus `unknown_error`; append-only protection and the allowed transitions enforced in the database; no unfinished registrations (uncertain outcomes recorded conservatively as possibly delivered); class-slot backstop unique per account scope, request class and slot. LL2: classes `ll2_api` and `ll2_throttle_status`, seven request types, the approved parameter allowlist with public launch UUIDs stored, no LL2 windows in 3.5.3, `/api-throttle/` registered but outside the per-run budget, existing LL2 retry, wait, 429, checkpoint and import semantics unchanged | **Approved** (eighth step, 2026-12-22); classification principle of request outcomes refined and one direct follow-up attempt per attempt decided by D19 (17.12); exact columns, constraints, the mapping of individual exception types and code open | 6.6, 7.1, 7.2, 12, 12.1 |
| D16 | Concurrency and recovery: `_lock_import_run` uses `FOR NO KEY UPDATE` instead of `FOR UPDATE`, keeping writers of the same `ImportRun` serialised while request rows can be inserted from a separate session; an unresolved request is a `sending` row whose run is no longer `running` or has a stale heartbeat (a missing heartbeat is stale; same threshold as `fail-stale`); requests in flight of healthy runs count but do not block; `fail-stale` locks account scope → `ImportRun`, moves `planned` to `not_sent` and `sending` to `unknown`, and also recovers leftover rows of runs that have already ended; recovered requests are never resent automatically | **Approved** (eighth step, 2026-12-22); threshold, heartbeat, clock and `fail-stale` lock modes made precise by D18 (17.12); SQL, query shape and command placement of the backstop worked out in the implementation design, not yet approved; lock compatibility still to be proven by PostgreSQL tests | 6.6, 7, 7.1, 7.2, 7.3, 12, 12.1, 14 |
| D17 | Account scopes, naming, actors and tests: scope keys `spacetrack`, `launch_library_2_production` (provisional own scope of `launch_library_2`) and `launch_library_2_development` (the two development sources), a technical, provisional division that determines no account identity; `create_data_source` requires `account_scope_key`, without a default; rejected SATCAT rows in `external_catalog_rejected_records`; the actor of administrative auth events is a reference to `users.id`, administrative actions require an existing user and a reason; the new PostgreSQL-specific tables are excluded from the SQLite API tests | **Approved** (eighth step, 2026-12-22); columns, constraints and the location of the fixed LL2 assignment open | 6.1 A.7, 7.3, 8.1, 12, 12.1, 14 |
| D18 | Run liveness and recovery: **one central stale threshold** in the application configuration (default 30 minutes), used by the request gate and by `ingestion fail-stale`, with no per-invocation override (`--stale-after-minutes` is removed); a **missing heartbeat is stale** in both paths, without a fallback to `started_at`; the **PostgreSQL clock** (`clock_timestamp()`) is authoritative for heartbeat timestamps and every stale decision, in the gate and in `fail-stale`; tests never mix an application clock and the database clock in one decision; `fail-stale` locks account scope → source (only if needed) → `ImportRun` `FOR NO KEY UPDATE SKIP LOCKED`, re-checks staleness after the locks and handles one run per transaction | **Approved** (ninth step, 2026-12-22); the lock interactions remain to be proven by PostgreSQL tests; the other run lifecycle timestamps (`started_at`, `completed_at`) also on the database clock, decided by D21 (decision 78) | 6.6, 7.1, 7.2 item 7, 12.1, 14 |
| D19 | Request outcomes, retries and own-run refusal: conservative classification (`not_sent` only when provably not sent, `transport_error` when sending may have happened without a reliable response, `completed` when an HTTP response was received even if later processing or decoding fails, `unknown` when the delivery status cannot be established reliably); no general assumption about `httpx` exceptions, unknown exception types never `not_sent` or "not delivered"; the exact mapping per exception type is an implementation and test item; retries form a **linear chain** (at most one direct follow-up attempt per attempt, unique `retry_of_request_id`); when the gate finds that the request's own `ImportRun` is no longer `running`, nothing is sent, the row becomes `not_sent`, and the LL2 run outcome is `internal_error` with the reason `import_run_not_running`, never presented as an HTTP 429 or a rate-limit refusal | **Approved** (ninth step, 2026-12-22); mapping of individual exception types open (implementation and tests); how "the run ends with `internal_error`" is recorded when the run row is already final decided by D22 (decision 81: run unchanged, report and non-zero exit); `completed` on received headers refined by D22 (decision 82) | 6.6, 7.1, 7.2 items 8–10 |
| D20 | Auth administration and downgrade: `spacetrack-auth-unblock` registers an existing administrator (reference to `users.id`) as actor, requires a non-empty `--reason`, appends one `auth_block_cleared` event, keeps the block history and never removes or resets a block silently; auth events carry a controlled `reason_category` (closed list per event type), separate from `event_type` (what happened) and the sanitised free-text `reason`; the migration downgrade refuses while any operational row exists in the new tables, treats only the seeded scopes as an exception, removes only those seed scopes, never drops shared foundation functions and leaves existing ingestion tables and their data untouched | **Approved** (ninth step, 2026-12-22); refined by D23 (active administrator, locked downgrade check, final reason categories); exact CLI syntax and downgrade SQL are proposals in the implementation design | 7.3, 8.1 |
| D21 | Run timestamps and heartbeat visibility: `started_at`, `heartbeat_at` and `completed_at` of every `ImportRun` are set by PostgreSQL (`clock_timestamp()`), with the existing timestamp checks kept valid; a heartbeat is committed and visible to other transactions before every potentially long HTTP wait (each HTTP attempt, and periodically while a response body is read and while waiting), written by the importer's own session only at safe commit boundaries (no uncommitted data, no row lock held), never by a second session competing for the `ImportRun` lock; the LL2 lookup batch performs its HTTP lookups before its data writes and commits those writes before the scope-check request (an explicit change of transaction semantics); observations and payloads already collected stay intact | **Approved** (tenth step, 2026-12-22); the PostgreSQL proofs (implementation design 6.9) not yet run | 7.1, 7.2 items 5 and 11, 12.1, 14 |
| D22 | Request outcomes and LL2 types: when the gate (or the heartbeat before an attempt) finds that the own run has already ended, nothing is sent, the request registration is finalised correctly, LL2 reports `internal_error` with `import_run_not_running`, the run status is left unchanged and the CLI exits non-zero; as soon as response headers are received the request is `completed`, also when reading or decoding the body fails afterwards, with that body failure recorded separately and never as `transport_error`; the retry rules are also enforced in the database (no branches, at most one direct follow-up, allowed status of the previous attempt per approved retry reason); LL2 request types follow the actual HTTP operation (`launch_id_lookup`, `launch_scope_check`, `launch_detail`, listings as `launch_window_list`/`launch_next_page`), with no separate reconciliation type | **Approved** (tenth step, 2026-12-22); the per-exception-type mapping stays an implementation and test item | 7.1, 7.2 items 2, 8 and 10 |
| D23 | Auth administration and downgrade, refined: unblocking requires an existing **and active** administrator and a non-empty reason, both recorded append-only; `auth_success` has the reason category `whoami_logged_in_true`; a catch-all `unrecognized_auth_outcome` records unrecognised authentication outcomes as `auth_failure_unknown`, which count towards the existing blocking rule; non-authentication failures (transport errors, unreadable bodies, gate refusals, register or internal errors) are never recorded as unknown authentication failures; the downgrade locks all new tables in a fixed, documented order before its emptiness check | **Approved** (tenth step, 2026-12-22) | 7.3, 8.1 |
| D24 | Document corrections for phase 3.5.3: a gate or heartbeat finding that the own run has ended always yields `LL2ImportRunNotRunningError` (`internal_error`, `import_run_not_running`), also for `/api-throttle/`, and never "throttle status unavailable" or the default wait; D14 applies only while the own run is `running`; the unblock checks the active administrator and records the event in one transaction, with the account-scope lock first and then `FOR SHARE` on the user row; the XID check before a heartbeat commit is a conservative, fail-closed guard, not an exact detector; the register requires PostgreSQL 13 or later, checked at start-up (*supported version replaced 2026-12-23: PostgreSQL 16 only, 17.31*); a start-up check requires the stale threshold to be at least twice the configured heartbeat gap | **Approved** (eleventh step, 2026-12-22); D13, D14, D21–D23 unchanged in content; a reliable upper bound for the heartbeat gap open (O-32), direction set by D25 | 7.1, 7.2 item 9, 8.1 |
| D25 | Bounded heartbeat gap (O-32): the gap between two committed heartbeats is bounded by a total HTTP deadline per attempt until the response headers arrive, a bounded wait for the account-scope lock, and bounded database phases with heartbeats only at safe transaction boundaries; the maximum gap is recomputed from these bounds; the start-up check accepts a configuration only when the relevant bound demonstrably fits the stale threshold with the margin of factor 2; a refused or timed-out lock always fails closed (no HTTP request without a committed gate) | **Approved direction** (twelfth step, 2026-12-22); values, mechanisms and new failure causes open (O-32a … O-32h); D13, D14, D21–D24, request status semantics and retry rules unchanged | 7.1 |
| D26 | Decision 95. Phased SATCAT test and measurement approach (option C, with option B as basis): (1) the existing PostgreSQL test infrastructure remains the basis for technical correctness; (2) for now, no separate WSL distribution or Docker Engine is set up for the SATCAT measurement pilot; (3) SATCAT-specific measurements are prepared only after the relevant adapter and importer exist; (4) the measurements use a temporary, disposable PostgreSQL test environment on the basis of the existing test infrastructure, with the additional safety conditions of the implementation design, 10.8.14.3; (5) a production-like capacity measurement is considered only if the results give cause; (6) the original O2b pilot is parked, not executed, and replaced by this phased approach; (7) D26 gives no permission for implementation, database actions, tests, benchmarks or starting a measurement environment; (8) a separate environment remains possible if it later turns out that a concrete research question cannot be answered with the existing infrastructure | **Approved** (thirteenth step, 2026-12-22); closes no open decision: O-19 = O-32g, O-32f, O-32h, O-32a/b/c, O-32d/e, Q7, Q8 and a possible bulk storage path stay open; no batch size of 100 or 1,000 rows; D26 is the next decision group after D25 and decision 95 the next chronological decision after decision 94; no existing decision changed | 17.20; implementation design 10.8.14 |
| D27 | Decision 96. No comparison of `retrieved_at` with `run.started_at`: (1) the validation in `ExternalRecordService.register_payload` that refuses `retrieved_at < run.started_at` is removed; (2) `retrieved_at` is kept as the provenance time of the observation; (3) no alternative comparison between the application clock and the database clock is introduced; (4) all other validations and the registration behaviour stay unchanged; (5) the affected tests are adapted so that they prove this semantics; the corresponding test expectation is proven by PG-K7; (6) the test consequences are recorded in the regression table of the implementation design 6.7 and in the WP1 acceptance criteria of its 1.1. No other validation rule changes. Reason: after WP1 `started_at` comes from the PostgreSQL database clock (decision 78), while `retrieved_at` stays a time supplied by the caller; these clocks can legitimately differ | **Approved** (2026-12-22; finding B1 of the WP1 final review; first recorded in 17.22 without a decision number). Part of WP1; no implementation approval, WP1 not started. D27 is the next decision group after D26 and decision 96 the next chronological decision after decision 95; no existing decision changed | 17.22; implementation design 6.7, 1.1 |
| D28 | Decisions 97–111. Request governance and WP4 boundaries after the two read-only WP4 design reviews: (97) request-governance lock timeout `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, default 10 s, configurable, per lock acquisition (not a transaction deadline), in register and gate (WP4), recovery and backstop (WP5) and unblock (WP7), fail closed, no automatic gate retry, `RequestRegisterLockTimeout`; (98) `DEFER(until)` is no error and no retry: the same `planned` row passes the gate again after `until`, without a new registration; automatic retries after failures are not allowed; (99) only the gate checks that the own run is `running` (`import_run_not_running`), `plan` does not; (100) no automatic second finish attempt, the outcome is uncertain and recovered by the WP5 backstop; (101) a separate, independently configurable importer lock timeout (name and value open); (102) HTTP deadline 190 s including the watchdog; (103) initial transaction budget `W` = 150 s (initial operational bound, not empirically proven); (104) connect timeout 10 s; (105) read timeout 30 s; (106) heartbeat gaps accepted as a monitored operational risk; (107) the budget mechanism and PG-G9 in WP6, not WP4; (108) a shared pure stale-run predicate in WP4 for the gate only, `fail-stale` unchanged until WP5, PG-K2/PG-K3 in WP5, no production caller of the gate before WP5 is accepted; (109) WP4 has the generic `RequestPolicy` contract with the hooks `class_slot`, `schedule_allows`, `extra_refusal` and the concrete LL2 policy, authentication in WP7, the concrete Space-Track policy in WP8; (110) fail-closed failure semantics; (111) window logic, scope-wide `ScopeRequestPolicy`, fixed order of gate checks | **Approved** (2026-12-22). Q9 (run creation) not covered. Open after D28: O-32i (scope of the watchdog), O-36 (order within gate step 4), O-37 (zero-row cases), O-38 (exception class for parameter failures), O-39 (applicability of the read timeout, including the existing LL2 default of 60 s), O-40 (importer lock-timeout name and value), O-41 (technique of the transaction budget), the classification of an expired deadline. D28 is the next decision group after D27 and decisions 97–111 follow decision 96; no existing decision changed; no implementation approval for WP4 | 17.23; implementation design 1, 5, 6.5, 6.11, 13 |
| D29 | Decisions 112–116. After a further read-only WP4 design review: (112) order of the hard refusals `extra_refusal` → `schedule_allows` → `class_slot` → account-wide windows, structured hook result (`outcome`, `reason`, `error_category`), hooks run by the register and read-only, pure decision function, categories `authentication`, `rate_limit`, `configuration` (O-36); (113) zero-row updates re-read; proven recovery = expected interruption; impossible state = `RequestRegisterInvariantError` (subclass of `RequestRegisterUnavailable`); uncertain commit stays `RequestRegisterUnavailable`; a finish overtaken by recovery logs a warning and returns, no second attempt (O-37); (114) `RequestParameterError`, `RequestParameterNotAllowed`, `RequestParameterInvalid`, `SensitiveRequestParameter`, not subclasses of `ServiceValidationError`, run `internal_error`, never a record failure, only safe paths in messages; `RequestRegisterConfigurationError` (`configuration`) for a missing policy or unknown scope (O-38); (115) after `RequestRegisterUnavailable` the register is unreliable and not used again; an ordinary known rollback does not make a session unusable; (116) `ScopeRequestPolicy` in an explicit in-code registry, one entry per account scope, fail closed. No existing decision changed; no implementation approval for WP4 | **Approved** (2026-12-22). Open after D29: O-32i, the classification of an expired deadline (O-32c), O-39, O-40, O-41, the reading of `r`, O-42 (generic WP6 parts and WP8), O-43 (run category of the invariant error); decided timeouts coded O-32j and O-32k. *O-43 decided by D30 (17.25)* | 17.24; implementation design 1, 5.1–5.5, 6.6, 6.11, 10.1, 12.2, 13 |
| D30 | Decisions 117–120. Closing the WP4 design phase: (117) `RequestRegisterInvariantError` ends the run with `internal_error` (an invalid programmatic status transition, not an ordinary database error); it stays a subclass of `RequestRegisterUnavailable` so the fail-closed safe stop is kept; WP6 classifies it before the general mapping of `RequestRegisterUnavailable`; run classification and register safety are separate aspects (O-43); (118) `RequestParameterError` derives from `Exception`, not `ValueError`; subclasses `RequestParameterNotAllowed`, `RequestParameterInvalid`, `SensitiveRequestParameter`; none derives from `ServiceValidationError`; (119) `RequestRegisterConfigurationError` stays outside the `RequestRegisterUnavailable` hierarchy, fail closed, run category `configuration`; a policy hook that deliberately returns `configuration` is an ordinary gate refusal (`not_sent`), a missing policy or unknown scope is a `RequestRegisterConfigurationError` and no gate refusal; (120) when the redaction of an error summary fails, only the fixed text `error_summary_redaction_failed` is stored or logged: no exception message, no exception arguments, no field values, no traceback, no other attempt to store the original text | **Approved** (2026-12-22). No implementation approval for WP4. Open after D30: O-32i, the classification of an expired deadline (O-32c), O-39, O-40, O-41, O-42, the reading of `r` | 17.25; implementation design 5.1.1, 5.1.2, 5.2.1, 5.5, 6.11.2, 9.4, 9.6, 12.2.2, 13 |
| D31 | Decisions 121, 121a, 121b. Retry validation after the WP4 implementation: (121) the retry rules R1 (same source), R2 (previous attempt final), R3 (complete retry pair, reason in the list), R4 (same `ImportRun` unless `administrator`), R5 (reason matches the previous attempt, table of implementation design 3.4) and R6 (at most one direct follow-up) are validated in `RequestRegister.plan` before the insert; every violation raises the existing `RequestParameterInvalid`, no new error class; input validation errors, not gate refusals and not database availability errors; run classification unchanged (WP6, `internal_error`, decisions 114, 117); (121a) R6 protection: R3 and local checks before the transaction; in one transaction the transaction-local lock timeout, an unlocked read of the previous request with R1, R2, R4, R5, then `FOR NO KEY UPDATE` on the previous request row, then **after** the lock the check for an existing follow-up, then the insert, commit; under READ COMMITTED a waiting transaction sees the committed follow-up of the first; the existing `uq_external_api_requests_retry_of` stays the backstop; no new constraint, no migration; (121b) a 23505 on `uq_external_api_requests_retry_of` becomes `RequestRegisterInvariantError`, not `RequestParameterInvalid`; other database errors, including an unexpected 23503 or 23514, stay fail closed (`RequestRegisterUnavailable`) | **Approved** (2026-12-22). First documented as design and test specification; implemented and tested afterwards with the owner's explicit permission (not committed; formal acceptance of WP4 pending; see 17.26) | 17.26; implementation design 1, 1.1, 3.4, 5.1.2, 5.2, 5.4.1, 6.1, 6.2, 6.6, 12.2.3, 13, 14, 15, 16 |
| D32 | Decisions 122–129. WP5 recovery specification after two read-only WP5 design reviews: (122) recovery flow of `ingestion fail-stale`, one transaction per candidate: transaction-local lock timeout, account scope `FOR UPDATE`, run `FOR NO KEY UPDATE SKIP LOCKED` refreshed from the locked row, `clock_timestamp()` after both locks, still `running`, `stale_run_predicate(now, T)` in SQL with the gate's expression, `planned` → `not_sent` and `sending` → `unknown` with `interrupted`, run failed `interrupted` with `completed_at` from the same `now` under the monotone rules, commit; one shared query builder for the candidates and `find_stale_import_runs`; no `coalesce(heartbeat_at, started_at)`; (123) a lock timeout rolls back and continues with other scopes; any other database error, an uncertain commit or an unexpected exception stops at once; report committed / outcome uncertain / not processed with safe information only; exit codes 0 (completed, locked runs included), 4 (incomplete because of a lock timeout), 1 (stopped or integrity finding), precedence 1 > 4 > 0; reruns safe; (124) after a lock timeout on scope S, the remaining candidates of S and the backstop of S are skipped for the rest of the invocation (one set `timed_out_scopes`), reported, selected again by the next invocation; (125) reporting per outcome, run ids for recovered, locked, timed-out and integrity cases, request rows as counts `not_sent`/`unknown` per run and for the backstop, no request ids, capped lists; (126) fixed summaries, no fallback timestamp for a missing heartbeat; (127) the backstop is part of `ingestion fail-stale` only, after the stale-run loop, own output section, not run after a stop; (128) a candidate without an account-scope link is an integrity finding (`missing_account_scope_link`, run id only), the run is not changed, the link not guessed or repaired, the command continues and ends with exit code 1; the backstop uses the request rows' own scope; (129) `interrupted` reserved for recovery and the backstop; `mark_not_sent`, `finish_completed` and `finish_transport_error` refuse it before any database access with `RequestParameterInvalid`, the register stays usable; `finish_unknown` unchanged; recovery writes through `requests/recovery.py` only; part of WP5 | **Approved** (2026-12-22). WP1–WP4 formally accepted according to the owner; the WP5 design is approved and documented; the WP5 implementation is **not started** and needs separate, explicit permission; no production caller of the gate (decision 108). No existing decision changed; D29–D31 unchanged *Status update D33 (2026-12-23): WP5 implemented, tested and formally accepted by the owner (decision 130).* | 17.27; implementation design 1, 1.1, 5.1, 5.1.2, 5.2, 5.2.1, 6.4, 6.6, 6.11.2, 6.11.7, 7.1–7.3, 12.2.2, 12.3, 12.6, 13, 14, 15, 16 |
| D33 | Decisions 130–140. WP5 acceptance and WP6 design decisions after the read-only WP6 design audit and the owner's decision note: (130) WP5 implemented, tested and formally accepted; the precondition of decision 108 is met, decision 108 unchanged; (131) completion guard: invariant A (no HTTP request for a run after its completion) hard on the database level, invariant B (no open importer request at the transition) in-process by sealing the client and the register before the completion transaction; `plan` unchanged, a late foreign `planned` row accepted (gate refuses, backstop recovers); decision 99 and implementation design 6.3 point 3 unchanged; (132) completion flow: lock timeout `L`, account scope `FOR UPDATE`, import run `FOR NO KEY UPDATE`, check of run status and open requests, transition in the same transaction; explicit exception to "importer transactions never take L-scope"; lock order of recovery and request governance unchanged; (133) open requests at completion: run `failed`, `internal_error`, summary `open_requests_at_completion: planned=N sending=M`; no request writes, no `interrupted`; a `sending` row can block the scope until `fail-stale`; (134) the guard uses `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`: decision 97 extended, explicit exception to decision 101, which with O-40 keeps applying to ordinary importer transactions; (135) completion lock timeout: full rollback, no retry, no run-only failure transaction, run stays `running`, CLI message that the status is not final, exit code 1, `fail-stale` recovers later; (136) N3: decision 113 unchanged; an overtaken finalisation stops processing with a decision 81 report and no further finish attempt; (137) N4: a failure in `fail_import_run` never masks the original error; `ServiceConflictError` or an uncertain commit reported as uncertain; original category logged; no automatic HTTP; (138) transaction hygiene: committed heartbeat before every HTTP attempt, finished before gate and transport; the importer's session checked to be outside a transaction immediately before transport, fail closed with `internal_error`; the register's own gate transaction not affected; (139) WP6a and WP6b one track; WP6a not used operationally before WP6b and its start-up checks and validations pass; decision 93 leading; a fail-closed start-up refusal as a future implementation requirement; (140) `transaction_timeout` not part of the WP6 design; decision 90 (PostgreSQL 13) unchanged (*supported version replaced 2026-12-23: PostgreSQL 16 only, 17.31*) | **Approved** (2026-12-23). WP6a and WP6b **not started**; each needs separate, explicit permission. Not approved, recorded as proposals: O-45 (LL2 allowlist, UUID rules, parameter builder), O-41 (conditional S2b + S2c budget with `W_stmt` 140 s and `I_idle` 10 s), the budget error classification, O-40, O-39, O-32i, O-32c. New open point O-46. D29–D32 unchanged | 17.28; implementation design 1, 1.1, 6.1–6.3, 6.11.1–6.11.5, 6.11.8 (proposals), 6.12, 9.2, 9.3.1 (proposal), 13, 14, 15, 16 |
| D34 | Decisions 141–150. Remaining WP6a decisions after the final read-only WP6 audit: (141) terminal transition guard (scope `FOR UPDATE` → run `FOR NO KEY UPDATE` → status check → transition) for completion and for the ordinary LL2 failure including L7; recovery unchanged; the service primitives only from the guard, with a mandatory architecture test; limited `pending → failed` exception; (142) failure-transition lock timeout `L` (134 extended, exception to 101), `55P03`: full rollback, no run-only fallback, run stays `running`, no second attempt, original error primary, separate report, exit non-zero, `fail-stale` later; original category not replaced by `interrupted` in the primary diagnostics; N4 updated; (143) invariant A: after a run is terminal no new gate moves a request to `sending`; `completed`/`completed_with_warnings` only without open requests; an already `sending` request may still be sent, stays registered conservatively, never `not_sent`; sealing mandatory; (144) `FinishOutcome` (`FINISHED`, `ALREADY_RECOVERED`) for the four finish methods; errors stay exceptions; decision 113 kept; migration-free WP4 change within WP6a; (145) `HookResult` refuses `interrupted` (129 extended); (146) heartbeat before every attempt; control A before `plan`; control B after the gate commit with `finish_transport_error(possibly_delivered=False, internal_error, transport_not_started)`, never `not_sent` or `finish_unknown`; (147) closed LL2 allowlist of the seven types and one central builder for stored parameters, path and query; (148) `LaunchCore` UUID normalisation kept, canonical-only builder, refusal proposal withdrawn; (149) `limit` ≤ 100, `offset` 0–20,000, paging start-up check `(LL2_MAX_REQUESTS_PER_RUN − 1) × LL2_PAGE_SIZE ≤ 20,000`; (150) next-page `limit` kept and a deviation fail-closed; the LL2 contract an external verification requirement | **Decided by the owner** (2026-12-23), recorded; formal approval of the recorded text pending when recorded; **since formally approved**. WP6a since implemented and tested (formal final acceptance pending, not operational before WP6b); WP6b **not started**; WP6b conditions unchanged except the O-40 scope. Extended or refined: 97, 101 (exception), 129, 131, 134, 136, 137, 138; 99, 108, 113, 115 unchanged | 17.29; implementation design 1, 1.1, 5.4.1, 6.1–6.3, 6.11.2, 6.11.3, 6.11.8, 6.12, 9.2, 9.3, 9.3.1, 13, 14, 15, 16 |

### 17.2 Kinds of statements after this step

* **Confirmed by official documentation**: the [doc], [doc-auth] and
  [modeldef] items of sections 2, 8, 9, 15 and 16.
* **Empirically observed**: the [response] items (16.4 one-row sample,
  16.11 full `metadata/true` response). They describe those responses,
  not guarantees.
* **Approved design decisions**: D1, D2, D4, D5 (future), D6, D7, D8,
  D9, D10, D11, D12, D13, D14, D15, D16, D17, D18, D19, D20, D21, D22,
  D23, D24, D25 (direction), D26 (test and measurement approach, decision 95),
  D27 (no comparison of `retrieved_at` with `run.started_at`, decision 96),
  D28 (request governance and WP4 boundaries, decisions 97–111, 17.23),
  D29 (hook order and contract, zero-row updates, error classes, safe
  stop, window registry, decisions 112–116, 17.24),
  D30 (register error hierarchy, run category of the invariant error,
  redaction fallback, decisions 117–120, 17.25), marked
  [approved] in 3, 6.1, 6.6, 6.7, 7, 7.1, 7.2, 7.3, 8.1 and 12.1.
* **Recommendations, not approved**: the pure decision function for
  testing the database clock (14), now worked out in the implementation
  design. The migration downgrade rule (7.3) is decided by D20.
* **Facts from the repository** (read, not changed): the existing
  `FOR UPDATE` run lock and the LL2 commit pattern (7.1), the `users`
  table with roles (8.1), the SQLite API-test exclusion list (7.3).
* **Unconfirmed assumptions**: that the metadata keeps the structure
  observed once and that `Total` is the full match count; that a
  `FILE > N` delta returns the records of the uploads since N
  (completeness not stated); that HTTP 401/403 on login means rejection
  ([example] only); that `external_data_sources` is already protected
  against TRUNCATE by the existing foreign keys and triggers (7.3, to be
  confirmed by a test); that `FOR NO KEY UPDATE` does not block the
  foreign-key checks of request inserts as described in 7.1 (documented
  PostgreSQL behaviour, to be confirmed by a test in this code base).
* **Future functionality outside phase 3.5.3**: baseline comparison
  (6.7), GP (3.5.4), GP_HISTORY and D3 (3.5.5), bulk files (6.5),
  orbital read model, identification and review (11, 12).
* **Still open by design** (no longer proposals; to be worked out in
  the implementation design and approved with the schema): the schema
  details listed in 7.1 and 8.1, the open technical details of
  `external_catalog_import_outcomes` (6.1 A.6; its storage as a separate
  table is decided by D11), the columns and constraints of
  `external_catalog_rejected_records` (6.1 A.7; its name is decided by
  D17), the exact options of
  `spacetrack-auth-unblock` (its rules are decided by D20; the
  syntax proposal is in the implementation design), the location and
  interface of the shared register component
  (3), the exact mapping of individual HTTP-client exception types (the
  classification principle is decided by D19; 7.1, 7.2 item
  10), the query shape of the unresolved check and the placement of the
  recovery backstop (7.1), and for D12 the schema and implementation
  questions listed at the end of 7.3. The exact DDL, final trigger
  code, SQLAlchemy implementation, handling of deferred-trigger errors
  and the test implementation are worked out in the separate
  implementation design. The
  second-step proposals (no automatic retries, `auth_block_cleared`
  restarting the series, `auth_failure_confirmed`, the command name)
  are final since the third step (17.6).
* **Open verification points**: section 16.9, unchanged.

### 17.3 Blockers per phase after this step

| Phase | Resolved now | Still open |
| --- | --- | --- |
| **3.5.3 SATCAT and shared request register** | D1, D2, D4, D6–D24 decided, direction D25 for the heartbeat gap decided; test and measurement approach decided (D26, decision 95, 17.20; no implementation approval); removal of the `retrieved_at < run.started_at` validation decided (D27, decision 96, 17.22; part of WP1, no implementation approval); request-governance lock timeout, HTTP deadline and timeouts, initial `W`, heartbeat gaps and the WP4 boundaries decided (D28, decisions 97–111, 17.23; D29, decisions 112–116, 17.24; D30, decisions 117–120, 17.25; no implementation approval for WP4); `metadata/true` sample available (16.11); contradictions 4, 5 and 9 of 17.5 decided (17.6); register scope and baseline storage decided (17.7); account scopes, link table and its enforcement decided (decisions 44 and 45, 17.8); LL2 run outcome on a gate refusal decided (D13, 17.9) and the handling of a refused `/api-throttle/` request (D14, 17.10); register details, LL2 classes, types, allowlist and no LL2 windows (D15), run lock, unresolved requests and recovery (D16), scope keys including `launch_library_2`, `account_scope_key`, rejected-row table name, auth actor and SQLite exclusion (D17) decided (17.11); stale threshold, missing heartbeat, database clock and `fail-stale` locks (D18), outcome classification, linear retry chain and own-run refusal (D19), unblock, auth reason categories and downgrade (D20) decided (17.12); run timestamps and heartbeat visibility (D21), own-run refusal, `completed` on received headers, retry rules in the database and LL2 types (D22), active administrator, final reason categories and locked downgrade check (D23) decided (17.13); the implementation design exists ([phase-3-5-3-implementation-design.md](phase-3-5-3-implementation-design.md)) | (1) The separate **implementation design** (written, under review; its remaining open points are listed in its section 13 and in 17.12): exact DDL of the new tables (`external_api_account_scopes`, `external_data_source_account_scopes`, `external_api_requests`, `external_api_auth_events`, `external_catalog_import_outcomes`, `external_catalog_rejected_records`), the final code of all triggers including the one deferred constraint trigger on `external_data_sources` (decision 45), the transaction sequences, the migration with backfill and downgrade, the SQLAlchemy implementation, the handling of deferred-trigger errors and the test plan. (2) Approval of that implementation design, before the migration is written. The PostgreSQL proofs it lists (lock compatibility of `FOR NO KEY UPDATE` with foreign-key checks, the TRUNCATE assumption, the `fail-stale` lock order, the database clock, the heartbeat visibility of D21, the XID sentinel, the atomic unblock of D24, the header deadline, lock timeouts and transaction budget of D25) stay open until they pass; they gate the register and the LL2 integration. Only part of them belongs to the first implementation step, WP1; the others are proven in the work package that introduces the functionality they need (implementation design 1.1, 17.21).  (3) Explicit approval to start phase 3.5.3. The metadata shape is confirmed for one response only; the import fails closed on deviations. *Annotation (2026-12-22):* the remaining open points are ordered by decision moment in 17.18 and in the implementation design, 13.1 |
| **3.5.4 Current GP** | — | As in 16.10: V3 identity decision, one approved `gp` response (datetime format, decimals), fingerprint decision 16.7, scope limited to one request (V9) |
| **3.5.5 Per-object history** | — | D3, V3 (cross-class identity), V5, V10 |
| **Baseline comparison** | Principles (D5) | Own design and approval (6.7) |

### 17.4 Consistency changes made in the first step

* Section 8: "at most one re-login when a session has expired during a
  run" contradicted D4 and was replaced by "at most one login attempt
  per import run"; an expired session now ends the run.
* Section 6.1: rewritten for D1; the earlier text already proposed the
  same strategy but did not separate the two checks or state what the
  delta cannot show.
* Section 6.6: a SATCAT retry on the same day is only possible when the
  earlier request did not count (7.1), replacing "unless the failed run
  sent no data request at all".
* Section 7: the "Request ledger" paragraph is replaced by the register
  design in 7.1; the term "request ledger" elsewhere means this
  register. The `gp_history` per-object ledger of 6.4 remains part of D3.
* After the `metadata/true` response (16.11): 6.1 A rewritten with the
  validation rules and the three levels (received, validated, baseline);
  V7 status (13), risk "No SATCAT baseline" (14), 16.9, 17.1, 17.2 and
  17.3 updated. Earlier statements in 16.2, 16.8 and 16.10 stay as the
  record of that verification and are superseded by 16.11 where they
  concern the metadata shape.
* Section 1 (SATCAT and authentication rows), section 3 (diagram label),
  section 12, section 13, section 14 and table 15.5: statuses aligned
  with sections 16 and 17.

### 17.5 Second step: approved decisions and how they are processed

The decisions of the second step, numbered for traceability:

| # | Approved decision | Processed in |
| --- | --- | --- |
| 1 | First full SATCAT import uses the examined `metadata/true` response | 6.1 A.1 |
| 2 | Existing validation rules for the full response stay in force | 6.1 A.3 |
| 3 | Received records, individually validated records and a validated baseline are always distinguished; a baseline only when all checks pass | 6.1 A.4 |
| 4 | Failed full import: valid unique rows stored as observations, invalid and duplicate NORAD rows as failed records, run `failed`, no baseline, no conclusions on missing objects, existing baseline intact | 6.1 A.5 |
| 5 | Delta blocked until a validated baseline exists | 6.1 C.1 |
| 6 | New full attempt only on a later allowed UTC day | 6.1 A.2, 6.6 |
| 7 | The same validation for every later full control import | 6.1 A.3 |
| 8 | Operator control import replaces that day's delta, one SATCAT request per UTC day after 17:00, baseline only after validation, no automatic domain changes, never a way around limits | 6.1 A.2, A.8 |
| 9 | Delta: only received records processed; absence means nothing; no new status for absent objects; limits of the `FILE` bookmark stay documented | 6.1 C |
| 10 | Only two validated baselines can yield `missing_from_latest_baseline`; new/changed/missing distinguished; absence is not deletion; no automatic `Satellite` changes | 6.7, 6.1 D |
| 11 | Future generic table `external_catalog_comparisons`, individual differences searchable; outside 3.5.3 | 6.7, 12.1 |
| 12 | Generic table `external_api_requests` with the listed content and exclusions | 7.1 |
| 13 | Registration committed before sending | 7.1 |
| 14 | Request statuses and crash recovery semantics, transitions enforced transactionally | 7.1 |
| 15 | Permanent retention of requests | 7.1 |
| 16 | Rate limiting and concurrency: source lock (account-scope lock since D12, 17.8), PostgreSQL clock, account and class limits checked separately, uncertain requests counted, no alternative routes, refuse when status is unreliable, refuse or defer on excess | 7, 7.1 |
| 17 | Generic table `external_api_auth_events`; one login per run; success only on exact `logged_in: true`; no automatic login retry; unclear outcome stops the run | 8.1 |
| 18 | `unknown_auth_outcome`: two consecutive unclear runs block; success resets; transport errors neither count nor reset; block until lifted | 8.1 |
| 19 | Append-only event history, derived block status, actors (`system`, explicit administrator, no silent unknown actor), lifting as its own event with mandatory reason, permanent retention | 8.1 |
| 20 | Errors and retries (`unknown_error`, immediate stop, no automatic retry in the listed cases, administrator review, new row per attempt, no bypass of limits) | 6.6 |
| 21 | Scope of phase 3.5.3 and the status of the data model (names and functional requirements approved, schema details not; INTEGER keys; existing `Source` relations and ingestion tables unchanged) | 12.1, 7.1, 8.1 |

**Contradictions found and how they are handled** (none is resolved
silently; the two that needed a decision were decided in the third
step, 17.6):

1. **`planned` no longer counts for limits** (decision 14), while the
   first-step design (7.1) counted every row. Processed: the new rule
   applies, and correctness is kept by moving the rate check to the
   gate `planned` → `sending` under the source lock (7.1; the account-scope
   lock since D12, 17.8). Without that
   move, two processes could both plan and exceed a limit.
2. **`completed` was not in the list of counting statuses** in decision
   14. It is treated as counting because a completed request was sent;
   recorded as an interpretation.
3. **Transport errors and the SATCAT slot**: decision 14 counts a
   transport error only when the request may have been delivered; the
   first-step design consumed the slot for every transport error. The
   new rule applies; a provably undelivered transport error frees the
   slot (6.6, 7.1). Which transport errors are "provably undelivered" is
   a schema and implementation detail to review.
4. **`unknown_error` versus `import_runs`** (decision 20): the existing
   CHECK constraint on `import_runs.error_category` has no
   `unknown_error`. Changing it would change an existing table, which is
   not approved. Interim handling: the request row carries
   `unknown_error`, the run ends with `internal_error` (6.6).
   **Decided in the third step** (17.6): kept as interim handling, now final.
5. **Failed records "registered separately"** (decision 4): the
   foundation's `register_failed_record` only counts a failed record and
   logs a redacted reason; it stores no per-record row. Persisting each
   invalid or duplicate SATCAT row would need new schema. Interim
   handling: counted and logged, not persisted individually.
   **Decided in the third step** (17.6): individual, durable registration
   in additional schema (6.1 A.7).
6. **`not_returned_by_source`**: the earlier design derived this finding
   from a single validated full import against stored state. Decisions 9
   and 10 allow a missing-object meaning only from two validated
   baselines, and only in the future. Processed: the finding is removed
   from the SATCAT design for 3.5.3 (6.1 D); it never existed in code.
7. **Every request belongs to a run** (decision 12): the first-step
   design had a nullable run reference. Processed: the run reference is
   required; every Space-Track request happens inside an import run
   (since D10 this applies to the requests of every source, 17.7).
8. **Naming of unclear outcomes**: decision 18 uses `unknown_auth_outcome`
   for the outcome and `auth_failure_unknown` as an example event type.
   Processed: the first names the outcome class, the second the event.
9. **Confirmed failures** are not among the example event types; D4
   (first step) blocks on them immediately. Processed: D4 is kept and an
   `auth_failure_confirmed` event type is proposed. **Decided in the
   third step** (17.6): approved.
10. **Run summary for metadata counts**: the previous text said the run
    "summary" keeps the observed metadata values, but `import_runs` has
    no summary column and completed runs are immutable. Processed: the
    counts belong to the request row (schema detail, 7.1).
    **Superseded by D11** (17.7): the counts and metadata values of a
    full SATCAT import belong to `external_catalog_import_outcomes`, not
    to the request row.
11. **Table names**: the first step used the working names
    `external_requests` and `external_source_auth_events`; they are
    replaced by the approved `external_api_requests` and
    `external_api_auth_events`, and the event names by the approved ones.

No contradiction was found between the decisions and the verified or
empirically observed Space-Track facts.

### 17.6 Third step: final decisions before phase 3.5.3

Numbering continues from 17.5.

| # | Approved decision | Processed in |
| --- | --- | --- |
| 22 | Every rejected SATCAT row (full import or delta) is registered individually and durably, with request reference, row position, NORAD as found, category, sanitized description, limited row excerpt and timestamps; separate from `ExternalRecord` observations; additional schema needed, details open; INTEGER primary key (D8) | 6.1 A.7 |
| 23 | Outcome cases of a full import: no usable `data` array, usable array with invalid metadata, usable array with invalid or duplicate rows, all rules passed; only the last yields a new baseline; the eight rules unchanged | 6.1 A.5 |
| 24 | A validated baseline is durably recognisable after a restart: request, rule results, baseline flag, received/validated/rejected counts, metadata values; `ImportRun` status alone is not enough; storage not decided (D9; decided later by D11, 17.7) | 6.1 A.4, A.6; 7.1 |
| 25 | Gate order: transaction, source lock (account-scope lock since D12, 17.8), `clock_timestamp()` after the lock (not `now()`), limit checks, check of registered requests, `planned` → `sending`, commit, then send; status semantics unchanged | 7, 7.1 |
| 26 | No automatic retries at all in phase 3.5.3; new attempts only by explicit administrator action, each with its own request row, under all limits; `unknown_error` on the request and `internal_error` on the run, existing CHECK constraint unchanged (scope: Space-Track requests, clarified by D10, 17.7) | 6.6 |
| 27 | `auth_failure_confirmed` as its own event, blocking immediately; `whoami` `logged_in: false` and `whoami` HTTP 401/403 after login are confirmed failures; other statuses and invalid bodies are `unknown_auth_outcome`; transport errors neither count nor reset; `auth_success` only after a successful `whoami` | 8.1 |
| 28 | Lifting a block requires a recorded actor and a mandatory reason, appends `auth_block_cleared`, restarts the series, is never silent; command name `spacetrack-auth-unblock` approved, its implementation part of 3.5.3 | 8.1 |

**Contradictions resolved in this step:**

* **6.1 A.5 versus A.6 (second step):** A.6 said that when rules 1–3
  fail there are no rows to register, while A.5 allowed valid rows of a
  failed import to be stored. Rule 3 (metadata) can fail while `data` is
  a usable array. Resolved by the outcome cases of 6.1 A.5: only a
  missing or unusable `data` array (rule 1 or 2) prevents row
  processing; a metadata failure only prevents the baseline.
* **Contradiction 4 of 17.5** (`unknown_error`): decided; the
  `import_runs` constraint stays unchanged, the request carries
  `unknown_error`, the run `internal_error` (6.6).
* **Contradiction 5 of 17.5** (failed records only counted): decided;
  rejected rows are registered individually in additional schema (6.1
  A.7); `register_failed_record` keeps the run counters in step.
* **Contradiction 9 of 17.5** (confirmed failures): decided;
  `auth_failure_confirmed` is an approved event type (8.1).
* **Login HTTP 401/403**: the third step lists the `whoami` statuses; the
  approved D4 design also treated HTTP 401/403 on the login request as a
  confirmed failure. Both are kept; no decision of the third step
  contradicts the login rule. Recorded here so it can be reviewed.
* **`now()` in 7.1**: the second-step text allowed "`now()`/
  `clock_timestamp()`"; replaced by `clock_timestamp()` after the lock.

The scope of phase 3.5.3 (12.1) is unchanged in content: the baseline
record and the rejected-row registration are the supporting records of
the already approved SATCAT validation (item 8). Everything listed as
out of scope stays out of scope. (The fourth step, 17.7, extends the
scope.)

### 17.7 Fourth step: request register for all sources and SATCAT import outcomes (2026-12-22)

| # | Approved decision | Processed in |
| --- | --- | --- |
| 29 | **D10.** From phase 3.5.3 every external API request of every data source is registered in `external_api_requests` before it is sent and passes the gate; this explicitly includes the existing Launch Library 2 integration and every future source. No source is exempt, also not temporarily | 3, 7.1, 7.2 |
| 30 | LL2 is adapted in phase 3.5.3 to use the register; its import semantics and functionality stay; only what the integration needs changes | 7.2, 12, 12.1 |
| 31 | Generic registration and the account-wide window mechanism are shared; limits per source and per API class are configured separately; Space-Track limits and rules are never applied to LL2 | 7, 7.1, 7.2 |
| 32 | **D11.** Full SATCAT import outcomes are stored in a separate immutable table, proposed name `external_catalog_import_outcomes`, referencing the `ExternalApiRequest` and the `ImportRun` | 6.1 A.6 |
| 33 | Per full import: the eight rule results, the baseline status, received/validated/rejected counts and relevant metadata | 6.1 A.6 |
| 34 | The outcome is written in the same transaction that finalises the `ImportRun`; a final request row is never updated to record it; the table is append-only and immutable | 6.1 A.6, 7.1 |
| 35 | A received response, individually stored valid records and a fully validated baseline are clearly distinguished | 6.1 A.4, C.1 |

**Contradictions found and how they are resolved:**

1. **D6 "no automatic retries at all in phase 3.5.3" versus LL2.** The
   existing LL2 client retries network errors and 502/503/504/500
   automatically and repeats a request after a 429 wait. Applying D6 to
   LL2 would change LL2 semantics, which D10 forbids, and D6 was decided
   in the Space-Track context. Resolved: D6 applies to Space-Track
   requests; LL2 keeps its in-client behaviour, with every attempt as its
   own registered and gated row (6.6, 7.1, 7.2).
2. **Section 7 limits read as generic.** The layer table listed
   Space-Track rules without saying they are source-specific; with a
   shared gate they could be read as applying to LL2. Resolved: the
   table is the Space-Track policy; generic and source-specific parts
   are separated (7, 7.1).
3. **Gate step 2 locks one source row** while account-wide windows may
   span several sources sharing one external account (the two LL2
   development sources share one host). Resolved in principle (the lock
   must serialise the whole account scope); the mechanism is open (7.2).
   **Decided by D12** (17.8): the gate locks the account-scope row.
4. **Gate step 5 named fixed windows** (60 s, 3,600 s): those are the
   Space-Track windows. Resolved: windows are per account scope (7.1).
5. **"Records received" on the request row** included the full
   `satcat_full` outcome record, and 7.1 listed "where the outcome record
   is stored" as open, while final request rows are immutable. Writing
   validation results onto the request after it became `completed` would
   update a final row. Resolved by D11: the outcome lives in
   `external_catalog_import_outcomes`; the request row is never updated
   for it (6.1 A.6, 7.1). Contradiction 10 of 17.5 is superseded.
6. **Case 1 of 6.1 A.5** said "the request outcome records the
   failure". Resolved: the import outcome row records the failed rules;
   the request row only records that a response was received.
7. **Baseline evidence**: earlier text allowed reading a baseline from
   "a run that ended `completed`" plus a flag stored somewhere. Resolved:
   only an outcome row with a validated baseline status counts (6.1 A.4,
   A.6, C.1); stored valid observations and a `completed` request never
   do.
8. **Data and register transactions**: LL2 commits imported data per
   window and holds the source lock at run start. Without a rule, the
   gate could wait on the importer's own lock, or a window rollback could
   remove request rows. Resolved: the gate uses its own transactions,
   never inside an open data transaction holding the source lock (7.1,
   7.2).
9. **Recovery** said only that request rows are recovered; with LL2 rows
   blocking LL2 requests until recovery, recovery of the run and of its
   request rows now happens in one transaction for every source (6.6).
10. **Scope "unchanged"** in 17.6 and the out-of-scope item "changes to
    existing ingestion tables": D10 changes LL2 code, not existing
    tables; the new outcome table is an addition. No conflict; 12.1 and
    D7 record the extension.

No contradiction was found between D10/D11 and the verified Space-Track
facts or the earlier approved Space-Track decisions; the open
verification points (13, 16.9) are unchanged.

**Open after this step** (not decided here; the LL2 items since
decided by D15, 17.11): LL2 limit values and
whether LL2 starts without its own windows; LL2 request class and type
names; whether LL2 `/api-throttle/` requests count towards LL2 windows;
the account-scope model and the serialisation of shared scopes (since
decided by D12, 17.8); location and interface of the shared register component; the open
technical details of `external_catalog_import_outcomes` (6.1 A.6),
including outcome rows for deltas, recovered imports and corrections;
the concrete schema of all new tables.

### 17.8 Fifth step: explicit account scopes with a shared database lock (D12, 2026-12-22)

| # | Approved decision | Processed in |
| --- | --- | --- |
| 36 | A separate table `external_api_account_scopes` | 7.3 rule 1 |
| 37 | Every `ExternalDataSource` belongs to exactly one account scope | 7.3 rule 2 |
| 38 | Several external data sources may share one account scope | 7.3 rule 3 |
| 39 | The request gate locks the account-scope row, not only the `ExternalDataSource` row | 7.1 step 2, 7.3 rule 4 |
| 40 | The limit check uses the PostgreSQL database clock (`clock_timestamp()`) read after the lock is obtained | 7.1 step 3, 7.3 rule 5 |
| 41 | Account-wide limits are shared within one account scope; source- and API-class-specific limits stay separately applicable | 7.1 steps 4–5, 7.3 rule 6 |
| 42 | Space-Track has its own account scope, independent of LL2 | 3, 7, 7.3 rule 7 |
| 43 | Interim LL2 arrangement: `launch_library_2_dev` and `launch_library_2_dev_historical` share one account scope; whether they use the same external LL2 account is not established; their account identity is treated as unknown and two separate budgets are not assumed; they may only be moved to separate scopes after the account identity has been verified; the interim configuration is conservative and no evidence of a shared account | 7.2, 7.3 |

The decision is conceptual: it fixes the table, the relation, the lock
and the interim assignment, not columns, constraints or indexes (open
list at the end of 7.3). It changes no LL2 functionality and no LL2
limit setting, and no code, configuration or database.

**Contradictions found and how they are resolved:**

1. **Gate locks the source row** (7.1 step 2, 17.5 decision 16, 17.6
   decision 25, 17.7 contradiction 3, section 7 table): replaced by the
   account-scope lock; the source lock keeps its role for "one active
   run per source". The earlier decision records are annotated, not
   rewritten.
2. **Authentication events and unblock under the source lock** (8.1):
   with the gate on the scope lock, a writer on the source lock would no
   longer be serialised with the gate's block check. Resolved: these
   writes take the scope lock (8.1, 7.3 rule 4).
3. **Recovery** (6.6) blocked new requests "for the source": with
   shared windows an unresolved request makes the count of the whole
   scope unreliable. Resolved: recovery runs under the scope lock and
   blocks every source of the scope until done (6.6, 7.2 item 7, 7.3).
4. **"Account scope = one credential per provider host"** (7.1, written
   for D10) suggested that the scope can be derived from host and
   credential. For the two LL2 development sources the account identity
   is unknown. Resolved: scopes are assigned explicitly and never
   derived; the interim shared scope is conservative and not evidence
   (7.3).
5. **Existing tables unchanged versus "every source has a scope"**
   (7.1 "existing tables … are not changed", 12.1 out of scope, 17.7
   contradiction 10): storing the relation as a required column on
   `external_data_sources` would change an existing ingestion table.
   **Resolved by decision 44**: the relation is stored in the separate
   link table `external_data_source_account_scopes`;
   `external_data_sources` gets no column and keeps its table
   structure, keys, constraints, data and existing triggers (7.3,
   12.1). The remaining point about the trigger was contradiction 8,
   resolved by decision 45.
6. **Two development sources, each with its own run lock**: the
   one-active-run rule per source still lets both run at once. No
   conflict: their requests are serialised and counted together at the
   scope lock; the run rule is unchanged (7.3, effects).
7. **Risk "per-source locks"** (14): updated to one lock per account
   scope, with the accepted coupling of sources within a scope.
8. **No change at all to `external_data_sources` versus "the database
   enforces exactly one link"** (decision 44, rules 1 and 7). The
   primary key only gives "at most one". "At least one" needs a check
   that runs when a source is inserted, and that can only be a trigger
   on `external_data_sources`; a trigger on the link table cannot see a
   source inserted without a link. Two options were considered: (A)
   one deferred constraint trigger on `external_data_sources` as its
   only addition, with columns, keys, existing constraints, existing
   triggers and data unchanged; (B) nothing added to that table,
   enforcement only through the single creation path, the migration
   check and a fail-closed gate, so "exactly one" would not be enforced
   by the database. **Resolved by decision 45: option A is confirmed,
   option B is rejected** (7.3, 12.1). The original wording of decision
   44 (no change at all to `external_data_sources`) is corrected
   accordingly: the
   existing table structure, columns, keys, constraints, data and
   existing triggers stay unchanged, and only one new deferred
   constraint trigger is added.
9. **Source registration changes**: `create_data_source`, used by
   `ll2-register-source`, must also insert the link. This is an extra
   row in the same transaction, without changing the command's
   arguments, checks or results. It is consistent with "no change to
   LL2 functionality" (7.2, 7.3).

No contradiction was found with the verified Space-Track facts, with
D10 (Space-Track rules never apply to LL2; the scopes make this
structural) or with D11.

**Decisions 44 and 45** (added after the D12 table above; numbering
continues from 43):

| # | Approved decision | Processed in |
| --- | --- | --- |
| 44 | The source–account-scope relation is stored in a separate link table, provisional name `external_data_source_account_scopes`. `external_data_sources` gets no column; its existing table structure, columns, keys, constraints, data and existing triggers stay unchanged (wording corrected by decision 45, which adds only one deferred constraint trigger); `external_api_account_scopes` stays the table of account scopes. Every data source has exactly one link; several sources may link to the same scope. Conceptually `external_data_source_id` is the primary key and the foreign key to `external_data_sources`, and a required `account_scope_id` is the foreign key to `external_api_account_scopes`. The database enforces that every data source has exactly one link; a primary key alone only guarantees at most one, so a PostgreSQL solution is added, such as a deferred constraint trigger that checks at the end of the transaction that every data source has a link. A data source and its link are created in the same transaction. The migration explicitly links every existing data source to an account scope. The existing LL2 development sources stay linked to the same account scope for now; the Space-Track source gets its own scope | 7.1, 7.3, 12.1, 17.8 |
| 45 | **Option A of contradiction 8 is confirmed; option B is rejected.** The separate link table `external_data_source_account_scopes` stays. No column is added to `external_data_sources`, and its existing columns, keys, constraints, data and existing triggers are not changed. **One** PostgreSQL deferred constraint trigger is added to `external_data_sources` (`AFTER INSERT … DEFERRABLE INITIALLY DEFERRED FOR EACH ROW`), solely to enforce that every newly created data source has exactly one account scope at the end of the transaction: at most one link through the link table's primary key on `external_data_source_id`; a valid scope through the required foreign key to `external_api_account_scopes`; at least one link through the deferred trigger, which checks at commit that the link exists, so a transaction that leaves a source without a link fails. The source and its link are created in the same transaction (source row first, then link row; the check runs at commit). Existing sources are linked explicitly by the migration's backfill, followed by a completeness check in the same migration, without any default scope. Links can be neither deleted nor changed as long as no explicit, controlled move procedure exists. Exact trigger code, final schema and index choices and the downgrade procedure stay open for the schema and implementation phase | 7.3, 12, 12.1, 14, 17.8 |

**Open after this step**: the list at the end of 7.3 (columns,
constraints and indexes of `external_api_account_scopes` and
`external_data_source_account_scopes`; exact trigger code, including
the deferred constraint trigger on `external_data_sources` whose
existence decision 45 fixes; where window values live; where the key-to-scope assignment lives;
migration downgrade; whether requests record their scope; the
procedure for moving a source; whether the gate also locks the source
row; the scope of `launch_library_2` and the verification of LL2
account identities), together with the items still open from 17.7.
Since decided by D15 and D17 (17.11): requests record their scope, the
scope of `launch_library_2`, and where the scope is passed at
registration (`account_scope_key`).

### 17.9 Sixth step: LL2 run outcome on a request-gate refusal (D13, 2026-12-22)

| # | Approved decision | Processed in |
| --- | --- | --- |
| 46 | **D13.** When the generic request gate refuses an LL2 request because a request in the same account scope is still unresolved, the existing LL2 import run ends with error category `rate_limit`. The error message states explicitly that the refusal comes from the internal request gate, that it is not the same as an HTTP 429 from Launch Library 2, that an unresolved `sending` request can be the cause, and that `ingestion fail-stale` may be needed to recover. The existing handling of real HTTP 429 responses, waits, retries and LL2 run semantics stays unchanged | 7.2 item 8, 12, 14, 17.1 |

**Consistency changes:**

1. 7.2 item 6 called the register failure "the only intended change in
   failure behaviour". With D13 there are two: `database_error` when
   the register cannot be written or read (item 6, unchanged), and
   `rate_limit` when the gate refuses because of an unresolved request
   (item 8). Item 6 now says so.
2. `rate_limit` was used for LL2 only after real HTTP 429 responses
   (`LL2RateLimitError`). It now has two causes, told apart only by the
   error summary; hence the required wording (7.2 item 8, risk in 14).
3. The 3.5.3 acceptance criteria (12) and the risk on LL2 regressions
   (14) now include the gate refusal.

**Not decided by this step** (unchanged, still open): whether a refused
`/api-throttle/` request ends the run like a refused data request or is
treated as "throttle status unavailable" (existing fallback to the
default wait) (since decided by D14, 17.10); LL2 windows, the counting of `/api-throttle/`, LL2
request class and type names and the stored parameters (7.2); the
final state and "possibly delivered" mapping of `httpx` errors; whether
a new attempt references the previous one; the scope of
`launch_library_2`; and every other item listed as open in 7.3, 17.7
and 17.8. (Since decided by D15 and D17, 17.11: LL2 windows, the
counting of `/api-throttle/`, LL2 class and type names and parameters,
the conservative principle for `httpx` errors, the retry reference and
the scope of `launch_library_2`.)

### 17.10 Seventh step: gate refusal of `/api-throttle/` (D14, 2026-12-22)

| # | Approved decision | Processed in |
| --- | --- | --- |
| 47 | **D14.** When the generic request gate refuses an LL2 `/api-throttle/` request: (1) the throttle status is treated as unavailable ("throttle status unavailable"); (2) the LL2 client uses the existing default wait as the fallback; (3) the refusal does not end the `ImportRun` by itself; (4) the next actual LL2 request passes the normal request gate again; (5) if the gate refuses that actual request because of an unresolved request status, D13 (decision 46) applies: the run ends with `rate_limit` and the error message makes clear that it is an internal gate refusal, not an HTTP 429. The existing default wait and the existing HTTP 429 handling stay unchanged; retries, request budgets, rate-limit counters and other LL2 import semantics are not changed | 7.2 item 9, 12, 17.1 |

**Consistency changes:** 7.2 item 8 pointed to this question as open;
it now refers to item 9. The D13 row in 17.1 and the open list of 17.9
are annotated as decided by D14. The 3.5.3 acceptance criteria (12)
include the new behaviour. No contradiction with D10, D12 or D13 was
found: D14 reuses the existing "throttle status unavailable" path of
the client and only adds the gate refusal as one more cause for it.

**Still open** (not decided by this step): LL2 windows and whether
`/api-throttle/` counts towards them; LL2 request class and type names
and the stored parameters; the final state and "possibly delivered"
mapping of `httpx` errors; whether a new attempt references the
previous one; the scope of `launch_library_2`; and every other item
listed as open in 7.3, 17.7, 17.8 and 17.9. (All of these except the
exact exception-type mapping since decided by D15 and D17, 17.11.)

### 17.11 Eighth step: remaining decisions for phase 3.5.3 (D15–D17, 2026-12-22)

After a read-only audit of the remaining design questions, the project
owner approved the recommendations O1–O9 and confirmed the decisions
of the earlier steps that were approved but not yet recorded here.
They are grouped as D15 (request register and LL2), D16 (concurrency
and recovery) and D17 (account scopes, naming, actors and tests).
Numbering continues from 47. Nothing is implemented; no code, schema,
migration, configuration or test was changed.

| # | Approved decision | Group | Processed in |
| --- | --- | --- | --- |
| 48 | Scope keys: `spacetrack` (Space-Track), `launch_library_2_production` (provisional own scope of `launch_library_2`), `launch_library_2_development` (shared by `launch_library_2_dev` and `launch_library_2_dev_historical`). A technical, provisional division; it determines no account identity (O8) | D17 | 7.2, 7.3 |
| 49 | The tables `external_api_account_scopes` and `external_data_source_account_scopes` (link-table name confirmed) with the deferred constraint trigger on `external_data_sources` (decision 45); the migration creates these three scopes and backfills every existing source explicitly by key; any other key makes it fail; no default scope | D17 | 7.3 |
| 50 | `create_data_source` requires `account_scope_key`, without a default; LL2 registration passes a fixed assignment per LL2 key, Space-Track passes `spacetrack`, generic tests pass a test scope (O7) | D17 | 7.3, 12, 12.1 |
| 51 | Every request row records the source, the `ImportRun` and the account scope it was gated under | D15 | 7.1 |
| 52 | Every HTTP attempt is its own request row; a new attempt references the previous one with `retry_of_request_id` and a `retry_reason` | D15 | 6.6, 7.1, 7.2 item 1 |
| 53 | Request error categories: the run categories plus `unknown_error`; retry reasons: `network_error`, `http_5xx`, `after_rate_limit_wait`, `administrator` (O4) | D15 | 6.6, 7.1 |
| 54 | Safe parameter allowlist per request type; append-only protection (no DELETE or TRUNCATE) and the allowed status transitions enforced in the database | D15 | 7.1 |
| 55 | No unfinished registrations: every request that reached `sending` is finalised by the client, uncertain outcomes as possibly delivered `transport_error`; uncertain HTTP-client errors are handled conservatively (refined by decision 71, 17.12: a received response is `completed`, an error the client cannot classify is `unknown`) | D15 | 7.1, 7.2 item 10 |
| 56 | The class-slot backstop is unique per account scope, request class and slot (O5) | D15 | 7.1 |
| 57 | LL2 classes `ll2_api` and `ll2_throttle_status`; types `launch_window_list`, `launch_count`, `launch_next_page`, `launch_id_lookup`, `launch_scope_check`, `launch_detail`, `throttle_status`; the approved parameter allowlist; public launch UUIDs are stored | D15 | 7.2 item 2 |
| 58 | No LL2 rate-limit windows in phase 3.5.3; `/api-throttle/` is registered and gated but does not count against the per-run request budget; all existing LL2 retry, wait, 429, checkpoint and import semantics stay | D15 | 7.2 items 3–5 |
| 59 | `_lock_import_run` uses `FOR NO KEY UPDATE` instead of `FOR UPDATE`, so request registration from a separate session does not wait for the run lock, while writers of the same `ImportRun` stay serialised (O1) | D16 | 7.1, 7.2 item 5, 12.1 |
| 60 | An unresolved request is a `sending` row whose run is no longer `running` or has a stale heartbeat; a missing heartbeat is stale; the threshold is the one `fail-stale` uses; requests in flight of healthy runs count for limits but block nothing (O2) | D16 | 7, 7.1 step 5, 7.2 item 7, 7.3 |
| 61 | `fail-stale` takes the locks in the order account scope → `ImportRun`; `planned` → `not_sent`, `sending` → `unknown` in the transaction that fails the run; uncertain requests are never retried automatically | D16 | 6.6, 7.1 |
| 62 | Recovery backstop: leftover `planned`/`sending` rows of runs that have already ended are recovered the same way (O9) | D16 | 6.6, 7.1 |
| 63 | `external_api_auth_events` records administrative actors as a reference to `users.id`; administrative actions require an existing user and a reason; events are append-only and the current block status is derived from them (O3) | D17 | 8.1 |
| 64 | Rejected SATCAT rows are stored in `external_catalog_rejected_records` (O8) | D17 | 6.1 A.7 |
| 65 | The new PostgreSQL-specific tables are excluded from the SQLite API-test database (O6) | D17 | 7.3, 12.1 |
| 66 | SATCAT, confirmed unchanged: at most one SATCAT request (full or delta) per UTC day after 17:00 UTC; a manual full control import replaces that day's delta; the eight validation rules; `external_catalog_import_outcomes`; only a fully validated import establishes a baseline; individually valid records of a failed full import may be stored as observations; a failed import does not replace the previous baseline; `missing_from_latest_baseline` is only a comparison term; no automatic `Satellite` records | (D1, D11) | 6.1, 6.7 |

**Contradictions and outdated statements removed:**

1. **Scope of `launch_library_2` open** (7.2, 7.3 interim configuration
   and open list, 12.1, 14, 17.1 D12, 17.3, 17.8, 17.9, 17.10), with the
   migration failing on that source by design: replaced by its own
   provisional scope `launch_library_2_production` (decision 48); the
   migration no longer fails on an existing production source.
2. **LL2 limit configuration, class and type names and parameters open**
   (7.1, 7.2 items 2 and 3, 17.1 D10, 17.2, 17.3 blocker 2, 17.7):
   replaced by decisions 57 and 58.
3. **Whether a request records its scope and whether a new attempt
   references the previous one open** (7.1 schema details, 7.3 open
   list, 17.9, 17.10): decided by decisions 51 and 52.
4. **Class-slot backstop on (source, class slot)** (7.1): changed to
   (account scope, request class, class slot), decision 56. Identical in
   effect while Space-Track has one source.
5. **"Every `sending` row blocks the scope"** (7, 7.1 step 5, 7.2 item 7,
   7.3 effects, 12, 14): narrowed to the definition of an unresolved
   request (decision 60). D13 is unchanged; it now applies only to
   requests that are really unresolved.
6. **Recovery taking only the run lock** (the current `fail-stale`
   behaviour) versus the scope lock of D12: the order is now account
   scope → `ImportRun` (decision 61), and recovery also covers ended
   runs (decision 62).
7. **"`create_data_source` … with unchanged arguments"** (12
   acceptance criteria, 7.3 creation, 17.8 contradiction 9): the
   service gets the required `account_scope_key` (decision 50); only
   `ll2-register-source` keeps its arguments, checks and results.
8. **"There is no admin user table in the foundation"** (8.1): wrong. A
   `users` table with roles exists; the actor references it (decision
   63, 8.1).
9. **Rejected-row table without a name** (6.1 A.7, 12.1, 17.1 D8, 17.2):
   named `external_catalog_rejected_records` (decision 64).
10. **Gate deferral for full LL2 windows** (7.2 item 4): no LL2 windows
    exist in 3.5.3, so this only applies if windows are introduced later.

Earlier decision records (17.5–17.10) are annotated where a point is
now decided, not rewritten. No contradiction was found with the
verified Space-Track facts or with D1–D14.

**Still open after this step** (for the separate implementation design,
not decided here): the exact DDL of all new tables (columns, types,
constraints, indexes); the final code of all triggers, including the
deferred constraint trigger on `external_data_sources`; the exact
SQLAlchemy implementation (lock calls, sessions, DDL events); how a
deferred-trigger failure at commit is reported; the mapping of
individual HTTP-client exception types; the query shape of the
unresolved check and the placement of the recovery backstop; the
location of the fixed LL2 scope assignment; how
`spacetrack-auth-unblock` identifies the user and whether it requires
an active `admin` user; the migration downgrade (recommendation in
7.3); the open technical details of `external_catalog_import_outcomes`
(6.1 A.6); the procedure for moving a source to another scope; whether
the gate also locks the source row; the verification of LL2 account
identities; and the test implementation. Unverified assumptions that
need a PostgreSQL test: the indirect TRUNCATE protection of
`external_data_sources` and the lock compatibility of `FOR NO KEY
UPDATE` with the foreign-key checks of request inserts (17.2).

*Annotation (ninth step, 17.12):* decided since: the mapping principle
for HTTP-client exceptions (D19; the per-type mapping stays open), the
unblock command's actor and reason rules (D20; the CLI syntax is a
proposal), the downgrade (D20). The query shape of the unresolved check
and the backstop placement are worked out in the implementation design
and approved with it.

### 17.12 Ninth step: points O-1 … O-24 of the implementation design (D18–D20, 2026-12-22)

The implementation design
([phase-3-5-3-implementation-design.md](phase-3-5-3-implementation-design.md),
section 13) listed open points O-1 … O-25. The project owner decided
O-1 … O-5, O-7, O-8, O-11, O-14 and O-24. They are grouped as D18 (run
liveness and recovery), D19 (request outcomes, retries and own-run
refusal) and D20 (auth administration and downgrade). Numbering
continues from 66. The technical elaboration is in the implementation
design; this section records only the decisions. Nothing is
implemented; no code, schema, migration, configuration or test was
changed.

| # | Approved decision | O-point | Group | Processed in |
| --- | --- | --- | --- | --- |
| 67 | One central stale threshold in the application configuration (default 30 minutes, the existing default). The request gate and `ingestion fail-stale` use exactly the same value. No threshold per CLI invocation: the option `--stale-after-minutes` is removed. Name and location of the setting are an implementation proposal (implementation design 6.5) | O-1 | D18 | 7.1 step 5, 12.1 |
| 68 | A missing heartbeat means stale. The gate and `fail-stale` use exactly the same definition; neither falls back to `started_at`. A `running` run without a heartbeat is failed (`interrupted`) by the next `fail-stale`, and its request rows are recovered as for any stale run | O-2 | D18 | 6.6, 7.1 |
| 69 | PostgreSQL is the authoritative clock for heartbeat and gate decisions: heartbeat timestamps are written with `clock_timestamp()`, stale calculations in the gate and in `fail-stale` use `clock_timestamp()` read in the deciding transaction after its locks, and the gate uses the database clock (already decided, decision 40). The application clock is not used for these decisions. Tests do not mix application and database clocks in one decision | O-3 | D18 | 7.1, 14 |
| 70 | `fail-stale` uses the lock order account scope → source (only if needed) → `ImportRun`, locks the run `FOR NO KEY UPDATE SKIP LOCKED`, re-checks staleness after obtaining the locks, handles one run per transaction and only changes rows that are still open, so double recovery and competing workers have no effect. The actual PostgreSQL lock interactions remain to be proven by tests | O-4 | D18 | 7.1 "Recovery" |
| 71 | Conservative classification of request outcomes: `not_sent` only when it is provable that the request was not sent; `transport_error` when sending may have taken place but no reliable response is available; `completed` when an HTTP response was received, also when later processing or decoding fails; `unknown` when the delivery status cannot be established reliably. No general assumption that all `httpx` exceptions mean the same | O-5 | D19 | 7.1, 7.2 item 10 |
| 72 | The exact mapping of individual exception types to these classes is an explicit implementation and test item. Unknown exception types are never treated as `not_sent` (nor as "not delivered") | O-5 | D19 | 7.1, implementation design 9.4 |
| 73 | Retry chain: a request attempt has at most one direct follow-up attempt; retries form a linear chain through `retry_of_request_id`, without branches (unique reference); every attempt stays its own immutable audit row; `retry_reason` uses the approved values `network_error`, `http_5xx`, `after_rate_limit_wait`, `administrator`; unknown requests are not retried automatically | O-11 | D19 | 7.1 |
| 74 | When the gate finds that the request's own `ImportRun` is no longer `running`: no HTTP request is sent, the planned row is finalised as `not_sent`, the LL2 run outcome is `internal_error` with the explicit reason `import_run_not_running`, and the refusal is never presented as an HTTP 429 or a normal rate-limit refusal. A refusal because of an unresolved request in the same account scope stays D13 (`rate_limit`, with the explicit statement that it is an internal gate refusal) | O-24 | D19 | 7.1 step 5, 7.2 item 8 |
| 75 | `spacetrack-auth-unblock` registers an existing administrator as actor, requires a mandatory non-empty `--reason`, appends one `auth_block_cleared` event, keeps the existing block history and never removes or resets a block silently. No new user or role structure. The exact CLI syntax is an implementation proposal | O-7 | D20 | 8.1 |
| 76 | Auth events carry an explicit, limited `reason_category` from a controlled list per event type, distinct from `event_type` (what happened) and `reason` (sanitised explanation); no free categories. Only categories supported by the existing authentication flow (8.1) are final; additional categories are proposals | O-14 | D20 | 8.1 |
| 77 | The downgrade refuses while operational data exists in the new tables; the explicitly seeded account scopes are the only exception to the emptiness check; an allowed downgrade removes only the seed scopes this migration created; shared foundation functions such as `ingestion_prevent_modification()` are not dropped; existing ingestion tables and their data stay untouched; seed data and operational data are distinguished explicitly (implementation design 11) | O-8 | D20 | 7.3 |

**Contradictions checked and resolved:**

1. **Stale threshold per CLI invocation** (fact: `ingestion fail-stale
   --stale-after-minutes`, default 30) versus decision 60 ("the
   threshold `fail-stale` uses"): resolved by decision 67; the option
   is removed.
2. **`started_at` fallback in `fail-stale`** versus "a missing
   heartbeat is stale" (decision 60): resolved by decision 68.
3. **Application clock for heartbeats and `fail-stale`** versus the
   database clock of the gate (decisions 25, 40): resolved by decision
   69. Consequence that is **not** decided here: the existing checks
   `heartbeat_at >= started_at` and `completed_at >= started_at` on
   `import_runs` compare timestamps that would then come from different
   clocks unless `started_at` and `completed_at` are also written with
   the database clock (O-26, implementation design 6.7).
4. **`fail-stale` locking all candidates `FOR UPDATE SKIP LOCKED` in one
   transaction** (fact) versus decisions 59 and 61: resolved by decision
   70 (one run per transaction, `FOR NO KEY UPDATE SKIP LOCKED`).
5. **"`not_sent` only when provably not sent" (decision 71) versus
   "once `sending` is recorded, the row can never become `not_sent`"**
   (7.1 rules): no change to the state machine. `not_sent` applies to
   rows that never reached `sending`; a row in `sending` whose request
   provably did not leave the client becomes `transport_error` that was
   not delivered (7.1, "Classification of request outcomes").
6. **`unknown` recorded by the client (decision 71) versus decision 55**
   ("uncertain outcomes as possibly delivered `transport_error`") and
   the state-machine label "recovery": decision 55 is **refined**, not
   reversed. Uncertain transport failures stay possibly delivered
   `transport_error`; an error the client cannot classify is now
   `unknown`. Both count, neither is resent, and the LL2 in-client
   handling is unchanged. The transition `sending` → `unknown` was
   already allowed.
7. **Decoding failure after a response** (implementation design, first
   version: `transport_error`, possibly delivered) versus decision 71
   (`completed`): the implementation design is corrected; recording the
   HTTP status needs the response headers before the body is decoded
   (implementation proposal, implementation design 9.4, O-29).
8. **Gate refusal because the own run is not running** (implementation
   design, first version: `LL2RequestGateRefusedError`, `rate_limit`,
   request category `interrupted`) versus decision 74: corrected to a
   separate error with run outcome `internal_error`, request category
   `internal_error` and reason `import_run_not_running`. D13 and D14
   are unchanged: a refused `/api-throttle/` request still means
   "throttle status unavailable"; the next actual request then gets the
   own-run refusal. Not decided: the run row is already final in this
   case (finished runs are immutable, `import_runs_guard_update`), so
   "the run ends with `internal_error`" cannot overwrite it (O-28).
   *Superseded by D24 (17.14):* a throttle request of an ended run is
   not a D14 case; it raises the own-run error directly, without the
   default wait.
9. **Downgrade "refuse while any of the new tables contains rows"** (7.3
   recommendation) versus the seed rows that always exist: resolved by
   decision 77.
10. **"Whether the command requires the user to be active and to have
    the `admin` role" open** (8.1) versus decision 75 ("an existing
    administrator"): the `admin` role is required; whether the user must
    also be active stays part of the syntax proposal.

No contradiction was found with the verified Space-Track facts, with
D1–D17, with decisions 44–66 or with the recommendations O1–O9 of
17.11. D13, D14 and the approved state machine are unchanged.

**Still open after this step** (details and test needs in the
implementation design, section 13):

* points that need a decision or confirmation by the owner: O-16 (type
  of the LL2 reconciliation scope pass), O-26 (`started_at` and
  `completed_at` on the database clock), O-27 (heartbeats not yet
  committed during long importer transactions), O-28 (recording the
  `internal_error` outcome when the run row is already final), the
  active-user requirement and final syntax of the unblock command (O-7
  proposal), the proposed extra reason categories (O-14 proposal), and
  the approval of the implementation design as a whole;
* points that need PostgreSQL evidence before they can be relied on:
  the lock compatibility of `FOR NO KEY UPDATE` with foreign-key checks
  (O-10), the `fail-stale` lock order with several workers (O-4), the
  indirect TRUNCATE protection of `external_data_sources` (O-9), the
  database-clock behaviour of heartbeats and the gate (O-3);
* implementation details: listed as such in the implementation design;
* outside phase 3.5.3: the verification of LL2 account identities
  (O-18), the move procedure for scopes, the outcome rows for deltas.

*Annotation (tenth step, 17.13):* decided since: O-26, O-27, O-28,
O-7a, O-14a and O-16 (and O-29, O-8a, O-11a) by D21–D23. Still open:
the PostgreSQL evidence listed above and in 17.13.

### 17.13 Tenth step: O-26 … O-29 and follow-up points (D21–D23, 2026-12-22)

The project owner decided the points O-26 … O-29 and the follow-up
points O-7a, O-8a, O-11a, O-14a and O-16 of the implementation design
(section 13). They are grouped as D21 (run timestamps and heartbeat
visibility), D22 (request outcomes, retries and LL2 types) and D23
(auth administration and downgrade, refined). Numbering continues from
77. The technical elaboration is in the implementation design. Nothing
is implemented; no code, schema, migration, configuration or test was
changed, and no PostgreSQL test has been run.

| # | Approved decision | O-point | Group | Processed in |
| --- | --- | --- | --- | --- |
| 78 | `started_at`, `heartbeat_at` and `completed_at` are set by PostgreSQL with `clock_timestamp()`; the existing timestamp checks (`ck_import_runs_heartbeat`, `ck_import_runs_period`, the heartbeat guard of `import_runs_guard_update`) stay valid; consequences for the existing LL2 tests are worked out (implementation design 6.7) | O-26 | D21 | 7.1 |
| 79 | Heartbeats are committed and visible to other transactions before every potentially long HTTP wait, by the importer's own session at safe commit boundaries only (no uncommitted data, no row lock held, checked before each heartbeat commit); never through a second session competing for the `ImportRun` lock; already collected observations and payloads stay intact; the stale threshold must exceed the longest gap between committed heartbeats | O-27 | D21 | 7.1, 7.2 item 11, 14 |
| 80 | The LL2 lookup batch performs its HTTP lookups first, then commits its data writes, then sends the scope-check request; this explicit change of transaction semantics means a failing scope-check request leaves that batch's writes committed in the failed run | O-27 | D21 | 7.2 item 11, 12.1 |
| 81 | Own run already ended: no HTTP request, the request registration is finalised correctly (`not_sent`, or no row when the heartbeat before the attempt detects it), LL2 reports `internal_error` with the reason `import_run_not_running`, the run status stays unchanged, the CLI exits non-zero | O-28 | D22 | 7.2 item 8 |
| 82 | As soon as response headers are received the request is `completed`, also when reading or decoding the body fails afterwards; the body failure is recorded separately on the row; no `transport_error` for it | O-29 | D22 | 7.1, 7.2 item 10 |
| 83 | Retry rules are also enforced in the database: no branches, at most one direct follow-up per request, the allowed status of the previous attempt per retry reason, only the approved retry reasons | O-11a | D22 | 7.1 |
| 84 | LL2 request types follow the actual HTTP operation (`launch_id_lookup`, `launch_scope_check`, `launch_detail`, listings `launch_window_list`/`launch_next_page`); no separate reconciliation type | O-16 | D22 | 7.2 item 2 |
| 85 | Unblocking requires an existing and active administrator and a non-empty reason; actor and reason are recorded append-only. `auth_success` has the category `whoami_logged_in_true`; the catch-all `unrecognized_auth_outcome` records unrecognised authentication outcomes as `auth_failure_unknown`, which count towards the blocking rule; non-authentication failures are never recorded as unknown authentication failures; `event_type`, `reason_category` and `reason` stay separate | O-7a, O-14a | D23 | 8.1 |
| 86 | The downgrade locks all new tables in a fixed, documented order before the emptiness check, so no concurrent insert can happen during or after the check; foundation functions and existing tables are kept | O-8a | D23 | 7.3 |

**Consistency checks:**

1. **D13 and D14**: unchanged. The own-run refusal (decision 81) is
   checked before the unresolved requests, so it never turns into a
   D13 `rate_limit`. A refused `/api-throttle/` request still means
   "throttle status unavailable" (D14); when the heartbeat before that
   request already finds the run ended, decision 81 applies directly,
   because no request is attempted (D14 covers gate refusals of a
   throttle request, not a run that has ended). *Made explicit by D24
   (17.14):* the same holds when only the gate (reason
   `import_run_not_running`) or the body-read heartbeat detects the
   ended run.
2. **State machine**: unchanged. `completed` on received headers is the
   existing transition `sending` → `completed`; the separate body
   outcome is an additional field, not a status. `transport_error` is
   narrowed to failures before headers. An LL2 network retry after a
   body read failure references a `completed` row; the database retry
   rule allows `network_error` after `transport_error` **or** after a
   `completed` row whose body could not be read (decision 83).
3. **ImportRun transactions**: the only change of commit points is the
   lookup batch (decision 80). Heartbeat commits happen only between
   data transactions; they never split one. The existing `on_wait`
   heartbeat commit gets the same safety check, which also removes an
   existing case in which a rate-limit wait inside a lookup batch
   committed half a batch.
4. **`FOR NO KEY UPDATE` and FK locks**: the heartbeat is written by the
   session that owns the run lock, so no new lock conflict arises; the
   register session still only takes `FOR KEY SHARE` on the run row.
   The safety check before a heartbeat commit (no row lock held) is
   itself to be proven by a PostgreSQL test.
5. **Heartbeat and stale calculations**: all on the database clock
   (D18, decision 78). Pacing of heartbeats during body reads uses an
   interval in the process; it decides when to write, never whether a
   run is stale.
6. **`fail-stale` and backstop**: unchanged rules; a healthy run is
   protected by its fresh committed heartbeat even while it holds no
   lock, and a really stopped run becomes stale and is recovered.
7. **Auth block status and history**: unchanged derivation; the new
   catch-all only adds a category to the existing `auth_failure_unknown`
   event type; an unreadable `whoami` body is treated like the approved
   transport-error row of 8.1 (no event), consistent with D4.
8. **Downgrade order**: locks first (decision 86), then the existing
   D20 steps; a deadlock with a concurrent transaction aborts the
   downgrade without changes.
9. **LL2 retry and reconciliation paths**: retry limits, backoff, 429
   handling and the per-run budget are unchanged; the reconciliation
   lookup batch changes only its commit point (decision 80) and its
   request types follow decision 84.
10. **Earlier decisions**: decision 59 said the LL2 commit pattern is
    "not changed for this" (the lock change); decision 80 changes it
    for heartbeat visibility, explicitly and only in the lookup batch.
    Decision 55 and D19 are refined by decision 82 (body failures after
    headers are `completed`, not possibly delivered `transport_error`).
    No contradiction with D1–D20 otherwise.

**Still open after this step:**

* PostgreSQL evidence, none of it run yet: lock compatibility (O-10),
  `fail-stale` with several workers (O-4), the TRUNCATE assumption
  (O-9), the database clock and heartbeat visibility (O-3, O-26,
  O-27), the database retry rules (O-11a), the locked downgrade
  (O-8a), and the safety check before a heartbeat commit (implementation
  design 6.9);
* implementation items: the per-exception-type mapping (decision 72),
  the PostgreSQL server version needed for the safety check
  (implementation design 6.9);
* the approval of the implementation design as a whole;
* outside phase 3.5.3: LL2 account identities (O-18), the scope move
  procedure, outcome rows for deltas.

### 17.14 Eleventh step: document corrections (D24, 2026-12-22)

A targeted correction round on both design documents. It resolves two
inconsistencies, clarifies one mechanism and decides O-30 and O-31 of
the implementation design. Numbering continues from 86. Nothing is
implemented; no code, schema, migration, configuration or test was
changed, and no PostgreSQL test has been run.

| # | Approved decision | O-point | Processed in |
| --- | --- | --- | --- |
| 87 | When the own `ImportRun` is no longer `running`, no HTTP request is sent, also not to `/api-throttle/`; the result is always `LL2ImportRunNotRunningError` with `internal_error` and `import_run_not_running`, whether detected by the heartbeat before the request, by the gate or while a body is read. It is never turned into "throttle status unavailable" and never leads to the default wait. D14 applies only to a gate refusal of `/api-throttle/` while the own run is still `running`, and its handling in that case is unchanged | O-33 | 7.2 item 9; implementation design 9.5 |
| 88 | `spacetrack-auth-unblock` checks the actor and records `auth_block_cleared` in one transaction: account-scope lock first, then `SELECT … FOR SHARE` on the actor's `users` row, then the check of `role` and `is_active`, the block status and the insert, then commit. The check and the event are atomic | O-34 | 8.1; implementation design 6.1, 6.2, 8.3 |
| 89 | The check `pg_current_xact_id_if_assigned()` before a heartbeat commit is a conservative, fail-closed guard: `NULL` means that no transaction id has been assigned in the transaction; a non-`NULL` result does not prove that uncommitted writes or relevant locks exist (for example after a write rolled back to a savepoint) and refuses the heartbeat anyway. The requirement that heartbeats are only committed at a safe transaction boundary (decision 79) is unchanged | O-35 | 7.1; implementation design 6.8 |
| 90 | The register requires PostgreSQL 13 or later (for `pg_current_xact_id_if_assigned()`), checked at start-up; no compatibility implementation with `txid_current_if_assigned()`. Basis: the repository documents PostgreSQL 16 (`postgis/postgis:16-3.4`) for development and tests and no older version; it declares no project-wide minimum, and none is claimed here *Replaced 2026-12-23 as the supported-version statement by the PostgreSQL 16 policy (17.31): PostgreSQL 16 is the only supported version of the first release; the start-up check threshold is unchanged (open owner point).* | O-30 | 7.1; implementation design 6.10 |
| 91 | A start-up check refuses any configuration in which the stale threshold is less than twice the configured maximum heartbeat gap, computed from the actual client timeouts and constants (193 s with the current defaults, against 1,800 s); because that gap is conditional (per-operation HTTP timeouts, register lock waits and database phases are not bounded), the check states its assumptions and does not declare a configuration safe; a reliable bound is open (O-32) | O-31 | 7.1; implementation design 6.10 |

**Inconsistencies resolved:**

1. **Throttle request of an ended run**: the implementation design
   (9.5) treated every gate refusal of `/api-throttle/`, including
   `import_run_not_running`, as D14, which contradicted decision 81 and
   17.13. Corrected by decision 87 and an explicit decision table in
   9.5. 17.12 contradiction 8 and 17.13 consistency item 1 are
   annotated, not rewritten.
2. **Race at unblocking**: the active-administrator check and the event
   insert were not guaranteed to be atomic. Corrected by decision 88.

**Consistency checks:**

* D13 and D14 are unchanged in content; decision 87 only states the
  limit of D14 that 17.13 already implied.
* D21, D22 and D23 stay; decision 89 clarifies how decision 79 is
  guarded and does not weaken the boundary; decision 88 refines how
  decision 85 is executed.
* The lock order account scope → source → `ImportRun` (decision 61) is
  unchanged; the user row is locked only by the unblock, after the
  scope lock, and no transaction that writes `users` rows takes a scope
  lock.
* The earlier estimate of the heartbeat gap in the implementation
  design (about 130 s) was too low (it left out the pool and write
  timeouts and the backoff); the corrected conditional bound is 193 s.
* No contradiction with D1–D23 otherwise.

**Still open after this step:**

* O-32: a reliable upper bound for the heartbeat gap (user decision;
  options in the implementation design 6.10); *direction decided by
  D25 (17.15), parts open;*
* PostgreSQL evidence, none of it run yet, including the new tests for
  the sentinel (PG-H8, PG-H13), the start-up checks (PG-H14, PG-H15)
  and the atomic unblock (PG-A13 … PG-A17), besides the evidence listed
  in 17.13;
* the per-exception-type mapping (decision 72); confirmation by a unit
  test that the client's httpx timeout sets the write and pool timeouts
  to the read value;
* the approval of the implementation design as a whole;
* outside phase 3.5.3: LL2 account identities, the scope move
  procedure, outcome rows for deltas.

### 17.15 Twelfth step: bounded heartbeat gap (D25, 2026-12-22)

The owner approved the direction for O-32. This step records it and
the requirements that follow directly from it; the technical
elaboration (HTTP timeouts, lock holders, the inventory of database
phases, the recomputed gap and the tests) is in the implementation
design, section 6.11. Numbering continues from 91. Nothing is
implemented; no code, configuration, migration or test was changed,
and no test has been run.

| # | Approved decision | O-point | Processed in |
| --- | --- | --- | --- |
| 92 | The gap between two committed heartbeats of a running run is bounded by the combination of (1) a total deadline per HTTP attempt until the response headers have been received, (2) a bounded wait for the account-scope lock, and (3) bounded database phases, with heartbeats only at safe transaction boundaries; the maximum gap is recomputed from the bounds of these three parts, including the heartbeat commit itself and backoff delays within the same uninterrupted phase | O-32 | 7.1; implementation design 6.11.1–6.11.4 |
| 93 | The start-up check accepts a configuration only when the relevant bound demonstrably fits the stale threshold with the approved margin (threshold ≥ 2 × bound); a component without a configured bound makes it refuse instead of assuming a value; components that cannot be bounded are declared, not certified. Refines decision 91 | O-31, O-32 | implementation design 6.11.5 |
| 94 | A refused or timed-out lock always fails closed: no HTTP request is sent without a successfully committed request gate, and a lock timeout never causes an HTTP request or its retry | O-32 | implementation design 6.11.2 |

**Kept unchanged:** D13, D14, D21–D24; the request status semantics
(decisions 71, 72, 82: `transport_error` only without received headers,
possibly delivered unless non-delivery is proven, `unknown` only for
what cannot be classified); the retry rules (decisions 52, 53, 58, 73,
D6); the lock order account scope → source → ImportRun (decision 61);
the commit boundaries of the importer (one per page, one per lookup
phase B after decision 80, one per SATCAT batch, outcome and final run
status in one transaction); the meaning of run outcomes, checkpoints
and partially stored observations (decision 66).

**Separate open decisions arising from D25** (each with proposal and
alternatives in the implementation design 6.11.6):

* O-32a: mechanism of the header deadline (proposal: a watchdog that
  shuts the connection's socket down; to be proven);
* O-32b: value of the header deadline (proposal: the sum of the
  client's pool, connect, write and read timeouts, 190 s for LL2 with
  the current defaults);
* O-32c: confirmation that an expired deadline is classified like any
  transport error before headers (possibly delivered, counted, LL2
  retried as a network error, Space-Track not retried);
* O-32d: value and scope of the lock timeout (proposal: 10 s per lock
  acquisition, all register, recovery, unblock and importer
  transactions);
* O-32e: a lock timeout makes the run fail with `database_error`
  instead of waiting; **new failure cause**; alternative: retry only
  the gate transaction for the same request row;
* O-32f: a time budget per database transaction; **new failure cause**
  for a slow but healthy database; splitting existing transactions is
  not proposed and would be its own decision;
* O-32g: SATCAT storage batch size. *Correction (2026-12-22):* no
  batch size has been approved, and the design does not prescribe
  batching; neither the 1,000 rows per commit (O-19) nor the 100 rows
  per batch named earlier in the implementation design is a decision.
  O-19 and O-32g are one open question; findings and options are in
  the implementation design, section 10.7, and the proposed
  measurement plan in section 10.8 (17.16);
* O-32h: Python work that cannot be interrupted (decoding a large body,
  per-row validation): accept with a declared, monitored allowance, or
  refuse until it is bounded.

**Consistency checks:**

1. No HTTP request without a committed gate (§7.1 step 8) is restated
   by decision 94 and not weakened.
2. An expired header deadline uses the existing `transport_error` row
   of the classification; no new status and no new error category.
3. A lock or budget timeout uses the existing run category
   `database_error`; summaries distinguish the causes.
4. The new heartbeat points lie only after a commit or before any write
   of the importer's transaction; the transaction-id check (decision
   89) still guards them.
5. Decision 91 is refined, not replaced: the margin of factor 2 stays;
   the acceptance now requires every configurable component to be
   bounded.

**Still open after this step:** O-32a … O-32h; the PostgreSQL and HTTP
evidence for D25 (implementation design 6.11.7), none run; and the
open points listed in 17.14 other than O-32.

*Status (D28, 17.23):* O-32b, O-32d, O-32f (first operational value)
and O-32h are decided, O-32a and O-32e in part; O-32c (classification),
O-32f (definitive value) and O-32g stay open; new open point O-32i.
*Status 2026-12-27 (17.30):* decided since 2026-12-23 are O-32a (WB-14,
amended 2026-12-27), O-32c (WB-16) and O-32i (WB-13); the configuration
name of O-32b is `LL2_HTTP_DEADLINE_SECONDS` (WB-17). Of the O-32 points
O-32f (definitive value) and O-32g are still open.

### 17.16 Measurement plan for SATCAT storage and batching (O-19, O-32g; proposal, 2026-12-22)

**No decision.** This step records that a measurement plan has been
drawn up for the open question of SATCAT storage batching (O-19 =
O-32g). The plan is a **proposal** in the implementation design,
section 10.8. It was prepared by a read-only investigation of the
repository (HEAD `3444cce`): no measurement, test or benchmark was run,
no database was created or connected to, no API was called, and no
code, configuration or migration was changed. No decision number is
assigned; numbering stays at 94.

**What the plan covers** (all values and configurations in it are
proposals, none is approved):

* the existing storage route (`register_payload`,
  `get_or_create_record`, `_get_or_create_payload`,
  `register_failed_record`, run lock, heartbeat) and its transactions,
  separated into facts from the code, earlier approved decisions and
  assumptions that still have to be tested;
* a fully isolated, disposable PostgreSQL 16 environment (no
  development or production database, no external API, no
  credentials, nothing left behind), with the safety measure that the
  code under test is exported without `.env`, because the migration
  environment loads the project's `.env`;
* the 71,702-row sample of 16.11 as test data: it is available locally
  outside the repository (size equal to 16.11, checksum recorded in the
  implementation design); scenario data for mixed imports is derived
  from it by preparing the stored state, without changing the sample or
  the fingerprint and payload semantics;
* scenarios A (first import), B (unchanged repeat), C (mixed) and D
  (failure during storage, compared with decision 66 and §6.1 A);
* a comparison of four batch strategies (fixed size; time-based with a
  row cap; fixed size plus a hard transaction budget; one transaction);
* which parts of a storage transaction can be bounded at all; **no
  guaranteed heartbeat gap is calculated**;
* the role of savepoints and subtransaction ids: the per-backend cache
  of 64 subtransaction ids is described as a cache whose overflow can
  affect concurrent snapshots, **not** as a limit or an established
  problem; its effect is to be measured;
* the measurement protocol, decision criteria (whose thresholds the
  owner fixes before measuring) and the results needed before O-19 and
  O-32g can be closed.

**Unchanged:** every approved decision, in particular decision 66
(partial observations of a failed import are never a baseline), D9 and
D11 (baseline only through a `validated` outcome row in the same
transaction as the completed run), decisions 79, 89 and 91–94
(heartbeats at safe boundaries, bounded gap, start-up margin), and the
commit boundaries of the importer. The service still does not commit;
the caller owns transactions.

**Still open after this step:** O-19 and O-32g (no batch size and no
time limit chosen; they stay open until the measurements of the
implementation design 10.8.10 have been run and assessed by the owner);
O-32a … O-32f and O-32h; the open questions listed in the
implementation design 10.8.11.

### 17.17 Pre-investigations for the SATCAT measurement plan (O-19, O-32g; no decision, 2026-12-22)

**No decision.** Four technical questions of the measurement plan
(implementation design 10.8.11) were investigated read-only at HEAD
`44765a9` (code identical to `3444cce`); the findings are in the implementation design, section
10.8.12. No test, measurement, benchmark, database, container or API
action was carried out; no code, configuration, migration or the SATCAT
sample was changed. No decision number is assigned; numbering stays at
94.

| Question | What follows from the existing code and documents | Not proven | Needs explicit approval |
| --- | --- | --- | --- |
| Locks between storage and run creation | Record, payload and observation inserts take `FOR KEY SHARE` on the source row through their foreign keys; run creation and retry take `FOR UPDATE` on it (`_lock_source`). A storage transaction and a run-creation attempt of the same source therefore wait for each other; no deadlock cycle exists in the existing paths, because run creation refuses an active run before locking any run row, and no path takes `FOR UPDATE` on the source after the run lock. `fail-stale` skips a run whose storage transaction is open (`SKIP LOCKED`), also while it waits. The lock inventory of the implementation design (6.1–6.3) is completed with these existing locks | the PostgreSQL behaviour of foreign-key locks, of re-locking within one transaction and its subtransactions, and of lock queueing (proofs PG-L13 and PG-L14 proposed, not added to the test plan) | a lock timeout or `NOWAIT` for run creation and the resulting message (implementation design Q9); acceptance of PG-L13/PG-L14 |
| Changed records for the mixed scenario | the documentation says that records change and that `FILE` is the delta key, but not which fields change; only renaming is documented as a kind of change of object names (16.7). Lowering `FILE` in a prepared copy is a valid content difference for the storage code, but **no realistic change scenario can be established** from the repository; a realistic set needs a second genuine full response | which fields change, how often, and whether every change raises `FILE` (§6.1, [assumption]) | which modification is used for the changed class, and its labelling (Q6) |
| Savepoints and error isolation | the two service savepoints only resolve concurrent-insert races; approved row-level rejections happen before any write (§6.1 A.5, A.7); `register_payload` writes nothing before its validation errors, by code order only; database errors abort the whole transaction. A per-row savepoint is not required by any approved rule | that pre-write failures leave no write (not a documented service guarantee); the cost of extra subtransactions | the savepoint strategy (Q7); how a valid row that cannot be stored is handled, for example a NUL character or a non-finite number (Q8), which would otherwise mean changing the approved rejection categories |
| Measurement environment | the WSL2 development host can support correctness and logical results and indicative timings, not capacity conclusions; a phased approach is proposed, with capacity results only from a production-like environment | — | the phasing, and a description of the production environment, which is not documented (Q10) |

**Unchanged:** every approved decision, including §6.1 A (validation
before any write, rejection categories, outcome counts), decision 66,
D9, D11, decisions 59, 61 and 70 (run-lock mode, lock order, `fail-stale`
locks), decisions 79, 89 and 91–94, and the commit boundaries of the
importer. The additions to the lock inventory describe existing code;
they change no approved lock order. The service still does not commit.

**Still open after this step:** O-19 and O-32g (no batch size, time
limit or savepoint strategy chosen); the questions Q2 and Q5–Q10 of the
implementation design 10.8.11; O-32a … O-32f and O-32h.

### 17.18 Ordering of the remaining open points of phase 3.5.3 (no decision, 2026-12-22)

**No decision.** The open points of phase 3.5.3 were ordered read-only
(HEAD `6d41bef`) by the moment at which they can responsibly be
decided; the full ordering, with options, evidence, dependencies and a
proposed order, is in the implementation design, section 13.1. No
approved decision is changed; no value, strategy or mechanism is
chosen; no decision number is assigned (numbering stays at 94). The
"pilot" named below is a proposed term for phases 1 and 2 of the
implementation design 10.8.12.4 (isolated, disposable, WSL2; logical
results and indicative timings only); capacity conclusions need its
phase 3 in a production-like environment.

| Group | Points (primary entry in the implementation design 13.1) |
| --- | --- |
| A, before the pilot: safety conditions | A1 permission and conditions for an isolated pilot (Docker, image fetch, harness outside the repository, code export without `.env`, no credentials, verified teardown); A2 storage location and a disk-space stop rule (drive `C:` was 99 % full, about 9.7 GB free, on 2026-12-22) |
| A, before the pilot: basis and scope (provisional, labelled) | A3 pre-WP1 reference (only a technical reference measurement, code and database versions recorded beforehand, no permission for WP1) or wait for WP1 (which may start only after the separate explicit approvals of 17.3, blockers 2 and 3); A4 measurement-only SATCAT adapter spec and the fingerprint used (Q2, Q11); A5 scenarios, strategies and the *changed* modification of the mixed scenario (Q6); A6 when the decision thresholds are fixed (Q5); A7 phasing and status of WSL2 results (Q1) |
| B, after the pilot (capacity after phase 3) | B1 O-19 = O-32g batch strategy; B2 O-32f transaction budget; B3 O-32h and the start-up acceptance of the gap (decision 93); B4 O-32a/b/c header deadline (HTTP tests, parallel); B5 O-32d/e lock timeout including run creation (Q9); B6 savepoint strategy (Q7); B7 valid rows that cannot be stored (Q8); B8 existing storage service or a separate bulk path; B9 description of the production environment (Q10); B10 the PostgreSQL proofs and client tests listed in the implementation design, section 13 |
| C, real Space-Track data or external confirmation | C1 which SATCAT fields change and representative changed records (the one sample shows no change and is not evidence of one); C2 `FILE` and delta behaviour (V7, §6.1 C); C3 completeness and metadata stability (V7; the import already fails closed, D1); C4 future response size (V6); C5 throttling and retry counting (V12, V10; handled conservatively by D6 and decision 72); C6 frequency of rows that cannot be canonicalised |

**New open point:** the `satcat` fingerprint v1 ("the complete content",
section 4) is marked as a proposal and was never approved; it is now
recorded as question Q11 of the implementation design 10.8.11. Whether
provenance such as `FILE` belongs in it decides what a `FILE`-only
difference means; it stays open until enough real data exists.

**Clarifications made in the implementation design 13.1 (2026-12-22,
HEAD `13f8e36`; no decision):**

* *Approval boundaries.* A **pilot approval** covers only the concrete
  disposable environment, Docker and the image download, the storage
  location and disk-space check, a measurement harness outside the
  repository, a code export without `.env`, the check of database
  isolation, and teardown with its verification. The **implementation
  approval** is the separate approval of the implementation design and
  the separate permission to start WP1 and phase 3.5.3 (17.3, blockers
  2 and 3). A pilot approval never implies an implementation approval.
* *Synthetic versus real changes.* Synthetic changes in pilot data
  serve only to test storage and fingerprint behaviour; they are no
  evidence of how Space-Track records change. Real changes are those
  observed between successive genuine Space-Track responses. C1, C2 and
  Q11 stay open until enough real data exists.
* *Error semantics for the pilot* (working hypothesis): invalid rows
  are rejected before storage [approved, §6.1 A.3–A.7, decisions 64 and
  66]; a storage error of a valid row rolls back the whole storage
  transaction concerned, and partial storage within a failed batch is
  not accepted [proposal, **not approved**]. The handling of valid rows
  that cannot be stored (B7) is decided before the savepoint strategy
  (B6); the savepoint variants S0 and S1 remain measurement variants.
* *V2* is accepted under D4; its unconfirmed facts (cookie name,
  failed-login response, lockout policy, logout method) leave no design
  question open, because the approved design does not depend on them
  (section 8).

**No longer separate questions:** Q3 (merged into the savepoint
strategy, Q7), Q4 (answered from the code; only proofs remain), Q1
(investigated; remaining parts A7 and B9); O-1, O-7, O-25 and O-29 are
approved together with the implementation design; V2 is accepted under
D4 and no longer listed in group C; V4 is confirmed for `satcat`; the figures of 1,000 and 100 rows per
batch are withdrawn as values and are neither proposals nor decisions.

*Update (17.20, D26, decision 95, 2026-12-22):* the "pilot" of this section now means
the measurements on a disposable PostgreSQL test container on the
basis of the existing test infrastructure. They run only after the
SATCAT adapter and importer exist. The separate pilot environment of
17.19 is parked. In group A:

* A1 now concerns the conditions of the implementation design 10.8.14.3;
* A2 concerns the storage of the measurement database (preferably a
  size-limited `tmpfs`), no longer a choice between drives;
* under the chosen direction, A3 and A4 wait for WP1 and the real
  SATCAT adapter;
* a new point A8 concerns the schema route of the measurement database.

The primary entries are in the implementation design 13.1.

**Unchanged:** every approved decision D1–D25 and decisions 1–94; the
open status of O-19 = O-32g, O-32a … O-32f and O-32h; the separation of
WSL2 results from capacity conclusions; the absence of any guaranteed
heartbeat gap while the whole transaction and the Python work are not
demonstrably bounded.

**Still open after this step:** as listed in groups A, B and C; outside
phase 3.5.3: O-18, the scope move procedure, outcome rows for deltas,
D3, V3, V5, V9, V11, V13, the Space Fence analyst range and the design
of baseline comparisons.

### 17.19 Refined pilot proposal for the SATCAT storage measurements (no decision, 2026-12-22; parked, see 17.20)

> **Parked / not executed / replaced by the phased approach C/B
> (D26, decision 95, 17.20).** The pilot below (O2b: a separate WSL distribution on `E:`
> with its own Docker Engine; also O1, O2a and O3) is not set up and
> not executed within the current scope. It is not a next step to
> approve and not a preparation for phase 3.5.3. The 24 GB threshold,
> the stop conditions PS1–PS10 and the proofs P1–P8 no longer apply as
> conditions. This section is kept as the record of the investigation
> and of why the pilot was parked. The row categories R1–R3 stay valid.

**No decision; nothing run.** The pilot proposal is worked out in the
implementation design, section 10.8.13. It is based on a read-only
inventory at HEAD `13f8e36`; no container, WSL distribution, database
or connection was created, and no `.env` file or credential was read.
Nothing runs before the owner explicitly approves the pilot. A pilot
approval gives no permission for WP1 or phase 3.5.3 (17.3, blockers 2
and 3). No batch size, time limit, savepoint strategy or heartbeat
bound is chosen. No decision number is assigned (numbering stays at
94).

* *Storage location* [Existing]: the WSL2 disk of the development
  distribution and Docker Desktop's data disk are both on `C:`, which
  has 9.9 GB free. The earlier option of using "the WSL2 Linux file
  system" does not keep data off `C:`. `E:` is an HDD with 155.2 GB
  free.
* *Options* [Proposal, owner choice]:
  * O1: Docker Desktop, after freeing space on `C:`;
  * O2a: native PostgreSQL in a separate WSL distribution on `E:`;
  * **O2b**: Docker Engine in a separate WSL distribution on `E:`,
    investigated as the preferred option;
  * O3: moving Docker Desktop's disk, not recommended.

  O2b appears feasible on documentation and inventory. Its remaining
  technical points are verified in preparation; a failure becomes an
  open point, and O2a is not chosen automatically.
* *Isolation* [Proposal]: three separate layers.
  * *Network isolation of the measurement containers* is enforced by
    Docker and the kernel: the harness and PostgreSQL containers have
    no TCP network access, and they communicate only through a shared
    Unix socket.
  * *The WSL distribution and its Docker Engine*: downloads only in the
    separate preparation phase, and no intended outbound traffic during
    measurements. Full network isolation of the distribution is **not
    proven and not claimed**.
  * *Database identity* is checked as the first statement of every DDL
    and storage transaction.
  * *The process environment* is checked: explicit variables only, no
    `.env`, no Space-Track or LL2 variables.
* *Disk space* [Proposal: pilot safety threshold, **not approved**]:
  at least 24 GB free on the physical drive holding the pilot disk,
  checked before every measurement round; the pilot stops as soon as
  free space falls below it.
* *Teardown*: protected existing resources are checked separately from
  pilot resources.
  * *Protected resources*: the development database container, its
    volume, the networks and the images, compared by metadata and a
    read-only event log. Health-check activity of Docker Desktop is
    expected. Any other event or change means stop and investigate.
  * *Pilot resources*: labelled containers, volumes and networks, the
    whole pilot distribution, downloads and scratch files, all removed
    and verified.
  * *Development volume*: **protection** is ensured. The pilot never
    mounts it, the pilot engine cannot reach it, and the development
    container and Docker Desktop are not changed. Its **byte-identical
    integrity is deliberately not proven**: there is no connection to
    the development database, no `docker exec`, no mount and no hashing
    of live files. This is a safety limitation, not an integrity
    guarantee.
* *Rows that are not stored* [Analysis]:
  * R1: rows invalid under the external source schema, rejected before
    storage under approved rules (§6.1 A.3–A.7, decisions 64 and 66).
    They are not part of B7.
  * R2: rows valid under the source schema that the current storage
    implementation cannot process before its first database write (NUL
    character, non-finite number, non-string key). They are the core of
    B7 (Q8) and of C6.
  * R3: rows for which an error occurs during database storage
    (scenarios D1–D4). They inform the options of B7 and, after B7, the
    savepoint strategy B6 (Q7).
* *Numbering*: the pilot's stop conditions are named PS1–PS10, so that
  they are not confused with the heartbeat phases S1–S9 of the
  implementation design 6.11.3 or the savepoint strategies S0–S2.
* *Hardware*: `E:` is a SATA HDD. Phase 1 is logical verification.
  Phase 2 gives indicative timing on this hardware only. Absolute
  transaction times are not representative of an SSD or production
  environment. Definitive capacity conclusions need phase 3 in a
  production-like environment that is still to be determined.
* *Mandatory before the first measurement*: container isolation and
  separation from Docker Desktop must be proven (implementation design
  10.8.13.9). If they cannot be demonstrated convincingly, the pilot
  does not start (hard stop).
* *Scope of a future pilot approval* (implementation design 10.8.13.10;
  **not an approval**): O2b; at least 24 GB free on `E:`; preparing and
  verifying the isolation; phases 1 and 2; no change to the existing
  development environment; teardown and verification afterwards. The
  owner must give it explicitly later. It gives no permission for WP1
  or phase 3.5.3.

**Unchanged:** every approved decision D1–D25 and decisions 1–94; the
open status of O-19 = O-32g, O-32a … O-32f, O-32h and all other open
points of 17.18; the separation of WSL2 results from capacity
conclusions.

### 17.20 Thirteenth step: phased SATCAT test and measurement approach (D26, decision 95, 2026-12-22)

**Approved decision D26 (decision 95); nothing run.** On 2026-12-22 the owner chose
**option C**: a phased approach with the existing PostgreSQL test
infrastructure (option B) as basis. This step records that choice
formally as D26 (decision 95). The pilot of 17.19 (option A, O2b) is
parked. The choice rests on a read-only investigation of the test
infrastructure at HEAD `79b3ac9`. That investigation took no database,
container, test or API action and read no `.env` file. The technical
elaboration is in the implementation design, section 10.8.14.

What D26 is, and what it is not:

* It is a choice of test and measurement approach. It introduces no
  new technical choice, and it changes no approved architecture or
  governance decision.
* It is **no implementation approval** (17.3, blockers 2 and 3) and no
  measurement approval (item 7).
* *Numbering:* D26 is the next decision group after D25, and decision
  95 is the next chronological decision after decision 94. Both are
  recorded in the register of 17.1. No existing decision number
  changes.

**D26 (decision 95): Phased SATCAT test and measurement approach (option C, with
option B as basis).** The wording is identical to 17.1 and to the
implementation design 10.8.14.1.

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

**On item 8.** Parking the separate environment is not a decision
never to use one. It is not set up now because it answers no necessary additional
research question. The only question it answers that a disposable
test container does not is the commit and flush cost on a disk of
this development machine. 17.19 already declares that result not
representative.

**Safety** [the conditions are part of D26, item 4; their implementation
open]:

* *Current protection of the existing test helper:* the six checks on
  `TEST_DATABASE_URL` before any DDL, the blocked application engine,
  and one schema per test.
* *Additional conditions for SATCAT measurements*, because that
  protection is not automatically sufficient (it accepts a `*_test`
  database on the development server and does not cover Alembic):
  * no measurement on the development or production database;
  * never the development container or its volume;
  * an own disposable container per session, on a non-default loopback
    port;
  * own temporary storage, preferably `tmpfs` with an explicit size
    limit;
  * no external API and no credentials;
  * the database identity checked before DDL and storage, including
    proof that the server is not the development server;
  * no unguarded Alembic run through `alembic/env.py`;
  * an explicit schema route;
  * verified teardown.

  The isolation layers, the 24 GB threshold, PS1–PS10 and P1–P8 of
  17.19 are no longer conditions.

**Correctness and performance are separated.**

* *Correctness:* transactions, savepoints, rollback, locks,
  concurrency, `fail-stale`, immutable tables and triggers, error
  handling and status transitions are tested with the existing
  infrastructure. SATCAT-specific tests follow the importer.
* *Performance:* measured with the 71,702-row sample once the adapter
  and importer exist.
  * A `tmpfs` database delivers logical counts, relative differences,
    statement and savepoint counts, WAL bytes, Python memory and
    transactional correctness.
  * It does not deliver physical disk and flush costs, representative
    absolute commit performance or production capacity.

**Migrations.** The tests build the schema with `create_all()`, which
is not the full Alembic chain. `alembic/env.py` loads `.env` and uses
the development engine. Before any measurement, the measurement set-up
must determine:

* whether `create_all()` suffices;
* whether the migration chain is needed;
* how a migration runs safely on the disposable database;
* how the schema version is proven.

This is open point A8 of the implementation design 13.1. No solution
is chosen.

**Phased follow-up:**

1. Keep the test infrastructure for correctness.
2. Design and implement the necessary ingestion parts, each under its
   own explicit approval.
3. Build the SATCAT adapter and importer.
4. Prepare a safe, disposable measurement set-up.
5. Run the technical and relative performance measurements with the
   real sample.
6. Assess the results; only then treat O-19, O-32g, O-32f and the
   related choices.
7. Only if necessary, prepare a production-like capacity measurement.

This section grants no permission for step 2 or any later step (D26
item 7).

**Unchanged:** every approved decision D1–D25 and decisions 1–94. D26
adds a decision and changes none of them. Still open: the points listed
under the decision boundaries above. No transaction budget or heartbeat
guarantee is derived from D26.

Which of these decisions become meaningful when:

* *Only after implementation and measurements:* O-19 = O-32g, the
  definitive value of the budget, O-32h, Q7, Q8 and the bulk path.
* *To be worked out independently:* O-32a/b/c, O-32d/e, the budget
  mechanism and its first operational value (before WP6; refined by
  17.21), the decision thresholds, the measurement conditions, the
  schema route and the production description (only for step 7).

### 17.21 WP1 scope, decision route for the transaction budget and status corrections (no decision, 2026-12-22)

**No decision; nothing run.** This documentation round follows a
read-only analysis of the open points of phase 3.5.3. It approves
nothing and does not start WP1 or any other work package. WP1 still
needs the approval of the implementation design and the separate,
explicit permission to start it (17.3, blockers 2 and 3). No decision
number is assigned. D26 (decision 95) and its eight items are
unchanged.

**WP1 made unambiguous** (implementation design 1.1, which takes
precedence over the earlier wording of its sections 1, 13 and 14):

* *Changes:*
  * `FOR NO KEY UPDATE` for the run lock (D16, decision 59);
  * the database clock for the run lifecycle timestamps and the stale
    cutoff (decisions 69, 78);
  * the central stale threshold, with `--stale-after-minutes` removed
    (decision 67);
  * `commit_heartbeat` with the XID sentinel (decisions 79, 89),
    provided and proven but not yet called by an importer;
  * the rewrite of the existing tests that relied on an injected
    application clock;
  * added by 17.22: the removal of the `retrieved_at < run.started_at`
    validation in `register_payload` (D27, decision 96).

  No schema change, no timeout and no start-up check.
* *Not in WP1:*
  * the missing-heartbeat predicate (decision 68) and the restructured
    `fail-stale`: WP5;
  * lock timeouts and the transaction budget: WP4–WP6;
  * the start-up checks of decisions 90, 91 and 93: WP6;
  * the importer calls of `commit_heartbeat` together with the
    restructured lookup batch (decision 80): WP6. Wiring the sentinel
    in earlier would turn the existing heartbeat commit inside a
    lookup batch into a run failure.
* *Acceptance tests of WP1* (as completed by 17.22):
  * direct proofs: PG-L15 with negative control PG-L15n, PG-L2,
    PG-H12, PG-K1, PG-K5, PG-K6, PG-K7, LL2-I11, CLI-1, CLI-2, PG-H7,
    PG-H8 and PG-H13;
  * regression: the complete existing backend suite, with only the
    assertion rewrites and the one intended change (the removed
    `retrieved_at` validation) listed in the implementation design 6.7.
* *Tests that need later functionality move to that work package:*
  * PG-L1 and PG-L1n need a request row: WP3;
  * PG-K2, PG-K3 and the register tests: WP4;
  * PG-K4 and the recovery tests: WP5;
  * PG-H1–H6, PG-H9–H11, PG-H14, PG-H15 and the header-deadline tests:
    WP6;
  * the SATCAT variants: WP8.

  O-10 therefore stays open after WP1.
* *Completion* (sharpened by 17.22; implementation design 1.1 is
  leading): WP1 is complete when the following hold:
  1. only these changes are made;
  2. all direct proofs and the regression suite have run and passed;
  3. zero PostgreSQL tests are skipped, and the counts of passed,
     failed and skipped tests are reported;
  4. no expected business result changes beyond the removed
     `retrieved_at` validation;
  5. the owner accepts WP1 explicitly.

  Accepting WP1 is no permission for WP2.

**Decision route for `W` (O-32f)** (implementation design 6.11.5 and
13.1.2 B2):

* Decision 93 stays as approved: without a configured `W` the start-up
  check refuses.
* *(a) First operational value.* The mechanism and a first value of
  `W` are decided explicitly by the owner before WP6, the work package
  in which the start-up check becomes active.
  * This value is labelled "initial operational value, not empirically
    supported".
  * It is chosen within the admissible maximum of the implementation
    design 6.11.4, computed for the actual settings.
  * Its minimum basis: the decided `D_h` and `L`; `L ≤ W`; and a
    written statement of what a too small value (runs fail closed) and
    a too large one (bounded by the margin rule) mean.
  * It does not wait for phase 3 or for the SATCAT measurements.
  * It is re-assessed when `D_h`, `L` or the stale threshold change,
    when the budget tests show a relevant overshoot, or when
    `transaction_budget_exceeded` occurs in operation.
* *(b) Definitive value.* It is decided after the measurements of D26
  and replaces (a) by a new explicit decision. Phase 3 is needed only
  if D26 item 5 applies; otherwise the owner states explicitly that
  another environment is representative.
* "No hard bound" would make the start-up check refuse permanently and
  would therefore require an explicit change of decision 93.
* WP1 needs no `W`.
* No numeric value is chosen here.

**Still the owner's decision** (not settled in this round):

* the mechanism and first value of `W`;
* whether O-32d/e (lock timeout) gets a first operational value before
  WP4 that does not depend on the measurement contention variants;
* whether a first O-32h choice is made for LL2 before WP6.

Without these choices WP4 and WP6 cannot go live under decision 93.
WP1 is not affected.

*Status (D28, 17.23):* all three are decided: `W` = 150 s as initial
operational value (decision 103; the technique stays open, O-41); the
lock timeout of 10 s per acquisition, independent of the measurement
contention variants (decision 97); O-32h accepted as a monitored risk
(decision 106). The importer lock timeout is a separate setting
(decision 101), name and value open.

**Status corrections caused by D26** (implementation design 10.8.11
and 13.1):

* A3, the code basis of the measurements, is resolved: the code after
  WP8.
* Q2, a measurement-only adapter spec before WP8, is superseded: the
  real adapter is used.
* Q1, the measuring machine and phasing, is resolved in part: what
  remains is what "production-like" means (Q10) and any explicit
  representativeness statement (A7).
* Q11 (the `satcat` fingerprint v1) stays open separately.

**Unchanged:** every approved decision D1–D26 and decisions 1–95. Still
open: O-19 = O-32g; O-32a … O-32h (O-32f in two parts); Q5–Q11; the
PostgreSQL proofs; group C. No batch size, budget value or heartbeat
guarantee is introduced.

### 17.22 Final documentation correction of WP1 and the `retrieved_at` validation (D27, decision 96, 2026-12-22)

**Nothing run; no implementation approval.** This round processes the
findings B1–B7 of the independent WP1 final review in the
implementation design. It approves neither the implementation design
nor WP1, and WP1 is not started (17.3, blockers 2 and 3). D26
(decision 95) and every earlier decision stay unchanged.

**Owner decision on B1: D27 (decision 96)** [Approved, 2026-12-22].
First recorded in this section without a decision number, then
formalised on the same day as decision group D27 with chronological
decision number 96 and added to the register of 17.1. Its content did
not change. D27 is the next decision group after D26, and decision 96
the next chronological decision after decision 95. Decision text
(identical in implementation design 6.7):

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

Notes: `retrieved_at` remains the "service clock" of section 4. PG-K7
is the rewrite of the existing test that expected the refusal. D27 is
consistent with decision 69: no decision combines the application
clock with the database clock.

**Other corrections** (implementation design; no decision):

* *B2, direct proof of the lock mode (W1):* new PostgreSQL test PG-L15
  with negative control PG-L15n in WP1 (implementation design 6.6 and
  1.1). Session A holds the run lock of `_lock_import_run`; session B
  gets `FOR KEY SHARE` on the same `import_runs` row (must succeed) and
  is refused `FOR SHARE` (55P03 under `lock_timeout`); with A holding
  raw `FOR UPDATE`, B's `FOR KEY SHARE` must fail with 55P03. It uses
  only the existing table and fixtures and takes the foreign-key lock
  mode with raw SQL, so it needs no request row and no scope table.
  O-10 stays open until PG-L1/PG-L1n (WP3) prove the real
  foreign-key path.
* *B3, skipped tests:* WP1 is accepted only if every proof has run and
  passed, zero PostgreSQL tests are skipped and the counts of passed,
  failed and skipped tests are reported; a test that has not run is
  no evidence.
* *B4, transition to WP6:* `commit_heartbeat` is introduced and tested
  on its own in WP1; the heartbeat hooks and the calls from the LL2
  importer follow in WP6; until then the existing `on_wait` commit
  stays unchanged; the lookup-batch problem is solved only by the
  restructuring of decision 80 in WP6 (implementation design 6.8 and
  section 1).
* *B5:* the code fragment of `commit_heartbeat` takes `registry` as an
  explicit optional parameter.
* *B6:* in WP1 the re-check of `fail-stale` after its run locks and
  `_mark_failed` use the database clock; the fallback
  `coalesce(heartbeat_at, started_at)` stays until WP5 (decision 68).
* *B7:* removing that fallback is part of WP5 (implementation design
  6.5, 1.1).

**Unchanged:** every approved decision D1–D26 and decisions 1–95; the
open points of 17.21. New: D27 (decision 96). No numeric value is
chosen.

### 17.23 Fourteenth step: request governance and WP4 boundaries (D28, decisions 97–111, 2026-12-22)

**Documentation only; no implementation approval for WP4.** After two
read-only design reviews of WP4 (the request register and gate of the
implementation design), the owner decided the points below. According
to the owner, WP1, WP2 and WP3 have been implemented and accepted; WP4
has not started. Nothing was run and no code, test, configuration,
migration, database, container or API was touched for this step. D28 is
the next decision group after D27; numbering continues from 96. No
earlier decision changes.

| # | Approved decision | O-point | Processed in (implementation design) |
| --- | --- | --- | --- |
| 97 | **Request-governance lock timeout.** One setting `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`, default 10 s, configurable. It limits **each lock acquisition** (PostgreSQL `lock_timeout`), not the duration of a whole transaction. It applies to the request-governance transactions of WP4 (registration and gate), WP5 (recovery and backstop) and WP7 (unblock). Fail closed: no HTTP request when registration or the gate is not reliably confirmed. No automatic gate retry after a lock timeout. A lock timeout raises the dedicated `RequestRegisterLockTimeout`; the importer handles it explicitly (WP6). Q9 (lock timeout of `ImportRun` creation) is not covered *Extended by D33, decision 134 (2026-12-23):* the WP6 completion-guard transaction is added to the transactions that use `L`. | O-32d; O-32e in part | 5.1, 5.2.1, 5.3, 6.11.2, 7.1, 8.3, 13 |
| 98 | **`DEFER` and re-evaluation.** `DEFER(until)` is no error and no automatic retry: the gate returns `DEFER(until)`, the caller waits until that time, the same `planned` request may then pass the gate again, and the gate re-evaluates the current state. No new request registration is created for it. Automatic retries after database errors, lock timeouts or other failures are not allowed | — (§6.6) | 5.2.1, 5.3 |
| 99 | **Own run.** The gate checks that the request's `ImportRun` is still `running`; `plan` does not. When the run is no longer `running`, the gate permits no HTTP; the reason stays `import_run_not_running` (decision 74) | O-24, O-28 | 5.2, 5.2.1, 5.3 |
| 100 | **Finish failures.** No automatic second attempt to finish a request. A finish failure makes the outcome uncertain (a failed commit does not prove that the change was not stored); a row left in `sending` is recovered by the backstop designed for WP5 | — | 5.2, 5.2.1 |
| 101 | **Importer lock timeout.** The lock timeout of the importer's own transactions is separate from the request-governance lock timeout: its own, independently configurable setting, not derived from `INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`. Name and value are **not** decided; no default is assumed *Exception by D33, decision 134 (2026-12-23):* the completion guard uses `L`, not the importer lock timeout; decision 101 keeps applying to every ordinary importer transaction (O-40). *Extended exception by D34, decision 142 (2026-12-23):* the failure transition of the terminal transition guard also uses `L`. | O-32d, O-32e (importer part) | 6.11.2, 13 (O-40) |
| 102 | **HTTP deadline.** The total HTTP deadline is 190 s, including the watchdog; the watchdog guards the total runtime of the HTTP call | O-32b | 6.11.1, 6.11.4, 13 |
| 103 | **Transaction budget.** Initial `W` = 150 s. Derivation by the owner: `T` = 1,800 s, `D_h` = 190 s, `r` = 60 s, `4W + D_h + r ≤ T/2` gives 162.5 s, so 162 s in whole seconds; 150 s stays below it with 12.5 s extra margin. 150 s is an initial operational bound, not an empirically proven optimum; WP6 may evaluate it after measurements and propose a change; the value is never changed silently | O-32f (a) | 6.11.3, 6.11.4, 6.11.5, 13 |
| 104 | **Connect timeout** 10 s; it bounds only the establishment of the connection | recorded by the owner as O-32a (see below) | 6.11, 13 |
| 105 | **Read timeout** 30 s; the total HTTP deadline of 190 s including the watchdog stays leading | recorded by the owner as O-32c (see below) | 6.11, 13 |
| 106 | **Heartbeat gaps** are accepted as a monitored operational risk: a missing heartbeat is stale; the HTTP watchdog bounds the HTTP call at 190 s; a process crash or a long database blockage can temporarily leave an unresolved `sending` registration; WP5 recovers it through the backstop. No guarantee is claimed that heartbeat gaps cannot occur | O-32h | 6.11.4, 6.11.5, 13 |
| 107 | **BL-2, transaction budget in WP6.** The budget mechanism and PG-G9 are not part of WP4 but of WP6; `W` is fixed before WP6 (by decision 103) | O-32f | 1, 1.1, 6.11.3, 6.11.7, 14 |
| 108 | **BL-3, stale-run predicate.** WP4 introduces a shared, pure SQLAlchemy predicate helper used by the gate; the existing `fail-stale` is not changed in WP4; WP5 reuses or refactors that logic and adds recovery and its serialisation; PG-K2 and PG-K3 belong to WP5; no production caller of the new gate before WP5 has been completed and accepted *Status D33, decision 130 (2026-12-23):* WP5 is implemented, tested and formally accepted, so the precondition is met; this decision is unchanged and WP6a is the first work package that may add a production caller. | O-1, O-2, O-4 (placement only) | 1, 1.1, 5.1, 6.5 |
| 109 | **BL-4, request policy.** WP4 defines a generic `RequestPolicy` contract with the generic hooks `class_slot`, `schedule_allows` and `extra_refusal`; the LL2 policy is the concrete implementation of WP4; WP4 contains no concrete Space-Track policy and no Space-Track authentication logic; WP7 handles authentication; WP8 the concrete Space-Track policy, quotas, schedules and slots | — | 1, 1.1, 5.1, 5.3, 14 |
| 110 | **BL-5, failure semantics.** Fail closed: an uncertain registration or gate commit means no HTTP; no automatic second finish attempt; a `DEFER` re-evaluation is allowed and is no failure retry; a `RequestRegisterUnavailable` leads to a safe stop, with no further actions while registration is not reliable; a genuine invariant violation is distinguished from an expected interruption. A rollback does not by itself make the SQLAlchemy session unusable; the safe stop does not depend on it | — | 5.2, 5.2.1 |
| 111 | **BL-6, window logic.** `count ≥ N` means `DEFER`; the window bound is strict (`sending_started_at > now − window`); the next permitted time is `t_(c−N+1) + window`, and at exactly that time the gate may return `ALLOW`; with several windows the maximum `until` applies; account-wide windows and non-counting request classes belong to a scope-wide `ScopeRequestPolicy`, not to a source policy; the order of gate checks is (1) own request status, (2) `ImportRun` status, (3) unresolved requests, (4) hard refusals, (5) account windows and any `DEFER` | — (D12; §7.1) | 5.1, 5.3; 7.1 annotation above |

**Points recorded, not resolved** (each is listed in section 13 of the
implementation design; none is decided by this step):

* *Labels.* In the implementation design O-32a is the mechanism of the
  header deadline and O-32c the classification of an expired deadline.
  The owner used O-32a for the connect timeout (decision 104) and O-32c
  for the read timeout (decision 105). The decisions are recorded by
  content. A watchdog is part of the deadline (decision 102); its
  concrete technique stays a proposal to be proven (HT-1, HT-2, HT-4).
  The classification of an expired deadline is not decided.
  *Resolved (2026-12-23; 17.30):* the technique by WB-14 (amended
  2026-12-27), the classification by WB-16.
* *O-32i, scope of the watchdog.* Decisions 102 and 106 speak of the
  total runtime of the HTTP call; the implementation design (6.11.1,
  HT-3) and decision 92 bound the time until the response headers and
  leave the body to the read timeout and progress heartbeats. Open.
  *Resolved (2026-12-23, WB-13; 17.30):* for LL2 the whole call.
* *O-39, read timeout.* The existing LL2 default is 60 s and the pool
  and write timeouts follow the read timeout in the existing client.
  Whether decision 105 changes the LL2 default (a behaviour change),
  applies to the Space-Track client and changes the pool and write
  timeouts is open. *Resolved (2026-12-23, WB-7; 17.30):* for LL2 read,
  write and pool 30 s; Space-Track is outside WP6.
* *The symbol `r`.* In the implementation design 6.11.4 `r` is the read
  timeout; the owner's derivation of `W` uses `r` = 60 s as a margin.
  With the decided read timeout of 30 s the admissible maximum would be
  170 s; `W` = 150 s satisfies both readings (computation in 6.11.4).
* *O-36* (order within gate step 4), *O-37* (zero-row gate update and
  zero-row finalisation), *O-38* (exception class for parameter,
  allowlist and redaction failures), *O-40* (importer lock-timeout name
  and value), *O-41* (technique of the transaction budget). *Resolved
  (2026-12-23; 17.30):* O-40 by WB-5 and WB-6, O-41 by WB-1 … WB-4; both
  built in WP6b.2.
* Q9 (lock timeout of run creation) stays open, as before. *Resolved
  (2026-12-23, WB-5, WB-6; 17.30).*

**Consistency checks:**

1. Decision 94 (no HTTP without a committed gate) is restated by
   decisions 97, 99 and 110 and not weakened.
2. Decision 98 does not contradict "no automatic gate retry" of decision
   97: a gate call after `DEFER` follows a regular gate outcome (§6.6),
   not a failure.
3. Decision 93 stays fail-closed: `W`, `L` and `D_h` now have values;
   the start-up check becomes active in WP6.
4. Decision 111 keeps D12: account-wide limits are shared by all sources
   of a scope; the scope table keeps no window values (implementation
   design 3.2).
5. Decisions 108 and 109 change no approved semantics; they place work
   in work packages. The guarantees that need the restructured
   `fail-stale` exist only after WP5 (implementation design 6.5).

**Unchanged:** every approved decision D1–D27 and decisions 1–96; O-19
= O-32g, O-32f (b), Q7, Q8, Q9 and group C stay open.

*Status note (2026-12-22, 17.24):* O-36, O-37 and O-38 above are
decided by D29 (decisions 112–114); the decided connect and read
timeouts are coded O-32j and O-32k. The other points above stay open.

### 17.24 Fifteenth step: hook order, zero-row updates, error classes and WP4 test specifications (D29, decisions 112–116, 2026-12-22)

**Documentation and test specification only; no implementation approval
for WP4.** After a further read-only design review of WP4 the owner
decided the points below and approved the documentation corrections of
that review. Nothing was run and no code, test, configuration,
migration, database, container or API was touched. D29 follows D28;
numbering continues from 111. No earlier decision changes.

| # | Approved decision | O-point | Processed in (implementation design) |
| --- | --- | --- | --- |
| 112 | **Hard refusals and hook contract.** Order within the gate: (a) `extra_refusal`, (b) `schedule_allows`, (c) `class_slot`, then the account-wide windows; the first applicable refusal decides. Each hook delivers a structured result with at least `outcome` (`allowed` or `refused`), a stable `reason` and an `error_category`. The register runs the hooks; they only read and make no database change; the pure decision function receives their results as data and performs no database action. Categories: authentication block `authentication`; schedule or slot refusal `rate_limit`; configuration problem `configuration` (all existing request and run categories) | O-36 | 5.1.1, 5.3, 10.1, 12.2.1 |
| 113 | **Zero-row updates.** After an update that changes no row the current status is re-read. A proven recovery (`not_sent` or `unknown` with `interrupted`) is an expected interruption; an impossible state is an invariant violation, raised as `RequestRegisterInvariantError`, a subclass of `RequestRegisterUnavailable`. An uncertain commit stays `RequestRegisterUnavailable` and is never treated as a successful gate. A finish that recovery has demonstrably overtaken logs a warning and returns normally; no second finish attempt | O-37 | 5.2, 5.2.1 (rule 7), 12.2.2 |
| 114 | **Parameter and configuration errors.** `RequestParameterError` as common base with `RequestParameterNotAllowed`, `RequestParameterInvalid` and `SensitiveRequestParameter`; none is a subclass of `ServiceValidationError`. A parameter error ends the run with `internal_error` and is never counted as a record failure. Credential-like data never appears in error messages or logs; only safe field paths are named. `RequestRegisterConfigurationError`, category `configuration`, for a missing policy or an unknown account scope | O-38 | 5.1.2, 5.2.1, 5.5, 12.2.2 |
| 115 | **Safe stop.** After `RequestRegisterUnavailable` the register is treated as unreliable and is not used again. An ordinary, known rollback does not by itself make a session unusable | — | 5.2.1 (rules 5, 6) |
| 116 | **`ScopeRequestPolicy` registry.** An explicit in-code registry with one policy definition per account scope; a missing policy or an unknown scope fails closed with `RequestRegisterConfigurationError` | — | 5.1, 5.1.1, 5.3 |

**Documentation corrections made with this step** (no new decision):

* the lock timeout is set with `SELECT set_config('lock_timeout',
  :lock_timeout_ms, true)`; `SET LOCAL lock_timeout = :param` is not
  usable with server-side parameter binding (psycopg 3). Unit seconds,
  strictly positive integer, read with the existing positive-integer
  parser; default 10 s (decision 97); the separate importer lock timeout
  (decision 101, O-40) is unchanged;
* WP8 depends on WP5 (consequence of decision 108) and, with the present
  placement of the generic budget, deadline, start-up and heartbeat
  parts in WP6, also on WP6; whether those parts move is open (O-42);
* the Space-Track account windows belong to the `ScopeRequestPolicy` of
  the `spacetrack` scope, not to `SpaceTrackRequestPolicy`
  (implementation design 10.1); the hooks and their result are specified
  in one place (implementation design 5.1.1);
* window configuration requires `N ≥ 1` and `w > 0`; the `DEFER` wait is
  `until − now` from the database clock, never from the application
  clock; strict bound and `until = t_(c−N+1) + w` unchanged; the step
  and check numbering of the gate sketch is aligned;
* parameter failures are programming errors of the caller (one wording
  in implementation design 5.5 and 5.2.1);
* the read timeout of 30 s is written as conditional on O-39 in the
  change list of the LL2 client;
* the decided connect timeout is coded **O-32j** (decision 104) and the
  decided read timeout **O-32k** (decision 105); O-32a and O-32c keep
  their meaning (deadline mechanism, classification); no decision is
  renumbered.

**Test specifications** (implementation design 1.1, 6.6, 6.11.7, 12.2.1,
12.2.2; none written or run): PG-L4 revised (real register finish,
real foreign-key path, proof that the update locks the row, negative
control PG-L4n with `FOR UPDATE`); PG-L3n kept in WP4; the former L6n
merged into PG-L5 and PG-G2; the former L7n a precondition of PG-L7;
PG-L9r optional; PG-U7 and PG-U8 in WP4; PG-G1, PG-G3 and PG-G4 split
into WP4 (register), WP5 (backstop) and WP6 (transport and run
classification) parts; new WP4 tests RG-1 … RG-13 and unit tests D-1 …
D-12 of the decision function.

**Points recorded, not resolved:**

* *O-43*: the run category of `RequestRegisterInvariantError`. Through
  the existing mapping of the LL2 register error (implementation design
  9.6) it is `database_error` with its own summary; whether a defect gets
  `internal_error` is decided with WP6;
* the base class `Exception` of the parameter errors and the
  `RequestRegisterConfigurationError` outside the
  `RequestRegisterUnavailable` hierarchy are Proposals of the
  implementation design (5.1.2);
* how a finalisation records its summary when the redaction itself
  fails is not decided; the summary is never written unredacted.

**Still open** (not decided by this step): O-32i (watchdog until headers
or whole call), the classification of an expired HTTP deadline (O-32c),
O-39 (applicability of the read timeout of 30 s), O-40 (importer lock
timeout), O-41 (budget technique), the reading of `r` (implementation
design 6.11.4), O-42 (generic WP6 parts and WP8), O-43, O-19 = O-32g,
O-32f (b), Q7, Q8, Q9 and group C.

**Unchanged:** every approved decision D1–D28 and decisions 1–111.

*Status note (2026-12-22, 17.25):* the three points recorded above as
"not resolved" are decided by D30: O-43 (`internal_error`, decision
117), the base class `Exception` of the parameter errors (decision 118)
and the position of `RequestRegisterConfigurationError` outside the
`RequestRegisterUnavailable` hierarchy (decision 119); the summary after
a failed redaction is the fixed text `error_summary_redaction_failed`
(decision 120). Decisions 112–116 are unchanged.

### 17.25 Sixteenth step: register error hierarchy, run category of the invariant error and redaction fallback (D30, decisions 117–120, 2026-12-22)

**Documentation and test specification only; closes the WP4 design
phase; no implementation approval for WP4.** WP4 is a design only and
has not started. Nothing was run and no code, test, configuration,
migration, database, container or API was touched. D30 follows D29;
numbering continues from 116. No earlier decision changes; decisions
112–116 stay as recorded in 17.24.

| # | Approved decision | O-point | Processed in (implementation design) |
| --- | --- | --- | --- |
| 117 | **Run category of the invariant error.** `RequestRegisterInvariantError` gets the run category `internal_error`: it signals an invalid programmatic status transition, not an ordinary database error. The class stays a subclass of `RequestRegisterUnavailable`, so the fail-closed behaviour (safe stop) is kept. WP6 classifies this subclass explicitly **before** the general mapping of `RequestRegisterUnavailable` (`database_error`). Run classification and register safety are two separate aspects | O-43 | 5.1.2, 5.2.1, 6.11.2, 9.4, 9.6, 12.2.2 (RG-9, IC-1), 13 |
| 118 | **Base class of the parameter errors.** `RequestParameterError` derives from `Exception`, not from `ValueError`, because the existing importer has broad `except ValueError` blocks that could otherwise treat a parameter error as a record failure. Subclasses stay `RequestParameterNotAllowed`, `RequestParameterInvalid`, `SensitiveRequestParameter`; none derives from `ServiceValidationError`. RG-12 checks this explicitly | — (D29 proposal) | 5.1.2, 12.2.2 (RG-12, IC-4), 13 |
| 119 | **Configuration error outside the unavailable hierarchy.** `RequestRegisterConfigurationError` is not a `RequestRegisterUnavailable`: a missing policy or an unknown account scope is a configuration error without a failed database operation. Fail closed; run category `configuration`. Distinguished: (1) a policy hook that deliberately returns `configuration` is an ordinary gate refusal, the request ends as `not_sent`; (2) a missing policy or an unknown account scope raises `RequestRegisterConfigurationError` and is no ordinary gate refusal. Neither can lead to HTTP | — (D29 proposal) | 5.1.1, 5.1.2, 5.2.1, 9.6, 12.2.2 (RG-7, RG-15, IC-3), 13 |
| 120 | **Failed redaction.** If the redaction of an error summary fails, the original error text is never stored or logged. Only the fixed, safe fallback `error_summary_redaction_failed` is used: no exception message, no exception arguments, no field values, no traceback, no alternative attempt to store the original text. The error record is completed only if that is possible without exposing sensitive data; otherwise the write failure follows the ordinary rules (register: `RequestRegisterUnavailable`, no second attempt, recovery in WP5; run: stays `running` until `fail-stale`) | — | 5.1.2, 5.5, 12.2.2 (RG-14), 13 |

**Tests** (implementation design 1.1, 12.2.2; none written or run):
RG-7 additionally asserts that the configuration error is not a
`RequestRegisterUnavailable`; RG-9 that the invariant error is one;
RG-12 explicitly that no parameter error is a `ValueError` or a
`ServiceValidationError`; new RG-14 (redaction fallback) and RG-15
(hook `configuration` refusal versus missing policy) in WP4; new IC-1 …
IC-4 (importer run classification of the register errors, including
`internal_error` for the invariant error before the general mapping) in
WP6, because they need the LL2 integration.

**Still open** (not decided by this step): O-32i, the classification of
an expired HTTP deadline (O-32c), O-39, O-40, O-41, the reading of `r`
(implementation design 6.11.4), O-42, O-19 = O-32g, O-32f (b), Q7, Q8,
Q9 and group C.

**Unchanged:** every approved decision D1–D29 and decisions 1–116.

### 17.26 Seventeenth step: retry validation in the register and protection against concurrent retries (D31, decisions 121, 121a, 121b, 2026-12-22)

**Documentation and test specification only; no implementation
approval.** WP4 was implemented beforehand in the working tree with
separate permission (not committed). That implementation left the retry
rules to the database insert guard only, which departs from decision 83
("the register validates this table before it inserts"). D31 closes the
gap. Nothing was run for this step and no code, test, configuration,
migration, database, container or API was touched. Numbering continues
from 120; 121a and 121b are the two parts of the concurrency approach as
approved. No earlier decision changes; decisions 112–116 (17.24) and
117–120 (17.25) stay as recorded.

| # | Approved decision | O-point | Processed in (implementation design) |
| --- | --- | --- | --- |
| 121 | **Retry rules and error class.** `RequestRegister.plan` validates six rules before the insert: R1 the previous attempt belongs to the same external data source; R2 it is final; R3 `retry_of_request_id` and `retry_reason` are both present or both absent and the reason is in the allowed list; R4 without the reason `administrator` the previous attempt belongs to the same `ImportRun`; R5 the reason matches the previous attempt (`network_error` after `transport_error` or a proven incompletely read body, `http_5xx` after an HTTP 5xx response, `after_rate_limit_wait` after HTTP 429, `administrator` after any final status per the existing rules); R6 at most one direct follow-up. Every violation raises the existing `RequestParameterInvalid`; no new error class. These are input validation errors, not gate refusals and not database availability errors. The run classification stays as in D30: WP6 classifies parameter errors as `internal_error` without increasing `records_failed` | O-44 | 3.4, 5.1.2, 5.4.1, 12.2.3, 13 |
| 121a | **R6 protection against concurrent retries.** Order: (1) R3 and the other purely local parameter checks before the transaction; (2) start the transaction and set the transaction-local lock timeout; (3) read the previous request without a lock and check R1, R2, R4, R5; (4) lock the previous request row with `FOR NO KEY UPDATE`; (5) after the lock, check again whether a direct follow-up exists; (6) only if none exists, insert the new request; (7) commit. The first read, the lock and the R6 check are in the same transaction, and the R6 check comes after the lock, so under READ COMMITTED a transaction B that waited sees the follow-up committed by A; if A rolls back, B's retry succeeds. The existing unique constraint stays the database backstop; no new constraint, no migration | O-44 | 5.2, 5.4.1, 6.1, 6.2, 6.6 (PG-L16 … PG-L19) |
| 121b | **Handling of the unique constraint.** A 23505 on `uq_external_api_requests_retry_of` becomes `RequestRegisterInvariantError`, not `RequestParameterInvalid`: with the lock protocol it cannot occur, so it points to a writer that bypasses the register protocol or to an invariant problem, and is not hidden as an input error. Other database errors, including an unexpected 23503 or 23514, stay fail closed and are not translated into parameter errors | O-44 | 5.1.2, 5.4.1, 6.6 (PG-L18), 12.2.3 (RT-10, RT-11) |

**Tests** (implementation design 1.1, 6.6, 12.2.3; none written or run):
RT-1 … RT-12 (each rule separately, incomplete pair, every valid
reason/status combination, a second follow-up, order and transaction
boundaries with the rendered `FOR NO KEY UPDATE`, no lock or setting
leak, a real database error and a validation/guard drift that must not
become `RequestParameterInvalid`, no HTTP); PG-L16 (B waits on the lock
and gets `RequestParameterInvalid` after A commits), PG-L16r (B succeeds
after A rolls back), PG-L16t (lock timeout), PG-L17 (different previous
requests do not wait), PG-L18 (bypassing writer → invariant error),
PG-L19 (the lock blocks neither importer FK inserts nor the run lock).

**Still open** (not decided by this step): O-32i, the classification of
an expired HTTP deadline (O-32c), O-39, O-40, O-41, the reading of `r`
(implementation design 6.11.4), O-42, O-19 = O-32g, O-32f (b), Q7, Q8,
Q9 and group C.

**Unchanged:** every approved decision D1–D30 and decisions 1–120.

*Update (2026-12-22, after the implementation).* The statement at the
top of this section describes the state when D31 was recorded. WP4 and
the D31 retry validation have since been implemented in the working tree
with the owner's explicit permission for each assignment; nothing is
committed. RT-1 … RT-12 and PG-L16 … PG-L19 are written and pass
(PG-L16 in two variants, with A paused at `plan:after_lock` and at
`plan:after_insert`); the full backend suite against an isolated,
disposable PostgreSQL test container: 2756 passed, 0 failed, 0 errors,
0 skipped. The owner's formal acceptance of WP4 is pending. New open
point O-45 (implementation design 9.3 and 13): the final LL2 allowlist
mapping is a proposal, not an approved decision, and must be reviewed
and recorded in WP6 before the importer integration relies on it. No
decision is changed by this update.

### 17.27 Eighteenth step: WP5 recovery specification (D32, decisions 122–129, 2026-12-22)

**Documentation and test specification only; no implementation
approval.** After two read-only WP5 design reviews the owner approved
the WP5 design proposals V1–V9 as consolidated in those reviews; they
are recorded here as decision group D32. According to the owner,
WP1–WP4 of the implementation design are formally accepted (WP4
including the D31 retry validation); the statements "formal acceptance
of WP4 pending" in 17.26 and in the D31 row of 17.1 describe the state
when they were written. The WP5 design is approved and documented; the
**WP5 implementation is not started and not accepted** and needs
separate, explicit permission. WP5 adds no production caller of the
`RequestRegister` gate (decision 108 unchanged). Outside WP5 stay: the
importer integration, the heartbeat hooks in importers, O-40, the
transaction budget `W` and the WP6 classification of register errors.
Nothing was run for this step and no code, test, configuration,
migration, database, container, API or Git state was touched. Numbering
continues from 121b. No earlier decision changes; decisions 112–116
(17.24), 117–120 (17.25) and 121, 121a, 121b (17.26) stay as recorded.

| # | Approved decision | O-point | Processed in (implementation design) |
| --- | --- | --- | --- |
| 122 | **Recovery flow.** `ingestion fail-stale` handles each stale-run candidate in its own transaction, in this order: (1) the transaction-local `lock_timeout` (decision 97); (2) the account-scope row `FOR UPDATE`; (3) the import-run row `FOR NO KEY UPDATE SKIP LOCKED`; (4) the locked run row is read again with the values of the locked row (refreshed); (5) a fresh PostgreSQL `clock_timestamp()` is read after both locks; (6) the run must still be `running`; (7) its staleness is decided again with `stale_run_predicate(now, T)`, evaluated in SQL with the same expression the gate uses; (8) open requests are recovered: `planned` → `not_sent` and `sending` → `unknown`, both with `error_category = 'interrupted'`; (9) the run is marked `failed` with `interrupted`; (10) its `completed_at` is derived from the same `now` under the existing monotone rules (decision 78); (11) the transaction is committed. A run locked by a live writer, no longer `running` or no longer stale is skipped and nothing is written for it. The candidate query and `find_stale_import_runs` use one shared query builder and the same stale predicate; `find_stale_import_runs` stays a read-only diagnostic. No alternative `coalesce(heartbeat_at, started_at)` interpretation remains | O-2, O-4 (made precise) | 5.1, 6.4, 7.1, 13, 14 |
| 123 | **Error handling and exit codes.** A lock timeout (`55P03`) rolls back that transaction; the command reports it and continues with the other scopes. Any other database error, an uncertain commit or an unexpected exception stops the command at once. The report states which runs (and backstop scopes) are certainly **committed**, which transaction has an **uncertain outcome** (its `COMMIT` failed or its result is unknown) and which candidates were **not processed**; for an uncertain outcome it claims neither success nor failure and advises the operator to run `ingestion fail-stale` again. Errors show only safe information, including the exception type: no traceback, SQL text, parameters, credentials or original exception message. Exit codes: `0` completed, also when runs were skipped because a live writer held their lock; `4` incomplete because of a lock timeout; `1` stopped, or an integrity finding. Precedence `1` > `4` > `0`. Exit code `4` was checked against the existing CLI on 2026-12-22 and is free (`0`, `1`, `2` argparse and `3` stuck checkpoint are in use). A following invocation is safe, also after an uncertain commit, because every update filters on the open status and is re-checked under the locks | — | 6.4, 6.11.2, 7.3, 12.3, 12.6, 14 |
| 124 | **Lock timeout per scope.** After a lock timeout on account scope S, the remaining stale-run candidates of S are skipped for the rest of the same invocation. This also applies to the backstop: S is not accessed again in the same invocation. A lock timeout that first occurs in the backstop also adds S. One set `timed_out_scopes` is used for the whole invocation. Other scopes are processed normally. The skipped candidates and the skipped scope are reported once, without double or misleading counts. The next invocation can select them again, because the skipped transactions changed nothing | — | 6.4, 6.11.2, 7.1, 7.2, 6.11.7 (PG-G13) |
| 125 | **Reporting.** The command reports separately: recovered; skipped (locked); no longer stale; not running; skipped (scope lock timeout); integrity findings. Run ids are shown for recovered, locked, timed-out and integrity cases. Recovered request rows are reported as counts `not_sent` and `unknown`, per run and for the backstop. Request ids are not shown in the normal output. Long id lists are capped at a fixed limit, by analogy with the existing `STATUS_RUN_LIMIT` convention. The stale-run loop and the backstop have separate output sections | — | 7.1, 7.2, 7.3, 12.6 |
| 126 | **Recovery summaries.** Fixed, safe texts. Run with a heartbeat: `No heartbeat since {heartbeat_at} (stale after N s); the process was presumably interrupted`. Run without a heartbeat: `No heartbeat recorded (stale after N s); the process was presumably interrupted`. Requests of the stale-run path: `Recovered by fail-stale: import run {id} was stale`. Requests of the backstop: `Recovered by the backstop: import run {id} had already ended`. No alternative timestamp and no implicit fallback is used for a missing heartbeat | O-2 (made precise) | 5.2, 7.1, 7.2 |
| 127 | **Backstop.** The backstop is part of `ingestion fail-stale` only; there is no separate command. Fixed order: (1) stale-run recovery; (2) the scope-wide backstop for open request rows of runs that have already ended; (3) reporting and the exit code. The backstop has its own output section. After a fatal error that stops the command, the backstop is not run | — | 7.2, 7.3 |
| 128 | **Missing account-scope link.** A stale-run candidate without an account-scope link is an integrity finding. The candidate query makes it visible: an `INNER JOIN` must not let the candidate disappear silently; a `LEFT JOIN` or an equivalent explicit check is used. For such a candidate the run is not changed, the missing link is neither guessed nor repaired, the run id is reported with the fixed category `missing_account_scope_link`, the command continues with the other valid candidates and ends with exit code `1`. The backstop keeps using the account-scope id of the request rows themselves | — | 6.4, 7.1, 7.2, 12.6 (CLI-7) |
| 129 | **Reserved category `interrupted`.** `error_category = 'interrupted'` on a request row is reserved for stale-run recovery and the backstop. The ordinary `RequestRegister` methods `mark_not_sent`, `finish_completed` and `finish_transport_error` refuse a caller-supplied category `interrupted` before any database interaction, with `RequestParameterInvalid`; after this parameter error the register stays usable (decisions 114, 115). `finish_unknown` is not changed (fixed category). Recovery writes request rows through the authorised recovery path in `requests/recovery.py`, never through the ordinary register methods. This limited hardening belongs to WP5 and is not a separate work package. It makes the proven recovery of decision 113 unambiguous without changing decision 113 *Extended by D34, decision 145 (2026-12-23):* `HookResult` does not accept `interrupted`, so no hook can produce it. | — | 5.1, 5.1.2, 5.2, 5.2.1, 12.2.2 (RG-16) |

**Tests** (implementation design 1.1, 6.6, 6.11.7, 12.2.2, 12.3, 12.6;
planned for WP5, none written or run): mandatory PG-K2, PG-K3, PG-K4,
PG-K8 (heartbeat committed between the candidate query and the locks),
PG-K9 (heartbeat while recovery holds the run lock), PG-L10, PG-L11,
PG-L12, PG-L20 (`plan` does not wait for recovery's run lock), PG-L21a,
PG-L21b, PG-L21c (gate and recovery in both orders, and planning after
the recovery), PG-G1b, PG-G4b, PG-G13 (own lock timeout of recovery and
backstop, rerun), PG-C1 … PG-C5, FS-1, CLI-4, CLI-5, CLI-6a, CLI-6b (the
reproducible uncertain commit: the commit succeeds and an error is
reported afterwards), CLI-7 (missing link: run unchanged, other run
recovered, command continues, exit code 1, no repair) and RG-16;
optional PG-C6 (a real broken connection during the commit).

**Still open** (not decided by this step): O-32i, the classification of
an expired HTTP deadline (O-32c), O-39, O-40, O-41, the reading of `r`
(implementation design 6.11.4), O-42, O-45, O-19 = O-32g, O-32f (b),
Q7, Q8, Q9 and group C. Proposals inside the implementation design
that D32 leaves to the implementation: the step-hook names, the name of
the exit-code constant, the output stream for exit code 4, the cap of
the id lists, the code placement between the service and
`requests/recovery.py`, and the technique to create a source without a
link in the disposable test schema for CLI-7.

**Unchanged:** every approved decision D1–D31 and decisions 1–121b.

*Update (2026-12-23, D33).* The owner has formally accepted WP5: it is
implemented, tested and accepted (decision 130, 17.28). The statements
"the WP5 implementation is not started and not accepted" at the top of
this section and in the D32 row of 17.1 describe the state when D32 was
recorded and are kept as history. Decisions 122–129 are unchanged.

### 17.28 Nineteenth step: WP5 acceptance and WP6 design decisions (D33, decisions 130–140, 2026-12-23)

**Documentation only; no implementation approval.** After a read-only
WP6 design and code audit, two follow-up analyses and a decision note,
the owner approved the decisions below. WP6a and WP6b are **not
started** and each needs separate, explicit permission. Nothing was run
for this step and no code, test, configuration, migration, database,
container, API or Git state was touched (HEAD `b6f4bb7`, working tree
clean before the change). Numbering continues from 129. No earlier
decision is changed; decision 97 is **extended** (134), decision 101
gets an **explicit exception** (134), and decisions 99, 108 and 113 are
unchanged. D29 (112–116), D30 (117–120), D31 (121, 121a, 121b) and D32
(122–129) stay as recorded.

| # | Approved decision | O-point | Processed in (implementation design) |
| --- | --- | --- | --- |
| 130 | **WP5 accepted.** WP5 is implemented, tested and formally accepted by the owner. The documentation shows this status; the earlier statements that WP5 was not started or not accepted are kept as history. With this acceptance the precondition of decision 108 for a production caller of the `RequestRegister` gate is met; decision 108 itself is unchanged. The status of WP6a and WP6b stays: not started | — | status lines, 1, 13, 16 |
| 131 | **Completion guard: two invariants.** Invariant A, hard on the database level: after the completion of a run no HTTP request is sent for that run; the guard takes the account-scope lock `FOR UPDATE`, then the import-run lock `FOR NO KEY UPDATE`, then checks the current run status and the open requests, and makes the status transition in the same transaction. The existing `plan` is unchanged. Invariant B, in-process: the importer seals the client and the `RequestRegister` before the completion transaction begins; after sealing no new request can be planned, no new transport action can start, every action already started is finished and no register transaction is open. A late foreign `planned` row stays possible on the database level and is deliberately allowed: the gate refuses transport for a run that is not running, and the recovery backstop cleans up remaining rows. Decision 99 and the choice in implementation design 6.3 point 3 (planning never waits for the gate) are unchanged *Invariant A formulated precisely by D34, decision 143 (2026-12-23); this decision is not replaced.* | — (WP6 audit) | 6.1–6.3, 6.12.1, 6.12.2 |
| 132 | **Completion flow and the scope lock.** The completion guard is an explicit exception to the rule that ordinary importer transactions never take the account-scope lock. It takes the scope lock first and the run lock second (order scope → run, decision 61, as in recovery, decision 122). The lock order of recovery and of the request-governance transactions is unchanged. A run that is no longer `running` at the check is not changed; the importer reports as in decision 81 | — | 6.1, 6.2, 6.3, 6.11.2, 6.12.3 |
| 133 | **Open requests at completion.** If the guard finds requests with status `planned` or `sending`, the run becomes `failed` with `internal_error` and the safe summary `open_requests_at_completion: planned=N sending=M`, in the same transaction as the check. The guard writes no request outcome and does not use the reserved category `interrupted` (decision 129); the existing recovery backstop handles the open requests later. A `sending` request can keep the account scope blocked until `fail-stale` has recovered it as `unknown` | — | 6.12.4 |
| 134 | **Completion lock timeout.** The guard uses the existing register lock timeout `L` (`INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`). Decision 97 is extended with the completion-guard transaction. Decision 101 keeps applying to ordinary importer transactions; the completion guard is an explicit exception to it. O-40 remains the separate timeout for ordinary importer transactions *Extended by D34, decision 142 (2026-12-23) to the failure transition.* | O-40 (scope only; name and value still open) | 6.11.2, 6.12.5 |
| 135 | **Completion at SQLSTATE `55P03`.** (1) The completion transaction is rolled back completely; (2) no second transaction is started that takes only the run lock to change the status; (3) the run stays `running` for the time being; (4) the CLI reports a completion lock timeout and exits with code 1; (5) the message states that the run status is not yet final; (6) the existing `fail-stale` recovers the run later, safely, in its order scope → run. Reason: a run-only status transition could interleave with a gate that holds the scope lock and has already read the run status as `running`, which would then commit `sending` for an ended run. No existing retry decision changes | — | 6.11.2, 6.12.5 |
| 136 | **N3, finalisation overtaken by recovery.** Decision 113 is kept. When a finalisation returns without effect because recovery has overtaken the run, the importer stops further processing, reports according to decision 81 and does not try to finalise the request again. (The detection mechanism is a proposal in implementation design 6.12.7, because the finish methods return `None` today in both cases) *Worked out by D34, decision 144 (2026-12-23): `FinishOutcome`.* | N3 | 6.12.7 |
| 137 | **N4, no masking of the original error.** A failure during `fail_import_run` must not mask the original error; on `ServiceConflictError` or an uncertain commit the report says explicitly that the outcome is uncertain; the original error category stays available in the log; no HTTP traffic is started again automatically *Updated by D34, decision 142 (2026-12-23): a failure-transition lock timeout keeps the original error primary.* | N4 | 6.12.8 |
| 138 | **Transaction hygiene before every HTTP attempt (WP6a).** (1) `commit_heartbeat` before every HTTP attempt; (2) the heartbeat transaction is completely finished before the gate and transport phase begins; (3) immediately before the real HTTP transport the integration checks that the importer's SQLAlchemy session is not in an open transaction; (4) if it unexpectedly is, the attempt is aborted fail-closed with `internal_error`; (5) the check is placed so that the register's own gate transaction is never taken for an error. Reason: no database transaction may stay open during HTTP traffic, which the later transaction budget requires *Worked out by D34, decision 146 (2026-12-23): controls A (before `plan`) and B (after the gate commit, `transport_error` with `possibly_delivered = false` on failure).* | — | 6.12.9, 9.2 |
| 139 | **WP6a not operational before WP6b.** WP6a and WP6b belong to the same implementation track. After implementation and tests WP6a may not yet be used operationally; operational use is allowed only after WP6b is implemented and its start-up checks and technical validations have passed. The production-readiness check of decision 93 stays leading. An explicit fail-closed start-up refusal when the WP6b conditions are missing is a future implementation requirement (not implemented now) | — | 1, 6.11.5, 6.12.10 |
| 140 | **PostgreSQL 17.** `transaction_timeout` is not part of the WP6 design; the minimum PostgreSQL version 13 (decision 90) is kept *2026-12-23: the supported version is now PostgreSQL 16 only (17.31); `transaction_timeout` stays outside the WP6 design.* | O-41 (part) | 6.11.3, 6.11.8 |

**Recorded as proposals, not approved** (implementation design 6.11.8
and 9.3.1): O-45, the final LL2 allowlist with required and optional
keys per type, `limit` ≤ 100, `offset` ≤ 20,000, canonical lowercase
UUIDs with non-canonical ids refused before `plan`, and one parameter
builder for stored and sent parameters; O-41, the conditional
transaction budget S2b (statement and commit listener) plus S2c
(`idle_in_transaction_session_timeout`) on a separate lazy ingestion
engine for the `ll2-import` run commands, with `W` = 150 s split into
`W_stmt` = 140 s and `I_idle` = 10 s, explicitly without an exact bound
of 150 s on PostgreSQL 13–16 (remainder ε; since 2026-12-23 the
supported version is PostgreSQL 16, 17.31), conditional on BG-6, BG-7,
the idle measurement I-1 and the ε measurement BG-9;
`RequestRegisterBudgetExceeded` and a classification of database errors
by SQLSTATE and connection state; O-40 (`INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS`
= 30 s including run creation, Q9); O-39 (LL2 read timeout 30 s, write
and pool following it); O-32i (LL2 watchdog over the whole call
including the body); O-32c (an expired deadline before the headers is
`transport_error`, `network`, possibly delivered). Space-Track streaming
stays outside these WP6 changes.

**Tests** (implementation design 6.12.11, since D34 6.12.12, and 6.11.8 (11); none written
or run): CG-1 … CG-9 (with the negative control CG-1n and the variants
CG-1b-i, CG-1b-ii, CG-5a/b), HY-1, HY-2, N3-1, N4-1 and SU-1 in WP6a;
BG-1 … BG-12 and I-1 in WP6b if the budget proposal is approved.

**Still open** (not decided by this step): O-45, O-41, O-40, O-39,
O-32i, O-32c (confirmation), the new O-46 (the existing run-only failure
path versus a foreign gate, implementation design 6.12.6), the detection
mechanism of N3 (6.12.7), the reading of `r` (implementation design
6.11.4), O-42, O-19 = O-32g, O-32f (b), Q7, Q8, Q9 (proposal within
O-40) and group C.

**Unchanged:** every approved decision D1–D32 and decisions 1–129,
except that decision 97 is extended and decision 101 has an explicit
exception, both by decision 134.

*Update (2026-12-23, D34).* O-45, O-46 and the detection mechanism of N3,
listed as still open above, are decided by D34 (17.29). Decisions 131,
134, 136, 137 and 138 are refined or extended there as named; their
text in this section is unchanged.

### 17.29 Twentieth step: remaining WP6a decisions (D34, decisions 141–150, 2026-12-23)

**Documentation only; no implementation approval.** After the final
read-only WP6 audit (terminal transitions, finish outcomes, transaction
controls, LL2 policy) the owner decided the points below in the D34
decision round. They are recorded here as decided by the owner; **the
owner's formal approval of the recorded text is pending**, and WP6a may
be implemented only after that approval and separate, explicit
permission. *(State when recorded; D34 has since been formally approved
and WP6a implemented, see the status update at the end of this
section.)* WP6a may not be used operationally before WP6b (decision
139). Nothing was run for this step and no code, test, configuration,
migration, database, container, API or Git state was touched (HEAD
`b6f4bb7`; the uncommitted D33 documentation round in the working tree
was kept). Numbering continues from 140. Extended or refined, as named:
decisions 97 and 134 (by 142), 101 (its exception, by 142), 129 (by
145), 131 (by 143), 136 (by 144), 137 (by 142), 138 (by 146). Decisions
99, 108, 113 and 115 are unchanged. D29–D32 and the other D33 decisions
stay as recorded. The WP6b conditions are unchanged, except that the
proposed scope of O-40 no longer includes the failure path.

| # | Decision | O-point | Processed in (implementation design) |
| --- | --- | --- | --- |
| 141 | **Terminal transition guard.** Every production transition of a `running` run to a terminal status that can compete with request governance uses the order account scope `FOR UPDATE` → import run `FOR NO KEY UPDATE` → status check → status transition. This applies to completion (`completed`, `completed_with_warnings`) and to the ordinary failure (`failed`) of the LL2 importer, including the failure path L7. The failure transition takes the scope lock, then the run lock, checks the current status, records the failure only for a `running` run with the original error category and safe error information, and commits; for a run that is already terminal or recovered no second transition takes place and the importer reports according to decision 81. Recovery keeps its approved implementation (scope lock, run lock with `SKIP LOCKED`, stale rules). `complete_import_run` and `fail_import_run` stay usable, but production code calls them for these `running` transitions only from the guard; a mandatory WP6a architecture test detects direct production calls outside it. **Limited exception:** `pending → failed` may stay outside the guard as long as no production caller performs it for a request-gated run and the gate never admits a pending run; it is not a general exemption. Extends decision 132 | O-46 (closed) | 6.1–6.3, 6.11.2, 6.11.3, 6.12.3, 6.12.6, 6.12.12 |
| 142 | **Failure-transition lock timeout.** The failure transition uses `L` (`INGESTION_REGISTER_LOCK_TIMEOUT_SECONDS`): decision 134 is extended to it, so decision 97 is extended and the exception to decision 101 covers it; decision 101 and O-40 keep applying to all other importer transactions. On SQLSTATE `55P03`: full rollback; no run-only fallback transaction; the run stays `running`; no second attempt within the same failure handling; the original error stays the primary error; the report states separately that the terminal status transition could not be completed; the exit status stays non-zero; later handling through `fail-stale`. The original error category is not replaced by `interrupted` in the primary diagnostics, even though recovery may end the run as `interrupted` later. N4 (decision 137) is updated accordingly | O-46, N4 | 6.11.2, 6.12.5, 6.12.8 |
| 143 | **Invariant A, precise wording.** "After a run has become terminal, no new request gate for that run can move a request to `sending`. A run may move to `completed` or `completed_with_warnings` only when no open requests exist." A request that was already `sending` before a terminal failure transition can still be in transport or be sent afterwards; the guard cannot exclude that completely; such a request stays registered conservatively and is never treated afterwards as `not_sent`; recovery and the backstop remain responsible for open requests left behind; in-process sealing stays mandatory for the importer's own registers. Refines decision 131 (not replaced); invariant B and the unchanged `plan` stay as in decision 131 | — | 6.12.1 |
| 144 | **`FinishOutcome`.** `finish_completed`, `finish_transport_error`, `finish_unknown` and `mark_not_sent` return `FinishOutcome.FINISHED` after a normal update and `FinishOutcome.ALREADY_RECOVERED` when the request was demonstrably already handled by recovery (the re-read row has the method's recovery status, `unknown` or `not_sent`, with `interrupted`). Database errors, uncertain commits and unexpected zero-row updates stay exceptions; an unreliable register is never reported through a normal return value. Decision 113, the zero-row invariant, the recovery statuses and the rule that only recovery writes `interrupted` are kept. A limited, migration-free change of accepted WP4 code, carried out within WP6a. Works out decision 136 | N3 | 6.12.7 |
| 145 | **Hooks cannot produce `interrupted`.** `HookResult` does not accept the category `interrupted`; a hook cannot produce `not_sent` with `interrupted` or any other combination with it; only the central recovery code writes `interrupted`. The validation takes place before any request record or database change; an invalid hook result is refused under the existing validation convention of `HookResult` (decision 112). Part of the WP6a scope and tests. Extends decision 129 | — | 6.12.11 |
| 146 | **Transaction controls before every HTTP attempt.** `commit_heartbeat` runs before every HTTP attempt, including retries and the attempt after a rate-limit wait, and commits completely before `plan` and the gate; a heartbeat failure stops the attempt before a request is planned. Control A, before `plan`: the importer's session has no open transaction, else stop fail-closed with `internal_error`, no request planned, no HTTP. Control B, after the gate commit and before transport: the importer's session and the register's session have no open transaction and the register operation has finished; else no HTTP, the request is finalised with `finish_transport_error(possibly_delivered=False)`, category `internal_error`, the fixed summary `transport_not_started`, and the importer stops fail-closed with `internal_error`. Neither `not_sent` nor `finish_unknown` is used: the request was already `sending`, and the state machine (7.1) and D19 prescribe `transport_error` that was not delivered; it does not count and never uses `interrupted`. Works out decision 138 | — | 6.12.9 |
| 147 | **LL2 request policy and one builder.** The seven types `launch_window_list`, `launch_count`, `launch_next_page`, `launch_id_lookup`, `launch_scope_check`, `launch_detail` and `throttle_status` with the verified parameter rules of implementation design 9.3.1, including the mapping of the stored `ids` to the query parameter `id`, of the stored `launch_id` to the path segment, and empty parameters for `throttle_status`; the allowlist is closed and explicit and every other parameter is refused. One central builder derives the stored request parameters, the HTTP path and the HTTP query parameters from the same validated representation; it never uses an untrusted raw `next` URL, rebuilds next pages from validated stored parameters, uses the same validated parameters for retries, validates before `RequestRegister.plan` and has round-trip tests. Decision 57 unchanged | O-45 (closed) | 9.2, 9.3, 9.3.1 (1)–(4), (6) |
| 148 | **UUID normalisation kept.** `LaunchCore.id` is parsed as a UUID and normalised to the canonical lowercase hyphenated form; the builder accepts only canonical UUIDs; invalid identifiers are refused before `plan`. The earlier proposal to refuse uppercase UUIDs is withdrawn, because it would change existing parser behaviour | O-45 | 9.3.1 (5) |
| 149 | **Paging bounds and start-up check.** Maximum `limit` 100; maximum `offset` 20,000; `offset` a canonical non-negative integer; values outside the bounds refused fail-closed. A fail-closed start-up check of WP6a: the LL2 importer does not start unless `(LL2_MAX_REQUESTS_PER_RUN − 1) × LL2_PAGE_SIZE ≤ 20,000` (every page costs one counted request; a pass starts at offset 0) | O-45 | 9.3.1 (3), (7) |
| 150 | **Next-page `limit`.** The builder keeps the original validated `limit`; the next page is rebuilt from the validated original parameters; a received `next` URL is validated and never followed literally; a deviating `limit` is treated fail-closed. That LL2 returns the same `limit` in every real response is **not** an established fact: it stays an explicit external contract point to verify | O-45 | 9.3.1 (6) |

**Tests** (implementation design 6.12.12 and 9.3.1; none written or
run when recorded, since written and run in WP6a): TT-1 … TT-9 (including the negative control TT-1n and the
mandatory architecture test TT-9), N3-1 … N3-6, HK-1, HY-1 … HY-8,
N4-1, AL-1 … AL-13, together with the D33 tests CG-1 … CG-9 and SU-1.

**Still open** (not decided by this step): O-41, O-40, O-39, O-32i,
O-32c (confirmation) and the other WP6b conditions of implementation
design 6.11.8; the external verification of the LL2 next-page `limit`
(decision 150); the reading of `r` (6.11.4), O-42, O-19 = O-32g,
O-32f (b), Q7, Q8, Q9 (proposal within O-40) and group C.

**Unchanged:** every approved decision D1–D33 and decisions 1–140, except
the extensions and refinements named above.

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
   change history of the implementation design (section 16).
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

*Status update (2026-12-23, WP6b decision round; no decision).* Item 3
above is kept as history: the owner has **formally accepted** WP6a
including its completion round. Item 4 is unchanged: WP6a is not
operational (decision 139), SU-1 stays active, **WP6b is not started**.
See 17.30.

### 17.30 WP6b decision round: consolidated design and open owner decisions (no decision, 2026-12-23; WB-1 … WB-19 **Approved — project owner decision**, 2026-12-23)

**Approval (2026-12-23).** The project owner has formally approved the
decision points WB-1 … WB-19 (implementation design 6.11.9 and
6.11.9.16): **Approved — project owner decision**. They are the binding
design baseline for WP6b; a deviation may be made only with the owner's
explicit permission. Their content and technical meaning are unchanged;
the wording below ("nothing approved", "Proposal — not approved",
"decision needed") records the state before the approval and is kept as
history. What the approved decisions leave conditional stays
conditional as written (the value of `ε_max` after BG-9, the executemany
fallback after BG-14 (*chosen 2026-12-23: refusal on the ingestion
engine*), Option B1 only as the DNS fallback). WB-19 has
been carried out (WP6a committed as `e3de075`). The decision points keep
their identifiers WB-1 … WB-19. D1–D34 are unchanged. The approval is
not an implementation permission: every WP6b phase needs the owner's
separate permission (WP6b.1 is implemented and accepted, not
committed; WP6b.2–WP6b.5 are not started; SU-1 stays active).
*Update 2026-12-23:* WP6b.2 is implemented and tested, its formal
acceptance pending (implementation design, status update on WP6b.2).
*Update 2026-12-24:* the owner's acceptance decisions on WB-6, the
marker version and the BG-9 harness are processed (implementation
design, status update of 2026-12-24). Formal acceptance is still
pending.
*Update 2026-12-24, formal acceptance:* WP6b.2 is formally accepted by
the owner, no Git commit made yet; `ε_max` stays open (WP6b.5) and no
operational release is given (implementation design, status update of
2026-12-24 on the formal acceptance).
*Update 2026-12-27:* WP6b.1 and WP6b.2 are committed together in
`a0ba294ee8bb504d9276ae44148443f72f9571c1`. One deviation from the baseline
is approved, for the socket registration of WB-14, with two additions
for WP6b.3 (point 6 below; implementation design 6.11.9.9).
*Update 2026-12-27, hard deadline:* WB-14 is amended a second time and
WB-15 changes from Option A to Option B2, DNS in a helper process
(point 6 below; implementation design 6.11.9.9 and 6.11.9.10).


**Documentation only; nothing approved; no implementation permission.**
After the read-only WP6b feasibility audit (result: *go with points of
attention*) the remaining WP6b choices were worked out as one design in
6.11.9 of the implementation design. This section summarises them for the
owner. Every point below is a **Proposal — not approved** and is
numbered WB-1 … WB-19 (decision points, not decisions; the decision
numbering continues from 150 only when the owner decides). Nothing was
run and no code, test, configuration, migration, database, container,
API or Git state was touched (HEAD `b6f4bb7`; WP6a accepted and in the
working tree, uncommitted, kept). D1–D34 stand as recorded, including
R1–R6, recovery (D32), the terminal transition guard (D33/D34),
decisions 93, 97, 101–107, 115, 138, 139 and 140.

Main points (details, facts and alternatives in 6.11.9):

1. **Transaction budget (O-41; WB-1 … WB-4).** S2b + S2c on a separate
   ingestion engine: before every statement a transaction-local
   `statement_timeout` equal to the remainder of `W_stmt` = 140 s,
   computed with the PostgreSQL clock (`clock_timestamp() − now()`);
   `idle_in_transaction_session_timeout` = `I_idle` = 10 s as a
   connection option; session backstops for `statement_timeout` and
   `lock_timeout`. The bound is `W + ε`, never an exact 150 s: the
   commit record, replication waits, cancel latency and the network lie
   outside the server timeouts. `ε` is measured (BG-9) and `ε_max` is
   approved by the owner (ceiling 26 s with the default `T`).
   *2026-12-23: BG-9 was measured on PostgreSQL 16 in two runs of
   N = 100. Every measured value is in the millisecond range: a largest
   lock-wait overshoot of 38 ms in run 1, which was kept (decision A),
   and none above 14 ms in run 2, the controlled re-measurement. The
   record and the owner's decisions A–D are in implementation design
   6.11.9.17. The value of `ε_max` is still open.* The
   listener skips transactions in `INERROR` and `ROLLBACK TO SAVEPOINT`,
   so the savepoint recovery of the ingestion service keeps working
   (BG-13); insertmanyvalues and executemany are measured (BG-14).
   *2026-12-23, WB-3 fallback chosen by the owner after BG-14: an
   executemany can outlast the remainder (`statement_timeout` applies
   per pipelined statement), so the ingestion engine refuses every
   executemany before the batch is sent (`do_executemany`;
   `IngestionExecutemanyRefused`, `internal_error`, never `57014`);
   ordinary `execute` and insertmanyvalues stay allowed; the general
   engine is not affected (implementation design 6.11.9.2.1).*
   *2026-12-23, WB-4 (owner decision): a `57014` is attributed to the
   budget when the last remainder is at most the elapsed time plus
   50 ms; the tolerance absorbs the difference between the server clock
   (remainder) and the client clock (elapsed time) and is used only for
   this attribution; no budget or timeout changes (implementation design
   6.11.9.2 point 10).* The
   listener statements assign no XID, so the heartbeat sentinel (decision
   146) stays correct (BG-7 on PostgreSQL 16; *before the PostgreSQL 16
   policy of 2026-12-23, 17.31: on PostgreSQL 13 and 16*). *2026-12-23,
   BG-6 fix (owner permission): `statement_timeout` does not bound
   deferred work inside `COMMIT` (measured on PostgreSQL 16), so the
   commit listener runs `SET CONSTRAINTS ALL IMMEDIATE` under the
   remainder before the DBAPI `COMMIT`; the deferred constraint work is
   bounded there, and only the commit record stays in `ε`. BG-6 is
   unchanged (implementation design 6.11.9.2, 6.11.9.2.1).*
2. **Importer lock timeout (O-40; WB-5, WB-6).**
   `INGESTION_IMPORTER_LOCK_TIMEOUT_SECONDS` = 30 s with
   `L < L_imp ≤ W_stmt`, as a session option of the ingestion engine; the
   register and the guard keep `L` (decisions 97, 134, 142). A `55P03`
   during run creation, before `_execute`, creates no run and sends
   nothing and is reported as an `LL2ImportError` with exit code 1
   (PG-G10r).
   *2026-12-24 (owner decision, no decision number):* an uncertain
   `COMMIT` of the run creation is also reported as an `LL2ImportError`.
   The message states that a run (with its id) may have been created
   and started and that nothing was sent; exit code 1. This is approved
   as design behaviour and recorded as a deviation from WB-6 "others
   unchanged", because it is more conservative (implementation design
   6.11.9.4).
3. **Timeouts (O-39; WB-7, WB-8).** LL2 HTTP read, write and pool 30 s,
   connect 10 s, keep-alive off; database `connect_timeout` 10 s, pool
   timeout 30 s, TCP keepalives and `tcp_user_timeout` (Linux) to bound
   the network part of `ε`.
4. **Separate lazy ingestion engine (WB-9).** Only for `ll2-import
   initial|incremental|reconcile|retry`; marker set last; the importer
   refuses any other engine before run creation; disposed in `finally`;
   API, `status`, `ll2-register-source` and `fail-stale` keep the general
   engine (EN-1).
   *2026-12-24 (owner decision, no decision number):* the marker is an
   in-process contract. Version 2 records the options and the budgets.
   Only the current version with matching settings is accepted, with no
   compatibility with version 1. A change to its content or meaning
   needs a version increase (implementation design 6.11.9.6).
5. **Classification (WB-10 … WB-12).** Existing run categories are kept
   (no class that is `database_error` today becomes `internal_error`);
   new summaries `transaction_budget_exceeded`, `importer_lock_timeout`,
   `idle_in_transaction_timeout`, `database_connection_lost`,
   `commit_outcome_uncertain`. A failure during the DBAPI `COMMIT` is
   always uncertain, never an ordinary rollback; the register keeps
   decision 115 unchanged. *2026-12-23 (BG-6 fix): the enforcement of
   deferred constraints before the DBAPI `COMMIT` belongs to the
   preparation phase (a); a refusal there is an ordinary database error
   in the importer, still "commit outcome uncertain" in the register and
   the guards (implementation design 6.11.9.7).* `RequestRegisterBudgetExceeded` is a subclass
   of `RequestRegisterUnavailable` beside `RequestRegisterLockTimeout`
   (BG-15).
6. **HTTP watchdog (O-32i, O-32a, O-32c; WB-13 … WB-16).** `D_h` = 190 s
   over the whole LL2 call including the body; socket shutdown through
   the httpcore trace extension, keep-alive off so every attempt has a
   new socket (HT-6); expiry before headers stays `transport_error`,
   possibly delivered, `network`, `http_deadline_exceeded`; a confirmed
   run-not-running error takes precedence. HT-3 and HT-4 are redefined
   conditionally. DNS: no hard bound is claimed; Option A (accept and
   monitor; recovery handles a hang conservatively) is recommended,
   Option B1 (bounded resolution in a custom network backend) is the
   fallback (HT-7).
   *2026-12-27 (owner decisions, no decision numbers; implementation
   design 6.11.9.9):* (1) approved deviation from the original text of
   WB-14: the watchdog shuts down a duplicate of the socket
   (`socket.dup()`), because the registered socket object is detached
   when TLS starts; the HTTP client stays the owner of its own socket and
   TLS state, both sockets are always cleaned up, and tests show that it
   works under HTTPS. (2) The deadline is also checked on a normal
   return, before the database finalisation and with the timer stopped;
   an expired attempt is never recorded as successfully completed and is
   classified by WB-16 (`network`, `http_deadline_exceeded`). A response
   that arrives completely just around the deadline can therefore be
   fetched again. The retry rules and `possibly_delivered` are unchanged.
   (3) The TLS test certificate is generated with OpenSSL during the
   test: nothing of it is added to Git, no new Python dependency, and a
   missing OpenSSL is reported as an environment problem, never skipped
   silently.
   *2026-12-27, hard deadline (owner decisions, no decision numbers;
   implementation design 6.11.9.9 (4)–(7), 6.11.9.10 and the test matrix
   in 6.11.9.13):*
   - **Hard deadline.** One monotonic deadline of 190 s covers DNS, TCP,
     TLS, sending, headers and body, and every phase can be broken off.
     DNS runs in a helper process that can be killed; an own `httpcore`
     network backend registers the duplicated socket before the connect.
     This replaces Option A above by Option B2 and the registration
     through the trace, which stays for logging only.
   - **Heartbeats stay.** The deadline bounds the network operation, not
     the return of the function, which can take longer while a database
     heartbeat or the finalisation is running. WB-13 is unchanged.
   - **When an attempt is on time** (owner decision, same date). The HTTP
     library must have confirmed the end of the body, and the last socket
     read needed for it must have returned before the deadline. A
     heartbeat never pauses the watchdog; one that returns after the
     deadline does not make an attempt that was on time expired. The
     status is determined before the database finalisation and cannot be
     changed by it.
   - **Precedence of errors.** A confirmed run-not-running error comes
     first (WB-16). Any other heartbeat error keeps its classification
     and never leads to a network retry. After that,
     `http_deadline_exceeded` applies if the body was not read completely
     in time.
   - **Per HTTP attempt.** A retry starts with a new deadline; there is no
     common deadline over all retries.
   - **No proxy support.** Proxies from environment variables are ignored;
     LL2 must be directly reachable.
   - **Completion after the final design review** (owner decisions, same
     date; implementation design 6.11.9.9 (8)). The DNS helper process is
     ended first normally and then by force, with at most 0.20 s for the
     whole clean-up; a failed clean-up is logged and never blocks the
     attempt. The run-level message shows `http_deadline_exceeded` for an
     expired normal return and for a transport error that occurred after
     the deadline or was demonstrably caused by the watchdog. A network
     operation not completed before the deadline is always classified
     this way, also when the watchdog has not recorded an intervention;
     a transport error that occurred before the deadline keeps the
     existing network classification. Decoding errors, Ctrl-C and
     heartbeat errors keep theirs. The WB-16 table stays leading for
     exceptions. The tests of the deadline have a tolerance of 0.25 s.
   - A prototype showed this behaviour with short deadlines; the
     production behaviour is still to be proven (HT-1 … HT-17). WB-16,
     `possibly_delivered` (also for an expired deadline during DNS), the
     retry rules and all timeout values are unchanged.
7. **Bounded call and start-up (WB-17).** `B_bounded` and the rule
   `2 · B_bounded ≤ T` (decision 93) are computed from the actual
   settings at start-up and per run; concrete checks at settings
   validation, engine and importer initialisation and the first database
   connection (PostgreSQL ≥ 13, the server settings) replace the static
   `WP6B_START_CONDITIONS`; SU-1 refuses until WP6b.5 is accepted (SU-2).
   *2026-12-27:* `LL2_HTTP_DEADLINE_SECONDS` and `client.watchdog_active`
   are implemented in WP6b.3; the checks on them stay in WP6b.5.
8. **Phasing (WB-18)** WP6b.1 engine and CLI; WP6b.2 budget, XID,
   `L_imp`, classification; WP6b.3 watchdog and timeouts; WP6b.4
   integration and bounded call; WP6b.5 start-up and regression.
   **Process (WB-19):** commit the accepted WP6a before WP6b starts.
9. **External points.** The next-page `limit` contract and the canonical
   UUIDs are needed before the operational release, not before the WP6b
   implementation or acceptance; `PROVEN_NOT_SENT` may stay empty
   (conservative).

**Decision needed by the owner:** WB-1 … WB-19 (implementation design
6.11.9.16). WP6b may start only after these decisions and a separate,
explicit permission. *(Decided 2026-12-23: all nineteen **Approved —
project owner decision**, see the approval note at the start of this
section.)*

### 17.31 PostgreSQL version policy for the first release (project owner decision, 2026-12-23)

**Approved — project owner decision.** **PostgreSQL 16 is the only
officially supported database version for the first release of
Constellation Monitor.** Documentation only: no code, test,
configuration, migration or database change follows from this entry.

1. PostgreSQL 16 stays the primary development and test environment.
2. Compatibility with several PostgreSQL major versions is not
   guaranteed.
3. PostgreSQL 13 is not a supported version and is not set up as a test
   environment. This replaces decision 90 ("PostgreSQL 13 or later") as
   the supported-version statement and the PostgreSQL 13 test
   requirements of 17.30 and implementation design 6.11.9; decision 140
   keeps `transaction_timeout` (PostgreSQL 17) outside the WP6 design.
4. Every WP6b acceptance test runs on PostgreSQL 16, including BG-7,
   BG-9, BG-13 and BG-14. The tests and their criteria are unchanged.
5. A future move to a newer PostgreSQL version gets a separate
   compatibility check at that time.
6. Standard SQL and common PostgreSQL functionality are used where
   reasonably possible, so that future upgrades are not made harder than
   necessary.

*Availability is not support.* `pg_current_xact_id_if_assigned()`
exists from PostgreSQL 13 on and is therefore available on PostgreSQL
16; the heartbeat sentinel (decisions 89, 146) is unchanged. That fact
is no requirement to support PostgreSQL 13. The start-up version check
(decision 90, implementation design 6.10 and 6.11.9.12, threshold
`130000`, not yet implemented) is unchanged by this entry; whether its
threshold should also enforce this policy is an open point for the
owner. WB-1 … WB-19 and D1–D34 stand as recorded, except that the
supported-version statement of decision 90 is replaced as described.
Implementation design: 6.10 (O-30, policy paragraph) and the change
history of 2026-12-23. This entry has no decision number; numbering is
left to the owner.
