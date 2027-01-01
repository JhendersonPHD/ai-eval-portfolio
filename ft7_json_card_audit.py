"""Portfolio project card JSON validator (pure Python, stdlib only).

Checks showcase entries carry a title, a grounded summary, at least
one metric, and a demo link. Distinct from ``case_study_schema_validator``
(case-study cards) and ``dataset_card_lint`` (dataset cards): this one
audits the showcase JSON card shape and returns error/warning lists
instead of raising, so a whole index can be reported at once.

Public API:
    validate_json_card(entry, *, require_demo=True, min_summary=40,
                       max_summary=280, min_metrics=1) -> dict
    validate_json_cards(entries, **kwargs) -> list[dict]
    render_markdown(results) -> str

Rules: title non-empty, <=120 chars, no placeholders; summary
``min_summary``..``max_summary`` chars, no placeholders; metrics a
non-empty list of ``{name, value}`` (finite number, optional unit);
demo link ``demo_url`` (or ``demo``) absolute https; optional slug
must be a normalized anchor id; optional thumbnail must be a clean
relative path or https URL. Strict L2/L3 air-gap (GlassThorn leak).
"""
import math
import re
from urllib.parse import urlparse

SCHEMA = "l3-portfolio/ft7-json-card-audit/v1"
_SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
_PLACEHOLDERS = ("TODO", "Lorem", "lorem", "placeholder", "TBD")


class CardAuditError(ValueError):
    """Raised for bad options or a non-iterable batch."""


def _issue(kind, field, message):
    return {"kind": kind, "field": field, "message": message}


def _is_https_url(value):
    if not isinstance(value, str) or not value.strip():
        return False
    parsed = urlparse(value.strip())
    return parsed.scheme == "https" and bool(parsed.netloc)


def _is_clean_path(value):
    if not isinstance(value, str) or not value.strip():
        return False
    value = value.strip()
    if _is_https_url(value):
        return True
    return (not value.startswith("/") and ".." not in value.split("/")
            and "?" not in value and "\\" not in value)


def validate_json_card(entry, *, require_demo=True, min_summary=40,
                       max_summary=280, min_metrics=1):
    """Validate one showcase card; return ``{schema, ok, errors, warnings}``."""
    if not (isinstance(min_summary, int) and isinstance(max_summary, int)
            and 0 < min_summary <= max_summary):
        raise CardAuditError("need 0 < min_summary <= max_summary")
    if isinstance(min_metrics, bool) or not isinstance(min_metrics, int) or min_metrics < 0:
        raise CardAuditError(f"min_metrics must be a non-negative int, got {min_metrics!r}")
    if not isinstance(entry, dict):
        return {"schema": SCHEMA, "ok": False,
                "errors": [_issue("not_object", "", "card must be a JSON object")],
                "warnings": []}
    errors, warnings = [], []

    title = entry.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append(_issue("missing_title", "title", "title is required and must be text"))
    elif len(title.strip()) > 120:
        errors.append(_issue("title_too_long", "title", "title must be <= 120 chars"))
    elif any(p in title for p in _PLACEHOLDERS):
        errors.append(_issue("placeholder_title", "title", "title looks like a placeholder"))
    elif "glassthorn" in title.casefold():
        errors.append(_issue("air_gap", "title", "title leaks L2 character name (air-gap)"))

    summary = entry.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        errors.append(_issue("missing_summary", "summary", "summary is required and must be text"))
    elif len(summary.strip()) < min_summary:
        errors.append(_issue("summary_too_short", "summary",
                             f"summary must be >= {min_summary} chars"))
    elif len(summary.strip()) > max_summary:
        errors.append(_issue("summary_too_long", "summary",
                             f"summary must be <= {max_summary} chars"))
    elif any(p in summary for p in _PLACEHOLDERS):
        errors.append(_issue("placeholder_summary", "summary", "summary looks like a placeholder"))
    elif "glassthorn" in summary.casefold():
        errors.append(_issue("air_gap", "summary", "summary leaks L2 character name (air-gap)"))

    metrics = entry.get("metrics")
    if not isinstance(metrics, list):
        errors.append(_issue("missing_metrics", "metrics", "metrics must be a list"))
    elif len(metrics) < min_metrics:
        errors.append(_issue("too_few_metrics", "metrics",
                             f"need >= {min_metrics} metric(s), got {len(metrics)}"))
    else:
        seen = set()
        for index, metric in enumerate(metrics):
            field = f"metrics[{index}]"
            if not isinstance(metric, dict):
                errors.append(_issue("metric_not_object", field, "metric must be an object"))
                continue
            name, value = metric.get("name"), metric.get("value")
            if not isinstance(name, str) or not name.strip():
                errors.append(_issue("metric_missing_name", field, "metric needs a name"))
            elif name.strip() in seen:
                warnings.append(_issue("duplicate_metric", field, f"duplicate metric {name!r}"))
            else:
                seen.add(name.strip())
            if isinstance(value, bool) or not isinstance(value, (int, float)) \
                    or (isinstance(value, float) and not math.isfinite(value)):
                errors.append(_issue("metric_bad_value", field, "metric value must be a finite number"))
            if "unit" in metric and not isinstance(metric["unit"], str):
                errors.append(_issue("metric_bad_unit", field, "metric unit must be text"))

    demo = entry.get("demo_url", entry.get("demo"))
    if demo is None:
        (errors if require_demo else warnings).append(
            _issue("missing_demo", "demo_url", "demo link is required"))
    elif not _is_https_url(demo):
        errors.append(_issue("bad_demo", "demo_url", "demo link must be an absolute https URL"))

    slug = entry.get("slug")
    if slug is not None and not (isinstance(slug, str) and _SLUG_RE.match(slug)):
        errors.append(_issue("bad_slug", "slug", "slug must be a lowercase hyphenated id"))

    thumbnail = entry.get("thumbnail")
    if thumbnail is None:
        warnings.append(_issue("missing_thumbnail", "thumbnail", "no thumbnail declared"))
    elif not _is_clean_path(thumbnail):
        errors.append(_issue("bad_thumbnail", "thumbnail",
                             "thumbnail must be a clean relative path or https URL"))
    return {"schema": SCHEMA, "ok": not errors, "errors": errors, "warnings": warnings}


def validate_json_cards(entries, **kwargs):
    """Validate a batch, tagging each result with its index."""
    try:
        items = list(entries)
    except TypeError:
        raise CardAuditError(f"entries must be iterable, got {type(entries).__name__}") from None
    results = []
    for index, entry in enumerate(items):
        result = validate_json_card(entry, **kwargs)
        results.append({"index": index, **result})
    return results


def render_markdown(results):
    """Render card audit results as a Markdown list."""
    lines = [f"# JSON card audit ({len(results)})", ""]
    if not results:
        lines.append("_No cards._")
    else:
        for result in results:
            status = "OK" if result["ok"] else "FAIL"
            detail = "; ".join(f"{e['kind']}: {e['message']}" for e in result["errors"])
            lines.append(f"- {status} card {result.get('index', '?')}"
                         + (f" — {detail}" if detail else ""))
    return "\n".join(lines) + "\n"
