"""Wave 260 — benchmark-card collect-count stays live-pinned.

The stamped count rotted 5,438 -> 5,440 as two tests landed; all four
cards must agree with each other AND with a live pytest collection.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from check_benchmark_card import check_root, live_counts, PAGES


def test_all_cards_agree_and_match_live_collect():
    results = check_root(REPO, live=live_counts(REPO))
    for page in PAGES:
        assert results[page] == [], f"{page}: {results[page]}"
