"""W546: every copyable audit-90s command's Expect line stays aligned with what
a recruiter actually observes, and the 498-vs-bare-pytest disclosure stays true.

Provenance (live runs, 2026-12-30):
- command 1 `python3 run_all_benchmarks.py --summary` -> rc 0, line
  `SUMMARY: 3 not-reproducible · 14 reproduced` — pinned against the REAL run
  here (2.5 s), since a recruiter runs it first and the Expect must match.
- command 2 `pytest -q && pytest -q matcher-bench/tests` -> a 5,3xx number that
  drifts with every sibling wave, NOT `498 passed`. The card keeps `498 passed`
  because 498 is the pinned offline-check subset (W1358 wording); the footnote
  must keep disclosing that bare pytest collects more, and the disclosed count
  must stay STRICTLY greater than 498 or the disclosure is a lie.
- command 3 `python3 ../build/preflight_publish_audit.py --dry-run` -> rc 1
  with findings listed (live 2026-12-30, ~86 s). Running it here would burn
  90 s of another wave's budget each CI pass, so this pins the Expect's
  exit-1 contract textually; the script path itself is pinned by
  scripts/check_benchmark_card.py (W247).

Two card layouts exist (three compact <code> Expect spans vs per-command
audit90-card blocks with one Expect each), so claims are checked on the
unescaped page. Parse-driven like w389; the only subprocess is command 1.
"""
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")
NOTE_RE = re.compile(r"\((\d[\d,]*) in tests/ \+ (\d+) in matcher-bench/tests, "
                     r"measured (\d{4}-\d{2}-\d{2})\)")


def _page(name):
    return html.unescape((SITE / name).read_text(encoding="utf-8"))


def test_copy_all_pastes_exactly_the_three_verified_commands():
    expect_cmds = ["python3 run_all_benchmarks.py --summary",
                   "pytest -q && pytest -q matcher-bench/tests",
                   "python3 ../build/preflight_publish_audit.py --dry-run"]
    for name in PAGES:
        t = _page(name)
        m = re.search(r'id="audit-90s-copy-all"[^>]*data-copy-cmd="([^"]*)"', t)
        assert m, name
        assert m.group(1).split("\n") == expect_cmds, name
        lines = {ln.strip() for blk in re.findall(r"<code>([^<]*(?:run_all|pytest -q|preflight)[^<]*)</code>", t)
                 for ln in blk.split("\n") if ln.strip()}
        for cmd in expect_cmds:  # each also prints visibly in a <code> block
            assert cmd in lines, (name, sorted(lines))


def test_expect_line_1_matches_live_summary():
    r = subprocess.run([sys.executable, "run_all_benchmarks.py", "--summary"],
                       capture_output=True, text=True, cwd=ROOT, timeout=180)
    assert r.returncode == 0, r.stdout[-300:]
    live = [ln for ln in r.stdout.splitlines() if "SUMMARY:" in ln]
    assert live, r.stdout[-300:]
    claim = live[0].strip()
    for name in PAGES:
        assert claim in _page(name), name


def test_footnote_disclosure_stays_strictly_above_the_498_subset():
    for name in PAGES:
        t = _page(name)
        m = NOTE_RE.search(t)
        assert m, name
        assert int(m.group(1).replace(",", "")) > 498, (name, m.group(0))
        assert "498 is the pinned offline-check subset" in t, name
        assert "498 passed (0 failed, 0 network calls)" in t, name
        assert "collects more" in t, name


def test_command_3_expect_states_the_measured_exit_contract():
    for name in PAGES:
        assert ("PREFLIGHT AUDIT: findings listed (exit 1 = scrub needed)") in _page(name), name
