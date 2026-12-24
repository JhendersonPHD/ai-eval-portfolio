#!/usr/bin/env python3
"""Wave 258 (2026-12-24) — Open Graph / Twitter Card completeness-parity linter.

Read-only stdlib CLI. For every HTML page under ``--site`` it extracts the
share-declaration surfaces (``og:*`` quad ``title/description/image/url``,
``og:type``, ``twitter:card`` + the ``twitter:*`` support surfaces) and answers
the one question no sibling asks: **does each DECLARED type or card carry the
attributes that type/card REQUIRES in order to render at all?**

  * ``og:title``/``og:description``/``og:image`` presence + the og-vs-title
    parity of VALUES are already owned elsewhere. The scope split, stated
    because the overlap is real:
      - ``check_open_graph_meta.py`` (W293): presence/non-empty of og:title,
        og:description, twitter:card, canonical. Never looks at og:url,
        og:image, og:type, or any value.
      - ``check_og_twitter_meta.py`` (W343): og title/description/image
        completeness + twitter:card VALUE validity + image fallback +
        canonical. Never reads og:url or og:type.
      - ``check_social_card_parity.py`` (W170): og:* vs twitter:* AGREEMENT of
        shared values (T1-T8, incl. large-card-without-image).
      - ``check_og_canonical_parity.py`` (W327): og VALUE parity against
        ``<title>``/description/canonical/sitemap/og:image-file.
      - ``tools/check_og_card_lengths.py``: character budgets.
      - ``scripts/check_video_meta_parity.py`` (W141): og:video* groups against
        the video MANIFEST (dimensions, secure_url, poster) — never og:type.
      - ``check_og_image_dims.py`` (W237): ``og:image`` byte size, real pixel
        dims, and duplicate ``og:image`` only.
  * UNOWNED until now: ``og:url`` presence at all — the OpenGraph protocol
    lists title/type/image/**url** among the core required properties
    (ogp.io #property-types), yet W293 checks canonical, not og:url, and
    W327 P3 compares them only when BOTH exist; whether ``og:type`` is a
    real OpenGraph DCTypes value and whether an ``og:video`` group is paired
    with a ``video.*`` type; whether a ``player``/``app`` card carries its
    mandatory support surfaces; whether a declared surface is duplicated with
    CONFLICTING values (only duplicate ``og:image`` was owned).

Laws (findings move rc to 1)
---------------------------
F1 ``og_url_missing``          no ``og:url`` (or whitespace-only). Without it a
                               share has no canonical URL of its own and the
                               platform falls back to the scraped URL, so a
                               redirect or ``?utm_`` variant forks the object.
                               W327 P3 cannot catch this: its rule fires only
                               when og:url exists.
F2 ``og_url_not_absolute``     ``og:url`` without an ``https://`` scheme (a
                               relative og:url is not a valid OpenGraph URL;
                               FB resolves it against nothing).
F3 ``video_object_type_mismatch``
                               page declares an ``og:video`` group but
                               ``og:type`` is not ``video.*``. Per ogp.io the
                               type selects which namespace of structured
                               properties defines the object: under
                               ``article``/``website`` the page registers an
                               article/URL object, not a video rich object,
                               so inline-player behaviour keyed to video
                               objects is not created. (Feed previews are
                               lenient — some publishers see a play overlay
                               on article objects — so the practical cost is
                               the lost rich object, not a dead card. The
                               mismatch is still a declaration the author
                               should choose deliberately.)
                               (W141 L1 validates the group's own fields and
                               never reads ``og:type``.)
F4 ``player_card_incomplete``  ``twitter:card=player`` missing ``twitter:player``
                               or ``twitter:player:width``/``:height`` — the X
                               Cards player spec lists those three as required
                               (developer.x.com/cards/types/player); without
                               them X renders no card at all.
F5 ``app_card_incomplete``     ``twitter:card=app`` with no
                               ``twitter:app:id:iphone``/``:ipad``/``:googleplay``
                               (at least one is required).
F6 ``duplicate_surface_conflict``
                               a surface declared more than once with
                               DIFFERENT values. Platforms disagree on which
                               wins (first vs last), so the preview is
                               implementation-defined. Identical duplicates are
                               advisory A5, not a finding.

Advisories (rc 0 unless ``--strict-advisories``)
------------------------------------------------
A1 ``large_card_without_alt``  ``twitter:card=summary_large_image`` and no alt
                               text on any image surface — X surfaces alt to
                               screen-reader users and penalises silent images.
A2 ``og_type_missing``         page carries og:title but no ``og:type``.
A3 ``og_type_invalid``         ``og:type`` outside the OpenGraph DCTypes
                               registry (and outside the video/music/article
                               namespaces).
A4 ``handle_malformed``        ``twitter:site``/``twitter:creator`` not shaped
                               ``@handle`` with 1-15 characters after the ``@``.
A5 ``duplicate_identical``     surface declared twice with the SAME value
                               (harmless noise, worth deleting).

Determinism: no clock, no network, no writes unless ``--md``/``--out-json`` are
given; findings sorted by ``(page, law, kind, line)``; values are
``html.unescape``d + whitespace-collapsed (the W327/W293 comparison law) so
``&amp;`` == ``&``.

Exit codes: 0 clean · 1 findings (or promoted advisories) · 2 usage/IO/fail-closed
(site root missing, no pages to judge).
Payload schema: l3-portfolio/og-card-parity/v1.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/og-card-parity/v1"

_TYPES = {
    "website", "article", "book", "profile", "video", "audio", "image",
    "music", "product", "place", "restaurant", "cause", "sports",
    "activity", "event", "todo", "question", "answer", "scenario",
}
_EXT_TYPES = {
    "video.movie", "video.episode", "video.tv_show", "video.other",
    "music.song", "music.album", "music.playlist", "music.radio_station",
    "article", "book.book", "profile", "product", "place", "restaurant",
    "website", "image", "audio",
}
_APP_IDS = ("twitter:app:id:iphone", "twitter:app:id:ipad",
            "twitter:app:id:googleplay")
_ALT_SURFACES = ("og:image:alt", "twitter:image:alt")
_ARTICLE_DATED = ("article:published_time", "article:modified_time")

# One <meta ...> tag, any indentation, attribute order agnostic.
_META_RE = re.compile(r"<meta\b[^>]*>", re.I)
_PROP_RE = re.compile(r"""\b(?:property|name)\s*=\s*["']([^"']+)["']""", re.I)
_CONTENT_RE = re.compile(r"""\bcontent\s*=\s*["']([^"']*)["']""", re.I)


def norm(value: str) -> str:
    """W327/W293 comparison law: entity-decode + collapse whitespace."""
    return " ".join(html.unescape(value).split())


def surfaces(head: str) -> Dict[str, List[Tuple[int, str]]]:
    """property-or-name -> [(line, normalized content)] for every meta tag in
    the head slice, first occurrence first. A tag with no ``content``
    attribute records an empty string so missing-vs-empty stays visible.
    Keys are case-folded; callers filter to the namespaces they own."""
    out: Dict[str, List[Tuple[int, str]]] = {}
    for m in _META_RE.finditer(head):
        pm = _PROP_RE.search(m.group(0))
        if not pm:
            continue
        key = pm.group(1).strip().lower()
        cm = _CONTENT_RE.search(m.group(0))
        line = head.count("\n", 0, m.start()) + 1
        out.setdefault(key, []).append(
            (line, norm(cm.group(1)) if cm else ""))
    return out


def head_of(text: str) -> str:
    """Everything before the first </head> (case-folded); full text when the
    page has no </head>, so a truncated draft still gets judged."""
    low = text.lower()
    cut = low.find("</head>")
    return text if cut < 0 else text[:cut]


def first(surfs: Dict[str, List[Tuple[int, str]]], key: str
          ) -> Optional[Tuple[int, str]]:
    hits = surfs.get(key)
    return hits[0] if hits else None


def check_page(rel: str, text: str) -> List[Dict[str, Any]]:
    """One page -> issue rows (hidden pages filtered by the caller)."""
    s = surfaces(head_of(text))
    rows: List[Dict[str, Any]] = []

    def add(law: str, kind: str, detail: str, line: int = 0,
            value: Optional[str] = None, required: Optional[str] = None,
            severity: str = "finding") -> None:
        rows.append({"page": rel, "law": law, "kind": kind, "detail": detail,
                     "line": line, "value": value, "required": required,
                     "severity": severity})

    share = [k for k in s if k.startswith(("og:", "twitter:"))]
    if not share:
        return rows  # a page with no share metadata at all is W293/W343's job

    title = first(s, "og:title")
    # F1/F2 og:url
    url = first(s, "og:url")
    if url is None:
        add("F1", "og_url_missing",
            "no og:url surface; the object inherits the scraped URL",
            severity="finding")
    elif not url[1]:
        add("F1", "og_url_empty", "og:url present but empty/whitespace",
            line=url[0], severity="finding")
    elif not url[1].lower().startswith("https://"):
        add("F2", "og_url_not_absolute",
            "og:url is not an absolute https URL", line=url[0], value=url[1],
            severity="finding")

    # og:type axis
    typ = first(s, "og:type")
    type_val = typ[1] if typ else ""
    if type_val:
        root_type = type_val.split(".")[0].lower()
        if type_val.lower() not in _EXT_TYPES and root_type not in _TYPES:
            add("A3", "og_type_invalid",
                f"og:type '{type_val}' is outside the DCTypes/extended "
                "registries", line=typ[0], value=type_val, severity="advisory")
    elif title:
        add("A2", "og_type_missing",
            "page declares og:title but no og:type", line=title[0],
            severity="advisory")

    # F3 video group needs a video.* object type (namespace selection)
    video_group = [k for k in s if k.startswith("og:video")]
    if video_group and not type_val.lower().startswith("video"):
        anchor = typ or first(s, "og:video") or (0, "")
        add("F3", "video_object_type_mismatch",
            f"og:video group declared ({len(video_group)} surfaces) while "
            f"og:type is '{type_val or 'unset'}': the page registers a "
            "non-video object, so the video namespace does not define a "
            "rich video object",
            line=anchor[0], value=type_val, required="og:type=video.*",
            severity="finding")

    # F4/F5 card-type requirements
    card = first(s, "twitter:card")
    card_val = card[1].lower() if card else ""
    if card_val == "player":
        need = [k for k in ("twitter:player", "twitter:player:width",
                            "twitter:player:height") if not first(s, k)]
        if need:
            add("F4", "player_card_incomplete",
                "twitter:card=player without " + ", ".join(need)
                + " renders no card", line=card[0], required=",".join(need),
                severity="finding")
    elif card_val == "app":
        if not any(first(s, k) for k in _APP_IDS):
            add("F5", "app_card_incomplete",
                "twitter:card=app declares no app store id", line=card[0],
                required="one of " + ", ".join(_APP_IDS), severity="finding")

    # A1 large card without alt
    has_image = bool(first(s, "og:image") or first(s, "twitter:image"))
    if card_val == "summary_large_image" and has_image and \
            not any(first(s, k) for k in _ALT_SURFACES):
        add("A1", "large_card_without_alt",
            "summary_large_image card carries no alt text on any image "
            "surface", line=card[0], severity="advisory")

    # A4 handle shape
    for hk in ("twitter:site", "twitter:creator"):
        h = first(s, hk)
        if h and h[1]:
            v = h[1]
            ok = v.startswith("@") and 2 <= len(v) <= 16 and \
                re.fullmatch(r"@[A-Za-z0-9_]+", v)
            if not ok:
                add("A4", "handle_malformed",
                    f"{hk} '{v}' is not @handle (1-15 chars, word "
                    "characters only)", line=h[0], value=v,
                    severity="advisory")

    # A3-style article dates (kept advisory)
    if type_val.lower() == "article" and not any(
            first(s, k) for k in _ARTICLE_DATED):
        add("A2", "article_without_dates",
            "og:type=article with no article:published_time/modified_time",
            line=(typ or (0, ''))[0], severity="advisory")

    # F6/A5 duplicates
    for key, hits in sorted(s.items()):
        if not key.startswith(("og:", "twitter:")) or len(hits) <= 1:
            continue
        vals = {v for _l, v in hits}
        if len(vals) > 1:
            add("F6", "duplicate_surface_conflict",
                f"{key} declared {len(hits)}x with {len(vals)} distinct values",
                line=hits[1][0], value=" | ".join(sorted(vals))[:120],
                severity="finding")
        else:
            add("A5", "duplicate_identical",
                f"{key} declared {len(hits)}x with the same value",
                line=hits[1][0], severity="advisory")
    return rows


def is_hidden(rel: str) -> bool:
    """W293 pages() law: any path part starting with '.' or equal to
    ``node_modules`` is a vendored/draft tree and is never judged."""
    return any(part.startswith(".") or part == "node_modules"
               for part in rel.split("/"))


def audit(site: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[str]]:
    pages = sorted(p for p in site.rglob("*.html"))
    errors: List[str] = []
    issues: List[Dict[str, Any]] = []
    grid: Dict[str, int] = {}
    card_census: Dict[str, int] = {}
    type_census: Dict[str, int] = {}
    judged = 0
    for p in pages:
        rel = p.relative_to(site).as_posix()
        if is_hidden(rel) or not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            errors.append(f"{rel}: {exc.strerror or exc}")
            continue
        judged += 1
        s = surfaces(head_of(text))
        for k in ("og:title", "og:description", "og:image", "og:url", "og:type",
                  "twitter:card", "twitter:image", "twitter:title",
                  "twitter:description"):
            if first(s, k):
                grid[k] = grid.get(k, 0) + 1
        c = first(s, "twitter:card")
        if c:
            card_census[c[1] or "(empty)"] = card_census.get(
                c[1] or "(empty)", 0) + 1
        t = first(s, "og:type")
        if t:
            type_census[t[1] or "(empty)"] = type_census.get(
                t[1] or "(empty)", 0) + 1
        issues.extend(check_page(rel, text))
    stats = {
        "pages_found": len(pages), "pages_judged": judged,
        "surface_grid": dict(sorted(grid.items())),
        "card_census": dict(sorted(card_census.items())),
        "type_census": dict(sorted(type_census.items())),
    }
    return stats, issues, errors


def render_md(payload: Dict[str, Any]) -> str:
    st = payload["stats"]
    lines = [f"# Open Graph / Twitter Card parity — `{payload['root']}`", "",
             f"Verdict: **{payload['verdict']}** · pages {st['pages_judged']} · "
             f"findings {len(payload['findings'])} · advisories "
             f"{len(payload['advisories'])}", "",
             "## Surface coverage (pages declaring each surface)", "",
             "| surface | pages | coverage |", "|---|---|---|"]
    for k, v in st["surface_grid"].items():
        pct = (100.0 * v / st["pages_judged"]) if st["pages_judged"] else 0.0
        lines.append(f"| `{k}` | {v} | {pct:.0f}% |")
    lines += ["", "## Declared card / type values", "",
              "| twitter:card | pages |", "|---|---|"]
    for k, v in st["card_census"].items():
        lines.append(f"| `{k}` | {v} |")
    lines += ["", "| og:type | pages |", "|---|---|"]
    for k, v in st["type_census"].items():
        lines.append(f"| `{k}` | {v} |")
    lines += ["", "## Issues", "", "| law | kind | page | line | detail |",
              "|---|---|---|---|---|"]
    for i in payload["issues"]:
        lines.append(f"| {i['law']} | {i['kind']} | `{i['page']}` | "
                     f"{i['line']} | {i['detail']} |")
    if not payload["issues"]:
        lines.append("| — | clean | | 0 | every declared card/type is complete |")
    return "\n".join(lines) + "\n"


def build(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="OG / Twitter Card completeness-parity linter")
    ap.add_argument("--site", default=str(REPO / "site"),
                    help="site root with *.html (default: repo site/)")
    ap.add_argument("--json", action="store_true", help="schema JSON on stdout")
    ap.add_argument("--out-json", default=None, help="write schema JSON here")
    ap.add_argument("--md", default=None, help="write Markdown report here")
    ap.add_argument("--quiet", action="store_true", help="no human output")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories move rc to 1")
    args = ap.parse_args(argv)

    site = Path(args.site)
    if not site.is_dir():
        print(f"ERROR site not found: {site}", file=sys.stderr)
        return 2
    stats, issues, errors = audit(site)
    if errors or stats["pages_judged"] == 0:
        for e in errors or ["no judgable pages"]:
            print(f"ERROR {e}", file=sys.stderr)
        return 2

    issues_sorted = sorted(issues, key=lambda r: (r["page"], r["law"],
                                                  r["kind"], r["line"]))
    findings = [r for r in issues_sorted if r["severity"] == "finding"]
    advisories = [r for r in issues_sorted if r["severity"] == "advisory"]
    rc = 1 if (findings or (advisories and args.strict_advisories)) else 0
    census: Dict[str, int] = {}
    for r in issues_sorted:
        census[r["law"]] = census.get(r["law"], 0) + 1

    payload = {
        "schema": SCHEMA, "version": "1.0", "root": site.name,
        "verdict": "FAIL" if rc else "PASS", "rc": rc,
        "stats": stats, "census": census,
        "findings": findings, "advisories": advisories,
        "issues": issues_sorted,
    }
    if args.md:
        Path(args.md).write_text(render_md(payload), encoding="utf-8")
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(
            {k: v for k, v in payload.items() if k != "issues"},
            indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps({k: v for k, v in payload.items() if k != "issues"},
                         indent=1, sort_keys=True))
    elif not args.quiet:
        print(f"check_og_card_parity: {payload['verdict']} "
              f"(pages={stats['pages_judged']} findings={len(findings)} "
              f"advisories={len(advisories)})")
        for r in issues_sorted:
            print(f"  {r['law']} [{r['severity']}] {r['page']}:{r['line']} "
                  f"{r['kind']} — {r['detail']}")
    return rc


def main(argv: Optional[List[str]] = None) -> int:
    try:
        return build(argv)
    except OSError as exc:
        print(f"ERROR io: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
