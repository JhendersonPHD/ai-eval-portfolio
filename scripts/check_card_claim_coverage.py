#!/usr/bin/env python3
"""Card-claim coverage: who may assert the benchmark count, and with what
provenance (Wave 418). Stdlib only.

The six card gates (W607 alignment, W618 live collect, W311 arithmetic,
W415 reproducible, W317 expect-order, W546 cmd-expect) each hardcode the
same 5-page PAGES list. Two failure modes slipped through all of them on
2026-12-30: (1) the footnote went stale against live collect twice while
every static gate stayed green, and (2) site/client-kit.html and
site/interview-mode.html advertise "498 offline checks" OUTSIDE those 5
pages, covered by NO gate — nothing binds that number to a date or to
the card it comes from.

This gate derives the truth from the pages themselves instead of a
second hardcoded list:
  CARD  = every site/*.html carrying the canonical dated footnote marker
          "N is the pinned offline-check subset verified YYYY-MM-DD".
  CLAIM = every other site/*.html asserting the count in prose
          ("N offline checks", "N offline pytest checks", "N passed
          (0 failed", ...) — the recruiter-facing claim pages.
Rules:
  C1 CLAIM pages must carry dated provenance: a link to a CARD page and
    an "as of|verified YYYY-MM-DD" stamp equal to the canonical verified
    date. A count quoted bare, or dated to a stale day, is UNLINKED-CLAIM.
  C2 every scripts/check_*.py whose PAGES list contains >=1 CARD page
    must list ALL CARD pages, unless the file carries an explicit
    '# card-coverage-exception: <reason>' comment — else STALE-PAGES.
  C3 every CARD page must carry the full claim set the arithmetic gate
    expects (Expect line, dated collect census) — else INCOMPLETE-CARD.
  C4 the pinned verified date must agree across all CARD pages — else
    DATE-SPLIT (W311 checks the fixed 5 names pairwise; this checks the
    derived set, so a 6th card page cannot dodge it).
Scope boundary (deliberate): only site/*.html is scanned; generated
mirrors (site/*.js, recruiter-benchmark-card.json) are pinned against
the HTML by the W320/W308 JSON-mirror tests. Live pytest counts are NOT
pinned here — W618/W320 re-measure them every few minutes; a second
pinner would only race them. What this gate polices is the claim ->
provenance -> gate-registry chain those gates assume but never verify.
Exit 0 clean, 1 findings, 2 usage. --json dumps the findings.
"""
import argparse, ast, json, re, sys
from pathlib import Path

CARD_MARKER = re.compile(r"(\d[\d,]*) is the pinned offline-check subset verified (\d{4}-\d{2}-\d{2})")
CLAIM = re.compile(r"(\d[\d,]*) (?:offline (?:pytest )?checks|pinned offline checks|passed \(0 failed)")
EXPECT = re.compile(r"\d[\d,]* passed \(0 failed")
COLLECT = re.compile(r"\(\d[\d,]* in tests/ \+ \d+ in matcher-bench/tests, measured \d{4}-\d{2}-\d{2}\)")
PROVENANCE = re.compile(r"(?:as of|verified) (\d{4}-\d{2}-\d{2})")
PAGES_DEF = re.compile(r"^PAGES\s*=\s*(\[[^\]]*\])", re.M)
EXCEPTION = re.compile(r"^#\s*card-coverage-exception:\s*(.+)$", re.M)

def scan(root):
    root = Path(root)
    findings = []
    cards, claims = {}, {}
    for p in sorted((root / "site").glob("*.html")):
        text = p.read_text(encoding="utf-8", errors="replace")
        if (card := CARD_MARKER.search(text)):
            cards[p.name] = card
        elif (cm := CLAIM.search(text)):
            claims[p.name] = (cm.group(1), cm.start(), text)
    dates = sorted({m.group(2) for m in cards.values()})
    verified = dates[0] if len(dates) == 1 else None
    if len(dates) > 1:
        findings.append({"rule": "C4-DATE-SPLIT", "page": ",".join(sorted(cards)),
                         "detail": f"canonical verified dates disagree: {dates}"})
    for name, (n, pos, text) in sorted(claims.items()):
        win = text[max(0, pos - 600):pos + 600]
        linked = any(f'href="{c}"' in win for c in cards)
        stamp = PROVENANCE.search(win)
        if not linked:
            findings.append({"rule": "C1-UNLINKED-CLAIM", "page": name,
                             "detail": f"asserts '{n}-offline-check claim' with no link to a card page {sorted(cards)}"})
        elif not stamp or (verified and stamp.group(1) != verified):
            findings.append({"rule": "C1-UNLINKED-CLAIM", "page": name,
                             "detail": f"asserts '{n} offline checks'-style count with provenance date "
                                       f"{stamp.group(1) if stamp else 'MISSING'} != canonical {verified}"})
    for name, m in sorted(cards.items()):
        text = (root / "site" / name).read_text(encoding="utf-8", errors="replace")
        missing = [what for what, ok in (("Expect 'N passed (0 failed' line", EXPECT.search(text)),
                                         ("dated collect census", COLLECT.search(text))) if not ok]
        if missing:
            findings.append({"rule": "C3-INCOMPLETE-CARD", "page": name,
                             "detail": "card page missing " + " + ".join(missing)})
    registry = {}
    for g in sorted((root / "scripts").glob("check_*.py")):
        src = g.read_text(encoding="utf-8", errors="replace")
        m = PAGES_DEF.search(src)
        if not m:
            continue
        try:
            listed = {Path(str(x)).name for x in ast.literal_eval(m.group(1))}
        except (ValueError, SyntaxError):
            findings.append({"rule": "C2-STALE-PAGES", "page": g.name, "detail": "PAGES list not parseable"})
            continue
        if listed & set(cards) and not listed >= set(cards):
            exc = EXCEPTION.search(src)
            if exc:
                registry[g.name] = {"listed": sorted(listed), "exception": exc.group(1).strip()}
                continue
            findings.append({"rule": "C2-STALE-PAGES", "page": g.name,
                             "detail": f"gate audits {len(listed)} of {len(cards)} card pages; missing "
                                       f"{sorted(set(cards) - listed)} (add the page or a "
                                       f"'# card-coverage-exception: why' comment)"})
        else:
            registry[g.name] = {"listed": sorted(listed), "exception": None}
    return cards, claims, registry, findings

def main(argv=None):
    ap = argparse.ArgumentParser(description="Card-claim coverage + gate-registry drift (Wave 418)")
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--json", help="write findings JSON here")
    args = ap.parse_args(argv)
    cards, claims, registry, findings = scan(args.root)
    print(f"CARD-CLAIM COVERAGE: {len(cards)} card pages {sorted(cards)}")
    print(f"                   : {len(claims)} claim pages outside the set {sorted(claims)}")
    print(f"                   : {len(registry)} gate PAGES registries consistent")
    for f in findings:
        print(f'  {f["rule"]}  {f["page"]}: {f["detail"]}')
    print(f"{len(findings)} finding(s)")
    if args.json:
        Path(args.json).write_text(json.dumps(
            {"schema": "l3-portfolio/card-claim-coverage/v1",
             "cards": sorted(cards), "claims": sorted(claims),
             "gates": registry, "findings": findings}, indent=1) + "\n", encoding="utf-8")
    return 1 if findings else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
