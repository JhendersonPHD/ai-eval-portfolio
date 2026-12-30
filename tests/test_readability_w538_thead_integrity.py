"""W538: thead structural integrity after the W1342 d6f8ead corruption.

d6f8ead ("W1342: scope=col on all bare th") ran a regex replacing
`<th\b([^>]*)>` with `<th scope="col"\1ead>`, which rewrote every
`<thead>` open into `<th scope="col"ead>` (371 sites, 77 files). The
browser parses that as a `<th>` whose text is `ead>`: header cells
gained scoped-header semantics outside any thead, and sticky-header
rules keyed on thead silently died on those pages. W538 repairs the
corruption and adds the W1342 scope=col fix to the two oss-tools pages
that were never covered by the site/*.html glob. These tests pin the
repair so the same class of corruption can never ship again.
"""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
CORRUPT = re.compile(r"<th[^>]*ead>")


def _pages():
    return sorted(SITE.rglob("*.html"))


def test_no_thead_corruption_site_wide():
    hits = []
    for p in _pages():
        html = p.read_text(encoding="utf-8", errors="ignore")
        for m in CORRUPT.finditer(html):
            frag = m.group(0)
            if not frag.lower().startswith("<thead"):
                hits.append((p.name, frag[:60]))
    assert not hits, hits


def test_thead_tags_balanced_every_page():
    bad = []
    for p in _pages():
        html = p.read_text(encoding="utf-8", errors="ignore")
        opens = len(re.findall(r"<thead\b", html))
        closes = html.count("</thead>")
        if opens != closes:
            bad.append((p.name, opens, closes))
    assert not bad, bad


def test_every_th_scoped_including_oss_tool_pages():
    # W1342's own test only globs site/*.html; oss-tools pages escaped it.
    bad = []
    for p in _pages():
        html = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"<th\b([^>]*)>", html):
            if "scope=" not in m.group(1):
                bad.append((str(p.relative_to(SITE)), m.group(0)))
    assert not bad, bad[:10]


def test_oss_matrix_body_header_cells_are_row_scope():
    # rag-attack-matrix body rows lead with two header cells (chunker,
    # retriever): they must be scope="row", never relabeled as columns.
    html = (SITE / "oss-tools" / "rag-injection-fuzz" / "rag-attack-matrix.html").read_text(encoding="utf-8")
    tbody = re.search(r"<tbody>(.*?)</tbody>", html, re.S).group(1)
    for tr in re.findall(r"<tr>(.*?)</tr>", tbody, re.S):
        heads = re.findall(r"<th\b([^>]*)>", tr)
        assert heads and all("scope=\"row\"" in h for h in heads), heads
