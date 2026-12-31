"""W917: case-study exec Evidence must carry a number.

E1 capped exec FK grade; nothing required the Evidence paragraph to
contain a measured value. Distinct from et1_career_prep_sourcing base.
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "check_case_study_readability",
    ROOT / "scripts" / "check_case_study_readability.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)


def _page(evidence):
    return (
        '<section class="exec-summary" aria-labelledby="exec">'
        '<h2 id="exec">In 15 seconds</h2>'
        f"<p><strong>Evidence:</strong> {evidence}</p>"
        "</section>")


def test_real_case_studies_all_have_numbered_evidence():
    for page in sorted((ROOT / "site" / "case-studies").glob("*.html")):
        assert chk.exec_evidence_has_number(
            page.read_text(encoding="utf-8")) is True, page.name


def test_numberless_evidence_flagged():
    assert chk.exec_evidence_has_number(
        _page("The pool fails over instead of locking up.")) is False


def test_numbered_evidence_ok():
    assert chk.exec_evidence_has_number(
        _page("The pool sustains 1,234.9 tokens/s.")) is True


def test_no_exec_block_is_none():
    assert chk.exec_evidence_has_number("<p>plain page</p>") is None


def test_audit_reports_e2(tmp_path):
    (tmp_path / "case-studies").mkdir()
    (tmp_path / "case-studies" / "x.html").write_text(
        _page("The pool fails over instead of locking up.") + "<p>" + "word " * 250 + "</p>",
        encoding="utf-8")
    report = chk.audit(tmp_path, "case-studies/*.html", 200, 40, 15)
    assert any(f["law"] == "E2" for f in report["findings"]), report["findings"]
