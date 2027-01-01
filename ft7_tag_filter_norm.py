"""Portfolio filter tag normalizer (pure Python, stdlib only).

Canonicalizes topic filter slugs and deduplicates multi-select query
tokens for the L3 showcase. Distinct from ``project_tag_taxonomy``
(display names for chips) and ``tag_facet_counts`` (counts): this one
works on URL/query slugs only, so ``"LLM Evals!"``, ``"llm_evals"``,
``"llm-evals"`` and ``"evals"`` all collapse to one canonical slug
(``evaluation`` via the alias map, or ``llm-evals`` without an alias).

Public API:
    normalize_slug(raw) -> str
    normalize_slugs(tags) -> list[str]
    normalize_query_tokens(tags) -> list[str]  (alias of normalize_slugs)
    parse_filter_query(query) -> list[str]
    build_filter_query(slugs, *, param="tags", separator="repeated") -> str
    filter_items(items, slugs, *, mode="any") -> list[dict]
    render_markdown(slugs) -> str

Invariants: output slugs are lowercase ``[a-z0-9]+`` segments joined by
single hyphens; dedup preserves first-seen order; empty tokens drop;
non-strings raise ``TagFilterError``. Strict L2/L3 air-gap: no lane
names, host names, or private terms are special-cased.
"""
import re
import unicodedata
from urllib.parse import parse_qsl, urlencode

SCHEMA = "l3-portfolio/ft7-tag-filter-norm/v1"

# Canonical slug -> accepted variant slugs (matched after slugify).
ALIASES = {
    "rag": ("retrieval-augmented-generation", "retrieval-augmented",
            "retrieval-augmented-generation-rag"),
    "evaluation": ("eval", "evals", "llm-eval", "llm-evals", "evaluations"),
    "benchmark": ("benchmarks", "bench", "benches"),
    "case-study": ("case-studies", "casestudy", "case-study-writeup"),
    "prompting": ("prompt-engineering", "prompt-engineer"),
    "agent": ("agents", "agentic", "multi-agent"),
    "video": ("videos", "showreel", "reel"),
    "poster": ("posters", "poster-image"),
    "accessibility": ("a11y", "accessible"),
    "machine-learning": ("ml",),
    "natural-language-processing": ("nlp",),
}

_LOOKUP = {}
for _canonical, _variants in ALIASES.items():
    _LOOKUP[_canonical] = _canonical
    for _variant in _variants:
        _LOOKUP[_variant] = _canonical

_QUERY_KEYS = frozenset({
    "tags", "tag", "filters", "filter", "topics", "topic",
    "categories", "category",
})

_SPLIT_RE = re.compile(r"[^a-z0-9]+")
_MAX_SLUG_LEN = 64
_MAX_TOKENS = 32


class TagFilterError(ValueError):
    """Raised for bad slug inputs, query strings, or filter modes."""


def _slugify(raw):
    """Slugify without alias resolution; ``""`` for empty/only separators."""
    if not isinstance(raw, str):
        raise TagFilterError(f"tag must be str, got {type(raw).__name__}")
    text = unicodedata.normalize("NFKD", raw)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    # Strip leading filter markers (#tag, @tag) before tokenizing.
    text = text.strip().lstrip("#@").strip()
    tokens = [tok for tok in _SPLIT_RE.split(text.lower()) if tok]
    # Drop intra-slug duplicate tokens, preserving first-seen order.
    seen = set()
    unique = []
    for tok in tokens:
        if tok not in seen:
            seen.add(tok)
            unique.append(tok)
    return "-".join(unique)


def normalize_slug(raw):
    """Canonical slug for one raw tag; ``""`` if nothing slugifiable."""
    slug = _slugify(raw)
    if not slug:
        return ""
    if len(slug) > _MAX_SLUG_LEN:
        raise TagFilterError(f"slug too long ({len(slug)} > {_MAX_SLUG_LEN}): {slug!r}")
    return _LOOKUP.get(slug, slug)


def _coerce_to_raw_list(tags):
    """Accept a single string (split on , ; whitespace) or an iterable."""
    if isinstance(tags, str):
        return re.split(r"[,;\s]+", tags.strip()) if tags.strip() else []
    if isinstance(tags, (bytes, bytearray)):
        raise TagFilterError("tags must be str or iterable of str, not bytes")
    try:
        items = list(tags)
    except TypeError:
        raise TagFilterError(f"tags must be str or iterable, got {type(tags).__name__}") from None
    for item in items:
        if not isinstance(item, str):
            raise TagFilterError(f"tag must be str, got {type(item).__name__}")
    return items


def normalize_slugs(tags):
    """Canonicalize tags, deduped in first-seen order; empties dropped."""
    result = []
    seen = set()
    for raw in _coerce_to_raw_list(tags):
        slug = normalize_slug(raw)
        if slug and slug not in seen:
            seen.add(slug)
            result.append(slug)
    if len(result) > _MAX_TOKENS:
        raise TagFilterError(f"too many distinct tags ({len(result)} > {_MAX_TOKENS})")
    return result


def normalize_query_tokens(tags):
    """Alias of :func:`normalize_slugs` for query-token call sites."""
    return normalize_slugs(tags)


def parse_filter_query(query):
    """Extract canonical filter slugs from a query string.

    Accepts a leading ``?``, repeated params (``tags=a&tags=b``), and
    comma/semicolon/whitespace-separated values. Only the known filter
    keys (see ``_QUERY_KEYS``, case-insensitive) are read; other params
    are ignored. Returns deduped canonical slugs in first-seen order.
    """
    if not isinstance(query, str):
        raise TagFilterError(f"query must be str, got {type(query).__name__}")
    text = query.strip().lstrip("?")
    if not text:
        return []
    raw_values = []
    for key, value in parse_qsl(text, keep_blank_values=True):
        if key.lower() in _QUERY_KEYS and value.strip():
            raw_values.extend(re.split(r"[,;\s]+", value.strip()))
    return normalize_slugs(raw_values)


def build_filter_query(slugs, *, param="tags", separator="repeated"):
    """Build a canonical query string from slugs.

    ``separator="repeated"`` -> ``tags=a&tags=b``; ``"comma"`` ->
    ``tags=a,b``. Slugs are normalized first, so aliases and case are
    canonicalized and duplicates collapse. Empty input -> ``""``.
    """
    if not isinstance(param, str) or param != param.lower() or _slugify(param) != param:
        raise TagFilterError(f"param must be a lowercase slug, got {param!r}")
    if separator not in ("repeated", "comma"):
        raise TagFilterError(f"separator must be 'repeated' or 'comma', got {separator!r}")
    canonical = normalize_slugs(slugs)
    if not canonical:
        return ""
    if separator == "comma":
        return urlencode([(param, ",".join(canonical))])
    return urlencode([(param, slug) for slug in canonical])


def filter_items(items, slugs, *, mode="any"):
    """Filter ``{..., "tags": [...]}`` records by canonical slugs.

    ``mode="any"`` (default): keep items sharing >=1 slug. ``mode="all"``:
    keep items containing every slug. Empty query keeps all items.
    Item tags are canonicalized with the same alias map, so stored
    ``"Evals"`` matches query ``"evaluation"``. Returns a new list.
    """
    if mode not in ("any", "all"):
        raise TagFilterError(f"mode must be 'any' or 'all', got {mode!r}")
    try:
        records = list(items)
    except TypeError:
        raise TagFilterError(f"items must be iterable, got {type(items).__name__}") from None
    wanted = set(normalize_slugs(slugs))
    if not wanted:
        return list(records)
    kept = []
    for record in records:
        if not isinstance(record, dict) or "tags" not in record:
            raise TagFilterError("each item must be a dict with a 'tags' key")
        have = set(normalize_slugs(record["tags"]))
        if (wanted & have) if mode == "any" else wanted <= have:
            kept.append(record)
    return kept


def render_markdown(slugs):
    """Render canonical slugs as a Markdown filter summary."""
    canonical = normalize_slugs(slugs)
    lines = [f"# Filter tags ({len(canonical)})", ""]
    if not canonical:
        lines.append("_No filter tags._")
    else:
        lines.extend(f"- `{slug}`" for slug in canonical)
        lines.append("")
        lines.append(f"Query: `{build_filter_query(canonical)}`")
    return "\n".join(lines) + "\n"
