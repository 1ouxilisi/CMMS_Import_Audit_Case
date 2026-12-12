"""Execute the Dagster job in-process and exit non-zero on failure."""
from orchestration.dagster_job import cmms_pipeline_job


if __name__ == "__main__":
    result = cmms_pipeline_job.execute_in_process(raise_on_error=False)
    if not result.success:
        raise SystemExit(1)
    print("DAGSTER JOB PASS: audit -> seed -> dbt build x2 -> parity gate")
