"""Numbered bibliography formatter for case-study references (pure Python).

Renders structured entries as a numbered plain-text bibliography or an
accessible HTML ``<ol>``, with URL hygiene (tracking-parameter removal,
trailing-punctuation stripping) and first-wins duplicate collapsing.
Input entries are dicts with ``title`` (required) plus optional
``authors``, ``year``, ``url``, ``publisher`` (alias ``source``),
``accessed`` (YYYY-MM-DD) and ``note``. Strict L3 air-gap: no
``L2`` / ``GlassThorn`` in title, authors, publisher or note.
"""
import html
import re
from datetime import date
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SCHEMA = "l3-portfolio/citation-bib/v1"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TRACKING_KEYS = {"fbclid", "gclid", "utm_source", "utm_medium", "utm_campaign",
                  "utm_term", "utm_content", "utm_id"}


class BibError(ValueError):
    pass


def _air_gap(value, field):
    if isinstance(value, str) and re.search(r"\bL2\b|GlassThorn", value, re.I):
        raise BibError(f"{field} breaks the strict L3 air-gap")


def normalize_url(url):
    """Clean a URL: strip surrounding/trailing punctuation, drop tracking params.

    Raises BibError unless the result is an http(s) URL without spaces.
    """
    if not isinstance(url, str) or not url.strip():
        raise BibError("url must be a non-empty string")
    cleaned = url.strip().rstrip(".,;)]}'\"")
    if " " in cleaned:
        raise BibError("url must not contain spaces")
    parts = urlsplit(cleaned)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise BibError("url must be an http(s) URL")
    if parts.query:
        kept = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
                if k.lower() not in _TRACKING_KEYS]
        cleaned = urlunsplit((parts.scheme, parts.netloc, parts.path,
                              urlencode(kept), parts.fragment))
    return cleaned


def _dot(segment):
    return segment if segment.endswith(".") else segment + "."


def normalize_entry(data):
    """Return a normalized entry dict or raise BibError."""
    if not isinstance(data, dict):
        raise BibError("entry must be an object")
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        raise BibError("title must be a non-empty string")
    _air_gap(title, "title")
    out = {"title": title.strip()}
    authors = data.get("authors")
    if authors is not None:
        if not isinstance(authors, list) or not authors:
            raise BibError("authors must be a non-empty list")
        for author in authors:
            if not isinstance(author, str) or not author.strip():
                raise BibError("authors must be non-empty strings")
            _air_gap(author, "authors")
        out["authors"] = [a.strip() for a in authors]
    year = data.get("year")
    if year is not None:
        if isinstance(year, bool) or not isinstance(year, int) or not 1900 <= year <= 2100:
            raise BibError("year must be an integer between 1900 and 2100")
        out["year"] = year
    if data.get("url") is not None:
        out["url"] = normalize_url(data["url"])
    publisher = data.get("publisher", data.get("source"))
    if publisher is not None:
        if not isinstance(publisher, str) or not publisher.strip():
            raise BibError("publisher must be a non-empty string")
        _air_gap(publisher, "publisher")
        out["publisher"] = publisher.strip()
    accessed = data.get("accessed")
    if accessed is not None:
        if not isinstance(accessed, str) or not _DATE_RE.match(accessed.strip()):
            raise BibError("accessed must be YYYY-MM-DD")
        try:
            date.fromisoformat(accessed.strip())
        except ValueError:
            raise BibError("accessed must be a real calendar date")
        out["accessed"] = accessed.strip()
    if data.get("note") is not None:
        if not isinstance(data["note"], str) or not data["note"].strip():
            raise BibError("note must be a non-empty string")
        _air_gap(data["note"], "note")
        out["note"] = data["note"].strip()
    return out


def _dedupe_key(entry):
    if "url" in entry:
        return ("url", entry["url"])
    title_key = re.sub(r"[^a-z0-9]+", " ", entry["title"].lower()).strip()
    return ("title", title_key, entry.get("year"))


def dedupe_entries(entries):
    """Normalize entries, collapsing duplicates (first wins, order preserved)."""
    if not isinstance(entries, (list, tuple)):
        raise BibError("entries must be a list")
    seen, out = set(), []
    for raw in entries:
        entry = normalize_entry(raw)
        key = _dedupe_key(entry)
        if key not in seen:
            seen.add(key)
            out.append(entry)
    return out


def _format_authors(authors):
    return " and ".join(authors)


def format_entry(entry, index):
    """Render one normalized entry as ``[index] ...`` plain text."""
    if isinstance(index, bool) or not isinstance(index, int) or index < 1:
        raise BibError("index must be a positive integer")
    parts = []
    if "authors" in entry:
        parts.append(_dot(_format_authors(entry["authors"])))
    parts.append(_dot(entry["title"]))
    if "publisher" in entry:
        parts.append(_dot(entry["publisher"]))
    if "year" in entry:
        parts.append(str(entry["year"]) + ".")
    if "url" in entry:
        segment = entry["url"]
        if "accessed" in entry:
            segment += f" (accessed {entry['accessed']})"
        parts.append(segment + ".")
    if "note" in entry:
        parts.append(_dot(entry["note"]))
    return f"[{index}] " + " ".join(parts)


def _sort_key(entry):
    author = entry["authors"][0].lower() if entry.get("authors") else ""
    return (author, entry["title"].lower())


def format_bibliography(entries, *, sort=False):
    """Render a numbered plain-text bibliography (trailing newline)."""
    deduped = dedupe_entries(entries)
    if sort:
        deduped.sort(key=_sort_key)
    return "".join(format_entry(e, i) + "\n" for i, e in enumerate(deduped, 1))


def render_bibliography_html(entries, *, sort=False):
    """Render an accessible HTML ``<ol>``; URLs become links, text escaped."""
    deduped = dedupe_entries(entries)
    if sort:
        deduped.sort(key=_sort_key)
    items = []
    for entry in deduped:
        segments = []
        if "authors" in entry:
            segments.append(_dot(html.escape(_format_authors(entry["authors"]))))
        segments.append(_dot(html.escape(entry["title"])))
        if "publisher" in entry:
            segments.append(_dot(html.escape(entry["publisher"])))
        if "year" in entry:
            segments.append(str(entry["year"]) + ".")
        if "url" in entry:
            link = f'<a href="{html.escape(entry["url"], quote=True)}">{html.escape(entry["url"])}</a>'
            if "accessed" in entry:
                link += f" (accessed {html.escape(entry['accessed'])})"
            segments.append(link + ".")
        if "note" in entry:
            segments.append(_dot(html.escape(entry["note"])))
        items.append(f"  <li>{' '.join(segments)}</li>")
    body = "\n".join(items)
    return (f'<ol data-schema="{SCHEMA}">\n{body}\n</ol>\n' if body
            else f'<ol data-schema="{SCHEMA}"></ol>\n')
