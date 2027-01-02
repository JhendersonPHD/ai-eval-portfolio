"""Benchmark filter facet map (pure Python, stdlib only).

Indexes showcase benchmarks by three fixed facets — ``domain``,
``task_type``, and ``metric_family`` — mapping each facet value slug
to sorted benchmark ids. Distinct from ``ft7_tag_facet_idx`` (free
tags grouped by eval/safety/systems dimension) and flat tag counts:
here the facets are fixed benchmark metadata fields, multi-valued,
with an ``unclassified`` bucket for missing values.
"""
import re

SCHEMA = "l3-portfolio/ft7-bench-facets/v1"
DEFAULT_FACETS = ("domain", "task_type", "metric_family")
_FACET_ALIASES = {
    "domain": ("domain", "category"),
    "task_type": ("task_type", "task"),
    "metric_family": ("metric_family", "family"),
}
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate", re.I)


class BenchFacetsError(ValueError):
    """Raised for malformed benchmarks, facets, or filters."""


def _slugify(value):
    if not isinstance(value, str) or not value.strip():
        raise BenchFacetsError(f"facet value must be a non-empty string, got {value!r}")
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not slug:
        raise BenchFacetsError(f"facet value has no slug: {value!r}")
    return slug


def _benchmark_id(bench):
    for field in ("id", "slug", "name", "title"):
        value = bench.get(field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    raise BenchFacetsError(f"benchmark must have a non-empty id/slug/name/title: {bench!r}")


def _facet_values(bench, facet):
    """Deduped (slug, display) pairs for one facet (aliases, multi-value)."""
    raw = None
    for alias in _FACET_ALIASES.get(facet, (facet,)):
        if alias in bench:
            raw = bench[alias]
            break
    if raw is None:
        return [("unclassified", "Unclassified")]
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, (list, tuple)) or not raw:
        return [("unclassified", "Unclassified")]
    out, seen = [], set()
    for value in raw:
        slug = _slugify(value)
        if slug not in seen:
            seen.add(slug)
            out.append((slug, value.strip()))
    return out or [("unclassified", "Unclassified")]


def build_bench_facets(benchmarks, *, facets=DEFAULT_FACETS):
    """Build facet -> value slug -> sorted benchmark ids index."""
    if isinstance(facets, (str, dict)) or not isinstance(facets, (list, tuple)) \
            or not facets or not all(isinstance(f, str) and f.strip() for f in facets):
        raise BenchFacetsError("facets must be a non-empty list of facet names")
    if isinstance(benchmarks, (str, dict)) or not isinstance(benchmarks, (list, tuple)) \
            or not benchmarks:
        raise BenchFacetsError("benchmarks must be a non-empty list of dicts")
    buckets = {facet: {} for facet in facets}
    summaries, seen_ids = [], set()
    for bench in benchmarks:
        if not isinstance(bench, dict):
            raise BenchFacetsError(f"each benchmark must be a dict, got {bench!r}")
        bench_id = _benchmark_id(bench)
        if bench_id in seen_ids:
            raise BenchFacetsError(f"duplicate benchmark id: {bench_id!r}")
        seen_ids.add(bench_id)
        title = bench.get("title")
        if isinstance(title, str) and _AIRGAP_RE.search(title):
            raise BenchFacetsError(f"benchmark {bench_id!r} title breaks L3 air-gap")
        per_bench = {}
        for facet in facets:
            slugs = []
            for slug, display in _facet_values(bench, facet):
                if _AIRGAP_RE.search(display):
                    raise BenchFacetsError(f"benchmark {bench_id!r} {facet} {display!r} breaks L3 air-gap")
                if slug not in slugs:
                    slugs.append(slug)
                bucket = buckets[facet].setdefault(
                    slug, {"display": display, "benchmark_ids": set()})
                bucket["benchmark_ids"].add(bench_id)
            per_bench[facet] = sorted(slugs)
        summaries.append({"id": bench_id, "facets": per_bench})
    facet_index = {}
    for facet, bucket in buckets.items():
        facet_index[facet] = {
            slug: {"display": data["display"], "count": len(data["benchmark_ids"]),
                   "benchmark_ids": sorted(data["benchmark_ids"])}
            for slug, data in sorted(
                bucket.items(), key=lambda kv: (-len(kv[1]["benchmark_ids"]), kv[0]))
        }
    return {"schema": SCHEMA, "facets": facet_index, "benchmarks": summaries,
            "totals": {"benchmarks": len(benchmarks),
                       "classified": {facet: sum(
                           1 for b in summaries
                           if "unclassified" not in b["facets"][facet])
                           for facet in facets}}}


def filter_benchmarks(index, **criteria):
    """Sorted ids matching ALL facet=value criteria (AND)."""
    if not criteria:
        raise BenchFacetsError("filter_benchmarks needs at least one criterion")
    result = None
    for facet, value in criteria.items():
        if facet not in index["facets"]:
            raise BenchFacetsError(f"unknown facet: {facet!r}")
        entry = index["facets"][facet].get(_slugify(value))
        ids = set(entry["benchmark_ids"]) if entry else set()
        result = ids if result is None else result & ids
    return sorted(result)


def facet_values(index, facet):
    """(slug, entry) pairs for a facet, already sorted count desc/slug asc."""
    if facet not in index["facets"]:
        raise BenchFacetsError(f"unknown facet: {facet!r}")
    return list(index["facets"][facet].items())


def render_markdown(index):
    """Render each facet as a Markdown table."""
    lines = []
    for facet, values in index["facets"].items():
        lines.append(f"## {facet}")
        lines.append("")
        lines.append("| value | count | benchmark_ids |")
        lines.append("|---|---|---|")
        for slug, entry in values.items():
            lines.append(f"| `{slug}` | {entry['count']} "
                         f"| {', '.join(entry['benchmark_ids'])} |")
        lines.append("")
    return "\n".join(lines)
