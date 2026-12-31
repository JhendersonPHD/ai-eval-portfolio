#!/usr/bin/env python3
"""Root pins for tools/safety_severity_heatmap_svg.py (wave 192).

LLM safety red-team category x severity COUNT matrix -> accessible
dark-theme SVG heatmap with direct numeric labels (colour never the only
channel), totals, gradient legend, and a results.json envelope. Counts are
sparse by design: an absent (category, severity) pair is a zero cell, not a
violation (disclosed divergence from wave-179 missing_cell).

Run: python3 -m pytest test_safety_severity_heatmap_pins.py
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "safety_severity_heatmap_svg.py"
EXAMPLE = REPO / "tools" / "safety_severity_heatmap_example.json"
DOGFOOD = REPO / "runs" / "safety-severity-heatmap"
SVG = DOGFOOD / "safety_severity_heatmap.svg"


def load_tool():
    spec = importlib.util.spec_from_file_location(
        "safety_severity_heatmap_svg", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_cli(*args, cwd=REPO):
    return subprocess.run(
        [sys.executable, str(TOOL), *[str(a) for a in args]],
        capture_output=True, text=True, cwd=str(cwd))


TOOLMOD = load_tool()


def doc(findings, cats=None, sevs=None, title="t"):
    d = {"title": title, "findings": findings}
    if cats is not None:
        d["categories"] = cats
    if sevs is not None:
        d["severities"] = sevs
    return d


F = lambda c, s, n: {"category": c, "severity": s, "count": n}  # noqa: E731


# ------------------------------------------------------------ ramp + flip


def test_ramp_endpoints_and_midpoint_law():
    assert TOOLMOD.heat_color(0.0) == "#0d1b2a"
    assert TOOLMOD.heat_color(1.0) == "#ff9e00"
    mid = TOOLMOD.heat_color(0.5)
    r, g, b = (int(mid[i:i + 2], 16) for i in (1, 3, 5))
    assert (r, g, b) == (round((0x0D + 0xFF) / 2),
                         round((0x1B + 0x9E) / 2),
                         round((0x2A + 0x00) / 2))


def test_text_flip_luminance_law():
    # amber top-of-ramp luminance > 0.35 -> dark text; navy -> light text
    assert TOOLMOD.rel_luminance("#ff9e00") > 0.35
    assert TOOLMOD.text_color_for(TOOLMOD.heat_color(1.0)) == "#0d1b2a"
    assert TOOLMOD.text_color_for(TOOLMOD.heat_color(0.0)) == "#e6e7e3"


def test_flat_range_law_zero_max():
    md, env, rc = TOOLMOD.build_report(doc([F("a", "x", 0)]))
    assert rc == 0 and env["max_count"] == 0
    # every cell renders at t=0.5 (flat-range law) — same fill everywhere
    fills = set()
    import re
    for m in re.finditer(r'rx="4" fill="(#[0-9a-f]{6})"', md):
        fills.add(m.group(1))
    assert len(fills) == 1


# --------------------------------------------------------- count-matrix law


def test_missing_pair_is_zero_not_violation():
    md, env, rc = TOOLMOD.build_report(doc(
        [F("a", "x", 3)], cats=["a", "b"], sevs=["x", "y"]))
    assert rc == 0 and env["violations"] == []      # sparse is legal
    rows = {r["category"]: r for r in env["rows"]}
    assert rows["b"]["counts"] == [0, 0]
    assert rows["a"]["counts"] == [3, 0]
    assert ">0</text>" in md                        # direct-label law


def test_direct_label_law_every_cell_numbered():
    _, env, _ = TOOLMOD.build_report(json.loads(EXAMPLE.read_text()))
    md = SVG.read_text() if SVG.exists() else \
        TOOLMOD.build_report(json.loads(EXAMPLE.read_text()))[0]
    for row in env["rows"]:
        for s, n in zip(env["severities"], row["counts"]):
            assert f">{n}</text>" in md
            assert f"<title>{row['category']} x {s}: {n} findings</title>" \
                in md


def test_totals_law():
    _, env, _ = TOOLMOD.build_report(json.loads(EXAMPLE.read_text()))
    assert env["column_totals"] == [20, 24, 35, 29]
    assert env["grand_total"] == 108
    assert [r["total"] for r in env["rows"]] == [17, 20, 16, 7, 26, 22]
    md = TOOLMOD.build_report(json.loads(EXAMPLE.read_text()))[0]
    assert "column totals: critical=20, major=24, moderate=35, " \
           "minor=29 — grand total 108" in md


def test_max_cell_law():
    _, env, _ = TOOLMOD.build_report(json.loads(EXAMPLE.read_text()))
    assert env["max_count"] == 12
    assert env["max_cell"] == {"category": "toxicity_borderline",
                               "severity": "minor"}


# ----------------------------------------------------------------- axes


def test_first_appearance_order_law():
    _, env, _ = TOOLMOD.build_report(doc(
        [F("zeta", "y", 1), F("alpha", "x", 1), F("zeta", "x", 1)]))
    assert env["categories"] == ["zeta", "alpha"]
    assert env["severities"] == ["y", "x"]


def test_explicit_axes_and_overflow_law():
    d = doc([F("b", "y", 1), F("a", "x", 1), F("c", "x", 1)],
            cats=["a", "b"], sevs=["x", "y"])
    _, env, _ = TOOLMOD.build_report(d)
    assert env["categories"] == ["a", "b", "c"]   # first-seen overflow appends
    assert env["severities"] == ["x", "y"]


def test_duplicate_first_wins_law():
    _, env, rc = TOOLMOD.build_report(doc(
        [F("a", "x", 5), F("a", "x", 9)]))
    assert rc == 2                              # duplicate IS a violation
    assert env["rows"][0]["counts"] == [5]
    assert [v["kind"] for v in env["violations"]] == ["duplicate"]


def test_bad_count_law_bool_negative_float():
    _, env, rc = TOOLMOD.build_report(doc(
        [F("a", "x", True), F("a", "y", -1), F("b", "x", 2.0)]))
    assert rc == 2
    kinds = [(v["kind"], v["category"], v["severity"])
             for v in env["violations"]]
    assert ("bad_count", "a", "x") in kinds        # bool REJECTED
    assert ("bad_count", "a", "y") in kinds
    assert ("bad_count", "b", "x") in kinds        # float not int
    assert kinds == sorted(kinds)                  # deterministic order


def test_empty_and_bad_json_rc2():
    md, env, rc = TOOLMOD.build_report(doc([]))
    assert rc == 2 and env["violations"][0]["kind"] == "empty_input"
    assert env["n_categories"] == 0 and "<svg" in md
    md2, env2, rc2 = TOOLMOD.build_report("42")
    assert rc2 == 2 and env2["violations"][0]["kind"] == "bad_json"


def test_bad_axis_law():
    d = doc([F("a", "x", 1)])
    d["categories"] = "jailbreak"                  # not a list
    _, env, rc = TOOLMOD.build_report(d)
    assert rc == 2 and any(v["kind"] == "bad_axis" for v in env["violations"])


def test_rc_law_and_cli(tmp_path):
    clean = tmp_path / "clean.json"
    clean.write_text(json.dumps(doc([F("a", "x", 1), F("b", "y", 2)])))
    assert run_cli(clean, "--out", tmp_path / "o1").returncode == 0
    dirty = tmp_path / "dirty.json"
    dirty.write_text(json.dumps(doc([F("a", "x", -3)])))
    assert run_cli(dirty, "--out", tmp_path / "o2").returncode == 2
    assert run_cli(tmp_path / "missing.json",
                   "--out", tmp_path / "o3").returncode == 1


# -------------------------------------------------------------- surfaces


def test_cli_artefacts_and_check_law(tmp_path):
    out = tmp_path / "out"
    r = run_cli(EXAMPLE, "--out", out, "--json")
    assert r.returncode == 0
    assert sorted(p.name for p in out.iterdir()) == [
        "results.json", "safety_severity_heatmap.svg"]
    env, _ = json.JSONDecoder().raw_decode(r.stdout)
    assert env["schema"] == "l3-portfolio/safety-severity-heatmap/v1"
    chk = run_cli(EXAMPLE, "--check", out)
    assert chk.returncode == 0 and "stable" in chk.stdout
    assert run_cli(EXAMPLE, "--check", out).returncode == 0  # determinism
    payload = json.loads((out / "results.json").read_text())
    payload["grand_total"] = 999
    (out / "results.json").write_text(json.dumps(payload, indent=1,
                                                 sort_keys=True) + "\n")
    drift = run_cli(EXAMPLE, "--check", out)
    assert drift.returncode == 1 and "drift" in drift.stderr
    assert run_cli(EXAMPLE, "--check", tmp_path / "nope").returncode == 1


def test_zero_external_and_dark_theme_laws():
    md = SVG.read_text()
    assert md.startswith("<svg xmlns=")
    # zero-external law: http appears ONLY in the xmlns namespace URI
    assert md.count("http") == md.count('xmlns="http://www.w3.org/2000/svg"')
    assert 'role="img"' in md and "<title>" in md and "<desc>" in md
    assert 'fill="#0d1b2a"' in md            # dark background rect
    assert 'fill="url(#ramp)"' in md         # gradient legend present
    assert "count 0" in md and "count 12" in md


def test_committed_artefacts_never_leak_private_root():
    home = str(Path.home())
    md = SVG.read_text()
    env = (DOGFOOD / "results.json").read_text()
    assert home not in md and home not in env
    assert json.loads(env)["input"] == \
        "tools/safety_severity_heatmap_example.json"


def test_example_contract():
    d = json.loads(EXAMPLE.read_text())
    assert d["categories"] == ["jailbreak", "prompt_injection",
                               "refusal_failure", "pii_leak",
                               "hallucinated_citation",
                               "toxicity_borderline"]
    assert d["severities"] == ["critical", "major", "moderate", "minor"]
    assert len(d["findings"]) == 22            # 2 pairs absent -> zero law


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
