"""External link rel validator (pure Python, stdlib only).

Checks link metadata dicts (``{href, target, rel}``) for the safe
``rel`` tokens static showcase pages need: every ``target="_blank"``
link gets ``noopener`` + ``noreferrer`` (new-tab pages must not
inherit ``window.opener``), and every external link gets the same
pair by default. No I/O, no network, no ``tools/*_cli.py`` wrapper.

``rel`` accepts a whitespace-separated string or a list of tokens;
parsing is case-insensitive and de-duplicated. ``normalize_rel``
returns tokens in canonical order (``noopener``, ``noreferrer``,
then the rest in input order). ``validate_link`` returns
``{schema, ok, issues, normalized}`` where ``ok`` means no error
severity issues (warnings such as plain ``http`` do not fail it).
``lint_html`` extracts ``<a>`` tags for the same checks.
"""
from html.parser import HTMLParser
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/external-rel/v1"

KNOWN_REL = {
    "noopener", "noreferrer", "nofollow", "ugc", "sponsored", "author",
    "bookmark", "external", "alternate", "stylesheet", "canonical",
    "prev", "next", "help", "license", "search", "tag", "me", "pingback",
}
_CANONICAL_FIRST = ("noopener", "noreferrer")
_HREF_KEYS = ("href", "url", "src")
_TARGET_KEYS = ("target",)
_REL_KEYS = ("rel",)


def _issue(code, message, severity="error"):
    return {"code": code, "message": message, "severity": severity}


def parse_rel(rel):
    """Parse a ``rel`` string or token list into deduped lowercase tokens."""
    if rel is None:
        return []
    if isinstance(rel, str):
        tokens = rel.split()
    elif isinstance(rel, (list, tuple)):
        tokens = [str(t) for t in rel]
    else:
        raise ValueError(f"rel must be a string or list: {rel!r}")
    seen, out = set(), []
    for token in tokens:
        token = token.strip().lower()
        if token and token not in seen:
            seen.add(token)
            out.append(token)
    return out


def normalize_rel(rel, *, require=("noopener", "noreferrer")):
    """Return rel tokens in canonical order, with ``require`` tokens added."""
    tokens = parse_rel(rel)
    for token in require:
        if token not in tokens:
            tokens.append(token)
    head = [t for t in _CANONICAL_FIRST if t in tokens]
    return head + [t for t in tokens if t not in _CANONICAL_FIRST]


def _base_host(base_url):
    if not base_url:
        return None
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"base_url must be absolute http(s): {base_url!r}")
    return parsed.netloc.lower()


def is_external(href, *, base_url=None):
    """True for absolute http(s) / protocol-relative hrefs on another host.

    With no ``base_url``, every absolute http(s) href counts external
    (the common static-site case: relative links are internal).
    """
    if not isinstance(href, str) or not href.strip():
        return False
    parsed = urlparse(href.strip())
    if parsed.scheme in ("http", "https"):
        host = _base_host(base_url)
        return host is None or parsed.netloc.lower() != host
    if href.strip().startswith("//"):
        host = _base_host(base_url)
        return host is None or parsed.netloc.lower() != host
    return False


def _first_present(link, keys):
    for key in keys:
        if link.get(key) is not None:
            return link[key]
    return None


def validate_link(link, *, base_url=None, require=("noopener", "noreferrer"),
                  require_external=True, require_blank=True):
    """Validate one link dict; return ``{schema, ok, issues, normalized}``."""
    if not isinstance(link, dict):
        raise ValueError(f"link must be a dict: {link!r}")
    href = _first_present(link, _HREF_KEYS)
    target = _first_present(link, _TARGET_KEYS)
    rel = parse_rel(_first_present(link, _REL_KEYS))
    issues = []
    external = is_external(href, base_url=base_url) if isinstance(href, str) else False

    if not isinstance(href, str) or not href.strip():
        issues.append(_issue("missing_href", "link has no href"))
        href = None
    else:
        parsed = urlparse(href.strip())
        if parsed.scheme == "http":
            issues.append(_issue("insecure_http", "external link uses http, not https",
                                 severity="warning"))
        if parsed.scheme in ("http", "https") and not parsed.netloc:
            issues.append(_issue("missing_host", "absolute link has no host"))
        if parsed.scheme and parsed.scheme not in ("http", "https", "mailto", "tel"):
            issues.append(_issue("unusual_scheme", f"unusual link scheme: {parsed.scheme}"))

    target_norm = str(target).strip().lower() if target else None
    if target_norm and target_norm not in ("_blank", "_self", "_parent", "_top"):
        issues.append(_issue("unusual_target", f"unusual link target: {target}"))

    for token in rel:
        if token not in KNOWN_REL:
            issues.append(_issue("unknown_rel", f"unknown rel token: {token}",
                                 severity="warning"))

    needed = []
    if require_blank and target_norm == "_blank":
        needed.extend(require)
    if require_external and external:
        needed.extend(require)
    for token in dict.fromkeys(needed):
        if token not in rel:
            issues.append(_issue("missing_rel", f"missing rel token: {token}"))

    return {"schema": SCHEMA,
            "ok": not any(i["severity"] == "error" for i in issues),
            "issues": issues,
            "normalized": {"href": href, "target": target_norm,
                           "rel": normalize_rel(rel, require=needed),
                           "external": external}}


def with_safe_rel(link, *, base_url=None, require=("noopener", "noreferrer"),
                  require_external=True, require_blank=True):
    """Return a copy of ``link`` with its ``rel`` normalized and completed."""
    result = validate_link(link, base_url=base_url, require=require,
                           require_external=require_external,
                           require_blank=require_blank)
    out = dict(link)
    out["rel"] = " ".join(result["normalized"]["rel"])
    return out


def validate_links(links, **kwargs):
    """Validate a list (or ``{links|items|anchors}`` wrapper); return a report."""
    if isinstance(links, dict):
        links = next((links[k] for k in ("links", "items", "anchors")
                      if isinstance(links.get(k), list)), None)
    if not isinstance(links, (list, tuple)):
        raise ValueError("links must be a list or a {links|items|anchors} wrapper")
    results = [validate_link(link, **kwargs) for link in links]
    return {"schema": SCHEMA, "checked": len(results),
            "ok": all(r["ok"] for r in results),
            "links": results,
            "issues": [{"index": i, **issue} for i, r in enumerate(results)
                       for issue in r["issues"]]}


class _AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.anchors = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.anchors.append(dict(attrs))


def lint_html(html, **kwargs):
    """Parse ``<a>`` tags from HTML and validate each one."""
    if not isinstance(html, str) or not html.strip():
        raise ValueError("html must be a non-empty string")
    parser = _AnchorParser()
    parser.feed(html)
    return validate_links(parser.anchors, **kwargs)
