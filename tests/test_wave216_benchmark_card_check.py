"""Wave 216 — scripts/check_benchmark_card.py keeps the 4 recruiter
benchmark cards aligned (footnote counts, copy/pre parity, SUMMARY,
air-gap). Live counts verified 2026-12-30; SUMMARY 5/14 since the runner
disclosed CS 05/CS 06 (W882). W421: check_root also audits the standalone
card, and the W901 law pins the full Expect triplet incl. PREFLIGHT."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.check_benchmark_card import check_page, check_root, PAGES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GOOD = ('<div id="audit-90s"><h2>3 Commands</h2><span>all 3 verification commands</span><pre>python3 run_all_benchmarks.py --summary\n'
        'pytest -q &amp;&amp; pytest -q matcher-bench/tests\n'
        'python3 ../build/preflight_publish_audit.py --dry-run</pre>'
        'data-copy-cmd="python3 run_all_benchmarks.py --summary&#10;pytest -q &amp;&amp; pytest -q matcher-bench/tests&#10;python3 ../build/preflight_publish_audit.py --dry-run"'
        'Expect: <code>SUMMARY: 5 not-reproducible &middot; 14 reproduced</code> &middot; <code>498 passed (0 failed, 0 network calls)</code> &middot; <code>PREFLIGHT AUDIT: findings listed</code>'
        'Footnote: 498 is the pinned offline-check subset verified 2026-12-30; (5,220 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)</div><section>')

def test_real_cards_aligned():
    assert check_root(ROOT) == {p: [] for p in [*PAGES, "site/recruiter-benchmark-card.html"]}

def test_good_fixture_passes():
    issues, counts = check_page(GOOD)
    assert issues == [] and counts == ("5,220", "5", "2026-12-30")

def test_copy_pre_drift_flagged():
    issues, _ = check_page(GOOD.replace("preflight_publish_audit.py --dry-run", "preflight_publish_audit.py", 1))
    assert any("data-copy-cmd" in i for i in issues)

def test_stale_count_and_leak_flagged():
    issues, _ = check_page(GOOD.replace("5,220", "5,174").replace("</div>", " GlassThorn</div>"))
    assert any("5,174" not in i and "air-gap" in i for i in issues)
