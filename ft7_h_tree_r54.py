"""Heading hierarchy tree check for case-study HTML docs (pure stdlib).

Parses ``<h1>``-``<h6>`` with ``HTMLParser`` (line numbers, entity
decoding, nested markup stripped), ignoring headings inside
``<script>``/``<style>``/``<template>``. Verifies exactly one H1, the
first heading is H1, no downward level skips (H1 -> H3), and no empty
headings; also builds the nested outline tree and per-level counts.
Distinct from ``ft7_heading_outline`` (no script/template exclusion,
no batch) and ``ft7_heading_skip_ok`` (HTML+Markdown, flat, skip-only).
No I/O. Strict L2/L3 air-gap.
"""
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/ft7-h-tree-r54/v1"
_SKIP_CONTAINERS = {"script", "style", "template"}


class HTreeError(ValueError):
    """Raised for non-string HTML input."""


class _HeadingParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self._current = None
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP_CONTAINERS:
            self._skip_depth += 1
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._skip_depth == 0:
            self._current = {"level": int(tag[1]), "parts": [],
                             "line": self.getpos()[0]}

    def handle_endtag(self, tag):
        if tag in _SKIP_CONTAINERS and self._skip_depth:
            self._skip_depth -= 1
        if self._current and tag == f"h{self._current['level']}":
            text = " ".join("".join(self._current["parts"]).split())
            self.headings.append({"level": self._current["level"],
                                  "text": text, "line": self._current["line"]})
            self._current = None

    def handle_data(self, data):
        if self._current:
            self._current["parts"].append(data)


def parse_headings(html):
    """Return flat ``[{level, text, line}]`` for h1-h6 in document order."""
    if not isinstance(html, str):
        raise HTreeError(f"html must be a str, got {type(html).__name__}")
    parser = _HeadingParser()
    parser.feed(html)
    parser.close()
    return parser.headings


def build_outline(headings):
    """Nest headings: parent is the nearest preceding lower level."""
    roots, stack = [], []
    for heading in headings:
        node = {"level": heading["level"], "text": heading["text"],
                "line": heading["line"], "children": []}
        while stack and stack[-1]["level"] >= node["level"]:
            stack.pop()
        (stack[-1]["children"] if stack else roots).append(node)
        stack.append(node)
    return roots


def check_hierarchy(html, *, require_single_h1=True):
    """Check single-H1 / no-skip / non-empty rules.

    Returns ``{schema, ok, headings, outline, issues, counts}`` where
    counts maps ``"h1"``..``"h6"`` to occurrences.
    """
    headings = parse_headings(html)
    issues = []

    def issue(code, message, line=None):
        entry = {"code": code, "message": message}
        if line is not None:
            entry["line"] = line
        issues.append(entry)

    if not headings:
        issue("no_headings", "document has no headings")
    else:
        if headings[0]["level"] != 1:
            issue("first_not_h1",
                  f"first heading is H{headings[0]['level']}, expected H1",
                  headings[0]["line"])
        h1s = [h for h in headings if h["level"] == 1]
        if require_single_h1:
            if not h1s:
                issue("no_h1", "document has no H1")
            elif len(h1s) > 1:
                issue("multiple_h1", f"{len(h1s)} H1 headings, expected exactly 1",
                      h1s[1]["line"])
        for prev, cur in zip(headings, headings[1:]):
            if cur["level"] > prev["level"] + 1:
                issue("skipped_level",
                      f"H{prev['level']} -> H{cur['level']} skips a level",
                      cur["line"])
        for heading in headings:
            if not heading["text"]:
                issue("empty_heading", f"H{heading['level']} has no text",
                      heading["line"])
    counts = {f"h{level}": sum(1 for h in headings if h["level"] == level)
              for level in range(1, 7)}
    return {"schema": SCHEMA, "ok": not issues, "headings": headings,
            "outline": build_outline(headings), "issues": issues,
            "counts": counts}


def is_hierarchy_ok(html, *, require_single_h1=True):
    """True iff the document has a single H1 and no skipped levels."""
    return check_hierarchy(html, require_single_h1=require_single_h1)["ok"]


def check_many(items, *, require_single_h1=True):
    """Check ``{id: html}`` or ``[(id, html), ...]``; each result gains ``id``."""
    if isinstance(items, dict):
        pairs = list(items.items())
    elif isinstance(items, (list, tuple)):
        pairs = list(items)
    else:
        raise HTreeError("items must be a dict or list of (id, html) pairs")
    results = []
    for pair in pairs:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise HTreeError(f"each item must be an (id, html) pair, got {pair!r}")
        result = check_hierarchy(pair[1], require_single_h1=require_single_h1)
        result["id"] = pair[0]
        results.append(result)
    return results


def render_markdown(report):
    """Render a check_hierarchy report (outline + issues) as Markdown."""
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        raise HTreeError("report must come from check_hierarchy")

    def walk(nodes, depth, lines):
        for node in nodes:
            lines.append("  " * depth +
                         f"- H{node['level']} (line {node['line']}): {node['text'] or '(empty)'}")
            walk(node["children"], depth + 1, lines)

    lines = [f"# Heading hierarchy: {'PASS' if report['ok'] else 'FAIL'}", "",
             "## Outline", ""]
    walk(report["outline"], 0, lines) or lines.append("- (no headings)")
    if report["issues"]:
        lines += ["", "## Issues"]
        lines += [f"- [{i['code']}] line {i.get('line', '?')}: {i['message']}"
                  for i in report["issues"]]
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "HTreeError", "parse_headings", "build_outline",
           "check_hierarchy", "is_hierarchy_ok", "check_many", "render_markdown"]
