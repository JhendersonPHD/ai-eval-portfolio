"""Top-K candidate rank evaluator (pure stdlib).

Computes Recall@K and MRR (mean reciprocal rank) across ranked GUI
target predictions. A case hits at rank ``r`` (1-based) when any gold
target appears at that position; duplicate predictions keep only
their first occurrence. No CLI.

Public API: ``first_hit_rank``, ``recall_at_k``, ``mrr``,
``evaluate_rankings``.
Report schema ``l3-portfolio/wt4-multi-hit-rank/v1``.
"""
SCHEMA = "l3-portfolio/wt4-multi-hit-rank/v1"
DEFAULT_KS = (1, 3, 5, 10)


def _parse_case(case):
    """Return (case_id, golds_set, ranked_list) from dict or tuple."""
    if isinstance(case, dict):
        ranked = case.get("ranked", case.get("predictions", []))
        gold = case.get("gold", case.get("target"))
        case_id = case.get("id", case.get("query"))
    else:
        try:
            gold, ranked = case
        except (TypeError, ValueError) as exc:
            raise ValueError("case must be dict or (gold, ranked) pair") from exc
        case_id = None
    if isinstance(gold, (list, tuple, set)):
        golds = {str(g) for g in gold}
    elif gold is None:
        golds = set()
    else:
        golds = {str(gold)}
    if not isinstance(ranked, (list, tuple)):
        raise ValueError("ranked must be a list")
    seen, deduped = set(), []
    for item in ranked:
        if str(item) not in seen:
            seen.add(str(item))
            deduped.append(str(item))
    return case_id, golds, deduped


def first_hit_rank(case):
    """1-based rank of first gold in ranked list, or None on miss."""
    _, golds, ranked = _parse_case(case)
    for rank, item in enumerate(ranked, 1):
        if item in golds:
            return rank
    return None


def _validate_ks(ks):
    ks = tuple(dict.fromkeys(int(k) for k in ks))
    if not ks or any(k < 1 for k in ks):
        raise ValueError("ks must be non-empty with every k >= 1")
    return ks


def recall_at_k(cases, k):
    """Fraction of cases with a gold in the top-``k`` predictions."""
    if int(k) < 1:
        raise ValueError("k must be >= 1")
    cases = list(cases)
    if not cases:
        return 0.0
    hits = sum(1 for c in cases if (r := first_hit_rank(c)) is not None and r <= k)
    return hits / len(cases)


def mrr(cases):
    """Mean reciprocal rank; misses contribute 0."""
    cases = list(cases)
    if not cases:
        return 0.0
    return sum(1.0 / r for c in cases if (r := first_hit_rank(c)) is not None) / len(cases)


def evaluate_rankings(cases, ks=DEFAULT_KS):
    """Evaluate all cases; return (per-case entries, aggregate report)."""
    ks = _validate_ks(ks)
    entries = []
    for case in cases:
        case_id, golds, ranked = _parse_case(case)
        rank = first_hit_rank(case)
        entries.append({"id": case_id, "first_hit_rank": rank,
                        "reciprocal_rank": round(1.0 / rank, 4) if rank else 0.0,
                        "hits": {f"recall@{k}": rank is not None and rank <= k
                                 for k in ks},
                        "n_ranked": len(ranked), "n_gold": len(golds)})
    n = len(entries)
    report = {"schema": SCHEMA, "checked": n,
              "recall_at_k": {f"recall@{k}": round(
                  sum(1 for e in entries if e["hits"][f"recall@{k}"]) / n, 4) if n else 0.0
                  for k in ks},
              "mrr": round(sum(e["reciprocal_rank"] for e in entries) / n, 4) if n else 0.0,
              "entries": entries}
    return entries, report
