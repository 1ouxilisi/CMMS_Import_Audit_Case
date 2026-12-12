---
name: cmms-import-audit
description: Audit a CMMS or maintenance export for whole-column date/TSN-CSN swaps, duplicate rows, overlapping intervals, missing fields, and interval usability. Use when a user provides a maintenance, removal, or spare-parts ledger and asks whether it is safe for interval, RUL, or stocking analysis.
version: 1.0.0
---

# CMMS import audit

Use this skill when a maintenance or spare-parts export looks complete but may not be safe for interval math. The audit is deterministic and read-only on the source file. It returns a row-level issue list, a repaired ledger, a trust score, and a usable-row count.

## When to use

- A user supplies a CSV/XLSX maintenance, removal, install, or spare-parts ledger.
- A user asks whether a CMMS/EAM export is usable for interval, RUL, or stocking analysis.
- A user sees implausible dates, TSN/CSN values, duplicate rows, or overlapping intervals.
- A user asks for a data-quality check before quoting a savings number or training a model.

## When not to use

- The file is not a maintenance or spare-parts ledger.
- The user only wants a generic CSV preview or column rename.
- The source system can be fixed directly and the user does not need an audit trail.
- The user asks for a guaranteed savings claim; this skill reports data quality, not financial outcomes.

## Tools

All tools are exposed by the local `cmms-audit-mcp` stdio server.

### `audit_cmms_export`

Runs the Python audit and writes `summary.json`, `report.html`, `issues.csv`, and `repaired_rows.csv`.

```json
{
  "path": "data/sample_cmms_export.csv",
  "out_dir": "out/agent",
  "name": "sample",
  "lang": "en"
}
```

- `path` (required): absolute path or path relative to the repo root.
- `schema_path` (optional): JSON mapping when source headers differ from the built-in aliases.
- `out_dir` (optional): defaults to a temp directory.
- `name` (optional): report name; defaults to the file stem.
- `lang` (optional): `en` or `zh`; defaults to `en`.

### `explain_audit_summary`

Reads a `summary.json` produced by `audit_cmms_export` and returns a compact verdict, before/after metrics, top issues, and next actions.

```json
{
  "summary_path": "out/agent/summary.json"
}
```

### `explain_b6059`

Returns the canonical one-row proof and the `B-6036` counter-example. It takes no arguments. Call it when the user asks for evidence that the mapping repair is real, not a row-level patch.

## Workflow

1. Confirm the input is a CMMS or maintenance ledger and that the path is readable.
2. Call `audit_cmms_export`. Do not pre-clean the file.
3. If the tool reports `swap_detected: true`, use `repaired_rows.csv` for interval math and keep `issues.csv` for row-level exceptions.
4. Call `explain_audit_summary` on the returned `summary_path` to get the verdict and top issues.
5. If the user questions the evidence, call `explain_b6059` and quote the exact values.
6. Report the result in this order: verdict, rows, trust before/after, usable before/after, top issues, safe next action.
7. If headers are unknown, stop and ask for a schema mapping; do not guess column meanings.

## Output contract

Report these fields when available:

- `rows`: total rows read.
- `trust_score` and `usable`: after repair.
- `raw_metrics.trust` and `raw_metrics.usable`: before repair.
- `swap_detected`: whether a global column-pair swap was accepted.
- `issue_counts`: duplicates, overlapping intervals, TSN inversions, reversed dates, CSN inversions, missing performance fields, missing key fields.
- `artifacts.issues` and `artifacts.repaired_rows`: paths for review.

Do not quote a savings percentage from a dirty export. The sample case is a 141-row anonymized ledger, not a client engagement.

## Evidence rules

- `B-6059 · HPT-03` is the canonical pass: raw off `2025-03-10`, on `2025-03-25`, TSN `407.9 → 498.4`; after the global swap, off `2025-03-25`, on `2025-03-10`, TSN `498.4 → 407.9`, 15 days on wing, pass.
- `B-6036 · HPT-05` is a counter-example, not a success case: it looks valid raw but remains one of the 29 failures after the swap.
- The 106 math-ready rows are a warehouse gate, not a 69.5 trust score. Both numbers come from the same repaired build.
- Downstream, a 24-test incremental dbt-duckdb layer reproduces the 106 math-ready rows; `dbt build` is `PASS=31` because it also includes 6 models and 1 seed. A second build must keep 141 rows / 106 usable (idempotency).

## Safety and limits

- The audit is read-only on the source file; it never writes back to a CMMS/EAM system.
- Do not delete duplicate or overlapping rows without an owner decision; export `issues.csv` for review.
- The MCP server is a local stdio integration, not a hosted service.
- The sample is **SAMPLE / anonymized / not a client case**. Do not present it as a customer outcome.
- `build()` parses rows in Python; the 1M-row benchmark is a throughput test, not a production SLA. `--bootstrap N` adds engine-cluster CIs; not causal.
- This skill does not call an LLM. It wraps deterministic checks and returns structured evidence.
