"""Pin tests for tools/cua_retry_funnel.py (wave 213).

Laws covered: CSV LAW (header/outcomes/dups/empty rc 3 + "fnn:" prefix),
FUNNEL LAW (stage order + survival math + pct rounding + failed==fail
invariant), WIDTH LAW (count/issued*560, 1 decimal), COLOR LAW (dark bg,
bar colors), SVG LAW (inline svg, zero http/script), SUMMARY LAW (exact
line), ENVELOPE LAW (keys + sha + bytes), CLI LAW (rc 0/3, --quiet).
Example fixture hand-math: 24 tasks (12 try_1 / 6 try_2 / 4 try_3 / 2
fail) -> stages issued 24/100.0, after_try_1 12/50.0, after_try_2
6/25.0, after_try_3 2/8.3, failed 2/8.3; widths 560.0/280.0/140.0/46.7.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "cua_retry_funnel.py"
EXAMPLE_CSV = REPO / "tools" / "cua_retry_funnel_example.csv"
PY = sys.executable


def run_env(csv_text: str):
    """Write CSV to tmp, run --json, return (envelope|None, html, proc)."""
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "fixture.csv"
        src.write_text(csv_text, encoding="utf-8")
        out = Path(td) / "funnel.html"
        p = subprocess.run(
            [PY, str(TOOL), "--csv", str(src), "--out", str(out), "--json"],
            capture_output=True, text=True)
        html = out.read_text(encoding="utf-8") if out.exists() else ""
        env = json.loads(p.stdout) if p.stdout.strip() else None
        return env, html, p


def example_csv() -> str:
    return EXAMPLE_CSV.read_text(encoding="utf-8")


def csv_of(rows, header="task_id,outcome"):
    return header + "\n" + "".join("%s,%s\n" % r for r in rows)


# ---------------------------------------------------------------- tests

def test_01_example_funnel_math():
    env, _, p = run_env(example_csv())
    assert p.returncode == 0
    assert env["n"] == 24
    assert env["counts"] == {"try_1": 12, "try_2": 6, "try_3": 4, "fail": 2}
    got = [(s["stage"], s["count"], s["pct"]) for s in env["stages"]]
    assert got == [("issued", 24, 100.0), ("after_try_1", 12, 50.0),
                   ("after_try_2", 6, 25.0), ("after_try_3", 2, 8.3),
                   ("failed", 2, 8.3)]


def test_02_failed_equals_fail_invariant():
    env, _, _ = run_env(example_csv())
    stages = {s["stage"]: s["count"] for s in env["stages"]}
    assert stages["failed"] == stages["after_try_3"] == env["counts"]["fail"]


def test_03_stage_monotone_nondecreasing_removal():
    env, _, _ = run_env(example_csv())
    counts = [s["count"] for s in env["stages"]]
    assert counts == sorted(counts, reverse=True)


def test_04_pct_rounding_law():
    # 2/24 = 8.333... -> 8.3 (round half to even via Python round)
    env, _, _ = run_env(example_csv())
    pct = {s["stage"]: s["pct"] for s in env["stages"]}
    assert pct["after_try_3"] == 8.3 and pct["failed"] == 8.3


def test_05_bad_header_rc3():
    _, _, p = run_env(csv_of([("a", "try_1")], header="id,outcome"))
    assert p.returncode == 3
    assert "fnn: bad_header" in p.stderr


def test_06_bad_outcome_rc3():
    _, _, p = run_env(csv_of([("a", "try_9")]))
    assert p.returncode == 3
    assert "bad_outcome_line_2" in p.stderr


def test_07_dup_task_rc3():
    _, _, p = run_env(csv_of([("a", "try_1"), ("a", "fail")]))
    assert p.returncode == 3
    assert "dup_task_line_3" in p.stderr


def test_08_bad_row_rc3():
    env, _, p = run_env("task_id,outcome\nsolo_row\n")
    assert p.returncode == 3
    assert "bad_row_line_2" in p.stderr


def test_11_width_law():
    _, html, _ = run_env(example_csv())
    widths = [float(w) for w in
              re.findall(r'<rect x="180"[^>]*width="([0-9.]+)"', html)]

def test_09_empty_inputs_rc3():
    _, _, p = run_env("")
    assert p.returncode == 3 and "empty_input" in p.stderr
    _, _, p = run_env("task_id,outcome\n")
    assert p.returncode == 3 and "empty" in p.stderr


def test_10_missing_file_rc3():
    with tempfile.TemporaryDirectory() as td:
        p = subprocess.run(
            [PY, str(TOOL), "--csv", str(Path(td) / "nope.csv"),
             "--out", str(Path(td) / "o.html"), "--json"],
            capture_output=True, text=True)
    assert p.returncode == 3 and "no such file" in p.stderr


def test_11_width_law():
    _, html, _ = run_env(example_csv())
    widths = [float(w) for w in
              __import__("re").findall(r'<rect x="180"[^>]*width="([0-9.]+)"',
                                       html)]
    assert widths == [560.0, 280.0, 140.0, 46.7, 46.7]


def test_12_color_law():
    _, html, _ = run_env(example_csv())
    assert "#0b0e14" in html and "#c9d1d9" in html
    assert html.count('fill="#3fb6f0"') == 4      # issued..after_try_3
    assert html.count('fill="#f0655f"') == 1      # failed only


def test_13_zero_cdn_law():
    _, html, _ = run_env(example_csv())
    assert "http" not in html and "<script" not in html
    assert "<svg" in html and "</svg>" in html


def test_14_summary_law():
    _, html, _ = run_env(example_csv())
    line = ("24 tasks · issued 100.0% · after_try_1 50.0% · "
            "after_try_2 25.0% · after_try_3 8.3% · failed 8.3%")
    assert line in html


def test_15_stage_labels_present():
    _, html, _ = run_env(example_csv())
    for name in ("issued", "after_try_1", "after_try_2", "after_try_3",
                 "failed"):
        assert name in html


def test_16_envelope_law():
    env, html, _ = run_env(example_csv())
    assert env["schema"] == "l3-portfolio/cua-retry-funnel/v1"
    assert env["version"] == "cua-retry-funnel v1"
    assert env["html_sha256"] == hashlib.sha256(
        html.encode("utf-8")).hexdigest()
    assert env["html_bytes"] == len(html.encode("utf-8"))
    assert set(env) == {"schema", "version", "title", "n", "counts",
                        "stages", "html_sha256", "html_bytes"}


def test_17_title_escape_law():
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "we<ird &.csv"
        src.write_text(example_csv(), encoding="utf-8")
        out = Path(td) / "o.html"
        p = subprocess.run(
            [PY, str(TOOL), "--csv", str(src), "--out", str(out), "--json"],
            capture_output=True, text=True)
        html = out.read_text(encoding="utf-8")
    assert p.returncode == 0
    assert "we&lt;ird &amp;" in html


def test_18_determinism():
    e1, h1, _ = run_env(example_csv())
    e2, h2, _ = run_env(example_csv())
    assert h1 == h2 and e1["html_sha256"] == e2["html_sha256"]


def test_19_quiet_and_plain_modes():
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "f.csv"
        src.write_text(example_csv(), encoding="utf-8")
        out = Path(td) / "o.html"
        p = subprocess.run(
            [PY, str(TOOL), "--csv", str(src), "--out", str(out), "--quiet"],
            capture_output=True, text=True)
        assert p.returncode == 0 and p.stdout == ""
        assert out.exists()


def test_20_single_row_funnel():
    env, _, p = run_env(csv_of([("only", "try_1")]))
    assert p.returncode == 0
    stages = {s["stage"]: (s["count"], s["pct"]) for s in env["stages"]}
    assert stages == {"issued": (1, 100.0), "after_try_1": (0, 0.0),
                      "after_try_2": (0, 0.0), "after_try_3": (0, 0.0),
                      "failed": (0, 0.0)}