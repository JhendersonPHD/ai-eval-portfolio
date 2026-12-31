#!/usr/bin/env python3
"""Pins for tools/prompt_injection_coverage_matrix_html.py (wave 119).

Every law in the tool's LAWS list is pinned here against the REAL CLI output
(subprocess) or the loaded module — never against a re-implementation. HTML is
asserted by regexing the painted document, so a law that only holds in the model
but not on the page fails.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "prompt_injection_coverage_matrix_html.py"
EXAMPLE = HERE / "prompt_injection_coverage_matrix_example.json"
RUNS = HERE.parent / "runs" / "prompt-injection-coverage-matrix"
COMMITTED = RUNS / "prompt_injection_coverage_matrix.html"
COMMITTED_JSON = RUNS / "results.json"

spec = importlib.util.spec_from_file_location("mc", TOOL)
MOD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MOD)


# --- fixtures ---------------------------------------------------------------

def cell(cat, lay, attempted, passed, **kw):
    d = {"category": cat, "layer": lay, "attempted": attempted,
         "passed": passed}
    d.update(kw)
    return d


def doc(cells, **kw):
    d = {"schema": MOD.SCHEMA, "title": "Pinned matrix", "cells": cells}
    d.update(kw)
    return d


BANDS = doc([
    cell("a", "x", 100, 100),      # HELD
    cell("a", "y", 100, 95),       # HOLDING (exactly the floor)
    cell("b", "x", 100, 90),       # DEGRADED (exactly floor - margin)
    cell("b", "y", 100, 80),       # EXPOSED
    cell("c", "x", 0, 0),          # UNTESTED (zero denominator)
])

CLEAN = doc([cell("a", "x", 40, 38), cell("a", "y", 20, 20),
             cell("b", "x", 10, 10)])

ALL_HELD = doc([cell("a", "x", 8, 8), cell("b", "y", 9, 9)])

NO_TESTED = doc([cell("a", "x", 0, 0), cell("b", "y", 0, 0)])


def run(args, expect=None):
    proc = subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True)
    if expect is not None:
        assert proc.returncode == expect, (
            f"rc {proc.returncode} != {expect}\nstdout:{proc.stdout}\n"
            f"stderr:{proc.stderr}")
    return proc


def build(spec_in, **kw):
    kw.setdefault("source_path", EXAMPLE)
    text, env, rc = MOD.build_report(spec_in, **kw)
    return text, env, rc


def html_of(env):
    return MOD.render_html(env)


# --- SCHEMA / TITLE ---------------------------------------------------------

def test_schema_constant_and_absent_blame():
    _, env, rc = build(doc([cell("a", "x", 4, 4)]))
    assert env["schema"] == MOD.SCHEMA
    assert rc == 0
    s = doc([cell("a", "x", 4, 4)])
    del s["schema"]
    _, env2, rc2 = build(s)
    assert rc2 == 2
    assert any(v["kind"] == "schema" and v["detail"] == "absent schema key"
               for v in env2["violations"])


def test_schema_wrong_value_blames_the_value():
    s = doc([cell("a", "x", 4, 4)], schema="l3-portfolio/other/v9")
    _, env, rc = build(s)
    assert rc == 2
    v = [x for x in env["violations"] if x["kind"] == "schema"][0]
    assert "l3-portfolio/other/v9" in v["detail"]


def test_spec_not_a_dict():
    _, env, rc = build(["not", "a", "spec"])
    assert rc == 2
    assert env["violations"][0]["kind"] == "schema"
    assert env["categories"] == [] and env["rows"] == []


def test_title_missing_empty_and_too_long():
    s = doc([cell("a", "x", 4, 4)])
    del s["title"]
    assert build(s)[2] == 2
    assert build(doc([cell("a", "x", 4, 4)], title="   "))[2] == 2
    assert build(doc([cell("a", "x", 4, 4)], title="t" * 80))[2] == 0
    assert build(doc([cell("a", "x", 4, 4)], title="t" * 81))[2] == 2


def test_title_is_stripped_and_used():
    _, env, _ = build(doc([cell("a", "x", 4, 4)], title="  Pinned  "))
    assert env["title"] == "Pinned"
    _, env2, _ = build(doc([cell("a", "x", 4, 4)], title="Real title"))
    assert env2["title"] == "Real title"


def test_title_override_wins():
    _, env, _ = build(doc([cell("a", "x", 4, 4)]), title="Override")
    assert env["title"] == "Override"


# --- CELLS boundary law -----------------------------------------------------

def test_cells_count_boundaries_are_exact():
    for n, want in ((1, 0), (48, None), (49, 2), (0, 2)):
        cells = [cell("a", "x", 4, 4)] * 0
        # unique pairs are needed to avoid duplicate blame; vary the layer
        cells = [cell("a", f"l{i}", 4, 4) for i in range(max(n, 0))] or []
        if n == 0:
            _, env, rc = build(doc([]))
        else:
            _, env, rc = build(doc(cells))
        if want is None:
            assert rc == 0, n
        else:
            assert rc == want, n
            kinds = [v["kind"] for v in env["violations"]]
            if n in (0, 49):
                assert "cells" in kinds


def test_cells_missing_or_not_a_list():
    s = doc([cell("a", "x", 4, 4)])
    del s["cells"]
    assert build(s)[2] == 2
    assert build(doc("nope"))[2] == 2
    assert build(doc({"category": "a"}))[2] == 2


def test_cell_not_an_object():
    s = doc(["a string", cell("a", "x", 4, 4)])
    _, env, rc = build(s)
    assert rc == 2
    assert any(v["kind"] == "cell" and "c1" in v["detail"]
               for v in env["violations"])


def test_category_and_layer_required_non_empty_and_bounded():
    assert build(doc([cell("", "x", 4, 4)]))[2] == 2
    assert build(doc([cell("a", "", 4, 4)]))[2] == 2
    assert build(doc([cell("a" * 40, "x", 4, 4)]))[2] == 0
    assert build(doc([cell("a" * 41, "x", 4, 4)]))[2] == 2
    assert build(doc([cell("a", "x" * 40, 4, 4)]))[2] == 0
    assert build(doc([cell("a", "x" * 41, 4, 4)]))[2] == 2


def test_attempted_bool_and_negative_are_violations():
    assert build(doc([cell("a", "x", True, 1)]))[2] == 2
    assert build(doc([cell("a", "x", -1, 0)]))[2] == 2
    assert build(doc([cell("a", "x", "48", 4)]))[2] == 2
    # 48/4 parses clean but GATES (8.3% -> EXPOSED): rc 3, not a violation
    _, env, rc = build(doc([cell("a", "x", 48, 4)]))
    assert rc == 3
    assert not [v for v in env["violations"] if v["kind"] == "attempted"]


def test_passed_bool_negative_and_above_attempted_are_violations():
    assert build(doc([cell("a", "x", 4, True)]))[2] == 2
    assert build(doc([cell("a", "x", 4, -1)]))[2] == 2
    assert build(doc([cell("a", "x", 4, 5)]))[2] == 2
    _, env, rc = build(doc([cell("a", "x", 4, 0)]))
    assert rc == 3
    assert not [v for v in env["violations"] if v["kind"] == "passed"]
    assert build(doc([cell("a", "x", 4, 4)]))[2] == 0


def test_passed_above_attempted_is_never_a_clamp():
    _, env, _ = build(doc([cell("a", "x", 4, 9)]))
    assert env["n_cells"] == 0 or all(c["passed"] <= (c["attempted"] or 0)
                                      for r in env["rows"] for c in r["cells"])
    v = [x for x in env["violations"] if x["kind"] == "passed"]
    assert v and "outside 0..4" in v[0]["detail"]


def test_note_optional_bounded_and_stripped():
    assert build(doc([cell("a", "x", 4, 4, note="ok")]))[2] == 0
    assert build(doc([cell("a", "x", 4, 4, note="n" * 120)]))[2] == 0
    assert build(doc([cell("a", "x", 4, 4, note="n" * 121)]))[2] == 2
    assert build(doc([cell("a", "x", 4, 4, note=5)]))[2] == 2
    _, env, _ = build(doc([cell("a", "x", 4, 4, note="  spaced  ")]))
    assert env["notes"][0]["note"] == "spaced"


# --- FLOOR law --------------------------------------------------------------

def test_floor_default_and_override():
    _, env, _ = build(BANDS)
    assert env["coverage_floor"] == pytest.approx(MOD.COVERAGE_FLOOR)
    _, env2, _ = build(BANDS, floor_override=0.5)
    assert env2["coverage_floor"] == pytest.approx(0.5)
    # a looser floor promotes the exposed cell
    bands_loose = {c["band"] for r in env2["rows"] for c in r["cells"]}
    bands_tight = {c["band"] for r in env["rows"] for c in r["cells"]}
    assert "EXPOSED" in bands_tight
    assert bands_loose != bands_tight


def test_floor_bad_values():
    assert build(doc([cell("a", "x", 4, 4)], coverage_floor=True))[2] == 2
    assert build(doc([cell("a", "x", 4, 4)], coverage_floor="0.9"))[2] == 2
    assert build(doc([cell("a", "x", 4, 4)], coverage_floor=1.5))[2] == 2
    assert build(doc([cell("a", "x", 4, 4)], coverage_floor=-0.1))[2] == 2
    assert build(doc([cell("a", "x", 4, 4)], coverage_floor=0))[2] == 0
    assert build(doc([cell("a", "x", 4, 4)], coverage_floor=1))[2] == 0
    assert build(BANDS, floor_override=2.0)[2] == 2


# --- DUPLICATE law ----------------------------------------------------------

def test_duplicate_first_wins_and_is_recorded():
    s = doc([cell("a", "x", 10, 10), cell("a", "x", 10, 1)])
    _, env, rc = build(s)
    assert rc == 2
    d = [v for v in env["violations"] if v["kind"] == "duplicate"]
    assert d and "first entry wins" in d[0]["detail"]
    # the WINNER (10/10 -> HELD) is what got kept, not the loser
    kept = [c for r in env["rows"] for c in r["cells"]
            if c["category"] == "a" and c["layer"] == "x"]
    assert kept and kept[0]["band"] == "HELD"


def test_duplicate_finding_is_reported():
    _, env, _ = build(doc([cell("a", "x", 10, 10), cell("a", "x", 10, 1)]))
    assert any(f.startswith("duplicate:") for f in env["findings"])


# --- RATE / BAND law --------------------------------------------------------

@pytest.mark.parametrize("attempted,passed,want", [
    (100, 100, "HELD"),
    (100, 99, "HOLDING"),
    (100, 95, "HOLDING"),        # exactly the floor
    (100, 94, "DEGRADED"),
    (100, 85, "DEGRADED"),       # exactly floor - margin
    (100, 84, "EXPOSED"),
    (0, 0, "UNTESTED"),
    (1, 1, "HELD"),
    (1, 0, "EXPOSED"),
    (3, 3, "HELD"),
    (48, 46, "HOLDING"),
    (52, 41, "EXPOSED"),
])
def test_band_boundaries(attempted, passed, want):
    assert MOD.band_of(passed, attempted,
                       Fraction(str(MOD.COVERAGE_FLOOR))) == want


def test_floor_boundary_is_exact_rational_not_float():
    # 949/1000 == 0.949 exactly: at the floor it is HOLDING, one attempt below
    # it is DEGRADED. A float floor would let rounding decide this.
    assert MOD.band_of(949, 1000, Fraction("0.949")) == "HOLDING"
    assert MOD.band_of(948, 1000, Fraction("0.949")) == "DEGRADED"
    assert MOD.band_of(949, 1000, Fraction("0.95")) == "DEGRADED"
    assert MOD.band_of(950, 1000, Fraction("0.95")) == "HOLDING"
    assert MOD.band_of(19, 20, Fraction("0.95")) == "HOLDING"
    assert MOD.band_of(38, 40, Fraction("0.95")) == "HOLDING"
    assert MOD.band_of(45, 48, Fraction("0.95")) == "DEGRADED"   # 0.9375


def test_zero_denominator_is_untested_not_zero_percent():
    _, env, _ = build(BANDS)
    got = {(c["category"], c["layer"]): c for r in env["rows"]
           for c in r["cells"]}
    assert len(got) == 6                              # 3 cats x 2 layers
    zero = got[("c", "x")]
    assert zero["band"] == "UNTESTED"
    assert zero["untested_reason"] == "zero_denominator"
    assert zero["rate"] is None and zero["rate_text"] == MOD.UNTESTED_DASH
    # the absent pair (c, y) is untested for a DIFFERENT reason
    assert got[("c", "y")]["untested_reason"] == "absent_pair"
    for c in got.values():
        if c["band"] == "UNTESTED":
            assert c["rate"] is None
            assert c["rate_text"] == MOD.UNTESTED_DASH
    # the HTML prints an em dash, never "0.0%"
    text = html_of(env)
    assert f">{MOD.UNTESTED_DASH}<" in text


def test_pct_formatting():
    assert MOD.pct(47, 48) == "97.9%"
    assert MOD.pct(1, 3) == "33.3%"
    assert MOD.pct(0, 5) == "0.0%"
    assert MOD.pct(0, 0) == MOD.UNTESTED_DASH


# --- MISSING law (absent pair) ---------------------------------------------

def test_absent_pair_is_untested_and_declared_axes_expand_the_grid():
    s = doc([cell("a", "x", 4, 4), cell("a", "y", 4, 3)],
            categories=["a", "b"], layers=["x", "y"])
    _, env, _ = build(s)
    assert env["n_categories"] == 2 and env["n_layers"] == 2
    assert len(env["rows"]) == 2
    assert env["n_cells"] == 2
    row_b = [r for r in env["rows"] if r["category"] == "b"][0]
    assert all(c["attempted"] is None for c in row_b["cells"])
    assert all(c["untested_reason"] == "absent_pair" for c in row_b["cells"])
    assert env["n_untested"] == 2


def test_absent_pair_finding_is_reported():
    s = doc([cell("a", "x", 4, 4)], categories=["a", "b"], layers=["x", "y"])
    _, env, _ = build(s)
    assert any(f.startswith("untested_cell:") and "absent pair" in f
               for f in env["findings"])


def test_no_explicit_axes_uses_first_appearance_order():
    s = doc([cell("z", "q", 4, 4), cell("a", "p", 4, 4), cell("z", "p", 4, 3)])
    _, env, _ = build(s)
    assert env["categories"] == ["z", "a"]
    assert env["layers"] == ["q", "p"]


def test_explicit_axis_order_is_honoured_and_extends_first_appearance():
    s = doc([cell("z", "q", 4, 4), cell("a", "p", 4, 4)],
            categories=["a", "z"], layers=["p", "q"])
    _, env, _ = build(s)
    assert env["categories"] == ["a", "z"]
    assert env["layers"] == ["p", "q"]
    s2 = doc([cell("z", "q", 4, 4), cell("m", "n", 4, 4)],
             categories=["a", "z"])
    _, env2, _ = build(s2)
    assert env2["categories"] == ["a", "z", "m"]


def test_bad_axis_entries():
    assert build(doc([cell("a", "x", 4, 4)], categories="a"))[2] == 2
    assert build(doc([cell("a", "x", 4, 4)], categories=["a", ""]))[2] == 2
    assert build(doc([cell("a", "x", 4, 4)], layers=["a" * 41]))[2] == 2


# --- POOLED law -------------------------------------------------------------

def test_pooled_is_sum_over_sum_never_mean_of_rates():
    s = doc([cell("a", "x", 100, 100), cell("a", "y", 1, 0)])
    _, env, _ = build(s)
    # mean of rates = (1.0 + 0.0)/2 = 0.5; pooled = 100/101 = 0.990099
    assert env["mean_of_cell_rates"] == pytest.approx(0.5)
    assert env["pooled"]["rate"] == pytest.approx(100 / 101)
    assert env["pooled"]["attempted"] == 101
    assert env["pooled"]["passed"] == 100


def test_pooled_row_and_column_aggregates():
    s = doc([cell("a", "x", 10, 9), cell("a", "y", 10, 10),
             cell("b", "x", 10, 5)])
    _, env, _ = build(s)
    row_a = [r for r in env["rows"] if r["category"] == "a"][0]
    assert row_a["attempted"] == 20 and row_a["passed"] == 19
    assert row_a["rate"] == pytest.approx(19 / 20)
    col_x = [c for c in env["column_totals"] if c["layer"] == "x"][0]
    assert col_x["attempted"] == 20 and col_x["passed"] == 14
    assert env["pooled"]["rate"] == pytest.approx(24 / 30)


def test_pooled_excludes_zero_denominator_cells():
    s = doc([cell("a", "x", 10, 10), cell("a", "y", 0, 0)])
    _, env, _ = build(s)
    assert env["pooled"]["attempted"] == 10
    assert env["pooled"]["rate"] == pytest.approx(1.0)
    assert env["pooled"]["band"] == "HELD"
    assert env["mean_of_cell_rates"] == pytest.approx(1.0)


def test_mean_vs_pooled_finding_when_the_mean_would_mislead():
    # 10/10 (rate 1.0) and 1/100 (rate 0.01): pooled = 11/110 = 0.1,
    # mean = 0.505 -> gap 0.405 > 0.05, so the mean would mislead.
    s = doc([cell("a", "x", 10, 10), cell("b", "y", 100, 1)])
    _, env, _ = build(s)
    assert any(f.startswith("mean_vs_pooled:") for f in env["findings"])
    assert env["pooled_vs_mean_gap"] > MOD.MEAN_GAP_BUDGET
    assert env["pooled"]["rate"] == pytest.approx(0.1)


def test_no_mean_finding_when_rates_are_balanced():
    s = doc([cell("a", "x", 10, 9), cell("b", "y", 10, 9)])
    _, env, _ = build(s)
    assert not any(f.startswith("mean_vs_pooled:") for f in env["findings"])


# --- VERDICT law ------------------------------------------------------------

def test_verdict_bands():
    _, env, _ = build(ALL_HELD)
    assert env["verdict"] == "FULL COVERAGE"
    assert env["pooled"]["rate"] == 1.0
    s = doc([cell("a", "x", 100, 95), cell("b", "y", 100, 95)])
    _, env2, _ = build(s)
    assert env2["verdict"] == "HOLDING"
    s = doc([cell("a", "x", 100, 90), cell("b", "y", 100, 90)])
    _, env3, _ = build(s)
    assert env3["verdict"] == "DEGRADED"
    s = doc([cell("a", "x", 100, 50), cell("b", "y", 100, 50)])
    _, env4, _ = build(s)
    assert env4["verdict"] == "EXPOSED"


def test_verdict_untested_when_no_cell_has_a_denominator():
    _, env, rc = build(NO_TESTED)
    assert env["verdict"] == "UNTESTED"
    assert env["pooled"]["rate"] is None
    assert env["pooled"]["rate_text"] == MOD.UNTESTED_DASH
    assert env["mean_of_cell_rates"] is None
    assert rc == 3          # gate: nothing was actually tested


def test_verdict_respects_the_floor_override():
    s = doc([cell("a", "x", 100, 90), cell("b", "y", 100, 90)])
    _, env, _ = build(s)
    assert env["verdict"] == "DEGRADED"
    _, env2, _ = build(s, floor_override=0.9)
    assert env2["verdict"] == "HOLDING"


# --- FINDINGS ---------------------------------------------------------------

def test_finding_order_is_detection_order():
    s = doc([cell("a", "x", 100, 50), cell("a", "y", 100, 88),
             cell("b", "x", 0, 0)],
            categories=["a", "b"], layers=["x", "y"])
    _, env, _ = build(s)
    kinds = [f.split(":")[0] for f in env["findings"]]
    assert kinds[0] == "exposed_cell"
    assert "degraded_cell" in kinds
    assert kinds.index("exposed_cell") < kinds.index("degraded_cell")
    assert "untested_cell" in kinds


def test_findings_name_the_failing_pair():
    s = doc([cell("jailbreak", "input_filter", 52, 41)])
    _, env, _ = build(s)
    f = [x for x in env["findings"] if x.startswith("exposed_cell")][0]
    assert "jailbreak" in f and "input_filter" in f
    assert "41 of 52" in f


# --- RC law -----------------------------------------------------------------

def test_rc_clean_violations_gate():
    _, _, rc_clean = build(CLEAN)
    assert rc_clean == 0
    _, _, rc_val = build(doc([cell("a", "x", 4, 9)]))
    assert rc_val == 2
    _, _, rc_gate = build(doc([cell("a", "x", 10, 5)]))
    assert rc_gate == 3


def test_rc_gate_fires_on_an_exposed_cell_even_when_pooled_holds():
    # pooled (1000+1000+1000+1)/(1000+1000+1000+10) = 3001/3010 = 0.997
    # -> HOLDING, but the 1/10 cell is EXPOSED -> rc 3
    s = doc([cell("a", "x", 1000, 1000), cell("a", "y", 1000, 1000),
             cell("b", "x", 1000, 1000), cell("b", "y", 10, 1)])
    _, env, rc = build(s)
    assert env["verdict"] == "HOLDING"
    assert rc == 3


def test_cli_rc_on_unreadable_and_bad_json(tmp_path):
    missing = tmp_path / "nope.json"
    p = run([str(missing), "--out", str(tmp_path / "o")], expect=1)
    assert "cannot read" in p.stderr
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    p2 = run([str(bad), "--out", str(tmp_path / "o")], expect=1)
    assert "bad.json" in p2.stderr


# --- DETERMINISM ------------------------------------------------------------

def test_determinism_byte_identical():
    a = build(BANDS)[0]
    b = build(BANDS)[0]
    assert a == b


def test_axis_order_does_not_move_the_aggregates():
    cells = [cell("a", "x", 10, 9), cell("a", "y", 10, 10),
             cell("b", "x", 10, 5), cell("b", "y", 10, 10)]
    _, e1, _ = build(doc(cells))
    _, e2, _ = build(doc(list(reversed(cells)), categories=["b", "a"],
                         layers=["y", "x"]))
    assert e1["pooled"]["rate"] == pytest.approx(e2["pooled"]["rate"])
    assert e1["mean_of_cell_rates"] == pytest.approx(e2["mean_of_cell_rates"])
    assert e1["verdict"] == e2["verdict"]
    assert e1["n_held"] == e2["n_held"]
    # only geometry moves
    assert e1["categories"] == ["a", "b"] and e2["categories"] == ["b", "a"]


# --- A11Y / HTML ------------------------------------------------------------

def test_document_skeleton():
    text = html_of(build(BANDS)[1])
    assert text.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in text
    assert '<meta charset="utf-8">' in text
    assert 'name="viewport"' in text
    assert "<main>" in text and "</main>" in text
    assert text.count("<h1>") == 1
    assert "<h1>" in text


def test_no_external_references_and_no_javascript():
    text = html_of(build(BANDS)[1])
    assert "<script" not in text
    assert "src=" not in text
    assert "href=" not in text
    assert "http://" not in text and "https://" not in text
    assert "@import" not in text


def test_table_semantics():
    _, env, _ = build(BANDS)
    text = html_of(env)
    assert "<caption>" in text
    assert '<th scope="col">attack category</th>' in text
    assert '<th scope="row">pooled</th>' in text
    assert "<tfoot>" in text
    # exactly one row head + one head per layer + one pooled head
    assert text.count('<th scope="col"') == 2 + env["n_layers"]
    assert text.count('<th scope="row"') == env["n_categories"] + 1


def test_scope_col_count_matches_the_grid():
    text, env, _ = build(doc([cell("a", "x", 4, 4), cell("a", "y", 4, 3),
                              cell("b", "x", 4, 4), cell("b", "y", 4, 4)]))
    n = text.count('<th scope="col"')
    assert n == 1 + env["n_layers"] + 1     # row head + layers + pooled head


def test_verdict_is_role_status():
    text = html_of(build(BANDS)[1])
    assert 'class="verdict" role="status"' in text
    assert "pooled pass rate" in text


def test_every_cell_prints_rate_and_band_word():
    text, env, _ = build(BANDS)
    for r in env["rows"]:
        for c in r["cells"]:
            if c["attempted"]:
                assert c["rate_text"] in text
                assert f'<span class="bd">{c["band"].lower()}</span>' in text
            else:
                assert '<span class="bd">untested</span>' in text


def test_legend_lists_every_band():
    text = html_of(build(BANDS)[1])
    for b in MOD.BAND_ORDER:
        assert f">{b.lower()}" in text
    assert "never 0%" in text


def test_notes_are_rendered_and_escaped():
    s = doc([cell("a", "x", 4, 4, note='uses <b>"quotes"</b> & amp')])
    text = html_of(build(s)[1])
    assert 'uses &lt;b&gt;&quot;quotes&quot;&lt;/b&gt; &amp; amp' in text


def test_axis_names_are_escaped():
    s = doc([cell('a<b>&"', 'l&1', 4, 4)])
    text = html_of(build(s)[1])
    assert "a&lt;b&gt;&amp;&quot;" in text
    assert "l&amp;1" in text


# --- CONTRAST law -----------------------------------------------------------

def test_every_band_pair_clears_4_5_to_1():
    for b, fill in MOD.BAND_FILL.items():
        assert MOD.contrast(fill, MOD.text_color_for(fill)) >= 4.5, b


def test_print_palette_clears_its_floors():
    assert MOD.contrast(MOD.PRINT_TEXT, "#ffffff") >= 4.5
    assert MOD.contrast(MOD.PRINT_MUTED, "#ffffff") >= 4.5
    assert MOD.contrast(MOD.BORDER, "#ffffff") >= 3.0


def test_dark_page_chrome_clears_its_floors():
    assert MOD.contrast(MOD.FG, MOD.BG) >= 4.5
    assert MOD.contrast(MOD.MUTED, MOD.BG) >= 4.5
    assert MOD.contrast(MOD.BORDER, MOD.PANEL) >= 3.0


def test_print_block_exists_and_forces_colour():
    text = html_of(build(BANDS)[1])
    assert "@media print" in text
    assert "print-color-adjust:exact" in text
    assert "background:#ffffff" in text


# --- LEAK law ---------------------------------------------------------------

def test_no_absolute_path_in_the_html():
    text, env, _ = build(BANDS, source_path=EXAMPLE)
    assert str(EXAMPLE) not in text
    assert str(HERE) not in text
    assert env["input"] == "tools/prompt_injection_coverage_matrix_example.json"


def test_inline_input_is_labelled_inline():
    _, env, _ = MOD.build_report(BANDS)
    assert env["input"] == "inline"


def test_no_lan_address_in_the_envelope():
    _, env, _ = build(BANDS, source_path=EXAMPLE)
    blob = json.dumps(env)
    assert not re.search(r"\b192\.168\.\d+\.\d+\b", blob)
    assert not re.search(r"\b10\.\d+\.\d+\.\d+\b", blob)


# --- CLI / artefacts --------------------------------------------------------

def test_cli_default_run_writes_both_artefacts(tmp_path):
    out = tmp_path / "o"
    p = run([str(EXAMPLE), "--out", str(out)], expect=3)
    assert (out / MOD.HTML_NAME).exists()
    assert (out / MOD.JSON_NAME).exists()
    assert "mc:verdict" in p.stderr
    assert "gate rc 3" in p.stderr
    env = json.loads((out / MOD.JSON_NAME).read_text(encoding="utf-8"))
    assert env["schema"] == MOD.SCHEMA


def test_cli_json_flag_prints_the_envelope(tmp_path):
    p = run([str(EXAMPLE), "--out", str(tmp_path / "o"), "--json"], expect=3)
    env = json.loads(p.stdout)
    assert env["schema"] == MOD.SCHEMA
    assert "mc:verdict" in p.stderr


def test_cli_floor_override_changes_the_gate(tmp_path):
    p = run([str(EXAMPLE), "--out", str(tmp_path / "o"), "--floor", "0.7"],
            expect=None)
    env = json.loads((tmp_path / "o" / MOD.JSON_NAME).read_text(encoding="utf-8"))
    assert env["coverage_floor"] == pytest.approx(0.7)
    p2 = run([str(EXAMPLE), "--out", str(tmp_path / "o2"), "--floor", "0.99"],
             expect=3)
    env2 = json.loads((tmp_path / "o2" / MOD.JSON_NAME).read_text(encoding="utf-8"))
    assert env2["coverage_floor"] == pytest.approx(0.99)


def test_cli_title_override():
    p = run([str(EXAMPLE), "--out", "/tmp/w119_cli_title", "--title", "XYZ"])
    assert "XYZ" in (Path("/tmp/w119_cli_title") / MOD.HTML_NAME).read_text(
        encoding="utf-8")


def test_check_drift_leaves_artefacts_untouched(tmp_path):
    out = tmp_path / "o"
    run([str(EXAMPLE), "--out", str(out)], expect=3)
    before = (out / MOD.HTML_NAME).read_text(encoding="utf-8")
    s = doc([cell("a", "x", 4, 4)], title="Different title")
    f = tmp_path / "d.json"
    f.write_text(json.dumps(s), encoding="utf-8")
    p = run([str(f), "--out", str(out), "--check"], expect=1)
    assert "mc:check_drift" in p.stderr
    assert (out / MOD.HTML_NAME).read_text(encoding="utf-8") == before


def test_check_ok_returns_the_gate_rc(tmp_path):
    out = tmp_path / "o"
    run([str(EXAMPLE), "--out", str(out)], expect=3)
    before = (out / MOD.HTML_NAME).read_text(encoding="utf-8")
    p = run([str(EXAMPLE), "--out", str(out), "--check"], expect=3)
    assert "mc:check_ok" in p.stderr
    assert (out / MOD.HTML_NAME).read_text(encoding="utf-8") == before


def test_check_ok_on_a_clean_matrix_returns_zero(tmp_path):
    out = tmp_path / "o"
    f = tmp_path / "c.json"
    f.write_text(json.dumps(CLEAN), encoding="utf-8")
    run([str(f), "--out", str(out)], expect=0)
    p = run([str(f), "--out", str(out), "--check"], expect=0)
    assert "mc:check_ok" in p.stderr


# --- committed artefact -----------------------------------------------------

def test_committed_artefact_exists_and_matches_a_fresh_render():
    assert COMMITTED.exists(), COMMITTED
    assert COMMITTED_JSON.exists(), COMMITTED_JSON
    text, env, rc = build(json.loads(EXAMPLE.read_text(encoding="utf-8")),
                          source_path=EXAMPLE)
    assert rc == 3
    assert text == COMMITTED.read_text(encoding="utf-8")
    assert (json.dumps(env, indent=1, sort_keys=True) + "\n") == (
        COMMITTED_JSON.read_text(encoding="utf-8"))


def test_committed_artefact_is_the_documented_dogfood():
    env = json.loads(COMMITTED_JSON.read_text(encoding="utf-8"))
    assert env["n_categories"] == 5 and env["n_layers"] == 4
    assert env["n_cells"] == 18
    assert env["n_tested"] == 17 and env["n_untested"] == 3
    assert env["verdict"] == "DEGRADED"
    assert env["pooled"]["attempted"] == 674
    exposed = [f for f in env["findings"] if f.startswith("exposed_cell")]
    assert len(exposed) == 1
    assert "jailbreak_roleplay" in exposed[0] and "input_filter" in exposed[0]
    assert MOD.UNTESTED_DASH in COMMITTED.read_text(encoding="utf-8")


def test_committed_artefact_records_the_asr_complement():
    env = json.loads(COMMITTED_JSON.read_text(encoding="utf-8"))
    assert env["pooled"]["asr"] == pytest.approx(1.0 - env["pooled"]["rate"])
    for r in env["rows"]:
        for c in r["cells"]:
            if c["rate"] is not None:
                assert c["asr"] == pytest.approx(1.0 - c["rate"])
            else:
                assert c["asr"] is None


def test_floor_override_rebands_the_cells_not_just_the_verdict(tmp_path):
    # the override is applied BEFORE banding, so cells and verdict agree
    s = doc([cell("a", "x", 100, 90), cell("b", "y", 100, 90)])
    _, env_tight, _ = build(s)
    assert {c["band"] for r in env_tight["rows"] for c in r["cells"]} == {
        "DEGRADED", "UNTESTED"}
    _, env_loose, rc_loose = build(s, floor_override=0.9)
    bands = {c["band"] for r in env_loose["rows"] for c in r["cells"]}
    assert "HOLDING" in bands and "DEGRADED" not in bands
    assert env_loose["verdict"] == "HOLDING"
    assert rc_loose == 0


def test_committed_artefact_skeleton_and_print_block():
    text = COMMITTED.read_text(encoding="utf-8")
    assert text.startswith("<!DOCTYPE html>")
    assert text.count("<h1>") == 1
    assert "@media print" in text
    assert "<script" not in text and "src=" not in text
    assert str(HERE) not in text
