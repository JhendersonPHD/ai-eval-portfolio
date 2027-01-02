"""Metric grounding check: every published claim needs a concrete artifact.

A claim is a dict with ``id`` and a ``source`` (or ``source_path`` /
``artifact``) naming the file its number traces to. A source is
*concrete* when it is a relative path with a known artifact extension
(``.json``, ``.jsonl``, ``.csv``, ``.py``, ``.md``, ``.html``, ``.svg``,
``.png``, ``.txt``, ``.yaml``, ``.yml``) and no placeholder tokens
(``TODO``, ``TBD``, ``<...>``, ``{{...}}``). When an ``artifacts`` set
is supplied, the source must also be a member. Distinct from
``ft7_stat_delta_fmt`` (delta formatting) and ``ft7_stat_round_rule``
(rounding): this checks provenance, not presentation. Pure stdlib.
"""
import math
import posixpath

SCHEMA = "l3-portfolio/ft7-stat-chk-r19/v1"
_EXTENSIONS = {".json", ".jsonl", ".csv", ".py", ".md", ".html", ".svg",
               ".png", ".txt", ".yaml", ".yml"}
_SOURCE_KEYS = ("source", "source_path", "artifact")
_PLACEHOLDERS = ("todo", "tbd", "xxx", "placeholder")


class StatChkError(ValueError):
    """Raised for bad claims, sources, or artifact sets."""


def _source_of(claim):
    for key in _SOURCE_KEYS:
        if claim.get(key) is not None:
            return claim[key]
    return None


def source_issues(source):
    """Return issue codes for *source*; empty list means concrete."""
    if source is None:
        return ["missing_source"]
    if not isinstance(source, str):
        return ["source_not_str"]
    value = source.strip()
    if not value:
        return ["missing_source"]
    issues = []
    if value.startswith(("http://", "https://", "/", "~")):
        issues.append("not_relative_path")
    if any(tok in value.casefold() for tok in _PLACEHOLDERS) \
            or "<" in value or "{" in value:
        issues.append("placeholder")
    if posixpath.splitext(value)[1].casefold() not in _EXTENSIONS:
        issues.append("no_known_extension")
    return issues


def is_grounded_source(source, *, artifacts=None):
    """True iff *source* is concrete (and in *artifacts* when given)."""
    if source_issues(source):
        return False
    if artifacts is not None and source.strip() not in artifacts:
        return False
    return True


def _validate_artifacts(artifacts):
    if artifacts is None:
        return None
    if not isinstance(artifacts, (set, frozenset, list, tuple)):
        raise StatChkError("artifacts must be a set/list of path strings")
    if not all(isinstance(a, str) and a for a in artifacts):
        raise StatChkError("artifacts must contain non-empty strings")
    return set(artifacts)


def check_claim(claim, *, artifacts=None):
    """Check one claim. Returns {id, source, status, issues}."""
    if not isinstance(claim, dict) or not claim.get("id"):
        raise StatChkError("each claim must be a dict with a non-empty 'id'")
    source = _source_of(claim)
    issues = source_issues(source)
    if isinstance(source, str) and source.strip() and artifacts is not None \
            and source.strip() not in artifacts:
        issues.append("missing_artifact")
    if "value" in claim and claim["value"] is not None:
        value = claim["value"]
        if isinstance(value, bool) or not isinstance(value, (int, float)) \
                or not math.isfinite(value):
            issues.append("value_not_numeric")
    return {"id": claim["id"], "source": source,
            "status": "grounded" if not issues else "ungrounded",
            "issues": issues}


def check_claims(claims, *, artifacts=None):
    """Check a list of claims.

    Returns ``{schema, ok, total, grounded, coverage_percent, claims}``
    where ``ok`` means every claim is grounded and ``coverage_percent``
    is ``grounded / total * 100`` (100.0 when empty).
    """
    if not isinstance(claims, (list, tuple)):
        raise StatChkError(f"claims must be a list, got {type(claims).__name__}")
    artifacts = _validate_artifacts(artifacts)
    seen, results = set(), []
    for claim in claims:
        result = check_claim(claim, artifacts=artifacts)
        if result["id"] in seen:
            raise StatChkError(f"duplicate claim id {result['id']!r}")
        seen.add(result["id"])
        results.append(result)
    grounded = sum(1 for r in results if r["status"] == "grounded")
    total = len(results)
    return {"schema": SCHEMA, "ok": total == grounded, "total": total,
            "grounded": grounded,
            "coverage_percent": round(grounded / total * 100, 1) if total else 100.0,
            "claims": results}


def render_markdown(report):
    """Render a check_claims report as Markdown."""
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        raise StatChkError("report must come from check_claims")
    lines = [f"# Metric grounding: {report['grounded']}/{report['total']} "
             f"grounded ({report['coverage_percent']}%)", ""]
    for result in report["claims"]:
        lines.append(f"- [{result['status']}] {result['id']}: {result['source']!r}"
                     + (f" ({', '.join(result['issues'])})" if result["issues"] else ""))
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "StatChkError", "source_issues", "is_grounded_source",
           "check_claim", "check_claims", "render_markdown"]
