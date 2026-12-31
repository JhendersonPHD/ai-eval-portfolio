"""W399: footnote_zone() cures the W394 phantom — a card whose dated
Footnote falls outside CARD_RE's region (inner <section> truncation, the
recruiter-pack audit90 shape) must NOT report 'no dated Footnote' DRIFT,
while a genuinely footnote-less page keeps BOTH drift issues.
Region-scoped commands/Expect checks are unchanged (still card-only)."""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_benchmark_card as gate

ROOT = Path(__file__).resolve().parents[1]
PRE = "python3 run_all_benchmarks.py --summary"
FOOT = ("<p>Footnote: 498 is the pinned offline-check subset verified 2026-12-30; "
        "bare <code>pytest -q</code> collects more (5,457 in tests/ + 5 in "
        "matcher-bench/tests, measured 2026-12-30).</p>")


def _page(with_footnote=True):
    """Card + a footnote parked INSIDE an inner <section>, exactly the
    shape CARD_RE's lookahead truncates before reaching."""
    foot = f"<section class=\"sub\">{FOOT}</section>" if with_footnote else ""
    return ('<main><section id="audit-90s">'
            f"<pre>{PRE}</pre>"
            f'<button data-copy-cmd="{PRE}">c</button>'
            "<p>Expect: <code>SUMMARY: 3 not-reproducible 14 reproduced</code></p>"
            "<p>Expect: 498 passed (0 failed, 0 network calls)</p>"
            f"{foot}</section></main>")


def test_phantom_truncated_card_no_longer_reports_drift():
    issues, groups = gate.check_page(_page())
    assert groups == ("5,457", "5", "2026-12-30"), groups
    assert issues == [], issues


def test_missing_footnote_still_reports_both_issues():
    issues, groups = gate.check_page(_page(with_footnote=False))
    assert groups is None
    joined = " ".join(issues)
    assert "footnote collect-count" in joined
    assert "no dated Footnote within 8000 chars" in joined


def test_footnote_inside_card_keeps_card_zone():
    """When the count lives inside the region, zone == card: off-card
    content can never mask real drift on normal pages."""
    text = ('<main><section id="audit-90s">'
            f"<pre>{PRE}</pre>"
            f'<button data-copy-cmd="{PRE}">c</button>{FOOT}'
            "</section></main>")
    zone, _ = gate.footnote_zone(text)
    assert zone == gate.card_region(text)


def test_real_pages_pass_with_card_zone():
    today = datetime.datetime.now(datetime.timezone.utc).date()
    for page in gate.PAGES:
        text = (ROOT / page).read_text(encoding="utf-8")
        card = gate.card_region(text)
        assert card, page
        zone, _ = gate.footnote_zone(text)
        assert zone == card, f"{page}: page-wide fallback active unexpectedly"
        issues, groups = gate.check_page(text)
        assert issues == [], (page, issues)
        assert groups, page
        assert (today - datetime.date.fromisoformat(groups[2])).days <= 1, groups
