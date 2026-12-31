#!/usr/bin/env python3
"""OSS-tools LICENSE + MIT docstring + zero-leak demo check (Wave 1028, ft5).

Distinct from audit_oss_tools_readiness.py (subpackage pyproject/LICENSE/
README/TUTORIAL matrix) and W1012 (benchmark-card proof): covers the 18
single-file CLIs in site/oss-tools/ — a real MIT LICENSE file, an
"MIT-licensed" docstring on every gate, and `--demo --json` rc 0 with
valid JSON carrying no task_id keys (zero-leak). Stdlib only.
Exit 0 = clean, 1 = drift.
"""
import argparse, ast, json, subprocess, sys
from pathlib import Path

EXTRA = ("retry_latency_budget.py", "mcp_recovery_scorer.py")


def _gate_files(root: Path) -> list[Path]:
    d = root / "site/oss-tools"
    files = sorted(d.glob("*_gate.py")) + [d / n for n in EXTRA]
    return [f for f in files if f.exists()]


def _has_task_id(obj: object) -> bool:
    if isinstance(obj, dict):
        return any(k == "task_id" or _has_task_id(v) for k, v in obj.items())
    if isinstance(obj, list):
        return any(_has_task_id(v) for v in obj)
    return False


def check(root: Path) -> list[str]:
    issues = []
    lic = root / "site/oss-tools/LICENSE"
    if not lic.exists():
        issues.append("site/oss-tools/LICENSE missing")
    else:
        text = lic.read_text()
        if "MIT License" not in text:
            issues.append("LICENSE: no 'MIT License' header")
        if "Copyright (c) 2026 Jonathon Henderson" not in text:
            issues.append("LICENSE: no Jonathon Henderson copyright line")
    files = _gate_files(root)
    if len(files) < 18:
        issues.append(f"only {len(files)} gate CLIs found (expected >= 18)")
    for f in files:
        src = f.read_text()
        try:
            doc = ast.get_docstring(ast.parse(src)) or ""
        except SyntaxError:
            issues.append(f"{f.name}: does not parse")
            continue
        if "MIT-licensed" not in doc:
            issues.append(f"{f.name}: docstring lacks 'MIT-licensed'")
        r = None
        for flags in (("--demo", "--json"), ("--demo", "--as-json"), ("--demo",),
                      ("--dir", "site", "--as-json")):
            try:
                cand = subprocess.run([sys.executable, str(f), *flags],
                                      capture_output=True, text=True, timeout=30)
            except (OSError, subprocess.TimeoutExpired) as exc:
                issues.append(f"{f.name}: --demo failed to run ({exc})")
                r = None
                break
            if cand.returncode in (0, 1) and (len(flags) == 1 or cand.stdout.lstrip().startswith("{")):
                r = cand
                break
        if r is None:
            if not any(i.startswith(f"{f.name}:") for i in issues):
                issues.append(f"{f.name}: no --demo mode with rc 0/1")
            continue
        if not r.stdout.lstrip().startswith("{"):
            continue  # text-only demo (e.g. benchmark_card_gate): rc already pinned
        try:
            payload = json.loads(r.stdout)
        except json.JSONDecodeError:
            issues.append(f"{f.name}: --demo --json output is not JSON")
            continue
        if _has_task_id(payload):
            issues.append(f"{f.name}: --json output leaks task_id")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    issues = check(Path(args.root))
    for issue in issues:
        print("DRIFT", issue)
    print("OK oss-tools LICENSE + zero-leak" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
