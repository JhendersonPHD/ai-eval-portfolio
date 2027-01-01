import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "benchmark_card_lab.py"
JS = REPO / "site" / "benchmark-card-lab.js"
HTML = REPO / "site" / "benchmark-card-lab.html"


def _load():
    spec = importlib.util.spec_from_file_location("bcl_delta", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_delta_ci_significant_and_clamped():
    mod = _load()
    r = mod.delta_ci(42, 50, 30, 50)
    assert r["difference"] == pytest.approx(0.24)
    assert r["lower"] > 0 and r["significant"] is True
    assert -1.0 <= r["lower"] <= r["upper"] <= 1.0
    same = mod.delta_ci(30, 50, 30, 50)
    assert same["difference"] == 0.0 and same["significant"] is False
    with pytest.raises(ValueError):
        mod.delta_ci(51, 50, 30, 50)


def test_delta_snippet():
    mod = _load()
    snippet = mod.command_snippet("delta", correct1=42, total1=50,
                                  correct2=30, total2=50)
    assert "delta-input.json" in snippet and "--delta" in snippet


def test_html_has_delta_inputs():
    text = HTML.read_text()
    for needle in ('value="delta"', 'id="bcl-delta-fields"',
                   'id="bcl-correct1"', 'id="bcl-total1"',
                   'id="bcl-correct2"', 'id="bcl-total2"'):
        assert needle in text


def test_js_parity_with_python():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    mod = _load()
    expected = mod.delta_ci(42, 50, 30, 50)
    script = (
        "const m=require(%r); const r=m.deltaCi(42,50,30,50);"
        "console.log(JSON.stringify(r));"
    ) % str(JS)
    out = subprocess.run([node, "-e", script], capture_output=True,
                         text=True, check=True, timeout=30)
    got = json.loads(out.stdout)
    assert got["difference"] == pytest.approx(expected["difference"])
    assert got["lower"] == pytest.approx(expected["lower"], abs=1e-12)
    assert got["upper"] == pytest.approx(expected["upper"], abs=1e-12)
    assert got["significant"] == expected["significant"]
    assert "delta" in JS.read_text()
