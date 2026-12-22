"""Targeted unit tests for action_cost_pareto_card.py (wave 230).

17 pins: census/step-cost/success laws, dominance law (incl. exact-tie
non-domination), frontier order law, verdict law, findings order law,
HTML structure + zero-CDN law, mirror law, SVG geometry law (circle
count + frontier polyline), degenerate-window scale law, CSV error
codes, determinism + html_sha256, JSON envelope roundtrip, rc + verdict
gate laws, title/stdout laws, stdlib-only law.
"""

from __future__ import annotations

import ast
import contextlib
import io
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import action_cost_pareto_card as acpc  # noqa: E402

CLI = HERE / "action_cost_pareto_card.py"
EXAMPLE = HERE / "action_cost_pareto_example.csv"
HEADER = "config,task_id,steps,success"


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _csv(*rows):
    return "\n".join((HEADER, *rows)) + "\n"


def _code(text):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        try:
            acpc.parse(text)
            return None
        except SystemExit:
            pass
    return err.getvalue().strip().removeprefix("acpc: ") or None


def _recompute(text):
    """Independent per-config re-derivation (no acpc code involved)."""
    agg: dict[str, dict] = {}
    lines = text.strip().splitlines()[1:]
    for line in lines:
        config, _task, steps, success = line.split(",")
        g = agg.setdefault(config, {"n": 0, "steps": 0, "ok": 0})
        g["n"] += 1
        g["steps"] += int(steps)
        g["ok"] += int(success)
    return {
        name: (round(g["steps"] / g["n"], 3), round(g["ok"] / g["n"], 3))
        for name, g in agg.items()
    }


# ------------------------------------------------------------ census + aggregation laws


def test_example_census_and_frontier_laws():
    env, _ = acpc.run(load_example())
    assert env["schema"] == "l3-portfolio/action-cost-pareto-card/v1"
    assert env["census"] == {
        "configs": 4, "tasks": 24, "frontier": 2, "dominated": 2}
    assert env["verdict"] == "FAIL"
    # FRONTIER ORDER LAW: ascending cost -> retry-cheap (1.833) then plan-first (2.5)
    assert env["frontier"] == ["retry-cheap", "plan-first"]


def test_step_cost_and_success_laws():
    env, _ = acpc.run(load_example())
    truth = _recompute(load_example())
    got = {c["config"]: (c["cost"], c["rate"]) for c in env["configs"]}
    assert got == truth
    assert truth["retry-cheap"] == (1.833, 0.667)
    assert truth["plan-first"] == (2.5, 1.0)


def test_dominance_law():
    env, _ = acpc.run(load_example())
    by = {c["config"]: c for c in env["configs"]}
    # plan-first (2.5, 1.0) dominates baseline (3.0, 0.833) and verify-heavy.
    assert by["baseline"]["dominated_by"] == ["plan-first"]
    assert by["verify-heavy"]["dominated_by"] == ["baseline", "plan-first"]
    assert by["baseline"]["on_frontier"] is False
    assert by["retry-cheap"]["on_frontier"] is True
    assert by["plan-first"]["on_frontier"] is True


def test_exact_tie_never_dominates():
    # Same cost AND same rate -> neither dominates (strict component missing).
    env, _ = acpc.run(_csv(
        "twin-a,x1,2,1", "twin-b,x1,2,1"))
    by = {c["config"]: c for c in env["configs"]}
    assert by["twin-a"]["dominated_by"] == []
    assert by["twin-b"]["dominated_by"] == []
    assert env["verdict"] == "PASS"
    assert env["frontier"] == ["twin-a", "twin-b"]  # name tie-break


def test_frontier_order_and_verdict_pass_law():
    env, _ = acpc.run(_csv("solo,x1,3,1", "solo,x2,1,0"))
    assert env["verdict"] == "PASS"
    assert env["census"] == {"configs": 1, "tasks": 2, "frontier": 1,
                             "dominated": 0}
    assert env["frontier"] == ["solo"]
    assert (env["verdict"] == "PASS") == (env["census"]["dominated"] == 0)


# ------------------------------------------------------------ findings laws


def test_findings_order_and_content_law():
    env, _ = acpc.run(load_example())
    assert [f["config"] for f in env["findings"]] == ["baseline",
                                                      "verify-heavy"]
    assert {f["config"]: f["dominated_by"] for f in env["findings"]} == {
        "baseline": ["plan-first"],
        "verify-heavy": ["baseline", "plan-first"],
    }
    # shuffled input rows -> identical findings (order law is content-derived)
    shuffled = "\n".join(
        [HEADER] + load_example().strip().splitlines()[1:][::-1]) + "\n"
    env2, _ = acpc.run(shuffled)
    assert env2["findings"] == env["findings"]


def test_multi_dominator_finding_law():
    env, _ = acpc.run(_csv(
        "mid,x1,2,1", "mid,x2,2,1",
        "cheap,x1,5,0",
        "slow,x1,6,0"))
    by = {c["config"]: c for c in env["configs"]}
    # cheap (5.0, 0.0) is dominated by mid (2.0, 1.0); slow (6.0, 0.0) is
    # dominated by BOTH mid and cheap (cheaper with equal success rate).
    assert by["cheap"]["dominated_by"] == ["mid"]
    assert by["slow"]["dominated_by"] == ["cheap", "mid"]
    assert [f["config"] for f in env["findings"]] == ["cheap", "slow"]


# ------------------------------------------------------------ html structure + mirror


def test_html_structure_and_zero_cdn_laws():
    env, card = acpc.run(load_example())
    assert card.startswith("<!doctype html>\n")
    assert card.endswith("</html>\n")
    assert "<svg" in card and "</svg>" in card
    assert "#0d1117" in card  # dark theme
    assert "http" not in card  # ZERO-CDN LAW
    assert 'role="img"' in card and "aria-label" in card


def test_mirror_law():
    env, card = acpc.run(load_example())
    c = env["census"]
    assert f"configs: {c['configs']}" in card
    assert f"tasks: {c['tasks']}" in card
    for cfg in env["configs"]:
        assert f"<td>{cfg['config']}</td>" in card
        assert f"<td>{cfg['cost']:.3f}</td>" in card
        assert f"<td>{cfg['rate']:.3f}</td>" in card
        cls = "FRONTIER" if cfg["on_frontier"] else "DOMINATED"
        assert f">{cls}</td>" in card
    for f in env["findings"]:
        assert f'<td>{", ".join(f["dominated_by"])}</td>' in card


def test_svg_geometry_law():
    env, card = acpc.run(load_example())
    # exactly one circle per config
    assert card.count("<circle") == env["census"]["configs"]
    # frontier polyline has exactly len(frontier) points, in frontier order
    if len(env["frontier"]) >= 2:
        line = next(ln for ln in card.splitlines() if "<polyline" in ln)
        pts = line.split('points="')[1].split('"')[0].split()
        assert len(pts) == len(env["frontier"])


def test_degenerate_window_scale_law():
    # all costs equal -> zero-span window padded, points stay inside plot box
    env, card = acpc.run(_csv("a,x1,3,1", "b,x1,3,0"))
    xs = [float(ln.split('cx="')[1].split('"')[0])
          for ln in card.splitlines()
          if "<circle" in ln]
    ys = [float(ln.split('cy="')[1].split('"')[0])
          for ln in card.splitlines()
          if "<circle" in ln]
    assert xs and all(64 <= x <= 64 + acpc.PLOT_W for x in xs)
    assert all(48 <= y <= 48 + acpc.PLOT_H for y in ys)
    assert env["census"]["dominated"] == 1


# ------------------------------------------------------------ csv laws


def test_csv_error_codes():
    assert _code("foo\na,x,1,1\n") == "bad_header"
    assert _code("") == "bad_header"
    assert _code(HEADER + "\n") == "empty"
    assert _code(HEADER + "\na,x,1\n") == "bad_field_count_line_2"
    assert _code(HEADER + "\n,x1,1,1\n") == "bad_row_line_2"
    assert _code(HEADER + "\na,x,1,1\na,x,2,0\n") == "dup_row_line_3"
    assert _code(HEADER + "\na,x,z,1\n") == "bad_steps_line_2"
    assert _code(HEADER + "\na,x,-1,1\n") == "bad_steps_line_2"
    assert _code(HEADER + "\na,x,1,2\n") == "bad_success_line_2"
    assert _code(HEADER + "\na,x,1,true\n") == "bad_success_line_2"


# ------------------------------------------------------------ determinism + envelope


def test_determinism_subprocess_and_sha(tmp_path):
    outs = []
    for n in range(2):
        p = subprocess.run(
            [sys.executable, str(CLI), str(EXAMPLE),
             "--out", str(tmp_path / f"card{n}.html")],
            capture_output=True, text=True)
        assert p.returncode == 3  # fixture verdict FAIL
        assert p.stderr.startswith("acpc: wrote")
        outs.append((tmp_path / f"card{n}.html").read_bytes())
    assert outs[0] == outs[1]
    env = json.loads(subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--json"],
        capture_output=True, text=True).stdout)
    import hashlib
    assert hashlib.sha256(outs[0]).hexdigest() == env["html_sha256"]


def test_json_envelope_roundtrip():
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--json"],
                       capture_output=True, text=True)
    env = json.loads(p.stdout)
    assert env["schema"] == "l3-portfolio/action-cost-pareto-card/v1"
    assert set(env["census"]) == {"configs", "tasks", "frontier", "dominated"}
    assert "html_sha256" in env


# ------------------------------------------------------------ CLI laws


def test_rc_and_verdict_gate_laws(tmp_path):
    good = tmp_path / "good.csv"
    good.write_text(_csv("solo,x1,2,1"), encoding="utf-8")
    p_pass = subprocess.run([sys.executable, str(CLI), str(good)],
                            capture_output=True, text=True)
    assert p_pass.returncode == 0
    p_gate_pass = subprocess.run(
        [sys.executable, str(CLI), str(good), "--fail-on-verdict"],
        capture_output=True, text=True)
    assert p_gate_pass.returncode == 0
    p_fail = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                            capture_output=True, text=True)
    assert p_fail.returncode == 3
    p_gate = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--fail-on-verdict"],
        capture_output=True, text=True)
    assert p_gate.returncode == 4
    p_bad = subprocess.run(
        [sys.executable, str(CLI), str(tmp_path / "nope.csv")],
        capture_output=True, text=True)
    assert p_bad.returncode == 3
    assert p_bad.stderr.startswith("acpc: bad_input")


def test_title_and_stdout_laws():
    env, card = acpc.run(load_example(), title="Custom title")
    assert env["title"] == "Custom title"
    assert "<title>Custom title" in card
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--quiet"],
                       capture_output=True, text=True)
    assert p.stdout == ""
    assert p.returncode == 3


def test_stdlib_only_law():
    src = CLI.read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    assert mods <= {"__future__", "argparse", "csv", "hashlib", "html",
                    "io", "json", "sys"}