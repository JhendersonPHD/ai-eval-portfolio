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

def test_checker_flags_no_evidence(tmp_path):
    (tmp_path / "noev.html").write_text(
        '<section class="exec-summary"><h2>X</h2><p>Bottom line: prose only, no numbers or links here.</p></section>')
    r = subprocess.run([sys.executable, str(SCRIPT), "--site-dir", str(tmp_path)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 1 and "no evidence" in r.stdout


def test_checker_flags_placeholder(tmp_path):
    (tmp_path / "ph.html").write_text(
        '<section class="exec-summary"><h2>X</h2><p>Bottom line: 42 tests pass. TODO: fill in.</p></section>')
    r = subprocess.run([sys.executable, str(SCRIPT), "--site-dir", str(tmp_path)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 1 and "TODO" in r.stdout


def test_checker_flags_unknown_heading(tmp_path):
    (tmp_path / "h.html").write_text(
        '<section class="exec-summary"><h2>Summary</h2><p>Bottom line: 42 tests pass.</p></section>')
    r = subprocess.run([sys.executable, str(SCRIPT), "--site-dir", str(tmp_path)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 1 and "heading" in r.stdout
