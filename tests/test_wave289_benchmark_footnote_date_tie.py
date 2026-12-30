"""Wave 289 — benchmark-card footnote dates stay tied to the collect date."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_benchmark_card import check_page  # noqa: E402
GOOD = (ROOT / "site" / "index.html").read_text(encoding="utf-8")


def test_real_cards_clean():
    for page in ("site/index.html", "site/proof-matrix.html",
                 "site/recruiter-pack.html", "site/eval-reproduction-guide.html"):
        issues, _ = check_page((ROOT / page).read_text(encoding="utf-8"))
        assert issues == [], (page, issues)


def test_pinned_date_drift_flagged():
    bad = GOOD.replace("pinned offline-check subset verified 2026-12-30",
                       "pinned offline-check subset verified 2026-12-29", 1)
    issues, _ = check_page(bad)
    assert any("pinned-subset verified date" in i for i in issues), issues


def test_measured_date_drift_flagged():
    bad = GOOD.replace("measured 2026-12-30", "measured 2026-12-29", 1)
    issues, _ = check_page(bad)
    assert any("pinned-subset verified date" in i for i in issues), issues
