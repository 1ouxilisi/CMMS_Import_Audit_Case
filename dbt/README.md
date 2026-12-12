# dbt CMMS audit warehouse

A small dbt project that turns the Python CMMS audit output into a governed warehouse layer: staging → quality flags → marts → tests. It exists to close the “dbt / warehouse modeling” gap for data engineering roles without pretending a local DuckDB run is Snowflake production.

## Data flow

```
data/sample_cmms_export.csv
        │
        ▼
CMMS_Import_Audit_Case (Python)
  audit → out/repaired_rows.csv
        │
        ▼
dbt/seeds/cmms_repaired.csv
        │
        ▼
stg_cmms_events → int_event_quality → fct_engine_intervals
                                      ├── dim_engines
                                      ├── mart_audit_summary
                                      └── mart_quality_issues
```

The Python audit owns detection, repair, trust scoring, and the full issue taxonomy. dbt owns the warehouse model, the SQL tests, and the reproducible lineage. They are intentionally separate; this project does not re-implement the detector in SQL.

![dbt lineage](docs/lineage.png)

## Models

| Model | Layer | What it does |
|---|---|---|
| `stg_cmms_events` | staging | Casts dates and numerics, trims IDs, recalculates `days_on_wing`, builds an exact `event_key`. Keeps rows with missing dates visible. |
| `int_event_quality` | intermediate | Flags negative intervals, TSN/CSN inversion, missing critical fields, missing TSN/CSN, and exact-key duplicates. |
| `fct_engine_intervals` | mart | Event-level fact with `is_interval_math_ready`. The flag excludes missing critical fields, negative intervals, TSN/CSN inversion, and exact-key duplicates. |
| `dim_engines` | mart | One row per engine: event count, part count, date range, average days, audit-level breakdown. |
| `mart_audit_summary` | mart | Pass / warn / fail distribution. |
| `mart_quality_issues` | mart | Three interval-level checks the warehouse must preserve: negative interval, TSN inverted, CSN inverted. |

## Run

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
dbt seed --profiles-dir .
dbt build --profiles-dir .
dbt docs generate --profiles-dir .
```

`profiles.yml` uses DuckDB at `data/cmms.duckdb`; override with `DBT_DUCKDB_PATH` if needed. No cloud credentials are required.

## What passed

`dbt build` on 2026-12-12:

- `PASS=31` = 24 data tests + 6 models + 1 seed; `WARN=0 ERROR=0 SKIP=0`
- 141 rows, 60 engines, 7 part positions
- `is_interval_math_ready = 106` — the same usable count as the Python audit
- audit levels: `pass 77 / warn 35 / fail 29`
- interval flags: `negative 5 / TSN inverted 8 / CSN inverted 5`
- exact-key duplicates: 26 rows share a key with an earlier row; 18 of them sit in the otherwise-valid set, so excluding them moves `124 → 106`
- evidence rows: `B-6059 · HPT-03` = 15 days, pass; `B-6036 · HPT-05` = -13 days, fail

The 106 match is the point: dbt can reproduce the warehouse-level usable count without re-running the Python detector.

## Tests

| Test | What it asserts |
|---|---|
| `assert_row_count` | 141 rows, no silent drop |
| `assert_engine_count` | 60 distinct engines |
| `assert_part_count` | 7 distinct part positions |
| `assert_audit_level_counts` | pass 77 / warn 35 / fail 29 |
| `assert_quality_counts` | negative 5 / TSN 8 / CSN 5 |
| `assert_days_match` | recalculated days equal audit days where audit days exist |
| `assert_days_present_when_dated` | dated rows have a calculated interval |
| `assert_event_key_complete` | dated rows have an event key |
| `assert_missing_dates_not_math_ready` | missing dates never enter interval math |
| `assert_pass_rows_valid` | pass rows with both dates have no negative/TSN/CSN/critical flag |
| `assert_interval_math_ready_count` | exactly 106 math-ready rows |
| `assert_b6059` | B-6059 is 15 days and pass |
| `assert_b6036` | B-6036 is -13 days and fail |

## What this does not prove

- It is **dbt-duckdb**, not dbt-Snowflake. The model SQL is portable, but warehouse-specific performance, clustering, and permissions are not tested.
- No Airflow/Dagster orchestration, incremental models, or snapshots yet.
- The seed is the audit output, not a live source-system extract. The Python audit is still the system of record for detection.
- The 106 count is a warehouse gate, not the audit’s 69.5 trust score. Trust scoring stays in Python.

## Next

1. Add an incremental `fct_engine_intervals` model with a watermark on `off_date`.
2. Add a Snowflake profile skeleton (no credentials) and a `dbt build --target snowflake` CI job behind a secret.
3. Wrap `dbt build` in an Airflow DAG with a failure callback.
