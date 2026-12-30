"""W415: does a card's Expect claim come out of the command it prints?

scripts/check_card_expect_reproducible.py runs the card's own commands and
compares. These tests never run the real suite (that takes minutes): they build
tiny fake card pages in tmp_path and hand the gate canned command output, so
every branch is asserted against a known answer.
"""
from __future__ import annotations

import contextlib
import sys
from pathlib import Path
from typing import Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_card_expect_reproducible as gate  # noqa: E402

SUMMARY = "SUMMARY: 5 not-reproducible · 14 reproduced"
NAMES = tuple(p.split("/")[-1] for p in gate.PAGES)


def card(passed: Optional[str] = "498", exitcode: Optional[str] = "1",
         summary: Optional[str] = SUMMARY) -> str:
    """Code-styled claim card: the shape index/proof-matrix/guide/card use."""
    bits = []
    if summary:
        bits.append(f"<code>{summary}</code>")
    if passed:
        bits.append(f"<code>{passed} passed (0 failed, 0 network calls)</code>")
    if exitcode:
        bits.append("<code>PREFLIGHT AUDIT: findings listed "
                    f"(exit {exitcode} = scrub needed)</code>")
    return '<main><div id="audit-90s">' + " · ".join(bits) + "</div></main>"


def card_div(passed: Optional[str] = "498", exitcode: Optional[str] = "1",
             summary: Optional[str] = SUMMARY) -> str:
    """recruiter-pack.html shape: claims as bare audit90-out div text."""
    bits = []
    if summary:
        bits.append(f'<div class="audit90-out">Expect: {summary}</div>')
    if passed:
        bits.append(f'<div class="audit90-out">Expect: {passed} passed '
                    "(0 failed, 0 network calls)</div>")
    if exitcode:
        bits.append('<div class="audit90-out">Expect: PREFLIGHT AUDIT: '
                    f"findings listed (exit {exitcode} = scrub needed)</div>")
    return "<main>" + "".join(bits) + "</main>"


@contextlib.contextmanager
def site(tmp_path: Path, *pages: str):
    """A site/ tree where each card page the gate reads gets one of `pages`
    (the last repeats to fill five), i.e. all-agree unless stated otherwise."""
    root = tmp_path / "site"
    root.mkdir(parents=True, exist_ok=True)
    for i, name in enumerate(NAMES):
        (root / name).write_text(pages[i] if i < len(pages) else pages[-1],
                                 encoding="utf-8")
    yield tmp_path


@pytest.fixture
def canned(monkeypatch):
    """Canned (stdout, exit) keyed by command substring, first match wins.

    Insertion order is the matcher: "-m pytest -q matcher-bench" must be
    inserted before "-m pytest -q" or the generic key shadows the specific one.
    An unmatched command raises instead of quietly returning nothing, so a
    mistyped key cannot masquerade as a checked claim.
    """
    table: dict[str, tuple[str, Optional[int]]] = {}

    def fake(cmd, timeout):  # noqa: ARG001 - the gate threads a timeout through
        joined = " ".join(cmd)
        for key, value in table.items():
            if key in joined:
                return value
        raise AssertionError(f"unexpected command run: {joined!r}")

    monkeypatch.setattr(gate, "run", fake)
    return table


def claims(html: str) -> dict:
    return {label: value for label, _kind, value in gate.claims(html)}


# ---------------------------------------------------------------- extraction

def test_reads_code_card():
    assert claims(card()) == {"summary": SUMMARY, "passed": "498",
                              "preflight-exit": "1"}


def test_reads_div_card():
    """recruiter-pack states its claims outside <code>; the gate must see them."""
    assert claims(card_div()) == {"summary": SUMMARY, "passed": "498",
                                  "preflight-exit": "1"}


def test_bare_summary_label_is_not_a_claim():
    """The standalone card prints <code>SUMMARY:</code> as a heading."""
    assert claims("<code>SUMMARY:</code>" + card())["summary"] == SUMMARY


def test_unrelated_prose_is_not_a_claim():
    """index.html says "launch_ready 23 passed / 0 failed" outside the card."""
    html = "<p>launch_ready 23 passed / 0 failed</p>" + card()
    assert claims(html)["passed"] == "498"


def test_conflicting_counts_are_reported_not_resolved():
    """Two different numbers must surface, not pick whichever matched first."""
    assert claims(card(passed="498") + card(passed="501"))["passed"].startswith("CONFLICT:")


def test_one_claim_does_not_swallow_the_next():
    """Cells are scanned apart: SUMMARY must stop at its own cell, not the line."""
    assert "498" not in claims(card())["summary"]


def test_exit_claim_is_anchored_to_preflight():
    """An unrelated "exit 0" elsewhere must not become the third command's claim."""
    html = card() + "<p>the process exit 0 cleanly</p>"
    assert claims(html)["preflight-exit"] == "1"


# -------------------------------------------------------------- claims pass

def test_all_claims_reproduce(tmp_path, canned):
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("findings: 1525\n", 1)
    with site(tmp_path, card()):
        lines, status = gate.check(root=tmp_path)
    assert status == 0, lines
    assert lines[0].startswith("OK         summary")
    assert lines[1].startswith("OK         preflight-exit: 1")


def test_div_card_page_also_passes(tmp_path, canned):
    """The recruiter-pack markup shape is checkable, not silently claimless."""
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    with site(tmp_path, card_div()):
        _lines, status = gate.check(root=tmp_path)
    assert status == 0


def test_passed_is_not_run_without_the_flag(tmp_path, canned):
    """The full-suite claim is opt-in; it must never read as a silent pass."""
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    with site(tmp_path, card()):
        lines, status = gate.check(root=tmp_path)
    assert status == 0, lines  # not-run is not a failure
    assert any(ln.startswith("NOT-RUN") for ln in lines)
    # canned raises on any command it has no key for, so reaching here at all
    # proves pytest never ran; still assert the line is not misread as a pass.
    assert not any(ln.startswith("OK         passed") for ln in lines)


def test_passed_sums_both_suite_halves(tmp_path, canned):
    """cmd 2 is `pytest -q && pytest -q matcher-bench/tests`; the claim is the
    total, so the gate adds both summary lines instead of reading the last."""
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    canned["matcher-bench"] = ("5 passed in 0.4s\n", 0)
    canned["-m pytest -q"] = ("493 passed in 9m\n", 0)
    with site(tmp_path, card()):
        lines, status = gate.check(root=tmp_path, with_pytest=True)
    assert status == 0, lines
    assert any(ln.startswith("OK         passed: 498") for ln in lines)


def test_fast_run_tallies_unchecked(tmp_path, canned):
    """A green must name what it did NOT check, not just exit 0."""
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    with site(tmp_path, card()):
        lines, status = gate.check(root=tmp_path)
    assert status == 0, lines
    assert lines[-1].startswith("UNCHECKED") and "passed" in lines[-1]


def test_strict_fails_on_unchecked(tmp_path, canned):
    """--strict is what makes exit 0 mean "every claim was reproduced"."""
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    with site(tmp_path, card()):
        lines, status = gate.check(root=tmp_path, strict=True)
    assert status == 1
    assert any(ln.startswith("UNCHECKED") for ln in lines)


def test_strict_passes_when_every_claim_checked(tmp_path, canned):
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    canned["matcher-bench"] = ("5 passed\n", 0)
    canned["-m pytest -q"] = ("493 passed\n", 0)
    with site(tmp_path, card()):
        lines, status = gate.check(root=tmp_path, with_pytest=True, strict=True)
    assert status == 0, lines
    assert lines[-1].startswith("VERIFIED")


# ----------------------------------------------------------------- failures

def test_summary_contradicted(tmp_path, canned):
    canned["run_all_benchmarks"] = ("SUMMARY: 9 not-reproducible · 14 reproduced\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    with site(tmp_path, card()):
        lines, status = gate.check(root=tmp_path)
    assert status == 1
    assert any(ln.startswith("UNREPRODUCIBLE summary") for ln in lines)


def test_summary_silence_is_contradiction(tmp_path, canned):
    """Card claims a summary line; the command printed no such line."""
    canned["run_all_benchmarks"] = ("all done\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    with site(tmp_path, card()):
        lines, status = gate.check(root=tmp_path)
    assert status == 1
    assert any(ln.startswith("UNREPRODUCIBLE summary") for ln in lines)


def test_exit_contradicted(tmp_path, canned):
    """Card says exit 1; preflight now exits 0, so the scrub claim is stale."""
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("CLEAN\n", 0)
    with site(tmp_path, card()):
        lines, status = gate.check(root=tmp_path)
    assert status == 1
    assert any(ln.startswith("UNREPRODUCIBLE preflight-exit") for ln in lines)


def test_passed_contradicted(tmp_path, canned):
    """The W415 finding, reproduced on a fixture: bare pytest -q reports far
    more than the card's pinned number."""
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    canned["matcher-bench"] = ("5 passed\n", 0)
    canned["-m pytest -q"] = ("5757 passed, 0 failed\n", 0)
    with site(tmp_path, card(passed="498")):
        lines, status = gate.check(root=tmp_path, with_pytest=True)
    assert status == 1
    joined = " ".join(lines)
    assert "UNREPRODUCIBLE passed" in joined and "card says 498" in joined


def test_pages_disagree(tmp_path, canned):
    """Five cards must claim the same numbers or "reproducible" is meaningless."""
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    pages = [card()] * (len(NAMES) - 1) + [card(passed="501")]
    with site(tmp_path, *pages):
        lines, status = gate.check(root=tmp_path)
    assert status == 1
    assert any(ln.startswith("DRIFT cards disagree") for ln in lines)


def test_missing_exit_claim_is_drift(tmp_path, canned):
    """A card that stopped stating its exit code cannot be verified."""
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    with site(tmp_path, card(exitcode=None)):
        lines, status = gate.check(root=tmp_path)
    assert status == 1
    assert any(ln.startswith("DRIFT card states no exit-code claim")
               for ln in lines)


def test_missing_summary_claim_is_drift(tmp_path, canned):
    canned["run_all_benchmarks"] = (f"{SUMMARY}\n", 0)
    canned["preflight_publish_audit"] = ("", 1)
    with site(tmp_path, card(summary=None)):
        lines, status = gate.check(root=tmp_path)
    assert status == 1
    assert any(ln.startswith("DRIFT card states no SUMMARY claim")
               for ln in lines)


def test_unrunnable_command_is_status_two(tmp_path, canned):
    """A command that will not start is an error, not a contradicted claim."""
    canned[""] = ("__unrunnable__: no such file", None)
    with site(tmp_path, card()):
        lines, status = gate.check(root=tmp_path)
    assert status == 2
    assert any(ln.startswith("ERROR") for ln in lines)


def test_no_pages_is_status_two(tmp_path):
    lines, status = gate.check(root=tmp_path)
    assert status == 2
    assert lines == ["no card pages found"]
