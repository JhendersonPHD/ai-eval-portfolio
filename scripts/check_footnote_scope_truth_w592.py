#!/usr/bin/env python3
"""Footnote scope-truth gate (W592). Stdlib only.

The W562 census gate (check_collect_census_live.py) compares a stamped
"N in tests/" figure against a LIVE `pytest --collect-only tests` run, and the
W437 currency gate binds the same target list — both measure the tests/ scope.
What NEITHER gate can see is a stamp whose *scope label* is wrong: Wave 997
stamped the bare ROOTDIR collect (24,507) as "in tests/" on all five card
pages. It was stale-high (inflated), which W562 does flag, but the fix a
future wave would reach for — restamping the bare number because the page
prose says `pytest -q` collects it — re-introduces the mislabel. This gate
names the class directly:

  1. STAMP-vs-LABEL: a census stamped "N in tests/" must sit within GRACE of
     the live tests-scoped collect (same rule as W562, restated here so the
     scope law is enforced in one readable place).
  2. LABEL-TRUTH: when the bare ROOTDIR collect is known (passed in or
     measured with --live) and EXCEEDS the tests-scoped figure by more than
     GRACE, no page may stamp that rootdir figure under the "in tests/"
     label — the exact W997 defect. A rootdir-scoped figure is only lawful
     under an explicit rootdir/bare-collect label.

Read-only; no writes; offline. Exit 0 = truthful, 1 = mislabel/staleness,
2 = measurement failed. `--root R` for tmp fixtures; `runner` injectable for
tests. W591 lineage: gates measure committed/live truth, never vibes.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

PAGES = ["site/recruiter-benchmark-card.html", "site/index.html",
         "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html"]
CENSUS_RE = re.compile(r"([\d,]+) in tests/ \+ ([\d,]+) in matcher-bench/tests")
TOTAL_RE = re.compile(r"=\s*([\d,]+) total")
COLLECTED_RE = re.compile(r"(\d+) tests? collected")
GRACE = 120  # same window as check_collect_census_live.py (W562)


def _run(cmd, root):
    return subprocess.run(cmd, cwd=root, capture_output=True, text=True,
                          timeout=300)


def live_count(root, target, run=_run):
    r = run([sys.executable, "-m", "pytest", "-q", "--collect-only", target],
            root)
    m = COLLECTED_RE.search(r.stdout)
    if r.returncode not in (0, 5) or not m:
        raise RuntimeError(f"collect {target} failed rc={r.returncode}")
    return int(m.group(1))


def stamps(root):
    """[(rel, n_tests, n_matcher, total_mismatch)] from every card page."""
    out = []
    for rel in PAGES:
        p = Path(root) / rel
        if not p.is_file():
            raise RuntimeError(f"missing page {rel}")
        text = p.read_text(encoding="utf-8")
        found = sorted({tuple(int(g.replace(",", "")) for g in m.groups())
                        for m in CENSUS_RE.finditer(text)})
        totals = {int(t.replace(",", "")) for t in TOTAL_RE.findall(text)}
        if not found:
            out.append((rel, None, None, False))
            continue
        for n, m in found:
            # mismatch only when a total is stamped and it isn't n + m
            out.append((rel, n, m, bool(totals) and (n + m) not in totals))
    return out


def audit(root, live_tests=None, live_root=None, matcher=5, grace=GRACE):
    """(issues) — live_tests/live_root None = label-truth rule skipped."""
    issues = []
    try:
        rows = stamps(root)
    except RuntimeError as e:
        return [str(e)]
    for rel, n, m, mismatch in rows:
        if n is None:
            issues.append(f"{rel}: no 'N in tests/ + M in matcher-bench/tests' census stamped")
            continue
        if mismatch:
            issues.append(f'{rel}: stamped "= T total" != {n}+{m}={n + m}')
        if live_tests is not None:
            if n > live_tests:
                issues.append(f"{rel}: stamped {n} in tests/ EXCEEDS live tests-scope "
                              f"collect {live_tests} (stale-high; W562 rule)")
            elif n + grace < live_tests:
                issues.append(f"{rel}: stamped {n} in tests/ is stale-low vs live "
                              f"{live_tests} (grace {grace})")
            if (live_root is not None and live_root > live_tests + grace
                    and n == live_root):
                issues.append(f"{rel}: {n} is the BARE ROOTDIR collect stamped under the "
                              f"\"in tests/\" label — scope mislabel (W997 defect class)")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--live", action="store_true",
                    help="run pytest --collect-only (tests/ and rootdir) now")
    ap.add_argument("--matcher", type=int, default=None,
                    help="override live matcher-bench/tests count")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = args.root
    live_tests = live_root = matcher = None
    try:
        if args.live:
            live_tests = live_count(root, "tests")
            live_root = live_count(root, ".")
            matcher = (args.matcher if args.matcher is not None
                       else live_count(root, "matcher-bench/tests"))
        elif args.matcher is not None:
            matcher = args.matcher
    except (RuntimeError, subprocess.TimeoutExpired) as e:
        print(f"SCOPE_TRUTH_ERROR {e}")
        return 2
    issues = audit(root, live_tests, live_root, matcher or 5)
    if args.json:
        print(json.dumps({"live_tests": live_tests, "live_rootdir": live_root,
                          "grace": GRACE, "stamps": [list(r) for r in stamps(root)],
                          "issues": issues}, indent=1))
    if issues:
        for i in issues:
            print("MISLABEL " + i if "ROOTDIR" in i else "STALE " + i)
        print(f"SCOPE_TRUTH_FAIL {len(issues)} issue(s)")
        return 1
    print(f"FOOTNOTE_SCOPE_TRUTH_OK ({live_tests}+{matcher} live tests-scope; "
          f"rootdir {live_root})" if args.live else "FOOTNOTE_SCOPE_TRUTH_OK (label check only)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
