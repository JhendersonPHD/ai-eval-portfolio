"""Wave 997: recruiter benchmark card — counts, commands, footnote aligned.

Live-verified 2026-12-31, RESTAMPED W592: the footnote is scoped to
`pytest --collect-only tests` (6,819 + 5 = 6,824) — the same target set the
W562/W437 gates measure. The original 997 stamp of 24,507 was the bare
ROOTDIR collect mislabelled "in tests/"; footnotes claimed 6,781 before it.
run_all_benchmarks --summary = "SUMMARY: 5 not-reproducible · 14 reproduced".
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAGES = [
    "site/index.html",
    "site/proof-matrix.html",
    "site/recruiter-pack.html",
    "site/eval-reproduction-guide.html",
    "site/recruiter-benchmark-card.html",
]
COMMANDS = [
    "python3 run_all_benchmarks.py --summary",
    "pytest -q && pytest -q matcher-bench/tests",
    "python3 ../build/preflight_publish_audit.py --dry-run",
]


def test_footnote_counts_aligned_on_all_pages():
    for page in PAGES:
        text = (ROOT / page).read_text(encoding="utf-8")
        assert "6,819 in tests/ + 5 in matcher-bench/tests" in text, page
        assert "= 6,824 total" in text, page
        assert "6,781" not in text and "6,786" not in text, page


def test_commands_and_expect_line_on_all_pages():
    for page in PAGES:
        text = (ROOT / page).read_text(encoding="utf-8").replace("&amp;", "&")
        for cmd in COMMANDS:
            assert cmd in text, f"{page}: missing {cmd!r}"
        assert "SUMMARY: 5 not-reproducible" in text, page
        assert "498 passed" in text, page
