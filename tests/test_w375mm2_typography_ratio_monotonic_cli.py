"""Wave 375 mm2 — typography_ratio_monotonic_cli.py behaviour tests.

Every assertion is a consumer-visible number, law firing, threshold transition
or exit code. No test pins source text, module wiring, or incidental defaults.
The reference ladders are the live-fetched Material 3 v0.192 type scale, whose
per-family leading ratios are hand-checkable:
  display  2.25/2.75 2.8125/3.25 3.5625/4.0  -> 1.2222 1.1556 1.1228 (clean)
  label    0.6875/1.0 0.75/1.0 0.875/1.25    -> 1.4545 1.3333 1.4286 (M2)
  body     0.75/1.0 0.875/1.25 1.0/1.5       -> 1.3333 1.4286 1.5    (M4)
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import typography_ratio_monotonic_cli as trm  # noqa: E402

CLI = str(SCRIPTS / "typography_ratio_monotonic_cli.py")

DISPLAY = [
    {"name": "display-small", "size": "2.25rem", "line_height": "2.75rem"},
    {"name": "display-medium", "size": "2.8125rem", "line_height": "3.25rem"},
    {"name": "display-large", "size": "3.5625rem", "line_height": "4rem"},
]
LABEL = [
    {"name": "label-small", "size": "0.6875rem", "line_height": "1rem"},
    {"name": "label-medium", "size": "0.75rem", "line_height": "1rem"},
    {"name": "label-large", "size": "0.875rem", "line_height": "1.25rem"},
]
BODY = [
    {"name": "body-small", "size": "0.75rem", "line_height": "1rem"},
    {"name": "body-medium", "size": "0.875rem", "line_height": "1.25rem"},
    {"name": "body-large", "size": "1rem", "line_height": "1.5rem"},
]


def _knobs(**over):
    base = argparse.Namespace(root_px=16.0, expect="either", min_ratio=1.0,
                              max_ratio=2.0, max_ratio_step=0.25, size_eps=1e-6,
                              ratio_eps=1e-9, strict_advisories=False)
    for k, v in over.items():
        setattr(base, k, v)
    return base


def rep_for(groups, **over):
    """Build a report the way main() does: raw token dicts in, findings out."""
    return trm.build_report(groups, _knobs(**over), "x")


def laws(rep):
    return sorted(f["law"] for f in rep["findings"])


def write_tokens(tmp_path, tokens, name="tokens.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"tokens": tokens}), encoding="utf-8")
    return path


def run_cli(*argv):
    return subprocess.run([sys.executable, CLI, *argv],
                          capture_output=True, text=True, timeout=60)


def ladder(size, ratio):
    """A 3-rung ascending ladder with an exact leading ratio per rung."""
    return [{"name": f"r{i}", "size": f"{size * (i + 1)}px",
             "line_height": ratio} for i in range(3)]


# ------------------------------------------------------------ known values

def test_material_display_family_is_clean_and_ratios_are_exact():
    """Material 3 display-small/medium/large at a 16px root: ratios 11/9,
    52/45, 64/57 strictly fall, so nothing may fire."""
    rep = rep_for({"display": DISPLAY})
    assert rep["findings"] == []
    assert [round(r["ratio"], 4) for r in rep["rungs"]] == [1.2222, 1.1556, 1.1228]
    assert [r["size_px"] for r in rep["rungs"]] == [36.0, 45.0, 57.0]


def test_material_label_family_reverses_and_is_convicted_as_M2():
    """The label family loosens after tightening (1.4545 -> 1.3333 -> 1.4286).
    Sizes still rise, so only M2 can catch it."""
    rep = rep_for({"label": LABEL})
    assert laws(rep) == ["M2"]
    assert rep["findings"][0]["token"] == "label-large"
    assert rep["findings"][0]["detail"]["prev_direction"] == "down"


def test_material_body_family_only_fails_under_nonincreasing():
    """body-small/medium/large rise monotonically in ratio: M2 stays silent,
    M4 fires on BOTH steps only once the convention is opted into."""
    assert rep_for({"body": BODY})["findings"] == []
    strict = rep_for({"body": BODY}, expect="nonincreasing")
    assert laws(strict) == ["M4", "M4"]
    deltas = sorted(f["detail"]["delta"] for f in strict["findings"])
    assert deltas == [pytest.approx(1 / 14, abs=1e-9),
                      pytest.approx(2 / 21, abs=1e-9)]


# ------------------------------------------------------------ law thresholds

def test_M1_fires_on_a_tie_but_not_on_a_real_rise():
    tie = rep_for({"g": [{"name": "a", "size": "16px", "line_height": 1.5},
                         {"name": "b", "size": "16px", "line_height": 1.4}]})
    assert laws(tie) == ["M1"]

    rise = rep_for({"g": [{"name": "a", "size": "16px", "line_height": 1.5},
                          {"name": "b", "size": "16.001px", "line_height": 1.5}]})
    assert rise["findings"] == []


def test_M1_size_eps_knob_decides_whether_a_near_tie_is_a_step():
    """--size-eps is a tolerance for what counts as a RISE: at the 1e-6 default
    a 1e-5 px gain is a step (clean); raising it to 1e-3 makes the same pair a
    tie (M1). Lowing it below the gain cannot re-open a real tie."""
    tokens = [{"name": "a", "size": "16px", "line_height": 1.5},
              {"name": "b", "size": "16.00001px", "line_height": 1.5}]
    assert rep_for({"g": tokens})["findings"] == []
    assert laws(rep_for({"g": tokens}, size_eps=0.001)) == ["M1"]

    exact = [{"name": "a", "size": "16px", "line_height": 1.5},
             {"name": "b", "size": "16px", "line_height": 1.5}]
    assert laws(rep_for({"g": exact}, size_eps=0.0)) == ["M1"]


def test_M2_ignores_flat_steps_and_detects_a_reversal_after_them():
    """A flat ratio sets no direction, so flat-then-down is NOT a reversal; a
    flat step must not mask a real one either."""
    flat = [{"name": "a", "size": "16px", "line_height": 1.5},
            {"name": "b", "size": "20px", "line_height": 1.5},
            {"name": "c", "size": "24px", "line_height": 1.5},
            {"name": "d", "size": "32px", "line_height": 1.4}]
    assert rep_for({"g": flat})["findings"] == []

    masked = [{"name": "a", "size": "16px", "line_height": 1.5},
              {"name": "b", "size": "20px", "line_height": 1.4},
              {"name": "c", "size": "24px", "line_height": 1.4},
              {"name": "d", "size": "32px", "line_height": 1.5}]
    rep = rep_for({"g": masked})
    assert laws(rep) == ["M2"]
    assert rep["findings"][0]["token"] == "d"


def test_M2_reports_every_reversal_not_just_the_first():
    rep = rep_for({"g": [
        {"name": "a", "size": "12px", "line_height": 1.5},
        {"name": "b", "size": "16px", "line_height": 1.4},
        {"name": "c", "size": "20px", "line_height": 1.5},
        {"name": "d", "size": "24px", "line_height": 1.4}]})
    assert [f["token"] for f in rep["findings"] if f["law"] == "M2"] == ["c", "d"]


def test_M3_floor_is_exactly_the_em_box_and_the_knob_moves_it():
    tokens = [{"name": "under", "size": "14px", "line_height": "13px"},
              {"name": "at-em", "size": "16px", "line_height": 1.0},
              {"name": "over", "size": "20px", "line_height": 1.2}]
    assert laws(rep_for({"g": tokens})) == ["M3"]  # only the sub-em rung
    assert rep_for({"g": tokens}, min_ratio=0.9)["findings"] == []
    assert rep_for({"g": tokens}, min_ratio=1.2)["counts"]["by_law"]["M3"] == 2


def test_M4_delta_threshold_is_ratio_eps_not_a_hardcoded_zero():
    """A ratio rising by less than ratio_eps is a float artefact, not a
    loosening; the same pair must convict once the knob is tightened."""
    tokens = [{"name": "a", "size": "16px", "line_height": 1.4},
              {"name": "b", "size": "20px", "line_height": 1.4 + 1e-12}]
    assert rep_for({"g": tokens}, expect="nonincreasing")["findings"] == []
    assert laws(rep_for({"g": tokens}, expect="nonincreasing",
                        ratio_eps=0.0)) == ["M4"]


def test_advisory_boundaries_are_inclusive_and_knob_driven():
    at_ceiling = [{"name": "a", "size": "16px", "line_height": 2.0},
                  {"name": "b", "size": "20px", "line_height": 2.0}]
    assert rep_for({"g": at_ceiling})["findings"] == []
    assert laws(rep_for({"g": at_ceiling}, max_ratio=1.9)) == ["A1", "A1"]

    at_step = [{"name": "a", "size": "16px", "line_height": 1.2},
               {"name": "b", "size": "20px", "line_height": 1.45}]
    assert rep_for({"g": at_step})["findings"] == []
    assert laws(rep_for({"g": at_step}, max_ratio_step=0.2)) == ["A2"]


# ------------------------------------------------------------ resolution

@pytest.mark.parametrize("raw,expected", [
    ("16px", 16.0), ("1rem", 16.0), ("1.5em", 24.0), ("12pt", 16.0),
    ("150%", 24.0), (1.25, 1.25), (24, 24.0),
])
def test_size_units_resolve_to_px_at_a_16px_root(raw, expected):
    assert trm.resolve_size_px(raw, 16.0)[0] == pytest.approx(expected)


@pytest.mark.parametrize("raw", ["16", "auto", "normal", "1.2vw", "", "-4px",
                                 "0px", None, True, [], {"a": 1}])
def test_unresolvable_sizes_return_none_not_a_guess(raw):
    assert trm.resolve_size_px(raw, 16.0) is None


def test_line_height_units_resolve_against_the_rung_own_size():
    """CSS em/% line-height resolve against the element's OWN font-size, so
    1.5em at 32px is 48px — not 1.5 * root."""
    assert trm.resolve_line_height_px("1.5em", 32.0, 16.0)[0] == 48.0
    assert trm.resolve_line_height_px("150%", 32.0, 16.0)[0] == 48.0
    assert trm.resolve_line_height_px(1.5, 32.0, 16.0)[0] == 48.0
    assert trm.resolve_line_height_px("2rem", 32.0, 16.0)[0] == 32.0
    assert trm.resolve_line_height_px("48px", 32.0, 16.0)[0] == 48.0
    assert trm.resolve_line_height_px("normal", 32.0, 16.0) is None


def test_em_size_resolves_against_root_and_discloses_it():
    px, unit, note = trm.resolve_size_px("2em", 16.0)
    assert (px, unit) == (32.0, "em")
    assert "root-px" in note
    assert any("root-px" in n for n in
               rep_for({"g": [{"name": "a", "size": "2em", "line_height": 1.2},
                              {"name": "b", "size": "40px", "line_height": 1.2}]}
                       )["rungs"][0]["notes"])


def test_root_px_knob_changes_the_verdict_on_a_mixed_rem_px_ladder():
    """1rem (16px at root 16) below a 17px rung is clean; at root 20 the rem
    rung becomes 20px and the ladder INVERTS. A mixed-unit ladder's verdict is
    only as stable as the root it was graded at."""
    tokens = [{"name": "a", "size": "1rem", "line_height": 1.5},
              {"name": "b", "size": "17px", "line_height": 1.5}]
    assert rep_for({"g": tokens})["findings"] == []
    assert laws(rep_for({"g": tokens}, root_px=20.0)) == ["M1"]


def test_unresolvable_rung_is_an_error_and_never_a_silent_pass():
    rep = rep_for({"g": [{"name": "a", "size": "16px", "line_height": 1.5},
                         {"name": "b", "size": "20px", "line_height": "normal"}]})
    assert laws(rep) == ["U1"]
    assert rep["counts"]["resolvable_rungs"] == 1
    assert rep["ok"] is False


def test_unresolvable_rung_does_not_fabricate_pair_laws():
    """An ungraded rung must not appear as an M1 tie or an M2 reversal: pair
    laws run over resolvable neighbours only (a -> c here, never b)."""
    rep = rep_for({"g": [{"name": "a", "size": "16px", "line_height": 1.5},
                         {"name": "b", "size": "auto", "line_height": 1.4},
                         {"name": "c", "size": "12px", "line_height": 1.4}]})
    assert laws(rep) == ["M1", "U1"]
    m1 = [f for f in rep["findings"] if f["law"] == "M1"][0]
    assert m1["detail"]["prev"] == "a"  # graded a -> c, never through b
    assert not any(f["detail"].get("prev") == "b" for f in rep["findings"])


def test_token_field_aliases_are_accepted():
    rep = rep_for({"g": [{"name": "a", "fontSize": 16, "lineHeight": 1.5},
                         {"name": "b", "font_size": "20px",
                          "line_height": "28px"}]})
    assert rep["findings"] == []
    assert rep["rungs"][1]["ratio"] == pytest.approx(1.4)


# ------------------------------------------------------------ ladders

def test_ladders_are_graded_per_group_and_never_across_groups():
    """Two groups whose interleaved ratios would reverse must each stay clean:
    grading the whole list as one ladder would be a false M2."""
    tokens = [
        {"name": "d1", "group": "display", "size": "32px", "line_height": 1.2},
        {"name": "b1", "group": "body", "size": "16px", "line_height": 1.5},
        {"name": "d2", "group": "display", "size": "48px", "line_height": 1.1},
        {"name": "b2", "group": "body", "size": "20px", "line_height": 1.4},
    ]
    ladders = trm.group_ladders(tokens)
    rep = rep_for({g: [dict(t, group=None) for t in rungs]
                   for g, rungs in ladders.items()})
    assert rep["findings"] == []
    assert ladders == {"display": tokens[0:3:2], "body": tokens[1:4:2]}


def test_ungrouped_tokens_are_one_ladder_in_declared_order():
    tokens = [{"name": "a", "size": "16px", "line_height": 1.5},
              {"name": "b", "size": "20px", "line_height": 1.4}]
    ladders = trm.group_ladders(tokens)
    assert list(ladders) == ["__all__"]
    assert [t["name"] for t in ladders["__all__"]] == ["a", "b"]


def test_mixed_grouping_is_an_input_law_not_a_guess():
    with pytest.raises(trm.InputError):
        trm.group_ladders([{"name": "a", "group": "g", "size": "16px",
                            "line_height": 1.5},
                           {"name": "b", "size": "20px", "line_height": 1.4}])


def test_single_rung_group_is_graded_for_per_rung_laws_only():
    rep = rep_for({
        "g": [{"name": "solo", "size": "16px", "line_height": "12px"}],
        "h": [{"name": "pair-a", "size": "16px", "line_height": 1.5},
              {"name": "pair-b", "size": "20px", "line_height": 1.4}]})
    assert laws(rep) == ["M3"]


def test_duplicate_names_are_an_advisory_per_ladder_not_global():
    rep = rep_for({
        "a": [{"name": "dup", "size": "16px", "line_height": 1.5},
              {"name": "dup", "size": "20px", "line_height": 1.4}],
        "b": [{"name": "dup", "size": "16px", "line_height": 1.5},
              {"name": "other", "size": "20px", "line_height": 1.4}]})
    assert laws(rep) == ["A3"]
    assert rep["findings"][0]["group"] == "a"


# ------------------------------------------------------------ exit codes

def test_clean_ladder_is_rc0_and_strict_flips_an_advisory_only_run(tmp_path):
    clean = write_tokens(tmp_path, ladder(16, 1.5), name="clean.json")
    assert run_cli("--file", str(clean), "--quiet").returncode == 0

    advisory = write_tokens(tmp_path, [{"name": "a", "size": "16px",
                                        "line_height": 2.5},
                                       {"name": "b", "size": "20px",
                                        "line_height": 2.4}], name="adv.json")
    assert run_cli("--file", str(advisory), "--quiet").returncode == 0
    assert run_cli("--file", str(advisory), "--quiet",
                   "--strict-advisories").returncode == 1

    broken = write_tokens(tmp_path, [{"name": "a", "size": "16px",
                                      "line_height": 1.5},
                                     {"name": "b", "size": "16px",
                                      "line_height": 1.4}], name="broken.json")
    assert run_cli("--file", str(broken), "--quiet").returncode == 1


def test_input_laws_are_rc2(tmp_path):
    assert run_cli("--file", str(tmp_path / "nope.json"),
                   "--quiet").returncode == 2

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not json", encoding="utf-8")
    assert run_cli("--file", str(bad_json), "--quiet").returncode == 2

    no_tokens = tmp_path / "empty.json"
    no_tokens.write_text(json.dumps({"tokens": []}), encoding="utf-8")
    assert run_cli("--file", str(no_tokens), "--quiet").returncode == 2

    one_rung = write_tokens(tmp_path, [{"name": "a", "size": "16px",
                                        "line_height": 1.5}], name="one.json")
    assert run_cli("--file", str(one_rung), "--quiet").returncode == 2

    unnamed = write_tokens(tmp_path, [{"size": "16px", "line_height": 1.5},
                                      {"size": "20px", "line_height": 1.4}],
                           name="unnamed.json")
    assert run_cli("--file", str(unnamed), "--quiet").returncode == 2

    assert run_cli("--file", str(tmp_path), "--quiet").returncode == 2

    good = write_tokens(tmp_path, ladder(16, 1.5), name="good.json")
    for knob in (["--root-px", "0"], ["--min-ratio", "0"], ["--max-ratio", "-1"],
                 ["--max-ratio-step", "-0.1"], ["--size-eps", "-1"],
                 ["--ratio-eps", "-1"], ["--min-ratio", "3", "--max-ratio", "2"]):
        proc = run_cli("--file", str(good), "--quiet", *knob)
        assert proc.returncode == 2, knob


def test_boundary_law_is_rc3_and_never_echoes_the_offender(tmp_path):
    for arg in (str(tmp_path / "ZWork" / "tokens.json"),
                str(tmp_path / "192.168.1.20.json")):
        proc = run_cli("--file", arg, "--quiet")
        assert proc.returncode == 3
        assert "192.168" not in proc.stderr + proc.stdout

    banned = write_tokens(tmp_path, [{"name": "a", "size": "16px",
                                      "line_height": 1.5, "note": "nsfw"},
                                     {"name": "b", "size": "20px",
                                      "line_height": 1.4}], name="banned.json")
    proc = run_cli("--file", str(banned), "--quiet")
    assert proc.returncode == 3
    assert "nsfw" not in proc.stderr + proc.stdout


def test_banned_token_value_is_redacted_in_the_report_not_dropped():
    """A rung whose raw value trips the screen must still be reported, value
    withheld — dropping it would turn a refusal into a pass."""
    rep = rep_for({"g": [{"name": "a", "size": "16px", "line_height": "normal"},
                         {"name": "b", "size": "porn", "line_height": 1.4}]})
    u1 = [f for f in rep["findings"] if f["law"] == "U1"]
    assert len(u1) == 2
    assert any(f["detail"]["size_raw"] == "[redacted]" for f in u1)


# ------------------------------------------------------------ determinism

def test_two_runs_are_byte_identical(tmp_path):
    path = write_tokens(tmp_path, [
        {"name": "a", "group": "g", "size": "16px", "line_height": 1.5},
        {"name": "b", "group": "g", "size": "32px", "line_height": 1.25},
        {"name": "c", "group": "g", "size": "48px", "line_height": 1.35},
        {"name": "solo", "group": "h", "size": "14px", "line_height": "12px"},
    ])
    first, second = tmp_path / "1.json", tmp_path / "2.json"
    md1, md2 = tmp_path / "1.md", tmp_path / "2.md"
    run_cli("--file", str(path), "--json-out", str(first),
            "--md-out", str(md1), "--quiet")
    run_cli("--file", str(path), "--json-out", str(second),
            "--md-out", str(md2), "--quiet")
    assert first.read_bytes() == second.read_bytes()
    assert md1.read_bytes() == md2.read_bytes()


def test_committed_fixture_fires_every_law_and_leaves_clean_ladders_clean(tmp_path):
    path = (Path(__file__).resolve().parents[1]
            / "fixtures" / "typography-ratio-monotonic" / "tokens.json")
    out = tmp_path / "fixture.json"
    proc = run_cli("--file", str(path), "--json-out", str(out), "--quiet")
    assert proc.returncode == 1
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["counts"]["by_law"] == {"M1": 2, "M2": 1, "M3": 1, "M4": 0,
                                       "U1": 1, "A1": 1, "A2": 1, "A3": 1}
    groups = {f["group"] for f in rep["findings"]}
    assert groups == {"m1-size-tie", "m1-size-inversion", "m2-reversal",
                      "m3-below-em", "u1-unresolvable", "a1-ceiling",
                      "a2-step", "a3-duplicate"}
    assert all(not g.startswith("clean") for g in groups)

    strict_out = tmp_path / "strict.json"
    strict = run_cli("--file", str(path), "--json-out", str(strict_out),
                     "--quiet", "--expect", "nonincreasing")
    assert strict.returncode == 1
    assert json.loads(strict_out.read_text(encoding="utf-8"))[
        "counts"]["by_law"]["M4"] == 4
