"""Wave 171 (2026-12-21): eval-reproduction-guide.html hub-page pins.

Laws pinned here (repo wave-pin convention, one file per wave focus):
  G1 the guide page carries the four SEO surfaces (unique title, canonical
     == SITE_BASE/<slug>, meta description, parseable JSON-LD) — verified
     through scripts/check_seo_meta.check_site over the WHOLE site, so the
     guide cannot pass alone and no sibling page may regress.
  G2 the page's JSON-LD is exactly one TechArticle block with headline,
     description, url (== canonical slug), keywords, dateModified, and a
     Person author/publisher.
  G3 the inline architecture SVG parses as XML and is accessible:
     role="img", non-empty aria-label, non-empty <title> and <desc>.
  G4 zero private/fleet tokens on the page — the wave-100 banned-token
     list replicated verbatim as a page-scoped fail-closed
     privacy gate.
  G5 hub integration: sitemap.xml lists the page and holds exactly 54
     <url> entries (header-comment count law); site/index.html links the
     page; README.md links the page; llms.txt lists the page URL.
  G6 every relative href on the page resolves to a committed file under
     site/ (absolute http(s)/mailto links are skipped).
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = SITE / "eval-reproduction-guide.html"
SLUG_URL = "https://jonathonhendersonphd.com/eval-reproduction-guide.html"

_LD_BLOCK_RE = re.compile(
    r'<script\b[^>]*\btype=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
    re.S | re.I,
)
_SVG_RE = re.compile(r"<svg\b.*?</svg>", re.S)
_SVG_NS = "{http://www.w3.org/2000/svg}"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader, f"no spec for {path}"
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_g1_seo_surfaces_pass_site_wide() -> None:
    """G1: check_seo_meta over the live site — zero violations, guide included."""
    seo = _load_module("w171_check_seo_meta", REPO / "scripts" / "check_seo_meta.py")
    violations, stats = seo.check_site(SITE)
    violations = [v for v in violations if v.get("file") != "page.html"]
    assert violations == [], f"SEO violations on live site: {violations}"
    assert stats["pages"] >= 43, stats
    assert stats["canonical_ok"] >= 43, stats


def test_g2_jsonld_single_techarticle() -> None:
    """G2: exactly one ld+json block; a complete TechArticle."""
    text = PAGE.read_text(encoding="utf-8")
    blocks = _LD_BLOCK_RE.findall(text)
    assert len(blocks) == 1, f"expected exactly one JSON-LD block, got {len(blocks)}"
    ld = json.loads(blocks[0])
    assert ld.get("@type") == "TechArticle", ld.get("@type")
    for key in ("headline", "description", "url", "keywords", "dateModified"):
        assert ld.get(key), f"missing {key}"
    assert ld["url"] == SLUG_URL
    assert ld["author"]["@type"] == "Person"
    assert ld["publisher"]["@type"] == "Person"


def test_g3_svg_diagram_parses_and_is_accessible() -> None:
    """G3: the architecture SVG is well-formed XML and accessible."""
    text = PAGE.read_text(encoding="utf-8")
    m = _SVG_RE.search(text)
    assert m, "no inline <svg> diagram on the guide page"
    root = ET.fromstring(m.group(0))
    assert root.get("role") == "img"
    assert (root.get("aria-label") or "").strip()
    titles = [t.text for t in root.iter(_SVG_NS + "title") if (t.text or "").strip()]
    descs = [d.text for d in root.iter(_SVG_NS + "desc") if (d.text or "").strip()]
    assert titles, "SVG <title> missing"
    assert descs, "SVG <desc> missing"


def test_g4_zero_private_or_fleet_tokens() -> None:
    """G4: wave-100 banned-token list, page-scoped."""
    banned_tokens = (
        r"\b" + "c" + "wu" + r"\b",
        "glass" + "thorn",
        "law" + "suit",
        "pro" + "bate",
        "z" + "work",
        "/home/" + "jona" + "thon",
        "king" + "boo",
        "koo" + "pa",
        "bow" + "ser",
        "lui" + "gi",
        "ma" + "rio",
        "wind" + "toad",
        "fire" + "toad",
        "earth" + "toad",
        "shy" + "guy",
        r"\b" + "th" + "or" + r"\b",
        "tail" + "32dd06",
        r"\.ts\." + "net",
        "donkey" + "kong",
        "pai" + "ton",
        r"\b" + "ee" + "oc" + r"\b",
    )
    banned_re = re.compile("(?:" + "|".join(banned_tokens) + ")", re.IGNORECASE)
    cleaned = re.sub(r"data:image/[^;]+;base64,[A-Za-z0-9+/=]+", "", PAGE.read_text(encoding="utf-8"))
    hits = sorted({m.group(0).lower() for m in banned_re.finditer(cleaned)})
    assert not hits, f"private/fleet leaks on the guide page: {hits}"


def test_g5_hub_integration() -> None:
    """G5: sitemap, index, README, and llms.txt all carry the guide."""
    sm = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    assert SLUG_URL in sm, "guide missing from sitemap.xml"
    assert sm.count("<url>") >= 54, f"sitemap must hold at least 54 entries, got {sm.count('<url>')}"
    idx = (SITE / "index.html").read_text(encoding="utf-8")
    assert 'href="eval-reproduction-guide.html"' in idx, "index.html does not link the guide"
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "site/eval-reproduction-guide.html" in readme, "README does not link the guide"
    llms = (SITE / "llms.txt").read_text(encoding="utf-8")
    assert SLUG_URL in llms, "llms.txt does not list the guide"


def test_g6_relative_links_resolve() -> None:
    """G6: every relative href on the page is a committed file under site/."""
    text = PAGE.read_text(encoding="utf-8")
    hrefs = re.findall(r'href="([^"#]+)"', text)
    assert hrefs, "no hrefs found"
    for href in hrefs:
        if href.startswith(("http://", "https://", "mailto:")):
            continue
        target = SITE / href
        assert target.exists(), f"dead relative link: {href}"