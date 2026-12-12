"""Verify the orchestration contract: schedule fields and retry behavior."""
from __future__ import annotations

import logging

from dagster import RetryPolicy, job, op

from orchestration.dagster_job import cmms_pipeline_job, daily_schedule, dbt_build_op

EXPECTED_CRON = "0 2 * * *"
EXPECTED_TZ = "Asia/Shanghai"


def main() -> int:
    assert daily_schedule.cron_schedule == EXPECTED_CRON, daily_schedule.cron_schedule
    assert daily_schedule.execution_timezone == EXPECTED_TZ
    assert daily_schedule.job_name == cmms_pipeline_job.name

    policy = dbt_build_op.retry_policy
    assert isinstance(policy, RetryPolicy), policy
    assert policy.max_retries == 2, policy.max_retries

    calls = {"n": 0}

    @op(retry_policy=RetryPolicy(max_retries=2, delay=0))
    def flaky_op() -> str:
        calls["n"] += 1
        if calls["n"] < 2:
            raise RuntimeError("transient")
        return "ok"

    @job
    def retry_probe_job() -> None:
        flaky_op()

    logging.disable(logging.CRITICAL)
    try:
        result = retry_probe_job.execute_in_process(raise_on_error=False)
    finally:
        logging.disable(logging.NOTSET)
    assert result.success, "retry probe did not recover"
    assert calls["n"] == 2, calls["n"]

    print(
        "ORCHESTRATION CONTRACT PASS: "
        f"cron={daily_schedule.cron_schedule} tz={daily_schedule.execution_timezone} "
        f"retries={policy.max_retries} retry_probe_attempts={calls['n']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
