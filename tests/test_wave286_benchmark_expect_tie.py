"""Wave 286: Expect lines must be non-empty and SUMMARY-tied to the first <pre>."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_benchmark_card import check_page  # noqa: E402

GOOD = """<section id="audit-90s">
<h2>3 Commands</h2>
<pre>python3 run_all_benchmarks.py --summary
pytest -q &amp;&amp; pytest -q matcher-bench/tests
python3 ../build/preflight_publish_audit.py --dry-run</pre>
<p>Expect: <code>SUMMARY: 3 not-reproducible &middot; 14 reproduced</code> &middot; <code>498 passed (0 failed, 0 network calls)</code></p>
<button data-copy-cmd="python3 run_all_benchmarks.py --summary&#10;pytest -q &amp;&amp; pytest -q matcher-bench/tests&#10;python3 ../build/preflight_publish_audit.py --dry-run">all 3 verification commands</button>
<p>Footnote: 498 is the pinned offline-check subset verified 2026-12-30; 5,523 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30</p>
</section><main></main>"""


def test_good_card_clean():
    issues, _ = check_page(GOOD)
    assert issues == [], issues


def test_empty_expect_flagged():
    issues, _ = check_page(GOOD.replace("Expect: <code>SUMMARY: 3 not-reproducible &middot; 14 reproduced</code>", "Expect: </code>"))
    assert any("non-empty Expect" in i for i in issues), issues


def test_summary_missing_flagged():
    issues, _ = check_page(GOOD.replace("SUMMARY: 3 not-reproducible", "RESULT: 3"))
    assert any("SUMMARY Expect" in i for i in issues), issues


def test_real_cards_clean():
    for page in ("site/index.html", "site/proof-matrix.html",
                 "site/recruiter-pack.html", "site/eval-reproduction-guide.html"):
        issues, _ = check_page((ROOT / page).read_text(encoding="utf-8"))
        assert issues == [], (page, issues)
