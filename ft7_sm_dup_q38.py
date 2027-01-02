"""Sitemap loc duplicate / non-HTTPS check (pure Python, stdlib only).

Focused on one question ``ft7_sitemap_canon`` answers only as part of
a larger audit: which ``<loc>`` entries repeat, exactly or after
normalization (scheme/host case, default port, fragment, trailing
slash), and which are not absolute HTTPS URLs? Also rebuilds a
deduplicated sitemap XML string, preserving the first occurrence of
each normalized loc and all sibling elements (``lastmod``,
``changefreq``, ``priority``) of kept entries.

Inputs: loc string lists, meta-style dicts, or sitemap XML strings.
Outputs plain dicts; ``render_markdown`` formats a report.
"""
import xml.etree.ElementTree as ET
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SCHEMA = "l3-portfolio/ft7-sm-dup-q38/v1"
_DEFAULT_PORTS = {"http": 80, "https": 443}


class SmDupError(ValueError):
    """Raised for malformed XML or bad loc inputs."""


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def normalize_loc(url, *, ignore_fragment=True, ignore_trailing_slash=True,
                  ignore_query_order=False):
    """Canonical key for duplicate comparison, or ``None`` if unparseable.

    Lowercases scheme/host, drops the default port, strips the
    fragment (by default), strips a trailing slash from non-root
    paths (by default), and optionally sorts query parameters.
    Returns ``None`` for empty/non-string or scheme/host-less values.
    """
    if not isinstance(url, str) or not url.strip():
        return None
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    if not parts.scheme or not parts.hostname:
        return None
    scheme = parts.scheme.lower()
    host = parts.hostname.lower()
    netloc = host
    try:
        port = parts.port
    except ValueError:
        port = None
    if port is not None and port != _DEFAULT_PORTS.get(scheme):
        netloc = f"{host}:{port}"
    path = parts.path
    if ignore_trailing_slash and len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/") or "/"
    query = parts.query
    if ignore_query_order and query:
        query = urlencode(sorted(parse_qsl(query, keep_blank_values=True)))
    return urlunsplit((scheme, netloc, path, query,
                       "" if ignore_fragment else parts.fragment))


def is_https_loc(url):
    """True when *url* is an absolute HTTPS URL with a host."""
    return isinstance(url, str) and normalize_loc(url, ignore_fragment=False) \
        is not None and urlsplit(url.strip()).scheme.lower() == "https"


def _issue(code, message, **extra):
    return {"code": code, "message": message, **extra}


def find_duplicates(locs, **normalize_kwargs):
    """Group locs by normalized key; return only groups with >1 member.

    Each group: ``{"key": normalized, "locs": [...originals...],
    "indexes": [...]}`` in first-seen order.
    """
    groups = {}
    order = []
    for index, loc in enumerate(locs):
        key = normalize_loc(loc, **normalize_kwargs)
        if key is None:
            continue
        if key not in groups:
            groups[key] = {"key": key, "locs": [], "indexes": []}
            order.append(key)
        groups[key]["locs"].append(loc)
        groups[key]["indexes"].append(index)
    return [groups[key] for key in order if len(groups[key]["locs"]) > 1]


def check_locs(locs, **normalize_kwargs):
    """Audit a loc list; return ``{schema, total, unique, ok, issues, duplicates}``.

    Issue codes: ``empty_loc``, ``invalid_loc``, ``non_https``,
    ``duplicate_exact``, ``duplicate_normalized`` (same key, different
    spellings). ``unique`` counts distinct normalized keys.
    """
    if not isinstance(locs, (list, tuple)):
        raise SmDupError(f"locs must be a list, got {type(locs).__name__}")
    issues = []
    seen_exact = {}
    seen_key = {}
    for index, loc in enumerate(locs):
        if not isinstance(loc, str) or not loc.strip():
            issues.append(_issue("empty_loc", f"loc #{index} is empty", index=index))
            continue
        key = normalize_loc(loc, **normalize_kwargs)
        if key is None:
            issues.append(_issue("invalid_loc",
                                 f"loc #{index} is not an absolute URL: {loc!r}",
                                 index=index, loc=loc))
            continue
        if not is_https_loc(loc):
            issues.append(_issue("non_https",
                                 f"loc #{index} is not https: {loc!r}",
                                 index=index, loc=loc))
        if loc in seen_exact:
            issues.append(_issue("duplicate_exact",
                                 f"loc #{index} repeats #{seen_exact[loc]}: {loc!r}",
                                 index=index, first_index=seen_exact[loc], loc=loc))
        elif key in seen_key:
            issues.append(_issue("duplicate_normalized",
                                 f"loc #{index} normalizes to #{seen_key[key]}: {loc!r}",
                                 index=index, first_index=seen_key[key], loc=loc))
        seen_exact.setdefault(loc, index)
        seen_key.setdefault(key, index)
    return {"schema": SCHEMA, "total": len(locs),
            "unique": len(seen_key), "ok": not issues,
            "issues": issues, "duplicates": find_duplicates(locs, **normalize_kwargs)}


def parse_locs(xml_text):
    """Return ``<loc>`` texts (in document order) from sitemap XML.

    Works for ``urlset`` and ``sitemapindex`` documents, namespace
    agnostic. Raises ``SmDupError`` on malformed XML or no root.
    """
    if not isinstance(xml_text, str) or not xml_text.strip():
        raise SmDupError("xml_text must be a non-empty string")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise SmDupError(f"malformed sitemap XML: {exc}") from exc
    locs = []
    for element in root.iter():
        if _local(element.tag) == "loc":
            locs.append((element.text or "").strip())
    return locs


def check_sitemap(xml_text, **normalize_kwargs):
    """Parse sitemap XML and audit its locs; report gains ``locs``."""
    locs = parse_locs(xml_text)
    report = check_locs(locs, **normalize_kwargs)
    return {**report, "locs": locs}


def check_file(path, **normalize_kwargs):
    """Read an .xml file and audit its locs."""
    from pathlib import Path
    return check_sitemap(Path(path).read_text(encoding="utf-8"), **normalize_kwargs)


def dedupe_locs(locs, *, keep="first", **normalize_kwargs):
    """Return locs with normalized duplicates removed.

    ``keep="first"`` (default) or ``keep="last"``. Empty/invalid locs
    are preserved (they are not duplicates of anything). Input not
    mutated.
    """
    if keep not in ("first", "last"):
        raise SmDupError(f"keep must be 'first' or 'last', got {keep!r}")
    if not isinstance(locs, (list, tuple)):
        raise SmDupError(f"locs must be a list, got {type(locs).__name__}")
    keys = [normalize_loc(loc, **normalize_kwargs) for loc in locs]
    if keep == "first":
        seen, kept = set(), []
        for loc, key in zip(locs, keys):
            if key is not None and key in seen:
                continue
            seen.add(key)
            kept.append(loc)
        return kept
    last_index = {}
    for index, key in enumerate(keys):
        if key is not None:
            last_index[key] = index
    return [loc for index, (loc, key) in enumerate(zip(locs, keys))
            if key is None or last_index[key] == index]


def dedupe_sitemap(xml_text, *, keep="first", **normalize_kwargs):
    """Rebuild sitemap XML keeping only the first (or last) of each loc.

    Kept ``<url>``/``<sitemap>`` elements keep all child elements.
    Raises ``SmDupError`` on malformed XML.
    """
    if not isinstance(xml_text, str) or not xml_text.strip():
        raise SmDupError("xml_text must be a non-empty string")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise SmDupError(f"malformed sitemap XML: {exc}") from exc
    if "}" in root.tag:
        ET.register_namespace("", root.tag.rsplit("}", 1)[0].removeprefix("{"))
    entries = [el for el in root if _local(el.tag) in ("url", "sitemap")]
    locs = []
    for entry in entries:
        loc = next((c for c in entry if _local(c.tag) == "loc"), None)
        locs.append((loc.text or "").strip() if loc is not None else "")
    keep_indexes = set()
    # Recompute which entry indexes survive, mirroring dedupe_locs.
    keys = [normalize_loc(loc, **normalize_kwargs) for loc in locs]
    if keep == "first":
        seen = set()
        for index, key in enumerate(keys):
            if key is not None and key in seen:
                continue
            seen.add(key)
            keep_indexes.add(index)
    else:
        last_index = {}
        for index, key in enumerate(keys):
            if key is not None:
                last_index[key] = index
        keep_indexes = {i for i, k in enumerate(keys)
                        if k is None or last_index[k] == i}
    for index, entry in reversed(list(enumerate(entries))):
        if index not in keep_indexes:
            root.remove(entry)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def render_markdown(report):
    """Render a check_locs/check_sitemap report as Markdown."""
    lines = [f"# Sitemap loc check — {report.get('total', 0)} locs, "
             f"{report.get('unique', 0)} unique, "
             f"{'PASS' if report.get('ok') else 'FAIL'}", ""]
    for issue in report.get("issues", []):
        lines.append(f"- {issue['code']}: {issue['message']}")
    if not report.get("issues"):
        lines.append("- No issues.")
    return "\n".join(lines) + "\n"
