"""Eval rubric matrix normalizer: heterogeneous ranges onto 0-100.

Pure Python, stdlib only. Each criterion declares its own ``min`` /
``max`` range and direction; raw scores scale linearly onto 0-100
(inverted when lower is better). Missing cells are handled by policy:
``skip`` (None, excluded from the weighted score), ``zero`` (0.0,
counts), or ``error`` (raise, naming subject and criterion).

Input rows are ``{subject, scores: {criterion_id: value}}`` dicts or
a ``{subject: scores}`` mapping; flat rows whose criterion ids appear
as top-level fields are also accepted.
"""

import html as _html
import math
import re

SCHEMA = "l3-portfolio/rubric-matrix-norm/v1"

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_AIR_GAP_RE = re.compile(r"\bL2\b|\bGlassThorn\b|\bconsulting\b|\bSOW\b", re.IGNORECASE)
_MISSING_POLICIES = ("skip", "zero", "error")


class RubricError(ValueError):
    pass


def _number(value, field):
    if isinstance(value, bool):
        raise RubricError(f"{field} must be a number, got {value!r}")
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError:
            raise RubricError(f"{field} must be a number, got {value!r}") from None
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise RubricError(f"{field} must be a finite number, got {value!r}")
    return float(value)


def _check_air_gap(text, field):
    if isinstance(text, str) and _AIR_GAP_RE.search(text):
        raise RubricError(f"{field} breaks the strict L3 air-gap: {text!r}")


def normalize_criteria(criteria):
    """Normalize criterion definitions to ``{id, name?, min, max,
    higher_is_better, weight}``. Ids are lowercased and must be unique
    and URL-safe; ``min < max`` is required; ``weight`` defaults to 1.0.
    """
    if not criteria:
        raise RubricError("at least one criterion is required")
    normalized = []
    seen = set()
    for entry in criteria:
        if not isinstance(entry, dict):
            raise RubricError(f"criterion must be a dict, got {entry!r}")
        cid = str(entry.get("id") or entry.get("name") or "").strip().lower()
        if not _ID_RE.match(cid):
            raise RubricError(f"criterion id must be URL-safe, got {cid!r}")
        if cid in seen:
            raise RubricError(f"duplicate criterion id: {cid!r}")
        seen.add(cid)
        if "min" not in entry or "max" not in entry:
            raise RubricError(f"criterion {cid!r} requires min and max")
        minimum = _number(entry["min"], f"{cid} min")
        maximum = _number(entry["max"], f"{cid} max")
        if not minimum < maximum:
            raise RubricError(f"criterion {cid!r} requires min < max")
        higher = entry.get("higher_is_better", True)
        if not isinstance(higher, bool):
            raise RubricError(f"criterion {cid!r} higher_is_better must be bool")
        weight = _number(entry.get("weight", 1.0), f"{cid} weight")
        if weight <= 0:
            raise RubricError(f"criterion {cid!r} weight must be > 0")
        record = {
            "id": cid,
            "min": minimum,
            "max": maximum,
            "higher_is_better": higher,
            "weight": weight,
        }
        if entry.get("name"):
            _check_air_gap(str(entry["name"]), f"criterion {cid} name")
            record["name"] = str(entry["name"]).strip()
        normalized.append(record)
    return normalized


def scale_value(value, criterion):
    """Scale one raw value onto 0-100 for a normalized criterion.

    Returns None for a missing value (None). Raises when the value is
    outside ``[min, max]``.
    """
    if value is None:
        return None
    number = _number(value, f"{criterion['id']} value")
    if not criterion["min"] <= number <= criterion["max"]:
        raise RubricError(
            f"{criterion['id']} value {number:g} outside "
            f"[{criterion['min']:g}, {criterion['max']:g}]"
        )
    if criterion["higher_is_better"]:
        scaled = (number - criterion["min"]) / (criterion["max"] - criterion["min"]) * 100.0
    else:
        scaled = (criterion["max"] - number) / (criterion["max"] - criterion["min"]) * 100.0
    return round(scaled, 2)


def _extract_rows(matrix):
    """Return a list of ``(subject, scores_dict)`` in input order."""
    if isinstance(matrix, dict):
        return [(str(subject), scores) for subject, scores in matrix.items()]
    if not isinstance(matrix, (list, tuple)):
        raise RubricError("matrix must be a list of rows or a subject->scores dict")
    rows = []
    for entry in matrix:
        if not isinstance(entry, dict):
            raise RubricError(f"matrix row must be a dict, got {entry!r}")
        subject = entry.get("subject") or entry.get("id") or entry.get("name")
        if not isinstance(subject, str) or not subject.strip():
            raise RubricError("matrix row requires a non-empty subject")
        scores = entry.get("scores")
        if scores is None:
            scores = {
                key: value
                for key, value in entry.items()
                if key not in ("subject", "id", "name")
            }
        if not isinstance(scores, dict):
            raise RubricError(f"scores for {subject!r} must be a dict")
        rows.append((subject.strip(), scores))
    return rows


def normalize_matrix(matrix, criteria, *, missing="skip"):
    """Normalize a score matrix onto 0-100 per criterion.

    Returns rows ``{subject, scores: {cid: 0-100|None}, coverage,
    weighted_score}`` in input order. ``coverage`` is the fraction of
    criteria present (after the missing policy); ``weighted_score`` is
    the weight-averaged present scores, or None when none are present.
    """
    if missing not in _MISSING_POLICIES:
        raise RubricError(f"missing must be one of {_MISSING_POLICIES}, got {missing!r}")
    normalized_criteria = normalize_criteria(criteria)
    by_id = {c["id"]: c for c in normalized_criteria}
    rows = _extract_rows(matrix)
    if not rows:
        raise RubricError("matrix must contain at least one row")
    out = []
    seen_subjects = set()
    for subject, scores in rows:
        if subject in seen_subjects:
            raise RubricError(f"duplicate subject: {subject!r}")
        seen_subjects.add(subject)
        _check_air_gap(subject, "subject")
        unknown = [key for key in scores if str(key).lower() not in by_id]
        if unknown:
            raise RubricError(f"unknown criterion for {subject!r}: {unknown[0]!r}")
        normalized_scores = {}
        for criterion in normalized_criteria:
            raw = scores.get(criterion["id"], scores.get(criterion["id"].upper()))
            if raw is None and missing == "error":
                raise RubricError(f"missing score for {subject!r} on {criterion['id']!r}")
            if raw is None and missing == "zero":
                normalized_scores[criterion["id"]] = 0.0
            else:
                normalized_scores[criterion["id"]] = scale_value(raw, criterion)
        present = [
            (criterion, normalized_scores[criterion["id"]])
            for criterion in normalized_criteria
            if normalized_scores[criterion["id"]] is not None
        ]
        total_weight = sum(c["weight"] for c, _ in present)
        weighted = (
            round(sum(c["weight"] * score for c, score in present) / total_weight, 2)
            if present
            else None
        )
        out.append(
            {
                "subject": subject,
                "scores": normalized_scores,
                "coverage": round(len(present) / len(normalized_criteria), 4),
                "weighted_score": weighted,
            }
        )
    return out


def summarize_normalized(rows):
    """Per-criterion means/counts plus a ranking by weighted score.

    Returns ``{criteria: {cid: {mean, count, missing}}, ranking:
    [subjects...]}``. Ranking sorts by weighted score descending
    (None last), ties by subject ascending.
    """
    if not rows:
        raise RubricError("rows must be non-empty")
    criterion_ids = list(rows[0]["scores"].keys())
    criteria_summary = {}
    for cid in criterion_ids:
        values = [r["scores"][cid] for r in rows if r["scores"].get(cid) is not None]
        criteria_summary[cid] = {
            "mean": round(sum(values) / len(values), 2) if values else None,
            "count": len(values),
            "missing": len(rows) - len(values),
        }
    ranking = [
        r["subject"]
        for r in sorted(
            rows,
            key=lambda r: (
                r["weighted_score"] is None,
                -(r["weighted_score"] or 0.0),
                r["subject"],
            ),
        )
    ]
    return {"criteria": criteria_summary, "ranking": ranking}


def render_matrix_markdown(rows, criteria):
    """Markdown table: subject x criterion (0-100, ``—`` for missing) + weighted."""
    normalized_criteria = normalize_criteria(criteria)
    header = "| Subject | " + " | ".join(c["id"] for c in normalized_criteria) + " | Weighted |"
    separator = "|---|" + "---:|" * len(normalized_criteria) + "---:|"
    lines = [header, separator]
    for row in rows:
        cells = []
        for criterion in normalized_criteria:
            score = row["scores"].get(criterion["id"])
            cells.append("—" if score is None else f"{score:.1f}")
        weighted = row["weighted_score"]
        cells.append("—" if weighted is None else f"{weighted:.1f}")
        subject = row["subject"].replace("|", "\\|")
        lines.append(f"| {subject} | " + " | ".join(cells) + " |")
    return "\n".join(lines)
