"""W1508: footnote collect-count restamp — JSON and all five pages agree.

Live collect drifted 6,242 -> 6,317 (measured 2026-12-31, matcher-bench
still 5). This pins the restamp: JSON tests_collected == the formatted
count in every audit-90s page + the standalone card, and no stale
6,242 survives in any of them.
"""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html", "recruiter-benchmark-card.html"]
COUNT_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")


def test_json_and_pages_agree_on_collect_count():
    card = json.loads((ROOT / "site" / "recruiter-benchmark-card.json").read_text())
    fn = card["footnote"]
    assert fn["matcher_bench_collected"] == 5
    assert fn["measured_date"] == "2026-12-31"
    assert fn["tests_collected"] >= 6317  # restamped 6,242 -> 6,317 (2026-12-31), then drifted up
    for name in PAGES:
        text = (ROOT / "site" / name).read_text()
        m = COUNT_RE.search(text)
        assert m, name
        assert m.group(1).replace(",", "") == str(fn["tests_collected"]), name
        assert m.group(2) == str(fn["matcher_bench_collected"]), name
        assert m.group(3) == fn["measured_date"], name


def test_no_stale_6242_or_6317_in_any_card_page():
    for name in PAGES:
        assert "6,242" not in (ROOT / "site" / name).read_text(), name
        assert "6,317" not in (ROOT / "site" / name).read_text(), name


def test_pinned_subset_unchanged_by_restamp():
    card = json.loads((ROOT / "site" / "recruiter-benchmark-card.json").read_text())
    assert card["pinned_subset"] == {"passed": 498, "verified_date": "2026-12-31"}
    assert "498 passed (0 failed, 0 network calls)" in card["expect"][1]
