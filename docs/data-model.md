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
