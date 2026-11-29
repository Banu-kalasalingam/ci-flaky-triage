# Evaluation results

## E1. Selection efficiency (baseline = full suite)

Full suite: 60 tests, mean wall time 0.33 s.

| Changed file | Mode | Test files | Tests run | Reduction vs full | Mean time (s) |
|---|---|---|---|---|---|
| app/cart.py | selected | 1 | 9 / 60 | 85.0% | 0.2 |
| app/inventory.py | selected | 2 | 18 / 60 | 70.0% | 0.22 |
| app/network.py | selected | 1 | 2 / 60 | 96.7% | 0.2 |
| app/pricing.py | selected | 2 | 25 / 60 | 58.3% | 0.21 |
| app/users.py | selected | 1 | 13 / 60 | 78.3% | 0.2 |
| app/utils.py | selected | 4 | 42 / 60 | 30.0% | 0.23 |
| README.md | none | 0 | 0 / 60 | 100.0% | 0.0 |
| requirements.txt | all | all | 60 / 60 | 0.0% | 0.26 |

Mean reduction over source-code changes: 69.7% of tests skipped.

## E2. Selection safety (fault injection)

| Mutant | File | Injected fault | Tests selected | Caught by selected | Caught by full suite |
|---|---|---|---|---|---|
| M1 | app/pricing.py | Discount sign flipped | 25 | Yes (5 failing) | Yes (5 failing) |
| M2 | app/pricing.py | Bulk-discount boundary off by one | 25 | Yes (2 failing) | Yes (2 failing) |
| M3 | app/utils.py | Normalisation no longer lowercases | 42 | Yes (5 failing) | Yes (5 failing) |
| M4 | app/inventory.py | Stock check off by one | 18 | Yes (1 failing) | Yes (1 failing) |
| M5 | app/users.py | Password length rule weakened | 13 | Yes (1 failing) | Yes (1 failing) |
| M6 | app/cart.py | Stock not released on remove | 9 | Yes (1 failing) | Yes (1 failing) |

Selected tests caught 6/6 injected faults; full suite caught 6/6.

## E3. Flaky-failure triage (20 runs per scenario, 3 re-runs per failure)

### Scenario A: clean code (only flaky failures possible)

| Strategy | Builds failed | Flaky failures made visible | Real failures caught |
|---|---|---|---|
| No retry (baseline 1) | 11/20 | 0 (all treated as real) | 0/0 |
| Retry-until-pass (baseline 2) | 1/20 | 0 (silently hidden) | 0/0 |
| Triage (this project) | 1/20 | 14/15 | 0/0 |

Flaky failures misclassified as real: 1. Real failures misclassified as flaky: 0. Mean re-run overhead per run: 0.53 s.

### Scenario B: real bug injected (M6: Stock not released on remove)

| Strategy | Builds failed | Flaky failures made visible | Real failures caught |
|---|---|---|---|
| No retry (baseline 1) | 20/20 | 0 (all treated as real) | 20/20 |
| Retry-until-pass (baseline 2) | 20/20 | 0 (silently hidden) | 20/20 |
| Triage (this project) | 20/20 | 19/21 | 20/20 |

Flaky failures misclassified as real: 2. Real failures misclassified as flaky: 0. Mean re-run overhead per run: 1.44 s.

