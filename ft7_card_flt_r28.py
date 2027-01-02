"""Project filter facets: domain, stack, and metric availability.

Pure-stdlib filtering for flagship eval project metadata (dicts with
``id``/``title``, ``domain``/``domains``, ``stack``/``technologies`` and
``metrics`` as a dict, a list of ``{name, value}`` dicts, or a list of
names). Facets are OR within a facet and AND across facets; matching is
case-insensitive and whitespace-normalized. Metric availability means a
present, non-``None``, non-empty value -- a zero is a real measurement.
Distinct from ``ft7_tag_cnt_q13`` (tag counts only) and ``tag_facet_counts``
(slug facets): this filters projects, not just counts labels.
"""
SCHEMA = "l3-portfolio/ft7-card-flt-r28/v1"
_FIELDS = {"domain": ("domain", "domains"), "stack": ("stack", "technologies")}


class CardFltError(ValueError):
    """Raised for bad projects or facet criteria."""


def _norm(value):
    if not isinstance(value, str):
        raise CardFltError(f"facet value must be a str, got {type(value).__name__}")
    return " ".join(value.split()).casefold()


def _values(project, field):
    """Normalized, deduped facet values for *field* on *project*."""
    raw = []
    for key in _FIELDS[field]:
        if key in project and project[key] is not None:
            raw.append(project[key])
    flat = []
    for item in raw:
        if isinstance(item, str):
            flat.append(item)
        elif isinstance(item, (list, tuple, set, frozenset)):
            flat.extend(item)
        else:
            raise CardFltError(f"{field} must be a str or list of str, got {type(item).__name__}")
    seen, out = set(), []
    for item in flat:
        token = _norm(item)
        if token and token not in seen:
            seen.add(token)
            out.append(token)
    return out
def _metric_names(metrics):
    """Names of metrics carrying a real (non-None, non-empty) value."""
    if metrics is None:
        return set()
    if isinstance(metrics, dict):
        return {str(k).casefold() for k, v in metrics.items()
                if v is not None and v != ""}
def _criteria(values, name):
    """Normalize a user-supplied facet criterion to a set of tokens."""
    if values is None:
        return None
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, (list, tuple, set, frozenset)):
        raise CardFltError(f"{name} must be a str or iterable of str")
    tokens = {_norm(v) for v in values}
    tokens.discard("")
    return tokens or None


def _metric_names(metrics):
    """Names of metrics carrying a real (non-None, non-empty) value."""
    if metrics is None:
        return set()
    if isinstance(metrics, dict):
        return {str(k).casefold() for k, v in metrics.items()
                if v is not None and v != "" and not isinstance(v, bool) or v is False}
    if isinstance(metrics, (list, tuple, set, frozenset)):
        names = set()
        for entry in metrics:
            if isinstance(entry, str):
                if entry.strip():
                    names.add(entry.strip().casefold())
            elif isinstance(entry, dict):
                name = entry.get("name") or entry.get("key") or entry.get("id")
                if name and entry.get("value") is not None and entry.get("value") != "":
                    names.add(str(name).strip().casefold())
            else:
                raise CardFltError(f"metric entries must be str or dict, got {type(entry).__name__}")
        return names
    raise CardFltError(f"metrics must be a dict or list, got {type(metrics).__name__}")


def available_metrics(project):
    """Return the set of normalized metric names with real values."""
    if not isinstance(project, dict):
        raise CardFltError(f"project must be a dict, got {type(project).__name__}")
    return _metric_names(project.get("metrics"))


def _validate_projects(projects):
    if not isinstance(projects, (list, tuple)):
        raise CardFltError(f"projects must be a list, got {type(projects).__name__}")
    for project in projects:
        if not isinstance(project, dict) or not project.get("id"):
            raise CardFltError("each project must be a dict with a non-empty 'id'")
        _values(project, "domain")
        _values(project, "stack")
        _metric_names(project.get("metrics"))
    return list(projects)


def filter_projects(projects, *, domains=None, stack=None,
                    require_metrics=None, any_metrics=None, has_metrics=None):
    """Return projects matching all given facets, in input order.

    ``domains``/``stack``: any-match within the facet. ``require_metrics``:
    every named metric present. ``any_metrics``: at least one present.
    ``has_metrics``: True keeps projects with >=1 metric, False keeps
    projects with none. No criteria returns a copy of all projects.
    """
    projects = _validate_projects(projects)
    dom = _criteria(domains, "domains")
    stk = _criteria(stack, "stack")
    req = _criteria(require_metrics, "require_metrics")
    any_m = _criteria(any_metrics, "any_metrics")
    if has_metrics is not None and not isinstance(has_metrics, bool):
        raise CardFltError("has_metrics must be a bool or None")
    matched = []
    for project in projects:
        if dom is not None and not dom.intersection(_values(project, "domain")):
            continue
        if stk is not None and not stk.intersection(_values(project, "stack")):
            continue
        names = _metric_names(project.get("metrics"))
        if req is not None and not req.issubset(names):
            continue
        if any_m is not None and not any_m.intersection(names):
            continue
        if has_metrics is True and not names:
            continue
        if has_metrics is False and names:
            continue
        matched.append(project)
    return matched


def facet_counts(projects, field):
    """Count distinct projects per normalized value of *field*.

    Sorted by descending count, then ascending value. *field* is
    ``"domain"`` or ``"stack"``.
    """
    if field not in _FIELDS:
        raise CardFltError(f"field must be one of {sorted(_FIELDS)}, got {field!r}")
    counts = {}
    for project in _validate_projects(projects):
        for value in _values(project, field):
            counts[value] = counts.get(value, 0) + 1
    return dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def filter_facets(projects, **criteria):
    """Filter projects and report facet counts over the *unfiltered* set.

    Returns ``{schema, total, matched, facets, project_ids}``; facet
    counts describe the whole catalogue so a UI can show how many
    projects each facet value would yield before filtering.
    """
    projects = _validate_projects(projects)
    matched = filter_projects(projects, **criteria)
    return {
        "schema": SCHEMA,
        "total": len(projects),
        "matched": len(matched),
        "facets": {field: facet_counts(projects, field) for field in _FIELDS},
        "project_ids": [p["id"] for p in matched],
    }


def render_markdown(report):
    """Render a filter_facets report as Markdown."""
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        raise CardFltError("report must come from filter_facets")
    lines = [f"# Project filter facets: {report['matched']}/{report['total']} matched", ""]
    for field, counts in report["facets"].items():
        lines.append(f"## {field}")
        lines.append("")
        if not counts:
            lines.append("- (none)")
        for value, count in counts.items():
            lines.append(f"- {value}: {count}")
        lines.append("")
    lines.append("## Matched projects")
    lines.append("")
    lines.extend(f"- {pid}" for pid in report["project_ids"]) or lines.append("- (none)")
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "CardFltError", "available_metrics", "facet_counts",
           "filter_facets", "filter_projects", "render_markdown"]
