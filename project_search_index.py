"""Static client-side search index builder (pure Python, stdlib only).

Builds a lightweight JSON index for case studies in the shape the
site already consumes (``l3-portfolio/site-search-index/v1``:
entries with ``id``, ``title``, ``summary``, ``tags``, ``href`` and
``category``), plus a tiny in-Python ranked search so the index can
be unit-tested without a browser. Strict L3 air-gap: titles,
summaries and tags must not mention ``L2`` / ``GlassThorn``.
"""
import json
import re

SCHEMA = "l3-portfolio/site-search-index/v1"
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_TOKEN_RE = re.compile(r"[a-z0-9]+")
_HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")


class IndexError_(ValueError):
    pass


def tokenize(text):
    """Lowercase word tokens of length >= 2, deduplicated in order."""
    if not isinstance(text, str):
        raise IndexError_("text must be a string")
    seen, tokens = set(), []
    for token in _TOKEN_RE.findall(text.lower()):
        if len(token) >= 2 and token not in seen:
            seen.add(token)
            tokens.append(token)
    return tokens


def _check_air_gap(value, field):
    if isinstance(value, str) and re.search(r"\bL2\b|GlassThorn", value, re.I):
        raise IndexError_(f"{field} breaks the strict L3 air-gap")


def validate_entry(entry):
    """Return a normalized entry dict or raise IndexError_."""
    if not isinstance(entry, dict):
        raise IndexError_("entry must be an object")
    entry_id, title, href = (entry.get("id"), entry.get("title"),
                             entry.get("href"))
    if not isinstance(entry_id, str) or not _ID_RE.match(entry_id.strip()):
        raise IndexError_("id must be a lowercase slug (letters, digits, hyphens)")
    if not isinstance(title, str) or not title.strip():
        raise IndexError_("title must be a non-empty string")
    if not isinstance(href, str) or not href.strip():
        raise IndexError_("href must be a non-empty string")
    summary = entry.get("summary", "")
    if not isinstance(summary, str):
        raise IndexError_("summary must be a string")
    tags = entry.get("tags", [])
    if not isinstance(tags, list) or any(
            not isinstance(t, str) or not t.strip() for t in tags):
        raise IndexError_("tags must be a list of non-empty strings")
    category = entry.get("category", "Case study")
    if not isinstance(category, str) or not category.strip():
        raise IndexError_("category must be a non-empty string")
    _check_air_gap(title, "title")
    _check_air_gap(summary, "summary")
    for tag in tags:
        _check_air_gap(tag, "tag")
    return {"id": entry_id.strip(), "title": title.strip(),
            "summary": summary.strip(),
            "tags": [t.strip() for t in tags],
            "href": href.strip(), "category": category.strip()}


def build_index(entries, *, generated_from=None):
    """Validate, deduplicate by id and sort entries into an index dict."""
    if not isinstance(entries, list) or not entries:
        raise IndexError_("entries must be a non-empty list")
    validated, seen = [], set()
    for entry in entries:
        clean = validate_entry(entry)
        if clean["id"] in seen:
            raise IndexError_(f"duplicate entry id {clean['id']!r}")
        seen.add(clean["id"])
        validated.append(clean)
    validated.sort(key=lambda e: e["id"])
    index = {"schema": SCHEMA, "count": len(validated), "entries": validated}
    if generated_from is not None:
        if not isinstance(generated_from, list) or not generated_from:
            raise IndexError_("generated_from must be a non-empty list")
        index["generated_from"] = [str(g) for g in generated_from]
    return index


def dumps_index(index):
    """Serialize a built index as pretty JSON (trailing newline)."""
    if not isinstance(index, dict) or index.get("schema") != SCHEMA:
        raise IndexError_("index must be a dict built by build_index")
    return json.dumps(index, indent=2, ensure_ascii=False) + "\n"


def search_index(index, query, *, limit=10):
    """Rank entries by query tokens: title x3, tags x2, summary x1."""
    if not isinstance(index, dict) or not isinstance(index.get("entries"), list):
        raise IndexError_("index must be a dict with an entries list")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise IndexError_("limit must be a positive integer")
    tokens = tokenize(query)
    if not tokens:
        return []
    scored = []
    for entry in index["entries"]:
        title_tokens = set(tokenize(entry.get("title", "")))
        tag_tokens = set()
        for tag in entry.get("tags", []):
            tag_tokens.update(tokenize(tag))
        summary_tokens = set(tokenize(entry.get("summary", "")))
        score = (3 * len(set(tokens) & title_tokens)
                 + 2 * len(set(tokens) & tag_tokens)
                 + len(set(tokens) & summary_tokens))
        if score:
            scored.append((score, entry))
    scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    return [entry for _, entry in scored[:limit]]


def index_markdown(markdown, *, href, entry_id=None, tags=None,
                   category="Case study"):
    """Build an entry from a case-study markdown file.

    Title comes from the first H1; summary is the first non-heading
    paragraph outside fenced code, truncated to 280 characters.
    """
    if not isinstance(markdown, str) or not markdown.strip():
        raise IndexError_("markdown must be a non-empty string")
    title, summary, in_fence = None, "", False
    for line in markdown.splitlines():
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        heading = _HEADING_RE.match(line)
        if heading and line.startswith("# ") and title is None:
            title = heading.group(1).strip()
            continue
        if title is not None and not summary and line.strip() \
                and not line.startswith("#"):
            summary = re.sub(r"\s+", " ", line.strip())[:280]
            break
    if not title:
        raise IndexError_("markdown has no H1 title")
    entry = {"id": entry_id or _slug(title), "title": title,
             "summary": summary, "href": href,
             "tags": list(tags or []), "category": category}
    return validate_entry(entry)


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "entry"
