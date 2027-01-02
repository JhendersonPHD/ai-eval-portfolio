"""Search token indexer over project tags and summaries (pure stdlib).

Builds a lightweight inverted index ``token -> {doc_id: {field: count}}``
over portfolio projects (tags weighted above title, title above
summary) and ranks AND/OR queries by weighted term frequency.
Distinct from ``ft7_tag_facet_idx`` (dimension grouping of tags) and
``ft7_tag_filter_norm`` (slug normalization): this tokenizes free
text and supports ranked full-text search. Index is a plain dict,
JSON-serializable via ``to_json``/``from_json``.
"""
import json
import re
import unicodedata

SCHEMA = "l3-portfolio/ft7-kbd-idx-r05/v1"
DEFAULT_WEIGHTS = {"tags": 3, "title": 2, "summary": 1}
_STOPWORDS = frozenset({
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with",
    "by", "at", "from", "as", "is", "are", "was", "were", "be", "been",
    "it", "its", "this", "that", "these", "those", "we", "our", "you",
    "your", "i", "he", "she", "they", "them", "his", "her", "their",
    "not", "no", "but", "if", "then", "than", "so", "do", "does", "did",
    "have", "has", "had", "will", "would", "can", "could", "should",
    "may", "might", "into", "over", "under", "between", "through",
})


class KbdIdxError(ValueError):
    """Raised for bad docs, queries, or index shapes."""


def tokenize(text, *, stopwords=_STOPWORDS, min_token_len=2):
    """Lowercase, ASCII-fold, split on non-alphanumerics, drop stopwords/shorts.

    Returns tokens in order, duplicates preserved (counts matter).
    """
    if not isinstance(text, str):
        raise KbdIdxError(f"text must be a str, got {type(text).__name__}")
    if isinstance(min_token_len, bool) or not isinstance(min_token_len, int) \
            or min_token_len < 1:
        raise KbdIdxError(f"min_token_len must be a positive int, got {min_token_len!r}")
    folded = unicodedata.normalize("NFKD", text)
    ascii_text = folded.encode("ascii", "ignore").decode("ascii")
    tokens = []
    for token in re.split(r"[^a-z0-9]+", ascii_text.lower()):
        if token and len(token) >= min_token_len and token not in stopwords:
            tokens.append(token)
    return tokens


def _doc_fields(doc):
    """Normalize a doc dict to ``(id, {field: text})``."""
    if not isinstance(doc, dict):
        raise KbdIdxError(f"doc must be a dict, got {type(doc).__name__}")
    doc_id = doc.get("id")
    if not isinstance(doc_id, str) or not doc_id.strip():
        raise KbdIdxError(f"doc needs a non-empty string id, got {doc_id!r}")
    fields = {}
    if isinstance(doc.get("title"), str):
        fields["title"] = doc["title"]
    tags = doc.get("tags")
    if isinstance(tags, (list, tuple)):
        fields["tags"] = " ".join(str(tag) for tag in tags)
    elif isinstance(tags, str):
        fields["tags"] = tags
    summary = doc.get("summary") or doc.get("description")
    if isinstance(summary, str):
        fields["summary"] = summary
    return doc_id.strip(), fields


def build_index(docs, *, weights=None, **tokenize_kwargs):
    """Build ``{schema, weights, docs, index}`` from a list of doc dicts.

    ``index`` maps token -> {doc_id: {field: occurrence count}}.
    ``docs`` maps doc_id -> {field: token count total} for stats.
    Duplicate ids raise ``KbdIdxError``.
    """
    if not isinstance(docs, (list, tuple)) or not docs:
        raise KbdIdxError("docs must be a non-empty list")
    resolved_weights = dict(DEFAULT_WEIGHTS)
    if weights is not None:
        if not isinstance(weights, dict):
            raise KbdIdxError(f"weights must be a dict, got {weights!r}")
        resolved_weights.update(weights)
    index, doc_stats = {}, {}
    for doc in docs:
        doc_id, fields = _doc_fields(doc)
        if doc_id in doc_stats:
            raise KbdIdxError(f"duplicate doc id: {doc_id}")
        total = 0
        for field, text in fields.items():
            for token in tokenize(text, **tokenize_kwargs):
                posting = index.setdefault(token, {}).setdefault(doc_id, {})
                posting[field] = posting.get(field, 0) + 1
        doc_stats[doc_id] = total
    return {"schema": SCHEMA, "weights": resolved_weights,
            "docs": doc_stats, "index": index}


def search(index, query, *, mode="and", limit=None):
    """Rank docs for *query* by weighted term frequency.

    ``mode="and"`` requires every query token present; ``"or"`` any.
    Returns ``[{id, score, matched_tokens, fields}]`` sorted by score
    desc, then id asc. ``limit`` caps the result count.
    """
    if not isinstance(index, dict) or "index" not in index:
        raise KbdIdxError("index must be a build_index result")
    if mode not in ("and", "or"):
        raise KbdIdxError(f"mode must be 'and' or 'or', got {mode!r}")
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int)
                              or limit < 1):
        raise KbdIdxError(f"limit must be a positive int, got {limit!r}")
    tokens = sorted(set(tokenize(query))) if isinstance(query, str) else []
    if not tokens:
        return []
    weights = index.get("weights", DEFAULT_WEIGHTS)
    postings = index["index"]
    candidates = set()
    for token in tokens:
        candidates.update(postings.get(token, {}))
    results = []
    for doc_id in candidates:
        matched = [t for t in tokens if doc_id in postings.get(t, {})]
        if mode == "and" and len(matched) != len(tokens):
            continue
        score = sum(weights.get(field, 1) * count
                    for token in matched
                    for field, count in postings[token][doc_id].items())
        results.append({"id": doc_id, "score": score,
                        "matched_tokens": matched,
                        "fields": sorted({field for token in matched
                                          for field in postings[token][doc_id]})})
    results.sort(key=lambda r: (-r["score"], r["id"]))
    return results[:limit] if limit else results


def stats(index):
    """Return ``{num_docs, num_terms, avg_tokens_per_doc}`` for an index."""
    if not isinstance(index, dict) or "index" not in index or "docs" not in index:
        raise KbdIdxError("index must be a build_index result")
    docs = index["docs"]
    return {"num_docs": len(docs), "num_terms": len(index["index"]),
            "avg_tokens_per_doc": (sum(docs.values()) / len(docs)) if docs else 0.0}


def to_json(index):
    """Serialize an index to a JSON string."""
    return json.dumps(index, sort_keys=True)


def from_json(text):
    """Parse an index back from ``to_json`` output."""
    try:
        parsed = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise KbdIdxError(f"not a JSON index: {exc}") from exc
    if not isinstance(parsed, dict) or "index" not in parsed or "docs" not in parsed:
        raise KbdIdxError("JSON is not a kbd index")
    return parsed


def render_markdown(results):
    """Render search results as a Markdown list."""
    if not isinstance(results, list):
        raise KbdIdxError("results must be a list")
    lines = ["# Search results", ""]
    for result in results:
        lines.append(f"- {result['id']}: score {result['score']} "
                     f"({', '.join(result['matched_tokens'])})")
    if not results:
        lines.append("- No matches.")
    return "\n".join(lines) + "\n"
