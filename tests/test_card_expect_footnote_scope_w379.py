"""Wave 379 — SUMMARY Expect, footnote scope phrases, exactly 3 command lines."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_card_expect_footnote_scope_w379 import check_text, check_dir  # noqa: E402

CLEAN = """<html><body>
<pre>python3 run_all_benchmarks.py --summary
pytest -q &amp;&amp; pytest -q
python3 ../build/preflight_publish_predict.py --dry-run</pre>
<p>Expect: <code>SUMMARY: 5 not-reproducible &middot; 14 reproduced</code></p>
<p>Footnote: 498 is the pinned offline-check subset; bare pytest collects more; All counts above are scoped to the tests/ suite (plus 5 in matcher-bench/tests); re-run the 3 commands to re-verify.</p>
</body></html>"""


def test_real_site_ok():
    root = Path(__file__).resolve().parents[1] / "site"
    assert check_dir(root) == []


def test_clean_fixture_passes():
    assert check_text("x.html", CLEAN) == []


def test_missing_summary_flagged():
    assert any("SUMMARY_EXPECT_MISSING" in f for f in check_text("x.html", CLEAN.replace("SUMMARY: 5 not-reproducible &middot; 14 reproduced", "SUMMARY: pending")))


def test_missing_scope_phrase_flagged():
    bad = CLEAN.replace("scoped to the tests/ suite", "scoped somewhere")
    assert any("FOOTNOTE_SCOPE_MISSING:scoped to the tests/ suite" in f for f in check_text("x.html", bad))
    bad2 = CLEAN.replace("collects more", "collects fewer")
    assert any("FOOTNOTE_SCOPE_MISSING:collects more" in f for f in check_text("x.html", bad2))


def test_two_command_lines_flagged():
    bad = CLEAN.replace("python3 ../build/preflight_publish_predict.py --dry-run", "")
    assert any("COMMAND_LINES_2_NOT_3" in f for f in check_text("x.html", bad))


def test_split_pres_and_duplicate_count_once():
    split = """<html><body>
    <pre>python3 run_all_benchmarks.py --summary</pre>
    <pre>pytest -q</pre>
    <pre>python3 ../build/preflight_publish_predict.py --dry-run</pre>
    <pre>python3 run_all_benchmarks.py # duplicate with comment</pre>
    <p>Expect: <code>SUMMARY: 5 not-reproducible &middot; 14 reproduced</code></p>
    <p>Footnote: 498 is the pinned offline-check subset; bare pytest collects more; All counts above are scoped to the tests/ suite; re-run the 3 commands to re-verify.</p>
    </body></html>"""
    assert check_text("x.html", split) == []
