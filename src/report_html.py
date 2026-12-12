#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Self-contained HTML report for a CMMS import audit."""
from html import escape


def _num(value, digits=1):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _verdict(summary):
    trust = summary.get("trust_score") or 0
    if trust >= 80:
        return "Usable after the mapping fix. Remaining defects are listed below."
    if trust >= 50:
        return "Usable for interval math, but review the remaining defects before planning."
    return "Do not use for planning until the mapping is fixed."


def render(summary, title=None):
    name = escape(str(title or summary.get("name") or "CMMS import audit"))
    file_name = escape(str(summary.get("file") or ""))
    rows = summary.get("rows", 0)
    unique = summary.get("unique_events", 0)
    trust = summary.get("trust_score", 0)
    usable = summary.get("usable", 0)
    detected = bool(summary.get("swap_detected"))
    raw = summary.get("raw_metrics") or {}
    repaired = summary.get("repaired_metrics") or {}
    boot = summary.get("bootstrap") or {}
    issues = sorted((summary.get("issue_counts") or {}).items(), key=lambda x: (-x[1], x[0]))
    columns = summary.get("columns") or {}
    failures = summary.get("sample_failures") or []

    issue_rows = "".join(
        f"<tr><td>{escape(str(k))}</td><td class='num'>{v}</td></tr>" for k, v in issues
    ) or "<tr><td colspan='2'>No issues reported.</td></tr>"

    column_rows = "".join(
        f"<tr><td>{escape(str(k))}</td><td>{escape(str(v))}</td></tr>" for k, v in columns.items()
    )

    failure_rows = []
    for item in failures:
        issue_text = "; ".join(
            f"{escape(str(i.get('type', '')))} ({escape(str(i.get('level', '')))})"
            for i in item.get("issues", [])
        )
        failure_rows.append(
            "<tr>"
            f"<td>{escape(str(item.get('eng', '')))}</td>"
            f"<td>{escape(str(item.get('pn', '')))}</td>"
            f"<td>{escape(str(item.get('off') or '—'))}</td>"
            f"<td>{escape(str(item.get('on') or '—'))}</td>"
            f"<td>{escape(issue_text)}</td>"
            "</tr>"
        )
    failure_table = "".join(failure_rows) or "<tr><td colspan='5'>No sample failures.</td></tr>"

    boot_html = ""
    if boot:
        rci = boot.get("repaired_trust_ci95") or [None, None]
        uci = boot.get("repaired_usable_ci95") or [None, None]
        gci = boot.get("trust_gain_ci95") or [None, None]
        share = boot.get("trust_gain_positive_share")
        share_txt = f"{share * 100:.0f}%" if isinstance(share, (int, float)) else "—"
        boot_html = f"""
  <h2>Robustness check</h2>
  <p>Paired engine-cluster bootstrap, <b>{boot.get('n_boot')}</b> resamples over <b>{boot.get('clusters')}</b> engines.
  Repaired trust 95% CI <b>{_num(rci[0])}–{_num(rci[1])}</b>; usable rows <b>{uci[0]}–{uci[1]}</b>.
  Trust gain is positive in <b>{share_txt}</b> of resamples (95% CI {_num(gci[0])}–{_num(gci[1])}).</p>
"""

    holdout = summary.get("holdout") or {}
    hold_html = ""
    if holdout:
        fold_rows = "".join(
            f"<tr><td>{f.get('fold')}</td><td>{'yes' if f.get('detected') else 'no'}</td>"
            f"<td class='num'>{_num(f.get('test_raw_trust'))}</td><td class='num'>{_num(f.get('test_trust'))}</td>"
            f"<td class='num'>{f.get('trust_gain')}</td><td class='num'>{f.get('usable_gain')}</td></tr>"
            for f in holdout.get("per_fold", [])
        )
        hold_html = f"""
  <h2>Generalization check</h2>
  <p>Engine-grouped <b>{holdout.get('folds')}</b>-fold holdout (seed {holdout.get('seed')}). The swap rule is fitted only on the training engines and evaluated on held-out engines.
  Detected in <b>{holdout.get('detected_folds')}/{holdout.get('folds')}</b> folds; held-out trust gain median <b>{holdout.get('trust_gain_median')}</b>
  (range {holdout.get('trust_gain_min')}–{holdout.get('trust_gain_max')}), usable gain {holdout.get('usable_gain_min')}–{holdout.get('usable_gain_max')} rows.</p>
  <table>
    <thead><tr><th>Fold</th><th>Swap detected</th><th class="num">Raw trust</th><th class="num">Held-out trust</th><th class="num">Trust gain</th><th class="num">Usable gain</th></tr></thead>
    <tbody>{fold_rows}</tbody>
  </table>
"""

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name} — CMMS import audit</title>
<style>
  :root {{ --ink:#17211b; --muted:#5e6b63; --line:#d9e0da; --green:#1b6b4a; --bg:#f5f8f5; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink); font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif; }}
  .page {{ max-width:980px; margin:0 auto; padding:48px 34px 60px; }}
  .eyebrow {{ color:var(--green); font-size:12px; font-weight:700; letter-spacing:.12em; text-transform:uppercase; }}
  h1 {{ margin:8px 0 4px; font-size:34px; line-height:1.12; letter-spacing:-.02em; }}
  .sub {{ color:var(--muted); margin:0 0 28px; }}
  .verdict {{ border-left:4px solid var(--green); background:#fff; padding:14px 18px; margin:22px 0 26px; }}
  .grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; }}
  .card {{ background:#fff; border:1px solid var(--line); padding:14px 16px; }}
  .card .n {{ font-size:26px; font-weight:750; letter-spacing:-.02em; }}
  .card .l {{ color:var(--muted); font-size:12px; margin-top:4px; }}
  h2 {{ font-size:18px; margin:30px 0 10px; }}
  table {{ width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--line); }}
  th,td {{ text-align:left; padding:9px 11px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ font-size:11px; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); }}
  td.num, th.num {{ text-align:right; white-space:nowrap; }}
  tr:last-child td {{ border-bottom:0; }}
  code {{ background:#e9efe9; padding:2px 6px; font-size:13px; }}
  .footer {{ color:var(--muted); font-size:12px; margin-top:34px; border-top:1px solid var(--line); padding-top:14px; }}
  @media (max-width:720px) {{ .page {{ padding:30px 18px; }} .grid {{ grid-template-columns:repeat(2,1fr); }} h1 {{ font-size:26px; }} }}
</style>
</head>
<body>
<main class="page">
  <div class="eyebrow">CMMS import audit · sample report</div>
  <h1>{name}</h1>
  <p class="sub">{file_name} · {rows} rows · {unique} unique events · header row {summary.get('header_row', '—')}</p>

  <div class="verdict"><b>Verdict:</b> {escape(_verdict(summary))}</div>

  <div class="grid">
    <div class="card"><div class="n">{_num(trust)}</div><div class="l">trust score / 100</div></div>
    <div class="card"><div class="n">{usable} / {rows}</div><div class="l">usable rows</div></div>
    <div class="card"><div class="n">{'yes' if detected else 'no'}</div><div class="l">column-pair swap detected</div></div>
    <div class="card"><div class="n">{summary.get('pass', 0)} / {summary.get('warn', 0)} / {summary.get('fail', 0)}</div><div class="l">pass / warn / fail</div></div>
  </div>

  <h2>Before and after one mapping fix</h2>
  <table>
    <thead><tr><th>Metric</th><th class="num">Raw</th><th class="num">After swap</th></tr></thead>
    <tbody>
      <tr><td>Trust score</td><td class="num">{_num(raw.get('trust'))}</td><td class="num">{_num(repaired.get('trust'))}</td></tr>
      <tr><td>Usable rows</td><td class="num">{raw.get('usable', '—')}</td><td class="num">{repaired.get('usable', '—')}</td></tr>
      <tr><td>Pass / warn / fail</td><td class="num">{raw.get('pass', '—')} / {raw.get('warn', '—')} / {raw.get('fail', '—')}</td><td class="num">{repaired.get('pass', '—')} / {repaired.get('warn', '—')} / {repaired.get('fail', '—')}</td></tr>
    </tbody>
  </table>
{boot_html}{hold_html}
  <h2>Issue list</h2>
  <table>
    <thead><tr><th>Issue</th><th class="num">Rows</th></tr></thead>
    <tbody>{issue_rows}</tbody>
  </table>

  <h2>Mapping used</h2>
  <table>
    <thead><tr><th>Canonical field</th><th>Source column</th></tr></thead>
    <tbody>{column_rows}</tbody>
  </table>

  <h2>Sample failures</h2>
  <table>
    <thead><tr><th>Engine</th><th>Part</th><th>Off</th><th>On</th><th>Issues</th></tr></thead>
    <tbody>{failure_table}</tbody>
  </table>

  <p class="footer"><b>SAMPLE / anonymized / not a client case.</b><br>
  Reproduce: <code>cmms-audit &lt;export.csv&gt; --out out</code> · Python / pandas · no source-system writes.</p>
</main>
</body>
</html>
"""
    return html
