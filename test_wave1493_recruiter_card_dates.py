"""Wave 1493 et1: recruiter benchmark card — one verified date, Expect lines aligned."""
from __future__ import annotations
import html, re
from pathlib import Path
ROOT = Path(__file__).parent
CARD = (ROOT / "site" / "recruiter-benchmark-card.html").read_text(encoding="utf-8")

def test_single_verified_date_across_card():
    dates = set(re.findall(r"verified (\d{4}-\d{2}-\d{2})", CARD))
    assert len(dates) == 1, dates
    assert dates == {"2026-12-31"}

def test_measured_dates_match_verified_date():
    assert set(re.findall(r"measured (\d{4}-\d{2}-\d{2})", CARD)) == {"2026-12-31"}

def test_expect_lines_present():
    for expect in ("SUMMARY: 5 not-reproducible", "14 reproduced",
                   "498 passed (0 failed, 0 network calls)",
                   "PREFLIGHT AUDIT: findings listed"):
        assert expect in CARD, expect

def test_visible_commands_match_copy_all():
    pre = html.unescape(re.search(r"<pre[^>]*>(.*?)</pre>", CARD, re.S).group(1))
    pre = re.sub(r"</?code>", "", pre).strip()
    copy = html.unescape(re.search(r'data-copy-cmd="([^"]+)"', CARD).group(1)).strip()
    assert pre == copy
    assert pre.splitlines()[0] == "python3 run_all_benchmarks.py --summary"
