"""Case-study breadcrumb builder (pure Python, stdlib only).

Generates a canonical breadcrumb trail plus its ``schema.org``
``BreadcrumbList`` JSON-LD and accessible HTML ``<nav>`` markup for
static portfolio pages. No I/O, no network, no ``tools/*_cli.py``
wrapper: callers pass a URL path or explicit segments and get back
plain data they can serialize or embed.

Conventions (schema.org BreadcrumbList):
- Positions are 1-based, in trail order.
- The first crumb is Home (``/``) unless ``include_home=False``.
- The last crumb is the current page: it carries ``is_current=True``
  and its JSON-LD ``ListItem`` omits ``item`` (no self-link), while
  HTML renders it as ``aria-current="page"`` text, not a link.
- Intermediate crumbs always carry a URL.

URL rules: with ``base_url`` set, URLs are absolute
(``https://example.com/case-studies/<slug>``); otherwise they are
root-relative (``/case-studies/<slug>``). Query strings and fragments
on the input path are dropped -- breadcrumbs identify pages, not
views. Trailing ``index``/``index.html`` segments are dropped, so
``/case-studies/index.html`` trails to Case Studies, not a phantom
``Index`` crumb.
"""
import html
import json
import re
from urllib.parse import quote, unquote, urlparse

SCHEMA = "l3-portfolio/breadcrumb/v1"

_INDEX_SEGMENTS = {"index", "index.html", "index.htm"}
_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._~-]*$")
_SEPARATOR_RE = re.compile(r"[-_]+")


def humanize_slug(slug):
    """Turn a URL slug into a display label.

    ``rag-faithfulness-lab`` -> ``RAG Faithfulness Lab``; known
    acronyms are upper-cased, other words are title-cased. Raises
    ``ValueError`` for non-slug input.
    """
    if not isinstance(slug, str) or not _SLUG_RE.match(slug.strip()):
        raise ValueError(f"invalid breadcrumb slug: {slug!r}")
    slug = slug.strip()
    if slug.lower() in _INDEX_SEGMENTS:
        raise ValueError(f"index segment has no breadcrumb label: {slug!r}")
    acronyms = {"ai", "rag", "llm", "api", "mcp", "oss", "seo", "html",
                "json", "ci", "gpu", "ocr", "slo", "auc", "ece", "f1"}
    words = []
    for word in _SEPARATOR_RE.split(slug):
        if not word:
            continue
        words.append(word.upper() if word.lower() in acronyms
                     else word[:1].upper() + word[1:])
    if not words:
        raise ValueError(f"invalid breadcrumb slug: {slug!r}")
    return " ".join(words)


def normalize_base_url(base_url):
    """Validate and normalize a base URL, or return ``None``.

    Trailing slashes are stripped. Only ``http``/``https`` bases with
    a host are accepted; a path prefix (e.g. ``https://ex.com/docs``)
    is preserved and joined with a single slash.
    """
    if base_url is None:
        return None
    if not isinstance(base_url, str) or not base_url.strip():
        raise ValueError(f"base_url must be a non-empty string: {base_url!r}")
    parsed = urlparse(base_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"base_url must be absolute http(s): {base_url!r}")
    if parsed.query or parsed.fragment:
        raise ValueError(f"base_url must not carry query/fragment: {base_url!r}")
    return base_url.strip().rstrip("/")


def _join_url(base, path):
    """Join a normalized base (or None) with a root-relative path."""
    if base is None:
        return path
    return base + path


def _parse_path_segments(path):
    """Split a URL/relative path into validated slug segments."""
    if not isinstance(path, str) or not path.strip():
        raise ValueError(f"path must be a non-empty string: {path!r}")
    parsed = urlparse(path.strip())
    if parsed.scheme and parsed.scheme not in ("http", "https"):
        raise ValueError(f"unsupported path scheme: {path!r}")
    if parsed.scheme and not parsed.netloc:
        raise ValueError(f"absolute path needs a host: {path!r}")
    raw = [seg for seg in parsed.path.split("/") if seg]
    segments = []
    for seg in raw:
        if seg in (".", ".."):
            raise ValueError(f"dot segments are not breadcrumb pages: {path!r}")
        if seg.lower() in _INDEX_SEGMENTS:
            continue  # directory index == the directory itself
        segments.append(seg)
    if not segments and parsed.path not in ("", "/"):
        raise ValueError(f"path has no breadcrumb segments: {path!r}")
    return segments


def _segment_to_slug(segment):
    """Percent-decode and validate one raw path segment as a slug."""
    slug = unquote(segment)
    if not _SLUG_RE.match(slug):
        raise ValueError(f"invalid breadcrumb segment: {segment!r}")
    return slug


def _normalize_segment(segment, labels):
    """Normalize one explicit segment (str or dict) to (slug, label)."""
    if isinstance(segment, dict):
        slug = segment.get("slug", segment.get("path"))
        label = segment.get("name", segment.get("label"))
        if slug is None and label is None:
            raise ValueError(f"segment needs slug/path or name/label: {segment!r}")
        if slug is None:
            slug = re.sub(r"[^a-z0-9]+", "-", str(label).lower()).strip("-")
        slug = _segment_to_slug(str(slug))
        if label is None:
            label = labels.get(slug) or humanize_slug(slug)
        return slug, str(label).strip()
    if not isinstance(segment, str) or not segment.strip():
        raise ValueError(f"segment must be a non-empty string: {segment!r}")
    slug = _segment_to_slug(segment.strip())
    return slug, labels.get(slug) or humanize_slug(slug)


def build_breadcrumbs(segments, *, base_url=None, home_name="Home",
                      include_home=True, labels=None):
    """Build a canonical breadcrumb trail from explicit segments.

    ``segments`` is a list of slugs (``"case-studies"``), dicts
    (``{"slug": ..., "name": ...}``), or a single URL path string
    (see :func:`build_from_path`). Returns a list of dicts with
    ``name``, ``url`` (``None`` for the current page), ``position``
    (1-based) and ``is_current``. Raises ``ValueError`` on empty
    input, bad slugs, duplicate consecutive slugs, or a bad base.
    """
    if isinstance(segments, str):
        segments = _parse_path_segments(segments)
    if not isinstance(segments, (list, tuple)) or not segments:
        raise ValueError("segments must be a non-empty list or path string")
    base = normalize_base_url(base_url)
    if not isinstance(home_name, str) or not home_name.strip():
        raise ValueError("home_name must be a non-empty string")
    labels = dict(labels or {})

    normalized = [_normalize_segment(seg, labels) for seg in segments]
    for (prev, _), (cur, _) in zip(normalized, normalized[1:]):
        if prev == cur:
            raise ValueError(f"duplicate consecutive breadcrumb segment: {cur!r}")

    trail = []
    if include_home:
        trail.append({"name": home_name.strip(), "url": _join_url(base, "/"),
                      "position": 1, "is_current": False})
    for idx, (slug, label) in enumerate(normalized):
        path = "/" + "/".join(
            quote(s, safe="._~-") for s, _ in normalized[: idx + 1])
        trail.append({"name": label, "url": _join_url(base, path),
                      "position": len(trail) + 1, "is_current": False})
    if trail:
        trail[-1]["url"] = None
        trail[-1]["is_current"] = True
    return trail


def build_from_path(path, *, base_url=None, home_name="Home",
                    include_home=True, labels=None):
    """Build a trail from a URL path such as ``/case-studies/<slug>``.

    Query/fragment are dropped and a trailing ``index``/``index.html``
    segment is dropped. ``/`` alone yields just the Home crumb marked
    current. See :func:`build_breadcrumbs` for the return shape.
    """
    segments = _parse_path_segments(path)
    if not segments:
        base = normalize_base_url(base_url)
        return [{"name": home_name.strip() if isinstance(home_name, str) and home_name.strip() else "Home",
                 "url": None, "position": 1, "is_current": True}]
    return build_breadcrumbs(segments, base_url=base_url,
                             home_name=home_name, include_home=include_home,
                             labels=labels)


def to_json_ld(trail, *, context="https://schema.org"):
    """Convert a trail to a ``BreadcrumbList`` JSON-LD dict.

    The current (last) crumb omits ``item`` per schema.org convention.
    Raises ``ValueError`` for an empty trail or non-dict entries.
    """
    if not isinstance(trail, (list, tuple)) or not trail:
        raise ValueError("trail must be a non-empty list")
    items = []
    for position, entry in enumerate(trail, start=1):
        if not isinstance(entry, dict) or not entry.get("name"):
            raise ValueError(f"trail entry needs a name: {entry!r}")
        item = {"@type": "ListItem", "position": position,
                "name": str(entry["name"])}
        if entry.get("url"):
            item["item"] = entry["url"]
        items.append(item)
    return {"@context": context, "@type": "BreadcrumbList",
            "itemListElement": items}


def to_json_ld_script(trail, *, context="https://schema.org"):
    """Return the JSON-LD as a ``<script type="application/ld+json">`` string."""
    payload = json.dumps(to_json_ld(trail, context=context),
                         ensure_ascii=False, indent=2)
    # Keep the payload from closing the script tag early.
    payload = payload.replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{payload}\n</script>'


def render_html(trail, *, nav_label="Breadcrumb"):
    """Render a trail as an accessible ``<nav>`` with an ordered list.

    Intermediate crumbs are links; the current crumb is plain text
    with ``aria-current="page"``. Names and URLs are HTML-escaped.
    """
    if not isinstance(trail, (list, tuple)) or not trail:
        raise ValueError("trail must be a non-empty list")
    parts = [f'<nav aria-label="{html.escape(nav_label, quote=True)}">',
             '<ol class="breadcrumb">']
    for entry in trail:
        if not isinstance(entry, dict) or not entry.get("name"):
            raise ValueError(f"trail entry needs a name: {entry!r}")
        name = html.escape(str(entry["name"]))
        if entry.get("is_current") or not entry.get("url"):
            parts.append(f'<li aria-current="page">{name}</li>')
        else:
            parts.append(f'<li><a href="{html.escape(str(entry["url"]), quote=True)}">{name}</a></li>')
    parts.append("</ol></nav>")
    return "".join(parts)


def validate_trail(trail):
    """Return a list of issue strings; empty means the trail is canonical.

    Checks: non-empty, 1-based contiguous positions, exactly one
    current crumb (the last), URLs on every non-current crumb, and
    no duplicate consecutive names.
    """
    if not isinstance(trail, (list, tuple)) or not trail:
        return ["empty_trail"]
    issues = []
    for i, entry in enumerate(trail, start=1):
        if not isinstance(entry, dict):
            issues.append(f"entry_{i}_not_dict")
            continue
        if entry.get("position") != i:
            issues.append(f"entry_{i}_position")
        if not entry.get("name"):
            issues.append(f"entry_{i}_missing_name")
        if i < len(trail):
            if entry.get("is_current"):
                issues.append(f"entry_{i}_unexpected_current")
            if not entry.get("url"):
                issues.append(f"entry_{i}_missing_url")
        elif not entry.get("is_current"):
            issues.append("last_not_current")
        if i > 1 and isinstance(trail[i - 2], dict) and \
                entry.get("name") == trail[i - 2].get("name"):
            issues.append(f"entry_{i}_duplicate_name")
    return issues
