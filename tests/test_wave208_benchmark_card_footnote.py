"""Wave 208 — 498 is a pinned subset, not the bare pytest -q total.

`pytest --collect-only -q tests/` collects over five thousand tests (5,208
measured 2026-12-30) and
`pytest -q matcher-bench/tests` collects 5. All four audit-90s cards must
say so, dated, with the third command's ../build/ path explained.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]

def _card(html: str) -> str:
    start = html.find('id="audit-90s"')
    assert start >= 0
    end = html.find("</section>", start)
    return html[start:end if end >= 0 else start + 8000]

def test_all_cards_scope_498_with_measured_counts():
    for page in PAGES:
        card = _card((ROOT / page).read_text(encoding="utf-8"))
        assert "pinned offline-check subset" in card, page
        assert re.search(r"\(\d{1,2},\d{3} in tests/ \+ 5 in matcher-bench/tests", card), page
        assert "5 in matcher-bench/tests" in card, page
        assert re.search(r"measured 2026-12-\d\d", card), page
        assert "script lives in ../build/" in card, page
        assert "498 passed (0 failed, 0 network calls)" in card, page

def test_footnoted_cards_have_no_l2_leak():
    for page in PAGES:
        card = _card((ROOT / page).read_text(encoding="utf-8"))
        assert "GlassThorn" not in card, page
        assert "192.168" not in card, page
