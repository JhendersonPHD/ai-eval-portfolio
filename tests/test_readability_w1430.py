"""Wave 1430: architecture exec-summary gains Bottom line (was 108 words,
five moves); all 3 tables already scroll-wrapped (2 .tw + 1 .ar-scroll),
pinned not re-wrapped."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "architecture.html").read_text(encoding="utf-8")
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


def test_exec_summary_claims_preserved_and_air_gap():
    block = _exec()
    for phrase in ["eight production AI systems", "3-node fleet",
                   "committed, re-runnable artifact", "synthetic traces"]:
        assert phrase in block, phrase
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block


def test_tables_scroll_wrapped_and_css():
    assert PAGE.count("<table") == 3
    assert PAGE.count('<div class="tw" tabindex="0"') == 2
    assert 'class="ar-scroll ar-trace-scroll" tabindex="0"' in PAGE
    assert ".tw{overflow-x:auto" in CSS
    assert ".ar-scroll,.ar-chart-wrap{overflow-x:auto}" in CSS
    assert "main table:not(.tw table):not(.oc-wrap table):not(.ar-scroll table)" in CSS
