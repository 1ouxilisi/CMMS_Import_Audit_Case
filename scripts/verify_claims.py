#!/usr/bin/env python3
"""Re-check every headline number in the README from source data.

The verifier runs the sample audit with the full 500-resample bootstrap and
5-fold engine holdout, re-runs both negative controls, and compares the result
with the claims used in the case study, portfolio and application kit.

It does not read cached output. A changed headline number fails the command.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cmms_audit.cli import build_summary  # noqa: E402
from cmms_audit import fleet_intel as fi  # noqa: E402


CHECKS: list[tuple[str, object, object, bool]] = []
EPS = 0.001


def close(actual: object, expected: object) -> bool:
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(close(a, e) for a, e in zip(actual, expected))
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        return abs(float(actual) - float(expected)) <= EPS
    return actual == expected


def check(label: str, actual: object, expected: object) -> None:
    CHECKS.append((label, expected, actual, close(actual, expected)))


def read_rows(path: Path, swap: bool) -> list[dict]:
    df, _, _ = fi.read_any(str(path))
    mapping = fi.map_columns(df)
    return fi.build(df, mapping, swap=swap)


def main() -> int:
    sample = ROOT / "data" / "sample_cmms_export.csv"
    summary, _, repaired_rows = build_summary(
        str(sample), name="verify", bootstrap=500, holdout=5
    )

    # Sample shape and headline result
    check("sample rows", summary["rows"], 141)
    check("unique events", summary["unique_events"], 117)
    check("engines", summary["engines"], 60)
    check("part positions", summary["part_positions"], 7)
    check("swap detected", summary["swap_detected"], True)
    check("raw trust", summary["raw_metrics"]["trust"], 4.3)
    check("raw pass", summary["raw_metrics"]["pass"], 3)
    check("raw warn", summary["raw_metrics"]["warn"], 5)
    check("raw fail", summary["raw_metrics"]["fail"], 133)
    check("raw usable", summary["raw_metrics"]["usable"], 5)
    check("repaired trust", summary["repaired_metrics"]["trust"], 69.5)
    check("repaired pass", summary["repaired_metrics"]["pass"], 77)
    check("repaired warn", summary["repaired_metrics"]["warn"], 35)
    check("repaired fail", summary["repaired_metrics"]["fail"], 29)
    check("repaired usable", summary["repaired_metrics"]["usable"], 106)
    check("date inversion", summary["inversion"]["date_rate"], 0.939)
    check("TSN inversion", summary["inversion"]["tsn_rate"], 0.938)
    issue_order = ["性能参数缺失", "日期倒置", "TSN 倒挂", "CSN 倒挂", "关键字段缺失", "重复记录", "区间重叠"]
    check(
        "issue counts (perf/date/tsn/csn/key/dup/overlap)",
        "/".join(str(summary["issue_counts"][k]) for k in issue_order),
        "42/5/8/5/3/21/18",
    )

    # Evidence rows: one repair, one deliberate counter-example
    evidence = {(r["eng"], r["pn"]): r for r in repaired_rows}
    b6059 = evidence[("B-6059", "HPT-03")]
    check("B-6059 level", b6059["level"], "pass")
    check("B-6059 off", str(b6059["off"]), "2025-03-25")
    check("B-6059 on", str(b6059["on"]), "2025-03-10")
    check("B-6059 TSN off", b6059["tsn_off"], 498.4)
    check("B-6059 TSN on", b6059["tsn_on"], 407.9)
    check("B-6059 days", b6059["days"], 15)

    raw_rows = {(r["eng"], r["pn"]): r for r in read_rows(sample, swap=False)}
    b6036_raw = raw_rows[("B-6036", "HPT-05")]
    b6036_repaired = evidence[("B-6036", "HPT-05")]
    check("B-6036 raw level", b6036_raw["level"], "pass")
    check("B-6036 repaired level", b6036_repaired["level"], "fail")
    check("B-6036 repaired days", b6036_repaired["days"], -13)

    # Uncertainty and transfer checks
    boot = summary["bootstrap"]
    check("bootstrap resamples", boot["n_boot"], 500)
    check("bootstrap clusters", boot["clusters"], 60)
    check("bootstrap seed", boot["seed"], 17)
    check("bootstrap trust CI", boot["repaired_trust_ci95"], [64.1, 75.2])
    check("bootstrap usable CI", boot["repaired_usable_ci95"], [98, 112])
    check("bootstrap gain CI", boot["trust_gain_ci95"], [56.8, 73.8])
    check("bootstrap positive share", boot["trust_gain_positive_share"], 1.0)

    hold = summary["holdout"]
    check("holdout folds", hold["folds"], 5)
    check("holdout detected folds", hold["detected_folds"], 5)
    check("holdout positive trust folds", hold["positive_trust_folds"], 5)
    check("holdout positive usable folds", hold["positive_usable_folds"], 5)
    check("holdout trust median", hold["trust_gain_median"], 63.4)
    check("holdout trust min", hold["trust_gain_min"], 60.7)
    check("holdout trust max", hold["trust_gain_max"], 73.9)
    check("holdout usable min", hold["usable_gain_min"], 18)
    check("holdout usable max", hold["usable_gain_max"], 21)

    # Negative controls
    repaired_control, _, _ = build_summary(
        str(ROOT / "data" / "repaired_control.csv"), name="repaired-control"
    )
    check("repaired control swap", repaired_control["swap_detected"], False)
    check("repaired control trust", repaired_control["trust_score"], 69.5)
    check("repaired control usable", repaired_control["usable"], 106)
    check("repaired control date inversion", repaired_control["inversion"]["date_rate"], 0.038)
    check("repaired control TSN inversion", repaired_control["inversion"]["tsn_rate"], 0.062)

    dirty_control, _, _ = build_summary(
        str(ROOT / "data" / "no_swap_control.csv"), name="no-swap-control"
    )
    check("dirty control swap", dirty_control["swap_detected"], False)
    check("dirty control trust", dirty_control["trust_score"], 59.4)
    check("dirty control usable", dirty_control["usable"], 92)
    check("dirty control date inversion", dirty_control["inversion"]["date_rate"], 0.173)
    check("dirty control TSN inversion", dirty_control["inversion"]["tsn_rate"], 0.194)

    width = max(len(label) for label, _, _, _ in CHECKS)
    print(f"{'CLAIM'.ljust(width)}  {'EXPECTED':<18}  {'ACTUAL':<18}  RESULT")
    print("-" * (width + 48))
    for label, expected, actual, ok in CHECKS:
        print(f"{label.ljust(width)}  {str(expected):<18}  {str(actual):<18}  {'PASS' if ok else 'FAIL'}")

    passed = sum(1 for *_, ok in CHECKS if ok)
    print("-" * (width + 48))
    print(f"VERIFY {'PASS' if passed == len(CHECKS) else 'FAIL'} ({passed}/{len(CHECKS)} claims)")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
