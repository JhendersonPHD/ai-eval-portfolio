#!/usr/bin/env python3
"""W268 — ARIA landmark audit CLI (read-only, stdlib-only, HTML -> Markdown).

Schema: ``l3-portfolio/aria-landmark-audit/v1``

Question answered
-----------------
Does every local HTML page expose a *reachable* landmark structure — exactly one
``main``, plus ``banner``, ``contentinfo`` and ``navigation`` regions — and are
the landmarks that repeat disambiguated by a label that actually **computes** and
is actually **unique**?

Why a new tool
--------------
The repo already owns ``tools/check_landmark_skip.py`` (FT5 W361, schema
``l3-portfolio/landmark-skip/v1``). Its four structural laws
(``main_missing``, ``main_multiple``, ``nav_missing``, ``nav_unlabeled``) are a
subset of what the W3C model requires, and the gaps are not cosmetic:

1. **It counts tags, not landmarks.** Its parser records ``main`` and ``nav``
   start tags only. ``<div role="main">``, ``role="navigation"``,
   ``role="banner"``, ``role="contentinfo"``, ``role="region"`` and ``<search>``
   contribute nothing — so a page built on ARIA roles reports ``main_missing``,
   and a page that ships *zero* landmarks reports clean because the skip-link
   test passes.
2. **It has no context rule.** Per the APG "Landmark Regions" implied-role table
   and MDN ``banner_role``: the ``header`` element defines a ``banner`` **only in
   the context of the ``body``**; "the HTML ``header`` element is not considered
   a ``banner`` landmark when it is a descendant of an ``article``, ``aside``,
   ``main``, ``nav``, or ``section`` element" — there it exposes a *generic*
   role. ``<main><header>…</header></main>`` is an article header, not a page
   header, and a tool that cannot see ancestry calls it a banner. The identical
   rule governs ``footer``/``contentinfo``. Neither ``header`` nor ``footer`` is
   examined by W361 at all; both are first-class requirements here.
3. **It inverts the naming rule.** ``nav_unlabeled`` fires on *every* unlabelled
   ``<nav>``, including the single navigation on a page, while the APG says the
   opposite: "If a landmark is only used once on the page it may not require a
   label" and "If a specific landmark role is used more than once on a page,
   provide each instance of that landmark with a unique label." The real defect —
   a *repeated* landmark that is unlabelled, or labelled twice with the same
   string — is invisible to it, because it never compares two landmarks with each
   other.
4. **It accepts a label that announces nothing.** A truthy
   ``aria-labelledby`` string plus ``bool(attrs.get("aria-label").strip())`` is
   enough for W361. ``aria-labelledby`` pointing at ids that do not exist, or at
   ids whose text is empty, produces NO accessible name; so does
   ``aria-label="&nbsp;"``. Presence is not computability.
5. **It reads one file.** ``main()`` takes ``args.html`` and never walks a
   directory (``REPORTS_DIR`` is written per invocation), so a corpus sweep is a
   shell loop with no aggregate, no per-role census and no cross-page numbers.
6. **It ignores removal from the tree.** ``aria-hidden="true"`` on a ``<nav>``
   leaves it counted and "labelled" for W361 while assistive technology never
   sees it.

``scripts/check_a11y_headings.py`` (W177) owns heading order plus ``<main>`` /
``<nav>`` landmark *counts*; ``scripts/check_heading_skip_links.py`` (W255) owns
the skip-link markup laws; ``scripts/breadcrumb_nav_depth_cli.py`` (W436) owns
``<nav>`` ``aria-label`` *string shape* and depth. None of them maps elements to
landmark roles under the body-context rule, and none judges label uniqueness.
**This CLI owns role mapping, the context rule, the required-landmark set and
uniqueness, over a recursive corpus.**

Gate rules (rc 1)
-----------------
``L1 main_missing``               the page exposes no ``main`` landmark (implicit
                                  ``<main>`` or an explicit ``role="main"``).
``L2 main_multiple``              a second-or-later ``main``; a document has
                                  exactly one primary content region.
``L3 banner_missing``             no body-context ``<header>`` and no
                                  ``role="banner"``.
``L4 contentinfo_missing``        no body-context ``<footer>`` and no
                                  ``role="contentinfo"``.
``L5 navigation_missing``         no ``<nav>`` and no ``role="navigation"``.
``L6 duplicate_unlabelled``       the page has >1 landmark of this role and this
                                  instance has no accessible name — the landmarks
                                  list shows N indistinguishable entries.
``L7 landmark_label_duplicate``   two instances of one role carry the *same*
                                  computed name. APG: "provide each instance of
                                  that landmark with a unique label". One
                                  documented exception exists (identical content
                                  and purpose, e.g. two identical pagination
                                  control sets), so read the detail before
                                  "fixing" it.
``L8 labelledby_unresolved``      ``aria-labelledby`` on a landmark references an
                                  id absent from the document; the region is
                                  announced unnamed.
``L9 landmark_name_not_computed`` a label attribute is present but resolves to
                                  empty text (whitespace/empty ``aria-label``, or
                                  all referenced ids empty).

Advisory rules (rc-neutral; ``--strict-advisories`` makes them rc 1)
--------------------------------------------------------------------
``A1 header_nested_not_banner`` / ``A2 footer_nested_not_contentinfo`` — a
                                  ``<header>``/``<footer>`` under a sectioning
                                  ancestor is a section heading, not a page
                                  landmark. Explains why a page that visibly has
                                  a header still raises ``L3``.
``A3 section_unnamed``            ``<section>`` with no accessible name is NOT a
                                  ``region`` (APG table: "section — *if* it has
                                  an accessible name"), so landmark navigation
                                  steps straight over it.
``A4 redundant_explicit_role``    ``<nav role="navigation">`` restates the
                                  implicit role: harmless, but the attribute
                                  masks whether the element is in the context
                                  where the implicit role would apply.
``A5 landmark_empty``             a landmark with no accessible content — an
                                  empty stop in the landmarks list.
``A6 sole_unlabelled_landmark``   the APG-sanctioned case (one instance, no
                                  label). Census, deliberately NOT a finding:
                                  this is the exact page W361 fails today.
``A7 hidden_landmark``            ``aria-hidden="true"`` on a landmark-bearing
                                  element; excluded from every count here.
``A8 landmark_role_not_top_level`` an explicit ``banner``/``main``/
                                  ``contentinfo``/``complementary`` declared
                                  inside a sectioning ancestor. APG: those four
                                  "should be top-level landmarks".

Name computation
----------------
Precedence ``aria-labelledby`` > ``aria-label`` (Core-AAM). Landmarks take **no**
name from their content, which is why an unlabelled ``<section>`` is not a region
at all. A whitespace-separated ``role`` token list takes the FIRST recognised
token (ARIA 1.2 fallback); an empty or wholly unrecognised ``role`` value falls
back to the implicit role, while an explicit NON-landmark role
(``presentation``/``none``/``generic``) suppresses it. ``<form>`` maps to
``search`` only when it has an accessible name; the ``<search>`` element always
does.

Exit codes
----------
``0`` clean · ``1`` findings (or advisories alone under ``--strict-advisories``) ·
``2`` bad invocation or unreadable corpus — never a silent pass.

No network, no clock, no writes except ``--md-out`` / ``--json-out``; both are
byte-deterministic.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

SCHEMA = "l3-portfolio/aria-landmark-audit/v1"
DEFAULT_ROOT = "site"

GATE_RULES = (
    "L1 main_missing",
    "L2 main_multiple",
    "L3 banner_missing",
    "L4 contentinfo_missing",
    "L5 navigation_missing",
    "L6 duplicate_unlabelled",
    "L7 landmark_label_duplicate",
    "L8 labelledby_unresolved",
    "L9 landmark_name_not_computed",
)
ADVISORY_RULES = (
    "A1 header_nested_not_banner",
    "A2 footer_nested_not_contentinfo",
    "A3 section_unnamed",
    "A4 redundant_explicit_role",
    "A5 landmark_empty",
    "A6 sole_unlabelled_landmark",
    "A7 hidden_landmark",
    "A8 landmark_role_not_top_level",
)

# APG "Landmark Regions" -> implied roles. Tag maps that need an accessible
# name (section, form) are handled separately; header/footer need body context.
IMPLICIT_TAG_ROLES = {
    "aside": "complementary",
    "main": "main",
    "nav": "navigation",
    "search": "search",
}
CONTEXT_ROLES = {           # banner / contentinfo apply "in the context of body"
    "header": "banner",
    "footer": "contentinfo",
}
# "not considered a banner landmark when it is a descendant of any of (a)
# article (b) aside (c) main (d) nav (e) section"
CONTEXT_BREAKERS = frozenset({"article", "aside", "main", "nav", "section"})
LANDMARK_ROLES = frozenset({
    "banner", "complementary", "contentinfo", "form", "main", "navigation",
    "region", "search",
})
TOP_LEVEL_ROLES = frozenset({"banner", "complementary", "contentinfo", "main"})
# (role, gate rule) — the set a page MUST expose for landmark navigation to work
REQUIRED = (
    ("main", "L1 main_missing"),
    ("banner", "L3 banner_missing"),
    ("contentinfo", "L4 contentinfo_missing"),
    ("navigation", "L5 navigation_missing"),
)
VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "param", "source", "track", "wbr",
})
RAWTEXT = frozenset({"script", "style", "noscript", "template"})


class Node:
    """One element: tag, lowercased attributes, 1-based line, parent, children."""

    __slots__ = ("tag", "attrs", "line", "kids", "parent")

    def __init__(self, tag: str, attrs: Dict[str, str], line: int,
                 parent: Optional["Node"]) -> None:
        self.tag = tag
        self.attrs = attrs
        self.line = line
        self.kids: List["Node"] = []
        self.parent = parent
        if parent is not None:
            parent.kids.append(self)


class TreeBuilder(HTMLParser):
    """Explicit open/close tree over the source.

    ``html.parser`` is non-spec inside tables (measured in W267), but tables are
    irrelevant here: what landmark detection needs is a correct *tag and
    attribute* tokeniser with ancestry, and no regex — a regex ``\\srole=``
    cannot distinguish ``role="main"`` from ``data-role="main"`` the way a
    parsed attribute map does. ``convert_charrefs=True`` so ``&nbsp;`` in an
    ``aria-label`` becomes a real no-break space and can then be proven to be
    whitespace-only (L9).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#doc", {}, 0, None)
        self.stack: List[Node] = [self.root]
        self.ids: Dict[str, Node] = {}
        self.text: Dict[int, List[str]] = {}
        self._raw_depth = 0

    def _register(self, node: Node) -> None:
        nid = node.attrs.get("id", "").strip()
        if nid and nid not in self.ids:
            self.ids[nid] = node

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k.lower(): v or "" for k, v in attrs},
                    self.getpos()[0], self.stack[-1])
        self._register(node)
        if tag in VOID:
            return
        if tag in RAWTEXT:
            self._raw_depth += 1
        self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, {k.lower(): v or "" for k, v in attrs},
                    self.getpos()[0], self.stack[-1])
        self._register(node)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag in RAWTEXT and self._raw_depth:
            self._raw_depth -= 1
        for idx in range(len(self.stack) - 1, 0, -1):
            if self.stack[idx].tag == tag:
                del self.stack[idx:]
                return
        # An unmatched close tag is ignored: html.parser would raise otherwise,
        # and a stray </div> must not turn an audit into rc 2.

    def handle_data(self, data):
        if not self._raw_depth and data.strip():
            self.text.setdefault(id(self.stack[-1]), []).append(data)


def walk(node: Node) -> Iterator[Node]:
    """Depth-first over descendants (the document node excluded)."""
    for kid in node.kids:
        yield kid
        yield from walk(kid)


def text_of(builder: TreeBuilder, node: Node) -> str:
    """Rendered text below ``node``, raw-text subtrees excluded, whitespace
    collapsed — the string a screen reader would read for an
    ``aria-labelledby`` reference."""
    parts: List[str] = []

    def rec(n: Node) -> None:
        if n.tag in RAWTEXT:
            return
        parts.extend(builder.text.get(id(n), []))
        for kid in n.kids:
            rec(kid)

    rec(node)
    return " ".join(" ".join(parts).split())


def in_body_context(node: Node) -> bool:
    """True when no sectioning ancestor sits above ``node``: the context in
    which ``header`` -> ``banner`` and ``footer`` -> ``contentinfo``."""
    cur = node.parent
    while cur is not None:
        if cur.tag in CONTEXT_BREAKERS:
            return False
        cur = cur.parent
    return True


def first_breaker(node: Node) -> str:
    cur = node.parent
    while cur is not None:
        if cur.tag in CONTEXT_BREAKERS:
            return cur.tag
        cur = cur.parent
    return "sectioning"


def role_tokens(node: Node) -> List[str]:
    return (node.attrs.get("role") or "").lower().split()


def accname(builder: TreeBuilder, node: Node) -> str:
    """Landmark accessible name: ``aria-labelledby`` wins over ``aria-label``;
    no name-from-content. Returns '' when nothing computes."""
    refs = (node.attrs.get("aria-labelledby") or "").strip()
    if refs:
        bits = [text_of(builder, builder.ids[i]) for i in refs.split()
                if i in builder.ids]
        return " ".join(" ".join(bits).split())
    return " ".join((node.attrs.get("aria-label") or "").split())


def landmark_role(builder: TreeBuilder, node: Node) -> Tuple[str, str, str]:
    """``(role, origin, note)``. ``role`` is '' when the element is not a
    landmark; ``origin`` is ``explicit``/``implicit``/''; ``note`` explains a
    suppression (``nested`` = header/footer out of body context, ``unnamed`` =
    section/form without an accessible name, ``role=<x>`` = an explicit
    non-landmark role overrode the implicit one)."""
    tokens = role_tokens(node)
    known = [t for t in tokens if t in LANDMARK_ROLES]
    if known:
        return known[0], "explicit", ""
    if tokens:
        return "", "", "role=%s" % tokens[0]
    tag = node.tag
    if tag in IMPLICIT_TAG_ROLES:
        return IMPLICIT_TAG_ROLES[tag], "implicit", ""
    if tag in CONTEXT_ROLES:
        if in_body_context(node):
            return CONTEXT_ROLES[tag], "implicit", ""
        return "", "", "nested"
    if tag in ("section", "form"):
        if accname(builder, node):
            return ("region" if tag == "section" else "search"), "implicit", ""
        return "", "", "unnamed"
    return "", "", ""


def hidden(node: Node) -> bool:
    return (node.attrs.get("aria-hidden") or "").strip().lower() == "true"


def has_substance(builder: TreeBuilder, node: Node) -> bool:
    """A landmark is non-empty if it renders text or embeds something a user can
    actually reach (an alt-bearing image, a control, media, an iframe)."""
    if text_of(builder, node):
        return True
    for d in walk(node):
        if d.tag == "img" and (d.attrs.get("alt") or "").strip():
            return True
        if d.tag in ("iframe", "input", "select", "textarea", "button", "video",
                     "audio", "canvas", "svg", "object", "a"):
            return True
    return False


def audit_page(rel: str, html: str) -> Tuple[List[dict], List[dict], dict]:
    """One page -> ``(findings, advisories, census)``."""
    findings: List[dict] = []
    advisories: List[dict] = []
    builder = TreeBuilder()
    builder.feed(html)
    builder.close()

    rows: List[dict] = []
    nested_header_footer = 0
    unnamed_sections = 0
    hidden_landmarks = 0
    explicit_roles = 0

    for node in walk(builder.root):
        role, origin, note = landmark_role(builder, node)
        if hidden(node):
            if role or node.tag in IMPLICIT_TAG_ROLES or node.tag in CONTEXT_ROLES:
                advisories.append({
                    "rule": "A7 hidden_landmark", "page": rel,
                    "line": node.line,
                    "detail": '<%s> at line %d carries aria-hidden="true"%s — it '
                              "is absent from the accessibility tree, so it "
                              "cannot take part in the landmark structure, yet a "
                              "tag-counting check still sees it"
                              % (node.tag, node.line,
                                 ' role="%s"' % role if role else ""),
                })
                hidden_landmarks += 1
            continue
        if role:
            explicit_roles += origin == "explicit"
            rows.append({"role": role, "node": node, "name": accname(builder, node),
                         "origin": origin})
            continue
        if note == "nested" and node.tag in CONTEXT_ROLES:
            nested_header_footer += 1
            advisories.append({
                "rule": "A1 header_nested_not_banner" if node.tag == "header"
                        else "A2 footer_nested_not_contentinfo",
                "page": rel, "line": node.line,
                "detail": "<%s> at line %d sits inside an <%s> ancestor, so it "
                          "exposes a generic role instead of %s — it is a "
                          "section heading, not a page landmark, and does NOT "
                          "satisfy the %s requirement"
                          % (node.tag, node.line, first_breaker(node),
                             CONTEXT_ROLES[node.tag], CONTEXT_ROLES[node.tag]),
            })
        elif node.tag == "section":
            unnamed_sections += 1
            advisories.append({
                "rule": "A3 section_unnamed", "page": rel, "line": node.line,
                "detail": "<section> at line %d has no aria-label / "
                          "aria-labelledby, so it is not a region landmark (APG: "
                          "section implies region only when it has an accessible "
                          "name) and landmark navigation steps over it"
                          % node.line,
            })

    by_role: Dict[str, List[dict]] = {}
    for r in rows:
        by_role.setdefault(r["role"], []).append(r)

    for role, rule in REQUIRED:
        inst = by_role.get(role, [])
        if inst:
            continue
        hint = ""
        if role in ("banner", "contentinfo"):
            tag = "header" if role == "banner" else "footer"
            if any(r["node"].tag == tag for r in rows) or nested_header_footer:
                hint = (" — the page does carry <%s>, but not in the context of "
                        "the body (see A1/A2)" % tag)
        findings.append({
            "rule": rule, "page": rel, "line": 0,
            "detail": "document exposes no %s landmark%s; assistive technology "
                      "has no landmark stop to jump to" % (role, hint),
        })

    for inst in by_role.get("main", [])[1:]:
        node = inst["node"]
        findings.append({
            "rule": "L2 main_multiple", "page": rel, "line": node.line,
            "detail": "second main landmark at line %d: <%s>%s — a document "
                      "must have exactly one main region; screen readers announce "
                      "it as THE primary content, so two makes both ambiguous"
                      % (node.line, node.tag,
                         ' "%s"' % inst["name"] if inst["name"] else ""),
        })

    for role, inst in sorted(by_role.items()):
        seen: Dict[str, dict] = {}
        for r in inst:
            node = r["node"]
            refs = (node.attrs.get("aria-labelledby") or "").strip()
            name = r["name"]
            missing: List[str] = []
            if refs:
                missing = [i for i in refs.split() if i not in builder.ids]
                if missing:
                    findings.append({
                        "rule": "L8 labelledby_unresolved", "page": rel,
                        "line": node.line,
                        "detail": '%s landmark at line %d aria-labelledby '
                                  'references id(s) %s that are not in this '
                                  "document — the computed name is empty, so the "
                                  "region is announced unlabelled even though the "
                                  "attribute is present"
                                  % (role, node.line,
                                     ", ".join("#" + m for m in missing)),
                    })
            declared = bool(refs or (node.attrs.get("aria-label") or ""))
            if declared and not name and not missing:
                findings.append({
                    "rule": "L9 landmark_name_not_computed", "page": rel,
                    "line": node.line,
                    "detail": '%s landmark at line %d declares a label that '
                              "computes to nothing (%s) — presence-only checks "
                              "score this page as labelled; a screen reader "
                              "announces an unnamed region"
                              % (role, node.line,
                                 "aria-labelledby targets are empty" if refs
                                 else "aria-label empty/whitespace"),
                })
            if len(inst) > 1 and not name:
                findings.append({
                    "rule": "L6 duplicate_unlabelled", "page": rel,
                    "line": node.line,
                    "detail": "this page has %d %s landmarks and the one at line "
                              "%d has no accessible name — the landmarks list "
                              "shows %d indistinguishable entries (APG: give each "
                              "instance of a repeated landmark a unique label)"
                              % (len(inst), role, node.line, len(inst)),
                })
            elif len(inst) == 1 and not name:
                advisories.append({
                    "rule": "A6 sole_unlabelled_landmark", "page": rel,
                    "line": node.line,
                    "detail": "single %s landmark at line %d is unlabelled — APG: "
                              "a landmark used once on a page may go without a "
                              "label, so this is census and deliberately not a "
                              "finding (the tag-counting predecessor W361 fails "
                              "exactly this page)" % (role, node.line),
                })
            if name:
                twin = seen.get(name)
                if twin is not None:
                    findings.append({
                        "rule": "L7 landmark_label_duplicate", "page": rel,
                        "line": node.line,
                        "detail": 'two %s landmarks are both named "%s" (lines '
                                  "%d and %d) — a duplicate label is not a "
                                  "distinctive one. The APG allows a shared "
                                  "label only when the regions are identical in "
                                  "content and purpose, so check before editing"
                                  % (role, name, twin["node"].line, node.line),
                    })
                else:
                    seen[name] = r
            if r["origin"] == "explicit" and node.tag in IMPLICIT_TAG_ROLES and \
                    role == IMPLICIT_TAG_ROLES[node.tag]:
                advisories.append({
                    "rule": "A4 redundant_explicit_role", "page": rel,
                    "line": node.line,
                    "detail": '<%s role="%s"> at line %d restates the implicit '
                              "role — harmless, but the attribute hides whether "
                              "the element is in a context where the implicit "
                              "role would have applied" % (node.tag, role,
                                                           node.line),
                })
            if role in TOP_LEVEL_ROLES and r["origin"] == "explicit" and \
                    not in_body_context(node):
                advisories.append({
                    "rule": "A8 landmark_role_not_top_level", "page": rel,
                    "line": node.line,
                    "detail": 'role="%s" declared inside an <%s> ancestor at '
                              "line %d — APG: banner, main, complementary and "
                              "contentinfo should be top-level landmarks"
                              % (role, first_breaker(node), node.line),
                })
            if not has_substance(builder, node):
                advisories.append({
                    "rule": "A5 landmark_empty", "page": rel, "line": node.line,
                    "detail": "%s landmark at line %d renders no text and no "
                              "reachable content — it appears in the landmarks "
                              "list as an empty stop" % (role, node.line),
                })

    findings.sort(key=lambda r: (r["rule"], r["line"]))
    advisories.sort(key=lambda r: (r["rule"], r["line"]))
    census = {
        "landmarks": len(rows),
        "by_role": {k: len(v) for k, v in sorted(by_role.items())},
        "explicit_roles": explicit_roles,
        "named": sum(1 for r in rows if r["name"]),
        "nested_header_footer": nested_header_footer,
        "unnamed_sections": unnamed_sections,
        "hidden_landmarks": hidden_landmarks,
    }
    return findings, advisories, census


def collect(root: Path, single: Optional[str]) -> List[Tuple[str, str]]:
    """Corpus-relative ``(path, html)`` pairs, sorted, recursive."""
    if single is not None:
        candidate = (root / single)
        try:
            candidate.resolve().relative_to(root.resolve())
        except ValueError:
            raise LookupError("--page must stay inside --root")
        if not candidate.is_file():
            raise LookupError("no such page: %s" % single)
        return [(single, read(candidate))]
    pages = sorted(root.rglob("*.html"),
                   key=lambda p: p.relative_to(root).as_posix())
    if not pages:
        raise LookupError("no *.html under %s" % root)
    return [(p.relative_to(root).as_posix(), read(p)) for p in pages]


def read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise LookupError(str(exc))


def render(findings: List[dict], advisories: List[dict], census: dict,
           role_index: dict, page_rows: List[dict], root: str,
           max_rows: int) -> str:
    out: List[str] = ["# ARIA landmark audit", ""]
    out.append("Schema `%s` · root `%s` · recursive `*.html` · read-only" %
               (SCHEMA, root))
    out.append("")
    out.append("Landmark roles are computed from the APG *Landmark Regions* "
               "implied-role table: `header`/`footer` count as `banner`/"
               "`contentinfo` **only in the context of the body**, `section` "
               "counts as `region` only when named, and explicit `role` "
               "attributes map too. `tools/check_landmark_skip.py` (W361) counts "
               "`<main>`/`<nav>` start tags in one file, so its numbers cannot "
               "match — a page whose landmarks are ARIA roles reads "
               "`main_missing` there and clean here, and a page with a single "
               "unlabelled `<nav>` reads `nav_unlabeled` there though the APG "
               "permits it.")
    out.append("")
    out.append("## Census")
    out.append("")
    out.append("| metric | value |")
    out.append("|---|---|")
    for key, value in census.items():
        if key.startswith("_"):
            continue
        out.append("| %s | %s |" % (key.replace("_", " "), value))
    out.append("")
    out.append("## Landmarks by role")
    out.append("")
    out.append("| role | elements | pages containing |")
    out.append("|---|---|---|")
    for role, (n, pages) in sorted(role_index.items()):
        out.append("| `%s` | %d | %d |" % (role, n, pages))
    out.append("")
    out.append("## Gate rules")
    out.append("")
    out.append("| rule | count |")
    out.append("|---|---|")
    for rule, count in census["_gate"].items():
        out.append("| `%s` | %d |" % (rule, count))
    out.append("")
    out.append("## Findings")
    out.append("")
    if not findings:
        out.append("None.")
        out.append("")
    else:
        for row in findings[:max_rows]:
            out.append("%s:%d — `%s` — %s" % (row["page"], row["line"],
                                              row["rule"], row["detail"]))
        out.append("")
        if len(findings) > max_rows:
            out.append("… %d further finding(s) truncated (`--max-rows`)."
                       % (len(findings) - max_rows))
            out.append("")
    out.append("## Advisories")
    out.append("")
    if not advisories:
        out.append("None.")
        out.append("")
    else:
        for row in advisories[:max_rows]:
            out.append("%s:%d — `%s` — %s" % (row["page"], row["line"],
                                              row["rule"], row["detail"]))
        out.append("")
        if len(advisories) > max_rows:
            out.append("… %d further advisory row(s) truncated."
                       % (len(advisories) - max_rows))
            out.append("")
    out.append("## Pages")
    out.append("")
    out.append("| page | landmarks | main | banner | contentinfo | nav | named "
               "| findings |")
    out.append("|---|---|---|---|---|---|---|---|")
    for row in page_rows:
        out.append("| `%s` | %d | %d | %d | %d | %d | %d | %d |" % (
            row["page"], row["landmarks"], row["by_role"].get("main", 0),
            row["by_role"].get("banner", 0),
            row["by_role"].get("contentinfo", 0),
            row["by_role"].get("navigation", 0), row["named"], row["findings"]))
    out.append("")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="aria_landmark_audit_cli.py",
        description="Audit ARIA landmark structure and label uniqueness across a "
                    "local HTML corpus (read-only, stdlib, HTML -> Markdown).")
    ap.add_argument("--root", default=DEFAULT_ROOT,
                    help="corpus directory to sweep (default: %s)" % DEFAULT_ROOT)
    ap.add_argument("--page", default=None,
                    help="audit one corpus-relative page instead of the sweep")
    ap.add_argument("--json", action="store_true", help="JSON on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report")
    ap.add_argument("--json-out", default=None, help="write the JSON payload")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories alone return rc 1")
    ap.add_argument("--max-rows", type=int, default=200,
                    help="rows printed per section (default 200)")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print("aria_landmark_audit_cli: no such directory: %s" % args.root,
              file=sys.stderr)
        return 2
    try:
        pages = collect(root, args.page)
    except LookupError as exc:
        print("aria_landmark_audit_cli: %s" % exc, file=sys.stderr)
        return 2

    findings: List[dict] = []
    advisories: List[dict] = []
    page_rows: List[dict] = []
    role_index: Dict[str, List[int]] = {}
    totals = {"explicit_roles": 0, "named": 0, "nested_header_footer": 0,
              "unnamed_sections": 0, "hidden_landmarks": 0, "landmarks": 0}
    for rel, html in pages:
        f, a, c = audit_page(rel, html)
        findings.extend(f)
        advisories.extend(a)
        page_rows.append({"page": rel, "landmarks": c["landmarks"],
                          "by_role": c["by_role"], "named": c["named"],
                          "findings": len(f)})
        for role, n in c["by_role"].items():
            slot = role_index.setdefault(role, [0, 0])
            slot[0] += n
            slot[1] += 1
        for k in totals:
            totals[k] += c[k]

    findings.sort(key=lambda r: (r["page"], r["line"], r["rule"]))
    advisories.sort(key=lambda r: (r["page"], r["line"], r["rule"]))
    gate_counts = {rule: sum(1 for r in findings if r["rule"] == rule)
                   for rule in GATE_RULES}
    adv_counts = {rule: sum(1 for r in advisories if r["rule"] == rule)
                  for rule in ADVISORY_RULES}
    complete = sum(1 for row in page_rows
                   if all(row["by_role"].get(r) for r, _ in REQUIRED))
    rc = 1 if findings or (args.strict_advisories and advisories) else 0

    census = {
        "pages": len(pages),
        "pages_complete": complete,
        "pages_missing_main": sum(1 for row in page_rows
                                  if not row["by_role"].get("main")),
        "landmark_elements": totals["landmarks"],
        "explicit_role_declarations": totals["explicit_roles"],
        "named_landmarks": totals["named"],
        "nested_header_footer": totals["nested_header_footer"],
        "sections_unnamed": totals["unnamed_sections"],
        "hidden_landmarks": totals["hidden_landmarks"],
        "findings": len(findings),
        "advisories": len(advisories),
        "rc": rc,
    }
    payload = {
        "schema": SCHEMA,
        "root": args.root,
        "rc": rc,
        "census": census,
        "rule_counts": {"gate": gate_counts, "advisory": adv_counts},
        "findings": findings,
        "advisories": advisories,
        "pages": page_rows,
        "rules": {"gate": list(GATE_RULES), "advisory": list(ADVISORY_RULES)},
        "name_precedence": ["aria-labelledby", "aria-label"],
        "implied_roles": dict(sorted({**IMPLICIT_TAG_ROLES,
                                      "header (body context)": "banner",
                                      "footer (body context)": "contentinfo",
                                      "section (when named)": "region",
                                      "form (when named)": "search"}.items())),
        "context_breakers": sorted(CONTEXT_BREAKERS),
        "divergence": "tools/check_landmark_skip.py (W361) counts <main>/<nav> "
                      "start tags in a single file: no banner/contentinfo/region/"
                      "search law, no body-context rule, no uniqueness law, a "
                      "label attribute accepted without computing, and a page "
                      "failed for an unlabelled LONE nav that the APG explicitly "
                      "permits.",
    }
    render_census = dict(census)
    render_census["_gate"] = gate_counts

    if args.md_out:
        dest = Path(args.md_out)
        if dest.parent != Path(""):
            dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(render(findings, advisories, render_census, role_index,
                              page_rows, args.root, args.max_rows),
                        encoding="utf-8")
    if args.json_out:
        dest = Path(args.json_out)
        if dest.parent != Path(""):
            dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(payload, indent=1))
    else:
        print("pages=%d complete=%d landmarks=%d missing_main=%d findings=%d "
              "advisories=%d rc=%d"
              % (census["pages"], census["pages_complete"],
                 census["landmark_elements"], census["pages_missing_main"],
                 census["findings"], census["advisories"], rc))
        for row in findings[:args.max_rows]:
            print("%s:%d %s — %s" % (row["page"], row["line"], row["rule"],
                                     row["detail"]))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
