"""W891: every core-page table scrolls on mobile; exec leads stay plain-language."""
import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_mobile_tables", ROOT / "scripts/check_mobile_tables.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_all_core_pages_pass():
    for page in mod.PAGES:
        assert mod.issues_for((ROOT / page).read_text(encoding="utf-8"), page) == [], page


def test_checker_cli_exit_zero():
    r = subprocess.run([sys.executable, "scripts/check_mobile_tables.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "tables checked" in r.stdout


def test_bare_table_flagged():
    assert mod.issues_for("<table><tr><td>x</td></tr></table>", "t.html")


def test_unlabelled_region_flagged():
    html = '<div class="tw" tabindex="0" role="region"><table></table></div>'
    assert mod.issues_for(html, "t.html")


def test_missing_exec_flagged():
    assert any("exec" in i for i in mod.issues_for("<p>hi</p>", "t.html"))


def test_exec_lead_and_air_gap_flagged():
    bad = '<h2 id="exec">X</h2><p>GlassThorn 192.168.1.20 jargon only.</p>'
    issues = mod.issues_for(bad, "t.html")
    assert any("plain-language" in i for i in issues)
    assert any("air-gap" in i for i in issues)
