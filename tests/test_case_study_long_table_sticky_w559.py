"""W559: long case-study tables get a real vertical scrollport.

The W404 comment in style.css promised sticky headers "for long tables
inside .tw.max-h", but no .tw.max-h rule ever existed. With .tw being an
overflow-x-only scrollport, `position:sticky;top:0` on `.tw thead th` is
inert — a content-tall box has nothing to scroll vertically, so on a
phone the 11-17 row Measured-Results tables scroll out from under their
header and the reader loses which column is which.

Fix: every .tw wrapper whose table carries >=11 literal <tr> rows gets
`data-long-table="1"` and the rule caps the box at min(480px,70vh) with
overflow-y:auto. The attribute is appended AFTER the existing class /
tabindex / role / aria-label so the w866 substring pins and the
d3c477ab single-outer-wrapper rule stay exactly as they were.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS_DIR = ROOT / "site" / "case-studies"
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")

OPEN_TAG = re.compile(r'<div class="tw"[^>]*>')
LONG_ROWS = 11


def _wrappers(html):
    """(open_tag, row_count) for every .tw wrapper around a literal table."""
    out = []
    for m in OPEN_TAG.finditer(html):
        tbl = html.find("<table", m.end())
        if tbl == -1:
            continue
        end = html.find("</table>", tbl)
        out.append((m.group(0), len(re.findall(r"<tr\b", html[tbl:end]))))
    return out


def test_long_table_scrollport_rule_exists():
    m = re.search(r"\.tw\.max-h,\.tw\[data-long-table\]\{([^}]*)\}", CSS)
    assert m, ".tw long-table scrollport rule missing"
    body = m.group(1)
    assert "max-height:" in body and "overflow-y:auto" in body, body
    assert "overscroll-behavior-y:contain" in body, body


def test_every_long_table_wrapper_is_capped():
    tagged = 0
    for page in sorted(CS_DIR.glob("*.html")):
        html = page.read_text(encoding="utf-8")
        for tag, rows in _wrappers(html):
            if rows >= LONG_ROWS:
                assert 'data-long-table="1"' in tag, f"{page.name}: {rows} rows uncapped — {tag[:70]}"
                tagged += 1
    assert tagged >= 5, f"expected the 5 known long tables, found {tagged}"


def test_capped_wrappers_keep_single_accessible_form():
    # data-long-table rides on the SAME outer wrapper — never a second div,
    # and tabindex/role/aria-label survive untouched (d3c477ab rule).
    for page in sorted(CS_DIR.glob("*.html")):
        html = page.read_text(encoding="utf-8")
        for tag, _ in _wrappers(html):
            if "data-long-table" not in tag:
                continue
            assert tag.startswith('<div class="tw" tabindex="0" role="region" aria-label="Scrollable data table: ')
            assert 'class="tw ' not in tag, tag
        assert html.count("<table") == html.count('class="tw"'), page.name
        assert html.count('<div class="tw"') + html.count("<div class=\"tw\n") == html.count('class="tw"')


def test_no_nested_scrollport_wrappers():
    # A .tw inside a .tw would double-clip; the capped box must be the only
    # .tw between the wrapper and its table.
    for page in sorted(CS_DIR.glob("*.html")):
        html = page.read_text(encoding="utf-8")
        for m in OPEN_TAG.finditer(html):
            tbl = html.find("<table", m.end())
            if tbl == -1:
                continue
            assert OPEN_TAG.search(html[m.end():tbl]) is None, f"{page.name}: nested .tw at line {html[:m.start()].count(chr(10)) + 1}"


def test_air_gap_holds_on_touched_pages():
    # L3 showcase pages carry no private fleet addresses or key material.
    lan = re.compile(r"\b(?:10|172\.(?:1[6-9]|2\d|3[01])|192\.168)(?:\.\d{1,3}){2}\.\d{1,3}\b")
    key = re.compile(r"(?i)\b(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----)\b")
    for page in sorted(CS_DIR.glob("*.html")):
        text = page.read_text(encoding="utf-8")
        assert not lan.search(text), page.name
        assert not key.search(text), page.name
    assert not lan.search(CSS) and not key.search(CSS)
