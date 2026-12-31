#!/usr/bin/env python3
"""Wave 442 (mm2) pins for tools/reliability_overlay_svg.py.

The overlay tool is the AUDIT gate for published reliability snapshots: every
headline number must re-derive from bin_records. These pins prove (a) the real
tracked snapshot audits clean, (b) the shipped fixture bundle renders a
two-series dark-theme overlay with the a11y contract, (c) each tamper class
(ECE, accuracy, worst_bin, index sequence, bin gap/direction, empty-bin stats)
is caught and flips rc to 1 while the clean series still renders, (d) input
laws rc 2, (e) byte-deterministic output.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "reliability_overlay_svg.py"
SNAP = ROOT / "runs" / "calibration-reliability" / "reliability_summary.json"
FIXTURE = ROOT / "tools" / "reliability_overlay_example.json"

sys.path.insert(0, str(ROOT / "tools"))
import reliability_overlay_svg as ros  # noqa: E402


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *argv],
                          capture_output=True, text=True)


def envelope() -> dict:
    return json.loads(SNAP.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- audit


def test_live_snapshot_audits_clean(tmp_path):
    r = run(str(SNAP), "--out", str(tmp_path / "o.svg"),
            "--report", str(tmp_path / "r.json"))
    assert r.returncode == 0, r.stdout
    assert "OVERLAY_OK" in r.stdout
    assert (tmp_path / "o.svg").read_text(encoding="utf-8").startswith("<svg ")


def test_fixture_bundle_audits_clean(tmp_path):
    r = run(str(FIXTURE), "--out", str(tmp_path / "o.svg"),
            "--report", str(tmp_path / "r.json"))
    assert r.returncode == 0, r.stdout
    rep = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert rep["schema"] == "l3-portfolio/reliability-overlay-audit/v1"
    assert rep["findings"] == []
    assert rep["series"] == ["toad-mixtral-calibrated", "toad-mixtral-overconfident"]
    assert rep["rendered_series"] == rep["series"]
    assert rep["laws"] and rep["laws"][0].startswith("L1 schema")


def test_fixture_shows_calibration_contrast():
    bundle = json.loads(FIXTURE.read_text(encoding="utf-8"))
    good = bundle["models"]["toad-mixtral-calibrated"]
    bad = bundle["models"]["toad-mixtral-overconfident"]
    assert good["ece"] < bad["ece"]
    assert bad["signed_overconfidence"] > good["signed_overconfidence"]


def test_tampered_ece_caught():
    env = envelope()
    env["ece"] = env["ece"] + 0.01
    assert any("L6 ece" in x for x in ros.audit_model("m", env))


def test_tampered_accuracy_caught():
    env = envelope()
    env["accuracy"] = env["accuracy"] + 0.05
    assert any("L3 accuracy" in x for x in ros.audit_model("m", env))


def test_tampered_worst_bin_caught():
    env = envelope()
    env["worst_bin"]["index"] = 0  # whichever it really is, a blind flip breaks L8 unless bin 0 already worst
    if env["worst_bin"]["index"] != 0:
        env["worst_bin"]["index"] = (env["worst_bin"]["index"] + 1) % env["bins"]
    else:
        env["worst_bin"]["abs_gap"] += 0.2
    assert any("L8 worst_bin" in x for x in ros.audit_model("m", env))


def test_index_sequence_caught():
    env = envelope()
    env["bin_records"][3]["index"] = 99
    assert any("L2 bin_records[3] index" in x for x in ros.audit_model("m", env))


def test_bin_gap_direction_caught():
    env = envelope()
    for r in env["bin_records"]:
        if r["n"] and r["gap"] != 0:
            r["direction"] = "underconfident" if r["gap"] < 0 else "overconfident"
            break
    assert any("direction" in x for x in ros.audit_model("m", env))


def test_empty_bin_stats_caught():
    env = envelope()
    empty = next((r for r in env["bin_records"] if not r["n"]), None)
    if empty is None:  # snapshot may have no empty bins; force one
        empty = env["bin_records"][-1]
        empty["n"] = 0
        empty["mean_confidence"] = empty["accuracy"] = None
        empty["gap"] = empty["abs_gap"] = 0.0  # drift: must be None
    else:
        empty["accuracy"] = 0.5
    assert any("L5 empty bin" in x for x in ros.audit_model("m", env))


def test_wrong_schema_is_input_law(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"schema": "other/v9", "n": 5}))
    r = run(str(bad), "--out", str(tmp_path / "o.svg"))
    assert r.returncode == 2
    assert "INPUT LAW" in r.stdout
    missing = tmp_path / "missing.json"
    r = run(str(missing), "--out", str(tmp_path / "o.svg"))
    assert r.returncode == 2


def test_drift_still_renders_clean_series(tmp_path):
    bundle = json.loads(FIXTURE.read_text(encoding="utf-8"))
    bundle["models"]["toad-mixtral-overconfident"]["ece"] += 0.02
    mixed = tmp_path / "mixed.json"
    mixed.write_text(json.dumps(bundle), encoding="utf-8")
    out = tmp_path / "o.svg"
    r = run(str(mixed), "--out", str(out), "--report", str(tmp_path / "r.json"))
    assert r.returncode == 1, r.stdout
    assert "SNAPSHOT_DRIFT" in r.stdout
    svg = out.read_text(encoding="utf-8")
    assert "toad-mixtral-calibrated" in svg
    assert "toad-mixtral-overconfident" not in svg  # drifted series never plotted
    rep = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))
    assert rep["rendered_series"] == ["toad-mixtral-calibrated"]
    assert any("L6 ece" in f for f in rep["findings"])


# ---------------------------------------------------------------- render


def test_render_a11y_and_shapes():
    bundle = json.loads(FIXTURE.read_text(encoding="utf-8"))
    series = [(n, e) for n, e in sorted(bundle["models"].items())]
    svg = ros.render_svg(series)
    assert 'role="img"' in svg and 'aria-labelledby="ro-title ro-desc"' in svg
    assert "<title id=" in svg and "<desc id=" in svg
    assert "stroke-dasharray" in svg  # perfect-calibration diagonal
    assert svg.count("<polyline") == 2
    assert "<circle" in svg and "<rect" in svg  # shape+colour redundancy
    for name, env in series:
        assert name in svg and f'ECE {env["ece"]:.3f}' in svg
        assert f'Brier {env["brier"]:.3f}' in svg
    desc = svg.split("<desc id=", 1)[1]
    for name, _ in series:
        assert name in desc  # full text alternative names both series


def test_render_deterministic_bytes():
    bundle = json.loads(FIXTURE.read_text(encoding="utf-8"))
    series = [(n, e) for n, e in sorted(bundle["models"].items())]
    assert ros.render_svg(series) == ros.render_svg(series)
