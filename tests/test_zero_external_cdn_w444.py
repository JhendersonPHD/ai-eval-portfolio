"""Wave 444: zero-external-CDN policy for the four showcase pages.

index.html, the roofline lab, the forensics lab, and eval-tier-cards
must load zero remote resources: no remote <script>, <link> (except
canonical), <img>, <iframe>, <source>, or <embed>; no CSS @import or
remote url(); no JS fetch/import/src assignment to an absolute URL.
Anchor hrefs (navigation only) and the canonical link are allowed.
"""

import re
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PAGES = [
    REPO / "site" / "index.html",
    REPO / "site" / "llm-serving-roofline-lab.html",
    REPO / "site" / "agent-eval-forensics-lab.html",
    REPO / "site" / "eval-tier-cards.html",
]
CSS_FILES = [
    REPO / "site" / "llm-serving-roofline-lab.css",
    REPO / "site" / "agent-eval-forensics-lab.css",
    REPO / "site" / "site-search.css",
]
JS_FILES = [
    REPO / "site" / "llm-serving-roofline-lab.js",
    REPO / "site" / "agent-eval-forensics-lab.js",
]
RESOURCE_TAGS = {"script", "img", "iframe", "source", "video", "audio", "embed"}


class _ResourceScanner(HTMLParser):
    def __init__(self):
        super().__init__()
        self.remote = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            return  # canonical is metadata, not a loaded resource
        if tag in RESOURCE_TAGS or tag == "link":
            for attr in ("src", "href"):
                value = attrs.get(attr, "")
                if value.startswith(("http://", "https://", "//")):
                    self.remote.append(f"{tag}[{attr}]={value}")


def _is_remote(value: str) -> bool:
    return value.startswith(("http://", "https://", "//"))


def test_pages_load_zero_remote_resources():
    for page in PAGES:
        scanner = _ResourceScanner()
        scanner.feed(page.read_text(encoding="utf-8"))
        assert not scanner.remote, f"{page.name}: {scanner.remote}"


def test_pages_have_canonical_and_no_remote_font_hints():
    for page in PAGES:
        text = page.read_text(encoding="utf-8")
        assert '<link rel="canonical"' in text, page.name
        assert "fonts.googleapis" not in text and "fonts.gstatic" not in text
        assert "preconnect" not in text, page.name  # no hint of a CDN host


def test_css_has_no_imports_or_remote_urls():
    for css in CSS_FILES:
        text = css.read_text(encoding="utf-8")
        assert "@import" not in text, css.name
        assert not re.findall(r"url\(\s*['\"]?https?://", text), css.name


def test_lab_js_fetches_nothing_remote():
    for js in JS_FILES:
        text = js.read_text(encoding="utf-8")
        assert not re.findall(r'fetch\(\s*["\']https?://', text), js.name
        assert not re.findall(r'import\(\s*["\']https?://', text), js.name
        assert not re.findall(r'\.src\s*=\s*["\']https?://', text), js.name
