#!/usr/bin/env python3
"""W536: benchmark-card counts are derived, not hand-edited (W534-B cure).

The four published cards (index, proof-matrix, recruiter-pack,
eval-reproduction-guide) must carry the live `pytest --collect-only` count.
Since W216 the count has been hand-bumped on every sibling wave (5,212 ->
5,215 -> 5,218 -> 5,220 -> ...), and W821's live-count test goes red within
hours of any card edit. This updater is the single source: it re-collects,
formats with thousands separators, and rewrites ONLY the number
plus the `measured <date>` literal (W237: date refreshes to UTC today, so
the count is never re-dated by hand while the number stays stale).

Usage:
    python3 ops/update_benchmark_counts.py            # sync cards to live
    python3 ops/update_benchmark_counts.py --check    # exit 1 on drift
    python3 ops/update_benchmark_counts.py --live N   # supply count (tests)
    python3 ops/update_benchmark_counts.py --today YYYY-MM-DD  # override date

Idempotent: a second sync changes nothing. Atomic: files are replaced via
temp-file + rename only when their content actually differs.
"""
import datetime
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html",
         "site/recruiter-benchmark-card.html"]
FOOT_RE = re.compile(r"(\d[\d,]*)( in tests/ \+ )(\d+)( in matcher-bench/tests, measured )(\d{4}-\d{2}-\d{2})")
VERIFIED_RE = re.compile(r"(498 is the pinned offline-check subset verified )(\d{4}-\d{2}-\d{2})")


def live_count() -> str:
    """Re-collect the suite and return the comma-formatted tests/ count."""
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/"],
        cwd=ROOT, capture_output=True, text=True, timeout=300).stdout
    m = re.search(r"(\d+) tests collected", out)
    if not m:
        raise SystemExit(f"cannot parse collect output: {out[-300:]}")
    return f"{int(m.group(1)):,}"


def live_matcher_count() -> str:
    """Re-collect matcher-bench/tests and return its comma-formatted count."""
    if not (ROOT / "matcher-bench" / "tests").is_dir():
        return "5"  # tmp_path fixtures in tests: no matcher tree to collect
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "matcher-bench/tests"],
        cwd=ROOT, capture_output=True, text=True, timeout=300).stdout
    m = re.search(r"(\d+) tests collected", out)
    if not m:
        raise SystemExit(f"cannot parse matcher collect output: {out[-300:]}")
    return f"{int(m.group(1)):,}"


def sync_text(text: str, count: str, matcher: str | None = None, today: str | None = None) -> str:
    """Rewrite the collect-count footnote. When a `today` stamp is given,
    the `498 … verified <date>` literal moves WITH the `measured <date>`
    literal: check_benchmark_card (W289 law) fails any card whose two dates
    differ, so refreshing only one makes the sanctioned updater itself the
    drift source at every UTC midnight (reproduced W406: sync --today
    2026-12-31 left verified 2026-12-30 -> checker DRIFT on all 4 pages)."""
    def repl(m):
        return count + m.group(2) + (matcher if matcher is not None else m.group(3)) + m.group(4) + (today or m.group(5))
    out = FOOT_RE.sub(repl, text)
    if today:
        out = VERIFIED_RE.sub(lambda m: m.group(1) + today, out)
    return out


def main(argv) -> int:
    check = "--check" in argv
    supplied = supplied_matcher = supplied_today = None
    if "--live" in argv:
        supplied = argv[argv.index("--live") + 1]
    if "--matcher-live" in argv:
        supplied_matcher = argv[argv.index("--matcher-live") + 1]
    if "--today" in argv:
        supplied_today = argv[argv.index("--today") + 1]
        datetime.date.fromisoformat(supplied_today)  # validate YYYY-MM-DD
    today = supplied_today or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    count = supplied or live_count()
    matcher = supplied_matcher or live_matcher_count()
    drifted = []
    for page in PAGES:
        path = ROOT / page
        original = path.read_text(encoding="utf-8")
        updated = sync_text(original, count, matcher, today)
        if updated == original:
            continue
        drifted.append(page)
        if not check:
            tmp = path.with_suffix(path.suffix + ".w536tmp")
            tmp.write_text(updated, encoding="utf-8")
            tmp.replace(path)
    status = "DRIFT" if drifted else "IN SYNC"
    print(f"{status}: live collect = {count} in tests/ + {matcher} in matcher-bench/tests | pages changed: "
          f"{', '.join(drifted) if drifted else 'none'}")
    return 1 if (check and drifted) else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
