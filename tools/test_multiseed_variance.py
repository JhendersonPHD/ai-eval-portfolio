"""Pins for tools/multiseed_variance.py laws L1-L7."""
from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multiseed_variance as mod  # noqa: E402

TOOL = Path(__file__).resolve().parent / "multiseed_variance.py"


def rec(model="m", seed=1, score=0.5, **extra):  # noqa: ANN001 - deliberately loose
    out = {"model": model, "seed": seed, "score": score}
    out.update(extra)
    return out


def rows_of(*records):
    return [mod.parse_record(r, i + 1) for i, r in enumerate(records)]


def run(*argv, stdin=None):
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          input=stdin, capture_output=True, text=True)


# --- L1 record validation ---------------------------------------------
@pytest.mark.parametrize("bad", [
    [],
    "not-an-object",
    {"seed": 1, "score": 0.5},
    {"model": "  ", "seed": 1, "score": 0.5},
    {"model": 3, "seed": 1, "score": 0.5},
    {"model": "m", "score": 0.5},
    {"model": "m", "seed": 1},
    rec(score="0.5"),
    rec(score=True),
    rec(score=None),
    rec(score=float("nan")),
    rec(score=float("inf")),
    rec(seed=True),
    rec(seed=1.5),
    rec(seed="  "),
    rec(seed=None),
    rec(task=7),
    rec(task=""),
])
def test_bad_record_is_input_law(bad):
    with pytest.raises(mod.InputLaw):
        mod.parse_record(bad, 1)


def test_alias_keys_resolve():
    row = mod.parse_record(
        {"model_id": "a", "benchmark": "t", "run_seed": "s1",
         "value": 2}, 1)
    assert row == ("a", "t", "s1", 2.0)


def test_missing_task_defaults_to_dash():
    assert mod.parse_record(rec(), 1)[1] == mod.NO_TASK


# --- L2 duplicate seed ------------------------------------------------
def test_duplicate_seed_in_group_is_input_law():
    rows = rows_of(rec(seed=1, score=0.4), rec(seed=1, score=0.6))
    with pytest.raises(mod.InputLaw, match="duplicate seed"):
        mod.analyze(rows)


def test_same_seed_in_different_groups_is_fine():
    rows = rows_of(rec(model="a", seed=1, score=0.4),
                   rec(model="b", seed=1, score=0.6))
    res = mod.analyze(rows)
    assert res["n_groups"] == 2


def test_same_seed_in_different_tasks_is_fine():
    rows = rows_of(rec(seed=1, score=0.4, task="t1"),
                   rec(seed=1, score=0.6, task="t2"))
    assert mod.analyze(rows)["n_groups"] == 2


# --- L3 type-7 quartiles ---------------------------------------------
@pytest.mark.parametrize("vals,q,want", [
    ([1.0, 2.0, 3.0, 4.0], 0.25, 1.75),
    ([1.0, 2.0, 3.0, 4.0], 0.75, 3.25),
    ([1.0, 2.0, 3.0], 0.5, 2.0),
    ([10.0], 0.25, 10.0),
    ([1.0, 2.0, 3.0, 4.0, 5.0], 0.25, 2.0),
])
def test_quantile_type7(vals, q, want):
    assert mod.quantile(vals, q) == pytest.approx(want)


def test_quantile_matches_numpy_reference_interpolations():
    vals = [3.0, 1.0, 4.0, 1.0, 5.0, 9.0, 2.0, 6.0]
    assert mod.quantile(sorted(vals), 0.25) == pytest.approx(1.75)
    assert mod.quantile(sorted(vals), 0.75) == pytest.approx(5.25)


# --- L4 std / IQR -----------------------------------------------------
def test_std_is_sample_ddof1():
    res = mod.analyze(rows_of(rec(seed=1, score=1.0), rec(seed=2, score=3.0)))
    g = res["groups"][0]
    assert g["mean"] == pytest.approx(2.0)
    assert g["std"] == pytest.approx(math.sqrt(2.0))


def test_single_seed_has_null_std_and_zero_iqr():
    g = mod.analyze(rows_of(rec(seed=1, score=0.7)))["groups"][0]
    assert g["std"] is None
    assert g["iqr"] == 0.0
    assert g["ci_low"] is None and g["ci_high"] is None
    assert g["cv"] is None


def test_zero_mean_yields_null_cv():
    rows = rows_of(rec(seed=1, score=-1.0), rec(seed=2, score=1.0))
    assert mod.analyze(rows)["groups"][0]["cv"] is None


def test_iqr_is_q3_minus_q1():
    rows = rows_of(*[rec(seed=i, score=float(i)) for i in range(1, 6)])
    g = mod.analyze(rows)["groups"][0]
    assert g["iqr"] == pytest.approx(g["q3"] - g["q1"])
    assert g["range"] == pytest.approx(4.0)


# --- L5 bootstrap -----------------------------------------------------
def test_bootstrap_is_deterministic_for_a_seed():
    rows = rows_of(*[rec(seed=i, score=0.1 * i) for i in range(1, 7)])
    a = mod.analyze(rows, iters=200, seed=7)
    b = mod.analyze(rows, iters=200, seed=7)
    assert a == b


def test_bootstrap_seed_changes_the_interval():
    rows = rows_of(*[rec(seed=i, score=0.1 * i) for i in range(1, 7)])
    a = mod.analyze(rows, iters=200, seed=1)["groups"][0]
    b = mod.analyze(rows, iters=200, seed=2)["groups"][0]
    assert (a["ci_low"], a["ci_high"]) != (b["ci_low"], b["ci_high"])


def test_group_ci_independent_of_preceding_groups():
    """L5: each group resamples from its own Random(seed)."""
    tail = [rec(model="b", seed=i, score=0.2 + 0.01 * i) for i in range(5)]
    alone = mod.analyze(rows_of(*tail), iters=300, seed=3)["groups"][0]
    with_other = mod.analyze(
        rows_of(*[rec(model="a", seed=i, score=0.9 - 0.02 * i)
                  for i in range(9)], *tail),
        iters=300, seed=3)["groups"]
    other = next(g for g in with_other if g["model"] == "b")
    assert other["ci_low"] == alone["ci_low"]
    assert other["ci_high"] == alone["ci_high"]


def test_constant_scores_collapse_the_ci_to_the_mean():
    rows = rows_of(*[rec(seed=i, score=0.5) for i in range(6)])
    g = mod.analyze(rows, iters=200, seed=0)["groups"][0]
    assert g["ci_low"] == pytest.approx(0.5)
    assert g["ci_high"] == pytest.approx(0.5)
    assert g["std"] == pytest.approx(0.0)


def test_ci_brackets_the_point_estimate():
    rows = rows_of(*[rec(seed=i, score=s)
                     for i, s in enumerate([0.4, 0.5, 0.6, 0.55, 0.45, 0.5], 1)])
    g = mod.analyze(rows, iters=400, seed=5)["groups"][0]
    assert g["ci_low"] <= g["mean"] <= g["ci_high"]
    assert g["ci_width"] == pytest.approx(g["ci_high"] - g["ci_low"])


def test_ci_statistic_median_and_std_supported():
    rows = rows_of(*[rec(seed=i, score=0.1 * i) for i in range(1, 8)])
    med = mod.analyze(rows, iters=200, seed=1, ci_statistic="median")
    std = mod.analyze(rows, iters=200, seed=1, ci_statistic="std")
    assert med["groups"][0]["ci_statistic"] == "median"
    assert std["groups"][0]["ci_statistic"] == "std"
    assert med["groups"][0]["ci_low"] != std["groups"][0]["ci_low"]


def test_unknown_ci_statistic_is_input_law():
    with pytest.raises(mod.InputLaw):
        mod.analyze(rows_of(rec(), rec(seed=2)), ci_statistic="mode")


def test_std_ci_is_none_for_single_seed():
    g = mod.analyze(rows_of(rec()), iters=100, ci_statistic="std")["groups"][0]
    assert g["ci_low"] is None


# --- L6 insufficient groups ------------------------------------------
def test_insufficient_flag_respects_min_seeds():
    rows = rows_of(rec(seed=1, score=0.5), rec(seed=2, score=0.6))
    assert mod.analyze(rows, min_seeds=3)["groups"][0]["insufficient"] is True
    assert mod.analyze(rows, min_seeds=2)["groups"][0]["insufficient"] is False
    assert mod.analyze(rows, min_seeds=3)["insufficient"] == ["m"]


def test_gates_skip_insufficient_groups():
    res = mod.analyze(rows_of(rec(seed=1, score=0.1)), min_seeds=2)
    assert mod.check_gates(res, max_std=0.0, max_iqr=0.0, min_mean=0.9) == []


def test_gates_fire_on_breach():
    rows = rows_of(rec(seed=1, score=0.1), rec(seed=2, score=0.9))
    res = mod.analyze(rows)
    assert len(mod.check_gates(res, max_std=0.01)) == 1
    assert len(mod.check_gates(res, max_iqr=0.01)) == 1
    assert len(mod.check_gates(res, min_mean=0.9)) == 1
    assert len(mod.check_gates(res, max_ci_width=0.001)) == 1
    assert mod.check_gates(res, max_std=10.0, max_iqr=10.0, min_mean=0.0,
                           max_ci_width=10.0) == []


# --- ordering / payload ----------------------------------------------
def test_groups_sorted_by_descending_mean_then_name():
    rows = rows_of(rec(model="b", seed=1, score=0.9),
                   rec(model="a", seed=1, score=0.1),
                   rec(model="c", seed=1, score=0.9))
    assert [g["model"] for g in mod.analyze(rows)["groups"]] == ["b", "c", "a"]


def test_task_changes_the_group_label():
    rows = rows_of(rec(seed=1, score=0.5, task="mmlu"),
                   rec(seed=2, score=0.6, task="mmlu"))
    g = mod.analyze(rows)["groups"][0]
    assert g["group"] == "m @ mmlu"
    assert g["task"] == "mmlu"


def test_payload_shape():
    res = mod.analyze(rows_of(rec(seed=1, score=0.5), rec(seed=2, score=0.7)))
    assert res["schema"] == mod.SCHEMA
    assert res["version"] == mod.VERSION
    assert res["n_records"] == 2 and res["n_groups"] == 1
    for key in ("n_seeds", "mean", "std", "cv", "min", "q1", "median", "q3",
                "max", "iqr", "range", "ci_low", "ci_high", "ci_width",
                "seeds", "insufficient"):
        assert key in res["groups"][0]


# --- input containers -------------------------------------------------
def test_json_array_input():
    text = json.dumps([rec(seed=1, score=0.4), rec(seed=2, score=0.6)])
    assert len(mod.parse_text(text)) == 2


@pytest.mark.parametrize("key", ["runs", "records", "rows"])
def test_object_wrapper_input(key):
    text = json.dumps({key: [rec(seed=1, score=0.4), rec(seed=2, score=0.6)]})
    assert len(mod.parse_text(text)) == 2


def test_jsonl_input_with_blank_lines():
    text = json.dumps(rec(seed=1)) + "\n\n" + json.dumps(rec(seed=2)) + "\n"
    assert len(mod.parse_text(text)) == 2


def test_empty_input_is_input_law():
    with pytest.raises(mod.InputLaw):
        mod.parse_text("   \n\n")


def test_invalid_jsonl_line_is_input_law():
    with pytest.raises(mod.InputLaw, match="invalid JSON"):
        mod.parse_text('{"model":"m","seed":1,"score":0.5}\nnot json\n')


def test_unwrappable_object_is_input_law():
    with pytest.raises(mod.InputLaw, match="must carry a list"):
        mod.parse_text(json.dumps({"n": 3}))


def test_protected_path_is_refused_without_echoing_it(tmp_path):
    with pytest.raises(mod.InputLaw) as exc:
        mod._guard_path("/home/jonathon/ZWork/secret.json")
    assert "ZWork" not in str(exc.value)


def test_generator_is_deterministic_and_reparses():
    rows = mod.generate_rows(3, 4, seed=11)
    assert rows == mod.generate_rows(3, 4, seed=11)
    assert len(rows) == 12
    parsed = mod.parse_text(mod.render_jsonl(rows))
    assert mod.analyze(parsed)["n_groups"] == 3


def test_generator_scores_stay_in_unit_range():
    for row in mod.generate_rows(5, 8, seed=3, spread=0.5):
        assert 0.0 <= row["score"] <= 1.0


def test_generator_honours_task():
    rows = mod.generate_rows(2, 2, seed=0, task="gsm8k")
    assert all(r["task"] == "gsm8k" for r in rows)


# --- render -----------------------------------------------------------
def test_table_and_markdown_carry_the_numbers():
    res = mod.analyze(rows_of(rec(seed=1, score=0.4), rec(seed=2, score=0.6)))
    table = mod.render_table(res)
    md = mod.render_markdown(res)
    assert "0.5000" in table and "ci(mean)" in table
    assert "| group |" in md and "0.5000" in md
    assert md.endswith("\n")


def test_null_std_renders_as_na():
    res = mod.analyze(rows_of(rec(seed=1, score=0.4)))
    assert "n/a" in mod.render_table(res)


# --- CLI rc law -------------------------------------------------------
def test_cli_rc0_clean():
    proc = run("--generate", "2", "--seeds", "4", "--seed", "1")
    assert proc.returncode == 0
    second = run("-", stdin=proc.stdout)
    assert second.returncode == 0
    assert "MULTISEED" not in second.stdout
    assert "model-01" in second.stdout


def test_cli_json_matches_json_out(tmp_path):
    gen = run("--generate", "2", "--seeds", "4", "--seed", "2")
    out = tmp_path / "payload.json"
    proc = run("-", "--json", "--json-out", str(out), stdin=gen.stdout)
    assert proc.returncode == 0
    assert out.read_text(encoding="utf-8").strip() == proc.stdout.strip()
    assert json.loads(proc.stdout)["schema"] == mod.SCHEMA


def test_cli_rc1_on_gate_failure():
    gen = run("--generate", "2", "--seeds", "4", "--seed", "1")
    proc = run("-", "--max-std", "0.0", stdin=gen.stdout)
    assert proc.returncode == 1
    assert "GATE FAIL" in proc.stderr


def test_cli_rc1_on_fail_on_insufficient():
    proc = run("-", "--fail-on-insufficient", "--quiet",
               stdin=json.dumps(rec(seed=1)) + "\n")
    assert proc.returncode == 1
    assert "MULTISEED GATE rc=1" in proc.stdout


def test_cli_quiet_clean_line():
    gen = run("--generate", "2", "--seeds", "4", "--seed", "1")
    proc = run("-", "--quiet", stdin=gen.stdout)
    assert proc.returncode == 0
    assert proc.stdout.startswith("MULTISEED CLEAN rc=0")


def test_cli_rc2_on_bad_knob():
    assert run("--confidence", "1.5", "-").returncode == 2
    assert run("--bootstrap-iters", "0", "-").returncode == 2
    assert run("--min-seeds", "0", "-").returncode == 2
    assert run("--generate", "0").returncode == 2


def test_cli_rc3_on_input_law():
    proc = run("-", stdin='{"model":"m","seed":1}\n')
    assert proc.returncode == 3
    assert "ERROR:" in proc.stderr
    assert "Traceback" not in proc.stderr


def test_cli_rc3_on_missing_file(tmp_path):
    proc = run(str(tmp_path / "nope.jsonl"))
    assert proc.returncode == 3
    assert "Traceback" not in proc.stderr


def test_cli_version():
    proc = run("--version")
    assert proc.returncode == 0
    assert mod.VERSION in proc.stdout
