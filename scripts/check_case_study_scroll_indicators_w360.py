#!/usr/bin/env python3
"""ft7 Wave 360 — case-study mobile table scroll-indicator audit.

Distinct from check_tw_wrappers.py (tabindex/role/aria-label presence,
site-wide) and check_long_table_scrollport.py (>=10-row max-h): here the
scroll *indicator* is the pairing — every .tw wrapper in
site/case-studies/ must (a) announce "Scrollable data table: <topic>",
(b) wrap a table with a non-empty <caption class="tw-cap">, and (c) the
aria-label topic must share a >=4-letter content word with the caption
(so the keyboard-focus announcement names the table the user lands on).
Bare <table> outside any .tw is a finding. Pure stdlib, offline.
Exit 0 = OK, 1 = findings, 2 = usage. --dir overrides case-studies dir.
"""
import argparse
import re
import sys
from pathlib import Path

TW_RE = re.compile(r'<div class="tw"([^>]*)>(.*?)</div>', re.S)
TABLE_RE = re.compile(r"<table\b", re.I)
CAPTION_RE = re.compile(r"<caption[^>]*>(.*?)</caption>", re.S | re.I)
ARIA_RE = re.compile(r'aria-label="([^"]*)"')
STOP = {"data", "table", "scrollable", "the", "and", "for", "with", "from",
        "this", "that", "each", "per", "not", "are", "was", "its"}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", text.lower())} - STOP


def check_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    findings = []
    tw_spans = []
    for i, m in enumerate(TW_RE.finditer(text)):
        attrs, body = m.group(1), m.group(2)
        tw_spans.append((m.start(), m.end()))
        aria = ARIA_RE.search(attrs)
        label = aria.group(1) if aria else ""
        if not label.startswith("Scrollable data table:"):
            findings.append(f"{path.name}:{i}:ARIA_NOT_SCROLL_PREFIX:{label[:40]}")
        topic = label.split(":", 1)[1] if ":" in label else ""
        cap = CAPTION_RE.search(body)
        if not cap:
            findings.append(f"{path.name}:{i}:CAPTION_MISSING")
        else:
            caption = re.sub(r"<[^>]+>", " ", cap.group(1)).strip()
            if not caption:
                findings.append(f"{path.name}:{i}:CAPTION_EMPTY")
            elif topic and not (_words(topic) & _words(caption)):
                findings.append(f"{path.name}:{i}:LABEL_CAPTION_NO_OVERLAP")
        if not TABLE_RE.search(body):
            findings.append(f"{path.name}:{i}:NO_TABLE_IN_WRAPPER")
    # Bare tables: a <table> whose offset is not inside any .tw span.
    for m in TABLE_RE.finditer(text):
        if not any(s <= m.start() < e for s, e in tw_spans):
            findings.append(f"{path.name}:BARE_TABLE@{m.start()}")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(
        Path(__file__).resolve().parents[1] / "site" / "case-studies"))
    args = ap.parse_args(argv)
    d = Path(args.dir)
    if not d.is_dir():
        print(f"dir not found: {d}", file=sys.stderr)
        return 2
    findings = []
    for f in sorted(d.glob("*.html")):
        findings += check_file(f)
    for f in findings:
        print(f)
    print("CASE_STUDY_SCROLL_INDICATORS_OK" if not findings else "CASE_STUDY_SCROLL_INDICATORS_FINDINGS")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
