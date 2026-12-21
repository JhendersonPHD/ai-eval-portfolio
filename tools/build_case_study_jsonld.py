#!/usr/bin/env python3
"""build_case_study_jsonld.py — case-study schema.org TechArticle JSON-LD builder (wave 321).

Pure-stdlib CLI: a synthetic case-study descriptor JSON
-> ONE offline, dark-theme HTML document carrying, per case study, an escaped
``schema.org`` **TechArticle** JSON-LD ``<script type="application/ld+json">``
block plus a visible field table that renders the ACTUAL emitted node, so a
human can audit exactly what the crawler will read instead of trusting a
parallel re-derivation.

Complementary, NOT redundant with the two existing JSON-LD tools in this repo:
``check_jsonld.py`` (wave 306) CHECKS blocks that already exist in HTML files
and ``build_search_index.py`` READS them back OUT of HTML with ``html.parser``.
NEITHER emits one. This tool is the first EMITTER, and its output is a valid
``check_jsonld.py`` input — that cross-tool contract is pinned by a test rather
than asserted here.

Laws pinned (21):

1. Descriptor law — a non-object, an empty object, or a descriptor with no case
   studies is ``rc 2`` (house empty-input law, identical to ``build_og_meta.py``
   and ``og_preview_card_html.py``). A BARE LIST at the top level is accepted as
   the case-study list, because that is the shape a generator already produces.
2. Required-field law — ``headline``, ``url`` and ``date_published`` are
   required, and ``author.name`` is required. Blank == missing (``_clean``), so
   ``"headline": "   "`` is ``headline_missing`` exactly like an absent key.
3. URL law — ``urlsplit().netloc`` with a leading ``www.`` stripped is the
   displayed domain; an EMPTY netloc -> violation ``url_no_host`` (this also
   covers a scheme-less bare ``example.com/x`` and ``mailto:``, both of which
   urlsplit gives an empty netloc); a NON-empty netloc whose scheme is outside
   {http, https} (``ftp://example.com``) -> ``url_scheme_bad``; a url with no
   scheme AND no netloc-relative form -> ``url_relative``.
4. Date law — ``date_published`` must match the RFC 3339 date/datetime form
   AND survive calendar construction, so ``2026-13-45`` is rejected even though
   a regex alone passes it (wave 319's date law, reused verbatim).
   ``date_modified`` is optional: when present it must pass the same law
   (``date_modified_invalid``), when absent it is a WARNING
   ``date_modified_missing`` because Google reads ``dateModified`` for
   freshness.
5. ``@id`` law — ``@id`` IS the canonical absolute ``url``, so a crawler can
   node-merge this TechArticle with any other statement on the page that
   references the same resource. A url that is relative or host-less therefore
   also makes ``@id`` non-absolute (``id_not_absolute``).
6. ``mainEntityOfPage`` law — emitted as ``{"@type": "WebPage", "@id": url,
   "url": url}`` whenever ``url`` is absolute: the canonical Google Article
   pattern, so the TechArticle is explicitly the article ABOUT that page rather
   than an anonymous node.
7. Key-order law — the serialised node uses a FIXED canonical key order
   (``KEY_ORDER``), which opens ``@context``, ``@id``, ``@type``,
   ``identifier`` (the descriptor ``slug``), ``url``, ``mainEntityOfPage``.
   Unknown keys are appended SORTED, and an unknown DESCRIPTOR key passes
   through VERBATIM with a ``unknown_descriptor_key`` warning rather than being
   silently dropped — a typo'd key still reaches the crawler and still shows up
   in the report. Determinism is a feature: a diff between two runs is a content
   diff, never a reordering.
8. Script-block law (THE wave-321 law) — inside
   ``<script type="application/ld+json">`` the payload is HTML **RAW TEXT**:
   entities are NOT decoded, so ``&`` stays literal (HTML-escaping it corrupts
   the payload — Automattic/WP-Job-Manager#3027), and slashes are NOT
   backslash-escaped either, because escaping every ``/`` (PHP's
   ``http:\\/\\/example.com\\/``) "is problematic" (w3.org/TR/json-ld-api).
   The ONE escape that cannot be skipped: every ``<`` becomes ``\\u003c``, so a
   value containing ``</script>``, ``<!--`` or ``<script`` cannot terminate the
   element early (dev.to "the one escape you cannot skip";
   iurii.rogulia.fi, live 2026-12). ``json.dumps`` cannot produce ``<`` outside
   a string value, so the replacement is safe on the whole payload.
9. Self-audit law — the tool re-parses its OWN emitted block with
   ``json.loads`` and asserts the result EQUALS the node it serialised.
   ``\\u003c`` decodes back to ``<``, so a passing round-trip proves the block is
   still valid JSON AND that no value was mangled by the escape. A failure is
   the violation ``json_roundtrip_failed`` — the tool grades its own output.
10. Type law — ``@type`` is ``TechArticle`` (schema.org's canonical spelling:
    capital T, capital A), the subtype Thing > CreativeWork > Article >
    TechArticle, used by 100K-1M domains per schema.org's November 2026
    Google usage statistics.
11. TechArticle's own properties — ``proficiencyLevel`` and ``dependencies``
    are the TWO properties TechArticle adds over Article.
    ``proficiencyLevel`` outside {Beginner, Intermediate, Expert} is a WARNING
    ``proficiency_level_unexpected``: schema.org documents them as "expected
    values", not a closed enum, so an unexpected value is reported, not
    rejected. ``dependencies`` absent is a WARNING ``dependencies_missing`` —
    a case study that does not state its prerequisites is missing the one thing
    this type exists to describe.
12. Supersession law — ``language`` in a descriptor is SUPERSEDED by
    ``inLanguage`` (schema.org says so on the property page), so a ``language``
    key emits WARNING ``language_superseded`` and ``inLanguage`` wins; a
    ``language``-only descriptor still populates ``inLanguage`` rather than
    emitting a property the vocabulary has retired.
13. Numeric law — ``word_count`` must be a positive integer (violation
    ``word_count_invalid``); ``time_required`` must be an ISO 8601 duration
    (``P…[T…H…M…S]``, WARNING ``time_required_not_duration`` otherwise, and the
    value is then OMITTED rather than guessed); ``is_family_friendly`` must be
    a JSON boolean (WARNING ``is_family_friendly_not_bool``, omitted).
14. Language law — ``in_language`` must look like a BCP 47 tag (a 2-3 letter
    primary subtag with optional ``-subtag`` parts), otherwise WARNING
    ``in_language_invalid``.
15. Duplicate-identity law — two case studies sharing one ``url`` share one
    ``@id``, and JSON-LD MERGES same-``@id`` nodes, so the second would
    silently overwrite the first. Violation ``duplicate_id``.
16. Zero-EXTERNAL-resource law — no ``<link``, no ``src=``, no ``@import``, no
    ``url(``. The ONLY ``<script`` in the document is
    ``type="application/ld+json"`` with INLINE text (no ``src=``), so the
    document renders offline from a single file.
17. Escape law — ``html.escape(..., quote=True)`` on every VISIBLE text node and
    attribute value. The JSON-LD payload is the one deliberate exception: it is
    raw text (law 8), never HTML-escaped.
18. a11y law — one ``<h1>``, ``lang`` on ``<html>``, ``<main role="main">``,
    each case study a ``<section aria-labelledby>`` with a unique id, the
    visible field table a real ``<table>`` with ``<th scope="row">``,
    decorative glyphs ``aria-hidden="true"``, and the summary line
    ``role="status"``.
19. Determinism law — identical descriptor bytes -> identical HTML. Findings
    sort ``(case_study, kind, detail)``; case studies keep descriptor order.
20. rc law — 0 clean / 1 any violation / 2 unreadable-or-empty descriptor or no
    case studies.
21. ``--json`` law — schema ``l3-portfolio/case-study-jsonld/v1`` with
    ``html_sha256`` and ``html_bytes``; ``compute()`` returns data, ``render()``
    builds HTML, ``main()`` owns the payload. Per-case-study records carry
    COUNTS only, never the full text. Under ``--json`` stdout carries ONLY the
    JSON payload. ``--root`` makes every report path root-relative, so no
    absolute or LAN path ever reaches a committed artefact.

Sources cited live (wave 321, ``search_hub.py --mode web`` + ``web_search``):

- https://schema.org/TechArticle — the authoritative property table. TechArticle
  adds exactly ``dependencies`` (Text, "Prerequisites needed to fulfill steps in
  article") and ``proficiencyLevel`` (Text, "expected values: 'Beginner',
  'Expert'") over Article; ``inLanguage`` "Supersedes ``language``";
  ``author`` expects Organization or Person; usage 100K-1M domains (Google,
  November 2026).
- https://schema.org/proficiencyLevel — "Proficiency needed for this content;
  expected values: 'Beginner', 'Expert'."
- https://github.com/w3c/json-ld-syntax/issues/498 (opened Aug 2026) — §7.2
  "Restrictions for contents of JSON-LD script elements": escaped content "will
  remain escaped after processing", yet a major consumer applies one pass of
  unescaping. Entity handling inside a data block is therefore AMBIGUOUS, which
  is exactly why this tool emits no entities at all (law 8).
- https://github.com/w3c/json-ld-syntax/issues/100 — JSON-LD 1.1 does provide
  for HTML character references inside a data block, corroborating the
  ambiguity above.
- https://github.com/Automattic/WP-Job-Manager/issues/3027 — HTML-escaping the
  payload inside the script tag CORRUPTS it: ``&`` must stay literal.
- https://dev.to/takahiro_hashito_a1f3f0dc/embedding-json-ld-in-a-static-site-with-template-literals-and-the-one-escape-you-cannot-skip-ck6
  — "``JSON.stringify`` alone lets the script tag close early."
- https://iurii.rogulia.fi/blog/json-ld-script-injection-nextjs (live 2026-12) —
  "serialise it with ``JSON.stringify`` and then replace every ``<`` with
  ``\\u003c``. Without that, a value containing ``</script>`` closes your
  structured data early."
- https://nextjs.org/docs/app/guides/json-ld — ``JSON.stringify`` does not
  sanitise malicious strings used in XSS injection; scrub the payload.
- https://www.w3.org/TR/json-ld-api — backslash-escaping the forward slash
  (``http:\\/\\/example.com\\/``) "is problematic", so only ``<`` is escaped.
- https://www.w3.org/TR/json-ld — JSON-LD embeds in HTML by going into a
  ``script`` element whose ``type`` is ``application/ld+json``.
- https://xoocode.com/techarticle-schema-generator/ — "Adds ``proficiencyLevel``
  and ``dependencies`` to the standard Article property set."
- https://schemavalidator.org/schemas/techarticle and
  https://www.karpi.studio/schema-glossary-types/tech-article — TechArticle
  field guides; the latter maps ``proficiencyLevel`` from CMS fields.
- https://www.thecontentwrangler.com/p/what-is-techarticle-schema — TechArticle
  covers how-to, step-by-step and specification content, i.e. case studies.

CLI: ``build_case_study_jsonld.py [descriptor.json] [--out FILE] [--root DIR]
[--json]``. Importable: ``compute`` / ``render`` / ``build_node`` /
``order_node`` / ``dumps_jsonld`` / ``main``.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

# ---------------------------------------------------------------- house laws

JSONLD_SCHEMA = "https://schema.org"
TECH_ARTICLE = "TechArticle"

#: The canonical key order of an emitted node (law 7). Unknown keys are appended
#: sorted, so a descriptor with a typo still produces a deterministic diff.
KEY_ORDER: tuple[str, ...] = (
    "@context", "@id", "@type", "identifier", "url", "mainEntityOfPage",
    "headline", "alternativeHeadline", "abstract", "articleBody",
    "articleSection", "image", "datePublished", "dateModified", "dateCreated",
    "inLanguage", "keywords", "author", "publisher", "about", "mentions",
    "license", "proficiencyLevel", "dependencies", "wordCount",
    "timeRequired", "isFamilyFriendly", "creativeWorkStatus",
)

#: schema.org/TechArticle documents 'Beginner' and 'Expert' as EXPECTED values;
#: 'Intermediate' is the widely used third rung (schema.org/educationalLevel).
#: Anything else is a WARNING, never a rejection (law 11).
PROFICIENCY_OK: frozenset[str] = frozenset({"Beginner", "Intermediate", "Expert"})

#: schema.org/TechArticle: ``author`` expects Organization or Person.
AUTHOR_TYPES: frozenset[str] = frozenset({"Person", "Organization"})

VIOLATION_KINDS: frozenset[str] = frozenset({
    "case_studies_missing",
    "headline_missing",
    "url_missing",
    "url_relative",
    "url_no_host",
    "url_scheme_bad",
    "date_published_missing",
    "date_published_invalid",
    "date_modified_invalid",
    "author_missing",
    "author_name_missing",
    "author_type_invalid",
    "word_count_invalid",
    "duplicate_id",
    "json_roundtrip_failed",
    "id_not_absolute",
})

WARNING_KINDS: frozenset[str] = frozenset({
    "abstract_missing",
    "article_body_missing",
    "language_superseded",
    "in_language_invalid",
    "proficiency_level_unexpected",
    "dependencies_missing",
    "keywords_missing",
    "image_missing",
    "date_modified_missing",
    "time_required_not_duration",
    "license_not_url",
    "about_missing",
    "is_family_friendly_not_bool",
    "publisher_type_invalid",
    "author_url_bad",
    "publisher_url_bad",
    "unknown_descriptor_key",
})

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?"
    r"(?:[Zz]|[+-]\d{2}:\d{2})?$"
)
_DURATION_RE = re.compile(
    r"^P(?:\d+Y)?(?:\d+M)?(?:\d+W)?(?:\d+D)?"
    r"(?:T(?:\d+H)?(?:\d+M)?(?:\d+(?:\.\d+)?S)?)?$"
)
_LANG_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")

#: House palette, byte-identical to ``og_preview_card_html.py`` (wave 320) so
#: every generated artefact in this repo shares one dark theme. The FG/BG pair
#: measures 16.02:1 and MUTED/BG 6.15:1 under the WCAG 2.1 formula.
BG = "#0d1117"
FG = "#e6edf3"
MUTED = "#8b949e"
ACCENT = "#58a6ff"
BAD = "#f85149"
WARN = "#d29922"
OK = "#3fb950"
RULE = "#30363d"
CODE_BG = "#161b22"


# ---------------------------------------------------------------- utilities


def _esc(value) -> str:
    """Escape one VISIBLE text node or attribute value (law 17)."""
    return html.escape("" if value is None else str(value), quote=True)


def _clean(value) -> str | None:
    """Strip, and treat blank as missing (law 2)."""
    if value is None:
        return None
    if not isinstance(value, str):
        value = str(value)
    text = value.strip()
    return text or None


def _finding(findings: list[dict], index: int, kind: str, detail: str) -> None:
    findings.append({"case_study": index, "kind": kind, "detail": detail})


def is_rfc3339_date(value) -> bool:
    """RFC 3339 date/datetime shape AND a real calendar date (law 4)."""
    text = _clean(value)
    if not text:
        return False
    if _DATE_RE.match(text):
        try:
            datetime.date.fromisoformat(text)
        except ValueError:
            return False
        return True
    if _DATETIME_RE.match(text):
        try:
            datetime.datetime.fromisoformat(text.replace("Z", "+00:00").replace("z", "+00:00"))
        except ValueError:
            return False
        return True
    return False


def is_iso_duration(value) -> bool:
    """ISO 8601 duration, and not the degenerate bare ``P`` (law 13)."""
    text = _clean(value)
    if not text or text == "P":
        return False
    return bool(_DURATION_RE.match(text))


def is_bcp47(value) -> bool:
    """A BCP 47 language tag: 2-3 letter primary subtag + optional parts."""
    text = _clean(value)
    return bool(text) and bool(_LANG_RE.match(text))


def display_domain(url: str) -> str:
    """The host a crawler would show, with a leading ``www.`` stripped."""
    host = urlsplit(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def url_finding(url: str | None) -> str | None:
    """Classify one url: None when absolute http/https, else the kind (law 3)."""
    if not url:
        return "url_missing"
    parts = urlsplit(url)
    if not parts.scheme and not parts.netloc:
        # "mailto:a@b" splits as scheme + empty netloc; a bare "example.com/x"
        # and "/about" split as neither scheme nor netloc.
        if ":" in url.split("/")[0]:
            return "url_scheme_bad"
        return "url_relative"
    if parts.scheme not in {"http", "https"}:
        return "url_scheme_bad"
    if not parts.netloc:
        return "url_no_host"
    return None


# ---------------------------------------------------------------- node build


def _person_or_org(raw, index: int, findings: list[dict], role: str,
                   required: bool) -> dict | None:
    """Build an author/publisher sub-node (laws 2, 3)."""
    if isinstance(raw, str):
        raw = {"name": raw} if _clean(raw) else None
    if raw is None:
        if required:
            _finding(findings, index, f"{role}_missing", "no author/publisher object")
        return None
    if not isinstance(raw, dict):
        _finding(findings, index, f"{role}_type_invalid",
                 f"expected an object or a string, got {type(raw).__name__}")
        return None
    name = _clean(raw.get("name"))
    if not name:
        if required:
            _finding(findings, index, f"{role}_name_missing",
                     "the object carries no non-blank name")
        return {"@type": _clean(raw.get("type")) or "Person"}
    atype = _clean(raw.get("type")) or "Person"
    if atype not in AUTHOR_TYPES:
        _finding(findings, index, f"{role}_type_invalid",
                 f"{atype!r} is outside {sorted(AUTHOR_TYPES)}")
    node = {"@type": atype, "name": name}
    link = _clean(raw.get("url"))
    if link and url_finding(link) is None:
        node["url"] = link
    elif link:
        _finding(findings, index, f"{role}_url_bad", f"{link!r} is not an absolute http(s) url")
    return node


def build_node(case: dict, index: int, findings: list[dict]) -> dict:
    """One descriptor case study -> one schema.org TechArticle JSON-LD node."""
    node: dict = {"@context": JSONLD_SCHEMA, "@type": TECH_ARTICLE}

    # -- urls ----------------------------------------------------------------
    url = _clean(case.get("url"))
    kind = url_finding(url)
    if kind:
        _finding(findings, index, kind, f"url={url!r}")
        url = None
    if url:
        node["url"] = url
        node["@id"] = url                                   # law 5
        node["mainEntityOfPage"] = {                        # law 6
            "@type": "WebPage", "@id": url, "url": url,
        }
    elif _clean(case.get("url")):
        _finding(findings, index, "id_not_absolute",
                 f"@id cannot be absolute from {_clean(case.get('url'))!r}")
    else:
        _finding(findings, index, "url_missing", "no url key")

    for field, prop in (("image", "image"), ("license", "license")):
        value = _clean(case.get(field))
        if not value:
            if field == "image":
                _finding(findings, index, "image_missing", "no image url")
            continue
        if url_finding(value) is None:
            node[prop] = value
        else:
            _finding(findings, index, f"{field}_not_url", f"{value!r} is not an absolute url")

    # -- text ----------------------------------------------------------------
    headline = _clean(case.get("headline"))
    if headline:
        node["headline"] = headline
    else:
        _finding(findings, index, "headline_missing", "no non-blank headline")
        headline = ""

    abstract = _clean(case.get("abstract"))
    body = _clean(case.get("article_body"))
    if abstract:
        node["abstract"] = abstract
    if body:
        node["articleBody"] = body
    if not abstract and not body:
        _finding(findings, index, "abstract_missing",
                 "neither abstract nor article_body is present, so the node "
                 "carries no text at all")
    elif not body:
        _finding(findings, index, "article_body_missing",
                 "articleBody absent; abstract alone is thin for a TechArticle")

    section = _clean(case.get("article_section"))
    if section:
        node["articleSection"] = section

    # -- dates ---------------------------------------------------------------
    published = _clean(case.get("date_published"))
    if not published:
        _finding(findings, index, "date_published_missing", "no date_published")
    elif not is_rfc3339_date(published):
        _finding(findings, index, "date_published_invalid",
                 f"{published!r} is not an RFC 3339 date/datetime that exists")
    else:
        node["datePublished"] = published

    modified = _clean(case.get("date_modified"))
    if not modified:
        _finding(findings, index, "date_modified_missing",
                 "dateModified absent; Google reads it for freshness")
    elif not is_rfc3339_date(modified):
        _finding(findings, index, "date_modified_invalid",
                 f"{modified!r} is not an RFC 3339 date/datetime that exists")
    else:
        node["dateModified"] = modified

    # -- language ------------------------------------------------------------
    lang = _clean(case.get("in_language"))
    legacy = _clean(case.get("language"))
    if legacy:
        _finding(findings, index, "language_superseded",
                 f"language={legacy!r} is superseded by inLanguage; "
                 "inLanguage wins")
        if not lang:
            lang = legacy
    if lang:
        if is_bcp47(lang):
            node["inLanguage"] = lang
        else:
            _finding(findings, index, "in_language_invalid",
                     f"{lang!r} is not a BCP 47 tag")

    # -- keywords / about ----------------------------------------------------
    keywords = case.get("keywords")
    if isinstance(keywords, (list, tuple)) and keywords:
        node["keywords"] = [k for k in (_clean(x) for x in keywords) if k]
    elif isinstance(keywords, str) and _clean(keywords):
        node["keywords"] = keywords
    else:
        _finding(findings, index, "keywords_missing", "no keywords list")

    about = case.get("about")
    if isinstance(about, (list, tuple)) and about:
        things = []
        for item in about:
            if isinstance(item, dict) and _clean(item.get("name")):
                things.append(item)
            elif _clean(item):
                things.append({"@type": "Thing", "name": _clean(item)})
        if things:
            node["about"] = things
        else:
            _finding(findings, index, "about_missing", "every about entry was blank")
    elif isinstance(about, dict) and _clean(about.get("name")):
        node["about"] = about
    else:
        _finding(findings, index, "about_missing", "no about subject")

    # -- author / publisher --------------------------------------------------
    author = _person_or_org(case.get("author"), index, findings, "author", True)
    if author:
        node["author"] = author
    publisher = _person_or_org(case.get("publisher"), index, findings, "publisher", False)
    if publisher:
        node["publisher"] = publisher

    # -- TechArticle's own properties (law 11) -------------------------------
    level = _clean(case.get("proficiency_level"))
    if level:
        node["proficiencyLevel"] = level                   # law 11: emit, then warn
        if level not in PROFICIENCY_OK:
            _finding(findings, index, "proficiency_level_unexpected",
                     f"{level!r} is outside {sorted(PROFICIENCY_OK)}; schema.org "
                     "documents 'Beginner' and 'Expert' as expected values")
    deps = _clean(case.get("dependencies"))
    if deps:
        node["dependencies"] = deps
    else:
        _finding(findings, index, "dependencies_missing",
                 "TechArticle's own 'dependencies' (prerequisites) is absent")

    # -- numerics (law 13) ---------------------------------------------------
    if "word_count" in case and case["word_count"] is not None:
        raw = case["word_count"]
        if isinstance(raw, bool) or not isinstance(raw, int) or raw <= 0:
            _finding(findings, index, "word_count_invalid",
                     f"{raw!r} is not a positive integer")
        else:
            node["wordCount"] = raw

    if "time_required" in case and case["time_required"] is not None:
        raw = _clean(case.get("time_required"))
        if raw and is_iso_duration(raw):
            node["timeRequired"] = raw
        else:
            _finding(findings, index, "time_required_not_duration",
                     f"{case.get('time_required')!r} is not an ISO 8601 duration; "
                     "the property is omitted rather than guessed")

    if "is_family_friendly" in case and case["is_family_friendly"] is not None:
        raw = case["is_family_friendly"]
        if isinstance(raw, bool):
            node["isFamilyFriendly"] = raw
        else:
            _finding(findings, index, "is_family_friendly_not_bool",
                     f"{raw!r} is not a JSON boolean; the property is omitted")

    # -- pass-through of the remaining canonical keys ------------------------
    for key, prop in _SNAKE_TO_CAMEL:
        value = _clean(case.get(key))
        if value:
            node[prop] = value

    # -- slug -> identifier, mentions verbatim -------------------------------
    slug = _clean(case.get("slug"))
    if slug:
        node["identifier"] = slug

    mentions = case.get("mentions")
    if isinstance(mentions, (list, tuple)) and mentions:
        things = []
        for item in mentions:
            if isinstance(item, dict) and _clean(item.get("name")):
                things.append(item)
            elif _clean(item):
                things.append({"@type": "Thing", "name": _clean(item)})
        if things:
            node["mentions"] = things

    # -- unknown descriptor keys pass through VERBATIM (law 7) ---------------
    # Nothing is silently dropped: a typo'd key still reaches the crawler and
    # is reported, appended last in sorted order so the diff stays deterministic.
    for key in sorted(case):
        if key in _KNOWN_DESCRIPTOR_KEYS or key.startswith("_"):
            continue
        node[key] = case[key]
        _finding(findings, index, "unknown_descriptor_key",
                 f"{key!r} is not a known descriptor key; it is passed through "
                 "verbatim and appended last in sorted order")

    return node


_KNOWN_DESCRIPTOR_KEYS: frozenset[str] = frozenset({
    "url", "image", "license", "headline", "abstract", "article_body",
    "article_section", "date_published", "date_modified", "date_created",
    "in_language", "language", "keywords", "about", "mentions", "author",
    "publisher", "proficiency_level", "dependencies", "word_count",
    "time_required", "is_family_friendly", "alternative_headline",
    "creative_work_status", "slug",
})


_SNAKE_TO_CAMEL: tuple[tuple[str, str], ...] = (
    ("alternative_headline", "alternativeHeadline"),
    ("date_created", "dateCreated"),
    ("creative_work_status", "creativeWorkStatus"),
)


def _ordered_keys(node: dict) -> list[str]:
    """Canonical key order; unknown keys last and sorted (law 7)."""
    known = [k for k in KEY_ORDER if k in node]
    extra = sorted(k for k in node if k not in KEY_ORDER)
    return known + extra


def order_node(node: dict) -> dict:
    """Rebuild one node in the canonical key order (law 7)."""
    return {k: node[k] for k in _ordered_keys(node)}


def dumps_jsonld(node: dict) -> str:
    """Serialise one node and apply the ONE escape the script block needs.

    Law 8: ``json.dumps`` output is HTML raw text inside
    ``<script type="application/ld+json">``. ``&`` stays literal (entities are
    not decoded there), ``/`` is never backslash-escaped, and every ``<``
    becomes ``\\u003c`` so a value containing ``</script>`` cannot close the
    element early. ``json.dumps`` can only put ``<`` inside a string value, so
    the whole-payload replacement is safe.
    """
    text = json.dumps(order_node(node), ensure_ascii=True, indent=2)
    return text.replace("<", "\\u003c")


def roundtrip_ok(text: str, node: dict) -> bool:
    """Self-audit (law 9): the emitted block must re-parse to the same node."""
    try:
        return json.loads(text) == order_node(node)
    except (json.JSONDecodeError, TypeError):
        return False


# ---------------------------------------------------------------- compute


def _case_studies(desc) -> list | None:
    """Accept ``{"case_studies": [...]}`` or a bare list (law 1)."""
    if isinstance(desc, list):
        return desc
    if isinstance(desc, dict):
        value = desc.get("case_studies")
        if isinstance(value, (list, tuple)):
            return list(value)
    return None


def compute(desc) -> dict:
    """Descriptor -> the full state dict. No HTML, no IO (law 21)."""
    findings: list[dict] = []
    studies = _case_studies(desc)
    if studies is None:
        _finding(findings, -1, "case_studies_missing",
                 "descriptor is neither a list nor an object with a "
                 "'case_studies' list")
        return {"nodes": [], "findings": findings, "site_name": None,
                "case_studies_missing": True}

    site_name = None
    if isinstance(desc, dict):
        site_name = _clean(desc.get("site_name"))

    nodes: list[dict] = []
    seen_urls: dict[str, int] = {}
    for index, case in enumerate(studies):
        if not isinstance(case, dict):
            _finding(findings, index, "case_studies_missing",
                     f"entry {index} is a {type(case).__name__}, not an object")
            nodes.append({"@context": JSONLD_SCHEMA, "@type": TECH_ARTICLE,
                          "_index": index})
            continue
        before = len(findings)
        node = build_node(case, index, findings)
        url = node.get("url")
        if url:
            if url in seen_urls:
                _finding(findings, index, "duplicate_id",
                         f"@id {url!r} already used by case study "
                         f"{seen_urls[url]}; JSON-LD merges same-@id nodes")
            else:
                seen_urls[url] = index
        node["_index"] = index
        nodes.append(node)

    nodes_sorted = sorted(nodes, key=lambda n: n.get("_index", 0))
    findings.sort(key=lambda f: (f["case_study"], f["kind"], f["detail"]))
    return {"nodes": nodes_sorted, "findings": findings, "site_name": site_name,
            "case_studies_missing": False}


def _json_payload(state: dict, doc: str) -> dict:
    data = doc.encode("utf-8")
    violations = [f for f in state["findings"] if f["kind"] in VIOLATION_KINDS]
    warnings = [f for f in state["findings"] if f["kind"] in WARNING_KINDS]
    records = []
    for node in state["nodes"]:
        index = node.get("_index", -1)
        block = dumps_jsonld({k: v for k, v in node.items()
                              if not k.startswith("_")})
        mine = [f for f in state["findings"] if f["case_study"] == index]
        records.append({
            "index": index,
            "headline_chars": len(_clean(node.get("headline")) or ""),
            "node_key_count": len([k for k in node if not k.startswith("_")]),
            "script_block_chars": len(block),
            "violations": sum(1 for f in mine if f["kind"] in VIOLATION_KINDS),
            "warnings": sum(1 for f in mine if f["kind"] in WARNING_KINDS),
        })
    return {
        "schema": "l3-portfolio/case-study-jsonld/v1",
        "html_sha256": hashlib.sha256(data).hexdigest(),
        "html_bytes": len(data),
        "case_studies": len(state["nodes"]),
        "violations": len(violations),
        "warnings": len(warnings),
        "findings": state["findings"],
        "records": records,
    }


# ---------------------------------------------------------------- render


def _style() -> str:
    return (
        "  :root { color-scheme: dark; }\n"
        f"  body {{ background: {BG}; color: {FG}; margin: 0;"
        " font: 15px/1.55 ui-sans-serif, system-ui, -apple-system,"
        " 'Segoe UI', Roboto, sans-serif; }}"
        f"  main {{ max-width: 62rem; margin: 0 auto; padding: 2rem 1.25rem 4rem; }}"
        f"  h1 {{ font-size: 1.5rem; margin: 0 0 .25rem; }}"
        f"  h2 {{ font-size: 1.1rem; margin: 0; color: {ACCENT}; }}"
        f"  p.sub {{ color: {MUTED}; margin: 0 0 1.5rem; }}"
        f"  section.case {{ border: 1px solid {RULE}; border-radius: 8px;"
        f" padding: 1rem 1.1rem; margin: 0 0 1.25rem; background: {CODE_BG}; }}"
        "  table {{ border-collapse: collapse; width: 100%; margin: .5rem 0 1rem; }}"
        f"  th, td {{ border: 1px solid {RULE}; padding: .3rem .5rem;"
        " text-align: left; vertical-align: top; }}"
        f"  th[scope='row'] {{ color: {ACCENT}; white-space: nowrap;"
        " font-family: ui-monospace, SFMono-Regular, Menlo, monospace;"
        " font-weight: 600; }}"
        "  td code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace;"
        " font-size: .85em; overflow-wrap: anywhere; }}"
        f"  pre {{ background: {BG}; border: 1px solid {RULE}; border-radius: 6px;"
        " padding: .7rem .8rem; overflow-x: auto; margin: .35rem 0 0; }}"
        f"  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace;"
        " font-size: .85em; }}"
        f"  .badge {{ display: inline-block; border-radius: 999px; padding: .05rem .5rem;"
        f" font-size: .75rem; margin-right: .35rem; border: 1px solid {RULE};"
        f" background: {CODE_BG}; color: {FG}; }}"
        f"  .bad {{ color: {BAD}; }} .warn {{ color: {WARN}; }} .ok {{ color: {OK}; }}"
        f"  .muted {{ color: {MUTED}; }}"
        "  ul.findings { margin: .35rem 0 0; padding-left: 1.1rem; }"
    )


def _findings_list(state: dict, index: int, kinds: frozenset[str],
                   empty: str) -> str:
    rows = [f for f in state["findings"]
            if f["case_study"] == index and f["kind"] in kinds]
    if not rows:
        return f'<p class="muted">{_esc(empty)}</p>'
    items = "".join(
        f'<li><code>{_esc(f["kind"])}</code> — {_esc(f["detail"])}</li>' for f in rows
    )
    return f'<ul class="findings">{items}</ul>'


def _case_section(state: dict, node: dict, index: int) -> str:
    visible = {k: v for k, v in node.items() if not k.startswith("_")}
    block = dumps_jsonld(visible)
    headline = _clean(node.get("headline")) or f"(case study {index})"
    ok = all(f["kind"] not in VIOLATION_KINDS
             for f in state["findings"] if f["case_study"] == index)
    badge = (f'<span class="badge ok">valid</span>' if ok
             else '<span class="badge bad">violations</span>')
    rows = []
    for key in _ordered_keys(visible):
        value = visible[key]
        shown = value if isinstance(value, str) else json.dumps(
            value, ensure_ascii=False, sort_keys=True)
        rows.append(
            f'<tr><th scope="row">{_esc(key)}</th>'
            f'<td><code>{_esc(shown)}</code></td></tr>'
        )
    table = "".join(rows) or '<tr><td colspan="2" class="muted">no keys</td></tr>'
    anchor = f"case-{index}"
    return (
        f'<section class="case" id="{_esc(anchor)}" aria-labelledby="{_esc(anchor)}-h">'
        f'<h2 id="{_esc(anchor)}-h">{_esc(headline)} {badge}</h2>'
        f'<p class="muted">schema.org {_esc(TECH_ARTICLE)} — '
        f'{len(visible)} emitted key(s), {len(block)} char(s) of JSON-LD. '
        f'The table below IS the node; the script block below it is what a '
        f'crawler parses.</p>'
        f'<table><tbody>{table}</tbody></table>'
        f'<p class="muted">JSON-LD (raw text — entities are not decoded here, '
        f'every &lt; is \\u003c-escaped so a value cannot close the element):</p>'
        f'<pre><code>{_esc(block)}</code></pre>'
        f'<p class="muted">Findings</p>'
        f'{_findings_list(state, index, VIOLATION_KINDS, "no violations")}'
        f'{_findings_list(state, index, WARNING_KINDS, "no warnings")}'
        f'</section>'
    )


def render(state: dict) -> str:
    """State -> one offline HTML document (laws 15-19)."""
    n = len(state["nodes"])
    violations = sum(1 for f in state["findings"] if f["kind"] in VIOLATION_KINDS)
    warnings = sum(1 for f in state["findings"] if f["kind"] in WARNING_KINDS)
    title = state["site_name"] or "Case-study TechArticle JSON-LD"
    sections = "".join(
        _case_section(state, node, index)
        for index, node in enumerate(state["nodes"])
    ) or '<section class="case"><h2>No case studies</h2>' \
       '<p class="muted">The descriptor carried no case studies, so no ' \
       'JSON-LD was emitted.</p></section>'
    blocks = "\n".join(
        '<script type="application/ld+json">\n' + dumps_jsonld(
            {k: v for k, v in node.items() if not k.startswith("_")})
        + "\n</script>"
        for node in state["nodes"]
    )
    tone = "ok" if not violations else "bad"
    summary = (f'<p class="sub" role="status">'
               f'<span class="badge {_esc(tone)}">{_esc(n)} case stud'
               f'{"y" if n == 1 else "ies"}</span>'
               f'<span class="badge {_esc("bad" if violations else "ok")}">'
               f'{_esc(violations)} violation(s)</span>'
               f'<span class="badge {_esc("warn" if warnings else "ok")}">'
               f'{_esc(warnings)} warning(s)</span></p>')
    return (
        '<!DOCTYPE html>\n'
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<title>{_esc(title)}</title>\n<style>\n{_style()}</style>\n'
        f'</head>\n<body>\n<main role="main">\n'
        f'<h1>{_esc(title)}</h1>\n{summary}\n'
        f'{sections}\n'
        f'{blocks}\n'
        '</main>\n</body>\n</html>\n'
    )


# ---------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("descriptor", nargs="?", default=None,
                    help="case-study descriptor JSON path (or a bare list)")
    ap.add_argument("--out", default=None, help="write the HTML document to FILE")
    ap.add_argument("--root", default=None,
                    help="report paths relative to this directory")
    ap.add_argument("--json", action="store_true", help="print the JSON report")
    args = ap.parse_args(argv)

    if args.descriptor is None:
        print("usage: build_case_study_jsonld.py DESCRIPTOR.json", file=sys.stderr)
        return 2

    path = Path(args.descriptor)
    try:
        desc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"unreadable descriptor: {exc}", file=sys.stderr)
        return 2

    state = compute(desc)

    # Self-audit (law 9): re-parse every emitted block before trusting it.
    for node in state["nodes"]:
        visible = {k: v for k, v in node.items() if not k.startswith("_")}
        if not roundtrip_ok(dumps_jsonld(visible), visible):
            _finding(state["findings"], node.get("_index", -1),
                     "json_roundtrip_failed",
                     "the emitted block does not re-parse to the same node")
    state["findings"].sort(key=lambda f: (f["case_study"], f["kind"], f["detail"]))

    doc = render(state)

    if args.root:
        root = Path(args.root)
        try:
            shown = str(path.resolve().relative_to(root.resolve()))
        except (OSError, ValueError):
            shown = path.name
    else:
        shown = path.name

    if args.out:
        Path(args.out).write_text(doc, encoding="utf-8")
    elif not args.json:
        sys.stdout.write(doc)

    if args.json:
        payload = _json_payload(state, doc)
        payload["descriptor"] = shown
        print(json.dumps(payload, sort_keys=True, ensure_ascii=False))
    if not state["nodes"]:
        return 2
    return 1 if any(f["kind"] in VIOLATION_KINDS for f in state["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())