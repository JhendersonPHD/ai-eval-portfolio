"""W391 (2026-12-29) — case-study data tables carry a visible caption and a
real row-header column.

Before this wave 14 of the 15 `.tw` tables in site/case-studies/ had no
`<caption>` at all (W267 T1 `table_unlabelled`, 14 findings) and every body
row opened with a `<td>`, so the W540 mobile sticky-first-column rule
(`.tw tbody th{position:sticky;left:0}`) only ever engaged on the one
already-converted CS 26 lat-table. On a 390px viewport the reader lost the
row label as soon as the wide columns scrolled under it.

What a consumer sees if this regresses:
  * screen-reader users land on an unlabelled table (the wrapper aria-label
    names the REGION, not the table's units and sources);
  * sighted mobile readers scroll right and every row becomes anonymous
    numbers.

Offline, repo-file reads only — no network, no clock, no browser.
Run:
  cd l3-portfolio/ai-eval-portfolio && python3 -m pytest \
      tests/test_case_study_table_captions_w391.py -q -p no:cacheprovider
"""
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CS_DIR = REPO / "site" / "case-studies"
CSS = (REPO / "site" / "style.css").read_text(encoding="utf-8")

# the one table that already had both a caption and row headers (W530)
LAT_TABLE = "realtime-multimodal-agent-chat-and-fleet-orchestration.html"

TABLE_RE = re.compile(r'<div class="tw"[^>]*>\s*(<table[^>]*>)(.*?)</table>', re.S)


def tables(page: Path):
    """Yield (open_tag, inner_html) for every `.tw` table on a page."""
    for m in TABLE_RE.finditer(page.read_text(encoding="utf-8")):
        yield m.group(1), m.group(2)


def text_of(fragment: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", fragment)).strip()


def all_tables():
    for page in sorted(CS_DIR.glob("*.html")):
        for i, (topen, body) in enumerate(tables(page), 1):
            yield page.name, i, topen, body


# ------------------------------------------------------- caption labelling
def test_every_case_study_table_has_a_non_empty_caption():
    unlabelled = []
    for n, i, _, body in all_tables():
        cap = re.search(r"<caption[^>]*>(.*?)</caption>", body, re.S)
        if cap is None or not text_of(cap.group(1)):
            unlabelled.append(f"{n}#{i}")
    assert not unlabelled, f"tables with no readable caption: {unlabelled}"


def test_caption_is_the_first_child_of_its_table():
    # W267 T10 / HTMLTableElement.caption: only the FIRST caption child is
    # the table's accessible name, and it must precede the row groups.
    late = [f"{n}#{i}" for n, i, _, b in all_tables()
            if not re.match(r"\s*<caption\b", b)]
    assert not late, f"caption is not the table's first child: {late}"


def test_caption_states_what_the_rows_are_not_just_a_word():
    # a caption that only repeats the column axis ("Metric") names nothing.
    # W267 proves it is computable; this proves it says something.
    thin = []
    for n, i, _, body in all_tables():
        cap = text_of(re.search(r"<caption[^>]*>(.*?)</caption>", body, re.S).group(1))
        if len(cap.split()) < 8:
            thin.append(f"{n}#{i}: {cap!r}")
    assert not thin, f"captions too short to describe the table: {thin}"


def test_no_caption_leaks_a_private_address():
    # the lane publishes to a public site; a caption is new visible prose.
    leaky = [f"{n}#{i}" for n, i, _, b in all_tables()
             if re.search(r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b",
                          text_of(b))]
    assert not leaky, f"RFC1918 address in a table caption: {leaky}"


# --------------------------------------------------- row-header first column
def test_every_body_row_opens_with_a_row_header():
    # the W540 sticky-left rule keys on `.tw tbody th`; a row that opens with
    # a <td> has no pinned label once the table scrolls.
    offenders = []
    for n, i, _, body in all_tables():
        tb = re.search(r"<tbody[^>]*>(.*?)</tbody>", body, re.S)
        if not tb:
            continue
        for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", tb.group(1), re.S):
            if not re.match(r'\s*<th\s+scope="row">', tr):
                offenders.append(f"{n}#{i}: {text_of(tr)[:60]!r}")
    assert not offenders, f"rows whose first cell is not <th scope=row>: {offenders[:5]}"


def test_cs26_latency_table_is_unchanged():
    # W530 pins this table's exact shape; the wave must not have re-edited it.
    page = (CS_DIR / LAT_TABLE).read_text(encoding="utf-8")
    assert re.search(r'<table class="lat-table">\s*<caption', page)
    body = re.search(r'<table class="lat-table">.*?<tbody>(.*?)</tbody>', page, re.S).group(1)
    assert body.count('<th scope="row">') == 5


# ------------------------------------------------------------- CSS contract
def test_caption_rule_exists_and_is_top_left():
    # a bare <caption> renders UA-default centered, so the visible label
    # needs the same treatment as the W530 lat-table caption.
    rule = re.search(r"\.tw caption,\.tw-cap\{([^}]*)\}", CSS)
    assert rule, "`.tw caption` rule missing — captions render UA-centered"
    body = rule.group(1)
    assert "caption-side:top" in body and "text-align:left" in body, body
    assert "color:var(--muted)" in body, "caption must use a theme token, not a hex"


def test_row_header_rule_does_not_override_the_pinned_column():
    """The base `.tw tbody th` rule is declared AFTER the <=640px block at
    equal specificity, so any background/position/padding it set would win
    and break the opaque sticky column. The appearance half (undoing the
    global uppercase 11.5px muted `th{}`) is all it may declare."""
    rules = re.findall(r"\.tw tbody th\{([^}]*)\}", CSS)
    base = [r for r in rules if "text-transform:none" in r]
    assert len(base) == 1, f"want exactly one appearance rule, got {rules}"
    body = base[0]
    for forbidden in ("background", "position", "padding", "box-shadow"):
        assert forbidden not in body, (
            f"base row-header rule declares {forbidden}: it would override "
            f"the <=640px pinned-column rule that follows it in the cascade")


def test_row_header_rule_undoes_the_global_column_header_treatment():
    body = [r for r in re.findall(r"\.tw tbody th\{([^}]*)\}", CSS)
            if "text-transform:none" in r][0]
    assert "text-transform:none" in body, "row labels must not be uppercased"
    assert "color:var(--fg)" in body, "row labels must read as primary ink"
    assert "font-size:inherit" in body, (
        "a fixed font-size would grow the first column of a 13.5px table")


# --------------------------- site-wide surfaces cleared in the same wave ---
# The same two defects existed outside site/case-studies/: six tables shipped
# with no accessible name (W267 T1) and two opened their column axis on a
# blank header (T5). Four of those pages do NOT link style.css, so a bare
# <caption> there falls back to the UA default (centered, unstyled) and reads
# as stray text instead of a table label — the rule has to travel with them.
INLINE_CSS_TABLES = {
    "jepa-vs-llm-eval-translation-matrix.html":
        '<table class="metrics" id="resultsTable">',
    "oss-tools/rag-injection-fuzz/rag-attack-matrix.html": "<table>",
    "oss-tools/status.html": "<table>",
    "print-checklist.html": '<table class="lab-print-table">',
}
STYLE_CSS_TABLES = {
    "architecture.html":
        '<table class="compact-table ar-trace-table" id="ar-trace-table">',
    "phd-grant-eval-crosswalk.html": '<table class="cw" id="cw-table">',
}


def reachable_css(page: Path) -> str:
    """A page's own text plus every relative stylesheet it links."""
    html = page.read_text(encoding="utf-8")
    parts = [html]
    for tag in re.findall(r'<link[^>]*rel="stylesheet"[^>]*>', html):
        href = re.search(r'href="([^"]+)"', tag)
        if not href or href.group(1).startswith(("http", "//")):
            continue
        sheet = (page.parent / href.group(1)).resolve()
        if sheet.exists():
            parts.append(sheet.read_text(encoding="utf-8"))
    return "\n".join(parts)


def test_self_styled_pages_style_their_own_caption():
    unstyled = []
    for name in INLINE_CSS_TABLES:
        css = reachable_css(REPO / "site" / name)
        joined = "".join(re.findall(r"caption[^{}]*\{([^}]*)\}", css)).replace(" ", "")
        if "caption-side:top" not in joined or "text-align:left" not in joined:
            unstyled.append(name)
    assert not unstyled, f"caption would render UA-centered on {unstyled}"


def test_shared_rule_pages_delegate_to_style_css():
    assert re.search(r"\.tw caption,\.tw-cap\{", CSS), \
        "the global caption rule vanished from style.css"
    for name in STYLE_CSS_TABLES:
        html = (REPO / "site" / name).read_text(encoding="utf-8")
        assert 'rel="stylesheet" href="style.css"' in html, \
            f"{name} has no caption rule of its own and must link style.css"


def test_newly_labelled_tables_open_with_their_caption():
    for name, opener in {**INLINE_CSS_TABLES, **STYLE_CSS_TABLES}.items():
        html = (REPO / "site" / name).read_text(encoding="utf-8")
        assert html.count(opener) == 1, f"{name}: {opener} is not a unique anchor"
        inner = html[html.index(opener):]
        inner = inner[:inner.find("</table>")]
        assert re.match(re.escape(opener) + r"\s*<caption\b", inner), (
            f"{name}: caption is not the table's first child, so it is not the "
            "accessible name (HTMLTableElement.caption, W267 T10)")


def test_no_column_axis_starts_on_a_blank_header():
    # W267 T5: with an empty <th scope="col"> every cell on that axis is
    # announced against nothing. An image or a title/aria-label also names it.
    blank = []
    for page in sorted((REPO / "site").rglob("*.html")):
        html = page.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"<th\b([^>]*)>(.*?)</th>", html, re.S):
            if 'scope="col"' not in m.group(1):
                continue
            if text_of(m.group(2)):
                continue
            named = re.search(
                r'alt="[^"]+"|title="[^"]+"|aria-label="[^"]+"',
                m.group(1) + m.group(2))
            if not named:
                blank.append(str(page.relative_to(REPO)))
    assert not blank, f"blank column headers: {sorted(set(blank))}"
