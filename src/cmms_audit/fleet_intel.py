#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""机队拆换台账 · 智能体检与拆换窗口。

用法：
    python3 -m cmms_audit.fleet_intel data/sample_cmms_export.csv --out out --name sample
    python3 -m cmms_audit.fleet_intel data/sample_cmms_export.csv --lang en

四层：
    1 数据智能：字段映射、日期/数值解析、列级互换识别、逐行体检
    2 可靠性智能：拆换热区、真实重复拆换、在翼间隔分布
    3 预测智能：同机同件历史间隔；样本不足时退到同件号机队中位数
    4 决策智能：本周动作 + 数据新鲜度告警

边界：只做记录级统计推断，不做基于传感器的剩余寿命（PHM）；样本不足不硬出数。
"""
import argparse
import json
import os
import random
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from .scorecard import read_any

ALIASES = {
    "eng": ["发动机号", "发动机", "发动机序号", "eng", "engine", "esn", "机号"],
    "pn": ["件号/模块号", "件号", "模块号", "模块件号", "pn", "part", "partno", "part_no"],
    "off": ["拆下日期", "拆下", "off", "removal", "removaldate", "拆下时间"],
    "on": ["装上日期", "装上", "on", "install", "installdate", "装上时间"],
    "tsn_off": ["拆下时tsn", "tsn拆下", "tsnoff", "tsn_off", "拆下tsn", "tsn"],
    "csn_off": ["拆下时csn", "csn拆下", "csnoff", "csn_off", "拆下csn", "csn"],
    "tsn_on": ["装上时tsn", "tsn装上", "tsnon", "tsn_on", "装上tsn", "tsn.1", "tsn1"],
    "csn_on": ["装上时csn", "csn装上", "csnon", "csn_on", "装上csn", "csn.1", "csn1"],
    "note": ["备注", "note", "remark", "comment"],
}


def norm(s):
    s = unicodedata.normalize("NFKC", str(s)).strip().lower()
    s = re.sub(r"[（(](小时|循环|hours?|cycles?)[)）]", "", s)
    return s.replace(" ", "").replace("_", "")


def load_aliases(path):
    """Load a JSON mapping of canonical field -> custom header aliases."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("schema must be a JSON object: {canonical: [aliases...]}")
    aliases = {}
    for canon, values in data.items():
        if not isinstance(values, (str, list, tuple)):
            raise ValueError(f"aliases for {canon!r} must be a string or list")
        aliases[str(canon)] = [str(v) for v in ([values] if isinstance(values, str) else values)]
    return aliases


def map_columns(df, aliases=None):
    rules = {canon: list(values) for canon, values in ALIASES.items()}
    for canon, values in (aliases or {}).items():
        rules[canon] = list(dict.fromkeys(list(values) + rules.get(canon, [])))
    mapping = {}
    normalized = {col: norm(col) for col in df.columns}
    for canon, names in rules.items():
        for col, key in normalized.items():
            if col in mapping.values():
                continue
            if key in [norm(a) for a in names]:
                mapping[canon] = col
                break
        if canon in mapping:
            continue
        for col, key in normalized.items():
            if col in mapping.values():
                continue
            if any(len(norm(a)) >= 3 and norm(a) in key for a in names):
                mapping[canon] = col
                break
    return mapping


def is_blank(v):
    return v is None or str(v).strip() == "" or str(v).strip().lower() in {"nan", "none", "n/a", "na", "待定", "?", "-"}


def clean_text(v):
    return "" if is_blank(v) else unicodedata.normalize("NFKC", str(v)).strip()


def clean_eng(v):
    s = clean_text(v).upper().replace(" ", "")
    return s.replace("—", "-").replace("–", "-").replace("－", "-")


def num(v):
    if is_blank(v):
        return None
    s = unicodedata.normalize("NFKC", str(v)).replace(",", "").replace(" ", "")
    s = re.sub(r"(小时|循环|hours?|cycles?)$", "", s, flags=re.I)
    try:
        return float(s)
    except ValueError:
        return None


def parse_date(v):
    if is_blank(v):
        return None
    s = unicodedata.normalize("NFKC", str(v)).strip()
    s = s.replace("年", "-").replace("月", "-").replace("日", "")
    s = s.replace("/", "-").replace(".", "-")
    parts = [p for p in s.split("-") if p != ""]
    if len(parts) != 3:
        return None
    try:
        if len(parts[0]) == 4:
            y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
        else:
            d, m, y = int(parts[0]), int(parts[1]), int(parts[2])
        return date(y, m, d)
    except (ValueError, TypeError):
        return None


def median(xs):
    xs = sorted(xs)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def build(df, mapping, swap=False):
    m_off, m_on = ("on", "off") if swap else ("off", "on")
    m_tsn_off, m_tsn_on = ("tsn_on", "tsn_off") if swap else ("tsn_off", "tsn_on")
    m_csn_off, m_csn_on = ("csn_on", "csn_off") if swap else ("csn_off", "csn_on")
    rows = []
    for r in df.to_dict("records"):
        rec = {
            "eng": clean_eng(r[mapping["eng"]]) if "eng" in mapping else "",
            "pn": clean_text(r[mapping["pn"]]).upper() if "pn" in mapping else "",
            "off": parse_date(r[mapping[m_off]]) if m_off in mapping else None,
            "on": parse_date(r[mapping[m_on]]) if m_on in mapping else None,
            "tsn_off": num(r[mapping[m_tsn_off]]) if m_tsn_off in mapping else None,
            "csn_off": num(r[mapping[m_csn_off]]) if m_csn_off in mapping else None,
            "tsn_on": num(r[mapping[m_tsn_on]]) if m_tsn_on in mapping else None,
            "csn_on": num(r[mapping[m_csn_on]]) if m_csn_on in mapping else None,
            "note": clean_text(r[mapping["note"]]) if "note" in mapping else "",
        }
        rec["days"] = (rec["off"] - rec["on"]).days if rec["off"] and rec["on"] else None
        rec["d_tsn"] = (rec["tsn_off"] - rec["tsn_on"]) if rec["tsn_off"] is not None and rec["tsn_on"] is not None else None
        rec["d_csn"] = (rec["csn_off"] - rec["csn_on"]) if rec["csn_off"] is not None and rec["csn_on"] is not None else None
        rec["issues"] = []
        rec["level"] = "pass"
        rows.append(rec)

    for rec in rows:
        missing = [k for k in ("eng", "pn", "off") if not rec[k]]
        if missing:
            rec["issues"].append(("关键字段缺失", "fail", "缺：" + ",".join(missing)))
            continue
        if not re.match(r"^[A-Z]{1,3}-?\d{3,5}$", rec["eng"]):
            rec["issues"].append(("发动机号格式异常", "warn", rec["eng"]))
        if rec["on"] and rec["off"] < rec["on"]:
            rec["issues"].append(("日期倒置", "fail", f"拆下 {rec['off']} 早于装上 {rec['on']}"))
        if rec["d_tsn"] is not None and rec["d_tsn"] < 0:
            rec["issues"].append(("TSN 倒挂", "fail", f"ΔTSN {rec['d_tsn']:.1f}h"))
        if rec["d_csn"] is not None and rec["d_csn"] < 0:
            rec["issues"].append(("CSN 倒挂", "fail", f"ΔCSN {rec['d_csn']:.0f}"))
        if rec["days"] is not None and (rec["d_tsn"] is None or rec["d_csn"] is None):
            rec["issues"].append(("性能参数缺失", "warn", "ΔTSN/ΔCSN 不完整"))
        if rec["d_tsn"] and rec["d_csn"] and rec["d_csn"] > 0:
            ratio = rec["d_tsn"] / rec["d_csn"]
            if ratio < 0.3 or ratio > 30:
                rec["issues"].append(("小时/循环比异常", "warn", f"{ratio:.1f} h/循环"))

    seen = set()
    for rec in rows:
        key = (rec["eng"], rec["pn"], rec["off"], rec["tsn_off"])
        if rec["eng"] and rec["off"] and key in seen:
            rec["issues"].append(("重复记录", "fail", "同机同件同日同 TSN"))
        seen.add(key)

    groups = {}
    for rec in rows:
        if rec["eng"] and rec["pn"] and rec["on"] and rec["off"] and rec["off"] >= rec["on"]:
            groups.setdefault((rec["eng"], rec["pn"]), []).append(rec)
    for recs in groups.values():
        recs.sort(key=lambda x: x["on"])
        prev = None
        for rec in recs:
            if prev and rec["on"] < prev["off"]:
                rec["issues"].append(("区间重叠", "warn", f"上次拆下 {prev['off']}"))
            prev = rec

    by_pn = {}
    for rec in rows:
        if rec["days"] is not None and rec["days"] > 0 and rec["d_tsn"] is not None and rec["d_tsn"] >= 0:
            by_pn.setdefault(rec["pn"], []).append(rec["days"])
    med_pn = {k: median(v) for k, v in by_pn.items() if len(v) >= 3}
    for rec in rows:
        m = med_pn.get(rec["pn"])
        if m and rec["days"] is not None and 0 < rec["days"] < 0.4 * m:
            rec["issues"].append(("在翼时间异常短", "warn", f"{rec['days']} 天 vs 中位 {m:.0f} 天"))

    for rec in rows:
        levels = [lv for _, lv, _ in rec["issues"]]
        rec["level"] = "fail" if "fail" in levels else ("warn" if "warn" in levels else "pass")
    return rows


def quick_metrics(rows):
    total = len(rows)
    passed = sum(1 for r in rows if r["level"] == "pass")
    warned = sum(1 for r in rows if r["level"] == "warn")
    failed = sum(1 for r in rows if r["level"] == "fail")
    usable = sum(1 for r in rows if r["level"] != "fail" and r["days"] is not None and r["days"] > 0)
    trust = round(100.0 * (passed + 0.6 * warned) / total, 1) if total else 0.0
    return {"trust": trust, "pass": passed, "warn": warned, "fail": failed, "usable": usable}


def percentile(values, q):
    """Linear-interpolated percentile; q in [0, 1]."""
    if not values:
        return None
    xs = sorted(values)
    pos = (len(xs) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def paired_cluster_bootstrap(raw_rows, repaired_rows, n_boot=500, seed=17):
    """Paired engine-cluster bootstrap for trust and usable-row uncertainty.

    Rows from one engine are correlated, so resample engines, not rows. The
    same engine draw is used for raw and repaired builds, making the gain a
    paired difference. This is a robustness check, not a causal estimate.
    """
    def grouped(rows):
        out = {}
        for rec in rows:
            out.setdefault(rec["eng"] or "__missing__", []).append(rec)
        return out

    raw_by = grouped(raw_rows)
    rep_by = grouped(repaired_rows)
    engines = sorted(set(raw_by) | set(rep_by))
    if not engines or n_boot <= 0:
        return None

    rng = random.Random(seed)
    raw_trust, rep_trust, raw_usable, rep_usable = [], [], [], []
    for _ in range(n_boot):
        picks = [rng.choice(engines) for _ in engines]
        raw_sample = [r for eng in picks for r in raw_by.get(eng, ())]
        rep_sample = [r for eng in picks for r in rep_by.get(eng, ())]
        q_raw = quick_metrics(raw_sample)
        q_rep = quick_metrics(rep_sample)
        raw_trust.append(q_raw["trust"])
        rep_trust.append(q_rep["trust"])
        raw_usable.append(q_raw["usable"])
        rep_usable.append(q_rep["usable"])

    trust_gain = [b - a for a, b in zip(raw_trust, rep_trust)]
    usable_gain = [b - a for a, b in zip(raw_usable, rep_usable)]

    def ci(values, digits=1):
        return [round(percentile(values, 0.025), digits), round(percentile(values, 0.975), digits)]

    return {
        "method": "paired engine-cluster bootstrap",
        "n_boot": n_boot,
        "clusters": len(engines),
        "seed": seed,
        "raw_trust_ci95": ci(raw_trust),
        "repaired_trust_ci95": ci(rep_trust),
        "trust_gain_ci95": ci(trust_gain),
        "raw_usable_ci95": [int(round(v)) for v in ci(raw_usable, 0)],
        "repaired_usable_ci95": [int(round(v)) for v in ci(rep_usable, 0)],
        "usable_gain_ci95": [int(round(v)) for v in ci(usable_gain, 0)],
        "trust_gain_positive_share": round(sum(1 for v in trust_gain if v > 0) / n_boot, 4),
    }


def inversion_rates(rows):
    both_dates = [r for r in rows if r["off"] and r["on"]]
    both_tsn = [r for r in rows if r["d_tsn"] is not None]
    date_inv = sum(1 for r in both_dates if r["off"] < r["on"]) / len(both_dates) if both_dates else 0.0
    tsn_inv = sum(1 for r in both_tsn if r["d_tsn"] < 0) / len(both_tsn) if both_tsn else 0.0
    return round(date_inv, 3), round(tsn_inv, 3), len(both_dates), len(both_tsn)


def detect_swap(raw_rows, repaired_rows):
    """Apply the fixed column-swap decision rule and return (bool, evidence)."""
    date_inv, tsn_inv, n_dates, n_tsn = inversion_rates(raw_rows)
    raw_q = quick_metrics(raw_rows)
    rep_q = quick_metrics(repaired_rows)
    detected = date_inv >= 0.70 and tsn_inv >= 0.50 and rep_q["trust"] > raw_q["trust"] + 15
    return detected, {
        "date_rate": date_inv,
        "tsn_rate": tsn_inv,
        "rows_with_dates": n_dates,
        "rows_with_tsn": n_tsn,
        "raw_trust": raw_q["trust"],
        "repaired_trust": rep_q["trust"],
    }


def engine_holdout(df, mapping, folds=5, seed=17):
    """Engine-grouped holdout check for the swap decision rule.

    The detector is fitted only on the training engines; the repair is then
    compared with the as-is build on the held-out engines. A fold is positive
    when held-out trust improves. This tests generalization across engines,
    not across time, and is not a causal estimate.
    """
    if "eng" not in mapping or folds < 2:
        return None
    engines = sorted({clean_eng(v) for v in df[mapping["eng"]] if not is_blank(v)})
    if len(engines) < folds:
        return None

    rng = random.Random(seed)
    rng.shuffle(engines)
    buckets = [set(engines[i::folds]) for i in range(folds)]
    per_fold = []
    for i, held in enumerate(buckets):
        train = df[~df[mapping["eng"]].map(clean_eng).isin(held)]
        test = df[df[mapping["eng"]].map(clean_eng).isin(held)]
        if train.empty or test.empty:
            continue
        raw_train = build(train, mapping, swap=False)
        rep_train = build(train, mapping, swap=True)
        detected, train_evidence = detect_swap(raw_train, rep_train)
        raw_test = build(test, mapping, swap=False)
        rep_test = build(test, mapping, swap=True)
        q_raw = quick_metrics(raw_test)
        q_used = quick_metrics(rep_test if detected else raw_test)
        per_fold.append({
            "fold": i + 1,
            "test_engines": len(held),
            "train_rows": len(train),
            "test_rows": len(test),
            "detected": detected,
            "train_date_inversion": train_evidence["date_rate"],
            "train_tsn_inversion": train_evidence["tsn_rate"],
            "test_raw_trust": q_raw["trust"],
            "test_trust": q_used["trust"],
            "test_raw_usable": q_raw["usable"],
            "test_usable": q_used["usable"],
            "trust_gain": round(q_used["trust"] - q_raw["trust"], 1),
            "usable_gain": q_used["usable"] - q_raw["usable"],
        })

    if not per_fold:
        return None
    trust_gains = [f["trust_gain"] for f in per_fold]
    usable_gains = [f["usable_gain"] for f in per_fold]
    return {
        "method": "engine-grouped k-fold holdout",
        "folds": len(per_fold),
        "seed": seed,
        "detected_folds": sum(1 for f in per_fold if f["detected"]),
        "positive_trust_folds": sum(1 for f in per_fold if f["trust_gain"] > 0),
        "positive_usable_folds": sum(1 for f in per_fold if f["usable_gain"] > 0),
        "trust_gain_median": round(median(trust_gains), 1),
        "trust_gain_min": min(trust_gains),
        "trust_gain_max": max(trust_gains),
        "usable_gain_median": median(usable_gains),
        "usable_gain_min": min(usable_gains),
        "usable_gain_max": max(usable_gains),
        "per_fold": per_fold,
    }


def unique_events(rows):
    events = {}
    for r in rows:
        if r["eng"] and r["pn"] and r["off"]:
            key = (r["eng"], r["pn"], r["off"])
            if key not in events:
                events[key] = r
    return list(events.values())


def analyze(rows):
    events = unique_events(rows)
    engines = sorted({r["eng"] for r in rows if r["eng"]})
    pns = sorted({r["pn"] for r in rows if r["pn"]})

    by_eng = {}
    for r in events:
        by_eng.setdefault(r["eng"], []).append(r)
    hot = sorted(by_eng.items(), key=lambda kv: len(kv[1]), reverse=True)[:8]

    seq = {}
    for r in events:
        seq.setdefault((r["eng"], r["pn"]), []).append(r)
    repeat = {k: v for k, v in seq.items() if len(v) >= 2}

    valid = [r for r in rows if r["level"] != "fail" and r["days"] is not None and r["days"] > 0]
    intervals = [r["days"] for r in valid]
    med = median(intervals)
    ordered = sorted(intervals)
    p10 = ordered[int(0.1 * (len(ordered) - 1))] if ordered else None
    p90 = ordered[int(0.9 * (len(ordered) - 1))] if ordered else None

    pn_intervals = {}
    for r in valid:
        pn_intervals.setdefault(r["pn"], []).append(r["days"])
    pn_stats = {}
    for k, v in pn_intervals.items():
        if len(v) >= 3:
            sv = sorted(v)
            pn_stats[k] = {"median": median(v), "n": len(v),
                           "p10": sv[int(0.1 * (len(sv) - 1))], "p90": sv[int(0.9 * (len(sv) - 1))]}

    # 发动机级关注清单
    short_by_eng = {}
    for r in rows:
        if any(name == "在翼时间异常短" for name, _, _ in r["issues"]):
            short_by_eng[r["eng"]] = short_by_eng.get(r["eng"], 0) + 1
    counts = [len(v) for v in by_eng.values()]
    avg_ev = sum(counts) / len(counts) if counts else 0
    max_ev = max(counts) if counts else 1
    var = sum((c - avg_ev) ** 2 for c in counts) / len(counts) if counts else 0
    sd = var ** 0.5
    threshold = avg_ev + 1.5 * sd
    watch = []
    for eng, recs in by_eng.items():
        if len(recs) > threshold and len(recs) >= 3:
            watch.append({"eng": eng, "events": len(recs), "pns": len({r["pn"] for r in recs}),
                          "short": short_by_eng.get(eng, 0),
                          "score": round(100 * len(recs) / max_ev, 1)})
    watch.sort(key=lambda x: -x["score"])

    # 可预测性就绪度
    offs = [r["off"] for r in rows if r["off"]]
    span_days = (max(offs) - min(offs)).days if offs else None
    freshness = (date.today() - max(offs)).days if offs else None
    util_cov = sum(1 for r in valid if r["d_tsn"] is not None and r["d_csn"] is not None) / len(rows) if rows else 0
    repeat3 = sum(1 for v in seq.values() if len(v) >= 3) / len(seq) if seq else 0
    has_state = any(("在翼" in (r["note"] or "")) or ("装机" in (r["note"] or "")) or ("已拆" in (r["note"] or "")) for r in rows)
    checks = [
        {"key": "state", "value": has_state, "item": "当前装机状态（在翼/已拆）", "pass": has_state, "weight": 25,
         "why": "没有当前状态，只能算历史间隔，算不出“还剩多少”"},
        {"key": "util", "value": round(util_cov * 100, 0), "item": "使用率字段（TSN/CSN × 日期）", "pass": util_cov >= 0.6, "weight": 25,
         "why": f"可用于计算的小时/循环覆盖率 {util_cov*100:.0f}%"},
        {"key": "repeat", "value": round(repeat3 * 100, 0), "item": "单元重复深度（同机同件 ≥3 次）", "pass": repeat3 >= 0.3, "weight": 25,
         "why": f"具备 3 次以上拆换的单元占比 {repeat3*100:.0f}%"},
        {"key": "fresh", "value": freshness, "item": "数据新鲜度（≤90 天）", "pass": freshness is not None and freshness <= 90, "weight": 15,
         "why": f"最后一条记录距今 {freshness} 天" if freshness is not None else "无日期"},
        {"key": "span", "value": span_days, "item": "时间跨度（≥365 天）", "pass": span_days is not None and span_days >= 365, "weight": 10,
         "why": f"记录跨度 {span_days} 天" if span_days is not None else "无日期"},
    ]
    readiness = round(sum(c["weight"] for c in checks if c["pass"]), 0)

    # 个体预测：只对同机同件 ≥2 个不同拆下日期的单元出
    forecast = []
    for (eng, pn), recs in seq.items():
        ds = sorted({r["off"] for r in recs})
        gaps = [(b - a).days for a, b in zip(ds, ds[1:]) if (b - a).days >= 7]
        if not gaps:
            continue
        gap = median(gaps)
        nxt = ds[-1] + timedelta(days=round(gap))
        forecast.append({
            "eng": eng, "pn": pn, "n": len(gaps), "gap_days": round(gap, 1),
            "last_off": ds[-1].isoformat(), "next_due": nxt.isoformat(),
            "window": [(nxt - timedelta(days=max(1, round(gap * 0.2)))).isoformat(),
                       (nxt + timedelta(days=max(1, round(gap * 0.2)))).isoformat()],
            "confidence": "high" if len(gaps) >= 3 else ("medium" if len(gaps) == 2 else "low"),
            "status": "overdue" if nxt < date.today() else "upcoming",
        })
    forecast.sort(key=lambda x: x["next_due"])

    issue_counts = {}
    for r in rows:
        for name, lv, _ in r["issues"]:
            issue_counts.setdefault(name, {"count": 0, "fail": 0, "warn": 0})
            issue_counts[name]["count"] += 1
            issue_counts[name][lv] += 1

    total = len(rows)
    q = quick_metrics(rows)
    span = [min(offs).isoformat(), max(offs).isoformat()] if offs else None

    return {
        "rows": total, "events": len(events), "engines": len(engines), "pns": len(pns),
        "date_span": span, "span_days": span_days, "freshness_days": freshness,
        "trust_score": q["trust"], "pass": q["pass"], "warn": q["warn"], "fail": q["fail"],
        "usable": q["usable"], "excluded": total - q["usable"],
        "interval_median": med, "interval_p10": p10, "interval_p90": p90,
        "hot_engines": [{"eng": k, "events": len(v)} for k, v in hot],
        "watchlist": watch[:8], "avg_events": round(avg_ev, 1), "max_events": max_ev,
        "repeat": [{"eng": k[0], "pn": k[1], "times": len(v)} for k, v in sorted(repeat.items(), key=lambda kv: -len(kv[1]))[:8]],
        "repeat_total": len(repeat),
        "forecast": forecast[:10], "forecast_total": len(forecast),
        "forecast_overdue": sum(1 for f in forecast if f["status"] == "overdue"),
        "pn_stats": [{"pn": k, "median_days": round(v["median"], 1), "p10": round(v["p10"], 1),
                      "p90": round(v["p90"], 1), "n": v["n"]}
                     for k, v in sorted(pn_stats.items(), key=lambda kv: -kv[1]["n"])[:8]],
        "readiness_score": readiness, "readiness_checks": checks,
        "issues": issue_counts,
    }


def render(fv, name):
    L = [f"# 机队拆换台账 · 智能体检：{name}", ""]
    L.append(f"**可信度 {fv['trust_score']}/100（修复后）**　{fv['rows']} 行 / {fv['events']} 个去重事件　"
             f"{fv['engines']} 台发动机　{fv['pns']} 个部件位置")
    L.append("")
    if fv.get("swap_detected"):
        rq = fv["raw_metrics"]
        L.append(f"> **列级互换**：拆下/装上（含 TSN/CSN）两列整体颠倒。直接计算可信度 {rq['trust']}/100、"
                 f"可用 {rq['usable']} 行；交换两列后 {fv['trust_score']}/100、可用 {fv['usable']} 行。"
                 f"这是一次导出映射错误，不是 {fv['rows']} 条随机脏数据。")
        L.append("")
    if fv["date_span"]:
        L.append(f"- 记录区间：{fv['date_span'][0]} → {fv['date_span'][1]}（跨度 {fv['span_days']} 天）")
    L.append(f"- 通过 {fv['pass']} · 警告 {fv['warn']} · 失败 {fv['fail']}；可用于间隔计算 {fv['usable']} 行")
    boot = fv.get("bootstrap")
    if boot:
        tci, uci = boot["repaired_trust_ci95"], boot["repaired_usable_ci95"]
        L.append(f"- Bootstrap（{boot['n_boot']} 次发动机聚类重采样）：可信度 95% CI {tci[0]}–{tci[1]}，可用 {uci[0]}–{uci[1]} 行")
    hold = fv.get("holdout")
    if hold:
        L.append(f"- Holdout（{hold['folds']} 折，按发动机分组）：{hold['detected_folds']}/{hold['folds']} 折检测到互换；测试折 trust 增益中位 {hold['trust_gain_median']}（{hold['trust_gain_min']}–{hold['trust_gain_max']}），可用增益 {hold['usable_gain_min']}–{hold['usable_gain_max']} 行")
    if fv["freshness_days"] is not None:
        stale = fv["freshness_days"] > 180
        L.append(f"- 数据新鲜度：最后一条拆下记录距今天 **{fv['freshness_days']} 天**"
                 + ("，**台账已过期**。" if stale else "。"))
    if fv["interval_median"] is not None:
        L.append(f"- 在翼间隔中位数 {fv['interval_median']:.0f} 天（P10 {fv['interval_p10']:.0f} / P90 {fv['interval_p90']:.0f}）")
        if fv["interval_median"] < 60:
            L.append("  - 该中位数远低于 HPT 类部件的典型在翼寿命，需确认时间字段是否被压缩；下面的窗口只用于方法演示。")
    L.append("")

    L.append("## 一、最贵的问题")
    for k, v in sorted(fv["issues"].items(), key=lambda kv: -kv[1]["count"])[:7]:
        L.append(f"- **{k}**：{v['count']} 行（{v['fail']} 失败 / {v['warn']} 警告）")
    L.append("")

    L.append("## 二、机队结构与离群")
    L.append(f"- 每台平均 {fv['avg_events']} 次拆换，最多 {fv['max_events']} 次。")
    if fv["watchlist"]:
        L.append("- 超出机队均值 1.5 个标准差的发动机：")
        for w in fv["watchlist"]:
            L.append(f"  - {w['eng']}：{w['events']} 次 / {w['pns']} 个位置 / 短间隔 {w['short']} 次")
    else:
        L.append("- 没有发动机级离群：拆换次数分布均匀，问题在记录级，不在单台可靠性。")
    L.append("")

    L.append("## 三、重复拆换（同机同件、不同拆下日期 ≥2 次）")
    if fv["repeat"]:
        for r in fv["repeat"]:
            L.append(f"- {r['eng']} / {r['pn']}：{r['times']} 次")
    else:
        L.append("- 去重后没有真实二次拆换；此前的「重复」全部是重复录入，不是可靠性问题。")
    L.append("")

    if fv["pn_stats"]:
        L.append("## 四、件号基线（设定预警阈值用）")
        for p in fv["pn_stats"]:
            L.append(f"- {p['pn']}：中位 {p['median_days']:.0f} 天（P10 {p['p10']:.0f} / P90 {p['p90']:.0f}，n={p['n']}）")
        L.append("")

    L.append(f"## 五、可预测性就绪度：{fv['readiness_score']}/100")
    for c in fv["readiness_checks"]:
        L.append(f"- {'✅' if c['pass'] else '❌'} **{c['item']}**（{c['weight']} 分）：{c['why']}")
    L.append("")

    L.append("## 六、个体拆换窗口（仅同机同件 ≥2 次干净拆换）")
    if fv["forecast"]:
        for f in fv["forecast"]:
            conf = {"high": "高", "medium": "中", "low": "低"}[f["confidence"]]
            flag = "**已过期**" if f["status"] == "overdue" else "待观察"
            L.append(f"- **{f['eng']} / {f['pn']}**：上次 {f['last_off']}，中位间隔 {f['gap_days']:.0f} 天，"
                     f"推算 {f['next_due']}（窗口 {f['window'][0]} → {f['window'][1]}，n={f['n']}，置信{conf}，{flag}）")
        if fv["forecast_overdue"] == fv["forecast_total"]:
            L.append("")
            L.append("> 所有窗口都已过期：台账停在记录期末，要用于当前排程必须先更新。")
    else:
        L.append("- 同机同件没有 ≥2 次不同日期的干净拆换，个体窗口不出；先用上面的件号基线做阈值。")
    L.append("")

    L.append("## 七、本周三件事")
    if fv.get("swap_detected"):
        L.append("1. 先交换拆下/装上两列（含 TSN/CSN），不要逐条改；改完重跑。")
    else:
        L.append("1. 先修列级倒挂与日期倒置，再谈任何寿命计算。")
    L.append("2. 补两样东西才能做个体预测：当前装机状态（在翼/已拆）和使用率（TSN/CSN × 日期）。")
    L.append("3. 把台账更新到最近一次拆换，按月滚动更新；数据不更新，模型再准也没用。")
    return "\n".join(L)


ISSUE_EN = {
    "关键字段缺失": "Missing key field",
    "发动机号格式异常": "Invalid engine ID",
    "日期倒置": "Date inversion",
    "TSN 倒挂": "TSN inverted",
    "CSN 倒挂": "CSN inverted",
    "性能参数缺失": "Missing performance values",
    "小时/循环比异常": "Odd hours/cycle ratio",
    "重复记录": "Duplicate row",
    "区间重叠": "Overlapping interval",
    "在翼时间异常短": "Abnormally short time on wing",
}

CHECK_EN = {
    "state": ("Current install status (on-wing / removed)", "No current status; historical gaps only"),
    "util": ("Utilisation fields (TSN/CSN × date)", "Usable hours/cycles coverage {v:.0f}%"),
    "repeat": ("Unit repeat depth (same engine + part ≥3 removals)", "Units with ≥3 removals: {v:.0f}%"),
    "fresh": ("Data freshness (≤90 days)", "Last record {v} days old"),
    "span": ("Time span (≥365 days)", "Record span {v} days"),
}


def render_en(fv, name):
    L = [f"# Fleet removal ledger — intelligence brief: {name}", ""]
    L.append(f"**Trust score {fv['trust_score']}/100 (after repair)** · {fv['rows']} rows / {fv['events']} unique events · "
             f"{fv['engines']} engines · {fv['pns']} part positions")
    L.append("")
    if fv.get("swap_detected"):
        rq = fv["raw_metrics"]
        L.append(f"> **Column-level inversion detected**: removal and install columns (including TSN/CSN) are swapped end-to-end. "
                 f"Raw trust {rq['trust']}/100 with {rq['usable']} usable rows; after swapping {fv['trust_score']}/100 with {fv['usable']} usable rows. "
                 f"This is one export-mapping error, not {fv['rows']} random bad rows.")
        L.append("")
    if fv["date_span"]:
        L.append(f"- Date span: {fv['date_span'][0]} → {fv['date_span'][1]} ({fv['span_days']} days)")
    L.append(f"- Pass {fv['pass']} · Warn {fv['warn']} · Fail {fv['fail']}; usable for interval math {fv['usable']} rows")
    boot = fv.get("bootstrap")
    if boot:
        tci, uci = boot["repaired_trust_ci95"], boot["repaired_usable_ci95"]
        L.append(f"- Bootstrap ({boot['n_boot']} engine-cluster resamples): trust 95% CI {tci[0]}–{tci[1]}; usable {uci[0]}–{uci[1]} rows")
    hold = fv.get("holdout")
    if hold:
        L.append(f"- Holdout ({hold['folds']} engine-grouped folds): {hold['detected_folds']}/{hold['folds']} folds detected the swap; held-out trust gain median {hold['trust_gain_median']} ({hold['trust_gain_min']}–{hold['trust_gain_max']}), usable gain {hold['usable_gain_min']}–{hold['usable_gain_max']} rows")
    if fv["freshness_days"] is not None:
        stale = fv["freshness_days"] > 180
        L.append(f"- Freshness: last removal is **{fv['freshness_days']} days** old" + (" — **ledger is stale**." if stale else "."))
    if fv["interval_median"] is not None:
        L.append(f"- Median time on wing {fv['interval_median']:.0f} days (P10 {fv['interval_p10']:.0f} / P90 {fv['interval_p90']:.0f})")
        if fv["interval_median"] < 60:
            L.append("  - This is far below typical HPT time on wing; confirm whether the date field is compressed. Windows below are method demos only.")
    L.append("")

    L.append("## 1. What breaks first")
    for k, v in sorted(fv["issues"].items(), key=lambda kv: -kv[1]["count"])[:7]:
        L.append(f"- **{ISSUE_EN.get(k, k)}**: {v['count']} rows ({v['fail']} fail / {v['warn']} warn)")
    L.append("")

    L.append("## 2. Fleet structure and outliers")
    L.append(f"- Average {fv['avg_events']} removals per engine, maximum {fv['max_events']}.")
    if fv["watchlist"]:
        for w in fv["watchlist"]:
            L.append(f"- {w['eng']}: {w['events']} removals / {w['pns']} positions / {w['short']} short intervals")
    else:
        L.append("- No engine-level outlier: removal counts are evenly distributed. The problem is at row level, not unit reliability.")
    L.append("")

    L.append("## 3. True repeat removals (same engine + position, different removal dates)")
    if fv["repeat"]:
        for r in fv["repeat"]:
            L.append(f"- {r['eng']} / {r['pn']}: {r['times']}×")
    else:
        L.append("- None after de-duplication. Previous duplicates were data-entry repeats, not a reliability signal.")
    L.append("")

    if fv["pn_stats"]:
        L.append("## 4. Part-position baselines (warning thresholds)")
        for p in fv["pn_stats"]:
            L.append(f"- {p['pn']}: median {p['median_days']:.0f} days (P10 {p['p10']:.0f} / P90 {p['p90']:.0f}, n={p['n']})")
        L.append("")

    L.append(f"## 5. Prediction readiness: {fv['readiness_score']}/100")
    for c in fv["readiness_checks"]:
        label, tmpl = CHECK_EN.get(c.get("key"), (c["item"], c["why"]))
        why = tmpl.format(v=c.get("value")) if "{v" in tmpl else tmpl
        L.append(f"- {'PASS' if c['pass'] else 'MISSING'} — **{label}** ({c['weight']} pts): {why}")
    L.append("")

    L.append("## 6. Individual removal windows (only units with ≥2 clean removal dates)")
    if fv["forecast"]:
        for f in fv["forecast"]:
            flag = "**overdue**" if f["status"] == "overdue" else "upcoming"
            L.append(f"- **{f['eng']} / {f['pn']}**: last {f['last_off']}, median gap {f['gap_days']:.0f} days, "
                     f"next {f['next_due']} (window {f['window'][0]} → {f['window'][1]}, n={f['n']}, confidence {f['confidence']}, {flag})")
    else:
        L.append("- No unit has two clean removal dates, so no individual window is issued. Use the part baselines above as thresholds.")
    L.append("")

    L.append("## 7. Three actions this week")
    L.append("1. Swap the removal/install columns (including TSN/CSN) once; do not edit rows one by one.")
    L.append("2. Add two fields before prediction: current install status (on-wing/removed) and utilisation (TSN/CSN × date).")
    L.append("3. Update the ledger to the latest removal; a stale ledger cannot drive current scheduling.")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--out", default="out")
    ap.add_argument("--name", default=None)
    ap.add_argument("--lang", default="zh", choices=["zh", "en"])
    args = ap.parse_args()
    name = args.name or os.path.splitext(os.path.basename(args.file))[0]
    df, kind, header_idx = read_any(args.file)
    mapping = map_columns(df)
    missing = [k for k in ("eng", "pn", "off") if k not in mapping]
    if missing:
        raise SystemExit(f"缺少必要列：{missing}；已识别：{mapping}")

    raw_rows = build(df, mapping, swap=False)
    raw_q = quick_metrics(raw_rows)
    date_inv, tsn_inv, n_dates, n_tsn = inversion_rates(raw_rows)
    rep_rows = build(df, mapping, swap=True)
    rep_q = quick_metrics(rep_rows)
    detected_swap = date_inv >= 0.70 and tsn_inv >= 0.50 and rep_q["trust"] > raw_q["trust"] + 15

    rows = rep_rows if detected_swap else raw_rows
    fv = analyze(rows)
    fv["columns"] = mapping
    fv["header_row"] = header_idx
    fv["swap_detected"] = detected_swap
    fv["inversion"] = {"date_rate": date_inv, "tsn_rate": tsn_inv, "rows_with_dates": n_dates, "rows_with_tsn": n_tsn}
    fv["raw_metrics"] = raw_q
    fv["repaired_metrics"] = rep_q if detected_swap else None

    os.makedirs(args.out, exist_ok=True)
    base = os.path.join(args.out, f"intel_{name}")
    md = render_en(fv, name) if args.lang == "en" else render(fv, name)
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write(md + "\n")
    payload = dict(fv)
    payload["sample_issues"] = [
        {"eng": r["eng"], "pn": r["pn"], "off": r["off"].isoformat() if r["off"] else None,
         "level": r["level"], "issues": [{"type": a, "level": b, "detail": c} for a, b, c in r["issues"]]}
        for r in rows if r["level"] == "fail"
    ][:20]
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"{name}: rows={fv['rows']} events={fv['events']} trust={fv['trust_score']} "
          f"pass/warn/fail={fv['pass']}/{fv['warn']}/{fv['fail']} usable={fv['usable']} "
          f"forecast={fv['forecast_total']}({fv['forecast_overdue']} overdue) -> {base}.md")


if __name__ == "__main__":
    main()
