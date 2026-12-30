#!/usr/bin/env python3
"""Site-wide mobile table scroll + exec-lead check (Wave 894).

Generalizes check_mobile_tables.py (four core pages) to every site/*.html:
every <table> MUST sit inside a preceding focusable, labelled scroll region
(tabindex="0", role="region", aria-label on the same <div> — class name and
attribute order vary by page: .tw, *-table-wrap, *-table-scroll, .cw-scroll,
.ocm-wrap, ...). Every page with id="exec" MUST lead with a plain-language
<strong>What:</strong> / "In one sentence:" paragraph, air-gapped.
Stdlib only. Exit 0 = aligned, 1 = drift (one line per issue).
"""
import re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIV_RE = re.compile(r"<div\b[^>]*>", re.S)
RFC1918_RE = re.compile(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b")


def _is_scroll_region(div_tag):
    return ('tabindex="0"' in div_tag or "tabindex='0'" in div_tag) \
        and ('role="region"' in div_tag or "role='region'" in div_tag) \
        and ("aria-label=" in div_tag)


EXEC_BLOCK_RE = re.compile(r'<(section|div) class="exec-summary".*?</\1>', re.S)


def exec_zones(text):
    """Every exec-summary zone on the page, as (label, markup) pairs.

    W413: the laws used to key off `id="exec"` alone, which is why 7 of 34
    exec-summary pages were never audited. A `<section|div class="exec-summary">`
    block is the authoritative zone; the W894/W897 `id="exec"` h2-to-next-h2
    window stays as a fallback for pages that carry no such block.
    """
    zones, spans = [], []
    for m in EXEC_BLOCK_RE.finditer(text):
        zones.append(("exec-summary", m.group(0)))
        spans.append(m.span())
    ei = text.find('id="exec"')
    if ei >= 0 and not any(a <= ei < b for a, b in spans):
        close = text.find("</h2>", ei)
        nxt = text.find("<h2", close + 5) if close > 0 else -1
        zones.append(("exec", text[ei:nxt if nxt > 0 else ei + 4000]))
    return zones


def issues_for(text, page):
    out = []
    for m in re.finditer(r"<table\b", text):
        window = text[max(0, m.start() - 400):m.start()]
        if not any(_is_scroll_region(d) for d in DIV_RE.findall(window)):
            out.append(f"{page}: bare <table> at offset {m.start()} (no focusable labelled scroll region)")
    for label, zone in exec_zones(text):
        if "<strong>What:</strong>" not in zone and "In one sentence:" not in zone:
            out.append(f"{page}: exec lead lacks plain-language What:/In one sentence lead")
        if "GlassThorn" in zone or RFC1918_RE.search(zone):
            out.append(f"{page}: exec zone breaks L2/L3 air-gap")
        # W897: exec sections must be structured (What + Evidence + So what
        # or Bottom line) and stay scannable (<= 320 words in the zone).
        if "<strong>Evidence:</strong>" not in zone:
            out.append(f"{page}: exec lacks Evidence: marker")
        if "<strong>So what:</strong>" not in zone and "<strong>Bottom line:</strong>" not in zone:
            out.append(f"{page}: exec lacks So what:/Bottom line: marker")
        plain = re.sub(r"<[^>]+>", " ", zone)
        pl = re.sub(r"\s+", " ", plain).strip()
        if len(pl.split()) > 320:
            out.append(f"{page}: exec zone over 320 words (wall of text)")
        # W915: lead clarity — first sentence (heading prefix included)
        # <= 30 words, every sentence <= 35. Total-word cap alone let
        # six Bottom-line leads run 31-33 words as one breath.
        sents = [s for s in re.split(r"(?<=[.!?])\s+", pl) if len(s.split())]
        if sents and len(sents[0].split()) > 30:
            out.append(f"{page}: exec first sentence {len(sents[0].split())} words > 30")
        for s in sents:
            if len(s.split()) > 35:
                out.append(f"{page}: exec sentence {len(s.split())} words > 35")
    return out


def main():
    issues, tables, exec_pages = [], 0, 0
    # W413: recursive. `site/*.html` alone skipped every case-studies/ and
    # oss-tools/ page, so their 17 tables were never held to the scroll law.
    pages = sorted(p for p in (ROOT / "site").rglob("*.html") if p.is_file())
    for page in pages:
        text = page.read_text(encoding="utf-8", errors="replace")
        tables += text.count("<table")
        exec_pages += bool(exec_zones(text))
        issues += issues_for(text, str(page.relative_to(ROOT / "site")))
    for line in issues:
        print("DRIFT", line)
    if not issues:
        print(f"OK {len(pages)} pages, {tables} tables, {exec_pages} exec sections checked")
    else:
        print(f"{len(issues)} issue(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
