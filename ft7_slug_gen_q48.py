"""Deterministic lowercase anchor slugs from Markdown headings (stdlib).

GitHub-style rules, made explicit: NFKD-fold accents (``café`` ->
``cafe``), strip inline Markdown (``**bold**``, `` `code` ``, links,
images, HTML tags), drop everything except ``[a-z0-9_-]``, turn
spaces into hyphens, collapse/strip hyphens. Empty results fall back
to ``"section"``. ``AnchorSlugger`` dedupes deterministically with
``-1``, ``-2`` suffixes and honors a reserved set. Distinct from
``toc_anchor_slugger`` / ``toc_heading_slugify`` (TOC trees) and
``ft7_case_slug_ok`` (validation of case slugs, not generation).

Public API:
    slugify_heading(text, *, fallback="section") -> str
    is_valid_slug(slug) -> bool
    class AnchorSlugger: .slug(text), .reset()
    extract_heading_slugs(markdown, *, min_level=1, max_level=6) -> list
    slugify_headings(headings) -> list[str]
    render_markdown(entries) -> str
"""
import re
import unicodedata

SCHEMA = "l3-portfolio/ft7-slug-gen-q48/v1"
_SLUG_RE = re.compile(r"^[a-z0-9]+(?:[-_][a-z0-9]+)*$")
_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.+?)\s*$")
_FENCE_RE = re.compile(r"^ {0,3}(```+|~~~+)")
_INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1", re.DOTALL)
_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK_RE = re.compile(r"\[([^\]]*)\]\([^)]*\)")
_HTML_TAG_RE = re.compile(r"<[^>\n]+>")
_TRAILING_HASHES_RE = re.compile(r"\s+#+$")


class SlugGenError(ValueError):
    """Raised for non-string headings or bad level bounds."""


def _strip_inline(text):
    text = _TRAILING_HASHES_RE.sub("", text)
    text = _IMAGE_RE.sub(r"\1", text)
    text = _LINK_RE.sub(r"\1", text)
    text = _INLINE_CODE_RE.sub(r"\2", text)
    text = _HTML_TAG_RE.sub("", text)
    text = text.replace("**", "").replace("__", "").replace("~~", "")
    return text.strip()


def slugify_heading(text, *, fallback="section"):
    """Deterministic lowercase slug for one heading (stateless)."""
    if not isinstance(text, str):
        raise SlugGenError(f"heading must be a string, got {text!r}")
    if not isinstance(fallback, str) or not fallback:
        raise SlugGenError(f"fallback must be a non-empty string, got {fallback!r}")
    folded = unicodedata.normalize("NFKD", _strip_inline(text))
    ascii_text = folded.encode("ascii", "ignore").decode("ascii").lower()
    cleaned = re.sub(r"[^a-z0-9 _-]", "", ascii_text)
    slug = re.sub(r"\s+", "-", cleaned).strip("-")
    slug = re.sub(r"-+", "-", slug)
    return slug or fallback


def is_valid_slug(slug):
    """True iff ``slug`` matches ``[a-z0-9]+([-_][a-z0-9]+)*``."""
    return isinstance(slug, str) and bool(_SLUG_RE.match(slug))


class AnchorSlugger:
    """Stateful slugger: first use wins, repeats get ``-1``, ``-2`` ..."""

    def __init__(self, *, reserved=()):
        self._reserved = set()
        for item in reserved:
            if not isinstance(item, str) or not item:
                raise SlugGenError(f"reserved slugs must be non-empty strings, got {item!r}")
            self._reserved.add(item)
        self._used = set(self._reserved)

    def slug(self, text, *, fallback="section"):
        """Slug for ``text``, unique within this slugger's history."""
        base = slugify_heading(text, fallback=fallback)
        candidate, n = base, 0
        while candidate in self._used:
            n += 1
            candidate = f"{base}-{n}"
        self._used.add(candidate)
        return candidate

    def reset(self):
        """Forget all assigned slugs (reserved set is kept)."""
        self._used = set(self._reserved)


def _check_levels(min_level, max_level):
    for name, value in (("min_level", min_level), ("max_level", max_level)):
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 6:
            raise SlugGenError(f"{name} must be an int 1..6, got {value!r}")
    if min_level > max_level:
        raise SlugGenError(f"min_level {min_level} > max_level {max_level}")


def _strip_frontmatter(text):
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                return lines[i + 1:], i + 1
    return lines, 0


def extract_heading_slugs(markdown, *, min_level=1, max_level=6):
    """ATX headings in ``markdown`` with unique slugs and line numbers.

    Fenced code blocks and frontmatter are ignored. Returns
    ``[{level, heading, slug, line}]`` in document order.
    """
    if not isinstance(markdown, str):
        raise SlugGenError(f"markdown must be a string, got {markdown!r}")
    _check_levels(min_level, max_level)
    lines, offset = _strip_frontmatter(markdown)
    slugger = AnchorSlugger()
    entries, in_fence = [], False
    for index, line in enumerate(lines):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING_RE.match(line)
        if not match:
            continue
        level = len(match.group(1))
        if not min_level <= level <= max_level:
            continue
        heading = match.group(2).strip()
        entries.append({"level": level, "heading": heading,
                        "slug": slugger.slug(heading),
                        "line": index + 1 + offset})
    return entries


def slugify_headings(headings):
    """Unique slugs for an iterable of heading strings, in order."""
    if isinstance(headings, (str, bytes)) or not isinstance(headings, (list, tuple)):
        raise SlugGenError(f"headings must be a list or tuple, got {headings!r}")
    slugger = AnchorSlugger()
    return [slugger.slug(h) for h in headings]


def render_markdown(entries):
    """Render heading-slug entries as a Markdown table."""
    lines = ["## Heading anchors", "",
             "| line | level | heading | slug |", "|---|---|---|---|"]
    for entry in entries:
        lines.append(f"| {entry['line']} | {entry['level']} | "
                     f"{entry['heading']} | `#{entry['slug']}` |")
    return "\n".join(lines) + "\n"
