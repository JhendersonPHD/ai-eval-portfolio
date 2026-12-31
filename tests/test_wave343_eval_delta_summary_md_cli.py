"""Wave 343 (mm4_ci_portfolio): build_eval_delta_summary_md.py contracts.

Five pins: G1/G2/G4 law firing + rc, noise band + lower-better direction,
G3 non-finite rejection, determinism and pipe escaping, usage rc 2 / banned
rc 3. Subprocess-level like the wave342 CLI tests; fixtures are tiny dicts
in tmp_path.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "tools" / "build_eval_delta_summary_md.py"


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=60)


def write_pair(tmp_path: Path, base: dict, cand: dict) -> tuple[Path, Path]:
    b = tmp_path / "base.json"
    c = tmp_path / "cand.json"
    b.write_text(json.dumps(base), encoding="utf-8")
    c.write_text(json.dumps(cand), encoding="utf-8")
    return b, c


def test_regression_and_zero_baseline_laws(tmp_path: Path) -> None:
    """G1 fires past threshold (rc 1); G2 names unpaired keys; G4 zero."""
    base = {"accuracy": 0.90, "weird_zero": 0.0,
            "p95_latency_ms": 100.0, "only_base": 3.0}
    cand = {"accuracy": 0.80, "weird_zero": 5.0,
            "p95_latency_ms": 150.0, "only_cand": 9.0}
    b, c = write_pair(tmp_path, base, cand)
    res = run(["--baseline", str(b), "--candidate", str(c),
               "--higher-better", "weird_zero"])
    assert res.returncode == 1, res.stderr
    out = res.stdout
    assert "**G1**" in out and "REGRESSION" in out
    assert "**G2**" in out and "only in candidate" in out
    assert "**G4**" in out and "n/a (0→5)" in out  # abs delta carries signal


def test_noise_band_and_lower_better_direction(tmp_path: Path) -> None:
    """A2 inside noise keeps rc 0; latency key moves toward lower=better."""
    base = {"accuracy": 1.0, "p95_latency_ms": 200.0}
    cand = {"accuracy": 1.002, "p95_latency_ms": 100.0}
    b, c = write_pair(tmp_path, base, cand)
    res = run(["--baseline", str(b), "--candidate", str(c),
               "--noise-pct", "0.5", "--threshold-pct", "5"])
    assert res.returncode == 0, res.stdout + res.stderr  # improvement, not G1
    assert "A2" in res.stdout  # accuracy +0.2% is inside the noise band
    assert "IMPROVED" in res.stdout  # latency halved, lower=better


def test_nonfinite_leaf_rejected(tmp_path: Path) -> None:
    """G3: 1e999 (inf) names the leaf but never renders a cell; rc 1."""
    b = tmp_path / "base.json"
    c = tmp_path / "cand.json"
    b.write_text('{"score": 1.0, "tail": 3}', encoding="utf-8")
    c.write_text('{"score": 1.0, "tail": 1e999}', encoding="utf-8")
    res = run(["--baseline", str(b), "--candidate", str(c)])
    assert res.returncode == 1, res.stdout + res.stderr
    assert "**G3**" in res.stdout
    assert "| NaN" not in res.stdout and "inf" not in \
        res.stdout.split("## Metric deltas")[1].split("##")[0].lower()


def test_determinism_and_pipe_escape(tmp_path: Path) -> None:
    """Same inputs -> byte-identical md; pipe in dot path stays escaped."""
    base = {"a|b": 1.0, "acc": 2.0}
    cand = {"a|b": 1.2, "acc": 2.0}
    b, c = write_pair(tmp_path, base, cand)
    args = ["--baseline", str(b), "--candidate", str(c), "--noise-pct", "0.1"]
    first, second = run(args), run(args)
    assert first.returncode == second.returncode
    assert first.stdout == second.stdout
    assert r"`a\|b`" in first.stdout  # escaped so GFM columns hold


def test_usage_and_banned_rc(tmp_path: Path) -> None:
    """Missing file -> 2; zero shared leaves -> 2; ZWork path -> 3."""
    b = tmp_path / "base.json"
    b.write_text('{"x": 1}', encoding="utf-8")
    res = run(["--baseline", str(b) + ".nope.json", "--candidate", str(b)])
    assert res.returncode == 2 and "no such file" in res.stderr
    c = tmp_path / "cand.json"
    c.write_text('{"y": 1}', encoding="utf-8")
    res = run(["--baseline", str(b), "--candidate", str(c)])
    assert res.returncode == 2 and "zero shared" in res.stderr
    res = run(["--baseline", "/home/jonathon/ZWork/x.json",
               "--candidate", str(b)])
    assert res.returncode == 3 and "banned" in res.stderr
