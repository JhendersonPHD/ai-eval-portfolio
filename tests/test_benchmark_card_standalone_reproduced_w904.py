"""W904: the standalone recruiter-benchmark-card pins "14 reproduced"
too — W901 added it to the four audit-90s pages, the standalone
checker still only required "SUMMARY: 5 not-reproducible"."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_recruiter_benchmark_card import check_page  # noqa: E402


def _texts():
    return ((ROOT / "site/recruiter-benchmark-card.html").read_text(encoding="utf-8"),
            (ROOT / "site/index.html").read_text(encoding="utf-8"))


def test_standalone_real_files_aligned():
    text, ref = _texts()
    assert check_page(text, ref) == []


def test_missing_14_reproduced_flagged():
    text, ref = _texts()
    assert "14 reproduced" in text
    issues = check_page(text.replace("14 reproduced", "13 reproduced"), ref)
    assert any("14 reproduced" in i for i in issues), issues
