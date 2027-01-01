"""Sequential Figure numbering and cross-reference index for case studies.

Pure Python, stdlib only. Figures are numbered globally (not per
section) in document order, starting at 1, and each gets a stable,
URL-safe anchor (``fig-<slug>`` by default, or a valid explicit id).
Captions render as ``Figure N. <caption>`` and prose references such
as ``Figure 2`` / ``Fig. 2`` / ``[fig-2]`` resolve against the index.

Strict L3 air-gap: captions, sections, and alt text mentioning L2 /
GlassThorn / consulting / SOW are rejected.
"""

import html as _html
import re
import unicodedata
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/figure-num-index/v1"

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_TAG_RE = re.compile(r"<[^>]+>")
_AIR_GAP_RE = re.compile(r"\bL2\b|\bGlassThorn\b|\bconsulting\b|\bSOW\b", re.IGNORECASE)
_REF_RE = re.compile(
    r"\b(?:Figure|Fig\.)\s+(\d+)\b|\[(fig-[a-z0-9][a-z0-9_-]*)\]",
    re.IGNORECASE,
)


class FigureError(ValueError):
    pass


def _visible_text(text):
    if not isinstance(text, str):
        raise FigureError("text must be a string")
    return re.sub(r"\s+", " ", _html.unescape(_TAG_RE.sub("", text))).strip()


def _slug(text, *, fallback="figure"):
    ascii_text = (
        unicodedata.normalize("NFKD", _visible_text(text))
        .encode("ascii", "ignore")
        .decode("ascii")
    )
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-") or fallback


def _check_air_gap(text, field):
    if not isinstance(text, str):
        return
    found = _AIR_GAP_RE.search(text)
    if found:
        raise FigureError(f"{field} breaks the strict L3 air-gap: {found.group(0)!r}")


def validate_figure(figure):
    """Normalize one figure dict to ``{caption, section, id?, alt?, src?}``.

    ``caption`` is required; ``section`` defaults to ``"general"``.
    Accepts ``anchor`` as an alias for ``id``.
    """
    if isinstance(figure, str):
        figure = {"caption": figure}
    if not isinstance(figure, dict):
        raise FigureError(f"figure must be a dict, got {type(figure).__name__}")
    caption = figure.get("caption") or figure.get("title") or ""
    if not isinstance(caption, str) or not caption.strip():
        raise FigureError("figure requires a non-empty caption")
    caption = _visible_text(caption)
    section = figure.get("section") or "general"
    if not isinstance(section, str) or not section.strip():
        raise FigureError("figure section must be a non-empty string")
    normalized = {
        "caption": caption,
        "section": section.strip(),
    }
    for key in ("id", "alt", "src"):
        if figure.get(key):
            normalized[key] = str(figure[key]).strip()
    if figure.get("anchor") and not normalized.get("id"):
        normalized["id"] = str(figure["anchor"]).strip()
    _check_air_gap(caption, "caption")
    _check_air_gap(normalized["section"], "section")
    _check_air_gap(normalized.get("alt", ""), "alt")
    return normalized


class FigureNumberer:
    """Stateful sequential numberer; numbers are never reused."""

    def __init__(self, *, start=1, reserved=()):
        if not isinstance(start, int) or isinstance(start, bool) or start < 1:
            raise FigureError(f"start must be a positive integer, got {start!r}")
        self._next = start
        self._used = set()
        for item in reserved:
            if not isinstance(item, str) or not item:
                raise FigureError("reserved anchors must be non-empty strings")
            self._used.add(item.lower())
        self.records = []

    def _claim_anchor(self, base):
        if base not in self._used:
            self._used.add(base)
            return base
        n = 2
        while f"{base}-{n}" in self._used:
            n += 1
        anchor = f"{base}-{n}"
        self._used.add(anchor)
        return anchor

    def register(self, figure):
        """Number one figure and return its record.

        Record: ``{number, label, anchor, caption, section, slug}``
        plus ``alt``/``src`` when supplied. A valid explicit id is kept
        (lowercased); otherwise the anchor is ``fig-<caption slug>``.
        """
        normalized = validate_figure(figure)
        explicit = normalized.get("id", "").lower()
        if _ID_RE.match(explicit):
            anchor = self._claim_anchor(explicit)
            slug = explicit
        else:
            slug = _slug(normalized["caption"])
            anchor = self._claim_anchor(f"fig-{slug}")
        record = {
            "number": self._next,
            "label": f"Figure {self._next}",
            "anchor": anchor,
            "slug": slug,
            "caption": normalized["caption"],
            "section": normalized["section"],
        }
        for key in ("alt", "src"):
            if normalized.get(key):
                record[key] = normalized[key]
        self._next += 1
        self.records.append(record)
        return record

    def register_many(self, figures):
        return [self.register(figure) for figure in figures]


def number_figures(figures, *, start=1, reserved=()):
    """Number figures in document order; return the list of records."""
    return FigureNumberer(start=start, reserved=reserved).register_many(figures)


def build_index(records):
    """Map anchor -> record for a list of numbered records."""
    index = {}
    for record in records:
        if record["anchor"] in index:
            raise FigureError(f"duplicate anchor in records: {record['anchor']!r}")
        index[record["anchor"]] = record
    return index


def resolve_reference(ref, index):
    """Resolve an int, ``"Figure 2"``, ``"Fig. 2"``, or anchor to a record.

    Raises :class:`FigureError` when the reference matches nothing.
    """
    if isinstance(ref, int) and not isinstance(ref, bool):
        for record in index.values():
            if record["number"] == ref:
                return record
        raise FigureError(f"no Figure {ref} in index")
    if not isinstance(ref, str):
        raise FigureError(f"reference must be int or str, got {ref!r}")
    match = re.fullmatch(r"\s*(?:Figure|Fig\.)\s+(\d+)\s*", ref, re.IGNORECASE)
    if match:
        return resolve_reference(int(match.group(1)), index)
    key = ref.strip().lower()
    if key in index:
        return index[key]
    raise FigureError(f"no figure with anchor {ref!r}")


def find_references(text):
    """Scan prose for ``Figure N`` / ``Fig. N`` / ``[fig-<anchor>]`` refs.

    Returns ``[{raw, kind: 'number'|'anchor', number|anchor}]`` in order.
    """
    if not isinstance(text, str):
        raise FigureError("text must be a string")
    found = []
    for match in _REF_RE.finditer(text):
        if match.group(1):
            found.append(
                {"raw": match.group(0), "kind": "number", "number": int(match.group(1))}
            )
        else:
            found.append(
                {"raw": match.group(0), "kind": "anchor", "anchor": match.group(2).lower()}
            )
    return found


def check_references(text, records):
    """Audit prose references against numbered records.

    Returns ``{dangling: [...], unreferenced: [anchors...]}`` where
    dangling holds the raw reference strings with no matching figure.
    """
    index = build_index(records)
    dangling = []
    referenced = set()
    for ref in find_references(text):
        try:
            record = resolve_reference(
                ref["number"] if ref["kind"] == "number" else ref["anchor"], index
            )
        except FigureError:
            dangling.append(ref["raw"])
        else:
            referenced.add(record["anchor"])
    unreferenced = [r["anchor"] for r in records if r["anchor"] not in referenced]
    return {"dangling": dangling, "unreferenced": unreferenced}


def by_section(records):
    """Group records by section, preserving document order within groups."""
    grouped = {}
    for record in records:
        grouped.setdefault(record["section"], []).append(record)
    return grouped


def render_caption(record):
    """Return ``Figure N. <caption>`` for a numbered record."""
    return f"{record['label']}. {record['caption']}"


def render_figure_html(record):
    """Render ``<figure id=...>`` with an escaped caption; no ``<img>`` unless src given."""
    parts = [f'<figure id="{_html.escape(record["anchor"], quote=True)}">']
    if record.get("src"):
        parts.append(
            f'  <img src="{_html.escape(record["src"], quote=True)}"'
            f' alt="{_html.escape(record.get("alt", ""), quote=True)}">'
        )
    parts.append(
        f"  <figcaption>{_html.escape(render_caption(record))}</figcaption>"
    )
    parts.append("</figure>")
    return "\n".join(parts)


def render_index_markdown(records):
    """Markdown table: number, label, anchor, section, caption."""
    lines = [
        "| Number | Label | Anchor | Section | Caption |",
        "|---:|---|---|---|---|",
    ]
    for record in records:
        caption = record["caption"].replace("|", "\\|")
        lines.append(
            f"| {record['number']} | {record['label']} | "
            f"`{record['anchor']}` | {record['section']} | {caption} |"
        )
    return "\n".join(lines)


class _FigureExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.figures = []
        self._current = None
        self._in_caption = False

    def handle_starttag(self, tag, attrs):
        if tag == "figure" and self._current is None:
            self._current = {"caption": "", "id": dict(attrs).get("id")}
        elif tag == "figcaption" and self._current is not None:
            self._in_caption = True

    def handle_data(self, data):
        if self._current is not None and self._in_caption:
            self._current["caption"] += data

    def handle_endtag(self, tag):
        if tag == "figcaption":
            self._in_caption = False
        elif tag == "figure" and self._current is not None:
            self._current["caption"] = re.sub(
                r"\s+", " ", self._current["caption"]
            ).strip()
            self.figures.append(self._current)
            self._current = None


def extract_html_figures(html_text):
    """Extract ``{caption, id}`` for each ``<figure>`` with a ``<figcaption>``.

    A leading ``Figure N.`` prefix on the caption is stripped, so the
    result feeds straight into :func:`number_figures`.
    """
    parser = _FigureExtractor()
    parser.feed(html_text)
    parser.close()
    out = []
    for figure in parser.figures:
        caption = re.sub(
            r"^\s*(?:Figure|Fig\.)\s+\d+\s*\.?\s*", "", figure["caption"], flags=re.IGNORECASE
        )
        if caption:
            out.append({"caption": caption, "id": figure["id"]})
    return out
