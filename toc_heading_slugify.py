"""Unique markdown heading anchor slugger and TOC builder.

Pure Python, stdlib only. Slugs follow the GitHub convention:
lowercase, inline markdown stripped, punctuation removed, whitespace
collapsed to single hyphens. ``UniqueSlugger`` guarantees collision-free
anchor IDs by suffixing ``-1``, ``-2``, ... (skipping suffixes already
taken by literal headings such as ``"Foo 1"``).
"""

import re

SCHEMA = "l3-portfolio/toc-heading-slugify/v1"

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_LINK_RE = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_HTML_TAG_RE = re.compile(r"<[^>]+>")


class SlugError(ValueError):
    pass


def _strip_inline(text):
    text = _LINK_RE.sub(r"\1", text)
    text = _HTML_TAG_RE.sub("", text)
    for marker in ("**", "__", "*", "`", "~"):
        text = text.replace(marker, "")
    return text


def slugify_heading(text, *, fallback="heading"):
    """Slugify one heading text (GitHub-style). Empty result -> fallback."""
    if not isinstance(text, str):
        raise SlugError("heading text must be a string")
    cleaned = _strip_inline(text).strip().lower()
    cleaned = re.sub(r"[^\w\s-]", "", cleaned, flags=re.UNICODE)
    cleaned = re.sub(r"[\s_]+", "-", cleaned)
    cleaned = re.sub(r"-+", "-", cleaned).strip("-")
    return cleaned or fallback


class UniqueSlugger:
    """Stateful slugger guaranteeing unique anchor IDs."""

    def __init__(self, *, fallback="heading"):
        self._used = set()
        self._fallback = fallback

    def slug(self, text):
        base = slugify_heading(text, fallback=self._fallback)
        candidate, suffix = base, 0
        while candidate in self._used:
            suffix += 1
            candidate = f"{base}-{suffix}"
        self._used.add(candidate)
        return candidate

    def reset(self):
        self._used.clear()

    @property
    def used(self):
        return set(self._used)


def slugify_headings(headings):
    """Assign unique slugs to heading strings or ``{level, text}`` dicts.

    Returns ``[{level, text, slug}]`` in input order; ``level`` is
    ``None`` for plain-string inputs.
    """
    slugger = UniqueSlugger()
    records = []
    for heading in headings:
        if isinstance(heading, str):
            level, text = None, heading
        elif isinstance(heading, dict) and isinstance(heading.get("text"), str):
            level, text = heading.get("level"), heading["text"]
        else:
            raise SlugError("headings must be strings or {level, text} dicts")
        records.append({"level": level, "text": text, "slug": slugger.slug(text)})
    return records


def extract_headings(markdown):
    """Extract ATX headings (``#`` .. ``######``) outside fenced code blocks.

    Returns ``[{level, text, line}]`` with 1-based line numbers.
    Setext (underline) headings are not parsed.
    """
    if not isinstance(markdown, str):
        raise SlugError("markdown must be a string")
    headings, in_fence = [], False
    for line_number, line in enumerate(markdown.splitlines(), start=1):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(line)
        if match:
            headings.append(
                {"level": len(match.group(1)), "text": match.group(2).strip(), "line": line_number}
            )
    return headings


def build_toc(markdown, *, max_depth=6):
    """Extract headings up to ``max_depth`` and assign unique slugs."""
    if not isinstance(max_depth, int) or isinstance(max_depth, bool) or not 1 <= max_depth <= 6:
        raise SlugError("max_depth must be an int between 1 and 6")
    slugger = UniqueSlugger()
    entries = []
    for heading in extract_headings(markdown):
        if heading["level"] > max_depth:
            continue
        entries.append(
            {
                "level": heading["level"],
                "text": heading["text"],
                "slug": slugger.slug(heading["text"]),
                "line": heading["line"],
            }
        )
    return entries


def render_toc_markdown(entries):
    """Render TOC entries as a nested Markdown bullet list of anchor links."""
    lines = []
    for entry in entries:
        indent = "  " * max(0, (entry.get("level") or 1) - 1)
        lines.append(f"{indent}- [{entry['text']}](#{entry['slug']})")
    return "\n".join(lines)
