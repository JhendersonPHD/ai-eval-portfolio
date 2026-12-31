"""W1580: pre-push consulting-scrub + zero-leak gate over site/."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_prepush_scrub_w1580 as chk  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_site_is_clean():
    assert chk.check() == []
    r = subprocess.run([sys.executable, "scripts/check_prepush_scrub_w1580.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_visible_text_strips_data_sow_keys(tmp_path):
    (tmp_path / "page.html").write_text(
        '<button data-sow="multi-router">All studies</button>'
        '<p>Clean eval copy, no client data.</p>')
    assert chk.check(tmp_path) == []


def test_flags_consulting_glassthorn_and_audit_link(tmp_path):
    (tmp_path / "page.html").write_text(
        '<p>Our consulting practice, GlassThorn media, 192.168.1.20</p>'
        '<a href="audit-90s.html">audit</a>')
    issues = chk.check(tmp_path)
    assert len(issues) == 4  # consulting, GlassThorn, RFC1918, audit link
    assert any("consulting" in i for i in issues)
    assert any("GlassThorn" in i for i in issues)
    assert any("192.168.1.20" in i for i in issues)
    assert any("audit-90s.html" in i for i in issues)


def test_audit_file_and_sow_allowlist(tmp_path):
    (tmp_path / "audit-draft.html").write_text("<p>x</p>")
    (tmp_path / "phd-grant-eval-crosswalk.html").write_text(
        "<p>State-grant SOW &amp; deliverable milestones</p>")
    (tmp_path / "other.html").write_text("<p>SOW statement</p>")
    issues = chk.check(tmp_path)
    assert any("audit-draft.html" in i for i in issues)
    assert sum(1 for i in issues if "SOW" in i) == 1  # only other.html

def test_nested_case_study_scanned_and_script_bodies_ignored(tmp_path):
    sub = tmp_path / "case-studies"
    sub.mkdir()
    (sub / "cs.html").write_text(
        "<script>var sowLink=box.querySelector('.sm-sow-link');"
        "var x='consulting';</script><p>Clean visible copy.</p>")
    assert chk.check(tmp_path) == []  # script/JSON-LD bodies not visible copy
    (sub / "cs.html").write_text("<p>Our consulting practice</p>")
    assert any("case-studies/cs.html" in i for i in chk.check(tmp_path))
