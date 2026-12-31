#!/usr/bin/env python3
"""Static-pin currency sweep (mm2 Wave 437). Stdlib only.

Every re-stamp wave moves the collect census (Wave 437: 6,107 -> 6,260 while
this wave ran). The live gates (w562 grace, w618, w926) compare the 5 PAGES
and the JSON against `pytest --collect-only`; NONE of them sweep the test
family's own absolute literals, so a pin written in an earlier wave rots in
silence and goes red as collateral. Wave 437 found exactly one:
test_benchmark_card_counts_w330 asserted the stale "6,107" against the HTML it
reads from site/.

Law — provenance, not naming. A numeric claim is a LIVE pin only when the
value it is asserted against is bound at MODULE level from a real artifact:
  - `NAME = (ROOT / "site/...").read_text(...)` or `json.loads((... site/...))`
  - `NAME = subprocess.run(...)`  ->  asserts on `NAME.stdout`
Everything else (function-local fixtures, tmp_path trees, `canned[...]`,
`sync_text` outputs, comments) is synthetic and stays excluded. The first cut
of this gate keyed on UPPERCASE and produced 29 false positives; the adversary
pass named the failure mode — case correlates with constants but proves nothing
about where the bytes came from — so the check follows the assignment instead.

Census comparison uses the W562 grace window (120 tests): the suite grows
between siblings' commits, so exact equality would flake by construction.
SUMMARY not-reproducible claims are exact (live is 5, a stable design number).

CLI: python3 scripts/check_static_pin_currency_w437.py   (rc 0 = current)
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GRACE = 120  # same window as check_collect_census_live.py (W562)
SUMMARY_RE = re.compile(r"SUMMARY: (\d+) not-reproducible")
CENSUS_RE = re.compile(r"\(?([\d,]{4,}) in tests/ \+ (\d+) in matcher-bench/tests")
ATTR_PIN_RE = re.compile(r'\["tests_collected"\]\s*==\s*([\d,]{4,})')
MODULE_ASSIGN = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$")
STREAM_SOURCE = re.compile(r"subprocess\.(?:run|check_output|Popen)|os\.popen")
PIN_STMT = ("assert", "for token in")
SELF_EXCLUDE = "test_static_pin_currency_w437.py"


def live_summary(root, run):
    r = run([sys.executable, "run_all_benchmarks.py", "--summary"], root)
    m = SUMMARY_RE.search(r.stdout)
    if not m:
        raise RuntimeError(f"no SUMMARY line: rc={r.returncode}")
    return int(m.group(1))


def live_census(root, run):
    out = []
    for target in ("tests/", "matcher-bench/tests"):
        r = run([sys.executable, "-m", "pytest", "-q", "--collect-only",
                 target], root)
        m = re.search(r"(\d+) tests? collected", r.stdout)
        if r.returncode not in (0, 5) or not m:
            raise RuntimeError(f"collect {target} failed rc={r.returncode}")
        out.append(int(m.group(1)))
    return tuple(out)


def live_bindings(lines):
    """(text_vars, stream_vars): module-level names bound from real artifacts."""
    text_vars, stream_vars = set(), set()
    for _, line in lines:
        if not line.strip() or line[:1].isspace() or line.lstrip().startswith("#"):
            continue
        m = MODULE_ASSIGN.match(line)
        if not m:
            continue
        name, rhs = m.group(1), m.group(2)
        if STREAM_SOURCE.search(rhs):
            stream_vars.add(name)
        elif "site" in rhs and re.search(r"read_text|json\.loads|open\(", rhs):
            text_vars.add(name)
    return text_vars, stream_vars


def _alt(names):
    return "|".join(map(re.escape, sorted(names)))


def pins(path):
    """Live pins in one file: [(kind, lineno, tests_or_summary, matcher)]."""
    lines = list(enumerate(
        path.read_text(encoding="utf-8").splitlines(), 1))
    text_vars, stream_vars = live_bindings(lines)
    live_ref = (re.compile(r"(?: in | == )?(?:%s)\[" % _alt(text_vars))
                if text_vars else None)
    membership = (re.compile(r" in (?:%s)\b" % _alt(text_vars))
                  if text_vars else None)
    stream_ref = (re.compile(r"\b(?:%s)\.stdout\b|\bstdout\b" % _alt(stream_vars))
                  if stream_vars else None)
    found = []
    for lineno, line in lines:
        s = line.strip()
        if s.startswith("#") or not s.startswith(PIN_STMT):
            continue
        is_live = any(p and p.search(line)
                      for p in (membership, live_ref, stream_ref))
        if not is_live:
            continue
        for m in ATTR_PIN_RE.finditer(line):
            found.append(("census", lineno, int(m.group(1).replace(",", "")), None))
        for m in SUMMARY_RE.finditer(line):
            found.append(("summary", lineno, int(m.group(1)), None))
        for m in CENSUS_RE.finditer(line):
            n = int(m.group(1).replace(",", ""))
            if n >= 1000:
                found.append(("census", lineno, n, int(m.group(2))))
    return sorted(found)


def check(root, run=None):
    root = Path(root)
    run = run or (lambda cmd, cwd: subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, timeout=240))
    summary = live_summary(root, run)
    census = live_census(root, run)
    issues = []
    for path in sorted(list((root / "tests").glob("*.py"))
                       + list((root / "scripts").glob("check_*.py"))):
        if path.name == SELF_EXCLUDE:
            continue  # its fixtures are deliberate stale literals
        seen = set()
        for kind, lineno, a, b in pins(path):
            if (kind, lineno, a) in seen:
                continue
            seen.add((kind, lineno, a))
            if kind == "summary" and a != summary:
                issues.append(f"{path.name}:{lineno} asserts SUMMARY"
                              f" not-reproducible={a}, live is {summary}")
            elif kind == "census" and abs(a - census[0]) > GRACE:
                issues.append(f"{path.name}:{lineno} asserts census"
                              f" ({a}, {b}), live is {census}")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args(argv)
    try:
        issues = check(args.root)
    except RuntimeError as e:
        print(f"PIN_CURRENCY_ERROR {e}")
        return 2
    for i in issues:
        print("STALE_PIN", i)
    print("PIN_CURRENCY_OK" if not issues else f"PIN_CURRENCY_STALE {len(issues)}")
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
