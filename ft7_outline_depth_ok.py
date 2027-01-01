"""Case-study heading depth audit (pure Python, stdlib only).

Parses ATX headings (``#`` .. ``######``) in a portfolio writeup and
checks logical nesting: the first heading must be H1, a heading may
deepen by at most one level from its predecessor (H1 -> H3 is a gap),
and there must be exactly one H1. Headings inside fenced code blocks
(``` or ~~~) are ignored.

Public API:
    parse_headings(markdown) -> list of {"level", "text", "line"}
    check_outline(markdown, *, require_single_h1=True) -> dict
    check_file(path, *, require_single_h1=True) -> dict
    render_markdown(report) -> str

Report issues: ``first_heading_not_h1``, ``heading_skip``,
``multiple_h1``, ``empty_heading``.
"""
import re

SCHEMA = "l3-portfolio/ft7-outline-depth-ok/v1"
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")


class OutlineDepthError(ValueError):
    """Raised for malformed markdown input or unreadable files."""


def _issue(code, message, line):
    return {"code": code, "message": message, "line": line}


def parse_headings(markdown):
    """Return ATX headings outside fenced code blocks, in document order."""
    if not isinstance(markdown, str):
        raise OutlineDepthError(f"markdown must be a string, got {markdown!r}")
    headings, in_fence = [], False
    for lineno, line in enumerate(markdown.splitlines(), start=1):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(line)
        if match:
            headings.append({"level": len(match.group(1)),
                             "text": match.group(2).strip(), "line": lineno})
    return headings


def check_outline(markdown, *, require_single_h1=True):
    """Check heading nesting: first must be H1, deepen by at most one level."""
    headings = parse_headings(markdown)
    issues, seen_h1 = [], False
    previous_level = None
    for heading in headings:
        if not heading["text"]:
            issues.append(_issue("empty_heading", "heading text must not be empty", heading["line"]))
        if previous_level is None:
            if heading["level"] != 1:
                issues.append(_issue("first_heading_not_h1",
                                     f"first heading must be H1, got H{heading['level']}",
                                     heading["line"]))
        elif heading["level"] > previous_level + 1:
            issues.append(_issue("heading_skip",
                                 f"heading jumps from H{previous_level} to H{heading['level']}",
                                 heading["line"]))
        if heading["level"] == 1:
            if seen_h1 and require_single_h1:
                issues.append(_issue("multiple_h1", "document must have exactly one H1", heading["line"]))
            seen_h1 = True
        previous_level = heading["level"]
    return {
        "schema": SCHEMA,
        "headings_checked": len(headings),
        "ok": not issues,
        "issues": issues,
        "outline": headings,
    }


def check_file(path, *, require_single_h1=True):
    """Read a markdown file and check its heading outline."""
    try:
        with open(path, encoding="utf-8") as handle:
            markdown = handle.read()
    except OSError as exc:
        raise OutlineDepthError(f"cannot read {path!r}: {exc}") from exc
    report = check_outline(markdown, require_single_h1=require_single_h1)
    report["path"] = str(path)
    return report


def render_markdown(report):
    """Render a check_outline/check_file report as Markdown."""
    lines = [f"# Outline Depth Audit ({report['schema']})", "",
             f"- headings checked: {report['headings_checked']}  ok: {report['ok']}", ""]
    for heading in report["outline"]:
        lines.append(f"- {'#' * heading['level']} `{heading['text']}` (line {heading['line']})")
    for issue in report["issues"]:
        lines.append(f"- ISSUE line {issue['line']}: {issue['code']} — {issue['message']}")
    return "\n".join(lines) + "\n"
