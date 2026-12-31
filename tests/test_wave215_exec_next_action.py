"""Wave 215 — remaining exec-summaries get the Next: action line; lab tables use .bro-table-scroll."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["dom-action-replay-validator.html", "grounding-pareto-frontier.html",
         "live-search-eval-explainer.html"]

def _exec(page: str) -> str:
    m = re.search(r'<section[^>]*class="exec-summary".*?</section>',
                  (ROOT / "site" / page).read_text(encoding="utf-8"), re.S)
    assert m, page
    return m.group(0)

def test_remaining_exec_summaries_have_next_links():
    for page in PAGES:
        block = _exec(page)
        assert "<strong>Next:</strong>" in block, page
        assert 'href="eval-reproduction-guide.html"' in block, page
        assert 'href="proof-matrix.html"' in block, page
        assert "GlassThorn" not in block and "192.168" not in block, page

def test_every_exec_summary_site_wide_has_next():
    for p in (ROOT / "site").glob("*.html"):
        h = p.read_text(encoding="utf-8", errors="ignore")
        if 'class="exec-summary"' in h:
            m = re.search(r'<section[^>]*class="exec-summary".*?</section>', h, re.S)
            assert m and ("<strong>Next:</strong>" in m.group(0) or "Start with" in m.group(0)), p.name

def test_lab_tables_use_bro_scroll_wrapper():
    h = (ROOT / "site" / "benchmark-repro-oss-lab.html").read_text(encoding="utf-8")
    assert 'class="bro-table-scroll"' in h
