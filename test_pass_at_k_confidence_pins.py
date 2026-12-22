#!/usr/bin/env python3
"""Root pins for tools/pass_at_k_confidence_svg.py (wave 190).

Deepened successor of the wave-188 pass@k curve tool: same estimator and
contributing-problem mean law, PLUS a 95% confidence band (CI_Z=1.96,
ddof=1, N<2 -> SE=0.0 degenerate law), an elbow k* marker (largest k>=2
whose marginal gain >= --elbow percentage points), and a --check drift
mode. Values pinned below were verified against a live run on
tools/pass_at_k_confidence_example.json (6 problems, n=4..20).

Run: python3 -m pytest test_pass_at_k_confidence_pins.py
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "pass_at_k_confidence_svg.py"
EXAMPLE = REPO / "tools" / "pass_at_k_confidence_example.json"
DOGFOOD_OUT = REPO / "runs" / "pass-at-k-confidence"


def load_tool():
    spec = importlib.util.spec_from_file_location(
        "pass_at_k_confidence_svg", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_cli(*args, cwd=REPO):
    return subprocess.run(
        [sys.executable, str(TOOL), *[str(a) for a in args]],
        capture_output=True, text=True, cwd=str(cwd))


TOOLMOD = load_tool()


# ------------------------------------------------------------- estimator


def test_pass_at_k_estimator_matches_comb_law():
    pk = TOOLMOD.pass_at_k
    assert pk(4, 2, 1) == pytest.approx(0.5)          # c/n
    assert pk(4, 2, 2) == pytest.approx(1 - 1 / 6)    # 1 - C(2,2)/C(4,2)
    assert pk(4, 4, 2) == 1.0                         # k > n - c -> 1.0
    with pytest.raises(ValueError):
        pk(4, 2, 5)                                   # k > n


def test_sample_stdev_law_and_degenerate():
    st = TOOLMOD.sample_stdev
    assert st([1, 2, 3]) == pytest.approx(1.0)        # ddof=1
    assert st([0, 1]) == pytest.approx(2 ** -0.5)     # 0.7071...
    assert st([5]) == 0.0                             # N < 2 -> 0.0
    assert st([]) == 0.0


# ------------------------------------------------------------ curve law


def test_curve_mean_and_confidence_band_pinned():
    """Verified live run on the dogfood example."""
    svg, html, env, rc = TOOLMOD.build_report(
        json.loads(EXAMPLE.read_text()), "t")
    assert rc == 0
    curve = env["curve"]
    k1, k2, k4, k5, k8 = (curve[0], curve[1], curve[3], curve[4],
                          curve[7])
    # contributor law: 6 problems at k=1..4, dropping to 5 at k=5
    assert k1["contributors"] == 6 and k4["contributors"] == 6
    assert k5["contributors"] == 5
    # aggregate means (mean of contributing percents, 4dp)
    assert k1["mean"] == 58.3333
    assert k2["mean"] == 84.6285
    assert k4["mean"] == 98.9941
    assert k5["mean"] == 99.7096
    # CI law: se = stdev(ddof=1)/sqrt(N); band = mean +/- 1.96*se clipped
    assert k1["se"] == 5.2705
    assert (k1["lo"], k1["hi"]) == (48.0032, 68.6634)
    assert (k4["lo"], k4["hi"]) == (97.7629, 100.0)
    # degenerate law: identical contributors -> se 0, lo == mean == hi
    assert k8["se"] == 0.0 and k8["lo"] == k8["mean"] == k8["hi"] == 100.0
    # metadata scalars
    assert env["schema"] == "l3-portfolio/pass-at-k-confidence/v1"
    assert env["ci_z"] == 1.96
    assert env["n_problems"] == 6 and env["total_trials"] == 70
    assert env["max_k"] == 20
    assert env["input"] == "inline"
    assert set(TOOLMOD.ARTIFACT_METADATA_FIELDS) <= set(env)


def test_band_degenerates_for_single_contributor():
    _, _, env, rc = TOOLMOD.build_report(
        {"problems": [{"name": "solo", "outcomes": [1, 0, 1, 0]}]}, "t")
    assert rc == 0
    row = env["curve"][0]
    assert row["contributors"] == 1 and row["se"] == 0.0
    assert row["lo"] == row["mean"] == row["hi"] == 50.0


def test_no_band_when_max_k_below_two():
    svg, _, env, rc = TOOLMOD.build_report(
        {"problems": [{"name": "one", "outcomes": [1]}]}, "t")
    assert rc == 0 and env["max_k"] == 1
    assert env["curve"][0]["se"] == 0.0
    assert "fill-opacity" not in svg          # band polygon absent
    assert "k* =" not in svg                  # elbow marker absent
    assert 'stroke="#58a6ff" stroke-width="2.5"' in svg   # mean line


# ---------------------------------------------------------------- elbow


def test_elbow_law_last_qualifier_wins():
    el = TOOLMOD.elbow_k_of
    rows = lambda *ms: [{"k": i + 1, "mean": m}
                        for i, m in enumerate(ms)]
    # gains: k2 +5, k3 -3, k4 +18 -> largest qualifying k is 4
    assert el(rows(0, 5, 2, 20), 1.0) == 4
    # all gains >= threshold -> last k wins
    assert el(rows(0, 5, 8, 10), 1.0) == 4
    # threshold above every gain -> None
    assert el(rows(0, 5, 8, 10), 100.0) is None
    # k=1 never qualifies (elbow is k >= 2)
    assert el(rows(0, 100), 1.0) == 2
    # exact-threshold boundary is inclusive
    assert el(rows(0, 1.0, 1.0), 1.0) == 2


def test_elbow_pinned_on_example_and_threshold_sweep():
    doc = json.loads(EXAMPLE.read_text())
    # live gains: k2 +26.30, k3 +11.28, k4 +3.08, k5 +0.72 (< 1.0)
    _, _, env, rc = TOOLMOD.build_report(doc, "t")
    assert rc == 0 and env["elbow_k"] == 4
    _, _, env15, _ = TOOLMOD.build_report(doc, "t", elbow_threshold=15.0)
    assert env15["elbow_k"] == 2               # only k2 clears 15
    _, _, env30, _ = TOOLMOD.build_report(doc, "t", elbow_threshold=30.0)
    assert env30["elbow_k"] is None            # no gain clears 30


# ----------------------------------------------------------- input law


def test_bad_json_violations_sorted_and_typed():
    doc = {"problems": [
        "not-an-object",
        {"name": "", "outcomes": [1]},
        {"name": "x", "outcomes": [1, 2]},
        {"name": "y", "outcomes": []},
    ]}
    svg, _, env, rc = TOOLMOD.build_report(doc, "t")
    assert rc == 2
    kinds = [(v["kind"], v["name"]) for v in env["violations"]]
    assert kinds == sorted(kinds)
    assert kinds == [("bad_problem", "0"), ("bad_problem", "1"),
                     ("bad_problem", "x"), ("bad_problem", "y")]
    _, _, env2, rc2 = TOOLMOD.build_report("42", "t")
    assert rc2 == 2 and env2["violations"][0]["kind"] == "bad_json"
    _, _, env3, rc3 = TOOLMOD.build_report({"problems": []}, "t")
    assert rc3 == 2 and env3["violations"][0]["kind"] == "empty_input"


def test_relocatable_input_law():
    rel = TOOLMOD.relocatable(EXAMPLE)
    assert rel == "tools/pass_at_k_confidence_example.json"
    assert TOOLMOD.relocatable(Path("/etc/hosts")) == "/etc/hosts"


# ------------------------------------------------------------- rc law


def test_rc_law_and_artefact_trio(tmp_path):
    r = run_cli(EXAMPLE, "--out", tmp_path / "out")
    assert r.returncode == 0
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == [
        "index.html", "pass_at_k_confidence.svg", "results.json"]
    assert run_cli(tmp_path / "missing.json", "--out",
                   tmp_path / "o2").returncode == 1
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    assert run_cli(bad, "--out", tmp_path / "o3").returncode == 1


def test_bad_elbow_rc2_no_artefacts(tmp_path):
    for arg in ("-1", "101", "nan"):
        out = tmp_path / f"e{arg}"
        r = run_cli(EXAMPLE, "--out", out, "--elbow", arg)
        assert r.returncode == 2, arg
        assert not out.exists(), arg
        assert "--elbow" in r.stderr


def test_check_mode_stable_and_drift(tmp_path):
    out = tmp_path / "out"
    assert run_cli(EXAMPLE, "--out", out).returncode == 0
    r = run_cli("--check", out)
    assert r.returncode == 0 and "stable" in r.stdout
    env = json.loads((out / "results.json").read_text())
    env["title"] = "drifted"
    (out / "results.json").write_text(json.dumps(env, indent=1,
                                                 sort_keys=True) + "\n")
    r = run_cli("--check", out)
    assert r.returncode == 1 and "drift" in r.stderr
    assert run_cli("--check", tmp_path / "nope").returncode == 1
    # violations outrank drift (rc 2 wins)
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"problems": [{"name": "x",
                                             "outcomes": [5]}]}))
    r = run_cli(bad, "--out", out, "--check", out)
    assert r.returncode == 2


def test_cli_json_stdout_envelope():
    r = run_cli(EXAMPLE, "--out", DOGFOOD_OUT, "--json")
    assert r.returncode == 0
    env, _ = json.JSONDecoder().raw_decode(r.stdout)
    assert env["schema"] == "l3-portfolio/pass-at-k-confidence/v1"
    assert env["elbow_k"] == 4 and env["max_k"] == 20


# ------------------------------------------------------------ surfaces


def test_svg_dark_theme_geometry_and_markers():
    r = run_cli(EXAMPLE, "--out", DOGFOOD_OUT)
    assert r.returncode == 0
    svg = (DOGFOOD_OUT / "pass_at_k_confidence.svg").read_text()
    for token in ('fill="#0d1117"', 'fill="#161b22"', 'stroke="#30363d"',
                  'stroke="#58a6ff" stroke-width="2.5"',
                  'stroke="#d29922"', 'stroke-dasharray="6,4"',
                  "k* = 4", 'role="img"', "aria-label",
                  "zeta20: pass@1 = 75.0", "95% CI band"):
        assert token in svg, token
    # every per-problem circle carries a title tooltip
    assert svg.count("<circle") >= 6 + 20          # per-problem + mean
    assert "<title>" in svg and "alpha4" in svg
    # band polygon drawn (max_k >= 2)
    assert 'fill-opacity="0.16"' in svg


def test_committed_artefacts_never_leak_private_root():
    svg = (DOGFOOD_OUT / "pass_at_k_confidence.svg").read_text()
    html = (DOGFOOD_OUT / "index.html").read_text()
    env = json.loads((DOGFOOD_OUT / "results.json").read_text())
    for text in (svg, html, json.dumps(env)):
        assert str(Path.home()) not in text
    assert env["input"] == "tools/pass_at_k_confidence_example.json"


def test_html_offline_dark_wrapper():
    html = (DOGFOOD_OUT / "index.html").read_text()
    assert "<!doctype html>" in html
    assert 'name="viewport"' in html
    assert "<script" not in html and "<link" not in html
    assert "https://fonts" not in html
    assert "background:#0d1117" in html
    assert "<svg" in html and "</svg>" in html     # inline, zero CDN
    assert 'aria-label="pass@k confidence report"' in html


def test_example_contract():
    doc = json.loads(EXAMPLE.read_text())
    probs = doc["problems"]
    assert [p["name"] for p in probs] == [
        "alpha4", "beta6", "gamma10", "delta14", "eps16", "zeta20"]
    assert [len(p["outcomes"]) for p in probs] == [4, 6, 10, 14, 16, 20]
    assert all(set(p["outcomes"]) <= {0, 1} for p in probs)
    assert [sum(p["outcomes"]) for p in probs] == [2, 3, 5, 7, 12, 15]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
