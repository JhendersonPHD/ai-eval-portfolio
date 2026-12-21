#!/usr/bin/env python3
"""Behavior tests for tools/check_anchor_fragments.py (wave 305).

tmp_path fixture-driven tests of the broken-anchor contract: same-page
fragment resolution; cross-file fragments (relative, root-relative `/`,
`../` subdir); target_file_missing; percent-decoded fragments; ?query
stripping between path and fragment; skip classes (bare `#`, no-`#` hrefs,
scheme://, mailto:, tel:); duplicate-id law (line = 2nd+ occurrence);
`<a name>` legacy anchors count as targets while `name` on OTHER elements
does not; word-boundary id regexes (xhref=/data-id= never match); quote and
attribute-order agnosticism; 1-based line accuracy; deterministic
(file, line, kind) sort; --include/--exclude globs; hidden-dir skip;
read_error; rc law 0/2/1; --json payload shape. Importlib unique-spec
convention per test_check_meta_completeness.py; no sys.path binding.
NO live-census pin — the live corpus is verified via the CLI.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_anchor_fragments_wave305",
    HERE / "tools" / "check_anchor_fragments.py",
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

scan = mod.scan
main = mod.main
collect_targets = mod.collect_targets
collect_anchors = mod.collect_anchors

PAGE = """<!doctype html>
<html><head><title>Fixture</title></head><body>
<h1 id="top">Top</h1>
<p><a href="#mid">mid</a> and <a href="#missing">gone</a></p>
<h2 id="mid">Mid</h2>
<p><a href="#">top</a> <a href="other.html#sec">other</a>
<a href="https://example.com/x#frag">ext</a>
<a href="mailto:a@b.example#x">mail</a></p>
</body></html>
"""

OTHER = """<!doctype html>
<html><body>
<h2 id="sec">Section</h2>
<h2 id="other">Other</h2>
</body></html>
"""


def kinds(violations):
    return [v["kind"] for v in violations]


def _write(root: Path, name: str, text: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _kinds_by(violations, kind):
    return [x for x in violations if x["kind"] == kind]


# ------------------------------------------------------------- core law


def test_clean_page_resolves_all_fragments(tmp_path):
    _write(tmp_path, "a.html", PAGE.replace('<a href="#missing">gone</a>', ""))
    _write(tmp_path, "other.html", OTHER)
    p = scan(tmp_path)
    assert p["violations"] == []
    assert p["files"] == 2


def test_same_page_unresolved_fragment(tmp_path):
    _write(tmp_path, "a.html", PAGE.replace(
        '<a href="other.html#sec">other</a>', ""))
    p = scan(tmp_path)
    v = _kinds_by(p["violations"], "anchor_unresolved")
    assert len(v) == 1
    assert v[0]["detail"].startswith("fragment 'missing'")
    # the #missing anchor sits on line 4 of the fixture
    assert v[0]["line"] == 4


def test_cross_file_fragment_resolves(tmp_path):
    _write(tmp_path, "a.html", PAGE.replace('<a href="#missing">gone</a>', ""))
    _write(tmp_path, "other.html", OTHER)
    p = scan(tmp_path)
    assert _kinds_by(p["violations"], "anchor_unresolved") == []


def test_cross_file_fragment_unresolved_names_target(tmp_path):
    _write(tmp_path, "a.html", PAGE.replace('<a href="#missing">gone</a>', ""))
    _write(tmp_path, "other.html", OTHER.replace('id="sec"', 'id="different"'))
    p = scan(tmp_path)
    v = _kinds_by(p["violations"], "anchor_unresolved")
    assert len(v) == 1
    assert "(in other.html)" in v[0]["detail"]


def test_cross_file_missing_target_file(tmp_path):
    _write(tmp_path, "a.html", PAGE)
    p = scan(tmp_path)
    v = _kinds_by(p["violations"], "target_file_missing")
    assert len(v) == 1
    assert "other.html" in v[0]["detail"]


def test_root_relative_and_subdir_fragments(tmp_path):
    _write(tmp_path, "index.html",
           '<a href="/sub/page.html#deep">d</a>')
    _write(tmp_path, "sub/page.html", '<h3 id="deep">Deep</h3>')
    assert scan(tmp_path)["violations"] == []
    _write(tmp_path, "sub/idx.html", '<a href="../index.html#nope">n</a>')
    p = scan(tmp_path, includes=["sub/idx.html"])
    v = _kinds_by(p["violations"], "anchor_unresolved")
    assert len(v) == 1 and v[0]["file"] == "sub/idx.html"


def test_percent_encoded_fragment_decodes(tmp_path):
    _write(tmp_path, "a.html",
           '<a href="#two%20words">w</a><span id="two words">x</span>')
    p = scan(tmp_path)
    assert p["violations"] == []
    _write(tmp_path, "b.html",
           '<a href="#two%20words">w</a><span id="two">x</span>')
    p = scan(tmp_path, includes=["b.html"])
    assert kinds(p["violations"]) == ["anchor_unresolved"]


def test_query_between_path_and_fragment_stripped(tmp_path):
    _write(tmp_path, "a.html", '<a href="other.html?v=2#sec">q</a>')
    _write(tmp_path, "other.html", OTHER)
    assert scan(tmp_path)["violations"] == []


def test_skip_classes(tmp_path):
    # bare "#", hrefs without "#", scheme://, mailto:, tel:, data:
    _write(tmp_path, "a.html", PAGE)
    p = scan(tmp_path)
    # PAGE has exactly 3 non-skipped anchor hrefs: #mid, #missing,
    # other.html#sec  (mailto carries a scheme -> skipped)
    assert p["anchors"] == 3


# ---------------------------------------------------------- target laws

def test_legacy_a_name_counts_as_target():
    targets = collect_targets('<a href="#x">y</a><a name="x">anchor</a>')
    assert "x" in targets


def test_name_on_non_a_element_does_not_count():
    targets = collect_targets('<div name="z"></div><span id="keep">k</span>')
    assert targets == {"keep"}


def test_word_boundary_id_regex():
    targets = collect_targets('<x data-id="no" xhref="no" id="yes">t</x>')
    assert targets == {"yes"}


def test_quote_styles_and_attribute_order():
    targets = collect_targets(
        "<h1 ID='q1'>a</h1><h2 id=\"q2\">b</h2>"
        "<a href='#q1'>l</a>")
    assert targets == {"q1", "q2"}
    assert collect_anchors("<a\n  href='#q2'\n  class='c'>l</a>") == [(2, "#q2")]


def test_duplicate_id_law_line_of_second_definition(tmp_path):
    _write(tmp_path, "a.html",
           '<h1 id="dup">one</h1>\n<h2 id="dup">two</h2>\n')
    p = scan(tmp_path)
    v = _kinds_by(p["violations"], "duplicate_id")
    assert len(v) == 1
    assert v[0]["line"] == 2
    assert "first defined at line 1" in v[0]["detail"]


def test_duplicate_anchor_targets_resolve_fine(tmp_path):
    _write(tmp_path, "a.html",
           '<a href="#dup">l</a><h1 id="dup">one</h1><h2 id="dup">two</h2>')
    p = scan(tmp_path)
    assert kinds(p["violations"]) == ["duplicate_id"]


# ------------------------------------------------- determinism, scoping, CLI


def test_violations_sorted_by_file_line_kind(tmp_path):
    _write(tmp_path, "b.html", '<a href="#nope">n</a>')
    _write(tmp_path, "a.html", '<a href="#nope">n</a><a href="#nope2">m</a>')
    p = scan(tmp_path)
    files = [v["file"] for v in p["violations"]]
    assert files == sorted(files)
    assert kinds(p["violations"]) == ["anchor_unresolved"] * 3


def test_line_numbers_are_one_based(tmp_path):
    _write(tmp_path, "a.html", '<html>\n<body>\n<a href="#gone">g</a>\n')
    p = scan(tmp_path)
    assert p["violations"][0]["line"] == 3


def test_include_exclude_and_hidden_skip(tmp_path):
    _write(tmp_path, "a.html", '<a href="#x">x</a>')
    _write(tmp_path, "b.html", '<a href="#y">y</a>')
    _write(tmp_path, ".hidden/h.html", '<a href="#z">z</a>')
    assert scan(tmp_path)["files"] == 2
    assert scan(tmp_path, includes=["a.html"])["files"] == 1
    assert scan(tmp_path, excludes=["a.html"])["files"] == 1


def test_read_error_for_directory_named_html(tmp_path):
    _write(tmp_path, "a.html", '<a href="#x">x</a><span id="x"></span>')
    (tmp_path / "adir.html").mkdir()
    p = scan(tmp_path)
    err = _kinds_by(p["violations"], "read_error")
    assert len(err) == 1 and err[0]["file"] == "adir.html"


def test_rc_laws_and_json_payload(tmp_path, capsys):
    _write(tmp_path, "a.html", '<a href="#x">x</a>')
    assert main(["--root", str(tmp_path)]) == 2
    capsys.readouterr()
    assert main(["--root", str(tmp_path), "--json"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["files"] == 1 and payload["anchors"] == 1
    assert payload["by_kind"]["anchor_unresolved"] == 1
    for v in payload["violations"]:
        assert set(v) == {"file", "line", "kind", "detail"}
    _write(tmp_path, "b.html", '<a href="#x">x</a><span id="x"></span>')
    assert main(["--root", str(tmp_path / "nope")]) == 1
    capsys.readouterr()
