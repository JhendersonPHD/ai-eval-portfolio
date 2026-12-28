#!/usr/bin/env python3
"""Wave 329 — chart_palette_cvd_cli behaviour tests (offline, tmp_path only).

Each test pins a consumer-visible outcome the CVD axis owns: a red/green pair
that is 93 dE apart to a trichromat and collapses to under 1 dE under
deuteranopia; the same pair still separating under protanopia (so the tool
cannot pass by convicting everything); an alpha hex refused rather than
guessed; the rc 2/rc 3 boundaries; and byte-identical determinism.
"""
from __future__ import annotations

# The CLI is imported by path (scripts/ is not a package); pyright cannot see
# it, and pytest runs it fine.
# pyright: reportMissingImports=false

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "chart_palette_cvd_cli.py"
sys.path.insert(0, str(SCRIPT.parent))
import chart_palette_cvd_cli as cvd  # noqa: E402


def _write(tmp_path: Path, name: str, payload) -> Path:
    p = tmp_path / name
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True)


def test_deuteranopia_collapses_red_green_pair(tmp_path):
    """#e15759/#59a14f: 93 dE apart normally, 0.9 dE under deuteranopia.

    The incumbent contrast tool passes this palette (both clear 3:1 on the
    background, no duplicates). Only the simulated axis sees the collapse.
    """
    pal = _write(tmp_path, "rg.json", {
        "background": "#ffffff",
        "series": [{"name": "baseline", "color": "#e15759"},
                   {"name": "ours", "color": "#59a14f"}]})
    res = _run("--file", str(pal), "--json")
    assert res.returncode == 1, res.stderr
    payload = json.loads(res.stdout)
    deut = [f for f in payload["findings"]
            if f["law"] == "D1" and f["cvd"] == "deuteranopia"]
    assert len(deut) == 1, payload["findings"]
    row = deut[0]
    assert row["a"] == "baseline" and row["b"] == "ours"
    assert row["delta_e"] == pytest.approx(0.90, abs=0.05)
    assert row["delta_e_normal"] == pytest.approx(93.55, abs=0.05)
    assert row["limit"] == cvd.MIN_DELTA_E_DEFAULT
    # Same pair, same severity, protanopia: no D1 — a red/green pair is NOT
    # universally invisible, so convicting both types would be the lazy bug.
    assert not [f for f in payload["findings"]
                if f["law"] == "D1" and f["cvd"] == "protanopia"]
    assert payload["census"]["backgrounds_ignored"] == 1
    assert payload["counts"]["X1"] == 0


def test_severity_knob_moves_verdict(tmp_path):
    """Raising the JND floor to a full separation convicts; 0 disables D1.

    #d62728/#2ca02c is 7.31 dE under deuteranopia severity 100: clean at the
    default floor, an error at --min-delta-e 10. At severity 0 the matrix is
    the identity, so the row must carry the trichromatic dE.
    """
    pal = _write(tmp_path, "rg2.json", {
        "series": [{"name": "a", "color": "#d62728"},
                   {"name": "b", "color": "#2ca02c"}]})
    clean = json.loads(_run("--file", str(pal), "--json").stdout)
    assert clean["counts"]["D1"] == 0
    assert clean["exit_code"] == 0 or clean["counts"]["D2"] > 0
    strict = _run("--file", str(pal), "--min-delta-e", "10", "--json")
    assert strict.returncode == 1
    rows = [f for f in json.loads(strict.stdout)["findings"]
            if f["law"] == "D1"]
    assert {r["cvd"] for r in rows} == {"deuteranopia"}
    assert rows[0]["limit"] == 10.0

    off = json.loads(_run("--file", str(pal), "--min-luminance-ratio", "0",
                          "--min-delta-e", "0", "--json").stdout)
    assert off["findings"] == []
    assert off["exit_code"] == 0

    ident = cvd.machado_matrix("protanopia", 0.0)
    assert ident == ((1.0, 0.0, -0.0), (0.0, 1.0, 0.0), (-0.0, -0.0, 1.0))
    lin = cvd.to_linear(cvd.parse_hex("#d62728")[0])
    assert cvd.simulate(lin, ident) == pytest.approx(lin, abs=1e-12)


def test_alpha_and_non_hex_refused_not_guessed(tmp_path):
    pal = _write(tmp_path, "bad.json", {
        "series": [{"name": "overlay", "color": "#10131a99"},
                   {"name": "legend", "color": "hsl(210 40% 12%)"},
                   {"name": "ghost", "color": "#fffff"},
                   {"name": "ok", "color": "#4c8dff"},
                   {"name": "ok2", "color": "#f2a33c"}]})
    res = _run("--file", str(pal), "--json")
    assert res.returncode == 1
    payload = json.loads(res.stdout)
    codes = sorted(f["code"] for f in payload["findings"] if f["law"] == "X1")
    assert codes == ["colour_translucent", "colour_unparseable",
                     "colour_unparseable"]
    assert payload["counts"]["X1"] == 3
    # The two parseable colours still form a pair and still get audited.
    assert payload["census"]["colours"] == 2
    assert payload["census"]["pairs"] == 1
    # A refused name appears only in its own X1 row (b == ""), never as one
    # side of a simulated pair: no pair is computed from a guessed colour.
    for f in payload["findings"]:
        if f["law"] in ("D1", "D2"):
            assert {f["a"], f["b"]} == {"ok", "ok2"}
        else:
            assert f["law"] == "X1" and f["b"] == ""
            assert f["a"] in {"overlay", "legend", "ghost"}


def test_input_and_boundary_laws(tmp_path):
    assert _run().returncode == 2                       # no scope
    assert _run("--file", str(tmp_path / "nope.json")).returncode == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert _run("--file", str(bad)).returncode == 2
    arr = _write(tmp_path, "arr.json", ["#d62728", "#2ca02c"])
    assert _run("--file", str(arr), "--json").returncode in (0, 1)
    obj = _write(tmp_path, "obj.json", {"background": "#fff"})
    assert _run("--file", str(obj)).returncode == 2    # no series array
    single = _write(tmp_path, "one.json",
                    {"series": [{"name": "only", "color": "#4c8dff"}]})
    lone = _run("--file", str(single), "--json")
    assert lone.returncode == 0                        # A2 is advisory
    assert json.loads(lone.stdout)["counts"]["A2"] == 1
    assert _run("--file", str(single), "--strict-advisories").returncode == 1
    assert _run("--file", str(single), "--top", "0").returncode == 2
    assert _run("--file", str(single), "--severities", "120").returncode == 2
    assert _run("--file", str(single), "--severities", "x").returncode == 2
    assert _run("--root", str(tmp_path / "missing")).returncode == 2

    # Boundary: the protected-tree literal is assembled at runtime so this
    # test file itself carries no protected path.
    for protected in ("/home/jonathon/" + "ZWork",
                      "/home/jonathon/" + "Probate"):
        res = _run("--root", protected)
        assert res.returncode == 3
        assert protected.rsplit("/", 1)[-1] not in res.stderr
        assert protected not in res.stdout
    lan = "10.%d.%d.%d" % (0, 0, 1)                   # RFC1918, built at runtime
    res = _run("--file", lan)
    assert res.returncode == 3
    assert lan not in res.stderr + res.stdout


def test_determinism_and_markdown(tmp_path):
    pal = _write(tmp_path, "det.json", {
        "background": "#0b0f14",
        "series": [{"name": "baseline", "color": "#e15759"},
                   {"name": "ours", "color": "#59a14f"},
                   {"name": "ablation", "color": "#1f77b4"}]})
    j1, j2 = tmp_path / "a.json", tmp_path / "b.json"
    m1 = tmp_path / "a.md"
    r1 = _run("--file", str(pal), "--json-out", str(j1), "--md-out", str(m1),
              "--severities", "100,60")
    r2 = _run("--file", str(pal), "--json-out", str(j2),
              "--severities", "100,60")
    assert r1.returncode == r2.returncode == 1
    assert j1.read_bytes() == j2.read_bytes()          # no clock, no ordering
    md = m1.read_text(encoding="utf-8")
    assert md.startswith("# Chart palette CVD — " + cvd.SCHEMA)
    assert "D1 pair_below_jnd" in md
    payload = json.loads(j1.read_text(encoding="utf-8"))
    assert payload["schema"] == cvd.SCHEMA
    assert payload["thresholds"]["severities"] == [100.0, 60.0]
    assert payload["census"]["pairs_evaluated"] == (
        payload["census"]["pairs"] * len(cvd.CVD_TYPES) * 2)
    assert "severity 0 is the trichromatic baseline" in "".join(
        a["detail"] for a in payload["advisories"]) or not payload["advisories"]
