"""Dagster job for the CMMS audit -> dbt -> parity pipeline.

The job is deliberately small: four ops, one dependency chain, and the same
parity gate the CLI uses. The dbt build op retries transient failures up to
twice, and `daily_schedule` defines a 02:00 Asia/Shanghai run. The schedule is
a definition, not a deployed schedule: it needs a Dagster instance and daemon.
Run the job in-process with:

    python -m orchestration.run_job
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from typing import Any, Dict

from dagster import Definitions, RetryPolicy, ScheduleDefinition, job, op

from scripts import run_pipeline as pipeline


def _dbt_bin() -> str:
    dbt = os.environ.get("DBT_BIN") or shutil.which("dbt")
    if not dbt:
        raise RuntimeError("dbt not found; install dbt/requirements.txt or set DBT_BIN")
    return dbt


def _dbt_env() -> dict[str, str]:
    env = os.environ.copy()
    env["DBT_DUCKDB_PATH"] = str(pipeline.OUT_DIR / "cmms.duckdb")
    env["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"
    return env


def _dbt_python() -> str:
    return os.environ.get("DBT_PYTHON") or sys.executable


@op
def audit_op() -> Dict[str, Any]:
    if pipeline.OUT_DIR.exists():
        shutil.rmtree(pipeline.OUT_DIR)
    pipeline.OUT_DIR.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [str(pipeline.ROOT / "src"), env.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)
    pipeline.run(
        [
            sys.executable,
            str(pipeline.AUDIT_CLI),
            str(pipeline.SAMPLE),
            "--out",
            str(pipeline.OUT_DIR),
            "--name",
            "pipeline",
            "--lang",
            "en",
        ],
        pipeline.ROOT,
        env,
        "audit",
    )
    summary_path = pipeline.OUT_DIR / "summary.json"
    if not summary_path.exists():
        raise RuntimeError("audit did not write summary.json")
    return json.loads(summary_path.read_text(encoding="utf-8"))


@op
def seed_op(summary: Dict[str, Any]) -> Dict[str, Any]:
    rows = pipeline.convert_seed(
        pipeline.OUT_DIR / "repaired_rows.csv",
        pipeline.SEED,
    )
    print(f"[seed] wrote {rows} rows to {pipeline.SEED.relative_to(pipeline.ROOT)}")
    return summary


@op(retry_policy=RetryPolicy(max_retries=2, delay=1))
def dbt_build_op(summary: Dict[str, Any]) -> Dict[str, Any]:
    dbt = _dbt_bin()
    env = _dbt_env()
    pipeline.run(
        [dbt, "seed", "--profiles-dir", ".", "--no-use-colors"],
        pipeline.DBT_DIR,
        env,
        "dbt seed",
    )
    pipeline.run(
        [dbt, "build", "--profiles-dir", ".", "--no-use-colors"],
        pipeline.DBT_DIR,
        env,
        "dbt build",
    )
    first = pipeline.query_duckdb(pipeline.OUT_DIR / "cmms.duckdb", _dbt_python())
    pipeline.run(
        [dbt, "build", "--profiles-dir", ".", "--no-use-colors"],
        pipeline.DBT_DIR,
        env,
        "dbt build (repeat 2)",
    )
    second = pipeline.query_duckdb(pipeline.OUT_DIR / "cmms.duckdb", _dbt_python())
    if first != second:
        raise RuntimeError(f"repeat build changed the warehouse: {first} -> {second}")
    return {"summary": summary, "warehouse": second}


@op
def parity_op(payload: Dict[str, Any]) -> Dict[str, Any]:
    failures = pipeline.parity_failures(payload["summary"], payload["warehouse"])
    if failures:
        raise RuntimeError("; ".join(failures))
    return {
        "rows": payload["warehouse"]["total"],
        "math_ready": payload["warehouse"]["math_ready"],
        "b6059": payload["warehouse"]["b6059"],
        "b6036": payload["warehouse"]["b6036"],
    }


@job
def cmms_pipeline_job() -> None:
    parity_op(dbt_build_op(seed_op(audit_op())))


# Daily at 02:00 Asia/Shanghai. This is a definition, not a deployed schedule:
# a Dagster instance + daemon are required to actually tick it.
daily_schedule = ScheduleDefinition(
    job=cmms_pipeline_job,
    cron_schedule="0 2 * * *",
    execution_timezone="Asia/Shanghai",
    name="daily_cmms_pipeline",
    description="Run the CMMS audit -> dbt -> parity pipeline every day at 02:00 CST.",
)

# Repository-level definitions make the job and schedule discoverable by a
# Dagster instance / daemon. The schedule is still not started automatically.
defs = Definitions(jobs=[cmms_pipeline_job], schedules=[daily_schedule])
