"""Heading outline validator for Markdown and HTML (pure Python, stdlib).

Flags the outline defects that break screen-reader navigation: a first
heading that is not H1, duplicate H1s, skipped levels (H1 -> H3), and
empty headings. Markdown ATX and setext headings outside fenced code
blocks are parsed; HTML headings come from ``html.parser`` (script/style
content ignored, ``aria-label`` counts as a name). No CLI wrapper.

Public API: ``check_markdown``, ``check_html``, ``check_text``,
``check_file``, plus the lower-level ``extract_*`` / ``validate_headings``.
Report: ``{schema, ok, issues, headings}``; ``ok`` means no errors.
"""
import re
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/heading-outline/v1"
_ATX_RE = re.compile(r"^(#{1,6})\s*(.*?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(```+|~~~+)")
_SETEXT_RE = re.compile(r"^(=+|-+)\s*$")
_PLACEHOLDERS = {"tbd", "todo", "unknown", "placeholder", "lorem ipsum"}


def _issue(code, message, *, level=None, line=None, severity="error"):
    return {"code": code, "message": message, "level": level,
            "line": line, "severity": severity}


def _normalize(text):
    """Strip inline Markdown for duplicate/placeholder comparison."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"[*_`~]", "", text).strip().lower()


def extract_markdown_headings(text):
    """Return [{level, text, line}] for ATX + setext headings."""
    headings = []
    in_fence = False
    fence_marker = ""
    prev_text_line = None  # (lineno, text) candidate for setext
    for lineno, raw in enumerate(text.splitlines(), start=1):
        fence = _FENCE_RE.match(raw)
        if fence:
            marker = fence.group(1)
            if not in_fence:
                in_fence, fence_marker = True, marker[0]
            elif marker[0] == fence_marker and len(marker) >= len(fence_marker):
                in_fence = False
            prev_text_line = None
            continue
        if in_fence:
            prev_text_line = None
            continue
        atx = _ATX_RE.match(raw)
        if atx:
            headings.append({"level": len(atx.group(1)),
                             "text": atx.group(2).strip(), "line": lineno})
            prev_text_line = None
            continue
        setext = _SETEXT_RE.match(raw.strip())
        if setext and prev_text_line is not None:
            headings.append({"level": 1 if setext.group(1).startswith("=")
                             else 2,
                             "text": prev_text_line[1].strip(),
                             "line": prev_text_line[0]})
            prev_text_line = None
            continue
        stripped = raw.strip()
        prev_text_line = (lineno, raw) if stripped else None
    return headings


class _HeadingParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self._current = None  # [level, parts, line, aria_label]
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip_depth += 1
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and not self._skip_depth:
            aria = dict(attrs).get("aria-label", "").strip()
            self._current = [int(tag[1]), [], self.getpos()[0], aria]

    def handle_data(self, data):
        if self._current is not None:
            self._current[1].append(data)

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip_depth:
            self._skip_depth -= 1
        if self._current is not None and tag == f"h{self._current[0]}":
            level, parts, line, aria = self._current
            text = "".join(parts).strip() or aria
            self.headings.append({"level": level, "text": text, "line": line})
            self._current = None


def extract_html_headings(html):
    """Return [{level, text, line}] for h1-h6 elements."""
    parser = _HeadingParser()
    parser.feed(html)
    parser.close()
    return parser.headings


def validate_headings(headings):
    """Validate an extracted heading list; return issue dicts."""
    if not headings:
        return [_issue("no_headings", "document has no headings")]
    issues = []
    if headings[0]["level"] != 1:
        issues.append(_issue("first_not_h1",
                             f"first heading is H{headings[0]['level']}, not H1",
                             level=headings[0]["level"], line=headings[0]["line"]))
    h1_lines = [h["line"] for h in headings if h["level"] == 1]
    if len(h1_lines) > 1:
        issues.append(_issue("duplicate_h1",
                             f"{len(h1_lines)} H1 headings (lines "
                             f"{', '.join(map(str, h1_lines))})", level=1))
    seen_text = {}
    prev_level = None
    for heading in headings:
        level, text, line = heading["level"], heading["text"], heading["line"]
        if not text:
            issues.append(_issue("empty_heading", f"H{level} heading is empty",
                                 level=level, line=line))
        elif _normalize(text) in _PLACEHOLDERS:
            issues.append(_issue("placeholder_heading",
                                 f"H{level} heading is a placeholder: {text!r}",
                                 level=level, line=line, severity="warning"))
        if prev_level is not None and level > prev_level + 1:
            issues.append(_issue("skipped_level",
                                 f"H{prev_level} -> H{level} skips a level",
                                 level=level, line=line))
        key = _normalize(text)
        if key and key in seen_text:
            issues.append(_issue("duplicate_heading",
                                 f"duplicate heading text {text!r} "
                                 f"(first at line {seen_text[key]})",
                                 level=level, line=line, severity="warning"))
        elif key:
            seen_text[key] = line
        prev_level = level
    return issues


def _report(headings):
    issues = validate_headings(headings)
    return {"schema": SCHEMA,
            "ok": not any(i["severity"] == "error" for i in issues),
            "issues": issues, "headings": headings}


def check_markdown(text):
    """Validate a Markdown document's heading outline."""
    return _report(extract_markdown_headings(text))


def check_html(html):
    """Validate an HTML document's heading outline."""
    return _report(extract_html_headings(html))


def check_text(text, *, format="auto"):
    """Validate text as Markdown or HTML (auto-detected by markup)."""
    if format == "auto":
        format = ("html" if re.search(r"<\s*(h[1-6]|!doctype|html)\b", text, re.I)
                  else "markdown")
    return check_html(text) if format == "html" else check_markdown(text)


def check_file(path, *, format="auto"):
    """Validate a .md/.html file on disk (format inferred from suffix)."""
    path = Path(path)
    if format == "auto":
        format = "html" if path.suffix.lower() in (".html", ".htm") else "markdown"
    return check_text(path.read_text(encoding="utf-8"), format=format)
