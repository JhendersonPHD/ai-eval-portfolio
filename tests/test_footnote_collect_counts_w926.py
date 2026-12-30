"""W926: audit-90s footnote collect counts match live --collect-only."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_footnote_collect_counts as m  # noqa: E402


def test_site_footnotes_aligned():
    assert m.check(ROOT) == []


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, "scripts/check_footnote_collect_counts.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert "FOOTNOTE_COUNTS_OK" in r.stdout


def test_stale_claim_flagged(tmp_path):
    for name in m.PAGES:
        d = tmp_path / "site"
        d.mkdir(exist_ok=True)
        (d / name).write_text(
            "Footnote: collects more (1 in tests/ + 5 in matcher-bench/tests, "
            "measured 2026-12-30)")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("def test_a(): pass\n")
    (tmp_path / "matcher-bench" / "tests").mkdir(parents=True)
    (tmp_path / "matcher-bench" / "tests" / "test_b.py").write_text(
        "def test_b(): pass\n")
    issues = m.check(tmp_path)
    assert len(issues) == len(m.PAGES)
    assert "claims 1 + 5" in issues[0] and "live is 1 + 1" in issues[0]


def test_no_claim_no_issue(tmp_path):
    for name in m.PAGES:
        d = tmp_path / "site"
        d.mkdir(exist_ok=True)
        (d / name).write_text("no footnote here")
    (tmp_path / "tests").mkdir()
    (tmp_path / "matcher-bench" / "tests").mkdir(parents=True)
    assert m.check(tmp_path) == []
