# GitHub Actions CI Pipeline with Test Selection and Flaky Failure Triage

A CI pipeline for a small Python application that

1. **selects only the tests affected by a change** (change-based test selection), and
2. **separates real failures from flaky ones** by re-running failures in isolation,
   then reports the likely cause, keeps a flakiness history and suggests quarantine.

## Project structure

```
app/                  sample application (cart, pricing, inventory, users, utils)
  network.py          simulated unreliable dependencies (source of flaky tests)
tests/                60 pytest tests; test_flaky_examples.py holds 2 deliberately flaky tests
  conftest.py         marks tests listed in ci/quarantine.json as non-blocking (xfail)
ci/
  select_tests.py     builds an import graph with `ast`, maps changed files -> test files
  flaky_triage.py     runs tests, re-runs failures, classifies REAL vs FLAKY, writes report
  results_plugin.py   pytest plugin that saves exact per-test results as JSON
  evaluate.py         experiments E1-E3 used in the report (results and analysis)
  quarantine.json     list of quarantined flaky tests
.github/workflows/ci.yml   the GitHub Actions pipeline
```

## How the pipeline works

| Trigger | What runs |
|---|---|
| Pull request | Tests affected by files changed vs. the base branch |
| Push to main | Tests affected by files changed since the previous push |
| Nightly (02:00 IST) | Full suite: safety net in case selection misses something |
| Manual (`workflow_dispatch`) | Optional full run |

**Test selection rules (conservative by design):**
- Changed `app/*.py` -> every test file that imports it directly *or transitively*
  (e.g. `utils.py` -> `inventory.py` -> `cart.py`, so `test_cart.py` is selected).
- Changed test file -> that test file.
- Changes to `requirements.txt`, `pytest.ini`, `conftest.py`, `ci/` or workflows -> full suite.
- Deleted or non-Python files inside `app/`/`tests/`, or a failed git diff -> full suite.
- Documentation (`*.md`, images) -> no tests.

**Flaky triage:** each failed test is re-run alone 3 times.
Fails every time -> `REAL_FAILURE` (build fails). Passes at least once -> `FLAKY`
(reported with a likely cause, build not blocked). History is kept between runs
with `actions/cache`; tests flaky 2+ times are suggested for quarantine.
Results appear in the job summary, as PR annotations, and as an uploaded artifact.

## Run locally (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python -m pytest                                   # plain run
python ci\select_tests.py --changed app/pricing.py # see what would be selected
python ci\flaky_triage.py --reruns 3               # full run with triage
python ci\evaluate.py --trials 20                  # experiments for the report
```
Set `$env:CI_DEMO_FLAKY="0"` to make the flaky tests stable.
Outputs go to `ci-results/` (report, JSON, history).

## Put it on GitHub

```powershell
git init
git add .
git commit -m "CI pipeline with test selection and flaky triage"
git branch -M main
git remote add origin https://github.com/<your-username>/<repo-name>.git
git push -u origin main
```
Then open the **Actions** tab. The first push runs the full suite (no previous commit to diff).

## Demo scenarios (good for screenshots and the live demo)

1. **Docs-only change:** edit README.md, push -> run skipped, "no tests needed".
2. **Targeted change:** new branch, edit a comment in `app/pricing.py`, open a PR
   -> only `test_pricing.py` and `test_cart.py` run (25 of 60 tests).
3. **Transitive change:** edit `app/utils.py` -> 4 test files selected.
4. **Flaky failure:** run a few times (Actions -> Run workflow, full run) -> a
   `FLAKY` warning appears but the build stays green; history table grows.
5. **Real bug:** in `app/cart.py` replace `self.inventory.release(sku, qty)` with `pass`,
   open a PR -> `REAL_FAILURE`, red build, error annotation on the PR.
6. **Quarantine:** add a suggested test ID to `ci/quarantine.json` -> it shows as xfail.

## Evaluation results (20 trials, 3 re-runs)

Full results are in `results/evaluation.md` (regenerate with `python ci/evaluate.py --trials 20`).
- Selection skipped on average 69.7% of tests for single-module changes.
- All 6 injected faults were caught by the selected subset (same as the full suite).
- On correct code, no-retry failed 11/20 builds because of flaky tests; triage failed 1/20
  and reported 14 of 15 flaky failures. Retry-until-pass also failed 1/20 but reported none.
- With a real bug, triage failed 20/20 builds. Across both scenarios, 3 of 36 flaky failures
  failed all 3 re-runs and were classified as real; no real failure was classified as flaky.

Flakiness is random, so each run gives slightly different numbers.

## Known limitations

- Static import analysis misses dynamic imports (`importlib`, plugins), relative imports,
  and dependencies on data files or environment; the nightly full run covers this.
- Selection works at test-file level, not individual test functions.
- Re-run classification is probabilistic: a flaky test can fail all N re-runs
  (misclassified as real) and a real bug that depends on timing can pass once.
- Order-dependent flakiness is not reproduced when a test is re-run alone.
- On a 60-test suite, time saved is small because pytest start-up dominates;
  the benefit grows with suite size.

Demo: documentation change.
