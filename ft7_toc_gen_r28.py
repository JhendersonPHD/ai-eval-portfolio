"""Markdown TOC extractor with GitHub-style unique anchor slugs.

Parses ATX headings (fenced code blocks and frontmatter ignored) into
a nested heading tree, assigning GitHub-style slugs — lowercase,
punctuation dropped, spaces become hyphens — deduplicated with
``-1``, ``-2`` suffixes. Distinct from ``ft7_slug_gen_q48`` (flat
heading list) and ``toc_anchor_slugger`` (single-heading slugger):
this returns the full outline tree plus Markdown/HTML renderers.
"""
import html
import re
import unicodedata

SCHEMA = "l3-portfolio/ft7-toc-gen-r28/v1"
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")


class TocGenError(ValueError):
    """Raised for bad markdown or levels."""


def slugify_github(text, *, fallback="section"):
    """GitHub-style slug for one heading (stateless, may collide)."""
    if not isinstance(text, str):
        raise TocGenError(f"heading must be a str, got {type(text).__name__}")
    kept = []
    for char in unicodedata.normalize("NFKC", text).lower():
        if char.isalnum() or char in "-_ ":
            kept.append(char)
    slug = re.sub(r"\s+", "-", "".join(kept)).strip("-")
    return slug or fallback


def _check_levels(min_level, max_level):
    for name, value in (("min_level", min_level), ("max_level", max_level)):
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 6:
            raise TocGenError(f"{name} must be an int 1-6, got {value!r}")
    if min_level > max_level:
        raise TocGenError(f"min_level {min_level} > max_level {max_level}")


def extract_headings(markdown, *, min_level=1, max_level=6):
    """Return flat ``[{level, text, slug, line}]`` with unique slugs.

    ATX headings only; fenced code blocks and YAML frontmatter are
    skipped. Slugs are deduplicated in document order.
    """
    if not isinstance(markdown, str):
        raise TocGenError(f"markdown must be a str, got {type(markdown).__name__}")
    _check_levels(min_level, max_level)
    entries, seen = [], {}
    in_fence = in_frontmatter = False
    lines = markdown.splitlines()
    if lines and lines[0].strip() == "---":
        in_frontmatter = True
    for lineno, line in enumerate(lines, start=1):
        if in_frontmatter:
            if lineno > 1 and line.strip() == "---":
                in_frontmatter = False
            continue
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(line)
        if not match or not min_level <= len(match.group(1)) <= max_level:
            continue
        text = match.group(2).strip()
        if not text:
            continue
        base = slugify_github(text)
        count = seen.get(base, 0)
        seen[base] = count + 1
        entries.append({"level": len(match.group(1)), "text": text,
                        "slug": base if count == 0 else f"{base}-{count}",
                        "line": lineno})
    return entries


def build_toc(markdown, *, min_level=1, max_level=6):
    """Build a nested heading tree from ATX headings.

    Returns ``{schema, entries, tree}``; tree nodes are
    ``{level, text, slug, line, children}``. A heading nests under
    the nearest preceding heading of strictly lower level.
    """
    entries = extract_headings(markdown, min_level=min_level, max_level=max_level)
    tree, stack = [], []
    for entry in entries:
        node = {**entry, "children": []}
        while stack and stack[-1]["level"] >= node["level"]:
            stack.pop()
        (stack[-1]["children"] if stack else tree).append(node)
        stack.append(node)
    return {"schema": SCHEMA, "entries": entries, "tree": tree}


def _render_markdown_nodes(nodes, depth, lines, max_depth):
    for node in nodes:
        if depth > max_depth:
            continue
        lines.append(f"{'  ' * (depth - 1)}- [{node['text']}](#{node['slug']})")
        _render_markdown_nodes(node["children"], depth + 1, lines, max_depth)


def render_toc_markdown(toc, *, max_depth=6):
    """Render a build_toc result as a nested Markdown link list."""
    if not isinstance(toc, dict) or "tree" not in toc:
        raise TocGenError("toc must be a build_toc result")
    lines = ["## Table of contents", ""]
    _render_markdown_nodes(toc["tree"], 1, lines, max_depth)
    if len(lines) == 2:
        lines.append("- No headings found.")
    return "\n".join(lines) + "\n"


def _render_html_nodes(nodes, max_depth, depth=1):
    if depth > max_depth or not nodes:
        return ""
    items = "".join(
        f'<li><a href="#{html.escape(node["slug"], quote=True)}">'
        f'{html.escape(node["text"])}</a>'
        f'{_render_html_nodes(node["children"], max_depth, depth + 1)}</li>'
        for node in nodes)
    return f"<ul>{items}</ul>"


def render_toc_html(toc, *, max_depth=6):
    """Render a build_toc result as nested ``<nav>`` HTML."""
    if not isinstance(toc, dict) or "tree" not in toc:
        raise TocGenError("toc must be a build_toc result")
    return ('<nav aria-label="Table of contents">'
            + _render_html_nodes(toc["tree"], max_depth) + "</nav>")
