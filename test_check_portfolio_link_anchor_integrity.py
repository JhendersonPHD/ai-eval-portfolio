#!/usr/bin/env python3
"""Feature pins for tools/check_portfolio_link_anchor_integrity.py.

Every pin asserts an observable property of the checker: a resolution law, a
violation kind, a skip class, or the CLI contract. Fixtures are tiny
``tmp_path`` trees — no repo copies, no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
import socket
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent / "tools" / "check_portfolio_link_anchor_integrity.py"
_spec = importlib.util.spec_from_file_location("clai", TOOL)
assert _spec is not None and _spec.loader is not None
clai = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(clai)


def build(root: Path, pages: dict) -> Path:
    """Write ``{root-relative path: html}`` under ``root`` and return root."""
    for rel, html in pages.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
    return root


def kinds(payload) -> set:
    return {v["kind"] for v in payload["violations"]}


def only(payload, kind):
    hits = [v for v in payload["violations"] if v["kind"] == kind]
    assert hits, "expected a %s violation, got %s" % (kind, kinds(payload))
    return hits


# --------------------------------------------------------------- srcset law
def test_parse_srcset_keeps_order_and_drops_descriptors():
    assert clai.parse_srcset("a.png 1x, b.png 2x, c.png 400w") == ["a.png", "b.png", "c.png"]


def test_parse_srcset_does_not_split_on_a_comma_inside_a_data_uri():
    got = clai.parse_srcset("data:image/svg+xml,%3Csvg%3E 1x, real.png 2x")
    assert got == ["data:__opaque__", "real.png"]


def test_parse_srcset_empty_is_empty_list():
    assert clai.parse_srcset("") == []
    assert clai.parse_srcset("   ") == []


# ------------------------------------------------------- class coverage law
@pytest.mark.parametrize("tag,attr,kind", [
    ("video", "poster", "video@poster"),
    ("video", "src", "video@src"),
    ("source", "src", "source@src"),
    ("track", "src", "track@src"),
    ("audio", "src", "audio@src"),
    ("object", "data", "object@data"),
    ("form", "action", "form@action"),
    ("button", "formaction", "button@formaction"),
    ("iframe", "src", "iframe@src"),
    ("img", "src", "img@src"),
    ("script", "src", "script@src"),
    ("a", "href", "a@href"),
])
def test_every_single_ref_attribute_is_collected(tmp_path, tag, attr, kind):
    root = build(tmp_path, {"p.html": '<%s %s="x.png">' % (tag, attr)})
    payload = clai.scan(root)
    assert kind in payload["refs"]["by_class"], payload["refs"]["by_class"]
    assert kinds(payload) == {"missing_file"}


def test_srcset_candidates_are_each_resolved(tmp_path):
    root = build(tmp_path, {"p.html": '<img srcset="ok.png 1x, gone.png 2x" src="ok.png">',
                            "ok.png": ""})
    hits = only(clai.scan(root), "missing_file")
    assert [h["ref"] for h in hits] == ["gone.png"]
    assert hits[0]["class"] == "img@srcset"


def test_imagesrcset_on_link_is_collected(tmp_path):
    root = build(tmp_path, {"p.html": '<link rel="preload" imagesrcset="gone.png 1x">'})
    hits = only(clai.scan(root), "missing_file")
    assert hits[0]["class"] == "link@imagesrcset"


# ------------------------------------------------------------ resolution law
def test_clean_corpus_has_no_violations(tmp_path):
    root = build(tmp_path, {
        "index.html": '<a href="sub/a.html#top">a</a><a href="#here">h</a>'
                      '<div id="here"></div>',
        "sub/a.html": '<h2 id="top">t</h2><video poster="../p.png" src="../v.mp4"></video>'
                      '<img srcset="../p.png 1x">',
        "p.png": "", "v.mp4": "",
    })
    payload = clai.scan(root)
    assert payload["violations"] == []
    assert payload["refs"]["skipped_external"] == 0


def test_relative_ref_resolves_against_the_pages_own_directory(tmp_path):
    root = build(tmp_path, {
        "index.html": '<a href="sub/a.html">a</a>',
        "sub/a.html": '<img src="local.png">',
        "sub/local.png": "",
    })
    assert clai.scan(root)["violations"] == []


def test_root_relative_ref_resolves_against_the_root(tmp_path):
    root = build(tmp_path, {"sub/a.html": '<img src="/p.png">', "p.png": ""})
    assert clai.scan(root)["violations"] == []


def test_root_relative_ref_missing_is_a_violation(tmp_path):
    root = build(tmp_path, {"sub/a.html": '<img src="/nope.png">'})
    assert kinds(clai.scan(root)) == {"missing_file"}


def test_ref_climbing_above_the_root_is_escapes_root(tmp_path):
    root = build(tmp_path, {"a.html": '<img src="../outside.png">'})
    hits = only(clai.scan(root), "escapes_root")
    assert hits[0]["ref"] == "../outside.png"


def test_escapes_root_does_not_probe_the_filesystem(tmp_path):
    """A ref above the root is judged by string arithmetic alone.

    The escaping target EXISTS on disk. A filesystem probe would find it and
    report the page clean; only normalisation-without-stat yields escapes_root.
    """
    (tmp_path / "outside.png").write_text("", encoding="utf-8")
    root = build(tmp_path / "site", {"a.html": '<img src="../outside.png">'})
    hits = only(clai.scan(root), "escapes_root")
    assert hits[0]["ref"] == "../outside.png"


def test_trailing_slash_target_without_index_is_dir_no_index(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="d/">d</a>', "d/x.txt": ""})
    hits = only(clai.scan(root), "dir_no_index")
    assert "index.html" in hits[0]["detail"]


def test_trailing_slash_target_with_index_is_clean(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="d/">d</a>', "d/index.html": "<p>x</p>"})
    assert clai.scan(root)["violations"] == []


def test_trailing_slash_target_that_is_not_a_directory_is_missing_file(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="nope/">n</a>'})
    assert kinds(clai.scan(root)) == {"missing_file"}


def test_percent_escaped_path_is_decoded_before_matching(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="a%20b.png">x</a>', "a b.png": ""})
    assert clai.scan(root)["violations"] == []


def test_query_string_is_split_off_before_resolution(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="p.html?v=2">x</a>', "p.html": "<p>y</p>"})
    assert clai.scan(root)["violations"] == []


def test_matching_is_case_sensitive(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="P.png">x</a>', "p.png": ""})
    assert kinds(clai.scan(root)) == {"missing_file"}


def test_nested_pages_are_scanned_not_just_top_level(tmp_path):
    root = build(tmp_path, {"deep/nest/a.html": '<img src="gone.png">'})
    payload = clai.scan(root)
    assert payload["files"] == 1
    assert only(payload, "missing_file")[0]["file"] == "deep/nest/a.html"


# ------------------------------------------------------------- fragment law
def test_same_page_fragment_resolves_against_any_id_not_only_headings(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="#x">x</a><span id="x"></span>'})
    assert clai.scan(root)["violations"] == []


def test_same_page_fragment_resolves_against_legacy_a_name(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="#x">x</a><a name="x"></a>'})
    assert clai.scan(root)["violations"] == []


def test_unresolved_same_page_fragment_is_a_violation(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="#gone">x</a>'})
    assert kinds(clai.scan(root)) == {"fragment_unresolved"}


def test_cross_file_fragment_resolves_in_the_target_page(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="b.html#t">b</a>', "b.html": '<h2 id="t"></h2>'})
    assert clai.scan(root)["violations"] == []


def test_unresolved_cross_file_fragment_reports_the_target(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="b.html#t">b</a>', "b.html": "<p>x</p>"})
    hits = only(clai.scan(root), "fragment_unresolved")
    assert "b.html" in hits[0]["detail"]


def test_percent_escaped_fragment_is_decoded(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="#a%20b">x</a><div id="a b"></div>'})
    assert clai.scan(root)["violations"] == []


def test_bare_hash_is_skipped_not_a_violation(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="#">top</a>'})
    payload = clai.scan(root)
    assert payload["violations"] == []
    assert payload["refs"]["skipped_empty"] == 1


def test_fragment_on_a_missing_file_is_missing_file_not_fragment_unresolved(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="gone.html#t">x</a>'})
    assert kinds(clai.scan(root)) == {"missing_file"}


def test_fragment_on_a_non_html_target_is_skipped(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="d.svg#g">x</a>', "d.svg": "<svg/>"})
    payload = clai.scan(root)
    assert payload["violations"] == []
    assert payload["refs"]["skipped_non_html_fragment"] == 1


def test_fragment_on_an_svg_canvas_does_not_get_an_id_lookup(tmp_path):
    """Intra-SVG fragment grammars are not id lookups; the tool must not guess."""
    root = build(tmp_path, {"a.html": '<img src="d.svg#nope">', "d.svg": "<svg/>"})
    assert clai.scan(root)["violations"] == []


# ------------------------------------------------------------ CSS url() law
def test_css_fragment_url_in_a_presentation_attribute_resolves(tmp_path):
    root = build(tmp_path, {"a.html": '<svg><defs><marker id="m"/></defs>'
                                    '<line marker-end="url(#m)"/></svg>'})
    assert clai.scan(root)["violations"] == []


def test_dangling_css_fragment_url_is_a_violation(tmp_path):
    """The silent failure class: a missing marker/filter/clip renders nothing."""
    root = build(tmp_path, {"a.html": '<svg><line marker-end="url(#gone)"/></svg>'})
    hits = only(clai.scan(root), "css_fragment_unresolved")
    assert hits[0]["class"] == "line@css-url"


@pytest.mark.parametrize("attr", ["fill", "stroke", "filter", "clip-path", "mask",
                                  "marker-start", "marker-mid", "marker-end"])
def test_every_svg_url_attribute_is_audited(tmp_path, attr):
    root = build(tmp_path, {"a.html": '<svg><rect %s="url(#gone)"/></svg>' % attr})
    assert kinds(clai.scan(root)) == {"css_fragment_unresolved"}


def test_css_url_in_a_style_attribute_is_audited(tmp_path):
    root = build(tmp_path, {"a.html": '<div style="background:url(gone.png)"></div>'})
    hits = only(clai.scan(root), "missing_file")
    assert hits[0]["class"] == "div@css-url"


def test_css_url_in_a_style_block_is_audited(tmp_path):
    root = build(tmp_path, {"a.html": "<style>.a{background:url(gone.png)}</style>"})
    hits = only(clai.scan(root), "missing_file")
    assert hits[0]["class"] == "style-block@css-url"


def test_css_url_fragment_in_a_style_block_resolves_against_page_ids(tmp_path):
    root = build(tmp_path, {"a.html": "<style>.a{clip-path:url(#c)}</style>"
                                   '<clipPath id="c"/>'})
    assert clai.scan(root)["violations"] == []


def test_css_url_in_script_text_is_not_mistaken_for_a_stylesheet_ref(tmp_path):
    """A naive regex over raw page text reads window.location.href as url(...)."""
    root = build(tmp_path, {"a.html": "<script>if(0){url(window.location.href)}</script>"})
    payload = clai.scan(root)
    assert payload["violations"] == []
    assert not [c for c in payload["refs"]["by_class"] if c.endswith("@css-url")]


def test_css_url_in_a_script_attribute_is_not_collected(tmp_path):
    root = build(tmp_path, {"a.html": '<script src="x.js" data-x="url(gone.png)"></script>'})
    assert kinds(clai.scan(root)) == {"missing_file"}  # only script@src x.js


def test_empty_url_argument_is_skipped(tmp_path):
    root = build(tmp_path, {"a.html": '<div style="background:url()"></div>'})
    assert clai.scan(root)["violations"] == []


def test_css_url_external_is_counted_not_fetched(tmp_path):
    root = build(tmp_path, {"a.html": '<div style="background:url(https://x.test/a.png)"></div>'})
    payload = clai.scan(root)
    assert payload["violations"] == []
    assert payload["refs"]["skipped_external"] == 1


# ------------------------------------------------------------- skip classes
@pytest.mark.parametrize("ref", ["https://x.test/a", "http://x.test/a", "//x.test/a",
                                 "mailto:a@b.test", "tel:+15550100", "javascript:void(0)",
                                 "data:image/gif;base64,R0lGOD"])
def test_external_and_opaque_refs_are_skipped_and_counted(tmp_path, ref):
    root = build(tmp_path, {"a.html": '<a href="%s">x</a>' % ref})
    payload = clai.scan(root)
    assert payload["violations"] == []
    assert payload["refs"]["skipped_external"] == 1
    assert payload["refs"]["local"] == 0


def test_empty_ref_is_skipped(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="">x</a><img src="">'})
    payload = clai.scan(root)
    assert payload["violations"] == []
    assert payload["refs"]["skipped_empty"] == 2


def test_cite_attribute_is_metadata_and_never_resolved(tmp_path):
    root = build(tmp_path, {"a.html": '<blockquote cite="CS 03 — a title">x</blockquote>'})
    payload = clai.scan(root)
    assert payload["violations"] == []
    assert payload["refs"]["total"] == 0


# ------------------------------------------------------------ duplicate ids
def test_duplicate_id_reports_the_repeat_line_and_the_first_line(tmp_path):
    root = build(tmp_path, {"a.html": '<div id="d"></div>\n<p id="d"></p>'})
    hits = only(clai.scan(root), "duplicate_id")
    assert hits[0]["line"] == 2
    assert "line 1" in hits[0]["detail"]


def test_repeated_legacy_a_name_is_not_a_duplicate_id(tmp_path):
    root = build(tmp_path, {"a.html": '<a name="n"></a><a name="n"></a>'})
    assert clai.scan(root)["violations"] == []


# ------------------------------------------------------- include / exclude
def test_include_glob_limits_the_scan(tmp_path):
    root = build(tmp_path, {"a.html": '<img src="gone.png">', "b.html": '<img src="gone.png">'})
    payload = clai.scan(root, includes=["a.html"])
    assert payload["files"] == 1
    assert [v["file"] for v in payload["violations"]] == ["a.html"]


def test_exclude_glob_drops_pages(tmp_path):
    root = build(tmp_path, {"a.html": '<img src="gone.png">', "drafts/b.html": '<img src="gone.png">'})
    payload = clai.scan(root, excludes=["drafts/*"])
    assert [v["file"] for v in payload["violations"]] == ["a.html"]


# ------------------------------------------------------------ determinism
def test_violations_are_sorted_by_file_line_kind_class_ref(tmp_path):
    root = build(tmp_path, {"b.html": '<img src="z.png"><img src="a.png">',
                            "a.html": '<img src="m.png">'})
    got = [(v["file"], v["line"], v["kind"], v["class"], v["ref"])
           for v in clai.scan(root)["violations"]]
    assert got == sorted(got)


def test_two_scans_of_the_same_tree_are_byte_identical(tmp_path):
    root = build(tmp_path, {"a.html": '<img src="gone.png"><a href="#x">x</a>'})
    assert json.dumps(clai.scan(root), sort_keys=True) == \
        json.dumps(clai.scan(root), sort_keys=True)


def test_scan_writes_nothing(tmp_path):
    root = build(tmp_path, {"a.html": '<img src="gone.png">'})
    before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    clai.scan(root)
    assert sorted(p.relative_to(root).as_posix() for p in root.rglob("*")) == before


def test_scan_touches_no_socket(tmp_path, monkeypatch):
    """Zero-network law, enforced: any socket construction fails the pin."""
    def boom(*a, **k):
        raise AssertionError("network call attempted")
    monkeypatch.setattr(socket, "socket", boom)
    monkeypatch.setattr(socket, "create_connection", boom)
    monkeypatch.setattr(socket, "getaddrinfo", boom)
    root = build(tmp_path, {"a.html": '<a href="https://x.test/a">e</a>'
                                   '<img src="gone.png"><a href="#gone">f</a>'})
    clai.scan(root)


def test_module_imports_no_network_client():
    """Zero-network law by import graph, not by grepping source text.

    The module docstring names ``urllib.request`` to say it is NOT imported, so
    a text search would false-positive. Inspect the parsed AST instead.
    """
    import ast

    tree = ast.parse(TOOL.read_text(encoding="utf-8"))
    banned = {"socket", "requests", "http", "subprocess", "ftplib", "smtplib",
              "urllib.request", "urllib.error"}
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
    assert imported & banned == set(), imported & banned
    assert "urllib.parse" in imported, "urlsplit/unquote must come from urllib.parse"


def test_entity_escaped_attribute_value_is_unescaped_by_the_parser(tmp_path):
    root = build(tmp_path, {"a.html": '<a href="a.png?x=1&amp;y=2">x</a>', "a.png": ""})
    assert clai.scan(root)["violations"] == []


def test_uppercase_tag_and_attribute_parse_identically(tmp_path):
    root = build(tmp_path, {"A.HTML": '<A HREF="GONE.PNG">x</A>'})
    hits = only(clai.scan(root), "missing_file")
    assert hits[0]["class"] == "a@href"


# -------------------------------------------------------------- CLI contract
def test_cli_clean_corpus_exits_zero(tmp_path, capsys):
    root = build(tmp_path, {"a.html": '<a href="#x">x</a><div id="x"></div>'})
    assert clai.main(["--root", str(root)]) == 0
    assert "0 violation(s)" in capsys.readouterr().out


def test_cli_violations_exit_two_and_name_the_kind(tmp_path, capsys):
    root = build(tmp_path, {"a.html": '<img src="gone.png">'})
    assert clai.main(["--root", str(root)]) == 2
    out = capsys.readouterr().out
    assert "missing_file" in out and "img@src" in out


def test_cli_json_payload_carries_the_schema_and_counts(tmp_path, capsys):
    root = build(tmp_path, {"a.html": '<img src="gone.png">'})
    assert clai.main(["--root", str(root), "--json"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l3-portfolio/link-anchor-integrity/v1"
    assert payload["by_kind"] == {"missing_file": 1}
    assert payload["refs"]["by_class"] == {"img@src": 1}


def test_cli_missing_root_exits_one(tmp_path, capsys):
    assert clai.main(["--root", str(tmp_path / "nope")]) == 1
    assert "not a directory" in capsys.readouterr().err


def test_unreadable_page_is_reported_as_read_error(tmp_path, monkeypatch):
    root = build(tmp_path, {"a.html": "<p>x</p>"})

    def boom(self, *a, **k):
        raise PermissionError("denied")
    monkeypatch.setattr(Path, "read_text", boom)
    assert kinds(clai.scan(root)) == {"read_error"}


def test_module_reports_a_stable_schema_string():
    assert clai.SCHEMA == "l3-portfolio/link-anchor-integrity/v1"


def test_live_portfolio_media_and_css_classes_resolve(tmp_path):
    """The classes no sibling checker audited are clean in the real site.

    Guards the reason the tool exists: if a poster, track, source or CSS
    url() reference ever breaks, this pin is the one that notices.
    """
    site = Path(__file__).resolve().parent / "site"
    if not site.is_dir():
        pytest.skip("portfolio site/ not present")
    payload = clai.scan(site)
    broken = [v for v in payload["violations"]
              if v["kind"] in ("missing_file", "escapes_root",
                               "fragment_unresolved", "css_fragment_unresolved")]
    assert broken == [], "broken internal references: %s" % broken[:5]
    assert payload["refs"]["by_class"].get("video@poster", 0) > 0
    assert payload["refs"]["by_class"].get("source@src", 0) > 0
