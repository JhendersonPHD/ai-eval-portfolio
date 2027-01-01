"""Markdown TOC anchor slugger (pure Python, stdlib only).

Deterministic, unique heading slugs plus nested table-of-contents
trees for static case-study pages. No I/O, no network, no
``tools/*_cli.py`` wrapper.

Slug rules (GitHub-style, matching ``showcase_toc_builder``):
inline Markdown is stripped first (links, images, code spans,
emphasis, raw HTML), text is lower-cased, anything that is not a
word character, hyphen, or whitespace is dropped, and whitespace
runs become single hyphens. Empty results fall back to
``"section"``. A :class:`Slugger` instance guarantees uniqueness
in document order: ``foo``, ``foo-1``, ``foo-2`` ... -- and it
skips slugs already taken by a literal heading such as
``Foo 1``, so ``Foo``/``Foo 1``/``Foo`` yields
``foo``/``foo-1``/``foo-2``, never a collision.

Headings: ATX (``#``..``######``) and setext (``===``/``---``
underlines), outside fenced code blocks (``` ``` ``` and
``~~~``). An explicit ``{#custom-id}`` suffix overrides the
generated slug (validated, reserved). ``build_toc_tree`` nests
H2+ by nearest previous lower level -- skipped levels nest under
the nearest lower heading instead of erroring.
"""
import html
import re

SCHEMA = "l3-portfolio/toc-anchor/v1"

_ATX_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_SETEXT_RE = re.compile(r"^(=+|-+)\s*$")
_FENCE_RE = re.compile(r"^\s*(```+|~~~+)")
_EXPLICIT_ID_RE = re.compile(r"\{#([A-Za-z0-9][A-Za-z0-9_-]*)\}\s*$")
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_INLINE_LINK_RE = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_INLINE_HTML_RE = re.compile(r"<[^>]+>")


def _strip_inline(text):
    """Reduce inline Markdown/HTML to its visible text."""
    text = _INLINE_LINK_RE.sub(r"\1", text)
    text = _INLINE_HTML_RE.sub("", text)
    text = text.replace("`", "")
    text = re.sub(r"(\*\*|__|\*|_)(.+?)\1", r"\2", text)
    text = text.replace("~", "")
    return re.sub(r"\s+", " ", text).strip()


def slugify(text, *, fallback="section"):
    """GitHub-style slug for one heading's visible text.

    Raises ``ValueError`` for non-string input or a bad fallback.
    """
    if not isinstance(text, str):
        raise ValueError(f"heading text must be a string: {text!r}")
    if not isinstance(fallback, str) or not fallback:
        raise ValueError(f"fallback must be a non-empty string: {fallback!r}")
    slug = re.sub(r"[^\w\s-]", "", _strip_inline(text).lower(),
                  flags=re.UNICODE)
    slug = re.sub(r"\s+", "-", slug).strip("-")
    return slug or fallback


class Slugger:
    """Stateful slug generator guaranteeing unique slugs in order."""

    def __init__(self, *, reserved=(), fallback="section"):
        if not isinstance(fallback, str) or not fallback:
            raise ValueError(f"fallback must be a non-empty string: {fallback!r}")
        self.fallback = fallback
        self._used = set()
        for slug in reserved or ():
            self.reserve(slug)

    def reserve(self, slug):
        """Mark an explicit slug as used; returns it unchanged."""
        if not isinstance(slug, str) or not _ID_RE.match(slug):
            raise ValueError(f"invalid explicit slug: {slug!r}")
        self._used.add(slug)
        return slug

    def slug(self, text):
        """Return a unique slug for ``text`` (``foo``, ``foo-1``, ...)."""
        base = slugify(text, fallback=self.fallback)
        if base not in self._used:
            self._used.add(base)
            return base
        suffix = 1
        while f"{base}-{suffix}" in self._used:
            suffix += 1
        slug = f"{base}-{suffix}"
        self._used.add(slug)
        return slug

    @property
    def used(self):
        """Sorted tuple of every slug issued or reserved so far."""
        return tuple(sorted(self._used))


def _split_explicit_id(text):
    """Split a trailing ``{#id}`` off heading text; return (text, id|None)."""
    match = _EXPLICIT_ID_RE.search(text)
    if not match:
        return text, None
    return text[: match.start()].rstrip(), match.group(1).lower()


def extract_headings(markdown, *, min_level=1, max_level=6, reserved=()):
    """Extract headings as ``{level, text, slug, line}`` (1-based lines).

    ATX and setext headings outside fenced code; empty headings are
    skipped. Slugs come from one :class:`Slugger` in document order.
    """
    if not isinstance(markdown, str) or not markdown.strip():
        raise ValueError("markdown must be a non-empty string")
    if not (1 <= min_level <= max_level <= 6):
        raise ValueError(f"bad level range: {min_level}..{max_level}")
    slugger = Slugger(reserved=reserved)
    headings, in_fence = [], False
    lines = markdown.splitlines()
    for idx, line in enumerate(lines, start=1):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _ATX_RE.match(line)
        if match:
            level, raw = len(match.group(1)), match.group(2).strip()
            if raw:
                _add_heading(headings, slugger, level, raw, idx,
                             min_level, max_level)
            continue
        # Setext: a text line immediately followed by === / ---.
        if idx < len(lines) and _SETEXT_RE.match(lines[idx]):
            level = 1 if lines[idx].startswith("=") else 2
            if line.strip():
                _add_heading(headings, slugger, level, line.strip(), idx,
                             min_level, max_level)
    return headings


def _add_heading(headings, slugger, level, raw, line, min_level, max_level):
    text, explicit = _split_explicit_id(raw)
    text = _strip_inline(text)
    if not text or not (min_level <= level <= max_level):
        return
    slug = slugger.reserve(explicit) if explicit else slugger.slug(text)
    headings.append({"level": level, "text": text, "slug": slug,
                     "line": line})


def build_toc_tree(source, *, min_level=2, max_level=6, reserved=()):
    """Build a nested TOC tree from Markdown text or heading dicts.

    Nodes are ``{level, text, slug, href, children}``. A heading
    nests under the nearest previous heading with a strictly lower
    level; headings at/below ``min_level`` become roots. Heading
    dicts without a slug get one from a shared :class:`Slugger`.
    """
    if isinstance(source, str):
        headings = extract_headings(source, min_level=min_level,
                                    max_level=max_level, reserved=reserved)
    elif isinstance(source, (list, tuple)):
        slugger = Slugger(reserved=reserved)
        headings = []
        for entry in source:
            if not isinstance(entry, dict) or "text" not in entry:
                raise ValueError(f"heading needs a text field: {entry!r}")
            level = entry.get("level", min_level)
            if not (min_level <= level <= max_level):
                continue
            slug = entry.get("slug") or slugger.slug(str(entry["text"]))
            headings.append({"level": level, "text": str(entry["text"]),
                             "slug": slug})
    else:
        raise ValueError("source must be Markdown text or heading dicts")
    roots, stack = [], []  # stack of (level, node), levels strictly rising
    for heading in headings:
        node = {"level": heading["level"], "text": heading["text"],
                "slug": heading["slug"], "href": f"#{heading['slug']}",
                "children": []}
        while stack and stack[-1][0] >= node["level"]:
            stack.pop()
        (stack[-1][1]["children"] if stack else roots).append(node)
        stack.append((node["level"], node))
    return roots


def render_toc_html(tree, *, title="Table of contents"):
    """Render a TOC tree as accessible nested ``<ul>`` HTML in a ``<nav>``."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string")
    if not isinstance(tree, (list, tuple)) or not tree:
        raise ValueError("tree must be a non-empty list")
    parts = [f'<nav aria-label="{html.escape(title, quote=True)}">',
             "<ul class=\"toc\">"]
    _render_nodes_html(tree, parts, depth=0)
    parts.append("</ul></nav>")
    return "".join(parts)


def _render_nodes_html(nodes, parts, depth):
    for node in nodes:
        if not isinstance(node, dict) or not node.get("slug"):
            raise ValueError(f"TOC node needs a slug: {node!r}")
        parts.append(
            f'<li><a href="#{html.escape(str(node["slug"]), quote=True)}">'
            f'{html.escape(str(node["text"]))}</a>')
        if node.get("children"):
            parts.append("<ul>")
            _render_nodes_html(node["children"], parts, depth + 1)
            parts.append("</ul>")
        parts.append("</li>")


def render_toc_markdown(tree):
    """Render a TOC tree as a nested Markdown link list (2-space indent)."""
    if not isinstance(tree, (list, tuple)) or not tree:
        raise ValueError("tree must be a non-empty list")
    lines = []
    _render_nodes_markdown(tree, lines, depth=0)
    return "\n".join(lines)


def _render_nodes_markdown(nodes, lines, depth):
    for node in nodes:
        if not isinstance(node, dict) or not node.get("slug"):
            raise ValueError(f"TOC node needs a slug: {node!r}")
        lines.append(f"{'  ' * depth}- [{node['text']}](#{node['slug']})")
        if node.get("children"):
            _render_nodes_markdown(node["children"], lines, depth + 1)
