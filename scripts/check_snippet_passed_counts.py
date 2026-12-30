#!/usr/bin/env python3
"""Snippet `# N passed` comments vs live collect counts (Wave 923).

Scans site/**/*.html for `python3 -m pytest <target> ... # N passed`
lines. For each: the target must resolve under the snippet's `cd`
directory (repo root by default), and `pytest --collect-only -q
<target>` must collect exactly N tests. Stdlib only; collect-only
never executes the suites. Exit 0 = aligned, 1 = drift.
"""
import argparse
import html
import re
import subprocess
import sys
from pathlib import Path

SNIPPET = re.compile(
    r"python3 -m pytest\s+(\S+)\s+[^#<]*?#\s*(\d+)\s+passed")


def find_snippets(root):
    """Yield (page, target, claimed, cwd) per `# N passed` snippet.

    cwd is the directory implied by a preceding `cd` line in the same
    <pre> block (repo root by default)."""
    for page in sorted((Path(root) / "site").rglob("*.html")):
        text = html.unescape(page.read_text(encoding="utf-8"))
        for block in re.findall(r"<pre[^>]*>(.*?)</pre>", text, re.S):
            cwd = Path(root)
            for raw in block.splitlines():
                line = re.sub(r"<[^>]+>", "", raw)
                cd = re.match(r"\s*cd\s+(\S+)\s*$", line)
                if cd:
                    cwd = (cwd / cd.group(1)).resolve()
                    continue
                m = SNIPPET.search(line)
                if m:
                    yield page, m.group(1), int(m.group(2)), cwd


def collect_count(root, target):
    """Live test count for target, or None if pytest cannot collect it."""
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", target],
        cwd=root, capture_output=True, text=True, timeout=120)
    m = re.search(r"(\d+) tests? collected", r.stdout)
    return int(m.group(1)) if m else None


def check(root):
    root = Path(root)
    issues = []
    for page, target, claimed, cwd in find_snippets(root):
        if not (cwd / target).is_file():
            issues.append(
                f"{page.relative_to(root)}: {target} not under {cwd.relative_to(root)} "
                f"(snippet needs a cd first)")
            continue
        live = collect_count(cwd, target)
        if live is None:
            issues.append(f"{page.relative_to(root)}: {target} uncollectable")
        elif live != claimed:
            issues.append(
                f"{page.relative_to(root)}: {target} claims {claimed} passed, "
                f"collects {live}")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    issues = check(args.root)
    for i in issues:
        print("DRIFT", i)
    print("SNIPPET_COUNTS_OK" if not issues else f"SNIPPET_COUNTS_DRIFT {len(issues)}")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
