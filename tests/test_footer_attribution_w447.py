"""Wave 447: footer & attribution consistency across the four
showcase pages (index, roofline lab, forensics lab, eval-tier-cards).

Every page must carry a <footer> with Jonathon Henderson attribution,
link the OSS Tools hub, and (except index itself) link Portfolio Home.
All footer hrefs must resolve to files on disk. Footer copy is clean:
no consulting / SOW / L2 terms.
"""

import re
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"
PAGES = {
    "index": SITE / "index.html",
    "roofline": SITE / "llm-serving-roofline-lab.html",
    "forensics": SITE / "agent-eval-forensics-lab.html",
    "tier-cards": SITE / "eval-tier-cards.html",
}
FOOTER_BANNED = ["consulting", "sow", "glassthorn", "l2", "fleet", "probate", "cwu"]


class _FooterParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_footer = False
        self.links = []
        self.text_parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "footer":
            self.in_footer = True
        if self.in_footer and tag == "a":
            self.links.append(dict(attrs).get("href", ""))

    def handle_endtag(self, tag):
        if tag == "footer":
            self.in_footer = False

    def handle_data(self, data):
        if self.in_footer and data.strip():
            self.text_parts.append(data.strip())


def _footer(page: Path):
    parser = _FooterParser()
    parser.feed(page.read_text(encoding="utf-8"))
    return parser


def test_every_page_has_attributed_footer():
    for name, page in PAGES.items():
        footer = _footer(page)
        assert footer.links, f"{name}: footer has no links"
        text = " ".join(footer.text_parts)
        assert "Jonathon Henderson" in text, f"{name}: no attribution"
        assert "AI Evaluation" in text, f"{name}: no role line"


def test_core_footer_links_present_and_resolve():
    for name, page in PAGES.items():
        footer = _footer(page)
        assert "oss-tools-hub.html" in footer.links, f"{name}: no OSS Tools link"
        if name != "index":
            assert "index.html" in footer.links, f"{name}: no Portfolio Home link"
        for href in footer.links:
            if href.startswith(("http", "#", "mailto:")):
                continue
            assert (SITE / href).is_file(), f"{name}: footer link {href} missing"


def test_footer_copy_clean_no_consulting_terms():
    for name, page in PAGES.items():
        text = " ".join(_footer(page).text_parts).lower()
        for term in FOOTER_BANNED:
            assert not re.search(rf"\b{term}\b", text), f"{name}: {term}"
