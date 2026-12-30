"""W930: citation-budget overflow warning clarity (JS-only).

Sliders updated KPIs/charts but announced nothing: a lowered ceiling or
raised citation goal gave no live-region summary. Pure helpers now
word the overflow (N of M over cap, with raise/lower guidance) and the
citation gap (target needs N, covered C, gap +G), wired to bb-status /
ec-status on slider input. Distinct from W67 (lab build).
"""
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "site" / "asset-budget-citation-lab.js").read_text(encoding="utf-8")
HTML = (ROOT / "site" / "asset-budget-citation-lab.html").read_text(encoding="utf-8")


def test_overflow_warning_copy():
    assert "function budgetOverflowWarning(over, total, ceilingKiB)" in JS
    assert "Budget overflow:" in JS and "of " in JS and "exceed the" in JS
    assert "Raise the cap to clear the warning" in JS
    assert "Budget clear:" in JS


def test_citation_goal_warning_copy():
    assert "function citationGoalWarning(targetPct, currentPct, gapClaims, neededClaims, coveredClaims)" in JS
    assert "Citation goal met:" in JS
    assert "Citation budget:" in JS and "covered claims" in JS and "a gap of +" in JS


def test_warnings_wired_to_sliders_and_live_regions():
    assert 'setStatus("bb-status", budgetOverflowWarning(getOverCeilingAssets().length, DATA.asset_budget_linter.assets, state.bbCeilingKiB))' in JS
    assert 'setStatus("ec-status", citationGoalWarning(state.ecTargetPct, bc.summary.coverage_pct' in JS
    assert 'id="bb-status" role="status" aria-live="polite"' in HTML
    assert 'id="ec-status" role="status" aria-live="polite"' in HTML


def test_js_syntax_valid_and_air_gap():
    assert "GlassThorn" not in JS and "192.168." not in JS
    assert not re.search(r"\b(?:10|172|192)\.\d+\.\d+\.\d+", JS)
    node = shutil.which("node")
    if node:
        r = subprocess.run([node, "--check", str(ROOT / "site" / "asset-budget-citation-lab.js")],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
