"""Showcase link validator: relative links resolve, anchors live.

Extracts Markdown ``[text](target)`` and HTML ``<a href="...">`` links
(fenced code skipped), classifies them external / anchor-only /
relative, and validates relative targets against a known file set and
per-file anchor slug sets. Distinct from ``ft7_demo_link_check``
(demo route links) and ``check_link_anchors`` (heading anchors only):
this checks both the file and the fragment in one pass.
"""
import posixpath
import re
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/ft7-link-ok-r28/v1"
_MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
_HTML_LINK_RE = re.compile(r'<a\s[^>]*?href="([^"]+)"', re.I)
_FENCE_RE = re.compile(r"^\s*(```|~~~)")


class LinkOkError(ValueError):
    """Raised for bad markdown, source path, or file/anchor sets."""


def extract_links(markdown):
    """Return ``[{target, line, source: 'markdown'|'html'}]`` in order."""
    if not isinstance(markdown, str):
        raise LinkOkError(f"markdown must be a str, got {type(markdown).__name__}")
    links, in_fence = [], False
    for lineno, line in enumerate(markdown.splitlines(), start=1):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in _MD_LINK_RE.finditer(line):
            links.append({"target": match.group(1), "line": lineno,
                          "source": "markdown"})
        for match in _HTML_LINK_RE.finditer(line):
            links.append({"target": match.group(1), "line": lineno,
                          "source": "html"})
    return links


def classify_link(target):
    """Classify a link target as external, anchor, or relative."""
    if not isinstance(target, str) or not target.strip():
        raise LinkOkError(f"link target must be a non-empty str, got {target!r}")
    target = target.strip()
    if target.startswith("#"):
        return "anchor"
    if urlsplit(target).scheme in ("http", "https", "mailto", "tel"):
        return "external"
    return "relative"


def _resolve(source_path, target_path):
    """Resolve a relative target against the source file's directory."""
    if target_path.startswith("/"):
        return posixpath.normpath(target_path.lstrip("/"))
    base = posixpath.dirname(source_path)
    return posixpath.normpath(posixpath.join(base, target_path)) if base \
        else posixpath.normpath(target_path)


def validate_links(markdown, *, source_path, files, anchors=None):
    """Validate every relative/anchor link in *markdown*.

    ``files`` is a set of known paths (posix, repo-relative).
    ``anchors`` optionally maps resolved path -> set of valid slugs;
    when a target file has no entry, its fragment is not checked.
    Returns ``{schema, source, ok, total, checked, issues}``.
    """
    if not isinstance(source_path, str) or not source_path:
        raise LinkOkError(f"source_path must be a non-empty str, got {source_path!r}")
    if not isinstance(files, (set, frozenset, list, tuple)) or not files:
        raise LinkOkError("files must be a non-empty set of paths")
    file_set = {posixpath.normpath(str(f)) for f in files}
    anchor_map = {}
    if anchors is not None:
        if not isinstance(anchors, dict):
            raise LinkOkError("anchors must be a dict of path -> slug set")
        anchor_map = {posixpath.normpath(k): set(v) for k, v in anchors.items()}
    issues, checked = [], 0
    for link in extract_links(markdown):
        target = link["target"]
        kind = classify_link(target)
        if kind == "external":
            continue
        checked += 1
        parts = urlsplit(target)
        path, fragment = unquote(parts.path), unquote(parts.fragment)
        resolved = _resolve(source_path, path) if path else posixpath.normpath(source_path)
        if path and resolved not in file_set:
            issues.append({**link, "kind": kind, "resolved": resolved,
                           "reason": "missing_file",
                           "message": f"{target!r} resolves to missing {resolved!r}"})
            continue
        if fragment and resolved in anchor_map and fragment not in anchor_map[resolved]:
            issues.append({**link, "kind": kind, "resolved": resolved,
                           "reason": "dead_anchor",
                           "message": f"#{fragment} not an anchor of {resolved!r}"})
    return {"schema": SCHEMA, "source": source_path, "ok": not issues,
            "total": len(extract_links(markdown)), "checked": checked,
            "issues": issues}


def render_markdown(report):
    """Render a validate_links report as Markdown."""
    lines = [f"# Link check — {report['source']}: "
             f"{'PASS' if report['ok'] else 'FAIL'} "
             f"({report['checked']} local of {report['total']} links)", ""]
    for issue in report["issues"]:
        lines.append(f"- line {issue['line']}: {issue['message']}")
    if not report["issues"]:
        lines.append("- All local links resolve with live anchors.")
    return "\n".join(lines) + "\n"
