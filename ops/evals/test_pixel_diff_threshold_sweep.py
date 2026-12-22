"""Targeted unit tests for pixel_diff_threshold_sweep.py (wave 222).

Laws pinned: SWEEP (21 thresholds 0.00..1.00 step 0.05), FPR/MISS
(independent re-derivation, strict > vs <=), BEST-TRADEOFF (argmin sum,
first-wins ties), GUARD (zero-negatives / zero-regressions nulls), SVG
structure (role/title/desc/2 polylines × 21 points/legend/best marker),
ZERO-CDN (no "http" substring), DARK-THEME palette, ROUNDING (1 dp),
DETERMINISM (subprocess byte-compare + sha), CSV error codes, CLI rc.
"""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pixel_diff_threshold_sweep as pds  # noqa: E402

CLI = HERE / "pixel_diff_threshold_sweep.py"
EXAMPLE = HERE / "pixel_diff_sweep_example.csv"
HEADER = "case,category,diff_ratio,is_regression"


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _csv(*rows):
    return "\n".join((HEADER, *rows)) + "\n"


def _code(text):
    err = io.StringIO()
    try:
        with contextlib.redirect_stderr(err):
            pds.parse(text)
        return None
    except SystemExit as exc:
        assert exc.code == 3
        return err.getvalue().strip().removeprefix("pds: ")


# ------------------------------------------------------------ sweep laws


def test_sweep_points_law():
    env, _ = pds.run(load_example())
    assert env["thresholds"] == [round(i * 0.05, 2) for i in range(21)]
    assert env["thresholds"][0] == 0.0
    assert env["thresholds"][-1] == 1.0
    assert env["census"] == {"cases": 11, "negatives": 7, "regressions": 4}


def test_fpr_miss_laws_rederived():
    rows = pds.parse(load_example())
    negs = [r["diff_ratio"] for r in rows if r["is_regression"] == 0]
    regs = [r["diff_ratio"] for r in rows if r["is_regression"] == 1]
    env, _ = pds.run(load_example())
    for i, t in enumerate(env["thresholds"]):
        exp_fpr = round(sum(1 for x in negs if x > t) / len(negs) * 100, 1)
        exp_miss = round(sum(1 for x in regs if x <= t) / len(regs) * 100, 1)
        assert env["fpr_pct"][i] == exp_fpr
        assert env["missed_pct"][i] == exp_miss
    # spot-check the shape: FPR drops to 0 past the noisy negative (0.45)
    assert env["fpr_pct"][env["thresholds"].index(0.45)] == 0.0
    assert env["fpr_pct"][0] == 100.0  # every negative flagged at t=0.00
    assert env["fpr_pct"][env["thresholds"].index(0.05)] == 14.3
    assert env["missed_pct"][env["thresholds"].index(0.05)] == 0.0
    assert env["missed_pct"][env["thresholds"].index(0.1)] == 25.0


def test_best_tradeoff_law():
    env, _ = pds.run(load_example())
    b = env["best_tradeoff"]
    assert b == {
        "threshold": 0.05, "fpr_pct": 14.3, "missed_pct": 0.0,
        "total_pct": 14.3,
    }
    tie_env, _ = pds.run(_csv(
        "a,x,0.10,0", "b,x,0.90,0", "c,x,0.50,1", "d,x,0.60,1",
    ))
    totals = [
        round(f + m, 1)
        for f, m in zip(tie_env["fpr_pct"], tie_env["missed_pct"])
    ]
    assert tie_env["best_tradeoff"]["threshold"] == \
        tie_env["thresholds"][totals.index(min(totals))]


# ------------------------------------------------------------ guard laws


def test_guard_laws():
    # no regressions -> missed all null, best null, one polyline + note
    env, md = pds.run(_csv("a,x,0.01,0", "b,x,0.50,0"))
    assert all(v is None for v in env["missed_pct"])
    assert env["best_tradeoff"] is None
    assert env["census"] == {"cases": 2, "negatives": 2, "regressions": 0}
    assert md.count("<polyline") == 1
    assert "no regression cases" in md
    # no negatives -> fpr all null
    env2, md2 = pds.run(_csv("a,x,0.01,1", "b,x,0.90,1"))
    assert all(v is None for v in env2["fpr_pct"])
    assert env2["best_tradeoff"] is None
    assert "no negative cases" in md2


# ------------------------------------------------------------ svg structure


def test_svg_structure_laws():
    _, md = pds.run(load_example())
    assert 'role="img"' in md
    assert "<title>Synthetic screenshot pixel-diff sweep</title>" in md
    assert "<desc>" in md and "11 cases" in md
    assert 'viewBox="0 0 720 420"' in md
    polylines = re.findall(r'<polyline points="([^"]+)"', md)
    assert len(polylines) == 2
    for pts in polylines:
        assert len(pts.split()) == 21
    assert "false-positive rate</text>" in md
    assert "missed-regression rate</text>" in md
    assert '<circle cx="' in md and "best tradeoff t=0.05" in md
    # axis + grid rendered
    assert md.count("<line") >= 6


# ------------------------------------------------------------ theme laws


def test_zero_http_law():
    _, md = pds.run(load_example())
    assert "http" not in md


def test_dark_theme_laws():
    _, md = pds.run(load_example())
    for color in ("#0d1117", "#161b22", "#e6edf3", "#58a6ff", "#f0883e",
                  "#3fb950"):
        assert color in md


# ------------------------------------------------------------ rounding


def test_rounding_law():
    env, md = pds.run(load_example())
    for series in (env["fpr_pct"], env["missed_pct"]):
        for v in series:
            if v is not None:
                assert v == round(v, 1)
    pts = re.findall(r'<polyline points="([^"]+)"', md)[0]
    for pair in pts.split():
        x_s, y_s = pair.split(",")
        for num in (x_s, y_s):
            if "." in num:
                assert len(num.split(".")[1]) <= 1


# ------------------------------------------------------------ csv codes


def test_csv_error_codes():
    assert _code("foo\na,x,0.1,0\n") == "bad_header"
    assert _code(HEADER + "\n") == "empty"
    assert _code(f"{HEADER}\na,x,0.1\n") == "bad_field_count_line_2"
    assert _code("case,category,diff_ratio,is_regression\na,,0.1,0\n") == \
        "bad_row_line_2"
    assert _code("case,category,diff_ratio,is_regression\na,x,0.1,0\n"
                 "a,y,0.2,1\n") == "dup_case_line_3"
    assert _code("case,category,diff_ratio,is_regression\na,x,abc,0\n") == \
        "bad_ratio_line_2"
    assert _code("case,category,diff_ratio,is_regression\na,x,1.5,0\n") == \
        "bad_ratio_line_2"
    assert _code("case,category,diff_ratio,is_regression\na,x,-0.1,0\n") == \
        "bad_ratio_line_2"
    assert _code("case,category,diff_ratio,is_regression\na,x,0.1,2\n") == \
        "bad_flag_line_2"


# ------------------------------------------------------------ determinism


def test_determinism_subprocess_and_sha(tmp_path):
    outs = []
    for i in (1, 2):
        p = tmp_path / f"sw{i}.html"
        rc = subprocess.run(
            [sys.executable, str(CLI), str(EXAMPLE), "--out", str(p),
             "--json", "--quiet"],
            capture_output=True, text=True,
        )
        assert rc.returncode == 0, rc.stderr
        outs.append(p.read_bytes())
        env = json.loads(rc.stdout)
        assert env["html_sha256"] == \
            hashlib.sha256(outs[-1]).hexdigest()
    assert outs[0] == outs[1]


def test_envelope_law():
    env, html = pds.run(load_example())
    assert env["schema"] == "l3-portfolio/pixel-diff-threshold-sweep/v1"
    assert env["html_sha256"] == \
        hashlib.sha256(html.encode("utf-8")).hexdigest()
    assert json.loads(json.dumps(env, sort_keys=True)) == env


# ------------------------------------------------------------ CLI rc laws


def test_cli_rc_laws(tmp_path):
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                       capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.startswith("<!doctype html>")
    missing = subprocess.run(
        [sys.executable, str(CLI), str(tmp_path / "no.csv")],
        capture_output=True, text=True)
    assert missing.returncode == 3 and missing.stderr.startswith("pds: bad_input")
    bad = tmp_path / "bad.csv"
    bad.write_text("case,category,diff_ratio,is_regression\na,x,9,0\n",
                   encoding="utf-8")
    badrun = subprocess.run([sys.executable, str(CLI), str(bad)],
                            capture_output=True, text=True)
    assert badrun.returncode == 3 and "pds: bad_ratio_line_2" in badrun.stderr
    titled = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--title", "T", "--json",
         "--quiet"],
        capture_output=True, text=True)
    assert json.loads(titled.stdout)["title"] == "T"
