#!/usr/bin/env python3
"""Run the CMMS audit -> dbt seed -> dbt build -> parity gate pipeline.

This is an integration gate, not an orchestrator. It proves the Python audit
output can drive the dbt warehouse layer and that both layers agree on the
usable-row gate. With --repeat 2 it also proves the incremental fact is
idempotent: the second build must not duplicate or drop rows.

Local run:
    DBT_BIN=/path/to/dbt DBT_PYTHON=/path/to/python python3 scripts/run_pipeline.py --repeat 2

CI runs it after installing the root package and dbt/requirements.txt.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIT_CLI = ROOT / "src" / "cli.py"
SAMPLE = ROOT / "data" / "sample_cmms_export.csv"
SEED = ROOT / "dbt" / "seeds" / "cmms_repaired.csv"
OUT_DIR = ROOT / "out" / "pipeline"
DBT_DIR = ROOT / "dbt"

SEED_HEADERS = {
    "eng": "engine_id",
    "pn": "part_id",
    "off": "off_date",
    "on": "on_date",
    "tsn_off": "tsn_off",
    "tsn_on": "tsn_on",
    "csn_off": "csn_off",
    "csn_on": "csn_on",
    "days": "days_on_wing",
    "level": "audit_level",
}


def fail(message: str) -> "NoReturn":
    print(f"PIPELINE FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def run(command: list[str], cwd: Path, env: dict[str, str], label: str) -> str:
    print(f"\n[{label}] $ {' '.join(command)}")
    started = time.perf_counter()
    proc = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
    )
    elapsed = time.perf_counter() - started
    if proc.returncode != 0:
        print(proc.stdout[-4000:])
        print(proc.stderr[-4000:], file=sys.stderr)
        fail(f"{label} exited {proc.returncode} after {elapsed:.1f}s")
    print(f"[{label}] ok in {elapsed:.1f}s")
    return proc.stdout


def convert_seed(source: Path, target: Path) -> int:
    with source.open(newline="", encoding="utf-8-sig") as src:
        reader = csv.reader(src)
        try:
            headers = next(reader)
        except StopIteration:
            fail("repaired_rows.csv is empty")
        mapped = [SEED_HEADERS.get(header.strip(), header.strip()) for header in headers]
        expected = list(SEED_HEADERS.values())
        if mapped != expected:
            fail(f"unexpected repaired_rows headers: {mapped}; expected {expected}")
        rows = list(reader)

    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as dst:
        writer = csv.writer(dst)
        writer.writerow(expected)
        writer.writerows(rows)
    return len(rows)


def query_duckdb(db_path: Path, python_bin: str) -> dict[str, object]:
    code = """
import json
import duckdb
import sys

con = duckdb.connect(sys.argv[1], read_only=True)
total = con.execute("select count(*) from fct_engine_intervals").fetchone()[0]
unique_uids = con.execute(
    "select count(distinct event_uid) from fct_engine_intervals"
).fetchone()[0]
math_ready = con.execute(
    "select count(*) from fct_engine_intervals where is_interval_math_ready"
).fetchone()[0]
b6059 = con.execute(
    "select calculated_days_on_wing, is_interval_math_ready from fct_engine_intervals "
    "where engine_id = 'B-6059' and part_id = 'HPT-03' limit 1"
).fetchone()
b6036 = con.execute(
    "select calculated_days_on_wing, is_interval_math_ready from fct_engine_intervals "
    "where engine_id = 'B-6036' and part_id = 'HPT-05' limit 1"
).fetchone()
print(json.dumps({
    "total": total,
    "unique_uids": unique_uids,
    "math_ready": math_ready,
    "b6059": {"days": b6059[0], "ready": bool(b6059[1])} if b6059 else None,
    "b6036": {"days": b6036[0], "ready": bool(b6036[1])} if b6036 else None,
}))
"""
    proc = subprocess.run(
        [python_bin, "-c", code, str(db_path)],
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        print(proc.stderr[-4000:], file=sys.stderr)
        fail("duckdb parity query failed")
    return json.loads(proc.stdout.strip().splitlines()[-1])


def parity_failures(summary: dict[str, object], warehouse: dict[str, object]) -> list[str]:
    failures: list[str] = []
    if warehouse["total"] != summary["rows"]:
        failures.append(f"row count mismatch: audit {summary['rows']} vs dbt {warehouse['total']}")
    if warehouse["unique_uids"] != warehouse["total"]:
        failures.append(
            f"event_uid is not unique: {warehouse['unique_uids']} distinct for {warehouse['total']} rows"
        )
    if warehouse["math_ready"] != summary["usable"]:
        failures.append(
            f"usable mismatch: audit {summary['usable']} vs dbt {warehouse['math_ready']}"
        )
    if summary["swap_detected"] is not True:
        failures.append("audit did not detect the expected global swap")
    if not warehouse["b6059"] or not warehouse["b6059"]["ready"] or warehouse["b6059"]["days"] != 15:
        failures.append(f"B-6059 evidence mismatch: {warehouse['b6059']}")
    if not warehouse["b6036"] or warehouse["b6036"]["ready"]:
        failures.append(f"B-6036 counter-example mismatch: {warehouse['b6036']}")
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", action="store_true", help="keep the existing out/pipeline directory")
    parser.add_argument(
        "--repeat",
        type=int,
        default=1,
        metavar="N",
        help="run dbt build N times and assert the incremental result is idempotent",
    )
    args = parser.parse_args()
    if args.repeat < 1:
        fail("--repeat must be at least 1")

    if not SAMPLE.exists():
        fail(f"sample not found: {SAMPLE}")
    if not AUDIT_CLI.exists():
        fail(f"audit CLI not found: {AUDIT_CLI}")

    dbt_bin = os.environ.get("DBT_BIN") or shutil.which("dbt")
    if not dbt_bin:
        fail("dbt not found; install dbt/requirements.txt or set DBT_BIN")

    dbt_python = os.environ.get("DBT_PYTHON") or sys.executable

    if not args.keep and OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src"), env.get("PYTHONPATH", "")]
    ).rstrip(os.pathsep)

    run(
        [
            sys.executable,
            str(AUDIT_CLI),
            str(SAMPLE),
            "--out",
            str(OUT_DIR),
            "--name",
            "pipeline",
            "--lang",
            "en",
        ],
        ROOT,
        env,
        "audit",
    )

    summary_path = OUT_DIR / "summary.json"
    if not summary_path.exists():
        fail("audit did not write summary.json")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    for key in ("rows", "trust_score", "usable", "swap_detected"):
        if key not in summary:
            fail(f"summary.json is missing {key}")

    seed_rows = convert_seed(OUT_DIR / "repaired_rows.csv", SEED)
    print(f"\n[seed] wrote {seed_rows} rows to {SEED.relative_to(ROOT)}")

    db_path = OUT_DIR / "cmms.duckdb"
    dbt_env = os.environ.copy()
    dbt_env["DBT_DUCKDB_PATH"] = str(db_path)
    dbt_env["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"
    run([dbt_bin, "seed", "--profiles-dir", ".", "--no-use-colors"], DBT_DIR, dbt_env, "dbt seed")
    run([dbt_bin, "build", "--profiles-dir", ".", "--no-use-colors"], DBT_DIR, dbt_env, "dbt build")

    warehouse = query_duckdb(db_path, dbt_python)

    checks = {
        "audit_rows": summary["rows"],
        "dbt_rows": warehouse["total"],
        "dbt_unique_uids": warehouse["unique_uids"],
        "audit_usable": summary["usable"],
        "dbt_math_ready": warehouse["math_ready"],
        "swap_detected": summary["swap_detected"],
        "b6059": warehouse["b6059"],
        "b6036": warehouse["b6036"],
        "repeat_builds": args.repeat,
    }

    failures = parity_failures(summary, warehouse)

    second = None
    if args.repeat > 1:
        for build_no in range(2, args.repeat + 1):
            run(
                [dbt_bin, "build", "--profiles-dir", ".", "--no-use-colors"],
                DBT_DIR,
                dbt_env,
                f"dbt build (repeat {build_no})",
            )
            second = query_duckdb(db_path, dbt_python)
            for key in ("total", "unique_uids", "math_ready", "b6059", "b6036"):
                if second[key] != warehouse[key]:
                    failures.append(
                        f"repeat build changed {key}: first={warehouse[key]} second={second[key]}"
                    )
            print(f"[repeat] rows={second['total']} unique_uids={second['unique_uids']} "
                  f"math_ready={second['math_ready']}")

    checks["second_pass"] = second
    result = {
        "ok": not failures,
        "checks": checks,
        "failures": failures,
    }
    (OUT_DIR / "pipeline_result.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("\n=== pipeline parity ===")
    print(f"audit rows         {summary['rows']}")
    print(f"dbt rows           {warehouse['total']}")
    print(f"dbt unique uids    {warehouse['unique_uids']}")
    print(f"audit usable       {summary['usable']}")
    print(f"dbt math-ready     {warehouse['math_ready']}")
    print(f"B-6059             {warehouse['b6059']}")
    print(f"B-6036             {warehouse['b6036']}")
    if second:
        print(f"repeat {args.repeat} rows   {second['total']}")
        print(f"repeat {args.repeat} usable {second['math_ready']}")

    if failures:
        for failure in failures:
            print(f"FAIL  {failure}", file=sys.stderr)
        return 1

    print(f"\nPIPELINE PASS: audit -> seed -> dbt build -> parity gate (repeat={args.repeat})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
