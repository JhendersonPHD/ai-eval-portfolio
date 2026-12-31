"""Wave 1499: standalone card checker — single page-wide date, proximity independent of Copy-All."""
import sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_recruiter_benchmark_card import check_page  # noqa: E402

CARD = (ROOT / "site" / "recruiter-benchmark-card.html").read_text(encoding="utf-8")
REF = (ROOT / "site" / "index.html").read_text(encoding="utf-8")


def test_real_card_passes():
    assert check_page(CARD, REF) == []


def test_second_stale_verified_date_flagged():
    mutated = CARD.replace("verified 2026-12-31", "verified 2026-12-31", 1)
    mutated = mutated.replace("measured 2026-12-31", "measured 2026-12-30", 1)
    assert any("dates disagree" in i for i in check_page(mutated, REF))


def test_proximity_runs_when_copy_all_missing():
    mutated = CARD.replace('id="recruiter-card-copy-all"', 'id="recruiter-card-copy-all-x"')
    issues = check_page(mutated, REF)
    assert any("Copy-All button" in i for i in issues)
    assert not any("within 1200 chars" in i for i in issues), issues  # Expect still near <pre>


def test_expect_moved_to_footer_flagged():
    # Move the Expect paragraph far past 1200 chars after </pre>.
    import re
    m = re.search(r"<p>Expect:.*?</p>", CARD, re.S)
    assert m
    mutated = CARD[:m.start()] + CARD[m.end():] + "\n" + m.group(0)
    assert any("within 1200 chars" in i for i in check_page(mutated, REF))
