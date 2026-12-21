"""Wave 78 pins — tools/flakiness_variance.py.

Targeted pytest coverage for the offline flakiness & variance detector:
the Codex-paper unbiased pass@k estimator (hand-checkables), flip counting,
the UNSTABLE law (0 < c < n), the inclusive [0.25, 0.75] high-variance band
boundaries, the live synthetic census (flips, pass@k map, suite sample
variance ddof=1 vs population), deterministic JSON, SVG accessibility laws
(role/aria-labelledby, shape-not-colour encoding counts, direct UNSTABLE
annotations), and the CLI/artifact contract on tmp_path.
"""
import importlib.util
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "flakiness_variance.py"


def _load():
    spec = importlib.util.spec_from_file_location("flakiness_variance", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FV = _load()
SUMMARY = FV.build_summary()
SVG = FV.render_svg()
CASES = {name: outcomes for name, outcomes in FV.SYNTHETIC_CASES}


def _stats(name):
    return FV.case_stats(name, CASES[name])


# ----------------------------------------------------------- pass@k maths


def test_pass_at_k_hand_checkables():
    # Chen et al. 2021 unbiased estimator: 1 - C(n-c,k)/C(n,k)
    assert FV.pass_at_k(6, 6, 3) == 1.0            # C(0,3)=0
    assert FV.pass_at_k(6, 0, 3) == 0.0            # C(6,3)/C(6,3)=1
    assert FV.pass_at_k(6, 3, 3) == pytest.approx(0.95)   # 1 - C(3,3)/C(6,3)
    assert FV.pass_at_k(6, 1, 3) == pytest.approx(0.5)    # 1 - C(5,3)/C(6,3)
    assert FV.pass_at_k(6, 4, 3) == 1.0            # C(2,3)=0
    assert FV.pass_at_k(6, 4, 1) == pytest.approx(4 / 6)  # pass@1 == rate
    assert FV.pass_at_k(2, 1, 5) == 1.0            # k > n guard (C(1,5)=0)
    assert FV.pass_at_k(6, 0, 0) == 0.0            # k=0 law
    assert FV.pass_at_k(0, 0, 3) == 0.0            # empty census
    assert FV.pass_at_k(6, 9, 3) == 1.0            # c > n clamp


def test_flip_count():
    assert FV.flip_count(CASES["flaky-regex"]) == 5      # PFPFPF
    assert FV.flip_count(CASES["cold-start"]) == 1       # FFPPPP
    assert FV.flip_count(CASES["latency-budget"]) == 3   # PPFPPF
    assert FV.flip_count(CASES["schema-drift"]) == 2     # FPPPPF
    assert FV.flip_count(CASES["golden-harness"]) == 0   # PPPPPP
    assert FV.flip_count("PPPPFF") == 1                  # single monotone break


# ------------------------------------------------------------ unstable law


def test_unstable_iff_zero_lt_c_lt_n():
    unstable = {r["name"] for r in SUMMARY["cases"] if r["unstable"]}
    assert unstable == {"cold-start", "flaky-regex", "timeout-judge",
                        "nearly-stable", "latency-budget", "schema-drift",
                        "judge-degenerate"}
    assert not _stats("golden-harness")["unstable"]   # c == n
    assert not _stats("always-fail")["unstable"]      # c == 0
    assert SUMMARY["counts"] == {"unstable": 7, "high_variance": 4, "stable": 3}


def test_high_variance_band_is_inclusive():
    assert FV.case_stats("lo-edge", "PFFF")["high_variance"]    # rate 0.25
    assert FV.case_stats("hi-edge", "PPPF")["high_variance"]    # rate 0.75
    assert FV.case_stats("mid", "PPFF")["high_variance"]        # rate 0.5
    assert not FV.case_stats("below", "FFFFFP")["high_variance"]  # 1/6
    assert not FV.case_stats("above", "PPPPPF")["high_variance"]  # 5/6
    assert SUMMARY["high_variance_cases"] == ["cold-start", "flaky-regex",
                                              "latency-budget", "schema-drift"]


# ------------------------------------------------------------------ census


def test_live_census_flips_and_pass_at_k():
    assert {n: _stats(n)["flips"] for n in CASES} == {
        "golden-harness": 0, "edge-unicode": 0, "always-fail": 0,
        "cold-start": 1, "flaky-regex": 5, "timeout-judge": 1,
        "nearly-stable": 1, "latency-budget": 3, "schema-drift": 2,
        "judge-degenerate": 1}
    p3k = {n: round(_stats(n)["pass_at_k"], 4) for n in CASES}
    assert p3k == {"golden-harness": 1.0, "edge-unicode": 1.0,
                   "always-fail": 0.0, "cold-start": 1.0, "flaky-regex": 0.95,
                   "timeout-judge": 0.5, "nearly-stable": 1.0,
                   "latency-budget": 1.0, "schema-drift": 1.0,
                   "judge-degenerate": 1.0}


def test_suite_stats_sample_variance_law():
    su = SUMMARY["suite"]
    assert su["run_pass_rates"] == pytest.approx([0.6, 0.6, 0.7, 0.7, 0.8, 0.4])
    assert su["mean_run_pass_rate"] == pytest.approx(38 / 60)
    # ddof=1 SAMPLE variance 0.018667 — the population variance (0.015556)
    # would pass a <= check but NOT this pin; the two are distinguished.
    assert su["variance_run_pass_rate"] == pytest.approx(0.018667, abs=1e-5)
    assert su["mean_pass_at_1"] == pytest.approx(38 / 60)
    assert su["mean_pass_at_k"] == pytest.approx(0.845)
    # full-grid invariant: mean over columns == mean over rows
    assert su["mean_run_pass_rate"] == pytest.approx(su["mean_pass_at_1"])


def test_summary_schema_and_determinism():
    assert SUMMARY["schema"] == "l3-portfolio/flakiness-variance/v1"
    assert set(SUMMARY) >= {"census", "counts", "unstable_cases",
                            "high_variance_cases", "cases", "suite", "laws",
                            "variance_band", "k"}
    assert SUMMARY["k"] == 3 and SUMMARY["variance_band"] == [0.25, 0.75]
    assert SUMMARY["census"] == {"cases": 10, "runs": 6}
    a = json.dumps(FV.build_summary(), indent=2, sort_keys=True,
                   ensure_ascii=False)
    b = json.dumps(FV.build_summary(), indent=2, sort_keys=True,
                   ensure_ascii=False)
    assert a == b  # no clock, no RNG in the envelope


# -------------------------------------------------------------------- SVG


def test_svg_accessibility_laws():
    assert 'role="img"' in SVG
    assert 'aria-labelledby="flakiness-title flakiness-desc"' in SVG
    assert '<title id="flakiness-title">' in SVG
    assert '<desc id="flakiness-desc">' in SVG
    desc = re.search(r'<desc id="flakiness-desc">(.*?)</desc>', SVG, re.S).group(1)
    for name in SUMMARY["unstable_cases"]:
        assert name in desc


def test_svg_shape_encodes_outcome_not_colour():
    total_pass = sum(o.count("P") for o in CASES.values())   # 38
    total_fail = sum(o.count("F") for o in CASES.values())   # 22
    assert SVG.count('r="5.5"') == total_pass                # pass circles
    assert SVG.count('width="11"') == total_fail             # fail squares
    assert SVG.count('r="6"') == 1                           # legend swatch
    assert SVG.count('width="9"') == 1                       # legend swatch


def test_svg_direct_annotations():
    assert "1 flip" in SVG and "1 flips" not in SVG  # singular law
    assert "cold-start" in SVG
    assert "5 flips" in SVG                      # flaky-regex plural form
    # per-cell tooltips name case + run + outcome
    assert "flaky-regex run 2: fail" in SVG
    assert "golden-harness run 1: pass" in SVG


def test_svg_render_is_deterministic():
    assert FV.render_svg() == FV.render_svg()


# -------------------------------------------------------------- artifacts


def test_write_artifacts_roundtrip(tmp_path):
    paths = FV.write_artifacts(tmp_path / "run")
    assert paths["json"].exists() and paths["svg"].exists()
    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert payload["schema"] == FV.SCHEMA
    assert paths["svg"].read_text(encoding="utf-8") == SVG
    again = FV.write_artifacts(tmp_path / "run")
    assert again["svg"].read_bytes() == paths["svg"].read_bytes()
    assert again["json"].read_bytes() == paths["json"].read_bytes()


def test_main_cli(tmp_path, capsys):
    rc = FV.main(["--out-dir", str(tmp_path / "cli")])
    assert rc == 0
    assert (tmp_path / "cli" / "flakiness_summary.json").exists()
    assert (tmp_path / "cli" / "flakiness_report.svg").exists()
    out = capsys.readouterr().out
    assert "FLAKINESS: cases=10 runs=6 k=3" in out
    assert "unstable=7 high_variance=4" in out

    rc = FV.main(["--out-dir", str(tmp_path / "cli"), "--json"])
    assert rc == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["schema"] == FV.SCHEMA
    assert FV.RUN_DIR == REPO / "runs" / "flakiness-variance"