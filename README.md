# CMMS Import Audit — runnable case study

![tests](https://github.com/1ouxilisi/CMMS_Import_Audit_Case/actions/workflows/tests.yml/badge.svg)

A small, runnable data-quality audit for a CMMS / maintenance export. It detects a **column-pair swap** (removal/install dates and TSN/CSN) and returns a line-by-line issue list instead of silently “cleaning” rows.

**Sample data, anonymized. Not a client case.** The sample is a 141-row maintenance export from the wider MRO project; the numbers below are reproducible from `data/sample_cmms_export.csv`.

**Project page:** https://1ouxilisi.github.io/CMMS_Import_Audit_Case/  
**Live sample report:** https://1ouxilisi.github.io/CMMS_Import_Audit_Case/sample_report.html
**Application kit:** [docs/application-kit.md](docs/application-kit.md) — copy blocks and interview answers.  
**Reviewer path:** [docs/reviewer-guide.md](docs/reviewer-guide.md) — a 5-minute check of the result, the numbers and the engineering surface.  
**Intake:** [docs/intake.md](docs/intake.md) — what to send, how to anonymize it, and what you get back.  
**Commercial pack:** [docs/commercial/](docs/commercial/) — SOW, white-label license and design-partner program.

<img src="docs/preview.png" alt="One-page CMMS import audit case study" width="720">

## Result on the sample

| | Raw export | After one mapping swap |
|---|---:|---:|
| Trust score / 100 | 4.3 | 69.5 |
| Pass / warn / fail | 3 / 5 / 133 | 77 / 35 / 29 |
| Usable for interval math | 5 | 106 |
| Unique events | 117 | 117 |

Issue counts after repair: 21 duplicate rows, 18 overlapping intervals, 8 TSN inversions, 5 reversed dates, 5 CSN inversions, 42 missing performance fields, 3 missing key fields.

The detector does **not** edit rows one by one. It compares two builds of the same table — as-is and with the two column pairs swapped — and accepts the swap only when the inversion rates are high and trust improves materially.

With `--bootstrap 500`, a paired engine-cluster bootstrap resamples the 60 engines (not rows) and reports uncertainty: repaired trust 95% CI **64.1–75.2**, usable rows **98–112**, and trust gain positive in **100%** of resamples (95% CI **56.8–73.8**). Rows from one engine are correlated, so the cluster is the engine; the interval is a robustness check, not a causal claim.

With `--holdout 5`, the same swap rule is fitted on four-fifths of the engines and evaluated on the held-out fifth. All **5/5** folds detect the swap; held-out trust gain median **63.4** (range **60.7–73.9**), usable gain **18–21** rows. This checks that the decision rule transfers to unseen engines; it is not a time-based or customer validation.

## Negative controls

- `data/repaired_control.csv` is the repaired table re-exported with the same headers. Re-auditing it returns `swap_detected=false`, trust **69.5**, usable **106** — the detector does not re-swap an already repaired table.
- `data/no_swap_control.csv` keeps the repaired mapping but injects row-level date/TSN defects in roughly one row in eight. Date inversion is **17.3%** and TSN inversion **19.4%**, below the 70% / 50% gate; the audit rejects the global swap, reporting trust **59.4** and usable **92** rather than forcing a column-wide repair.

Both files are synthetic controls derived from the sample, not client data.

## Why 70% / 50%?

The gate has three guards: date inversion ≥ 70%, TSN inversion ≥ 50%, and a repaired trust gain > 15 points. At the chosen gate the sample sits **+23.9 points** above the date threshold, **+43.8 points** above the TSN threshold, and **+50.2 points** above the trust-gain floor. The controls fail all three.

The trust guard is not redundant: at a permissive 10% / 10% inversion-only gate the dirty control would pass, but the 15-point gain guard rejects it because the swap makes trust worse (59.4 → 15.5). `python3 scripts/decision_boundary.py` prints the decomposition and returns `BOUNDARY PASS`. This is a descriptive boundary check, not a calibration; see [docs/decision-boundary.md](docs/decision-boundary.md).

## One-row evidence

A useful **success** example is `B-6059 · HPT-03`:

| Field | Raw | Repaired |
|---|---|---|
| Off date | 2025-03-10 | 2025-03-25 |
| On date | 2025-03-25 | 2025-03-10 |
| TSN off | 407.9 | 498.4 |
| TSN on | 498.4 | 407.9 |
| Row level | fail | pass |
| Days on wing | — | 15 |

`B-6036 · HPT-05` is a **mapping example, not a success case**. Raw off `2025-05-23`, on `2025-05-10`, TSN `846.6 → 771.3` looks like a valid event; after the global swap it becomes off `2025-05-10`, on `2025-05-23`, TSN `771.3 → 846.6` and is correctly flagged as a remaining failure. A global mapping fix can make an individually plausible row invalid — which is why the audit reports 29 remaining failures, not zero.

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[test]"

cmms-audit data/sample_cmms_export.csv --out out --name sample --lang en --bootstrap 500 --holdout 5
pytest -q
python3 benchmark/scale.py
```

The legacy entry point still works: `python3 src/cli.py ...`.

Outputs in `out/`:

- `summary.json` — machine-readable audit result
- `report.md` — human-readable brief
- `report.html` — self-contained client-ready report
- `issues.csv` — one row per detected issue
- `repaired_rows.csv` — normalized rows after the mapping decision

### Use it on another export

The built-in aliases cover the sample’s Chinese and English headers. For a different CMMS/EAM export, copy `schema.example.json`, add the exact source headers, and pass it with `--schema`:

```bash
cp schema.example.json schema.my_export.json
# edit canonical field -> [source header, ...]
cmms-audit path/to/export.csv --schema schema.my_export.json --out out/acme
```

A two-row external-header example is committed at `examples/custom_export.csv`; it runs with `schema.example.json`.

Required canonical fields are `eng`, `pn`, and `off`; `on`, `tsn_*`, `csn_*`, and `note` are used when present. Unknown mappings fail before any report is written.

## Verify every claim in one command

`scripts/verify_claims.py` re-runs the sample with the full 500-resample bootstrap and 5-fold engine holdout, runs both negative controls, and compares 53 values against the numbers used in this README, the case study and the application kit. It reads source data, not cached output.

```bash
python3 scripts/verify_claims.py
# VERIFY PASS (53/53 claims)
```

The `verify` CI job runs the same command. A changed headline number fails the command. The full claim-to-check map is in [docs/verification.md](docs/verification.md); a one-page reviewer addendum is at `docs/CMMS_Verification_Addendum.pdf`.

A generated sample of the self-contained HTML report is at `docs/sample_report.html`.

## MCP server (TypeScript)

`mcp-server/` wraps the Python audit as a stdio MCP server for agent clients. It exposes `audit_cmms_export`, `explain_audit_summary`, and `explain_b6059`, with explicit JSON schemas, an end-to-end smoke test, and a 14-case tool-contract eval.

```bash
cd mcp-server
npm ci
npm run build
npm run smoke
npm run eval
```

See [mcp-server/README.md](mcp-server/README.md) for client configuration and limits. The server is a sample integration, not a hosted service.

## Agent skill

`skills/cmms-import-audit/SKILL.md` packages the audit as a portable skill for MCP-capable agent clients. It defines trigger conditions, the order of tool calls, the B-6059 / B-6036 evidence rules, and the output contract. Install notes are in [skills/README.md](skills/README.md).

```bash
cd mcp-server
npm run skill:check
```

The validator checks the frontmatter, the three tool names, the evidence pair, the sample disclaimer, and the line budget. It is a structural check, not a model-quality benchmark.

## dbt warehouse layer (DuckDB)

`dbt/` turns the audited output into a warehouse layer: staging → quality flags → marts, with 24 SQL tests and a visible lineage graph. It reproduces the 106 math-ready rows by excluding negative intervals, TSN/CSN inversions, missing critical fields, and exact-key duplicates.

```bash
cd dbt
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
dbt seed --profiles-dir .
dbt build --profiles-dir .
dbt docs generate --profiles-dir .
```

Result: `PASS=31` (24 data tests + 6 models + 1 seed), `WARN=0 ERROR=0`; 141 rows, 60 engines, 7 part positions, 106 math-ready. `fct_engine_intervals` is incremental (unique `event_uid`, 7-day `off_date` lookback); run `dbt build --full-refresh` once if you are upgrading an existing DuckDB file from an older version. This is dbt-duckdb, not a Snowflake production deployment; the model SQL is portable, but warehouse-specific performance and permissions are not tested. See [dbt/README.md](dbt/README.md) for model and test details.

![dbt lineage](dbt/docs/lineage.png)

## End-to-end pipeline

`scripts/run_pipeline.py` runs the full handoff: Python audit → seed conversion → `dbt seed` → `dbt build` → parity gate, then optionally repeats `dbt build` to prove the incremental fact is idempotent. It fails if the audit and the warehouse disagree on row count, unique event IDs, usable rows, the swap decision, or the B-6059 / B-6036 evidence rows, and writes `out/pipeline/pipeline_result.json`.

```bash
pip install -e ".[test]"
pip install -r dbt/requirements.txt
python3 scripts/run_pipeline.py --repeat 2
```

The CI `pipeline` job runs the same command. This is an integration gate, not an orchestrator: it proves the Python output can drive the dbt layer, that both gates agree, and that a second incremental build does not duplicate or drop rows. `fct_engine_intervals` is a real incremental model (`event_uid` unique key, 7-day `off_date` lookback). A separate four-op Dagster job wraps the same steps, adds a two-retry policy on the dbt build, and defines a daily 02:00 Asia/Shanghai schedule that a real Dagster instance can register and start; a daemon that actually ticks it and snapshots are still future work.

## Dagster orchestration

`orchestration/dagster_job.py` defines four ops — audit, seed, dbt build, parity — and runs `dbt build` twice inside the build op. The build op has `RetryPolicy(max_retries=2)`, and `daily_schedule` defines a 02:00 Asia/Shanghai run. `orchestration/verify.py` checks the cron, timezone, and an actual two-attempt retry probe; `orchestration/deploy_smoke.py` creates a temporary `DAGSTER_HOME`, registers the schedule, starts it, asserts `RUNNING`, and stops it. No daemon is running, so the schedule will not fire on its own.

```bash
pip install -r orchestration/requirements.txt
python -m orchestration.run_job
```

The CI `orchestration` job runs the same command. The ops call the same Python functions as the CLI, so this is orchestration, not a second implementation.

## Architecture

```text
CSV / XLSX
  └─ read_any()          encoding, separator, header-offset detection
      └─ map_columns()   Chinese/English aliases → canonical fields
          ├─ build(swap=False)  raw rows + per-row checks
          └─ build(swap=True)   dates and TSN/CSN pairs swapped as whole columns
              └─ decide: accept swap only if date/TSN inversion rates are high
                  └─ analyze()  trust score, usable rows, issue list, windows
                      └─ summary.json / report.md / report.html / issues.csv
```

Checks include: required keys, date order, TSN direction, CSN direction, missing performance fields, hours/cycle ratio, duplicate rows, overlapping intervals, and abnormally short time on wing.

## Scale benchmark

Measured on this VM, single process, Python 3.12 + pandas, wall time includes interpreter start. `141` uses the real sample; larger sizes use synthetic exports with the same schema and a 100% column swap.

| Rows | Wall time | Peak RSS | Swap detected | Repaired trust | Usable |
|---:|---:|---:|---|---:|---:|
| 141 (sample) | 1.87 s | 57.6 MB | yes | 69.5 | 106 |
| 1,410 | 1.66 s | 61.8 MB | yes | 94.5 | 1,410 |
| 14,100 | 2.37 s | 97.4 MB | yes | 93.8 | 14,100 |
| 141,000 | 10.46 s | 440.6 MB | yes | 93.7 | 141,000 |
| 1,000,000 | 80.30 s | 2,840.8 MB | yes | 88.3 | 1,000,000 |

The 1M-row run is a throughput test, not a quality claim: the synthetic file is intentionally clean apart from the global swap, and the generator caps distinct engines at 50,000. `build()` now consumes `df.to_dict("records")` instead of `iterrows`, which cut the 141k run from 17.8 s to 10.5 s; the remaining cost is per-row Python date/number parsing, not pandas iteration.

## What this is / is not

- **Is:** a rule-based data-quality pipeline with a reproducible sample, row-level issue log, a clear mapping-repair decision, an optional paired engine-cluster bootstrap for uncertainty, an engine-grouped holdout check for transfer, two negative controls, a three-guard decision-boundary check, and a one-command verifier for 53 headline values; a TypeScript MCP adapter that exposes the audit to agent clients; a portable agent skill with a CI validator; a 24-test incremental dbt warehouse layer that reproduces the 106 math-ready rows and survives a repeat build without duplication; and a four-op Dagster job with the same parity gate, a two-retry build, and a daily schedule that a Dagster instance can register and start.
- **Is not:** an LLM, a RAG system, a production SaaS, or evidence of a real customer engagement.
- **Not claimed:** that every CMMS export has this exact defect, that 1M rows is the customer scale, or that the MCP server is a hosted product. The benchmark only shows the current implementation can process that size on one CPU.

## What I would do next

1. Vectorize the remaining per-row date/number parsing and benchmark 5M rows; add chunked XLSX ingestion.
2. Extend the bootstrap to a pre-registered decision rule with a minimum effect size; the current interval is descriptive, not a formal test.
3. Add an optional LLM layer that turns the issue list into a cited natural-language summary, with a small eval set and a rule-based baseline. The deterministic checks stay authoritative.
4. Run a Dagster daemon with persistent run storage and alerting; the schedule can already be registered and started by an instance, but nothing ticks it on a cron. Add a Snowflake profile skeleton.
5. Test on one real, anonymized export with a written data-processing agreement.

## Tests

`tests/test_audit.py` covers:

- header offset and 9-column mapping
- raw 4.3 / 5 usable vs repaired 69.5 / 106 usable
- inversion rates and issue counts
- `B-6059` as a valid repair example
- `B-6036` as a mapping example that remains a failure after the global swap
- the engine-cluster bootstrap CI brackets 69.5 trust / 106 usable, and the HTML report renders it
- engine-grouped 5-fold holdout keeps folds disjoint and improves held-out trust in 5/5 folds
- repaired control is not re-swapped; dirty no-swap control is rejected

```text
13 passed
```

## Files

```text
data/sample_cmms_export.csv   # 141-row sample, 2 preamble lines + header
src/cli.py                    # CLI + summary/output writers
src/fleet_intel.py            # reader/build/checks/analyze/bootstrap/render
src/scorecard.py              # read_any(): encoding, separator, header offset
tests/test_audit.py           # 13 regression tests
benchmark/scale.py            # synthetic scale test + peak RSS
scripts/run_pipeline.py       # audit -> dbt seed/build -> parity + repeat-build gate
orchestration/                # four-op Dagster job + retry + startable daily schedule
benchmark/results.json        # last benchmark output
scripts/verify_claims.py      # one-command check of every headline number
scripts/decision_boundary.py  # three-guard decomposition and margins
mcp-server/                   # TypeScript MCP server + smoke test
skills/cmms-import-audit/     # portable agent skill + install notes
dbt/                          # 24-test incremental dbt-duckdb warehouse layer + lineage
docs/CMMS_Import_Audit_Case_Study.pdf  # one-page case study
docs/CMMS_Verification_Addendum.pdf   # one-page v0.14 verification addendum
docs/reviewer-guide.md        # 5-minute review path
docs/intake.md                # anonymized CMMS intake note
docs/commercial/              # SOW, white-label license, design-partner program
```

## License
MIT — see [LICENSE](LICENSE).
