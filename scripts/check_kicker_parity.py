#!/usr/bin/env python3
"""check_kicker_parity.py — W339 (Wave 159): the 12 standalone explainer
pages and the index cards that link them speak ONE kicker vocabulary.

Pre-W339 the index said ``Case Study NN`` (the W333 unified vocabulary)
while the 12 standalone pages still carried the pre-W333
``30-second visual explainer · CS NN`` — two strings for one affordance,
and the runtime suffix duplicated the duration badge (the W333 law).

Laws (all re-derived from the live tree; stdlib only, no network):

1. coverage — the index carries exactly 14 explainer cards: 1 Hero
   Overview + 13 ``Case Study NN`` (the flagship CS 16 page
   intentionally carries no video-explainer section, so exactly 12
   pages carry a ve-kicker).
2. parity — for every index card whose ``ex-cta`` href resolves to a
   page with a ve-kicker, the page's kicker text EQUALS the card's
   kicker text, and every ve-kicker page is linked by exactly one card
   (a bijection, so an unlinked or double-linked page is drift).
3. vocabulary — every kicker matches ``Case Study NN`` or
   ``Hero Overview``; no kicker contains ``30-second visual explainer``
   (the runtime lives in the duration badge and the section's
   aria-label, never in the kicker).

Usage:  python3 scripts/check_kicker_parity.py [--root site]

rc 0 iff all laws hold; one ``DRIFT:`` line per problem.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "site"

HERO_CARDS = 1
INDEX_CS_CARDS = 13  # index Case Study cards; 12 of them have a ve section.
KICKER_PAGES = 12    # standalone pages carrying a ve-kicker (W339).

CARD_RE = re.compile(r'<article class="explainer-card">(.*?)</article>', re.S)
KICKER_RE = re.compile(r'<span class="ex-kicker">([^<]*)</span>')
CTA_RE = re.compile(r'<a class="ex-cta" href="([^"]*)"')
VE_KICKER_RE = re.compile(r'<span class="ve-kicker">([^<]*)</span>')
VOCAB_RE = re.compile(r"Case Study \d\d|Hero Overview")


def _kicker_pages(root: Path) -> dict[Path, str]:
    """Every page under root that carries a ve-kicker -> its kicker text."""
    out: dict[Path, str] = {}
    for p in sorted(root.glob("*.html")):
        m = VE_KICKER_RE.search(p.read_text(encoding="utf-8"))
        if m:
            out[p] = m.group(1)
    cs = root / "case-studies"
    if cs.is_dir():
        for p in sorted(cs.glob("*.html")):
            m = VE_KICKER_RE.search(p.read_text(encoding="utf-8"))
            if m:
                out[p] = m.group(1)
    return out


def check(root: Path = SITE) -> tuple[bool, list[str]]:
    """Return (ok, problems) for the laws above against one site tree."""
    problems: list[str] = []
    index = root / "index.html"
    if not index.is_file():
        return False, [f"DRIFT: {index} not found"]
    html = index.read_text(encoding="utf-8")

    cards = []
    for m in CARD_RE.finditer(html):
        card = m.group(1)
        km = KICKER_RE.search(card)
        cm = CTA_RE.search(card)
        if not km:
            problems.append("a card has no ex-kicker")
            continue
        cards.append((km.group(1), cm.group(1) if cm else None))

    hero = sum(1 for k, _ in cards if k == "Hero Overview")
    cs = sum(1 for k, _ in cards if VOCAB_RE.fullmatch(k) and k != "Hero Overview")
    if hero != HERO_CARDS:
        problems.append(f"hero cards {hero} != {HERO_CARDS}")
    if cs != INDEX_CS_CARDS:
        problems.append(f"case-study cards {cs} != {INDEX_CS_CARDS}")

    pages = _kicker_pages(root)
    if len(pages) != KICKER_PAGES:
        problems.append(f"ve-kicker pages {len(pages)} != {KICKER_PAGES}")

    # parity: card href -> page kicker equality + bijection
    linked: dict[Path, str] = {}
    for kicker, href in cards:
        if not href or href.startswith(("http", "#", "media/")):
            continue
        page = (root / href).resolve()
        if page not in pages:
            # hero/other pages without a ve-kicker are fine (proof-matrix)
            continue
        if page in linked:
            problems.append(f"page {href}: linked by more than one card")
        linked[page] = kicker
        if pages[page] != kicker:
            problems.append(
                f"page {href}: kicker {pages[page]!r} != card kicker "
                f"{kicker!r}")

    for page, kicker in sorted(pages.items()):
        rel = page.relative_to(root) if page.is_relative_to(root) else page
        if page not in linked:
            problems.append(f"page {rel}: ve-kicker but no index card links it")
        if "30-second visual explainer" in kicker:
            problems.append(f"page {rel}: kicker keeps the runtime "
                            f"prefix {kicker!r}")
        elif not VOCAB_RE.fullmatch(kicker):
            problems.append(f"page {rel}: kicker {kicker!r} outside the "
                            f"unified vocabulary")

    return (not problems), problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=SITE,
                    help="site root (default: site/)")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])

    ok, problems = check(args.root)
    for p in problems:
        print(p if p.startswith("DRIFT:") else f"DRIFT: {p}")
    if ok:
        print(f"OK: {KICKER_PAGES}/{KICKER_PAGES} kicker parity with the "
              f"index ({INDEX_CS_CARDS} case-study cards + {HERO_CARDS} "
              f"hero; CS 16 flagship page carries no ve section), "
              f"vocabulary unified (Case Study NN)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())