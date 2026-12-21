#!/usr/bin/env python3
"""test_check_css_usage.py — behavior pins for scripts/check_css_usage.py (w297).

Root-level convention per test_validate_eval_runs.py / w289 law; the checker is
loaded via importlib unique-spec (never sys.path). tmp_path fixtures only —
no live-census pin (anti-busywork gate). Laws pinned: inline-style census
(per-file counts + total), style_empty (dead attribute), orphan_class (used
in HTML, defined nowhere in the CSS corpus; first-occurrence file/line;
detail caps at 5 files + "+N more"), unused_class (defined in CSS, never used;
definition-site file/line), CSS extraction laws (comments/url()/strings blanked,
pseudo-class base defined, <style> blocks join the corpus with absolute HTML
line numbers, unlinked css still defines), hidden-dir skip, include/exclude +
payload echo, rc 0/2/1, --json payload keys, deterministic rescan, read_error,
importable API.
"""
from __future__ import annotations

import importlib.util
import json
import stat
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent
_SPEC_PATH = _ROOT / "scripts" / "check_css_usage.py"
_spec = importlib.util.spec_from_file_location("check_css_usage_w297", _SPEC_PATH)
_ccu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ccu)


def _make(tmp_path, html_name="site/a.html", html_text="", css_name=None,
          css_text=""):
    """Write one html (+ optional css) file; return the root."""
    root = tmp_path
    hp = root / html_name
    hp.parent.mkdir(parents=True, exist_ok=True)
    hp.write_text(html_text, encoding="utf-8")
    if css_name is not None:
        cp = root / css_name
        cp.parent.mkdir(parents=True, exist_ok=True)
        cp.write_text(css_text, encoding="utf-8")
    return root


# ---------------------------------------------------------------- extraction

def test_css_class_extraction_blanks_comments_urls_strings():
    text = ('/* .ghost { color: red } */\n'
            '@import url("other.css");\n'
            '.real:hover { content: ".leak"; }\n'
            '.5em-pad { margin: 0.5em; }\n')
    assert _ccu.extract_css_classes(text) == {"real"}
    assert "ghost" not in _ccu.extract_css_classes(text)
    assert "leak" not in _ccu.extract_css_classes(text)
    assert "css" not in _ccu.extract_css_classes(text)


def test_css_class_first_definition_line_is_absolute_after_padding():
    padded = "\n" * 4 + ".foo { a: b }\n.bar { c: d }\n"
    lines = _ccu.extract_css_classes_with_lines(padded)
    assert lines == {"foo": 5, "bar": 6}


# ------------------------------------------------------------------ clean rc0

def test_clean_file_counts_styles_and_defines_classes(tmp_path):
    root = _make(
        tmp_path,
        html_text=('<div class="card" style="color: red">x</div>\n'
                   '<p class="card" style="color: blue">y</p>\n'),
        css_name="site/style.css",
        css_text=".card { color: green; }\n",
    )
    payload = _ccu.scan(root)
    assert payload["violations"] == []
    assert payload["style_attributes"] == 2
    assert payload["style_by_file"] == {"site/a.html": 2}
    assert payload["html_files"] == 1 and payload["css_files"] == 1
    assert payload["used_classes"] == 1 and payload["defined_classes"] == 1
    assert payload["orphan_classes"] == [] and payload["unused_classes"] == []
    assert _ccu.main(["--root", str(root)]) == 0


def test_empty_html_file_is_zero_violations(tmp_path):
    root = _make(tmp_path, html_text="")
    payload = _ccu.scan(root)
    assert payload["violations"] == [] and payload["style_attributes"] == 0
    assert payload["html_files"] == 1
    assert payload["style_by_file"] == {"site/a.html": 0}


# --------------------------------------------------------------- style_empty

def test_style_empty_and_whitespace_only_are_dead_attributes(tmp_path):
    root = _make(
        tmp_path,
        html_text=('<div style="">a</div>\n<div style="   ">b</div>\n'
                   '<div style="color: red">c</div>\n'),
    )
    payload = _ccu.scan(root)
    assert payload["by_kind"] == {"style_empty": 2}
    assert [(v["file"], v["line"]) for v in payload["violations"]] == [
        ("site/a.html", 1), ("site/a.html", 2)]
    assert all("dead attribute" in v["detail"] for v in payload["violations"])
    assert payload["style_attributes"] == 3  # counted, but two are dead
    assert _ccu.main(["--root", str(root)]) == 2


def test_check_styles_unit_law():
    viols = _ccu.check_styles([(3, ""), (4, "  "), (5, "color: red")], "f.html")
    assert [v["line"] for v in viols] == [3, 4]
    assert all(v["kind"] == "style_empty" and v["file"] == "f.html"
               for v in viols)


# --------------------------------------------------------------- orphan_class

def test_orphan_class_names_first_occurrence_and_files(tmp_path):
    root = _make(
        tmp_path,
        html_text=('<div class="card">x</div>\n<div class="ghost">y</div>\n'),
        css_name="site/style.css",
        css_text=".card { color: green; }\n",
    )
    payload = _ccu.scan(root)
    assert payload["orphan_classes"] == ["ghost"]
    v = payload["violations"][0]
    assert v["kind"] == "orphan_class"
    assert v["file"] == "site/a.html" and v["line"] == 2
    assert 'class "ghost"' in v["detail"]
    assert "used in 1 file(s): site/a.html" in v["detail"]
    assert _ccu.main(["--root", str(root)]) == 2


def test_orphan_shared_across_files_caps_detail_at_five(tmp_path):
    texts = {f"site/f{i}.html": '<div class="solo">x</div>\n' for i in range(6)}
    root = tmp_path
    for name, text in texts.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    payload = _ccu.scan(root)
    v = [x for x in payload["violations"] if x["kind"] == "orphan_class"][0]
    assert "used in 6 file(s):" in v["detail"]
    assert v["detail"].count("site/f") == 5
    assert "+1 more" in v["detail"]


def test_class_shared_across_files_defined_once_is_not_orphan(tmp_path):
    for name in ("site/a.html", "site/b.html"):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('<div class="shared">x</div>\n', encoding="utf-8")
    cp = tmp_path / "site" / "style.css"
    cp.write_text(".shared { a: b }\n", encoding="utf-8")
    payload = _ccu.scan(tmp_path)
    assert payload["violations"] == []
    assert payload["used_classes"] == 1


# ---------------------------------------------------------------- unused_class

def test_unused_class_points_at_definition_site(tmp_path):
    root = _make(
        tmp_path,
        html_text='<div class="card">x</div>\n',
        css_name="site/style.css",
        css_text=".card { a: b; }\n.dead-rule { color: red; }\n",
    )
    payload = _ccu.scan(root)
    assert payload["unused_classes"] == ["dead-rule"]
    v = payload["violations"][0]
    assert v["kind"] == "unused_class"
    assert v["file"] == "site/style.css" and v["line"] == 2
    assert 'class "dead-rule"' in v["detail"]
    assert "dead-CSS candidate" in v["detail"]


def test_style_block_classes_join_corpus_with_absolute_lines(tmp_path):
    root = _make(
        tmp_path,
        html_text=('<div class="blk">x</div>\n'
                   "<style>\n"
                   ".blk { color: red; }\n"
                   ".idle { color: blue; }\n"
                   "</style>\n"),
    )
    payload = _ccu.scan(root)
    assert payload["orphan_classes"] == []          # .blk defined in-block
    kinds = payload["by_kind"]
    assert kinds.get("unused_class") == 1           # .idle defined, unused
    v = [x for x in payload["violations"] if x["kind"] == "unused_class"][0]
    assert v["file"] == "site/a.html" and v["line"] == 4  # absolute line law


def test_unlinked_css_file_still_defines_classes(tmp_path):
    root = _make(
        tmp_path,
        html_text='<div class="loose">x</div>\n',
        css_name="site/unlinked.css",   # no <link> to it anywhere
        css_text=".loose { a: b; }\n",
    )
    payload = _ccu.scan(root)
    assert payload["violations"] == []
    assert payload["defined_classes"] == 1


# ------------------------------------------------------------- target selection

def test_hidden_dirs_are_skipped(tmp_path):
    root = _make(tmp_path, html_text='<div class="x">a</div>\n')
    hidden = root / "site" / ".draft" / "h.html"
    hidden.parent.mkdir(parents=True, exist_ok=True)
    hidden.write_text('<div class="y">b</div>\n', encoding="utf-8")
    payload = _ccu.scan(root)
    assert payload["html_files"] == 1
    assert payload["style_by_file"] == {"site/a.html": 0}


def test_nested_site_dirs_are_scanned():
    # law: site/**/*.html — case-studies subdirectory included (subdir law)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        p = root / "site" / "case-studies" / "deep.html"
        p.parent.mkdir(parents=True)
        p.write_text('<div class="deep-orphan">x</div>\n', encoding="utf-8")
        payload = _ccu.scan(root)
        assert payload["html_files"] == 1
        assert payload["orphan_classes"] == ["deep-orphan"]


def test_include_exclude_filter_and_payload_echo(tmp_path):
    root = _make(tmp_path, html_name="site/only.html",
                 html_text='<div style="a: b">x</div>\n')
    p2 = root / "site" / "other.html"
    p2.parent.mkdir(parents=True, exist_ok=True)
    p2.write_text('<div style="c: d">y</div>\n', encoding="utf-8")
    payload = _ccu.scan(root, includes=["site/only*.html"])
    assert payload["html_files"] == 1
    assert payload["includes"] == ["site/only*.html"]
    assert payload["style_attributes"] == 1
    payload2 = _ccu.scan(root, excludes=["site/only*.html"])
    assert payload2["html_files"] == 1
    assert payload2["excludes"] == ["site/only*.html"]
    assert payload2["style_by_file"] == {"site/other.html": 1}


# ------------------------------------------------------------------- rc & json

def test_rc_laws_zero_two_one(tmp_path):
    clean = _make(tmp_path / "clean", html_text='<div class="c" style="a:b">x</div>\n',
                  css_name="site/style.css", css_text=".c { a: b; }\n")
    dirty = _make(tmp_path / "dirty", html_text='<div class="g">x</div>\n')
    assert _ccu.main(["--root", str(clean)]) == 0
    assert _ccu.main(["--root", str(dirty)]) == 2
    assert _ccu.main(["--root", str(tmp_path / "nope")]) == 1


def test_json_payload_keys_and_human_output(tmp_path, capsys):
    root = _make(
        tmp_path,
        html_text='<div class="card" style="color: red">x</div>\n<div class="g">y</div>\n',
        css_name="site/style.css",
        css_text=".card { a: b; }\n",
    )
    rc = _ccu.main(["--root", str(root), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 2
    assert set(payload) == {
        "root", "includes", "excludes", "html_files", "css_files",
        "style_attributes", "style_by_file", "used_classes", "defined_classes",
        "orphan_classes", "unused_classes", "violations", "by_kind"}
    human_rc = _ccu.main(["--root", str(root)])
    out = capsys.readouterr().out
    assert human_rc == 2
    assert "html files: 1" in out
    assert "style attributes: 1" in out
    assert "orphan_class candidates: 1" in out
    assert "[orphan_class] site/a.html:2" in out


def test_read_error_on_unreadable_html(tmp_path):
    root = _make(tmp_path, html_text='<div class="x">a</div>\n')
    (root / "site" / "a.html").chmod(0)
    try:
        payload = _ccu.scan(root)
        assert payload["by_kind"].get("read_error") == 1
        assert payload["violations"][0]["kind"] == "read_error"
        assert payload["violations"][0]["line"] == 1
    finally:
        (root / "site" / "a.html").chmod(stat.S_IRUSR | stat.S_IWUSR)


def test_deterministic_rescan(tmp_path):
    root = _make(
        tmp_path,
        html_text=('<div class="card" style="color:red">x</div>\n'
                   '<div class="ghost">y</div>\n<div class="ghost">z</div>\n'),
        css_name="site/style.css",
        css_text=".card { a: b; }\n.dead { c: d; }\n",
    )
    a = _ccu.scan(root)
    b = _ccu.scan(root)
    assert a == b
    kinds = [(v["file"], v["line"], v["kind"]) for v in a["violations"]]
    assert kinds == sorted(kinds)
    assert a["orphan_classes"] == ["ghost"]
    assert a["unused_classes"] == ["dead"]
