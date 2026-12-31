#!/usr/bin/env python3
"""portfolio_canonical_link_cli.py — canonical link GRAPH & parity audit (HTML -> MD).

Wave 384 of neon_1_ci_portfolio (mm4_ci_portfolio), 2026-12-26. Read-only,
pure-stdlib, offline, no clock: byte-deterministic output for identical input.

WHAT THIS ASKS THAT NO SIBLING ASKS. Every existing canonical tool reads the
canonical tag as a FLAT, single-hop property of one page:

  * scripts/canonical_url_audit_cli.py (W264)   K1-K7: presence, https,
    multiplicity, cross-page COLLISION (two pages claiming the same normalised
    string), target FILE existence under roots, query/fragment contamination.
    It never follows the edge it found: A -> B -> C passes K6 because B exists,
    and nothing says the consolidation is a two-hop chain.
  * tools/check_canonical_hreflang.py (W368)    C1-C3 presence, S1 trailing-slash
    MINORITY-variant census over ALL internal references (anchors too; a 50/50
    split is a tie, not a finding), H1-H4 hreflang symmetry. Never terminal-
    aware: slash parity is measured per referenced path, not per consolidation
    TARGET — a page announcing its terminal with the wrong slash variant is
    invisible there because the anchor census averages it away.
  * scripts/check_canonical_https_consistency.py (W210) cross-CHANNEL identity
    (canonical vs og:url vs sitemap vs feed) for ONE logical path. Never walks
    canonical -> target -> target's own canonical.
  * scripts/check_robots_canonical.py (W342)   robots.txt lines + canonical HOST.
  * scripts/check_seo_meta.py (W253), scripts/check_og_canonical_parity.py
    (W327)  presence / og:url pair only.

The unowned failure mode is the one that produces Google's "Alternate page with
proper canonical tag" GSC status: a page canonicalising to a page that ITSELF
canonicalises onward (A -> B -> C), or a cycle where consolidation never
terminates. The crawler has to hop; Google may ignore the chain; the signal
splits. Sources (search_hub --mode web, 2026-12-26):
  https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
      (specify the canonical directly; conflicting methods are an anti-pattern)
  https://www.canonicaltag.com/canonical-pointing-to-non-canonical-url/
      (canonical -> page whose own canonical points elsewhere / 404)
  https://12amagency.com/blog/how-to-solve-alternate-page-with-proper-canonical-tag-in-google-search-console/
      (multi-hop chains are the #1 cause of the GSC status)
  https://developers.google.com/search/blog/2010/04/to-slash-or-not-to-slash.html
      ("/x" and "/x/" are two distinct resources — cite reused from W210)

LAWS (all rc-affecting):
  G1  canonical_chain         following canonical edges from this page needs
                              >= 2 hops to reach a node that stops deferring
                              (terminal = self-canonical, no canonical,
                              external or dangling declaration). Re-point the
                              page directly at the terminal.
  G2  canonical_loop          >= 2 DISTINCT pages whose canonical edges cycle
                              (A -> B -> A); consolidation never terminates.
                              A self-referential canonical is NOT a loop.
  G3  canonical_dangling      an in-host canonical resolves to NO page in the
                              corpus (resolution = exact serving-key match,
                              then slash-insensitive UNIQUE match; directory
                              URL semantics, so dir/index.html is found at
                              both /dir/ and, uniquely, /dir). Differs from
                              W264 K6, which probes FILE existence under roots
                              and therefore reports nested-index targets this
                              walker resolves.
  G4  terminal_form_mismatch  a resolved edge whose DECLARED normalised URL
                              is not byte-identical to the TARGET PAGE's
                              serving key — the trailing-slash / form split
                              ("/x" vs "/x/"). Slash is resource identity
                              (Search Central 2010), so announcing a terminal
                              with the wrong variant consolidates signal to a
                              DIFFERENT resource. Query/fragment are dropped
                              on both sides; their presence is W264 K7's law.

CENSUS (exact keys): pages_total, pages_with_canonical, pages_multi_canonical,
edges_internal, edges_relative, edges_external, edges_dangling, terminals,
chain_pages, loop_cycles, mismatch_groups, max_chain_depth, findings.
Presence / https / multiplicity / own-path / query-contamination / host-policy
(W264 K1-K3/K5/K7, W368 C1-C3, W342 R3) are COUNTED, never re-fired: a
multi-canonical page uses its FIRST tag (what Google reads) and joins
pages_multi_canonical.

Edge model: only <link rel="canonical"> is an edge. Comments stripped before
tag matching (W222 convention); rel is token-split so rel="alternate canonical"
counts (W264 law); attribute names/values case-insensitive. For RESOLUTION the
query and fragment are dropped (K7 owns flagging them); the host-anchored
display string keeps the query. A relative or protocol-relative canonical is
resolved against the page's serving key (urljoin), so /x, ../x and //host/x all
walk. Directory serving semantics: index.html maps to its DIRECTORY URL —
root index.html -> base itself, dir/index.html -> base + "dir/" — the same
expected-URL model W264 adopted after its own correction, so no false G4 fires
at static-host directory URLs.

Output: Markdown to stdout (or --out file), optional --json-out payload,
--format json for machine consumption. Rows, findings and by_law are fully
sorted, so two runs on one corpus are byte-identical.
Exit codes: 0 no findings, 1 findings, 2 InputLaw (--repo not a directory, a
named path that does not exist, --root that is not a directory, or zero pages
selected).

Usage:
  python3 tools/portfolio_canonical_link_cli.py                  # audit site/
  python3 tools/portfolio_canonical_link_cli.py --format json
  python3 tools/portfolio_canonical_link_cli.py --root fixtures --base /fix/
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import OrderedDict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

TOOLS_DIR = Path(__file__).resolve().parent
REPO_DEFAULT = TOOLS_DIR.parent

SCHEMA = "l3-portfolio/canonical-link-graph/v1"
DEFAULT_HOST = "jonathonhendersonphd.com"
DEFAULT_BASE = "https://jonathonhendersonphd.com/"
SKIP_DIRS = {"__pycache__", "node_modules", ".git", ".venv", "venv"}
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


# --------------------------------------------------------------------------
# normalisation (no clock, no env)
# --------------------------------------------------------------------------

def strip_comments(text: str) -> str:
    return _COMMENT_RE.sub("", text)


def norm_url(raw: str) -> str:
    """Host-facing form: scheme+host lowercased, default port dropped,
    fragment dropped, query preserved. Relative strings pass through."""
    if not raw:
        return raw
    parts = urlsplit(raw)
    if not parts.scheme and not parts.netloc:
        return raw
    scheme = parts.scheme.lower()
    host = parts.netloc.lower()
    if (scheme == "https" and host.endswith(":443")) or (
        scheme == "http" and host.endswith(":80")
    ):
        host = host.rsplit(":", 1)[0]
    out = "%s://%s%s" % (scheme, host, parts.path or "/")
    if parts.query:
        out += "?" + parts.query
    return out


def norm_key(url: str) -> str:
    """Resolution form of norm_url: query dropped too. '' stays ''."""
    if not url:
        return url
    parts = urlsplit(url)
    if not parts.scheme:
        return url
    return "%s://%s%s" % (parts.scheme, parts.netloc, parts.path or "/")


def slash_insensitive(url: str) -> str:
    """norm_key with a non-root path's trailing slash removed."""
    k = norm_key(url)
    i = k.find("://")
    if i < 0:
        return k
    head, rest = k[: i + 3], k[i + 3 :]
    p = rest.find("/")
    if p < 0:
        return k
    path = rest[p:]
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/") or "/"
    return head + rest[:p] + path


# --------------------------------------------------------------------------
# page model
# --------------------------------------------------------------------------

class _CanonicalCollector(HTMLParser):
    """Collect the canonical tags on a page (first one wins, per Google)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.canonicals = []  # (href_or_None, line)

    def handle_starttag(self, tag, attrs):
        if tag != "link":
            return
        a = {k.lower(): (v or "") for k, v in attrs}
        if "canonical" in (a.get("rel") or "").lower().split():
            self.canonicals.append((a.get("href"), self.getpos()[0]))


class Page:
    __slots__ = ("name", "key", "raw", "line", "n_tags")

    def __init__(self, name, key, raw, line, n_tags):
        self.name = name    # display path relative to repo
        self.key = key      # serving URL derived from the file path
        self.raw = raw      # first canonical href as authored ('' = none)
        self.line = line    # 1-based line of that tag
        self.n_tags = n_tags


def page_key(rel_posix: str, base: str) -> str:
    """Serving URL of a file under a root: index.html -> the DIRECTORY URL
    ('' root file -> base; 'dir/index.html' -> base + 'dir/'), otherwise
    base + relpath. Same model scripts/canonical_url_audit_cli.py adopted."""
    if rel_posix == "index.html":
        return base
    if rel_posix.endswith("/index.html"):
        return base + rel_posix[: -len("index.html")]
    return base + rel_posix


def parse_page(name: str, path: Path, key: str) -> Page:
    p = _CanonicalCollector()
    p.feed(strip_comments(path.read_text(encoding="utf-8", errors="replace")))
    p.close()
    if p.canonicals:
        href, line = p.canonicals[0]
        raw = href or ""
    else:
        raw, line = "", 0
    return Page(name, key, raw, line, len(p.canonicals))


# --------------------------------------------------------------------------
# corpus selection
# --------------------------------------------------------------------------

def select_pages(paths, extra_roots, pattern, excludes, repo, base):
    """Deterministic corpus selection -> (pages, input_errors).

    A path is an explicit HTML file (key derived from its parent dir) or a
    directory swept recursively for ``pattern`` with SKIP_DIRS pruned. Later
    selections never overwrite earlier ones (first occurrence of a file wins).
    """
    errors = []
    entries = []
    for p in paths:
        cand = Path(p) if Path(p).is_absolute() else repo / p
        if cand.is_file() or cand.is_dir():
            entries.append(cand)
        else:
            errors.append("path not found: %s" % p)
    for p in extra_roots:
        cand = Path(p) if Path(p).is_absolute() else repo / p
        if cand.is_dir():
            entries.append(cand)
        else:
            errors.append("root not a directory: %s" % p)

    excl = set()
    for e in excludes:
        cand = Path(e) if Path(e).is_absolute() else repo / e
        excl.add(str(cand.resolve()) if cand.exists() else str(cand))

    chosen = OrderedDict()
    for entry in entries:
        if entry.is_file():
            pairs = [(entry.parent, entry)]
        else:
            pairs = []
            for f in sorted(entry.rglob(pattern)):
                if any(part in SKIP_DIRS for part in f.relative_to(entry).parts):
                    continue
                pairs.append((entry, f))
        for root, f in pairs:
            absposix = str(f.resolve())
            if absposix in excl:
                continue
            rel = f.resolve().relative_to(root.resolve()).as_posix()
            key = page_key(rel, base)
            if absposix not in chosen:
                chosen[absposix] = parse_page(_disp(f, repo), f, key)
    return list(chosen.values()), errors


def _disp(path: Path, repo: Path) -> str:
    try:
        return path.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return path.name


# --------------------------------------------------------------------------
# graph build + walk
# --------------------------------------------------------------------------

def resolve_edge(pg, exact, si, host):
    """Resolve one page's canonical -> (status, target_or_None, display).

    status: 'none' | 'external' | 'resolved' | 'dangling'.
    exact maps norm_key(serving key) -> page; si maps slash-insensitive key
    -> [pages]. A protocol-relative //host/x is host-classified BEFORE being
    treated as relative."""
    if not pg.raw:
        return "none", None, ""
    absu = pg.raw if "://" in pg.raw else urljoin(pg.key, pg.raw)
    display = norm_url(absu)
    k = norm_key(display)
    parts = urlsplit(k)
    if parts.scheme and parts.netloc and parts.netloc.lower() != host.lower():
        return "external", None, display
    target = exact.get(k)
    if target is None:
        cands = si.get(slash_insensitive(k), [])
        target = cands[0] if len(cands) == 1 else None
        if target is None:
            return "dangling", None, display
    return "resolved", target, display


def walk(start, edge_of):
    """Follow canonical edges from start until a node stops deferring.

    Stops: no canonical, external or dangling declaration, or a self-referential
    canonical (terminal, correct). Returns (status, path) where status is
    'ok' (0 or 1 hops), 'chain' (>= 2 hops), 'loop' (>= 2 distinct pages
    cycle). path is the list of Page objects visited, start first."""
    seen = [start]
    names = {start.name}
    while True:
        cur = seen[-1]
        status, target, _ = edge_of[id(cur)]
        if status != "resolved" or target is None:
            return ("ok" if len(seen) <= 2 else "chain"), seen
        if target.name == cur.name:          # self-canonical: terminal
            return ("ok" if len(seen) <= 2 else "chain"), seen
        if target.name in names:             # cycle of >= 2 distinct pages
            return "loop", seen
        seen.append(target)
        names.add(target.name)


def audit(pages, host):
    exact = {}
    si = {}
    for pg in pages:
        exact[norm_key(pg.key)] = pg
        si.setdefault(slash_insensitive(pg.key), []).append(pg)

    edge_of = {}
    census = {
        "pages_total": len(pages),
        "pages_with_canonical": 0,
        "pages_multi_canonical": 0,
        "edges_internal": 0,
        "edges_relative": 0,
        "edges_external": 0,
        "edges_dangling": 0,
        "terminals": 0,
        "chain_pages": 0,
        "loop_cycles": 0,
        "mismatch_groups": 0,
        "max_chain_depth": 0,
        "findings": 0,
    }
    # PASS 1: resolve every edge before any walk (walks dereference targets
    # whose own edge may not be registered yet in a single pass).
    for pg in pages:
        if pg.raw:
            census["pages_with_canonical"] += 1
        if pg.n_tags > 1:
            census["pages_multi_canonical"] += 1
        status, target, display = resolve_edge(pg, exact, si, host)
        edge_of[id(pg)] = (status, target, display)
        if status == "external":
            census["edges_external"] += 1
        elif status == "resolved":
            census["edges_internal"] += 1
            if "://" not in pg.raw and not pg.raw.startswith("//"):
                census["edges_relative"] += 1
        elif status == "dangling":
            census["edges_dangling"] += 1

    # PASS 2: walk, laws, rows.
    findings = []
    rows = []
    terminals = set()
    for pg in sorted(pages, key=lambda p: p.name):
        status, target, display = edge_of[id(pg)]
        if status == "dangling":
            findings.append({
                "law": "G3", "kind": "canonical_dangling", "page": pg.name,
                "line": pg.line,
                "detail": "canonical '%s' resolves to no page in the corpus"
                          % display,
            })
        walk_status, path = walk(pg, edge_of)
        hops = len(path) - 1
        terminal = path[-1]
        if walk_status == "loop":
            findings.append({
                "law": "G2", "kind": "canonical_loop", "page": pg.name,
                "line": pg.line,
                "detail": "canonical edges cycle (%s); consolidation never "
                          "terminates" % " -> ".join(p.name for p in path),
            })
        else:
            # 'ok' or 'chain': path[-1] is the node that stops deferring
            terminals.add(terminal.name)
            if walk_status == "chain":
                census["chain_pages"] += 1
                census["max_chain_depth"] = max(census["max_chain_depth"],
                                                hops)
                findings.append({
                    "law": "G1", "kind": "canonical_chain", "page": pg.name,
                    "line": pg.line,
                    "detail": "consolidation takes %d hops (%s); point "
                              "directly at the terminal '%s'" % (
                                  hops,
                                  " -> ".join(p.name for p in path),
                                  terminal.name),
                })
        # G4: declared resolution form vs the target page's serving key.
        # Query/fragment are dropped on BOTH sides (W264 K7 owns flagging
        # their presence); slash is kept — it is the whole law.
        if status == "resolved" and target is not None:
            want = norm_key(target.key)
            if norm_key(display) != want:
                findings.append({
                    "law": "G4", "kind": "terminal_form_mismatch",
                    "page": pg.name, "line": pg.line,
                    "detail": "declares terminal '%s' but the target page's "
                              "serving URL is '%s' — slash is identity "
                              "(Search Central 2010), unify the announced "
                              "form" % (display, want),
                })
        rows.append({
            "page": pg.name,
            "canonical": pg.raw,
            "declared": display,
            "status": status,
            "target": target.name if target else None,
            "terminal": terminal.name if walk_status != "loop" else None,
            "hops": hops,
            "walk": walk_status,
        })
    census["loop_cycles"] = len({f["page"] for f in findings
                                 if f["law"] == "G2"})
    census["mismatch_groups"] = len({f["page"] for f in findings
                                     if f["law"] == "G4"})
    terminals = sorted(terminals)
    census["terminals"] = len(terminals)
    findings = _dedup_sorted(findings)
    census["findings"] = len(findings)
    by_law = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "host": host,
        "census": census,
        "rows": rows,
        "findings": findings,
        "by_law": by_law,
        "terminals": terminals,
        "rc": 1 if findings else 0,
    }


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in sorted(items, key=lambda d: (d["page"], d["law"], d["line"],
                                           d["detail"])):
        key = (it["page"], it["law"], it["line"], it["detail"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------

def render_md(payload, max_examples=20):
    c = payload["census"]
    lines = [
        "# Canonical link graph audit",
        "",
        "Schema `%s` — G1 chain, G2 loop, G3 dangling, G4 terminal-form "
        "parity. Presence/https/multiplicity/query are sibling laws "
        "(W264/W368/W342), counted only.",
        "",
        "## Census",
        "",
        "| metric | value |",
        "|---|---|",
    ]
    for k in sorted(c):
        lines.append("| %s | %s |" % (k, c[k]))
    lines += [
        "",
        "## Edges",
        "",
        "| page | declared | target | terminal | hops | status |",
        "|---|---|---|---|---|---|",
    ]
    for r in payload["rows"]:
        lines.append("| %s | %s | %s | %s | %s | %s |" % (
            r["page"],
            ("`%s`" % r["declared"]) if r["declared"] else "—",
            r["target"] or "—", r["terminal"] or "—",
            r["hops"], r["status"]))
    lines += ["", "## Findings", ""]
    if not payload["findings"]:
        lines.append("No G1-G4 findings: every canonical edge terminates in "
                     "at most one hop and each target is announced in exactly "
                     "its serving form.")
    else:
        for f in payload["findings"][:max_examples]:
            lines.append("- `%s` [%s] %s:%d — %s" % (
                f["law"], f["kind"], f["page"], f["line"], f["detail"]))
        extra = len(payload["findings"]) - max_examples
        if extra > 0:
            lines.append("- … %d more (see --json-out)" % extra)
    lines += [
        "",
        "## Guidance",
        "",
        "Google CAN resolve short chains, but Search Central says to specify "
        "the canonical directly and practitioner consensus ties multi-hop "
        "chains to the GSC \"Alternate page with proper canonical tag\" "
        "status; a slash is resource identity (\"To slash or not to slash\", "
        "2010). Fix order: break loops (G2), re-point chains (G1) at their "
        "terminal, repair dangling targets (G3), then unify every terminal "
        "group's declared form (G4).",
    ]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_canonical_link_cli.py",
        description="Canonical link GRAPH & trailing-slash parity audit "
                    "(HTML -> Markdown). Read-only, pure stdlib, offline.")
    ap.add_argument("paths", nargs="*", default=["site"],
                    help="HTML files or directories (default: site)")
    ap.add_argument("--repo", default=str(REPO_DEFAULT))
    ap.add_argument("--root", action="append", default=[], dest="extra_roots",
                    help="additional directory root to sweep (repeatable)")
    ap.add_argument("--pattern", default="*.html")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--host", default=DEFAULT_HOST,
                    help="canonical host; other hosts count as external edges")
    ap.add_argument("--base", default=DEFAULT_BASE,
                    help="site base URL for serving keys (keep trailing /)")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", default=None, help="write the report to a file")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--max-examples", type=int, default=20)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.repo)
    if not repo.is_dir():
        print("error: --repo is not a directory: %s" % repo, file=sys.stderr)
        return 2
    base = args.base if args.base.endswith("/") else args.base + "/"
    pages, errors = select_pages(args.paths, args.extra_roots, args.pattern,
                                 args.exclude, repo, base)
    if errors:
        for e in errors:
            print("error: %s" % e, file=sys.stderr)
        return 2
    if not pages:
        print("error: no HTML pages selected", file=sys.stderr)
        return 2
    payload = audit(pages, args.host.lower())
    payload["base"] = base
    text = (json.dumps(payload, indent=2, sort_keys=True) + "\n"
            if args.format == "json"
            else render_md(payload, args.max_examples))
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    elif not args.quiet:
        sys.stdout.write(text)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    return payload["rc"]


if __name__ == "__main__":
    sys.exit(main())
