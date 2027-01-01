"""Case-study heading order audit (pure Python, stdlib only).

Scans one HTML or Markdown document for heading hierarchy skips: a heading
may deepen by at most one level from its predecessor (H2 -> H4 is a skip;
H4 -> H2 is normal un-nesting). Distinct from ``a11y_heading_skip``
(cross-page concatenation) and ``ft7_outline_depth_ok`` (Markdown-only,
single-H1 law): this handles both formats in one document, reports line
numbers, and ignores fenced code, HTML comments, and script/style blocks.
Strict L2/L3 air-gap.
"""
import html
import re

SCHEMA = "l3-portfolio/ft7-heading-skip-ok/v1"

_HTML_HEADING_RE = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h\1\s*>",
                              re.IGNORECASE | re.DOTALL)
_HTML_BLOCK_RE = re.compile(r"<!--.*?-->|<script\b[^>]*>.*?</script\s*>"
                            r"|<style\b[^>]*>.*?</style\s*>",
                            re.IGNORECASE | re.DOTALL)
_ATX_RE = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*))?$")
_SETEXT_RE = re.compile(r"^ {0,3}(=+|-{3,})[ \t]*$")
_FENCE_RE = re.compile(r"^ {0,3}(```+|~~~+)")


class HeadingSkipError(ValueError):
    """Raised for bad text or format arguments."""


def _detect_format(text):
    if re.search(r"<h[1-6]\b", text, re.IGNORECASE) or "<!doctype" in text.lower():
        return "html"
    return "markdown"


def _blank_preserving_lines(match):
    return "".join("\n" if ch == "\n" else " " for ch in match.group(0))


def _scan_html(text):
    cleaned = _HTML_BLOCK_RE.sub(_blank_preserving_lines, text)
    headings = []
    for match in _HTML_HEADING_RE.finditer(cleaned):
        inner = re.sub(r"<[^>]+>", "", match.group(2))
        headings.append({
            "level": int(match.group(1)),
            "text": html.unescape(inner).strip(),
            "line": cleaned.count("\n", 0, match.start()) + 1,
            "source": "html",
        })
    return headings


def _scan_markdown(text):
    lines = text.splitlines()
    headings = []
    in_fence = False
    in_front_matter = bool(lines) and lines[0].strip() == "---"
    for index, line in enumerate(lines):
        lineno = index + 1
        if in_front_matter:
            if index > 0 and line.strip() == "---":
                in_front_matter = False
            continue
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence or line.startswith("    "):
            continue
        atx = _ATX_RE.match(line)
        if atx:
            body = (atx.group(2) or "").strip()
            body = re.sub(r"[ \t]+#+[ \t]*$", "", body).strip()
            headings.append({"level": len(atx.group(1)), "text": body,
                             "line": lineno, "source": "markdown"})
            continue
        setext = _SETEXT_RE.match(line)
        if setext and index > 0 and lines[index - 1].strip():
            prev = lines[index - 1].strip()
            if not _ATX_RE.match(prev) and not prev.startswith("    "):
                headings.append({
                    "level": 1 if setext.group(1).startswith("=") else 2,
                    "text": prev, "line": index, "source": "markdown"})
    return headings


def scan_headings(text, *, format="auto"):
    """Return ``[{level, text, line, source}]`` in document order."""
    if not isinstance(text, str):
        raise HeadingSkipError(f"text must be a string, got {type(text).__name__}")
    if format == "auto":
        format = _detect_format(text)
    if format == "html":
        return _scan_html(text)
    if format == "markdown":
        return _scan_markdown(text)
    raise HeadingSkipError(f"format must be 'auto', 'html', or 'markdown', got {format!r}")


def check_heading_skips(text, *, format="auto", require_h1_start=True):
    """Audit heading order. Returns ``{schema, ok, headings, issues}``."""
    headings = scan_headings(text, format=format)
    issues = []
    previous = None
    for heading in headings:
        level, line, label = heading["level"], heading["line"], heading["text"] or "(empty)"
        if previous is None and require_h1_start and level != 1:
            issues.append({"line": line, "level": level, "previous_level": None,
                           "kind": "first_not_h1",
                           "detail": f"first heading is H{level}, expected H1: {label}"})
        if previous is not None and level > previous + 1:
            issues.append({"line": line, "level": level, "previous_level": previous,
                           "kind": "skip",
                           "detail": f"H{previous} -> H{level} skips a level: {label}"})
        if not heading["text"]:
            issues.append({"line": line, "level": level, "previous_level": previous,
                           "kind": "empty", "detail": f"empty H{level} heading"})
        previous = level
    return {"schema": SCHEMA, "ok": not issues, "headings": headings,
            "issues": issues}


def is_heading_skip_ok(text, *, format="auto", require_h1_start=True):
    """True iff the document has no heading-order issues."""
    return check_heading_skips(text, format=format,
                               require_h1_start=require_h1_start)["ok"]


def render_markdown(report):
    """Render a check report as Markdown."""
    lines = [f"# Heading order audit ({SCHEMA})", "",
             f"Headings: {len(report['headings'])}  Issues: {len(report['issues'])}"]
    for issue in report["issues"]:
        lines.append(f"- line {issue['line']}: {issue['detail']}")
    if not report["issues"]:
        lines.append("- OK: no heading-order issues")
    lines.append("")
    return "\n".join(lines)
