"""W872: benchmark-card Expect strings are live, not stale pins.

Commands 1 and 3 of the 3-command snippet run in seconds; their Expect
strings on all 4 pages must match real output today. Command 2's
"498 passed" is the pinned offline-check subset (footnote, W1368) —
the live collect count is pinned separately by update_benchmark_counts.
"""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "proof-matrix.html", "eval-reproduction-guide.html",
         "recruiter-pack.html")


def _run(args, timeout=180):
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True,
                          timeout=timeout)


def test_command1_summary_matches_expect():
    out = _run([sys.executable, "run_all_benchmarks.py", "--summary"])
    assert "SUMMARY: 3 not-reproducible" in out.stdout
    assert "14 reproduced" in out.stdout
    for name in PAGES:
        page = (ROOT / "site" / name).read_text().replace("&middot;", "·")
        assert "SUMMARY: 3 not-reproducible · 14 reproduced" in page, name


def test_command3_preflight_matches_expect():
    out = _run([sys.executable, "../build/preflight_publish_audit.py",
                "--dry-run"])
    assert out.returncode == 1, out.returncode
    assert out.stdout.startswith("PREFLIGHT AUDIT:"), out.stdout[:80]
    assert "findings" in out.stdout
    for name in PAGES:
        assert "PREFLIGHT AUDIT: findings listed (exit 1 = scrub needed)" in \
            (ROOT / "site" / name).read_text(), name


def test_footnote_collect_count_in_sync():
    out = _run([sys.executable, "ops/update_benchmark_counts.py", "--check"])
    assert out.returncode == 0, out.stdout + out.stderr
    assert "IN SYNC" in out.stdout
