#!/usr/bin/env python3
"""check_breadcrumb_jsonld.py — BreadcrumbList hierarchy validator CLI
(JSON-LD + visible breadcrumb nav -> MD/JSON).

Wave 174 (2026-12-22) — ``mm4_ci_portfolio``.

Reads every page under ``--root`` (default ``site``, glob ``**/*.html`` so the
case-study subtree is included — that is where the visible navs live), extracts
(a) the ``BreadcrumbList`` nodes inside ``<script type="application/ld+json">``
blocks (following ``@graph`` arrays and top-level lists) and (b) the **visible**
breadcrumb nav (``<nav aria-label="Breadcrumb">`` or a ``crumb``/``breadcrumb``
class, with ``<ol>/<li>`` crumbs whose last crumb is link-free and carries
``aria-current="page"``), then judges the hierarchy: 1-based contiguous
``position`` ordering, element order vs declared position, per-crumb URL
validity and local resolution, crumb names, and the last crumb's self-reference
to the page that carries it.

WHY THIS CLI EXISTS (divergence stated, not implied)
----------------------------------------------------
* ``tools/build_breadcrumb_nav_html.py`` (W332) *authors* a synthetic
  single-file HTML document from a routes manifest — nav markup **and** its
  BreadcrumbList JSON-LD — and never reads ``site/``. This CLI reads the
  published site and verifies what actually shipped.
* ``scripts/check_jsonld.py`` (W263) owns the generic template laws
  (``@context``, ``@type``, required fields per type) and recurses ``@graph``;
  it never judges breadcrumb ORDER, crumb URL validity, or nav parity.
* ``scripts/check_person_jsonld.py`` / ``check_videoobject_jsonld.py`` /
  ``check_anchor_jsonld.py`` own their own ``@type`` families.
* ``scripts/check_internal_links.py`` owns whether an ``href`` resolves for
  humans; this CLI owns whether a *crumb* resolves and whether the declared
  hierarchy agrees with the nav the reader sees.

LAWS
----
Findings (change the exit code):

* ``B1 breadcrumb_jsonld_missing`` — the page carries a visible breadcrumb
  nav but **no** ``BreadcrumbList`` JSON-LD node. The nav proves the intent;
  Google's breadcrumb rich result reads the JSON-LD, not the nav.
* ``B2 itemListElement_invalid`` — ``itemListElement`` absent, not a list, or
  empty.
* ``B3 position_not_1_based`` — ``position`` missing, not an integer,
  duplicated, or not exactly the set ``1..n`` (the Google BreadcrumbList
  contract).
* ``B4 position_order_mismatch`` — ``itemListElement`` document order disagrees
  with the order implied by the declared ``position`` values.
* ``B5 item_url_invalid`` — a crumb has no usable URL: ``item`` missing, empty,
  or a shape carrying neither ``url`` nor ``@id`` (both the string form and the
  ``{"@id", "name"}`` object form are accepted), or a scheme that is not
  ``http``/``https`` (``mailto:``, ``tel:``, ``javascript:``, protocol-relative
  ``//``).
* ``B6 item_url_unresolved`` — the crumb URL is well formed but maps to no file
  under ``--root`` (dead crumb). Root-relative, page-relative, directory
  (``/cases/`` -> ``cases/index.html``) and extensionless (``/cases/h3`` ->
  ``cases/h3.html``) forms all resolve; ``#fragment`` and ``?query`` are
  stripped for resolution and ``index.html`` is equivalent to its directory.
* ``B7 crumb_name_missing`` — a crumb carries no ``name`` (Google requires one
  per item).
* ``B8 last_crumb_not_current_page`` — the final element's URL does not resolve
  to the page that carries it, so the trail does not end on the reader's
  current page.

Advisories (never change the exit code — W169 D1 / W172 C1 precedent):

* ``A1 hierarchy_path_not_nested`` — a child crumb's directory is not under its
  parent's (a logical-nesting heuristic, not a Google law: ``/cases/`` ->
  ``/cases/h3/`` nests, ``/cases/`` -> ``/tools/`` does not).
* ``A2 breadcrumb_list_duplicated`` — more than one ``BreadcrumbList`` node on
  one page.
* ``A3 no_breadcrumb_signal`` — the page carries neither a visible nav nor a
  BreadcrumbList (informational: most detail pages legitimately have no trail).
* ``A4 nav_jsonld_crumb_mismatch`` — both a nav and a BreadcrumbList exist and
  their crumb names/counts disagree, so the rendered trail and the declared
  trail are not the same trail.
* ``A5 ld_json_parse_error`` — an ld+json block is not valid JSON (recorded so
  a typo cannot silently hide a whole hierarchy).

BOUNDARY law — off-origin crumbs are recorded, never flagged: a crumb whose
host is not in ``--allow`` (default ``jonathonhendersonphd.com`` + the ``www.``
form) is legal (a crumb may point outside the site) and is reported with
``off_origin: true`` instead of becoming a ``B6`` dead crumb.

No CSS is applied and no JS is executed: ``html.parser`` reads the markup in one
pass and no DOM is built, so a crumb rendered only by client-side JS is
invisible to this CLI (documented limit, not a defect).

Exit-code law: ``0`` clean · ``2`` findings · ``1`` usage/IO error
(W172/W173 convention; ``check_jsonld.py``'s 0/1/2 differs by design).

Pure stdlib (``argparse``, ``html.parser``, ``json``, ``pathlib``, ``re``,
``urllib.parse``), read-only, offline, deterministic (every list sorted by
page, law, crumb index).

Usage::

    python3 scripts/check_breadcrumb_jsonld.py --root site --quiet \
        --md reports/breadcrumb-jsonld.md \
        --json reports/breadcrumb-jsonld.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/breadcrumb-jsonld/v1"

DEFAULT_ALLOW = ("jonathonhendersonphd.com", "www.jonathonhendersonphd.com")

_LDLABEL_RE = re.compile(r"breadcrumb", re.I)
_CRUMBCLASS_RE = re.compile(r"crumb|breadcrumb", re.I)
_NAME_RE = re.compile(r"\s+")


# --------------------------------------------------------------------------
# crumb / page models
# --------------------------------------------------------------------------
@dataclass
class Crumb:
    """One breadcrumb crumb, from the visible nav or from JSON-LD."""

    index: int                      # 0-based document position
    name: str = ""
    url: str = ""                   # raw value as authored
    canonical: str = ""             # root-relative posix key, "" when unresolvable
    off_origin: bool = False
    current: bool = False           # aria-current="page" (nav) / last item (ld)
    position: Optional[int] = None  # declared JSON-LD position, if any
    source: str = "nav"             # "nav" | "jsonld"


@dataclass
class PageAudit:
    page: str
    nav_crumbs: List[Crumb] = field(default_factory=list)
    ld_crumbs: List[List[Crumb]] = field(default_factory=list)  # one list per node
    findings: List[Dict[str, Any]] = field(default_factory=list)
    advisories: List[Dict[str, Any]] = field(default_factory=list)
    skipped: bool = False
    skip_reason: str = ""


# --------------------------------------------------------------------------
# markup extraction (single pass, no DOM)
# --------------------------------------------------------------------------
class BreadcrumbParser(HTMLParser):
    """Collect ld+json bodies and visible breadcrumb-nav crumbs."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ld_blocks: List[str] = []
        self.nav_crumbs: List[Crumb] = []
        self._ld_depth = 0
        self._ld_buf: List[str] = []
        self._nav_depth = 0
        self._li_depth = 0
        self._li: Optional[Crumb] = None
        self._li_text: List[str] = []
        self._hidden: List[str] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "script" and "ld+json" in a.get("type", "").lower():
            self._ld_depth += 1
            self._ld_buf = []
            return
        if self._ld_depth:
            return
        if tag == "nav" and (_LDLABEL_RE.search(a.get("aria-label", ""))
                             or _CRUMBCLASS_RE.search(a.get("class", ""))):
            self._nav_depth += 1
            return
        if not self._nav_depth:
            return
        if a.get("aria-hidden", "").strip().lower() == "true":
            # Separator glyphs ("/", "›") are decoration, not crumb names.
            self._hidden.append(tag)
        if tag == "li":
            self._li_depth += 1
            if self._li_depth == 1:
                self._li = Crumb(index=len(self.nav_crumbs), source="nav")
                self._li_text = []
        elif tag == "a" and self._li is not None and not self._li.url:
            self._li.url = a.get("href", "").strip()
        elif "aria-current" in a and self._li is not None:
            self._li.current = True

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        # Void/self-closed forms (<li/>, <span aria-current="page"/>).
        self.handle_starttag(tag, attrs)
        if tag in ("li", "nav", "script"):
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._ld_depth:
            self._ld_depth -= 1
            if self._ld_depth == 0:
                body = "".join(self._ld_buf).strip()
                if body:
                    self.ld_blocks.append(body)
                self._ld_buf = []
            return
        if self._ld_depth:
            return
        if tag in self._hidden:
            self._hidden.remove(tag)
        if tag == "nav" and self._nav_depth:
            self._nav_depth -= 1
            return
        if tag == "li" and self._li_depth:
            self._li_depth -= 1
            if self._li_depth == 0 and self._li is not None:
                self._li.name = _NAME_RE.sub(" ", "".join(self._li_text)).strip()
                self.nav_crumbs.append(self._li)
                self._li = None
                self._li_text = []

    def handle_data(self, data: str) -> None:
        if self._ld_depth:
            self._ld_buf.append(data)
        elif self._nav_depth and self._li is not None and not self._hidden:
            self._li_text.append(data)


def _nodes(obj: Any) -> List[Dict[str, Any]]:
    """Flatten a parsed ld+json body into schema.org node dicts, following
    ``@graph`` arrays and top-level lists."""
    out: List[Dict[str, Any]] = []
    if isinstance(obj, list):
        for item in obj:
            out.extend(_nodes(item))
    elif isinstance(obj, dict):
        out.append(obj)
        graph = obj.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                out.extend(_nodes(item))
    return out


def _is_breadcrumb_list(node: Dict[str, Any]) -> bool:
    t = node.get("@type")
    if isinstance(t, str):
        return t.strip().lower() == "breadcrumblist"
    if isinstance(t, list):
        return any(isinstance(x, str) and x.strip().lower() == "breadcrumblist"
                   for x in t)
    return False


def _item_url_and_name(element: Any) -> Tuple[str, str]:
    """Accept both Google shapes: ``item`` as a URL string, or ``item`` as an
    object carrying ``url``/``@id``. The name may sit on the element or on the
    object."""
    url = ""
    name = ""
    if isinstance(element, dict):
        name = str(element.get("name") or "").strip()
        item = element.get("item")
        if isinstance(item, str):
            url = item.strip()
        elif isinstance(item, dict):
            url = str(item.get("url") or item.get("@id") or "").strip()
            if not name:
                name = str(item.get("name") or "").strip()
    elif isinstance(element, str):
        url = element.strip()
    return url, name


def _position_of(element: Any) -> Optional[int]:
    if not isinstance(element, dict):
        return None
    raw = element.get("position")
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str) and re.fullmatch(r"\d+", raw.strip()):
        return int(raw.strip())
    return None


# --------------------------------------------------------------------------
# URL resolution
# --------------------------------------------------------------------------
def canonical_key(value: str, page_rel: str, site_root: Path,
                  allow: Tuple[str, ...]) -> Tuple[str, bool]:
    """Map an authored crumb URL to a root-relative posix key.

    Returns ``(key, off_origin)``. ``key`` is ``""`` when the value is not a
    usable URL or resolves to no file; ``off_origin`` is True when the host is
    outside ``allow`` (recorded, never flagged)."""
    v = (value or "").strip()
    if not v:
        return "", False
    split = urlsplit(v)
    if split.scheme in ("http", "https"):
        host = (split.hostname or "").lower()
        path = split.path or "/"
        if host and host not in allow:
            return (path.lstrip("/") or "index.html"), True
        target = site_root / path.lstrip("/")
    elif split.scheme or v.startswith("//"):
        return "", False                      # mailto:, tel:, javascript:, //host
    elif split.path.startswith("/"):
        target = site_root / split.path.lstrip("/")
    else:
        target = (site_root / page_rel).parent / split.path
    resolved = _resolve_file(target, site_root)
    if resolved is None:
        return "", False
    try:
        return resolved.relative_to(site_root).as_posix(), False
    except ValueError:
        return "", False


def _resolve_file(target: Path, site_root: Path) -> Optional[Path]:
    """Resolve a candidate crumb path to a real file under ``site_root``.

    Tries the path as-is, then ``<name>.html`` (extensionless form), then
    ``<path>/index.html`` (directory form)."""
    if not str(target):
        return None
    try:
        target = target.resolve()
    except OSError:
        return None
    if target.is_file():
        return target
    if target.is_dir():
        idx = target / "index.html"
        return idx if idx.is_file() else None
    for cand in (target.parent / (target.name + ".html"), target / "index.html"):
        if cand.is_file():
            return cand.resolve()
    return None


def page_key(page: Path, site_root: Path) -> str:
    return page.relative_to(site_root).as_posix()


# --------------------------------------------------------------------------
# judging
# --------------------------------------------------------------------------
def judge_page(page: Path, site_root: Path, allow: Tuple[str, ...]) -> PageAudit:
    rel = page_key(page, site_root)
    audit = PageAudit(page=rel)
    parser = BreadcrumbParser()
    try:
        parser.feed(page.read_text(encoding="utf-8", errors="replace"))
        parser.close()
    except OSError as exc:
        audit.skipped = True
        audit.skip_reason = f"unreadable: {exc}"
        return audit

    audit.nav_crumbs = parser.nav_crumbs

    nodes: List[Dict[str, Any]] = []
    parse_errors = 0
    for body in parser.ld_blocks:
        try:
            parsed = json.loads(body.lstrip("\ufeff"))
        except (ValueError, TypeError):
            parse_errors += 1
            continue
        nodes.extend(_nodes(parsed))
    breadcrumbs = [n for n in nodes if _is_breadcrumb_list(n)]

    for node_i, node in enumerate(breadcrumbs):
        elements = node.get("itemListElement")
        crumbs: List[Crumb] = []
        if isinstance(elements, list):
            for i, element in enumerate(elements):
                url, name = _item_url_and_name(element)
                crumb = Crumb(index=i, name=name, url=url,
                              position=_position_of(element), source="jsonld")
                crumb.current = i == len(elements) - 1
                key, off = canonical_key(crumb.url, rel, site_root, allow)
                crumb.canonical = key
                crumb.off_origin = off
                crumbs.append(crumb)
        audit.ld_crumbs.append(crumbs)
        _judge_node(audit, crumbs, elements, node_i, rel)

    if audit.nav_crumbs and not breadcrumbs:
        audit.findings.append({
            "law": "B1", "code": "breadcrumb_jsonld_missing", "page": rel,
            "detail": (f"{len(audit.nav_crumbs)} visible crumb(s) "
                       f"({', '.join(c.name or '(unnamed)' for c in audit.nav_crumbs)}) "
                       "but no BreadcrumbList JSON-LD node"),
            "nav_crumbs": len(audit.nav_crumbs),
        })
    elif audit.nav_crumbs and audit.ld_crumbs:
        _judge_nav_parity(audit, rel)

    if not audit.nav_crumbs and not breadcrumbs:
        audit.advisories.append({
            "law": "A3", "code": "no_breadcrumb_signal", "page": rel,
            "detail": "no visible breadcrumb nav and no BreadcrumbList JSON-LD",
        })
    if len(breadcrumbs) > 1:
        audit.advisories.append({
            "law": "A2", "code": "breadcrumb_list_duplicated", "page": rel,
            "detail": f"{len(breadcrumbs)} BreadcrumbList nodes on one page",
            "count": len(breadcrumbs),
        })
    if parse_errors:
        audit.advisories.append({
            "law": "A5", "code": "ld_json_parse_error", "page": rel,
            "detail": f"{parse_errors} ld+json block(s) are not valid JSON",
            "count": parse_errors,
        })
    return audit


def _judge_node(audit: PageAudit, crumbs: List[Crumb], elements: Any,
                node_i: int, rel: str) -> None:
    def add(law: str, code: str, detail: str, **extra: Any) -> None:
        audit.findings.append({"law": law, "code": code, "page": rel,
                               "node": node_i, "detail": detail, **extra})

    if not isinstance(elements, list) or not elements:
        observed = ("absent" if elements is None else
                    type(elements).__name__ if not isinstance(elements, list)
                    else "empty")
        add("B2", "itemListElement_invalid",
            f"itemListElement is {observed}", observed=observed)
        return

    positions = [c.position for c in crumbs]
    if any(p is None for p in positions):
        missing = [c.index for c in crumbs if c.position is None]
        add("B3", "position_not_1_based",
            f"position missing or not an integer on element(s) {missing}",
            positions=positions)
    elif sorted(positions) != list(range(1, len(positions) + 1)):
        add("B3", "position_not_1_based",
            f"declared positions {positions} are not the contiguous set "
            f"1..{len(positions)} (duplicates or gaps)",
            positions=positions)
    else:
        ordered = sorted(crumbs, key=lambda c: (c.position or 0, c.index))
        if [c.index for c in ordered] != list(range(len(crumbs))):
            add("B4", "position_order_mismatch",
                "itemListElement document order disagrees with the declared "
                f"position order: {[(c.index, c.position) for c in crumbs]}",
                positions=positions)

    for crumb in crumbs:
        scheme = urlsplit(crumb.url).scheme if crumb.url else ""
        if (not crumb.url or crumb.url.startswith("//")
                or (scheme and scheme not in ("http", "https"))):
            add("B5", "item_url_invalid",
                f"crumb {crumb.index} ({crumb.name or '(unnamed)'}) has no usable "
                "http(s) URL",
                crumb_index=crumb.index)
        elif not crumb.canonical and not crumb.off_origin:
            add("B6", "item_url_unresolved",
                f"crumb {crumb.index} url {crumb.url!r} resolves to no file under the root",
                crumb_index=crumb.index, url=crumb.url)
        if not crumb.name:
            add("B7", "crumb_name_missing",
                f"crumb {crumb.index} ({crumb.url or '(no url)'}) carries no name",
                crumb_index=crumb.index)

    last = crumbs[-1]
    if not last.url:
        add("B8", "last_crumb_not_current_page",
            "last crumb carries no URL, so the trail cannot end on this page",
            crumb_index=last.index)
    elif last.canonical and last.canonical != rel:
        add("B8", "last_crumb_not_current_page",
            f"last crumb {last.url!r} resolves to {last.canonical!r}, not to {rel!r}",
            crumb_index=last.index, last_url=last.url, resolved=last.canonical)

    for parent, child in zip(crumbs, crumbs[1:]):
        if parent.off_origin or child.off_origin:
            continue
        pdir = _dir_of(parent.canonical)
        cdir = _dir_of(child.canonical)
        if pdir and cdir != pdir and not cdir.startswith(pdir.rstrip("/") + "/"):
            audit.advisories.append({
                "law": "A1", "code": "hierarchy_path_not_nested", "page": rel,
                "node": node_i,
                "detail": (f"crumb {child.index} ({child.url}) is not under its "
                           f"parent {parent.url} ({pdir or '/'})"),
                "parent": parent.canonical, "child": child.canonical,
            })


def _dir_of(canonical: str) -> str:
    if not canonical:
        return ""
    parts = canonical.split("/")
    return "/".join(parts[:-1]) if len(parts) > 1 else ""


def _judge_nav_parity(audit: PageAudit, rel: str) -> None:
    nav_names = [c.name for c in audit.nav_crumbs]
    ld_names = [c.name for c in audit.ld_crumbs[0]]
    fold = lambda xs: [_NAME_RE.sub(" ", x).strip().casefold() for x in xs]  # noqa: E731
    if fold(nav_names) != fold(ld_names):
        audit.advisories.append({
            "law": "A4", "code": "nav_jsonld_crumb_mismatch", "page": rel,
            "detail": f"visible nav crumbs {nav_names} != JSON-LD crumbs {ld_names}",
            "nav": nav_names, "jsonld": ld_names,
        })


# --------------------------------------------------------------------------
# report
# --------------------------------------------------------------------------
def audit_site(root: Path, glob: str, allow: Tuple[str, ...]) -> Dict[str, Any]:
    site = root
    pages = sorted(root.glob(glob))
    audits = [judge_page(p, site, allow) for p in pages]

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    crumb_rows: List[Dict[str, Any]] = []
    page_rows: List[Dict[str, Any]] = []
    for a in audits:
        if a.skipped:
            skipped.append({"page": a.page, "reason": a.skip_reason})
            continue
        findings.extend(a.findings)
        advisories.extend(a.advisories)
        page_rows.append({
            "page": a.page,
            "subtree": "/" in a.page,
            "nav_crumbs": len(a.nav_crumbs),
            "breadcrumb_lists": len(a.ld_crumbs),
            "findings": len(a.findings),
            "advisories": len(a.advisories),
            "nav_names": [c.name for c in a.nav_crumbs],
        })
        for node_i, crumbs in enumerate(a.ld_crumbs):
            for c in crumbs:
                crumb_rows.append({
                    "page": a.page, "node": node_i, "index": c.index,
                    "position": c.position, "name": c.name, "url": c.url,
                    "canonical": c.canonical, "off_origin": c.off_origin,
                    "current": c.current, "source": "jsonld",
                })
        for c in a.nav_crumbs:
            crumb_rows.append({
                "page": a.page, "node": -1, "index": c.index, "position": None,
                "name": c.name, "url": c.url, "canonical": "", "off_origin": False,
                "current": c.current, "source": "nav",
            })

    findings.sort(key=lambda f: (f["page"], f["law"], f.get("crumb_index", -1),
                                 str(f.get("detail", ""))))
    advisories.sort(key=lambda f: (f["page"], f["law"], str(f.get("detail", ""))))
    crumb_rows.sort(key=lambda r: (r["page"], r["source"], r["node"], r["index"]))

    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    adv_by_law: Dict[str, int] = {}
    for a in advisories:
        adv_by_law[a["law"]] = adv_by_law.get(a["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "root": str(root),
        "glob": glob,
        "allow_hosts": list(allow),
        "pages": len(page_rows),
        "pages_scanned": len(audits),
        "pages_root": sum(1 for r in page_rows if not r["subtree"]),
        "pages_subtree": sum(1 for r in page_rows if r["subtree"]),
        "pages_with_nav": sum(1 for r in page_rows if r["nav_crumbs"]),
        "pages_with_breadcrumb_jsonld": sum(1 for r in page_rows
                                            if r["breadcrumb_lists"]),
        "crumbs_total": len(crumb_rows),
        "findings_total": len(findings),
        "advisories_total": len(advisories),
        "skipped_total": len(skipped),
        "by_law": by_law,
        "advisories_by_law": adv_by_law,
        "findings": findings,
        "advisories": advisories,
        "skipped": skipped,
        "page_rows": page_rows,
        "crumb_rows": crumb_rows,
    }


def render_md(report: Dict[str, Any]) -> str:
    s = report
    out: List[str] = []
    out.append("# BreadcrumbList hierarchy audit")
    out.append("")
    out.append(f"- schema: `{s['schema']}`")
    out.append(f"- root: `{s['root']}` (glob `{s['glob']}`)")
    out.append(f"- allow hosts: {', '.join(f'`{h}`' for h in s['allow_hosts'])}")
    out.append(f"- pages: **{s['pages']}** (root {s['pages_root']} + subtree "
               f"{s['pages_subtree']}; scanned {s['pages_scanned']}, "
               f"skipped {s['skipped_total']})")
    out.append(f"- pages with a visible breadcrumb nav: **{s['pages_with_nav']}**")
    out.append(f"- pages with BreadcrumbList JSON-LD: "
               f"**{s['pages_with_breadcrumb_jsonld']}**")
    out.append(f"- crumbs recorded: {s['crumbs_total']}")
    out.append(f"- findings: **{s['findings_total']}** "
               f"({', '.join(f'{k}×{v}' for k, v in sorted(s['by_law'].items())) or 'none'})")
    out.append(f"- advisories: {s['advisories_total']} "
               f"({', '.join(f'{k}×{v}' for k, v in sorted(s['advisories_by_law'].items())) or 'none'})")
    out.append("")
    if s["findings"]:
        out.append("## Findings")
        out.append("")
        out.append("| law | page | node | detail |")
        out.append("| --- | --- | --- | --- |")
        for f in s["findings"]:
            out.append(f"| `{f['law']}` `{f['code']}` | `{f['page']}` | "
                       f"{f.get('node', '-')} | {f['detail']} |")
        out.append("")
    if s["advisories"]:
        out.append("## Advisories (rc-independent)")
        out.append("")
        out.append("| law | page | detail |")
        out.append("| --- | --- | --- |")
        for a in s["advisories"]:
            out.append(f"| `{a['law']}` `{a['code']}` | `{a['page']}` | {a['detail']} |")
        out.append("")
    nav_pages = [r for r in s["page_rows"] if r["nav_crumbs"]]
    if nav_pages:
        out.append("## Pages carrying a visible breadcrumb nav")
        out.append("")
        out.append("| page | nav crumbs | BreadcrumbList JSON-LD | findings |")
        out.append("| --- | --- | --- | --- |")
        for r in nav_pages:
            out.append(f"| `{r['page']}` | {r['nav_crumbs']} "
                       f"({' › '.join(r['nav_names']) or '(unnamed)'}) | "
                       f"{r['breadcrumb_lists']} | {r['findings']} |")
        out.append("")
    if s["skipped"]:
        out.append("## Skipped")
        out.append("")
        for sk in s["skipped"]:
            out.append(f"- `{sk['page']}` — {sk['reason']}")
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="BreadcrumbList hierarchy validator")
    ap.add_argument("--root", default="site", help="site directory (default: site)")
    ap.add_argument("--glob", default="**/*.html",
                    help="page glob relative to --root (default: **/*.html — the "
                         "case-study subtree carries the visible navs, so a "
                         "root-only default would report zero signal)")
    ap.add_argument("--allow", action="append", default=None,
                    help="self-hosted host (repeatable; default "
                         "jonathonhendersonphd.com + www form)")
    ap.add_argument("--md", help="write the Markdown report here")
    ap.add_argument("--json", dest="json_path", help="write the JSON report here")
    ap.add_argument("--quiet", action="store_true", help="print only the summary line")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"ERROR: --root {root} is not a directory", file=sys.stderr)
        return 1
    allow = tuple(args.allow) if args.allow else DEFAULT_ALLOW

    report = audit_site(root, args.glob, allow)
    md = render_md(report)
    if args.md:
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text(md, encoding="utf-8")
    if args.json_path:
        Path(args.json_path).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_path).write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8")

    if not args.quiet:
        print(md, end="")
    print(f"breadcrumb-jsonld: pages={report['pages']} "
          f"nav_pages={report['pages_with_nav']} "
          f"jsonld_pages={report['pages_with_breadcrumb_jsonld']} "
          f"findings={report['findings_total']} "
          f"advisories={report['advisories_total']} "
          f"by_law={report['by_law']}")
    return 2 if report["findings_total"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
