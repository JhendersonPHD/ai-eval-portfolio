#!/usr/bin/env python3
"""internal_anchor_depth_cli.py — internal ANCHOR click-depth audit (HTML -> Markdown).

Wave 265 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
Deep Dive pages are being re-authored one by one, and each new explainer is a
new page that has to be reachable from index.html in few clicks. This CLI is
the per-page click-depth table that re-author pass is measured against.)

SCOPE / DIVERGENCE (overlap measured 2026-12-24, stated so no law is
double-owned):
  * ``scripts/check_link_anchor_graph.py`` (W247) owns broken_file /
    root_escape / broken_fragment over SIX attrs, and carries a REACHABILITY
    census — but it emits only the orphan LIST, rc-neutral, with no depth
    number, no per-page table and no inbound-edge count. It does not measure
    how many clicks a page is from the entry.
  * ``tools/check_link_anchors.py`` (W318) owns dir-index / heading-anchor /
    zero-inbound orphan_page violations over ``href`` only — again no depth.
  * ``scripts/check_internal_links.py`` (W282) resolves file refs; no graph.
  * ``scripts/check_heading_skip_links.py`` owns skip-link markup, not graph.
  THIS CLI owns the click-depth METRIC itself: BFS distance in clicks from the
  entry page over local ``<a href>`` edges, the per-page depth + inbound-edge
  table, the depth histogram, and the D1 depth ceiling. It performs NO
  fragment validation, NO asset resolution and NO orphan exit-code gating —
  an unreachable page is an advisory here (A1) precisely because W247 already
  documents that some pages are deliberate standalone entry points.

GUIDANCE (cited, not invented): click depth is the number of clicks from the
homepage; pages many clicks deep receive less crawl attention and accumulate
less internal authority, and "keep important pages within 3 clicks" is a
widely adopted best practice rather than an official Google rule
(anicca.co.uk/resources-guides/ecommerce-techical-seo-guide/,
fragments-studio.com/en/blog/post/seo-geo-checklist-strategy-2026). --max-depth
therefore defaults to 3 and is a policy knob, not a law of the web.

EDGE MODEL (every decision stated):
  * Only ``<a href>`` values are edges. ``<link>``, ``<area>``, ``<form
    action>``, ``src``/``poster`` are assets/navigation chrome, not clicks a
    reader makes through the content graph, and W247/W282 already own them.
  * HTML comments are stripped before extraction (a commented-out nav is not
    a live edge).
  * ``#fragment``-only hrefs are same-page: no edge (counted in the census).
  * ``?query`` and ``#fragment`` are stripped from the path before resolution
    (browser resolution order), so ``foo.html#x`` is an edge to ``foo.html``.
  * ``mailto:``/``tel:``/``javascript:``/``data:``/``http(s)://``/``//host``
    are skipped and counted by class; an absolute URL on the site's own host
    is NOT special-cased (the corpus is a filesystem tree, and no live page
    uses absolute self-links — the skipped census shows the count).
  * Relative hrefs resolve against the page's own directory; ``/``-prefixed
    hrefs resolve against the root; ``/dir/`` and ``/dir`` map to
    ``dir/index.html``; a percent-decoded retry follows W247's law that an
    HTTP server decodes ``%20`` before hitting the filesystem.
  * A resolved target that escapes the root, or is not an ``.html`` file
    inside the audited corpus, is NOT an edge (counted as skipped, never a
    finding — broken targets are W247's L1/L2).
  * Duplicate edges from one page to one target collapse to one edge, but the
    inbound count keeps the raw occurrence total (a page linked 12 times from
    the hub is not the same as one linked once).

LAWS
----
D1 depth_exceeded      a reachable page whose BFS depth exceeds --max-depth
                       (default 3). rc-affecting.
A1 orphan_page         an in-corpus HTML page no anchor path from the entry
                       reaches. ADVISORY (rc-neutral) — deliberate standalone
                       entry points exist; W247 owns that judgement.
A2 no_inbound_edges    a reachable page whose only inbound edge is the BFS
                       tree edge from a page that links it exactly once.
                       ADVISORY (thin authority).
A3 external_link       census of skipped non-local anchors by class.
                       ADVISORY (rc-neutral, informational).
Exit: 0 clean · 1 findings (or advisories with --strict-advisories) ·
2 InputLaw (--repo/--root not a dir, --entry missing or not HTML, zero pages
selected). Read-only apart from --md-out/--json-out. No network, no browser,
no third-party parser, no wall clock: output is sorted, so two runs are
byte-identical.

Usage::

    python3 scripts/internal_anchor_depth_cli.py
    python3 scripts/internal_anchor_depth_cli.py --json
    python3 scripts/internal_anchor_depth_cli.py --entry index.html --max-depth 2
    python3 scripts/internal_anchor_depth_cli.py --root site --md-out reports/x.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
from urllib.parse import unquote

REPO = Path(__file__).resolve().parent.parent
OUT_SCHEMA = "l3-portfolio/internal-anchor-depth/v1"
DEFAULT_ROOT = "site"
DEFAULT_ENTRY = "index.html"
MAX_DEPTH_DEFAULT = 3

_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
# (?<![\w-]) boundary so data-href / xhref never match (W100 lesson).
_ANCHOR_RE = re.compile(
    r"""<a\b[^>]*?(?<![\w-])href\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""",
    re.I | re.S,
)
_SKIP_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("data:", "data"),
    ("mailto:", "mailto"),
    ("tel:", "tel"),
    ("javascript:", "javascript"),
    ("http://", "http"),
    ("https://", "https"),
    ("//", "protocol-relative"),
)


def _rel(p: Path, base: Path) -> str:
    try:
        return p.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def classify(value: str) -> str:
    """Skip-class label for a raw href, or ``"local"`` / ``"self"``."""
    v = value.strip()
    if not v:
        return "empty"
    low = v.lower()
    if low.startswith("#"):
        return "self"
    for prefix, label in _SKIP_PREFIXES:
        if low.startswith(prefix):
            return label
    if "'" in v and "+" in v:
        return "js-expression"  # W222 inline-script concat law (W247 precedent)
    return "local"


def strip_suffix(value: str) -> str:
    """Path part only: ``?query`` and ``#fragment`` removed (browser order)."""
    v = value.strip()
    if "#" in v:
        v = v.split("#", 1)[0]
    if "?" in v:
        v = v.split("?", 1)[0]
    return v


def iter_anchors(text: str):
    """Yield ``(line, raw_href)`` in document order, comments stripped."""
    stripped = _COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)
    for m in _ANCHOR_RE.finditer(stripped):
        value = m.group(1)
        if value is None:
            value = m.group(2) if m.group(2) is not None else (m.group(3) or "")
        line = stripped.count("\n", 0, m.start()) + 1
        yield line, value


def resolve(path_part: str, page: Path, root: Path) -> Optional[Path]:
    """Filesystem target for a local href, or None when it escapes the root.

    Tries the raw value then its percent-decoded form (W247 law). A directory
    target maps to its ``index.html``; a bare ``/`` maps to the root index.
    """
    if not path_part:
        return None
    for cand in (path_part, unquote(path_part)):
        if not cand:
            continue
        base = root if cand.startswith("/") else page.parent
        try:
            target = (base / cand.lstrip("/")).resolve()
        except (OSError, ValueError):
            continue
        try:
            target.relative_to(root.resolve())
        except ValueError:
            continue
        if target.is_dir():
            target = target / "index.html"
        if target.is_file():
            return target
    return None


def build_graph(files: List[Path], root: Path):
    """Return ``(edges, skipped)``.

    ``edges[page_rel]`` is the sorted list of distinct in-corpus HTML targets
    (as root-relative posix paths); ``skipped`` counts every non-edge anchor by
    class plus ``escaped_root`` / ``not_in_corpus`` / ``non_html``.
    """
    corpus: Set[str] = {_rel(p, root) for p in files}
    edges: Dict[str, List[str]] = {}
    inbound_raw: Dict[str, int] = {c: 0 for c in corpus}
    skipped: Dict[str, int] = {}
    for page in files:
        src = _rel(page, root)
        targets: Set[str] = set()
        text = page.read_text(encoding="utf-8", errors="replace")
        for _line, raw in iter_anchors(text):
            kind = classify(raw)
            if kind in ("empty", "self"):
                skipped[kind] = skipped.get(kind, 0) + 1
                continue
            if kind != "local":
                skipped[kind] = skipped.get(kind, 0) + 1
                continue
            target = resolve(strip_suffix(raw), page, root)
            if target is None:
                skipped["unresolved_or_escaped"] = (
                    skipped.get("unresolved_or_escaped", 0) + 1)
                continue
            tgt = _rel(target, root)
            if tgt not in corpus:
                skipped["not_in_corpus"] = skipped.get("not_in_corpus", 0) + 1
                continue
            if tgt == src:
                skipped["self_target"] = skipped.get("self_target", 0) + 1
                continue
            if not tgt.endswith(".html"):
                skipped["non_html"] = skipped.get("non_html", 0) + 1
                continue
            targets.add(tgt)
            inbound_raw[tgt] = inbound_raw.get(tgt, 0) + 1
        edges[src] = sorted(targets)
    return edges, skipped, inbound_raw


def bfs_depths(edges: Dict[str, List[str]], entry: str) -> Dict[str, int]:
    """Shortest click distance from ``entry`` over the anchor edges."""
    depths: Dict[str, int] = {entry: 0}
    queue = deque([entry])
    while queue:
        node = queue.popleft()
        for tgt in edges.get(node, ()):
            if tgt not in depths:
                depths[tgt] = depths[node] + 1
                queue.append(tgt)
    return depths


def select_pages(root: Path) -> List[Path]:
    return sorted(p for p in root.rglob("*.html") if p.is_file())


def render_md(payload: Dict) -> str:
    c = payload["census"]
    out: List[str] = []
    out.append("# Internal anchor click-depth audit\n")
    out.append("Schema `%s` · root `%s` · entry `%s` · max depth %d\n"
               % (payload["schema"], payload["root"], payload["entry"],
                  payload["max_depth"]))
    out.append("## Census\n")
    out.append("| metric | value |")
    out.append("|---|---|")
    out.append("| pages in corpus | %d |" % c["pages"])
    out.append("| reachable from entry | %d |" % c["reachable"])
    out.append("| orphans (advisory) | %d |" % c["orphans"])
    out.append("| distinct anchor edges | %d |" % c["edges"])
    out.append("| max observed depth | %d |" % c["max_depth_observed"])
    out.append("| findings | %d |" % c["findings"])
    out.append("| advisories | %d |" % c["advisories"])
    out.append("")
    out.append("## Depth histogram\n")
    out.append("| depth | pages |")
    out.append("|---|---|")
    for depth in sorted(payload["histogram"],
                        key=lambda k: (k == "unreachable", k.zfill(4))):
        out.append("| %s | %d |" % (depth, payload["histogram"][depth]))
    out.append("")
    out.append("## Pages by depth\n")
    out.append("| depth | page | inbound anchors | out edges |")
    out.append("|---|---|---|---|")
    for row in payload["pages"]:
        out.append("| %s | `%s` | %d | %d |"
                   % ("-" if row["depth"] is None else row["depth"],
                      row["page"], row["inbound"], row["out_edges"]))
    out.append("")
    out.append("## Findings\n")
    if payload["findings"]:
        for f in payload["findings"]:
            out.append("* **%s** `%s` — %s" % (f["rule"], f["page"], f["detail"]))
    else:
        out.append("None.")
    out.append("")
    out.append("## Advisories\n")
    if payload["advisories"]:
        for f in payload["advisories"]:
            out.append("* **%s** `%s` — %s" % (f["rule"], f["page"], f["detail"]))
    else:
        out.append("None.")
    out.append("")
    out.append("## Skipped anchors by class\n")
    if payload["skipped"]:
        out.append("| class | count |")
        out.append("|---|---|")
        for k in sorted(payload["skipped"]):
            out.append("| %s | %d |" % (k, payload["skipped"][k]))
    else:
        out.append("None.")
    out.append("")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--root", default=DEFAULT_ROOT,
                    help="directory swept for *.html (default: site)")
    ap.add_argument("--entry", default=DEFAULT_ENTRY,
                    help="entry page, relative to --root (default: index.html)")
    ap.add_argument("--max-depth", type=int, default=MAX_DEPTH_DEFAULT)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)

    repo = Path(args.repo)
    if not repo.is_dir():
        print("INPUT-LAW: repo root is not a directory: %s" % repo,
              file=sys.stderr)
        return 2
    root = Path(args.root)
    if not root.is_absolute():
        root = repo / root
    if not root.is_dir():
        print("INPUT-LAW: --root is not a directory: %s" % root,
              file=sys.stderr)
        return 2
    if args.max_depth < 0:
        print("INPUT-LAW: --max-depth must be >= 0: %d" % args.max_depth,
              file=sys.stderr)
        return 2
    files = select_pages(root)
    if not files:
        print("INPUT-LAW: zero HTML pages under %s" % root, file=sys.stderr)
        return 2
    entry = args.entry.lstrip("/")
    if entry not in {_rel(p, root) for p in files}:
        print("INPUT-LAW: --entry not an HTML page in the corpus: %s" % entry,
              file=sys.stderr)
        return 2

    edges, skipped, inbound_raw = build_graph(files, root)
    depths = bfs_depths(edges, entry)

    rows: List[Dict] = []
    findings: List[Dict[str, str]] = []
    advisories: List[Dict[str, str]] = []
    for page in sorted(_rel(p, root) for p in files):
        depth = depths.get(page)
        inbound = inbound_raw.get(page, 0)
        rows.append({
            "page": page,
            "depth": depth,
            "inbound": inbound,
            "out_edges": len(edges.get(page, [])),
        })
        if depth is None:
            advisories.append({
                "rule": "A1 orphan_page",
                "page": page,
                "detail": "no <a href> path from %s reaches this page" % entry,
            })
            continue
        if depth > args.max_depth:
            findings.append({
                "rule": "D1 depth_exceeded",
                "page": page,
                "detail": "depth %d > --max-depth %d" % (depth, args.max_depth),
            })
        if depth > 0 and inbound <= 1:
            advisories.append({
                "rule": "A2 no_inbound_edges",
                "page": page,
                "detail": "single inbound anchor (thin internal authority)",
            })
    for kind in sorted(skipped):
        advisories.append({
            "rule": "A3 external_link",
            "page": "-",
            "detail": "%s anchors skipped: %d" % (kind, skipped[kind]),
        })

    rows.sort(key=lambda r: (r["depth"] is None, r["depth"] or 0, r["page"]))
    findings.sort(key=lambda f: (f["rule"], f["page"], f["detail"]))
    advisories.sort(key=lambda f: (f["rule"], f["page"], f["detail"]))
    histogram: Dict[str, int] = {}
    for r in rows:
        key = "unreachable" if r["depth"] is None else str(r["depth"])
        histogram[key] = histogram.get(key, 0) + 1
    observed = [r["depth"] for r in rows if r["depth"] is not None]

    payload = {
        "schema": OUT_SCHEMA,
        "root": _rel(root, repo),
        "entry": entry,
        "max_depth": args.max_depth,
        "census": {
            "pages": len(rows),
            "reachable": len(observed),
            "orphans": len(rows) - len(observed),
            "edges": sum(len(v) for v in edges.values()),
            "max_depth_observed": max(observed) if observed else 0,
            "findings": len(findings),
            "advisories": len(advisories),
        },
        "histogram": histogram,
        "pages": rows,
        "findings": findings,
        "advisories": advisories,
        "skipped": dict(sorted(skipped.items())),
    }
    md = render_md(payload)
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        sys.stdout.write(md)
    if findings:
        return 1
    if advisories and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
