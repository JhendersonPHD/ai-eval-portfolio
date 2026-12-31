"""Wave 385 — Expect segments read in <pre> command order."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_card_expect_order_w385 import check_page  # noqa: E402

GOOD = ("<p>Expect: <code>SUMMARY: 5 not-reproducible · 14 reproduced</code> · "
        "<code>498 passed (0 failed, 0 network calls)</code> · "
        "<code>PREFLIGHT AUDIT: findings listed</code>.</p>"
        "<pre>python3 run_all_benchmarks.py --summary | pytest -q &amp;&amp; "
        "pytest -q matcher-bench/tests | python3 ../build/preflight_publish_audit.py --dry-run</pre>")


def test_good_passes():
    assert check_page(GOOD) == []


def test_swapped_expect_rejected():
    bad = GOOD.replace("SUMMARY: 5 not-reproducible · 14 reproduced",
                       "498 passed (0 failed, 0 network calls)").replace(
        "498 passed (0 failed, 0 network calls)</code> · <code>PREFLIGHT",
        "SUMMARY: 5 not-reproducible · 14 reproduced</code> · <code>PREFLIGHT")
    assert check_page(bad)


def test_missing_preflight_command_rejected():
    assert check_page(GOOD.replace("preflight_publish_audit.py", "audit.py"))


def test_real_site_passes():
    root = Path(__file__).resolve().parents[1]
    for rel in ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
                "site/eval-reproduction-guide.html", "site/recruiter-benchmark-card.html"]:
        assert check_page((root / rel).read_text()) == [], rel
