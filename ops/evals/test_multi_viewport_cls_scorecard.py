"""Targeted unit tests for multi_viewport_cls_scorecard.py (wave 216).

Laws pinned: CSV / THRESHOLD (web.dev bands) / WORST-BAND row verdict /
ROUTE-ORDER + route verdict / ZERO-HTTP / ACCESSIBILITY / CENSUS+SUMMARY /
CLI determinism.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import multi_viewport_cls_scorecard as mvs  # noqa: E402

CLI = HERE / "multi_viewport_cls_scorecard.py"
EXAMPLE = HERE / "multi_viewport_cls_example.csv"

HEADER = "route,viewport,cls,lcp_ms,inp_ms"


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _run1(cls="0.05", lcp="100", inp="50"):
    env, html = mvs.run(f"{HEADER}\n/,mobile,{cls},{lcp},{inp}\n")
    return env, html


def _rc(text):
    try:
        mvs.parse_csv(text)
        return None
    except mvs.MvsError as exc:
        return exc.code


# ------------------------------------------------------------ threshold laws


def test_band_boundaries_exact():
    # CLS: good <= 0.10, poor > 0.25
    assert _run1(cls="0.10")[0]["rows"][0]["cells"]["cls"] == "good"
    assert _run1(cls="0.101")[0]["rows"][0]["cells"]["cls"] == "ni"
    assert _run1(cls="0.25")[0]["rows"][0]["cells"]["cls"] == "ni"
    assert _run1(cls="0.251")[0]["rows"][0]["cells"]["cls"] == "poor"
    # LCP ms: good <= 2500, poor > 4000
    assert _run1(lcp="2500")[0]["rows"][0]["cells"]["lcp_ms"] == "good"
    assert _run1(lcp="2501")[0]["rows"][0]["cells"]["lcp_ms"] == "ni"
    assert _run1(lcp="4000")[0]["rows"][0]["cells"]["lcp_ms"] == "ni"
    assert _run1(lcp="4001")[0]["rows"][0]["cells"]["lcp_ms"] == "poor"
    # INP ms: good <= 200, poor > 500
    assert _run1(inp="200")[0]["rows"][0]["cells"]["inp_ms"] == "good"
    assert _run1(inp="201")[0]["rows"][0]["cells"]["inp_ms"] == "ni"
    assert _run1(inp="500")[0]["rows"][0]["cells"]["inp_ms"] == "ni"
    assert _run1(inp="501")[0]["rows"][0]["cells"]["inp_ms"] == "poor"


def test_row_verdict_is_worst_band():
    env, _ = _run1(cls="0.05", lcp="4500", inp="50")  # good + poor + good
    assert env["rows"][0]["verdict"] == "poor"
    env, _ = _run1(cls="0.15", lcp="100", inp="50")  # ni + good + good
    assert env["rows"][0]["verdict"] == "ni"


# ------------------------------------------------------------ example census


def test_example_census_and_routes():
    env, _ = mvs.run(load_example())
    assert env["census"] == {
        "rows": 9,
        "routes": 3,
        "viewports": 3,
        "row_verdicts": {"good": 4, "ni": 3, "poor": 2},
    }
    assert [(r["route"], r["verdict"], r["mean_cls"]) for r in env["routes"]] == [
        ("/", "poor", 0.163),
        ("/pricing", "ni", 0.077),
        ("/checkout", "poor", 0.187),
    ]


def test_summary_line_exact():
    _, html = mvs.run(load_example())
    assert "9 rows · 3 routes · 3 viewports · row verdicts: good 4, ni 3, poor 2" in html


def test_route_order_is_first_appearance():
    text = (
        f"{HEADER}\n"
        "/b,mobile,0.05,100,50\n"
        "/a,mobile,0.30,100,50\n"
        "/b,desktop,0.05,100,50\n"
    )
    env, _ = mvs.run(text)
    assert [r["route"] for r in env["routes"]] == ["/b", "/a"]
    assert env["routes"][0]["verdict"] == "good"  # both /b rows are all-good; /a is a separate route


def test_route_verdict_worst_across_viewports():
    text = (
        f"{HEADER}\n"
        "/b,mobile,0.05,100,50\n"
        "/b,desktop,0.30,100,50\n"
    )
    env, _ = mvs.run(text)
    assert env["routes"][0]["verdict"] == "poor"
    assert env["census"]["row_verdicts"] == {"good": 1, "ni": 0, "poor": 1}


# ------------------------------------------------------------ html laws


def test_zero_http_substring_law():
    _, html = mvs.run(load_example())
    assert "http" not in html
    assert html.startswith("<!doctype html>") and html.rstrip().endswith("</html>")


def test_accessibility_marks():
    _, html = mvs.run(load_example())
    assert "<caption>" in html
    assert '<th scope="col">route</th>' in html
    assert '<th scope="row">/</th>' in html
    assert 'aria-label="CLS 0.28 poor"' in html  # chip carries band in words
    assert 'aria-label="row verdict needs improvement"' in html


def test_chips_and_legend_bands():
    _, html = mvs.run(load_example())
    for cls in ("chip good", "chip ni", "chip poor"):
        assert cls in html
    assert "good" in html and "needs improvement" in html and "poor" in html


def test_display_format_law():
    _, html = mvs.run(load_example())
    assert ">0.28<" in html  # trimmed, not 0.280
    assert ">4200<" in html  # integer display, not 4200.0
    assert "0.163" in html  # mean CLS always 3 decimals


def test_envelope_sha_matches_html():
    env, html = mvs.run(load_example())
    assert env["html_sha256"] == hashlib.sha256(html.encode("utf-8")).hexdigest()
    assert env["schema"] == "l3-portfolio/multi-viewport-cls-scorecard/v1"


# ------------------------------------------------------------ CSV law


def test_csv_validation_codes():
    assert _rc("") == "empty"
    assert _rc(HEADER) == "empty"  # header only, no rows
    assert _rc("route,viewport,cls,lcp_ms,inp\n/,m,0.1,1,1") == "bad_header"
    assert _rc(f"{HEADER}\n/,m,0.1,1,1,extra") == "bad_field_count_line_2"
    assert _rc(f"{HEADER}\n/,m,0.1,1,1\n/,m,0.2,1,1") == "dup_row_line_3"
    assert _rc(f"{HEADER}\n/,m,abc,1,1") == "bad_number_line_2"
    assert _rc(f"{HEADER}\n,mobile,0.1,1,1") == "bad_row_line_2"


# ------------------------------------------------------------ CLI laws


def test_cli_determinism_subprocess():
    proc1 = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)], capture_output=True, text=True)
    proc2 = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)], capture_output=True, text=True)
    assert proc1.returncode == 0 and proc2.returncode == 0
    assert proc1.stdout == proc2.stdout and proc1.stdout.startswith("<!doctype html>")


def test_cli_out_json_title_quiet(tmp_path):
    out = tmp_path / "scorecard.html"
    proc = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--title", "Day-14", "--out", str(out), "--json"],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0
    assert out.exists()
    body = out.read_text(encoding="utf-8")
    assert "Multi-viewport Layout-Shift Scorecard — Day-14" in body
    env = json.loads(proc.stdout)
    assert env["title"] == "Day-14" and env["census"]["rows"] == 9
    assert "mvs: wrote" in proc.stderr
    proc_q = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--quiet"], capture_output=True, text=True)
    assert proc_q.stdout == "" and proc_q.stderr == ""


def test_cli_bad_input_rc3(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("route,viewport\n/,mobile\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), str(bad)], capture_output=True, text=True)
    assert proc.returncode == 3 and "mvs: bad_header" in proc.stderr
    proc2 = subprocess.run([sys.executable, str(CLI), str(tmp_path / "missing.csv")], capture_output=True, text=True)
    assert proc2.returncode == 3 and "mvs: bad_input" in proc2.stderr