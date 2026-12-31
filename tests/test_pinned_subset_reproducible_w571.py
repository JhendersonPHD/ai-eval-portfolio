"""Wave 571: pinned passed-count claims must name a published scope.

W565's census gate downgrades any "<N> passed" it cannot match to PINNED the
moment the page says "pinned subset" — it never checks the pinned number is
reproducible. The card family has shipped `498 passed (0 failed)` on 5 pages
since wave 308 while the page's own commands collect 23,742 (bare) / 6,055
(tests/) / 5 (matcher-bench) / 161 (card-family files), and `-m offline`
collects 0 (marker unregistered). check_pinned_subset_reproducible_w571.py
closes that hole; the re-stamp cutover is W572-A, so the gate ships advisory.
Pins, all with injected census (no live collects):

1. shipped repo = exactly 5 UNREPRODUCIBLE findings, all claim 498, one per
   card page (the known-open baseline; it must hit ZERO at W572-A, when this
   test flips),
2. a pinned claim equal to a scope the page publishes -> clean (the gate
   passes the future fixed state, not just today's defect),
3. non-vacuity: --strict exits 1 on the shipped state, advisory exits 0,
4. bare (unpinned) claims are not this gate's job (W565 owns them),
5. data-table rows outside the audit zone never count (index.html's
   "23 passed / 0 failed" per-harness cells are other scopes).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import check_pinned_subset_reproducible_w571 as gate  # noqa: E402

CENSUS = {"root": 23742, "tests/": 6055, "matcher-bench/tests": 5,
          "tests/test_benchmark_card*": 161}


def _run(extra=()):
    return subprocess.run(
        [sys.executable, str(REPO / "scripts" /
                             "check_pinned_subset_reproducible_w571.py"),
         "--census", json.dumps(CENSUS), *extra],
        capture_output=True, text=True, cwd=REPO)


def test_shipped_repo_pins_five_unreproducible_498_claims():
    """Baseline: all 5 card pages advertise the unreproducible pinned 498.
    W572-A (re-stamp cutover) must shrink this list to empty."""
    pages = {p: (REPO / p).read_text(encoding="utf-8") for p in gate.PAGES}
    findings = gate.audit(pages, CENSUS)
    assert len(findings) == 5, findings
    assert {f["page"] for f in findings} == set(gate.PAGES)
    assert {f["claim"] for f in findings} == {498}


def test_reproducible_pinned_claim_is_clean(tmp_path):
    """A pinned number that equals a scope the page pastes passes: the gate
    is a reproducibility law, not a ban on pinned subsets."""
    page = tmp_path / "site"
    page.mkdir()
    (page / "recruiter-benchmark-card.html").write_text(
        '<main><section aria-label="The 3 commands">'
        '<pre>pytest -q tests/</pre>'
        '<code>6,055 passed (0 failed, 0 network calls)</code>'
        '<p>6,055 is the pinned offline-check subset verified 2026-12-30'
        "</section></main>", encoding="utf-8")
    r = _run(["--root", str(tmp_path), "--strict", "--json"])
    assert r.returncode == 0, r.stdout + r.stderr
    assert json.loads(r.stdout)["clean"] is True


def test_strict_flag_flips_exit_on_shipped_defect():
    """Advisory today (rc 0) so CI stays green during the cutover; --strict
    (the W572-A default) exits 1 on the same output."""
    a = _run()
    s = _run(["--strict"])
    assert a.returncode == 0 and "PINNED_SUBSET_UNREPRODUCIBLE 5" in a.stdout
    assert s.returncode == 1
    assert json.loads(_run(["--json"]).stdout)["findings"][0]["claim"] == 498


def test_bare_claim_not_policed_here(tmp_path):
    """Unpinned "<N> passed" belongs to the W565 census gate; this gate only
    answers "is the PINNED number reproducible?"."""
    page = tmp_path / "site"
    page.mkdir()
    (page / "recruiter-benchmark-card.html").write_text(
        '<main><section aria-label="The 3 commands">'
        '<pre>pytest -q tests/</pre>'
        '<code>404 passed (0 failed)</code>'
        "</section></main>", encoding="utf-8")
    r = _run(["--root", str(tmp_path), "--strict"])
    assert r.returncode == 0, r.stdout


def test_table_rows_outside_zone_ignored(tmp_path):
    """Per-harness cells ("23 passed / 0 failed" next to 'offline checks'
    prose) are other scopes' claims, not the card's — the zone cut must hold
    even when pin words sit nearby."""
    page = tmp_path / "site"
    page.mkdir()
    (page / "recruiter-benchmark-card.html").write_text(
        '<main><section aria-label="The 3 commands">'
        '<pre>pytest -q</pre>'
        '<code>23,742 passed</code> pinned offline subset'
        "</section>"
        '<section aria-label="Harnesses"><table>'
        "<tr><td>161 passed / 0 failed</td><td>offline checks</td></tr>"
        "</table></section></main>", encoding="utf-8")
    r = _run(["--root", str(tmp_path), "--strict", "--json"])
    assert r.returncode == 0, r.stdout
    assert json.loads(r.stdout)["findings"] == []
