"""Eval benchmark tag taxonomy validator.

Pure Python, stdlib only. Enforces canonical tag values across three
dimensions for benchmark manifests:

- ``domain`` (required): reasoning, coding, math, language, vision,
  audio, multimodal, knowledge, agentic, safety
- ``difficulty`` (required): easy, medium, hard, expert
- ``modality`` (optional): text, image, audio, video, code, multimodal

Values are case-insensitive and normalized to lowercase; duplicates are
collapsed. Unknown dimensions, missing required dimensions, empty
lists, and non-canonical values are reported as issue strings.
"""

import copy

SCHEMA = "l3-portfolio/eval-tag-taxonomy/v1"

DOMAINS = frozenset(
    {
        "reasoning",
        "coding",
        "math",
        "language",
        "vision",
        "audio",
        "multimodal",
        "knowledge",
        "agentic",
        "safety",
    }
)
DIFFICULTIES = frozenset({"easy", "medium", "hard", "expert"})
MODALITIES = frozenset({"text", "image", "audio", "video", "code", "multimodal"})

VOCABULARY = {
    "domain": sorted(DOMAINS),
    "difficulty": sorted(DIFFICULTIES),
    "modality": sorted(MODALITIES),
}
REQUIRED_DIMENSIONS = ("domain", "difficulty")
_KNOWN_DIMENSIONS = frozenset(VOCABULARY)


class TaxonomyError(ValueError):
    pass


def canonical_taxonomy():
    """Deep copy of the canonical vocabulary, dimension -> sorted values."""
    return copy.deepcopy(VOCABULARY)


def _as_list(value, dimension):
    if isinstance(value, str):
        return [value]
    if isinstance(value, (list, tuple)) and value:
        return list(value)
    raise TaxonomyError(f"{dimension}: expected a string or non-empty list")


def validate_tags(tags):
    """Return a list of issue strings for a ``tags`` dict (empty = valid)."""
    if not isinstance(tags, dict):
        return ["tags: expected a dict"]
    issues = []
    for key in tags:
        if key not in _KNOWN_DIMENSIONS:
            issues.append(f"{key}: unknown dimension (use one of {sorted(_KNOWN_DIMENSIONS)})")
    for dimension in REQUIRED_DIMENSIONS:
        if dimension not in tags:
            issues.append(f"{dimension}: missing")
    for dimension, vocabulary in VOCABULARY.items():
        if dimension not in tags:
            continue
        try:
            values = _as_list(tags[dimension], dimension)
        except TaxonomyError as exc:
            issues.append(str(exc))
            continue
        for value in values:
            if not isinstance(value, str) or not value.strip():
                issues.append(f"{dimension}: expected a non-empty string, got {value!r}")
            elif value.strip().lower() not in vocabulary:
                issues.append(
                    f"{dimension}: {value.strip()!r} not canonical "
                    f"(use one of {vocabulary})"
                )
    return issues


def normalize_tags(tags):
    """Normalize ``tags`` to lowercase, deduplicated lists per dimension.

    Raises ``TaxonomyError`` listing every issue when invalid.
    """
    issues = validate_tags(tags)
    if issues:
        raise TaxonomyError("; ".join(issues))
    normalized = {}
    for dimension, value in tags.items():
        seen = []
        for item in _as_list(value, dimension):
            lowered = item.strip().lower()
            if lowered not in seen:
                seen.append(lowered)
        normalized[dimension] = seen
    return normalized


def validate_manifest(manifest):
    """Return issue strings for one ``{id, tags}`` manifest."""
    if not isinstance(manifest, dict):
        return ["manifest: expected a dict"]
    issues = []
    if not isinstance(manifest.get("id"), str) or not manifest["id"].strip():
        issues.append("id: missing or empty")
    if "tags" not in manifest:
        issues.append("tags: missing")
    else:
        issues.extend(validate_tags(manifest["tags"]))
    return issues


def validate_manifests(manifests):
    """Validate a batch; returns ``[{id, issues}]`` in input order."""
    if not isinstance(manifests, (list, tuple)) or not manifests:
        raise TaxonomyError("manifests must be a non-empty list")
    results = []
    seen_ids = set()
    for position, manifest in enumerate(manifests, start=1):
        issues = validate_manifest(manifest)
        manifest_id = manifest.get("id") if isinstance(manifest, dict) else None
        if isinstance(manifest_id, str) and manifest_id.strip():
            if manifest_id in seen_ids:
                issues.append(f"id: duplicate {manifest_id!r}")
            seen_ids.add(manifest_id)
        else:
            manifest_id = f"<manifest {position}>"
        results.append({"id": manifest_id, "issues": issues})
    return results


def summarize_taxonomy(manifests):
    """Count canonical tag values across valid manifests only."""
    counts = {dimension: {} for dimension in VOCABULARY}
    valid = invalid = 0
    for result in validate_manifests(manifests):
        if result["issues"]:
            invalid += 1
            continue
        valid += 1
        manifest = next(m for m in manifests if m.get("id") == result["id"])
        for dimension, values in normalize_tags(manifest["tags"]).items():
            for value in values:
                counts[dimension][value] = counts[dimension].get(value, 0) + 1
    return {"total": valid + invalid, "valid": valid, "invalid": invalid, "counts": counts}


def render_taxonomy_markdown(manifests):
    """Render a manifest x dimension table with validity status."""
    lines = [
        "| Manifest | domain | difficulty | modality | status |",
        "|---|---|---|---|---|",
    ]
    for result in validate_manifests(manifests):
        manifest = next(
            (m for m in manifests if isinstance(m, dict) and m.get("id") == result["id"]),
            {},
        )
        tags = manifest.get("tags") if isinstance(manifest, dict) else None
        if isinstance(tags, dict):
            def _cell(dimension):
                value = tags.get(dimension)
                if value is None:
                    return "—"
                values = value if isinstance(value, (list, tuple)) else [value]
                return ", ".join(str(v).strip().lower() for v in values)
        else:
            def _cell(dimension):  # noqa: F811
                return "—"
        status = "valid" if not result["issues"] else f"{len(result['issues'])} issue(s)"
        lines.append(
            f"| {result['id']} | {_cell('domain')} | {_cell('difficulty')} "
            f"| {_cell('modality')} | {status} |"
        )
    return "\n".join(lines)
