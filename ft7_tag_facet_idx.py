"""Portfolio tag facet indexer (pure Python, stdlib only).

Groups showcase cards by *dimension* — ``eval``, ``safety``, and
``systems`` — instead of flat per-field counts (``tag_facet_counts``):
each distinct tag slug is classified by its first dimension keyword
token, and the index maps dimension -> slug -> sorted card ids, plus a
per-card dimension summary. Unclassified slugs land in ``other``.
Slug keys are case/punctuation-insensitive (``LLM Eval`` ==
``llm-eval``); a card counts once per slug. Strict L3 air-gap on card
titles and tag values.
"""
import re

SCHEMA = "l3-portfolio/ft7-tag-facet-idx/v1"
DIMENSIONS = ("eval", "safety", "systems")
DEFAULT_FIELDS = ("tags", "categories", "techniques")
_TOKEN_DIMENSION = {
    # eval
    "eval": "eval", "evaluation": "eval", "benchmark": "eval",
    "judge": "eval", "judging": "eval", "rubric": "eval",
    "scoring": "eval", "grading": "eval", "regression": "eval",
    "golden": "eval", "leaderboard": "eval", "metrics": "eval",
    # safety
    "safety": "safety", "alignment": "safety", "hallucination": "safety",
    "toxicity": "safety", "bias": "safety", "guardrail": "safety",
    "guardrails": "safety", "robustness": "safety", "redteam": "safety",
    "red-team": "safety", "calibration": "safety",
    # systems
    "latency": "systems", "throughput": "systems", "cost": "systems",
    "infrastructure": "systems", "deployment": "systems",
    "serving": "systems", "caching": "systems", "scaling": "systems",
    "observability": "systems", "ci": "systems", "pipeline": "systems",
    "performance": "systems",
}
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate", re.I)


class TagFacetIdxError(ValueError):
    """Raised for malformed cards, fields, or queries."""


def slugify(value):
    """Lowercase hyphen slug; empty slug raises TagFacetIdxError."""
    if not isinstance(value, str) or not value.strip():
        raise TagFacetIdxError(f"tag value must be a non-empty string, got {value!r}")
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not slug:
        raise TagFacetIdxError(f"tag value has no slug: {value!r}")
    return slug


def classify_slug(slug):
    """Dimension for a slug: first keyword token wins, else ``other``."""
    for token in slug.split("-"):
        if token in _TOKEN_DIMENSION:
            return _TOKEN_DIMENSION[token]
    return "other"


def _card_id(card):
    for field in ("id", "slug", "name", "title"):
        value = card.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise TagFacetIdxError(f"card must have a non-empty id/slug/name/title: {card!r}")


def _values(card, field):
    """Deduped (slug, display) pairs for one field, first-seen display."""
    raw = card.get(field)
    if raw is None:
        return []
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple)):
        raise TagFacetIdxError(f"card {card.get('id', '?')!r} field {field!r} must be a list")
    out, seen = [], set()
    for value in raw:
        slug = slugify(value)
        if slug not in seen:
            seen.add(slug)
            out.append((slug, value.strip()))
    return out


def build_index(cards, *, fields=DEFAULT_FIELDS):
    """Build a dimension-grouped tag index over showcase cards."""
    if isinstance(fields, (str, dict)) or not isinstance(fields, (list, tuple)) \
            or not fields or not all(isinstance(f, str) and f.strip() for f in fields):
        raise TagFacetIdxError("fields must be a non-empty list of field names")
    if isinstance(cards, (str, dict)) or not isinstance(cards, (list, tuple)) or not cards:
        raise TagFacetIdxError("cards must be a non-empty list of dicts")
    buckets = {dim: {} for dim in (*DIMENSIONS, "other")}
    card_summaries = []
    seen_ids = set()
    for card in cards:
        if not isinstance(card, dict):
            raise TagFacetIdxError(f"each card must be a dict, got {card!r}")
        card_id = _card_id(card)
        if card_id in seen_ids:
            raise TagFacetIdxError(f"duplicate card id: {card_id!r}")
        seen_ids.add(card_id)
        title = card.get("title")
        if isinstance(title, str) and _AIRGAP_RE.search(title):
            raise TagFacetIdxError(f"card {card_id!r} title breaks L3 air-gap")
        per_card = {dim: [] for dim in (*DIMENSIONS, "other")}
        for field in fields:
            for slug, display in _values(card, field):
                if _AIRGAP_RE.search(display):
                    raise TagFacetIdxError(f"card {card_id!r} tag {display!r} breaks L3 air-gap")
                dimension = classify_slug(slug)
                if slug not in per_card[dimension]:
                    per_card[dimension].append(slug)
                bucket = buckets[dimension].setdefault(
                    slug, {"display": display, "card_ids": set()})
                bucket["card_ids"].add(card_id)
        card_summaries.append({"id": card_id, "dimensions": per_card})
    dimensions = {}
    for dimension, bucket in buckets.items():
        tags = {
            slug: {"display": data["display"], "count": len(data["card_ids"]),
                   "card_ids": sorted(data["card_ids"])}
            for slug, data in sorted(
                bucket.items(), key=lambda kv: (-len(kv[1]["card_ids"]), kv[0]))
        }
        dimensions[dimension] = {
            "total_cards": len({cid for data in bucket.values()
                                for cid in data["card_ids"]}),
            "tags": tags,
        }
    tagged = sum(1 for c in card_summaries
                 if any(c["dimensions"].values()))
    return {
        "schema": SCHEMA, "dimensions": dimensions, "cards": card_summaries,
        "totals": {"cards": len(cards), "tagged_cards": tagged,
                   "untagged_cards": len(cards) - tagged},
    }


def query_index(index, dimension, slug):
    """Sorted card ids for one dimension+slug; ``[]`` when absent."""
    if dimension not in index["dimensions"]:
        raise TagFacetIdxError(f"unknown dimension: {dimension!r}")
    entry = index["dimensions"][dimension]["tags"].get(slugify(slug))
    return list(entry["card_ids"]) if entry else []


def cards_for_tag(index, slug):
    """Sorted card ids for a slug across all dimensions."""
    slug = slugify(slug)
    ids = set()
    for dimension in index["dimensions"].values():
        entry = dimension["tags"].get(slug)
        if entry:
            ids.update(entry["card_ids"])
    return sorted(ids)


def top_tags(index, dimension, *, limit=None):
    """First ``limit`` (slug, entry) pairs for a dimension, already sorted."""
    if dimension not in index["dimensions"]:
        raise TagFacetIdxError(f"unknown dimension: {dimension!r}")
    items = list(index["dimensions"][dimension]["tags"].items())
    return items if limit is None else items[:limit]


def render_markdown(index):
    """Render the index as a Markdown table."""
    lines = ["| dimension | tag | count | card_ids |",
             "|---|---|---|---|"]
    for dimension, data in index["dimensions"].items():
        for slug, entry in data["tags"].items():
            lines.append(
                f"| {dimension} | `{slug}` | {entry['count']} "
                f"| {', '.join(entry['card_ids'])} |")
    return "\n".join(lines) + "\n"
