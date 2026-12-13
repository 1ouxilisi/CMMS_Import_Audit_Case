import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cmms_audit import fleet_intel as fi  # noqa: E402
from cmms_audit import report_html  # noqa: E402
from cmms_audit.cli import build_summary  # noqa: E402
from cmms_audit.scorecard import read_any  # noqa: E402

DATA = ROOT / "data" / "sample_cmms_export.csv"


def load_rows():
    df, kind, header_idx = read_any(str(DATA))
    mapping = fi.map_columns(df)
    return df, mapping, header_idx, fi.build(df, mapping, swap=False), fi.build(df, mapping, swap=True)


def test_reader_detects_preamble_and_columns():
    df, mapping, header_idx, _, _ = load_rows()
    assert header_idx == 2
    assert len(df.columns) == 9
    assert set(mapping) == {"eng", "pn", "off", "on", "tsn_off", "csn_off", "tsn_on", "csn_on", "note"}


def test_raw_and_repaired_metrics():
    summary, _, _ = build_summary(DATA, name="sample")
    assert summary["raw_metrics"]["trust"] == 4.3
    assert summary["raw_metrics"]["usable"] == 5
    assert summary["repaired_metrics"]["trust"] == 69.5
    assert summary["repaired_metrics"]["usable"] == 106
    assert summary["swap_detected"] is True


def test_inversion_rates_and_issue_counts():
    summary, _, _ = build_summary(DATA, name="sample")
    assert summary["inversion"]["date_rate"] == 0.939
    assert summary["inversion"]["tsn_rate"] == 0.938
    assert summary["issue_counts"] == {
        "性能参数缺失": 42,
        "日期倒置": 5,
        "TSN 倒挂": 8,
        "CSN 倒挂": 5,
        "关键字段缺失": 3,
        "重复记录": 21,
        "区间重叠": 18,
    }


def test_b6059_is_a_valid_repair_example():
    _, _, _, raw, rep = load_rows()
    a = next(r for r in raw if r["eng"] == "B-6059" and r["pn"] == "HPT-03")
    b = next(r for r in rep if r["eng"] == "B-6059" and r["pn"] == "HPT-03")
    assert a["level"] == "fail"
    assert (a["off"].isoformat(), a["on"].isoformat()) == ("2025-03-10", "2025-03-25")
    assert b["level"] == "pass"
    assert (b["off"].isoformat(), b["on"].isoformat()) == ("2025-03-25", "2025-03-10")
    assert b["days"] == 15


def test_b6036_is_a_mapping_example_not_a_usable_row():
    _, _, _, raw, rep = load_rows()
    a = next(r for r in raw if r["eng"] == "B-6036" and r["pn"] == "HPT-05")
    b = next(r for r in rep if r["eng"] == "B-6036" and r["pn"] == "HPT-05")
    assert a["level"] == "pass"
    assert (a["off"].isoformat(), a["on"].isoformat()) == ("2025-05-23", "2025-05-10")
    assert b["level"] == "fail"
    assert (b["off"].isoformat(), b["on"].isoformat()) == ("2025-05-10", "2025-05-23")
    assert any(t == "日期倒置" for t, _, _ in b["issues"])


def test_custom_schema_maps_external_headers():
    df = pd.DataFrame([{
        "Engine Serial": "B-6059",
        "Part Number": "HPT-03",
        "Removal Date": "2025-03-10",
        "Install Date": "2025-03-25",
        "TSN at Removal": 407.9,
        "CSN at Removal": 300,
        "TSN at Install": 498.4,
        "CSN at Install": 350,
        "Comment": "",
    }])
    aliases = fi.load_aliases(ROOT / "schema.example.json")
    mapping = fi.map_columns(df, aliases=aliases)
    assert mapping["eng"] == "Engine Serial"
    assert mapping["pn"] == "Part Number"
    assert mapping["off"] == "Removal Date"
    assert mapping["on"] == "Install Date"
    assert mapping["tsn_off"] == "TSN at Removal"
    assert mapping["csn_on"] == "CSN at Install"


def test_bootstrap_ci_brackets_point_estimates():
    summary, _, _ = build_summary(DATA, name="sample", bootstrap=200)
    boot = summary["bootstrap"]
    assert boot["n_boot"] == 200
    assert boot["clusters"] == 60
    lo, hi = boot["repaired_trust_ci95"]
    assert lo <= 69.5 <= hi
    lo, hi = boot["repaired_usable_ci95"]
    assert lo <= 106 <= hi
    assert boot["trust_gain_ci95"][0] > 0
    assert boot["trust_gain_positive_share"] == 1.0


def test_html_report_is_standalone():
    summary, _, _ = build_summary(DATA, name="sample")
    html = report_html.render(summary, title="sample")
    assert html.startswith("<!doctype html>")
    assert "trust score / 100" in html
    assert "Issue list" in html
    assert "<style>" in html
    assert "SAMPLE / anonymized / not a client case" in html


def test_html_report_renders_bootstrap_block():
    summary, _, _ = build_summary(DATA, name="sample", bootstrap=100)
    html = report_html.render(summary, title="sample")
    assert "Robustness check" in html
    assert "Paired engine-cluster bootstrap" in html


def test_engine_grouped_holdout_is_disjoint_and_positive():
    summary, _, _ = build_summary(DATA, name="sample", holdout=5)
    hold = summary["holdout"]
    assert hold["folds"] == 5
    assert hold["detected_folds"] == 5
    assert hold["positive_trust_folds"] == 5
    assert hold["trust_gain_median"] > 50
    assert sum(f["test_engines"] for f in hold["per_fold"]) == 60


def test_html_report_renders_holdout_block():
    summary, _, _ = build_summary(DATA, name="sample", holdout=5)
    html = report_html.render(summary, title="sample")
    assert "Generalization check" in html
    assert "Engine-grouped" in html


def test_repaired_control_is_not_swapped_again():
    summary, _, _ = build_summary(ROOT / "data" / "repaired_control.csv", name="repaired-control")
    assert summary["swap_detected"] is False
    assert summary["trust_score"] == 69.5
    assert summary["usable"] == 106


def test_dirty_no_swap_control_is_rejected():
    summary, _, _ = build_summary(ROOT / "data" / "no_swap_control.csv", name="dirty-control")
    assert summary["swap_detected"] is False
    assert summary["trust_score"] == 59.4
    assert summary["inversion"]["date_rate"] == 0.173
    assert summary["inversion"]["tsn_rate"] == 0.194
