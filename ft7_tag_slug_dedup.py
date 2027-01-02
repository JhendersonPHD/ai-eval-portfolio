"""Project tag slug normalizer with plural/case dedup (pure Python, stdlib only).

Filter tags arrive as ``"LLM Eval"``, ``llm-eval``, ``llm_evals``,
``Benchmarks`` and ``benchmark`` -- all one filter. This module collapses
them to a single canonical slug:

* case, punctuation, underscores, whitespace and accents normalized to
  lowercase hyphenated slugs;
* trailing plurals singularized per token (``categories`` -> ``category``,
  ``benchmarks``/``metrics`` -> singular, ``classes``/``boxes`` -> drop
  ``es``), while ``ss``/``us``/``is`` endings and uncountables
  (``news``, ``data``, ``llm``) are preserved;
* optional alias map (variant slug -> canonical slug) applied after
  singularization;
* duplicates removed in first-seen order, with a report naming what was
  dropped and why.

Distinct from ``ft7_tag_filter_norm`` (alias table + query-string building,
no plural handling) and ``tag_facet_counts`` (counts, not dedup).

Verified against https://schema.org/Thing and general slug conventions via
search_hub (SearXNG tier1, 2027-01-02).
"""
import json
import re
import unicodedata
from pathlib import Path

SCHEMA = "l3-portfolio/ft7-tag-slug-dedup/v1"

_UNCOUNTABLE = {"news", "data", "llm", "ai", "ml", "rag", "qa", "ci", "cd",
                "api", "sdk", "gpu", "cpu", "oss", "as"}
_SPLIT_RE = re.compile(r"[^a-z0-9]+")
_AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|ZWork|Probate|\.ts\.net|\.local\b", re.I)
_IPV4_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


class TagSlugError(ValueError):
    """Raised for malformed tag inputs."""


def slugify_tag(raw):
    """Lowercase hyphenated slug for one raw tag; ``""`` if unslugifiable."""
    if not isinstance(raw, str):
        raise TagSlugError(f"tag must be a string, got {type(raw).__name__}")
    decomposed = unicodedata.normalize("NFKD", raw)
    ascii_text = decomposed.encode("ascii", "ignore").decode("ascii")
    return "-".join(part for part in _SPLIT_RE.split(ascii_text.lower()) if part)


def singularize_token(token):
    """Singularize one already-slugified token, preserving uncountables."""
    if token in _UNCOUNTABLE or len(token) <= 1:
        return token
    if token.endswith("ies") and len(token) > 3:
        return token[:-3] + "y"
    if token.endswith(("sses", "xes", "ches", "shes")):
        return token[:-2]
    if token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def singularize_slug(slug):
    """Singularize every token of a slugified tag."""
    return "-".join(singularize_token(t) for t in slug.split("-"))


def _alias_lookup(aliases):
    if not aliases:
        return {}
    lookup = {}
    for variant, canonical in aliases.items():
        lookup[singularize_slug(slugify_tag(variant))] = singularize_slug(slugify_tag(canonical))
    return lookup


def canonical_tag_slug(raw, *, aliases=None):
    """Canonical slug for one raw tag (``""`` if nothing slugifiable)."""
    slug = singularize_slug(slugify_tag(raw))
    return _alias_lookup(aliases).get(slug, slug)


def _raw_tags(tags):
    """Coerce a string, iterable of str/dict, or {tags|items} wrapper to raw strings."""
    if isinstance(tags, str):
        return [part.strip() for part in re.split(r"[,;]", tags) if part.strip()]
    if isinstance(tags, dict):
        for key in ("tags", "items"):
            if isinstance(tags.get(key), (list, tuple)):
                return _raw_tags(tags[key])
        raise TagSlugError("expected a {tags|items} wrapper")
    if isinstance(tags, (list, tuple)):
        raw = []
        for entry in tags:
            if isinstance(entry, dict):
                for key in ("tag", "slug", "name", "value"):
                    if isinstance(entry.get(key), str):
                        raw.append(entry[key])
                        break
                else:
                    raise TagSlugError(f"tag dict needs one of tag/slug/name/value: {entry!r}")
            elif isinstance(entry, str):
                raw.append(entry)
            else:
                raise TagSlugError(f"tag must be a string or dict, got {type(entry).__name__}")
        return raw
    raise TagSlugError("tags must be a string, list, or {tags|items} wrapper")


def normalize_tags(tags, *, aliases=None):
    """Canonical slugs, deduped in first-seen order; empties dropped."""
    seen, result = set(), []
    for raw in _raw_tags(tags):
        slug = canonical_tag_slug(raw, aliases=aliases)
        if slug and slug not in seen:
            seen.add(slug)
            result.append(slug)
    return result


def dedup_tags(tags, *, aliases=None):
    """Normalize *tags* and report every duplicate dropped."""
    raw_tags = _raw_tags(tags)
    lookup = _alias_lookup(aliases)
    seen, kept_raw, result, duplicates = {}, {}, [], []
    for raw in raw_tags:
        slug = singularize_slug(slugify_tag(raw))
        slug = lookup.get(slug, slug)
        if not slug:
            duplicates.append({"slug": "", "raw": raw, "reason": "empty"})
        elif slug in seen:
            duplicates.append({"slug": slug, "raw": raw, "kept": kept_raw[slug], "reason": "duplicate"})
        else:
            seen[slug] = True
            kept_raw[slug] = raw
            result.append(slug)
    return {"schema": SCHEMA, "ok": not duplicates, "tags": result,
            "input_count": len(raw_tags),
            "output_count": len(result), "duplicates": duplicates}


def find_duplicates(tags, *, aliases=None):
    """Return ``{canonical_slug: [raw tags...]}`` for slugs seen more than once."""
    groups = {}
    for raw in _raw_tags(tags):
        slug = canonical_tag_slug(raw, aliases=aliases)
        if slug:
            groups.setdefault(slug, []).append(raw)
    return {slug: raws for slug, raws in groups.items() if len(raws) > 1}


def check_tags(tags, *, aliases=None):
    """Dedup report plus air-gap issues on the raw tag text."""
    report = dedup_tags(tags, aliases=aliases)
    issues = []
    for raw in _raw_tags(tags):
        if _AIRGAP_RE.search(raw) or _IPV4_RE.search(raw) or _EMAIL_RE.search(raw):
            issues.append({"code": "air_gap", "message": f"tag {raw!r} leaks a private/L2 term", "severity": "error"})
    report["issues"] = issues
    report["ok"] = not report["duplicates"] and not issues
    return report


def dedup_card_tags(cards, *, aliases=None):
    """Return copies of *cards* with normalized ``tags``; inputs unmutated."""
    if not isinstance(cards, (list, tuple)):
        raise TagSlugError("cards must be a list")
    normalized = []
    for card in cards:
        if not isinstance(card, dict) or "tags" not in card:
            raise TagSlugError("each card must be a dict with a 'tags' field")
        copy = dict(card)
        copy["tags"] = normalize_tags(card["tags"], aliases=aliases)
        normalized.append(copy)
    return normalized


def check_json_text(text, *, aliases=None):
    """Check tags in a JSON document (list, or {tags|items} wrapper)."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise TagSlugError(f"invalid JSON: {exc}") from exc
    return check_tags(data, aliases=aliases)


def check_file(path, *, aliases=None):
    """Read a .json file and check its tags."""
    return check_json_text(Path(path).read_text(encoding="utf-8"), aliases=aliases)


def render_markdown(report):
    """Render a dedup/check report as Markdown."""
    lines = [f"# Tag slug dedup — {'PASS' if report['ok'] else 'DUPLICATES'}",
             f"- schema: `{report['schema']}`",
             f"- output tags: {report['output_count']}"]
    for slug in report["tags"]:
        lines.append(f"- `{slug}`")
    for dup in report["duplicates"]:
        lines.append(f"- dropped {dup['raw']!r} -> `{dup['slug']}` ({dup['reason']})")
    for issue in report.get("issues", []):
        lines.append(f"- {issue['severity']} `{issue['code']}`: {issue['message']}")
    if not report["duplicates"] and not report.get("issues"):
        lines.append("- no duplicates")
    return "\n".join(lines) + "\n"
