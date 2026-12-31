"""Wave 406: the sanctioned updater must move BOTH footnote dates.

W406 audit found the opposite of W393: the card was *internally*
consistent but 6 tests stale vs the tree (5,593 vs live 5,599) — fixed by
`update_benchmark_counts.py --apply`. That exposed the latent bug tested
here: `sync_text(..., today=...)` re-stamped `measured <date>` but left
`498 … verified <date>` frozen, while `check_benchmark_card` (W289 law)
fails any card whose two dates differ. A `--today` run at UTC midnight —
exactly what the standing loop does — would therefore CREATE drift on all
4 pages instead of clearing it. Reproduced before the fix:

    sync_text(index.html text, "5,599", "5", "2026-12-31")
    -> check_page issues == ['pinned-subset verified date 2026-12-30 !=
                             collect measured date 2026-12-31']

After the fix the two stamps move in lockstep; count-only syncs
(today=None) keep both date literals verbatim."""
import re
import sys
import importlib.util
from datetime import date, timedelta, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_benchmark_card as gate

_spec = importlib.util.spec_from_file_location(
    "w406_updater", ROOT / "ops" / "update_benchmark_counts.py")
updater = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(updater)

# Full compliant card fixture (passes check_page at rest — proven by the
# W393 fixture updated in the same wave).
CARD = """<main><section id="audit-90s">
<pre>python3 run_all_benchmarks.py --summary</pre>
<pre>pytest -q &amp;&amp; pytest -q matcher-bench/tests</pre>
<button data-copy-cmd="python3 run_all_benchmarks.py --summary">c1</button>
<button data-copy-cmd="pytest -q &amp;&amp; pytest -q matcher-bench/tests">c2</button>
<button data-copy-cmd="python3 run_all_benchmarks.py --summary&#10;pytest -q &amp;&amp; pytest -q matcher-bench/tests">all</button>
<p>Expect: <code>SUMMARY: 3 not-reproducible &middot; 14 reproduced</code></p>
<p><code>498 passed (0 failed, 0 network calls)</code></p>
<p>Footnote: 498 is the pinned offline-check subset verified 2026-12-30; bare pytest -q collects (5,599 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30).</p>
</section></main>"""

MEASURED_RE = re.compile(r"measured (\d{4}-\d{2}-\d{2})")
VERIFIED_RE = re.compile(r"verified (\d{4}-\d{2}-\d{2})")


def _dates(text):
    return MEASURED_RE.search(text).group(1), VERIFIED_RE.search(text).group(1)


def test_card_fixture_clean_at_rest():
    # Guards the test itself: if the fixture drifts from the checker, the
    # lockstep assertions below would be vacuous.
    assert gate.check_page(CARD)[0] == []


def test_today_stamp_moves_verified_with_measured():
    # The W406 bug: yesterday this left verified frozen -> checker drift.
    out = updater.sync_text(CARD, "5,600", "5", "2026-12-31")
    assert _dates(out) == ("2026-12-31", "2026-12-31")
    assert "5,600 in tests/ + 5 in matcher-bench/tests" in out
    assert gate.check_page(out)[0] == []  # synced card stays reproducible


def test_count_only_sync_keeps_both_dates():
    # today=None must not touch either date literal.
    out = updater.sync_text(CARD, "5,600", "5")
    assert _dates(out) == ("2026-12-30", "2026-12-30")
    assert "5,600 in tests/" in out and "5,599 in tests/" not in out


def test_sync_is_idempotent_under_lockstep():
    once = updater.sync_text(CARD, "5,600", "5", "2026-12-31")
    twice = updater.sync_text(once, "5,600", "5", "2026-12-31")
    assert once == twice


def test_real_pages_sync_to_tomorrow_stay_checker_clean():
    # Regression proof on the shipped artifact: every page the updater
    # claims, advanced one UTC day, must still pass check_page. Before the
    # fix all 4 failed with the verified/measured inequality.
    for rel in updater.PAGES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        m = updater.FOOT_RE.search(text)
        assert m, rel
        nxt = (datetime.strptime(m.group(5), "%Y-%m-%d").date() + timedelta(days=1)).isoformat()
        out = updater.sync_text(text, m.group(1), m.group(3), nxt)
        issues = gate.check_page(out)[0]
        bad = [i for i in issues if "verified date" in i]
        assert not bad, (rel, bad)


def test_updater_source_has_air_gap_tokens_absent():
    src = (ROOT / "ops" / "update_benchmark_counts.py").read_text(encoding="utf-8")
    for token in ("GlassThorn", "koopa", "L2-", "ZWork"):
        assert token not in src
