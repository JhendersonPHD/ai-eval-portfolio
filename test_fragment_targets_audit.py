"""Wave 340 + W178 pins - check_fragment_targets.py (internal anchor &
fragment target audit, schema l3-portfolio/fragment-targets/v2).

Wave-340 pins (1-6): live-census determinism + rc, planted
fragment_target_missing, duplicate_id, all-clean, rc2 fail-closed,
primitives. W178 pins (7-13): legacy <a name=> targets + advisory,
percent-encoded fragment decoding, --subtree scopes + counts_by_scope,
page-relative cross-page resolution, subtree missing-sibling advisory,
meta/input name= NOT anchors, schema version.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "scripts" / "check_fragment_targets.py"


def _load():
    spec = importlib.util.spec_from_file_location("cft", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cft = _load()


def _run(site: Path, extra=()):
    p = subprocess.run([sys.executable, str(SCRIPT), "--site", str(site),
                        "--json", "--quiet", *extra],
                       capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout) if p.stdout.strip() else None


def _write_site(tmp_path: Path, pages: dict[str, str]) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, html in pages.items():
        (site / name).write_text(html, encoding="utf-8")
    return site


def test_1_live_census_determinism_and_rc():
    site = HERE / "site"
    rc1, d1 = _run(site)
    rc2, d2 = _run(site)
    assert d1 == d2, "live census not deterministic"
    n_pages = len(list(site.glob("*.html")))
    assert d1["pages_scanned"] == n_pages == 54
    assert rc1 == (1 if d1["findings"] else 0)
    keys = [(f["page"], f["rule"], f["detail"]) for f in d1["findings"]]
    assert keys == sorted(keys), "findings not sorted"
    # live signal (2026-12-22): proof-matrix.html duplicate cs-* ids
    assert d1["counts"]["duplicate_id"] == 10
    assert d1["counts"]["fragment_target_missing"] == 0
    assert d1["counts"]["cross_page_fragment_unresolved"] == 0
    assert d1["counts"]["cross_page_target_missing"] == 0

def test_2_planted_fragment_target_missing(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": '<a href="#nope">x</a><a href="#">top</a><p>no ids</p>',
    })
    rc, d = _run(site)
    assert rc == 1
    assert d["counts"]["fragment_target_missing"] == 1
    f = d["findings"][0]
    assert f["page"] == "site/a.html" and "#nope" in f["detail"]
    # href="#" (empty fragment) must NOT be a finding
    assert not any("href=\"#\"" in x["detail"] for x in d["findings"])


def test_3_planted_duplicate_id(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": '<h2 id="s">one</h2><h2 id="s">two</h2>',
    })
    rc, d = _run(site)
    assert rc == 1
    assert d["counts"]["duplicate_id"] == 1
    assert 'id="s" emitted 2x' in d["findings"][0]["detail"]


def test_4_planted_all_clean(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": (
            '<a href="#sec">in-page</a><a href="b.html#t">cross</a>'
            '<a href="b.html?q=1#t">query</a>'
            '<a href="https://example.com/x#z">remote</a>'
            '<a href="mailto:x@y#z">mailto</a>'
            '<section id="sec">ok</section>'
        ),
        "b.html": '<div id="t">target</div>',
    })
    rc, d = _run(site)
    assert rc == 0, d
    assert d["findings"] == [] and d["advisories"] == []
    assert d["pages_scanned"] == 2


def test_5_rc2_fail_closed(tmp_path):
    rc, d = _run(tmp_path / "missing-site")
    assert rc == 2 and d is None
    empty = _write_site(tmp_path, {})
    rc2, d2 = _run(empty)
    assert rc2 == 2 and d2 is None


def test_6_primitives():
    assert cft.split_fragment("#x") == ("", "x")
    assert cft.split_fragment("b.html#x") == ("b.html", "x")
    assert cft.split_fragment("b.html?q=1#x") == ("b.html?q=1", "x")
    assert cft.split_fragment("#") == ("", "")
    assert cft.split_fragment("b.html") == ("b.html", "")
    assert cft.extract_ids('<p id="a">x</p><p id=\'b\'>y</p>') == ["a", "b"]
    assert cft.extract_hrefs("""<a href="#x">1</a><a href='#y'>2</a>""") == ["#x", "#y"]
    assert cft.REMOTE_RE.match("https://x") and cft.REMOTE_RE.match("//x")
    assert not cft.REMOTE_RE.match("b.html")
    md = cft.render_md({"schema": cft.SCHEMA, "pages_scanned": 1,
                        "findings": [{"page": "a.html", "rule": "duplicate_id",
                                      "detail": "d"}],
                        "advisories": [],
                        "counts": {"fragment_target_missing": 0,
                                   "duplicate_id": 1,
                                   "cross_page_fragment_unresolved": 0,
                                   "cross_page_target_missing": 0}})
    assert "# Internal anchor & fragment target audit" in md
    assert "duplicate_id" in md


# --- W178 extension pins (2026-12-22) -------------------------------------

def _write_site_sub(tmp_path: Path) -> Path:
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    (site / "a.html").write_text(
        '<a href="#sec">in</a><section id="sec">s</section>'
        '<a href="case-studies/b.html#t">cross</a>', encoding="utf-8")
    (site / "case-studies" / "b.html").write_text(
        '<a href="../a.html#sec">up</a><div id="t">t</div>', encoding="utf-8")
    return site


def test_7_legacy_name_anchor_resolves_and_advises(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": '<a href="#old">x</a><a name="old">legacy</a>',
    })
    rc, d = _run(site)
    assert rc == 0, d  # name anchor IS a valid target - no R1
    assert d["counts"]["legacy_name_anchor"] == 1
    assert d["advisories"][0]["rule"] == "legacy_name_anchor"


def test_8_percent_encoded_fragment_resolves(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": '<a href="#se%C3%A7%C3%A3o">x</a><h2 id="seção">s</h2>'
                  '<a href="#nope">y</a>',
    })
    rc, d = _run(site)
    assert rc == 1  # only #nope is missing
    assert d["counts"]["fragment_target_missing"] == 1


def test_9_subtree_scope_and_counts(tmp_path):
    site = _write_site_sub(tmp_path)
    rc, d = _run(site, ("--subtree", "case-studies"))
    assert d["pages_scanned"] == 2
    assert d["scopes"] == {"site_root": 1, "case-studies": 1}
    assert d["counts_by_scope"]["case-studies"]["fragment_target_missing"] == 0
    assert rc == 0, d
    # default run (no --subtree) sees only the root page
    rc0, d0 = _run(site)
    assert d0["pages_scanned"] == 1
    assert d0["scopes"] == {"site_root": 1}


def test_10_cross_parent_link_resolves_page_relative(tmp_path):
    site = _write_site_sub(tmp_path)
    rc, d = _run(site, ("--subtree", "case-studies"))
    # b.html's ../a.html#sec must resolve PAGE-relatively -> all clean
    assert d["counts"]["cross_page_fragment_unresolved"] == 0
    assert d["advisories"] == []


def test_11_subtree_missing_sibling_is_advisory(tmp_path):
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    (site / "case-studies" / "b.html").write_text(
        '<a href="gone.html#x">g</a>', encoding="utf-8")
    rc, d = _run(site, ("--subtree", "case-studies"))
    assert rc == 0
    assert d["counts"]["cross_page_target_missing"] == 1


def test_12_meta_and_input_names_are_not_targets(tmp_path):
    site = _write_site(tmp_path, {
        "a.html": '<meta name="description" content="d">'
                  '<input name="q">'
                  '<a href="#description">x</a>',
    })
    rc, d = _run(site)
    assert rc == 1
    assert d["counts"]["fragment_target_missing"] == 1
    assert d["counts"]["legacy_name_anchor"] == 0


def test_13_schema_is_v2():
    assert cft.SCHEMA == "l3-portfolio/fragment-targets/v2"
    assert cft.extract_anchor_names('<a name="x">y</a><meta name="z">') == ["x"]
