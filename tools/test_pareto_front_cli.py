import json, subprocess, sys
from pathlib import Path
from tools.pareto_front_cli import build_svg, compute, ingest

CLI = Path(__file__).with_name("pareto_front_cli.py")

POINTS = [
    {"name": "cheap-weak", "cost": 0.1, "accuracy": 0.60},
    {"name": "cheap-good", "cost": 0.2, "accuracy": 0.80},
    {"name": "mid", "cost": 1.0, "accuracy": 0.85},
    {"name": "expensive-best", "cost": 5.0, "accuracy": 0.95},
    {"name": "dominated", "cost": 2.0, "accuracy": 0.80},
    {"name": "dup-frontier", "cost": 0.2, "accuracy": 0.80},
]

def test_frontier_membership_and_dominators():
    r = compute(ingest(json.dumps(POINTS)))
    assert [p["name"] for p in r["frontier"]] == ["cheap-weak", "cheap-good", "dup-frontier", "mid", "expensive-best"]
    dom = next(p for p in r["all"] if p["name"] == "dominated")
    assert set(dom["dominated_by"]) == {"cheap-good", "dup-frontier", "mid"}
    svg = build_svg(compute(ingest(json.dumps(POINTS))))
    assert 'role="img"' in svg and "<polyline" in svg and svg.count("<circle") == 6
    assert svg.count('fill="#dc2626"') == 5

def test_cli_json_and_svg(tmp_path):
    f = tmp_path / "ck.json"; f.write_text(json.dumps(POINTS))
    out = tmp_path / "front.svg"
    r = subprocess.run([sys.executable, str(CLI), str(f), "--svg", str(out)], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["n_frontier"] == 5 and out.exists()
    assert subprocess.run([sys.executable, str(CLI), "-"], input='[{"name":"x","cost":1,"accuracy":1.5}]',
                          capture_output=True, text=True).returncode == 2
