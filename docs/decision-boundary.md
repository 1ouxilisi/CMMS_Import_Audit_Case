# Why 70% / 50%?

The swap gate has three guards, not one:

1. date inversion rate at least 70%,
2. TSN inversion rate at least 50%,
3. repaired trust score more than 15 points above the raw build.

`python3 scripts/decision_boundary.py` recomputes those three inputs and shows which guard rejects each control.

| Case | Date inversion | TSN inversion | Trust gain | Decision |
|---|---:|---:|---:|---|
| sample | 0.939 | 0.938 | +65.2 | accept |
| repaired control | 0.038 | 0.062 | -65.2 | reject |
| dirty no-swap control | 0.173 | 0.194 | -43.9 | reject |

At the chosen gate the sample sits **+23.9 points** above the date threshold, **+43.8 points** above the TSN threshold, and **+50.2 points** above the trust-gain floor. The controls are not near-misses: both fail all three guards.

## The trust guard is not redundant

At a permissive 0.10 / 0.10 inversion-only gate, the dirty control would pass: its 17.3% date / 19.4% TSN inversion is locally dirty, not a whole-column swap. The 15-point trust-gain guard rejects it because the swap makes the table worse (trust 59.4 → 15.5). Removing that guard would make the detector accept a bad global repair.

## What this is not

This is a descriptive boundary check, not a calibration or a statistical test. The 70% / 50% thresholds and the 15-point gain were not pre-registered before the controls were written; the controls are a later falsification attempt. The result supports “the gate is not a single lucky point,” not “these are the optimal thresholds.”

`python3 scripts/decision_boundary.py` returns `BOUNDARY PASS`; the `verify` CI job runs it after the 53-claim check.
