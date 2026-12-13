#!/usr/bin/env python3
"""Decompose the swap gate into its three guards.

The audit accepts a whole-column swap only when:
  1. the date inversion rate clears 70%,
  2. the TSN inversion rate clears 50%, and
  3. the repaired trust score improves by more than 15 points.

This script shows which guard rejects each negative control, the margin at the
chosen gate, and why the trust-gain guard is not redundant. It is a descriptive
boundary check, not a calibration or a statistical test.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cmms_audit.cli import build_summary  # noqa: E402


CASES = {
    "sample": ROOT / "data" / "sample_cmms_export.csv",
    "repaired_control": ROOT / "data" / "repaired_control.csv",
    "no_swap_control": ROOT / "data" / "no_swap_control.csv",
}
DATE_GATE = 0.70
TSN_GATE = 0.50
MIN_TRUST_GAIN = 15.0
PERMISSIVE = 0.10


def metrics(path: Path) -> dict:
    summary, _, _ = build_summary(str(path), name="boundary")
    return {
        "date": float(summary["inversion"]["date_rate"]),
        "tsn": float(summary["inversion"]["tsn_rate"]),
        "gain": round(
            float(summary["repaired_metrics"]["trust"])
            - float(summary["raw_metrics"]["trust"]),
            1,
        ),
    }


def guards(m: dict, date_gate: float = DATE_GATE, tsn_gate: float = TSN_GATE) -> dict:
    return {
        "date": m["date"] >= date_gate,
        "tsn": m["tsn"] >= tsn_gate,
        "trust": m["gain"] > MIN_TRUST_GAIN,
    }


def accepted(m: dict, date_gate: float = DATE_GATE, tsn_gate: float = TSN_GATE) -> bool:
    return all(guards(m, date_gate, tsn_gate).values())


def main() -> int:
    values = {name: metrics(path) for name, path in CASES.items()}
    chosen = {name: guards(m) for name, m in values.items()}
    chosen_ok = accepted(values["sample"]) and not any(
        accepted(values[name]) for name in ("repaired_control", "no_swap_control")
    )

    print("chosen gate: date >= 0.70, TSN >= 0.50, trust gain > 15")
    print(f"{'case':18s} {'date':>6s} {'tsn':>6s} {'gain':>8s}  {'date':>5s} {'tsn':>5s} {'trust':>5s}  decision")
    for name, m in values.items():
        g = chosen[name]
        decision = "accept" if all(g.values()) else "reject"
        print(
            f"{name:18s} {m['date']:6.3f} {m['tsn']:6.3f} {m['gain']:8.1f}  "
            f"{'pass' if g['date'] else 'fail':>5s} {'pass' if g['tsn'] else 'fail':>5s} "
            f"{'pass' if g['trust'] else 'fail':>5s}  {decision}"
        )

    sample = values["sample"]
    print("\nmargins at the chosen gate")
    print(f"  sample date  +{sample['date'] - DATE_GATE:.3f} over 0.70")
    print(f"  sample TSN   +{sample['tsn'] - TSN_GATE:.3f} over 0.50")
    print(f"  sample gain  +{sample['gain'] - MIN_TRUST_GAIN:.1f} over 15")

    # The trust guard is doing real work: if it were removed and the inversion
    # gates were merely permissive, the dirty control would be accepted.
    permissive = {name: guards(m, PERMISSIVE, PERMISSIVE) for name, m in values.items()}
    dirty_inversion_only = permissive["no_swap_control"]["date"] and permissive["no_swap_control"]["tsn"]
    print("\nwhy the trust guard is not redundant")
    print(f"  at a permissive 0.10 / 0.10 inversion-only gate, dirty control would pass: {dirty_inversion_only}")
    print("  with the 15-point trust-gain guard, dirty control is rejected")
    print(f"  dirty control trust gain: {values['no_swap_control']['gain']:+.1f}")

    print(f"\nBOUNDARY {'PASS' if chosen_ok else 'FAIL'}")
    return 0 if chosen_ok and dirty_inversion_only else 1


if __name__ == "__main__":
    raise SystemExit(main())
