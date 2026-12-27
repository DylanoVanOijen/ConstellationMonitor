# BG-9 measurements (WP6b.2)

The durable record of the BG-9 measurement of `ε` (implementation design
[6.11.9.2 point 7](../../phase-3-5-3-implementation-design.md) and
[6.11.9.17](../../phase-3-5-3-implementation-design.md)), and the
procedure for a new run. `ε_max` is **not** decided here: it is an owner
decision (WB-2) that belongs to WP6b.5.

## Contents

| File | What it is | Status |
| --- | --- | --- |
| [MANIFEST.json](MANIFEST.json) | Provenance, sha256 values and metadata of every measurement of 2026-12-23 (runs 1 and 2, P1, P2, C). Metadata that is not available is marked `UNAVAILABLE` | — |
| [2026-12-23-harness-runs-1-2.py](2026-12-23-harness-runs-1-2.py) | The temporary harness used for runs 1 and 2, unchanged. Renamed so that pytest does not collect it. It imports private names of the test module of that time and does not run as is | archived, verified |
| [2026-12-23-p2-measurements.json](2026-12-23-p2-measurements.json) | Preliminary measurement P2 (regular test), unchanged | archived, verified |
| [2026-12-23-c-measurements.json](2026-12-23-c-measurements.json) | Control measurement C (regular test), unchanged | archived, verified |

The sha256 values of all files, archived or lost, are in the manifest.

**Lost originals.** The raw files of run 1 and run 2 (900 individual
values each), P1, and the environment samples and clock-check files of
run 2 were kept in a temporary scratchpad. A WSL restart on 2026-12-24
cleared it before they were taken over. They are **not** reconstructed.
Their recorded sha256 values are in the manifest. The summary
statistics in 6.11.9.17 and the clock checks in the manifest come from
output recorded at the time. Three files were found byte-identical in
the session transcripts and verified against the sha256 values recorded
on 2026-12-23.

## Running a measurement

The measurement is the opt-in test
`backend/tests/test_wp6b2_bg9_measurement.py`. The regular suite skips it
and keeps its own small BG-9 measurement
(`test_wp6b2_transaction_budget.py::test_bg9_measure_epsilon`,
40 / 4 / 3 / 3 / 1 repetitions, about 25 s). Both take their measurement
steps from `backend/tests/transaction_budget_support.py`, so the method
exists only once.

**Database.** The isolated PostgreSQL 16 test database. It must be the
throwaway container of [data-model.md](../../data-model.md#postgresql-tests),
`postgis/postgis:16-3.4` with its data directory on tmpfs, reachable on
`127.0.0.1:55432`. Never use the development database.

**Environment variables.**

| Variable | Value |
| --- | --- |
| `TEST_DATABASE_URL` | `postgresql+psycopg://cm_test:<random>@127.0.0.1:55432/constellation_monitor_test` |
| `DB_PASSWORD` | any dummy value (the tests never connect with it) |
| `CM_BG9_REPETITIONS` | N per case, a positive integer; at least `100` for a run that is comparable with runs 1 and 2 (owner decision D). Unset: the test is skipped |
| `CM_BG9_OUTPUT` | path of the JSON result file; required when `CM_BG9_REPETITIONS` is set |

**Procedure** (owner decision D, 6.11.9.17 (7)):

1. Check conditions 1–5 of 6.11.9.17 (3) and record them. The
   conditions are: frontend off, backend off, no other users of the test
   database, only PostgreSQL and the test environment, and no heavy work
   in WSL. Record any deviation.
2. Check the clock of the test environment before the run. The checks
   are: `systemd-timesyncd` state, host, container and PostgreSQL time
   three times each, and the `boot_id`.
3. Run, from `backend/`:

   ```bash
   DB_PASSWORD=dummy \
   TEST_DATABASE_URL='postgresql+psycopg://cm_test:<random>@127.0.0.1:55432/constellation_monitor_test' \
   CM_BG9_REPETITIONS=100 \
   CM_BG9_OUTPUT=../docs/measurements/bg9/YYYY-MM-DD-runN.json \
   .venv/bin/python -m pytest tests/test_wp6b2_bg9_measurement.py -q -p no:cacheprovider -rfEs
   ```

   With N = 100 a run takes about 12 minutes. Do not retry it and do not
   drop values. A run that ends early keeps its partial file, because
   the file is rewritten after every case.
4. During the run, sample the environment, for example every 20 s:
   CPU idle, container CPU, and the client sessions on the test database.
5. Check the clock again after the run.
6. Store the conditions, the samples and the clock checks next to the
   result as `YYYY-MM-DD-runN-conditions.txt`.
7. Record the sha256 of both files in [MANIFEST.json](MANIFEST.json)
   and add the run to 6.11.9.17.

**What the result file records.** It contains `meta`, `summary` and
`raw`.

- `meta` holds: start and end time, N, git HEAD, the working-tree
  changes, the sha256 of the measurement and code files, the database
  host, port and name (no credentials), the software versions, the
  budgets of `MEASURE_ENV` and the WB-4 tolerance.
- `summary` holds the statistics of each series: min, median, p95, p99
  and max in ms. The p95 and p99 use the index rule
  `ordered[max(0, int(n·q) − 1)]`.
- `raw` holds every individual sample with its status, `valid`,
  `failed` or `invalid`.

The test itself does not record conditions 1–5 or the clock checks:
steps 1, 2, 4 and 5 are the operator's.

**Differences from the archived harness of runs 1 and 2.** The SQL, the
budgets, the order of the cases, the formulas and the classification
are unchanged. The differences are:

- the steps are shared with the regular test through
  `transaction_budget_support.py`, instead of importing private names;
- the variables `CM_BG9_REPETITIONS` and `CM_BG9_OUTPUT` replace
  `BG9_N` and `BG9_OUT`;
- `meta` additionally records the git HEAD, the working-tree changes,
  the file checksums and the database target, under `format_version` 2;
- an error in the statement before the `COMMIT` of case (a) is recorded
  as `failed` instead of ending the run;
- an interrupt (`KeyboardInterrupt`) is no longer recorded as a sample.
