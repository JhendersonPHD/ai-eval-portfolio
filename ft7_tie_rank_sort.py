"""Benchmark-row competition ranker (pure Python, stdlib only).

Assigns competition ("1224") ranks to metric rows: tied rows share the
best rank and the next rank skips by the size of the tie group, e.g.
scores 90, 80, 80, 70 -> ranks 1, 2, 2, 4. Distinct from the dict-based
``benchmark_table_sort.rank_scores`` / ``benchmark_delta_lab.rank_of``:
this works on row dicts, supports lower-is-better metrics (latency,
cost), an explicit ``tie_eps`` tolerance, and reports tie-group sizes.

Tie rule: rows are sorted best-first (id ascending as a deterministic
tie-break for display only). A row joins the current tie group when its
value is within ``tie_eps`` of the group's *first* (best) value, so
grouping is anchored and cannot chain-drift. ``tie_eps=0`` (default)
means exact equality (``-0.0 == 0.0``). Rank = 1 + number of rows in
strictly better groups.
"""
import math

SCHEMA = "l3-portfolio/ft7-tie-rank-sort/v1"


class TieRankError(ValueError):
    """Raised for bad rows, metric values, or options."""


def _validate(rows, metric, higher_is_better, tie_eps, id_field):
    if not isinstance(metric, str) or not metric.strip():
        raise TieRankError(f"metric must be a non-empty string, got {metric!r}")
    if not isinstance(id_field, str) or not id_field.strip():
        raise TieRankError(f"id_field must be a non-empty string, got {id_field!r}")
    if not isinstance(higher_is_better, bool):
        raise TieRankError("higher_is_better must be a bool")
    if isinstance(tie_eps, bool) or not isinstance(tie_eps, (int, float)) \
            or not math.isfinite(tie_eps) or tie_eps < 0:
        raise TieRankError(f"tie_eps must be a finite non-negative number, got {tie_eps!r}")
    if isinstance(rows, (str, dict)) or not isinstance(rows, (list, tuple)) or not rows:
        raise TieRankError("rows must be a non-empty list of dicts")
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise TieRankError(f"each row must be a dict, got {row!r}")
        rid = row.get(id_field)
        if not isinstance(rid, str) or not rid.strip():
            raise TieRankError(f"row {row!r} needs a non-empty string {id_field!r}")
        if rid in seen:
            raise TieRankError(f"duplicate {id_field}: {rid!r}")
        seen.add(rid)
        if metric not in row:
            raise TieRankError(f"row {rid!r} missing metric {metric!r}")
        value = row[metric]
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            raise TieRankError(f"row {rid!r} metric {metric!r} must be a finite number, got {value!r}")
    return metric, id_field


def rank_rows(rows, metric="score", *, higher_is_better=True, tie_eps=0.0,
              id_field="id"):
    """Return ranked copies of ``rows``, best first.

    Each output record is a copy of the input row plus ``rank`` (1-based
    competition rank), ``tie_group_size`` (rows sharing that rank) and
    ``is_tied``. Input rows are not mutated. Within a tie group, order
    is by ``id_field`` ascending for determinism.
    """
    metric, id_field = _validate(rows, metric, higher_is_better, tie_eps, id_field)
    ordered = sorted(
        rows,
        key=lambda r: (-r[metric] if higher_is_better else r[metric], r[id_field]),
    )
    ranked = []
    rank = 0
    group_start = 0
    group_anchor = None
    for idx, row in enumerate(ordered):
        if idx == 0 or abs(row[metric] - group_anchor) > tie_eps:
            rank = idx + 1  # 1 + rows in strictly better groups
            group_start = idx
            group_anchor = row[metric]
        record = dict(row)
        record.update({"rank": rank, "tie_group_size": 0, "is_tied": False})
        ranked.append(record)
    # Fill group sizes now that boundaries are known.
    start = 0
    for idx in range(1, len(ranked) + 1):
        if idx == len(ranked) or ranked[idx]["rank"] != ranked[start]["rank"]:
            for record in ranked[start:idx]:
                record["tie_group_size"] = idx - start
                record["is_tied"] = idx - start > 1
            start = idx
    return ranked


def rank_of(rows, target_id, metric="score", *, higher_is_better=True,
            tie_eps=0.0, id_field="id"):
    """Competition rank of one row id; raises TieRankError if absent."""
    for record in rank_rows(rows, metric, higher_is_better=higher_is_better,
                            tie_eps=tie_eps, id_field=id_field):
        if record[id_field] == target_id:
            return record["rank"]
    raise TieRankError(f"no row with {id_field}={target_id!r}")


def summarize_ranks(ranked):
    """Summarize an already-ranked list: counts, tied groups, best ids."""
    if not isinstance(ranked, (list, tuple)) or not ranked:
        raise TieRankError("ranked must be a non-empty list")
    tied_groups = []
    seen_ranks = set()
    for record in ranked:
        if record.get("is_tied") and record.get("rank") not in seen_ranks:
            seen_ranks.add(record["rank"])
            tied_groups.append(record["rank"])
    return {
        "schema": SCHEMA,
        "total": len(ranked),
        "tied_rows": sum(1 for r in ranked if r.get("is_tied")),
        "tied_groups": sorted(tied_groups),
        "max_rank": max(r["rank"] for r in ranked),
        "best_rank": min(r["rank"] for r in ranked),
    }


def render_markdown(ranked, metric="score", id_field="id"):
    """Render ranked rows as a Markdown table (rank, id, metric, tie)."""
    lines = ["| rank | id | metric | tie_group_size | is_tied |",
             "|---|---|---|---|---|"]
    for record in ranked:
        lines.append(
            f"| {record['rank']} | `{record[id_field]}` | {record[metric]} "
            f"| {record['tie_group_size']} | {record['is_tied']} |")
    return "\n".join(lines) + "\n"
