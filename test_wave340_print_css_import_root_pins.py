#!/usr/bin/env python3
"""test_wave340_print_css_import_root_pins.py — W340 (Wave 160) pins for
scripts/check_print_css.py.

Locks the two W340 fixes to check_external_sheet_bodies:

1. ``@import`` chains are followed: every local import resolves against
   the IMPORTING sheet's directory (CSS spec), the walk is cycle- and
   diamond-safe (each resolved target parsed at most once), remote/data
   imports are skipped (air-gap: no fetch), a commented-out ``@import``
   is ignored, and a missing import is disclosed in ``sheets_missing``.
2. Root-relative hrefs (``/style.css``) on <link> AND @import resolve
   against the SITE ROOT (the served tree), not the page's directory —
   the same convention as check_anchor_jsonld.py.

Strict L2/L3 air-gap: tmp_path fixtures only for the rules; the live tie
runs the real tree read-only. New payload key ``sheets_parsed``
(``file::href``, sorted) makes the parse set observable, so cycle/dedupe
laws are pinned, not inferred.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_print_css.py"
SITE = REPO / "site"

# A page with NO inline print CSS — everything must come from the sheets.
PAGE_LINKS_SHEET = """<!doctype html><html><head>
<link rel="stylesheet" href="../style.css">
</head><body><nav class="nav">n</nav><div class="card">c</div></body></html>"""

# The full print contract, in sheet form: nested @page inside @media print
# (the real style.css shape) with break-inside:avoid + display:none.
SHEET_FULL = """
@media print {
  .card { break-inside: avoid; }
  .nav, .hero, .cta { display: none; }
  @page { margin: 2cm; }
}
"""

# Contract WITHOUT @page margin — fires page_margin_missing.
SHEET_NO_MARGIN = """
@media print {
  .card { break-inside: avoid; }
  .nav, .hero, .cta { display: none; }
}
"""


def _fixture(tmp_path: Path, name: str, html: str,
             sheets: dict | None = None) -> Path:
    """site/case-studies/<name> plus optional site/<rel> sheet files."""
    site = tmp_path / "site"
    cs = site / "case-studies"
    cs.mkdir(parents=True, exist_ok=True)
    (cs / name).write_text(html, encoding="utf-8")
    for rel, css in (sheets or {}).items():
        target = site / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(css, encoding="utf-8")
    return site


def _run(site: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(CLI), "--site", str(site), *extra],
        capture_output=True, text=True, timeout=30,
    )


def _report(site: Path, *extra: str) -> dict:
    r = _run(site, "--json", *extra)
    assert r.returncode in (0, 1), r.stderr
    return json.loads(r.stdout)


def _rules(rep: dict) -> set:
    return {v["rule"] for v in rep["violations"]}


def _parsed(rep: dict) -> list:
    return rep["sheets_parsed"]


# --- L1 exit-code law (re-asserted after the W340 resolver change) ----------

def test_rc_law_untouched(tmp_path):
    clean = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET,
                     {"style.css": SHEET_FULL})
    assert _run(clean, "--json").returncode == 0
    bad = _fixture(tmp_path, "b.html", PAGE_LINKS_SHEET,
                   {"style.css": SHEET_NO_MARGIN})
    assert _run(bad, "--json").returncode == 1
    empty_site = tmp_path / "site2"
    empty_site.mkdir()
    assert _run(empty_site).returncode == 2            # no pages in scope


# --- L2 @import chains --------------------------------------------------------

def test_import_merges_print_rules(tmp_path):
    """style.css @imports partials/base.css; the whole contract lives in
    base.css. The page links only style.css -> merged scope must satisfy
    all four rules, and the import must show up in sheets_parsed."""
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {
        "style.css": '@import "partials/base.css";\n',
        "partials/base.css": SHEET_FULL,
    })
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]
    assert rep["pages_with_sheets_parsed"] == 1
    assert any(e.endswith("::partials/base.css") for e in _parsed(rep))


def test_two_deep_import_chain(tmp_path):
    """style.css -> base.css -> deep.css: BFS must follow transitive
    imports; the contract two levels down still satisfies every rule."""
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {
        "style.css": '@import url("partials/base.css");\n',
        "partials/base.css": '@import "deep.css";\n',
        "partials/deep.css": SHEET_FULL,
    })
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]
    parsed = _parsed(rep)
    assert any(e.endswith("::partials/base.css") for e in parsed)
    assert any(e.endswith("::deep.css") for e in parsed)


def test_import_cycle_parsed_once(tmp_path):
    """a imports b, b imports a: cycle-safe walk, each sheet parsed at
    most once — sheets_parsed holds one entry per href as written."""
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {
        "style.css": '@import "b.css";\n' + SHEET_FULL,
        "b.css": '@import "style.css";\n',
    })
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]
    parsed = _parsed(rep)
    hrefs = [e.split("::", 1)[1] for e in parsed]
    assert hrefs.count("../style.css") == 1
    assert hrefs.count("b.css") == 1
    assert len(parsed) == len(set(parsed))


def test_import_resolves_against_importing_sheet_dir(tmp_path):
    """The page sits in site/case-studies/; style.css sits in site/ and
    imports partials/x.css. CSS resolves the import against the IMPORTING
    sheet's directory (site/partials/x.css), NOT the page directory.
    A decoy partials/x.css WITHOUT the contract sits in the page dir: if
    the resolver used the page dir, the decoy would merge and
    page_margin_missing would fire."""
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {
        "style.css": '@import "partials/x.css";\n',
        "partials/x.css": SHEET_FULL,                        # site/partials
        "case-studies/partials/x.css": SHEET_NO_MARGIN,      # decoy
    })
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]


def test_root_relative_import_resolves_at_site_root(tmp_path):
    """@import \"/partials/base.css\" resolves against the site root."""
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {
        "style.css": '@import "/partials/base.css";\n',
        "partials/base.css": SHEET_FULL,
    })
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]
    assert any(e.endswith("::/partials/base.css") for e in _parsed(rep))


def test_missing_import_disclosed_not_fatal(tmp_path):
    """A missing import is disclosed in sheets_missing; the contract in
    style.css still satisfies the rules (rc 0)."""
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {
        "style.css": SHEET_FULL + '\n@import "partials/gone.css";\n',
    })
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]
    assert any(e.endswith("::partials/gone.css") for e in rep["sheets_missing"])


def test_remote_import_skipped(tmp_path):
    """Air-gap: a remote @import is never fetched, never parsed, never
    disclosed as missing — the local contract carries the rules."""
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {
        "style.css": '@import url("https://fonts.example.com/x.css");\n'
                     + SHEET_FULL,
    })
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]
    assert not any("https" in e for e in _parsed(rep))
    assert "https://fonts.example.com/x.css" not in rep["sheets_missing"]


def test_media_list_import_followed(tmp_path):
    """@import with a media list (``... screen;`` / ``... print;``) is
    still followed — the import scan does not filter on the media list."""
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {
        "style.css": '@import url("partials/screen.css") screen;\n'
                     '@import "partials/print.css" print;\n',
        "partials/screen.css": "\n",
        "partials/print.css": SHEET_FULL,
    })
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]


def test_commented_import_ignored(tmp_path):
    """CSS comments are blanked before the import scan: a commented-out
    @import neither parses nor discloses as missing."""
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {
        "style.css": SHEET_FULL + '\n/* @import "partials/ghost.css"; */\n',
    })
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]
    assert not any("ghost" in e for e in _parsed(rep))
    assert "partials/ghost.css" not in rep["sheets_missing"]


# --- L2 root-relative <link> hrefs -------------------------------------------

def test_root_relative_link_resolves_at_site_root(tmp_path):
    """<link href=\"/style.css\"> resolves against the site root. The old
    page-dir resolver missed it (site/case-studies/style.css absent) and
    fired print_media_missing; the new resolver finds site/style.css."""
    site = _fixture(tmp_path, "a.html",
                    PAGE_LINKS_SHEET.replace('href="../style.css"',
                                             'href="/style.css"'),
                    {"style.css": SHEET_FULL})
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]
    assert any(e.endswith("::/style.css") for e in _parsed(rep))


def test_root_relative_link_with_query_resolves(tmp_path):
    site = _fixture(tmp_path, "a.html",
                    PAGE_LINKS_SHEET.replace('href="../style.css"',
                                             'href="/style.css?v=9"'),
                    {"style.css": SHEET_FULL})
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]
    assert rep["pages_with_sheets_parsed"] == 1


# --- L3 report shape, determinism, live tie ----------------------------------

def test_sheets_parsed_shape_and_determinism(tmp_path):
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {
        "style.css": SHEET_NO_MARGIN + '\n@import "partials/gone.css";\n',
    })
    r1 = _run(site, "--json")
    r2 = _run(site, "--json")
    assert r1.stdout == r2.stdout  # byte-identical deterministic output
    rep = json.loads(r1.stdout)
    assert rep["schema"] == "l3-portfolio/print-css-audit/v1"
    sp = rep["sheets_parsed"]
    assert isinstance(sp, list)
    assert sp == sorted(sp)
    for e in sp:
        assert "::" in e
        f, href = e.split("::", 1)
        assert f.startswith("site/case-studies/")
    vs = rep["violations"]
    assert vs == sorted(vs, key=lambda v: (v["file"], v["rule"], v["detail"]))
    assert set(vs[0]) == {"file", "rule", "detail"}


def test_live_repo_tie_import_and_root_pins(tmp_path):
    """The real tree: all six case studies link ../style.css (no @import
    inside it, no root-relative hrefs anywhere in site/). The W340
    resolver must keep the W336 tie intact: every parsed sheet disclosed
    as file::../style.css, nothing missing."""
    r = _run(SITE, "--json")
    assert r.returncode in (0, 1), r.stderr
    live = json.loads(r.stdout)
    cs = sorted((SITE / "case-studies").glob("*.html"))
    assert live["scope"] == "case-studies"
    assert live["pages_audited"] == len(cs) == 6
    assert live["pages_with_sheets_parsed"] == 6
    assert live["sheets_missing"] == []
    sp = live["sheets_parsed"]
    assert len(sp) == 6
    for e in sp:
        f, href = e.split("::", 1)
        assert f.startswith("site/case-studies/")
        assert href == "../style.css"   # no root-relative hrefs in the live tree