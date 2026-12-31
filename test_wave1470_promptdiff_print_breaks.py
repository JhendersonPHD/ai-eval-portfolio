"""Wave 1470: promptdiff lab print — cards never split across pages."""
from __future__ import annotations

from pathlib import Path

REPO = Path(__file__).resolve().parent
CSS = (REPO / "site/benchmark-promptdiff-telemetry-lab.css").read_text(encoding="utf-8")


def _print_block() -> str:
    start = CSS.index("@media print {")
    end = CSS.index("\n}\n", start)
    return CSS[start:end]


def test_cards_avoid_page_breaks_in_print():
    block = _print_block()
    assert ".bpt-card {" in block
    assert "break-inside: avoid;" in block
    assert "page-break-inside: avoid;" in block


def test_headings_keep_with_next_content():
    block = _print_block()
    assert ".bpt-card h3," in block
    assert "break-after: avoid;" in block
    assert "page-break-after: avoid;" in block


def test_print_grid_single_column():
    assert ".bpt-grid-2 {" in _print_block()
    assert "grid-template-columns: 1fr;" in _print_block()


def test_rules_inside_print_block_only():
    # Screen rules must not inherit print break behavior.
    head = CSS[:CSS.index("@media print {")]
    assert ".bpt-card {" not in head or "break-inside" not in head.split(".bpt-card {")[-1][:200]
