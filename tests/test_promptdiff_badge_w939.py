"""W939: PromptDiff (pf) badge clarity + empty-state copy.

Badge now reads "FLAKY GATE ≥{cap}% — {flagged} of {total} prompts
flagged" (was "FLAKY GATE: ≥50% (4 FLAG)" — no denominator, singular
FLAG); KPI denominator is dynamic, not hardcoded /7; the empty state
names the active filter/search and how to clear it, with the live
record count. Static HTML fallback matches the JS format.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "site" / "benchmark-promptdiff-telemetry-lab.js"
HTML = ROOT / "site" / "benchmark-promptdiff-telemetry-lab.html"
DATA = ROOT / "site" / "benchmark-promptdiff-telemetry-lab-data.js"


def _js():
    return JS.read_text(encoding="utf-8")


def test_badge_has_denominator_and_plural():
    js = _js()
    assert '"FLAKY GATE \\u2265" + cap + "% \\u2014 "' in js
    assert '" of " + pf.flakiness_prompts.length' in js
    assert 'plural(pf.flakiness_prompts.length, "prompt")' in js
    assert '" (4 FLAG)"' not in js and "(4 FLAG)" not in js
    assert "function plural(n, word)" in js


def test_kpi_denominator_dynamic():
    js = _js()
    assert 'flagged + " / " + pf.flakiness_prompts.length + " flagged"' in js
    assert 'flagged + " / 7 flagged"' not in js


def test_empty_state_names_filter_and_search():
    js = _js()
    assert 'why.push(\'filter "\' + state.pfFilter' in js
    assert 'why.push(\'search "\' + state.pfSearch' in js
    assert '". Clear the filter or search to see all " + pf.records.length + " rows."' in js
    assert "No prompt-diff, flakiness, repair, or refusal rows match the filter." not in js


def test_static_html_fallback_matches_js_format():
    html = HTML.read_text(encoding="utf-8")
    assert 'id="pf-status-badge">FLAKY GATE &ge;50% &mdash; 4 of 7 prompts flagged<' in html


def test_data_supports_badge_claim():
    data = DATA.read_text(encoding="utf-8")
    block = re.search(r'"flakiness_prompts": \[(.*?)\n    \]', data, re.S).group(1)
    assert len(re.findall(r'"flakiness": (?:[5-9]\d\.\d|100\.0)', block)) == 4
    assert block.count('"prompt":') == 7


def test_air_gap():
    js = _js()
    assert "GlassThorn" not in js and "192.168" not in js
