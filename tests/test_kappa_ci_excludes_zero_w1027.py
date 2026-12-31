import json, shutil, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "site/kappa-calculator.js"
HTML = ROOT / "site/kappa-calculator.html"


def _eval(matrix, labels=None):
    labels = labels or ["yes", "no"]
    script = (
        "const K=require(%r);"
        "const r=K.evaluateMatrix(%s, %s, {resamples: 200, seed: 42});"
        "console.log(JSON.stringify({ciExcludesZero: r.ciExcludesZero, "
        "low: r.ci.low, high: r.ci.high, kappa: r.kappa}));"
        % (str(JS), json.dumps(matrix), json.dumps(labels)))
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_strong_agreement_ci_above_zero():
    out = _eval([[90, 5], [5, 90]])
    assert out["ciExcludesZero"] == "above-chance" and out["low"] > 0


def test_chance_agreement_ci_includes_zero():
    out = _eval([[25, 25], [25, 25]])
    assert out["ciExcludesZero"] == "includes-zero" and out["low"] <= 0 <= out["high"]


def test_negative_agreement_ci_below_zero():
    out = _eval([[5, 90], [90, 5]])
    assert out["ciExcludesZero"] == "below-chance" and out["high"] < 0


def test_html_renders_ci_zero_reading():
    html = HTML.read_text()
    assert "CI excludes 0 (above chance)" in html
    assert "CI includes 0 (not distinguishable from chance)" in html
    assert "res.ciExcludesZero" in html
    assert "the only significance reading is whether the bootstrap 95% CI excludes 0" in html


def test_node_available():
    assert shutil.which("node")
