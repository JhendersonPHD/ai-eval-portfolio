#!/usr/bin/env python3
"""Wave 179 pins — tools/prompt_ablation_matrix.py (queue head w2540-1).

15 pins over the prompt-ablation matrix HTML report CLI: row/column/global
stat golden values + tie determinism, the full violation taxonomy
(bad_record / non_numeric_score / duplicate / missing_cell / empty_input /
bad_order_list) with deterministic sort, color ramp endpoints + flat-range
law + luminance text flip, HTML a11y laws (caption, th scope, aria-live,
tabindex/Enter), the zero-external-CDN law, dark-theme law, interactive JS
hooks (crosshair + sort toggle), escape law, JSON reporter schema, rc law
(0/2/1), bare-list input acceptance, --out write, and byte determinism.
"""
from __future__ import annotations

import importlib.util
import json
import pytest
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "prompt_ablation_matrix.py"

_spec = importlib.util.spec_from_file_location("prompt_ablation_matrix", TOOL)
pam = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pam)

EXAMPLE = REPO / "tools" / "prompt_ablation_matrix_example.json"

BASE_CELLS = [
    {"variant": "a", "category": "math", "score": 1.0},
    {"variant": "a", "category": "code", "score": 0.0},
    {"variant": "b", "category": "math", "score": 0.5},
    {"variant": "b", "category": "code", "score": 0.5},
]


def _mk(cells=None, **kw):
    payload = {"cells": cells if cells is not None else BASE_CELLS}
    payload.update(kw)
    return payload


def _render(cells=None, **kw):
    payload = _mk(cells, **kw)
    html_text, violations, stats, rc = pam.build_report(payload, "T")
    return html_text, violations, stats, rc


# ---------------------------------------------------------------- stats


def test_pin01_row_col_global_means_and_spread():
    _, violations, stats, rc = _render()
    assert violations == [] and rc == 0
    assert stats["row_means"]["a"] == pytest.approx(0.5)
    assert stats["row_means"]["b"] == pytest.approx(0.5)
    assert stats["col_means"]["math"] == pytest.approx(0.75)
    assert stats["col_means"]["code"] == pytest.approx(0.25)
    assert stats["global_mean"] == pytest.approx(0.5)
    # spread = max(row mean) - min(row mean) = 0.0 here
    assert stats["ablation_spread"] == pytest.approx(0.0)


def test_pin02_best_worst_cells_and_tie_determinism():
    _, _, stats, _ = _render()
    assert stats["best_cell"] == {"variant": "a", "category": "math",
                                  "score": 1.0}
    assert stats["worst_cell"] == {"variant": "a", "category": "code",
                                   "score": 0.0}
    # tie among b/math==b/code (0.5) does not affect best/worst; but with
    # a duplicated top score, FIRST appearance must win (max over list order)
    cells = [
        {"variant": "x", "category": "c1", "score": 0.9},
        {"variant": "y", "category": "c1", "score": 0.9},
        {"variant": "y", "category": "c2", "score": 0.1},
    ]
    _, _, s2, _ = _render(cells)
    assert s2["best_cell"]["variant"] == "x"  # first of the 0.9 tie
    assert s2["ablation_spread"] == pytest.approx(0.4)


# ---------------------------------------------------------------- violations


def test_pin03_violation_taxonomy_and_deterministic_sort():
    payload = {
        "variants": ["a", "b"],
        "categories": ["c1", "c2"],
        "cells": [
            {"variant": "a", "category": "c1", "score": 0.5},
            "not-an-object",                                     # bad_record
            {"variant": "a", "category": "c1", "score": 0.9},    # duplicate
            {"variant": "b", "category": "c1", "score": True},   # non_numeric (bool)
            {"variant": "a", "category": "c2", "score": "0.7"},  # non_numeric
        ],
    }
    html_text, violations, stats, rc = pam.build_report(payload, "T")
    assert rc == 2
    kinds = [v["kind"] for v in violations]
    assert kinds == sorted(kinds)  # deterministic sort
    assert "bad_record" in kinds
    assert kinds.count("duplicate") == 1
    assert kinds.count("non_numeric_score") == 2
    # b/c2 missing from an explicit order list
    assert any(v["kind"] == "missing_cell" and v["variant"] == "b"
               and v["category"] == "c2" for v in violations)
    # violations set rc=2 but do NOT suppress rendering when valid cells exist
    assert "<!DOCTYPE html>" in html_text
    assert stats["row_means"]["a"] == pytest.approx(0.5)  # first occurrence wins


def test_pin04_empty_input_and_bad_order_list():
    _, violations, _, rc = _render([])
    assert rc == 2 and violations[0]["kind"] == "empty_input"
    _, v2, _, rc2 = _render(variants="a")  # not a list of strings
    assert rc2 == 2
    assert any(v["kind"] == "bad_order_list" for v in v2)


def test_pin05_duplicate_keeps_first_score():
    cells = [
        {"variant": "a", "category": "c1", "score": 0.2},
        {"variant": "a", "category": "c1", "score": 0.8},
    ]
    _, _, stats, _ = _render(cells)
    assert stats["row_means"]["a"] == pytest.approx(0.2)  # first wins


# ---------------------------------------------------------------- color laws


def test_pin06_ramp_endpoints_and_flat_range():
    assert pam.heat_color(0.0) == "#0d1b2a"
    assert pam.heat_color(1.0) == "#4cc9f0"
    assert pam.heat_color(-1.0) == "#0d1b2a"  # clamped
    assert pam.heat_color(2.0) == "#4cc9f0"
    assert pam.normalize([0.5, 0.5, 0.5]) == [0.5, 0.5, 0.5]  # flat range law
    assert pam.normalize([0.0, 1.0]) == [0.0, 1.0]


def test_pin07_text_color_luminance_flip():
    assert pam.text_color_for(0.0) == pam.TEXT_LIGHT  # dark bg -> light text
    assert pam.text_color_for(1.0) == pam.TEXT_DARK   # bright cyan -> dark text


def test_pin08_html_carries_both_text_colors_and_all_values():
    html_text, violations, stats, rc = _render()
    assert rc == 0
    assert "color:#0b0e14" in html_text   # flipped dark text present
    assert "color:#e6edf3" in html_text   # light text present
    for val in ("1.00", "0.50", "0.00"):
        assert val in html_text


# ---------------------------------------------------------------- a11y + zero-external + dark theme


def test_pin09_a11y_laws_caption_scope_aria_live_tabindex():
    html_text, _, _, rc = _render()
    assert rc == 0
    assert '<table class="heat" role="grid">' in html_text
    assert "<caption>" in html_text
    assert 'scope="col"' in html_text
    assert 'scope="row"' in html_text
    assert 'aria-live="polite"' in html_text
    assert 'tabindex="0"' in html_text
    assert '<html lang="en">' in html_text
    assert 'meta name="color-scheme" content="dark"' in html_text


def test_pin10_zero_external_law_and_dark_theme():
    html_text, _, _, _ = _render()
    assert "http://" not in html_text
    assert "https://" not in html_text
    assert "<script src=" not in html_text
    assert "<link " not in html_text
    assert "background: #0b0e14" in html_text  # dark body theme


def test_pin11_interactive_js_hooks_and_escape_law():
    html_text, _, _, _ = _render()
    assert 'id="sortbtn"' in html_text
    assert 'aria-pressed="false"' in html_text
    assert "crosshair" in html_text
    assert 'data-r="a"' in html_text and 'data-c="math"' in html_text
    nasty = _mk([{"variant": "<b>x</b>", "category": "c&d", "score": 0.5}])
    bad_html = pam.build_report(nasty, "T")[0]
    assert "<b>x</b>" not in bad_html
    assert "&lt;b&gt;x&lt;/b&gt;" in bad_html
    assert "c&amp;d" in bad_html


# ---------------------------------------------------------------- CLI + schema + determinism


def test_pin12_rc_law_and_json_reporter():
    ok = REPO / "tools" / "prompt_ablation_matrix_example.json"
    assert pam.main([str(ok)]) == 0
    assert pam.main([str(ok), "--json"]) == 0
    assert pam.main([str(REPO / "tools" / "no_such_file.json")]) == 1
    bad = REPO / "tools" / "_pins_bad_example.json"
    bad.write_text(json.dumps({"cells": [{"variant": "a"}]}), encoding="utf-8")
    assert pam.main([str(bad)]) == 2
    bad.unlink()
    # JSON reporter shape
    payload = _mk()
    _, violations, stats, _ = pam.build_report(payload, "T")
    doc = json.loads(pam.stats_json(stats, violations, "T"))
    assert doc["schema"] == pam.SCHEMA_ID == "l3-portfolio/prompt-ablation-matrix/v1"
    assert doc["row_means"]["a"] == pytest.approx(0.5)
    assert doc["best_cell"]["score"] == 1.0
    assert doc["ablation_spread"] == pytest.approx(0.0)


def test_pin13_bare_list_input_and_out_file(tmp_path):
    payload = BASE_CELLS  # top-level list accepted as cells
    html_text, violations, _, rc = pam.build_report(payload, "T")
    assert rc == 0 and violations == []
    out = tmp_path / "matrix.html"
    assert pam.main([str(EXAMPLE), "--out", str(out)]) == 0
    assert out.exists() and "<!DOCTYPE html>" in out.read_text(encoding="utf-8")


def test_pin14_byte_determinism_two_runs():
    payload = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    h1 = pam.build_report(payload, "T")[0]
    h2 = pam.build_report(json.loads(EXAMPLE.read_text(encoding="utf-8")), "T")[0]
    assert h1 == h2


def test_pin15_first_appearance_order_without_explicit_lists():
    cells = [
        {"variant": "z-variant", "category": "m2", "score": 0.1},
        {"variant": "a-variant", "category": "m1", "score": 0.9},
        {"variant": "z-variant", "category": "m1", "score": 0.2},
    ]
    html_text, _, _, rc = _render(cells)
    assert rc == 0
    # rows in first-appearance order: z-variant before a-variant
    assert html_text.index(">z-variant<") < html_text.index(">a-variant<")
    # columns: m2 before m1
    assert html_text.index(">m2<") < html_text.index(">m1<")