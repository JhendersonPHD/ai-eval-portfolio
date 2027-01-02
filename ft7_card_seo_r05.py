"""Case-study SEO meta builder (pure Python, stdlib only).

Combines the repo's single-aspect audits into one builder: title
length (``ft7_meta_title_fit``: 60-char ceiling), meta description
bounds (``ft7_meta_dsc_q48``: 120-160), and canonical slug format
(``ft7_case_slug_ok``) — plus canonical URL construction and HTML
meta-tag rendering. ``build_meta`` validates and returns a ready
meta dict; ``render_meta_tags`` emits the tags. Strict L2/L3 air-gap
on title/description/slug.
"""
import html
import re
import unicodedata
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/ft7-card-seo-r05/v1"
DEFAULT_TITLE_MAX = 60
DEFAULT_TITLE_MIN = 15
DEFAULT_DESC_MIN = 120
DEFAULT_DESC_MAX = 160
DEFAULT_SLUG_MAX = 80
DEFAULT_SLUG_MIN = 3
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|Probate|ZWork", re.I)
_INVALID_SLUG_RE = re.compile(r"[^a-z0-9-]")


class CardSeoError(ValueError):
    """Raised for bad case shapes, bounds, or base URLs."""


def slugify_title(title):
    """Slugify a case-study title; raise if nothing slug-worthy remains."""
    if not isinstance(title, str) or not title.strip():
        raise CardSeoError(f"title must be a non-empty str, got {title!r}")
    decomposed = unicodedata.normalize("NFKD", title)
    ascii_text = decomposed.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    if not slug:
        raise CardSeoError(f"title has no slug-worthy characters: {title!r}")
    return slug


def validate_slug(slug, *, max_len=DEFAULT_SLUG_MAX, min_len=DEFAULT_SLUG_MIN):
    """Return issue dicts for one slug (empty list = clean)."""
    if isinstance(max_len, bool) or not isinstance(max_len, int) or max_len < 1 \
            or isinstance(min_len, bool) or not isinstance(min_len, int) or min_len < 1 \
            or min_len > max_len:
        raise CardSeoError(f"bad slug bounds: min_len={min_len!r} max_len={max_len!r}")
    if not isinstance(slug, str) or not slug:
        return [{"code": "empty", "message": "slug is empty"}]
    issues = []
    if len(slug) < min_len:
        issues.append({"code": "too_short", "message": f"slug shorter than {min_len} chars"})
    if len(slug) > max_len:
        issues.append({"code": "too_long", "message": f"slug longer than {max_len} chars"})
    if slug != slug.lower():
        issues.append({"code": "uppercase", "message": "slug must be lowercase"})
    if "_" in slug:
        issues.append({"code": "underscore", "message": "use hyphens, not underscores"})
    if slug.startswith("-") or slug.endswith("-"):
        issues.append({"code": "edge_hyphen", "message": "slug must not start/end with '-'"} )
    if "--" in slug:
        issues.append({"code": "double_hyphen", "message": "collapse repeated hyphens"})
    if _INVALID_SLUG_RE.search(slug.lower()):
        issues.append({"code": "invalid_char", "message": "only a-z, 0-9, '-' allowed"})
    if _AIRGAP_RE.search(slug):
        issues.append({"code": "air_gap", "message": "slug breaks the strict L2/L3 air-gap"})
    return issues


def _check_text(text, *, field, min_len, max_len, issues):
    if not isinstance(text, str) or not text.strip():
        issues.append({"code": f"missing_{field}", "field": field,
                       "message": f"{field} is required"})
        return
    if len(text) < min_len:
        issues.append({"code": f"{field}_too_short", "field": field,
                       "message": f"{field} is {len(text)} chars, minimum {min_len}"})
    if len(text) > max_len:
        issues.append({"code": f"{field}_too_long", "field": field,
                       "message": f"{field} is {len(text)} chars, maximum {max_len}"})
    if _AIRGAP_RE.search(text):
        issues.append({"code": "air_gap", "field": field,
                       "message": f"{field} breaks the strict L2/L3 air-gap"})


def _canonical_url(base_url, slug):
    if base_url is None:
        return None
    if not isinstance(base_url, str) or not base_url.strip():
        raise CardSeoError(f"base_url must be a non-empty str, got {base_url!r}")
    parts = urlsplit(base_url.strip())
    if parts.scheme != "https" or not parts.hostname:
        raise CardSeoError(f"base_url must be an absolute https URL, got {base_url!r}")
    return base_url.rstrip("/") + "/" + slug


def build_meta(case, *, base_url=None, title_max=DEFAULT_TITLE_MAX,
               title_min=DEFAULT_TITLE_MIN, desc_min=DEFAULT_DESC_MIN,
               desc_max=DEFAULT_DESC_MAX, slug_max_len=DEFAULT_SLUG_MAX):
    """Build and validate SEO meta for a case-study dict.

    Requires ``title``; ``description`` and ``slug`` are optional
    (slug derived from title when absent). Returns
    ``{schema, ok, issues, meta}``. ``meta`` always carries
    ``title``, ``description``, ``slug``, ``og_type`` and
    ``twitter_card``; ``canonical_url`` only when *base_url* given.
    """
    if not isinstance(case, dict):
        raise CardSeoError(f"case must be a dict, got {type(case).__name__}")
    if isinstance(title_max, bool) or not isinstance(title_max, int) or title_max < 1 \
            or isinstance(title_min, bool) or not isinstance(title_min, int) \
            or title_min < 1 or title_min > title_max:
        raise CardSeoError(f"bad title bounds: min={title_min!r} max={title_max!r}")
    if isinstance(desc_min, bool) or not isinstance(desc_min, int) or desc_min < 1 \
            or isinstance(desc_max, bool) or not isinstance(desc_max, int) \
            or desc_max < desc_min:
        raise CardSeoError(f"bad description bounds: min={desc_min!r} max={desc_max!r}")
    title = case.get("title")
    description = case.get("description")
    issues = []
    _check_text(title, field="title", min_len=title_min, max_len=title_max,
                issues=issues)
    _check_text(description, field="description", min_len=desc_min,
                max_len=desc_max, issues=issues)
    raw_slug = case.get("slug")
    if raw_slug is None:
        try:
            slug = slugify_title(title)
        except CardSeoError:
            slug = ""
            issues.append({"code": "slug_unbuildable", "field": "slug",
                           "message": "no slug supplied and title cannot be slugified"})
    else:
        slug = raw_slug
    for issue in validate_slug(slug, max_len=slug_max_len):
        issues.append({"field": "slug", **issue})
    canonical_url = _canonical_url(base_url, slug) if slug else None
    meta = {
        "title": title if isinstance(title, str) else None,
        "description": description if isinstance(description, str) else None,
        "slug": slug or None,
        "og_title": title if isinstance(title, str) else None,
        "og_description": description if isinstance(description, str) else None,
        "og_type": "article",
        "twitter_card": "summary_large_image",
    }
    if canonical_url is not None:
        meta["canonical_url"] = canonical_url
    return {"schema": SCHEMA, "ok": not issues, "issues": issues, "meta": meta}


check_case = build_meta


def build_cases(cases, **kwargs):
    """Build meta for a list of cases; each result gains an ``id`` when present."""
    if not isinstance(cases, (list, tuple)) or not cases:
        raise CardSeoError("cases must be a non-empty list")
    results = []
    for case in cases:
        result = build_meta(case, **kwargs)
        if isinstance(case, dict) and case.get("id") is not None:
            result = {"id": case["id"], **result}
        results.append(result)
    return {"schema": SCHEMA, "ok": all(r["ok"] for r in results),
            "total": len(results), "cases": results}


def render_meta_tags(meta):
    """Render a built meta dict as HTML head tags (escaped)."""
    if not isinstance(meta, dict):
        raise CardSeoError(f"meta must be a dict, got {type(meta).__name__}")
    lines = []
    if meta.get("title"):
        lines.append(f"<title>{html.escape(meta['title'])}</title>")
    if meta.get("description"):
        lines.append(f'<meta name="description" content="{html.escape(meta["description"], quote=True)}">')
    if meta.get("canonical_url"):
        lines.append(f'<link rel="canonical" href="{html.escape(meta["canonical_url"], quote=True)}">')
    if meta.get("og_title"):
        lines.append(f'<meta property="og:title" content="{html.escape(meta["og_title"], quote=True)}">')
    if meta.get("og_description"):
        lines.append(f'<meta property="og:description" content="{html.escape(meta["og_description"], quote=True)}">')
    if meta.get("og_type"):
        lines.append(f'<meta property="og:type" content="{html.escape(meta["og_type"], quote=True)}">')
    if meta.get("canonical_url"):
        lines.append(f'<meta property="og:url" content="{html.escape(meta["canonical_url"], quote=True)}">')
    if meta.get("twitter_card"):
        lines.append(f'<meta name="twitter:card" content="{html.escape(meta["twitter_card"], quote=True)}">')
    return "\n".join(lines) + "\n" if lines else ""


def render_markdown(report):
    """Render a build_meta report (or build_cases batch) as Markdown."""
    if "cases" in report:
        lines = [f"# Case SEO meta — {report.get('total', 0)} cases, "
                 f"{'PASS' if report.get('ok') else 'FAIL'}", ""]
        for index, case in enumerate(report["cases"]):
            label = case.get("id") or f"case {index}"
            lines.append(f"- [{ 'PASS' if case['ok'] else 'FAIL'}] {label}: "
                         f"{case['meta'].get('slug')}")
            for issue in case["issues"]:
                lines.append(f"  - {issue['code']}: {issue['message']}")
        return "\n".join(lines) + "\n"
    lines = [f"# Case SEO meta — {'PASS' if report.get('ok') else 'FAIL'}", ""]
    for issue in report.get("issues", []):
        lines.append(f"- {issue['code']}: {issue['message']}")
    if not report.get("issues"):
        lines.append("- No issues.")
    return "\n".join(lines) + "\n"
