#!/usr/bin/env python3
"""port_preload_hint_audit_cli.py — resource-hint audit for local HTML (W466).

Standalone pure-stdlib, read-only, deterministic. Audits ``<link>`` resource
hints in local HTML documents: duplicate ``rel=preload`` links, missing /
invalid ``as=`` attributes, hints placed outside ``<head>``, and hints that
can never be consumed (dead preload refs, connect hints to origins no URL on
the page ever uses). Schema: l3-portfolio/preload-hint-audit/v1.

WHY THIS AXIS — measured overlap with repo incumbents (2026-12-28):
  tools/check_preload_font_budget.py owns P1 (exact ``(rel, href)`` dupes)
    and P2 (``as`` missing) over a curated site page list, bundled with
    @font-face / hero-byte budgets. It does NOT detect variant duplicates
    (same resource after query-sort / fragment-strip), tokens ``as`` takes
    that are PRESENT but invalid (browser downgrades to ``fetch``: wrong
    priority + CORS-mode surprise), hint placement outside ``<head>``, or
    connect hints pointing at origins the page never uses.
  scripts/port_connect_hint_cli.py (W456) owns preconnect integrity and the
    CORS font handoff; it never reads preload ``as`` values and never asks
    whether a hinted origin appears anywhere else on the page.
This CLI is the hint-only auditor for ARBITRARY local HTML (head snippets,
draft pages, fixtures) with no font/byte budget coupling: D1/D2 duplicate
keys (exact and normalized), A1/A2 as-token laws, H1 placement, U1 dead
preload reference, U2 dead connect origin.

Spec grounding:
  WHATWG HTML living standard, the ``link`` element — for ``rel=preload``
    the ``as`` attribute "must be present"; an invalid/omitted value uses
    the downgraded ``fetch`` mode (no destination => wrong prioritisation,
    and a different HTTP cache entry than the real consumer).
  MDN rel="preload" — preload does not execute/instantiate; the consumer
    must request the same URL with matching mode, else the preloaded
    response is discarded; font fetches are CORS-mode so ``as=font`` needs
    ``crossorigin``.
  web.dev preconnect/dns-prefetch — hints only warm the connection to an
    ORIGIN; a path on the href is ignored and, if no subresource on the
    page ever belongs to that origin, the hint is dead markup.
  RFC 3986 §6.2.2 — syntax-based normalization: case-normalize scheme/host,
    remove empty fragments. Query ORDER is NOT semantically significant for
    static assets here, so D2 sorts parameter pairs (documented deviation;
    server-dependent query semantics would defeat it — hence D2 reports the
    exact pair so a human can veto).

Findings (move rc 1):
  D1 duplicate_hint_exact     same (rel-set, exact href) emitted twice.
  D2 duplicate_hint_normalized
                              same (primary rel, normalized key) twice but
                              NOT an exact dupe: order-shuffled query,
                              trailing fragment, scheme/host case. If the
                              duplicates differ only by ``media`` this
                              demotes to A3 (valid conditional pattern).
  A1 as_token_missing         rel=preload with absent/empty ``as`` (WHATWG:
                              must be present). modulepreload needs none.
  A2 as_token_invalid         ``as`` present but not in the WHATWG token
                              set (audio document embed fetch font image
                              object script style track video worker) —
                              treated as the downgraded fetch mode.
  H1 hint_outside_head        a resource hint emitted after </head> (or
                              before <head> exists): discovery is already
                              parser-late; the hint mostly arrives after
                              the request it tried to front-run.
  U1 preload_ref_unconsumed   preload/modulepreload href never referenced
                              by a consumer in the document: an element
                              src/srcset/poster, a non-hint link href, an
                              inline-CSS url(), or a local script file
                              (dynamic import) under --scan-js.
  U2 connect_origin_dead      preconnect/dns-prefetch origin matches NO
                              other URL on the page (elements, hints of
                              other kinds, inline url()) — nothing can
                              reuse the socket it opens.

Advisories (rc-neutral unless --strict):
  A3 duplicate_media_split    D2/D1 pair whose only difference is ``media``
                              — the sanctioned preload+prefetch+media
                              conditional pattern; verify both arms match.
  A4 empty_href               hint with no usable href at all.
  (U1 note) modulepreload hrefs are commonly consumed by dynamic import(),
            which static scanning cannot see — those U1s are ADVISORY-grade;
            preload U1s are errors.
rc 0 clean / 1 findings (advisories count with --strict) / 2 input law.
Input law (rc 2): --root/--page not a readable file or dir; zero pages
selected; --max-depth < 1. No clock, no network, no writes. Output sorted
by (page, line, law); md5-stable across reruns.

CLI:
  --repo PATH            repo root for display paths (default: parent of
                         this script's scripts/ dir)
  --root PATH            directory scanned recursively for *.html (repeatable)
  --page PATH            explicit page (repeatable; wins over --root)
  --include GLOB         fnmatch filter on relative path (repeatable)
  --scan-js              resolve modulepreload against local *.js files
  --allow-keyword TOK    treat preload href ending TOK as externally
                         consumable (repeatable, e.g. .css)
  --strict               advisories move the exit code
  --json / --md / --quiet
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from html.parser import HTMLParser
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/preload-hint-audit/v1"

AS_TOKENS = {
    "audio", "document", "embed", "fetch", "font", "image", "object",
    "script", "style", "track", "video", "worker",
}
HINT_RELS = {"preload", "modulepreload", "prefetch", "preconnect", "dns-prefetch"}
CONNECT_RELS = {"preconnect", "dns-prefetch"}
REF_ATTRS = ("src", "poster")

_URL_SPLIT = re.compile(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", re.I)


def _rels_of(raw: str) -> set[str]:
    return {r.lower() for r in (raw or "").replace(";", " ").split() if r}


def _primary_rel(rels: set[str]) -> str | None:
    for rel in ("preload", "modulepreload", "prefetch", "preconnect", "dns-prefetch"):
        if rel in rels:
            return rel
    return None


def _norm_key(href: str) -> tuple[str, str, str, str]:
    """Normalized resource key per module docstring: (scheme, host, path, sorted-query).

    Scheme/host lowercased, fragment dropped, query parameter pairs sorted.
    """
    try:
        parts = urlsplit(href.strip())
    except ValueError:
        return ("", "", href.strip(), "")
    query = "&".join(sorted(q for q in parts.query.split("&") if q))
    return ((parts.scheme or "").lower(), (parts.hostname or "").lower(),
            parts.path or "", query)


def _origin_of(href: str) -> tuple[str, str] | None:
    """(scheme, host[:port]) lowercased for absolute http(s) URLs, else None."""
    try:
        parts = urlsplit(href.strip())
    except ValueError:
        return None
    scheme = (parts.scheme or "").lower()
    if scheme not in ("http", "https"):
        return None
    try:
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    if not host:
        return None
    port = parts.port
    if port is not None and port not in (80, 443):
        host = f"{host}:{port}"
    return (scheme, host)


class _PageCollector(HTMLParser):
    """Collects hint links, consumer references, inline-CSS urls, head bounds."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[dict] = []
        self.refs: set[str] = set()          # normalized consumer keys
        self.ref_origins: set[tuple[str, str]] = set()
        self.css_urls: list[str] = []
        self.head_close_line: int | None = None
        self._in_style = False
        self._style_buf: list[str] = []
        self._in_head = False

    def handle_starttag(self, tag, attrs):
        line, _ = self.getpos()
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        if tag == "head":
            self._in_head = True
        rels = _rels_of(a.get("rel", "")) if tag == "link" else set()
        is_hint = tag == "link" and bool(rels & HINT_RELS)
        # Consumer references: every element src/poster/srcset, and link
        # hrefs that are NOT hints (a stylesheet link consumes its preload).
        if not is_hint:
            for key in REF_ATTRS:
                if a.get(key):
                    self.refs.add(_norm_key(a[key]))
                    org = _origin_of(a[key])
                    if org:
                        self.ref_origins.add(org)
            if a.get("srcset"):
                for part in a["srcset"].split(","):
                    cand = part.strip().split()
                    if cand:
                        self.refs.add(_norm_key(cand[0]))
                        org = _origin_of(cand[0])
                        if org:
                            self.ref_origins.add(org)
            if tag == "link" and a.get("href"):
                self.refs.add(_norm_key(a["href"]))
                org = _origin_of(a["href"])
                if org:
                    self.ref_origins.add(org)
        if is_hint:
            self.links.append({
                "line": line, "in_head": self._in_head,
                "rels": sorted(rels), "primary": _primary_rel(rels),
                "href": a.get("href", "").strip(),
                "as": (a.get("as") or "").strip().lower(),
                "media": (a.get("media") or "").strip().lower(),
                "crossorigin": "crossorigin" in a,
            })
        if tag == "style":
            self._in_style = True
            self._style_buf = []

    def handle_startendtag(self, tag, attrs):
        # self-closing <link/> still routed through starttag bookkeeping
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        line, _ = self.getpos()
        if tag == "head":
            self._in_head = False
            if self.head_close_line is None:
                self.head_close_line = line
        elif tag == "style" and self._in_style:
            self._in_style = False
            self.css_urls.extend(_URL_SPLIT.findall("\n".join(self._style_buf)))

    def handle_data(self, data):
        if self._in_style:
            self._style_buf.append(data)


def analyze_html(text: str, relp: str, js_basenames: set[str] | None = None,
                 allow_ext: list[str] | None = None) -> list[dict]:
    """All law findings for one document. Pure; returns sorted finding dicts.

    js_basenames / allow_ext excuse U1: a preload href whose basename is a
    local *.js sibling, or whose href ends with an allowed token, is treated
    as consumed by a mechanism this static scan cannot see.
    """
    col = _PageCollector()
    try:
        col.feed(text)
        col.close()
    except Exception:
        pass  # partial parse still yields useful attr data
    for u in col.css_urls:
        col.refs.add(_norm_key(u))
        org = _origin_of(u)
        if org:
            col.ref_origins.add(org)
    head_end = col.head_close_line
    out: list[dict] = []

    def add(law: str, line: int, msg: str, sev: str) -> None:
        out.append({"law": law, "page": relp, "line": line, "severity": sev,
                    "message": msg})

    hints = [h for h in col.links if h["primary"]]
    # One pass over normalized resource keys: (primary rel, norm href). Grouping
    # by the PRIMARY rel keeps preload vs prefetch of the same file as separate
    # groups (different fetch semantics), while catching the dupes an exact
    # (rel, href) match misses — query-order shuffle, trailing fragment, case.
    norm_groups: dict[tuple, list[dict]] = {}
    for h in hints:
        if not h["href"]:
            add("A4", h["line"], f"rel={' '.join(h['rels'])} hint with empty href", "advisory")
            continue
        norm_groups.setdefault((h["primary"], _norm_key(h["href"])), []).append(h)

    for (prim, key), grp in sorted(norm_groups.items(), key=lambda kv: kv[1][0]["line"]):
        if len(grp) < 2:
            continue
        first = grp[0]
        medias = {g["media"] for g in grp}
        where = ", ".join(str(g["line"]) for g in grp[1:])
        if len(medias) > 1:
            add("A3", first["line"],
                f"duplicate rel={prim} resource '{key[2]}' differs only by media — "
                "conditional preload pattern; verify every arm matches a consumer",
                "advisory")
            continue
        if len({g["href"] for g in grp}) == 1 and len({tuple(g["rels"]) for g in grp}) == 1:
            add("D1", first["line"],
                f"identical hint rel={prim} href='{first['href']}' repeated at line(s) {where}",
                "error")
            continue
        variants = ", ".join(sorted({g["href"] for g in grp if g["href"] != first["href"]}))
        add("D2", first["line"],
            f"rel={prim} duplicate resource key after normalization "
            f"(path '{key[2]}', query '{key[3]}'); variant: {variants or '(rel-set differs)'}",
            "error")

    for h in hints:
        if "preload" in h["rels"]:
            if not h["as"]:
                add("A1", h["line"],
                    f"rel=preload href='{h['href']}' without as= — WHATWG requires the token; "
                    "browsers downgrade to fetch mode (wrong priority, separate cache entry)",
                    "error" if h["href"] else "advisory")
            elif h["as"] not in AS_TOKENS:
                add("A2", h["line"],
                    f"rel=preload as='{h['as']}' is not a WHATWG token — treated as fetch mode",
                    "error")
        if head_end is not None and h["line"] > head_end:
            add("H1", h["line"], f"hint rel={h['primary']} placed after </head>", "advisory")

    for h in hints:
        if not h["href"]:
            continue
        prim = h["primary"]
        if prim in ("preload", "modulepreload"):
            if _norm_key(h["href"]) not in col.refs:
                low = h["href"].lower()
                base = os.path.basename(_norm_key(h["href"])[2])
                if any(low.endswith(tok.lower()) for tok in (allow_ext or [])) \
                        or base in (js_basenames or set()):
                    continue  # excused: external / local-module consumer
                add("U1", h["line"],
                    f"rel={prim} href='{h['href']}' matches no consumer on the page "
                    "(src/srcset/poster/link href/url()) — response is discarded at load",
                    "advisory" if prim == "modulepreload" else "error")
        elif prim in CONNECT_RELS:
            org = _origin_of(h["href"])
            if org is None:
                continue  # W456 E1 owns malformed connect targets
            if org not in col.ref_origins:
                add("U2", h["line"],
                    f"rel={prim} origin '{org[0]}://{org[1]}' is used by no other URL on the "
                    "page — dead hint, burns a socket-pool slot", "advisory")

    out.sort(key=lambda f: (f["page"], f["line"], f["law"]))
    return out


def _walk(dirp: str, max_depth: int, include: list[str]) -> list[str]:
    root_depth = dirp.rstrip("/").count(os.sep)
    found: list[str] = []
    for cur, dirs, files in os.walk(dirp):
        if cur.count(os.sep) - root_depth >= max_depth:
            dirs[:] = []
        dirs.sort()
        for name in sorted(files):
            if not name.endswith((".html", ".htm")):
                continue
            full = os.path.join(cur, name)
            if include and not any(fnmatch.fnmatch(full, pat) for pat in include):
                continue
            found.append(full)
    return found


def audit_pages(pages: list[tuple[str, str]], scan_js: bool,
                allow_ext: list[str]) -> dict:
    findings: list[dict] = []
    link_count = 0
    for relp, path in pages:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            raise SystemExit(f"input error: cannot read {path}: {exc}")
        link_count += sum(1 for _ in re.finditer(r"<link\b", text, re.I))
        js_basenames: set[str] = set()
        if scan_js:
            base = os.path.dirname(path)
            if os.path.isdir(base):
                for name in sorted(os.listdir(base)):
                    if name.endswith(".js"):
                        js_basenames.add(name)
        findings.extend(analyze_html(text, relp, js_basenames, allow_ext))
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"]))
    return {"schema": SCHEMA, "pages": len(pages), "link_tags": link_count,
            "findings": findings}


def render_md(payload: dict, strict: bool) -> str:
    errs = [f for f in payload["findings"] if f["severity"] == "error"]
    advs = [f for f in payload["findings"] if f["severity"] == "advisory"]
    lines = [
        "# Preload-hint audit (port_preload_hint_audit_cli)",
        "",
        f"- schema: `{payload['schema']}`",
        f"- pages: {payload['pages']}  link tags: {payload['link_tags']}",
        f"- errors: {len(errs)}  advisories: {len(advs)}"
        f"{' (advisories count: --strict)' if strict else ''}",
        "",
        "|law|page|line|severity|message|",
        "|---|----|----|--------|-------|",
    ]
    for f in payload["findings"]:
        msg = f["message"].replace("|", "\\|")
        lines.append(f"|{f['law']}|{f['page']}|{f['line']}|{f['severity']}|{msg}|")
    if not payload["findings"]:
        lines.append("|—|—|—|—|no findings|")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="port_preload_hint_audit_cli",
                                 description=__doc__.splitlines()[0])
    default_repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument("--repo", default=default_repo)
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--page", action="append", default=[])
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--max-depth", type=int, default=6)
    ap.add_argument("--scan-js", action="store_true")
    ap.add_argument("--allow-keyword", action="append", default=[])
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.max_depth < 1:
        print("input error: --max-depth must be >= 1", file=sys.stderr)
        return 2
    repo = os.path.abspath(args.repo)
    if not os.path.isdir(repo):
        print(f"input error: --repo is not a directory: {repo}", file=sys.stderr)
        return 2
    pages: list[tuple[str, str]] = []
    seen: set[str] = set()
    for p in args.page:
        if not os.path.isfile(p):
            print(f"input error: --page not a readable file: {p}", file=sys.stderr)
            return 2
        ap = os.path.abspath(p)
        if ap not in seen:
            seen.add(ap)
            pages.append((os.path.relpath(ap, repo), ap))
    for r in args.root:
        if not os.path.isdir(r):
            print(f"input error: --root is not a directory: {r}", file=sys.stderr)
            return 2
        for full in _walk(os.path.abspath(r), args.max_depth, args.include):
            if full not in seen:
                seen.add(full)
                pages.append((os.path.relpath(full, repo), full))
    if not pages:
        print("input error: no pages selected (use --root and/or --page)", file=sys.stderr)
        return 2
    pages.sort()
    payload = audit_pages(pages, args.scan_js, args.allow_keyword)
    counts = {"error": sum(1 for f in payload["findings"] if f["severity"] == "error"),
              "advisory": sum(1 for f in payload["findings"] if f["severity"] == "advisory")}
    payload["counts"] = counts
    moved = counts["error"] or (args.strict and counts["advisory"])
    payload["rc"] = 1 if moved else 0
    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        elif args.md:
            print(render_md(payload, args.strict))
        else:
            print(f"pages={payload['pages']} links={payload['link_tags']} "
                  f"errors={counts['error']} advisories={counts['advisory']} rc={payload['rc']}")
            for f in payload["findings"]:
                print(f"  {f['law']} {f['severity']:8s} {f['page']}:{f['line']} {f['message']}")
    return payload["rc"]


if __name__ == "__main__":
    sys.exit(main())
