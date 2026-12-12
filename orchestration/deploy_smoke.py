"""Smoke-test the schedule against a real Dagster instance.

This does not run a daemon. It creates a temporary DAGSTER_HOME, starts the
daily schedule through the Dagster CLI, asserts it is RUNNING, then stops it.
That proves the job/schedule is discoverable and controllable by an instance,
not only an in-process definition.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEDULE = "daily_cmms_pipeline"


def _dagster_bin() -> str:
    binary = os.environ.get("DAGSTER_BIN") or shutil.which("dagster")
    if not binary:
        raise RuntimeError("dagster not found; install orchestration/requirements.txt or set DAGSTER_BIN")
    return binary


def _run(binary: str, args: list[str], env: dict[str, str]) -> str:
    proc = subprocess.run(
        [binary, *args],
        cwd=ROOT,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=90,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"{' '.join(args)} failed:\n{proc.stdout[-2000:]}")
    return proc.stdout


def main() -> int:
    binary = _dagster_bin()
    with tempfile.TemporaryDirectory(prefix="cmms-dagster-") as home:
        home_path = Path(home)
        (home_path / "dagster.yaml").write_text(
            f"""storage:
  sqlite:
    base_dir: {home_path / 'storage'}
scheduler:
  module: dagster.core.scheduler
  class: DagsterDaemonScheduler
run_coordinator:
  module: dagster.core.run_coordinator
  class: QueuedRunCoordinator
run_launcher:
  module: dagster.core.launcher
  class: DefaultRunLauncher
""",
            encoding="utf-8",
        )
        (home_path / "workspace.yaml").write_text(
            "load_from:\n  - python_module: orchestration.dagster_job\n",
            encoding="utf-8",
        )

        env = os.environ.copy()
        env["DAGSTER_HOME"] = str(home_path)
        env["PYTHONPATH"] = os.pathsep.join(
            [str(ROOT), env.get("PYTHONPATH", "")]
        ).rstrip(os.pathsep)
        env["NO_COLOR"] = "1"
        workspace = str(home_path / "workspace.yaml")

        def cmd(*parts: str) -> list[str]:
            return ["schedule", *parts, "-w", workspace]

        listed = _run(binary, cmd("list"), env)
        assert SCHEDULE in listed and "STOPPED" in listed, listed[-1500:]

        started = _run(binary, cmd("start", SCHEDULE), env)
        assert f"Started schedule {SCHEDULE}" in started, started[-1500:]

        running = _run(binary, cmd("list"), env)
        assert f"Schedule: {SCHEDULE} [RUNNING]" in running, running[-1500:]

        stopped = _run(binary, cmd("stop", SCHEDULE), env)
        assert f"Stopped schedule {SCHEDULE}" in stopped, stopped[-1500:]

    print(f"DAGSTER SCHEDULE PASS: {SCHEDULE} registered, started, and stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
