"""Wave 298: one h1, no level skips, exec-summary before first h2."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_heading_outline import check_page  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_all_site_pages_have_clean_outline():
    for p in sorted((ROOT / "site").glob("*.html")):
        if p.name == "page.html":
            continue
        assert check_page(p.read_text(encoding="utf-8", errors="ignore")) == [], p.name


def test_two_h1_and_skip_flagged():
    assert any("h1 count is 2" in i for i in check_page("<h1>a</h1><h1>b</h1>"))
    assert any("h1 -> h3" in i for i in check_page("<h1>a</h1><h3>b</h3>"))


def test_exec_summary_after_h2_flagged():
    bad = '<h1>a</h1><h2>b</h2><section class="exec-summary"><p>x 1</p></section>'
    assert any("after the first" in i for i in check_page(bad))
    good = '<h1>a</h1><section class="exec-summary"><p>x 1</p></section><h2>b</h2>'
    assert check_page(good) == []
