"""Wave 382 — collect census prints its sum; strict superset of pinned."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_card_collect_total_w382 import check_page  # noqa: E402

GOOD = ("498 is the pinned offline-check subset verified 2026-12-31; bare "
        "pytest -q collects more (6,481 in tests/ + 5 in matcher-bench/tests, "
        "measured 2026-12-31) = 6,486 total")


def test_good_passes():
    assert check_page(GOOD) == []


def test_wrong_total_rejected():
    assert check_page(GOOD.replace("= 6,486 total", "= 6,485 total"))


def test_missing_total_rejected():
    assert check_page(GOOD.replace(" = 6,486 total", ""))


def test_total_equal_pinned_rejected():
    bad = ("498 is the pinned offline-check subset verified 2026-12-31; "
           "collects more (493 in tests/ + 5 in matcher-bench/tests, "
           "measured 2026-12-31) = 498 total")
    assert check_page(bad)


def test_real_site_passes():
    root = Path(__file__).resolve().parents[1]
    for rel in ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
                "site/eval-reproduction-guide.html", "site/recruiter-benchmark-card.html"]:
        assert check_page((root / rel).read_text()) == [], rel
