"""Wave 226: every visible <pre> matches a copy button, combined copy joins
them in order, and the matcher-bench count is derived like tests/ (not
hardcoded 5). Live collect re-verified 2026-12-30: SUMMARY 3/14."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]

_spec = importlib.util.spec_from_file_location(
    "w226_updater", ROOT / "ops" / "update_benchmark_counts.py")
updater = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(updater)

_spec2 = importlib.util.spec_from_file_location(
    "w226_checker", ROOT / "scripts" / "check_benchmark_card.py")
checker = importlib.util.module_from_spec(_spec2)
_spec2.loader.exec_module(checker)


def test_all_four_cards_aligned():
    results = checker.check_root(ROOT)
    assert results == {page: [] for page in PAGES}, results


def test_sync_replaces_matcher_count_too():
    text = "collects more (5,228 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)"
    out = updater.sync_text(text, "5,233", "7")
    assert "5,233 in tests/ + 7 in matcher-bench/tests, measured 2026-12-30" in out
    # matcher omitted -> preserved (back-compat with W536 callers)
    assert updater.sync_text(text, "5,233") == (
        "collects more (5,233 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)")


def test_checker_catches_drift_in_first_pre():
    good = (ROOT / "site/index.html").read_text(encoding="utf-8")
    issues, _ = checker.check_page(good.replace("run_all_benchmarks.py --summary", "run_all_benchmarks.py", 1))
    assert issues
