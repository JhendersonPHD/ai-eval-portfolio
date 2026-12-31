"""Wave 274: tools/benchmark_card.py — drift checker for the 4 recruiter
benchmark cards. Fixture-driven (tmp_path) plus one live-site agreement
check; absolute counts are pinned in test_benchmark_card_w1394.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import benchmark_card  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGES = benchmark_card.PAGES

_SNIPPET = ('python3 run_all_benchmarks.py --summary&#10;pytest -q &amp;&amp; '
            'pytest -q matcher-bench/tests&#10;python3 ../build/preflight_publish_audit.py --dry-run')


def _page(expect=498, tests="5,518", matcher=5, snippet=_SNIPPET):
    return (f'<p>Expect: <code>{expect} passed (0 failed, 0 network calls)</code></p>'
            f'<p>Footnote: bare pytest collects {tests} in tests/ + {matcher} in matcher-bench/tests</p>'
            f'<button data-copy-cmd="{snippet}">Copy</button>')


def _write_tree(tmp_path, pages):
    site = tmp_path / "site"
    site.mkdir()
    for name, text in pages.items():
        (site / name).write_text(text)
    return tmp_path


def test_aligned_fixtures_pass(tmp_path):
    root = _write_tree(tmp_path, {name: _page() for name in PAGES})
    result = benchmark_card.check_pages(root)
    assert result["problems"] == []
    assert benchmark_card.main(["--root", str(root)]) == 0


def test_footnote_count_drift_fails(tmp_path):
    pages = {name: _page() for name in PAGES}
    pages["index.html"] = _page(tests="5,514")
    root = _write_tree(tmp_path, pages)
    result = benchmark_card.check_pages(root)
    assert any("footnote_tests drift" in p for p in result["problems"])
    assert benchmark_card.main(["--root", str(root)]) == 1


def test_missing_page_and_field_reported(tmp_path):
    pages = {name: _page() for name in PAGES[:3]}
    pages["proof-matrix.html"] = "<p>no card here</p>"
    root = _write_tree(tmp_path, pages)
    result = benchmark_card.check_pages(root)
    assert any("recruiter-pack.html: missing file" in p for p in result["problems"])
    assert any("proof-matrix.html: missing expect_passed" in p for p in result["problems"])


def test_live_site_cards_agree():
    result = benchmark_card.check_pages(ROOT)
    assert result["problems"] == []
    assert benchmark_card.main(["--root", str(ROOT)]) == 0
