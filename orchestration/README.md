# Dagster orchestration

A four-op Dagster job around the same pipeline the CLI runs:

```
audit_op -> seed_op -> dbt_build_op -> parity_op
```

`dbt_build_op` runs `dbt seed` and then `dbt build` twice; `parity_op` reuses `scripts/run_pipeline.py`'s parity gate and fails the job if the two layers disagree.

This is a **local orchestration contract**, not a production scheduler. It proves the steps are separable and observable; it does not add schedules, retries, sensors, or a Dagster deployment.

## Run

```bash
pip install -r orchestration/requirements.txt
python -m orchestration.run_job
```

The job uses a fresh `out/pipeline/cmms.duckdb`. It expects `dbt` on `PATH`, or `DBT_BIN` to point at the dbt executable.

## What it does not prove

- No Dagster daemon, schedule, sensor, or run storage.
- No cloud warehouse; it is still dbt-duckdb.
- The ops call the same Python functions as the CLI, so this is orchestration, not a second implementation.
