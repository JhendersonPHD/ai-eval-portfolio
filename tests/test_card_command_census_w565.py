"""W565: card numbers vs the collection census of the command they document.

scripts/check_card_command_census.py is the cheap falsifier for the card's
"<N> passed" claims: a green `pytest -q` prints what it collects, so the
census decides whether a claim could ever come out of the pasted command.

These tests never collect anything (that takes ~45 s): they hand the gate a
canned census and tiny fake card pages, so each verdict is asserted against a
known answer. The gate's own live run is exercised by running it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_card_command_census as gate  # noqa: E402

CENSUS = {"root": 23527, "tests/": 5904, "matcher-bench/tests": 5}


def card(passed: str | None = "498", footnote: str | None = None,
         pinned: str = "") -> str:
    bits = []
    if passed:
        bits.append(f"<code>{passed} passed (0 failed, 0 network calls)</code>")
    if footnote:
        bits.append(f"<p>{footnote}</p>")
    return "<main>" + pinned + "".join(bits) + "</main>"


def claims(page: str) -> dict:
    return gate.page_claims(page)


# ------------------------------------------------------------------ extraction

def test_reads_passed_claim():
    assert claims(card())["passed"] == {498}


def test_prose_outside_a_claim_cell_is_not_a_claim():
    """index.html says "launch_ready 23 passed / 0 failed" in prose, not in a
    <code> or audit90-out cell; it must not become a card claim."""
    page = "<p>launch_ready 23 passed / 0 failed</p>" + card()
    assert claims(page)["passed"] == {498}


def test_div_card_claims_are_read():
    page = '<div class="audit90-out">Expect: 498 passed (0 failed)</div>' + card(passed=None)
    assert claims(page)["passed"] == {498}


def test_pinned_disclosure_is_read_from_prose():
    page = card(pinned="<p>498 is the pinned offline-check subset only.</p>")
    assert claims(page)["pinned"] == {498}


def test_one_claim_does_not_swallow_the_next():
    """Cells are scanned apart, so two separate claim cells both surface: a
    regex running to the next tag would swallow the second and hide a
    contradictory count."""
    page = ('<code>498 passed (0 failed)</code>'
            '<code>501 passed (0 failed)</code>')
    assert claims(page)["passed"] == {498, 501}


def test_footnote_census_is_not_mistaken_for_a_claim():
    page = card(passed=None, footnote="5,904 in tests/ + 5 in matcher-bench/tests")
    assert claims(page)["passed"] == set()


# --------------------------------------------------------------- classification

def test_claim_equal_to_a_census_is_only_a_necessary_match():
    """Bare `pytest -q` collects the root census. A claim equal to it is
    CONSISTENT, not proven: skips/xfail/errors make passed < collected, so only
    W415 --with-pytest can confirm the exact number."""
    page = card(passed="23,527")
    assert gate.classify(claims(page), CENSUS)[0][0] == "CENSUS-MATCH"


def test_claim_matching_both_legs_summed_is_consistent():
    """cmd 2 prints two totals; the card may claim their sum."""
    page = card(passed="5,909")
    assert gate.classify(claims(page), CENSUS)[0][0] == "CENSUS-MATCH"


def test_claim_above_every_census_is_impossible():
    """passed <= collected always, so a claim above the largest card census
    (including both sums) cannot come out of any paste."""
    page = card(passed="23,533")
    verdict, detail = gate.classify(claims(page), CENSUS)[0]
    assert verdict == "IMPOSSIBLE"
    assert "23,532" in detail  # max = root + matcher-bench leg


def test_impossible_wins_over_a_pinned_disclosure():
    """A page may call a number pinned and still print one no command could
    ever produce; the arithmetic verdict must not be masked by the prose."""
    page = card(passed="99,999", pinned="<p>99,999 is the pinned offline-check subset.</p>")
    assert gate.classify(claims(page), CENSUS)[0][0] == "IMPOSSIBLE"


def test_disclosed_pinned_subset_is_reported_not_failed():
    page = card(pinned="<p>498 is the pinned offline-check subset only.</p>")
    verdicts = [v for v, _ in gate.classify(claims(page), CENSUS)]
    assert verdicts == ["PINNED"]
    assert "IMPOSSIBLE" not in verdicts


def test_undisclosed_unselectable_claim_is_reported_not_failed():
    """A number below the census but matching no scope may still be reachable
    (a suite with skips prints fewer passes than it collects), so it is
    reported, not failed — no card command is scoped to produce it."""
    page = card(passed="498", pinned="")
    verdict, detail = gate.classify(claims(page), CENSUS)[0]
    assert verdict == "UNSELECTABLE"
    assert "498" in detail


def test_footnote_census_is_not_judged_here():
    """check_benchmark_card.py --live owns footnote staleness; this gate must
    not report a second, differently-worded verdict for the same drift."""
    page = card(footnote="5,900 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30")
    verdicts = {v for v, _ in gate.classify(claims(page), CENSUS)}
    assert "STALE" not in verdicts


# ------------------------------------------------------------------ check()

def test_check_exit_status_and_page_coverage(tmp_path, monkeypatch):
    (tmp_path / "site").mkdir()
    page = card(pinned="<p>498 is the pinned offline-check subset only.</p>")
    for name in gate.PAGES:
        (tmp_path / name).write_text(page, encoding="utf-8")
    monkeypatch.setattr(gate, "live_census", lambda root, timeout: CENSUS)
    lines, status = gate.check(root=tmp_path)
    assert status == 0, lines
    assert sum(1 for line in lines if "passed 498" in line) == len(gate.PAGES)
    assert all("REPRODUCED" not in line for line in lines)


def test_check_fails_only_on_an_impossible_claim(tmp_path, monkeypatch):
    (tmp_path / "site").mkdir()
    for name in gate.PAGES:
        (tmp_path / name).write_text(card(passed="23,533"), encoding="utf-8")
    monkeypatch.setattr(gate, "live_census", lambda root, timeout: CENSUS)
    lines, status = gate.check(root=tmp_path)
    assert status == 1, lines
    assert sum(1 for line in lines if line.startswith("IMPOSSIBLE")) == len(gate.PAGES)


def test_check_stays_green_on_an_unselectable_claim(tmp_path, monkeypatch):
    """498-style claims are reported but must not fail the run: the census
    cannot prove them false, only unselectable."""
    (tmp_path / "site").mkdir()
    for name in gate.PAGES:
        (tmp_path / name).write_text(card(pinned=""), encoding="utf-8")
    monkeypatch.setattr(gate, "live_census", lambda root, timeout: CENSUS)
    lines, status = gate.check(root=tmp_path)
    assert status == 0, lines
    assert any("UNSELECTABLE" in line for line in lines)


def test_uncollectable_scope_is_an_error_not_a_zero(tmp_path, monkeypatch):
    """A scope that prints no census line must raise: returning 0 would read as
    "nothing collected, every claim reproduced"."""
    class R:
        stdout = "ERROR: no tests ran"
        stderr = ""
        returncode = 4

    monkeypatch.setattr(gate.subprocess, "run", lambda *a, **k: R())
    with pytest.raises(RuntimeError, match="no 'N tests collected' line"):
        gate.live_census(tmp_path, 5)


def test_main_reports_a_collect_failure_as_exit_2(tmp_path, monkeypatch, capsys):
    def boom(root, timeout):
        raise RuntimeError("root: collect did not run")

    (tmp_path / "site").mkdir()
    (tmp_path / gate.PAGES[0]).write_text(card(), encoding="utf-8")
    monkeypatch.setattr(gate, "live_census", boom)
    assert gate.main(["--root", str(tmp_path)]) == 2
    assert "ERROR" in capsys.readouterr().out
