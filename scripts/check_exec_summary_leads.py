#!/usr/bin/env python3
"""Wave 1544: every exec-summary lead must start with 'Bottom line:' and stay <= 200 chars.

Usage: python3 scripts/check_exec_summary_leads.py [--site-dir site]
Exit 0 = all leads pass, 1 = any issue, 2 = usage error.
"""
import argparse, html, re, sys
from pathlib import Path

MAX_LEAD_CHARS = 200


def leads(site_dir):
    for p in sorted(Path(site_dir).glob("*.html")):
        t = p.read_text(errors="ignore")
        if 'class="exec-summary"' not in t:
            continue
        m = re.search(r'class="exec-summary".*?</section>', t, re.S)
        first = re.search(r'<p[^>]*>(.*?)</p>', m.group(0), re.S) if m else None
        if not first:
            yield p.name, None, "no lead <p> in exec-summary"
            continue
        txt = html.unescape(re.sub(r'<[^>]+>', '', first.group(1))).strip()
        yield p.name, txt, None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--site-dir", default="site")
    args = ap.parse_args(argv)
    if not Path(args.site_dir).is_dir():
        print(f"site dir not found: {args.site_dir}"); return 2
    issues = 0
    for name, txt, err in leads(args.site_dir):
        if err:
            print(f"{name}: {err}"); issues += 1
        elif not txt.startswith("Bottom line:"):
            print(f"{name}: lead does not start with 'Bottom line:'"); issues += 1
        elif len(txt) > MAX_LEAD_CHARS:
            print(f"{name}: lead {len(txt)} chars > {MAX_LEAD_CHARS}"); issues += 1
    print(f"{issues} issue(s) across exec-summary pages" if issues else "OK: all exec-summary leads are Bottom-line first and <= 200 chars")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
