#!/usr/bin/env python3
"""Experiments for the Results and Analysis chapter.

E1  Selection efficiency: tests run with selection vs. the full suite
    (baseline) for a change to each application module.
E2  Selection safety: inject known bugs (mutants) and check that the
    selected subset catches every bug that the full suite catches.
E3  Flaky triage accuracy: repeated runs with deliberately flaky tests,
    with and without a real bug, compared with two baselines:
      - no retry (any failure fails the build)
      - retry-until-pass (like pytest-rerunfailures: hides flakiness)

Run:  python ci/evaluate.py --trials 20
Writes ci-results/evaluation.md and ci-results/evaluation.json
"""
import argparse
import json
import os
import shutil
import statistics
import sys
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ci.flaky_triage import run_pytest, triage  # noqa: E402
from ci.select_tests import select_tests  # noqa: E402

os.environ["PYTHONDONTWRITEBYTECODE"] = "1"  # mutants must never be cached
STABLE = {"CI_DEMO_FLAKY": "0"}
FLAKY_ON = {"CI_DEMO_FLAKY": "1"}
OUT = ROOT / "ci-results" / "eval"

KNOWN_FLAKY = {
    "tests/test_flaky_examples.py::test_exchange_rate_remote_call",
    "tests/test_flaky_examples.py::test_slow_operation_within_budget",
}

MUTANTS = [
    ("M1", "app/pricing.py", "(100 - percent)", "(100 + percent)", "Discount sign flipped"),
    ("M2", "app/pricing.py", "if quantity >= 10:", "if quantity > 10:", "Bulk-discount boundary off by one"),
    ("M3", "app/utils.py", ".strip().lower()", ".strip()", "Normalisation no longer lowercases"),
    ("M4", "app/inventory.py", "< qty:", "<= qty:", "Stock check off by one"),
    ("M5", "app/users.py", "len(password) < 8", "len(password) < 6", "Password length rule weakened"),
    ("M6", "app/cart.py", "        self.inventory.release(sku, qty)", "        pass",
     "Stock not released on remove"),
]
REAL_BUG = MUTANTS[5]  # used in scenario B of E3


def clear_bytecode():
    for cache in ROOT.glob("app/**/__pycache__"):
        shutil.rmtree(cache, ignore_errors=True)


@contextmanager
def mutant(path, old, new):
    file = ROOT / path
    original = file.read_text()
    assert original.count(old) == 1, f"mutant text not unique in {path}: {old!r}"
    file.write_text(original.replace(old, new))
    clear_bytecode()
    try:
        yield
    finally:
        file.write_text(original)
        clear_bytecode()


def failed(results):
    return {n for n, r in results.items() if r["outcome"] == "failed"}


def e1_selection_efficiency(repeats):
    full_times, full = [], None
    for _ in range(repeats):
        full, t, _ = run_pytest(["tests"], OUT / "r.json", STABLE)
        full_times.append(t)
    total = len(full)
    per_file = {}
    for nodeid in full:
        per_file[nodeid.split("::")[0]] = per_file.get(nodeid.split("::")[0], 0) + 1

    rows = []
    changes = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "app").glob("*.py")
                     if p.name != "__init__.py") + ["README.md", "requirements.txt"]
    for change in changes:
        sel = select_tests([change])
        if sel["mode"] == "none":
            n, t = 0, 0.0
        else:
            n = total if sel["mode"] == "all" else sum(per_file.get(f, 0) for f in sel["tests"])
            t = statistics.mean(run_pytest(sel["tests"], OUT / "r.json", STABLE)[1] for _ in range(repeats))
        rows.append({"change": change, "mode": sel["mode"], "files": len(sel["tests"]) if sel["mode"] == "selected" else ("all" if sel["mode"] == "all" else 0),
                     "tests_run": n, "reduction_pct": round(100 * (1 - n / total), 1),
                     "time_s": round(t, 2)})
    return {"total_tests": total, "full_time_s": round(statistics.mean(full_times), 2), "rows": rows}


def e2_selection_safety():
    rows = []
    for mid, path, old, new, desc in MUTANTS:
        with mutant(path, old, new):
            sel = select_tests([path])
            sel_res, _, _ = run_pytest(sel["tests"], OUT / "r.json", STABLE)
            full_res, _, _ = run_pytest(["tests"], OUT / "r.json", STABLE)
        rows.append({"id": mid, "file": path, "description": desc,
                     "tests_selected": len(sel_res), "caught_by_selected": bool(failed(sel_res)),
                     "caught_by_full": bool(failed(full_res)),
                     "failing_tests_selected": len(failed(sel_res)), "failing_tests_full": len(failed(full_res))})
    return rows


def e3_scenario(trials, reruns, real_failures):
    stats = {"trials": trials, "runs_with_any_failure": 0,
             "no_retry_build_failures": 0, "retry_build_failures": 0, "triage_build_failures": 0,
             "flaky_failures_seen": 0, "flaky_reported_by_triage": 0, "flaky_reported_by_retry": 0,
             "flaky_misclassified_real": 0, "real_failures_seen": 0, "real_classified_real": 0,
             "real_misclassified_flaky": 0, "rerun_seconds": []}
    for i in range(trials):
        s = triage(["tests"], reruns, OUT / f"trial", FLAKY_ON)
        fails = s["failures"]
        if fails:
            stats["runs_with_any_failure"] += 1
            stats["no_retry_build_failures"] += 1
        # retry-until-pass baseline: build fails only if a test never passes on retry
        if any(f["rerun_passes"] == 0 for f in fails.values()):
            stats["retry_build_failures"] += 1
        if any(f["verdict"] == "REAL_FAILURE" for f in fails.values()):
            stats["triage_build_failures"] += 1
        for nodeid, f in fails.items():
            if nodeid in KNOWN_FLAKY:
                stats["flaky_failures_seen"] += 1
                if f["verdict"] == "FLAKY":
                    stats["flaky_reported_by_triage"] += 1
                else:
                    stats["flaky_misclassified_real"] += 1
            elif nodeid in real_failures:
                stats["real_failures_seen"] += 1
                if f["verdict"] == "REAL_FAILURE":
                    stats["real_classified_real"] += 1
                else:
                    stats["real_misclassified_flaky"] += 1
        stats["rerun_seconds"].append(s["rerun_duration_s"])
    stats["mean_rerun_overhead_s"] = round(statistics.mean(stats.pop("rerun_seconds")), 2)
    return stats


def e3_flaky_triage(trials, reruns):
    clean = e3_scenario(trials, reruns, real_failures=set())
    mid, path, old, new, desc = REAL_BUG
    with mutant(path, old, new):
        truth, _, _ = run_pytest(["tests"], OUT / "r.json", STABLE)
        real = failed(truth)
        buggy = e3_scenario(trials, reruns, real_failures=real)
    return {"clean": clean, "with_real_bug": buggy, "real_bug": f"{mid}: {desc}",
            "real_failing_tests": sorted(real)}


def to_markdown(e1, e2, e3, trials, reruns):
    L = ["# Evaluation results", "",
         "## E1. Selection efficiency (baseline = full suite)", "",
         f"Full suite: {e1['total_tests']} tests, mean wall time {e1['full_time_s']} s.", "",
         "| Changed file | Mode | Test files | Tests run | Reduction vs full | Mean time (s) |",
         "|---|---|---|---|---|---|"]
    for r in e1["rows"]:
        L.append(f"| {r['change']} | {r['mode']} | {r['files']} | {r['tests_run']} / {e1['total_tests']} "
                 f"| {r['reduction_pct']}% | {r['time_s']} |")
    sel_rows = [r for r in e1["rows"] if r["mode"] == "selected"]
    if sel_rows:
        L += ["", f"Mean reduction over source-code changes: "
              f"{statistics.mean(r['reduction_pct'] for r in sel_rows):.1f}% of tests skipped."]
    L += ["", "## E2. Selection safety (fault injection)", "",
          "| Mutant | File | Injected fault | Tests selected | Caught by selected | Caught by full suite |",
          "|---|---|---|---|---|---|"]
    for r in e2:
        L.append(f"| {r['id']} | {r['file']} | {r['description']} | {r['tests_selected']} "
                 f"| {'Yes' if r['caught_by_selected'] else 'No'} ({r['failing_tests_selected']} failing) "
                 f"| {'Yes' if r['caught_by_full'] else 'No'} ({r['failing_tests_full']} failing) |")
    caught = sum(r["caught_by_selected"] for r in e2)
    L += ["", f"Selected tests caught {caught}/{len(e2)} injected faults; "
          f"full suite caught {sum(r['caught_by_full'] for r in e2)}/{len(e2)}."]
    L += ["", f"## E3. Flaky-failure triage ({trials} runs per scenario, {reruns} re-runs per failure)", ""]
    for name, s in (("Scenario A: clean code (only flaky failures possible)", e3["clean"]),
                    (f"Scenario B: real bug injected ({e3['real_bug']})", e3["with_real_bug"])):
        L += [f"### {name}", "",
              "| Strategy | Builds failed | Flaky failures made visible | Real failures caught |",
              "|---|---|---|---|",
              f"| No retry (baseline 1) | {s['no_retry_build_failures']}/{s['trials']} | 0 (all treated as real) "
              f"| {s['real_failures_seen']}/{s['real_failures_seen']} |",
              f"| Retry-until-pass (baseline 2) | {s['retry_build_failures']}/{s['trials']} | 0 (silently hidden) "
              f"| {s['real_classified_real']}/{s['real_failures_seen']} |",
              f"| Triage (this project) | {s['triage_build_failures']}/{s['trials']} "
              f"| {s['flaky_reported_by_triage']}/{s['flaky_failures_seen']} "
              f"| {s['real_classified_real']}/{s['real_failures_seen']} |",
              "",
              f"Flaky failures misclassified as real: {s['flaky_misclassified_real']}. "
              f"Real failures misclassified as flaky: {s['real_misclassified_flaky']}. "
              f"Mean re-run overhead per run: {s['mean_rerun_overhead_s']} s.", ""]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=20)
    ap.add_argument("--reruns", type=int, default=3)
    ap.add_argument("--repeats", type=int, default=3, help="timing repetitions in E1")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    clear_bytecode()
    print("E1 selection efficiency..."); e1 = e1_selection_efficiency(args.repeats)
    print("E2 selection safety..."); e2 = e2_selection_safety()
    print("E3 flaky triage..."); e3 = e3_flaky_triage(args.trials, args.reruns)
    md = to_markdown(e1, e2, e3, args.trials, args.reruns)
    (ROOT / "ci-results" / "evaluation.md").write_text(md, encoding="utf-8")
    (ROOT / "ci-results" / "evaluation.json").write_text(json.dumps({"e1": e1, "e2": e2, "e3": e3}, indent=2))
    print(md)


if __name__ == "__main__":
    main()
