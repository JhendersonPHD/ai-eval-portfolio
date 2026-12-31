#!/usr/bin/env python3
"""test_heading_outline.py — 18 behavior pins for tools/heading_outline.py (ft5 W348).

Pure-behavior tests: importlib unique-spec, tmp_path fixtures only,
NO dogfood paths (synthetic HTML in -> Markdown outline + findings out).

Law groups (cited 2026-12-22 via search_hub):
  O1 first-heading   the first heading of a page MUST be an <h1>
                     (webaim.org/techniques/headings "use the h1 for the page
                     title"; accessibility.arizona.edu/web-apps/heading-structure).
  O2 level-skip      a heading level MUST be <= previous + 1 (h1 -> h3 skips);
                     DESCENT is always legal (atomica11y.com heading checklist;
                     octopusmarketing.agency H1/H2/H3 hierarchy guide).
  O3 anchor-unique   the Markdown section anchor — explicit ``id`` attribute
                     verbatim, else the GitHub-style slug of the heading text —
                     MUST be collision-free on the page (carets.app
                     articles/build-table-of-contents-markdown-anchor-links;
                     GitHub autolinked-header slug law).
Exit-code law: 0 clean / 1 findings / 2 usage or IO error. NO CLOCK:
render_md + --json are byte-deterministic.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "heading_outline.py"


def _load():
    spec = importlib.util.spec_from_file_location("heading_outline_w348", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["heading_outline_w348"] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load()
SCHEMA = "l3-portfolio/heading-outline/v1"

CLEAN = """<html><body>
<h1>Title</h1>
<h2>Section</h2>
<h3>Sub</h3>
<h2>Section Two</h2>
</body></html>
"""


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def _audit(tmp_path, name, text):
    return MOD.audit_paths([_write(tmp_path, name, text)])["files"][0]


def _kinds(file_report):
    return [(f["line"], f["law"], f["kind"]) for f in file_report["findings"]]


# --- O1 first-heading law ---------------------------------------------------


def test_clean_page_no_findings_and_exact_outline(tmp_path):
    f = _audit(tmp_path, "clean.html", CLEAN)
    assert f["findings"] == []
    assert f["stats"]["headings_total"] == 4
    assert f["outline"] == [
        "- [Title](#title)",
        "  - [Section](#section)",
        "    - [Sub](#sub)",
        "  - [Section Two](#section-two)",
    ]


def test_first_heading_must_be_h1(tmp_path):
    f = _audit(tmp_path, "o1.html", "<h2>Lead</h2>\n<h3>Nested</h3>\n")
    assert _kinds(f) == [(1, "O1", "first_heading_not_h1")]
    assert f["stats"]["first_heading_not_h1"] == 1


# --- O2 level-skip law ------------------------------------------------------


def test_level_skip_flagged_with_prev_level(tmp_path):
    f = _audit(tmp_path, "skip.html", "<h1>T</h1>\n<h3>S</h3>\n")
    assert _kinds(f) == [(2, "O2", "level_skip")]
    assert "h1 -> h3" in f["findings"][0]["detail"]


def test_chained_skips_each_flagged(tmp_path):
    f = _audit(tmp_path, "chain.html", "<h1>T</h1>\n<h3>A</h3>\n<h5>B</h5>\n")
    assert _kinds(f) == [(2, "O2", "level_skip"), (3, "O2", "level_skip")]


def test_descent_never_flagged(tmp_path):
    f = _audit(tmp_path, "desc.html",
               "<h1>T</h1>\n<h2>A</h2>\n<h3>B</h3>\n<h1>C</h1>\n<h2>D</h2>\n")
    assert _kinds(f) == []


# --- O3 anchor-uniqueness law -----------------------------------------------


def test_duplicate_slug_collides(tmp_path):
    f = _audit(tmp_path, "dup.html",
               "<h1>T</h1>\n<h2>Overview</h2>\n<h2>Overview</h2>\n")
    assert _kinds(f) == [(3, "O3", "anchor_collision")]
    assert "overview" in f["findings"][0]["detail"]


def test_explicit_id_is_the_anchor_verbatim(tmp_path):
    f = _audit(tmp_path, "id.html",
               '<h1>T</h1>\n<h2 id="Custom-Id">Title</h2>\n')
    assert f["findings"] == []
    assert f["outline"][1] == "  - [Title](#Custom-Id)"


def test_id_and_slug_do_not_false_collide(tmp_path):
    f = _audit(tmp_path, "mix.html",
               '<h1>T</h1>\n<h2 id="x">Ex</h2>\n<h2>Why</h2>\n')
    assert _kinds(f) == []


def test_duplicate_explicit_id_collides(tmp_path):
    f = _audit(tmp_path, "dupid.html",
               '<h1>T</h1>\n<h2 id="dup">A</h2>\n<h2 id="dup">B</h2>\n')
    assert _kinds(f) == [(3, "O3", "anchor_collision")]


def test_empty_heading_anchor_collides(tmp_path):
    f = _audit(tmp_path, "empty.html", "<h1>T</h1>\n<h2></h2>\n<h2></h2>\n")
    assert _kinds(f) == [(3, "O3", "anchor_collision")]


# --- slug law ----------------------------------------------------------------


def test_slugify_github_law():
    assert MOD.slugify("Hello, World!") == "hello-world"
    assert MOD.slugify("  Spaced   Out  ") == "spaced-out"
    assert MOD.slugify("under_score & hyphen-all") == "under_score-hyphen-all"
    assert MOD.slugify("Ünïcode Héading") == "ünïcode-héading"


# --- parsing laws ------------------------------------------------------------


def test_commented_heading_ignored(tmp_path):
    f = _audit(tmp_path, "comment.html",
               "<h1>T</h1>\n<!-- <h2>gone</h2> -->\n<h2>Real</h2>\n")
    assert f["stats"]["headings_total"] == 2
    assert _kinds(f) == []


def test_uppercase_tag_audited(tmp_path):
    f = _audit(tmp_path, "upper.html", "<H1>T</H1>\n<H3>S</H3>\n")
    assert _kinds(f) == [(2, "O2", "level_skip")]


def test_extract_headings_structure(tmp_path):
    hs = MOD.extract_headings('<h2 id="t">T</h2>\n<h3>S</h3>\n')
    assert hs == [{"line": 1, "level": 2, "text": "T", "id": "t"},
                  {"line": 2, "level": 3, "text": "S", "id": ""}]


# --- aggregation, CLI, determinism ------------------------------------------


def test_findings_sorted_across_files(tmp_path):
    a = _write(tmp_path, "a.html", "<h1>T</h1>\n<h3>A</h3>\n<h3>B</h3>\n")
    b = _write(tmp_path, "b.html", "<h2>Z</h2>\n<h1>Y</h1>\n<h3>X</h3>\n")
    res = MOD.audit_paths([b, a])          # reversed input order
    got = [(Path(f["file"]).name, f["line"], f["law"]) for f in res["findings"]]
    assert got == [("a.html", 2, "O2"), ("b.html", 1, "O1"), ("b.html", 3, "O2")]


def test_totals_and_by_law(tmp_path):
    text = "<h2>Lead</h2>\n<h4>Skip</h4>\n<h2>Lead</h2>\n"
    # line1 O1 (h2 first), line2 O2 (2->4 skip), line3 O3 (anchor "lead" repeats)
    res = MOD.audit_paths([_write(tmp_path, "t.html", text)])
    assert res["schema"] == SCHEMA
    assert res["files_scanned"] == 1
    assert res["headings_total"] == 3
    assert res["by_law"] == {"O1": 1, "O2": 1, "O3": 1}


def test_exit_codes_and_json_output(tmp_path, capsys):
    clean = _write(tmp_path, "clean.html", CLEAN)
    dirty = _write(tmp_path, "dirty.html", "<h1>T</h1>\n<h3>S</h3>\n")
    assert MOD.main([clean, "--quiet"]) == 0
    assert MOD.main([dirty, "--quiet"]) == 1
    assert MOD.main([str(tmp_path / "missing.html"), "--quiet"]) == 2
    assert MOD.main(["--json", clean]) == 0
    out = capsys.readouterr().out
    assert json.loads(out)["schema"] == SCHEMA


def test_render_md_deterministic(tmp_path):
    p = _write(tmp_path, "d.html", "<h1>T</h1>\n<h3>S</h3>\n")
    res = MOD.audit_paths([p])
    md1 = MOD.render_md(res)
    assert md1 == MOD.render_md(res)          # NO CLOCK
    assert "schema: %s" % SCHEMA in md1
    assert "- [T](#t)" in md1
    assert "level_skip" in md1


def test_read_error_is_fail_closed(tmp_path):
    p = _write(tmp_path, "ok.html", CLEAN)
    res = MOD.audit_paths([p, str(tmp_path / "nope.html")])
    assert res["files_scanned"] == 1
    assert len(res["read_errors"]) == 1