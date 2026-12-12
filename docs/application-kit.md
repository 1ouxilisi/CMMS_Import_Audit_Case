# Application kit — CMMS import audit

Use these blocks in a CV, LinkedIn, cold email or interview. Keep the sample disclaimer: this is an anonymized case, not a client engagement.

## One line

Built a Python/pandas audit that found a whole-column date/TSN swap in a 141-row CMMS export, recovering 106 usable rows from 5; shipped as an installable CLI with 13 tests, a 53-claim source verifier, a three-guard decision boundary, a TypeScript MCP server with a portable agent skill, a 14-case eval, a 24-test incremental dbt warehouse layer and a 1M-row benchmark.

## Three lines

- The export looked complete but only 5 of 141 rows were usable for interval math.
- One global column-pair swap recovered 101 rows: usable 5→106, trust score 4.3→69.5.
- Packaged as an installable CLI (`cmms-audit`), custom header schema, self-contained HTML report, TypeScript MCP server with a portable agent skill, 14-case tool-contract eval, 24-test incremental dbt-duckdb warehouse layer, 13 tests, a 53-claim verifier, a gate-margin check and CI.

## Email / LinkedIn paragraph

One recent project is a CMMS import audit. A maintenance export looked complete, but the removal/install date pair and the TSN/CSN pair had been swapped as whole columns; only 5 of 141 rows were usable. I built a Python/pandas audit that compares the raw and swapped builds, accepts the swap only when inversion rates are high and trust improves, and returns a line-by-line issue list instead of silently cleaning rows. The result was 106 usable rows and a trust score of 69.5/100. It is now an installable CLI with custom header mapping, a self-contained HTML report, 13 regression tests, a one-command 53-claim verifier, a three-guard boundary check, CI and a 1M-row benchmark. Sample data, anonymized — not a client case.

## Interview answers

**What exactly was wrong?**
Two pairs of columns were exchanged: removal/install dates and TSN/CSN. Row-by-row cleaning would have hidden it, because many individual rows still looked plausible. The audit compares two builds of the same table and only accepts the global swap when the evidence is strong.

**How did you detect it?**
The raw build had 93.9% reversed date pairs and 93.8% negative TSN deltas. After swapping both pairs as whole columns, trust rose from 4.3 to 69.5 and usable rows from 5 to 106. The acceptance rule requires high inversion rates plus a material trust improvement.

**What is the single-row proof?**
`B-6059 · HPT-03`: raw off 2025-03-10, on 2025-03-25, TSN 407.9→498.4 (fail). After the swap: off 2025-03-25, on 2025-03-10, 15 days on wing (pass). `B-6036` is deliberately kept as a counter-example: it looks valid raw but remains one of the 29 failures after the swap.

**How do you know it is not overfit?**
The swap rule is fitted on four-fifths of the engines and tested on the held-out fifth: 5/5 folds detect the swap, held-out trust gain median 63.4 (60.7–73.9), usable gain 18–21 rows. A 500-resample paired engine-cluster bootstrap gives repaired trust 64.1–75.2 and usable rows 98–112; the trust gain is positive in 100% of resamples. Two negative controls keep the detector honest: re-auditing the repaired table returns no swap, and a table with 17.3% date / 19.4% TSN inversion is still rejected. Thirteen regression tests cover the 5→106 / 4.3→69.5 result, issue counts, B-6059, B-6036, custom headers, HTML output, the holdout and both controls. `scripts/verify_claims.py` re-runs 53 headline values from source and fails on drift; the `verify` CI job runs it. A separate gate decomposition shows the sample sits 23.9 / 43.8 points above the 70% / 50% thresholds, and that a permissive 10% / 10% inversion-only gate would accept the dirty control — the 15-point trust guard rejects it. A separate 24-test incremental dbt layer rebuilds the warehouse view, reproduces the 106 math-ready rows, and stays at 141 rows / 106 usable after a second build. CI runs both on every push. The 1M-row benchmark is a throughput test, not a quality claim.

**What are the limits?**
It is a sample, not a client case. It does not write to the source system, does not do sensor-based remaining-life prediction, and `build()` still parses rows in Python; vectorizing that parsing is the next step beyond 1M rows. The bootstrap interval is descriptive, not a causal estimate, and it resamples 60 engines, so it is wide. The holdout is grouped by engine, not by time or site, so it does not prove future or cross-site transfer. The audit reports 29 remaining failures rather than pretending the data is clean.

## If the role is AI tooling / MCP

- Added a TypeScript MCP server (`mcp-server/`) on `@modelcontextprotocol/sdk` with three tools: `audit_cmms_export`, `explain_audit_summary`, `explain_b6059`.
- The server wraps the deterministic Python audit over stdio; it does not call an LLM and does not let the model invent row-level evidence.
- Added a 14-case tool-contract eval with a zero-information control: `14/14` tool, `0/14` control, 3 tool calls, ~1.4–2.1 s including Python startup. It is explicitly a contract eval, not a model-quality benchmark.
- Added a portable agent skill (`skills/cmms-import-audit/SKILL.md`) with trigger conditions, tool order, B-6059 / B-6036 evidence rules, and an output contract; `npm run skill:check` validates it in CI.
- End-to-end smoke test starts the server, lists tools, audits the 141-row sample, asserts `106` usable rows / trust `69.5`, and checks the `B-6059` row.
- This is the part that maps to AI-tool / MCP roles: tool schemas, subprocess boundary, error handling, a domain-specific explanation tool, and an eval gate.

## If the role is data engineering / analytics engineering

- Added a dbt-duckdb warehouse layer (`dbt/`) with staging, intermediate, and mart models; 24 SQL tests; a visible lineage graph; and an incremental `fct_engine_intervals` keyed on `event_uid`.
- Added `scripts/run_pipeline.py`: Python audit → seed conversion → `dbt seed` → `dbt build` → parity gate → repeat build. It fails if the two layers disagree on 141 rows, 141 unique event IDs, 106 usable rows, the swap decision, or B-6059 / B-6036, or if the second build changes the result.
- Added `orchestration/dagster_job.py`: four ops (audit, seed, dbt build, parity) with the same gate; `python -m orchestration.run_job` executes it in-process.
- The warehouse gate reproduces the Python audit's `106` math-ready rows by excluding negative intervals, TSN/CSN inversions, missing critical fields, and exact-key duplicates.
- Tests assert row count `141`, engines `60`, parts `7`, audit levels `77/35/29`, flags `5/8/5`, `B-6059` (15 days, pass), `B-6036` (-13 days, fail), and exactly `106` math-ready rows.
- Limits: dbt-duckdb, not Snowflake production; no Dagster daemon or cron tick yet; the job runs in-process, and the 02:00 schedule can be registered and started by an instance but is stopped after the smoke test. No snapshots. The incremental fact uses a 7-day `off_date` lookback, not a full CDC merge. The model SQL is portable; warehouse-specific performance and permissions are not tested.

## Do not say

- “This saved a client 16.2%.” The corrected sample number is 12.1%; the 16.2% was the dirty-data claim.
- “This is a customer case.” It is anonymized sample data.
- “It fixes every row.” It fixes the mapping; 29 rows still fail for other reasons.

## Links

- Project page: https://1ouxilisi.github.io/CMMS_Import_Audit_Case/
- Repo: https://github.com/1ouxilisi/CMMS_Import_Audit_Case
- Sample report: https://1ouxilisi.github.io/CMMS_Import_Audit_Case/sample_report.html
- MCP server: https://github.com/1ouxilisi/CMMS_Import_Audit_Case/tree/main/mcp-server
- Agent skill: https://github.com/1ouxilisi/CMMS_Import_Audit_Case/tree/main/skills/cmms-import-audit
- dbt warehouse: https://github.com/1ouxilisi/CMMS_Import_Audit_Case/tree/main/dbt
- CV: https://1ouxilisi.github.io/CMMS_Import_Audit_Case/Hongxin_Zhang_CV.pdf
- Verification addendum: https://1ouxilisi.github.io/CMMS_Import_Audit_Case/CMMS_Verification_Addendum.pdf
- Reviewer guide: https://github.com/1ouxilisi/CMMS_Import_Audit_Case/blob/main/docs/reviewer-guide.md
- Intake note: https://github.com/1ouxilisi/CMMS_Import_Audit_Case/blob/main/docs/intake.md
- Commercial pack (SOW, white-label license, design partners): https://github.com/1ouxilisi/CMMS_Import_Audit_Case/tree/main/docs/commercial
