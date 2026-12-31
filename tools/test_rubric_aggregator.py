"""Pins for tools/rubric_aggregator.py laws L1-L10."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rubric_aggregator as mod  # noqa: E402

TOOL = Path(__file__).resolve().parent / "rubric_aggregator.py"


def rec(item, judge, crit, score, **extra):
    out = {"item": item, "judge": judge, "criterion": crit, "score": score}
    out.update(extra)
    return out


def agg(records, weights=None, lo=0.0, hi=1.0, spread=0.20):
    return mod.aggregate(records, weights or {}, lo, hi, spread)


def run(*argv):
    return mod.main(list(argv))


# --- L1 cell validation ------------------------------------------------
@pytest.mark.parametrize("bad", [
    rec(" ", "j1", "acc", 0.5),
    rec("a", "j1", "acc", "0.5"),
    rec("a", "j1", "acc", True),
    rec("a", "j1", "acc", float("nan")),
    rec("a", "j1", "acc", 1.5),
    rec("a", "j1", "acc", -0.1),
    rec("a", "j1", "acc", 0.5, weight=-1.0),
    rec("a", "j1", "acc", 0.5, weight=float("inf")),
    rec("a", "j1", "acc", None),
    {"item": "a", "judge": "j1", "criterion": "acc"},
    {"item": "a", "judge": "j1", "score": 0.5},
])
def test_bad_cell_is_input_error(bad):
    with pytest.raises(mod.InputError):
        agg([bad])


def test_null_alias_falls_through_to_the_next_key():
    row = {"item": "a", "judge": "j1", "criterion": "acc",
           "score": None, "value": 0.5}
    assert agg([row])["items"][0]["criteria"]["acc"]["mean"] == 0.5


def test_invalid_cell_exits_3_without_a_traceback(tmp_path, capsys):
    bad = tmp_path / "bad.jsonl"
    bad.write_text(json.dumps(rec("a", "j1", "acc", 2.0)) + "\n")
    assert run("--input", str(bad)) == 3
    err = capsys.readouterr().err
    assert err.startswith("ERROR: ") and "Traceback" not in err


# --- L2 / L3 duplicates and weights -----------------------------------
def test_duplicate_cell_rejected():
    with pytest.raises(mod.InputError, match="duplicate cell"):
        agg([rec("a", "j1", "acc", 0.5), rec("a", "j1", "acc", 0.6)])


def test_same_judge_different_criterion_is_fine():
    p = agg([rec("a", "j1", "acc", 0.5), rec("a", "j1", "tone", 0.9)])
    assert p["totals"]["cells"] == 2


def test_conflicting_cell_weights_rejected():
    with pytest.raises(mod.InputError, match="conflicting weights"):
        agg([rec("a", "j1", "acc", 0.5, weight=1.0),
             rec("a", "j2", "acc", 0.5, weight=2.0)])


def test_cell_weight_overrides_the_weights_flag():
    p = agg([rec("a", "j1", "acc", 1.0, weight=4.0),
             rec("a", "j1", "tone", 0.0)], {"acc": 1.0, "tone": 1.0})
    assert p["weights"]["acc"] == 4.0
    assert p["items"][0]["total"] == pytest.approx(0.8)


def test_mixed_cell_and_flag_weight_on_one_criterion_is_rc3():
    with pytest.raises(mod.InputError, match="conflicting weights"):
        agg([rec("a", "j1", "acc", 0.5, weight=2.0),
             rec("a", "j2", "acc", 0.5)], {"acc": 1.0})


def test_weights_flag_applies_to_unweighted_cells():
    p = agg([rec("a", "j1", "acc", 1.0), rec("a", "j1", "tone", 0.0)],
            {"acc": 3.0, "tone": 1.0})
    assert p["items"][0]["total"] == pytest.approx(0.75)


# --- L4 / L5 means, totals, missing criteria --------------------------
def test_cell_mean_is_arithmetic_over_judges():
    p = agg([rec("a", "j1", "acc", 0.2), rec("a", "j2", "acc", 0.4),
             rec("a", "j3", "acc", 0.9)])
    c = p["items"][0]["criteria"]["acc"]
    assert c["mean"] == pytest.approx(0.5)
    assert (c["n"], c["min"], c["max"]) == (3, 0.2, 0.9)


def test_missing_criterion_is_na_and_not_zero_filled():
    p = agg([rec("a", "j1", "acc", 1.0), rec("b", "j1", "acc", 1.0),
             rec("b", "j1", "tone", 0.0)])
    a = next(r for r in p["items"] if r["item"] == "a")
    assert a["criteria"]["tone"] is None
    assert a["total"] == pytest.approx(1.0)  # denominator excludes tone
    assert "n/a" in mod.render_markdown(p)


def test_all_zero_weights_give_no_total():
    p = agg([rec("a", "j1", "acc", 0.9)], {"acc": 0.0})
    assert p["items"][0]["total"] is None


def test_scale_bounds_are_honoured():
    p = agg([rec("a", "j1", "acc", 4.0)], lo=1.0, hi=5.0)
    assert p["scale"] == {"min": 1.0, "max": 5.0}
    with pytest.raises(mod.InputError, match="outside"):
        agg([rec("a", "j1", "acc", 6.0)], lo=1.0, hi=5.0)


# --- L6 disagreement --------------------------------------------------
def test_spread_flag_is_strictly_greater_than_threshold():
    cells = [rec("a", "j1", "acc", 0.40), rec("a", "j2", "acc", 0.60)]
    assert agg(cells, spread=0.20)["items"][0]["flags"] == []
    assert agg(cells, spread=0.19)["items"][0]["flags"] == ["acc"]


def test_single_judge_cell_is_never_flagged():
    p = agg([rec("a", "j1", "acc", 0.9)], spread=0.01)
    c = p["items"][0]["criteria"]["acc"]
    assert c["flagged"] is False and c["spread"] == 0.0
    assert "1j" in mod.render_markdown(p)


def test_flagged_cell_renders_spread_and_bang():
    p = agg([rec("a", "j1", "acc", 0.0), rec("a", "j2", "acc", 0.5)],
            spread=0.20)
    md = mod.render_markdown(p)
    assert "d=0.500 !" in md and "| acc |" in md
    assert p["totals"]["flagged_cells"] == 1


# --- L7 ranking -------------------------------------------------------
def test_ranking_total_desc_then_item_asc_then_none_last():
    # z carries only a zero-weight criterion -> total None -> last
    p = mod.aggregate([rec("b", "j1", "acc", 0.5), rec("a", "j1", "acc", 0.5),
                       rec("c", "j1", "acc", 0.9), rec("z", "j1", "tone", 1.0)],
                      {"acc": 1.0, "tone": 0.0}, 0.0, 1.0, 0.20)
    assert [r["item"] for r in p["items"]] == ["c", "a", "b", "z"]
    assert [r["rank"] for r in p["items"]] == [1, 2, 3, 4]


# --- L8 markdown safety ----------------------------------------------
def test_pipe_in_names_cannot_break_the_table():
    p = agg([rec("a|b", "j1", "acc|x", 0.5)])
    md = mod.render_markdown(p)
    for line in md.splitlines():
        if line.startswith("|"):
            assert line.count("|") - line.count("\\|") == 6


def test_table_row_count_matches_items():
    p = agg([rec("i%d" % i, "j1", "acc", 0.5) for i in range(5)])
    rows = [ln for ln in mod.render_markdown(p).splitlines()
            if ln.startswith("| ") and "---" not in ln]
    assert len(rows) == 6  # header + 5 items


# --- L9 synthetic determinism ----------------------------------------
def test_generated_set_round_trips_byte_identical(tmp_path):
    dump = tmp_path / "j.jsonl"
    first = subprocess.run(
        [sys.executable, str(TOOL), "--generate", "12", "--seed", "7",
         "--judges", "3", "--dump-jsonl", str(dump)],
        check=True, capture_output=True, text=True)
    second = subprocess.run(
        [sys.executable, str(TOOL), "--input", str(dump)],
        check=True, capture_output=True, text=True)
    assert first.stdout == second.stdout
    assert len(dump.read_text().splitlines()) == 12 * 3 * 3


def test_same_seed_same_records_and_seed_changes_them():
    a = mod.generate_records(5, 2, ("acc",), 1, 0.0, 1.0)
    b = mod.generate_records(5, 2, ("acc",), 1, 0.0, 1.0)
    c = mod.generate_records(5, 2, ("acc",), 2, 0.0, 1.0)
    assert a == b and a != c


def test_generated_scores_stay_inside_the_scale():
    rows = mod.generate_records(40, 3, mod.DEFAULT_CRITERIA, 3, 0.0, 1.0, 1.0)
    assert all(0.0 <= r["score"] <= 1.0 for r in rows)


def test_generator_follows_a_non_default_scale():
    rows = mod.generate_records(60, 3, ("acc",), 4, 1.0, 5.0, 0.5)
    assert all(1.0 <= r["score"] <= 5.0 for r in rows)
    # spread in the scale, not in 0..1: some cells must disagree at 0.20
    assert agg(rows, lo=1.0, hi=5.0)["totals"]["flagged_cells"] > 0


def test_item_names_sort_numerically_past_99():
    rows = mod.generate_records(120, 1, ("acc",), 1, 0.0, 1.0, 0.0)
    names = sorted({r["item"] for r in rows})
    assert names[0] == "item-001" and names[-1] == "item-120"


def test_generator_rejects_repeated_criteria_and_oversize():
    with pytest.raises(mod.InputError, match="repeats a criterion"):
        mod.generate_records(2, 1, ("acc", "acc"), 1, 0.0, 1.0)
    with pytest.raises(mod.InputError, match="cell cap"):
        mod.generate_records(mod.MAX_GENERATE, 9, ("a", "b", "c", "d", "e"),
                             1, 0.0, 1.0)


def test_zero_disagreement_rate_raises_no_flags():
    rows = mod.generate_records(20, 3, ("acc",), 5, 0.0, 1.0, 0.0)
    assert agg(rows)["totals"]["flagged_cells"] == 0


# --- L10 exit codes ---------------------------------------------------
def test_clean_run_is_rc0(capsys):
    assert run("--generate", "3", "--seed", "1", "--quiet") == 0
    assert "RUBRIC CLEAN rc=0" in capsys.readouterr().err


def test_fail_on_disagreement_is_rc1(capsys):
    assert run("--generate", "40", "--seed", "7", "--judges", "3",
               "--fail-on-disagreement", "--quiet") == 1
    err = capsys.readouterr().err
    assert "RUBRIC FAIL rc=1" in err and "DISAGREEMENT" in err


def test_missed_gate_is_rc1(capsys):
    assert run("--generate", "3", "--seed", "1", "--judges", "1",
               "--gate", "item-01=0.999") == 1
    assert "GATE FAIL item-01" in capsys.readouterr().err


def test_gate_on_unknown_item_is_rc3(capsys):
    assert run("--generate", "3", "--seed", "1", "--gate", "nope=0.5") == 3
    assert "not in the data" in capsys.readouterr().err


@pytest.mark.parametrize("gate", ["item-01", "=0.5", "item-01=abc",
                                 "item-01=nan", "item-01=inf"])
def test_malformed_gate_is_rc3(gate, capsys):
    assert run("--generate", "3", "--seed", "1", "--gate", gate) == 3
    assert "ERROR" in capsys.readouterr().err


def test_missing_input_file_is_rc3(capsys):
    assert run("--input", "no/such/file.jsonl") == 3
    assert "no such file" in capsys.readouterr().err


def test_bad_flag_is_rc2():
    with pytest.raises(SystemExit) as e:
        run("--nope")
    assert e.value.code == 2


def test_schema_flag_prints_the_schema(capsys):
    assert run("--schema") == 0
    assert capsys.readouterr().out.strip() == mod.SCHEMA


# --- input shapes ----------------------------------------------------
def test_json_array_and_rows_object_are_accepted():
    cells = [rec("a", "j1", "acc", 0.5)]
    assert mod.load_records(json.dumps(cells)) == cells
    assert mod.load_records(json.dumps({"rows": cells})) == cells


def test_jsonl_and_array_agree():
    cells = [rec("a", "j1", "acc", 0.5), rec("a", "j2", "acc", 0.6)]
    text = "\n".join(json.dumps(c) for c in cells)
    assert mod.load_records(text) == cells


def test_malformed_and_empty_inputs_are_errors():
    with pytest.raises(mod.InputError, match="empty input"):
        mod.load_records("   \n")
    with pytest.raises(mod.InputError, match="malformed JSON"):
        mod.load_records("{not json}\n")
    with pytest.raises(mod.InputError, match="must be an object"):
        mod.load_records("[1, 2]")


def test_json_payload_shape_is_stable(capsys):
    assert run("--generate", "2", "--seed", "1", "--json") == 0
    p = json.loads(capsys.readouterr().out)
    assert p["schema"] == mod.SCHEMA and p["version"] == mod.VERSION
    assert set(p) == {"schema", "version", "scale", "spread_threshold",
                      "criteria", "weights", "items", "totals"}
    assert set(p["totals"]) == {"items", "judges", "cells", "flagged_cells"}


def test_json_out_file_matches_stdout(tmp_path, capsys):
    out = tmp_path / "p.json"
    assert run("--generate", "2", "--seed", "1", "--json",
               "--json-out", str(out)) == 0
    assert out.read_text() == capsys.readouterr().out
