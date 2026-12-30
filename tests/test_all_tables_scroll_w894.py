"""W894: every site table scrolls on mobile; every exec lead is plain-language."""
import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_all_tables_scroll", ROOT / "scripts/check_all_tables_scroll.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_site_wide_clean():
    r = subprocess.run([sys.executable, "scripts/check_all_tables_scroll.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "tables" in r.stdout and "exec sections" in r.stdout


def test_attribute_order_and_class_name_do_not_matter():
    html = """<div class="cw-scroll" tabindex="0" aria-label="X table, scrollable" role="region">
    <table></table></div>"""
    assert mod.issues_for(html, "t.html") == []


def test_single_quoted_region_passes():
    html = """<div class='tw' tabindex="0" role="region" aria-label="Scrollable table">
    <table></table></div>"""
    assert mod.issues_for(html, "t.html") == []


def test_bare_table_flagged():
    assert mod.issues_for("<table><tr><td>x</td></tr></table>", "t.html")


def test_unlabelled_region_flagged():
    html = '<div class="tw" tabindex="0" role="region"><table></table></div>'
    assert mod.issues_for(html, "t.html")


def test_exec_lead_and_air_gap_flagged():
    bad = '<h2 id="exec">X</h2><p>GlassThorn 192.168.1.20 jargon only.</p>'
    issues = mod.issues_for(bad, "t.html")
    assert any("plain-language" in i for i in issues)
    assert any("air-gap" in i for i in issues)
