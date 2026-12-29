#!/usr/bin/env python3
"""Offline pytest pins for css_unused_selector_cli.py (W478).

Tiny tmp_path fixtures only: no network, no clock, no shared repo state.
Run: /usr/bin/python3 -m pytest --noconftest -q -p no:cacheprovider \
       scripts/test_css_unused_selector_cli.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from css_unused_selector_cli import (  # noqa: E402
    SCHEMA, css_classes_with_lines, css_imports, dynamic_fragment,
    js_evidence, main, render_md, scan,
)


def site(tmp_path, html=None, css=None, js=None):
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    for rel, text in {**(html or {}), **(css or {}), **(js or {})}.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def kinds(payload):
    return sorted((f["kind"], f["cls"]) for f in payload["findings"])


# --- CSS-side extraction -------------------------------------------------
def test_comments_urls_strings_do_not_leak_classes():
    text = ('/* .ghost */\n'
            '.real { background: url("img/.png"); content: ".fake"; }\n'
            '@import url("other.css");\n'
            '.5em { margin: .5em; }\n')
    assert sorted(css_classes_with_lines(text)) == ["real"]


def test_definition_lines_are_1_based_and_complete():
    text = ".a{}\n.b{}\n.a{}\n"
    assert css_classes_with_lines(text) == {"a": [1, 3], "b": [2]}


def test_css_imports_parsed_with_and_without_url():
    text = ('@import "a.css";\n'
            '@import url(\'b.css\');\n'
            '@import url( c.css );\n'
            '/* @import "ghost.css"; */\n')
    assert css_imports(text) == ["a.css", "b.css", "c.css"]


# --- JS evidence ---------------------------------------------------------
def test_js_literal_needs_classish_context():
    lit, frag = js_evidence('el.classList.add("live"); const s = "cold";')
    assert lit == {"live": 1}
    assert frag == {}


def test_js_context_variants_all_count():
    src = ('a.classList.remove("r"); b.classList.toggle("t");'
           'c.className = "n"; d.setAttribute("class", "sa");'
           'e.querySelector(".q"); f.getElementsByClassName("g");'
           'h.classList.contains("co");')
    lit, _ = js_evidence(src)
    assert sorted(lit) == ["co", "g", "n", "q", "r", "sa", "t"]


def test_js_template_hole_yields_fragments_not_literals():
    lit, frag = js_evidence('x.className = `chip-${kind}`;')
    assert lit == {}
    assert "chip-" in frag


def test_js_concat_suffix_yields_fragment():
    _, frag = js_evidence('el.classList.add("badge-" + tone);')
    assert "badge-" in frag


def test_js_fragments_reject_markup_and_units():
    _, frag = js_evidence('o.innerHTML = `<a href="/x">go</a>`;'
                          'el.className = `0 0 ${n}`;'
                          'el.classList.add(" × ");')
    assert frag == {}


def test_dynamic_fragment_matches_prefix_or_suffix_only():
    frags = {"chip-": 1, "bar": 2}
    assert dynamic_fragment("chip-on", frags) == "chip-"
    assert dynamic_fragment("gfa-bar", frags) == "bar"
    assert dynamic_fragment("chipmunk", frags) is None


# --- laws over a fixture -------------------------------------------------
def test_live_class_is_not_reported(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'
                                    '<div class="live"></div>'},
                css={"s.css": ".live{color:red}"})
    p = scan(root)
    assert p["findings"] == []
    assert main(["--site-root", str(root), "--quiet"]) == 0


def test_u1_dead_class_in_reachable_sheet_is_severe(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'},
                css={"s.css": ".dead{color:red}"})
    p = scan(root)
    assert kinds(p) == [("U1", "dead")]
    assert p["findings"][0]["severity"] == "SEVERE"
    assert p["dead_classes"] == 1
    assert main(["--site-root", str(root), "--quiet"]) == 1


def test_u2_js_only_class_is_advisory_and_not_dead(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'
                                    '<script>el.classList.add("js-only");</script>'},
                css={"s.css": ".js-only{color:red}"})
    p = scan(root)
    assert kinds(p) == [("U2", "js-only")]
    assert p["findings"][0]["severity"] == "ADVISORY"
    assert p["dead_classes"] == 0


def test_u3_dynamic_class_is_advisory(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'
                                    '<script>x.className = `chip-${k}`;</script>'},
                css={"s.css": ".chip-on{color:red}"})
    p = scan(root)
    assert kinds(p) == [("U3", "chip-on")]
    assert p["findings"][0]["severity"] == "ADVISORY"
    assert "chip-" in p["js_dynamic_fragments"]


def test_u4_class_used_by_page_that_never_links_its_sheet(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<div class="orphan-def"></div>',
                      "other.html": '<link rel="stylesheet" href="s.css">'},
                css={"s.css": ".orphan-def{color:red}"})
    p = scan(root)
    assert kinds(p) == [("U4", "orphan-def")]
    assert p["findings"][0]["severity"] == "SEVERE"
    assert p["unreachable_classes"] == 1


def test_u4_does_not_fire_when_import_chain_reaches_sheet(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="base.css">'
                                    '<div class="deep"></div>'},
                css={"base.css": '@import "theme.css";\n',
                     "theme.css": ".deep{color:red}"})
    p = scan(root)
    assert p["findings"] == []
    assert "theme.css" in p["reachable_stylesheets"]


def test_u5_orphan_stylesheet_reports_bytes_and_downgrades_its_classes(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="used.css">'
                                    '<div class="ok"></div>'},
                css={"used.css": ".ok{color:red}",
                     "ghost.css": ".ghost-a{color:red}.ghost-b{color:red}"})
    p = scan(root)
    assert p["orphan_stylesheets"] == ["ghost.css"]
    assert p["orphan_stylesheet_bytes"] == len(".ghost-a{color:red}"
                                               ".ghost-b{color:red}")
    u1 = [f for f in p["findings"] if f["kind"] == "U1"]
    assert [f["severity"] for f in u1] == ["ADVISORY", "ADVISORY"]
    assert [f["kind"] for f in p["findings"]] == ["U1", "U1", "U5"]


def test_inline_style_block_definition_is_reachable_and_live(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<style>.inline{color:red}</style>'
                                    '<div class="inline"></div>'})
    p = scan(root)
    assert p["findings"] == []
    assert p["classes_defined"] == 1


def test_dead_class_counted_once_per_stylesheet_not_per_line(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'},
                css={"s.css": ".d{color:red}\n.d{margin:0}\n"})
    p = scan(root)
    sheet = p["stylesheets"][0]
    assert (sheet["classes_defined"], sheet["dead_classes"]) == (1, 1)
    assert sheet["dead_ratio"] == 1.0
    assert len(p["findings"]) == 1


def test_missing_local_stylesheet_link_is_recorded_not_fatal(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="nope.css">'
                                    '<link rel="stylesheet" href="//cdn/x.css">'},
                css={"s.css": ".a{color:red}"})
    p = scan(root)
    assert p["missing_links"] == [{"file": "index.html", "line": 1,
                                   "href": "nope.css"}]


def test_class_used_in_html_and_js_counts_as_live(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'
                                    '<div class="both"></div>'
                                    '<script>el.classList.add("both");</script>'},
                css={"s.css": ".both{color:red}"})
    p = scan(root)
    assert p["findings"] == []


def test_external_js_file_evidence_is_scanned(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'},
                css={"s.css": ".from-js{color:red}"},
                js={"app.js": 'document.querySelector(".from-js");'})
    p = scan(root)
    assert kinds(p) == [("U2", "from-js")]


# --- report + rc laws ----------------------------------------------------
def test_render_md_is_deterministic_and_tabular(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'},
                css={"s.css": ".dead{color:red}"})
    p = scan(root)
    a, b = render_md(p), render_md(p)
    assert a == b
    assert SCHEMA in a
    assert "|U1|dead_class|1|" in a
    assert "dead ratio" in a


def test_json_payload_shape_and_stability(tmp_path, tmp_path_factory):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'},
                css={"s.css": ".dead{color:red}"})
    p = scan(root)
    assert p["schema"] == SCHEMA
    assert json.loads(json.dumps(p)) == p
    for key in ("classes_defined", "dead_classes", "js_only_classes",
                "dynamic_classes", "unreachable_classes", "by_kind",
                "stylesheets", "findings"):
        assert key in p


def test_scan_is_byte_deterministic_across_runs(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'
                                    '<div class="live"></div>'
                                    '<script>x.classList.add("js");</script>'},
                css={"s.css": ".live{}.dead{}.js{}"})
    assert json.dumps(scan(root), sort_keys=True) == \
        json.dumps(scan(root), sort_keys=True)


def test_advisory_only_is_rc0_until_advisory_as_error(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'
                                    '<script>el.classList.add("js-only");</script>'},
                css={"s.css": ".js-only{color:red}"})
    assert main(["--site-root", str(root), "--quiet"]) == 0
    assert main(["--site-root", str(root), "--quiet",
                 "--advisory-as-error"]) == 1


def test_main_writes_md_and_json_files(tmp_path):
    root = site(tmp_path,
                html={"index.html": '<link rel="stylesheet" href="s.css">'},
                css={"s.css": ".dead{color:red}"})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    rc = main(["--site-root", str(root), "--quiet", "--md", str(md),
               "--json", str(js)])
    assert rc == 1
    assert "dead_class" in md.read_text(encoding="utf-8")
    assert json.loads(js.read_text(encoding="utf-8"))["dead_classes"] == 1


def test_missing_root_is_rc2(tmp_path):
    assert main(["--site-root", str(tmp_path / "nope"), "--quiet"]) == 2


def test_root_without_css_is_rc2(tmp_path):
    root = site(tmp_path, html={"index.html": "<p>x</p>"})
    assert main(["--site-root", str(root), "--quiet"]) == 2


def test_unreadable_css_becomes_read_error_not_crash(tmp_path):
    root = site(tmp_path, html={"index.html": '<link rel="stylesheet" '
                                               'href="s.css">'})
    (root / "s.css").write_bytes(b".a{color:red}\n\xff\xfe")
    p = scan(root)
    assert p["read_errors"] and "s.css" in p["read_errors"][0]
    assert p["findings"] == []
