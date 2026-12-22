#!/usr/bin/env python3
"""build_card_metric_chips.py — W338 (Wave 158): the committed builder for
the W333 metric-highlight chips on the 14 flagship explainer cards.

The W333 chip markup was produced by a one-shot script that was never
committed, so the builder existed nowhere and a future card edit could
desync the chips silently. This script commits the builder and splits the
two halves of the job honestly:

* WHICH chips each card highlights is an editorial SELECTION — recorded
  here as ``CHIP_SPECS``, keyed by the card's kicker (stable across card
  reorders, unlike positions).
* Whether the page still honours that selection is MECHANICAL and is
  re-derived from the live page on every run:

    1. provenance — every chip is an exact substring of its own card's
       ``<p>`` prose (the W333 law: a chip never out-claims its prose), so
       editing a card's numbers without editing its chips is a failure,
    2. serialization — the ``ex-chips`` row byte-identically equals
       ``render_row(CHIP_SPECS[kicker])`` (role=group, aria-label, span
       order, no stray whitespace),
    3. coverage — all 14 spec kickers appear exactly once each.

Modes:

* ``--check`` — verify only; exit 1 with one line per problem.
* default — rewrite the rows in place from the spec (idempotent: a second
  run changes nothing), still reporting provenance/coverage problems.

Air-gap: stdlib only, reads exactly one file (the index; ``--index``
overrides the path so tmp_path fixtures can drive the real CLI), never
touches the network, never follows links out of the card.

Usage:  python3 scripts/build_card_metric_chips.py [--check] [--index PATH]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
INDEX = REPO / "site" / "index.html"

CARDS = 14  # W326/W333 law: the intro showcase carries 14 explainer cards.

CARD_RE = re.compile(r'<article class="explainer-card">.*?</article>', re.S)
KICKER_RE = re.compile(r'<span class="ex-kicker">([^<]*)</span>')
PARA_RE = re.compile(r"<p>(.*?)</p>", re.S)
ROW_RE = re.compile(r'<div class="ex-chips"[^>]*>.*?</div>', re.S)
CHIP_RE = re.compile(r'<span class="ex-chip">([^<]*)</span>')

ROW_OPEN = ('<div class="ex-chips" role="group" '
            'aria-label="Measured results">')

# Editorial selection, W333 (Wave 153): kicker -> the metric phrases the
# card highlights. Every chip below is an exact substring of its own
# card's prose in site/index.html (enforced at run time, law 1).
CHIP_SPECS: dict[str, list[str]] = {
    "Hero Overview": ["36 AI-eval case studies", "14 byte-exact harnesses"],
    "Case Study 16": ["44.2% to 98.3%", "100% to 0%"],
    "Case Study 01": ["Wilson 95% CIs", "17 points"],
    "Case Study 05": ["646/646 positives accepted"],
    "Case Study 02": ["+0.37 in-domain", "&minus;0.04 cross-domain"],
    "Case Study 36": ["307 completions", "559,927 tokens", "$0.00 spend"],
    "Case Study 28": ["76.67% vs 54.67% at B=16"],
    "Case Study 33": ["40 injections", "24 hard-negative controls"],
    "Case Study 21": ["196,608-token pool", "18.69 GiB"],
    "Case Study 22": ["970 MiB pinned", "0 evictions", "370.6 tok/s peak"],
    "Case Study 23": ["0 DOM remounts", "0 black frames", "45.2 ms"],
    "Case Study 24": ["6/6 and 9/9 attacks", "0.0% false positives"],
    "Case Study 25": ["raw 0.667", "93.0% prefix-cache hits"],
    "Case Study 26": ["37.05 FPS", "26 quota-isolated slots"],
}


def render_row(chips: list[str]) -> str:
    """Serialize one ex-chips row — the single source of row markup."""
    return (ROW_OPEN
            + "".join('<span class="ex-chip">%s</span>' % c for c in chips)
            + "</div>")


def apply(html: str) -> tuple[str, list[str]]:
    """Rewrite every card row from CHIP_SPECS; return (html, problems).

    Problems are non-empty when the page and the spec disagree: unknown or
    duplicated kicker, missing card, a chip that is no longer a substring
    of its own card's prose, or a row that serializes differently.
    """
    problems: list[str] = []
    cards = list(CARD_RE.finditer(html))
    if len(cards) != CARDS:
        problems.append(f"card count {len(cards)} != {CARDS}")

    seen: dict[str, int] = {}
    replacements: list[tuple[int, int, str]] = []
    for m in cards:
        card = m.group(0)
        km = KICKER_RE.search(card)
        kicker = km.group(1) if km else None
        if kicker is None:
            problems.append("a card has no ex-kicker")
            continue
        seen[kicker] = seen.get(kicker, 0) + 1
        if kicker not in CHIP_SPECS:
            problems.append(f"card {kicker!r}: unknown kicker, not in CHIP_SPECS")
            continue
        chips = CHIP_SPECS[kicker]

        pm = PARA_RE.search(card)
        para = pm.group(1) if pm else ""
        for chip in chips:
            if chip not in para:
                problems.append(
                    f"card {kicker!r}: chip {chip!r} is not a substring of "
                    f"its own prose — edit the prose or the CHIP_SPECS")

        row = ROW_RE.search(card)
        want = render_row(chips)
        if row is None:
            problems.append(f"card {kicker!r}: no ex-chips row")
        elif row.group(0) != want:
            problems.append(f"card {kicker!r}: row drifted from the spec")
        if row is not None:
            base = m.start()
            replacements.append(
                (base + row.start(), base + row.end(), want))

    for kicker, n in sorted(seen.items()):
        if kicker in CHIP_SPECS and n > 1:
            problems.append(f"card kicker {kicker!r} appears {n} times, once expected")
    for kicker in CHIP_SPECS:
        if kicker not in seen:
            problems.append(f"spec kicker {kicker!r}: card missing from the page")

    out: list[str] = []
    pos = 0
    for start, end, want in replacements:
        out.append(html[pos:start])
        out.append(want)
        pos = end
    out.append(html[pos:])
    return "".join(out), problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true",
                    help="verify only; never write")
    ap.add_argument("--index", type=Path, default=INDEX,
                    help="path to index.html (default: site/index.html)")
    args = ap.parse_args(argv if argv is not None else sys.argv[1:])

    html = args.index.read_text(encoding="utf-8")
    new_html, problems = apply(html)

    for p in problems:
        print(f"DRIFT: {p}")
    if not problems:
        n_chips = sum(len(v) for v in CHIP_SPECS.values())
        print(f"OK: {CARDS} cards, {n_chips} chips, rows byte-identical "
              f"to CHIP_SPECS, every chip a substring of its own prose")

    if not args.check and new_html != html:
        args.index.write_text(new_html, encoding="utf-8")
        print(f"REWROTE {args.index}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())