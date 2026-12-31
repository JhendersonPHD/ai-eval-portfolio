import subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_case_study_exec_voice_w1013 as chk

ROOT = Path(__file__).resolve().parents[1]


def _write(tmp_path, html):
    d = tmp_path / "site/case-studies"; d.mkdir(parents=True)
    p = d / "x.html"; p.write_text(html); return p


def test_live_case_studies_clean():
    assert chk.check(ROOT) == []


def test_flags_jargon_first_person_and_audit_link(tmp_path):
    p = _write(tmp_path, '<section class="exec-summary"><p>We leverage '
                         'synergy for stakeholders. <a href="audit-90s.html">x</a></p></section>')
    issues = chk.check_file(p)
    assert any("leverage" in i for i in issues)
    assert any("first-person" in i for i in issues)
    assert any("audit" in i for i in issues)


def test_clean_exec_passes(tmp_path):
    p = _write(tmp_path, '<section class="exec-summary"><p>Measured 19.8 GiB '
                         'down to 970 MiB. <a href="proof-matrix.html">Next</a></p></section>')
    assert chk.check_file(p) == []

def test_walkthroughs_scanned(tmp_path):
    d = tmp_path / "site"; d.mkdir(parents=True)
    (d / "demo-walkthrough.html").write_text(
        '<section class="exec-summary"><p>We leverage synergy. Measured 1.</p></section>')
    issues = chk.check(tmp_path)
    assert any("demo-walkthrough.html" in i for i in issues)


def test_missing_exec_section(tmp_path):
    p = _write(tmp_path, "<html><body>no exec</body></html>")
    assert chk.check_file(p)


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, "scripts/check_case_study_exec_voice_w1013.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and "OK case-study exec voice" in r.stdout
