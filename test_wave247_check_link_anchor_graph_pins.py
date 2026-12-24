"""Wave 247 (2026-12-24) — pytest pins for scripts/check_link_anchor_graph.py.

Unified single-pass audit of site/**/*.html: L1 broken-file, L2 root-escape,
L3 broken-fragment (href/src/poster/cite/srcset/action, same- AND cross-page
fragments, percent-decoded fallback) plus an rc-neutral entry-reachability
(orphan) census. Root-pin convention per test_wave282/test_wave318 (nested CI
collects from the repo root); importlib unique-spec, no sys.path binding.

Dup-id is NOT owned here (W75 axis, pinned in test_wave75_*); bare-hash and
skip classes are census-only. Live-site tests derive every expectation from
the corpus itself (no frozen page counts beyond floors).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "w247_link_anchor_graph", _ROOT / "scripts" / "check_link_anchor_graph.py")
assert _SPEC and _SPEC.loader
G = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(G)


def _site(tmp_path: Path, pages: dict) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for rel, html in pages.items():
        p = site / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    return site


def _kinds(payload: dict) -> set:
    return {(f["law"], f["kind"], f["page"], f["value"])
            for f in payload["findings"]}


# ---------- collectors ----------

def test_classify_skip_classes_and_file():
    assert G.classify("#top") == "fragment"
    assert G.classify("mailto:a@b.c") == "skip:mailto"
    assert G.classify("data:image/png;base64,AAA") == "skip:data"
    assert G.classify("https://x.dev/") == "skip:https"
    assert G.classify("//x.dev/a") == "skip:protocol-relative"
    assert G.classify("'img/' + name") == "skip:js-expression"
    assert G.classify("about:blank") == "file"  # W282 law: checked, broken
    assert G.classify("sub/x.png") == "file"


def test_split_fragment_strips_query_and_frag():
    assert G.split_fragment("a.html?v=2#sec") == ("a.html", "sec")
    assert G.split_fragment("a.html?v=2") == ("a.html", "")
    assert G.split_fragment("#sec") == ("", "sec")


def test_iter_refs_attrs_quotes_srcset_boundary():
    html = ('<a href="x.html">k</a><img src=\'y.png\'>'
            '<video poster="v.mp4"><source cite="t.vtt">'
            '<img srcset="s.png 1x, big.png 2x">'
            '<a data-href="ghost.html" xhref="ghost2.html">n</a>')
    got = list(G.iter_refs(html))
    vals = {(a, v) for _l, a, v in got}
    assert ("href", "x.html") in vals and ("src", "y.png") in vals
    assert ("poster", "v.mp4") in vals and ("cite", "t.vtt") in vals
    assert ("srcset", "s.png") in vals and ("srcset", "big.png") in vals
    assert not any("ghost" in v for _a, v in vals)  # (?<![\w-]) boundary


def test_line_numbers_are_1_based():
    html = '<html>\n<a href="#gone">x</a>\n</html>'
    assert next(iter(G.iter_refs(html)))[0] == 2


# ---------- L1 ----------

def test_l1_missing_png_via_src(tmp_path):
    site = _site(tmp_path, {"index.html": '<img src="missing.png">'})
    p = G.audit_site(site)
    assert ("L1", "target-missing", "index.html", "missing.png") in _kinds(p)
    assert p["law_counts"]["L1"] == 1 and not p["clean"]


def test_l1_root_relative_resolves_against_site_root(tmp_path):
    site = _site(tmp_path, {"sub/a.html": '<img src="/imgs/x.png">',
                            "imgs/x.png": "PNG"})
    assert G.audit_site(site)["findings"] == []


def test_l1_percent_decoded_hit(tmp_path):
    site = _site(tmp_path, {"index.html": '<img src="my%20file.png">',
                            "my file.png": "PNG"})
    assert G.audit_site(site)["findings"] == []


# ---------- L2 ----------

def test_l2_escape_existing_outside_root(tmp_path):
    (tmp_path / "outside.png").write_text("PNG")
    site = _site(tmp_path, {"index.html": '<img src="../outside.png">'})
    p = G.audit_site(site)
    assert ("L2", "root-escape", "index.html", "../outside.png") in _kinds(p)


def test_l2_escape_missing_outside(tmp_path):
    site = _site(tmp_path, {"index.html": '<img src="../gone.png">'})
    p = G.audit_site(site)
    assert ("L2", "root-escape", "index.html", "../gone.png") in _kinds(p)
    assert p["law_counts"]["L1"] == 0  # escape outranks missing


# ---------- L3 ----------

def test_l3_same_page_missing_and_ok(tmp_path):
    site = _site(tmp_path, {"index.html": '<a href="#top">t</a>'
                                        '<a href="#gone">g</a>'
                                        '<a id="top">x</a><a href="#">h</a>'})
    p = G.audit_site(site)
    assert _kinds(p) == {("L3", "same-page-missing-id", "index.html", "#gone")}
    assert p["skips"].get("bare-hash") == 1
    assert p["skips"].get("ok-fragment") >= 1


def test_l3_cross_page_with_query_strip(tmp_path):
    pages = {"index.html": '<a href="a.html?v=2#sec">ok</a>'
                           '<a href="a.html#nope">bad</a>',
             "a.html": '<h2 id="sec">S</h2>'}
    p = G.audit_site(_site(tmp_path, pages))
    assert _kinds(p) == {("L3", "cross-page-missing-id", "index.html",
                          "a.html#nope")}


def test_l3_nonhtml_fragment_target_is_skipped(tmp_path):
    site = _site(tmp_path, {"index.html": '<img src="x.png#t=5">',
                            "x.png": "P"})
    p = G.audit_site(site)
    assert p["findings"] == []
    assert p["skips"].get("non-html-fragment-target") == 1


def test_root_anchor_resolves_to_index(tmp_path):
    pages = {"index.html": '<a id="top">t</a>',
             "a.html": '<a href="/#top">ok</a><a href="/#gone">bad</a>'}
    p = G.audit_site(_site(tmp_path, pages))
    assert _kinds(p) == {("L3", "cross-page-missing-id", "a.html", "/#gone")}


# ---------- reachability census ----------

def test_bfs_orphans_and_entry_branch(tmp_path):
    pages = {"index.html": '<a href="a.html"><a href="b.html">',
             "a.html": '<a href="b.html">', "b.html": "x",
             "orphan.html": "x"}
    site = _site(tmp_path, pages)
    assert G.audit_site(site)["orphan_pages"] == ["orphan.html"]
    p2 = G.audit_site(site, entry="ghost.html")
    assert p2["orphan_pages"][0] == "(entry-missing)"
    assert len(p2["orphan_pages"]) == 5  # census-only: never gates findings
    assert p2["clean"]


# ---------- CLI contract ----------

def test_main_rc_and_out(tmp_path, capsys):
    site = _site(tmp_path, {"index.html": '<img src="ok.png">',
                            "ok.png": "P"})
    assert G.main(["--site-root", str(site), "--quiet"]) == 0
    (site / "index.html").write_text('<img src="gone.png">')
    out = tmp_path / "report.md"
    assert G.main(["--site-root", str(site), "--out", str(out), "--quiet"]) == 1
    assert "## Findings" in out.read_text()
    assert G.main(["--site-root", str(tmp_path / "nope")]) == 2


def test_main_json_payload_parseable(tmp_path, capsys):
    site = _site(tmp_path, {"index.html": "x"})
    assert G.main(["--site-root", str(site), "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["schema"] == G.SCHEMA and d["clean"]


def test_determinism_two_runs(tmp_path):
    site = _site(tmp_path, {"index.html": '<a href="#a"><img src="b.png">',
                            "b.png": "P"})
    a = json.dumps(G.audit_site(site), sort_keys=True)
    b = json.dumps(G.audit_site(site), sort_keys=True)
    assert a == b


# ---------- live corpus (derived invariants) ----------

def test_live_site_clean_and_census_sane():
    site = G.DEFAULT_SITE
    assert site.is_dir()
    p = G.audit_site(site)
    htmls = sorted(x.relative_to(site).as_posix() for x in site.rglob("*.html"))
    assert p["findings"] == [] and p["clean"]
    assert p["pages"] == len(htmls) >= 89
    assert p["refs_total"] >= 2000
    assert sum(p["law_counts"].values()) == len(p["findings"]) == 0
    assert "(entry-missing)" not in p["orphan_pages"]
    assert set(p["orphan_pages"]) <= set(htmls)
    assert p["orphan_pages"] == sorted(p["orphan_pages"])
    assert p["skips"]["skip:mailto"] >= 11


def test_live_main_exit_zero():
    assert G.main(["--quiet"]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
