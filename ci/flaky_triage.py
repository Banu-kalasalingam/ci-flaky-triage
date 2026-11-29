#!/usr/bin/env python3
"""Run the selected tests, then triage every failure as REAL or FLAKY.

1. Run the selected tests once.
2. Re-run each failed test on its own N times.
   - fails every time  -> REAL_FAILURE (blocks the build)
   - passes at least once -> FLAKY (reported, does not block by default)
3. Attach a likely-cause hint from the error message.
4. Update a per-test history file (kept between CI runs with actions/cache)
   and suggest quarantine for tests seen flaky repeatedly.
5. Write a Markdown report to the GitHub job summary and JSON for artifacts.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUARANTINE_FILE = ROOT / "ci" / "quarantine.json"
QUARANTINE_THRESHOLD = 2  # flaky detections before we suggest quarantine

CAUSE_HINTS = [
    (("timeout", "timed out", "too slow", "budget"), "Timing-sensitive assertion / timeout"),
    (("unavailable", "connection", "network", "refused"), "Unreliable external service / network"),
    (("random", "seed"), "Uncontrolled randomness"),
]


def likely_cause(message):
    text = (message or "").lower()
    for keywords, label in CAUSE_HINTS:
        if any(k in text for k in keywords):
            return label
    return "Unknown: check logs (possible order dependency or shared state)"


def run_pytest(targets, json_path, env_extra=None):
    """Run pytest on targets; return (results dict, seconds, CompletedProcess)."""
    json_path = Path(json_path)
    if json_path.exists():
        json_path.unlink()
    env = os.environ.copy()
    env["CI_RESULTS_JSON"] = str(json_path)
    env.update(env_extra or {})
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "ci.results_plugin",
           "-p", "no:cacheprovider", *targets]
    start = time.perf_counter()
    proc = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    elapsed = time.perf_counter() - start
    results = json.loads(json_path.read_text()) if json_path.exists() else {}
    return results, elapsed, proc


def triage(targets, reruns, out_dir, env_extra=None):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results, elapsed, proc = run_pytest(targets, out_dir / "initial_results.json", env_extra)

    counts = {}
    for r in results.values():
        counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1

    failures = {}
    rerun_time = 0.0
    for nodeid, r in results.items():
        if r["outcome"] != "failed":
            continue
        attempts = []
        for _ in range(reruns):
            res, t, _ = run_pytest([nodeid], out_dir / "rerun_results.json", env_extra)
            rerun_time += t
            attempts.append(res.get(nodeid, {}).get("outcome", "error"))
        passes = attempts.count("passed")
        failures[nodeid] = {
            "verdict": "FLAKY" if passes else "REAL_FAILURE",
            "rerun_attempts": attempts,
            "rerun_passes": passes,
            "message": r.get("message", ""),
            "likely_cause": likely_cause(r.get("message")) if passes else "Deterministic failure: likely a real defect",
        }

    infra_error = proc.returncode not in (0, 1, 5) or (proc.returncode == 1 and not failures)
    return {
        "targets": targets,
        "results": results,
        "counts": counts,
        "failures": failures,
        "duration_s": round(elapsed, 2),
        "rerun_duration_s": round(rerun_time, 2),
        "pytest_returncode": proc.returncode,
        "infra_error": infra_error,
        "pytest_output_tail": proc.stdout[-2000:] + proc.stderr[-1000:] if infra_error else "",
    }


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def update_history(history, summary):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for nodeid, r in summary["results"].items():
        h = history.setdefault(nodeid, {"runs": 0, "failures": 0, "flaky_detections": 0, "real_failures": 0})
        h["runs"] += 1
        if r["outcome"] == "failed":
            h["failures"] += 1
            h["last_failure"] = now
        verdict = summary["failures"].get(nodeid, {}).get("verdict")
        if verdict == "FLAKY":
            h["flaky_detections"] += 1
        elif verdict == "REAL_FAILURE":
            h["real_failures"] += 1
    return history


def gate_decision(summary, fail_on_flaky):
    real = [n for n, f in summary["failures"].items() if f["verdict"] == "REAL_FAILURE"]
    flaky = [n for n, f in summary["failures"].items() if f["verdict"] == "FLAKY"]
    if summary["infra_error"]:
        return False, "pytest could not run correctly (collection or configuration error)"
    if real:
        return False, f"{len(real)} real failure(s) reproduced on every re-run"
    if flaky and fail_on_flaky:
        return False, f"{len(flaky)} flaky failure(s) and --fail-on-flaky is set"
    if flaky:
        return True, f"passed; {len(flaky)} flaky failure(s) reported but not blocking"
    return True, "all selected tests passed"


def render_report(selection, summary, history, suggestions, gate):
    ok, reason = gate
    c = summary["counts"]
    flaky = sum(1 for f in summary["failures"].values() if f["verdict"] == "FLAKY")
    real = sum(1 for f in summary["failures"].values() if f["verdict"] == "REAL_FAILURE")
    lines = [
        "## CI test run: selection and flaky-failure triage",
        "",
        f"**Gate: {'PASS ✅' if ok else 'FAIL ❌'}**: {reason}",
        "",
        f"**Selection mode:** `{selection.get('mode')}`",
    ]
    lines += [f"- {r}" for r in selection.get("reasons", [])]
    lines += [
        "",
        "| Metric | Value |", "|---|---|",
        f"| Tests executed | {len(summary['results'])} |",
        f"| Passed | {c.get('passed', 0)} |",
        f"| Failed on first run | {c.get('failed', 0)} |",
        f"| Classified FLAKY | {flaky} |",
        f"| Classified REAL_FAILURE | {real} |",
        f"| Skipped / quarantined (xfail) | {c.get('skipped', 0)} / {c.get('xfailed', 0) + c.get('xpassed', 0)} |",
        f"| Test time (first run) | {summary['duration_s']} s |",
        f"| Re-run time (triage) | {summary['rerun_duration_s']} s |",
        "",
    ]
    if summary["failures"]:
        lines += ["### Failures", "", "| Test | Verdict | Re-run passes | Likely cause | First error |",
                  "|---|---|---|---|---|"]
        for nodeid, f in sorted(summary["failures"].items()):
            msg = f["message"].replace("|", "\\|").replace("\n", " ")[:120]
            lines.append(f"| `{nodeid}` | {f['verdict']} | {f['rerun_passes']}/{len(f['rerun_attempts'])} "
                         f"| {f['likely_cause']} | {msg} |")
        lines.append("")
    if summary["infra_error"]:
        lines += ["### pytest output", "", "```", summary["pytest_output_tail"], "```", ""]
    if suggestions:
        lines += ["### Quarantine suggestions",
                  f"These tests were classified flaky at least {QUARANTINE_THRESHOLD} times. "
                  "Add them to `ci/quarantine.json` and open a ticket to fix them:", ""]
        lines += [f"- `{s}`" for s in suggestions]
        lines.append("")
    ranked = sorted(((h["flaky_detections"] / h["runs"], n, h) for n, h in history.items()
                     if h["flaky_detections"]), reverse=True)[:5]
    if ranked:
        lines += ["### Flakiest tests (history across runs)", "",
                  "| Test | Runs | Flaky detections | Flaky rate |", "|---|---|---|---|"]
        for rate, n, h in ranked:
            lines.append(f"| `{n}` | {h['runs']} | {h['flaky_detections']} | {rate:.0%} |")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Run tests with flaky-failure triage")
    parser.add_argument("--selection", default="ci-results/selection.json")
    parser.add_argument("--reruns", type=int, default=3)
    parser.add_argument("--out", default="ci-results")
    parser.add_argument("--fail-on-flaky", action="store_true")
    args = parser.parse_args()

    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    selection = load_json(ROOT / args.selection,
                          {"mode": "all", "tests": ["tests"], "reasons": ["no selection file; full suite"]})

    if selection["mode"] == "none":
        report = "## CI test run\n\nNo source files affecting tests changed, so no tests were run.\n"
        (out / "triage_report.md").write_text(report, encoding="utf-8")
        print(report)
        return 0

    summary = triage(selection["tests"], args.reruns, out)
    history_path = out / "flaky_history.json"
    history = update_history(load_json(history_path, {}), summary)
    history_path.write_text(json.dumps(history, indent=2))

    quarantined = set(load_json(QUARANTINE_FILE, {"tests": []}).get("tests", []))
    suggestions = sorted(n for n, h in history.items()
                         if h["flaky_detections"] >= QUARANTINE_THRESHOLD and n not in quarantined)

    gate = gate_decision(summary, args.fail_on_flaky)
    report = render_report(selection, summary, history, suggestions, gate)
    (out / "triage_report.md").write_text(report, encoding="utf-8")
    (out / "triage.json").write_text(json.dumps({k: v for k, v in summary.items() if k != "results"}
                                                | {"gate_passed": gate[0], "gate_reason": gate[1],
                                                   "quarantine_suggestions": suggestions}, indent=2))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(report)

    # GitHub annotations show up on the run page and the PR.
    for nodeid, f in summary["failures"].items():
        level = "error" if f["verdict"] == "REAL_FAILURE" else "warning"
        first_line = (f["message"].splitlines() or [""])[0][:200]
        print(f"::{level} title={f['verdict']}::{nodeid}: {first_line}")
    print(report)
    return 0 if gate[0] else 1


if __name__ == "__main__":
    sys.exit(main())
