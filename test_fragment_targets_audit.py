"""Wave 340 pins - check_fragment_targets.py (internal anchor & fragment
target audit, schema l3-portfolio/fragment-targets/v1).

Six pins: (1) live-census determinism + rc consistency, (2) planted
fragment_target_missing, (3) planted duplicate_id, (4) planted all-clean
(in-page + cross-page + query-stripped + remote-skipped), (5) rc2
fail-closed (missing/empty site), (6) primitives (split_fragment,
extract_ids both quote styles, sort determinism, md shape).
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
