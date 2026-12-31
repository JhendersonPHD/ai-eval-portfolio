#!/usr/bin/env python3
"""Recruiter benchmark-card page check (Wave 300).

The standalone printable card (site/recruiter-benchmark-card.html) must stay
in lockstep with the four audit-90s cards: same collect-count footnote as
site/index.html, same 3 commands, same Expect lines, links to all four
pages, one <h1> with no heading-level skips, and no L2 air-gap leaks.
Stdlib only. Exit 0 = aligned, 1 = drift (one line per issue).
"""
import argparse, html, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_benchmark_card import COUNT_RE, PRE_RE  # noqa: E402

PAGE = "site/recruiter-benchmark-card.html"
REFERENCE = "site/index.html"
LINKS = ["index.html#audit-90s", "proof-matrix.html#audit-90s",
         "recruiter-pack.html#audit-90s",
         "eval-reproduction-guide.html#audit-90s"]
COMMANDS = ["python3 run_all_benchmarks.py --summary",
            "pytest -q && pytest -q matcher-bench/tests",
            "python3 ../build/preflight_publish_audit.py --dry-run"]


def check_page(text, reference_text, live=None):
    issues = []
    h1s = re.findall(r"<h1[\s>]", text, re.I)
    if len(h1s) != 1:
        issues.append(f"expected exactly one <h1>, found {len(h1s)}")
    levels = [int(x) for x in re.findall(r"<h([1-6])[\s>]", text, re.I)]
    for prev, cur in zip(levels, levels[1:]):
        if cur > prev + 1:
            issues.append(f"heading level skip h{prev} -> h{cur}")
    ref = COUNT_RE.search(reference_text)
    mine = COUNT_RE.search(text)
    if not ref:
        issues.append("reference page has no collect-count footnote")
    elif not mine:
        issues.append("card page has no collect-count footnote")
    elif mine.groups() != ref.groups():
        issues.append(f"footnote {mine.groups()} != index.html {ref.groups()}")
    if live is not None and mine:
        want = (f"{live[0]:,}", str(live[1]))
        if mine.groups()[:2] != want:
            issues.append(f"footnote collect-count {mine.groups()[:2]} is stale: "
                          f"live collect is {want[0]} in tests/ + {want[1]} in matcher-bench/tests")
    pinned = re.search(r"498 is the pinned offline-check subset verified "
                       r"(\d{4}-\d{2}-\d{2})", text)
    # W916: the card states the collect count twice (exec Boundary +
    # Footnote); the first-match compare above let a stale second
    # mention pass. Every mention must agree, not just the first.
    all_counts = COUNT_RE.findall(text)
    if len(set(all_counts)) != 1:
        issues.append(f"collect-count mentions disagree: {all_counts}")
    if not pinned:
        issues.append("pinned-subset verified date missing")
    elif mine and pinned.group(1) != mine.group(3):
        issues.append(f"pinned date {pinned.group(1)} != measured date {mine.group(3)}")
    # W1499: every verified/measured date on the page must be the one
    # pinned date (a second stale date in prose passed the first-match
    # compare above).
    dates = set(re.findall(r"(?:verified|measured) (\d{4}-\d{2}-\d{2})", text))
    if len(dates) > 1:
        issues.append(f"verified/measured dates disagree: {sorted(dates)}")
    elif dates and pinned and dates != {pinned.group(1)}:
        issues.append(f"verified/measured dates {sorted(dates)} != pinned date {pinned.group(1)}")
    pres = [html.unescape(re.sub(r"</?code>", "", p)).strip()
            for p in PRE_RE.findall(text)]
    if not pres:
        issues.append("no <pre> command block")
    elif len(pres) != 1:
        issues.append(f"expected exactly one <pre> command block, found {len(pres)}")
    elif [ln for pre in pres for ln in pre.splitlines() if ln.strip()] != COMMANDS:
        issues.append("command block differs from the shared 3 commands")
    # W928: Copy-All button must copy exactly the displayed <pre>
    # (W1378 law, previously only the 4 audit-90s pages). &#10; is the
    # newline entity in the attribute; &amp; unescapes to &&.
    copy = re.search(r'id="recruiter-card-copy-all"[^>]*data-copy-cmd="([^"]*)"', text)
    if not copy:
        issues.append("Copy-All button (id=recruiter-card-copy-all) missing")
    elif pres and len(pres) == 1 and html.unescape(copy.group(1)).strip() != pres[0]:
        issues.append("Copy-All data-copy-cmd differs from displayed <pre>")
    if pres and len(pres) == 1:
        # W914/W1499: Expect/Footnote proximity, as on the four audit-90s
        # cards (check_benchmark_card.py) — presence alone let an
        # Expect drift to the page footer while still passing. Runs
        # even when Copy-All is missing (was nested in its else).
        tail = text[PRE_RE.search(text).end():PRE_RE.search(text).end() + 1200]
        if not re.search(r"Expect:\s+(?:<code>[^<]|[^<])", tail):
            issues.append("no non-empty Expect line within 1200 chars after <pre>")
        for expect in ("SUMMARY: 5 not-reproducible", "14 reproduced",
                       "498 passed (0 failed, 0 network calls)",
                       "PREFLIGHT AUDIT: findings listed"):
            if expect not in tail:
                issues.append(f"Expect line not within 1200 chars after <pre>: {expect}")
        if not re.search(r"Footnote:.*\d{4}-\d{2}-\d{2}",
                         text[PRE_RE.search(text).end():PRE_RE.search(text).end() + 8000], re.S):
            issues.append("no dated Footnote within 8000 chars after <pre>")
        # W375: Expect segments must appear in command order after the
        # single <pre> (SUMMARY -> 498 passed -> PREFLIGHT), as on the
        # four audit-90s pages (W373) — presence alone let a swapped
        # pair pass while pairing the pytest count with the summary.
        positions = [tail.find(e) for e in ("SUMMARY:", "498 passed", "PREFLIGHT AUDIT:")]
        if -1 not in positions and not (positions[0] < positions[1] < positions[2]):
            issues.append(f"Expect segments out of command order: {positions}")
    # W904: "14 reproduced" completes the SUMMARY Expect pair on the
    # standalone card too (W901 pinned it on the four audit-90s pages).
    for expect in ("SUMMARY: 5 not-reproducible", "14 reproduced",
                   "498 passed (0 failed, 0 network calls)",
                   "PREFLIGHT AUDIT: findings listed"):
        if expect not in text:
            issues.append(f"Expect line missing: {expect}")
    for link in LINKS:
        if f'href="{link}"' not in text:
            issues.append(f"link missing: {link}")
    # W1532: 10.0.0.0/8 is all 10.*, 172.16.0.0/12 is 172.16-172.31.
    for leak in ("GlassThorn", "192.168.", "10."):
        if leak in text:
            issues.append(f"L2 air-gap leak: {leak}")
    if re.search(r"172\.(1[6-9]|2\d|3[01])\.", text):
        issues.append("L2 air-gap leak: 172.16.0.0/12")
    if "<caption>" not in text or 'role="region"' not in text:
        issues.append("locations table needs <caption> and scroll region")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--live", action="store_true",
                    help="re-measure pytest --collect-only counts and pin the footnote against them")
    args = ap.parse_args(argv)
    root = Path(args.root)
    live = None
    if args.live:
        from check_benchmark_card import live_counts  # noqa: E402
        live = live_counts(root)
    issues = check_page((root / PAGE).read_text(encoding="utf-8"),
                        (root / REFERENCE).read_text(encoding="utf-8"), live=live)
    for issue in issues:
        print(f"{PAGE}: {issue}")
    print(f"{PAGE}: {'OK' if not issues else f'{len(issues)} issue(s)'}")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
