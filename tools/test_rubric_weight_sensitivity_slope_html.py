#!/usr/bin/env python3
"""Pins for rubric_weight_sensitivity_slope_html.py (wave 121).

Every pin drives the real CLI through subprocess; only the contrast
arithmetic is imported, so the WCAG numbers are checked rather than
re-implemented. Fixtures are hand-computed exact rationals.
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "rubric_weight_sensitivity_slope_html.py"
EXAMPLE = HERE / "rubric_weight_sensitivity_example.csv"
RUNS = HERE.parent / "runs" / "rubric-weight-sensitivity"

_spec = importlib.util.spec_from_file_location("rws", TOOL)
MOD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MOD)


def run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True, check=False,
        env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"},
        cwd=cwd)


def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def build_csv(scores, wb, wa, models=None, criteria=None):
    models = models or list(scores)
    criteria = criteria or list(next(iter(scores.values())))
    out = ["model,criterion,score,weight_baseline,weight_alt"]
    for m in models:
        for c in criteria:
            out.append(f"{m},{c},{scores[m][c]},{wb[c]},{wa[c]}")
    return "\n".join(out) + "\n"


def envelope(tmp_path, text, *extra, name="in.csv"):
    r = run(str(write(tmp_path, name, text)), "--json", *extra)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def page(tmp_path, text, *extra, name="in.csv"):
    r = run(str(write(tmp_path, name, text)), *extra)
    assert r.returncode == 0, r.stderr
    return r.stdout


def fails(tmp_path, text, code, token, name="in.csv"):
    r = run(str(write(tmp_path, name, text)))
    assert r.returncode == code, (r.returncode, r.stderr)
    assert token in r.stderr, r.stderr
    assert r.stdout == ""
    return r


# --- hand-computed fixtures ---------------------------------------------------

# baseline weights 1/1/1, alternative 1/0/3 over acc/lat/cost.
# base: m1 .5333 m2 .7667 m3 .6333 m4 .6   -> ranks m2 1, m3 2, m4 3, m1 4
# alt:  m1 .375  m2 .75   m3 .55   m4 .8   -> ranks m4 1, m2 2, m3 3, m1 4
HAND_SCORES = {
    "m1": {"acc": "0.9", "lat": "0.5", "cost": "0.2"},
    "m2": {"acc": "0.6", "lat": "0.9", "cost": "0.8"},
    "m3": {"acc": "0.7", "lat": "0.7", "cost": "0.5"},
    "m4": {"acc": "0.5", "lat": "0.4", "cost": "0.9"},
}
WB = {"acc": "1", "lat": "1", "cost": "1"}
WA = {"acc": "1", "lat": "0", "cost": "3"}
HAND = build_csv(HAND_SCORES, WB, WA)

# ties: baseline a == b > c (1,1,3); alternative b == c > a (3,1,1 in CSV order)
TIE = build_csv(
    {"a": {"x": "0.9", "y": "0.3"}, "b": {"x": "0.5", "y": "0.7"},
     "c": {"x": "0.3", "y": "0.7"}},
    {"x": "1", "y": "1"}, {"x": "0", "y": "1"})

HEADER = "model,criterion,score,weight_baseline,weight_alt\n"


# --- constants ----------------------------------------------------------------

def test_constants():
    assert MOD.SCHEMA == "l3-portfolio/rubric-weight-sensitivity-slope/v1"
    assert MOD.PREFIX == "rw:"
    assert len(MOD.LAWS) >= 12
    assert MOD.SOURCES and all(s.startswith("http") for s in MOD.SOURCES)


def test_contrast_floor():
    assert abs(MOD.contrast_ratio("#000000", "#ffffff") - 21.0) < 1e-9
    for name, colour in MOD.BAND_COLORS.items():
        assert MOD.contrast_ratio(colour, MOD.BG) >= 4.5, name
    assert MOD.contrast_ratio(MOD.FG, MOD.BG) >= 4.5
    assert MOD.contrast_ratio(MOD.MUTED, MOD.BG) >= 4.5


# --- arithmetic laws ----------------------------------------------------------

def test_hand_fixture(tmp_path):
    env = envelope(tmp_path, HAND)
    got = {m["model"]: m for m in env["models"]}
    assert got["m1"]["composite_baseline"] == 0.5333
    assert got["m1"]["composite_alt"] == 0.375
    assert got["m1"]["delta_composite"] == -0.1583
    assert got["m2"]["composite_baseline"] == 0.7667
    assert got["m2"]["delta_composite"] == -0.0167
    assert got["m3"]["composite_baseline"] == 0.6333
    assert got["m3"]["delta_composite"] == -0.0833
    assert got["m4"]["composite_baseline"] == 0.6
    assert got["m4"]["composite_alt"] == 0.8
    assert got["m4"]["delta_composite"] == 0.2
    assert [got[m]["rank_baseline"] for m in ("m1", "m2", "m3", "m4")] == [4, 1, 2, 3]
    assert [got[m]["rank_alt"] for m in ("m1", "m2", "m3", "m4")] == [4, 2, 3, 1]


def test_shift_and_band(tmp_path):
    env = envelope(tmp_path, HAND)
    got = {m["model"]: m for m in env["models"]}
    assert [got[m]["shift"] for m in ("m1", "m2", "m3", "m4")] == [0, -1, -1, 2]
    assert [got[m]["band"] for m in ("m1", "m2", "m3", "m4")] == [
        "unchanged", "regressed", "regressed", "improved"]
    assert env["max_abs_shift"] == 2
    assert env["findings"] == []


def test_tie_competition_rank(tmp_path):
    env = envelope(tmp_path, TIE)
    got = {m["model"]: m for m in env["models"]}
    assert [got[m]["rank_baseline"] for m in ("a", "b", "c")] == [1, 1, 3]
    assert [got[m]["rank_alt"] for m in ("a", "b", "c")] == [3, 1, 1]
    assert [got[m]["shift"] for m in ("a", "b", "c")] == [-2, 0, 2]
    assert env["max_abs_shift"] == 2


def test_weight_scale_invariance(tmp_path):
    base = envelope(tmp_path, HAND)
    scaled = envelope(tmp_path, build_csv(
        HAND_SCORES, {c: str(int(v) * 100) for c, v in WB.items()},
        {c: str(int(v) * 100) for c, v in WA.items()}), name="scaled.csv")
    assert scaled["models"] == base["models"]
    assert scaled["scenarios"] == base["scenarios"]


def test_zero_weight_criterion_is_dropped(tmp_path):
    scores = {m: dict(v, note="0.1") for m, v in HAND_SCORES.items()}
    wb = dict(WB, note="0")
    wa = dict(WA, note="0")
    one = envelope(tmp_path, build_csv(scores, wb, wa))
    scores["m1"]["note"] = "0.9"
    two = envelope(tmp_path, build_csv(scores, wb, wa), name="two.csv")
    assert one["models"] == two["models"]
    assert one["n_criteria"] == 4


def test_no_rank_movement_is_a_finding(tmp_path):
    env = envelope(tmp_path, build_csv(
        HAND_SCORES, WB, {"acc": "1", "lat": "1", "cost": "1.1"}))
    assert env["max_abs_shift"] == 0
    assert env["findings"] == ["no_rank_movement"]


# --- gates and violations -----------------------------------------------------

def test_identical_weights_gate(tmp_path):
    fails(tmp_path, build_csv(HAND_SCORES, WB, WB), 3, "rw:no_sensitivity")


def test_proportional_weights_gate(tmp_path):
    fails(tmp_path, build_csv(
        HAND_SCORES, WB, {"acc": "2", "lat": "2", "cost": "2"}),
        3, "rw:no_sensitivity")


def test_model_count_violation(tmp_path):
    one = build_csv({"solo": {"acc": "0.5", "lat": "0.5"}},
                    {"acc": "1", "lat": "1"}, {"acc": "1", "lat": "0"})
    fails(tmp_path, one, 1, "rw:model_count")
    fails(tmp_path, HEADER, 1, "rw:model_count")


def test_header_missing(tmp_path):
    text = HAND.replace("weight_alt", "w_other")
    fails(tmp_path, text, 1, "rw:header_missing")


def test_header_order_any(tmp_path):
    rows = [r.split(",") for r in HAND.strip().split("\n")]
    header, body = rows[0], rows[1:]
    order = [2, 4, 0, 1, 3]
    text = "\n".join(
        ",".join([header[i] for i in order]) if n == 0
        else ",".join([r[i] for i in order])
        for n, r in enumerate([header] + body)) + "\n"
    assert envelope(tmp_path, text)["models"] == envelope(tmp_path, HAND)["models"]


def test_ragged_model(tmp_path):
    lines = [ln for ln in HAND.strip().split("\n")
             if not ln.startswith("m2,cost")]
    fails(tmp_path, "\n".join(lines) + "\n", 1, "rw:ragged_model")


def test_duplicate_cell(tmp_path):
    fails(tmp_path, HAND + "m1,acc,0.9,1,1\n", 1, "rw:duplicate_cell")


def test_bad_score(tmp_path):
    fails(tmp_path, HAND.replace("m1,acc,0.9", "m1,acc,abc"), 1, "rw:bad_score")
    fails(tmp_path, HAND.replace("m1,acc,0.9", "m1,acc,nan"), 1, "rw:bad_score")


def test_negative_weight(tmp_path):
    fails(tmp_path, HAND.replace("m1,acc,0.9,1,1", "m1,acc,0.9,-1,1"),
          1, "rw:negative_weight")


def test_zero_weight_sum(tmp_path):
    text = build_csv(HAND_SCORES, {"acc": "0", "lat": "0", "cost": "0"}, WA)
    fails(tmp_path, text, 1, "rw:zero_weight_sum")


def test_weight_inconsistent(tmp_path):
    fails(tmp_path, HAND.replace("m2,acc,0.6,1,1", "m2,acc,0.6,5,1"),
          1, "rw:weight_inconsistent")


def test_blank_names(tmp_path):
    fails(tmp_path, HAND.replace("m1,acc,", ",acc,"), 1, "rw:blank_model")
    fails(tmp_path, HAND.replace("m1,acc,", "m1,,"), 1, "rw:blank_criterion")


def test_short_row(tmp_path):
    fails(tmp_path, HAND + "m9,acc,0.5\n", 1, "rw:short_row")


def test_io_violation(tmp_path):
    r = run(str(tmp_path / "missing.csv"))
    assert r.returncode == 1 and r.stderr.startswith("rw:io")


def test_extra_columns_ignored(tmp_path):
    lines = HAND.strip().split("\n")
    text = "\n".join([lines[0] + ",note"] + [ln + ",x" for ln in lines[1:]]) + "\n"
    assert envelope(tmp_path, text)["models"] == envelope(tmp_path, HAND)["models"]


# --- artefact laws ------------------------------------------------------------

def test_order_law_first_appearance(tmp_path):
    env = envelope(tmp_path, HAND)
    assert [m["model"] for m in env["models"]] == ["m1", "m2", "m3", "m4"]
    html = page(tmp_path, HAND)
    tbody = html.split("<tbody>")[1].split("</tbody>")[0]
    rows = tbody.split("<tr>")[1:]
    names = [r.split("</td>")[0].split(">")[-1] for r in rows]
    assert names == ["m1", "m2", "m3", "m4"]


def test_zero_url_artefact(tmp_path):
    html = page(tmp_path, HAND)
    for bad in ("://", "<script", "<link", "xmlns=", "href=", "@import", "url("):
        assert bad not in html, bad


def test_sources_only_in_envelope(tmp_path):
    env = envelope(tmp_path, HAND)
    html = page(tmp_path, HAND)
    assert "http" not in html
    assert all(s.startswith("http") for s in env["sources"])
    assert env["laws"] == MOD.LAWS


def test_table_twin_and_slope_lines(tmp_path):
    env = envelope(tmp_path, HAND)
    html = page(tmp_path, HAND)
    assert html.count("<tr>") == env["n_models"] + 1
    assert html.count('class="slope') == env["n_models"]
    assert html.count("<svg") == 1
    for band in ("improved", "regressed", "unchanged"):
        assert band in html


def test_escaping(tmp_path):
    text = build_csv({"<b>&x": {"c": "0.5", "d": "0.1"},
                      "plain": {"c": "0.1", "d": "0.5"}},
                     {"c": "1", "d": "0"}, {"c": "0", "d": "1"})
    html = page(tmp_path, text)
    assert "&lt;b&gt;&amp;x" in html and "<b>&x" not in html


def test_unicode_names(tmp_path):
    text = build_csv({"模型-α": {"c": "0.5", "d": "0.1"},
                      "β": {"c": "0.1", "d": "0.5"}},
                     {"c": "1", "d": "0"}, {"c": "0", "d": "1"})
    assert "模型-α" in page(tmp_path, text)
    assert envelope(tmp_path, text)["models"][0]["model"] == "模型-α"


def test_svg_label_truncation(tmp_path):
    long_name = "x" * 30
    text = build_csv({long_name: {"c": "0.5", "d": "0.1"},
                      "short": {"c": "0.1", "d": "0.5"}},
                     {"c": "1", "d": "0"}, {"c": "0", "d": "1"})
    html = page(tmp_path, text)
    assert long_name in html
    assert "x" * 19 + "…" in html


def test_scenario_names(tmp_path):
    env = envelope(tmp_path, HAND, "--baseline-name", "equal weights",
                   "--alt-name", "safety first")
    assert env["scenarios"]["baseline"]["name"] == "equal weights"
    assert env["scenarios"]["alternative"]["name"] == "safety first"
    html = page(tmp_path, HAND, "--baseline-name", "equal weights",
                "--alt-name", "safety first")
    assert "equal weights" in html and "safety first" in html
    default = envelope(tmp_path, HAND)
    assert default["scenarios"]["baseline"]["name"] == "baseline"
    assert default["scenarios"]["alternative"]["name"] == "alternative"


def test_normalised_weights_in_envelope(tmp_path):
    env = envelope(tmp_path, HAND)
    assert env["scenarios"]["baseline"]["weights_normalised"] == {
        "acc": 0.333333, "lat": 0.333333, "cost": 0.333333}
    assert env["scenarios"]["alternative"]["weights_normalised"] == {
        "acc": 0.25, "lat": 0.0, "cost": 0.75}
    assert env["criteria"] == ["acc", "lat", "cost"]
    assert env["csv"] == "in.csv"


# --- CLI surface --------------------------------------------------------------

def test_determinism(tmp_path):
    p = write(tmp_path, "in.csv", HAND)
    a = run(str(p)).stdout
    b = run(str(p)).stdout
    assert a == b and a.startswith("<!DOCTYPE html>")


def test_json_stdout_pure_with_out(tmp_path):
    p = write(tmp_path, "in.csv", HAND)
    out = tmp_path / "slope.html"
    res = tmp_path / "results.json"
    r = run(str(p), "--json", "--out", str(out), "--results", str(res))
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["schema"] == MOD.SCHEMA
    assert out.read_text(encoding="utf-8") == run(str(p)).stdout
    assert json.loads(res.read_text(encoding="utf-8")) == json.loads(r.stdout)


def test_check_ok_and_drift(tmp_path):
    p = write(tmp_path, "in.csv", HAND)
    out = tmp_path / "slope.html"
    run(str(p), "--out", str(out))
    ok = run(str(p), "--check", str(out))
    assert ok.returncode == 0 and "rw:check_ok" in ok.stderr and ok.stdout == ""
    out.write_text(out.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    drift = run(str(p), "--check", str(out))
    assert drift.returncode == 1 and "rw:check_drift" in drift.stderr


def test_example_csv(tmp_path):
    r = run(str(EXAMPLE), "--json")
    assert r.returncode == 0, r.stderr
    env = json.loads(r.stdout)
    assert env["n_models"] == 5 and env["n_criteria"] == 4
    assert env["max_abs_shift"] == 4
    got = {m["model"]: m for m in env["models"]}
    assert [got[m]["rank_baseline"] for m in ("alpha", "bravo", "charlie", "delta", "echo")] == [4, 3, 2, 5, 1]
    assert [got[m]["rank_alt"] for m in ("alpha", "bravo", "charlie", "delta", "echo")] == [5, 2, 3, 1, 4]
    assert [got[m]["shift"] for m in ("alpha", "bravo", "charlie", "delta", "echo")] == [-1, 1, -1, 4, -3]
    assert [got[m]["composite_baseline"] for m in ("alpha", "bravo", "charlie", "delta", "echo")] == [0.625, 0.675, 0.725, 0.6, 0.8]
    assert [got[m]["composite_alt"] for m in ("alpha", "bravo", "charlie", "delta", "echo")] == [0.3875, 0.85, 0.65, 0.875, 0.6]


def test_committed_run_artefacts_match():
    html = (RUNS / "slope.html").read_text(encoding="utf-8")
    res = json.loads((RUNS / "results.json").read_text(encoding="utf-8"))
    assert html == run(str(EXAMPLE)).stdout
    assert res["n_models"] == 5 and len(res["models"]) == 5
