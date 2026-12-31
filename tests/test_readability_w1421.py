"""Wave 1421: pass-at-k-confidence-bands exec-summary gains a Bottom
line move (was 297/300 words, five moves), deduplicated to <=300 with
all pinned k* numbers preserved. Page has 0 tables, so mobile table
scroll is pinned via the global style.css rule; no .tw added/removed."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "pass-at-k-confidence-bands.html").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', PAGE, re.S)
    assert m, "no exec-summary"
    return m.group(0)


def test_exec_summary_six_moves_and_budget():
    block = _exec()
    for label in ["<strong>Bottom line:</strong>", "<strong>What:</strong>",
                  "<strong>Evidence:</strong>", "<strong>So what:</strong>",
                  "<strong>Boundary:</strong>", "<strong>Next:</strong>"]:
        assert label in block, label
    assert block.count("<strong>Next:</strong>") == 1
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
    for num in ["58.3333", "[48.0032, 68.6634]", "se=5.2705", "k*=4",
                "98.9941", "[97.7629, 100.0]", "se=0.6281", "84.6285",
                "95.91", "99.7096", "99.9534", "1.0-point threshold",
                "alpha4", "beta6", "gamma10", "delta14", "eps16", "zeta20",
                "70 total trials", "95%"]:
        assert num in block, num


def test_exec_summary_air_gap_and_no_tables():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block
    assert PAGE.count("<table") == 0
    assert PAGE.count('class="tw"') == 0


def test_mobile_table_scroll_global_rule():
    assert "main table:not(.tw table)" in CSS
    assert "display:block;overflow-x:auto" in CSS
    assert "thead th{position:sticky" in CSS
