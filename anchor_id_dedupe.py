"""HTML section-ID deduplicator for nested case-study headings.

Pure Python, stdlib only. Generates unique, URL-safe DOM ``id`` values for
``<h1>``-``<h6>`` headings in document order, preserving valid explicit
ids, suffixing repeats (``results``, ``results-2``, ``results-3``) and
skipping suffixes already taken by a literal heading. Also builds a
nested outline tree from the assigned ids and can inject the ids back
into HTML source.

Strict L3 air-gap: headings mentioning L2 / GlassThorn / consulting /
SOW are rejected when ``strict_air_gap`` is on (the default).
"""

import html as _html
import re
import unicodedata
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/anchor-id-dedupe/v1"

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_TAG_RE = re.compile(r"<[^>]+>")
_HEADING_TAG_RE = re.compile(
    r"<(h[1-6])(\s[^>]*)?>", re.IGNORECASE
)
_ATTR_ID_RE = re.compile(r"""\bid\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)
_AIR_GAP_RE = re.compile(r"\bL2\b|\bGlassThorn\b|\bconsulting\b|\bSOW\b", re.IGNORECASE)
_HEADING_TAGS = {f"h{i}" for i in range(1, 7)}


class AnchorError(ValueError):
    pass


def _visible_text(text):
    """Strip inline HTML, decode entities, collapse whitespace."""
    if not isinstance(text, str):
        raise AnchorError("heading text must be a string")
    text = _TAG_RE.sub("", text)
    return re.sub(r"\s+", " ", _html.unescape(text)).strip()


def slugify_heading(text, *, fallback="section"):
    """URL-safe slug for one heading's visible text.

    Unicode is transliterated to ASCII where possible (``Café`` ->
    ``cafe``); anything else non-alphanumeric becomes a hyphen, runs
    collapse, and an empty result falls back to ``fallback``.
    """
    visible = _visible_text(text)
    ascii_text = (
        unicodedata.normalize("NFKD", visible)
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    return slug or fallback


def air_gap_violations(text):
    """Return the air-gap terms found in ``text`` (in match order)."""
    return [m.group(0) for m in _AIR_GAP_RE.finditer(_visible_text(text))]


def _check_air_gap(text, strict):
    if strict:
        found = air_gap_violations(text)
        if found:
            raise AnchorError(
                f"heading breaks the strict L3 air-gap: {found[0]!r} in {text!r}"
            )


class AnchorDeduplicator:
    """Stateful unique-id generator, in document order.

    ``reserved`` ids (e.g. ids already used by non-heading elements)
    are taken first and never handed out again.
    """

    def __init__(self, reserved=()):
        self._used = set()
        for item in reserved:
            if not isinstance(item, str) or not item:
                raise AnchorError("reserved ids must be non-empty strings")
            self._used.add(item.lower())

    @property
    def used(self):
        return tuple(sorted(self._used))

    def _claim(self, base):
        if base not in self._used:
            self._used.add(base)
            return base
        n = 2
        while f"{base}-{n}" in self._used:
            n += 1
        candidate = f"{base}-{n}"
        self._used.add(candidate)
        return candidate

    def register(self, text, *, explicit_id=None, strict_air_gap=True):
        """Return a unique id for a heading.

        A valid explicit id is kept verbatim (lowercased) when free;
        a duplicate or invalid one is slugified and suffixed as needed.
        """
        _check_air_gap(text, strict_air_gap)
        if explicit_id:
            normalized = str(explicit_id).strip().lower()
            if _ID_RE.match(normalized):
                return self._claim(normalized)
        return self._claim(slugify_heading(text))

    def register_id(self, raw_id):
        """Claim an already-slug-shaped id, suffixing repeats."""
        normalized = str(raw_id).strip().lower()
        if not _ID_RE.match(normalized):
            raise AnchorError(f"id is not URL-safe: {raw_id!r}")
        return self._claim(normalized)


def dedupe_ids(ids, *, reserved=()):
    """Deduplicate a sequence of raw ids, preserving order."""
    deduper = AnchorDeduplicator(reserved=reserved)
    return [deduper.register_id(raw) for raw in ids]


def _normalize_heading(entry):
    """Accept dict / (level, text[, id]) / plain text; return a dict."""
    if isinstance(entry, str):
        return {"level": 2, "text": entry, "id": None}
    if isinstance(entry, (tuple, list)):
        if len(entry) == 2:
            level, text = entry
            explicit = None
        elif len(entry) == 3:
            level, text, explicit = entry
        else:
            raise AnchorError(f"heading tuple needs 2 or 3 items: {entry!r}")
    elif isinstance(entry, dict):
        level = entry.get("level", 2)
        text = entry.get("text", entry.get("heading", ""))
        explicit = entry.get("id") or entry.get("explicit_id")
    else:
        raise AnchorError(f"unsupported heading entry: {entry!r}")
    if not isinstance(level, int) or isinstance(level, bool) or not 1 <= level <= 6:
        raise AnchorError(f"heading level must be 1-6, got {level!r}")
    if not isinstance(text, str) or not text.strip():
        raise AnchorError("heading text must be a non-empty string")
    return {"level": level, "text": text, "id": explicit}


def dedupe_headings(headings, *, reserved=(), strict_air_gap=True):
    """Assign unique ids to headings, in order.

    Returns new dicts ``{level, text, id, slug}``; inputs are not
    mutated. ``slug`` is the unsuffixed slugify of the text (or the
    normalized explicit id when valid).
    """
    deduper = AnchorDeduplicator(reserved=reserved)
    out = []
    for entry in headings:
        heading = _normalize_heading(entry)
        _check_air_gap(heading["text"], strict_air_gap)
        if heading["id"] and _ID_RE.match(str(heading["id"]).strip().lower()):
            slug = str(heading["id"]).strip().lower()
        else:
            slug = slugify_heading(heading["text"])
        assigned = deduper.register(
            heading["text"], explicit_id=heading["id"], strict_air_gap=False
        )
        out.append({**heading, "slug": slug, "assigned_id": assigned, "id": assigned})
    return out


def build_outline(assigned_headings):
    """Nest assigned headings (see :func:`dedupe_headings`) by level.

    A heading nests under the nearest previous heading of lower level;
    skipped levels still nest. Returns root nodes, each
    ``{level, text, id, slug, children}``.
    """
    roots = []
    stack = []
    for heading in assigned_headings:
        node = {
            "level": heading["level"],
            "text": heading["text"],
            "id": heading.get("assigned_id", heading.get("id")),
            "slug": heading.get("slug"),
            "children": [],
        }
        while stack and stack[-1]["level"] >= node["level"]:
            stack.pop()
        if stack:
            stack[-1]["children"].append(node)
        else:
            roots.append(node)
        stack.append(node)
    return roots


class _HeadingExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self._current = None

    def handle_starttag(self, tag, attrs):
        if tag in _HEADING_TAGS and self._current is None:
            self._current = {
                "level": int(tag[1]),
                "text": "",
                "id": dict(attrs).get("id"),
            }

    def handle_data(self, data):
        if self._current is not None:
            self._current["text"] += data

    def handle_endtag(self, tag):
        if self._current is not None and tag == f"h{self._current['level']}":
            self._current["text"] = re.sub(r"\s+", " ", self._current["text"]).strip()
            self.headings.append(self._current)
            self._current = None


def extract_html_headings(html_text):
    """Extract ``{level, text, id}`` for each ``<h1>``-``<h6>`` in order."""
    parser = _HeadingExtractor()
    parser.feed(html_text)
    parser.close()
    return parser.headings


def find_duplicate_ids(ids):
    """Return ``{id: count}`` for ids occurring more than once, in order."""
    counts = {}
    for raw in ids:
        key = str(raw).strip().lower()
        counts[key] = counts.get(key, 0) + 1
    return {key: n for key, n in counts.items() if n > 1}


def validate_ids(ids):
    """Audit ids: return ``[{id, problem}]`` for duplicates / non-URL-safe."""
    problems = []
    seen = set()
    for raw in ids:
        key = str(raw).strip().lower()
        if not _ID_RE.match(key):
            problems.append({"id": raw, "problem": "not URL-safe"})
        elif key in seen:
            problems.append({"id": raw, "problem": "duplicate"})
        seen.add(key)
    return problems


def inject_ids_into_html(html_text, *, reserved=(), strict_air_gap=True):
    """Rewrite heading tags in ``html_text`` with deduplicated ids.

    Existing ``id`` attributes are kept when valid and free, otherwise
    replaced; other attributes and all non-heading markup are preserved
    verbatim. Returns ``(rewritten_html, assigned_headings)``.
    """
    headings = extract_html_headings(html_text)
    assigned = dedupe_headings(
        headings, reserved=reserved, strict_air_gap=strict_air_gap
    )
    if not assigned:
        return html_text, assigned
    iterator = iter(assigned)
    # Only the opening tag is rewritten; heading text is untouched.
    def _replace(match):
        heading = next(iterator)
        attrs = match.group(2) or ""
        if _ATTR_ID_RE.search(attrs):
            new_attrs = _ATTR_ID_RE.sub(
                f'id="{heading["id"]}"', attrs, count=1
            )
            return f"<{match.group(1)}{new_attrs}>"
        return f'<{match.group(1)} id="{heading["id"]}"{attrs}>'

    rewritten = _HEADING_TAG_RE.sub(_replace, html_text)
    return rewritten, assigned
