#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI for the CMMS import audit case study.

Usage:
    python3 src/cli.py data/sample_cmms_export.csv --out out --name sample
    python3 src/cli.py data/sample_cmms_export.csv --lang zh
"""
import argparse
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fleet_intel as fi  # noqa: E402
import report_html  # noqa: E402


def build_summary(path, name=None, schema=None, bootstrap=0, holdout=0):
    df, kind, header_idx = fi.read_any(str(path))
    aliases = fi.load_aliases(schema) if schema else None
    mapping = fi.map_columns(df, aliases=aliases)
    missing = [k for k in ("eng", "pn", "off") if k not in mapping]
    if missing:
        raise SystemExit(f"missing required columns: {missing}; mapped: {mapping}")

    raw_rows = fi.build(df, mapping, swap=False)
    raw_q = fi.quick_metrics(raw_rows)

    rep_rows = fi.build(df, mapping, swap=True)
    rep_q = fi.quick_metrics(rep_rows)
    detected, inversion = fi.detect_swap(raw_rows, rep_rows)

    rows = rep_rows if detected else raw_rows
    fv = fi.analyze(rows)
    fv["columns"] = mapping
    fv["header_row"] = header_idx + 1
    fv["swap_detected"] = detected
    fv["inversion"] = inversion
    fv["raw_metrics"] = raw_q
    fv["repaired_metrics"] = rep_q if detected else None
    boot = fi.paired_cluster_bootstrap(raw_rows, rep_rows, n_boot=bootstrap) if bootstrap and detected else None
    if boot:
        fv["bootstrap"] = boot
    hold = fi.engine_holdout(df, mapping, folds=holdout) if holdout else None
    if hold:
        fv["holdout"] = hold

    issue_counts = Counter(t for r in rows for t, _, _ in r["issues"])
    fail_rows = [r for r in rows if r["level"] == "fail"]
    summary = {
        "name": name or Path(path).stem,
        "file": Path(path).name,
        "format": "xlsx" if str(kind).lower() in ("xlsx", "xlsm") else "csv",
        "header_row": header_idx + 1,
        "columns": mapping,
        "rows": fv["rows"],
        "unique_events": fv["events"],
        "engines": fv["engines"],
        "part_positions": fv["pns"],
        "swap_detected": detected,
        "inversion": fv["inversion"],
        "raw_metrics": raw_q,
        "repaired_metrics": rep_q,
        "bootstrap": boot,
        "holdout": hold,
        "trust_score": fv["trust_score"],
        "pass": fv["pass"],
        "warn": fv["warn"],
        "fail": fv["fail"],
        "usable": fv["usable"],
        "issue_counts": dict(issue_counts),
        "sample_failures": [
            {
                "eng": r["eng"],
                "pn": r["pn"],
                "off": r["off"].isoformat() if r["off"] else None,
                "on": r["on"].isoformat() if r["on"] else None,
                "issues": [{"type": a, "level": b, "detail": c} for a, b, c in r["issues"]],
            }
            for r in fail_rows[:10]
        ],
    }
    return summary, fv, rows


def write_outputs(summary, fv, rows, out_dir, lang="en", name="sample"):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    report = fi.render_en(fv, name) if lang == "en" else fi.render(fv, name)
    with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as f:
        f.write(report + "\n")

    with open(os.path.join(out_dir, "report.html"), "w", encoding="utf-8") as f:
        f.write(report_html.render(summary, title=name))

    with open(os.path.join(out_dir, "issues.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["eng", "pn", "off", "on", "level", "issue_type", "issue_level", "detail"])
        for r in rows:
            for issue_type, issue_level, detail in r["issues"]:
                w.writerow([
                    r["eng"], r["pn"],
                    r["off"].isoformat() if r["off"] else "",
                    r["on"].isoformat() if r["on"] else "",
                    r["level"], issue_type, issue_level, detail,
                ])

    with open(os.path.join(out_dir, "repaired_rows.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["eng", "pn", "off", "on", "tsn_off", "tsn_on", "csn_off", "csn_on", "days", "level"])
        for r in rows:
            w.writerow([
                r["eng"], r["pn"],
                r["off"].isoformat() if r["off"] else "",
                r["on"].isoformat() if r["on"] else "",
                r["tsn_off"], r["tsn_on"], r["csn_off"], r["csn_on"],
                r["days"], r["level"],
            ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--out", default="out")
    ap.add_argument("--name", default=None)
    ap.add_argument("--lang", choices=["en", "zh"], default="en")
    ap.add_argument("--schema", default=None, help="JSON mapping canonical field -> custom header aliases")
    ap.add_argument("--bootstrap", type=int, default=0, help="paired engine-cluster bootstrap resamples (e.g. 500)")
    ap.add_argument("--holdout", type=int, default=0, help="engine-grouped k-fold holdout check (e.g. 5)")
    args = ap.parse_args()

    name = args.name or Path(args.file).stem
    summary, fv, rows = build_summary(args.file, name=name, schema=args.schema, bootstrap=args.bootstrap, holdout=args.holdout)
    write_outputs(summary, fv, rows, args.out, lang=args.lang, name=name)
    print(json.dumps({k: summary[k] for k in (
        "rows", "unique_events", "swap_detected", "trust_score", "usable",
        "pass", "warn", "fail", "issue_counts")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
