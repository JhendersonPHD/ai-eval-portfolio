"""Case-study filter tag frequency counts (pure Python, stdlib).

Tallies display-name tags (not slugs) across cards: tags are
normalized by casefold + whitespace collapse, counted at most once
per card, and sorted by descending count then ascending name
(case-insensitive). Distinct from ``tag_facet_counts`` /
``ft7_tag_facet_idx`` (multi-field slug facets with card indexes)
and ``portfolio_tag_cloud`` (HTML cloud weights): this is a plain
filter-bar count list with ``min_count`` pruning.

Public API:
    normalize_tag(tag) -> str
    count_tags(tag_groups, *, min_count=1) -> list[dict]
    build_tag_counts(cards, *, tag_field="tags", min_count=1) -> dict
    top_tags(counts, *, limit=None) -> list[dict]
    render_markdown(report) -> str
"""
import re

SCHEMA = "l3-portfolio/ft7-tag-cnt-q13/v1"
_WS_RE = re.compile(r"\s+")


class TagCntError(ValueError):
    """Raised for bad cards, tag values, or options."""


def normalize_tag(tag):
    """Casefolded, whitespace-collapsed tag key ('' for blanks)."""
    if not isinstance(tag, str):
        raise TagCntError(f"tag must be a string, got {tag!r}")
    return _WS_RE.sub(" ", tag.strip()).casefold()


def _check_min_count(min_count):
    if isinstance(min_count, bool) or not isinstance(min_count, int) or min_count < 1:
        raise TagCntError(f"min_count must be an int >= 1, got {min_count!r}")
    return min_count


def _sorted_counts(counter):
    rows = [{"tag": tag, "count": count} for tag, count in counter.items()]
    rows.sort(key=lambda r: (-r["count"], r["tag"]))
    return rows


def count_tags(tag_groups, *, min_count=1):
    """Count tags from an iterable of per-card tag iterables.

    Each group is deduped after normalization, so a card listing
    ``"Eval"`` and ``"eval"`` counts once. Blank tags are skipped.
    Returns ``[{"tag": <normalized>, "count": n}]`` sorted by
    descending count, then ascending tag.
    """
    _check_min_count(min_count)
    if isinstance(tag_groups, (str, bytes)) or not isinstance(tag_groups, (list, tuple)):
        raise TagCntError(f"tag_groups must be a list or tuple, got {tag_groups!r}")
    counter = {}
    for group in tag_groups:
        if isinstance(group, (str, bytes)) or not isinstance(group, (list, tuple)):
            raise TagCntError(f"each tag group must be a list or tuple, got {group!r}")
        seen = set()
        for tag in group:
            key = normalize_tag(tag)
            if key and key not in seen:
                seen.add(key)
                counter[key] = counter.get(key, 0) + 1
    return [r for r in _sorted_counts(counter) if r["count"] >= min_count]


def build_tag_counts(cards, *, tag_field="tags", min_count=1):
    """Build a filter-bar count report from card dicts.

    Returns ``{schema, counts, total_cards, total_tags, min_count}``
    where ``total_tags`` counts distinct normalized tags before
    ``min_count`` pruning. Cards missing ``tag_field`` count as
    untagged; a non-list tag value raises ``TagCntError``.
    """
    _check_min_count(min_count)
    if not isinstance(tag_field, str) or not tag_field.strip():
        raise TagCntError(f"tag_field must be a non-empty string, got {tag_field!r}")
    if isinstance(cards, (str, bytes)) or not isinstance(cards, (list, tuple)):
        raise TagCntError(f"cards must be a list or tuple, got {cards!r}")
    groups = []
    for card in cards:
        if not isinstance(card, dict):
            raise TagCntError(f"card must be a dict, got {card!r}")
        value = card.get(tag_field, [])
        if value is None:
            value = []
        if isinstance(value, (str, bytes)) or not isinstance(value, (list, tuple)):
            raise TagCntError(f"card[{tag_field!r}] must be a list, got {value!r}")
        groups.append(list(value))
    counts = count_tags(groups, min_count=min_count)
    distinct = len({normalize_tag(t) for group in groups for t in group
                    if isinstance(t, str) and normalize_tag(t)})
    return {"schema": SCHEMA, "counts": counts, "total_cards": len(cards),
            "total_tags": distinct, "min_count": min_count}


def top_tags(counts, *, limit=None):
    """First ``limit`` rows of an already-sorted counts list."""
    if isinstance(limit, bool) or (limit is not None and not isinstance(limit, int)):
        raise TagCntError(f"limit must be an int or None, got {limit!r}")
    if limit is not None and limit < 0:
        raise TagCntError(f"limit must be >= 0, got {limit!r}")
    return list(counts) if limit is None else list(counts[:limit])


def render_markdown(report):
    """Render a build_tag_counts report as a Markdown table."""
    lines = ["## Tag filter counts", "",
             f"- cards: {report['total_cards']} | distinct tags: "
             f"{report['total_tags']} | min_count: {report['min_count']}", "",
             "| tag | count |", "|---|---|"]
    for row in report["counts"]:
        lines.append(f"| `{row['tag']}` | {row['count']} |")
    return "\n".join(lines) + "\n"
