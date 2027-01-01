import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from eval_delta_sparkline import (  # noqa: E402
    extract_metrics, main, render_svg,
)

DATA = {"title": "Harness v2 vs v1", "metrics": [
    {"name": "judge accuracy", "before": 0.812, "after": 0.861,
     "higher_is_better": True, "unit": ""},
    {"name": "LCP p75", "before": 3.1, "after": 2.4,
     "higher_is_better": False, "unit": "s"},
    {"name": "INP p75", "before": 0.18, "after": 0.21,
     "higher_is_better": False, "unit": "s"},
    {"name": "cost / 1k calls", "before": 0.0042, "after": 0.0042,
     "higher_is_better": False, "unit": "USD"},
]}


def test_extract_metrics_aliases_and_deltas():
    metrics, error = extract_metrics(DATA)
    assert error is None and len(metrics) == 4
    assert metrics[0]["delta"] == 0.861 - 0.812
    assert metrics[1]["delta"] == 2.4 - 3.1
    alias, error = extract_metrics([{"name": "x", "baseline": 1, "candidate": 2}])
    assert error is None and alias[0]["delta"] == 1.0
    assert alias[0]["higher_is_better"] is True


def test_extract_metrics_errors():
    assert extract_metrics({})[1]
    assert extract_metrics([])[1]
    assert extract_metrics({"metrics": [{"name": "x", "before": 1}]})[1]
    assert extract_metrics({"metrics": [{"before": 1, "after": 2}]})[1]
    assert extract_metrics({"metrics": [{"name": "x", "before": "1", "after": 2}]})[1]


def test_render_svg_accessible_and_colored():
    metrics, _ = extract_metrics(DATA)
    svg = render_svg(metrics, title="Harness v2 vs v1")
    assert svg.startswith("<svg ") and svg.rstrip().endswith("</svg>")
    assert 'role="img"' in svg and "<title>Harness v2 vs v1</title>" in svg
    assert "<desc>" in svg and "judge accuracy" in svg
    assert "#1a7f37" in svg and "#cf222e" in svg  # improvement + regression colors
    assert "+0.049" in svg and "-0.7 s" in svg
    assert 'width="640"' in svg
    assert render_svg(metrics, width=100).startswith('<svg')  # clamped to MIN_WIDTH


def test_render_svg_escapes_names():
    metrics, _ = extract_metrics([{"name": "A & B <test>", "before": 1, "after": 2}])
    svg = render_svg(metrics)
    assert "A &amp; B &lt;test&gt;" in svg and "A & B <test>" not in svg


def _write(tmp_path, payload):
    src = tmp_path / "scores.json"
    src.write_text(json.dumps(payload))
    return src


def test_main_out_and_stdout(tmp_path, capsys):
    src = _write(tmp_path, DATA)
    dest = tmp_path / "nested" / "delta.svg"
    assert main([str(src), "--out", str(dest)]) == 0
    assert dest.read_text().startswith("<svg ")
    assert main([str(src)]) == 0
    assert capsys.readouterr().out.startswith("<svg ")
    assert main([str(tmp_path / "missing.json")]) == 2
    assert main([str(_write(tmp_path, {"metrics": []}))]) == 2
