"""Compact inverted keyword index for client-side case-study filtering.

Pure Python, stdlib only. Unlike ``project_search_index`` (an entry
list with a ranked search), this builds a true inverted index:
``terms`` maps each keyword to the sorted card ids containing it, and
``facets`` counts cards per category / tag / status. The result
serializes as one compact JSON blob (``dumps_index``) a static page
can fetch and filter without a server. No I/O, no network, no
``tools/*_cli.py`` wrapper.

Cards are dicts ``{id, title, href?, summary?, tags?, categories?,
status?}``. ``id`` must be a slug; duplicate ids are rejected.
Title, summary and tags are checked against the strict L2/L3 air-gap
(no ``L2`` / ``GlassThorn``). Tokenization is lowercase word tokens
of length >= 2 minus a small stopword list; no stemming, so the
index is deterministic and reproducible.
"""
import json
import re

SCHEMA = "l3-portfolio/card-filter-index/v1"
_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "into",
    "over", "under", "using", "used", "use", "are", "was", "were",
    "our", "your", "their", "its", "not", "but", "all", "any",
})


class CardError(ValueError):
    pass


def tokenize(text, *, min_length=2):
    """Lowercase word tokens >= ``min_length``, stopwords removed, deduped in order."""
    if not isinstance(text, str) or not text.strip():
        return []
    seen, out = set(), []
    for token in _TOKEN_RE.findall(text.lower()):
        if len(token) >= min_length and token not in STOPWORDS and token not in seen:
            seen.add(token)
            out.append(token)
    return out


def _check_air_gap(value, field):
    if isinstance(value, str) and re.search(r"\bL2\b|GlassThorn", value, re.I):
        raise CardError(f"{field} breaks the strict L3 air-gap")


def _string_list(value, field):
    if value is None:
        return []
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    if isinstance(value, (list, tuple)) and all(isinstance(v, str) for v in value):
        return [v.strip() for v in value if v.strip()]
    raise CardError(f"{field} must be a string or list of strings")


def validate_card(card):
    """Return a normalized card dict or raise CardError."""
    if not isinstance(card, dict):
        raise CardError(f"card must be a dict: {card!r}")
    card_id = card.get("id")
    if not isinstance(card_id, str) or not _ID_RE.match(card_id):
        raise CardError(f"card id must be a slug: {card_id!r}")
    title = card.get("title")
    if not isinstance(title, str) or not title.strip():
        raise CardError(f"card {card_id!r} needs a non-empty title")
    href = card.get("href")
    if href is not None and (not isinstance(href, str) or not href.strip()):
        raise CardError(f"card {card_id!r} href must be a non-empty string")
    summary = card.get("summary") or ""
    if not isinstance(summary, str):
        raise CardError(f"card {card_id!r} summary must be a string")
    tags = _string_list(card.get("tags"), f"card {card_id!r} tags")
    categories = _string_list(card.get("categories"), f"card {card_id!r} categories")
    status = card.get("status")
    if status is not None and (not isinstance(status, str) or not status.strip()):
        raise CardError(f"card {card_id!r} status must be a non-empty string")
    _check_air_gap(title, f"card {card_id!r} title")
    _check_air_gap(summary, f"card {card_id!r} summary")
    for tag in tags:
        _check_air_gap(tag, f"card {card_id!r} tag")
    return {"id": card_id, "title": title.strip(),
            "href": href.strip() if href else None,
            "summary": summary.strip(), "tags": tags,
            "categories": categories,
            "status": status.strip() if status else None}


def _facet_counts(values_by_card, field):
    counts = {}
    for card in values_by_card:
        for value in dict.fromkeys(card[field]):
            counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def build_filter_index(cards):
    """Validate cards and build ``{schema, cards, terms, facets, stats}``."""
    if not isinstance(cards, (list, tuple)) or not cards:
        raise CardError("cards must be a non-empty list")
    normalized, seen = [], set()
    for card in cards:
        validated = validate_card(card)
        if validated["id"] in seen:
            raise CardError(f"duplicate card id: {validated['id']}")
        seen.add(validated["id"])
        normalized.append(validated)
    terms = {}
    for card in normalized:
        tokens = set()
        for field in ("title", "summary"):
            tokens.update(tokenize(card[field]))
        for tag in card["tags"]:
            tokens.update(tokenize(tag))
        for category in card["categories"]:
            tokens.update(tokenize(category))
        for token in tokens:
            terms.setdefault(token, []).append(card["id"])
    for ids in terms.values():
        ids.sort()
    return {"schema": SCHEMA,
            "cards": [{k: v for k, v in c.items() if v not in (None, "")}
                      for c in normalized],
            "terms": dict(sorted(terms.items())),
            "facets": {"categories": _facet_counts(normalized, "categories"),
                       "tags": _facet_counts(normalized, "tags"),
                       "status": _facet_counts(
                           [{"status": [c["status"]]} for c in normalized
                            if c["status"]], "status")},
            "stats": {"cards": len(normalized), "terms": len(terms)}}


def dumps_index(index):
    """Serialize a built index as compact, key-sorted JSON (trailing newline)."""
    return json.dumps(index, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False) + "\n"


def loads_index(text):
    """Parse and schema-check a compact index produced by ``dumps_index``."""
    try:
        index = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise CardError(f"index is not valid JSON: {exc}") from exc
    if not isinstance(index, dict) or index.get("schema") != SCHEMA:
        raise CardError(f"index schema must be {SCHEMA}")
    if not isinstance(index.get("cards"), list) or not isinstance(index.get("terms"), dict):
        raise CardError("index needs cards (list) and terms (dict)")
    return index


def query_index(index, query, *, mode="and", limit=None):
    """Return card ids matching ``query`` tokens.

    ``and`` (default): every query term must hit; ``or``: any term.
    Ranked by number of distinct matched terms (desc), then card id
    (asc) for determinism. Empty query returns all ids in card order.
    """
    if mode not in ("and", "or"):
        raise CardError(f"mode must be 'and' or 'or': {mode!r}")
    tokens = tokenize(query) if isinstance(query, str) else []
    if not tokens:
        ids = [c["id"] for c in index["cards"]]
        return ids if limit is None else ids[:limit]
    terms = index["terms"]
    hits = {t: set(terms.get(t, ())) for t in tokens}
    if mode == "and":
        matched = set.intersection(*hits.values()) if hits else set()
        ranked = sorted(matched)
    else:
        matched = set().union(*hits.values()) if hits else set()
        ranked = sorted(matched, key=lambda cid: (
            -sum(cid in ids for ids in hits.values()), cid))
    return ranked if limit is None else ranked[:limit]


def filter_cards(index, *, categories=None, tags=None, status=None, query=None):
    """Filter card ids by facets (AND across facets, OR within one) + query.

    Facet values are case-insensitive exact matches. Returns ids in
    the index's card order. ``query`` (if given) is an AND-mode
    keyword filter applied on top.
    """
    by_id = {c["id"]: c for c in index["cards"]}

    def wanted(values):
        return {str(v).strip().lower() for v in _string_list(values, "filter")} or None

    want_categories, want_tags = wanted(categories), wanted(tags)
    want_status = str(status).strip().lower() if status else None
    allowed = None
    if query:
        allowed = set(query_index(index, query))
    result = []
    for card in index["cards"]:
        if allowed is not None and card["id"] not in allowed:
            continue
        if want_categories and not want_categories & {
                v.lower() for v in card.get("categories", [])}:
            continue
        if want_tags and not want_tags & {v.lower() for v in card.get("tags", [])}:
            continue
        if want_status and (card.get("status") or "").lower() != want_status:
            continue
        result.append(card["id"])
    return result
