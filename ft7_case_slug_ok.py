"""Case-study route slug validator (pure Python, stdlib only).

Enforces clean lowercase hyphenated showcase route slugs, distinct from
tag slugifiers (``ft7_tag_slug_dedup.slugify_tag``) and facet slugs:
this audits *route* slugs for case studies, flagging uppercase,
underscores, path separators, double/edge hyphens, leading digits,
reserved words, stopword-only slugs, over/under-length, and L2/L3
air-gap tokens (``l2``, ``glassthorn``, ``zwork``, ``probate``).
"""
import re

SCHEMA = "l3-portfolio/ft7-case-slug-ok/v1"
DEFAULT_MAX_LEN = 80
DEFAULT_MIN_LEN = 3
DEFAULT_RESERVED = frozenset({
    "index", "home", "api", "admin", "about", "contact", "search",
    "rss", "sitemap", "feed", "assets", "static", "case-studies",
})
_STOPWORDS = frozenset({"the", "a", "an", "and", "of", "to", "in", "for",
                        "with", "on", "at", "by", "from", "as", "is"})
_AIRGAP_TOKENS = frozenset({"l2", "glassthorn", "zwork", "probate"})
_INVALID_RE = re.compile(r"[^a-z0-9-]")


class CaseSlugError(ValueError):
    """Raised for malformed inputs or options."""


def _validate_options(max_len, min_len, reserved):
    if isinstance(max_len, bool) or not isinstance(max_len, int) or max_len < 1:
        raise CaseSlugError(f"max_len must be a positive int, got {max_len!r}")
    if isinstance(min_len, bool) or not isinstance(min_len, int) or min_len < 1:
        raise CaseSlugError(f"min_len must be a positive int, got {min_len!r}")
    if min_len > max_len:
        raise CaseSlugError(f"min_len ({min_len}) exceeds max_len ({max_len})")
    if isinstance(reserved, (str, dict)) or not isinstance(reserved, (list, tuple, set, frozenset)):
        raise CaseSlugError("reserved must be an iterable of strings")
    return frozenset(str(r).lower() for r in reserved)


def check_slug(slug, *, max_len=DEFAULT_MAX_LEN, min_len=DEFAULT_MIN_LEN,
               reserved=DEFAULT_RESERVED):
    """Return issue codes for one route slug (empty list = clean)."""
    reserved = _validate_options(max_len, min_len, reserved)
    if not isinstance(slug, str):
        return ["not_string"]
    if not slug.strip():
        return ["empty"]
    if slug != slug.strip():
        return ["whitespace"]
    issues = []
    if len(slug) > max_len:
        issues.append("too_long")
    if len(slug) < min_len:
        issues.append("too_short")
    if any(c.isupper() for c in slug):
        issues.append("uppercase")
    if "_" in slug:
        issues.append("underscore")
    if "/" in slug or "\\" in slug:
        issues.append("has_path_separator")
    if _INVALID_RE.search(slug.lower()):
        issues.append("invalid_char")
    if slug.startswith("-") or slug.endswith("-"):
        issues.append("edge_hyphen")
    if "--" in slug:
        issues.append("double_hyphen")
    if slug[:1].isdigit():
        issues.append("leading_digit")
    if slug.lower() in reserved:
        issues.append("reserved")
    tokens = [t for t in slug.lower().split("-") if t]
    if tokens and all(t in _STOPWORDS for t in tokens):
        issues.append("stopword_only")
    if _AIRGAP_TOKENS & set(tokens):
        issues.append("air_gap")
    return issues


def is_case_slug_ok(slug, **kwargs):
    """True iff the slug has no issues."""
    return not check_slug(slug, **kwargs)


def slugify_case_title(title):
    """Generate a route slug from a case-study title (``""``-free or raise)."""
    if not isinstance(title, str) or not title.strip():
        raise CaseSlugError(f"title must be a non-empty string, got {title!r}")
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not slug:
        raise CaseSlugError(f"title has no slugifiable characters: {title!r}")
    return slug


def _report(items, key):
    counts = {}
    for item in items:
        for code in item["issues"]:
            counts[code] = counts.get(code, 0) + 1
    seen, duplicates = set(), set()
    for item in items:
        slug = item["slug"]
        if isinstance(slug, str):
            if slug in seen:
                duplicates.add(slug)
            seen.add(slug)
    return {"schema": SCHEMA, "ok": all(i["ok"] for i in items),
            "total": len(items), "duplicates": sorted(duplicates),
            "counts": counts, key: items}


def check_slugs(slugs, **kwargs):
    """Batch-check route slugs, reporting duplicates and issue counts."""
    if isinstance(slugs, (str, dict)) or not isinstance(slugs, (list, tuple)):
        raise CaseSlugError("slugs must be a list of strings")
    items = [{"slug": slug, "ok": not (issues := check_slug(slug, **kwargs)),
              "issues": issues} for slug in slugs]
    return _report(items, "slugs")


def check_cases(cases, *, slug_field="slug", **kwargs):
    """Batch-check ``slug_field`` on case-study dicts (id preserved)."""
    if isinstance(cases, (str, dict)) or not isinstance(cases, (list, tuple)):
        raise CaseSlugError("cases must be a list of dicts")
    items = []
    for case in cases:
        if not isinstance(case, dict):
            raise CaseSlugError(f"each case must be a dict, got {case!r}")
        slug = case.get(slug_field)
        issues = check_slug(slug, **kwargs)
        items.append({"id": case.get("id"), "slug": slug,
                      "ok": not issues, "issues": issues})
    return _report(items, "cases")


def render_markdown(report):
    """Render a ``check_slugs``/``check_cases`` report as Markdown."""
    items = report.get("cases", report.get("slugs", []))
    lines = ["| id | slug | ok | issues |", "|---|---|---|---|"]
    for item in items:
        lines.append(f"| {item.get('id') or ''} | `{item['slug']}` | {item['ok']} "
                     f"| {', '.join(item['issues']) or '-'} |")
    return "\n".join(lines) + "\n"
