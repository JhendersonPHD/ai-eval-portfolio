#!/usr/bin/env python3
"""Behavioural tests for tools/decision_curve_cli.py.

Every expected number is computed here from the definition of net benefit
(``NB = TP/n - (FP/n) * p_t/(1-p_t)``) rather than pasted from a previous run,
so a regression in the sweep cannot be re-blessed by re-recording output.
"""
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import decision_curve_cli as dc  # noqa: E402

TOOL = str(Path(__file__).resolve().parent / "decision_curve_cli.py")


def write(tmp_path, name, records):
    path = tmp_path / name
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n",
                    encoding="utf-8")
    return str(path)


def hand_nb(rows, pt):
    """Net benefit straight from the definition, exact."""
    pt = Fraction(str(pt))
    n = len(rows)
    tp = sum(1 for s, y in rows if s >= float(pt) and y == 1)
    fp = sum(1 for s, y in rows if s >= float(pt) and y == 0)
    return Fraction(tp, n) - Fraction(fp, n) * pt / (1 - pt)


# --------------------------------------------------------------------------
# The definition itself
# --------------------------------------------------------------------------

def test_net_benefit_matches_the_definition_at_every_threshold():
    rows = [(0.9, 1), (0.8, 0), (0.4, 1), (0.2, 0), (0.1, 0)]
    curve = dc.ModelCurve("m", rows)
    for pt in (0.05, 0.1, 0.25, 0.3, 0.5, 0.7, 0.85, 0.95):
        nb, nb_all, nb_none, tp, fp = curve.net_benefit(Fraction(str(pt)))
        assert nb == hand_nb(rows, pt)
        assert nb_all == Fraction(2, 5) - Fraction(3, 5) * \
            Fraction(str(pt)) / (1 - Fraction(str(pt)))
        assert nb_none == 0


def test_treat_all_and_treat_none_cross_at_the_prevalence():
    """Vickers & Elkin: the two reference lines cross at the prevalence."""
    curve = dc.ModelCurve("m", [(0.9, 1), (0.8, 0), (0.4, 1), (0.2, 0)])
    prevalence = Fraction(2, 4)
    _, nb_all, nb_none, _, _ = curve.net_benefit(prevalence)
    assert nb_all == nb_none == 0
    below = curve.net_benefit(Fraction(1, 10))[1]
    above = curve.net_benefit(Fraction(3, 4))[1]
    assert below > 0 and above < 0


def test_threshold_is_inclusive_on_the_score():
    """score >= p_t, so a score exactly at the threshold is called."""
    curve = dc.ModelCurve("m", [(0.5, 1), (0.4, 0)])
    tp, fp = curve.counts(Fraction(1, 2))
    assert (tp, fp) == (1, 0)
    tp, fp = curve.counts(Fraction(51, 100))
    assert (tp, fp) == (0, 0)


def test_perfect_separator_dominates_once_it_stops_calling_everyone():
    """Below the lowest score the model calls everyone, so it IS treat-all and
    cannot beat it; dominance starts at the first threshold that excludes a
    negative."""
    curve = dc.ModelCurve("m", [(0.9, 1), (0.8, 1), (0.1, 0), (0.2, 0)])
    grid = dc.build_grid(0.01, 0.99, 0.01)
    model = dc.analyse_model(curve, grid)
    assert model["dominates_any"]
    assert model["widest_dominance_range"]["start"] == pytest.approx(0.11)
    assert model["widest_dominance_range"]["end"] == pytest.approx(0.9)
    assert model["max_net_benefit"] == pytest.approx(0.5, abs=1e-12)
    head = model["points"][:10]
    assert all(row["dominates"] is False for row in head)
    assert all(row["net_benefit"] == pytest.approx(row["nb_treat_all"])
               for row in head)


def test_inverted_model_is_reported_as_harmful_not_hidden():
    """Scores anti-correlated with the label: the model never beats either
    reference strategy, and it goes negative where it still calls anyone."""
    curve = dc.ModelCurve("m", [(0.9, 0), (0.8, 0), (0.1, 1), (0.2, 1)])
    grid = dc.build_grid(0.01, 0.99, 0.01)
    model = dc.analyse_model(curve, grid)
    assert not model["dominates_any"]
    assert model["widest_dominance_range"] is None
    laws = {f["law"] for f in model["findings"]}
    assert "W1" in laws and "W2" in laws
    informative = [row for row in model["points"] if row["informative"]]
    assert informative
    # The comparison is always against the BEST default. At a high p_t the
    # inverted model still beats treat-all (which calls almost everyone and
    # pays a huge odds penalty) yet still loses to treat-none, which is why it
    # never dominates.
    assert all(row["net_benefit"] <= max(row["nb_treat_all"], 0.0)
               for row in informative)
    low = [row for row in informative if row["pt"] <= 0.5]
    assert low and all(row["net_benefit"] < row["nb_treat_all"] for row in low)
    assert any(row["net_benefit"] < 0 for row in informative)


def test_informative_fraction_flags_an_over_wide_range():
    """Harrell's "too wide a range of threshold probabilities" error."""
    curve = dc.ModelCurve("m", [(0.50, 1), (0.49, 0), (0.48, 1), (0.47, 0)])
    model = dc.analyse_model(curve, dc.build_grid(0.01, 0.99, 0.01))
    assert model["informative_fraction"] < 0.1
    assert "W3" in {f["law"] for f in model["findings"]}


def test_dominance_range_is_a_range_never_a_recommended_threshold():
    report = dc.analyse([("m", 0.9, 1), ("m", 0.8, 1), ("m", 0.2, 0),
                         ("m", 0.1, 0)], dc.build_grid(0.01, 0.99, 0.01))
    assert report["disclosures"]["threshold_recommendation"] == "none"
    assert report["disclosures"]["overfit_correction"] == "none"
    for model in report["models"]:
        for span in model["dominance_ranges"]:
            assert span["end"] >= span["start"]


def test_net_interventions_avoided_is_zero_where_model_equals_treat_all():
    """At a threshold calling everyone, the model IS treat-all."""
    curve = dc.ModelCurve("m", [(0.9, 1), (0.8, 0), (0.4, 1), (0.2, 0)])
    row = curve.row(Fraction(1, 100))
    assert row["called"] == 4
    assert row["net_interventions_avoided_per_100"] == pytest.approx(0.0)
    assert row["net_benefit"] == pytest.approx(row["nb_treat_all"])


def test_confusion_row_is_internally_consistent():
    curve = dc.ModelCurve("m", [(0.9, 1), (0.8, 0), (0.4, 1), (0.2, 0)])
    for pt in dc.build_grid(0.01, 0.99, 0.05):
        row = curve.row(pt)
        assert row["tp"] + row["fp"] + row["fn"] + row["tn"] == curve.n
        assert row["called"] == row["tp"] + row["fp"]
        assert row["dominates"] == (
            row["net_benefit"] > max(row["nb_treat_all"], row["nb_treat_none"]))


def test_exact_arithmetic_keeps_a_tie_a_tie():
    """At p_t = prevalence = 1/3 every score clears the threshold, so the model
    IS treat-all and net benefit is exactly zero. Float subtraction of 1/3 - 1/3
    would risk a residue that fakes a strict win; exact Fraction cannot."""
    curve = dc.ModelCurve("m", [(0.9, 1), (0.5, 0), (0.4, 0)])
    nb, nb_all, nb_none, tp, fp = curve.net_benefit(Fraction(1, 3))
    assert (nb, nb_all, nb_none) == (Fraction(0), Fraction(0), Fraction(0))
    assert (tp, fp) == (1, 2)
    row = curve.row(Fraction(1, 3))
    assert row["dominates"] is False
    assert row["net_benefit"] == 0.0 and row["delta_vs_best_default"] == 0.0


def test_audit_detects_a_corrupted_point():
    records = [("m", 0.9, 1), ("m", 0.8, 0), ("m", 0.4, 1), ("m", 0.2, 0)]
    grid = dc.build_grid(0.1, 0.9, 0.2)
    report = dc.analyse(records, grid)
    assert dc.audit(report, records, grid) == []
    report["models"][0]["points"][1]["net_benefit"] = 0.99
    assert dc.audit(report, records, grid)


def test_audit_detects_a_corrupted_count():
    records = [("m", 0.9, 1), ("m", 0.8, 0), ("m", 0.4, 1), ("m", 0.2, 0)]
    grid = dc.build_grid(0.1, 0.9, 0.2)
    report = dc.analyse(records, grid)
    report["models"][0]["points"][0]["tp"] += 1
    assert dc.audit(report, records, grid)


# --------------------------------------------------------------------------
# Grid
# --------------------------------------------------------------------------

def test_default_grid_is_exact_and_drift_free():
    grid = dc.build_grid(0.01, 0.99, 0.01)
    assert len(grid) == 99
    assert grid[0] == Fraction(1, 100)
    assert grid[-1] == Fraction(99, 100)
    assert all(grid[i + 1] - grid[i] == Fraction(1, 100)
               for i in range(len(grid) - 1))


def test_explicit_thresholds_are_sorted_and_deduplicated():
    grid = dc.build_grid(0.01, 0.99, 0.01, ["0.5", "0.1", "0.5"])
    assert grid == [Fraction(1, 10), Fraction(1, 2)]


@pytest.mark.parametrize("spec", ["0", "1", "1.5", "-0.2"])
def test_threshold_outside_open_unit_interval_is_an_input_law(spec):
    with pytest.raises(dc.InputError):
        dc.build_grid(0.01, 0.99, 0.01, [spec])


@pytest.mark.parametrize("kwargs", [
    {"pt_min": 0.0, "pt_max": 0.9, "pt_step": 0.1},
    {"pt_min": 0.1, "pt_max": 1.0, "pt_step": 0.1},
    {"pt_min": 0.5, "pt_max": 0.4, "pt_step": 0.1},
    {"pt_min": 0.1, "pt_max": 0.9, "pt_step": 0.0},
    {"pt_min": 0.1, "pt_max": 0.9, "pt_step": -0.1},
])
def test_degenerate_grid_parameters_are_input_laws(kwargs):
    with pytest.raises(dc.InputError):
        dc.build_grid(**kwargs)


def test_single_point_grid_is_refused():
    with pytest.raises(dc.InputError):
        dc.build_grid(0.5, 0.9, 0.5)


# --------------------------------------------------------------------------
# Parsing and input laws
# --------------------------------------------------------------------------

def test_jsonl_array_and_envelope_all_parse_to_the_same_records():
    rows = [{"score": 0.9, "label": 1}, {"score": 0.2, "label": 0}]
    as_lines = "\n".join(json.dumps(r) for r in rows)
    from_lines = dc.parse_records(as_lines)
    from_array = dc.parse_records(json.dumps(rows))
    from_envelope = dc.parse_records(json.dumps({"records": rows}))
    assert from_lines == from_array == from_envelope
    assert from_lines == [("model", 0.9, 1), ("model", 0.2, 0)]


def test_key_aliases_are_honoured():
    text = json.dumps([{"probability": 0.9, "true": True},
                       {"risk": 0.1, "outcome": 0}])
    assert dc.parse_records(text) == [("model", 0.9, 1), ("model", 0.1, 0)]


def test_comment_lines_are_skipped():
    text = '# note\n{"score":0.9,"label":1}\n\n{"score":0.1,"label":0}\n'
    assert len(dc.parse_records(text)) == 2


@pytest.mark.parametrize("text", ["", "   ", "[]", '{"records": []}'])
def test_empty_input_is_an_input_law(text):
    with pytest.raises(dc.InputError):
        dc.parse_records(text)


@pytest.mark.parametrize("score", ["0.5", True, None, -0.1, 1.1, float("nan"),
                                   float("inf"), [0.5]])
def test_invalid_score_is_an_input_law(score):
    text = json.dumps([{"score": score, "label": 1}, {"score": 0.1, "label": 0}])
    with pytest.raises(dc.InputError):
        dc.parse_records(text)


@pytest.mark.parametrize("label", ["1", 2, None, 0.5, -1, [1]])
def test_invalid_label_is_an_input_law(label):
    text = json.dumps([{"score": 0.9, "label": label},
                       {"score": 0.1, "label": 0}])
    with pytest.raises(dc.InputError):
        dc.parse_records(text)


def test_single_class_is_an_input_law():
    with pytest.raises(dc.InputError):
        dc.parse_records(json.dumps([{"score": 0.9, "label": 1},
                                     {"score": 0.1, "label": 1}]))


def test_non_object_record_is_an_input_law():
    with pytest.raises(dc.InputError):
        dc.parse_records("[1, 2, 3]")


def test_unparseable_json_is_an_input_law():
    with pytest.raises(dc.InputError):
        dc.parse_records('{"score": 0.9, "label": 1}\n{oops}')


def test_model_key_contradicting_the_flag_is_an_input_law():
    with pytest.raises(dc.InputError):
        dc.parse_records(json.dumps([{"score": 0.9, "label": 1, "model": "b"},
                                     {"score": 0.1, "label": 0, "model": "b"}]),
                         expected_model="a")


def test_protected_archive_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(dc, "BANNED_TREES", (str(tmp_path / "vault"),))
    (tmp_path / "vault").mkdir()
    target = tmp_path / "vault" / "data.jsonl"
    target.write_text('{"score":0.9,"label":1}\n', encoding="utf-8")
    with pytest.raises(dc.ProtectedArchive):
        dc.read_model_file(target)


# --------------------------------------------------------------------------
# Multi-model
# --------------------------------------------------------------------------

def test_two_models_are_compared_per_threshold():
    records = [("a", 0.9, 1), ("a", 0.1, 0), ("a", 0.8, 1), ("a", 0.2, 0),
               ("b", 0.9, 0), ("b", 0.1, 1), ("b", 0.8, 0), ("b", 0.2, 1)]
    grid = dc.build_grid(0.1, 0.9, 0.1)
    report = dc.analyse(records, grid)
    assert report["n_models"] == 2
    assert [m["model"] for m in report["models"]] == ["a", "b"]
    assert report["model_wins"]["a"] == len(grid) - 1
    assert report["model_wins"]["b"] == 0
    strict = [row for row in report["best_model_by_threshold"]
              if not row["tie"]]
    assert len(strict) == len(grid) - 1
    assert all(row["best_models"] == ["a"] for row in strict)


def test_identical_models_tie_at_every_threshold_instead_of_splitting_wins():
    """Both models call the same people, so neither can win; awarding the tie
    to whichever name sorts last would fabricate a clean sweep."""
    records = [("a", 0.9, 1), ("a", 0.1, 0),
               ("b", 0.9, 1), ("b", 0.1, 0)]
    grid = dc.build_grid(0.05, 0.5, 0.05)
    report = dc.analyse(records, grid)
    assert report["model_wins"] == {"a": 0, "b": 0}
    assert report["threshold_ties"] == len(grid)
    assert all(row["tie"] and row["best_models"] == ["a", "b"]
               for row in report["best_model_by_threshold"])


def test_cohort_mismatch_across_models_is_flagged():
    records = [("a", 0.9, 1), ("a", 0.1, 0),
               ("b", 0.9, 1), ("b", 0.1, 0), ("b", 0.5, 0), ("b", 0.6, 0)]
    report = dc.analyse(records, dc.build_grid(0.1, 0.9, 0.1))
    assert "W4" in {f["law"] for f in report["findings"]}


def test_matched_cohorts_raise_no_mismatch_finding():
    records = [("a", 0.9, 1), ("a", 0.1, 0), ("a", 0.5, 1), ("a", 0.4, 0),
               ("b", 0.9, 1), ("b", 0.1, 0), ("b", 0.5, 1), ("b", 0.4, 0)]
    report = dc.analyse(records, dc.build_grid(0.1, 0.9, 0.1))
    assert "W4" not in {f["law"] for f in report["findings"]}


# --------------------------------------------------------------------------
# Renderers
# --------------------------------------------------------------------------

def test_svg_is_accessible_and_carries_every_curve():
    report = dc.analyse([("a", 0.9, 1), ("a", 0.1, 0), ("a", 0.5, 1),
                         ("a", 0.4, 0), ("b", 0.9, 0), ("b", 0.1, 1),
                         ("b", 0.5, 0), ("b", 0.4, 1)],
                        dc.build_grid(0.05, 0.95, 0.05))
    svg = dc.render_svg(report, dc.build_grid(0.05, 0.95, 0.05))
    assert svg.startswith("<svg")
    assert 'role="img"' in svg
    # The ROOT accessible name must be the first <title>, before any
    # per-curve title: a screen reader announces the element-level title only
    # when the image itself has none.
    root_title = svg.split("</title>")[0]
    assert root_title.count("<title>") == 1
    assert "Decision curve analysis" in root_title
    assert svg.count("<desc>") == 1 and "truncated" in svg.split("<desc>")[1].split("</desc>")[0]
    # 2 model curves + treat-all drawn per model cohort + treat-none
    assert svg.count("<polyline") == 5
    assert "Treat none" in svg and "Treat all" in svg
    assert svg.rstrip().endswith("</svg>")


def test_svg_truncates_the_y_axis_at_the_floor():
    """Harrell error 3: no white space below the axis."""
    report = dc.analyse([("m", 0.9, 0), ("m", 0.8, 0), ("m", 0.1, 1),
                         ("m", 0.2, 1)], dc.build_grid(0.1, 0.9, 0.1))
    svg = dc.render_svg(report, dc.build_grid(0.1, 0.9, 0.1), y_floor=-0.01)
    assert "truncated at -0.01" in svg
    coords = []
    for chunk in svg.split("<polyline points=\"")[1:]:
        coords.extend(float(pair.split(",")[1])
                      for pair in chunk.split("\"")[0].split())
    top, bottom = 46.0, 520 - 62.0
    assert min(coords) >= top - 1e-6
    assert max(coords) <= bottom + 1e-6


def test_svg_escapes_a_hostile_model_name():
    report = dc.analyse([("<script>x</script>", 0.9, 1),
                         ("<script>x</script>", 0.1, 0)],
                        dc.build_grid(0.1, 0.9, 0.1))
    svg = dc.render_svg(report, dc.build_grid(0.1, 0.9, 0.1))
    assert "<script>" not in svg
    assert "&lt;script&gt;" in svg


def test_markdown_lists_the_same_points_as_the_report():
    grid = dc.build_grid(0.2, 0.8, 0.2)
    report = dc.analyse([("m", 0.9, 1), ("m", 0.1, 0), ("m", 0.5, 1),
                         ("m", 0.4, 0)], grid)
    text = dc.render_markdown(report)
    # header row + one row per threshold
    assert text.count("\n| ") == len(grid) + 1
    assert "Disclosures" in text
    for row in report["models"][0]["points"]:
        assert f"| {row['tp']} |" in text


# --------------------------------------------------------------------------
# CLI contract
# --------------------------------------------------------------------------

def run(args, stdin=None):
    return subprocess.run([sys.executable, TOOL, *args], capture_output=True,
                          text=True, input=stdin)


def test_cli_happy_path_json_and_svg(tmp_path):
    path = write(tmp_path, "d.jsonl", [{"score": 0.9, "label": 1},
                                       {"score": 0.8, "label": 1},
                                       {"score": 0.2, "label": 0},
                                       {"score": 0.1, "label": 0}])
    svg = tmp_path / "curve.svg"
    proc = run([path, "--thresholds", "0.1,0.5,0.9", "--json",
                "--svg", str(svg)])
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    assert report["schema"] == "l3-portfolio/decision-curve/v1"
    assert report["models"][0]["max_net_benefit"] == pytest.approx(0.5)
    assert svg.read_text(encoding="utf-8").startswith("<svg")


def test_cli_reads_stdin():
    proc = run(["-", "--thresholds", "0.1,0.5"], stdin=json.dumps(
        [{"score": 0.9, "label": 1}, {"score": 0.1, "label": 0}]))
    assert proc.returncode == 0, proc.stderr
    assert "decision-curve/v1" in proc.stdout


def test_cli_check_flag_passes_on_real_data(tmp_path):
    path = write(tmp_path, "d.jsonl", [{"score": 0.9, "label": 1},
                                       {"score": 0.5, "label": 0},
                                       {"score": 0.4, "label": 1},
                                       {"score": 0.1, "label": 0}])
    proc = run([path, "--thresholds", "0.05,0.15,0.25,0.5,0.75", "--check"])
    assert proc.returncode == 0, proc.stderr
    assert "AUDIT" not in proc.stderr


def test_cli_two_model_flags(tmp_path):
    a = write(tmp_path, "a.jsonl", [{"score": 0.9, "label": 1},
                                    {"score": 0.1, "label": 0}])
    b = write(tmp_path, "b.jsonl", [{"score": 0.9, "label": 0},
                                    {"score": 0.1, "label": 1}])
    proc = run([f"--model=alpha={a}", f"--model=beta={b}", "--thresholds",
                "0.1,0.5", "--json"])
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    assert {m["model"] for m in report["models"]} == {"alpha", "beta"}


def test_cli_duplicate_model_name_is_rc2(tmp_path):
    a = write(tmp_path, "a.jsonl", [{"score": 0.9, "label": 1},
                                    {"score": 0.1, "label": 0}])
    proc = run([f"--model=x={a}", f"--model=x={a}"])
    assert proc.returncode == 2
    assert "twice" in proc.stderr


def test_cli_model_spec_without_equals_is_rc2(tmp_path):
    proc = run(["--model=nope"])
    assert proc.returncode == 2


def test_cli_require_dominance_gates_a_harmful_model(tmp_path):
    path = write(tmp_path, "bad.jsonl", [{"score": 0.9, "label": 0},
                                         {"score": 0.8, "label": 0},
                                         {"score": 0.1, "label": 1},
                                         {"score": 0.2, "label": 1}])
    assert run([path, "--require-dominance"]).returncode == 1
    good = write(tmp_path, "good.jsonl", [{"score": 0.9, "label": 1},
                                          {"score": 0.8, "label": 1},
                                          {"score": 0.1, "label": 0},
                                          {"score": 0.2, "label": 0}])
    assert run([good, "--require-dominance"]).returncode == 0


def test_cli_min_net_benefit_gate(tmp_path):
    path = write(tmp_path, "d.jsonl", [{"score": 0.9, "label": 1},
                                       {"score": 0.8, "label": 1},
                                       {"score": 0.1, "label": 0},
                                       {"score": 0.2, "label": 0}])
    assert run([path, "--min-net-benefit", "0.4"]).returncode == 0
    assert run([path, "--min-net-benefit", "0.6"]).returncode == 1


def test_cli_input_laws_are_rc2(tmp_path):
    single = write(tmp_path, "s.jsonl", [{"score": 0.9, "label": 1},
                                         {"score": 0.1, "label": 1}])
    assert run([single]).returncode == 2
    bad_score = write(tmp_path, "b.jsonl", [{"score": 1.4, "label": 1},
                                            {"score": 0.1, "label": 0}])
    assert run([bad_score]).returncode == 2
    assert run([str(tmp_path / "missing.jsonl")]).returncode == 2
    assert run([single, "--thresholds", "0,1"]).returncode == 2
    assert run([single, "--pt-step", "0"]).returncode == 2
    assert run([single, "--min-informative", "0"]).returncode == 2
    assert run([single, "--y-floor", "0.5"]).returncode == 2


def test_cli_rc3_on_a_protected_archive(tmp_path, monkeypatch):
    proc = subprocess.run(
        [sys.executable, "-c",
         "import sys; sys.path.insert(0, %r);"
         "import decision_curve_cli as dc;"
         "dc.BANNED_TREES = (%r,);"
         "sys.exit(dc.main([%r]))"
         % (str(Path(TOOL).parent), str(tmp_path / "vault"),
            str(tmp_path / "vault" / "d.jsonl"))],
        capture_output=True, text=True)
    assert proc.returncode == 3
    assert "protected archive" in proc.stderr


def test_cli_version_and_quiet(tmp_path):
    path = write(tmp_path, "d.jsonl", [{"score": 0.9, "label": 1},
                                       {"score": 0.1, "label": 0}])
    version = run(["--version"])
    assert version.returncode == 0
    assert json.loads(version.stdout)["version"] == "1.0.0"
    quiet = run([path, "--quiet", "--thresholds", "0.1,0.5"])
    assert quiet.returncode == 0 and quiet.stdout == ""
