import json
import subprocess
import sys
from pathlib import Path

from tools.score_badge_svg_cli import (
    InputError, contrast_ratio, load_metrics, parse_hex, pick_contrast, render_svg,
)

CLI = Path(__file__).with_name("score_badge_svg_cli.py")
DATA = {"metrics": [
    {"label": "accuracy", "value": 94.2, "unit": "%", "source": "eval/run-2026-12.json"},
    {"label": "faithfulness", "value": 0.87, "unit": "proportion",
     "source": "eval/rag-bench.json", "color": "#808080"},
]}


def test_load_normalizes_and_enforces_contrast():
    m = load_metrics(DATA)
    assert m[0]["display"] == "94.2%" and m[0]["ratio"] >= 4.5
    assert m[1]["display"] == "0.87" and m[1]["ratio"] >= 4.5
    assert pick_contrast("#808080", 7.0)[1] != "#808080"  # mid-grey adjusted to meet AAA


def test_validation():
    bad = [
        [], {"metrics": []}, 42,
        [{"label": "x", "value": 1}],  # no source
        [{"label": "x", "value": 1, "source": "L2 notes"}],  # air-gap
        [{"label": "x", "value": True, "source": "s"}],
        [{"label": "x", "value": 101, "unit": "%", "source": "s"}],
        [{"label": "x", "value": 1.5, "unit": "proportion", "source": "s"}],
        [{"label": "x", "value": 1, "source": "s"}, {"label": "x", "value": 2, "source": "s"}],
        [{"label": "x", "value": 1, "source": "s", "color": "blue"}],
    ]
    for doc in bad:
        try:
            load_metrics(doc)
            raise AssertionError(f"expected InputError for {doc!r}")
        except InputError:
            pass


def test_pick_contrast_and_aaa():
    fg, bg, ratio = pick_contrast("#ffffff", 7.0)
    assert fg == "#000000" and ratio >= 7.0
    assert contrast_ratio(parse_hex("#ffffff", "fg"), parse_hex("#000000", "bg")) == 21.0
    assert load_metrics(DATA, level="aaa")[1]["ratio"] >= 7.0


def test_render_svg_accessible_pills():
    svg = render_svg(load_metrics(DATA))
    assert svg.startswith("<svg") and 'role="img"' in svg
    assert svg.index("<title>") < svg.index("<desc>") < svg.index("<g ")
    assert svg.count("<rect") == 2 and svg.count("<text") == 2
    assert 'rx="14"' in svg and "accuracy: 94.2%" in svg and "faithfulness: 0.87" in svg
    assert "eval/run-2026-12.json" in svg  # source in aria-label
    assert 'width="100%"' not in svg and "viewBox" in svg


def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "summary.json"
    src.write_text(json.dumps(DATA))
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0
    payload = json.loads(r.stdout)
    assert payload["schema"] == "l3-portfolio/score-badge-svg/v1" and payload["n"] == 2
    out = tmp_path / "badges.svg"
    r = subprocess.run([sys.executable, str(CLI), str(src), "--out", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text().startswith("<svg")
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]",
                       capture_output=True, text=True)
    assert r.returncode == 2
