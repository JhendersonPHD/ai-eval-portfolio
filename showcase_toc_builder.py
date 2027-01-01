"""Showcase table-of-contents builder (pure Python, stdlib only).

Generates accessible TOC anchors across case-study markdown: ATX
headings (``#``..``######``) become GitHub-style slug anchors, fenced
code blocks are ignored, duplicate slugs are disambiguated with
``-1``, ``-2`` suffixes, and the rendered HTML is a ``<nav>`` with
``aria-label="Table of contents"`` and a nested ``<ul>`` by heading
level. The H1 (page title) is excluded — the TOC lists H2+ sections.

Strict L3 air-gap: any heading mentioning ``L2`` or ``GlassThorn``
raises ``TocError``. Heading text is HTML-escaped on render.
"""
import html
import re

SCHEMA = "l3-portfolio/showcase-toc/v1"
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")


class TocError(ValueError):
    pass


def slugify(text):
    """GitHub-style slug: lowercase, non-alphanumerics -> hyphens."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def extract_headings(markdown):
    """Return [{level, text, slug}] for ATX headings outside fences.

    Slugs are deduplicated in document order (``slug``, ``slug-1``...).
    """
    if not isinstance(markdown, str) or not markdown.strip():
        raise TocError("markdown must be a non-empty string")
    headings, seen, in_fence = [], {}, False
    for line in markdown.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(line)
        if not match:
            continue
        level, text = len(match.group(1)), match.group(2).strip()
        if not text:
            continue
        if re.search(r"\bL2\b|GlassThorn", text, re.I):
            raise TocError(f"heading {text!r} breaks the strict L3 air-gap")
        base = slugify(text)
        count = seen.get(base, 0)
        seen[base] = count + 1
        slug = base if count == 0 else f"{base}-{count}"
        headings.append({"level": level, "text": text, "slug": slug})
    return headings


def build_toc(markdown):
    """TOC entries: H2+ headings as {level, text, slug} in order."""
    entries = [h for h in extract_headings(markdown) if h["level"] >= 2]
    if not entries:
        raise TocError("no H2+ headings found for a table of contents")
    return entries


def render_toc_html(markdown, *, title="Table of contents"):
    """Render the TOC as accessible nested-list HTML."""
    if not isinstance(title, str) or not title.strip():
        raise TocError("title must be a non-empty string")
    entries = build_toc(markdown)
    esc = html.escape
    parts = [f'<nav aria-label="{esc(title.strip())}" data-schema="{SCHEMA}">',
             f'  <h2>{esc(title.strip())}</h2>',
             '  <ul>']
    stack = [1]  # open <ul> depth; root list is depth 1
    for entry in entries:
        depth = min(entry["level"], 6)
        while len(stack) < depth - 1:
            parts.append("    <ul>")
            stack.append(depth - 1)
        while len(stack) > depth - 1:
            parts.append("    </ul>")
            stack.pop()
        parts.append(f'    <li><a href="#{esc(entry["slug"])}">'
                     f'{esc(entry["text"])}</a></li>')
    while len(stack) > 1:
        parts.append("    </ul>")
        stack.pop()
    parts.append("  </ul>")
    parts.append("</nav>")
    return "\n".join(parts) + "\n"
