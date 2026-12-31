"""Wave 387 — *-table-wrap region parity: focusable, region, labelled, wraps a table."""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "w387", ROOT / "scripts" / "check_table_wrap_region_w387.py")
W = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(W)

GOOD = '<div class="x-table-wrap" tabindex="0" role="region" aria-label="Data table"><table></table></div>'
BAD_ROLE = '<div class="x-table-wrap" tabindex="0" aria-label="Data table"><table></table></div>'
BAD_FOCUS = '<div class="x-table-wrap" role="region" aria-label="Data table"><table></table></div>'
BAD_LABEL = '<div class="x-table-wrap" tabindex="0" role="region"><table></table></div>'
BAD_WRAP = '<div class="x-table-wrap" tabindex="0" role="region" aria-label="Data table"><p>no table</p></div>'


def test_good_wrap_clean():
    assert W.check_text("good.html", GOOD) == []


def test_missing_role_region_flagged():
    assert any("MISSING_ROLE_REGION" in f for f in W.check_text("a.html", BAD_ROLE))


def test_missing_focus_and_label_flagged():
    assert any("NOT_FOCUSABLE" in f for f in W.check_text("a.html", BAD_FOCUS))
    assert any("MISSING_ARIA_LABEL" in f for f in W.check_text("a.html", BAD_LABEL))


def test_wrap_without_table_flagged():
    assert any("WRAPS_NO_TABLE" in f for f in W.check_text("a.html", BAD_WRAP))


def test_real_site_clean():
    assert W.check_dir(ROOT / "site") == []


def test_cli_exit_codes(tmp_path):
    good = tmp_path / "good.html"
    good.write_text(GOOD)
    assert subprocess.run([sys.executable, str(ROOT / "scripts" / "check_table_wrap_region_w387.py"),
                           "--dir", str(tmp_path)], capture_output=True, text=True).returncode == 0
    bad = tmp_path / "bad.html"
    bad.write_text(BAD_ROLE)
    assert subprocess.run([sys.executable, str(ROOT / "scripts" / "check_table_wrap_region_w387.py"),
                           "--dir", str(tmp_path)], capture_output=True, text=True).returncode == 1
