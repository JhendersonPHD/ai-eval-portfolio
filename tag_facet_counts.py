"""Portfolio tag facet counter for filter chips (pure Python, stdlib).

Counts category / tag / technique values across showcase cards, one
count per card per value (duplicates within a card collapse), with
case- and punctuation-insensitive slug keys so ``LLM Eval`` and
``llm-eval`` are one chip. Facets sort by count descending, then slug
ascending — a stable tie-break independent of card order. Strict L3
air-gap on titles and facet values.
"""
import html
import re

SCHEMA = "l3-portfolio/tag-facet-counts/v1"
DEFAULT_FIELDS = ("categories", "tags", "techniques")


class FacetError(ValueError):
    pass


def slugify(value):
    """Lowercase hyphen slug for a facet value; empty slug raises FacetError."""
    if not isinstance(value, str) or not value.strip():
        raise FacetError("facet value must be a non-empty string")
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not slug:
        raise FacetError(f"facet value has no slug: {value!r}")
    return slug


def _card_id(card):
    for field in ("id", "slug", "name", "title"):
        value = card.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise FacetError("card must have a non-empty id/slug/name/title")


def _values(card, field):
    """Normalized (slug, display) pairs for one field, deduped by slug."""
    raw = card.get(field)
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple)):
        raise FacetError(f"{field} must be a list of strings")
    seen, out = set(), []
    for value in raw:
        if not isinstance(value, str) or not value.strip():
            raise FacetError(f"{field} values must be non-empty strings")
        if re.search(r"\bL2\b|GlassThorn", value, re.I):
            raise FacetError(f"{field} breaks the strict L3 air-gap")
        slug = slugify(value)
        if slug not in seen:
            seen.add(slug)
            out.append((slug, value.strip()))
    return out


def count_facets(cards, *, fields=DEFAULT_FIELDS, min_count=1):
    """Count facets across cards.

    Returns ``{schema, facets: {field: [{value, slug, count, ids}]},
    totals: {cards, fields}}``. ``ids`` are sorted; facet lists sort by
    count descending, then slug ascending. ``min_count`` drops sparse
    chips (must be >= 1).
    """
    if isinstance(min_count, bool) or not isinstance(min_count, int) or min_count < 1:
        raise FacetError("min_count must be a positive integer")
    if not fields:
        raise FacetError("fields must be a non-empty sequence")
    if not isinstance(cards, (list, tuple)):
        raise FacetError("cards must be a list")
    buckets = {field: {} for field in fields}
    for card in cards:
        if not isinstance(card, dict):
            raise FacetError("each card must be an object")
        card_id = _card_id(card)
        title = card.get("title")
        if isinstance(title, str) and re.search(r"\bL2\b|GlassThorn", title, re.I):
            raise FacetError("title breaks the strict L3 air-gap")
        for field in fields:
            for slug, display in _values(card, field):
                bucket = buckets[field].setdefault(slug, {"displays": set(), "ids": set()})
                bucket["displays"].add(display)
                bucket["ids"].add(card_id)
    facets = {}
    for field in fields:
        entries = [{"value": min(bucket["displays"]), "slug": slug,
                    "count": len(bucket["ids"]), "ids": sorted(bucket["ids"])}
                   for slug, bucket in buckets[field].items()
                   if len(bucket["ids"]) >= min_count]
        entries.sort(key=lambda e: (-e["count"], e["slug"]))
        facets[field] = entries
    return {"schema": SCHEMA, "facets": facets,
            "totals": {"cards": len(cards), "fields": list(fields)}}


def top_facets(result, field, *, limit=None):
    """First ``limit`` entries of one facet (already sorted); field must exist."""
    if field not in result.get("facets", {}):
        raise FacetError(f"unknown facet field: {field!r}")
    entries = result["facets"][field]
    return entries if limit is None else entries[:limit]


def render_chips(result, field, *, active=()):
    """Render filter chips for one facet as accessible ``<button>`` elements.

    ``active`` is an iterable of slugs (or display values) marked
    ``aria-pressed="true"``. Returns ``""`` for an empty facet.
    """
    active_slugs = set()
    for value in active:
        try:
            active_slugs.add(slugify(value))
        except FacetError:
            active_slugs.add(str(value).strip().lower())
    chips = []
    for entry in top_facets(result, field):
        pressed = "true" if entry["slug"] in active_slugs else "false"
        chips.append(
            f'  <button type="button" class="facet-chip" data-facet="{html.escape(field, quote=True)}" '
            f'data-value="{html.escape(entry["slug"], quote=True)}" '
            f'data-count="{entry["count"]}" aria-pressed="{pressed}">'
            f'{html.escape(entry["value"])} ({entry["count"]})</button>')
    if not chips:
        return ""
    return ('<div class="facet-chips" role="group" aria-label="Filter by '
            f'{html.escape(field)}">\n' + "\n".join(chips) + "\n</div>\n")
