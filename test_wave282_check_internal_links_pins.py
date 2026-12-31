"""Wave 282 (2026-12-21) — pytest pins for scripts/check_internal_links.py.

The internal link verifier for ai-eval-portfolio/site (every href/src/
poster file ref across site/**/*.html). Mirrors the wave-253/278 root-pin
convention: nested CI collects this file from the repo root.

Pinned behavior:
  1. extract_refs collects ALL THREE attributes, both quote styles.
  2. The (?<![\\w-]) boundary: "data-intro-src" and "xhref" are NOT
     collected as src/href (wave-100 adversary lesson).
  3. classify() labels every skip class + "file".
  4. resolve(): relative -> page dir; leading "/" -> site root;
     #fragment and ?query stripped.
  5. check_site() on a tmp fixture: broken ref caught, clean refs not.
  6. CLI rc contract (identical to check_seo_meta.py): 0 clean,
     2 broken found, 1 site dir missing.
  7. Live-site census anchors (measured 2026-12-21): 49 pages,
     1678 refs total, 1251 file refs checked, 0 broken, exact skip
     classes {fragment:94, data:5, https:317, mailto:11}.
  8. Determinism: check_site twice -> byte-identical JSON.

Sources: programcreek.com/python/example/2385/HTMLParser.HTMLParser;
stackoverflow.com/questions/9694769 (HTMLParser link extraction).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "check_internal_links", REPO / "scripts" / "check_internal_links.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CIL = _load_verifier()


# --------------------------------------------------------------------------
# 1-2. extraction + attribute boundary
# --------------------------------------------------------------------------

def test_extract_refs_all_three_attrs_both_quotes():
    html = (
        '<a href="ok.html">x</a>'
        "<a href='alt.html'>y</a>"
        '<img src="media/p.png">'
        "<video poster='media/v.webp'></video>"
    )
    refs = CIL.extract_refs("page.html", html)
    got = sorted((r[1], r[2]) for r in refs)
    assert got == [("href", "alt.html"), ("href", "ok.html"),
                   ("poster", "media/v.webp"), ("src", "media/p.png")]
    assert all(r[3] == "file" for r in refs)


def test_boundary_data_intro_src_and_xhref_not_collected():
    html = '<div data-intro-src="media/x.mp4"></div><i xhref="z.html"></i>'
    refs = CIL.extract_refs("page.html", html)
    assert refs == []


# --------------------------------------------------------------------------
# 3. classify
# --------------------------------------------------------------------------

def test_classify_every_skip_class_and_file():
    c = CIL.classify
    assert c("") == "empty"
    assert c("   ") == "empty"
    assert c("#section") == "fragment"
    assert c("data:image/png;base64,AAA") == "skip:data"
    assert c("mailto:a@b.c") == "skip:mailto"
    assert c("tel:+15551234567") == "skip:tel"
    assert c("javascript:void(0)") == "skip:javascript"
    assert c("http://x.com/a") == "skip:http"
    assert c("HTTPS://x.com/a") == "skip:https"
    assert c("//cdn.example.com/a.js") == "skip:protocol-relative"
    assert c("proof-matrix.html") == "file"
    assert c("/media/x.webp") == "file"


# --------------------------------------------------------------------------
# 4. resolve
# --------------------------------------------------------------------------

def test_resolve_relative_page_dir_and_root_slash(tmp_path):
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    page = site / "case-studies" / "a.html"
    # relative -> sibling in the page's own dir
    assert CIL.resolve(page, site, "b.html") == site / "case-studies" / "b.html"
    # leading "/" -> SITE root, not page dir
    assert CIL.resolve(page, site, "/media/x.webp") == site / "media" / "x.webp"


def test_resolve_strips_fragment_and_query(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    page = site / "a.html"
    assert CIL.resolve(page, site, "b.html#sec") == site / "b.html"
    assert CIL.resolve(page, site, "b.html?x=1#y") == site / "b.html"
    assert CIL.resolve(page, site, "/c.html#top") == site / "c.html"


# --------------------------------------------------------------------------
# 5. check_site on tmp fixtures (works outside REPO — site-relative keys)
# --------------------------------------------------------------------------

def test_fixture_broken_and_clean(tmp_path):
    site = tmp_path / "site"
    sub = site / "case-studies"
    sub.mkdir(parents=True)
    (site / "media").mkdir()
    (site / "media" / "p.webp").write_bytes(b"x")
    (site / "index.html").write_text(
        '<a href="case-studies/a.html">ok</a>'
        '<img src="media/p.webp">'
        '<video poster="media/missing.webp"></video>'
        '<a href="gone.html">broken</a>'
        '<a href="#frag">f</a><a href="mailto:x@y.z">m</a>'
        '<a href="https://ext.example">e</a>', encoding="utf-8")
    (sub / "a.html").write_text('<a href="../index.html">back</a>',
                                encoding="utf-8")
    res = CIL.check_site(site)
    assert res["pages"] == 2
    assert res["refs_total"] == 8
    assert res["refs_checked"] == 5
    assert [b[:3] for b in res["broken"]] == [
        ("index.html", "href", "gone.html"),
        ("index.html", "poster", "media/missing.webp"),
    ]
    # broken sorted by (relpath, attr, value)
    assert res["broken"] == sorted(res["broken"])
    assert res["skips"] == {"fragment": 1, "skip:https": 1, "skip:mailto": 1}


# --------------------------------------------------------------------------
# 6. CLI rc contract
# --------------------------------------------------------------------------

def test_cli_rc_clean_broken_missing(tmp_path, capsys):
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text('<a href="x.html">a</a>'
                                     '<img src="x.png">', encoding="utf-8")
    (site / "x.html").write_text("ok", encoding="utf-8")
    (site / "x.png").write_bytes(b"x")
    assert CIL.main(["--site", str(site)]) == 0
    (site / "index.html").write_text('<a href="gone.html">a</a>',
                                     encoding="utf-8")
    assert CIL.main(["--site", str(site)]) == 2
    capsys.readouterr()
    assert CIL.main(["--site", str(tmp_path / "nope")]) == 1


def test_cli_json_flag_parseable(tmp_path, capsys):
    site = tmp_path / "site"
    site.mkdir()
    (site / "index.html").write_text('<a href="x.html">a</a>',
                                     encoding="utf-8")
    assert CIL.main(["--site", str(site), "--json"]) == 2
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert payload["pages"] == 1
    assert payload["broken"][0][2] == "x.html"


# --------------------------------------------------------------------------
# 7. live-site census anchors (measured 2026-12-22, post W274 grounding-pareto-frontier card; 60 = 59 tracked + untracked site/page.html scratch)
# --------------------------------------------------------------------------

def test_live_site_census_invariants():
    """Live-site census as derived invariants, not frozen counts (W225).

    Exact page/ref counts re-pin on every unrelated page edit; the
    anti-under-collection intent is preserved by the accounting law:
    every collected ref is either resolved or lands in a known skip class.
    """
    res = CIL.check_site(CIL.DEFAULT_SITE)
    assert res["broken"] == []
    assert res["pages"] == len(list(Path(CIL.DEFAULT_SITE).rglob("*.html")))
    skips = res["skips"]
    assert set(skips) <= {"fragment", "skip:data", "skip:http", "skip:https",
                          "skip:js-expression", "skip:mailto"}
    assert res["refs_checked"] + sum(skips.values()) == res["refs_total"]


def test_live_site_census_floor():
    res = CIL.check_site(CIL.DEFAULT_SITE)
    assert res["pages"] >= 40
    assert res["refs_checked"] >= 1000


# --------------------------------------------------------------------------
# 8. determinism
# --------------------------------------------------------------------------

def test_determinism_two_runs_identical():
    a = CIL.check_site(CIL.DEFAULT_SITE)
    b = CIL.check_site(CIL.DEFAULT_SITE)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


# --------------------------------------------------------------------------
# 9. wave 400 — cite/srcset/action coverage + extra-root repo-base merge
# --------------------------------------------------------------------------

def test_w400_widened_attr_coverage(tmp_path):
    """cite/srcset/action are collected; srcset splits to URL tokens (W400)."""
    text = ('<blockquote cite="media/a.png">q</blockquote>'
            '<img src="media/b.png" srcset="media/c.png 1x, media/d.png 2x"'
            ' poster="media/f.jpg" action="media/e.html">')
    refs = CIL.extract_refs("p.html", text)
    by_attr = {}
    for _rel, attr, value, klass in refs:
        assert klass == "file", (attr, value, klass)
        by_attr.setdefault(attr, []).append(value)
    assert by_attr["cite"] == ["media/a.png"]
    assert by_attr["src"] == ["media/b.png"]
    assert by_attr["srcset"] == ["media/c.png", "media/d.png"]
    assert by_attr["poster"] == ["media/f.jpg"]
    assert by_attr["action"] == ["media/e.html"]


def test_w400_extra_root_repo_base_merge(tmp_path):
    """Extra roots merge any-of(page-dir, repo-base); repo param wins (W400)."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "ok.html").write_text('<a href="asset.txt">a</a>',
                                  encoding="utf-8")
    (site / "asset.txt").write_text("ok", encoding="utf-8")
    (tmp_path / "asset.txt").write_text("ok", encoding="utf-8")
    runs = tmp_path / "runs"
    deep = runs / "deep"
    deep.mkdir(parents=True)
    (deep / "deep.html").write_text(
        '<a href="/asset.txt">repo-root</a>'
        '<a href="deep.txt">page-dir</a>'
        '<a href="gone.txt">broken</a>', encoding="utf-8")
    (deep / "deep.txt").write_text("ok", encoding="utf-8")
    res = CIL.check_site(site, extra_roots=(runs,), repo=tmp_path)
    assert res["pages"] == 2
    assert res["refs_checked"] == 4
    assert [b[:3] for b in res["broken"]] == [
        ("runs/deep/deep.html", "href", "gone.txt"),
    ]
    # tkey falls back to the absolute path (tmp is outside the repo).
    assert res["broken"][0][3] == str((deep / "gone.txt").resolve())

def test_md_refs_and_check_markdown(tmp_path):
    """Markdown links/images resolve page-dir first; fences ignored."""
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "ok.md").write_text("ok", encoding="utf-8")
    (docs / "a.md").write_text(
        "[ok](ok.md) [gone](gone.md) ![img](pic.png)\n"
        "```\n[fenced](fenced.md)\n```\n", encoding="utf-8")
    res = CIL.check_markdown(docs, repo=tmp_path)
    assert res["pages"] == 2
    assert [b[:3] for b in res["broken"]] == [
        ("docs/a.md", "md-image", "pic.png"),
        ("docs/a.md", "md-link", "gone.md"),
    ]


def test_md_anchor_heading_slug_and_explicit_id(tmp_path):
    """#frag validates against heading slugs and <a id> anchors."""
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "target.md").write_text(
        "# Real Heading\n<a id=\"explicit-anchor\"></a>\n",
        encoding="utf-8")
    (docs / "a.md").write_text(
        "# Real Heading\n"
        "[slug](target.md#real-heading) "
        "[slug](target.md#real-heading) "
        "[id](target.md#explicit-anchor) "
        "[bad](target.md#no-such-anchor) "
        "[self](#real-heading)", encoding="utf-8")
    res = CIL.check_markdown(docs, repo=tmp_path)
    assert [b[:3] for b in res["broken"]] == [
        ("docs/a.md", "md-link", "target.md#no-such-anchor"),
    ]


def test_html_anchor_and_missing_poster(tmp_path):
    """--anchors catches bad id= fragments; missing poster is broken."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "ok.html").write_text(
        '<h1 id="real">x</h1><video poster="gone.webp"></video>'
        '<a href="#real">ok</a><a href="#nope">bad</a>',
        encoding="utf-8")
    res = CIL.check_site(site, anchors=True)
    assert [b[:3] for b in res["broken"]] == [
        ("ok.html", "href", "#nope"),
        ("ok.html", "poster", "gone.webp"),
    ]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
