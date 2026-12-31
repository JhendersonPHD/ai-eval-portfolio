"""Pins for tools/trace_latency_histogram_svg.py — latency-histogram SVG CLI.

Covers the contract a consumer relies on: the JSONL row law and its
fail-closed violations, the nice-step bin law and closed top edge, the
nearest-rank percentile law (including n == 1 and all-equal input), the
count/conservation law, the SLO law with its off-scale clamp, the
accessibility and zero-external laws, label non-collision, determinism, and
the CLI rc contract. Fixture data is written to tmp_path only.
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).parent
TOOL = REPO / "tools" / "trace_latency_histogram_svg.py"
EXAMPLE = REPO / "tools" / "trace_latency_histogram_example.jsonl"

NS = "{http://www.w3.org/2000/svg}"
MARK_LABEL_RE = re.compile(r'<text x="([\d.]+)" y="([\d.]+)" fill="#ffd166"'
                           r'[^>]*text-anchor="(\w+)"[^>]*>(p\d\d) ([\d.]+)</text>')
TICK_LABEL_RE = re.compile(r'y="\d+" fill="#8b98a9" font-size="11" '
                           r'text-anchor="middle"[^>]*>([\d.]+)</text>')


def _load():
    spec = importlib.util.spec_from_file_location("tlh", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


tlh = _load()


def _lines(values, **extra):
    return [json.dumps({"latency_ms": v, **extra}) for v in values]


def _rep(values, **kw):
    return tlh.build_report(_lines(values), **kw)


def _run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


# ------------------------------------------------------------- input law


def test_clean_example_renders_and_summarises():
    rows = [json.loads(ln) for ln in EXAMPLE.read_text(encoding="utf-8").splitlines()]
    svg, viol, env, rc = tlh.build_report(
        [json.dumps(r) for r in rows], slo_ms=800.0)
    assert rc == 0 and viol == []
    assert env["schema"] == "l3-portfolio/trace-latency-histogram/v1"
    s = env["summary"]
    assert s["n"] == 20
    assert (s["min_ms"], s["max_ms"]) == (120.0, 1480.0)
    assert (s["p50_ms"], s["p95_ms"], s["p99_ms"]) == (260.0, 1150.0, 1480.0)
    assert s["step_ms"] == 200.0 and s["n_bins"] == 8
    assert s["slo_ms"] == 800.0 and s["over_slo"] == 3
    assert svg.startswith("<svg") and svg.endswith("</svg>\n")


def test_blank_lines_are_skipped_not_violations():
    svg, viol, env, rc = tlh.build_report(
        ['{"latency_ms": 10}', "", "   ", '{"latency_ms": 20}'])
    assert rc == 0 and viol == []
    assert env["summary"]["n"] == 2


@pytest.mark.parametrize("bad,kind,name", [
    ("{oops", "bad_json", "0"),
    ("[1, 2]", "bad_record", "0"),
    ('{"latency_ms": "fast"}', "bad_record", "0"),
    ('{"latency_ms": true}', "bad_record", "0"),
    ('{"latency_ms": -1}', "bad_record", "0"),
    ('{"latency_ms": null}', "bad_record", "0"),
    ('{"trace": "t1"}', "bad_record", "t1"),
    ('{"latency_ms": 5, "trace": 7}', "bad_record", "0"),
    ('{"latency_ms": 5, "span": 7}', "bad_record", "0"),
])
def test_row_violations_are_fail_closed(bad, kind, name):
    svg, viol, env, rc = tlh.build_report([bad, '{"latency_ms": 10}'])
    assert rc == 2
    assert [v["kind"] for v in viol] == [kind]
    assert viol[0]["name"] == name
    assert viol[0]["detail"]
    # a good row still renders: one bad line does not kill the chart
    assert env["summary"]["n"] == 1
    assert "<svg" in svg


def test_non_finite_latency_is_rejected():
    # JSON cannot carry NaN/Infinity literally; json.loads accepts the tokens
    lines = ['{"latency_ms": NaN}', '{"latency_ms": Infinity}',
             '{"latency_ms": 10}']
    svg, viol, env, rc = tlh.build_report(lines)
    assert rc == 2
    assert [v["kind"] for v in viol] == ["bad_record", "bad_record"]
    assert all("finite" in v["detail"] for v in viol)
    assert env["summary"]["n"] == 1


def test_empty_input_fails_closed():
    svg, viol, env, rc = tlh.build_report([])
    assert rc == 2 and svg == ""
    assert [v["kind"] for v in viol] == ["empty_input"]
    assert env["summary"] is None


def test_violations_sort_deterministically():
    lines = ['{"latency_ms": "x", "trace": "b"}',
             '{"latency_ms": "x", "trace": "a"}',
             "{bad",
             '{"latency_ms": 10}']
    _, viol, _, rc = tlh.build_report(lines)
    assert rc == 2
    assert [(v["kind"], v["name"]) for v in viol] == [
        ("bad_json", "2"), ("bad_record", "a"), ("bad_record", "b")]


# ------------------------------------------------------------- bin law


@pytest.mark.parametrize("raw,expected", [
    (0.0, 1.0), (-5.0, 1.0), (0.3, 0.5), (1.0, 1.0), (1.2, 2.0),
    (2.5, 2.5), (3.0, 5.0), (9.0, 10.0), (123.0, 200.0),
])
def test_nice_step_law(raw, expected):
    assert tlh.nice_step(raw) == expected


def test_bin_edges_are_half_open_with_closed_top():
    # target_bins=3 over max 300 -> nice_step(100) == 100: [0,100) [100,200) [200,300]
    svg, viol, env, rc = _rep([0, 99.9, 100, 199.9, 200, 300], target_bins=3)
    assert rc == 0
    binned = env["bins"]
    assert [b["count"] for b in binned] == [2, 2, 2]
    assert [b["low_ms"] for b in binned] == [0.0, 100.0, 200.0]
    # the max value lands in the LAST bin, not a phantom 4th bin
    assert env["summary"]["n_bins"] == 3
    assert sum(b["count"] for b in binned) == 6


def test_counts_conserve_rows_and_shares_sum_to_one():
    values = [i * 7.5 for i in range(1, 61)]
    svg, viol, env, rc = _rep(values)
    assert rc == 0
    counts = [b["count"] for b in env["bins"]]
    assert sum(counts) == len(values)
    assert math.isclose(sum(b["share"] for b in env["bins"]), 1.0, rel_tol=1e-12)


def test_single_value_gives_one_bin_no_divide_by_zero():
    svg, viol, env, rc = _rep([42.0])
    assert rc == 0
    s = env["summary"]
    assert (s["p50_ms"], s["p95_ms"], s["p99_ms"]) == (42.0, 42.0, 42.0)
    # nice_step(42 / 12) == 5 -> 9 bins; the lone value lands in the last one
    assert s["step_ms"] == 5.0 and s["n_bins"] == 9
    assert [b["count"] for b in env["bins"]] == [0] * 8 + [1]
    assert "<svg" in svg and "NaN" not in svg and "inf" not in svg


def test_all_zero_input_renders():
    svg, viol, env, rc = _rep([0, 0, 0])
    assert rc == 0
    assert env["summary"]["step_ms"] == 1.0
    assert env["summary"]["n_bins"] == 1
    assert env["bins"][0]["count"] == 3
    assert "NaN" not in svg


def test_target_bins_changes_resolution():
    values = [i * 10.0 for i in range(1, 101)]
    _, _, coarse, rc1 = _rep(values, target_bins=4)
    _, _, fine, rc2 = _rep(values, target_bins=40)
    assert rc1 == 0 and rc2 == 0
    assert coarse["summary"]["step_ms"] > fine["summary"]["step_ms"]
    assert coarse["summary"]["n_bins"] < fine["summary"]["n_bins"]
    assert sum(b["count"] for b in fine["bins"]) == 100


# ------------------------------------------------------------- percentile law


def test_nearest_rank_percentile_law():
    values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    ordered = sorted(values)
    assert tlh.percentile(ordered, 0.50) == 50
    assert tlh.percentile(ordered, 0.95) == 100
    assert tlh.percentile(ordered, 0.99) == 100
    assert tlh.percentile(ordered, 1.0) == 100
    assert tlh.percentile([5.0], 0.99) == 5.0
    # ceil(q*n)-1, clamped: n=3, q=0.5 -> index 1
    assert tlh.percentile([1.0, 2.0, 3.0], 0.50) == 2.0


def test_percentiles_ignore_input_order():
    a = _rep([300, 100, 200])[2]["summary"]
    b = _rep([100, 200, 300])[2]["summary"]
    assert a["p50_ms"] == b["p50_ms"] == 200.0
    assert a["p95_ms"] == b["p95_ms"] == 300.0


def test_all_equal_values_collapse_percentiles():
    s = _rep([100.0] * 4)[2]["summary"]
    assert (s["p50_ms"], s["p95_ms"], s["p99_ms"]) == (100.0, 100.0, 100.0)


# ------------------------------------------------------------- SLO law


def test_slo_counts_strictly_greater_only():
    # exactly at the threshold is within budget
    _, _, env, rc = _rep([700, 800, 801, 900], slo_ms=800.0)
    assert rc == 0
    assert env["summary"]["over_slo"] == 2
    svg = tlh.build_report(_lines([700, 800, 801, 900]), slo_ms=800.0)[0]
    assert "over SLO: 2 of 4 (50.0%)" in svg
    assert "SLO 800 ms" in svg


def test_slo_off_scale_clamps_and_says_so():
    svg, _, env, rc = _rep([100, 200], slo_ms=5000.0)
    assert rc == 0
    assert env["summary"]["over_slo"] == 0
    assert "SLO 5000 ms (off scale)" in svg
    # the line is drawn at the last axis edge, inside the viewBox
    match = re.search(r'<line x1="([\d.]+)"[^>]*stroke="#ff6b6b"', svg)
    assert match, svg
    assert 0 <= float(match.group(1)) <= tlh.W


def test_no_slo_means_no_slo_chrome():
    svg, _, env, rc = _rep([100, 200, 300])
    assert rc == 0
    assert env["summary"]["slo_ms"] is None
    assert env["summary"]["over_slo"] is None
    assert "SLO" not in svg
    assert "nearest-rank" in svg


# ------------------------------------------------------------- SVG laws


def test_root_is_accessible_and_title_desc_are_first_two_children():
    svg = _rep([100, 200, 300, 400], slo_ms=250.0)[0]
    root = ET.fromstring(svg)
    assert root.tag == f"{NS}svg"
    assert root.attrib["role"] == "img"
    labelled = root.attrib["aria-labelledby"].split()
    kids = list(root)
    assert [k.tag for k in kids[:2]] == [f"{NS}title", f"{NS}desc"]
    assert [k.attrib["id"] for k in kids[:2]] == labelled
    desc = kids[1].text
    assert "Histogram of 4 latency observations" in desc
    assert "p50 200 ms" in desc and "p95 400 ms" in desc
    assert "SLO 250 ms: 2 of 4 observations over budget." in desc


def test_every_bar_has_a_tooltip_with_range_count_and_share():
    svg, _, env, _ = _rep([100, 150, 200, 250, 300])
    root = ET.fromstring(svg)
    bars = [g for g in root.iter(f"{NS}g") if g.attrib.get("class") == "tlh-bar"]
    assert len(bars) == env["summary"]["n_bins"]
    for g in bars:
        title = g.find(f"{NS}title")
        assert title is not None and title.text
        assert re.match(r"^[\d.]+–[\d.]+ ms: \d+ of 5 \(\d+\.\d%\)$", title.text), title.text
        assert g.find(f"{NS}rect") is not None


def test_counts_are_direct_text_never_colour_alone():
    svg, _, env, _ = _rep([100, 150, 200, 250, 300])
    counts = [b["count"] for b in env["bins"]]
    # every non-zero bar's count appears as its own <text>
    for count in counts:
        if count:
            assert f">{count}</text>" in svg
    assert "observations" in svg and "latency (ms)" in svg


def test_percentile_markers_are_labelled_lines():
    svg, _, env, _ = _rep([100, 200, 300, 400, 500])
    labels = MARK_LABEL_RE.findall(svg)
    assert [l[3] for l in labels] == ["p50", "p95", "p99"]
    for _, _, _, name, value in labels:
        assert float(value) == env["summary"][f"{name}_ms"]
    assert svg.count('stroke="#ffd166"') == 3


def test_colliding_percentile_labels_take_separate_rows():
    # all-equal input puts p50/p95/p99 on the same x
    svg, _, _, rc = _rep([100.0] * 4)
    assert rc == 0
    rows = sorted({float(l[1]) for l in MARK_LABEL_RE.findall(svg)})
    assert len(rows) == 3, rows
    # rows stay above the plot and below the subtitle
    for y in rows:
        assert tlh.MT - 40 <= y <= tlh.MT - 4


def test_labels_near_a_canvas_edge_anchor_inward():
    svg, _, _, _ = _rep([100.0] * 4)  # all markers at the right edge
    for _, x, anchor, _, _ in MARK_LABEL_RE.findall(svg):
        if float(x) > tlh.ML + tlh.PLOT_W - tlh.MARK_GAP / 2:
            assert anchor == "end"


def test_x_tick_labels_thin_out_when_bins_are_many():
    values = [i * 3.0 for i in range(400)]
    svg, _, env, _ = _rep(values, target_bins=40)
    assert env["summary"]["n_bins"] > 12
    ticks = [float(v) for v in TICK_LABEL_RE.findall(svg)]
    assert len(ticks) <= 14, ticks
    # the last edge is always labelled, so the axis reads to its end
    assert ticks[-1] == env["summary"]["step_ms"] * env["summary"]["n_bins"]


def test_zero_external_law():
    svg, _, _, _ = _rep([100, 200, 300], slo_ms=250.0)
    for banned in ("<script", "<image", "<link", "xlink:href", "url(", "href",
                   "src=", "@import", "<style"):
        assert banned not in svg, banned
    # the xmlns namespace identifier is not a fetch: it is the only http token
    assert svg.count("http") == 1 and "www.w3.org/2000/svg" in svg


def test_svg_is_well_formed_xml():
    for values, kw in (([100, 200, 300], {}), ([0], {}), ([5] * 9, {"slo_ms": 3.0})):
        svg = _rep(values, **kw)[0]
        ET.fromstring(svg)  # raises on malformed markup


def test_title_is_escaped():
    svg = tlh.build_report(_lines([10, 20]), title='<b>&"quoted"</b>')[0]
    assert "&lt;b&gt;&amp;&quot;quoted&quot;&lt;/b&gt;" in svg
    assert "<b>" not in svg
    ET.fromstring(svg)


def test_determinism_same_input_same_bytes():
    values = [100, 150, 200, 250, 300, 350, 400]
    a = tlh.build_report(_lines(values), slo_ms=300.0)[0]
    b = tlh.build_report(_lines(values), slo_ms=300.0)[0]
    assert a == b
    assert not re.search(r"\d{4}-\d{2}-\d{2}", a), "no wall clock in output"


# ------------------------------------------------------------- CLI law


def test_cli_rc_laws(tmp_path):
    out = tmp_path / "hist.svg"
    proc = _run([str(EXAMPLE), "--out", str(out), "--json", "--slo", "800"])
    assert proc.returncode == 0, proc.stderr
    env = json.loads(proc.stdout)
    assert env["schema"] == "l3-portfolio/trace-latency-histogram/v1"
    assert env["summary"]["over_slo"] == 3
    assert out.exists() and out.with_suffix(".json").exists()
    assert out.read_text(encoding="utf-8").startswith("<svg")

    bad = tmp_path / "bad.jsonl"
    bad.write_text("{oops\n", encoding="utf-8")
    proc2 = _run([str(bad), "--out", str(tmp_path / "b.svg")])
    assert proc2.returncode == 2
    assert "violations: 2 (bad_json, empty_input)" in proc2.stderr

    proc3 = _run([])
    assert proc3.returncode == 1
    assert "input JSONL required" in proc3.stderr

    proc4 = _run([str(tmp_path / "missing.jsonl")])
    assert proc4.returncode == 1

    proc5 = _run([str(EXAMPLE), "--bins", "0"])
    assert proc5.returncode == 1 and "--bins" in proc5.stderr
    proc6 = _run([str(EXAMPLE), "--slo", "-1"])
    assert proc6.returncode == 1 and "--slo" in proc6.stderr


def test_cli_writes_svg_to_stdout_by_default():
    proc = _run([str(EXAMPLE)])
    assert proc.returncode == 0
    assert proc.stdout.startswith("<svg")
    assert proc.stdout.rstrip().endswith("</svg>")


def test_cli_bins_and_title_flags_change_the_output(tmp_path):
    base = _run([str(EXAMPLE)]).stdout
    fine = _run([str(EXAMPLE), "--bins", "40"]).stdout
    titled = _run([str(EXAMPLE), "--title", "Custom title"]).stdout
    assert base != fine
    assert "Custom title" in titled and "Eval trace latency histogram" not in titled


def test_no_writes_outside_the_out_path(tmp_path):
    out = tmp_path / "nested" / "hist.svg"
    proc = _run([str(EXAMPLE), "--out", str(out)])
    assert proc.returncode == 0
    assert sorted(p.name for p in out.parent.iterdir()) == ["hist.json", "hist.svg"]
