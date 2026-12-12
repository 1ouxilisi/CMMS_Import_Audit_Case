#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scale benchmark for the CMMS import audit CLI.

Generates synthetic exports with the same schema as the sample, runs the
CLI as a subprocess, and records wall time and peak RSS.

Usage:
    python3 benchmark/scale.py
    python3 benchmark/scale.py --sizes 141,1410,14100
"""
import argparse
import csv
import json
import random
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample_cmms_export.csv"
TMP = ROOT / "benchmark" / "tmp"

HEADER = [
    "发动机号", "件号/模块号", "拆下日期", "装上日期",
    "拆下时TSN(小时)", "拆下时CSN(循环)", "装上时TSN(小时)", "装上时CSN(循环)", "备注",
]


def generate(path, n, seed=7):
    rng = random.Random(seed + n)
    engines = max(60, min(n // 2, 50_000))
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["synthetic CMMS export"])
        w.writerow(["one row = one removal/install pair; columns are swapped on purpose"])
        w.writerow(HEADER)
        for i in range(n):
            eng = "B-%05d" % (6001 + i % engines)
            pn = "HPT-%02d" % (i % 7 + 1)
            off = date(2025, 1, 1) + timedelta(days=rng.randint(40, 360))
            on = off - timedelta(days=rng.randint(5, 60))
            csn_on = rng.randint(50, 4000)
            csn_off = csn_on + rng.randint(20, 300)
            tsn_on = round(csn_on * 1.9, 1)
            tsn_off = round(csn_off * 1.9, 1)
            # The raw export has the off/on and TSN/CSN pairs swapped.
            w.writerow([
                eng, pn, on.isoformat(), off.isoformat(),
                tsn_on, csn_on, tsn_off, csn_off, "synthetic",
            ])


def run_one(csv_path, out_dir, name):
    cmd = [
        sys.executable, str(ROOT / "src" / "cli.py"), str(csv_path),
        "--out", str(out_dir), "--name", name, "--lang", "en",
    ]
    t0 = time.perf_counter()
    p = psutil.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    peak = 0
    while p.poll() is None:
        try:
            peak = max(peak, p.memory_info().rss)
        except psutil.Error:
            pass
        time.sleep(0.05)
    stdout, stderr = p.communicate()
    elapsed = time.perf_counter() - t0
    if p.returncode != 0:
        raise RuntimeError(f"CLI failed for {csv_path}: {stderr[-800:]}")
    summary = json.load(open(out_dir / "summary.json", encoding="utf-8"))
    return {
        "rows": summary["rows"],
        "seconds": round(elapsed, 2),
        "peak_rss_mb": round(peak / 1024 / 1024, 1),
        "swap_detected": summary["swap_detected"],
        "raw_trust": summary["raw_metrics"]["trust"],
        "repaired_trust": summary["repaired_metrics"]["trust"],
        "usable": summary["usable"],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sizes", default="141,1410,14100,141000")
    args = ap.parse_args()
    sizes = [int(s) for s in args.sizes.split(",") if s.strip()]
    TMP.mkdir(parents=True, exist_ok=True)

    results = []
    for n in sizes:
        if n == 141:
            csv_path = SAMPLE
            name = "sample_141"
        else:
            csv_path = TMP / f"scale_{n}.csv"
            generate(csv_path, n)
            name = f"scale_{n}"
        out_dir = TMP / f"out_{n}"
        out_dir.mkdir(parents=True, exist_ok=True)
        r = run_one(csv_path, out_dir, name)
        r["source"] = "sample" if n == 141 else "synthetic"
        results.append(r)
        print("{rows:>7} rows  {seconds:>6.2f}s  {peak_rss_mb:>6.1f} MB  "
              "detected={swap_detected}  raw={raw_trust}  repaired={repaired_trust}  usable={usable}".format(**r))

    with open(ROOT / "benchmark" / "results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\nwrote {ROOT / 'benchmark' / 'results.json'}")


if __name__ == "__main__":
    main()
