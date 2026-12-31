"""Wave 371 — exec-summary clarity + mobile table scroll."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_clarity_tables_w371 import check_dir, check_text, main  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_exec_clarity_tables_w371.py"
GOOD = ('<section class="exec-summary"><p><strong>Bottom line:</strong> 84.17% vs 43.83% pass@1.</p></section>'
        '<div class="tw" tabindex="0"><table><tr><td>x</td></tr></table></div>')


def test_good_exec_page_passes_and_non_exec_ignored():
    assert check_text("x.html", GOOD) == []
    assert check_text("x.html", "<table><tr><td>x</td></tr></table>") == []


def test_bottom_line_must_lead_be_grounded_and_short():
    assert check_text("x.html", '<section class="exec-summary"><p>Other first.</p><p><strong>Bottom line:</strong> 1.</p></section>') == ["x.html:BOTTOM_LINE_NOT_FIRST"]
    assert check_text("x.html", '<section class="exec-summary"><p><strong>Bottom line:</strong> no numbers here at all.</p></section>') == ["x.html:BOTTOM_LINE_NO_NUMBER"]
    long_bl = '<section class="exec-summary"><p><strong>Bottom line:</strong> ' + "word " * 60 + '1.</p></section>'
    assert any("BOTTOM_LINE_TOO_LONG" in f for f in check_text("x.html", long_bl))


def test_bare_table_flagged_nested_table_once():
    assert check_text("x.html", '<section class="exec-summary"><p><strong>Bottom line:</strong> 1.</p></section><table><tr><td><table><tr><td>n</td></tr></table></td></tr></table>') == ["x.html:TABLE_NOT_WRAPPED"]


def test_check_dir_and_cli(tmp_path):
    (tmp_path / "good.html").write_text(GOOD, encoding="utf-8")
    (tmp_path / "bad.html").write_text('<section class="exec-summary"><p><strong>Bottom line:</strong> 1.</p></section><table></table>', encoding="utf-8")
    assert check_dir(tmp_path) == ["bad.html:TABLE_NOT_WRAPPED"]
    assert main(["--dir", str(tmp_path)]) == 1
    assert main(["--dir", str(tmp_path / "missing")]) == 2


def test_real_site_clarity_and_tables():
    site = Path(__file__).resolve().parents[1] / "site"
    assert check_dir(site) == []
    r = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
    assert r.returncode == 0 and "EXEC_CLARITY_TABLES_OK" in r.stdout
