"""Wave 251 — every card <pre> command block is followed by Expect + dated Footnote."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_benchmark_card as cbc

ROOT = Path(__file__).resolve().parent.parent


def test_all_cards_pre_footnote_adjacency():
    for rel in cbc.PAGES:
        issues, _ = cbc.check_page((ROOT / rel).read_text(encoding="utf-8"))
        assert not [i for i in issues if "after a <pre>" in i], (rel, issues)


def test_missing_expect_and_footnote_detected():
    text = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    drifted = text.replace("Expect:", "Outcome:", 1).replace("Footnote:", "Note:", 1)
    issues, _ = cbc.check_page(drifted)
    assert any("Expect line" in i for i in issues)
    assert any("dated Footnote" in i for i in issues)
