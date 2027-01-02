"""Showcase tag cleaner: canonical display forms, variant dedup.

Canonicalizes project skill tags by a normalized key (casefolded,
``[-_\\s]+`` collapsed to one space) so ``"Machine-Learning"``,
``"machine learning"`` and ``"MACHINE_LEARNING"`` collapse to one
tag. A built-in alias map gives common skills one display form
(``llm`` / ``Large Language Model`` -> ``LLM``, ``k8s`` ->
``Kubernetes``); unaliased tags keep their first-seen display form
with whitespace collapsed. Distinct from ``ft7_tag_slug_dedup``
(hyphenated slugs + singularization) and ``ft7_tag_filter_norm``
(query-string slugs): this preserves display text for cards.
Pure stdlib.
"""
import re

SCHEMA = "l3-portfolio/ft7-tag-norm-r19/v1"
DEFAULT_ALIASES = {
    "machine learning": "Machine Learning", "ml": "ML",
    "deep learning": "Deep Learning", "llm": "LLM",
    "large language model": "LLM", "large language models": "LLM",
    "rag": "RAG", "retrieval augmented generation": "RAG",
    "mcp": "MCP", "model context protocol": "MCP",
    "ci": "CI", "continuous integration": "CI", "cd": "CD",
    "continuous delivery": "CD", "ci/cd": "CI/CD",
    "python": "Python", "pytest": "pytest", "javascript": "JavaScript",
    "typescript": "TypeScript", "nlp": "NLP",
    "natural language processing": "NLP",
    "computer vision": "Computer Vision", "cv": "Computer Vision",
    "sql": "SQL", "docker": "Docker", "kubernetes": "Kubernetes",
    "k8s": "Kubernetes", "ai": "AI", "artificial intelligence": "AI",
    "data science": "Data Science", "devops": "DevOps",
    "dev ops": "DevOps", "api": "API", "rest api": "REST API",
    "graphql": "GraphQL", "html": "HTML", "css": "CSS",
    "git": "Git", "linux": "Linux", "bash": "Bash", "shell": "Shell",
    "rust": "Rust", "go": "Go", "golang": "Go", "java": "Java",
    "c++": "C++", "cpp": "C++", "c#": "C#", "csharp": "C#",
    "react": "React", "node": "Node.js", "nodejs": "Node.js",
    "node.js": "Node.js",
}
_KEY_RE = re.compile(r"[\s\-_]+")


class TagNormError(ValueError):
    """Raised for bad tag inputs or alias maps."""


def _key(raw):
    return _KEY_RE.sub(" ", raw.strip().casefold()).strip()


def _alias_lookup(aliases):
    if aliases is None:
        return {_key(k): v for k, v in DEFAULT_ALIASES.items()}
    if not isinstance(aliases, dict):
        raise TagNormError("aliases must be a dict of variant -> display form")
    lookup = {}
    for variant, display in aliases.items():
        if not isinstance(variant, str) or not isinstance(display, str) \
                or not variant.strip() or not display.strip():
            raise TagNormError("aliases must map non-empty str to non-empty str")
        lookup[_key(variant)] = " ".join(display.split())
    return lookup


def canonical_tag(raw, *, aliases=None):
    """Canonical display form for one tag; ``""`` if empty/blank."""
    if not isinstance(raw, str):
        raise TagNormError(f"tag must be a str, got {type(raw).__name__}")
    display = " ".join(raw.split())
    if not display:
        return ""
    return _alias_lookup(aliases).get(_key(raw), display)


def _raw_tags(tags):
    if isinstance(tags, str):
        return [part for part in re.split(r"[,;]", tags) if part.strip()]
    if isinstance(tags, (list, tuple, set, frozenset)):
        raw = []
        for item in tags:
            if isinstance(item, str):
                raw.append(item)
            elif isinstance(item, dict):
                value = item.get("name") or item.get("label") or item.get("tag")
                if isinstance(value, str):
                    raw.append(value)
            else:
                raise TagNormError(f"tag entries must be str or dict, got {type(item).__name__}")
        return raw
    raise TagNormError(f"tags must be a str or iterable, got {type(tags).__name__}")


def normalize_tags(tags, *, aliases=None):
    """Canonical display forms, deduped in first-seen order; blanks dropped."""
    lookup = _alias_lookup(aliases)
    seen, result = set(), []
    for raw in _raw_tags(tags):
        display = lookup.get(_key(raw)) or " ".join(raw.split())
        if not display or _key(display) in seen:
            continue
        seen.add(_key(display))
        result.append(display)
    return result


def clean_project(project, *, tag_field="tags", aliases=None):
    """Return ``{project, tags, dropped}`` with cleaned tags on a copy.

    The input project is not mutated. ``dropped`` lists raw tags that
    duplicated an earlier canonical form (or were blank).
    """
    if not isinstance(project, dict):
        raise TagNormError(f"project must be a dict, got {type(project).__name__}")
    raw = project.get(tag_field) or []
    cleaned = normalize_tags(raw, aliases=aliases)
    kept = set()
    dropped = []
    for item in _raw_tags(raw):
        display = canonical_tag(item, aliases=aliases)
        if not display or _key(display) in kept:
            dropped.append(item)
        else:
            kept.add(_key(display))
    copy = dict(project)
    copy[tag_field] = cleaned
    return {"project": copy, "tags": cleaned, "dropped": dropped}


def render_markdown(result):
    """Render a clean_project result as Markdown."""
    if not isinstance(result, dict) or "tags" not in result:
        raise TagNormError("result must come from clean_project")
    lines = [f"# Cleaned tags: {len(result['tags'])} kept, "
             f"{len(result['dropped'])} dropped", ""]
    lines += [f"- {tag}" for tag in result["tags"]] or ["- (none)"]
    if result["dropped"]:
        lines += ["", "## Dropped duplicates"]
        lines += [f"- {tag!r}" for tag in result["dropped"]]
    return "\n".join(lines) + "\n"


__all__ = ["SCHEMA", "DEFAULT_ALIASES", "TagNormError", "canonical_tag",
           "normalize_tags", "clean_project", "render_markdown"]
