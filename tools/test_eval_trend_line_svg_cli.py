"""Unit tests for tools/eval_trend_line_svg_cli.py — input shapes, laws,
accessibility wiring, census round-trip, chart --check drift, gates, CLI rc."""
import base64
import io
import json
import math
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import eval_trend_line_svg_cli as t  # noqa: E402

NS = "{http://www.w3.org/2000/svg}"

HIST = {
    "title": "Accuracy trend",
    "axis_x": "week",
    "axis_y": "accuracy",
    "note": "unit-test fixture",
    "better_is": 1,
    "series": [
        {"name": "A", "points": [{"run": "w1", "value": 0.5},
                                  {"run": "w2", "value": 0.6}]},
        {"name": "B", "points": [{"run": "w1", "value": 0.4},
                                  {"run": "w3", "value": 0.55}]},
    ],
}


def parse(obj_or_text, source="t.json", stem="t"):
    text = obj_or_text if isinstance(obj_or_text, str) else json.dumps(obj_or_text)
    return t.parse_input(text, source, "model", "score", "run", stem)


def render(doc):
    return t.render_svg(doc, t.run_order(doc))


# ---------- input shapes ----------

def test_full_document_shape():
    doc = parse(HIST)
    assert doc["title"] == "Accuracy trend"
    assert doc["axis_x"] == "week" and doc["axis_y"] == "accuracy"
    assert [s["name"] for s in doc["series"]] == ["A", "B"]
    assert doc["series"][0]["points"] == [("w1", 0.5), ("w2", 0.6)]


def test_bare_series_list_shape():
    doc = parse(HIST["series"])
    assert [s["name"] for s in doc["series"]] == ["A", "B"]
    assert doc["title"] == "t"  # stem fallback


def test_bare_point_list_one_series():
    pts = [{"run": "a", "value": 1}, {"run": "b", "value": 2}]
    doc = parse(pts, stem="history")
    assert len(doc["series"]) == 1
    assert doc["series"][0]["name"] == "history"
    assert doc["series"][0]["points"] == [("a", 1.0), ("b", 2.0)]


def test_point_aliases_and_pairs():
    obj = [{"name": "m", "data": [{"x": "r1", "score": 2}, ["r2", 3], 4]}]
    doc = parse(obj)
    assert doc["series"][0]["points"] == [("r1", 2.0), ("r2", 3.0), ("p2", 4.0)]


def test_record_stream_autodetect():
    recs = [{"run": "w1", "model": "A", "score": 0.5},
            {"run": "w1", "model": "B", "score": 0.4},
            {"run": "w2", "model": "A", "score": 0.7}]
    doc = parse(recs)
    assert [s["name"] for s in doc["series"]] == ["A", "B"]
    assert doc["series"][0]["points"] == [("w1", 0.5), ("w2", 0.7)]
    assert doc["series"][1]["points"] == [("w1", 0.4)]


def test_record_stream_custom_fields():
    recs = [{"step": 1, "bench": "gsm", "acc": 0.2}, {"step": 2, "bench": "gsm", "acc": 0.4}]
    doc = t.parse_input(json.dumps(recs), "t.json", "bench", "acc", "step", "t")
    assert doc["series"][0]["name"] == "gsm"
    assert doc["series"][0]["points"] == [("1", 0.2), ("2", 0.4)]


def test_jsonl_stream_with_comments_and_audit_line():
    lines = [
        "# eval history export",
        '{"title": "JSONL trend", "audit": {"schema": "x"}}',
        '{"name": "A", "points": [{"run": "w1", "value": 1}]}',
        "",
        '{"name": "A", "points": [{"run": "w2", "value": 2}]}',
        '{"name": "B", "points": [{"run": "w1", "value": 0.5}]}',
    ]
    doc = parse("\n".join(lines))
    assert doc["title"] == "JSONL trend"
    assert doc["series"][0]["points"] == [("w1", 1.0), ("w2", 2.0)]
    assert [s["name"] for s in doc["series"]] == ["A", "B"]


def test_jsonl_same_name_merges():
    lines = ['{"name": "A", "points": [{"run": "w1", "value": 1}]}',
             '{"name": "A", "points": [{"run": "w2", "value": 2}]}']
    doc = parse("\n".join(lines))
    assert len(doc["series"]) == 1 and len(doc["series"][0]["points"]) == 2


def test_missing_run_filled_positionally():
    doc = parse({"name": "A", "points": [{"value": 5}, {"value": 6}]})
    assert doc["series"][0]["points"] == [("p0", 5.0), ("p1", 6.0)]


# ---------- laws (rc2 contract errors) ----------
def test_duplicate_series_names_l2():
    with pytest.raises(t.InputError, match="duplicate series"):
        parse(HIST["series"] + [{"name": "A", "points": [{"value": 1}]}])


def test_bad_jsonl_line_l1():
    with pytest.raises(t.InputError):
        parse('{"name": "A", "points": [{"run": "w1", "value": 1}]}\n{broken')


def test_max_series_l2():
    doc = parse(HIST)
    with pytest.raises(t.InputError, match="max-series"):
        t.check_contract(doc, 1, None, None)


def test_empty_series_list_l1():
    with pytest.raises(t.InputError):
        parse({"title": "x", "series": []})


def test_point_without_value_l4():
    with pytest.raises(t.InputError, match="value"):
        parse({"name": "A", "points": [{"run": "w1"}]})


@pytest.mark.parametrize("bad", ["0.5", "NaN", True, None, [1]])
def test_non_numeric_values_l4(bad):
    with pytest.raises(t.InputError):
        parse({"name": "A", "points": [{"run": "w1", "value": bad}]})


def test_infinite_value_l4():
    with pytest.raises(t.InputError):
        parse('{"name": "A", "points": [{"run": "w1", "value": Infinity}]}')


def test_duplicate_run_within_series_l3():
    with pytest.raises(t.InputError, match="duplicate run"):
        parse({"name": "A", "points": [{"run": "w1", "value": 1},
                                       {"run": "w1", "value": 2}]})


def test_blank_name_l2():
    with pytest.raises(t.InputError, match="name"):
        parse({"name": "  ", "points": [{"value": 1}]})


def test_bad_better_is():
    with pytest.raises(t.InputError, match="better_is"):
        parse({"title": "x", "better_is": 0, "series": HIST["series"]})


def test_better_is_minus_one_kept():
    doc = parse({"title": "x", "better_is": -1, "series": HIST["series"]})
    assert doc["better_is"] == -1


def test_ymin_not_below_ymax_l6():
    doc = parse(HIST)
    with pytest.raises(t.InputError, match="ymin"):
        t.check_contract(doc, 8, 0.9, 0.1)


def test_record_missing_fields():
    recs = [{"run": "w1", "model": "A", "score": 0.5},
            {"run": "w1", "model": "A"}]
    with pytest.raises(t.InputError, match="value field"):
        parse(recs)


# ---------- geometry ----------

def test_run_order_first_appearance_union():
    doc = parse(HIST)
    assert t.run_order(doc) == ["w1", "w2", "w3"]


def test_nice_ticks_cover_and_125():
    ticks, lo, hi = t.nice_ticks(0.51, 0.72)
    assert lo <= 0.51 and hi >= 0.72
    for s in {round(ticks[i + 1] - ticks[i], 9) for i in range(len(ticks) - 1)}:
        mant = s / (10 ** math.floor(math.log10(s)))
        assert any(abs(mant - m) < 1e-6 for m in (1, 2, 5)), s


def test_fmt_rounding():
    assert t._fmt(3.0) == "3"
    assert t._fmt(0.625) == "0.625"
    assert t._fmt(2e6) == "2e+06"


# ---------- a11y + render ----------

def test_render_wellformed_and_a11y_wiring():
    svg = render(parse(HIST))
    root = ET.fromstring(svg)
    assert root.get("role") == "img"
    assert root.get("aria-labelledby") == "tl"
    assert root.get("aria-describedby") == "ds"
    assert root.find(NS + "title") is not None
    desc = root.find(NS + "desc").text
    assert "A: 2 runs, first 0.5, last 0.6" in desc
    assert "min" in desc and "max" in desc


def test_render_series_groups_have_titles_and_polylines():
    svg = render(parse(HIST))
    root = ET.fromstring(svg)
    groups = [g for g in root.iter(NS + "g") if g.get("class") == "series"]
    assert len(groups) == 2
    for g in groups:
        assert g.find(NS + "title") is not None
        assert g.find(NS + "polyline") is not None


def test_trend_not_colour_only():
    svg = render(parse(HIST))
    assert "stroke-dasharray" in svg          # 2nd series dashed
    assert 'font-weight="bold"' in svg         # direct end labels


def test_series_styles_deterministic_cycle():
    a = t.series_style(0)
    assert a["color"] == "#0072B2" and a["dash"] == ""
    b = t.series_style(1)
    assert b["dash"] and b["marker"] is None
    c = t.series_style(4)
    assert c["marker"] in ("circle", "square", "diamond", "triangle")


def test_render_deterministic_two_calls():
    doc = parse(HIST)
    assert render(doc) == render(doc)


def test_single_point_series_no_polyline():
    doc = parse({"name": "solo", "points": [{"run": "x", "value": 3}]})
    svg = render(doc)
    root = ET.fromstring(svg)
    g = [g for g in root.iter(NS + "g") if g.get("class") == "series"][0]
    assert g.find(NS + "polyline") is None


def test_census_decode_absent_or_garbage():
    with pytest.raises(t.InputError, match="no embedded census"):
        t._census_decode("<svg></svg>")
    with pytest.raises(t.InputError, match="no embedded census"):
        t._census_decode("<!-- census:v1:!!! -->")   # regex-garbage = absent
    blob = base64.b64encode(b"not json").decode()
    with pytest.raises(t.InputError, match="unreadable"):
        t._census_decode("<!-- census:v1:%s -->" % blob)


def test_baseline_line_and_axes_render():
    doc = parse(HIST)
    svg = t.render_svg(doc, t.run_order(doc), baseline=0.45)
    assert "baseline 0.45" in svg
    assert ">week<" in svg and ">accuracy<" in svg


def test_xml_escaping_in_names():
    doc = parse({"name": "a<b>&\"c", "points": [{"run": "r&1", "value": 1}]})
    svg = render(doc)
    ET.fromstring(svg)
    assert "a&lt;b&gt;" in svg


# ---------- census ----------

def test_census_roundtrip_exact_values():
    doc = parse(HIST)
    svg = render(doc)
    payload = t._census_decode(svg)
    assert payload["schema"] == t.CENSUS_SCHEMA
    a = payload["series"][0]
    assert a["runs"] == ["w1", "w2"] and a["values"] == [0.5, 0.6]


# ---------- verify_chart ----------

def _doc_and_svg():
    doc = parse(HIST)
    return doc, render(doc)


def test_verify_chart_clean():
    doc, svg = _doc_and_svg()
    assert t.verify_chart(svg, doc) == []


def test_verify_chart_value_drift():
    doc, svg = _doc_and_svg()
    doc["series"][0]["points"][1] = ("w2", 0.99)
    probs = t.verify_chart(svg, doc)
    assert any("w2" in p and "0.6" in p and "0.99" in p for p in probs)

def test_verify_chart_a11y_strip_detected():
    doc, svg = _doc_and_svg()
    stripped = svg.replace('role="img"', 'role="presentation"')
    stripped = __import__("re").sub(r'<desc id="ds">.*?</desc>', "", stripped, flags=__import__("re").S)
    probs = t.verify_chart(stripped, doc)
    assert any("role=img" in p for p in probs)
    assert any("desc" in p for p in probs)


def test_verify_chart_census_extra_run_detected():
    doc, svg = _doc_and_svg()
    doc["series"][1]["points"] = [("w3", 0.55)]  # census still lists w1
    probs = t.verify_chart(svg, doc)
    assert any("w1" in p and "not in current input" in p for p in probs)


def test_verify_chart_malformed_svg():
    doc, _ = _doc_and_svg()
    probs = t.verify_chart("<svg><unclosed>", doc)
    assert any("not well-formed" in p for p in probs)


# ---------- gates ----------

def test_gate_min_last():
    doc = parse(HIST)
    assert t.gates(doc, 0.5, None) == []
    probs = t.gates(doc, 0.9, None)
    assert len(probs) == 2 and "min-last" in probs[0]


def test_gate_max_drop_direction():
    doc = parse(HIST)  # A: 0.5 -> 0.6 rise, better_is=1: not a drop
    assert t.gates(doc, None, 0.05) == []
    docb = parse({"name": "A", "points": [{"run": "w1", "value": 0.8},
                                          {"run": "w2", "value": 0.6}]})
    assert len(t.gates(docb, None, 0.1)) == 1
    assert t.gates(docb, None, 0.3) == []


def test_gate_max_drop_lower_is_better():
    doc = parse({"title": "latency", "better_is": -1, "series": [
        {"name": "A", "points": [{"run": "w1", "value": 100},
                                 {"run": "w2", "value": 140}]}]})
    probs = t.gates(doc, None, 30)
    assert len(probs) == 1 and "drop 40" in probs[0]
    assert t.gates(doc, None, 50) == []


# ---------- CLI (run) ----------

def _history_file(tmp_path):
    f = tmp_path / "hist.json"
    f.write_text(json.dumps(HIST))
    return str(f)


def test_cli_render_stdout(capsys, tmp_path):
    rc = t.run([_history_file(tmp_path)])
    out = capsys.readouterr().out
    assert rc == 0 and out.startswith("<?xml")


def test_cli_out_writes_file(capsys, tmp_path):
    svgp = str(tmp_path / "chart.svg")
    rc = t.run([_history_file(tmp_path), "--out", svgp])
    assert rc == 0
    assert Path(svgp).read_text().startswith("<?xml")


def test_cli_chart_check_clean_then_tampered(capsys, tmp_path):
    src = str(tmp_path / "chart.json")          # must be sibling of chart.svg
    Path(src).write_text(json.dumps(HIST))
    svgp = str(tmp_path / "chart.svg")
    assert t.run([src, "--out", svgp]) == 0
    capsys.readouterr()
    assert t.run([svgp, "--check"]) == 0
    assert "census matches 2 series / 3 runs" in capsys.readouterr().out
    # tamper the HISTORY underneath the published chart
    h = json.loads(Path(src).read_text())
    h["series"][0]["points"][1]["value"] = 0.99
    Path(src).write_text(json.dumps(h))
    assert t.run([svgp, "--check"]) == 2
    err = capsys.readouterr().err
    assert "chart 0.6 != input 0.99" in err
def test_cli_chart_check_json_envelope(capsys, tmp_path):
    src = str(tmp_path / "chart.json")
    Path(src).write_text(json.dumps(HIST))
    svgp = str(tmp_path / "chart.svg")
    t.run([src, "--out", svgp])
    capsys.readouterr()
    assert t.run([svgp, "--check", "--json"]) == 0
    env = json.loads(capsys.readouterr().out)
    assert env["check_ok"] is True and env["schema"] == t.SCHEMA


def test_cli_check_on_raw_history_rejected(capsys, tmp_path):
    assert t.run([_history_file(tmp_path), "--check"]) == 2
    assert "not raw history" in capsys.readouterr().err


def test_cli_chart_missing_sibling_json(capsys, tmp_path):
    p2 = tmp_path / "lone.svg"
    p2.write_text("<svg/>")
    assert t.run([str(p2), "--check"]) == 2
    assert "lone.json" in capsys.readouterr().err


def test_cli_gate_min_last_rc1(capsys, tmp_path):
    rc = t.run([_history_file(tmp_path), "--min-last", "0.9"])
    assert rc == 1
    assert "min-last" in capsys.readouterr().err


def test_cli_records_mode_forced(capsys, tmp_path):
    recs = tmp_path / "rec.json"
    recs.write_text(json.dumps([{"run": "1", "model": "A", "score": 1},
                                {"run": "2", "model": "A", "score": 2}]))
    assert t.run([str(recs), "--records", "--json"]) == 0
    env = json.loads(capsys.readouterr().out)
    assert env["series"][0]["name"] == "A"


def test_cli_json_markdown_exclusive(capsys):
    assert t.run(["x.json", "--json", "--markdown"]) == 2
    assert "exclusive" in capsys.readouterr().err


def test_cli_missing_file(capsys):
    assert t.run(["/nonexistent/dir/hist.json"]) == 2
    assert "no such file" in capsys.readouterr().err


def test_cli_out_protected(capsys, tmp_path):
    assert t.run([_history_file(tmp_path), "--out",
                  "/home/jonathon/ZWork/chart.svg"]) == 2
    assert "protected" in capsys.readouterr().err


def test_cli_input_protected(capsys):
    assert t.run(["/home/jonathon/ZWork/hist.json"]) == 2
    assert "protected" in capsys.readouterr().err


def test_cli_size_bounds(capsys, tmp_path):
    assert t.run([_history_file(tmp_path), "--width", "100"]) == 2
    assert "--width >= 240" in capsys.readouterr().err


def test_cli_no_input_no_demo(capsys):
    assert t.run([]) == 2
    assert "input" in capsys.readouterr().err


def test_cli_stdin(capsys, monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(HIST)))
    rc = t.run(["-"])
    assert rc == 0 and capsys.readouterr().out.startswith("<?xml")


def test_cli_markdown_output(capsys, tmp_path):
    assert t.run([_history_file(tmp_path), "--markdown"]) == 0
    md = capsys.readouterr().out
    assert "| run | A | B |" in md and "| w2 | 0.6 |  |" in md


def test_cli_title_note_overrides(capsys, tmp_path):
    t.run([_history_file(tmp_path), "--title", "Over", "--note", "NB"])
    out = capsys.readouterr().out
    assert '<title id="tl">Over</title>' in out and "NB" in out


def test_cli_demo_and_check_roundtrip(capsys, tmp_path):
    d = str(tmp_path / "demo")
    assert t.run(["--demo", d]) == 0
    j = Path(d) / "trend-chart.json"
    s = Path(d) / "trend-chart.svg"
    assert j.is_file() and s.is_file()
    capsys.readouterr()
    assert t.run([str(s), "--check"]) == 0


def test_cli_demo_into_protected(capsys):
    assert t.run(["--demo", "/home/jonathon/ZWork/demo"]) == 2
    assert "protected" in capsys.readouterr().err


def test_cli_version_exits():
    with pytest.raises(SystemExit) as e:
        t.run(["--version"])
    assert e.value.code == 0


def test_cli_records_flag_on_svg_rejected(capsys, tmp_path):
    p = tmp_path / "c.svg"
    p.write_text("<svg/>")
    assert t.run([str(p), "--records"]) == 2
    assert "--records cannot apply" in capsys.readouterr().err


# ---------- subprocess contract ----------

TOOL = Path(__file__).parent / "eval_trend_line_svg_cli.py"


def test_subprocess_demo_check_gate(tmp_path):
    d = tmp_path / "demo"
    r = subprocess.run([sys.executable, str(TOOL), "--demo", str(d)],
                       capture_output=True, text=True)
    assert r.returncode == 0
    svg = str(d / "trend-chart.svg")
    r2 = subprocess.run([sys.executable, str(TOOL), svg, "--check"],
                        capture_output=True, text=True)
    assert r2.returncode == 0 and "census matches" in r2.stdout
    r3 = subprocess.run([sys.executable, str(TOOL), str(d / "trend-chart.json"),
                         "--min-last", "0.99"], capture_output=True, text=True)
    assert r3.returncode == 1 and "gate:" in r3.stderr
