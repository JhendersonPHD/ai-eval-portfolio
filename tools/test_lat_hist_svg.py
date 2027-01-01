import json, subprocess, sys
from pathlib import Path
from tools.lat_hist_svg import build_svg, ingest, percentile

CLI = Path(__file__).with_name("lat_hist_svg.py")

def run(text, *extra):
    return subprocess.run([sys.executable, str(CLI), "-", *extra],
                          input=text, capture_output=True, text=True)

def test_percentile_nearest_rank():
    vals = list(range(1, 101))
    assert percentile(vals, 50) == 50 and percentile(vals, 95) == 95 and percentile(vals, 99) == 99

def test_svg_accessible_with_markers_and_bars():
    vals = [float(i) for i in range(1, 101)]
    svg, stats = build_svg(vals, bins=10)
    assert stats == {"p50": 50.0, "p95": 95.0, "p99": 99.0}
    assert 'role="img"' in svg and "<title id=\"lat-title\">" in svg and "<desc id=\"lat-desc\">" in svg
    assert "Latency (ms)" in svg and "Count" in svg
    assert svg.count("<rect") == 10 and all(f">{q} " in svg for q in ("p50", "p95", "p99"))

def test_ingest_aliases_and_validation():
    assert ingest('[{"latency_ms": 12}, {"ms": 3}]') == [12.0, 3.0]
    assert ingest("[5, 6]") == [5.0, 6.0]
    for bad in ('[{"latency_ms": -1}]', '[{"latency_ms": "x"}]', '[{"other": 1}]', "[]"):
        try:
            ingest(bad); assert False, bad
        except ValueError:
            pass

def test_cli_writes_file(tmp_path):
    out = tmp_path / "hist.svg"
    r = run(json.dumps([{"latency_ms": float(i)} for i in range(1, 51)]),
            "--output", str(out), "--bins", "5")
    assert r.returncode == 0 and out.read_text().count("<rect") == 5
    assert run('[{"latency_ms": -1}]').returncode == 2
