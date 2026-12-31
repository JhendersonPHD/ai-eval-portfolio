"""Wave 1544: exec-summary leads are Bottom-line first, <= 200 chars, site-wide."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "scripts" / "check_exec_summary_leads.py"


def test_all_site_leads_pass():
    r = subprocess.run([sys.executable, str(SCRIPT)], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_checker_flags_bad_lead(tmp_path):
    (tmp_path / "bad.html").write_text(
        '<section class="exec-summary"><h2>X</h2><p>Some long lead without the marker.</p></section>')
    r = subprocess.run([sys.executable, str(SCRIPT), "--site-dir", str(tmp_path)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 1 and "Bottom line" in r.stdout


def test_checker_flags_overlong_lead(tmp_path):
    (tmp_path / "long.html").write_text(
        '<section class="exec-summary"><h2>X</h2><p>Bottom line: ' + "x" * 210 + '</p></section>')
    r = subprocess.run([sys.executable, str(SCRIPT), "--site-dir", str(tmp_path)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 1 and "chars > 200" in r.stdout
