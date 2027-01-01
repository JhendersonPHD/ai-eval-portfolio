import json, subprocess, sys
from pathlib import Path
from tools.case_study_metrics_badge_cli import InputError, load_metrics, render_svg

CLI = Path(__file__).with_name("case_study_metrics_badge_cli.py")
DATA = {"metrics": [{"label": "accuracy", "value": "94%", "color": "#007ec6"},
                    {"label": "latency", "value": 42}]}


def test_load_and_normalize():
    m = load_metrics(DATA)
    assert m[1]["value"] == "42" and m[1]["color"] == "#007ec6"  # default color
    assert load_metrics([{"label": "x", "value": "1"}])[0]["label"] == "x"


def test_validation():
    for bad in (42, [], [{"label": "", "value": "1"}], [{"label": "x"}],
                [{"label": "x", "value": "1", "color": "blue"}], [{"label": "x", "value": True}]):
        try:
            load_metrics(bad); assert False
        except InputError:
            pass


def test_svg_structure():
    svg = render_svg(load_metrics(DATA))
    assert svg.startswith("<svg") and svg.count("<rect") >= 4 and svg.count("<text") == 4
    assert 'role="img"' in svg and "accuracy: 94%" in svg and "<title>" in svg
    assert "94%" in svg and "42" in svg and "#007ec6" in svg and "#555555" in svg


def test_cli_json_and_out(tmp_path):
    f = tmp_path / "metrics.json"; f.write_text(json.dumps(DATA))
    r = subprocess.run([sys.executable, str(CLI), str(f), "--json"], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["n"] == 2
    out = tmp_path / "badges.svg"
    r = subprocess.run([sys.executable, str(CLI), str(f), "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text().startswith("<svg")
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]", capture_output=True, text=True)
    assert r.returncode == 2
