"""Wave 1384: all scroll-table wrappers are labelled regions (not just .tw),
and pass-at-k exec-summary carries the five labelled moves within budget."""
import glob, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def test_all_scroll_wrappers_are_labelled_regions():
    total = 0
    for f in glob.glob(str(ROOT / "site" / "**" / "*.html"), recursive=True):
        h = Path(f).read_text(errors="ignore")
        for m in re.finditer(r'<div[^>]*class=["\'][^"\']*(?:scroll|wrap|\btw\b)[^"\']*["\'][^>]*>\s*<table', h):
            total += 1
            assert 'role="region"' in m.group(0), f"{f}: {m.group(0)[:120]}"
            assert "tabindex" in m.group(0) and "aria-label" in m.group(0), f
    assert total >= 100, total

def _exec():
    h = (ROOT / "site" / "pass-at-k-confidence-bands.html").read_text(encoding="utf-8")
    m = re.search(r'<section class="exec-summary".*?</section>', h, re.S)
    assert m, "no pass-at-k exec-summary"
    return m.group(0)

def test_pass_at_k_exec_summary_five_moves_and_budget():
    block = _exec()
    for label in ["<strong>What:</strong>", "<strong>Evidence:</strong>",
                  "<strong>So what:</strong>", "<strong>Boundary:</strong>",
                  "<strong>Next:</strong>"]:
        assert label in block, label
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
    assert "58.3%" in block and "k*=4" in block
    assert "GlassThorn" not in block and "Probate" not in block

def test_pass_at_k_exec_summary_air_gap():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block
