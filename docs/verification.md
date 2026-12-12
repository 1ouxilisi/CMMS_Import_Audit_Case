# Verification map

One command re-checks the headline claims from source data:

```bash
python3 scripts/verify_claims.py
# ...
# VERIFY PASS (53/53 claims)
```

The script does not read `out/summary.json` or any cached report. It runs the audit, bootstrap and holdout again, then runs both negative controls.

## What is covered

| Area | Values checked |
|---|---|
| Sample shape | 141 rows, 117 unique events, 60 engines, 7 part positions |
| Raw result | trust 4.3, pass/warn/fail 3/5/133, usable 5, inversion 0.939 / 0.938 |
| Repaired result | trust 69.5, pass/warn/fail 77/35/29, usable 106 |
| Issue counts | 42 missing performance / 5 reversed dates / 8 TSN / 5 CSN / 3 missing keys / 21 duplicates / 18 overlaps |
| Evidence | B-6059 repair to pass, 15 days; B-6036 remains a failure after the global swap, -13 days |
| Bootstrap | 500 resamples, 60 engine clusters, seed 17, trust CI 64.1–75.2, usable CI 98–112 |
| Holdout | 5/5 folds detect; positive trust and usable folds 5/5; trust gain median 63.4, range 60.7–73.9 |
| Repaired control | no swap, trust 69.5, usable 106, inversion 0.038 / 0.062 |
| Dirty control | no swap, trust 59.4, usable 92, inversion 0.173 / 0.194 |

## What is deliberately not covered

The 1M-row benchmark is a throughput measurement on one VM, so its wall time and peak RSS are not fixed by this script. The `64/64 checks` line in the case study refers to the report's readiness checks, not to the 53 claims above. Neither is used as a quality claim.

The `verify` CI job runs `python scripts/verify_claims.py` and `python scripts/decision_boundary.py` on every push and pull request. The gate decomposition is separate from the 53 headline claims; it checks that the sample clears all three guards and that both controls fail them.
