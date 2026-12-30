"""W892: five-way benchmark-card lockstep — updater, checker, standalone.

Pins the whole set in one place: updater.PAGES covers exactly the checker's
four audit-90s pages plus the standalone card; check_root is clean with no
live injection; injecting the stamped count as live stays clean; injecting a
different live count flags every one of the five pages stale.
"""
import importlib.util, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STANDALONE = "site/recruiter-benchmark-card.html"


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = _load("checker_w892", "scripts/check_benchmark_card.py")
updater = _load("updater_w892", "ops/update_benchmark_counts.py")


def test_updater_covers_checker_pages_plus_standalone():
    assert updater.PAGES == checker.PAGES + [STANDALONE]


def test_check_root_clean_without_live():
    results = checker.check_root(ROOT)
    assert set(results) == set(checker.PAGES) | {STANDALONE}
    assert all(v == [] for v in results.values()), results


def test_check_root_clean_with_stamped_live():
    m = checker.COUNT_RE.search((ROOT / "site/index.html").read_text(encoding="utf-8"))
    assert m, "no stamped collect-count on index"
    live = (int(m.group(1).replace(",", "")), int(m.group(2)))
    results = checker.check_root(ROOT, live=live)
    assert all(v == [] for v in results.values()), results


def test_check_root_flags_all_five_when_live_differs():
    results = checker.check_root(ROOT, live=(999999, 5))
    assert set(results) == set(checker.PAGES) | {STANDALONE}
    for page, issues in results.items():
        assert any("is stale" in i for i in issues), (page, issues)
