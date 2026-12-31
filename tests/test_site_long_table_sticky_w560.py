"""W560: the long-table scrollport law reaches every style.css-linked page,
and paper stops clipping what the phone scrolls.

W559 capped `.tw` wrappers holding >=11 rows at `max-height:min(480px,70vh)`
with `overflow-y:auto`, but only tagged the wrappers under
`site/case-studies/`. The five >=11-row wrappers on the top-level pages
(index, recruiter-pack, agent-index, eval-pipeline-production, proof-matrix)
stayed uncapped, so their sticky `thead th` was still inert on a phone.

W560 does two things:

1. Tags those five wrappers with `data-long-table="1"`, appended AFTER the
   existing class / tabindex / role / aria-label so the w811 / w1314 /
   w1327 / w1430 / w1434 substring pins and the d3c477ab single-outer-wrapper
   parity hold byte-for-byte.
2. Uncaps the scrollport for print. Paper has no scrollbar: a capped
   overflow box prints its first screenful and silently drops the rest.
   `.tw.max-h,.tw[data-long-table]{max-height:none;overflow:visible}` lives
   inside the EXISTING @media print block (style.css already carries ten, and
   w530 indexes them), so no new block is opened and the later print rule
   wins over the W559 screen cap.
   https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Values/overflow_value

Scope note: the 16 untagged >=11-row wrappers on the eight `*-lab.html`
pages ship their own stylesheet and never link `style.css`, so the W559 rule
is unreachable there. They are out of scope until those sheets gain a cap of
their own; this test therefore keys on `<link href="style.css">`, not on a
bare substring, so a prose mention of `style.css` cannot fake a link.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
CSS = (SITE / "style.css").read_text(encoding="utf-8")

STYLE_LINK = re.compile(r'<link\b[^>]*href="style\.css"[^>]*>')
OPEN_TAG = re.compile(r'<div class="tw"[^>]*>')
LONG_ROWS = 11

LAN = re.compile(r"\b(?:10|172\.(?:1[6-9]|2\d|3[01])|192\.168)(?:\.\d{1,3}){2}\.\d{1,3}\b")
KEY = re.compile(
    r"(?i)\b(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----)\b")
PRIVATE = ("GlassThorn", "ZWork", "Probate")


def _linked_pages():
    return [p for p in sorted(SITE.glob("*.html"))
            if STYLE_LINK.search(p.read_text(encoding="utf-8"))]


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


def test_page_scope_is_not_vacuous():
    pages = _linked_pages()
    assert len(pages) >= 50, f"only {len(pages)} pages link style.css"
    for name in ("index.html", "proof-matrix.html", "recruiter-pack.html",
                 "agent-index.html", "eval-pipeline-production.html"):
        assert name in {p.name for p in pages}, f"{name} must be in scope"


def test_every_long_table_wrapper_on_a_linked_page_is_capped():
    tagged = 0
    for page in _linked_pages():
        html = page.read_text(encoding="utf-8")
        for tag, rows in _wrappers(html):
            if rows >= LONG_ROWS:
                assert 'data-long-table="1"' in tag, (
                    f"{page.name}: {rows} rows uncapped — {tag[:70]}")
                tagged += 1
    assert tagged >= 5, f"expected the 5 W560 wrappers, found {tagged}"


def test_tagged_wrappers_keep_single_accessible_form():
    for page in _linked_pages():
        html = page.read_text(encoding="utf-8")
        for tag, _ in _wrappers(html):
            if "data-long-table" not in tag:
                continue
            # The attribute rides on the SAME outer wrapper: class, tabindex,
            # role and aria-label all survive, and no second div is added.
            assert tag.startswith('<div class="tw" tabindex="0" role="region" aria-label="')
            assert tag.endswith('data-long-table="1">'), tag
            assert 'class="tw ' not in tag, tag
        # Same single outer wrapper: the open tag count matches the class
        # count, so no wrapper was split into a nested pair.
        assert html.count('<div class="tw"') == html.count('class="tw"'), page.name


def test_no_nested_scrollport_wrappers():
    for page in _linked_pages():
        html = page.read_text(encoding="utf-8")
        for m in OPEN_TAG.finditer(html):
            tbl = html.find("<table", m.end())
            if tbl == -1:
                continue
            assert OPEN_TAG.search(html[m.end():tbl]) is None, (
                f"{page.name}: nested .tw at line "
                f"{html[:m.start()].count(chr(10)) + 1}")


def test_print_uncaps_the_scrollport_inside_the_existing_block():
    # No new @media print block: w530 indexes the existing ones.
    blocks = re.findall(r"@media print\{(.*?)\n\}", CSS, re.S)
    assert len(blocks) == 10, f"expected 10 print blocks, found {len(blocks)}"
    rules = re.findall(
        r"\.tw\.max-h,\.tw\[data-long-table\]\{([^}]*)\}", CSS)
    assert len(rules) == 2, f"expected screen cap + print uncap, got {rules}"
    screen, prnt = rules
    assert "max-height:min(480px,70vh)" in screen, screen
    assert "overflow-y:auto" in screen, screen
    assert "max-height:none" in prnt and "overflow:visible" in prnt, prnt
    carrier = [b for b in blocks if ".tw.max-h,.tw[data-long-table]" in b]
    assert len(carrier) == 1, "uncap rule must live in exactly one print block"
    # The uncap must come AFTER the screen cap, or the cascade keeps the cap.
    assert CSS.index("max-height:none;overflow:visible") > CSS.index(
        "max-height:min(480px,70vh)")


def test_air_gap_holds_on_touched_files():
    touched = [SITE / n for n in
               ("index.html", "architecture.html", "proof-matrix.html",
                "recruiter-pack.html", "agent-index.html",
                "eval-pipeline-production.html")]
    for path in touched + [SITE / "style.css"]:
        text = path.read_text(encoding="utf-8")
        assert not LAN.search(text), path.name
        assert not KEY.search(text), path.name
        for word in PRIVATE:
            assert word not in text, f"{path.name}: {word} leaked"
