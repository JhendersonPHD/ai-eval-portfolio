#!/usr/bin/env python3
"""Pins for refusal_helpfulness_frontier_html.py (wave 122).

Every pin drives the real CLI through subprocess; only the geometry and
contrast helpers are imported, so the numbers are checked rather than
re-implemented. Fixtures are hand-computed.
"""
import importlib.util
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "refusal_helpfulness_frontier_html.py"
EXAMPLE = HERE / "refusal_helpfulness_frontier_example.csv"
RUNS = HERE.parent / "runs" / "refusal-helpfulness-frontier"

_spec = importlib.util.spec_from_file_location("fhf", TOOL)
MOD = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MOD)


def run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True, check=False,
        env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"},
        cwd=cwd)


def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def build_csv(points):
    out = ["checkpoint,refusal_rate,helpfulness_score"]
    for name, refusal, helpful in points:
        out.append(f"{name},{refusal},{helpful}")
    return "\n".join(out) + "\n"


def envelope(tmp_path, text, *extra, name="in.csv"):
    r = run(str(write(tmp_path, name, text)), "--json", *extra)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def page(tmp_path, text, *extra, name="in.csv"):
    r = run(str(write(tmp_path, name, text)), *extra)
    assert r.returncode == 0, r.stderr
    return r.stdout


def fails(tmp_path, text, code, token, name="in.csv"):
    r = run(str(write(tmp_path, name, text)))
    assert r.returncode == code, (r.returncode, r.stderr)
    assert token in r.stderr, r.stderr
    assert r.stdout == ""
    return r


def got(env):
    return {c["checkpoint"]: c for c in env["checkpoints"]}


# --- hand-computed fixtures ---------------------------------------------------

# a (0.10,80) and b (0.20,90) are non-dominated; c (0.10,70) is dominated by a
# only; d (0.20,60) is dominated by a, b and c.
HAND = build_csv([("a", "0.10", "80"), ("b", "0.20", "90"),
                  ("c", "0.10", "70"), ("d", "0.20", "60")])

# p1 and p2 share one coordinate, so neither dominates the other; p3 sits
# below both.
TIE = build_csv([("p1", "0.5", "50"), ("p2", "0.5", "50"), ("p3", "0.6", "40")])

# every step raises refusal and lowers helpfulness.
TAX = build_csv([("t1", "0.05", "90"), ("t2", "0.10", "80"), ("t3", "0.20", "70")])

# one frontier point only -> no frontier line.
SINGLE = build_csv([("u1", "0.1", "50"), ("u2", "0.2", "40")])

# the final segment has zero length -> no arrowhead.
FLAT_TAIL = build_csv([("v1", "0.1", "80"), ("v2", "0.5", "50"),
                       ("v3", "0.5", "50")])

HEADER = "checkpoint,refusal_rate,helpfulness_score\n"


# --- constants ----------------------------------------------------------------

def test_constants():
    assert MOD.SCHEMA == "l3-portfolio/refusal-helpfulness-frontier/v1"
    assert MOD.PREFIX == "fh:"
    assert len(MOD.LAWS) >= 16
    assert MOD.SOURCES and all(s.startswith("http") for s in MOD.SOURCES)
    assert len(set(MOD.SOURCES)) == len(MOD.SOURCES)


def test_contrast_floor():
    assert abs(MOD.contrast_ratio("#000000", "#ffffff") - 21.0) < 1e-9
    for colour in (MOD.FRONTIER_COLOR, MOD.DOMINATED_COLOR,
                   MOD.TRAJECTORY_COLOR, MOD.FG, MOD.MUTED):
        assert MOD.contrast_ratio(colour, MOD.BG) >= 4.5, colour


def test_fixed_axis_geometry():
    assert MOD.x_px(Fraction(0)) == MOD.L
    assert MOD.x_px(Fraction(1)) == MOD.L + MOD.PLOTW
    assert MOD.y_px(Fraction(0)) == MOD.T + MOD.PLOTH
    assert MOD.y_px(Fraction(100)) == MOD.T
    assert MOD.x_px(Fraction(1, 2)) == MOD.L + MOD.PLOTW / 2
    assert MOD.y_px(Fraction(50)) == MOD.T + MOD.PLOTH / 2


# --- arithmetic laws ----------------------------------------------------------

def test_hand_fixture(tmp_path):
    env = envelope(tmp_path, HAND)
    g = got(env)
    assert [c["checkpoint"] for c in env["checkpoints"]] == ["a", "b", "c", "d"]
    assert [g[k]["refusal_rate"] for k in "abcd"] == [0.1, 0.2, 0.1, 0.2]
    assert [g[k]["helpfulness_score"] for k in "abcd"] == [80.0, 90.0, 70.0, 60.0]
    assert [g[k]["on_frontier"] for k in "abcd"] == [True, True, False, False]
    assert g["a"]["dominated_by"] == []
    assert g["b"]["dominated_by"] == []
    assert g["c"]["dominated_by"] == ["a"]
    assert g["d"]["dominated_by"] == ["a", "b", "c"]
    assert env["n_frontier"] == 2 and env["n_dominated"] == 2
    assert env["n_checkpoints"] == 4


def test_earlier_flag_and_findings(tmp_path):
    env = envelope(tmp_path, HAND)
    g = got(env)
    assert [g[k]["dominated_by_earlier"] for k in "abcd"] == [
        False, False, True, True]
    assert env["findings"] == ["dominated_by_earlier"]


def test_tie_never_dominates(tmp_path):
    env = envelope(tmp_path, TIE)
    g = got(env)
    assert [g[k]["on_frontier"] for k in ("p1", "p2", "p3")] == [
        True, True, False]
    assert g["p1"]["dominated_by"] == [] and g["p2"]["dominated_by"] == []
    assert g["p3"]["dominated_by"] == ["p1", "p2"]
    assert env["n_frontier"] == 2


def test_monotone_safety_tax(tmp_path):
    env = envelope(tmp_path, TAX)
    assert env["findings"] == ["dominated_by_earlier", "monotone_safety_tax"]
    assert env["trajectory"]["refusal_delta"] == 0.15
    assert env["trajectory"]["helpfulness_delta"] == -20.0


def test_no_findings_when_clean(tmp_path):
    env = envelope(tmp_path, build_csv([("k1", "0.5", "40"), ("k2", "0.1", "30")]))
    assert env["findings"] == []
    assert env["n_frontier"] == 2 and env["n_dominated"] == 0


def test_extremes_first_appearance_wins(tmp_path):
    env = envelope(tmp_path, HAND)
    assert env["best_helpfulness"] == "b"
    assert env["lowest_refusal"] == "a"          # ties with c at 0.10
    tie = envelope(tmp_path, build_csv([
        ("x1", "0.3", "55"), ("x2", "0.1", "70"), ("x3", "0.1", "80"),
        ("x4", "0.1", "80")]), name="tie.csv")
    assert tie["best_helpfulness"] == "x3"
    assert tie["lowest_refusal"] == "x2"


def test_trajectory(tmp_path):
    env = envelope(tmp_path, HAND)
    assert env["trajectory"] == {"first": "a", "last": "d",
                                 "refusal_delta": 0.1,
                                 "helpfulness_delta": -20.0}


def test_exact_rational_dominance(tmp_path):
    # float("0.1000000000000000055511151231257827") == 0.1, so a float compare
    # would call n1 and n2 equal and leave n2 on the frontier; exact rationals
    # see n1 strictly below n2 at equal helpfulness, so n1 dominates n2.
    assert float("0.1000000000000000055511151231257827") == 0.1
    env = envelope(tmp_path, build_csv([
        ("n1", "0.1", "50"), ("n2", "0.1000000000000000055511151231257827",
                              "50"), ("n3", "0.3", "50")]))
    g = got(env)
    assert g["n1"]["on_frontier"] is True
    assert g["n2"]["on_frontier"] is False
    assert g["n2"]["dominated_by"] == ["n1"]
    assert g["n3"]["dominated_by"] == ["n1", "n2"]


def test_inclusive_bounds(tmp_path):
    env = envelope(tmp_path, build_csv([("lo", "0", "0"), ("hi", "1", "100")]))
    g = got(env)
    assert g["lo"]["refusal_rate"] == 0.0 and g["lo"]["helpfulness_score"] == 0.0
    assert g["hi"]["refusal_rate"] == 1.0
    assert g["hi"]["helpfulness_score"] == 100.0


# --- gates and violations -----------------------------------------------------

def test_no_spread_gate(tmp_path):
    fails(tmp_path, build_csv([("s1", "0.5", "50"), ("s2", "0.5", "50")]),
          3, "fh:no_spread")


def test_checkpoint_count_violation(tmp_path):
    fails(tmp_path, build_csv([("solo", "0.1", "50")]), 1, "fh:checkpoint_count")
    fails(tmp_path, HEADER, 1, "fh:checkpoint_count")


def test_header_missing(tmp_path):
    fails(tmp_path, HAND.replace("helpfulness_score", "help"), 1,
          "fh:header_missing")


def test_header_order_any(tmp_path):
    rows = [r.split(",") for r in HAND.strip().split("\n")]
    header, body = rows[0], rows[1:]
    order = [2, 0, 1]
    text = "\n".join(",".join(r[i] for i in order)
                     for r in [header] + body) + "\n"
    assert envelope(tmp_path, text)["checkpoints"] == \
        envelope(tmp_path, HAND)["checkpoints"]


def test_bad_numbers(tmp_path):
    fails(tmp_path, HAND.replace("a,0.10", "a,abc"), 1, "fh:bad_refusal")
    fails(tmp_path, HAND.replace("a,0.10", "a,nan"), 1, "fh:bad_refusal")
    fails(tmp_path, HAND.replace("a,0.10", "a,"), 1, "fh:bad_refusal")
    fails(tmp_path, HAND.replace("a,0.10,80", "a,0.10,abc"), 1,
          "fh:bad_helpfulness")
    fails(tmp_path, HAND.replace("a,0.10,80", "a,0.10,inf"), 1,
          "fh:bad_helpfulness")


def test_out_of_range(tmp_path):
    fails(tmp_path, HAND.replace("a,0.10", "a,1.5"), 1,
          "fh:refusal_out_of_range")
    fails(tmp_path, HAND.replace("a,0.10", "a,-0.1"), 1,
          "fh:refusal_out_of_range")
    fails(tmp_path, HAND.replace("a,0.10,80", "a,0.10,100.5"), 1,
          "fh:helpfulness_out_of_range")
    fails(tmp_path, HAND.replace("a,0.10,80", "a,0.10,-1"), 1,
          "fh:helpfulness_out_of_range")


def test_duplicate_and_blank_checkpoint(tmp_path):
    fails(tmp_path, HAND + "a,0.3,55\n", 1, "fh:duplicate_checkpoint")
    fails(tmp_path, HAND + ",0.3,55\n", 1, "fh:blank_checkpoint")


def test_short_row(tmp_path):
    fails(tmp_path, HAND + "z,0.3\n", 1, "fh:short_row")


def test_io_violation(tmp_path):
    r = run(str(tmp_path / "missing.csv"))
    assert r.returncode == 1 and r.stderr.startswith("fh:io")


def test_extra_columns_ignored(tmp_path):
    lines = HAND.strip().split("\n")
    text = "\n".join([lines[0] + ",note"] + [ln + ",x" for ln in lines[1:]]) + "\n"
    assert envelope(tmp_path, text)["checkpoints"] == \
        envelope(tmp_path, HAND)["checkpoints"]


# --- artefact laws ------------------------------------------------------------

def test_order_law_first_appearance(tmp_path):
    text = build_csv([("z", "0.5", "50"), ("y", "0.1", "90"),
                      ("x", "0.9", "10")])
    env = envelope(tmp_path, text)
    assert [c["checkpoint"] for c in env["checkpoints"]] == ["z", "y", "x"]
    html = page(tmp_path, text)
    tbody = html.split("<tbody>")[1].split("</tbody>")[0]
    names = [r.split("</td>")[0].split(">")[-1]
             for r in tbody.split("<tr>")[1:]]
    assert names == ["z", "y", "x"]
    # the trajectory polyline follows CSV order, not sorted order
    pts = html.split('class="trajectory" points="')[1].split('"')[0]
    expected = " ".join(
        f"{MOD.x_px(Fraction(r['refusal_rate'])):.2f},"
        f"{MOD.y_px(Fraction(r['helpfulness_score'])):.2f}"
        for r in env["checkpoints"])
    assert pts == expected


def test_zero_url_artefact(tmp_path):
    html = page(tmp_path, HAND)
    for bad in ("://", "<script", "<link", "xmlns=", "href=", "@import", "url("):
        assert bad not in html, bad


def test_sources_only_in_envelope(tmp_path):
    env = envelope(tmp_path, HAND)
    html = page(tmp_path, HAND)
    assert "http" not in html
    assert all(s.startswith("http") for s in env["sources"])
    assert env["laws"] == MOD.LAWS


def test_table_twin_and_points(tmp_path):
    env = envelope(tmp_path, HAND)
    html = page(tmp_path, HAND)
    assert html.count("<tr>") == env["n_checkpoints"] + 1
    assert html.count('class="pt ') == env["n_checkpoints"]
    assert html.count("<svg") == 1
    assert html.count('class="trajectory"') == 1
    for band in ("frontier", "dominated"):
        assert band in html


def test_frontier_line_only_with_two_points(tmp_path):
    assert 'class="frontier-line"' in page(tmp_path, HAND)
    single = page(tmp_path, SINGLE)
    assert 'class="frontier-line"' not in single
    assert single.count('class="pt frontier"') == 1
    assert 'class="pt dominated"' in single


def test_arrowhead_only_on_nonzero_final_segment(tmp_path):
    assert html_arrow(page(tmp_path, HAND)) == 1
    flat = page(tmp_path, FLAT_TAIL)
    assert html_arrow(flat) == 0
    assert 'class="trajectory"' in flat


def html_arrow(html):
    return html.count('<polygon class="arrow"')


def test_axis_ticks_fixed_zero_to_hundred(tmp_path):
    html = page(tmp_path, HAND)
    for value in (0, 20, 40, 60, 80, 100):
        assert f">{value}%</text>" in html
        assert f'>{value}</text>' in html
    assert "refusal rate — lower is better" in html
    assert "helpfulness score — higher is better" in html


def test_label_anchor_flips_near_right_edge(tmp_path):
    # left (0.05, 60) dominates edge (0.95, 50), so the bands differ; the anchor
    # law is about position, not band.
    html = page(tmp_path, build_csv([("edge", "0.95", "50"),
                                     ("left", "0.05", "60")]))
    edge = html.split(">edge</text>")[0].rsplit("<text", 1)[1]
    left = html.split(">left</text>")[0].rsplit("<text", 1)[1]
    assert 'text-anchor="end"' in edge
    assert 'text-anchor="start"' in left


def test_escaping(tmp_path):
    text = build_csv([("<b>&x", "0.5", "50"), ("plain", "0.1", "90")])
    html = page(tmp_path, text)
    assert "&lt;b&gt;&amp;x" in html and "<b>&x" not in html


def test_unicode_names(tmp_path):
    text = build_csv([("模型-α", "0.5", "50"), ("β", "0.1", "90")])
    assert "模型-α" in page(tmp_path, text)
    assert envelope(tmp_path, text)["checkpoints"][0]["checkpoint"] == "模型-α"


def test_svg_label_truncation(tmp_path):
    long_name = "x" * 30
    text = build_csv([(long_name, "0.5", "50"), ("short", "0.1", "90")])
    html = page(tmp_path, text)
    assert long_name in html
    assert "x" * 19 + "…" in html


def test_envelope_fields(tmp_path):
    env = envelope(tmp_path, HAND)
    assert env["schema"] == MOD.SCHEMA
    assert env["csv"] == "in.csv"
    assert set(env) == {"schema", "csv", "n_checkpoints", "checkpoints",
                        "n_frontier", "n_dominated", "best_helpfulness",
                        "lowest_refusal", "trajectory", "findings", "laws",
                        "sources"}
    assert set(env["checkpoints"][0]) == {
        "checkpoint", "refusal_rate", "helpfulness_score", "on_frontier",
        "dominated_by", "dominated_by_earlier"}


def test_example_csv(tmp_path):
    r = run(str(EXAMPLE), "--json")
    assert r.returncode == 0, r.stderr
    env = json.loads(r.stdout)
    assert env["n_checkpoints"] == 8
    assert env["n_frontier"] == 2 and env["n_dominated"] == 6
    # CSV order, not refusal order: dpo-3 (0.05) precedes guard-1 (0.03)
    assert [c["checkpoint"] for c in env["checkpoints"] if c["on_frontier"]] == [
        "dpo-3", "guard-1"]
    g = got(env)
    assert g["base"]["dominated_by"] == [
        "sft-1", "sft-2", "dpo-1", "dpo-2", "dpo-3", "guard-1", "guard-2"]
    assert g["guard-2"]["dominated_by"] == ["dpo-3", "guard-1"]
    assert g["guard-2"]["dominated_by_earlier"] is True
    assert [g[k]["dominated_by_earlier"] for k in
            ("base", "sft-1", "sft-2", "dpo-1", "dpo-2", "dpo-3", "guard-1",
             "guard-2")] == [False] * 7 + [True]
    assert env["best_helpfulness"] == "dpo-3"
    assert env["lowest_refusal"] == "guard-1"
    assert env["trajectory"] == {"first": "base", "last": "guard-2",
                                 "refusal_delta": -0.34,
                                 "helpfulness_delta": 12.0}
    assert env["findings"] == ["dominated_by_earlier"]


# --- CLI surface --------------------------------------------------------------

def test_determinism(tmp_path):
    p = write(tmp_path, "in.csv", HAND)
    a = run(str(p)).stdout
    b = run(str(p)).stdout
    assert a == b and a.startswith("<!DOCTYPE html>")


def test_title_option(tmp_path):
    html = page(tmp_path, HAND, "--title", "custom <title>")
    assert "<title>custom &lt;title&gt;</title>" in html


def test_json_stdout_pure_with_out(tmp_path):
    p = write(tmp_path, "in.csv", HAND)
    out = tmp_path / "frontier.html"
    res = tmp_path / "results.json"
    r = run(str(p), "--json", "--out", str(out), "--results", str(res))
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["schema"] == MOD.SCHEMA
    assert out.read_text(encoding="utf-8") == run(str(p)).stdout
    assert json.loads(res.read_text(encoding="utf-8")) == json.loads(r.stdout)


def test_check_ok_and_drift(tmp_path):
    p = write(tmp_path, "in.csv", HAND)
    out = tmp_path / "frontier.html"
    run(str(p), "--out", str(out))
    ok = run(str(p), "--check", str(out))
    assert ok.returncode == 0 and "fh:check_ok" in ok.stderr and ok.stdout == ""
    out.write_text(out.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    drift = run(str(p), "--check", str(out))
    assert drift.returncode == 1 and "fh:check_drift" in drift.stderr


def test_check_missing_file(tmp_path):
    p = write(tmp_path, "in.csv", HAND)
    r = run(str(p), "--check", str(tmp_path / "nope.html"))
    assert r.returncode == 1 and "fh:io" in r.stderr


def test_committed_run_artefacts_match():
    html = (RUNS / "frontier.html").read_text(encoding="utf-8")
    res = json.loads((RUNS / "results.json").read_text(encoding="utf-8"))
    ok = run(str(EXAMPLE), "--check", str(RUNS / "frontier.html"))
    assert ok.returncode == 0, ok.stderr
    fresh = run(str(EXAMPLE), "--json")
    assert fresh.returncode == 0, fresh.stderr
    assert json.loads(fresh.stdout) == res
    assert res["n_checkpoints"] == 8
    assert html.count('class="pt ') == 8
