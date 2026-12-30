"""Wave 1370: citation-entailment-pareto exec-summary carries the five
labelled moves, within the 300-word budget, air-gapped. Page has no
<table>, so no scroll wrapper is required (verified: 0 tables)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "citation-entailment-pareto.html").read_text(encoding="utf-8")

def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', PAGE, re.S)
    assert m, "no exec-summary"
    return m.group(0)

def test_exec_summary_five_moves_and_budget():
    block = _exec()
    for label in ["<strong>What:</strong>", "<strong>Evidence:</strong>",
                  "<strong>So what:</strong>", "<strong>Boundary:</strong>",
                  "<strong>Next:</strong>"]:
        assert label in block, label
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
    assert "0.3333" in block and "{d1, d5, d6, d7, d8}" in block

def test_exec_summary_air_gap_and_no_tables():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block
    assert "<table" not in PAGE
