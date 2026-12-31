"""W1586: sitemap.xml + site-search-index.js cover every live top-level HTML page."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
NAMED = ["llm-serving-roofline-lab.html", "agent-eval-forensics-lab.html", "eval-tier-cards.html"]


def _pages() -> set[str]:
    return {p.name for p in SITE.glob("*.html")}


def _sitemap_locs() -> list[str]:
    return [u.text for u in ET.parse(SITE / "sitemap.xml").getroot().iter()
            if u.tag.endswith("loc")]


def _index() -> dict:
    raw = (SITE / "site-search-index.js").read_text(encoding="utf-8")
    return json.loads(raw[raw.index("{"):].rstrip().rstrip(";"))


def test_sitemap_covers_all_pages_except_root():
    locs = _sitemap_locs()
    assert len(locs) == len(set(locs)), "duplicate sitemap locs"
    covered = {loc.rsplit("/", 1)[-1] for loc in locs}
    # index.html is the root document (no self-loc, pre-existing convention).
    assert _pages() - {"index.html"} <= covered


def test_search_index_covers_all_pages_and_count_matches():
    doc = _index()
    assert doc["count"] == len(doc["entries"])
    hrefs = {e["href"] for e in doc["entries"]}
    assert _pages() <= hrefs
    assert all(e["title"] and e["summary"] for e in doc["entries"])


def test_named_labs_and_tier_cards_in_both():
    locs = {loc.rsplit("/", 1)[-1] for loc in _sitemap_locs()}
    hrefs = {e["href"] for e in _index()["entries"]}
    for name in NAMED:
        assert name in locs, f"{name} missing from sitemap"
        assert name in hrefs, f"{name} missing from search index"
