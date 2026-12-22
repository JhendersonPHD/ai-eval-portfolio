#!/usr/bin/env python3
"""test_wave336_print_css_external_sheets_pins.py — W336 (Wave 156) pins for
the check_print_css.py extension: the print scope is now the MERGE of every
inline <style> body AND every linked print-relevant external stylesheet
(`<link rel="stylesheet">` resolved against the page, media list must
contain all/print or be absent).

Strict L2/L3 air-gap: tmp_path fixtures + subprocess CLI only, no network,
no browser. One live-repo tie law at the end (the real site/case-studies
tree, as in the W262 suite).

Laws pinned:
  L1  the W262 exit-code law is untouched (0/1/2) — re-asserted via rc law.
  L2  sheet-derived @media print / @page / break-inside / display:none rules
      satisfy, fire, and MERGE with inline scope; media-attribute semantics;
      missing/remote/data hrefs disclosed, never fatal; query-string hrefs
      resolve.
  L3  report shape (new disclosure keys), determinism, and the live tie.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CLI = REPO / "scripts" / "check_print_css.py"
SITE = REPO / "site"

# A page with NO inline print CSS at all — everything must come from the sheet.
PAGE_LINKS_SHEET = """<!doctype html><html><head>
<link rel="stylesheet" href="../style.css">
</head><body><nav class="nav">n</nav><div class="card">c</div></body></html>"""

# The full print contract, in sheet form (the ../style.css shape): a
# @media print block with break-inside:avoid + display:none, and an @page
# margin rule.
SHEET_FULL = """
.nav { color: #333; }
@media print {
  .card { break-inside: avoid; page-break-inside: avoid; }
  .nav { display: none; }
}
@page { size: letter; margin: 8mm 10mm; }
"""


def _fixture(tmp_path: Path, name: str, html: str,
             sheets: dict | None = None) -> Path:
    """site/case-studies/<name> plus optional site/<rel> sheet files."""
    site = tmp_path / "site"
    cs = site / "case-studies"
    cs.mkdir(parents=True)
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


# --- L1 exit-code law (re-asserted after the scope change) ------------------

def test_rc_law_untouched(tmp_path):
    clean = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {"style.css": SHEET_FULL})
    assert _run(clean).returncode == 0            # sheet satisfies all rules
    broken = _fixture(tmp_path / "b", "a.html", PAGE_LINKS_SHEET,
                      {"style.css": ".card { color: red; }\n"})
    r = _run(broken)
    assert r.returncode == 1                      # sheet parsed, no print block
    empty = tmp_path / "empty"
    (empty / "case-studies").mkdir(parents=True)
    assert _run(empty).returncode == 2            # no pages in scope


# --- L2 rules from linked sheets ---------------------------------------------

def test_sheet_print_rules_satisfy_all_four_rules(tmp_path):
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {"style.css": SHEET_FULL})
    rep = _report(site)
    assert rep["violation_count"] == 0, rep["violations"]
    assert rep["pages_with_print_block"] == 1
    assert rep["pages_with_sheets_parsed"] == 1


def test_sheet_without_print_block_still_fails_print_media_missing(tmp_path):
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET,
                    {"style.css": ".card { color: red; }\n"})
    rep = _report(site)
    assert "print_media_missing" in _rules(rep)
    assert rep["pages_with_print_block"] == 0
    # the sheet WAS parsed (it exists) — the rule fires on its content
    assert rep["pages_with_sheets_parsed"] == 1


def test_break_avoid_and_chrome_judged_on_merged_scope(tmp_path):
    """Sheet carries display:none but no break-inside:avoid -> the
    break-critical rule still fires against the merged scope."""
    sheet = "@media print { .nav { display: none; } }\n@page { margin: 8mm; }\n"
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {"style.css": sheet})
    rep = _report(site)
    assert "page_break_avoid_missing" in _rules(rep)
    assert "print_chrome_not_hidden" not in _rules(rep)
    detail = next(v["detail"] for v in rep["violations"]
                  if v["rule"] == "page_break_avoid_missing")
    assert "card" in detail


def test_inline_and_sheet_print_scopes_merge(tmp_path):
    """Inline holds break-inside:avoid; the sheet holds display:none.
    Neither scope alone satisfies both rules; the MERGE does."""
    inline = """<style>
@media print { .card { break-inside: avoid; } }
</style>"""
    html = PAGE_LINKS_SHEET.replace("<link", inline + "<link")
    sheet = "@media print { .nav { display: none; } }\n@page { margin: 8mm; }\n"
    site = _fixture(tmp_path, "a.html", html, {"style.css": sheet})
    assert _report(site)["violation_count"] == 0


def test_nested_at_page_inside_media_print_counts(tmp_path):
    """The real style.css nests @page inside @media print; nesting-aware
    brace matching must find it for the page_margin rule."""
    sheet = "@media print { .nav { display: none; } .card { break-inside: avoid; } " \
            "@page { size: letter; margin: 8mm 10mm; } }\n"
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET, {"style.css": sheet})
    rep = _report(site)
    assert "page_margin_missing" not in _rules(rep)
    assert rep["violation_count"] == 0


def test_screen_only_sheet_is_not_parsed(tmp_path):
    sheet = PAGE_LINKS_SHEET.replace(
        'href="../style.css">', 'href="../style.css" media="screen">')
    site = _fixture(tmp_path, "a.html", sheet, {"style.css": SHEET_FULL})
    rep = _report(site)
    assert "print_media_missing" in _rules(rep)
    assert rep["pages_with_sheets_parsed"] == 0


def test_print_media_sheet_is_parsed(tmp_path):
    sheet = PAGE_LINKS_SHEET.replace(
        'href="../style.css">', 'href="../style.css" media="print">')
    site = _fixture(tmp_path, "a.html", sheet, {"style.css": SHEET_FULL})
    rep = _report(site)
    assert rep["violation_count"] == 0
    assert rep["pages_with_sheets_parsed"] == 1


def test_all_media_sheet_is_parsed(tmp_path):
    sheet = PAGE_LINKS_SHEET.replace(
        'href="../style.css">', 'href="../style.css" media="all">')
    site = _fixture(tmp_path, "a.html", sheet, {"style.css": SHEET_FULL})
    assert _report(site)["violation_count"] == 0


def test_missing_sheet_disclosed_not_fatal(tmp_path):
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET)  # style.css absent
    rep = _report(site)
    assert rep["pages_with_sheets_parsed"] == 0
    assert rep["sheets_missing"] == ["site/case-studies/a.html::../style.css"]
    assert rep["external_sheet_pages"] == 1  # declaration-level, still true
    assert "print_media_missing" in _rules(rep)  # nothing else supplies print CSS


def test_remote_and_data_hrefs_skipped(tmp_path):
    html = PAGE_LINKS_SHEET.replace(
        '<link rel="stylesheet" href="../style.css">',
        '<link rel="stylesheet" href="https://cdn.example/x.css">\n'
        '<link rel="stylesheet" href="data:text/css,body{}">')
    site = _fixture(tmp_path, "a.html", html, {"style.css": SHEET_FULL})
    rep = _report(site)
    # neither remote href is parsed nor missing — the air-gap skips them
    assert rep["sheets_missing"] == []
    assert rep["pages_with_sheets_parsed"] == 0
    assert "print_media_missing" in _rules(rep)


def test_query_string_href_resolves(tmp_path):
    html = PAGE_LINKS_SHEET.replace('href="../style.css"', 'href="../style.css?v=3"')
    site = _fixture(tmp_path, "a.html", html, {"style.css": SHEET_FULL})
    rep = _report(site)
    assert rep["violation_count"] == 0
    assert rep["pages_with_sheets_parsed"] == 1


def test_two_sheets_merge(tmp_path):
    a = "@media print { .card { break-inside: avoid; } }\n"
    b = "@media print { .nav { display: none; } }\n@page { margin: 8mm; }\n"
    html = PAGE_LINKS_SHEET.replace(
        '<link rel="stylesheet" href="../style.css">',
        '<link rel="stylesheet" href="../a.css">\n'
        '<link rel="stylesheet" href="../b.css">')
    site = _fixture(tmp_path, "a.html", html, {"a.css": a, "b.css": b})
    assert _report(site)["violation_count"] == 0


# --- L3 report shape, determinism, live tie ----------------------------------

def test_new_disclosure_keys_and_determinism(tmp_path):
    site = _fixture(tmp_path, "a.html", PAGE_LINKS_SHEET)  # missing sheet
    r1 = _run(site, "--json")
    r2 = _run(site, "--json")
    assert r1.stdout == r2.stdout  # byte-identical deterministic output
    rep = json.loads(r1.stdout)
    assert rep["schema"] == "l3-portfolio/print-css-audit/v1"
    assert isinstance(rep["pages_with_sheets_parsed"], int)
    assert isinstance(rep["sheets_missing"], list)
    vs = rep["violations"]
    assert vs == sorted(vs, key=lambda v: (v["file"], v["rule"], v["detail"]))
    assert set(vs[0]) == {"file", "rule", "detail"}


def test_live_repo_tie_merged_scope(tmp_path):
    """The real tree: all six case studies link ../style.css, which carries
    seven @media print blocks — every page must now report a merged print
    block, and the W262 disclosure keys must stay intact."""
    r = _run(SITE, "--json")
    assert r.returncode in (0, 1), r.stderr
    live = json.loads(r.stdout)
    cs = sorted((SITE / "case-studies").glob("*.html"))
    assert live["scope"] == "case-studies"
    assert live["pages_audited"] == len(cs) == 6
    assert live["pages_with_print_block"] == 6
    assert live["external_sheet_pages"] == 6
    assert live["pages_with_sheets_parsed"] == 6
    for v in live["violations"]:
        assert v["rule"] in {"print_media_missing", "page_break_avoid_missing",
                             "print_chrome_not_hidden", "page_margin_missing"}
