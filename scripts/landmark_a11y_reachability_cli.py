#!/usr/bin/env python3
"""W461 — landmark accessibility-tree REACHABILITY audit CLI.

Schema ``l3-portfolio/landmark-a11y-reachability/v1``. Read-only, stdlib-only,
offline, deterministic (no clock, no mtime; findings sorted page -> rule ->
line; JSON emitted with ``sort_keys=True``). Walks every ``*.html`` under
``--root`` recursively and answers one question the four incumbent landmark
gates in this repo do not ask:

    **which of the landmarks this page declares actually reach the
    accessibility tree?**

WHY THIS TOOL EXISTS (incumbents read before writing; all stay in force)
-----------------------------------------------------------------------
Four tools already own landmark markup, and their blind spot is shared — they
all reason about the *document*, never about the *accessibility tree*:

* ``scripts/aria_landmark_audit_cli.py`` (W268, schema
  ``aria-landmark-audit/v1``) owns role mapping, the body-context rule, the
  required-landmark set, L6 unlabelled repeats and L7 byte-identical names.
  Its removal concept is a single self-check: ``hidden(node)`` reads
  ``aria-hidden`` on the node itself (line 363) and nothing else, and the
  walk that counts landmarks never consults it. Measured on this repo:
  ``<main hidden>``, ``<main inert>``, ``<main style="display:none">``,
  ``<main>`` inside ``<template>`` and ``<main>`` under an ``aria-hidden``
  **ancestor** are all counted as a live ``main`` — a page whose only main is
  removed reports ``pages_missing_main: 0`` and rc 0. Its L7 also compares a
  removed landmark against a live twin and calls that a duplicate label.
* ``tools/check_aria_landmarks.py`` (W366) owns name-resolution fidelity
  (F1-F3). It does model ``aria-hidden``/``hidden`` subtrees
  (``"aria-hidden" in attrs or "hidden" in attrs``, line 155, inherited) and
  exempts ``template``/``noscript`` — but it has no ``inert`` concept and no
  ``dialog`` concept, and it judges only naming, never required-landmark
  reachability.
* ``scripts/check_landmark_roles_unique.py`` (W202) owns spoken-fold label
  collisions (E1) and exempts ``template``/``noscript``; no ``hidden``,
  ``inert``, ``aria-hidden``-ancestor or ``dialog`` concept.
* ``tools/check_landmark_skip.py`` (W361) counts ``<main>``/``<nav>`` start
  tags in one file; no removal concept at all.

The unowned axis is therefore not "is a landmark declared" but "does a
declared landmark survive to assistive technology", plus the two corollaries
that follow from it: a required role that exists only in removed markup is a
real defect (no region to jump to), and a removed twin is not a duplicate.

Gate rules (rc 1)
-----------------
``R1 main_unreachable``              the page declares >= 1 ``main`` landmark
                                      and NONE of them reaches the a11y tree.
                                      W268's ``main_missing`` cannot see this:
                                      it fires only when the tag is absent.
``R2 required_landmark_unreachable`` same for ``banner`` / ``contentinfo`` /
                                      ``navigation``: present in markup, zero
                                      exposed. W268's L3/L4/L5 stay silent
                                      because the element is there.
``R3 main_multiple_exposed``         > 1 ``main`` actually exposed. W268's L2
                                      counts removed mains, so a page with one
                                      live and one hidden main is a false
                                      positive there and clean here.

Advisory rules (rc-neutral; ``--strict-advisories`` makes them rc 1)
--------------------------------------------------------------------
``A1 removed_landmark``              a landmark-bearing element is removed from
                                      the a11y tree; names the cause, the line
                                      and the role. Informational on its own —
                                      a hidden ``<nav>`` is a legitimate
                                      responsive pattern — but it is the
                                      evidence behind R1/R2.
``A2 duplicate_label_over_removed``  >= 2 same-role landmarks share a
                                      byte-identical name but fewer than 2 of
                                      them are exposed, i.e. exactly the pair
                                      W268 L7 / W202 E1 report as a duplicate
                                      label. Not an announcement collision.
``A3 inert_escape_unknown``          a landmark sits in an ``inert`` subtree
                                      behind an open ``<dialog>`` ancestor.
                                      Treated as EXPOSED (see below); static
                                      markup cannot prove modality.
``A4 page_unreadable``               fail-closed marker for a page that could
                                      not be decoded; forces rc 2.

Removal causes (nearest cause wins, self first, then ancestors)
--------------------------------------------------------------
``aria-hidden``         ``aria-hidden="true"`` on self or an ancestor.
``hidden``              the ``hidden`` attribute in its Hidden state.
``hidden-until-found``  ``hidden="until-found"``: "Will not be rendered, but
                        content inside will be accessible to find-in-page and
                        fragment navigation" — counted as removed here and
                        reported separately because a script or a fragment
                        navigation can reveal it.
``inert``               the ``inert`` attribute on self or an ancestor.
``display-none``        inline ``style`` declaring ``display: none``.
``visibility-hidden``   inline ``style`` declaring ``visibility: hidden`` or
                        ``collapse``.
``dialog-closed``       a ``<dialog>`` ancestor without ``open``.
``template``            a ``<template>`` ancestor (contents live in a
                        document fragment).
``noscript``            a ``<noscript>`` ancestor.

Spec basis (fetched and read verbatim during W461)
--------------------------------------------------
WHATWG HTML, "Interaction" section, https://html.spec.whatwg.org/multipage/interaction.html
  * hidden: "All HTML elements may have the hidden content attribute set. The
    hidden attribute is an enumerated attribute with the following keywords
    and states: hidden / Hidden / Will not be rendered. until-found / Hidden
    Until Found / Will not be rendered, but content inside will be accessible
    to find-in-page and fragment navigation. The attribute's missing value
    default is the Not Hidden state, and its invalid value default and empty
    value default are both the Hidden state."
    -> ``hidden``, ``hidden=""`` and ``hidden="junk"`` are all Hidden;
    ``hidden="until-found"`` is not.
  * inert: "The inert attribute is a boolean attribute that indicates, by its
    presence, that the element and all its flat tree descendants which don't
    otherwise escape inertness (such as modal dialogs) are to be made inert by
    the user agent. ... Content in an inert subtree will not be perceivable
    by all users, or interactive."
    -> the modal-dialog escape is why A3 exists: an open ``<dialog>`` between
    the landmark and the ``inert`` element is treated as exposed.
  * ``<dialog>`` without ``open`` is not rendered (UA stylesheet), hence
    ``dialog-closed``.
WHATWG HTML, "DOM" section, https://html.spec.whatwg.org/multipage/dom.html
  * ``inert`` is a boolean content attribute reflected as
    ``[CEReactions, Reflect] attribute boolean inert`` — presence alone counts,
    so ``inert=""``, ``inert="false"`` and ``inert="inert"`` all apply.
Inert removal from the accessibility tree (not stated in the HTML spec; the
implementation/behaviour sources are recorded in the W461 wave JSON):
  https://webspecification.com/spec/accessibility/inert-attribute/ and
  https://blog.openreplay.com/inert-attribute-focus-interactivity/ — "The inert
  attribute blocks interaction and removes content from the accessibility
  tree". Treat this as the one behaviour claim in this CLI that rests on
  implementations rather than on a normative text.

Roles (deliberately narrower than W268; see LIMITATIONS)
--------------------------------------------------------
Implicit: ``main``->main, ``nav``->navigation, ``aside``->complementary,
``search``->search, body-context ``header``->banner and ``footer``->
contentinfo, named ``section``->region, named ``form``->form. The body-context
rule uses the APG breaker set ``article/aside/main/nav/section``. An explicit
``role`` attribute overrides the implicit role: the FIRST whitespace token is
authoritative — a landmark token wins, ``presentation``/``none``/``generic``
suppresses the landmark, and any other token (``button``, ``tablist``, ...)
means the element is not a landmark. An empty ``role=""`` falls back to the
implicit role. This is stricter than W268's "first *recognised* token" rule;
the divergence is intentional and documented in the wave report.

LIMITATIONS (read before trusting a red page)
---------------------------------------------
1. **Static markup only.** ``hidden``/``inert``/``style``/``aria-hidden`` are
   routinely removed by script at runtime. Pass ``--assume-script-reveals`` to
   exclude those six causes from the gates; structural causes (``template``,
   ``noscript``, ``dialog-closed``) still gate, because no script can make a
   template's contents or a closed dialog's subtree part of the tree without
   also changing the markup this tool reads.
2. No CSS resolution: a class-based ``.hidden { display: none }`` is invisible
   here. Only inline ``style`` declarations are read, last declaration wins,
   ``!important`` ignored.
3. No ``content-visibility: hidden``, no shadow DOM, no ``<slot>`` flattening
   ("flat tree" in the inert definition is approximated by the parse tree).
4. Modality of a ``<dialog>`` cannot be proven statically (A3).

Exit codes
----------
``0`` clean · ``1`` gate findings (or advisories alone under
``--strict-advisories``) · ``2`` bad invocation, unreadable root, or an
unreadable page — never a silent pass.

No network, no clock, no writes except ``--md-out`` / ``--json-out``; both are
byte-deterministic.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/landmark-a11y-reachability/v1"
DEFAULT_ROOT = "site"

GATE_RULES = (
    "R1 main_unreachable",
    "R2 required_landmark_unreachable",
    "R3 main_multiple_exposed",
)
ADVISORY_RULES = (
    "A1 removed_landmark",
    "A2 duplicate_label_over_removed",
    "A3 inert_escape_unknown",
    "A4 page_unreadable",
)

IMPLICIT_TAG_ROLES = {
    "main": "main",
    "nav": "navigation",
    "aside": "complementary",
    "search": "search",
}
CONTEXT_ROLES = {"header": "banner", "footer": "contentinfo"}
NAME_REQUIRED_ROLES = {"section": "region", "form": "form"}
CONTEXT_BREAKERS = frozenset({"article", "aside", "main", "nav", "section"})
LANDMARK_ROLES = frozenset({
    "banner", "complementary", "contentinfo", "form", "main", "navigation",
    "region", "search",
})
SUPPRESS_ROLES = frozenset({"presentation", "none", "generic"})
REQUIRED_ROLES = ("main", "banner", "contentinfo", "navigation")

VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "param", "source", "track", "wbr",
})

# Causes a script can plausibly undo at runtime; --assume-script-reveals drops
# these from the gates. Structural causes are deliberately absent.
SCRIPTABLE_CAUSES = frozenset({
    "aria-hidden", "hidden", "hidden-until-found", "inert", "display-none",
    "visibility-hidden",
})

CAUSE_TEXT = {
    "aria-hidden": 'aria-hidden="true" on itself or an ancestor',
    "hidden": "the hidden attribute in its Hidden state (not rendered)",
    "hidden-until-found": 'hidden="until-found" (not rendered, find-in-page '
                         "reachable)",
    "inert": "the inert attribute on itself or an ancestor",
    "display-none": "an inline style declaring display: none",
    "visibility-hidden": "an inline style declaring visibility: hidden/collapse",
    "dialog-closed": "a <dialog> ancestor without the open attribute",
    "template": "a <template> ancestor (contents are not rendered)",
    "noscript": "a <noscript> ancestor",
}


class Node:
    """One element: tag, lowercased attributes, 1-based line, parent, kids."""

    __slots__ = ("tag", "attrs", "line", "kids", "parent", "chunks")

    def __init__(self, tag: str, attrs: Dict[str, str], line: int,
                 parent: Optional["Node"]) -> None:
        self.tag = tag
        self.attrs = attrs
        self.line = line
        self.kids: List["Node"] = []
        self.parent = parent
        self.chunks: List[str] = []
        if parent is not None:
            parent.kids.append(self)

    def text(self) -> str:
        out = list(self.chunks)
        for kid in self.kids:
            out.append(kid.text())
        return " ".join(part for part in out if part)


class TreeBuilder(HTMLParser):
    """Explicit open/close tree with ancestry and a first-wins id map.

    ``convert_charrefs=True`` so ``&nbsp;`` in an ``aria-label`` becomes a real
    no-break space and is then provably whitespace-only. The id map keeps the
    FIRST element in tree order, which is what ``getElementById`` (and therefore
    ``aria-labelledby`` resolution) uses — W268's later-wins dict is a defect
    this tool does not inherit.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#doc", {}, 0, None)
        self.stack: List[Node] = [self.root]
        self.ids: Dict[str, Node] = {}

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
        self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, {k.lower(): v or "" for k, v in attrs},
                    self.getpos()[0], self.stack[-1])
        self._register(node)

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        for idx in range(len(self.stack) - 1, 0, -1):
            if self.stack[idx].tag == tag:
                del self.stack[idx:]
                return

    def handle_data(self, data):
        self.stack[-1].chunks.append(data)


def style_value(node: Node, prop: str) -> str:
    """Last declaration wins; ``!important`` stripped; no CSS cascade."""
    found = ""
    for decl in (node.attrs.get("style") or "").split(";"):
        if ":" not in decl:
            continue
        name, _, value = decl.partition(":")
        if name.strip().lower() != prop:
            continue
        value = value.strip().lower()
        if value.endswith("!important"):
            value = value[: -len("!important")].strip()
        found = value
    return found


def self_cause(node: Node) -> Optional[str]:
    """A removal cause carried by this element alone."""
    if (node.attrs.get("aria-hidden") or "").strip().lower() == "true":
        return "aria-hidden"
    raw_hidden = node.attrs.get("hidden")
    if raw_hidden is not None:
        state = raw_hidden.strip().lower()
        return "hidden-until-found" if state == "until-found" else "hidden"
    if "inert" in node.attrs:
        return "inert"
    if style_value(node, "display") == "none":
        return "display-none"
    if style_value(node, "visibility") in ("hidden", "collapse"):
        return "visibility-hidden"
    if node.tag == "dialog" and "open" not in node.attrs:
        return "dialog-closed"
    if node.tag in ("template", "noscript"):
        return node.tag
    return None


def removal(node: Node) -> Tuple[Optional[str], bool]:
    """Nearest removal cause from ``node`` upward, plus an inert-escape flag.

    Returns ``(cause, inert_escape)``. ``cause is None`` means exposed. The
    escape flag is set when an ``inert`` ancestor is found but an open
    ``<dialog>`` sits between the landmark and that ancestor: per the HTML
    spec, modal dialogs escape inertness, and static markup cannot prove
    modality, so the landmark is treated as exposed (A3).
    """
    cause = self_cause(node)
    if cause is not None:
        return cause, False
    open_dialog_between = False
    cur = node.parent
    while cur is not None and cur.tag != "#doc":
        cause = self_cause(cur)
        if cause == "inert":
            return (None, True) if open_dialog_between else ("inert", False)
        if cause is not None:
            return cause, False
        if cur.tag == "dialog" and "open" in cur.attrs:
            open_dialog_between = True
        cur = cur.parent
    return None, False


def accname(node: Node, ids: Dict[str, Node]) -> str:
    """``aria-labelledby`` (resolved, tree-order-first) > ``aria-label``.

    Landmarks take no name from content, which is why an unnamed ``<section>``
    is not a ``region`` at all. Unresolved tokens contribute nothing.
    """
    labelledby = (node.attrs.get("aria-labelledby") or "").strip()
    if labelledby:
        parts = []
        for token in labelledby.split():
            target = ids.get(token)
            if target is not None:
                parts.append(target.text())
        name = " ".join(" ".join(parts).split())
        if name:
            return name
    label = " ".join((node.attrs.get("aria-label") or "").split())
    return label


def role_of(node: Node, ids: Dict[str, Node]) -> Optional[str]:
    """Landmark role of an element, or ``None``."""
    explicit = (node.attrs.get("role") or "").split()
    if explicit:
        first = explicit[0].lower()
        if first in LANDMARK_ROLES:
            return first
        if first in SUPPRESS_ROLES:
            return None
        return None  # any other explicit role: not a landmark
    implicit = IMPLICIT_TAG_ROLES.get(node.tag)
    if implicit is not None:
        return implicit
    if node.tag in CONTEXT_ROLES:
        cur = node.parent
        while cur is not None and cur.tag != "#doc":
            if cur.tag in CONTEXT_BREAKERS:
                return None
            cur = cur.parent
        return CONTEXT_ROLES[node.tag]
    named = NAME_REQUIRED_ROLES.get(node.tag)
    if named is not None and accname(node, ids):
        return named
    return None


def walk(node: Node) -> List[Node]:
    out = [node]
    for kid in node.kids:
        out.extend(walk(kid))
    return out


def audit_page(rel: str, source: str) -> Dict[str, object]:
    """Audit one page; returns findings, advisories and census for it."""
    builder = TreeBuilder()
    builder.feed(source)
    builder.close()
    ids = builder.ids

    findings: List[Dict[str, object]] = []
    advisories: List[Dict[str, object]] = []
    declared: Dict[str, List[Dict[str, object]]] = {}
    exposed_count: Dict[str, int] = {}
    removed_by_cause: Dict[str, int] = {}
    inert_escape = 0
    landmarks_markup = 0
    landmarks_exposed = 0

    for node in walk(builder.root):
        if node.tag == "#doc":
            continue
        role = role_of(node, ids)
        if role is None:
            continue
        landmarks_markup += 1
        cause, escape = removal(node)
        name = accname(node, ids)
        entry = {"role": role, "line": node.line, "name": name,
                 "tag": node.tag, "cause": cause, "escape": escape}
        declared.setdefault(role, []).append(entry)
        if cause is None:
            landmarks_exposed += 1
            exposed_count[role] = exposed_count.get(role, 0) + 1
            if escape:
                inert_escape += 1
                advisories.append({
                    "rule": "A3 inert_escape_unknown", "page": rel,
                    "line": node.line,
                    "detail": '<%s> (%s) at line %d sits in an inert subtree '
                              'behind an open <dialog>; modal dialogs escape '
                              'inertness and modality is not provable from '
                              'static markup — counted as exposed'
                              % (node.tag, role, node.line),
                })
        else:
            removed_by_cause[cause] = removed_by_cause.get(cause, 0) + 1
            advisories.append({
                "rule": "A1 removed_landmark", "page": rel, "line": node.line,
                "detail": '<%s> (%s) at line %d never reaches the a11y tree: %s'
                          % (node.tag, role, node.line, CAUSE_TEXT[cause]),
            })

    # R1 / R2: declared but entirely removed.
    for role in REQUIRED_ROLES:
        entries = declared.get(role, [])
        if entries and exposed_count.get(role, 0) == 0:
            causes = sorted({str(e["cause"]) for e in entries})
            lines = ", ".join(str(e["line"]) for e in entries)
            detail = ("the page declares %d %s landmark(s) (line %s) and none "
                      "reaches the a11y tree (cause: %s) — assistive technology "
                      "has no %s region to move to"
                      % (len(entries), role, lines, ", ".join(causes), role))
            findings.append({
                "rule": "R1 main_unreachable" if role == "main"
                        else "R2 required_landmark_unreachable",
                "page": rel, "line": int(entries[0]["line"]),
                "detail": detail,
                # consumed by --assume-script-reveals, stripped before output
                "_causes": causes,
            })

    # R3: more than one EXPOSED main.
    live_mains = [e for e in declared.get("main", [])
                  if e["cause"] is None]
    if len(live_mains) > 1:
        findings.append({
            "rule": "R3 main_multiple_exposed", "page": rel,
            "line": int(live_mains[1]["line"]),
            "detail": "%d main landmarks reach the a11y tree (lines %s); a "
                      "document exposes exactly one primary content region"
                      % (len(live_mains),
                         ", ".join(str(e["line"]) for e in live_mains)),
        })

    # A2: same-role byte-identical names where fewer than 2 are exposed.
    for role, entries in sorted(declared.items()):
        by_name: Dict[str, List[Dict[str, object]]] = {}
        for entry in entries:
            if entry["name"]:
                by_name.setdefault(str(entry["name"]), []).append(entry)
        for name, group in sorted(by_name.items()):
            if len(group) < 2:
                continue
            live = [e for e in group if e["cause"] is None]
            if len(live) >= 2:
                continue  # a real collision; owned by W268 L7 / W202 E1
            removed = [e for e in group if e["cause"] is not None]
            advisories.append({
                "rule": "A2 duplicate_label_over_removed", "page": rel,
                "line": int(group[0]["line"]),
                "detail": '%d %s landmarks are named "%s" (lines %s) but only '
                          '%d is exposed (removed: %s) — not an announcement '
                          "collision, though a label-uniqueness gate that "
                          "counts removed landmarks reports it as one"
                          % (len(group), role, name,
                             ", ".join(str(e["line"]) for e in group),
                             len(live),
                             ", ".join("%s@%s" % (e["cause"], e["line"])
                                       for e in removed)),
            })

    census = {
        "landmarks_markup": landmarks_markup,
        "landmarks_exposed": landmarks_exposed,
        "landmarks_removed": landmarks_markup - landmarks_exposed,
        "removed_by_cause": removed_by_cause,
        "inert_escape_unknown": inert_escape,
        "declared_roles": {r: len(v) for r, v in sorted(declared.items())},
        "exposed_roles": {r: exposed_count[r]
                          for r in sorted(exposed_count)},
    }
    return {"findings": findings, "advisories": advisories, "census": census}


def render_md(payload: Dict[str, object]) -> str:
    lines = ["# Landmark accessibility-tree reachability (W461)", "",
             "- schema: `%s`" % payload["schema"],
             "- root: `%s`" % payload["root"],
             "- pages: **%d** | landmarks declared: **%d** | exposed: **%d** "
             "| removed: **%d**" % (
                 payload["census"]["pages"],
                 payload["census"]["landmarks_markup"],
                 payload["census"]["landmarks_exposed"],
                 payload["census"]["landmarks_removed"]),
             "- verdict: **%s** (rc %d)" % (payload["verdict"], payload["rc"]),
             ""]
    lines.append("## Gates")
    lines.append("")
    if payload["findings"]:
        for row in payload["findings"][: payload["max_rows"]]:
            lines.append("- `%s` %s:%s — %s" % (row["rule"], row["page"],
                                               row["line"], row["detail"]))
    else:
        lines.append("- none")
    lines.extend(["", "## Advisories", ""])
    if payload["advisories"]:
        for row in payload["advisories"][: payload["max_rows"]]:
            lines.append("- `%s` %s:%s — %s" % (row["rule"], row["page"],
                                               row["line"], row["detail"]))
    else:
        lines.append("- none")
    lines.extend(["", "## Removed by cause", ""])
    causes = payload["census"]["removed_by_cause"]
    if causes:
        for cause in sorted(causes):
            lines.append("- `%s`: %d" % (cause, causes[cause]))
    else:
        lines.append("- none")
    lines.append("")
    return "\n".join(lines)


def rel_label(root: Path, path: Path) -> str:
    """Label for a page: its path under ``--root``, else its own name.

    ``--page`` may be an absolute path outside the default ``site`` root;
    ``relative_to`` would raise ``ValueError`` there, which the W461
    dogfood hit as a traceback instead of a verdict.
    """
    try:
        return str(path.relative_to(root))
    except ValueError:
        return path.name



def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="landmark accessibility-tree reachability audit (W461)")
    ap.add_argument("--root", default=DEFAULT_ROOT,
                    help="directory walked recursively for *.html")
    ap.add_argument("--page", default=None,
                    help="single page, relative to --root")
    ap.add_argument("--json", action="store_true", help="JSON on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report")
    ap.add_argument("--json-out", default=None, help="write the JSON payload")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories alone make rc 1")
    ap.add_argument("--assume-script-reveals", action="store_true",
                    help="do not gate on hidden/inert/style/aria-hidden causes; "
                         "structural causes (template, noscript, closed "
                         "dialog) still gate")
    ap.add_argument("--max-rows", type=int, default=200,
                    help="rows per section in the Markdown report")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the stdout summary")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        sys.stderr.write("not a directory: %s\n" % root)
        return 2
    if args.page:
        pages = [root / args.page]
        if not pages[0].is_file():
            sys.stderr.write("not a file: %s\n" % pages[0])
            return 2
    else:
        pages = sorted(p for p in root.rglob("*.html") if p.is_file())

    findings: List[Dict[str, object]] = []
    advisories: List[Dict[str, object]] = []
    totals = {"pages": 0, "landmarks_markup": 0, "landmarks_exposed": 0,
              "landmarks_removed": 0, "inert_escape_unknown": 0,
              "pages_unreadable": 0}
    removed_by_cause: Dict[str, int] = {}
    per_page: List[Dict[str, object]] = []
    unreadable = 0

    for path in pages:
        rel = rel_label(root, path)
        totals["pages"] += 1
        try:
            source = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            unreadable += 1
            totals["pages_unreadable"] += 1
            advisories.append({
                "rule": "A4 page_unreadable", "page": rel, "line": 0,
                "detail": "page could not be read as UTF-8 (%s); fail-closed"
                          % exc.__class__.__name__,
            })
            per_page.append({"page": rel, "unreadable": True})
            continue
        result = audit_page(rel, source)
        page_findings = result["findings"]
        if args.assume_script_reveals:
            # A gate whose every declared landmark is removed only by a
            # script-reversible cause is downgraded to an advisory.
            kept = []
            for row in page_findings:
                if row["rule"].startswith(("R1", "R2")) and all(
                        cause in SCRIPTABLE_CAUSES
                        for cause in row["_causes"]):
                    advisories.append({
                        "rule": "A1 removed_landmark", "page": rel,
                        "line": row["line"],
                        "detail": "downgraded under --assume-script-reveals: "
                                  + str(row["detail"]),
                    })
                else:
                    kept.append(row)
            page_findings = kept
        for row in page_findings:
            row.pop("_causes", None)
        findings.extend(page_findings)
        advisories.extend(result["advisories"])
        census = result["census"]
        for key in ("landmarks_markup", "landmarks_exposed",
                    "landmarks_removed", "inert_escape_unknown"):
            totals[key] += census[key]
        for cause, count in census["removed_by_cause"].items():
            removed_by_cause[cause] = removed_by_cause.get(cause, 0) + count
        per_page.append({"page": rel, "unreadable": False,
                         "census": census})

    findings.sort(key=lambda r: (str(r["page"]), str(r["rule"]),
                                 int(r["line"])))
    advisories.sort(key=lambda r: (str(r["page"]), str(r["rule"]),
                                   int(r["line"])))
    totals["removed_by_cause"] = removed_by_cause

    rc = 2 if unreadable else (1 if findings else 0)
    if not unreadable and not findings and args.strict_advisories and advisories:
        rc = 1

    payload: Dict[str, object] = {
        "schema": SCHEMA,
        "root": str(root),
        "assume_script_reveals": bool(args.assume_script_reveals),
        "strict_advisories": bool(args.strict_advisories),
        "rc": rc,
        "verdict": ("UNREADABLE" if unreadable
                    else "FINDINGS" if findings
                    else "ADVISORIES" if advisories else "CLEAN"),
        "census": totals,
        "findings": findings,
        "advisories": advisories,
        "pages": per_page,
        "gate_rules": list(GATE_RULES),
        "advisory_rules": list(ADVISORY_RULES),
        "scriptable_causes": sorted(SCRIPTABLE_CAUSES),
        "max_rows": args.max_rows,
    }
    blob = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        Path(args.json_out).write_text(blob, encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    if args.json:
        sys.stdout.write(blob)
    elif not args.quiet:
        sys.stdout.write(
            "%s: pages=%d declared=%d exposed=%d removed=%d findings=%d "
            "advisories=%d rc=%d\n"
            % (payload["verdict"], totals["pages"],
               totals["landmarks_markup"], totals["landmarks_exposed"],
               totals["landmarks_removed"], len(findings), len(advisories),
               rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
