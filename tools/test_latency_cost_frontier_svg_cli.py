import json, subprocess, sys
from pathlib import Path
from tools.latency_cost_frontier_svg_cli import InputError, frontier, load_models, render_svg

CLI = Path(__file__).with_name("latency_cost_frontier_svg_cli.py")
DATA = [{"model": "cheap-slow", "latency_ms": 900, "cost_per_1k": 0.1},
        {"model": "fast-pricey", "latency_ms": 50, "cost_per_1k": 5.0},
        {"model": "balanced", "latency_ms": 300, "cost_per_1k": 1.0},
        {"model": "dominated", "latency_ms": 400, "cost_per_1k": 2.0}]


def test_frontier_dominance():
    r = frontier(load_models(DATA))
    assert [m["model"] for m in r["frontier"]] == ["fast-pricey", "balanced", "cheap-slow"]
    assert r["dominated"] == ["dominated"]


def test_equal_point_not_strictly_dominated():
    r = frontier(load_models([{"model": "a", "latency_ms": 100, "cost_per_1k": 1.0},
                              {"model": "b", "latency_ms": 100, "cost_per_1k": 1.0}]))
    assert len(r["frontier"]) == 2  # identical points: neither strictly better


def test_validation():
    for bad in (42, [], [{"model": "m", "latency_ms": -1, "cost_per_1k": 1.0}],
                [{"model": "m", "latency_ms": 1}], [{"model": "m", "latency_ms": "fast", "cost_per_1k": 1.0}]):
        try:
            load_models(bad); assert False
        except InputError:
            pass


def test_svg_accessible():
    svg = render_svg(frontier(load_models(DATA)))
    assert 'role="img"' in svg and "Latency (ms)" in svg and "Cost per 1k tokens" in svg
    assert "Pareto frontier: fast-pricey" in svg and svg.count("<circle") == 4
    assert "<polyline" in svg and "<script" not in svg


def test_cli_json_and_out(tmp_path):
    f = tmp_path / "bench.json"; f.write_text(json.dumps({"models": DATA}))
    r = subprocess.run([sys.executable, str(CLI), str(f), "--json"], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["schema"] == "l3-portfolio/latency-cost-frontier/v1"
    out = tmp_path / "frontier.svg"
    r = subprocess.run([sys.executable, str(CLI), str(f), "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and out.read_text().startswith("<svg")
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]", capture_output=True, text=True)
    assert r.returncode == 2
