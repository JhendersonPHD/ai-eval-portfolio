"""Project tag frequency indexer (pure Python, stdlib only).

Aggregates topic tags across showcase projects into sorted counts
and cross-project lookup maps (tag -> project ids, project -> tags),
plus a weighted HTML tag cloud. Tags are normalized (lowercase,
whitespace collapsed) and de-duplicated per project, so one project
can never inflate a tag's count.

Public API:
    normalize_tag(tag), build_tag_index(projects, *, min_count=1)
    projects_for_tag(index, tag), render_tag_cloud_html(index, *, max_tags=None)
"""
import html
import re

SCHEMA = "l3-portfolio/portfolio-tag-cloud/v1"
_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn", re.I)


def normalize_tag(tag):
    """Normalize a tag to a lowercase, whitespace-collapsed key."""
    if not isinstance(tag, str):
        raise ValueError("tag must be a string")
    normalized = re.sub(r"\s+", " ", tag).strip().lower()
    if not normalized:
        raise ValueError("tag must not be empty")
    if _AIR_GAP_RE.search(normalized):
        raise ValueError("tag breaks the strict L3 air-gap (L2/GlassThorn)")
    return normalized


def _project_id(project, index):
    for key in ("id", "slug", "name", "title"):
        if isinstance(project.get(key), str) and project[key].strip():
            return project[key].strip()
    raise ValueError(f"project at index {index} needs an id/name/title")


def _project_tags(project):
    tags = project.get("tags")
    if tags is None:
        return []
    if isinstance(tags, str):
        tags = [t for t in re.split(r"[,;]", tags) if t.strip()]
    if not isinstance(tags, (list, tuple)):
        raise ValueError("tags must be a list of strings")
    return tags


def build_tag_index(projects, *, min_count=1):
    """Build sorted tag counts and cross-project lookup maps."""
    if isinstance(projects, dict) and isinstance(projects.get("projects"), list):
        projects = projects["projects"]
    if not isinstance(projects, (list, tuple)) or not projects:
        raise ValueError("projects must be a non-empty list")
    if isinstance(min_count, bool) or not isinstance(min_count, int) or min_count < 1:
        raise ValueError("min_count must be a positive integer")
    by_tag = {}
    by_project = {}
    seen_ids = set()
    for index, project in enumerate(projects):
        if not isinstance(project, dict):
            raise ValueError(f"project at index {index} must be an object")
        project_id = _project_id(project, index)
        if project_id in seen_ids:
            raise ValueError(f"duplicate project id: {project_id!r}")
        seen_ids.add(project_id)
        normalized = sorted({normalize_tag(t) for t in _project_tags(project)})
        by_project[project_id] = normalized
        for tag in normalized:
            by_tag.setdefault(tag, []).append(project_id)
    counts = []
    for tag, project_ids in by_tag.items():
        if len(project_ids) >= min_count:
            counts.append({"tag": tag, "count": len(project_ids),
                           "projects": list(project_ids)})
    counts.sort(key=lambda entry: (-entry["count"], entry["tag"]))
    max_count = counts[0]["count"] if counts else 0
    for entry in counts:
        entry["weight"] = max(1, round(5 * entry["count"] / max_count)) \
            if max_count else 1
    return {"schema": SCHEMA, "total_projects": len(projects),
            "unique_tags": len(by_tag),
            "counts": counts,
            "by_tag": {tag: list(ids) for tag, ids in by_tag.items()},
            "by_project": by_project}


def projects_for_tag(index, tag):
    """Project ids carrying ``tag`` (normalized), in declaration order."""
    return list(index["by_tag"].get(normalize_tag(tag), []))


def render_tag_cloud_html(index, *, max_tags=None):
    """Render the index's counts as a weighted, escaped tag cloud."""
    entries = index["counts"]
    if max_tags is not None:
        if isinstance(max_tags, bool) or not isinstance(max_tags, int) or max_tags < 1:
            raise ValueError("max_tags must be a positive integer")
        entries = entries[:max_tags]
    links = "".join(
        f'<a class="tag tag-w{entry["weight"]}" '
        f'href="#tag-{html.escape(entry["tag"])}" '
        f'data-count="{entry["count"]}">{html.escape(entry["tag"])}</a> '
        for entry in entries)
    return f'<div class="tag-cloud">{links}</div>'
