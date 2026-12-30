"""W889: standalone recruiter-benchmark-card.html carries the same collect-count
footnote as the four audit-90s pages, and the updater (not just the checker)
syncs it. The checker stays region-scoped to audit-90s pages; the standalone
page has no audit-90s region, so its parity is pinned here on the whole page."""
import importlib.util, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNT_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")
FOUR = ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
        "site/eval-reproduction-guide.html"]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _footnote(rel):
    m = COUNT_RE.search((ROOT / rel).read_text(encoding="utf-8"))
    assert m, f"no collect-count footnote in {rel}"
    return m.groups()


def test_updater_covers_standalone_card():
    updater = _load("updater_w889", "ops/update_benchmark_counts.py")
    assert "site/recruiter-benchmark-card.html" in updater.PAGES
    assert set(FOUR) <= set(updater.PAGES)


def test_standalone_footnote_matches_four_pages():
    standalone = _footnote("site/recruiter-benchmark-card.html")
    for page in FOUR:
        assert _footnote(page) == standalone, page

def test_standalone_expect_and_commands_match():
    import html as _html
    text = _html.unescape((ROOT / "site/recruiter-benchmark-card.html").read_text(encoding="utf-8"))
    assert "SUMMARY: 3 not-reproducible · 14 reproduced" in text
    assert "498 passed (0 failed, 0 network calls)" in text
    for cmd in ("python3 run_all_benchmarks.py --summary",
               "pytest -q && pytest -q matcher-bench/tests",
               "python3 ../build/preflight_publish_audit.py --dry-run"):
        assert cmd in text, cmd
