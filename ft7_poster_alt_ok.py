"""Project cover poster alt-text validator (pure Python, stdlib only).

Poster-specific companion to ``ft7_alt_text_audit`` (generic ``<img>``
scan): validates cover/poster alt text on card metadata dicts and on
poster ``<img>`` tags, requiring descriptive, non-generic text.

Rules (issue codes): ``missing_alt`` (attribute absent), ``empty_alt``
(blank, unless ``decorative``), ``too_short`` (< ``min_words`` words),
``too_long`` (> ``max_chars``), ``generic`` (exact generic phrase or
only generic words, e.g. "cover image"), ``redundant_prefix``
("image of ...", "poster of ..."), ``filename_like`` (ends in an image
extension or equals the src basename stem), ``repeats_title`` (alt is
just the card title), ``air_gap`` (L2/GlassThorn/ZWork/Probate leak).
Strict L2/L3 air-gap.
"""
import re
from html.parser import HTMLParser
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/ft7-poster-alt-ok/v1"
DEFAULT_MIN_WORDS = 4
DEFAULT_MAX_CHARS = 200
_GENERIC = {
    "image", "poster", "cover", "cover image", "poster image",
    "project poster", "project cover", "placeholder", "screenshot",
    "photo", "picture", "graphic", "banner", "hero image",
}
_GENERIC_WORDS = {
    "image", "poster", "cover", "project", "placeholder", "screenshot",
    "photo", "picture", "graphic", "banner", "hero", "of", "the", "a",
}
_REDUNDANT_PREFIXES = ("image of", "picture of", "photo of", "poster of",
                       "screenshot of", "graphic of", "cover of")
_EXT_RE = re.compile(r"\.(png|jpe?g|gif|webp|svg|avif|bmp)$", re.I)
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate", re.I)
_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['\u2019-][A-Za-z0-9]+)*")


class PosterAltError(ValueError):
    """Raised for malformed entries or options."""


def _validate_options(min_words, max_chars):
    if isinstance(min_words, bool) or not isinstance(min_words, int) or min_words < 1:
        raise PosterAltError(f"min_words must be a positive int, got {min_words!r}")
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) or max_chars < 1:
        raise PosterAltError(f"max_chars must be a positive int, got {max_chars!r}")


def _src_stem(src):
    if not isinstance(src, str) or not src.strip():
        return ""
    name = urlparse(src.strip()).path.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[0] if "." in name else name


def check_poster_alt(entry, *, min_words=DEFAULT_MIN_WORDS,
                     max_chars=DEFAULT_MAX_CHARS):
    """Return issue codes for one poster entry dict.

    Entry keys: ``alt``/``alt_text`` (``None`` or absent = missing),
    ``src``/``poster``/``image``, optional ``title`` and ``decorative``.
    """
    _validate_options(min_words, max_chars)
    if not isinstance(entry, dict):
        raise PosterAltError(f"entry must be a dict, got {entry!r}")
    alt = entry.get("alt", entry.get("alt_text"))
    src = entry.get("src", entry.get("poster", entry.get("image", "")))
    title = entry.get("title")
    decorative = bool(entry.get("decorative", False))
    if alt is None:
        return ["missing_alt"]
    if not isinstance(alt, str):
        raise PosterAltError(f"alt must be a string, got {alt!r}")
    text = alt.strip()
    if not text:
        return [] if decorative else ["empty_alt"]
    issues = []
    if len(text) > max_chars:
        issues.append("too_long")
    words = _WORD_RE.findall(text)
    if len(words) < min_words:
        issues.append("too_short")
    normalized = text.lower().strip(" .!?:;\"'")
    if normalized in _GENERIC or (
            len(words) <= 4 and words
            and all(w.lower() in _GENERIC_WORDS for w in words)):
        issues.append("generic")
    if normalized.startswith(_REDUNDANT_PREFIXES):
        issues.append("redundant_prefix")
    stem = _src_stem(src)
    if _EXT_RE.search(text) or (stem and text.lower() == stem.lower()):
        issues.append("filename_like")
    if isinstance(title, str) and title.strip() and text.lower() == title.strip().lower():
        issues.append("repeats_title")
    if _AIRGAP_RE.search(text):
        issues.append("air_gap")
    return issues


def is_poster_alt_ok(entry, **kwargs):
    """True iff the entry's poster alt text has no issues."""
    return not check_poster_alt(entry, **kwargs)


def check_posters(entries, **kwargs):
    """Batch-check poster entries (list or ``{posters|cards|items}`` wrapper)."""
    if isinstance(entries, dict):
        for key in ("posters", "cards", "items"):
            if key in entries:
                entries = entries[key]
                break
        else:
            raise PosterAltError("entries dict needs 'posters', 'cards', or 'items'")
    if isinstance(entries, (str, dict)) or not isinstance(entries, (list, tuple)):
        raise PosterAltError("entries must be a list of dicts")
    posters = []
    counts = {}
    for entry in entries:
        issues = check_poster_alt(entry, **kwargs)
        for code in issues:
            counts[code] = counts.get(code, 0) + 1
        posters.append({
            "id": entry.get("id") if isinstance(entry, dict) else None,
            "src": entry.get("src", entry.get("poster", entry.get("image", "")))
            if isinstance(entry, dict) else "",
            "alt": entry.get("alt", entry.get("alt_text")) if isinstance(entry, dict) else None,
            "ok": not issues, "issues": issues,
        })
    return {"schema": SCHEMA, "ok": all(p["ok"] for p in posters),
            "total": len(posters),
            "with_issues": sum(not p["ok"] for p in posters),
            "counts": counts, "posters": posters}


class _PosterParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.entries = []

    def handle_starttag(self, tag, attrs):
        if tag != "img":
            return
        values = dict(attrs)
        marker = " ".join(str(values.get(k, "")) for k in ("class", "id", "data-poster"))
        if "poster" not in marker.lower() and "poster" not in str(values.get("src", "")).lower():
            return
        self.entries.append({
            "id": values.get("data-id", values.get("id")),
            "src": values.get("src", ""),
            "alt": values.get("alt"),
            "title": values.get("title"),
        })


def extract_posters(html):
    """Extract poster ``<img>`` entries (class/id/data-poster/src marker)."""
    if not isinstance(html, str):
        raise PosterAltError(f"html must be a string, got {type(html).__name__}")
    parser = _PosterParser()
    parser.feed(html)
    return parser.entries


def check_html(html, **kwargs):
    """Check poster ``<img>`` tags in an HTML string."""
    return check_posters(extract_posters(html), **kwargs)


def render_markdown(report):
    """Render a batch report as a Markdown table."""
    lines = ["| id | src | alt | ok | issues |", "|---|---|---|---|---|"]
    for poster in report["posters"]:
        alt = poster["alt"] if poster["alt"] is not None else "(missing)"
        lines.append(f"| {poster['id'] or ''} | `{poster['src']}` | {alt} "
                     f"| {poster['ok']} | {', '.join(poster['issues']) or '-'} |")
    return "\n".join(lines) + "\n"
