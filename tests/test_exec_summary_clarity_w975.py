"""Wave 975: exec-summary clarity gate pins."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "exec_summary_clarity_cli.py"
CASE_STUDIES = ROOT / "site" / "case-studies"


def _run(d):
    return subprocess.run([sys.executable, str(CLI), str(d)],
                          capture_output=True, text=True)


def test_all_case_studies_pass():
    r = _run(CASE_STUDIES)
    assert r.returncode == 0, r.stdout
    assert "errors=0" in r.stdout


def test_missing_number_and_long_bottom_line_fail(tmp_path):
    (tmp_path / "bad.html").write_text(
        '<section class="exec-summary"><h2>In 15 seconds</h2>'
        '<p><strong>Bottom line:</strong> Everything worked great and was '
        'much better than before in every way we measured across all runs.</p>'
        '<p><strong>What:</strong> Fixed things.</p>'
        '<p><strong>Evidence:</strong> It was faster.</p>'
        '<p><strong>Boundary:</strong> Lab only.</p>'
        '<p><strong>So what:</strong> It works.</p>'
        '<p><strong>Next:</strong> Ship it.</p></section>')
    r = _run(tmp_path)
    assert r.returncode == 1
    assert "Bottom line" in r.stdout and "Evidence" in r.stdout


def test_wrong_label_order_fails(tmp_path):
    (tmp_path / "bad.html").write_text(
        '<section class="exec-summary"><h2>In 15 seconds</h2>'
        '<p><strong>What:</strong> Fixed things, 3x faster.</p>'
        '<p><strong>Bottom line:</strong> Faster by 3x.</p>'
        '<p><strong>Evidence:</strong> 3x measured.</p>'
        '<p><strong>Boundary:</strong> Lab only.</p>'
        '<p><strong>So what:</strong> It works.</p>'
        '<p><strong>Next:</strong> Ship it.</p></section>')
    r = _run(tmp_path)
    assert r.returncode == 1 and "labels" in r.stdout
