"""Wave 324: .tw wrapper keyboard/aria law + live site clean."""
import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_tw_wrappers", ROOT / "scripts" / "check_tw_wrappers.py")
m = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(m)

GOOD = '<div class="tw" tabindex="0" role="region" aria-label="Scrollable data table"><table></table></div>'

def test_good_wrapper_passes():
    assert m.tw_issues(GOOD) == []

def test_missing_attrs_reported():
    issues = m.tw_issues('<div class="tw"><table></table></div>')
    assert issues == ["missing tabindex=0", 'missing role="region"', "missing aria-label"]

def test_wrapper_without_table_fails():
    issues = m.tw_issues('<div class="tw" tabindex="0" role="region" aria-label="x"><p>no table</p></div>')
    assert "no <table>, <pre>, or <svg> inside .tw" in issues

def test_pre_tree_wrapper_passes():
    assert m.tw_issues('<div class="tw" tabindex="0" role="region" aria-label="x"><pre class="tree">x</pre></div>') == []

def test_live_site_all_wrappers_clean():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_tw_wrappers.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "257 .tw wrapper" in r.stdout or ".tw wrapper" in r.stdout
