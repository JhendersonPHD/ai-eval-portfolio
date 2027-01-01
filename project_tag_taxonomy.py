"""Showcase tag taxonomy normalizer (pure Python, stdlib only).

Collapse synonymous free-form portfolio tags (``ML``, ``machine-learning``,
``llm-eval``) into a clean canonical display set (``Machine Learning``,
``LLM Evaluation``). Unknown tags pass through title-cased, so the
taxonomy grows without dropping data. Custom synonym maps extend or
override the defaults.

Public API:
    normalize_tag(raw, *, synonyms=None)
    canonicalize_tags(tags, *, synonyms=None)
    normalize_projects(projects, *, synonyms=None)
    build_taxonomy_index(projects, *, synonyms=None)
    render_taxonomy_markdown(index), render_tag_chips_html(tags)
"""
import html
import re

SCHEMA = "l3-portfolio/project-tag-taxonomy/v1"

# Canonical display name -> aliases (matched case/punctuation-insensitively).
DEFAULT_SYNONYMS = {
    "Machine Learning": ["ml", "machine learning", "machine-learning"],
    "LLM Evaluation": ["llm eval", "llm-eval", "llm evaluation",
                       "eval", "evals", "model evaluation"],
    "Benchmarking": ["benchmark", "benchmarks", "bench"],
    "Prompt Engineering": ["prompt engineering", "prompting", "prompts"],
    "Data Visualization": ["data viz", "dataviz", "visualization",
                           "visualisation", "charts"],
    "Accessibility": ["a11y", "accessibility", "wcag"],
    "Web Performance": ["web perf", "performance", "cwv",
                        "core web vitals", "lighthouse"],
    "Python": ["python", "py"],
    "JavaScript": ["javascript", "js", "node", "node.js"],
    "API Design": ["api", "apis", "rest", "rest api", "api design"],
    "Testing": ["tests", "testing", "unit tests", "pytest"],
    "Documentation": ["docs", "documentation", "readme"],
    "Open Source": ["oss", "open source", "open-source"],
    "Computer Vision": ["cv", "computer vision", "vision"],
    "Security": ["security", "sec"],
    "DevOps": ["devops", "ci/cd", "cicd", "infrastructure"],
    "UI/UX Design": ["ui", "ux", "ui/ux", "ui ux", "design", "frontend"],
    "Audio": ["audio", "tts", "speech"],
    "Video": ["video", "media"],
}

_AIR_GAP_RE = re.compile(r"\bL2\b|GlassThorn|Probate", re.I)


class TaxonomyError(ValueError):
    """Raised for malformed tags, synonym maps, or project records."""


def _key(raw):
    """Lookup key: lowercase, punctuation runs -> single space."""
    return re.sub(r"[^a-z0-9]+", " ", raw.lower()).strip()


def _display(raw):
    """Title-case fallback for unknown tags, preserving acronyms-ish input."""
    cleaned = re.sub(r"[_-]+", " ", raw.strip().lstrip("#@").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned.title() if cleaned else ""


def _build_lookup(synonyms):
    """Return {lookup_key: canonical} from defaults merged with ``synonyms``."""
    merged = {canonical: list(aliases)
              for canonical, aliases in DEFAULT_SYNONYMS.items()}
    if synonyms is not None:
        if not isinstance(synonyms, dict):
            raise TaxonomyError("synonyms must be a dict of canonical -> aliases")
        for canonical, aliases in synonyms.items():
            if not isinstance(canonical, str) or not canonical.strip():
                raise TaxonomyError("synonym canonical names must be non-empty strings")
            if not isinstance(aliases, (list, tuple)) or not aliases:
                raise TaxonomyError(f"synonyms[{canonical!r}] must be a non-empty list")
            for alias in aliases:
                if not isinstance(alias, str) or not alias.strip():
                    raise TaxonomyError(f"synonyms[{canonical!r}] aliases must be non-empty strings")
            merged[canonical.strip()] = list(aliases)
    lookup, owners = {}, {}
    for canonical, aliases in merged.items():
        for alias in [canonical, *aliases]:
            key = _key(alias)
            if not key:
                continue
            if key in owners and owners[key] != canonical:
                raise TaxonomyError(f"alias {alias!r} maps to both {owners[key]!r} and {canonical!r}")
            lookup[key] = canonical
            owners[key] = canonical
    return lookup


def normalize_tag(raw, *, synonyms=None):
    """Map one raw tag to its canonical display name.

    Leading ``#``/``@`` and case/punctuation variants collapse; unknown
    tags return title-cased. Raises on non-string, blank, or air-gap tags.
    """
    if not isinstance(raw, str):
        raise TaxonomyError(f"tag must be a string, got {raw!r}")
    cleaned = raw.strip().lstrip("#@").strip()
    if not cleaned:
        raise TaxonomyError("tag must be non-empty")
    if _AIR_GAP_RE.search(cleaned):
        raise TaxonomyError(f"tag {cleaned!r} breaks the L3 air-gap")
    return _build_lookup(synonyms).get(_key(cleaned)) or _display(cleaned)


def _as_tag_list(tags):
    if isinstance(tags, str):
        return [tags]
    if not isinstance(tags, (list, tuple, set, frozenset)):
        raise TaxonomyError("tags must be a string or a list of strings")
    return list(tags)


def canonicalize_tags(tags, *, synonyms=None):
    """Canonicalize a tag collection, deduped in first-seen order."""
    lookup = _build_lookup(synonyms)
    seen, result = set(), []
    for raw in _as_tag_list(tags):
        if not isinstance(raw, str):
            raise TaxonomyError(f"tag must be a string, got {raw!r}")
        cleaned = raw.strip().lstrip("#@").strip()
        if not cleaned:
            continue
        if _AIR_GAP_RE.search(cleaned):
            raise TaxonomyError(f"tag {cleaned!r} breaks the L3 air-gap")
        canonical = lookup.get(_key(cleaned)) or _display(cleaned)
        if canonical not in seen:
            seen.add(canonical)
            result.append(canonical)
    return result


def normalize_projects(projects, *, synonyms=None):
    """Canonicalize ``tags`` on each ``{id, tags}`` project record.

    Returns new dicts (inputs untouched) adding ``canonical_tags`` and
    ``collapsed`` (how many raw tags were synonyms/duplicates of others).
    """
    if not isinstance(projects, (list, tuple)):
        raise TaxonomyError("projects must be a list of dicts")
    normalized = []
    for idx, project in enumerate(projects):
        if not isinstance(project, dict):
            raise TaxonomyError(f"projects[{idx}] must be a dict")
        pid = project.get("id")
        if not isinstance(pid, str) or not pid.strip():
            raise TaxonomyError(f"projects[{idx}].id must be a non-empty string")
        raw_tags = _as_tag_list(project.get("tags", []))
        canonical = canonicalize_tags(raw_tags, synonyms=synonyms)
        record = dict(project)
        record["canonical_tags"] = canonical
        record["collapsed"] = len([t for t in raw_tags if isinstance(t, str) and t.strip()]) - len(canonical)
        normalized.append(record)
    return normalized


def build_taxonomy_index(projects, *, synonyms=None):
    """Count canonical tags across projects (count desc, then name asc)."""
    normalized = normalize_projects(projects, synonyms=synonyms)
    counts, projects_for = {}, {}
    for record in normalized:
        for tag in record["canonical_tags"]:
            counts[tag] = counts.get(tag, 0) + 1
            projects_for.setdefault(tag, []).append(record["id"])
    entries = [{"tag": tag, "count": counts[tag],
                "project_ids": projects_for[tag]}
               for tag in sorted(counts, key=lambda t: (-counts[t], t))]
    return {"schema": SCHEMA, "total_projects": len(normalized),
            "total_tags": len(entries), "entries": entries}


def render_taxonomy_markdown(index):
    """Markdown table for an index from :func:`build_taxonomy_index`."""
    lines = ["| Canonical tag | Projects | Project ids |",
             "|---|---:|---|"]
    for entry in index["entries"]:
        lines.append(f"| {entry['tag']} | {entry['count']} "
                     f"| {', '.join(entry['project_ids'])} |")
    return "\n".join(lines) + "\n"


def render_tag_chips_html(tags):
    """Escaped ``<span class="tag-chip">`` chips for canonical tags."""
    return "".join(f'<span class="tag-chip">{html.escape(tag)}</span>'
                   for tag in tags)
