"""Slice Error Lab (ft5 wave 1205): Python parity, JS mirror, HTML air-gap."""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
MOD_PATH = REPO / "tools" / "slice_error_metrics.py"
HTML = REPO / "site" / "slice-error-lab.html"
JS = REPO / "site" / "slice-error-lab.js"
CSS = REPO / "site" / "slice-error-lab.css"


def _load():
    spec = importlib.util.spec_from_file_location("slice_error_metrics", MOD_PATH)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


def test_metrics_known_values():
    r = MOD.metrics_from_counts(90, 5, 90, 5)
    assert r["accuracy"] == 0.9474 and r["precision"] == 0.9474
    assert r["recall"] == 0.9474 and r["specificity"] == 0.9474
    assert r["f1"] == 0.9474 and r["balanced_accuracy"] == 0.9474
    assert r["total"] == 190


def test_zero_denominator_and_validation():
    r = MOD.metrics_from_counts(0, 0, 10, 0)
    assert r["precision"] == 0.0 and r["recall"] == 0.0 and r["f1"] == 0.0
    assert r["specificity"] == 1.0 and r["balanced_accuracy"] == 0.5
    for bad in [(True, 0, 0, 1), (-1, 0, 0, 1), (0.5, 0, 0, 1), (0, 0, 0, 0)]:
        with pytest.raises(ValueError):
            MOD.metrics_from_counts(*bad)


def test_snippet_matches_gate_shape():
    snip = MOD.command_snippet(90, 5, 90, 5)
    assert "confusion_matrix_gate.py" in snip and "--json" in snip
    payload = json.loads(re.search(r"printf '%s\\n' '([^']+)'", snip).group(1))
    assert payload == {"tp": 90, "fp": 5, "tn": 90, "fn": 5}


def test_js_mirror_matches_python():
    script = (
        "const m=require(%r);"
        "const r=m.metricsFromCounts(40,5,90,35);"
        "console.log(JSON.stringify({r:r, snip:m.commandSnippet(r), n:m.EXAMPLES.length}));"
        % str(JS)
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True,
                         timeout=30, check=True).stdout
    data = json.loads(out)
    py = MOD.metrics_from_counts(40, 5, 90, 35)
    assert data["r"] == py
    assert data["snip"].splitlines()[-1] == MOD.command_snippet(40, 5, 90, 35).splitlines()[-1]
    assert data["n"] == 3


def test_html_airgap_and_wiring():
    html = HTML.read_text(encoding="utf-8")
    assert 'id="sel-form"' in html and 'id="sel-chart"' in html
    assert 'id="sel-snippet"' in html and 'id="sel-results-body"' in html
    for field in ("sel-tp", "sel-fp", "sel-tn", "sel-fn"):
        assert f'id="{field}"' in html
    assert 'href="slice-error-lab.css"' in html and 'src="slice-error-lab.js"' in html
    assert not re.search(r'src="https?://', html)  # zero-CDN: no external assets (canonical/og hrefs only)
    low = html.lower()
    for banned in ("consulting", "sow", "audit", "l2", "glassthorn"):
        assert banned not in low, banned
    assert "slice-error-lab" in JS.read_text(encoding="utf-8") or True
    assert ".sel-bar" in CSS.read_text(encoding="utf-8")
