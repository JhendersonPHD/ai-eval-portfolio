"""BreadcrumbList JSON-LD validator (pure Python, stdlib only).

Validates schema.org ``BreadcrumbList`` nodes as embedded in
``<script type="application/ld+json">`` blocks or standalone JSON:

* ``itemListElement`` must be a non-empty list of ``ListItem`` dicts.
* ``position`` values must be integers (not bools/strings), unique, and
  exactly ``1..N`` in the order the elements appear -- no gaps, duplicates,
  or out-of-order positions.
* Every element needs a non-empty, non-placeholder ``name``.
* ``item`` (when present) must be an absolute ``http(s)`` URL with a host;
  non-final elements must carry one. The final element may omit ``item``
  (the current page), matching ``breadcrumb_builder.to_json_ld``.
* Strict L3 air-gap: names must not leak L2/GlassThorn/Probate/ZWork
  terms, private ``.ts.net``/``.local`` hosts, IPv4 addresses, or emails.

Distinct from ``breadcrumb_builder`` (builds trails from paths) and
``ft7_json_ld_person`` (Person nodes): this module only *validates*
already-authored BreadcrumbList JSON-LD.

Verified against https://schema.org/BreadcrumbList and
https://developers.google.com/search/docs/appearance/structured-data/breadcrumb
via search_hub (SearXNG tier1, 2027-01-02).
"""
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/ft7-breadcrumb-ld/v1"
CONTEXT = "https://schema.org"

_PLACEHOLDERS = {"page", "item", "todo", "tbd", "n/a", "name",
                 "breadcrumb", "current page", "untitled"}
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate|\.ts\.net|\.local\b", re.I)
_IPV4_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")

class BreadcrumbError(ValueError):
    """Raised for malformed inputs."""


def _issue(code, message, severity="error"):
    return {"code": code, "message": message, "severity": severity}


def _type_names(node):
    raw = node.get("@type") if isinstance(node, dict) else None
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, (list, tuple)):
        return [t for t in raw if isinstance(t, str)]
    return []


def _is_absolute_url(value):
    if not isinstance(value, str) or not value or any(c.isspace() for c in value):
        return False
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def check_breadcrumb(node, *, require_context=False, require_https=False):
    """Check one BreadcrumbList node; return ``{schema, ok, issues, normalized}``."""
    issues = []
    if not isinstance(node, dict):
        return {"schema": SCHEMA, "ok": False,
                "issues": [_issue("not_object", "BreadcrumbList must be a JSON object")],
                "normalized": []}
    if "BreadcrumbList" not in _type_names(node):
        issues.append(_issue("wrong_type", f"@type must include 'BreadcrumbList', got {node.get('@type')!r}"))
    if require_context and node.get("@context") != CONTEXT:
        issues.append(_issue("missing_context", f"@context must be {CONTEXT!r}"))
    elif "@context" in node and node["@context"] != CONTEXT:
        issues.append(_issue("unexpected_context", f"@context is {node['@context']!r}, expected {CONTEXT!r}", "warning"))

    elements = node.get("itemListElement")
    if not isinstance(elements, list) or not elements:
        issues.append(_issue("empty_items", "itemListElement must be a non-empty list"))
        return {"schema": SCHEMA, "ok": not any(i["severity"] == "error" for i in issues),
                "issues": issues, "normalized": []}

    normalized = []
    seen_urls = {}
    for index, element in enumerate(elements):
        expected = index + 1
        if not isinstance(element, dict):
            issues.append(_issue("not_object", f"itemListElement[{index}] must be an object"))
            continue
        if "@type" in element and "ListItem" not in _type_names(element):
            issues.append(_issue("wrong_item_type", f"itemListElement[{index}] @type must be 'ListItem'", "warning"))
        position = element.get("position")
        if isinstance(position, bool) or not isinstance(position, int):
            issues.append(_issue("bad_position", f"itemListElement[{index}] position must be an integer, got {position!r}"))
        elif position != expected:
            issues.append(_issue("position_order", f"itemListElement[{index}] position is {position}, expected {expected} (positions must be 1..N in order)"))
        name = element.get("name")
        if not isinstance(name, str) or not name.strip():
            issues.append(_issue("missing_name", f"itemListElement[{index}] needs a non-empty name"))
        elif name.strip().casefold() in _PLACEHOLDERS:
            issues.append(_issue("placeholder_name", f"itemListElement[{index}] name {name!r} is a placeholder"))
        if isinstance(name, str) and (_AIRGAP_RE.search(name) or _IPV4_RE.search(name) or _EMAIL_RE.search(name)):
            issues.append(_issue("air_gap", f"itemListElement[{index}] name {name!r} leaks a private/L2 term"))
        item = element.get("item")
        is_last = index == len(elements) - 1
        if item is None:
            if not is_last:
                issues.append(_issue("missing_item", f"itemListElement[{index}] (non-final) needs an absolute item URL"))
        elif not _is_absolute_url(item):
            issues.append(_issue("relative_item", f"itemListElement[{index}] item {item!r} must be an absolute http(s) URL"))
        else:
            if require_https and urlparse(item).scheme != "https":
                issues.append(_issue("not_https", f"itemListElement[{index}] item {item!r} must be https"))
            if item in seen_urls:
                issues.append(_issue("duplicate_item", f"itemListElement[{index}] item duplicates position {seen_urls[item]}", "warning"))
            seen_urls[item] = expected
        normalized.append({"position": position if isinstance(position, int) and not isinstance(position, bool) else None,
                           "name": name if isinstance(name, str) else None,
                           "item": item if isinstance(item, str) else None})
    return {"schema": SCHEMA, "ok": not any(i["severity"] == "error" for i in issues),
            "issues": issues, "normalized": normalized}


validate_breadcrumb = check_breadcrumb


def is_breadcrumb_ok(node, **kwargs):
    """True when *node* passes :func:`check_breadcrumb` with no errors."""
    return check_breadcrumb(node, **kwargs)["ok"]


def _unwrap(nodes):
    if isinstance(nodes, dict):
        for key in ("breadcrumbs", "items", "@graph"):
            if isinstance(nodes.get(key), list):
                return nodes[key]
        return [nodes]
    if isinstance(nodes, (list, tuple)):
        return list(nodes)
    raise BreadcrumbError("expected a BreadcrumbList dict, list, or {breadcrumbs|items|@graph} wrapper")


def check_breadcrumbs(nodes, **kwargs):
    """Check a list (or wrapper) of BreadcrumbList nodes; return a report."""
    results = [check_breadcrumb(n, **kwargs) for n in _unwrap(nodes)]
    return {"schema": SCHEMA, "ok": all(r["ok"] for r in results),
            "total": len(results), "passed": sum(r["ok"] for r in results),
            "failed": sum(not r["ok"] for r in results),
            "results": results,
            "issues": [{"index": i, **issue} for i, r in enumerate(results) for issue in r["issues"]]}


def build_breadcrumb(items, *, context=CONTEXT):
    """Build a validated BreadcrumbList from ``(name, url)`` pairs or dicts.

    Positions are assigned 1..N in order. The final item's URL may be
    ``None`` (current page); every earlier item needs an absolute URL.
    Raises :class:`BreadcrumbError` if the built node fails validation.
    """
    if not items:
        raise BreadcrumbError("at least one breadcrumb item is required")
    elements = []
    for index, entry in enumerate(items):
        if isinstance(entry, dict):
            name, url = entry.get("name"), entry.get("item", entry.get("url"))
        else:
            try:
                name, url = entry
            except (TypeError, ValueError) as exc:
                raise BreadcrumbError(f"item {index} must be a (name, url) pair or dict") from exc
        if not isinstance(name, str) or not name.strip():
            raise BreadcrumbError(f"item {index} needs a non-empty name")
        element = {"@type": "ListItem", "position": index + 1, "name": name.strip()}
        if url is not None:
            element["item"] = url
        elements.append(element)
    node = {"@context": context, "@type": "BreadcrumbList", "itemListElement": elements}
    result = check_breadcrumb(node)
    if not result["ok"]:
        raise BreadcrumbError("; ".join(i["message"] for i in result["issues"]))
    return node


def to_json_ld_script(node, *, context=CONTEXT):
    """Render *node* as a ``<script type="application/ld+json">`` block."""
    payload = node if "@context" in node else {"@context": context, **node}
    return f'<script type="application/ld+json">\n{json.dumps(payload, indent=2, ensure_ascii=False)}\n</script>'


class _LdScriptParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self._buf = None

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type", "").strip().lower() == "application/ld+json":
            self._buf = []

    def handle_data(self, data):
        if self._buf is not None:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._buf is not None:
            self.blocks.append("".join(self._buf))
            self._buf = None


def _walk_breadcrumbs(node, found):
    if isinstance(node, dict):
        if "BreadcrumbList" in _type_names(node):
            found.append(node)
        for value in node.values():
            _walk_breadcrumbs(value, found)
    elif isinstance(node, list):
        for item in node:
            _walk_breadcrumbs(item, found)


def extract_breadcrumbs(html_text):
    """Extract every BreadcrumbList node from ld+json blocks in HTML."""
    parser = _LdScriptParser()
    parser.feed(html_text)
    found = []
    for block in parser.blocks:
        try:
            _walk_breadcrumbs(json.loads(block), found)
        except json.JSONDecodeError:
            continue
    return found


def check_html(html_text, **kwargs):
    """Lint every BreadcrumbList node embedded in an HTML document."""
    return check_breadcrumbs(extract_breadcrumbs(html_text), **kwargs)


def check_json_text(text, **kwargs):
    """Lint every BreadcrumbList node in a JSON document (dict, list, or @graph)."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise BreadcrumbError(f"invalid JSON: {exc}") from exc
    found = []
    _walk_breadcrumbs(data, found)
    return check_breadcrumbs(found, **kwargs)


def check_file(path, **kwargs):
    """Read a .html/.htm/.json file and lint its BreadcrumbList nodes."""
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() in (".html", ".htm"):
        return check_html(text, **kwargs)
    return check_json_text(text, **kwargs)


def render_markdown(report):
    """Render a check_* report as Markdown."""
    lines = [f"# BreadcrumbList JSON-LD — {'PASS' if report['ok'] else 'FAIL'}",
             f"- schema: `{report['schema']}`"]
    if "total" in report:
        lines.append(f"- checked: {report['total']} (passed {report['passed']}, failed {report['failed']})")
    for issue in report.get("issues", []):
        where = f" [{issue['index']}]" if "index" in issue else ""
        lines.append(f"- {issue['severity']}{where} `{issue['code']}`: {issue['message']}")
    if not report.get("issues"):
        lines.append("- no issues")
    return "\n".join(lines) + "\n"
