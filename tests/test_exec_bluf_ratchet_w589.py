"""W589: the exec-summary sentence ratchet is live, honest, and one-way.

The site's incumbent exec clarity law caps the first exec sentence at 30 words
and every other at 35 (`check_all_tables_scroll.issues_for`, W915). That is far
looser than the plain-language standard the portfolio is written to: the
Australian Government Style Manual targets ~15-word averages with nothing over
25. W588 pulled six case-study leads under 28 by hand. This wave makes 28 stick
site-wide without going red on the pages other lanes are currently editing: the
LEDGER freezes each offender's measured worst, and the gate fails on any page
that exceeds its own number, on any new offender, on any stale entry, and on any
LEDGER name that no longer exists on disk.

The failure modes pinned here are the ratchet's:

1. The gate must be GREEN on the real site today. A mis-measured LEDGER would
   ship broken, and the next wave would "fix" it by raising a number — exactly
   what a one-way gate forbids.
2. Every LEDGER worst must equal the live measurement. Copied too high is a
   silent loosening; too low is a false red. The only honest ledger is the one
   re-measured from the pages, so the test recomputes all 15.
3. A new 40-word sentence on an unlisted page, and a regression past a recorded
   ceiling, must both fail. That is the forward half of the ratchet.
4. Improving an allowlisted page must fail until the entry is DELETED, and a
   ghost name must fail. Without this the LEDGER accretes and the effective
   ceiling decays back to 35; the burn-down has to be enforced, not hoped for.

Zone extraction is not re-implemented: fixtures run through the gate's own
`exec_sentences`, which imports `exec_zones` from the incumbent checker, so this
gate and the two existing exec gates can never disagree about what a sentence is.
https://www.stylemanual.gov.au/writing-and-designing-content/clear-language-and-writing-style/sentences
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_exec_bluf_ratchet_w589 as ratchet  # noqa: E402

SITE = ROOT / "site"


def page(markup):
    """An exec-summary zone with no heading, so sentence counts are exact."""
    return f'<section class="exec-summary">{markup}</section>'


def words(n):
    """A single sentence of exactly n words."""
    return " ".join(f"w{i}" for i in range(1, n + 1)) + "."


def lead(n):
    # no "What:" marker: the ratchet only measures sentence length, and the
    # marker would add a word to every expected count
    return page(f"<p>{words(n)}</p>")


def site_pages():
    return {p.relative_to(SITE).as_posix():
            p.read_text(encoding="utf-8", errors="replace")
            for p in sorted(SITE.rglob("*.html")) if p.is_file()}


def test_gate_is_green_on_the_live_site():
    assert ratchet.issues(site_pages()) == []


def test_ledger_worst_numbers_are_the_live_measurements():
    bad = []
    for rel, recorded in sorted(ratchet.LEDGER.items()):
        text = (SITE / rel).read_text(encoding="utf-8", errors="replace")
        measured, over = ratchet.scan(text)
        if measured != recorded:
            bad.append(f"{rel}: ledger {recorded} measured {measured}")
        if over == 0:
            bad.append(f"{rel}: ledger lists a page with nothing over {ratchet.CEILING}")
    assert bad == []


def test_ledger_covers_every_over_ceiling_page_exactly():
    offenders = {rel for rel, text in site_pages().items() if ratchet.scan(text)[1]}
    assert offenders == set(ratchet.LEDGER)
    assert len(ratchet.LEDGER) == 14  # measured 2026-12-31; burn down, never grow


def test_new_offender_fails_and_a_page_at_the_ceiling_passes():
    assert ratchet.issues({"fresh-tool.html": lead(40)}, ledger={}) == [
        "fresh-tool.html: exec sentence 40 words > 28 (new offender; "
        "split at a clause boundary instead of editing the LEDGER)"]
    assert ratchet.issues({"fresh-tool.html": lead(28)}, ledger={}) == []


def test_regression_past_a_recorded_ceiling_fails():
    rel, ceiling = "kappa-calculator.html", ratchet.LEDGER["kappa-calculator.html"]
    ledger = {rel: ceiling}
    out = ratchet.issues({rel: lead(ceiling + 3)}, ledger=ledger)
    assert len(out) == 1 and "regression" in out[0] and f"{ceiling + 3}" in out[0]
    # sitting exactly on the recorded worst stays allowed (no false red)
    assert ratchet.issues({rel: lead(ceiling)}, ledger=ledger) == []


def test_improving_an_allowlisted_page_must_burn_the_entry_down():
    rel = "recruiter-pack.html"
    ledger = {rel: ratchet.LEDGER[rel]}  # 34
    out = ratchet.issues({rel: lead(20)}, ledger=ledger)
    assert out == [f"{rel}: ledger entry 34 is stale, measured 20 <= 28 "
                   f"(delete it from LEDGER)"], out
    assert rel in ratchet.LEDGER  # the real LEDGER has not burned down yet


def test_ledger_naming_a_missing_page_fails():
    out = ratchet.issues({"still-here.html": lead(30)},
                         ledger={"still-here.html": 33, "gone-tool.html": 33})
    assert out == ["gone-tool.html: LEDGER names a page that is not on disk "
                   "(delete the entry)"]


def test_heading_text_inside_the_zone_counts_like_the_incumbent_gate():
    # exec_zones captures the whole block, so a long heading is a real offender
    zone = page(f"<h2>Bottom line</h2><p>{words(27)}</p>")
    sents = ratchet.exec_sentences(zone)
    assert len(sents) == 1 and len(sents[0].split()) == 29  # 2 + 27
    out = ratchet.issues({"some-page.html": zone}, ledger={})
    assert out and "new offender" in out[0]


def test_pages_without_an_exec_zone_are_not_invented_offenders():
    assert ratchet.scan("<h2>Tools</h2><p>" + words(60) + "</p>") == (0, 0)
