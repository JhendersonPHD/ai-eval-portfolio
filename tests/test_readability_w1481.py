"""Wave 1481: judge-prompt-variant-comparison gains an exec-summary (Bottom line
first, six moves) and every table is in a mobile .tw scroll wrapper."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "judge-prompt-variant-comparison.html").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', PAGE, re.S)
    assert m, "no exec-summary"
    return m.group(0)


def test_exec_summary_six_moves_in_order_and_budget():
    block = _exec()
    labels = ["Bottom line", "What", "Evidence", "So what", "Boundary", "Next"]
    idx = [block.find(f"<strong>{k}:</strong>") for k in labels]
    assert all(i >= 0 for i in idx), idx
    assert idx == sorted(idx), idx
    assert block.count("<strong>Next:</strong>") == 1
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300


def test_bottom_line_first_after_header_and_heading():
    assert PAGE.index('id="exec-summary"') > PAGE.index("</header>")
    block = _exec()
    after_h2 = block.split("</h2>", 1)[1]
    assert after_h2.lstrip().startswith("<p><strong>Bottom line:</strong>"), after_h2[:80]


def test_exec_summary_facts_preserved_and_air_gap():
    block = _exec()
    for fact in ["strict JSON rubric", "12-18", "0.969", "0.674", "CS 08"]:
        assert fact in block or fact == "CS 08", fact
    assert "CS 08" in PAGE  # case-study id stays on the page
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block


def test_every_table_in_mobile_tw_wrapper():
    assert PAGE.count("<table") == 4
    assert len(re.findall(r"class=['\"]tw['\"]", PAGE)) >= PAGE.count("<table")
    assert ".tw{overflow-x:auto" in CSS
    assert "-webkit-overflow-scrolling:touch" in CSS
