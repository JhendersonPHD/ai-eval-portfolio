"""Wave 271 — Q#144 air-gap scrub: site HTML/MD/oss-tools clean, links resolve,
video posters present. HTML audit skips JS template literals and query strings."""
import json
import re
import urllib.parse
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
LEAKS = [r"GlassThorn", r"192\.168", r"\bZWork\b", r"\bProbate\b",
         r"/home/jonathon", r"10\.0\.", r"172\.16\."]


def _text_pages():
    for p in sorted(SITE.rglob("*")):
        if p.is_file() and p.suffix in (".html", ".md"):
            yield p


def test_site_text_has_no_internal_leaks():
    bad = []
    for p in _text_pages():
        text = p.read_text(errors="ignore")
        for pat in LEAKS:
            if re.search(pat, text):
                bad.append((str(p.relative_to(SITE)), pat))
    assert not bad, bad[:5]


def test_html_internal_links_resolve():
    bad = []
    for p in sorted(SITE.rglob("*.html")):
        text = p.read_text(errors="ignore")
        for href in re.findall(r'(?:href|src)="([^"#?]+)(?:[?#][^"]*)?"', text):
            if href.startswith(("http", "//", "#", "mailto:", "data:", "tel:")) or not href:
                continue
            if "'" in href or "+" in href:  # JS template literal, not a static link
                continue
            if not (p.parent / urllib.parse.unquote(href)).resolve().exists():
                bad.append((str(p.relative_to(SITE)), href))
    assert not bad, bad[:5]


def test_md_internal_links_resolve():
    bad = []
    for p in sorted(SITE.rglob("*.md")):
        text = p.read_text(errors="ignore")
        for href in re.findall(r"\]\(([^)#?]+)(?:[?#][^)]*)?\)", text):
            if href.startswith(("http", "//", "#", "mailto:")) or not href:
                continue
            if not (p.parent / urllib.parse.unquote(href)).resolve().exists():
                bad.append((str(p.relative_to(SITE)), href))
    assert not bad, bad[:5]


def test_video_posters_present():
    bad = []
    for p in sorted(SITE.rglob("*.html")):
        text = p.read_text(errors="ignore")
        for m in re.finditer(r"<video\b[^>]*>", text):
            if "poster=" not in m.group(0) and 'data-js-managed' not in m.group(0):
                bad.append((str(p.relative_to(SITE)), m.group(0)[:100]))
    manifest = json.loads((SITE / "media" / "videos" / "manifest.json").read_text())
    for entry in manifest:
        if not (SITE / "media" / "videos" / entry["poster"]).exists():
            bad.append((f"manifest:{entry['slug']}", entry["poster"]))
    assert not bad, bad[:5]
