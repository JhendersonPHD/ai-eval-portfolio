"""Published case-study faceted filter index (pure stdlib).

Indexes *published* AI-eval case studies by three fixed facets —
``domain`` (domain tag), ``metric_family``, and ``demo_type`` — and
filters with AND across facets and OR within a facet. Distinct from
``ft7_bench_facets`` (benchmarks, no publication filter) and
``ft7_proj_tag_match`` (free tags + keywords, ranked): here only
published studies are indexed, facet values are alias-normalized, and
missing facets land in an ``unclassified`` bucket.
"""
import re

SCHEMA = "l3-portfolio/ft7-r0905-study-flt/v1"
FACETS = ("domain", "metric_family", "demo_type")
_FACET_FIELDS = {"domain": ("domain", "domain_tag", "domains", "tags"),
                 "metric_family": ("metric_family", "metric_families",
                                   "metrics", "metric"),
                 "demo_type": ("demo_type", "demo_types", "demo")}
_ALIASES = {
    "domain": {"retrieval-augmented-generation": "rag", "rag": "rag",
               "llm-agents": "agents", "agent": "agents", "agents": "agents",
               "prompt-engineering": "prompting", "prompts": "prompting"},
    "metric_family": {"accuracy": "accuracy", "exact-match": "accuracy",
                      "latency": "latency", "speed": "latency",
                      "cost": "cost", "token-cost": "cost",
                      "faithfulness": "faithfulness", "groundedness": "faithfulness",
                      "hallucination": "faithfulness", "safety": "safety"},
    "demo_type": {"interactive-demo": "interactive", "interactive": "interactive",
                  "video-walkthrough": "video", "video": "video",
                  "static-page": "static", "static": "static",
                  "jupyter": "notebook", "notebook": "notebook"},
}
_PUBLISHED_STATUSES = {"published", "live", "public"}
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate|\.ts\.net$|\.local$"
                        r"|^\d{1,3}(?:\.\d{1,3}){3}$", re.I)
_SPLIT_RE = re.compile(r"[^a-z0-9]+")


class StudyFltError(ValueError):
    """Raised for bad study shapes, duplicate ids, or bad filters."""


def _slugify(value):
    if not isinstance(value, str) or not value.strip():
        raise StudyFltError(f"facet value must be a non-empty str: {value!r}")
    slug = _SPLIT_RE.sub("-", value.strip().lower()).strip("-")
    if not slug:
        raise StudyFltError(f"facet value slugifies to empty: {value!r}")
    return slug


def _normalize_value(facet, value):
    slug = _slugify(value)
    _check_air_gap(slug, facet)
    return _ALIASES[facet].get(slug, slug)


def _check_air_gap(text, field):
    if _AIRGAP_RE.search(str(text)):
        raise StudyFltError(f"{field} breaks the strict L3 air-gap: {text!r}")


def _study_id(study):
    for field in ("id", "slug"):
        value = study.get(field)
        if isinstance(value, str) and value.strip():
            _check_air_gap(value.strip(), field)
            return value.strip()
    raise StudyFltError(f"study needs a non-empty id/slug: {study!r}")


def _is_published(study):
    if study.get("published") is False:
        return False
    status = study.get("status")
    if isinstance(status, str) and status.strip():
        return status.strip().lower() in _PUBLISHED_STATUSES
    return True


def study_facets(study):
    """Normalized ``{facet: sorted unique slugs}`` for one study.

    Missing/empty facets become ``["unclassified"]``. Accepts a single
    string or a list for each facet field.
    """
    if not isinstance(study, dict):
        raise StudyFltError(f"study must be a dict: {study!r}")
    out = {}
    for facet in FACETS:
        raw = None
        for field in _FACET_FIELDS[facet]:
            if study.get(field) is not None:
                raw = study[field]
                break
        values = []
        if isinstance(raw, str):
            raw = [raw]
        if isinstance(raw, (list, tuple)):
            values = sorted({_normalize_value(facet, v) for v in raw if v})
        out[facet] = values or ["unclassified"]
    return out


def build_study_index(studies):
    """Build ``{schema, total, published, excluded, facets, studies}``.

    ``facets`` maps facet -> value slug -> sorted published study ids.
    Unpublished studies are counted in ``excluded`` but not indexed.
    Duplicate ids (among published studies) raise ``StudyFltError``.
    """
    if not isinstance(studies, (list, tuple)) or not studies:
        raise StudyFltError("studies must be a non-empty list")
    facets = {facet: {} for facet in FACETS}
    indexed = {}
    excluded = 0
    for study in studies:
        if not isinstance(study, dict):
            raise StudyFltError(f"study must be a dict: {study!r}")
        sid = _study_id(study)
        if not _is_published(study):
            excluded += 1
            continue
        if sid in indexed:
            raise StudyFltError(f"duplicate study id: {sid!r}")
        normalized = study_facets(study)
        indexed[sid] = normalized
        for facet, values in normalized.items():
            for value in values:
                facets[facet].setdefault(value, []).append(sid)
    for facet in FACETS:
        for ids in facets[facet].values():
            ids.sort()
    return {"schema": SCHEMA, "total": len(studies),
            "published": len(indexed), "excluded": excluded,
            "facets": facets, "studies": indexed}


def _criteria_values(facet, value):
    if value is None:
        return None
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, (list, tuple)) or not value:
        raise StudyFltError(f"{facet} filter must be a str or non-empty list: {value!r}")
    return {_normalize_value(facet, v) for v in value}


def filter_studies(index, *, domain=None, metric_family=None, demo_type=None):
    """Sorted published ids matching ALL given facets (OR within a facet).

    Unknown facet values match nothing; no criteria returns every
    published id, sorted.
    """
    if not isinstance(index, dict) or "facets" not in index:
        raise StudyFltError("index must come from build_study_index")
    criteria = {}
    for facet, value in (("domain", domain), ("metric_family", metric_family),
                         ("demo_type", demo_type)):
        normalized = _criteria_values(facet, value)
        if normalized is not None:
            criteria[facet] = normalized
    if not criteria:
        return sorted(index["studies"])
    result = None
    for facet, wanted in criteria.items():
        matched = set()
        for value in wanted:
            matched.update(index["facets"][facet].get(value, ()))
        result = matched if result is None else result & matched
    return sorted(result)


def facet_counts(index, facet):
    """``[(slug, count)]`` for a facet, count desc then slug asc."""
    if facet not in FACETS:
        raise StudyFltError(f"facet must be one of {FACETS}: {facet!r}")
    return sorted(((slug, len(ids)) for slug, ids in index["facets"][facet].items()),
                  key=lambda pair: (-pair[1], pair[0]))


def render_markdown(index):
    """Render an index as Markdown facet tables plus totals."""
    lines = ["# Published case-study filter index", "",
             f"- Total: {index['total']} | Published: {index['published']} "
             f"| Excluded: {index['excluded']}", ""]
    for facet in FACETS:
        lines.append(f"## {facet}")
        lines.append("")
        lines.append("| value | studies |")
        lines.append("|---|---|")
        for slug, count in facet_counts(index, facet):
            lines.append(f"| {slug} | {count} |")
        lines.append("")
    return "\n".join(lines)


__all__ = ["SCHEMA", "FACETS", "StudyFltError", "study_facets",
           "build_study_index", "filter_studies", "facet_counts",
           "render_markdown"]
