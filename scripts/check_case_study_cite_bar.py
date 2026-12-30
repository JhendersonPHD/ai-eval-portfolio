#!/usr/bin/env python3
"""Case-study Copy Executive Summary cite-bar check (Wave 921).

Every site/case-studies/*.html page must carry one cite-bar: a
.cite-btn[data-cite] whose payload is byte-identical (unescaped) to the
no-JS <pre class="cite-pre"> fallback, exactly two lines — line 1
"CS N — <title>", line 2 the lede plus the canonical page URL. Before
W921, qwen4 (CS 25) and realtime (CS 26) had only the JS handler, no
button at all. Stdlib only. Exit 0 = all pages aligned, 1 = drift.
"""
import argparse, html, re, sys
from pathlib import Path

CS_DIR = "site/case-studies"
BTN_RE = re.compile(r'<button[^>]*class="[^"]*cite-btn[^"]*"[^>]*data-cite="([^"]*)"[^>]*>', re.S)
PRE_RE = re.compile(r'<pre class="cite-pre">(.*?)</pre>', re.S)


def check_page(text, slug):
    issues = []
    btns = BTN_RE.findall(text)
    pres = PRE_RE.findall(text)
    if len(btns) != 1:
        issues.append(f"expected exactly one cite-btn, found {len(btns)}")
    if len(pres) != 1:
        issues.append(f"expected exactly one cite-pre fallback, found {len(pres)}")
    if len(btns) == 1 and len(pres) == 1:
        cite = html.unescape(btns[0])
        fallback = html.unescape(pres[0]).strip()
        if cite != fallback:
            issues.append("data-cite != cite-pre fallback text")
        lines = cite.splitlines()
        if len(lines) != 2:
            issues.append(f"cite must be exactly 2 lines, found {len(lines)}")
        else:
            if not re.match(r"CS \d+ — .+", lines[0]):
                issues.append(f"cite line 1 must start 'CS N — <title>': {lines[0][:60]!r}")
            url = f"https://jonathonhendersonphd.com/case-studies/{slug}.html"
            if not lines[1].endswith(f" | {url}"):
                issues.append(f"cite line 2 must end ' | {url}'")
            if len(lines[1]) < 80:
                issues.append("cite line 2 too short to carry the lede")
    if 'class="cite-status" role="status" aria-live="polite"' not in text:
        issues.append("cite-status live region missing")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    pages = sorted((root / CS_DIR).glob("*.html"))
    if not pages:
        print("no case-study pages"); return 1
    bad = 0
    for page in pages:
        for issue in check_page(page.read_text(encoding="utf-8"), page.stem):
            print(f"{page.name}: {issue}"); bad += 1
    print(f"CITE_BAR {'OK' if not bad else 'DRIFT'} {len(pages)} pages, {bad} issue(s)")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
