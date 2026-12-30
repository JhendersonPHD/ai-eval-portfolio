"""Wave 282: BLUF-structured exec summary on CS 11 (numbers taken only
from the page's own citation text). CS 05 already carried one."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
LABELS = ("Bottom line:", "What:", "Evidence:", "So what:", "Boundary:", "Next:")


def _exec_section(page: str) -> str:
    text = (SITE / page).read_text(encoding="utf-8", errors="ignore")
    m = re.search(r'<section class="exec-summary".*?</section>', text, re.S)
    assert m, page
    return m.group(0)


def test_cs11_exec_summary_carries_six_bluf_labels():
    section = _exec_section("multi-agent-falsification-gates.html")
    for label in LABELS:
        assert f"<strong>{label}</strong>" in section, label
    assert section.count("<h2") == 1 and 'id="exec"' in section


def test_cs11_exec_summary_numbers_match_page_citation():
    section = _exec_section("multi-agent-falsification-gates.html")
    for number in ["5,522 events", "100% hallucination catch rate",
                   "0% false rejections", "42.14% UNKNOWN band", "10x lower queue wait"]:
        assert number in section, number
    assert "python3 run_all_benchmarks.py --only cs11" in section


def test_cs05_exec_summary_still_intact():
    section = _exec_section("eval-pipeline-production.html")
    for label in LABELS:
        assert f"<strong>{label}</strong>" in section, label
    assert "646 of 646" in section and "100% false-accept" in section
