import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_all_tables_scroll import issues_for  # noqa: E402
from check_exec_lead_sentence_w416 import LONG_LEAD, PAGE, main  # noqa: E402


def test_real_page_passes_all_exec_laws():
    root = Path(__file__).resolve().parents[1]
    text = (root / "site" / PAGE).read_text(encoding="utf-8")
    assert issues_for(text, PAGE) == []


def test_synthetic_long_lead_trips():
    issues = issues_for(LONG_LEAD, "synthetic")
    assert any("first sentence 31 words > 30" in s for s in issues)


def test_checker_main_ok():
    assert main([]) == 0
