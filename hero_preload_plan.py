"""Hero (LCP) asset preload planner (pure Python, stdlib only).

Selects ONE LCP candidate poster image from a candidate list and
generates responsive preload descriptors (``<link rel="preload"
as="image" fetchpriority="high">`` with ``imagesrcset`` /
``imagesizes`` when variants exist). One hero only: preloading
several images competes with the actual LCP element. Follows the
site convention from the W214 hero-preload audit: ``.webp`` posters,
``preload`` hint plus ``fetchpriority=high`` (web.dev
preload-critical-assets / Lighthouse prioritize-lcp-image). No I/O,
no network, no ``tools/*_cli.py`` wrapper.

Candidate dicts: ``{url|poster|href, width?, height?, bytes?,
is_hero?, kind?}``. Variants are a list of ``{url, width}`` dicts
on the selected candidate. ``url`` may be relative or absolute
http(s); ``data:`` and other schemes are rejected.
"""
import html
from html.parser import HTMLParser
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/hero-preload-plan/v1"
ALLOWED_EXTENSIONS = (".webp", ".jpg", ".jpeg", ".png", ".avif")
DEFAULT_IMAGESIZES = "(max-width: 768px) 100vw, 1280px"
_URL_KEYS = ("url", "poster", "href")


class HeroError(ValueError):
    pass


def _first_present(mapping, keys):
    for key in keys:
        if mapping.get(key) is not None:
            return mapping[key]
    return None


def _check_url(url, field="url"):
    if not isinstance(url, str) or not url.strip():
        raise HeroError(f"{field} must be a non-empty string")
    url = url.strip()
    parsed = urlparse(url)
    if parsed.scheme and parsed.scheme not in ("http", "https"):
        raise HeroError(f"{field} must be relative or http(s): {url!r}")
    if not url.lower().endswith(ALLOWED_EXTENSIONS):
        raise HeroError(f"{field} must end in {ALLOWED_EXTENSIONS}: {url!r}")
    return url


def _check_positive(value, field):
    if value is not None and (not isinstance(value, int) or isinstance(value, bool)
                              or value <= 0):
        raise HeroError(f"{field} must be a positive int: {value!r}")
    return value


def validate_candidate(candidate):
    """Return a normalized candidate dict or raise HeroError."""
    if not isinstance(candidate, dict):
        raise HeroError(f"candidate must be a dict: {candidate!r}")
    url = _check_url(_first_present(candidate, _URL_KEYS))
    return {"url": url,
            "width": _check_positive(candidate.get("width"), "width"),
            "height": _check_positive(candidate.get("height"), "height"),
            "bytes": _check_positive(candidate.get("bytes"), "bytes"),
            "is_hero": bool(candidate.get("is_hero")),
            "kind": str(candidate.get("kind") or "poster")}


def _score(candidate):
    score = 0
    if candidate["is_hero"]:
        score += 100
    if candidate["url"].lower().endswith(".webp"):
        score += 10
    if (candidate["width"] or 0) >= 1280:
        score += 5
    if candidate["bytes"] is not None and candidate["bytes"] <= 300_000:
        score += 5
    return score


def select_lcp_candidate(candidates, *, max_bytes=None):
    """Pick the single best LCP candidate (highest score, then smallest bytes, then url).

    ``max_bytes`` drops candidates heavier than the budget (if all
    are dropped, the lightest candidate wins instead of failing).
    """
    if not isinstance(candidates, (list, tuple)) or not candidates:
        raise HeroError("candidates must be a non-empty list")
    normalized = [validate_candidate(c) for c in candidates]
    if max_bytes is not None:
        _check_positive(max_bytes, "max_bytes")
        within = [c for c in normalized
                  if c["bytes"] is None or c["bytes"] <= max_bytes]
        if within:
            normalized = within
    return min(normalized,
               key=lambda c: (-_score(c), c["bytes"] or 0, c["url"]))


def _validate_variants(variants):
    if not isinstance(variants, (list, tuple)) or not variants:
        raise HeroError("variants must be a non-empty list")
    seen, out = set(), []
    for variant in variants:
        if not isinstance(variant, dict):
            raise HeroError(f"variant must be a dict: {variant!r}")
        width = variant.get("width")
        if not isinstance(width, int) or isinstance(width, bool) or width <= 0:
            raise HeroError(f"variant width must be a positive int: {width!r}")
        if width in seen:
            raise HeroError(f"duplicate variant width: {width}")
        seen.add(width)
        out.append({"url": _check_url(variant.get("url"), "variant url"),
                    "width": width})
    return sorted(out, key=lambda v: v["width"])


def build_preload_plan(candidates, *, max_bytes=None, imagesizes=DEFAULT_IMAGESIZES):
    """Build a one-hero preload plan from candidates (and its variants, if any)."""
    selected = select_lcp_candidate(candidates, max_bytes=max_bytes)
    raw = next(c for c in candidates
               if _first_present(c, _URL_KEYS) == selected["url"])
    variants = _validate_variants(raw["variants"]) if raw.get("variants") else None
    descriptor = {"rel": "preload", "as": "image", "fetchpriority": "high",
                  "href": selected["url"]}
    if variants:
        descriptor["imagesrcset"] = ", ".join(
            f"{v['url']} {v['width']}w" for v in variants)
        descriptor["imagesizes"] = imagesizes
    warnings = []
    if selected["bytes"] is not None and selected["bytes"] > 300_000:
        warnings.append("hero poster over 300 KiB budget")
    if not selected["url"].lower().endswith(".webp"):
        warnings.append("hero poster is not .webp")
    return {"schema": SCHEMA, "selected": selected,
            "descriptors": [descriptor], "warnings": warnings}


def render_preload_links(plan):
    """Render plan descriptors as ``<link>`` tags (one per line)."""
    if not isinstance(plan, dict) or plan.get("schema") != SCHEMA:
        raise HeroError(f"plan schema must be {SCHEMA}")
    lines = []
    for descriptor in plan["descriptors"]:
        attrs = "".join(
            f' {key}="{html.escape(str(value), quote=True)}"'
            for key, value in descriptor.items())
        lines.append(f"<link{attrs}>")
    return "\n".join(lines)


class _HeroParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.candidates = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "video" and attrs.get("poster"):
            self.candidates.append({"url": attrs["poster"], "kind": "video-poster",
                                    "is_hero": not self.candidates})
        elif tag == "img" and attrs.get("src"):
            self.candidates.append({"url": attrs["src"], "kind": "image",
                                    "is_hero": attrs.get("fetchpriority") == "high"})


def extract_hero_candidates(html_text):
    """Collect video posters and ``<img>`` sources from HTML as candidates."""
    if not isinstance(html_text, str) or not html_text.strip():
        raise HeroError("html must be a non-empty string")
    parser = _HeroParser()
    parser.feed(html_text)
    return parser.candidates
