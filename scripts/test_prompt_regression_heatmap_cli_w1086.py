"""Wave 1086: prompt regression heatmap CLI."""
import csv
import io
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompt_regression_heatmap_cli as hm

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "prompt_regression_heatmap_cli.py"


def _run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_demo_heatmap_rates_and_empty_cell():
    h = hm.build_heatmap(hm.DEMO)
    assert h["clusters"] == ["format", "reasoning"] and h["prompts"] == ["p-v1", "p-v2"]
    assert h["cells"]["format\x00p-v1"] == {"failures": 1, "total": 2, "rate": 0.5}
    assert h["cells"]["format\x00p-v2"]["rate"] == 1.0
    assert h["cells"]["reasoning\x00p-v1"]["total"] == 0 and h["cells"]["reasoning\x00p-v1"]["rate"] is None
    md = hm.render_md(h)
    assert "| `format` | 1/2 (0.50) | 2/2 (1.00) |" in md
    assert "| `reasoning` | - | 0/1 (0.00) |" in md


def test_csv_input_and_formats(tmp_path):
    f = tmp_path / "in.csv"
    f.write_text("prompt_id,cluster,passed\np1,format,yes\np1,format,no\np2,format,0\n", encoding="utf-8")
    assert _run(str(f)).returncode == 0
    assert _run(str(f), "--format", "csv").stdout.splitlines()[1] == "format,1/2,1/1"
    assert json.loads(_run(str(f), "--format", "json").stdout)["total_records"] == 3


def test_input_laws(tmp_path):
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"prompt_id": "p1", "cluster": "c", "passed": "maybe"}\n', encoding="utf-8")
    assert _run(str(bad)).returncode == 2
    assert _run(str(tmp_path / "nope.csv")).returncode == 2
    assert _run("--demo").returncode == 0
