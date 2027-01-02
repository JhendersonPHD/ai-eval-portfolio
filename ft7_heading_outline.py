"""HTML heading hierarchy auditor (pure Python, stdlib only).

Parses one HTML page's ``<h1>``-``<h6>`` headings into a nested outline
tree and checks sequential structure: exactly one H1, first heading is H1,
no downward level skips, no empty headings, no duplicate sibling text.
Distinct from ``ft7_heading_skip_ok`` (HTML+Markdown, skip-only, flat) and
``ft7_outline_depth_ok`` (Markdown-only, single-H1 law). No I/O.
Strict L2/L3 air-gap.
"""
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/ft7-heading-outline/v1"


class HeadingOutlineError(ValueError):
    """Raised for bad HTML input."""


class _HeadingParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self._current = None

    def handle_starttag(self, tag, attrs):
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._current = {"level": int(tag[1]), "text": "",
                             "line": self.getpos()[0], "parts": []}

    def handle_endtag(self, tag):
        if self._current and tag == f"h{self._current['level']}":
            self._current["text"] = " ".join(self._current.pop("parts")).strip()
            self.headings.append(self._current)
            self._current = None

    def handle_data(self, data):
        if self._current is not None:
            self._current["parts"].append(data)


def parse_html_headings(html):
    """Return flat ``[{level, text, line}]`` for ``<h1>``-``<h6>`` in order."""
    if not isinstance(html, str) or not html.strip():
        raise HeadingOutlineError("html must be a non-empty string")
    parser = _HeadingParser()
    parser.feed(html)
    parser.close()
    return parser.headings


def _build_tree(headings):
    """Nest headings: a heading's parent is the nearest preceding lower level."""
    roots, stack = [], []
    for heading in headings:
        node = {"level": heading["level"], "text": heading["text"],
                "line": heading["line"], "children": []}
        while stack and stack[-1]["level"] >= node["level"]:
            stack.pop()
        (stack[-1]["children"] if stack else roots).append(node)
        stack.append(node)
    return roots


def audit_outline(html, *, require_single_h1=True):
    """Audit heading structure. Returns {schema, ok, outline, issues, counts}."""
    headings = parse_html_headings(html)
    issues = []
    counts = {f"h{level}": 0 for level in range(1, 7)}
    for heading in headings:
        counts[f"h{heading['level']}"] += 1
    if not headings:
        issues.append({"line": 0, "kind": "no_headings",
                       "detail": "page has no headings"})
    previous = None
    for heading in headings:
        level, line, label = heading["level"], heading["line"], heading["text"] or "(empty)"
        if previous is None and level != 1:
            issues.append({"line": line, "kind": "first_not_h1",
                           "detail": f"first heading is H{level}, expected H1: {label}"})
        if previous is not None and level > previous + 1:
            issues.append({"line": line, "kind": "skip",
                           "detail": f"H{previous} -> H{level} skips a level: {label}"})
        if not heading["text"]:
            issues.append({"line": line, "kind": "empty",
                           "detail": f"empty H{level} heading"})
        previous = level
    if require_single_h1 and counts["h1"] != 1:
        issues.append({"line": 0, "kind": "h1_count",
                       "detail": f"expected exactly one H1, found {counts['h1']}"})
    # Duplicate sibling text within the same parent.
    def _check_siblings(nodes):
        seen = set()
        for node in nodes:
            key = node["text"].casefold()
            if key and key in seen:
                issues.append({"line": node["line"], "kind": "duplicate",
                               "detail": f"duplicate sibling H{node['level']}: {node['text']}"})
            seen.add(key)
            _check_siblings(node["children"])
    outline = _build_tree(headings)
    _check_siblings(outline)
    return {"schema": SCHEMA, "ok": not issues, "outline": outline,
            "issues": issues, "counts": counts}


def is_outline_ok(html, *, require_single_h1=True):
    """True iff the page's heading outline is sequential and single-H1."""
    return audit_outline(html, require_single_h1=require_single_h1)["ok"]


def _render_nodes(nodes, depth, lines):
    for node in nodes:
        lines.append("  " * depth + f"- H{node['level']} (line {node['line']}): {node['text'] or '(empty)'}")
        _render_nodes(node["children"], depth + 1, lines)


def render_markdown(report):
    """Render the outline tree plus issues as Markdown."""
    lines = [f"# Heading outline audit ({SCHEMA})", "",
             f"Counts: {report['counts']}  Issues: {len(report['issues'])}", ""]
    _render_nodes(report["outline"], 0, lines)
    if report["issues"]:
        lines.append("")
        for issue in report["issues"]:
            lines.append(f"- line {issue['line']}: {issue['detail']}")
    else:
        lines.append("- OK: sequential h1-h6 outline")
    lines.append("")
    return "\n".join(lines)
