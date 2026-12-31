#!/usr/bin/env python3
"""html_id_collision_cli.py — HTML element ID COLLISION + IDREF contract audit.

Read-only, stdlib-only, offline, no clock, no RNG, byte-deterministic.
Schema: ``l3-portfolio/html-id-collision/v1``.

Why this tool and not another law on a sibling (measured overlap, 2026-12-29):
  scripts/anchor_target_hygiene_cli.py (W329, 443 ln) — OWNS per-page
    ``D1 duplicate_id`` with inbound-link counts, ``D2 name_shadowed_by_id``,
    ``A1 invalid_id`` and ``A2 duplicate_a_name``, over ``<a href="#x">``
    navigation. Live on site/ (147 pages, 4699 ids) it reports ZERO findings.
    Its collection law is "ids from every element" — it does not separate the
    live DOM from ``<template>`` content, and it never looks at the IDREF
    attributes (``for`` / ``aria-labelledby`` / ``aria-describedby`` /
    ``aria-controls`` / ``aria-owns`` / ``aria-activedescendant`` /
    ``aria-details`` / ``aria-errormessage`` / ``aria-flowto`` / ``headers``),
    so a label that points at a MISSING or duplicated id is invisible to it.
  scripts/check_anchor_jsonld.py (W75) flags duplicate ids, inverted rc.
  tools/check_link_anchors.py — ``duplicate_anchor`` over heading anchors.
  scripts/check_fragment_targets.py (W340) / internal_link_anchor_integrity_cli
    (W325) — fragment EXISTENCE (``href``-driven), not IDREF contracts.
  scripts/check_accessibility_labels.py / aria_landmark_audit_cli.py — naming
    audits; neither resolves an idref token to its target element set.
  This CLI owns the axis none of them touch: the ID CONSUMER CONTRACT. An id is
  not a string, it is a promise to every consumer — fragment links, IDREF
  attributes, ``getElementById`` / ``querySelector('#x')`` and CSS ``#id``
  selectors. It audits each promise, and it separates the LIVE DOM from
  ``<template>`` content (a duplicate inside a template is not a collision
  until the template is cloned, so it is reported as a template risk).

Grounding (fetched 2026-12-29):
  - W3C WAI technique H93 "Ensuring that id attributes are unique on a web
    page": the W3C validator reports "Duplicate ID" for the second and later
    uses; uniqueness is per document.
  - equalweb.com/wiki/duplicate-id + accessknight.com/wcag/duplicate-id:
    "Duplicate ids break the ARIA reference graph" — aria-labelledby /
    aria-describedby / aria-controls resolve to the FIRST match, so a control
    can announce the wrong name; getElementById jumps to the first element in
    tree order (HTML spec "find a potential indicated element").
  - MDN id global attribute: the id identifies a SINGLE element for linking,
    scripting and styling, and is exposed as a window property.

Laws (rc1 = SEVERE present; --advisory-as-error extends rc1 to ADVISORY):
  I1 duplicate_id          SEVERE   2+ LIVE-DOM elements share one id on a
                                    page. The winning element (tree order) and
                                    every shadowed line are listed. ADVISORY
                                    when every occurrence but the first sits
                                    inside ``<template>`` content (inert until
                                    cloned — template risk, not a collision).
  I2 idref_ambiguous       SEVERE   an IDREF attribute token points at an id
                                    that is DUPLICATED on the same page: the
                                    accessible name / control target resolves
                                    to the first match, not the intended one.
  I3 idref_missing         SEVERE   an IDREF attribute token points at an id
                                    that does not exist on the page at all:
                                    the label/description is dropped by the
                                    accessibility tree.
  I4 js_id_unbacked        ADVISORY a ``getElementById("x")`` /
                                    ``querySelector("#x")`` literal names an id
                                    no scanned page carries. Prefix fragments
                                    of a concatenation are not collected (a
                                    consumer can be legitimately dynamic).
  I5 css_id_unbacked       ADVISORY a CSS ``#id`` selector matches no id on any
                                    page. Hex colour literals (``#a0aec4`` in a
                                    declaration) are excluded by construction.
  I6 case_variant_family   ADVISORY ids differing only by ASCII case across the
                                    corpus (``.Foo`` vs ``.foo`` are distinct
                                    per CSS/HTML, but collide under
                                    case-insensitive tooling and URL paths).
  I7 census                INFO     per-page id/ref counts; report-only.

Collection law. One ``HTMLParser`` pass per page: ids, IDREF tokens and
``<template>`` nesting from START TAGS only; tag/attr names lowercased by the
parser; ``<script>``/``<style>`` rawtext never reaches the id set because the
parser routes it to handle_data. IDs are compared case-sensitively (spec).

Exit codes: 0 clean, 1 findings, 2 usage/IO/input-law error (root missing, zero
pages matched).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

SCHEMA = "l3-portfolio/html-id-collision/v1"

IDREF_ATTRS: Tuple[str, ...] = (
    "for", "aria-labelledby", "aria-describedby", "aria-controls", "aria-owns",
    "aria-activedescendant", "aria-details", "aria-errormessage",
    "aria-flowto", "headers", "list",
)
TEMPLATE_TAGS = {"template"}

SEVERE = "SEVERE"
ADVISORY = "ADVISORY"

_JS_ID_RE = re.compile(
    r"""getElementById\(\s*['"]([^'"]+)['"]"""
    r"""|querySelector(?:All)?\(\s*['"]#([A-Za-z_][\w-]*)['"]""")
_JS_ID_ATTR_RE = re.compile(r"""\bid\s*=\s*['"]([^'"]+)['"]""")
_CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_URL_RE = re.compile(r"url\(\s*[^)]*?\s*\)", re.IGNORECASE)
_CSS_STRING_RE = re.compile(r'"[^"]*"|\'[^\']*\'')
_CSS_SELECTOR_RE = re.compile(r"([^{}]+)\{")
_CSS_ID_RE = re.compile(r"#([A-Za-z_][\w-]*)")
_HEX_COLOUR_RE = re.compile(r"^[0-9a-fA-F]{3,8}$")


class _PageScan(HTMLParser):
    """Collects ``(id, tag, line, in_template)`` and IDREF tokens."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: List[Tuple[str, str, int, bool]] = []
        self.refs: List[Tuple[str, str, int]] = []
        self._template_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001
        line = self.getpos()[0]
        in_template = self._template_depth > 0
        if tag in TEMPLATE_TAGS:
            self._template_depth += 1
            in_template = True
        found = dict(attrs)
        value = found.get("id")
        if value is not None:
            self.ids.append((value, tag, line, in_template))
        for attr in IDREF_ATTRS:
            raw = found.get(attr)
            if raw:
                for token in raw.split():
                    self.refs.append((attr, token, line))

    def handle_endtag(self, tag: str) -> None:
        if tag in TEMPLATE_TAGS and self._template_depth:
            self._template_depth -= 1


def _files(root: Path, pattern: str) -> List[Path]:
    out: List[Path] = []
    for p in sorted(root.rglob(pattern)):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(part.startswith(".") for part in rel.split("/")):
            continue
        out.append(p)
    return out


def js_id_consumers(text: str) -> Set[str]:
    """Ids named by ``getElementById`` / ``querySelector('#x')`` literals.

    A literal ending in ``-`` or ``_`` is a prefix fragment of a concatenation
    (``getElementById("rf-fam-" + n)``), not an id: collecting it would make
    I4/I3 report a legitimately dynamic consumer.
    """
    return {name for name in
            (m.group(1) or m.group(2) for m in _JS_ID_RE.finditer(text))
            if not name.endswith(("-", "_"))}


def js_created_ids(text: str) -> Set[str]:
    """Ids a script WRITES into the DOM (``'<h2 id="deep-title">'``).

    An IDREF pointing at such an id is not broken in a browser, so I3
    downgrades it to ADVISORY when the id is created at runtime. Prefix
    fragments are dropped for the same reason as in ``js_id_consumers``.
    """
    return {name for name in _JS_ID_ATTR_RE.findall(text)
            if name and not name.endswith(("-", "_"))}


def css_id_selectors(text: str) -> Set[str]:
    """``#id`` selectors in the SELECTOR position only (colour-safe).

    Comments, ``url(...)`` and quoted strings are blanked first; only text
    outside ``{ }`` declaration bodies is read, so ``color: #a0aec4`` cannot
    leak. A selector token that is a pure hex colour is dropped anyway.
    """
    text = _CSS_COMMENT_RE.sub(" ", text)
    text = _CSS_URL_RE.sub("url()", text)
    text = _CSS_STRING_RE.sub('""', text)
    out: Set[str] = set()
    for m in _CSS_SELECTOR_RE.finditer(text):
        prelude = m.group(1)
        if prelude.lstrip().startswith("@"):
            continue
        for hit in _CSS_ID_RE.finditer(prelude):
            name = hit.group(1)
            if _HEX_COLOUR_RE.match(name):
                continue
            out.add(name)
    return out


def scan(site_root) -> dict:
    """Audit ids, IDREF contracts, JS/CSS id consumers under ``site_root``."""
    root = Path(site_root).resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"root not a directory: {site_root}")
    html_files = _files(root, "*.html")
    js_files = _files(root, "*.js")
    css_files = _files(root, "*.css")
    if not html_files:
        raise ValueError(f"no .html files under {root}")

    findings: List[dict] = []
    read_errors: List[str] = []
    pages: Dict[str, dict] = {}
    corpus_ids: Set[str] = set()
    id_pages: Dict[str, Set[str]] = {}
    js_consumers: Dict[str, Set[str]] = {}
    created_ids: Dict[str, Set[str]] = {}
    css_selectors: Dict[str, Set[str]] = {}
    pending_missing: List[Tuple[str, str, str, int]] = []

    for p in html_files:
        rel = p.relative_to(root).as_posix()
        try:
            raw = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            read_errors.append(f"{rel}: {exc}")
            continue
        parser = _PageScan()
        parser.feed(raw)
        parser.close()
        live: Dict[str, List[Tuple[str, int]]] = {}
        templated: Dict[str, List[Tuple[str, int]]] = {}
        for value, tag, line, in_template in parser.ids:
            bucket = templated if in_template else live
            bucket.setdefault(value, []).append((tag, line))
            corpus_ids.add(value)
            id_pages.setdefault(value, set()).add(rel)
        pages[rel] = {"live": live, "templated": templated,
                      "refs": parser.refs, "id_count": len(parser.ids)}

        for value, occ in sorted(live.items()):
            shadow = occ[1:]
            if not shadow:
                continue
            winner_tag, winner_line = occ[0]
            findings.append({
                "kind": "I1", "severity": SEVERE, "page": rel, "id": value,
                "line": winner_line,
                "detail": (f'id "{value}" on {len(occ)} live-DOM elements '
                           f'(first: <{winner_tag}> line {winner_line}; shadowed: '
                           + ", ".join(f"<{t}> line {l}" for t, l in shadow)
                           + ") — getElementById and every IDREF resolve to the "
                             "first tree-order element")})

        for value, occ in sorted(templated.items()):
            live_occ = live.get(value, [])
            if len(occ) < 2 and not live_occ:
                continue
            findings.append({
                "kind": "I1", "severity": ADVISORY, "page": rel, "id": value,
                "line": occ[0][1],
                "detail": (f'id "{value}" appears {len(occ)} time(s) inside '
                           "<template> content"
                           + (f" and {len(live_occ)} time(s) in the live DOM"
                              if live_occ else "")
                           + " — inert until the template is cloned, when it "
                             "becomes a collision (template risk)")})

        for attr, token, line in parser.refs:
            if token in live and len(live[token]) > 1:
                findings.append({
                    "kind": "I2", "severity": SEVERE, "page": rel,
                    "id": token, "line": line,
                    "detail": (f'{attr}="{token}" points at an id duplicated on '
                               f"{len(live[token])} elements — the accessible "
                               "name/target resolves to the first match")})
            elif token not in live and token not in templated:
                pending_missing.append((rel, attr, token, line))

        for m in re.finditer(r"<script[^>]*>(.*?)</script>", raw,
                             re.IGNORECASE | re.DOTALL):
            for value in js_id_consumers(m.group(1)):
                js_consumers.setdefault(value, set()).add(f"{rel}#script")
            for value in js_created_ids(m.group(1)):
                created_ids.setdefault(value, set()).add(f"{rel}#script")

    for p in js_files:
        rel = p.relative_to(root).as_posix()
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            read_errors.append(f"{rel}: {exc}")
            continue
        for value in js_id_consumers(text):
            js_consumers.setdefault(value, set()).add(rel)
        for value in js_created_ids(text):
            created_ids.setdefault(value, set()).add(rel)

    for p in css_files:
        rel = p.relative_to(root).as_posix()
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            read_errors.append(f"{rel}: {exc}")
            continue
        for value in css_id_selectors(text):
            css_selectors.setdefault(value, set()).add(rel)

    for rel, attr, token, line in pending_missing:
        runtime = sorted(js_consumers.get(token, set())
                         | created_ids.get(token, set()))
        findings.append({
            "kind": "I3",
            "severity": ADVISORY if runtime else SEVERE,
            "page": rel, "id": token, "line": line,
            "detail": (f'{attr}="{token}" points at an id that does not exist on '
                       "this page — the reference is dropped by the accessibility "
                       "tree"
                       + (f"; a script reads or creates this id "
                          f"({', '.join(runtime[:3])}), so it may exist at "
                          "runtime — verify in a browser"
                          if runtime else ""))})

    for value in sorted(js_consumers):
        if value not in corpus_ids:
            findings.append({
                "kind": "I4", "severity": ADVISORY, "page": "",
                "id": value, "line": 0,
                "detail": (f'JS names id "{value}" '
                           f'({", ".join(sorted(js_consumers[value])[:3])}) but no '
                           "scanned page carries it — dynamic concatenation or a "
                           "dead consumer")})

    for value in sorted(css_selectors):
        if value not in corpus_ids:
            findings.append({
                "kind": "I5", "severity": ADVISORY, "page": "",
                "id": value, "line": 0,
                "detail": (f'CSS selector "#{value}" '
                           f'({", ".join(sorted(css_selectors[value])[:3])}) matches '
                           "no id on any scanned page")})

    families: Dict[str, Set[str]] = {}
    for value in corpus_ids:
        families.setdefault(value.lower(), set()).add(value)
    for lowered in sorted(families):
        members = sorted(families[lowered])
        if len(members) > 1:
            findings.append({
                "kind": "I6", "severity": ADVISORY, "page": "",
                "id": lowered, "line": 0,
                "detail": ("ids differing only by ASCII case across the corpus: "
                           + ", ".join(f'"{m}" ({len(id_pages[m])} page(s))'
                                       for m in members)
                           + " — distinct per spec, colliding under "
                             "case-insensitive tooling")})

    findings.sort(key=lambda f: (f["kind"], f["page"], f["id"], f["line"],
                                 f["detail"]))

    by_kind: Dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1

    page_rows = []
    for rel in sorted(pages):
        data = pages[rel]
        page_rows.append({
            "page": rel,
            "ids": data["id_count"],
            "unique_ids": len(data["live"]),
            "duplicate_ids": sum(1 for v in data["live"].values() if len(v) > 1),
            "templated_ids": len(data["templated"]),
            "idref_tokens": len(data["refs"]),
        })
    page_rows.sort(key=lambda r: (-r["duplicate_ids"], -r["idref_tokens"],
                                  r["page"]))

    return {
        "schema": SCHEMA,
        "root": str(root),
        "html_files": len(html_files),
        "js_files": len(js_files),
        "css_files": len(css_files),
        "pages_scanned": len(pages),
        "ids_total": sum(p["id_count"] for p in pages.values()),
        "ids_unique_corpus": len(corpus_ids),
        "duplicate_id_pages": sum(1 for p in pages.values()
                                  if any(len(v) > 1 for v in p["live"].values())),
        "idref_tokens": sum(len(p["refs"]) for p in pages.values()),
        "js_id_consumers": len(js_consumers),
        "js_id_unbacked": sum(1 for v in js_consumers if v not in corpus_ids),
        "css_id_selectors": len(css_selectors),
        "css_id_unbacked": sum(1 for v in css_selectors if v not in corpus_ids),
        "case_variant_families": sum(1 for v in families.values() if len(v) > 1),
        "read_errors": sorted(read_errors),
        "by_kind": by_kind,
        "pages": page_rows,
        "findings": findings,
    }


def render_md(payload: dict, top: int = 10) -> str:
    """Deterministic Markdown report."""
    lines: List[str] = []
    add = lines.append
    add("# HTML id collision & IDREF contract report")
    add("")
    add(f"schema `{payload['schema']}` · root `{payload['root']}`")
    add("")
    add("| metric | value |")
    add("|---|---|")
    for key in ("html_files", "pages_scanned", "js_files", "css_files",
                "ids_total", "ids_unique_corpus", "duplicate_id_pages",
                "idref_tokens", "js_id_consumers", "js_id_unbacked",
                "css_id_selectors", "css_id_unbacked", "case_variant_families"):
        add(f"| {key} | {payload[key]} |")
    add("")
    add("## Laws")
    add("")
    add("| law | kind | count |")
    add("|---|---|---|")
    for law, kind in (("I1", "duplicate_id"), ("I2", "idref_ambiguous"),
                      ("I3", "idref_missing"), ("I4", "js_id_unbacked"),
                      ("I5", "css_id_unbacked"), ("I6", "case_variant_family")):
        add(f"|{law}|{kind}|{payload['by_kind'].get(law, 0)}|")
    add("")
    add(f"## Findings ({len(payload['findings'])})")
    add("")
    if not payload["findings"]:
        add("_none_")
    else:
        add("| law | severity | page | id | line | detail |")
        add("|---|---|---|---|---|---|")
        for f in payload["findings"]:
            detail = f["detail"].replace("|", "\\|")
            add(f"|{f['kind']}|{f['severity']}|{f['page']}|{f['id']}|"
                f"{f['line']}|{detail}|")
    add("")
    add(f"## Pages by duplicate-id density (top {top})")
    add("")
    add("| page | ids | unique | duplicates | templated | idref tokens |")
    add("|---|---|---|---|---|---|")
    for row in payload["pages"][:top]:
        add(f"| {row['page']} | {row['ids']} | {row['unique_ids']} | "
            f"{row['duplicate_ids']} | {row['templated_ids']} | "
            f"{row['idref_tokens']} |")
    add("")
    add("## Hedges")
    add("")
    add("- Only literal JS ids are collected; a consumer built by concatenation "
        "is invisible, so I4 can report a legitimately dynamic id.")
    add("- I5 reads selector positions only; a `#id` inside a declaration body "
        "or a colour literal never counts.")
    add("- Template duplicates are ADVISORY: they are inert until the template "
        "is cloned, and cloning may legitimately reuse an id once.")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site-root", default=None,
                    help="directory to scan (default: <repo>/site)")
    ap.add_argument("--md", default=None, metavar="PATH", help="write Markdown")
    ap.add_argument("--json", default=None, metavar="PATH", help="write JSON")
    ap.add_argument("--top", type=int, default=10,
                    help="page rows in the density table (default 10)")
    ap.add_argument("--advisory-as-error", action="store_true",
                    help="ADVISORY findings also set rc 1")
    ap.add_argument("--quiet", action="store_true", help="no stdout summary")
    args = ap.parse_args(argv)

    root = Path(args.site_root) if args.site_root else \
        Path(__file__).resolve().parent.parent / "site"
    try:
        payload = scan(root)
    except (NotADirectoryError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(
            json.dumps(payload, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if args.md:
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text(render_md(payload, args.top), encoding="utf-8")

    severe = sum(1 for f in payload["findings"] if f["severity"] == SEVERE)
    advisory = sum(1 for f in payload["findings"] if f["severity"] == ADVISORY)
    if not args.quiet:
        print(f"html-id-collision: {payload['pages_scanned']} pages, "
              f"{payload['ids_total']} ids ({payload['ids_unique_corpus']} unique), "
              f"{payload['idref_tokens']} idref tokens; I1 dup "
              f"{payload['by_kind'].get('I1', 0)}, I2 ambiguous "
              f"{payload['by_kind'].get('I2', 0)}, I3 missing "
              f"{payload['by_kind'].get('I3', 0)}, I4 js-unbacked "
              f"{payload['js_id_unbacked']}, I5 css-unbacked "
              f"{payload['css_id_unbacked']}, I6 case families "
              f"{payload['case_variant_families']} -> {severe} SEVERE / "
              f"{advisory} ADVISORY")
    if severe or (args.advisory_as_error and advisory):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
