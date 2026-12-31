"""Wave 330 — recruiter benchmark card counts pinned to a real measurement.

Wave 437 derivation: the 2026-12-31 absolute literals (6,107) went stale the
moment the sanctioned updater re-stamped the pages — a static pin on a moving
census is collateral in every restamp wave. The pin is now DERIVED from the
JSON footnote and cross-checked against the HTML card, plus
test_census_is_not_frozen_history, which preserves the original contract:
the stamped number must still match a live `--collect-only` within the W562
grace window (120), so nobody can edit the card without re-measuring.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "site/recruiter-benchmark-card.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text(encoding="utf-8"))
GRACE = 120


def _foot():
    return DATA["footnote"]


def _collected(target):
    r = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--collect-only", target],
        cwd=ROOT, capture_output=True, text=True, timeout=240)
    m = re.search(r"(\d+) tests? collected", r.stdout)
    assert r.returncode in (0, 5) and m, r.stdout[-400:] + r.stderr[-400:]
    return int(m.group(1))


def test_json_footnote_wellformed():
    f = _foot()
    assert f["tests_collected"] >= 1000
    assert f["matcher_bench_collected"] == 5
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", f["measured_date"])


def test_html_mentions_footnote_counts_and_date():
    f = _foot()
    stamp = (f'{f["tests_collected"]:,} in tests/ + '
             f'{f["matcher_bench_collected"]} in matcher-bench/tests, '
             f'measured {f["measured_date"]}')
    assert stamp in HTML


def test_census_is_not_frozen_history():
    f = _foot()
    assert abs(_collected("tests/") - f["tests_collected"]) <= GRACE
    assert _collected("matcher-bench/tests") == f["matcher_bench_collected"]


def test_builder_check_clean():
    r = subprocess.run(
        [sys.executable, "scripts/build_recruiter_benchmark_card_json.py", "--check"],
        cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
