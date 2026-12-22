"""Pins for tools/trace_latency_waterfall_svg.py — waterfall SVG CLI (wave 186)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).parent
TOOL = REPO / "tools" / "trace_latency_waterfall_svg.py"
EXAMPLE = REPO / "tools" / "trace_latency_waterfall_example.jsonl"


def _load():
    spec = importlib.util.spec_from_file_location("tlw", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


tlw = _load()


def _lines(rows):
    return [json.dumps(r) for r in rows]


def _rec(trace="t1", span="s1", start=0, dur=100, **kw):
    return {"trace": trace, "span": span, "start_ms": start,
            "dur_ms": dur, **kw}


def _rep(rows, title="Waterfall"):
    return tlw.build_report(_lines(rows), title)


NS = "{http://www.w3.org/2000/svg}"

# ------------------------------------------------------------- golden


def test_pin01_golden_clean_run():
    rows = [json.loads(ln) for ln in
            EXAMPLE.read_text(encoding="utf-8").splitlines()]
    svg, viol, env, rc = _rep(rows)
    assert rc == 0 and viol == []
    assert env["schema"] == "l3-portfolio/trace-latency-waterfall/v1"
    s = env["summary"]
    # debate 550+300=850, search 520+260=780, quick 210
    assert s == {"n_traces": 3, "p50_ms": 780.0, "p95_ms": 850.0,
                 "max_ms": 850.0}
    order = [t["trace"] for t in env["traces_detail"]]
    assert order == ["agent-debate", "agent-search", "agent-quick"]
    assert "<svg" in svg and "</svg>" in svg


def test_pin02_trace_total_is_max_end_not_sum():
    # gaps preserved and overlaps counted once: total = max(start+dur)
    rows = [_rec(trace="g", span="a", start=0, dur=100),
            _rec(trace="g", span="b", start=50, dur=80),   # overlap
            _rec(trace="g", span="c", start=300, dur=50)]  # gap then tail
    _, _, env, rc = _rep(rows)
    assert rc == 0
    t = env["traces_detail"][0]
    assert t["total_ms"] == 350.0  # not 230 (sum) and not 300 (max start)
    assert t["n_spans"] == 3
    # detail spans sorted by (start, span)
    assert [sp["start_ms"] for sp in t["spans"]] == [0, 50, 300]


def test_pin03_nearest_rank_percentiles():
    rows = [_rec(trace=f"t{i}", span="s", start=0, dur=v)
            for i, v in enumerate([100, 200, 300, 400, 500])]
    _, _, env, rc = _rep(rows)
    assert rc == 0
    s = env["summary"]
    # n=5: p50 -> ceil(0.5*5)=3rd = 300; p95 -> ceil(0.95*5)=5th = 500
    assert s["p50_ms"] == 300.0 and s["p95_ms"] == 500.0
    assert s["max_ms"] == 500.0 and s["n_traces"] == 5


def test_pin04_single_trace_p50_eq_p95():
    _, _, env, rc = _rep([_rec(trace="only", span="s", start=0, dur=420)])
    assert rc == 0
    assert env["summary"]["p50_ms"] == 420.0
    assert env["summary"]["p95_ms"] == 420.0


def test_pin05_ordering_law_total_desc_name_asc():
    rows = [_rec(trace="zeta", span="s", start=0, dur=100),
            _rec(trace="alpha", span="s", start=0, dur=100),
            _rec(trace="mid", span="s", start=0, dur=999)]
    _, _, env, rc = _rep(rows)
    assert rc == 0
    order = [t["trace"] for t in env["traces_detail"]]
    assert order == ["mid", "alpha", "zeta"]


# --------------------------------------------------------- violations


def test_pin06_bad_json_violation():
    lines = ['{"trace": "ok", "span": "s", "start_ms": 0, "dur_ms": 5}',
             "{not json"]
    svg, viol, env, rc = tlw.build_report(lines, "T")
    assert viol == [{"kind": "bad_json", "name": "1",
                     "detail": "line is not valid JSON"}]
    # the good record still rendered
    assert env["summary"]["n_traces"] == 1


def test_pin07_bad_record_violations():
    rows = [_rec(trace="a", span=""),                       # empty span
            {"trace": "b", "span": "s", "start_ms": -5, "dur_ms": 1},
            {"trace": "c", "span": "s", "start_ms": 0, "dur_ms": True},
            {"trace": "d", "span": "s", "start_ms": "x", "dur_ms": 1},
            {"trace": "e", "span": "s", "start_ms": 0},      # missing dur
            {"span": "s", "start_ms": 0, "dur_ms": 1}]       # missing trace
    _, viol, env, rc = _rep(rows)
    assert rc == 2
    kinds = [v["kind"] for v in viol]
    assert kinds == ["bad_record"] * 6
    names = [v["name"] for v in viol]
    assert names == ["5", "a", "b", "c", "d", "e"]  # "5" sorts first
    assert env["summary"]["n_traces"] == 0


def test_pin08_empty_input():
    _, viol, env, rc = tlw.build_report(["", "  "], "T")
    assert rc == 2
    assert viol == [{"kind": "empty_input", "name": "",
                     "detail": "no records in input"}]
    assert env["summary"]["n_traces"] == 0


def test_pin09_violations_sorted_kind_name():
    rows = [_rec(trace="z", span="", start=0, dur=1),
            _rec(trace="a", span="", start=0, dur=1),
            _rec(trace="m", span="s", start=-1, dur=1)]
    lines = _lines(rows) + ["oops"]
    _, viol, _, rc = tlw.build_report(lines, "T")
    assert rc == 2
    got = [(v["kind"], v["name"]) for v in viol]
    assert got == sorted(got)
    assert got == [("bad_json", "3"), ("bad_record", "a"),
                   ("bad_record", "m"), ("bad_record", "z")]


# ----------------------------------------------------------- geometry


def _bar(root, tip_needle):
    for r in root.iter(f"{NS}rect"):
        t = r.find(f"{NS}title")
        if t is not None and tip_needle in (t.text or ""):
            return r
    raise AssertionError(f"no bar with tip {tip_needle!r}")


def test_pin10_bar_geometry_law():
    rows = [json.loads(ln) for ln in
            EXAMPLE.read_text(encoding="utf-8").splitlines()]
    svg, _, env, rc = _rep(rows)
    assert rc == 0
    root = ET.fromstring(svg)
    # scale = max total 850; plot x0 = ML = 150; pw = 690
    # retrieval: start 0 dur 320 -> x 150, width round(320/850*690)=260
    r = _bar(root, "agent-search / retrieval:")
    assert int(r.get("x")) == 150
    assert int(r.get("width")) == 260
    # synth: start 550 -> x round(150+550/850*690)=596, end 850 -> w 244
    r = _bar(root, "agent-debate / synth:")
    assert int(r.get("x")) == 596
    assert int(r.get("width")) == 244
    # every bar has a tooltip with real offsets
    assert "550..850 ms (300 ms)" in _bar(
        root, "agent-debate / synth:").find(f"{NS}title").text


def test_pin11_p50_p95_marker_law():
    rows = [json.loads(ln) for ln in
            EXAMPLE.read_text(encoding="utf-8").splitlines()]
    svg, _, env, rc = _rep(rows)
    root = ET.fromstring(svg)
    dashed = [ln for ln in root.iter(f"{NS}line")
              if ln.get("stroke-dasharray") == "6 4"]
    # p50 x = round(150 + 780/850*690) = round(783.18) = 783; p95 x = 840
    xs = sorted(int(ln.get("x1")) for ln in dashed)
    assert xs == [783, 840]
    labels = [t.text for t in root.iter(f"{NS}text")
              if t.text and t.text.startswith(("p50", "p95"))]
    assert "p50 = 780 ms" in labels and "p95 = 850 ms" in labels


def test_pin12_accessibility_law():
    svg, _, env, _ = _rep([_rec(trace="t", span="s", start=0, dur=100)])
    root = ET.fromstring(svg)
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "tw-title tw-desc"
    kids = list(root)
    assert kids[0].tag == f"{NS}title" and kids[0].get("id") == "tw-title"
    assert kids[1].tag == f"{NS}desc" and kids[1].get("id") == "tw-desc"
    desc = kids[1].text or ""
    assert "1 traces" in desc and "100 milliseconds" in desc
    assert "p50" in desc and "p95" in desc


def test_pin13_zero_external_law():
    svg, _, _, _ = _rep([_rec(trace="t", span="s", start=0, dur=100)])
    assert "href=" not in svg and "src=" not in svg and "<script" not in svg
    # http only inside the xmlns identifier
    for line in svg.splitlines():
        if "http" in line:
            assert "xmlns" in line


def test_pin14_escape_law():
    rows = [_rec(trace='a&b<c>d"e', span="x|y", start=0, dur=10)]
    svg, _, env, rc = _rep(rows)
    assert rc == 0
    assert "a&amp;b&lt;c&gt;d&quot;e" in svg
    assert 'a&b<c>d"e' not in svg.replace("xmlns", "")
    # raw names preserved in the envelope (escaping is display-only)
    assert env["traces_detail"][0]["trace"] == 'a&b<c>d"e'


# ------------------------------------------------------------- CLI


def test_pin15_cli_json_and_rc_law(tmp_path):
    out = tmp_path / "wf.svg"
    proc = subprocess.run(
        [sys.executable, str(TOOL), str(EXAMPLE), "--out", str(out),
         "--json"], capture_output=True, text=True)
    assert proc.returncode == 0
    env = json.loads(proc.stdout)
    assert env["schema"] == "l3-portfolio/trace-latency-waterfall/v1"
    assert env["summary"]["p50_ms"] == 780.0
    assert len(env["traces_detail"]) == 3
    assert all("spans" in t for t in env["traces_detail"])
    assert out.exists() and out.with_suffix(".json").exists()
    # rc 2 on violations
    bad = tmp_path / "bad.jsonl"
    bad.write_text("{oops\n", encoding="utf-8")
    proc2 = subprocess.run(
        [sys.executable, str(TOOL), str(bad), "--out", str(out)],
        capture_output=True, text=True)
    assert proc2.returncode == 2
    assert "violations: 1 (bad_json)" in proc2.stderr
    # rc 1 missing input
    proc3 = subprocess.run([sys.executable, str(TOOL)],
                           capture_output=True, text=True)
    assert proc3.returncode == 1


def test_pin16_dogfood_determinism():
    out1 = REPO / "runs" / "trace-latency-waterfall" / "wf1.svg"
    out2 = REPO / "runs" / "trace-latency-waterfall" / "wf2.svg"
    texts = []
    for out in (out1, out2):
        proc = subprocess.run(
            [sys.executable, str(TOOL), str(EXAMPLE), "--out", str(out)],
            capture_output=True, text=True)
        assert proc.returncode == 0
        texts.append(out.read_text(encoding="utf-8"))
    assert texts[0] == texts[1]  # byte-identical, no wall clock
    svg = texts[0]
    assert "p50 = 780 ms" in svg and "p95 = 850 ms" in svg
    assert "agent-debate" in svg and "agent-quick" in svg
    out1.unlink()
    out2.unlink()
