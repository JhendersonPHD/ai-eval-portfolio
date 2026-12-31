"""Wave 1362: eval-reproduction-guide exec-summary carries the five
labelled moves (w1350 pattern), within budget, air-gapped, single Next."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
H = (ROOT / "site" / "eval-reproduction-guide.html").read_text(encoding="utf-8")

def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', H, re.S)
    assert m, "no exec-summary"
    return m.group(0)

def test_reproduction_guide_exec_summary_five_moves_and_budget():
    block = _exec()
    for label in ["<strong>What:</strong>", "<strong>Evidence:</strong>",
                  "<strong>So what:</strong>", "<strong>Boundary:</strong>",
                  "<strong>Next:</strong>"]:
        assert label in block, label
    assert block.count("<strong>Next:</strong>") == 1
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
    assert "GlassThorn" not in block and "Probate" not in block
    assert "14/14" in block and "498" in block

def test_reproduction_guide_exec_summary_air_gap():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block
