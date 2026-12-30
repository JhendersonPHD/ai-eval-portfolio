"""W916: every collect-count mention on the standalone card must agree.

The card states the count twice (exec Boundary + Footnote); the checker
compared only the first match, so a stale second mention passed.
Distinct from mm4_ci_portfolio base spec and W914 proximity laws.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_recruiter_benchmark_card as chk  # noqa: E402

PAGE = (ROOT / "site" / "recruiter-benchmark-card.html").read_text(encoding="utf-8")
REF = (ROOT / "site" / "index.html").read_text(encoding="utf-8")


def test_real_card_clean():
    assert chk.check_page(PAGE, REF) == []


def test_stale_footnote_count_flagged():
    # Mutate only the Footnote occurrence (second match), not Boundary.
    first = PAGE.index("in tests/ +")
    second = PAGE.index("in tests/ +", first + 1)
    start = PAGE.rindex("(", 0, second)
    mutated = PAGE[:start] + "(9,999 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)" + PAGE[second + len("in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)"):]
    issues = chk.check_page(mutated, REF)
    assert any("collect-count mentions disagree" in i for i in issues), issues


def test_stale_date_flagged():
    first = PAGE.index("in tests/ +")
    second = PAGE.index("in tests/ +", first + 1)
    mutated = PAGE[:second] + PAGE[second:].replace("measured 2026-12-30", "measured 2026-12-29", 1)
    issues = chk.check_page(mutated, REF)
    assert any("collect-count mentions disagree" in i for i in issues), issues


def test_cli_rc_zero():
    assert chk.main(["--root", str(ROOT)]) == 0
