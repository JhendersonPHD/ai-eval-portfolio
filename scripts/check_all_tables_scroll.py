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


def issues_for(text, page):
    out = []
    for m in re.finditer(r"<table\b", text):
        window = text[max(0, m.start() - 400):m.start()]
        if not any(_is_scroll_region(d) for d in DIV_RE.findall(window)):
            out.append(f"{page}: bare <table> at offset {m.start()} (no focusable labelled scroll region)")
    ei = text.find('id="exec"')
    if ei >= 0:
        close = text.find("</h2>", ei)
        nxt = text.find("<h2", close + 5) if close > 0 else -1
        zone = text[ei:nxt if nxt > 0 else ei + 4000]
        if "<strong>What:</strong>" not in zone and "In one sentence:" not in zone:
            out.append(f"{page}: exec lead lacks plain-language What:/In-one-sentence lead")
        if "GlassThorn" in zone or RFC1918_RE.search(zone):
            out.append(f"{page}: exec zone breaks L2/L3 air-gap")
        # W897: exec sections must be structured (What + Evidence + So what
        # or Bottom line) and stay scannable (<= 320 words in the zone).
        if "<strong>Evidence:</strong>" not in zone:
            out.append(f"{page}: exec lacks Evidence: marker")
        if "<strong>So what:</strong>" not in zone and "<strong>Bottom line:</strong>" not in zone:
            out.append(f"{page}: exec lacks So what:/Bottom line: marker")
        plain = re.sub(r"<[^>]+>", " ", zone)
        if len(re.sub(r"\s+", " ", plain).split()) > 320:
            out.append(f"{page}: exec zone over 320 words (wall of text)")
    return out


def main():
    issues, tables, exec_pages = [], 0, 0
    for page in sorted((ROOT / "site").glob("*.html")):
        text = page.read_text(encoding="utf-8", errors="replace")
        tables += text.count("<table")
        exec_pages += 'id="exec"' in text
        issues += issues_for(text, page.name)
    for line in issues:
        print("DRIFT", line)
    if not issues:
        print(f"OK {len(list((ROOT / 'site').glob('*.html')))} pages, {tables} tables, {exec_pages} exec sections checked")
    else:
        print(f"{len(issues)} issue(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
