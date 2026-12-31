#!/usr/bin/env python3
"""ft7 Wave 365 — recruiter benchmark card footnote freshness.

Distinct from check_benchmark_card.py (identity of footnote/commands),
check_card_footnote_arithmetic.py (pinned <= collect) and W334/W355
live restamps: a footnote can be identical everywhere and still stale.
Every audit-90s page (index, proof-matrix, recruiter-pack,
eval-reproduction-guide) plus recruiter-benchmark-card.html must carry
the SAME measured date, and that date must be <= --max-age-days old
(default 7) relative to --today (default: TODAY IN UTC — see the W587
note below). Pure stdlib, offline. Exit 0 = fresh, 1 = findings, 2 = usage.

W587 (2026-12-31): the default used to be date.today(), the machine's
LOCAL day, while the W334/W355 restamps write UTC calendar days (commit
1a326af1 stamped measured 2026-12-31 at 2026-12-30T16:44-0800 = 00:44Z).
On this PST fleet every restamp made the age go negative and the gate
false-failed DATE_IN_FUTURE from 16:00 until 24:00 local — the classic
store-UTC / compare-local date bug. The fleet's measurement clock is UTC,
so the comparison clock is UTC too. --today stays overridable for
deterministic tests.
"""
import argparse
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

PAGES = ["index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html", "recruiter-benchmark-card.html"]
DATE_RE = re.compile(r"in tests/ \+ \d+ in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")


def check(site_dir: Path, today: date, max_age_days: int = 7) -> list[str]:
    findings, dates = [], {}
    for name in PAGES:
        path = site_dir / name
        if not path.is_file():
            findings.append(f"{name}:PAGE_MISSING")
            continue
        found = DATE_RE.findall(path.read_text(encoding="utf-8", errors="replace"))
        if not found:
            findings.append(f"{name}:NO_MEASURED_DATE")
        elif len(set(found)) > 1:
            findings.append(f"{name}:MULTIPLE_DATES:{sorted(set(found))}")
        else:
            dates[name] = date.fromisoformat(found[0])
    if len(set(dates.values())) > 1:
        findings.append(f"DATE_MISMATCH:{sorted({str(d) for d in dates.values()})}")
    if dates:
        measured = next(iter(dates.values()))
        age = (today - measured).days
        if age < 0:
            findings.append(f"DATE_IN_FUTURE:{measured}")
        elif age > max_age_days:
            findings.append(f"STALE:{measured} age {age}d > {max_age_days}d")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "site"))
    ap.add_argument("--today", default=str(datetime.now(timezone.utc).date()))
    ap.add_argument("--max-age-days", type=int, default=7)
    args = ap.parse_args(argv)
    site = Path(args.dir)
    if not site.is_dir():
        print(f"dir not found: {site}", file=sys.stderr)
        return 2
    findings = check(site, date.fromisoformat(args.today), args.max_age_days)
    for f in findings:
        print(f)
    print("CARD_FOOTNOTE_FRESH" if not findings else "CARD_FOOTNOTE_STALE")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
