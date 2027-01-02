"""External ``target="_blank"`` rel sanitizer (pure Python, stdlib only).

Ensures external anchors opening in a new tab carry ``noopener``
(no window.opener access) and ``noreferrer`` (no Referer), preserving
any other rel tokens. Internal, relative, ``mailto:``, and non-blank
anchors are untouched. Distinct from generic link audits: this only
fixes the ``rel`` attribute.
"""
import re

SCHEMA = "l3-portfolio/ft7-ext-rel-safe/v1"
REQUIRED_REL = ("noopener", "noreferrer")
_ANCHOR_RE = re.compile(r"<a\b[^>]*>", re.I)
_ATTR_RE = re.compile(r"""([a-zA-Z-]+)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""")
_REL_ATTR_RE = re.compile(r"""\s+rel\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""", re.I)
_SCHEME_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9+.-]*):")


class ExtRelSafeError(ValueError):
    """Raised for malformed anchors, rel values, or HTML input."""


def is_external_href(href):
    """True for http(s) and protocol-relative (``//host``) hrefs."""
    if not isinstance(href, str) or not href.strip():
        return False
    href = href.strip()
    if href.startswith("//"):
        return True
    match = _SCHEME_RE.match(href)
    return bool(match and match.group(1).lower() in ("http", "https"))


def sanitize_rel(rel, *, required=REQUIRED_REL):
    """Deduped lowercase rel tokens, required ones appended if missing."""
    if rel is None:
        tokens = []
    elif isinstance(rel, str):
        tokens = rel.lower().split()
    else:
        raise ExtRelSafeError(f"rel must be a string or None, got {rel!r}")
    if isinstance(required, (str, dict)) or not isinstance(required, (list, tuple)):
        raise ExtRelSafeError("required must be a list/tuple of tokens")
    seen, out = set(), []
    for token in tokens:
        if token not in seen:
            seen.add(token)
            out.append(token)
    for token in required:
        if token not in seen:
            seen.add(token)
            out.append(token.lower())
    return " ".join(out)


def _attr_dict(anchor):
    if not isinstance(anchor, dict):
        raise ExtRelSafeError(f"anchor must be a dict, got {anchor!r}")
    return {str(k).lower(): v for k, v in anchor.items()}


def _needs_fix(attrs):
    return (isinstance(attrs.get("target"), str)
            and attrs["target"].strip().lower() == "_blank"
            and is_external_href(attrs.get("href")))


def check_anchor(anchor):
    """Audit one anchor dict: ``{href, target, external, ok, issues, rel}``."""
    attrs = _attr_dict(anchor)
    external = is_external_href(attrs.get("href"))
    blank = isinstance(attrs.get("target"), str) \
        and attrs["target"].strip().lower() == "_blank"
    issues = []
    if external and blank:
        rel = attrs.get("rel")
        if rel is None:
            issues = ["missing_rel"]
        else:
            tokens = set(str(rel).lower().split())
            issues = [f"missing_{token}" for token in REQUIRED_REL
                      if token not in tokens]
    return {"href": attrs.get("href"), "target": attrs.get("target"),
            "external": external, "ok": not issues, "issues": issues,
            "rel": attrs.get("rel")}


def fix_anchor(anchor, *, required=REQUIRED_REL):
    """Return a copy of the anchor with rel sanitized when needed."""
    attrs = _attr_dict(anchor)
    fixed = dict(anchor)
    if _needs_fix(attrs):
        fixed["rel"] = sanitize_rel(attrs.get("rel"), required=required)
    return fixed


def sanitize_anchors(anchors, *, required=REQUIRED_REL):
    """Batch-fix anchor dicts, reporting before/after rel per anchor."""
    if isinstance(anchors, (str, dict)) or not isinstance(anchors, (list, tuple)):
        raise ExtRelSafeError("anchors must be a list of dicts")
    items, counts = [], {}
    for index, anchor in enumerate(anchors):
        check = check_anchor(anchor)
        fixed = fix_anchor(anchor, required=required)
        for code in check["issues"]:
            counts[code] = counts.get(code, 0) + 1
        items.append({"index": index, "href": check["href"],
                      "target": check["target"], "external": check["external"],
                      "ok": check["ok"], "issues": check["issues"],
                      "rel_before": check["rel"], "rel_after": fixed.get("rel")})
    return {"schema": SCHEMA, "ok": all(i["ok"] for i in items),
            "total": len(items),
            "fixed": sum(1 for i in items if i["rel_before"] != i["rel_after"]),
            "counts": counts, "anchors": items}


def _parse_tag_attrs(tag):
    return {m.group(1).lower(): m.group(2).strip("\"'") for m in _ATTR_RE.finditer(tag)}


def sanitize_html(html, *, required=REQUIRED_REL):
    """Rewrite rel on external ``_blank`` anchors in an HTML string."""
    if not isinstance(html, str):
        raise ExtRelSafeError(f"html must be a string, got {html!r}")

    def _replace(match):
        tag = match.group(0)
        attrs = _parse_tag_attrs(tag)
        if not _needs_fix(attrs):
            return tag
        new_rel = sanitize_rel(attrs.get("rel"), required=required)
        tag = _REL_ATTR_RE.sub("", tag, count=1)
        return tag[:-1] + f' rel="{new_rel}">' if tag.endswith(">") else tag

    return _ANCHOR_RE.sub(_replace, html)


def render_markdown(report):
    """Render a ``sanitize_anchors`` report as Markdown."""
    lines = ["| index | href | ok | issues | rel_after |",
             "|---|---|---|---|---|"]
    for item in report["anchors"]:
        lines.append(f"| {item['index']} | `{item['href']}` | {item['ok']} "
                     f"| {', '.join(item['issues']) or '-'} | {item['rel_after'] or '-'} |")
    return "\n".join(lines) + "\n"
