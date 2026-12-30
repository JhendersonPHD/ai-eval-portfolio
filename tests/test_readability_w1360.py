"""Wave 1360: proof-matrix exec-summary carries the same five labelled
moves as index (w1350), within budget, air-gapped."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PM = (ROOT / "site" / "proof-matrix.html").read_text(encoding="utf-8")

def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', PM, re.S)
    assert m, "no proof-matrix exec-summary"
    return m.group(0)

def test_proof_matrix_exec_summary_five_moves_and_budget():
    block = _exec()
    for label in ["<strong>What:</strong>", "<strong>Evidence:</strong>",
                  "<strong>So what:</strong>", "<strong>Boundary:</strong>",
                  "<strong>Next:</strong>"]:
        assert label in block, label
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
    assert "GlassThorn" not in block and "Probate" not in block
    assert "498" in block and "14/14" in block

def test_proof_matrix_exec_summary_air_gap():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block
