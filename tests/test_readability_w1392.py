"""Wave 1392: jepa-world-model-latent-prediction-eval exec-summary carries
the five labelled moves (BLUF + What/Evidence/So what/Boundary/Next),
within the 300-word budget, air-gapped. Page has no <table>, so mobile
table scroll is the global style.css rule (bare tables -> display:block,
overflow-x:auto, sticky thead) — pinned here, as in w1389."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "jepa-world-model-latent-prediction-eval.html").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', PAGE, re.S)
    assert m, "no exec-summary"
    return m.group(0)


def test_exec_summary_five_moves_and_budget():
    block = _exec()
    for label in ["<strong>Bottom line:</strong>", "<strong>What:</strong>",
                  "<strong>Evidence:</strong>", "<strong>So what:</strong>",
                  "<strong>Boundary:</strong>", "<strong>Next:</strong>"]:
        assert label in block, label
    assert block.count("<strong>Next:</strong>") == 1
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
    assert "1.0917" in block and "55.83%" in block and "n=360" in block


def test_exec_summary_air_gap_and_no_tables():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block
    assert "<table" not in PAGE


def test_mobile_table_scroll_global_rule():
    assert "main table:not(.tw table)" in CSS
    assert "display:block;overflow-x:auto" in CSS
    assert "thead th{position:sticky" in CSS
