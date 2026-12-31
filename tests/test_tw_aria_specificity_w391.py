"""Wave 391 — .tw scrollport aria-label specificity."""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "w391", ROOT / "scripts" / "check_tw_aria_specificity_w391.py")
W = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(W)


def _tw(label, tabindex=True, role=True):
    a = f' tabindex="0"' if tabindex else ""
    r = ' role="region"' if role else ""
    return f'<div class="tw"{a}{r} aria-label="{label}"><table><tr><td>x</td></tr></table></div>'


def test_specific_label_clean():
    assert W.check_page(_tw("Judge calibration gates table, scroll horizontally on small screens")) == []


def test_generic_and_duplicate_flagged():
    issues = W.check_page(_tw("Scrollable table") + _tw("Scrollable table"))
    assert any("generic" in i for i in issues) and any("duplicate" in i for i in issues), issues


def test_missing_tabindex_and_role_flagged():
    issues = W.check_page(_tw("Specific long label for a real table here", tabindex=False, role=False))
    assert any("tabindex" in i for i in issues) and any("role" in i for i in issues), issues


def test_real_site_clean():
    rc = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_tw_aria_specificity_w391.py")],
                        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout
    assert rc.stdout.count("OK  site/") == 5
