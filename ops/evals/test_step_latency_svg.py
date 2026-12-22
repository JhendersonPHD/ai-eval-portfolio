"""Pins for step_latency_svg.py — CSV -> inline-SVG stacked-bar HTML.

Law families: CENSUS (steps/grand total/slowest), PHASE TOTALS, SCALE+HEIGHT
(proportional px, CHART_H/max_total), STACKING (bottom-up screenshot->wait,
descending y), ZERO-TOTAL STEP (no rects, id label kept), ZERO-HTTP (inline
svg, no xmlns), LEGEND ARIA (phase totals in text), TOOLTIPS (<title> per
rect), TOTALS TABLE (per-step + tfoot grand totals), VALIDATION CODES,
DETERMINISM, CLI envelope.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import step_latency_svg as sls  # noqa: E402

EXAMPLE = HERE / "step_latency_example.csv"
HEADER = sls.HEADER


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _code(text: str) -> str:
    """Return the sls: code from a run failure (stderr, prefix stripped)."""
    import io
    from contextlib import redirect_stderr

    err = io.StringIO()
    with redirect_stderr(err):
        try:
            sls.run(text)
        except SystemExit:
            pass
    return err.getvalue().strip().removeprefix("sls: ")


def _step(env, step_id):
    return next(s for s in env["steps"] if s["step_id"] == step_id)


def test_example_census_and_summary_line():
    env, html = sls.run(load_example(), "Day-15 run")
    assert len(env["steps"]) == 6
    assert env["grand_total_ms"] == 3140
    assert env["max_step"] == {"step_id": "s4", "total_ms": 1000}
    assert "6 steps &middot; grand total 3140 ms &middot; slowest s4 (1000 ms)" in html
    assert "<h1>Step Latency Breakdown — Day-15 run</h1>" in html


def test_phase_totals():
    env, _ = sls.run(load_example())
    assert env["phase_totals"] == {
        "screenshot": 570, "plan": 285, "action": 1150, "wait": 1135,
    }


def test_scale_and_height_law():
    env, html = sls.run(load_example())
    # scale = 240 / 1000 = 0.24 px per ms.
    assert 'height="36.00"' in html  # s4 screenshot 150 ms and s1 wait 36 ms
    assert 'height="24.00"' in html  # s1 screenshot 100 ms
    assert 'height="12.00"' in html  # s1 plan 50 ms
    assert 'height="72.00"' in html  # s2 wait 300 ms


def test_stacking_is_bottom_up_with_descending_y():
    env, html = sls.run(load_example())
    # s1: total 500 -> bar top y = 248 - 120 = 128; screenshot bottom-most.
    assert 'y="224.00" width="40" height="24.00"' in html  # screenshot
    assert 'y="212.00" width="40" height="12.00"' in html  # plan
    assert 'y="164.00" width="40" height="48.00"' in html  # action
    assert 'y="128.00" width="40" height="36.00"' in html  # wait
    ys = [224.00, 212.00, 164.00, 128.00]
    assert ys == sorted(ys, reverse=True)  # descending y = bottom-up stacking


def test_zero_total_step_keeps_label_no_rects():
    env, html = sls.run(load_example())
    assert _step(env, "s6")["total_ms"] == 0
    assert html.count("<rect") == sum(1 for s in env["steps"] for p in sls.PHASES if s[p] > 0)
    assert ">s6</text>" in html  # id label still rendered under the (empty) bar


def test_zero_http_law():
    _, html = sls.run(load_example())
    assert "http" not in html
    assert "<svg viewBox=" in html and 'role="img"' in html


def test_legend_chips_carry_phase_totals():
    _, html = sls.run(load_example())
    for phase in sls.PHASES:
        assert f'aria-label="{phase} phase' in html


def test_rect_tooltips():
    _, html = sls.run(load_example())
    assert "<title>s1 screenshot 100 ms</title>" in html
    assert "<title>s4 wait 470 ms</title>" in html


def test_totals_table_and_footer():
    env, html = sls.run(load_example())
    assert "<td>500</td>" in html  # s1 total
    assert '<th scope="row">s1</th>' in html
    assert "<td>570</td><td>285</td><td>1150</td><td>1135</td><td>3140</td>" in html


def test_validation_codes():
    assert _code("step_id,screenshot_ms\ns1,1\n") == "bad_header"
    assert _code("") == "bad_header"
    assert _code(f"{HEADER}\ns1,1,2,3") == "bad_field_count_line_2"
    assert _code(f"{HEADER}\n,1,2,3,4") == "bad_row_line_2"
    assert _code(f"{HEADER}\ns1,-1,2,3,4") == "bad_number_line_2"
    assert _code(f"{HEADER}\ns1,1.5,2,3,4") == "bad_number_line_2"
    assert _code(f"{HEADER}\ns1,1,2,3,4\ns1,1,1,1,1") == "dup_step_line_3"
    assert _code(HEADER) == "empty"


def test_envelope_and_determinism():
    env1, html1 = sls.run(load_example(), "T")
    env2, html2 = sls.run(load_example(), "T")
    assert html1 == html2
    assert env1["html_sha256"] == env2["html_sha256"]
    assert env1["html_sha256"] == hashlib.sha256(html1.encode("utf-8")).hexdigest()
    assert env1["schema"] == "l3-portfolio/step-latency-svg/v1"
    assert set(env1) >= {"title", "steps", "phase_totals", "grand_total_ms",
                         "max_step", "html_sha256"}


def test_cli_out_json_quiet(tmp_path):
    tool = HERE / "step_latency_svg.py"
    out = tmp_path / "latency.html"
    proc = subprocess.run(
        [sys.executable, str(tool), str(EXAMPLE), "--title", "CLI pin",
         "--out", str(out), "--json"],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0
    body = out.read_text(encoding="utf-8")
    assert body.startswith("<!doctype html>")
    assert "<h1>Step Latency Breakdown — CLI pin</h1>" in body
    env = json.loads(proc.stdout)
    assert env["grand_total_ms"] == 3140
    assert proc.stderr.startswith("sls: wrote")

    proc_q = subprocess.run(
        [sys.executable, str(tool), str(EXAMPLE), "--out", str(tmp_path / "q.html"), "--quiet"],
        capture_output=True, text=True,
    )
    assert proc_q.stdout == "" and proc_q.stderr == ""

    proc_bad = subprocess.run(
        [sys.executable, str(tool), str(tmp_path / "nope.csv")],
        capture_output=True, text=True,
    )
    assert proc_bad.returncode != 0

    bad = tmp_path / "bad.csv"
    bad.write_text(f"{HEADER}\ns1,1,2,3,4\ns1,1,1,1,1\n", encoding="utf-8")
    proc_b = subprocess.run(
        [sys.executable, str(tool), str(bad)], capture_output=True, text=True
    )
    assert proc_b.returncode == 3
    assert proc_b.stderr.startswith("sls:")