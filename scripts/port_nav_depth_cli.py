#!/usr/bin/env python3
"""port_nav_depth_cli.py — site-map NAVIGATION TREE audit (W372 mm2).

Read-only, pure stdlib, deterministic, zero network. Consumes a JSON manifest of
a portfolio site-map tree (nodes = pages, edges = menu links with their on-screen
labels) and grades the tree on three axes no sibling owns together:

  1. ORPHANS / DISCONNECTED PAGES — a page nothing links to, a menu entry that
     points at a page that does not exist, a page on disk the tree never names.
  2. CLICK DEPTH — how many menu hops from a declared root, with the cap set by
     the research, not by folklore (see SOURCES): exceeding three clicks is a
     FLAG to review, not an automatic defect; only the hard ceiling is an error.
  3. LABEL HYGIENE — the same label twice in one menu, one label serving several
     destinations site-wide, near-identical sibling labels, missing or verbose
     labels. Tree-testing evidence says ambiguous labels cost more findability
     than an extra click does.

COLLISION MAP (read before building, by header + law grep over scripts/):
  W488 nav_parity_cli            — HTML chrome parity: is the SAME nav present on
                                   every page. No tree, no depth, no labels.
  W475 portfolio_link_graph_cli  — link graph over site/**/*.html: in/out degree,
                                   reachability by href edges. Edges are raw
                                   hrefs, so click depth is uniform-cost and
                                   there is no label axis at all.
  W265 internal_anchor_depth_cli — anchor click depth HTML -> Markdown for the
                                   Deep Dive pages, measured by parsing files.
  W493 breadcrumb_nav_depth_cli  — breadcrumb JSON-LD chain resolution/depth, the
                                   visible trail of ONE page, not the menu tree.
  sitemap_route_diff_cli / check_sitemap_sync / robots_sitemap_* / W371
  port_sitemap_lastmod_parity    — sitemap.xml vs disk/robots parity + lastmod.
                                   XML, not a nav tree; no labels, no depth.
  portfolio_asset_orphan_cli / portfolio_media_orphan_cli — orphaned ASSET files,
                                   orphaned pages are not their subject.
None of them takes a site-map TREE as input, none audits navigation LABELS
(duplicate / ambiguous / missing), and none separates the three-click flag from a
hard depth ceiling. That is this tool's owned gap.

SCHEMA (input) ``l3-portfolio/port-sitemap-nav/v1``::

    {
      "schema": "l3-portfolio/port-sitemap-nav/v1",
      "roots": ["index.html"],                  # depth 0, orphan-exempt
      "nav_root": "site",                       # optional, labels the report
      "inventory": ["index.html", "..."],        # optional: pages that really exist
      "pages": [
        {"path": "index.html", "title": "Home",
         "children": ["work.html",
                      {"path": "oss-tools-hub.html", "label": "OSS Tools"}]}
      ]
    }

A child may be a bare path string (label absent -> L1) or ``{"path", "label"}``.
Node identity normalises the path: lower-cased, ``./`` dropped, duplicate
slashes collapsed, query + fragment stripped (``playground.html?case=cs24`` and
``playground.html`` are ONE page for click-cost purposes), a trailing ``/index``
or ``index.html`` folded to the directory form, ``""`` -> ``"/"``.

LAWS (``--file`` report; errors are exit 1, advisories pass unless
``--strict-advisories``):

  O1 orphan_unreferenced   err  a non-root page with zero incoming edges — it
                                exists in the tree yet no menu path reaches it
  O2 dangling_target       err  an edge whose child is not a declared page
  R1 unreachable_from_root err  a declared page no root can reach through menu
                                edges: it HAS a parent (so O1 is silent) but that
                                parent is itself cut off — a whole disconnected
                                subtree that no depth law ever visits
  P1 inventory_not_in_nav  err  a page in ``inventory`` that the tree never
                                names (only graded when inventory is given)
  D1 duplicate_label_in_menu err the same normalised label twice among one
                                parent's children — two entries, no way to tell
                                which is which
  D2 label_maps_many_paths err  one normalised label resolving to >= 2 distinct
                                destinations anywhere in the tree
  C1 cycle                 err  the child graph is not a tree (self-link or a
                                loop) — BFS depth would be wrong, so depth laws
                                are skipped for the affected nodes
  DE2 beyond_hard_depth    err  BFS depth > --hard-max-depth (default 5)
  DE1 beyond_three_clicks  adv  BFS depth > --max-depth (default 3): a FLAG, per
                                NN/g the click COUNT is not what makes a page
                                hard to find — label quality and click DIFFICULTY
                                are; deep pages that are well labelled are fine
  DE3 fanout_excess        adv  a parent with > --max-fanout children (default 8,
                                the 7±2 immediate-memory ceiling)
  DE4 linear_chain         adv  a run of >= --chain-min (4) single-child parents:
                                a pseudo-hierarchy that spends clicks for nothing
  D3 near_duplicate_label  adv  sibling labels differing by one edit, or sharing
                                a word set / prefix, pointing at different pages
  L1 label_missing         adv  an edge carrying no label (the tree is unreviewable
                                for ambiguity; a screen reader gets the raw path)
  L2 label_verbose         adv  a label longer than --max-label-chars (16):
                                menu labels should be short and specific
  C2 multi_parent          adv  a page reachable from >= 2 different parents
                                (legal, but it makes the declared depth ambiguous
                                and doubles the places a rename must be applied)

BOUNDARY (exit 3, fail-closed, checked BEFORE any output write): a protected
tree (ZWork / Probate / mnt backup) in any input or output path — the name is
never echoed; a raw RFC 1918 quad (10/8, 172.16/12, 192.168/16) in a path or in
scanned content; banned explicit vocabulary in scanned content (the hit value is
never printed, only ``[redacted]``).

SOURCES (verified via live search, 2026-12-29):
  * Nielsen Norman Group, "The 3-Click Rule for Navigation Is False" —
    https://www.nngroup.com/articles/3-click-rule/ and the companion video
    https://www.nngroup.com/videos/3-click-rule/ : no relation between click
    count and success; work = sum of per-click DIFFICULTY, not number of clicks.
  * Laubeheimer, "Investigating The Three-Click Rule: A Pilot Study",
    https://aisel.aisnet.org/cgi/viewcontent.cgi?article=1002&context=mwais2016
    (Porter 2003/2005 data: some users click 25 times, others quit after 2-3).
  * NN/g, "Tree Testing: Evaluate Menu Labels and Categories" —
    https://www.nngroup.com/articles/tree-testing/ : findability of the category
    structure + whether the TEXT LABELS are understandable, tested without the
    visual menu. Also "Menu-Design Checklist: 17 UX Guidelines"
    https://www.nngroup.com/articles/menu-design/ (short, specific labels).
  * W3C WAI, "Make the Site Hierarchy Easy to Understand and Navigate" —
    https://www.w3.org/WAI/WCAG2/supplemental/patterns/o2p02-site-structure/
    (site hierarchy + menu structure as an accessibility pattern).
  * Miller, G. A. (1956), The Magical Number Seven, Plus or Minus Two — the
    --max-fanout 8 default (immediate span for chunked verbal items).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import os
from pathlib import Path

SCHEMA = "l3-portfolio/port-sitemap-nav/v1"

LAW_ORDER = [
    "O1", "O2", "R1", "P1", "D1", "D2", "C1", "DE2",
    "DE1", "DE3", "DE4", "D3", "L1", "L2", "C2",
]
LAW_SEVERITY = {
    "O1": "error", "O2": "error", "R1": "error", "P1": "error", "D1": "error",
    "D2": "error", "C1": "error", "DE2": "error",
    "DE1": "advisory", "DE3": "advisory", "DE4": "advisory", "D3": "advisory",
    "L1": "advisory", "L2": "advisory", "C2": "advisory",
}
LAW_TEXT = {
    "O1": "unreferenced page",
    "O2": "dangling menu target",
    "R1": "page unreachable from every declared root",
    "P1": "page on disk missing from the nav tree",
    "D1": "duplicate label within one menu",
    "D2": "one label, several destinations",
    "C1": "cycle in the child graph",
    "DE2": "beyond hard click-depth ceiling",
    "DE1": "beyond three clicks (flag, not defect)",
    "DE3": "menu fan-out above the 7±2 ceiling",
    "DE4": "linear single-child chain",
    "D3": "near-duplicate sibling labels",
    "L1": "edge without a nav label",
    "L2": "verbose nav label",
    "C2": "page reachable from several parents",
}

# ---------------------------------------------------------------- boundary

PROTECTED_MARKERS = ("zwork", "probate", "mnt/backup", "mediafactory")
# RFC 1918 full dotted quads only (10/8, 172.16/12, 192.168/16). Deliberately
# NOT a token-shape pattern: '2022-10-05' must read as a date, not a host.
LAN = re.compile(
    r"(?<![0-9])(?:"
    r"10(?:\.(?:25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){3}"
    r"|(?:192\.168|\b172\.(?:[12][0-9]|3[01]))"
    r"(?:\.(?:25[0-5]|2[0-4][0-9]|1?[0-9]?[0-9])){2}"
    r")(?![0-9])"
)
BANNED = re.compile(
    r"(?<![a-z])(?:n[s|f]\s*w?|porn(?:ographic)?|nsfw|explicit(?:ly)?|"
    r"adult\b|er(?:o|o)t(?:ic|ica)|x rated|x-rated|xxx)(?![a-z])",
    re.I,
)


class Boundary(Exception):
    """Raised for a rc-3 refusal; the message never echoes the hit value."""


def guard_text(label: str, value: str) -> None:
    if LAN.search(value):
        raise Boundary(f"{label} contains a raw RFC1918 address")
    if BANNED.search(value):
        raise Boundary(f"{label} content matches banned explicit vocabulary "
                       "[redacted]")


def guard_path(label: str, raw: str) -> Path:
    p = Path(str(raw).strip())
    parts = [x.lower() for x in p.parts]
    joined = "/".join(parts)
    for marker in PROTECTED_MARKERS:
        if marker in joined:
            raise Boundary(f"{label} points into a protected tree")
    seg = p.name.lower()
    if LAN.search(seg):
        raise Boundary(f"{label} path segment is a raw RFC1918 address")
    return p


# ---------------------------------------------------------------- input

def norm_path(raw):
    """Node identity: lower, ./ dropped, // collapsed, query/fragment off,
    trailing index.html folded to the directory form."""
    if not isinstance(raw, str):
        return None
    v = raw.strip().lower()
    v = v.split("#", 1)[0].split("?", 1)[0]
    v = v.replace("\\", "/")
    while v.startswith("./"):          # ./work.html and work.html are one node
        v = v[2:] or "/"
    v = re.sub(r"(?<!:)/{2,}", "/", v)
    v = re.sub(r"/$", "", v) or "/"
    if v in ("index", "index.html"):
        v = "/"
    elif v.endswith("/index.html"):
        v = v[: -len("/index.html")] or "/"
    elif v.endswith("/index"):
        v = v[: -len("/index")] or "/"
    return v


class InputError(Exception):
    pass


def load_manifest(path: Path):
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"manifest unreadable: {exc.strerror or exc}")
    guard_text("manifest", raw)
    try:
        doc = json.loads(raw)
    except ValueError:
        raise InputError("manifest is not valid JSON")
    if not isinstance(doc, dict):
        raise InputError("manifest root must be an object")
    pages = doc.get("pages")
    if not isinstance(pages, list) or not pages:
        raise InputError("manifest needs a non-empty 'pages' list")
    roots = doc.get("roots")
    if roots is None:
        roots = []
    if not isinstance(roots, list) or any(not isinstance(r, str) for r in roots):
        raise InputError("'roots' must be a list of strings")
    inv = doc.get("inventory")
    if inv is None:
        inv = []
    if not isinstance(inv, list) or any(not isinstance(r, str) for r in inv):
        raise InputError("'inventory' must be a list of strings")
    nav_root = doc.get("nav_root", "")
    if not isinstance(nav_root, str):
        raise InputError("'nav_root' must be a string")

    nodes = {}
    order = []
    for i, page in enumerate(pages):
        if not isinstance(page, dict):
            raise InputError(f"pages[{i}] must be an object")
        path_id = norm_path(page.get("path"))
        if not path_id:
            raise InputError(f"pages[{i}] needs a string 'path'")
        if path_id in nodes:
            raise InputError(f"duplicate page path in manifest: {path_id}")
        kids = page.get("children", [])
        if kids is None:
            kids = []
        if not isinstance(kids, list):
            raise InputError(f"page '{path_id}' children must be a list")
        edges = []
        for j, kid in enumerate(kids):
            if isinstance(kid, str):
                target, label = norm_path(kid), None
            elif isinstance(kid, dict):
                target, label = norm_path(kid.get("path")), kid.get("label")
            else:
                raise InputError(f"page '{path_id}' child {j} must be a "
                                 "string or object")
            if not target:
                raise InputError(f"page '{path_id}' child {j} has no usable path")
            if label is not None and not isinstance(label, str):
                raise InputError(f"page '{path_id}' child {j} label must be a string")
            edges.append((target, label))
        title = page.get("title")
        nodes[path_id] = {
            "path": path_id,
            "title": title if isinstance(title, str) else "",
            "children": edges,
            "declared_depth": page.get("depth"),
        }
        order.append(path_id)
    if not roots:
        raise InputError("manifest needs a non-empty 'roots' list — click depth is "
                         "measured from a root, and a root is the O1 exemption")
    for r in roots:
        rid = norm_path(r)
        if rid not in nodes:
            raise InputError(f"declared root is not a page: {rid}")
    return {
        "nav_root": nav_root,
        "roots": sorted(norm_path(r) for r in roots),
        "inventory": sorted({x for x in (norm_path(v) for v in inv) if x}),
        "nodes": nodes,
        "order": order,
    }


# ---------------------------------------------------------------- labels

def norm_label(label):
    return re.sub(r"[^a-z0-9]+", " ", str(label).strip().lower()).strip()


def tokens(label):
    return frozenset(w for w in norm_label(label).split() if w)


def edit_le_two(a, b):
    """True when Levenshtein(a, b) <= 2 (bounded DP, early row abort)."""
    if abs(len(a) - len(b)) > 2:
        return False
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (ca != cb)))
        if min(cur) > 2:
            return False
        prev = cur
    return prev[-1] <= 2


# ---------------------------------------------------------------- graph

def bfs_depths(nodes, roots):
    """Uniform-cost menu hops from every declared root. Children of a cycle are
    left at depth None so DE1/DE2 never assert a number we cannot compute."""
    depth = {r: 0 for r in roots}
    queue = list(roots)
    while queue:
        nxt = []
        for cur in queue:
            node = nodes.get(cur)
            if node is None:
                continue
            for target, _label in node["children"]:
                if target not in nodes:
                    continue
                if target in depth:
                    continue
                depth[target] = depth[cur] + 1
                nxt.append(target)
        queue = nxt
    return depth


def find_cycles(nodes):
    """Return every node id that takes part in a back-edge. Iterative DFS with an
    explicit stack (no recursion limit on deep trees), seeded from ALL pages not
    just roots: a loop inside a disconnected island is still a loop, and a
    root-seeded walk never enters that island."""
    colour = {}          # 0 unvisited, 1 in-stack, 2 done
    cyclic = set()
    for root in sorted(nodes):
        stack = [(root, 0)]
        while stack:
            node, idx = stack[-1]
            colour[node] = 1
            kids = [t for t, _ in nodes.get(node, {}).get("children", [])
                    if t in nodes]
            if idx >= len(kids):
                colour[node] = 2
                stack.pop()
                if stack:
                    stack[-1] = (stack[-1][0], stack[-1][1] + 1)
                continue
            stack[-1] = (node, idx + 1)
            kid = kids[idx]
            state = colour.get(kid, 0)
            if state == 1 or kid == node:
                cyclic.add(kid)
                cyclic.add(node)
            elif state == 0:
                stack.append((kid, 0))
    return cyclic


def longest_chain(nodes):
    """Longest run of single-child parents starting at each node (a chain the
    reader pays one click per level for, with no branching choice)."""
    memo = {}

    def walk(pid):
        if pid in memo:
            return memo[pid]
        node = nodes.get(pid) or {}
        kids = [t for t, _ in node.get("children", []) if t in nodes]
        if len(kids) != 1:
            memo[pid] = 1
            return 1
        if kids[0] == pid:
            memo[pid] = 1
            return 1
        # guard against a cycle inflating the run
        seen = set()
        cur, run = pid, 1
        while True:
            nxt = [t for t, _ in (nodes.get(cur) or {}).get("children", [])
                   if t in nodes and t != cur]
            if len(nxt) != 1 or nxt[0] in seen:
                break
            seen.add(nxt[0])
            cur = nxt[0]
            run += 1
        memo[pid] = run
        return run

    return {pid: walk(pid) for pid in nodes}


# ---------------------------------------------------------------- grading

def grade(model, knobs):
    nodes = model["nodes"]
    roots = set(model["roots"])
    findings = []

    def add(law, where, message):
        findings.append({"law": law, "severity": LAW_SEVERITY[law],
                         "doc": where, "message": message})

    incoming = {pid: [] for pid in nodes}
    dangling = {}
    label_map = {}
    label_missing = []
    verbose = []
    for pid, node in nodes.items():
        by_label = {}
        for target, label in node["children"]:
            if target not in nodes:
                dangling.setdefault(target, []).append(pid)
                continue
            incoming[target].append(pid)
            if label is None or not label.strip():
                label_missing.append((pid, target))
            else:
                nl = norm_label(label)
                if nl:
                    by_label.setdefault(nl, []).append(target)
                    label_map.setdefault(nl, set()).add(target)
                if len(label.strip()) > knobs["max_label_chars"]:
                    verbose.append((pid, target, label))

    # O1 orphans: declared page, no incoming edge, not a root
    for pid in sorted(nodes):
        if pid in roots:
            continue
        if not incoming[pid]:
            add("O1", pid, "no menu edge from any page reaches this page; it is "
                           "in the site map but unreachable through navigation")

    # O2 dangling targets
    for target in sorted(dangling):
        parents = ", ".join(sorted(set(dangling[target]))[:4])
        add("O2", target, f"menu target is not a declared page (linked from: {parents})")

    # P1 inventory not in the tree
    for pid in model["inventory"]:
        if pid not in nodes:
            add("P1", pid, "page exists in the declared inventory but no node or "
                           "edge in the nav tree names it")

    # D1 duplicate label inside one menu
    for pid, node in sorted(nodes.items()):
        seen = {}
        for target, label in node["children"]:
            if not label:
                continue
            seen.setdefault(norm_label(label), []).append(target)
        for nl, targets in sorted(seen.items()):
            if len(targets) > 1:
                add("D1", pid, f"menu label \"{nl}\" is used {len(targets)} times "
                               f"in one menu -> {', '.join(sorted(set(targets)))}")

    # D2 one label, many destinations site-wide
    for nl, targets in sorted(label_map.items()):
        if len(targets) > 1:
            add("D2", nl, f"label \"{nl}\" resolves to {len(targets)} destinations: "
                          f"{', '.join(sorted(targets)[:5])}")

    # C1 cycles
    cyclic = find_cycles(nodes)
    for pid in sorted(cyclic):
        add("C1", pid, "child graph loops back to this page (menu cycle); click "
                       "depth is undefined here, so DE1/DE2 skip it")

    depth = bfs_depths(nodes, roots)
    chain = longest_chain(nodes)

    # R1: BFS never visits a disconnected subtree, so absence from `depth` is the
    # signal — O1 cannot see it (the page has an incoming edge from its orphaned
    # parent) and no depth law can either.
    for pid in sorted(nodes):
        if pid in depth:
            continue
        parents = sorted(set(incoming.get(pid, ())))
        if not parents:
            continue          # zero incoming edges is O1's case, not a subtree
        add("R1", pid, "declared page cannot be reached from any root: its "
                       "parent " + parents[0] + " is itself unreachable")

    for pid, d in sorted((p, v) for p, v in depth.items() if v is not None):
        if pid in roots or pid in cyclic:
            continue          # BFS depth is meaningless inside a loop (C1)
        if d > knobs["hard_max_depth"]:
            add("DE2", pid, f"{d} menu clicks from a root, above the hard ceiling "
                            f"{knobs['hard_max_depth']}")
        elif d > knobs["max_depth"]:
            add("DE1", pid, f"{d} menu clicks from a root: the three-click rule is "
                            "not a defect (NN/g), but review whether the label "
                            "makes it findable")

    for pid, node in sorted(nodes.items()):
        kids = [t for t, _ in node["children"] if t in nodes]
        if len(kids) > knobs["max_fanout"]:
            add("DE3", pid, f"{len(kids)} entries in one menu, above the "
                            f"7±2 chunking ceiling ({knobs['max_fanout']})")
        # DE4 reports each wasted hierarchy once, at its head: a node whose only
        # parent also has a single child sits mid-run, and firing per node would
        # repeat the same advice for every level of the chain
        mid_run = any(len([t for t, _ in nodes[p]["children"] if t in nodes]) == 1
                      for p in incoming.get(pid, ()))
        if len(kids) == 1 and chain.get(pid, 1) >= knobs["chain_min"] and not mid_run:
            add("DE4", pid, f"head of a {chain[pid]}-deep single-child chain: "
                            "each level spends a click without offering a choice")
        # D3 near-duplicate siblings
        named = [(norm_label(l), t) for t, l in node["children"] if l]
        for i in range(len(named)):
            for j in range(i + 1, len(named)):
                (la, ta), (lb, tb) = named[i], named[j]
                if ta == tb or la == lb:
                    continue          # same target = C2/D2 already; D1 covers equal
                same_words = tokens(la) == tokens(lb)
                prefix = la.startswith(lb) or lb.startswith(la)
                # a trailing number is a deliberate series ("Episode 1" / "Episode
                # 2"), not confusability; collapse digits before comparing
                if re.sub(r"\d+", "#", la) == re.sub(r"\d+", "#", lb):
                    continue
                if same_words or prefix or edit_le_two(la, lb):
                    if len(min(la, lb, key=len)) >= 3:
                        add("D3", pid, f"sibling labels \"{la}\" and \"{lb}\" are "
                                       "near-identical: readers cannot separate "
                                       "them at a glance (tree-testing evidence)")
        # C2 multi-parent
        for t in set(kids):
            parents = sorted(set(incoming[t]))
            if len(parents) > 1:
                add("C2", t, "reachable from " + str(len(parents)) + " menus ("
                             + ", ".join(parents[:4]) + "); its click depth "
                             "depends on the path the reader took")

    for pid, target in sorted(label_missing):
        add("L1", pid, f"edge to {target} carries no nav label — ambiguity cannot "
                       "be reviewed and AT receives the raw path")
    for pid, target, label in sorted(verbose):
        add("L2", pid, f"label \"{norm_label(label)[:40]}\" is "
                       f"{len(label.strip())} chars, above {knobs['max_label_chars']}"
                       " (menu labels should be short and specific)")

    findings.sort(key=lambda f: (LAW_ORDER.index(f["law"]), f["doc"], f["message"]))
    return findings, depth, cyclic


def build_report(model, findings, depth, knobs):
    nodes = model["nodes"]
    by_law = {law: 0 for law in LAW_ORDER}
    for f in findings:
        by_law[f["law"]] += 1
    depths = [d for d in depth.values() if d is not None]
    labelled = sum(1 for n in nodes.values() for _t, l in n["children"] if l)
    total_edges = sum(len(n["children"]) for n in nodes.values())
    return {
        "schema": SCHEMA,
        "nav_root": model["nav_root"],
        "knobs": knobs,
        "counts": {
            "pages": len(nodes),
            "edges": total_edges,
            "roots": len(model["roots"]),
            "errors": sum(1 for f in findings if f["severity"] == "error"),
            "advisories": sum(1 for f in findings if f["severity"] == "advisory"),
        },
        "census": {
            "orphan_pages": by_law["O1"],
            "unreachable_pages": by_law["R1"],
            "max_click_depth": max(depths) if depths else 0,
            "median_click_depth": int(median(depths)) if depths else 0,
            "pages_beyond_three": sum(1 for d in depths if d > knobs["max_depth"]),
            "labelled_edges": labelled,
            "unlabelled_edges": total_edges - labelled,
        },
        "by_law": by_law,
        "findings": findings,
    }


def median(values):
    s = sorted(values)
    n = len(s)
    if not n:
        return 0
    mid = n // 2
    if n % 2:
        return s[mid]
    return (s[mid - 1] + s[mid]) / 2.0


# ---------------------------------------------------------------- output

def render_md(report):
    c, cns = report["counts"], report["census"]
    lines = [
        f"# Port nav-depth audit — {report['nav_root'] or '(unnamed tree)'}",
        "",
        f"{c['pages']} pages, {c['edges']} menu edges, {c['roots']} root(s) — "
        f"**{c['errors']} errors, {c['advisories']} advisories**",
        "",
        f"click depth: max {cns['max_click_depth']}, median {cns['median_click_depth']}, "
        f"{cns['pages_beyond_three']} beyond "
        f"{report['knobs']['max_depth']} (flag, not defect — NN/g 3-click rule is false)",
        f"labels: {cns['labelled_edges']} of {c['edges']} edges labelled",
        "",
        "|law|severity|count|",
        "|---|---|---|",
    ]
    for law in LAW_ORDER:
        if report["by_law"][law]:
            lines.append(f"| {law} {LAW_TEXT[law]} | {LAW_SEVERITY[law]} | "
                         f"{report['by_law'][law]} |")
    lines.append("")
    for law in LAW_ORDER:
        hits = [f for f in report["findings"] if f["law"] == law]
        if not hits:
            continue
        lines.append(f"## {law} — {LAW_TEXT[law]} ({len(hits)})")
        lines.append("")
        for f in hits:
            lines.append(f"- `{f['doc']}` — {f['message']}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".w372-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def run(argv=None):
    ap = argparse.ArgumentParser(
        prog="port_nav_depth_cli.py",
        description="audit a portfolio site-map JSON nav tree for orphans, "
                    "click depth and duplicate labels (offline, stdlib)")
    ap.add_argument("--file", required=True, help="site-map manifest JSON")
    ap.add_argument("--max-depth", type=int, default=3,
                    help="advisory click-depth flag (default 3)")
    ap.add_argument("--hard-max-depth", type=int, default=5,
                    help="error click-depth ceiling (default 5)")
    ap.add_argument("--max-fanout", type=int, default=8,
                    help="entries per menu before DE3 (default 8, 7±2)")
    ap.add_argument("--chain-min", type=int, default=4,
                    help="single-child chain length for DE4 (default 4)")
    ap.add_argument("--max-label-chars", type=int, default=16,
                    help="label length before L2 (default 16)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories alone exit 1")
    ap.add_argument("--json", action="store_true", help="report to stdout")
    ap.add_argument("--json-out", help="write the JSON report")
    ap.add_argument("--md-out", help="write the Markdown report")
    a = ap.parse_args(argv)

    knobs = {"max_depth": a.max_depth, "hard_max_depth": a.hard_max_depth,
             "max_fanout": a.max_fanout, "chain_min": a.chain_min,
             "max_label_chars": a.max_label_chars,
             "strict_advisories": bool(a.strict_advisories)}
    try:
        for name, val in (("max-depth", a.max_depth),
                          ("hard-max-depth", a.hard_max_depth),
                          ("max-fanout", a.max_fanout), ("chain-min", a.chain_min),
                          ("max-label-chars", a.max_label_chars)):
            if val < 1:
                raise InputError(f"--{name} must be >= 1")
        if a.hard_max_depth < a.max_depth:
            raise InputError("--hard-max-depth must be >= --max-depth")
        src = guard_path("--file", a.file)
        model = load_manifest(src)
    except InputError as exc:
        print(f"port_nav_depth_cli.py: input: {exc}", file=sys.stderr)
        return 2
    report = None
    try:
        findings, depth, _cyc = grade(model, knobs)
        report = build_report(model, findings, depth, knobs)
        text_json = json.dumps(report, indent=1, sort_keys=True) + "\n"
        text_md = render_md(report)
        for value in (text_json, text_md):
            guard_text("report", value)
    except Boundary as exc:
        print(f"port_nav_depth_cli.py: boundary: {exc}", file=sys.stderr)
        return 3

    if a.json_out:
        atomic_write(guard_path("--json-out", a.json_out), text_json)
    if a.md_out:
        atomic_write(guard_path("--md-out", a.md_out), text_md)
    if a.json:
        sys.stdout.write(text_json)

    errs = report["counts"]["errors"]
    advs = report["counts"]["advisories"]
    rc = 1 if errs or (advs and a.strict_advisories) else 0
    print(f"port_nav_depth_cli.py: {report['counts']['pages']} pages, "
          f"{errs} errors, {advs} advisories -> exit {rc}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    try:
        sys.exit(run())
    except Boundary as exc:
        print(f"port_nav_depth_cli.py: boundary: {exc}", file=sys.stderr)
        sys.exit(3)
