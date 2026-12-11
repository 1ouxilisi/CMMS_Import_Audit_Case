#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""六维数据质量评分卡。

用法：
    python3 scorecard.py 台账.csv --out out --name 客户甲
    python3 scorecard.py 台账.csv --lang en

输出：
    <out>/评分卡_<name>.md
    <out>/评分卡_<name>.json

口径见 38_单页交付/数据质量评分卡_模板.md。缺失维度自动剔除并重新归一权重，
不猜测、不补零。
"""
import argparse
import csv
import io
import json
import os
import re
from datetime import datetime

import pandas as pd

ALIASES = {
    "asset": ["eng", "engine", "asset", "asset_id", "equipment", "equip", "发动机号", "发动机序号", "设备", "设备号", "机号"],
    "pn": ["pn", "part", "part_no", "partnumber", "material", "sku", "件号", "件号/模块号", "模块件号", "物料号"],
    "desc": ["desc", "description", "name", "描述", "名称", "物料描述"],
    "mfr": ["mfr", "manufacturer", "brand", "厂家", "制造商", "品牌"],
    "unit": ["unit", "uom", "单位"],
    "loc": ["loc", "location", "warehouse", "库位", "仓库", "库房"],
    "equip": ["equip", "equipment", "asset_link", "设备关联", "所属设备"],
    "date": ["off", "off_txt", "date", "removal_date", "last_used", "拆下", "拆下日期", "日期", "领用日期", "最后领用"],
    "qty": ["qty", "quantity", "stock", "数量", "库存"],
    "note": ["note", "remark", "备注"],
}

WEIGHTS = {"uniqueness": 0.20, "completeness": 0.20, "consistency": 0.20,
           "accuracy": 0.20, "linkage": 0.10, "currency": 0.10}

DATE_PATTERNS = [
    ("iso", re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}$")),
    ("dmy_dot", re.compile(r"^\d{1,2}\.\d{1,2}\.\d{4}$")),
    ("dmy_slash", re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")),
    ("ymd_cn", re.compile(r"^\d{4}年\d{1,2}月\d{1,2}日$")),
    ("ym", re.compile(r"^\d{4}[-/]\d{1,2}$")),
]


def read_any(path):
    if path.lower().endswith((".xlsx", ".xlsm")):
        raw_df = pd.read_excel(path, header=None, dtype=str)
        header_idx = 0
        best = 0
        for i in range(min(12, len(raw_df))):
            cells = [str(c).strip().lower() for c in raw_df.iloc[i].tolist() if str(c) != "nan"]
            hits = sum(1 for c in cells if any(a == c or a in c for al in ALIASES.values() for a in al))
            if hits > best and hits >= 2:
                best, header_idx = hits, i
        df = pd.read_excel(path, header=header_idx, dtype=str, keep_default_na=False)
        df.columns = [str(c).strip().replace("\ufeff", "") for c in df.columns]
        return df, "xlsx", header_idx
    raw = open(path, "rb").read()
    text = None
    for enc in ("utf-8-sig", "gb18030", "utf-16", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        raise SystemExit("无法识别编码")
    sample = "\n".join(text.splitlines()[:10])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        sep = dialect.delimiter
    except csv.Error:
        sep = ","
    lines = text.splitlines()
    header_idx = 0
    best = 0
    for i, line in enumerate(lines[:12]):
        cells = [c.strip().strip('"').lower() for c in line.split(sep)]
        hits = sum(1 for c in cells if any(a == c or a in c for al in ALIASES.values() for a in al))
        if hits > best and hits >= 2:
            best, header_idx = hits, i
    df = pd.read_csv(io.StringIO(text), sep=sep, header=header_idx, dtype=str,
                     keep_default_na=False, engine="python")
    df.columns = [str(c).strip().replace("\ufeff", "") for c in df.columns]
    return df, sep, header_idx


def map_columns(df):
    mapping = {}
    for col in df.columns:
        key = col.strip().lower()
        for canon, aliases in ALIASES.items():
            if canon in mapping:
                continue
            if key in aliases or any(a in key for a in aliases if len(a) >= 3):
                mapping[canon] = col
                break
    return mapping


def is_blank(s):
    return s is None or str(s).strip() == "" or str(s).strip().lower() in {"nan", "none", "n/a", "na", "待定", "?", "-"}


def pct(x):
    return round(100.0 * x, 1)


def score_dim(r, cap):
    if r is None:
        return None
    return max(0.0, min(5.0, 5.0 * (1.0 - r / cap)))


def compute(df, mapping):
    n = len(df)
    out = {"rows": n, "columns_mapped": mapping, "dims": {}}
    if n == 0:
        return out

    # 唯一性
    if "pn" in mapping:
        if "asset" in mapping:
            keys = [mapping["asset"], mapping["pn"]]
            basis = "设备+件号"
        elif "loc" in mapping:
            keys = [mapping["pn"], mapping["loc"]]
            basis = "件号+库位"
        else:
            keys = [mapping["pn"]]
            basis = "件号"
        if "date" in mapping:
            keys.append(mapping["date"])
            basis += "+日期"
        dup = int(df.duplicated(subset=keys).sum())
    else:
        dup = int(df.duplicated().sum())
        basis = "整行"
    out["dims"]["uniqueness"] = {"rate": dup / n, "bad": dup, "basis": basis, "score": score_dim(dup / n, 0.20)}

    # 完整性
    core = [k for k in ("pn", "desc", "mfr", "unit", "loc") if k in mapping]
    if len(core) < 2:
        core = [k for k in ("pn", "asset", "date") if k in mapping]
    miss_cells = 0
    for k in core:
        miss_cells += int(df[mapping[k]].map(is_blank).sum())
    denom = n * max(1, len(core))
    miss_rate = miss_cells / denom if denom else None
    out["dims"]["completeness"] = {"rate": miss_rate, "bad": miss_cells, "basis": "+".join(core) or "无",
                                   "score": score_dim(miss_rate, 0.30)}

    # 一致性
    rates = []
    detail = []
    if "date" in mapping:
        vals = [str(v).strip() for v in df[mapping["date"]] if not is_blank(v)]
        fmts = []
        for v in vals:
            fmt = next((name for name, pat in DATE_PATTERNS if pat.match(v)), "other")
            fmts.append(fmt)
        if fmts:
            dominant = max(set(fmts), key=fmts.count)
            bad = sum(1 for f in fmts if f != dominant)
            rates.append(bad / len(fmts))
            detail.append(f"日期格式 {bad}/{len(fmts)} 非主流（主流 {dominant}）")
    if "unit" in mapping:
        vals = [str(v).strip().lower() for v in df[mapping["unit"]] if not is_blank(v)]
        if vals:
            dominant = max(set(vals), key=vals.count)
            bad = sum(1 for v in vals if v != dominant)
            rates.append(bad / len(vals))
            detail.append(f"单位 {bad}/{len(vals)} 非主流（主流 {dominant}）")
    cons_rate = sum(rates) / len(rates) if rates else None
    out["dims"]["consistency"] = {"rate": cons_rate, "detail": detail, "score": score_dim(cons_rate, 0.30)}

    # 准确性：坏日期 + 负数 + 拆装颠倒
    flags = 0
    if "date" in mapping:
        bad_date = sum(1 for v in df[mapping["date"]] if not is_blank(v) and
                       next((True for _, pat in DATE_PATTERNS if pat.match(str(v).strip())), False) is False)
        flags += bad_date
    if "qty" in mapping:
        def neg(v):
            try:
                return float(str(v).replace(",", "")) < 0
            except Exception:
                return False
        flags += int(df[mapping["qty"]].map(neg).sum())
    tsn_off = next((c for c in df.columns if "tsn" in c.lower() and ("off" in c.lower() or "拆下" in c)), None)
    tsn_on = next((c for c in df.columns if "tsn" in c.lower() and ("on" in c.lower() or "装上" in c)), None)
    if tsn_off and tsn_on:
        def swapped(row):
            try:
                a, b = float(row[tsn_off]), float(row[tsn_on])
                return b < a
            except Exception:
                return False
        flags += int(df.apply(swapped, axis=1).sum())
    acc_rate = flags / n
    out["dims"]["accuracy"] = {"rate": acc_rate, "bad": flags, "score": score_dim(acc_rate, 0.10)}

    # 关联性
    link_rate = None
    if "asset" in mapping and "pn" in mapping:
        ok = int((~df[mapping["asset"]].map(is_blank) & ~df[mapping["pn"]].map(is_blank)).sum())
        link_rate = ok / n
    elif "equip" in mapping and "pn" in mapping:
        ok = int((~df[mapping["equip"]].map(is_blank) & ~df[mapping["pn"]].map(is_blank)).sum())
        link_rate = ok / n
    out["dims"]["linkage"] = {"rate": link_rate, "score": None if link_rate is None else 5.0 * link_rate}

    # 时效性
    cur_rate = None
    if "date" in mapping:
        dates = pd.to_datetime(df[mapping["date"]], errors="coerce", dayfirst=False)
        if dates.notna().any():
            cutoff = pd.Timestamp.now() - pd.Timedelta(days=3 * 365)
            cur_rate = int((dates < cutoff).sum()) / n
    out["dims"]["currency"] = {"rate": cur_rate, "score": score_dim(cur_rate, 0.10)}

    total_w = 0.0
    total = 0.0
    for k, w in WEIGHTS.items():
        s = out["dims"].get(k, {}).get("score")
        if s is not None:
            total += s * w
            total_w += w
    out["score"] = round(total / total_w / 5 * 100, 1) if total_w else None
    out["grade"] = grade(out["score"])
    return out


def grade(score):
    if score is None:
        return "N/A"
    if score >= 80:
        return "A"
    if score >= 65:
        return "B"
    if score >= 50:
        return "C"
    return "D"


GRADE_TEXT = {"A": "可直接加载，局部修补", "B": "清洗后可上线", "C": "先治理再上系统", "D": "不具备上线条件，需重建", "N/A": "样本不足"}
DIM_CN = {"uniqueness": "唯一性", "completeness": "完整性", "consistency": "一致性",
          "accuracy": "准确性", "linkage": "关联性", "currency": "时效性"}
DIM_EN = {"uniqueness": "Uniqueness", "completeness": "Completeness", "consistency": "Consistency",
          "accuracy": "Accuracy", "linkage": "Linkage", "currency": "Currency"}


def render_md(res, name, lang="zh"):
    dims = res["dims"]
    lines = []
    if lang == "en":
        lines.append(f"# Data Quality Scorecard — {name}\n")
        lines.append(f"Rows: **{res['rows']}**  |  Score: **{res['score']}/100**  |  Grade: **{res['grade']}** ({GRADE_TEXT[res['grade']]})\n")
        lines.append("| Dimension | Weight | Abnormality | Score (0-5) |")
        lines.append("|---|---|---|---|")
        for k, w in WEIGHTS.items():
            d = dims.get(k, {})
            rate = d.get("rate")
            rate_s = "n/a" if rate is None else f"{pct(rate)}%"
            sc = "n/a" if d.get("score") is None else f"{d['score']:.2f}"
            lines.append(f"| {DIM_EN[k]} | {int(w*100)}% | {rate_s} | {sc} |")
    else:
        lines.append(f"# 数据质量评分卡 — {name}\n")
        lines.append(f"行数 **{res['rows']}** ｜ 总分 **{res['score']}/100** ｜ 等级 **{res['grade']}**（{GRADE_TEXT[res['grade']]}）\n")
        lines.append("| 维度 | 权重 | 异常率 | 得分（0–5） |")
        lines.append("|---|---|---|---|")
        for k, w in WEIGHTS.items():
            d = dims.get(k, {})
            rate = d.get("rate")
            rate_s = "不适用" if rate is None else f"{pct(rate)}%"
            sc = "不适用" if d.get("score") is None else f"{d['score']:.2f}"
            lines.append(f"| {DIM_CN[k]} | {int(w*100)}% | {rate_s} | {sc} |")
    lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--out", default="out")
    ap.add_argument("--name", default=None)
    ap.add_argument("--lang", choices=["zh", "en"], default="zh")
    args = ap.parse_args()

    name = args.name or os.path.splitext(os.path.basename(args.csv))[0]
    df, sep, header_idx = read_any(args.csv)
    mapping = map_columns(df)
    res = compute(df, mapping)
    res.update({"file": os.path.basename(args.csv), "separator": sep, "header_row": header_idx + 1,
                "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M")})

    os.makedirs(args.out, exist_ok=True)
    base = os.path.join(args.out, f"scorecard_{name}")
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2, default=str)
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write(render_md(res, name, args.lang))

    print(f"{name}: rows={res['rows']} score={res['score']} grade={res['grade']} -> {base}.md")


if __name__ == "__main__":
    main()
