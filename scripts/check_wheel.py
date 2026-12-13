#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify the built wheel: version, namespace, entry points and sample run.

Run this with the Python from a clean venv that has the wheel installed:

    python3 -m venv /tmp/wheel-check
    /tmp/wheel-check/bin/pip install dist/*.whl
    /tmp/wheel-check/bin/python scripts/check_wheel.py
"""
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
match = re.search(r'^version = "([^"]+)"', TEXT, re.MULTILINE)
if not match:
    raise SystemExit("cannot read version from pyproject.toml")
expected = match.group(1)

import cmms_audit  # noqa: E402

if cmms_audit.__version__ != expected:
    raise SystemExit(f"version mismatch: wheel {cmms_audit.__version__} != pyproject {expected}")

for name in ("cli", "fleet_intel", "scorecard", "report_html"):
    if importlib.util.find_spec(name) is not None:
        raise SystemExit(f"unexpected top-level module installed: {name}")

out = Path(tempfile.mkdtemp(prefix="cmms-wheel-check-"))
exe = Path(sys.executable).with_name("cmms-audit")
if not exe.exists():
    exe = exe.with_suffix(".exe")
if not exe.exists():
    raise SystemExit(f"console script not found next to {sys.executable}")

cmd = [
    str(exe),
    str(ROOT / "data/sample_cmms_export.csv"),
    "--out",
    str(out),
    "--name",
    "sample",
]
proc = subprocess.run(cmd, capture_output=True, text=True)
if proc.returncode != 0:
    sys.stderr.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    raise SystemExit(f"sample run failed with exit {proc.returncode}")

summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
checks = {
    "rows": 141,
    "unique_events": 117,
    "trust_score": 69.5,
    "usable": 106,
}
for key, value in checks.items():
    if summary.get(key) != value:
        raise SystemExit(f"{key}: expected {value}, got {summary.get(key)}")

for name in ("issues.csv", "repaired_rows.csv", "report.html", "report.md"):
    if not (out / name).exists():
        raise SystemExit(f"missing output: {name}")

print(
    f"WHEEL CHECK PASS: cmms_audit {cmms_audit.__version__}, "
    f"rows={summary['rows']}, trust={summary['trust_score']}, usable={summary['usable']}"
)
