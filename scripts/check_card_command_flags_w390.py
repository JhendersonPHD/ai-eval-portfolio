#!/usr/bin/env python3
"""ft7 Wave 390 — benchmark-card snippet flags vs live --help.

Distinct from W953 copy-vs-JSON and W607 snippet-footnote alignment:
every command in the 5 audit pages' data-copy-cmd combined block must
(1) name a script that exists relative to the ai-eval-portfolio root
(handling ../build/), and (2) use only flags the script's own --help
accepts. A renamed flag or moved script fails here before a recruiter
finds it. Pure stdlib, offline. Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
COPY_RE = re.compile(r'data-copy-cmd="([^"]+)"')
FLAG_RE = re.compile(r"--[a-z][a-z0-9-]*")


def _help_flags(script: Path) -> set[str] | None:
    try:
        out = subprocess.run([sys.executable, str(script), "--help"],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if out.returncode != 0:
        return None
    return set(FLAG_RE.findall(out.stdout + out.stderr))


_PYTEST_FLAGS: set[str] | None = None
_PYTEST_FLAGS_TRIED = False


def _pytest_flags() -> set[str] | None:
    global _PYTEST_FLAGS, _PYTEST_FLAGS_TRIED
    if _PYTEST_FLAGS_TRIED:
        return _PYTEST_FLAGS
    _PYTEST_FLAGS_TRIED = True
    try:
        out = subprocess.run(["pytest", "--help"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    _PYTEST_FLAGS = set(FLAG_RE.findall(out.stdout + out.stderr)) if out.returncode == 0 else None
    return _PYTEST_FLAGS


def check_page(text: str, root: Path) -> list[str]:
    lines = [html.unescape(v) for v in COPY_RE.findall(text)]
    combined = [v for v in lines if "\n" in v]
    if not combined:
        return ["no combined data-copy-cmd block"]
    issues = []
    for cmd in combined[0].splitlines():
        parts = cmd.split()
        if not parts:
            continue
        if parts[0] == "pytest":
            flags = _pytest_flags()
            if flags is None:
                issues.append("no --help for pytest")
            else:
                for flag in FLAG_RE.findall(cmd):
                    if flag not in flags:
                        issues.append(f"pytest: flag {flag} not in --help")
            continue
        if parts[0] != "python3" or len(parts) < 2:
            issues.append(f"not a python3/pytest command: {cmd!r}")
            continue
        script = (root / parts[1]).resolve()
        if not script.is_file():
            issues.append(f"command target missing: {parts[1]}")
            continue
        flags = _help_flags(script)
        if flags is None:
            issues.append(f"no --help for {parts[1]}")
            continue
        for flag in FLAG_RE.findall(cmd):
            if flag not in flags:
                issues.append(f"{parts[1]}: flag {flag} not in --help")
    return issues

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"no such root: {root}", file=sys.stderr)
        return 2
    rc = 0
    for name in PAGES:
        p = root / "site" / name
        issues = check_page(p.read_text(encoding="utf-8"), root) if p.is_file() else ["page missing"]
        print(("OK  " if not issues else "DRIFT ") + f"site/{name}")
        for i in issues:
            print(f"  - {i}")
        rc = rc or bool(issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
