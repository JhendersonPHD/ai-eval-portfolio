"""W376 (mm2) — motion_spec_reduced_motion_cli.py.

Offline, stdlib, no clock, no network. Laws are driven by the exact JSON that
should and should not fire them, including the three traps that make a
motion-token audit easy to fake:
  (a) the bezier midpoint is TIME, not the curve parameter t,
  (b) a reduce fallback can be present, matched and semantically wrong,
  (c) a duration legal in general is illegal once the role is known.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURE = ROOT / "fixtures" / "motion-spec-reduced-motion" / "motion-spec.json"
sys.path.insert(0, str(SCRIPTS))

import motion_spec_reduced_motion_cli as tool  # noqa: E402


def write_spec(tmp_path, doc, name="spec.json"):
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def run(tmp_path, *argv):
    cp = subprocess.run(
        [sys.executable, str(SCRIPTS / "motion_spec_reduced_motion_cli.py"),
         *argv],
        capture_output=True, text=True, cwd=str(tmp_path))
    return cp.returncode, cp.stdout, cp.stderr


EASINGS = [{"name": "standard", "curve": "cubic-bezier(0.2, 0, 0, 1)"},
           {"name": "springy", "curve": "cubic-bezier(0.34, 1.56, 0.64, 1)"}]


def entry(**kw):
    """One animation entry: spec() body without the document wrapper."""
    base = {"name": "x", "role": "entrance", "duration_ms": 200,
            "easing": "ease-out",
            "reduced": {"duration_ms": 0, "end_state": {"opacity": 1}}}
    base.update(kw)
    for k, v in list(base.items()):
        if v is None:
            base.pop(k)
    return base


def spec(**kw):
    return {"name": "t", "easings": EASINGS, "animations": [entry(**kw)]}


def laws(report):
    out = {}
    for f in report["findings"]:
        out.setdefault(f["law"], []).append(f["token"])
    return out


# ------------------------------------------------------- easing mathematics

def test_progress_uses_time_not_parameter():
    """(0.9,0,0.9,1) is the discriminating curve: y(0.5)=0.5 IN PARAMETER, but
    x(0.5)=0.8, so at 50% of TIME the progress is 0.141. Sampling t would report
    0.500 and credit a hard ramp as symmetric — the bisection is the only way
    the shape law sees the truth."""
    assert tool.bezier_progress((0.0, 0.0, 1.0, 1.0)) == pytest.approx(0.5)
    assert tool.bezier_progress((0.42, 0.0, 1.0, 1.0)) < 0.4
    assert tool.bezier_progress((0.0, 0.0, 0.58, 1.0)) > 0.6
    assert tool.bezier_y((0.9, 0.0, 0.9, 1.0), 0.5) == pytest.approx(0.5)
    assert tool.bezier_x((0.9, 0.0, 0.9, 1.0), 0.5) == pytest.approx(0.8)
    assert tool.bezier_progress((0.9, 0.0, 0.9, 1.0)) == pytest.approx(
        0.14082, abs=1e-4)


def test_material_curves_get_their_documented_shapes():
    assert tool.shape_of(tool.bezier_progress((0.05, 0.7, 0.1, 1.0)), 0.02) \
        == "front-loaded"
    assert tool.shape_of(tool.bezier_progress((0.3, 0.0, 0.8, 0.15)), 0.02) \
        == "back-loaded"
    assert tool.shape_of(tool.bezier_progress((0.3, 0.0, 1.0, 1.0)), 0.02) \
        == "back-loaded"
    assert tool.shape_of(tool.bezier_progress((0.42, 0.0, 0.58, 1.0)), 0.02) \
        == "symmetric"


def test_eps_widens_the_symmetric_band():
    p = tool.bezier_progress((0.3, 0.0, 1.0, 1.0))  # ease-in 0.3154
    assert tool.shape_of(p, 0.02) == "back-loaded"
    assert tool.shape_of(p, 0.7) == "symmetric"


def test_overshoot_only_possible_in_y():
    assert tool.bezier_overshoot((0.34, 1.56, 0.64, 1.0)) is True
    assert tool.bezier_overshoot((0.25, 0.1, 0.25, 1.0)) is False


def test_x_control_point_outside_unit_interval_is_unresolvable():
    eas, why = tool.resolve_easing("cubic-bezier(1.5, 0, 0, 1)", {})
    assert eas is None and "outside [0,1]" in why
    # y1 may exceed 1 (css-easing-1 2.2) — overshoot is legal
    eas, _ = tool.resolve_easing("cubic-bezier(0.34, 1.56, 0.64, 1)", {})
    assert eas is not None and eas["overshoot"] is True


# ----------------------------------------------------------------- S1 shape

def test_s1_fires_when_entrance_uses_an_accelerate_curve(tmp_path):
    out = write_spec(tmp_path, spec(easing="cubic-bezier(0.3,0,0.8,0.15)"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "S1"


def test_s1_fires_when_exit_uses_a_decelerate_curve(tmp_path):
    out = write_spec(tmp_path, spec(role="exit", duration_ms=200,
                                    easing="cubic-bezier(0.05,0.7,0.1,1)"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "S1"


def test_s1_exempts_symmetric_and_stepped_curves(tmp_path):
    out = write_spec(tmp_path, spec(easing="cubic-bezier(0.42,0,0.58,1)"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0
    out2 = write_spec(tmp_path, spec(easing="steps(4, jump-none)"), "b.json")
    rc2, _, _ = run(tmp_path, "--file", str(out2))
    assert rc2 == 0
    _, rep = _load(tmp_path, out2)
    assert rep["counts"]["stepped_easing_exempt"] == 1


def test_s1_token_and_raw_curve_agree(tmp_path):
    """A named token resolves to the same verdict as its definition spelled out:
    the law grades the curve, never the marketing name."""
    tok = {"easings": [{"name": "swoop",
                        "curve": "cubic-bezier(0.3,0,0.8,0.15)"}],
           "animations": [entry(easing="swoop")]}
    raw = spec(easing="cubic-bezier(0.3,0,0.8,0.15)")
    a = write_spec(tmp_path, tok, "a.json")
    b = write_spec(tmp_path, raw, "b.json")
    _load(tmp_path, a)
    _, ra = _load(tmp_path, a)
    _, rb = _load(tmp_path, b)
    assert [f["law"] for f in ra["findings"]] == ["S1"] == \
        [f["law"] for f in rb["findings"]]
    assert ra["entries"][0]["easing_kind"] == "token"
    assert rb["entries"][0]["easing_kind"] == "bezier"


def test_unknown_easing_token_is_never_a_silent_pass(tmp_path):
    out = write_spec(tmp_path, spec(easing="gentle-swoop"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "U1"


def test_steps_shape_regex_rejects_bad_forms():
    assert tool.resolve_easing("steps(4)", {})[0]["kind"] == "stepped"
    assert tool.resolve_easing("cubic-bezier(0.2, 0.7)", {})[0] is None
    assert tool.resolve_easing("cubic-bezier(a,0,0,1)", {})[0] is None
    assert tool.resolve_easing(42, {})[0] is None


# ------------------------------------------------------------------ S2 caps

def test_same_duration_different_role_different_verdict(tmp_path):
    """450ms is inside Material's long band and legal as an entrance; as a micro
    interaction it is 2.25x over the short4 budget. One global cap cannot see
    this, which is the whole reason the tool exists."""
    out = write_spec(tmp_path, spec(role="micro", duration_ms=450))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "S2"
    assert rep["findings"][0]["message"].count("450") == 1
    good = write_spec(tmp_path, spec(role="entrance", duration_ms=450), "g.json")
    rc2, _, _ = run(tmp_path, "--file", str(good))
    assert rc2 == 0


def test_role_caps_are_independent_knobs(tmp_path):
    out = write_spec(tmp_path, spec(role="exit", duration_ms=450,
                                    easing="ease-in"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert {f["law"] for f in rep["findings"]} == {"S2"}  # 450 > exit cap 400
    rc2, _, _ = run(tmp_path, "--file", str(out), "--cap-exit", "600")
    assert rc2 == 0


def test_loop_and_ambient_are_uncapped_until_asked(tmp_path):
    doc = spec(name="amb", role="ambient", duration_ms=4000,
               iteration="infinite", easing="linear",
               properties=["background-position"],
               reduced={"iteration": 1, "duration_ms": 0})
    out = write_spec(tmp_path, doc)
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0
    rc2, _, _ = run(tmp_path, "--file", str(out), "--cap-ambient", "1000")
    assert rc2 == 1
    _, rep = _load(tmp_path, out)
    rc3, _, _ = run(tmp_path, "--file", str(out), "--cap-ambient", "1000")
    assert rc3 == 1


def test_time_units_and_dtcg_boxes_are_accepted(tmp_path):
    out = write_spec(tmp_path, spec(duration_ms={"$value": "150ms"},
                                    delay_ms="0.05s"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0
    _, rep = _load(tmp_path, out)
    assert rep["entries"][0]["duration_ms"] == 150.0
    assert rep["entries"][0]["delay_ms"] == 50.0


def test_bare_number_is_milliseconds_not_seconds(tmp_path):
    out = write_spec(tmp_path, spec(duration_ms=400))
    _, rep = _load(tmp_path, out)
    assert rep["entries"][0]["duration_ms"] == 400.0


def test_unparseable_duration_is_a_finding_not_a_default(tmp_path):
    out = write_spec(tmp_path, spec(duration_ms="snappy"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "U1"
    assert rep["entries"][0]["resolvable"] is False


# ------------------------------------------------------------- S3 loops

def test_loop_without_fallback_fires(tmp_path):
    out = write_spec(tmp_path, spec(role="loop", duration_ms=900,
                                    iteration="infinite", easing="linear",
                                    reduced=None))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "S3"


def test_fallback_that_keeps_infinite_fires(tmp_path):
    out = write_spec(tmp_path, spec(role="loop", duration_ms=900,
                                    iteration="infinite", easing="linear",
                                    reduced={"iteration": "infinite"}))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "S3"


def test_near_zero_duration_trap_fires(tmp_path):
    """A 0.01ms reduce duration LOOKS like a stop and still repeats forever:
    duration->0 is not iteration->1. This is the law a duration-only auditor
    passes."""
    out = write_spec(tmp_path, spec(role="loop", duration_ms=1200,
                                    iteration="infinite",
                                    easing="ease-in-out",
                                    reduced={"duration_ms": 0.01}))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "S3"
    assert "infinite" in rep["findings"][0]["message"]


def test_genuine_loop_stop_passes(tmp_path):
    for red in ({"iteration": 1, "end_state": {"transform": "none"}},
                {"iteration": 0, "end_state": {"transform": "none"}},
                {"animation": "none", "end_state": {"transform": "none"}},
                {"duration_ms": 0, "end_state": {"transform": "none"}}):
        out = write_spec(tmp_path, spec(role="loop", duration_ms=900,
                                       iteration="infinite", easing="linear",
                                       properties=["transform"], reduced=red),
                        "ok.json")
        rc, _, err = run(tmp_path, "--file", str(out))
        assert rc == 0, (red, err)


def test_iterated_motion_does_not_need_loop_law(tmp_path):
    out = write_spec(tmp_path, spec(role="micro", duration_ms=150,
                                    iteration=3, easing="standard"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0
    _, rep = _load(tmp_path, out)
    assert "S3" not in laws(rep)


# ---------------------------------------------------- S4 latency bound

def test_delay_counts_toward_the_response_bound(tmp_path):
    """150ms of animation is fine; 900ms of delay in front of it is not — the
    user waited over a second for feedback. W323's --max-total is a global
    stylesheet budget, not this per-role interactive bound."""
    out = write_spec(tmp_path, spec(role="interactive", duration_ms=150,
                                    delay_ms="0.9s", easing="standard"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    s4 = [f for f in rep["findings"] if f["law"] == "S4"]
    assert s4 and "1050" in s4[0]["message"]


def test_s4_knob_moves_the_bound(tmp_path):
    out = write_spec(tmp_path, spec(role="entrance", duration_ms=600,
                                    easing="ease-out"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1  # S2 (600 > 500) and S4 is NOT triggered (600 < 1000)
    _, rep = _load(tmp_path, out)
    assert {f["law"] for f in rep["findings"]} == {"S2"}
    rc2, _, _ = run(tmp_path, "--file", str(out), "--responsive-ms", "500")
    assert rc2 == 1
    _, rep2 = _load(tmp_path, out, "--responsive-ms", "500")
    assert laws(rep2).get("S4")                       # tightened bound fires
    rc3, _, _ = run(tmp_path, "--file", str(out), "--responsive-ms", "500",
                    "--cap-entrance", "900")
    assert rc3 == 1
    _, rep3 = _load(tmp_path, out, "--responsive-ms", "500",
                    "--cap-entrance", "900")
    assert [f["law"] for f in rep3["findings"]] == ["S4"]


def test_loop_roles_are_exempt_from_the_input_bound(tmp_path):
    out = write_spec(tmp_path, spec(name="amb", role="ambient",
                                    duration_ms=4000, iteration="infinite",
                                    easing="linear", reduced={"iteration": 1,
                                    "duration_ms": 0}))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0


def test_a4_advisory_between_the_two_bounds(tmp_path):
    """200ms of onset lag on a 300ms exit: past the 100ms instantaneous window
    (A4), inside the 1000ms hard bound (no S4). Advisory alone is rc 0 unless
    --strict-advisories."""
    out = write_spec(tmp_path, spec(role="exit", duration_ms=300,
                                    delay_ms=200, easing="ease-in"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0
    _, rep = _load(tmp_path, out)
    assert [f["law"] for f in rep["findings"]] == ["A4"]
    rc2, _, _ = run(tmp_path, "--file", str(out), "--strict-advisories")
    assert rc2 == 1


# -------------------------------------------------------- S5 state loss

def test_stopping_without_end_state_fires(tmp_path):
    out = write_spec(tmp_path, spec(duration_ms=400, easing="springy",
                                    properties=["opacity", "transform"],
                                    reduced={"animation": "none"}))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert "S5" in laws(rep)
    assert "opacity" in rep["findings"][0]["message"]


def test_end_state_that_stays_invisible_fires(tmp_path):
    out = write_spec(tmp_path, spec(duration_ms=150, properties=["opacity"],
                                    reduced={"duration_ms": 0,
                                             "end_state": {"opacity": 0}}))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert [f["law"] for f in rep["findings"]] == ["S5"]


def test_declared_visible_end_state_passes(tmp_path):
    out = write_spec(tmp_path, spec(duration_ms=400,
                                    properties=["opacity", "transform"],
                                    reduced={"animation": "none",
                                             "end_state": {"opacity": 1,
                                                           "transform": "none"}}))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0
    out2 = write_spec(tmp_path, spec(duration_ms=400,
                                     properties=["opacity"],
                                     reduced={"duration_ms": 0,
                                              "visible": True}), "v.json")
    rc2, _, _ = run(tmp_path, "--file", str(out2))
    assert rc2 == 0


def test_stop_for_non_moving_properties_needs_no_end_state(tmp_path):
    out = write_spec(tmp_path, spec(name="sh", role="ambient",
                                    duration_ms=3000, iteration="infinite",
                                    easing="linear",
                                    properties=["background-position"],
                                    reduced={"iteration": 1}))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0


def test_motion_that_only_recolours_has_no_hidden_base(tmp_path):
    out = write_spec(tmp_path, spec(properties=["background-color"],
                                    reduced={"animation": "none"}))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0


# ------------------------------------------------------------- S6 role

def test_missing_role_fires_and_blocks_other_laws(tmp_path):
    out = write_spec(tmp_path, spec(duration_ms=4000, role=None))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert [f["law"] for f in rep["findings"]] == ["S6"]


def test_unknown_role_word_fires(tmp_path):
    out = write_spec(tmp_path, spec(role="notification"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "S6"
    assert "notification" in rep["findings"][0]["message"]


def test_role_is_case_insensitive(tmp_path):
    out = write_spec(tmp_path, spec(role="Entrance"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0


# -------------------------------------------------------------- U1 fields

def test_missing_easing_is_a_finding(tmp_path):
    out = write_spec(tmp_path, spec(easing=None))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "U1"


def test_zero_duration_for_a_moving_role(tmp_path):
    out = write_spec(tmp_path, spec(duration_ms=0))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "U1"


def test_iteration_must_be_positive_or_infinite(tmp_path):
    for bad in (-2, 0, "lots", True):
        out = write_spec(tmp_path, spec(iteration=bad), "i.json")
        rc, _, _ = run(tmp_path, "--file", str(out))
        assert rc == 1, bad
        _, rep = _load(tmp_path, out)
        assert rep["findings"][0]["law"] == "U1", bad


def test_reduced_must_be_an_object(tmp_path):
    out = write_spec(tmp_path, spec(reduced="turn it down a bit"))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 1
    _, rep = _load(tmp_path, out)
    assert rep["findings"][0]["law"] == "U1"
    assert rep["entries"][0]["reduced"] == "invalid"


# ------------------------------------------------------------- advisories

def test_duplicate_names_are_advisory(tmp_path):
    doc = {"animations": [entry(name="a"), entry(name="a", role="exit",
                                                 duration_ms=200,
                                                 easing="ease-in")]}
    out = write_spec(tmp_path, doc)
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0
    _, rep = _load(tmp_path, out)
    assert "A1" in laws(rep)


def test_aliased_easing_tokens_are_advisory(tmp_path):
    doc = {"easings": [{"name": "decel", "curve": "cubic-bezier(0.05,0.7,0.1,1)"},
                       {"name": "decel-legacy",
                        "curve": "cubic-bezier(0.05, 0.7, 0.1, 1)"}],
           "animations": [entry(easing="decel")]}
    out = write_spec(tmp_path, doc)
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0
    _, rep = _load(tmp_path, out)
    assert "A2" in laws(rep)


def test_overshoot_on_short_motion_is_advisory_only(tmp_path):
    short = write_spec(tmp_path, spec(duration_ms=150, easing="springy"),
                       "s.json")
    rc, _, _ = run(tmp_path, "--file", str(short))
    assert rc == 0
    _, rep = _load(tmp_path, short)
    assert [f["law"] for f in rep["findings"]] == ["A3"]
    long_ = write_spec(tmp_path, spec(duration_ms=600, easing="springy",
                                      role="expressive"), "l.json")
    rc2, _, _ = run(tmp_path, "--file", str(long_))
    assert rc2 == 0
    _, rep2 = _load(tmp_path, long_)
    assert rep2["findings"] == []


def test_absent_fallback_for_steady_motion_is_advisory(tmp_path):
    """WCAG requires no per-transition reduction, so absence is a gap. S3 keeps
    the looping class as an ERROR — the two severities are the design."""
    out = write_spec(tmp_path, spec(role="expressive", duration_ms=900,
                                    easing="standard", reduced=None))
    rc, _, _ = run(tmp_path, "--file", str(out))
    assert rc == 0
    _, rep = _load(tmp_path, out)
    assert [f["law"] for f in rep["findings"]] == ["A5"]


# ---------------------------------------------------------- file selection


def test_fixture_hits_all_twelve_laws(tmp_path):
    j = tmp_path / "rep.json"
    rc, _, _ = run(tmp_path, "--file", str(FIXTURE), "--json-out", str(j),
                   "--quiet")
    assert rc == 1
    rep = json.loads(j.read_text())
    hit = set(laws(rep))
    assert {"S1", "S2", "S3", "S4", "S5", "S6", "U1",
            "A1", "A2", "A3", "A4", "A5"} <= hit, sorted(hit)
    assert rep["counts"]["files"] == 1
    assert rep["counts"]["animations"] == 24
    assert rep["ok"] is False


def test_root_skips_json_that_is_not_a_motion_spec(tmp_path):
    (tmp_path / "noise.json").write_text(json.dumps({"users": [1, 2]}))
    (tmp_path / "broken.json").write_text("{not json")
    write_spec(tmp_path, spec(), "real.json")
    rc, _, _ = run(tmp_path, "--root", str(tmp_path))
    assert rc == 0
    j = tmp_path / "r.json"
    run(tmp_path, "--root", str(tmp_path), "--json-out", str(j), "--quiet")
    rep = json.loads(j.read_text())
    assert rep["counts"]["files"] == 1
    assert rep["counts"]["skipped_not_motion"] == 2


def test_named_file_that_is_not_a_spec_is_rc2(tmp_path):
    p = tmp_path / "noise.json"
    p.write_text(json.dumps({"users": []}))
    rc, _, err = run(tmp_path, "--file", str(p))
    assert rc == 2
    assert "animations list" in err


def test_named_file_with_bad_json_is_rc2(tmp_path):
    p = tmp_path / "broken.json"
    p.write_text("{not json")
    rc, _, err = run(tmp_path, "--file", str(p))
    assert rc == 2


def test_entry_without_name_is_rc2(tmp_path):
    doc = {"animations": [{"role": "entrance", "duration_ms": 200,
                           "easing": "ease-out"}]}
    out = write_spec(tmp_path, doc)
    rc, _, err = run(tmp_path, "--file", str(out))
    assert rc == 2
    assert "no name" in err


def test_no_input_is_rc2(tmp_path):
    rc, _, err = run(tmp_path)
    assert rc == 2 and err.strip()


def test_missing_root_is_rc2(tmp_path):
    rc, _, err = run(tmp_path, "--root", str(tmp_path / "nope"))
    assert rc == 2


def test_bad_knob_is_rc2(tmp_path):
    out = write_spec(tmp_path, spec())
    rc, _, err = run(tmp_path, "--file", str(out), "--cap-entrance", "0")
    assert rc == 2
    rc2, _, err2 = run(tmp_path, "--file", str(out), "--shape-eps", "0.9")
    assert rc2 == 2
    rc3, _, _ = run(tmp_path, "--file", str(out), "--responsive-ms", "-1")
    assert rc3 == 2


# ------------------------------------------------------------- boundaries

def test_protected_tree_is_refused_before_reading(tmp_path):
    rc, _, err = run(tmp_path, "--root", "/home/jonathon/ZWork")
    assert rc == 3
    assert "protected" in err


def test_raw_lan_literal_in_a_spec_is_rc3(tmp_path):
    p = tmp_path / "lan.json"
    p.write_text(json.dumps(spec()) + ',"host":"192.168.1.20"')
    rc, _, err = run(tmp_path, "--file", str(p))
    assert rc == 3
    assert "192.168" not in err  # the value is never echoed


def test_banned_vocabulary_is_redacted(tmp_path):
    p = tmp_path / "bad.json"
    doc = spec()
    doc["animations"][0]["name"] = "adult-reveal"
    p.write_text(json.dumps(doc))
    rc, _, err = run(tmp_path, "--file", str(p))
    assert rc == 3
    assert "[redacted]" in err
    assert "adult" not in err.lower()


def test_output_path_into_protected_tree_is_rc3(tmp_path):
    out = write_spec(tmp_path, spec())
    rc, _, err = run(tmp_path, "--file", str(out), "--json-out",
                     "/home/jonathon/ZWork/x.json")
    assert rc == 3


def test_public_ip_is_not_treated_as_lan(tmp_path):
    p = tmp_path / "pub.json"
    doc = spec()
    doc["credits"] = "docs.example 8.8.8.8"
    p.write_text(json.dumps(doc))
    rc, _, _ = run(tmp_path, "--file", str(p))
    assert rc == 0


# ------------------------------------------------------------ determinism

def test_double_run_is_byte_identical(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    ma, mb = tmp_path / "a.md", tmp_path / "b.md"
    for j, m in ((a, ma), (b, mb)):
        rc, _, _ = run(tmp_path, "--file", str(FIXTURE), "--json-out", str(j),
                       "--md-out", str(m), "--quiet")
        assert rc == 1
    assert a.read_bytes() == b.read_bytes()
    assert ma.read_bytes() == mb.read_bytes()


def test_findings_are_ordered_not_dict_ordered(tmp_path):
    j = tmp_path / "s.json"
    run(tmp_path, "--file", str(FIXTURE), "--json-out", str(j), "--quiet")
    rep = json.loads(j.read_text())
    keys = [(f["law"], f["group"], f["token"]) for f in rep["findings"]]
    assert keys == sorted(keys)


def test_knobs_are_recorded_in_the_report(tmp_path):
    j = tmp_path / "s.json"
    run(tmp_path, "--file", str(FIXTURE), "--json-out", str(j), "--quiet",
        "--cap-exit", "350", "--strict-advisories")
    rep = json.loads(j.read_text())
    assert rep["knobs"]["cap_exit"] == 350.0
    assert rep["knobs"]["cap_loop"] is None
    assert rep["knobs"]["strict_advisories"] is True
    assert rep["schema"] == tool.SCHEMA


def test_explain_and_help_exit_zero(tmp_path):
    rc, out, _ = run(tmp_path, "--explain", "S3")
    assert rc == 0 and "loop" in out.lower()
    rc2, out2, _ = run(tmp_path, "--help")
    assert rc2 == 0 and "--cap-entrance" in out2


# ------------------------------------------------- unit: value coercion

def test_as_ms_never_guesses_a_unit():
    assert tool.as_ms(450) == (450.0, "")
    assert tool.as_ms("0.45s")[0] == pytest.approx(450.0)
    assert tool.as_ms("450")[0] == 450.0
    assert tool.as_ms(None)[0] is None
    assert tool.as_ms(True)[0] is None
    assert tool.as_ms("fast")[0] is None
    assert tool.as_ms([1])[0] is None
    assert tool.as_ms({"$value": 250})[0] == 250.0


def test_as_iteration_accepts_counts_and_infinite():
    assert tool.as_iteration("infinite")[0] == "infinite"
    assert tool.as_iteration(3)[0] == 3
    assert tool.as_iteration("2.5")[0] == 2.5
    assert tool.as_iteration("3")[0] == 3
    assert tool.as_iteration(0)[0] is None
    assert tool.as_iteration(None)[0] is None


def test_reduced_stop_forms_all_recognised():
    assert tool.reduced_declares_stop({"duration_ms": 0}) is True
    assert tool.reduced_declares_stop({"duration": "0s"}) is True
    assert tool.reduced_declares_stop({"iteration": 0}) is True
    assert tool.reduced_declares_stop({"animation": "none"}) is True
    assert tool.reduced_declares_stop({"stop": True}) is True
    assert tool.reduced_declares_stop({"duration_ms": 200}) is False
    assert tool.reduced_declares_stop({"iteration": "infinite"}) is False


def test_moving_props_detects_hidden_base_styles():
    assert tool.moving_props({"properties": ["opacity", "color"]}) == ["opacity"]
    assert tool.moving_props({"properties": "transform"}) == ["transform"]
    assert tool.moving_props({"properties": ["color"]}) == []
    assert tool.moving_props({}) == []
    assert tool.moving_props({"properties": 4}) == []


def _load(tmp_path, path, *extra):
    j = tmp_path / "out.json"
    run(tmp_path, "--file", str(path), "--json-out", str(j), "--quiet", *extra)
    return j, json.loads(j.read_text())

