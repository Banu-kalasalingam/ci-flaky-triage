#!/usr/bin/env python3
"""Change-based test selection.

Builds a static import graph of app/ and tests/ with Python's ast module,
then selects only the test files that (directly or transitively) import a
changed module. It is deliberately conservative: anything it cannot reason
about safely makes it fall back to running the full suite.

Usage:
  python ci/select_tests.py --base origin/main      # PR: diff against base
  python ci/select_tests.py --changed app/cart.py   # explicit file list
  python ci/select_tests.py --all                   # force full suite
Writes ci-results/selection.json and, on GitHub Actions, step outputs.
"""
import argparse
import ast
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIRS = ("app", "tests")

# Changes here can affect every test, so they trigger the full suite.
RUN_ALL_FILES = {"requirements.txt", "pytest.ini", "pyproject.toml", "setup.cfg",
                 "tests/conftest.py"}
RUN_ALL_PREFIXES = ("ci/", ".github/workflows/")
# Changes here cannot affect test results.
IGNORED_SUFFIXES = (".md", ".png", ".jpg", ".gitignore")


def module_name(path: Path) -> str:
    parts = list(path.relative_to(ROOT).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def python_files():
    for folder in SOURCE_DIRS:
        yield from (ROOT / folder).rglob("*.py")


def direct_imports(path: Path, known: set) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path.relative_to(ROOT)))
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
            # "from app import cart" imports the module app.cart
            found.update(f"{node.module}.{alias.name}" for alias in node.names)
    return {name for name in found if name in known}


def build_graph():
    files = {module_name(p): p for p in python_files()}
    known = set(files)
    graph = {mod: direct_imports(path, known) for mod, path in files.items()}
    return graph, files


def dependencies(module, graph):
    """All modules reachable from `module` (transitive closure)."""
    seen, stack = set(), [module]
    while stack:
        for dep in graph.get(stack.pop(), ()):
            if dep not in seen:
                seen.add(dep)
                stack.append(dep)
    return seen


def is_test_file(path: str) -> bool:
    name = Path(path).name
    return path.startswith("tests/") and name.startswith("test_") and name.endswith(".py")


def select_tests(changed):
    """Return {"mode": all|selected|none, "tests": [...], "reasons": [...]}."""
    try:
        graph, files = build_graph()
    except SyntaxError as exc:
        return {"mode": "all", "tests": ["tests"], "changed": changed,
                "reasons": [f"could not parse {exc.filename or 'a source file'} (syntax error) -> full suite"]}
    test_modules = {m: p for m, p in files.items() if is_test_file(str(p.relative_to(ROOT).as_posix()))}
    closure = {m: dependencies(m, graph) for m in test_modules}

    selected, reasons = set(), []
    for raw in changed:
        path = raw.strip().replace("\\", "/")
        if not path:
            continue
        if path in RUN_ALL_FILES or path.startswith(RUN_ALL_PREFIXES):
            return {"mode": "all", "tests": ["tests"], "changed": changed,
                    "reasons": [f"{path}: CI/config change affects every test -> full suite"]}
        if path.endswith(IGNORED_SUFFIXES) or path.startswith("docs/"):
            reasons.append(f"{path}: documentation/asset, no tests needed")
            continue
        if path.startswith(SOURCE_DIRS):
            if not path.endswith(".py") or not (ROOT / path).exists():
                return {"mode": "all", "tests": ["tests"], "changed": changed,
                        "reasons": [f"{path}: deleted or non-Python source file -> full suite (safe fallback)"]}
            mod = module_name(ROOT / path)
            hits = {m for m in test_modules if m == mod or mod in closure[m]}
            for m in sorted(hits):
                rel = test_modules[m].relative_to(ROOT).as_posix()
                selected.add(rel)
            reasons.append(f"{path}: selects {', '.join(sorted(test_modules[m].name for m in hits)) or 'no tests'}")
            continue
        reasons.append(f"{path}: outside app/ and tests/, ignored")

    mode = "selected" if selected else "none"
    return {"mode": mode, "tests": sorted(selected), "changed": changed, "reasons": reasons}


def git_changed_files(base):
    for spec in (f"{base}...HEAD", f"{base}..HEAD"):
        proc = subprocess.run(["git", "diff", "--name-only", spec], cwd=ROOT,
                              capture_output=True, text=True)
        if proc.returncode == 0:
            return [line for line in proc.stdout.splitlines() if line.strip()]
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--base", help="git ref to diff against")
    group.add_argument("--changed", nargs="*", help="explicit list of changed files")
    group.add_argument("--all", action="store_true", help="select the whole suite")
    parser.add_argument("--output", default="ci-results/selection.json")
    args = parser.parse_args()

    if args.all:
        result = {"mode": "all", "tests": ["tests"], "changed": [],
                  "reasons": ["full run requested (nightly schedule or manual)"]}
    elif args.changed is not None:
        result = select_tests(args.changed)
    else:
        base = args.base or "HEAD~1"
        changed = None if set(base) <= {"0"} else git_changed_files(base)
        if changed is None:
            result = {"mode": "all", "tests": ["tests"], "changed": [],
                      "reasons": [f"could not diff against '{base}' (new branch or shallow clone) -> full suite"]}
        else:
            result = select_tests(changed)

    out = ROOT / args.output
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))

    print(f"Selection mode: {result['mode']}")
    for reason in result["reasons"]:
        print(f"  - {reason}")
    print("Tests:", " ".join(result["tests"]) or "(none)")

    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as fh:
            fh.write(f"mode={result['mode']}\n")
            fh.write(f"tests={' '.join(result['tests'])}\n")


if __name__ == "__main__":
    main()
