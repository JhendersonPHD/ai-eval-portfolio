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


def test_grace_absorbs_sibling_growth(tmp_path):
    # W437: a stamp slightly BELOW live (siblings added tests after stamping)
    # is honest and must be GREEN within GRACE; equal-or-above is inflated.
    # Exact equality would red every restamp within minutes.
    d = tmp_path / "site"
    d.mkdir()
    tdir = tmp_path / "tests"
    tdir.mkdir()
    (tmp_path / "matcher-bench" / "tests").mkdir(parents=True)
    for i in range(30):  # fixed live census: 30 in tests/, 1 in matcher
        (tdir / f"test_n{i}.py").write_text("def test_n(): pass\n")
    (tmp_path / "matcher-bench" / "tests" / "test_b.py").write_text(
        "def test_b(): pass\n")
    assert m.collect_count(tmp_path, "tests/") == 30
    for name in m.PAGES:
        (d / name).write_text(
            "Footnote: collects more (10 in tests/ + 1 in matcher-bench/tests, "
            "measured 2026-12-31)")  # 30-10=20, inside GRACE 120
    assert m.check(tmp_path) == []
    assert len(m.check(tmp_path, grace=0)) == len(m.PAGES)  # stale-low at 0
    for name in m.PAGES:
        (d / name).write_text(
            "Footnote: collects more (31 in tests/ + 1 in matcher-bench/tests, "
            "measured 2026-12-31)")  # inflated > live
    assert len(m.check(tmp_path)) == len(m.PAGES)
    for name in m.PAGES:
        (d / name).write_text(
            "Footnote: collects more (200 in tests/ + 9 in matcher-bench/tests, "
            "measured 2026-12-31)")  # far stale-low + inflated matcher
    assert len(m.check(tmp_path)) == len(m.PAGES)
