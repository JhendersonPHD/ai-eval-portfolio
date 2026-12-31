"""Wave 336 — filter-chip active-state ARIA labels + empty-results copy."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site/app.js").read_text(encoding="utf-8")


def test_chip_aria_label_names_filter_and_state():
    assert "b.setAttribute('aria-label','Filter: '+(b.getAttribute('data-lens')),(on?'active':'not active'))" not in JS  # guard typo
    assert "'Filter: '+(b.getAttribute('data-lens')||'all')+', '+(on?'active':'not active')" in JS
    assert "b.setAttribute('aria-pressed',on?'true':'false');" in JS


def test_empty_results_copy_names_active_filters():
    assert "No studies match " in JS
    assert "lens: '+activeLens" in JS
    assert "failure mode: '+activeFm" in JS
    assert "category: '+activeCat" in JS
    assert "search: \"'+q+'\"" in JS
    assert "Clear a filter or search term to see all " in JS


def test_empty_copy_only_when_filtered_and_zero():
    assert "if(fcount&&shown===0&&isFiltered){" in JS


def test_js_parses():
    r = subprocess.run(["node", "--check", "site/app.js"], cwd=ROOT,
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
