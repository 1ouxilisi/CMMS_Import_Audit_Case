# Dagster orchestration

A four-op Dagster job around the same pipeline the CLI runs:

```
audit_op -> seed_op -> dbt_build_op -> parity_op
```

`dbt_build_op` runs `dbt seed` and then `dbt build` twice, and retries transient failures up to twice (`RetryPolicy(max_retries=2)`); `parity_op` reuses `scripts/run_pipeline.py`'s parity gate and fails the job if the two layers disagree. `daily_schedule` defines a 02:00 Asia/Shanghai run, and `defs = Definitions(jobs=[...], schedules=[...])` makes both discoverable by a Dagster instance.

This is a **local orchestration contract with an operational definition**, not a production deployment. It proves the steps are separable and observable, the retry policy actually recovers a transient failure, and the schedule fields are valid. It does not run a Dagster daemon, so nothing ticks the schedule; `deploy_smoke` starts and stops it through a temporary Dagster instance, which proves the schedule is discoverable and controllable, not that it fires on a cron.

## Run

```bash
pip install -r orchestration/requirements.txt
python -m orchestration.run_job
python -m orchestration.verify
python -m orchestration.deploy_smoke
```

The job uses a fresh `out/pipeline/cmms.duckdb`. It expects `dbt` on `PATH`, or `DBT_BIN` to point at the dbt executable.

## What it does not prove

- No Dagster daemon, sensor, persistent run storage, or cron tick; `daily_schedule` can be registered and started, but it is stopped after the smoke test.
- Retry is proven with an in-process probe, not a production incident.
- No cloud warehouse; it is still dbt-duckdb.
- The ops call the same Python functions as the CLI, so this is orchestration, not a second implementation.
