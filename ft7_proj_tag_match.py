"""Portfolio project filter matcher (pure Python, stdlib only).

Filters showcase projects by domain tags and outcome keywords, with
deterministic scoring. Tags are slug-normalized (case/punctuation/
plural aliases collapse); keywords match whole words or phrases in
title, summary, and outcome text.

Semantics: when both tags and keywords are given, a project must pass
both dimensions. ``mode="any"`` needs >=1 hit per dimension;
``mode="all"`` needs every requested tag / keyword. Score =
3*matched_tags + 2*title_keyword_hits + 1*body_keyword_hits, sorted
descending, ties by project id. Empty query returns all projects
(score 0, id order).

Distinct from ``ft7_tag_filter_norm`` (slug/query canonicalization
only) and ``tag_facet_counts`` (counts): this one ranks projects.

Verified against faceted-filter AND/OR practice via search_hub
(SearXNG tier1, 2027-01-02).
"""
import re

SCHEMA = "l3-portfolio/ft7-proj-tag-match/v1"
_ALIASES = {
    "evaluation": ("eval", "evals", "llm-eval", "llm-evals", "evaluations"),
    "benchmark": ("benchmarks", "bench"),
    "rag": ("retrieval-augmented-generation", "retrieval-augmented"),
    "agent": ("agents", "agentic", "multi-agent"),
    "case-study": ("case-studies", "casestudy"),
    "prompting": ("prompt-engineering",),
    "accessibility": ("a11y", "accessible"),
}
_LOOKUP = {}
for _canonical, _variants in _ALIASES.items():
    _LOOKUP[_canonical] = _canonical
    for _variant in _variants:
        _LOOKUP[_variant] = _canonical
_SPLIT_RE = re.compile(r"[^a-z0-9]+")
_WORD_RE = re.compile(r"[a-z0-9]+")


class ProjTagMatchError(ValueError):
    """Raised for bad project shapes, tags, keywords, or modes."""


def normalize_tag(raw):
    """Slug-normalize one tag; aliases collapse to canonical slugs."""
    if not isinstance(raw, str):
        raise ProjTagMatchError(f"tag must be a string, got {raw!r}")
    slug = _SPLIT_RE.sub("-", raw.strip().lower()).strip("-")
    if not slug:
        raise ProjTagMatchError(f"tag {raw!r} normalizes to empty")
    return _LOOKUP.get(slug, slug)


def _normalize_tags(tags):
    if tags is None:
        return []
    if isinstance(tags, str):
        tags = [tags]
    try:
        iterator = iter(tags)
    except TypeError:
        raise ProjTagMatchError(f"tags must be iterable, got {tags!r}") from None
    result = []
    for raw in iterator:
        slug = normalize_tag(raw)
        if slug not in result:
            result.append(slug)
    return result


def _normalize_keywords(keywords):
    if keywords is None:
        return []
    if isinstance(keywords, str):
        keywords = [keywords]
    try:
        iterator = iter(keywords)
    except TypeError:
        raise ProjTagMatchError(f"keywords must be iterable, got {keywords!r}") from None
    result = []
    for raw in iterator:
        if not isinstance(raw, str) or not raw.strip():
            raise ProjTagMatchError(f"keyword must be a non-empty string, got {raw!r}")
        keyword = raw.strip().lower()
        if keyword not in result:
            result.append(keyword)
    return result


def _validate_project(project, index):
    if not isinstance(project, dict):
        raise ProjTagMatchError(f"project[{index}] must be a dict, got {project!r}")
    pid = project.get("id")
    if not isinstance(pid, str) or not pid.strip():
        raise ProjTagMatchError(f"project[{index}] needs a non-empty string id")
    tags = project.get("tags", [])
    if not isinstance(tags, (list, tuple)):
        raise ProjTagMatchError(f"project {pid!r} tags must be a list")
    for tag in tags:
        if not isinstance(tag, str):
            raise ProjTagMatchError(f"project {pid!r} tags must be strings")
    for field in ("title", "summary"):
        if field in project and not isinstance(project[field], str):
            raise ProjTagMatchError(f"project {pid!r} {field} must be a string")
    outcomes = project.get("outcomes", [])
    if not isinstance(outcomes, (list, tuple)) or not all(isinstance(o, str) for o in outcomes):
        raise ProjTagMatchError(f"project {pid!r} outcomes must be a list of strings")
    return pid


def _keyword_hit(keyword, text):
    """Whole-word or phrase match in lowercased text."""
    if " " in keyword:
        return keyword in text
    return keyword in _WORD_RE.findall(text)


def match_projects(projects, *, tags=None, keywords=None, mode="any"):
    """Rank projects matching the given tags and/or keywords."""
    if mode not in ("any", "all"):
        raise ProjTagMatchError(f"mode must be 'any' or 'all', got {mode!r}")
    if not isinstance(projects, (list, tuple)):
        raise ProjTagMatchError("projects must be a list")
    wanted_tags = _normalize_tags(tags)
    wanted_keywords = _normalize_keywords(keywords)
    results = []
    for index, project in enumerate(projects):
        pid = _validate_project(project, index)
        project_tags = {normalize_tag(t) for t in project.get("tags", [])}
        matched_tags = [t for t in wanted_tags if t in project_tags]
        if wanted_tags and (len(matched_tags) == len(wanted_tags) if mode == "all" else matched_tags):
            pass
        elif wanted_tags:
            continue
        title = project.get("title", "").lower()
        body = " ".join([project.get("summary", ""), *project.get("outcomes", [])]).lower()
        matched_keywords, title_hits, body_hits = [], 0, 0
        for keyword in wanted_keywords:
            in_title, in_body = _keyword_hit(keyword, title), _keyword_hit(keyword, body)
            if in_title or in_body:
                matched_keywords.append(keyword)
                title_hits += in_title
                body_hits += in_body
        if wanted_keywords and (len(matched_keywords) == len(wanted_keywords) if mode == "all" else matched_keywords):
            pass
        elif wanted_keywords:
            continue
        score = 3 * len(matched_tags) + 2 * title_hits + body_hits
        results.append({"project": project, "id": pid, "score": score,
                        "matched_tags": matched_tags, "matched_keywords": matched_keywords})
    results.sort(key=lambda r: (-r["score"], r["id"]))
    return results


search_projects = match_projects


def filter_projects(projects, **kwargs):
    """Return matching project ids in ranked order."""
    return [r["id"] for r in match_projects(projects, **kwargs)]


def render_markdown(results):
    """Render match results as Markdown."""
    lines = [f"# Project filter matches ({len(results)})"]
    for result in results:
        lines.append(f"- `{result['id']}` score={result['score']} tags={result['matched_tags']} keywords={result['matched_keywords']}")
    if not results:
        lines.append("- no matches")
    return "\n".join(lines) + "\n"
