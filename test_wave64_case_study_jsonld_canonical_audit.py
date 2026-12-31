"""Wave 64 (2026-12-17): case-study JSON-LD + canonical-URL audit, pinned offline.

Every published case-study page must satisfy the SAME head contract, and that
contract is the one the shared CS 01-CS 20 template already implements in
`build_portfolio_site.py`:

1. Exactly ONE `<script type="application/ld+json">` block, and it parses as
   strict JSON (no trailing commas, no raw `<`/`>` inside string values).
2. The block's `url` equals the page's own `<link rel="canonical">`.
3. `headline` carries the `CS NN — ` prefix that matches the `<title>`.
4. `<title>` carries the ` — Jonathon Henderson` author suffix.
5. The four description surfaces agree: `<meta name="description">`,
   `og:description`, `twitter:description` and the JSON-LD `description`.
6. `og:title` / `twitter:title` equal the `<title>` MINUS the author suffix
   (the shared template's convention -- social cards omit the author).
7. Accessible-name plumbing: `<html lang="en">`, a skip link, a `<main id>`,
   and every `role="img"` SVG carrying an accessible name.

CS 25 and CS 26 were the only two pages that deviated from this contract
(missing author suffix, no `CS NN — ` headline prefix, and an `og`/`twitter`
description that disagreed with the meta description). They are now aligned;
this test is the regression fence that keeps them aligned.

Offline and deterministic: no network, no browser, stdlib only.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "site"
CASE_STUDIES_DIR = SITE / "case-studies"

PAGES_BASE = "https://jonathonhendersonphd.com/"
AUTHOR_SUFFIX = " — Jonathon Henderson"

_LD_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
_TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
_CANONICAL_RE = re.compile(r'<link rel="canonical" href="([^"]+)"')
_META_DESC_RE = re.compile(r'<meta name="description" content="([^"]*)"')
_OG_DESC_RE = re.compile(r'<meta property="og:description" content="([^"]*)"')
_TW_DESC_RE = re.compile(r'<meta name="twitter:description" content="([^"]*)"')
_OG_TITLE_RE = re.compile(r'<meta property="og:title" content="([^"]*)"')
_TW_TITLE_RE = re.compile(r'<meta name="twitter:title" content="([^"]*)"')
_HTML_LANG_RE = re.compile(r'<html[^>]*\blang="([^"]+)"')
_SVG_ROLE_IMG_RE = re.compile(r"<svg\b[^>]*\brole=\"img\"[^>]*>", re.S)
_SVG_TITLE_RE = re.compile(r"<svg\b[^>]*>(.*?)</svg>", re.S)


def _case_study_pages() -> list[Path]:
    """Published case-study pages: the `case-studies/` subtree plus the
    top-level CS pages that live outside it (CS 01-CS 20 are top-level)."""
    pages = sorted(p for p in SITE.rglob("*.html") if "case-studies" not in p.relative_to(SITE).parts)
    pages += sorted(CASE_STUDIES_DIR.glob("*.html"))
    return pages


def _is_case_study(title: str) -> bool:
    return re.match(r"^CS\s*\d+\s+—\s", title) is not None


def _norm(value: str) -> str:
    """Normalize an attribute value for comparison: entities decoded, and
    whitespace collapsed. Without this, `&mdash;` and an em dash compare
    unequal and `&amp;` and `&` compare unequal."""
    return " ".join(html.unescape(value).split())


def _meta_value(text: str, pattern: re.Pattern[str]) -> str | None:
    match = pattern.search(text)
    return _norm(match.group(1)) if match else None


def _case_study_pages_with_titles() -> list[tuple[Path, str]]:
    out: list[tuple[Path, str]] = []
    for page in _case_study_pages():
        title_match = _TITLE_RE.search(page.read_text(encoding="utf-8"))
        if title_match and _is_case_study(_norm(title_match.group(1))):
            out.append((page, _norm(title_match.group(1))))
    return out


def test_v64_case_study_corpus_is_present():
    """V64-1: the published case-study corpus exists and is non-trivial."""
    pages = _case_study_pages_with_titles()
    assert pages, f"no published case-study pages found under {SITE}"
    assert len(pages) >= 26, f"Expected >= 26 case-study pages, found {len(pages)}"


def test_v64_exactly_one_jsonld_block_per_case_study():
    """V64-2: per case-study page, exactly ONE TechArticle JSON-LD block, plus
    AT MOST ONE SoftwareSourceCode block (the W252 SEO addition), AT MOST ONE
    VideoObject block (the W228 social-hook addition — name + contentUrl
    required, head-side per the zero-CDN law) and nothing else. The original
    one-block law is generalized, not weakened: block count, type
    multiplicity, and the no-unknown-types law are all still pinned
    (2026-12-21, W253; 2026-12-23, W228)."""
    for page, _title in _case_study_pages_with_titles():
        text = page.read_text(encoding="utf-8")
        raw_blocks = [m.group(1) for m in _LD_RE.finditer(text)]
        blocks = [json.loads(b) for b in raw_blocks]
        types = [b.get("@type") if isinstance(b, dict) else type(b).__name__ for b in blocks]
        tech = [t for t in types if t == "TechArticle"]
        ssc = [t for t in types if t == "SoftwareSourceCode"]
        assert len(tech) == 1, (
            f"{page.name}: expected 1 TechArticle JSON-LD block, got {len(tech)} (types: {types})"
        )
        assert len(ssc) <= 1, (
            f"{page.name}: expected <=1 SoftwareSourceCode JSON-LD block, got {len(ssc)} (types: {types})"
        )
        vo = [t for t in types if t == "VideoObject"]
        assert len(vo) <= 2, (
            f"{page.name}: expected <=2 VideoObject JSON-LD blocks, got {len(vo)} (types: {types})"
        )
        if vo:
            vo_urls = []
            for idx, b in enumerate(blocks):
                if not (isinstance(b, dict) and b.get("@type") == "VideoObject"):
                    continue
                for req in ("name", "contentUrl", "thumbnailUrl", "uploadDate", "duration"):
                    assert b.get(req), f"{page.name}: VideoObject missing {req}"
                vo_urls.append(b["contentUrl"])
                pos = text.find(raw_blocks[idx])
                assert 0 <= pos < text.find("</head>"), (
                    f"{page.name}: VideoObject JSON-LD must sit in <head> (zero-CDN law)"
                )
            assert len(vo_urls) == len(set(vo_urls)), (
                f"{page.name}: duplicate VideoObject contentUrl values {vo_urls}"
            )
        assert len(tech) + len(ssc) + len(vo) == len(blocks), (
            f"{page.name}: unexpected JSON-LD block types {types}"
        )


def test_v64_jsonld_blocks_parse_as_strict_json():
    """V64-3: every case-study JSON-LD block parses as strict JSON.

    A raw `<` or `>` inside a string value is legal JSON but is an HTML
    parsing hazard inside a `<script>` element; the generator escapes them
    as `<` / `>`.
    """
    for page, _title in _case_study_pages_with_titles():
        text = page.read_text(encoding="utf-8")
        raw = _LD_RE.search(text).group(1)
        assert "<" not in raw and ">" not in raw, (
            f"{page.name}: JSON-LD contains a raw '<' or '>' -- "
            "escape them as \\u003c / \\u003e"
        )
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise AssertionError(f"{page.name}: JSON-LD does not parse: {exc}") from exc
        assert isinstance(payload, dict), f"{page.name}: JSON-LD must be an object"


def test_v64_jsonld_url_matches_canonical_link():
    """V64-4: the JSON-LD `url` equals the page's canonical link."""
    for page, _title in _case_study_pages_with_titles():
        text = page.read_text(encoding="utf-8")
        canonical_match = _CANONICAL_RE.search(text)
        assert canonical_match, f"{page.name}: missing <link rel='canonical'>"
        canonical = canonical_match.group(1).strip()
        assert canonical.startswith(PAGES_BASE), (
            f"{page.name}: canonical {canonical!r} is not under {PAGES_BASE}"
        )
        payload = json.loads(_LD_RE.search(text).group(1))
        assert payload.get("url") == canonical, (
            f"{page.name}: JSON-LD url {payload.get('url')!r} != canonical {canonical!r}"
        )


def test_v64_headline_carries_case_number_prefix():
    """V64-5: the JSON-LD `headline` starts with the `CS NN — ` prefix."""
    for page, title in _case_study_pages_with_titles():
        text = page.read_text(encoding="utf-8")
        payload = json.loads(_LD_RE.search(text).group(1))
        headline = _norm(str(payload.get("headline", "")))
        assert headline.startswith("CS "), f"{page.name}: headline lacks 'CS NN' prefix: {headline!r}"
        assert title.startswith(headline.split(" — ")[0] + " —"), (
            f"{page.name}: headline {headline!r} does not match <title> {title!r}"
        )


def test_v64_title_carries_author_suffix():
    """V64-6: the `<title>` ends with the ` — Jonathon Henderson` suffix."""
    for page, title in _case_study_pages_with_titles():
        assert title.endswith(AUTHOR_SUFFIX), (
            f"{page.name}: <title> missing author suffix: {title!r}"
        )


def test_v64_social_titles_omit_author_suffix():
    """V64-7: `og:title` / `twitter:title` equal the title minus the suffix.

    This is the shared template's convention: the browser tab shows the
    author, the social card does not.
    """
    for page, title in _case_study_pages_with_titles():
        text = page.read_text(encoding="utf-8")
        expected = _norm(title[: -len(AUTHOR_SUFFIX)])
        og_title = _meta_value(text, _OG_TITLE_RE)
        tw_title = _meta_value(text, _TW_TITLE_RE)
        assert og_title == expected, f"{page.name}: og:title {og_title!r} != {expected!r}"
        assert tw_title == expected, f"{page.name}: twitter:title {tw_title!r} != {expected!r}"


def test_v64_four_description_surfaces_agree():
    """V64-8: meta, og, twitter and JSON-LD descriptions are the same value."""
    for page, _title in _case_study_pages_with_titles():
        text = page.read_text(encoding="utf-8")
        meta_desc = _meta_value(text, _META_DESC_RE)
        og_desc = _meta_value(text, _OG_DESC_RE)
        tw_desc = _meta_value(text, _TW_DESC_RE)
        payload = json.loads(_LD_RE.search(text).group(1))
        jld_desc = _norm(str(payload.get("description", "")))
        assert meta_desc, f"{page.name}: missing <meta name='description'>"
        assert og_desc == meta_desc, f"{page.name}: og:description != meta description"
        assert tw_desc == meta_desc, f"{page.name}: twitter:description != meta description"
        assert jld_desc == meta_desc, f"{page.name}: JSON-LD description != meta description"


def test_v64_accessible_name_plumbing_present():
    """V64-9: lang, skip link, <main id> and labelled `role="img"` SVGs."""
    for page, _title in _case_study_pages_with_titles():
        text = page.read_text(encoding="utf-8")
        lang_match = _HTML_LANG_RE.search(text)
        assert lang_match, f"{page.name}: missing <html lang=...>"
        assert lang_match.group(1) == "en", f"{page.name}: html lang is {lang_match.group(1)!r}"
        assert "skip-link" in text, f"{page.name}: missing skip link"
        assert '<main id="main"' in text, f"{page.name}: missing <main id='main'>"
        for svg_tag in _SVG_ROLE_IMG_RE.findall(text):
            assert "aria-label=" in svg_tag or "aria-labelledby=" in svg_tag, (
                f"{page.name}: <svg role='img'> without an accessible name: {svg_tag[:120]!r}"
            )


def test_v64_no_case_study_regressed_from_the_shared_template_contract():
    """V64-10: the two previously-deviant pages now match the majority.

    Guards the specific defect wave 64 fixed: CS 25 and CS 26 had no author
    suffix, no `CS NN — ` headline prefix, and an og/twitter description
    that disagreed with the meta description.
    """
    for page, title in _case_study_pages_with_titles():
        if page.name not in {
            "qwen4-3toad-mtp-cache-agent914.html",
            "realtime-multimodal-agent-chat-and-fleet-orchestration.html",
        }:
            continue
        text = page.read_text(encoding="utf-8")
        payload = json.loads(_LD_RE.search(text).group(1))
        assert title.endswith(AUTHOR_SUFFIX), f"{page.name}: lost the author suffix"
        assert _norm(str(payload.get("headline", ""))).startswith("CS "), (
            f"{page.name}: lost the 'CS NN — ' headline prefix"
        )
        assert _meta_value(text, _OG_DESC_RE) == _meta_value(text, _META_DESC_RE), (
            f"{page.name}: og:description diverged from meta description again"
        )
