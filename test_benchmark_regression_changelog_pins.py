#!/usr/bin/env python3
"""Root pins for tools/benchmark_regression_changelog.py (wave 191).

Metric-level complement of wave 82's prompt_regression_diff.py: diffs TWO
eval run summaries into a Markdown delta table (gains ▲ / drops ▼ / ties /
added / removed) with direction-aware verdicts, a zero-baseline division
law, table-safe escaping, a CI drop gate (rc 3), and a --check drift mode.
Values pinned below were verified against a live run on
tools/benchmark_regression_example.json.

Run: python3 -m pytest test_benchmark_regression_changelog_pins.py
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "benchmark_regression_changelog.py"
EXAMPLE = REPO / "tools" / "benchmark_regression_example.json"
DOGFOOD = REPO / "runs" / "benchmark-regression-changelog"


def load_tool():
    spec = importlib.util.spec_from_file_location(
        "benchmark_regression_changelog", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_cli(*args, cwd=REPO):
    return subprocess.run(
        [sys.executable, str(TOOL), *[str(a) for a in args]],
        capture_output=True, text=True, cwd=str(cwd))


TOOLMOD = load_tool()


def two_sided(b: dict, c: dict, directions: dict | None = None,
              title: str = "t") -> dict:
    doc = {"title": title,
           "baseline": {"run_name": "b", "metrics": b},
           "candidate": {"run_name": "c", "metrics": c}}
    if directions is not None:
        doc["directions"] = directions
    return doc


# ------------------------------------------------------------ laws (unit)


def test_verdict_direction_law():
    rows = {r["metric"]: r for r in TOOLMOD.build_rows(
        {"acc": 0.5, "lat": 300.0}, {"acc": 0.6, "lat": 250.0},
        {"lat": "lower"})}
    assert rows["acc"]["verdict"] == "gain"        # higher default, rose
    assert rows["lat"]["verdict"] == "gain"        # lower declared, fell
    rows2 = {r["metric"]: r for r in TOOLMOD.build_rows(
        {"acc": 0.6, "lat": 250.0}, {"acc": 0.5, "lat": 300.0},
        {"lat": "lower"})}
    assert rows2["acc"]["verdict"] == "drop"
    assert rows2["lat"]["verdict"] == "drop"
    tie = TOOLMOD.build_rows({"x": 1.0}, {"x": 1.0}, {})[0]
    assert tie["verdict"] == "tie" and tie["delta"] == 0.0


def test_added_removed_never_delta():
    rows = {r["metric"]: r for r in TOOLMOD.build_rows(
        {"gone": 0.3}, {"fresh": 0.9}, {})}
    assert rows["gone"]["verdict"] == "removed"
    assert rows["fresh"]["verdict"] == "added"
    assert rows["gone"]["delta"] is None and rows["fresh"]["delta"] is None


def test_zero_baseline_delta_pct_null_law():
    rows = {r["metric"]: r for r in TOOLMOD.build_rows(
        {"z": 0.0}, {"z": 0.25}, {})}
    assert rows["z"]["delta"] == 0.25
    assert rows["z"]["delta_pct"] is None          # division law
    assert rows["z"]["verdict"] == "gain"


def test_union_sort_law():
    rows = TOOLMOD.build_rows({"zeta": 1, "alpha": 1, "shared": 1},
                              {"mid": 1, "shared": 2}, {})
    assert [r["metric"] for r in rows] == \
        ["alpha", "mid", "shared", "zeta"]         # union, ASC


def test_escape_law_table_safe():
    esc = TOOLMOD.esc
    assert esc("weird|name") == "weird\\|name"
    assert esc("a\\b") == "a\\\\b"
    assert esc("two\nlines") == "two lines"


def test_fmt_law():
    fmt = TOOLMOD.fmt_num
    assert fmt(310.0) == "310"
    assert fmt(0.712) == "0.712"
    assert fmt(None) == "—"
    assert fmt(-0.0) == "0"
    row = {"delta": 0.0, "delta_pct": 0.0}
    assert TOOLMOD.fmt_delta(row) == ("0", "0.00%")


def test_value_law_bool_nan_nonfinite_rejected():
    doc = two_sided({"ok": 1, "flag": True, "nan": float("nan")},
                    {"ok": 2, "inf": float("inf")})
    md, env, rc = TOOLMOD.build_report(doc)
    assert rc == 2
    kinds = [(v["kind"], v["name"]) for v in env["violations"]]
    assert ("bad_metric", "flag") in kinds          # bool REJECTED
    assert ("bad_metric", "inf") in kinds
    assert ("bad_metric", "nan") in kinds
    assert [r["metric"] for r in env["rows"]] == ["ok"]


def test_violations_sorted_and_typed():
    doc = {"directions": {"m": "sideways"}, "baseline": {"metrics": {}},
           "candidate": {"metrics": {}}}
    doc["directions"]["m"] = "sideways"
    md, env, rc = TOOLMOD.build_report(doc)
    assert rc == 2
    kinds = [(v["kind"], v["name"]) for v in env["violations"]]
    assert kinds == sorted(kinds)
    assert ("bad_direction", "m") in kinds
    md2, env2, rc2 = TOOLMOD.build_report("42")
    assert rc2 == 2 and env2["violations"][0]["kind"] == "bad_json"


# --------------------------------------------------------------- rc law


def test_rc_law_gate_and_violations(tmp_path):
    tie_only = two_sided({"a": 1}, {"a": 1})       # no drops -> rc 0
    md, env, rc = TOOLMOD.build_report(tie_only)
    assert rc == 0 and env["gate_rc"] == 0
    with_drop = two_sided({"a": 1, "b": 1}, {"a": 2, "b": 0})
    md, env, rc = TOOLMOD.build_report(with_drop)
    assert rc == 3 and env["gate_rc"] == 3         # CI drop gate
    viol_and_drop = two_sided({"a": 1, "b": True}, {"a": 2, "b": 0})
    _, env2, rc2 = TOOLMOD.build_report(viol_and_drop)
    assert rc2 == 2                                # violations outrank gate


def test_cli_rc_and_unreadable(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(two_sided({"a": 2}, {"a": 1})))  # drop
    assert run_cli(good, "--out", tmp_path / "o1").returncode == 3
    assert run_cli(tmp_path / "missing.json",
                   "--out", tmp_path / "o2").returncode == 1
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    assert run_cli(bad, "--out", tmp_path / "o3").returncode == 1


def test_cli_artefact_trio_and_json(tmp_path):
    out = tmp_path / "out"
    r = run_cli(EXAMPLE, "--out", out, "--json")
    assert r.returncode == 3
    assert sorted(p.name for p in out.iterdir()) == [
        "benchmark_regression_changelog.md", "results.json"]
    env, _ = json.JSONDecoder().raw_decode(r.stdout)
    assert env["schema"] == "l3-portfolio/benchmark-regression-changelog/v1"
    assert env["n_metrics"] == 10


# ---------------------------------------------------------- check mode


def test_check_stable_drift_missing(tmp_path):
    tie = tmp_path / "tie.json"
    tie.write_text(json.dumps(two_sided({"a": 1}, {"a": 1})))
    out = tmp_path / "out"
    assert run_cli(tie, "--out", out).returncode == 0
    r = run_cli(tie, "--check", out)
    assert r.returncode == 0 and "stable" in r.stdout
    assert run_cli(tie, "--check", out).returncode == 0   # determinism
    env = json.loads((out / "results.json").read_text())
    env["title"] = "drifted"
    (out / "results.json").write_text(json.dumps(env, indent=1,
                                                 sort_keys=True) + "\n")
    r = run_cli(tie, "--check", out)
    assert r.returncode == 1 and "drift" in r.stderr
    assert run_cli(tie, "--check", tmp_path / "nope").returncode == 1


# --------------------------------------------------------- pinned surfaces


def test_envelope_counts_and_rows_pinned():
    """Verified live run on the dogfood example."""
    _, env, rc = TOOLMOD.build_report(
        json.loads(EXAMPLE.read_text()), source_path=EXAMPLE)
    assert rc == 3 and env["gate_rc"] == 3
    assert env["schema"] == "l3-portfolio/benchmark-regression-changelog/v1"
    assert env["baseline_run"] == "synth-base-2026-12-01"
    assert env["candidate_run"] == "synth-cand-2026-12-21"
    assert env["input"] == "tools/benchmark_regression_example.json"
    assert (env["n_metrics"], env["n_gains"], env["n_drops"],
            env["n_ties"], env["n_added"], env["n_removed"]) == \
        (10, 4, 2, 2, 1, 1)
    assert env["summary"] == {
        "n_metrics": 10, "n_gains": 4, "n_drops": 2, "n_ties": 2,
        "n_added": 1, "n_removed": 1}
    by = {r["metric"]: r for r in env["rows"]}
    assert by["acc"]["delta"] == 0.069 and by["acc"]["delta_pct"] == 9.69
    assert by["latency_ms"]["verdict"] == "gain"     # lower direction
    assert by["latency_ms"]["delta"] == -65.0
    assert by["latency_ms"]["delta_pct"] == -20.97
    assert by["tokens_out"]["verdict"] == "drop"     # cost metric
    assert by["tokens_out"]["delta_pct"] == 20.83
    assert by["f1"]["delta"] == -0.014 and by["f1"]["delta_pct"] == -2.14
    assert by["refusal_rate"]["delta_pct"] == -25.0
    assert by["zero_baseline"]["delta_pct"] is None
    assert by["exact_match"]["verdict"] == "tie"
    assert by["judge_agreement"]["verdict"] == "added"
    assert by["legacy_score"]["verdict"] == "removed"
    assert [r["metric"] for r in env["rows"]] == sorted(by)


def test_md_table_shape_and_parity():
    md = (DOGFOOD / "benchmark_regression_changelog.md").read_text()
    lines = md.splitlines()
    assert lines[0] == "# Synthetic eval run regression changelog " \
                       "(wave-191 dogfood)"
    assert "| Metric | Baseline | Candidate | Δ | Δ% | Verdict |" in lines
    assert "| --- | ---: | ---: | ---: | ---: | :-- |" in lines
    assert "**Summary:** 10 metrics — 4 gains, 2 drops, 2 ties, " \
           "1 added, 1 removed." in md
    assert "Gate: rc 3" in md
    assert "`l3-portfolio/benchmark-regression-changelog/v1`" in md
    # escaped pipe cell present, raw pipe absent inside the table body
    assert "| weird\\|name | 0.5 | 0.5 | 0 | 0.00% | = tie |" in md
    # row/verdict parity with the envelope
    env = json.loads((DOGFOOD / "results.json").read_text())
    for row in env["rows"]:
        token = TOOLMOD.VERDICTS[row["verdict"]]
        assert f"| {row['metric'].replace('|', chr(92) + '|')} " in md or \
            token in md


def test_committed_artefacts_never_leak_private_root():
    md = (DOGFOOD / "benchmark_regression_changelog.md").read_text()
    env = (DOGFOOD / "results.json").read_text()
    assert str(Path.home()) not in md
    assert str(Path.home()) not in env
    assert json.loads(env)["input"] == \
        "tools/benchmark_regression_example.json"


def test_example_contract():
    doc = json.loads(EXAMPLE.read_text())
    assert doc["baseline"]["run_name"] == "synth-base-2026-12-01"
    assert doc["candidate"]["run_name"] == "synth-cand-2026-12-21"
    assert doc["directions"] == {"latency_ms": "lower",
                                 "tokens_out": "lower",
                                 "refusal_rate": "lower"}
    assert len(doc["baseline"]["metrics"]) == 9
    assert len(doc["candidate"]["metrics"]) == 9
    assert "weird|name" in doc["baseline"]["metrics"]
    assert doc["baseline"]["metrics"]["legacy_score"] == 0.3
    assert "judge_agreement" not in doc["baseline"]["metrics"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
