#!/usr/bin/env python3
"""portfolio_link_graph_cli.py — W475 internal-link GRAPH metrics analyzer.

Read-only, pure stdlib, deterministic, no network. Builds the directed graph
of every ``site/**/*.html`` page joined by live in-site ``href`` edges, then
runs the laws no link incumbent models:

G1 ``dead_target`` (error) — an in-site-class ``href`` (no scheme, not a bare
   fragment) whose resolved file does not exist. Resolution mirrors browser
   rules: ``/``-prefixed against the site root, otherwise against the page
   DIRECTORY; ``?query`` and ``#fragment`` are stripped before existence is
   checked; a percent-decoded fallback is tried (servers decode before
   hitting disk). A ``href`` resolving to a DIRECTORY is live only if the dir
   holds ``index.html`` (graphed as that page): this deploy is a raw Pages
   artifact with ``.nojekyll``, so ``/dir/`` holding only README.md 404s
   (live-probed 2026-12-28) — such links are G1; README-neighbours are
   counted in ``dir_readme_no_index_census`` as a portability lens.
G2 ``orphan_page`` (error) — an HTML page NOT REACHABLE from the entry by any
   path of live in-site edges (BFS over ``out_edges``). This is the strict
   superset of zero-inbound: it also catches mutual-island pages (x↔y) that
   each have an inbound edge but none from the crawlable component, which
   Google cannot discover from a seed. Dead targets (G1) contribute no edge.
   The entry page is exempt (it is the seed by definition).
G3 ``sink_page`` (warn) — a REACHABLE page with zero live outbound internal
   edges: the visitor's only forward move is browser back.
G4 ``single_source_page`` (warn) — a page whose live in-degree is exactly 1:
   one edge deletion silently creates a G2 orphan (reachability fragility,
   distinct from W318's zero-inbound law).
G5 ``deep_page`` (warn) — BFS click depth from the entry exceeds
   ``--max-depth`` (default 3, the 3-click crawl budget rule of thumb).

Deliberate divergence (stated, not hidden): W247
``scripts/check_link_anchor_graph.py`` owns file/fragment/escape breakage
laws and prints an unreached-pages LIST as an rc-neutral census; W318
``tools/check_link_anchors.py`` gates zero-inbound as ``orphan_page``.
Neither computes depth, in/out-degree classes, sinks, single-source
fragility, or weak components. This CLI re-derives dead targets ONLY to
purge them from edge weight (a dead href is not a crawl path) and its G2
count must agree with W247's live orphan census — pinned as a seam check.

Exit codes: ``0`` clean (warns allowed) · ``1`` G1/G2 errors, or G3/G4/G5
warns under ``--strict`` · ``2`` usage/IO (missing root, bad entry).

JSON schema: ``l3-portfolio/link-graph-audit/v1`` with keys schema,
site_root, entry, max_depth, stats, findings, pages. Findings rows carry
law/page/target/detail, sorted by (law, page, target) — byte-stable.

Usage::

    python3 scripts/portfolio_link_graph_cli.py                    # MD report
    python3 scripts/portfolio_link_graph_cli.py --json
    python3 scripts/portfolio_link_graph_cli.py --out reports/link-graph.md
    python3 scripts/portfolio_link_graph_cli.py --site-root site --entry index.html --max-depth 3
"""
from __future__ import annotations

import argparse
import json
import posixpath
import sys
from collections import deque
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/link-graph-audit/v1"
SKIP_SCHEMES = {"http", "https", "mailto", "tel", "data", "javascript", "ftp"}
HTML_SUFFIXES = {".html", ".htm"}
LAW_SEVERITY = {
    "G1_dead_target": "error",
    "G2_orphan_page": "error",
    "G3_sink_page": "warn",
    "G4_single_source_page": "warn",
    "G5_deep_page": "warn",
}


class HrefCollector(HTMLParser):
    """Collect (attr, value) for every element that can carry an href."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in ("a", "link", "area", "base"):
            return
        for name, value in attrs:
            if name in ("href", "xlink:href") and value:
                self.refs.append((f"{tag}.{name}", value))


def is_page(path: str) -> bool:
    return posixpath.splitext(path)[1].lower() in HTML_SUFFIXES


def classify_ref(value: str) -> str:
    """form of an href value: external|fragment|file."""
    split = urlsplit(value.strip())
    if split.scheme.lower() in SKIP_SCHEMES:
        return "external"
    if not value.strip() or value.strip().startswith("#"):
        return "fragment"
    if split.scheme:  # unknown scheme, e.g. whale:// — not a file we resolve
        return "external"
    return "file"


@dataclass
class Audit:
    site_root: Path
    entry: str
    max_depth: int
    pages: list[str] = field(default_factory=list)          # posix rel, sorted
    out_edges: dict[str, set[str]] = field(default_factory=dict)
    in_edges: dict[str, set[str]] = field(default_factory=dict)
    findings: list[dict[str, str]] = field(default_factory=list)
    ref_forms: dict[str, int] = field(default_factory=dict)
    dead_total: int = 0
    escaped: int = 0
    depth: dict[str, int] = field(default_factory=dict)
    orphans: int = 0
    components: int = 0
    dir_readme_no_index: int = 0

    def add(self, law: str, page: str, target: str, detail: str) -> None:
        self.findings.append({"law": law, "page": page, "target": target, "detail": detail})

    # ---- graph build -----------------------------------------------------
    def scan(self) -> int:
        for rel in self.pages:
            page = self.site_root / rel
            try:
                text = page.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:  # pragma: no cover - unreadable file
                self.add("G1_dead_target", rel, str(exc), "unreadable page")
                continue
            collector = HrefCollector()
            try:
                collector.feed(text)
            except Exception:  # malformed HTML — stdlib parser is forgiving, stay safe
                pass
            for attr, raw in collector.refs:
                form = classify_ref(raw)
                key = f"{attr}:{'ext' if form == 'external' else form}"
                self.ref_forms[key] = self.ref_forms.get(key, 0) + 1
                if form != "file":
                    continue
                target, kind = self.resolve(rel, raw)
                if kind == "escape":
                    self.escaped += 1  # root-escape is W247 L2's law, census only here
                    continue
                if kind == "dead":
                    self.dead_total += 1
                    extra = ""
                    if target and (self.site_root / target).is_dir():
                        extra = " [dir without index.html — 404 on Pages]"
                    self.add("G1_dead_target", rel, raw,
                             f"resolved to non-existent file ({attr}){extra}")
                    continue
                if target == rel:
                    continue  # self-edge excluded from degree (W318 parity)
                if not is_page(target):
                    continue  # live file edge (css/pdf/png) — dead-check done, no graph edge
                self.out_edges.setdefault(rel, set()).add(target)
                self.in_edges.setdefault(target, set()).add(rel)
        return 0

    def resolve(self, page_rel: str, raw: str) -> tuple[str | None, str]:
        """(rel_target, kind) under browser resolution rules.

        kind: live | escape | dead | empty. A directory is live only via its
        index.html: the Pages deploy serves the Actions artifact as RAW files
        (.nojekyll committed, no jekyll-readme-index), so /dir/ with only a
        README.md 404s — live-probed 2026-12-28. Such dirs are G1; the
        README-neighbour count is a census (portability lens).
        """
        value = raw.strip()
        split = urlsplit(value)
        path = split.path or ""
        if not path:
            return None, "empty"  # "?q" or "#f" forms already routed elsewhere
        if path.startswith("/"):
            rel = posixpath.normpath(path.lstrip("/"))
        else:
            rel = posixpath.normpath(posixpath.join(posixpath.dirname(page_rel), path))
        if rel in {".", ".."} or rel.startswith("../"):
            return None, "escape"
        candidate = self.site_root / rel
        if candidate.is_dir():
            idx = candidate / "index.html"
            if idx.is_file():
                return posixpath.join(rel, "index.html"), "live"
            # No index.html => the dir URL 404s on THIS deploy. pages.yml uses
            # actions/upload-pages-artifact with site/.nojekyll, i.e. a raw
            # file server: no jekyll-readme-index plugin, no autoindex.
            # Live-probed 2026-12-28: https://jhendersonphd.github.io/
            # ai-eval-portfolio/oss-tools/agent-zombie-trace/ -> HTTP 404.
            # A sibling README.md renders only in GitHub's repo UI, never at
            # the Pages URL — census it (portability lens), still G1.
            if (candidate / "README.md").is_file():
                self.dir_readme_no_index += 1
            return rel, "dead"
        exists = candidate.is_file()
        if not exists:
            if path.startswith("/"):
                dec = posixpath.normpath(unquote(path).lstrip("/"))
            else:
                dec = posixpath.normpath(
                    posixpath.join(posixpath.dirname(page_rel), unquote(path))
                )
            if (self.site_root / dec).is_file():
                rel, exists = dec, True
        return (rel, "live") if exists else (rel, "dead")

    # ---- reachability + laws --------------------------------------------
    def analyse(self) -> None:
        for rel in self.pages:
            self.out_edges.setdefault(rel, set())
            self.in_edges.setdefault(rel, set())
        depth: dict[str, int] = {}
        if self.entry not in self.pages:
            self.add("G1_dead_target", self.entry, self.entry, "entry page not found in site")
            return
        depth[self.entry] = 0
        queue = deque([self.entry])
        while queue:
            node = queue.popleft()
            for nxt in sorted(self.out_edges[node]):
                if nxt not in depth:
                    depth[nxt] = depth[node] + 1
                    queue.append(nxt)
        reachable = set(depth)
        orphans = 0
        for rel in self.pages:
            indeg = len(self.in_edges[rel])
            if rel not in reachable:
                orphans += 1
                why = "zero live inbound" if indeg == 0 else "inbound only from unreachable pages"
                self.add("G2_orphan_page", rel, "", f"unreachable from entry: {why}")
            if rel in reachable and rel != self.entry:
                if len(self.out_edges[rel]) == 0:
                    self.add("G3_sink_page", rel, "", "reachable dead-end: zero live internal outbound links")
                if indeg == 1:
                    src = next(iter(self.in_edges[rel]))
                    self.add("G4_single_source_page", rel, src, "sole inbound edge; deleting it orphans the page")
                if depth[rel] > self.max_depth:
                    self.add("G5_deep_page", rel, "", f"click depth {depth[rel]} > max {self.max_depth}")
        self.depth = depth
        self.orphans = orphans
        # weakly-connected component census over live edges
        adj: dict[str, set[str]] = {p: set() for p in self.pages}
        for a, outs in self.out_edges.items():
            for b in outs:
                adj[a].add(b)
                adj[b].add(a)
        seen: set[str] = set()
        comps = 0
        for p in self.pages:
            if p in seen:
                continue
            comps += 1
            seen.add(p)
            stack = [p]
            while stack:
                for nxt in adj[stack.pop()]:
                    if nxt not in seen:
                        seen.add(nxt)
                        stack.append(nxt)
        self.components = comps

    # ---- payload ---------------------------------------------------------
    def build_payload(self) -> dict[str, Any]:
        depth_hist: dict[str, int] = {}
        for d in self.depth.values():
            key = str(d) if d <= 6 else "7+"
            depth_hist[key] = depth_hist.get(key, 0) + 1
        top_in = sorted(self.pages, key=lambda p: (-len(self.in_edges[p]), p))[:5]
        top_out = sorted(self.pages, key=lambda p: (-len(self.out_edges[p]), p))[:5]
        law_counts = {law: 0 for law in LAW_SEVERITY}
        for f in self.findings:
            law_counts[f["law"]] += 1
        self.findings.sort(key=lambda f: (f["law"], f["page"], f["target"]))
        return {
            "schema": SCHEMA,
            "site_root": str(self.site_root),
            "entry": self.entry,
            "max_depth": self.max_depth,
            "stats": {
                "pages": len(self.pages),
                "live_edges": sum(len(v) for v in self.out_edges.values()),
                "dead_targets": self.dead_total,
                "root_escape_census": self.escaped,
                "dir_readme_no_index_census": self.dir_readme_no_index,
                "ref_forms": dict(sorted(self.ref_forms.items())),
                "law_counts": law_counts,
                "reachable": len(self.depth),
                "orphans": getattr(self, "orphans", 0),
                "components": getattr(self, "components", 0),
                "depth_histogram": dict(sorted(depth_hist.items())),
                "top_inbound": [{"page": p, "in": len(self.in_edges[p])} for p in top_in],
                "top_outbound": [{"page": p, "out": len(self.out_edges[p])} for p in top_out],
            },
            "findings": self.findings,
            "pages": {p: self.depth.get(p) for p in self.pages},
        }


def load(site_root: Path, entry: str, max_depth: int) -> tuple[Audit | None, str | None]:
    if not site_root.is_dir():
        return None, f"site root not found: {site_root}"
    if max_depth < 1:
        return None, "max-depth must be >= 1"
    pages = sorted(
        p.relative_to(site_root).as_posix() for p in site_root.rglob("*.html") if "_build" not in p.parts
    )
    if not pages:
        return None, f"no html pages under {site_root}"
    audit = Audit(site_root=site_root, entry=entry, max_depth=max_depth, pages=pages)
    audit.scan()
    audit.analyse()
    return audit, None


def render_md(payload: dict[str, Any]) -> str:
    st = payload["stats"]
    lines = [
        "# Portfolio link graph audit",
        "",
        f"- site_root: `{payload['site_root']}`  entry: `{payload['entry']}`  max_depth: {payload['max_depth']}",
        f"- pages {st['pages']} · live_edges {st['live_edges']} · dead_targets {st['dead_targets']}"
        f" · orphans {st['orphans']} · components {st['components']} · reachable {st['reachable']}",
        f"- depth_histogram: {json.dumps(st['depth_histogram'])}",
        f"- law_counts: {json.dumps(st['law_counts'])}",
        "",
        "## Findings",
        "",
    ]
    if not payload["findings"]:
        lines.append("none")
    for f in payload["findings"]:
        lines.append(f"- **{f['law']}** `{f['page']}` → `{f['target'] or '—'}` — {f['detail']}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site-root", type=Path, default=Path("site"))
    ap.add_argument("--entry", default="index.html")
    ap.add_argument("--max-depth", type=int, default=3)
    ap.add_argument("--json", action="store_true", help="emit JSON payload instead of MD")
    ap.add_argument("--out", type=Path, help="write report to file")
    ap.add_argument("--strict", action="store_true", help="warns also fail rc")
    args = ap.parse_args(argv)
    audit, err = load(args.site_root, args.entry, args.max_depth)
    if err:
        print(err, file=sys.stderr)
        return 2
    payload = audit.build_payload()
    text = json.dumps(payload, indent=1, ensure_ascii=False, sort_keys=True) if args.json else render_md(payload)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    errors = any(LAW_SEVERITY[f["law"]] == "error" for f in payload["findings"])
    warns = any(LAW_SEVERITY[f["law"]] == "warn" for f in payload["findings"])
    return 1 if (errors or (args.strict and warns)) else 0


if __name__ == "__main__":
    raise SystemExit(main())
