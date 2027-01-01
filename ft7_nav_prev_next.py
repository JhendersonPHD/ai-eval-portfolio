"""Case-study prev/next neighbor linker (pure Python, stdlib only).

Deterministic neighbor computation across case studies, distinct
from ``case_nav_prev_next`` (category-preference/global fallback):
studies are ordered by ``(date, slug, id)`` -- undated studies sort
last by slug -- or by slug / input order when requested, then each
study gets ``prev``/``next`` links (``None`` at the ends, or
wrapping to the other end with ``wrap=True``) plus its 1-based
``position`` and the ``total`` count.

Public API:
    validate_studies(studies) -> list[str]
    sort_studies(studies, *, sort_by="date") -> list[dict]
    build_neighbors(studies, *, wrap=False, sort_by="date") -> list[dict]
    neighbors_for(studies, slug, **kwargs) -> dict
    check_json_text(text, **kwargs) / check_file(path, **kwargs) -> dict
    render_nav_html(entry) / render_nav_markdown(entry) -> str
    render_markdown(neighbors) -> str

Study records need a slug (``slug`` or ``id``), a ``title``, and a
``href`` (or ``url``); ``date`` (or ``published``/``published_at``)
is used for ordering when ``sort_by="date"``.
"""
import html as _html
import json
import re
from pathlib import PurePosixPath

SCHEMA = "l3-portfolio/ft7-nav-prev-next/v1"
_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_WRAPPERS = ("studies", "cases", "items")


class NavError(ValueError):
    """Raised for malformed study lists or unknown slugs."""


def _field(study, *keys):
    for key in keys:
        value = study.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _slug(study):
    return _field(study, "slug", "id")


def _title(study):
    return _field(study, "title", "name")


def _href(study):
    return _field(study, "href", "url")


def _date(study):
    return _field(study, "date", "published", "published_at")


def validate_studies(studies):
    """Return a list of validation error strings (empty when valid)."""
    if not isinstance(studies, (list, tuple)):
        return ["studies must be a list"]
    errors, seen = [], set()
    for index, study in enumerate(studies):
        if not isinstance(study, dict):
            errors.append(f"study {index}: must be a dict")
            continue
        slug = _slug(study)
        if not slug:
            errors.append(f"study {index}: missing slug/id")
        elif not _SLUG_RE.match(slug):
            errors.append(f"study {index}: slug must be kebab-case: {slug!r}")
        elif slug in seen:
            errors.append(f"study {index}: duplicate slug: {slug!r}")
        seen.add(slug)
        if not _title(study):
            errors.append(f"study {slug or index}: missing title")
        href = _href(study)
        if not href:
            errors.append(f"study {slug or index}: missing href/url")
        elif not href.startswith(("/", "http://", "https://")):
            errors.append(f"study {slug or index}: href must start with /, http://, or https://")
        date = _date(study)
        if date and not _DATE_RE.match(date):
            errors.append(f"study {slug or index}: date must be YYYY-MM-DD: {date!r}")
    return errors


def _sort_key(study):
    date = _date(study) or "9999-12-31"
    return (date, _slug(study) or "", _field(study, "id") or "")


def sort_studies(studies, *, sort_by="date"):
    """Return studies in deterministic order; raises NavError if invalid."""
    errors = validate_studies(studies)
    if errors:
        raise NavError("; ".join(errors))
    if sort_by == "date":
        return sorted(studies, key=_sort_key)
    if sort_by == "slug":
        return sorted(studies, key=lambda s: (_slug(s) or "", _field(s, "id") or ""))
    if sort_by == "input":
        return list(studies)
    raise NavError(f"unknown sort_by: {sort_by!r} (date|slug|input)")


def _link(study, position, total):
    return {"slug": _slug(study), "title": _title(study),
            "href": _href(study), "position": position, "total": total}


def build_neighbors(studies, *, wrap=False, sort_by="date"):
    """Build prev/next neighbor entries in deterministic order."""
    ordered = sort_studies(studies, sort_by=sort_by)
    total = len(ordered)
    neighbors = []
    for index, study in enumerate(ordered):
        prev_index = index - 1 if index > 0 else (total - 1 if wrap and total > 1 else None)
        next_index = index + 1 if index < total - 1 else (0 if wrap and total > 1 else None)
        neighbors.append({
            "schema": SCHEMA, "slug": _slug(study), "title": _title(study),
            "href": _href(study), "position": index + 1, "total": total,
            "prev": _link(ordered[prev_index], prev_index + 1, total)
                    if prev_index is not None else None,
            "next": _link(ordered[next_index], next_index + 1, total)
                    if next_index is not None else None})
    return neighbors


def neighbors_for(studies, slug, **kwargs):
    """Neighbor entry for one slug; raises NavError if unknown."""
    for entry in build_neighbors(studies, **kwargs):
        if entry["slug"] == slug:
            return entry
    raise NavError(f"unknown study slug: {slug!r}")


def _unwrap(parsed):
    if isinstance(parsed, dict):
        for key in _WRAPPERS:
            if isinstance(parsed.get(key), list):
                return parsed[key]
    return parsed


def check_json_text(text, **kwargs):
    """Build neighbors from a JSON document (list or wrapper dict)."""
    if not isinstance(text, str):
        raise NavError(f"text must be a string, got {text!r}")
    try:
        parsed = json.loads(text)
    except ValueError as exc:
        raise NavError(f"invalid JSON: {exc}") from exc
    neighbors = build_neighbors(_unwrap(parsed), **kwargs)
    return {"schema": SCHEMA, "total": len(neighbors), "neighbors": neighbors}


def check_file(path, **kwargs):
    """Read a .json file and build its prev/next neighbors."""
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        raise NavError(f"cannot read {path!r}: {exc}") from exc
    if PurePosixPath(str(path)).suffix.lower() != ".json":
        raise NavError(f"unsupported nav file extension: {PurePosixPath(str(path)).suffix!r}")
    report = check_json_text(text, **kwargs)
    report["path"] = str(path)
    return report


def render_nav_html(entry):
    """Render a prev/next ``<nav>`` block; empty string when no links."""
    if not entry.get("prev") and not entry.get("next"):
        return ""
    parts = [f'<nav class="ft7-prev-next" aria-label="Case study navigation">'
             f'<span class="ft7-nav-position">Case {entry["position"]} of {entry["total"]}</span>']
    if entry.get("prev"):
        prev = entry["prev"]
        parts.append(f'<a rel="prev" href="{_html.escape(prev["href"], quote=True)}">'
                     f'&larr; Previous: {_html.escape(prev["title"])}</a>')
    if entry.get("next"):
        nxt = entry["next"]
        parts.append(f'<a rel="next" href="{_html.escape(nxt["href"], quote=True)}">'
                     f'Next: {_html.escape(nxt["title"])} &rarr;</a>')
    parts.append("</nav>")
    return "".join(parts)


def render_nav_markdown(entry):
    """Render prev/next links as Markdown lines (empty when no links)."""
    lines = []
    if entry.get("prev"):
        prev = entry["prev"]
        lines.append(f"← Previous: [{prev['title']}]({prev['href']})")
    if entry.get("next"):
        nxt = entry["next"]
        lines.append(f"Next: [{nxt['title']}]({nxt['href']}) →")
    return "\n".join(lines)


def render_markdown(neighbors):
    """Render a full neighbor list as a Markdown index table."""
    lines = [f"# Case-Study Prev/Next Index ({SCHEMA})", "",
             f"- studies: {len(neighbors)}", ""]
    for entry in neighbors:
        prev = entry["prev"]["slug"] if entry.get("prev") else "—"
        nxt = entry["next"]["slug"] if entry.get("next") else "—"
        lines.append(f"- {entry['position']}. `{entry['slug']}` — prev: `{prev}`, next: `{nxt}`")
    return "\n".join(lines) + "\n"
