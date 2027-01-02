"""Canonical URL parity checker (pure Python, stdlib only).

Inspects ``<link rel="canonical">`` and verifies a single clean absolute
HTTPS URL: no query junk, no fragment, no trailing slash (except root),
no uppercase host, no userinfo. When ``og:url`` is present it must match
the canonical exactly (parity). Distinct from ``ft7_og_meta_checker``
(title/description/canonical presence/og:image). No I/O.
Strict L2/L3 air-gap.
"""
from html.parser import HTMLParser
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/ft7-canonical-chk/v1"


class CanonicalChkError(ValueError):
    """Raised for bad HTML input."""


class _HeadParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.canonicals = []
        self.og_url = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "link" and "canonical" in values.get("rel", "").lower().split():
            self.canonicals.append({"href": values.get("href", ""),
                                    "line": self.getpos()[0]})
        elif tag == "meta" and values.get("property", "").lower() == "og:url":
            self.og_url = values.get("content", "")


def _check_url(url, line):
    issues = []
    if not url or any(ch.isspace() for ch in url):
        issues.append({"line": line, "kind": "bad", "detail": f"canonical not a clean URL: {url!r}"})
        return issues
    parsed = urlparse(url)
    if parsed.scheme != "https":
        issues.append({"line": line, "kind": "scheme",
                       "detail": f"canonical scheme {parsed.scheme!r}, expected 'https'"})
    if not parsed.netloc:
        issues.append({"line": line, "kind": "host", "detail": "canonical has no host"})
    if parsed.username or parsed.password:
        issues.append({"line": line, "kind": "userinfo", "detail": "canonical has userinfo"})
    host_part = parsed.netloc.rsplit("@", 1)[-1].split(":", 1)[0]
    if host_part and host_part != host_part.lower():
        issues.append({"line": line, "kind": "host_case",
                       "detail": f"canonical host not lowercase: {host_part}"})
    if parsed.query:
        issues.append({"line": line, "kind": "query",
                       "detail": f"canonical has query junk: {parsed.query}"})
    if parsed.fragment:
        issues.append({"line": line, "kind": "fragment",
                       "detail": f"canonical has fragment: {parsed.fragment}"})
    if parsed.path.endswith("/") and parsed.path != "/":
        issues.append({"line": line, "kind": "trailing_slash",
                       "detail": f"canonical path ends with '/': {parsed.path}"})
    return issues


def check_canonical(html, *, require_og_parity=True):
    """Check canonical link(s) in an HTML string. Returns {schema, ok, canonical, issues, counts}."""
    if not isinstance(html, str) or not html.strip():
        raise CanonicalChkError("html must be a non-empty string")
    parser = _HeadParser()
    parser.feed(html)
    parser.close()
    issues = []
    if not parser.canonicals:
        issues.append({"line": 0, "kind": "missing", "detail": "no <link rel=canonical>"})
    elif len(parser.canonicals) > 1:
        issues.append({"line": parser.canonicals[1]["line"], "kind": "multiple",
                       "detail": f"{len(parser.canonicals)} canonical links, expected 1"})
    for entry in parser.canonicals:
        issues.extend(_check_url(entry["href"], entry["line"]))
    canonical = parser.canonicals[0]["href"] if parser.canonicals else None
    if require_og_parity and canonical and parser.og_url is not None \
            and parser.og_url != canonical:
        issues.append({"line": 0, "kind": "og_parity",
                       "detail": f"og:url {parser.og_url!r} != canonical {canonical!r}"})
    return {"schema": SCHEMA, "ok": not issues, "canonical": canonical,
            "og_url": parser.og_url, "issues": issues,
            "counts": {"canonicals": len(parser.canonicals)}}


def is_canonical_ok(html, **kwargs):
    """True iff exactly one clean HTTPS canonical (and og:url parity)."""
    return check_canonical(html, **kwargs)["ok"]


def render_markdown(report):
    """Render canonical check as Markdown."""
    lines = [f"# Canonical URL check ({SCHEMA})", "",
             f"Canonical: {report['canonical']!r}  og:url: {report['og_url']!r}", ""]
    for issue in report["issues"]:
        lines.append(f"- line {issue['line']}: {issue['detail']}")
    if not report["issues"]:
        lines.append("- OK: single clean HTTPS canonical, og:url parity")
    lines.append("")
    return "\n".join(lines)
