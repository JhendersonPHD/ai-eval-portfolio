#!/usr/bin/env python3
"""Mobile table scroll + exec-summary clarity check (Wave 891).

Every <table> on the four core pages MUST sit inside a focusable, labelled
scroll region (class .tw or .scroll-region, tabindex="0", role="region",
aria-label) so wide tables scroll horizontally on phones instead of
overflowing the viewport. Every core page MUST carry an id="exec" section
whose lead paragraph opens with a plain-language <strong>What:</strong> /
"In one sentence:" lead, and the exec zone stays L2/L3 air-gapped
(no GlassThorn, no RFC1918 addresses).
Stdlib only. Exit 0 = aligned, 1 = drift (one line per issue).
"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html",
         "site/recruiter-benchmark-card.html"]
DIV_RE = re.compile(r'<div\b[^>]*>', re.I)


def _has_scroll_region(window):
    """W1534: any <div> in the window carrying tw/scroll-region class
    plus tabindex="0", role="region" and aria-label — in any attribute
    order (the old WRAP_RE required class→tabindex→role→aria-label)."""
    for m in DIV_RE.finditer(window):
        tag = m.group(0)
        if (re.search(r"""class=(?:"[^"]*\b(?:tw|scroll-region|table-wrap)\b[^"]*"|'[^']*\b(?:tw|scroll-region|table-wrap)\b[^']*')""", tag)
                and re.search(r"""tabindex=(?:"0"|'0')""", tag)
                and re.search(r"""role=(?:"region"|'region')""", tag)
                and re.search(r"""aria-label=(?:"[^"]+"|'[^']+')""", tag)):
            return True
    return False
RFC1918_RE = re.compile(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b")
# W418: the standalone printable card is an index to the four audit-90s cards,
# not a portfolio page: it opens with a plain-language summary paragraph under
# <section aria-label="Executive summary"> instead of the id="exec" lead block,
# so the lead-phrase rule does not apply to it. It still gets the table audit
# plus a whole-page air-gap sweep. Adding a page here without adding it here
# re-arms the false 'no id="exec" section' failure.
LEAD_EXEMPT_PAGES = {"site/recruiter-benchmark-card.html"}


def issues_for(text, page):
    out = []
    for m in re.finditer(r"<table\b", text):
        window = text[max(0, m.start() - 400):m.start()]
        if not _has_scroll_region(window):
            out.append(f"{page}: bare <table> at offset {m.start()} (no focusable labelled scroll region)")
    if page in LEAD_EXEMPT_PAGES:
        if "GlassThorn" in text or RFC1918_RE.search(text):
            out.append(f"{page}: page breaks L2/L3 air-gap")
        return out
    ei = text.find('id="exec"')
    if ei < 0:
        out.append(f"{page}: no id=\"exec\" section")
    else:
        zone = text[ei:ei + 1500]
        if "<strong>What:</strong>" not in zone and "In one sentence:" not in zone:
            out.append(f"{page}: exec lead lacks plain-language What:/In-one-sentence lead")
        if "GlassThorn" in zone or RFC1918_RE.search(zone):
            out.append(f"{page}: exec zone breaks L2/L3 air-gap")
    return out


def main():
    issues = []
    for page in PAGES:
        issues += issues_for((ROOT / page).read_text(encoding="utf-8"), page)
    for line in issues:
        print("DRIFT", line)
    print(f"OK {len(PAGES)} pages, {sum((ROOT / p).read_text(encoding='utf-8').count('<table') for p in PAGES)} tables checked"
          if not issues else f"{len(issues)} issue(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
