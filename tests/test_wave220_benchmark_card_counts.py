"""Wave 220 — benchmark-card footnote re-verified live 2026-12-30:
`pytest --collect-only -q tests/` = 5,220; `matcher-bench/tests` = 5;
`run_all_benchmarks.py --summary` = SUMMARY 3 not-reproducible / 14 reproduced.
All four audit-90s cards must carry the same count, date, and Expect line."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.check_benchmark_card import check_root, PAGES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

def test_all_cards_at_live_5220():
    for page in PAGES:
        html = (ROOT / page).read_text(encoding="utf-8")
        assert "5,220 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30" in html, page
        assert "SUMMARY: 3 not-reproducible" in html and "14 reproduced" in html, page
    assert check_root(ROOT) == {p: [] for p in PAGES}
