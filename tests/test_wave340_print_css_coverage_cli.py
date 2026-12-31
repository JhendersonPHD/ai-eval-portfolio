"""W340 — check_print_css_coverage.py pins (5)."""
from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_print_css_coverage as pc  # noqa: E402

PRINT = "@media print{body{color:#000}.nav{display:none}}"


def _site(tmp_path: Path) -> Path:
    root = tmp_path / "site"
    root.mkdir(parents=True, exist_ok=True)
    return root


def laws(items):
    return sorted((d["page"], d["law"]) for d in items)


def test_p1_uncovered_page_with_clean_sibling(tmp_path):
    # check_print_css.py flags print_media_missing per page but never
    # records WHICH sheet would cover a page; here the covered sibling
    # proves the resolver runs, and only the orphan page is a finding.
    root = _site(tmp_path)
    (root / "printy.css").write_text(PRINT, encoding="utf-8")
    (root / "a.html").write_text(
        '<link rel="stylesheet" href="printy.css">', encoding="utf-8")
    (root / "b.html").write_text(
        "<html><body><h1>no css at all</h1></body></html>",
        encoding="utf-8")
    p = pc.summarize(root)
    assert laws(p["findings"]) == [("b.html", "P1_page_print_uncovered")]
    assert p["summary"]["pages_covered"] == 1
    assert p["summary"]["by_status"]["uncovered"] == 1
    # A4: a.html has no inline rules; sheet-only coverage is a census item.
    assert ("a.html", "A4_shared_sheet_only") in laws(p["advisories"])


def test_p2_print_rules_routed_away(tmp_path):
    # media="screen" hides real @media print rules from paper — the
    # W262 resolver skips these sheets silently; P2 catches the dead route.
    root = _site(tmp_path)
    (root / "screenonly.css").write_text(PRINT, encoding="utf-8")
    (root / "a.html").write_text(
        '<link rel="stylesheet" href="screenonly.css" media="screen">',
        encoding="utf-8")
    p = pc.summarize(root)
    assert laws(p["findings"]) == [("a.html", "P2_print_source_dead")]
    advs = laws(p["advisories"])
    assert ("a.html", "A2_dead_media_sheet") in advs
    assert p["pages"][0]["status"] == "dead_routes_only"
    # the same sheet with media="not screen" applies to print: no finding
    (root / "a.html").write_text(
        '<link rel="stylesheet" href="screenonly.css" media="not screen">',
        encoding="utf-8")
    p2 = pc.summarize(root)
    assert p2["summary"]["findings"] == 0
    assert p2["pages"][0]["status"] == "covered_sheet"


def test_import_closure_cycle_safe_and_empty_block(tmp_path):
    # print rules live in base.css; main.css @imports it; base re-@imports
    # main (cycle) — BFS must terminate and still cover the page. An
    # EMPTY @media print{} declares nothing and must not cover a page.
    root = _site(tmp_path)
    (root / "base.css").write_text(PRINT + '@import "main.css";',
                                   encoding="utf-8")
    (root / "main.css").write_text('@import "base.css";',
                                   encoding="utf-8")
    (root / "empty.css").write_text("@media print{}", encoding="utf-8")
    (root / "a.html").write_text(
        '<link rel="stylesheet" href="main.css">', encoding="utf-8")
    (root / "b.html").write_text(
        '<link rel="stylesheet" href="empty.css">', encoding="utf-8")
    p = pc.summarize(root)
    assert p["pages"][0]["status"] == "covered_sheet"
    assert laws(p["findings"]) == [("b.html", "P1_page_print_uncovered")]
    base = next(s for s in p["sheets"] if s["sheet"] == "base.css")
    assert base["print_blocks"] == 1
    empty = next(s for s in p["sheets"] if s["sheet"] == "empty.css")
    assert empty["print_blocks"] == 0
    # base is reached only via import: no A1 orphan for it; empty.css is
    # linked by b.html so also not orphan despite zero print blocks.
    assert not [d for d in p["advisories"]
                if d["law"] == "A1_orphan_print_sheet"]


def test_a1_orphan_sheet_and_a3_missing_link(tmp_path):
    root = _site(tmp_path)
    (root / "ghost-print.css").write_text(PRINT, encoding="utf-8")
    (root / "a.html").write_text(
        "<style>" + PRINT + "</style>"
        '<link rel="stylesheet" href="gone.css">', encoding="utf-8")
    p = pc.summarize(root)
    assert p["summary"]["findings"] == 0          # inline covers a.html
    assert p["pages"][0]["status"] == "covered_inline"
    laws_a1 = [d for d in p["advisories"]
               if d["law"] == "A1_orphan_print_sheet"]
    assert [d["page"] for d in laws_a1] == ["ghost-print.css"]
    laws_a3 = [d for d in p["advisories"]
               if d["law"] == "A3_missing_sheet_link"]
    assert [d["page"] for d in laws_a3] == ["a.html"]
    # A1 + A3 must NOT move the exit gate
    assert pc.main(["--root", str(root)]) == 0
    assert pc.main(["--root", str(root), "--strict-advisories"]) == 1


def test_media_law_table_and_exclusions(tmp_path):
    ap = pc._media_applies_to_print
    assert ap("print") and ap("all") and ap("only print")
    assert ap("(min-width: 700px)")            # feature-only -> every type
    assert ap("not screen")
    assert ap("screen, print")
    assert not ap("screen") and not ap("not print") and not ap("tv")
    root = _site(tmp_path)
    (root / "page.html").write_text("<h1>no css ever</h1>",
                                    encoding="utf-8")  # mission lock
    (root / "a.html").write_text("<style>" + PRINT + "</style>",
                                 encoding="utf-8")
    p = pc.summarize(root)
    assert [x["page"] for x in p["pages"]] == ["a.html"]  # page.html unseen
    assert pc.main(["--root", str(tmp_path / "nope")]) == 2
    empty = _site(tmp_path.parent / "empty")
    (empty / "page.html").write_text("x", encoding="utf-8")
    assert pc.main(["--root", str(empty)]) == 2  # only page.html = no scan
