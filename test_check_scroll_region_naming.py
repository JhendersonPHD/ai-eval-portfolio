#!/usr/bin/env python3
"""test_check_scroll_region_naming.py — W317 pins for the naming audit.

5 stdlib pytest pins, tmp_path fixtures only, no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "tools", "check_scroll_region_naming.py")


def _load():
    spec = importlib.util.spec_from_file_location("csrn", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


csrn = _load()


def _audit(tmp_path, html, name="s.html"):
    p = tmp_path / name
    p.write_text(html, encoding="utf-8")
    return csrn.audit([str(p)])


def _findings(env):
    return sorted(x["law"] for x in env["findings"])


def test_css_grounding_and_r1(tmp_path):
    env = _audit(tmp_path, "\n".join([
        "<style>.w{overflow-x:auto}</style>",
        '<div class="w" tabindex="0"><table><tr><th>a</th></tr>'
        "<tr><td>1</td></tr></table></div>",
        '<div class="scrolly-hopeful"><table><tr><th>b</th></tr>'
        "<tr><td>2</td></tr></table></div>",
    ]))
    # class grounded in CSS text -> judged R1; a name-only guess is never a
    # wrapper (no scroll declaration in any CSS rule).
    assert _findings(env) == ["R1_unnamed_focusable_box"]
    assert env["findings"][0]["line"] == 2


def test_r2_region_unnamed_and_named_pass(tmp_path):
    env = _audit(tmp_path, "\n".join([
        '<div style="overflow-x:auto" role="region"><table><tr><th>a</th>'
        "</tr></table></div>",
        '<div style="overflow-x:auto" role="region" aria-label="Scores">'
        "<table><tr><th>b</th></tr></table></div>",
        '<div style="overflow-x:auto" role="region" aria-label="   ">'
        "<table><tr><th>c</th></tr></table></div>",
    ]))
    assert _findings(env) == ["R2_region_unnamed", "R2_region_unnamed"]
    assert [f["line"] for f in env["findings"]] == [1, 3]  # whitespace label fails


def test_r3_labelledby_resolution(tmp_path):
    good = _audit(tmp_path, "\n".join([
        '<p id="lbl">Releases table</p>',
        '<div style="overflow-x:auto" role="region" aria-labelledby="ghost '
        'lbl"><table><tr><th>a</th></tr></table></div>',
    ]))
    assert _findings(good) == []  # one resolving ref is enough
    dead = _audit(tmp_path, "\n".join([
        '<p id="empty">   </p>',
        '<div style="overflow-x:auto" tabindex="0" aria-labelledby="ghost '
        'empty"><table><tr><th>a</th></tr></table></div>',
    ]))
    assert _findings(dead) == ["R3_labelledby_unresolved"]


def test_caption_and_nearest_wrapper_and_script_text(tmp_path):
    env = _audit(tmp_path, "\n".join([
        '<div style="overflow-x:auto" tabindex="0">',
        "<script>var x = '<b style=\"overflow-x:auto\">';</script>",
        '<div style="overflow-x:auto" tabindex="0">',
        "<table><caption>Scores</caption><tr><th>a</th></tr></table>",
        "</div></div>",
    ]))
    # inner wrapper is NEAREST -> A1 advisory (caption saves the name);
    # outer wrapper sees no table -> no law; script text is never markup.
    assert _findings(env) == []
    a1 = [a for a in env["advisories"] if a["law"] == "A1_captioned_only"]
    assert [x["line"] for x in a1] == [3]
    census = [a for a in env["advisories"] if a["law"] == "A2_wrapper_census"]
    assert len(census) == 1  # only wrappers WITH tables are censused


def test_cli_exit_contract_and_example_census(tmp_path):
    p = tmp_path / "bad.html"
    p.write_text('<div style="overflow-x:auto" tabindex="0"><table>'
                 "<tr><th>a</th></tr></table></div>\n", encoding="utf-8")
    clean = tmp_path / "ok.html"
    clean.write_text('<div style="overflow-x:auto" role="region" '
                     'aria-label="Scores" tabindex="0"><table>'
                     "<tr><th>a</th></tr></table></div>\n", encoding="utf-8")
    assert csrn.main([str(clean), "--quiet"]) == 0
    assert csrn.main([str(p), "--quiet"]) == 2
    out = tmp_path / "r.md"
    assert csrn.main([str(p), "--json", "--out", str(out)]) == 2
    env = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert env["schema"] == csrn.SCHEMA and env["counts"]["findings"] == 1
    assert csrn.main([str(tmp_path / "nope.html")]) == 1
    assert csrn.main(["--root", str(tmp_path), "--quiet"]) == 2  # bad wins
    ex = os.path.join(HERE, "tools", "check_scroll_region_naming_example.html")
    env = csrn.audit([ex])
    assert _findings(env) == ["R1_unnamed_focusable_box",
                              "R2_region_unnamed", "R3_labelledby_unresolved"]
    assert [x["law"] for x in env["advisories"]
            if x["law"] == "A1_captioned_only"] == ["A1_captioned_only"]
