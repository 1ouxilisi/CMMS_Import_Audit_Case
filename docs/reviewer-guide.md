# Reviewer guide — CMMS import audit

A 5-minute path for a hiring manager or data lead who does not want to read the whole repo.

## 1. See the result (1 minute)

Open the [project page](https://1ouxilisi.github.io/CMMS_Import_Audit_Case/) and the one-page case study. The headline is:

- 141 rows, 117 unique removal/install events, 60 engines, 7 part positions.
- Raw export: trust **4.3 / 100**, only **5** rows usable for interval math.
- After one global column-pair swap: trust **69.5 / 100**, **106** usable rows.
- 29 rows still fail for other reasons; the audit does not claim a clean table.

The one-page case PDF is [here](https://1ouxilisi.github.io/CMMS_Import_Audit_Case/CMMS_Import_Audit_Case_Study.pdf). The one-page verification addendum is [here](https://1ouxilisi.github.io/CMMS_Import_Audit_Case/CMMS_Verification_Addendum.pdf).

## 2. Check the numbers (2 minutes)

From the repo root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[test]"

python3 scripts/verify_claims.py
# VERIFY PASS (53/53 claims)

python3 scripts/decision_boundary.py
# BOUNDARY PASS
```

`verify_claims.py` re-runs the sample, the 500-resample engine-cluster bootstrap, the 5-fold engine holdout and both negative controls. It compares **53 headline values** against source data, not cached output. `decision_boundary.py` decomposes the three guards: date inversion ≥ 70%, TSN inversion ≥ 50%, and repaired trust gain > 15 points.

## 3. Inspect one row (1 minute)

```bash
cmms-audit data/sample_cmms_export.csv --out out --name sample --lang en
```

Then open `out/issues.csv` and look for:

- `B-6059 · HPT-03` — raw fail, repaired pass, 15 days on wing.
- `B-6036 · HPT-05` — raw looks plausible, repaired still fails; kept deliberately as a counter-example.

## 4. Check the engineering surface (1 minute)

| Claim | Where to look |
|---|---|
| Installable CLI + custom headers | `src/cmms_audit/cli.py`, `examples/custom_export.csv` |
| Regression tests | `tests/`, `pytest -q` |
| MCP server + 14-case eval | `mcp-server/`, `npm run eval` |
| Agent skill | `skills/cmms-import-audit/SKILL.md`, `npm run skill:check` |
| dbt warehouse + 24 SQL tests | `dbt/`, `python3 scripts/run_pipeline.py` |
| Orchestration | `orchestration/dagster_job.py` |
| Scale benchmark | `benchmark/scale.py` |
| CI | `.github/workflows/tests.yml` — seven jobs |

## What this does not prove

- It is an anonymized sample, not a client engagement.
- It does not write back to a CMMS, and it does not perform airworthiness or maintenance release.
- The bootstrap interval is descriptive, not causal; the holdout is grouped by engine, not by time or site.
- The 1M-row benchmark is a throughput test, not a quality claim.

If the question is “can this run on our export?”, start with the [intake note](intake.md).
