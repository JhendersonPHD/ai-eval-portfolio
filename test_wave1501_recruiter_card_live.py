"""Wave 1501: standalone card checker --live pins footnote against live collect counts."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_recruiter_benchmark_card import check_page  # noqa: E402

CARD = (ROOT / "site" / "recruiter-benchmark-card.html").read_text(encoding="utf-8")
REF = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
COUNT = re.search(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests", CARD).groups()


def test_live_matching_counts_pass():
    assert check_page(CARD, REF, live=(int(COUNT[0].replace(",", "")), int(COUNT[1]))) == []


def test_live_stale_counts_flagged():
    issues = check_page(CARD, REF, live=(int(COUNT[0].replace(",", "")) + 1, int(COUNT[1])))
    assert any("is stale: live collect is" in i for i in issues)


def test_no_live_skips_count_check():
    assert check_page(CARD, REF) == []
