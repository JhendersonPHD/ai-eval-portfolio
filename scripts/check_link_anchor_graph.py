#!/usr/bin/env python3
"""W247 (2026-12-24) — internal broken-link & anchor GRAPH audit CLI.

Read-only, pure stdlib, deterministic, no network. One pass over every
``site/**/*.html`` page combining the two axes the sibling validators each
own only in half, plus two laws nobody owns:

L1 ``broken_file`` — every file-class ``href``/``src``/``poster``/``cite``/
   ``srcset``/``action`` value must resolve to an existing path: relative
   against the page dir, ``/``-prefixed against the site root (server.py
   serves the site dir as ``/``). Resolution tries the RAW value first, then
   its percent-decoded form — an HTTP server decodes ``%20`` before hitting
   the filesystem, so ``"my file.png"`` referenced as ``my%20file.png`` is
   correct markup and must NOT be flagged.
L2 ``root_escape`` — a file-class ref whose resolved path leaves the site
   root (``../`` traversal, or a raw ``..`` chain) is a deployment break: the
   path does not exist under the served root even when the sibling file
   happens to exist on this disk. Measured live 2026-12-24: 0 escapes today.
L3 ``broken_fragment`` — every ``#fragment`` on an ``href`` whose target is
   an in-site HTML page (same-page ``#x`` included) must be an ``id`` of the
   target page (``?query`` stripped first, per browser resolution). Non-HTML
   targets (png/pdf/mp4) carry media fragments browsers ignore — counted in
   the skip census, never a finding.

REACHABILITY (rc-neutral census) — BFS from the entry page (default
``index.html``) over in-site HTML ``href`` edges lists pages no link from
the entry ever reaches. Orphans are a listing axis (SEO "orphan page"
practice, lumar.io/linkboss.io), NOT a finding: some pages are entry points
of their own (print checklist, oss-tools mirrors) and sitemap coverage is
owned by ``check_sitemap_sync.py``.

Divergence vs the three siblings (real overlap, stated rather than hidden):
``scripts/check_internal_links.py`` (W282) resolves file refs across six attrs
but strips fragments and has no escape/decoded/reachability law.
``tools/check_link_anchors.py`` (W318) is regex-free (HTMLParser) and owns
dir-index, heading-anchor and zero-inbound ``orphan_page`` violations, but
collects ``href`` ONLY — asset ``src``/``poster``/``srcset`` never reach it —
and normalizes ``..`` without ever flagging a target that leaves the root.
``scripts/check_anchor_jsonld.py`` (W75) checks href fragments + duplicate ids
but never src/poster, and its rc law is the inverted legacy one. This CLI is
the unified single pass over all six attrs on the live ``site/`` corpus: file
existence PLUS the fragment that W282 discards, the root-escape law nobody
owns, percent-decoded fallback resolution, and an entry-reachability census
that (unlike W318) never gates the exit code. It imports none of them and
re-pins their shared behaviours against its own tmp fixtures. This CLI
follows the CURRENT fail-closed law (W259/W263/W346/W246):

Exit codes: ``0`` clean · ``1`` L1/L2/L3 findings · ``2`` usage/IO.

Findings rows: dicts with ``page``/``line``/``attr``/``value``/``law``/``kind``/
``detail``, sorted by ``(page, line, attr, value)`` — byte-identical across
runs; no wall clock in the payload.

Usage::

    python3 scripts/check_link_anchor_graph.py                  # MD report
    python3 scripts/check_link_anchor_graph.py --json
    python3 scripts/check_link_anchor_graph.py --out reports/link-anchor-graph.md
    python3 scripts/check_link_anchor_graph.py --site-root site --entry index.html
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote

SCHEMA = "l3-portfolio/link-anchor-graph/v1"
DEFAULT_SITE = Path(__file__).resolve().parent.parent / "site"
DEFAULT_ENTRY = "index.html"

# (?<![\w-]) boundary so data-intro-src / xhref never match (W100 lesson).
_REF_RE = re.compile(
    r"""(?<![\w-])(href|src|poster|cite|srcset|action)\s*=\s*(?:"([^"]*)"|'([^']*)')""",
    re.I,
)
_ID_RE = re.compile(r"""(?<![\w-])id\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)

_SKIP_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("data:", "data"),
    ("mailto:", "mailto"),
    ("tel:", "tel"),
    ("javascript:", "javascript"),
    ("http:", "http"),
    ("https:", "https"),
    ("//", "protocol-relative"),
)


def classify(value: str) -> str:
    """Skip-class label for a raw attr value, or ``"file"`` when it names a
    local path (W282 law, re-pinned here with the decoded-resolution add)."""
    v = value.strip()
    if not v:
        return "empty"
    low = v.lower()
    if low.startswith("#"):
        return "fragment"
    for prefix, label in _SKIP_PREFIXES:
        if low.startswith(prefix):
            return "skip:" + label
    if "'" in v and "+" in v:
        return "skip:js-expression"  # W222 inline-script concat law
    return "file"


def split_fragment(value: str) -> Tuple[str, str]:
    """``(path_part, fragment)``; ``?query`` stripped before the fragment."""
    v = value.strip()
    frag = ""
    if "#" in v:
        v, frag = v.split("#", 1)
    if "?" in v:
        v = v.split("?", 1)[0]
    return v, frag


def iter_refs(text: str):
    """Yield ``(line, attr, value)`` in document order; srcset expands its
    comma-separated candidates to the first whitespace token per W282."""
    for m in _REF_RE.finditer(text):
        attr = m.group(1).lower()
        value = m.group(2) if m.group(2) is not None else (m.group(3) or "")
        line = text.count("\n", 0, m.start()) + 1
        if attr == "srcset":
            for cand in value.split(","):
                stripped = cand.strip()
                if stripped:
                    yield line, attr, stripped.split()[0]
            continue
        yield line, attr, value


def collect_ids(text: str) -> List[str]:
    out: List[str] = []
    for m in _ID_RE.finditer(text):
        out.append(m.group(1) if m.group(1) is not None else (m.group(2) or ""))
    return out


def _rel(page: Path, site: Path) -> str:
    return page.relative_to(site).as_posix()


def audit_site(site: Path, entry: str = DEFAULT_ENTRY) -> Dict[str, Any]:
    """One pass: L1/L2/L3 findings + reachability census. Never writes."""
    pages = sorted((p for p in site.rglob("*.html") if p.is_file()),
                   key=lambda p: _rel(p, site))
    texts: Dict[Path, str] = {}
    ids_by_page: Dict[str, set] = {}
    for p in pages:
        t = p.read_text(encoding="utf-8", errors="replace")
        texts[p] = t
        ids_by_page[_rel(p, site)] = set(collect_ids(t))
    page_set = set(pages)

    findings: List[Dict[str, Any]] = []
    skips: Dict[str, int] = {}
    refs_total = 0
    edges: Dict[Path, set] = {}

    site_res = site.resolve()
    for p in pages:
        rel = _rel(p, site)
        for line, attr, value in iter_refs(texts[p]):
            refs_total += 1
            klass = classify(value)
            if klass != "file":
                skips[klass] = skips.get(klass, 0) + 1
                continue
            path_part, frag = split_fragment(value)
            if path_part == "/":  # root anchor: the server's index document
                path_part = "index.html"
            if not path_part:
                # href="#frag" is caught by classify; here: "/#frag" (root
                # anchor -> index.html) or "?q#f" (self page).
                target_rel = "index.html" if value.strip().startswith("/") else rel
                if not frag:
                    skips["empty-fragment"] = skips.get("empty-fragment", 0) + 1
                elif target_rel not in ids_by_page:
                    findings.append({"page": rel, "line": line, "attr": attr,
                                     "value": value, "law": "L1",
                                     "kind": "target-missing",
                                     "detail": target_rel})
                elif frag not in ids_by_page[target_rel]:
                    findings.append({"page": rel, "line": line, "attr": attr,
                                     "value": value, "law": "L3",
                                     "kind": "same-page-missing-id"
                                     if target_rel == rel else
                                     "cross-page-missing-id",
                                     "detail": "#" + frag})
                else:
                    skips["ok-fragment"] = skips.get("ok-fragment", 0) + 1
                continue

            def _resolve(candidate: str) -> Path:
                if candidate.startswith("/"):
                    return (site / candidate.lstrip("/")).resolve()
                return (p.parent / candidate).resolve()

            targets = [(path_part, _resolve(path_part))]
            if "%" in path_part:
                decoded = unquote(path_part)
                if decoded != path_part:
                    targets.append((decoded, _resolve(decoded)))
            hit = next((t for _c, t in targets if t.exists()), None)
            escaped = all(not str(t).startswith(str(site_res) + "/")
                          and t != site_res for _c, t in targets)
            if hit is None:
                law = "L2" if escaped else "L1"
                kind = "root-escape" if escaped else "target-missing"
                findings.append({"page": rel, "line": line, "attr": attr,
                                 "value": value, "law": law, "kind": kind,
                                 "detail": targets[0][0]})
                continue
            if escaped:  # exists outside the served root: still a break
                findings.append({"page": rel, "line": line, "attr": attr,
                                 "value": value, "law": "L2",
                                 "kind": "root-escape",
                                 "detail": hit.relative_to(site_res.parent).as_posix()
                                 if hit.parent == site_res.parent else str(hit)})
                continue
            if frag:
                if hit in page_set and hit.suffix.lower() == ".html":
                    if frag not in ids_by_page[_rel(hit, site)]:
                        findings.append({"page": rel, "line": line, "attr": attr,
                                         "value": value, "law": "L3",
                                         "kind": "cross-page-missing-id",
                                         "detail": _rel(hit, site) + "#" + frag})
                    else:
                        skips["ok-fragment"] = skips.get("ok-fragment", 0) + 1
                else:
                    skips["non-html-fragment-target"] = \
                        skips.get("non-html-fragment-target", 0) + 1
            # BFS edge: href to an in-site HTML page (crawler semantics).
            if attr == "href" and hit.suffix.lower() == ".html":
                edges.setdefault(p, set()).add(hit)
    for p in pages:
        rel = _rel(p, site)
        for line, attr, value in iter_refs(texts[p]):
            if classify(value) == "fragment":
                frag = value.strip()[1:]
                frag = frag.split("?")[0]
                if not frag:
                    skips["bare-hash"] = skips.get("bare-hash", 0) + 1
                elif frag not in ids_by_page[rel]:
                    findings.append({"page": rel, "line": line, "attr": attr,
                                     "value": value, "law": "L3",
                                     "kind": "same-page-missing-id",
                                     "detail": "#" + frag})
                else:
                    skips["ok-fragment"] = skips.get("ok-fragment", 0) + 1
    findings.sort(key=lambda f: (f["page"], f["line"], f["attr"], f["value"]))

    entry_page = (site / entry).resolve()
    orphans: List[str] = []
    if entry_page in page_set:
        seen = {entry_page}
        stack = [entry_page]
        while stack:
            for q in sorted(edges.get(stack.pop(), ())):
                if q not in seen:
                    seen.add(q)
                    stack.append(q)
        orphans = sorted(_rel(q, site) for q in page_set - seen)
    else:
        orphans = ["(entry-missing)"] + sorted(_rel(q, site) for q in page_set)
    return {
        "schema": SCHEMA,
        "site_root": str(site),
        "entry": entry,
        "pages": len(pages),
        "refs_total": refs_total,
        "skips": dict(sorted(skips.items())),
        "findings": findings,
        "law_counts": {law: sum(1 for f in findings if f["law"] == law)
                       for law in ("L1", "L2", "L3")},
        "orphan_pages": orphans,
        "clean": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    lc = payload["law_counts"]
    err_line = (f"- **findings: {len(payload['findings'])}** "
                f"(L1 broken-file {lc['L1']} · L2 root-escape {lc['L2']} · "
                f"L3 broken-fragment {lc['L3']})")
    lines = [
        "# Internal link & anchor graph audit",
        "",
        f"- schema: `{payload['schema']}`",
        f"- site root: `{payload['site_root']}` · entry: `{payload['entry']}`",
        f"- pages: {payload['pages']} · refs: {payload['refs_total']} · "
        f"skips: {payload['skips']}",
        err_line,
        f"- unreferenced from entry (rc-neutral census): "
        f"{len(payload['orphan_pages'])}",
    ]
    if payload["findings"]:
        lines += ["", "## Findings", "",
                  "| page | line | attr | value | law | kind | detail |",
                  "|---|---|---|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(f"| `{f['page']}` | {f['line']} | {f['attr']} | "
                         f"`{f['value']}` | {f['law']} | {f['kind']} | "
                         f"`{f['detail']}` |")
    lines += ["", "## Unreferenced pages (census)", ""]
    for o in payload["orphan_pages"]:
        lines.append(f"- `{o}`")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site-root", default=str(DEFAULT_SITE),
                    help=f"site root (default {DEFAULT_SITE})")
    ap.add_argument("--entry", default=DEFAULT_ENTRY,
                    help=f"BFS entry page, site-relative (default {DEFAULT_ENTRY})")
    ap.add_argument("--json", action="store_true",
                    help="print the machine payload on stdout")
    ap.add_argument("--out", default=None,
                    help="write the Markdown report here")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human report")
    args = ap.parse_args(argv)

    site = Path(args.site_root)
    if not site.is_dir():
        print(f"link-anchor-graph: site root not found: {site}", file=sys.stderr)
        return 2
    payload = audit_site(site, args.entry)
    md = render_md(payload)
    if args.out:
        out = Path(args.out)
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(md, encoding="utf-8")
        except OSError as exc:
            print(f"link-anchor-graph: cannot write {out}: {exc}", file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(md, end="")
    return 1 if not payload["clean"] else 0


if __name__ == "__main__":
    sys.exit(main())
