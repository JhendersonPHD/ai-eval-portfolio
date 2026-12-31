#!/usr/bin/env python3
"""Wave 1544/1545: exec-summary clarity gate.

Every exec-summary must: lead with 'Bottom line:' (<= 200 chars), carry
evidence (a digit or a link), and contain no TODO/TBD/Lorem/XXX placeholders.

Usage: python3 scripts/check_exec_summary_leads.py [--site-dir site]
Exit 0 = all pass, 1 = any issue, 2 = usage error.
"""
import argparse, html, re, sys
from pathlib import Path
HEADING_TIERS = {"Executive Summary", "In 15 seconds", "In 30 seconds", "In 60 seconds"}

MAX_LEAD_CHARS = 200
PLACEHOLDERS = ("TODO", "TBD", "Lorem", "XXX")


def leads(site_dir):
    for p in sorted(Path(site_dir).glob("*.html")):
        t = p.read_text(errors="ignore")
        if 'class="exec-summary"' not in t:
            continue
        m = re.search(r'class="exec-summary".*?</section>', t, re.S)
        block = m.group(0) if m else ""
        first = re.search(r'<p[^>]*>(.*?)</p>', block, re.S)
        if not first:
            yield p.name, None, "no lead <p> in exec-summary", block
            continue
        txt = html.unescape(re.sub(r'<[^>]+>', '', first.group(1))).strip()
        yield p.name, txt, None, block


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--site-dir", default="site")
    args = ap.parse_args(argv)
    if not Path(args.site_dir).is_dir():
        print(f"site dir not found: {args.site_dir}"); return 2
    issues = 0
    for name, txt, err, block in leads(args.site_dir):
        if err:
            print(f"{name}: {err}"); issues += 1; continue
        if not txt.startswith("Bottom line:"):
            print(f"{name}: lead does not start with 'Bottom line:'"); issues += 1
        elif len(txt) > MAX_LEAD_CHARS:
            print(f"{name}: lead {len(txt)} chars > {MAX_LEAD_CHARS}"); issues += 1
        h = re.search(r'<h2[^>]*>(.*?)</h2>', block, re.S)
        heading = html.unescape(re.sub(r'<[^>]+>', '', h.group(1))).strip() if h else ""
        if heading not in HEADING_TIERS:
            print(f"{name}: exec-summary heading {heading!r} not in {sorted(HEADING_TIERS)}"); issues += 1
        txt_all = html.unescape(re.sub(r'<[^>]+>', '', block))
        if not re.search(r'\d', txt_all) and '<a ' not in block:
            print(f"{name}: no evidence (digit or link) in exec-summary"); issues += 1
        for ph in PLACEHOLDERS:
            if ph in txt_all:
                print(f"{name}: placeholder '{ph}' in exec-summary"); issues += 1
    print(f"{issues} issue(s) across exec-summary pages" if issues else "OK: all exec-summary leads are Bottom-line first, <= 200 chars, evidenced, placeholder-free")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
