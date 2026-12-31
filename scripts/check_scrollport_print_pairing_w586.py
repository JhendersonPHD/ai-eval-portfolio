#!/usr/bin/env python3
"""W586: scrollport/print + exec-lead pairing for the WHOLE table-wrapper family.

Distinct from every prior wave in this bucket:

- W567 (check_long_table_scrollport_site_wide.py) enforces the `.tw` law only:
  a >=11-row literal table inside a `class="tw"` wrapper must carry
  data-long-table="1", and a loaded sheet must cap it and print-uncap it.
  It never looks at the per-page lab wrappers (`atl-table-scroll`,
  `vql-table-scroll`, `bro-table-scroll`, `ck-table-wrap`, ...) that carry a
  suffix class instead of `tw`.
- W439/W341/W360 check the HORIZONTAL cue/focus/label chain. Nothing in the
  repo checked whether a lab sheet that builds its OWN vertical scrollport
  (max-height + overflow-y:auto, so its sticky thead is live) also UNCAPS it
  for print — or whether a sticky declaration has any scrollport to stick in.

A capped overflow box prints exactly one screenful and silently drops the
rest: paper has no scrollbar (MDN max-height/overflow; Stanford fixTableHead;
Chrome modern-web-guidance responsive-table guide — the same reasoning that
made W567 pair `.tw` caps with `@media print` uncaps). This gate extends the
pairing law site-wide to every wrapper whose class token names a table box:

  L1 sticky_inert       a loaded sheet declares `<wrap> thead ... position:sticky`
                        and a >=11-row table sits in that wrapper class on the
                        page, but NO loaded sheet gives the wrapper a vertical
                        scrollport (max-height + overflow-y:auto/scroll).
                        The pin is inert: the long table just grows the page and
                        the header scrolls away on phones.
  L2 capped_no_print_uncap
                        a sheet caps a table-family wrapper vertically but has no
                        `@media print` rule setting max-height:none for that
                        token -> the paper copy loses rows (P1).
  L3 exec_lead_no_verdict
                        a page with class="exec-summary" OUTSIDE case-studies/
                        (W371 owns those) whose first <p> does not lead with the
                        Bottom line verdict. W954/W960 check honesty/numbering of
                        the labels; no gate required the verdict FIRST on the
                        nested/oss pages.

Stdlib only, offline. Exit 0 = clean, 1 = findings, 2 = usage, 3 = boundary path.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from pathlib import Path

TABLE_TOKEN = re.compile(r"(^|[-_])tw$|table[-_]?(wrap|scroll)$|^tw$|table-wrap$|table-scroll$")
STICKY_DECL = re.compile(r"position\s*:\s*sticky", re.I)
MAXH_CAP = re.compile(r"max-height\s*:\s*(?!none)[^;}]+", re.I)
MAXH_UNCAP = re.compile(r"max-height\s*:\s*none", re.I)
OVY = re.compile(r"overflow(?:-y|-block)\s*:\s*(auto|scroll)", re.I)
TR_RE = re.compile(r"<tr\b", re.I)
MIN_LONG_ROWS = 11  # the W559/W560/W567 threshold family

BOUNDARY_MARKERS = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "/mnt/backup")


def is_table_wrapper(cls: str) -> list[str]:
    out = []
    for tok in cls.split():
        if tok == "tw" or TABLE_TOKEN.search(tok):
            out.append(tok)
    return out


def split_rules(css_text: str):
    """Yield (selector, body, in_print) for top-level rules; recurse one
    level into @media blocks, tagging print-media rules."""
    t = re.sub(r"/\*[\s\S]*?\*/", "", css_text)
    yield from _walk(t, in_print=False)


def _walk(t: str, in_print: bool):
    i, n = 0, len(t)
    sel_start = 0
    while i < n:
        ch = t[i]
        if ch == ";":
            sel_start = i + 1
        elif ch == "{":
            sel = t[sel_start:i].strip()
            j = i + 1
            inner = 0
            while j < n:
                if t[j] == "{":
                    inner += 1
                elif t[j] == "}":
                    if inner == 0:
                        break
                    inner -= 1
                j += 1
            body = t[i + 1 : j]
            if sel.startswith("@media"):
                yield from _walk(body, in_print or re.search(r"\bprint\b", sel) is not None)
            elif not sel.startswith("@"):
                yield (sel, body, in_print)
            sel_start = j + 1
            i = j + 1
        else:
            i += 1


LINK_RE = re.compile(r'<link[^>]+href="([^"]+\.css)"[^>]*>', re.I)
STYLE_RE = re.compile(r"<style\b[^>]*>([\s\S]*?)</style>", re.I)


def css_sources(page: Path):
    html_text = page.read_text(encoding="utf-8", errors="ignore")
    out = []
    for m in LINK_RE.finditer(html_text):
        href = m.group(1)
        if href.startswith(("http://", "https://", "//")):
            continue
        p = (page.parent / href).resolve()
        if p.exists():
            out.append((p.name, p.read_text(encoding="utf-8", errors="ignore")))
    for m in STYLE_RE.finditer(html_text):
        out.append(("(inline style)", m.group(1)))
    return out


def wrapper_classes(html_text: str):
    """Every class token on a div/section/figure that is used as a table wrapper,
    plus the set carrying data-long-table nearby."""
    toks = set()
    for m in re.finditer(r'<(?:div|section|figure)\b[^>]*class="([^"]*)"[^>]*>', html_text):
        for tok in is_table_wrapper(m.group(1)):
            toks.add(tok)
    return toks


def long_table_in_wrapper_pages(html_text: str, cls: str, min_rows: int):
    """True if a >=min_rows <table> sits inside an element carrying class token cls."""
    open_re = re.compile(r'<(?:div|section|figure)\b[^>]*class="[^"]*\b' + re.escape(cls) + r'\b[^"]*"[^>]*>', re.I)
    for m in open_re.finditer(html_text):
        seg_end = html_text.lower().find("</table>", m.start())
        tstart = re.compile(r"<table\b", re.I).search(html_text, m.start(), seg_end if seg_end != -1 else m.start() + 40000)
        if seg_end == -1 or tstart is None:
            continue
        if len(TR_RE.findall(html_text[tstart.end() : seg_end])) >= min_rows:
            return True
    return False


def sheet_facts(sheets):
    """For each wrapper token: has_cap, has_sticky, print_uncapped."""
    cap, sticky, uncap = set(), set(), set()
    for name, text in sheets:
        for sel, body, in_print in split_rules(text):
            toks = set()
            for m in re.finditer(r"\.([A-Za-z0-9_-]+)", sel):
                if m.group(1) == "tw" or TABLE_TOKEN.search(m.group(1)):
                    toks.add(m.group(1))
            if not toks:
                continue
            if in_print and MAXH_UNCAP.search(body):
                uncap |= toks
            elif not in_print:
                if MAXH_CAP.search(body) and OVY.search(body):
                    cap |= toks
                if STICKY_DECL.search(body) and re.search(r"\bthead\b|\bth\b", sel, re.I):
                    sticky |= toks
    return cap, sticky, uncap


def check_page(page: Path, min_rows: int):
    findings = []
    html_text = page.read_text(encoding="utf-8", errors="ignore")
    sheets = css_sources(page)
    cap, sticky, uncap = sheet_facts(sheets)
    toks = wrapper_classes(html_text)
    rel = str(page)
    for tok in sorted(toks):
        if tok in sticky and tok not in cap and long_table_in_wrapper_pages(html_text, tok, min_rows):
            findings.append(f"{rel}:L1_STICKY_INERT:{tok}")
        if tok in cap and tok not in uncap:
            findings.append(f"{rel}:L2_CAPPED_NO_PRINT_UNCAP:{tok}")
    # L3: exec-summary outside case-studies must lead with the Bottom line
    if "case-studies/" not in rel.replace("\\", "/"):
        for m in re.finditer(r'<(section|div|article)\b[^>]*class="[^"]*\bexec-summary\b[^"]*"[^>]*>', html_text, re.I):
            closer = re.compile(r"</%s\s*>" % m.group(1), re.I).search(html_text, m.end())
            seg = html_text[m.end() : closer.start()] if closer else html_text[m.end() :]
            first_p = re.search(r"<p\b[^>]*>(.*?)</p>", seg, re.S | re.I)
            if first_p is None:
                findings.append(f"{rel}:L3_EXEC_NO_LEAD_PARA")
                continue
            body = html.unescape(re.sub(r"<[^>]+>", " ", first_p.group(1)))
            if "Bottom line" not in body:
                findings.append(f"{rel}:L3_EXEC_LEAD_NOT_VERDICT")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description="W586 scrollport/print + exec-lead pairing gate")
    ap.add_argument("--root", default="site")
    ap.add_argument("--min-rows", type=int, default=MIN_LONG_ROWS)
    ap.add_argument("--allow-partial", action="store_true", help="report findings but exit 0 (triage mode)")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"usage error: no site dir {root}", file=sys.stderr)
        return 2
    for marker in BOUNDARY_MARKERS:
        if str(root.resolve()).startswith(marker):
            print(f"boundary: refusing to scan {root} (protected {marker})", file=sys.stderr)
            return 3
    findings = []
    for page in sorted(root.rglob("*.html")):
        findings.extend(check_page(page, args.min_rows))
    for f in findings:
        print(f)
    print(f"w586: {len(findings)} finding(s) over {root}")
    return 0 if (args.allow_partial or not findings) else 1


if __name__ == "__main__":
    sys.exit(main())
