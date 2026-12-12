# Dagster orchestration

A four-op Dagster job around the same pipeline the CLI runs:

```
audit_op -> seed_op -> dbt_build_op -> parity_op
```

`dbt_build_op` runs `dbt seed` and then `dbt build` twice, and retries transient failures up to twice (`RetryPolicy(max_retries=2)`); `parity_op` reuses `scripts/run_pipeline.py`'s parity gate and fails the job if the two layers disagree. `daily_schedule` defines a 02:00 Asia/Shanghai run.

This is a **local orchestration contract with an operational definition**, not a production deployment. It proves the steps are separable and observable, the retry policy actually recovers a transient failure, and the schedule fields are valid. It does not run a Dagster daemon, so nothing ticks the schedule.

## Run

```bash
pip install -r orchestration/requirements.txt
python -m orchestration.run_job
python -m orchestration.verify
```

The job uses a fresh `out/pipeline/cmms.duckdb`. It expects `dbt` on `PATH`, or `DBT_BIN` to point at the dbt executable.

## What it does not prove

- No Dagster daemon, sensor, run storage, or deployed schedule; `daily_schedule` is only a definition.
- Retry is proven with an in-process probe, not a production incident.
- No cloud warehouse; it is still dbt-duckdb.
- The ops call the same Python functions as the CLI, so this is orchestration, not a second implementation.
