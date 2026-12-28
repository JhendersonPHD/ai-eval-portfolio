#!/usr/bin/env python3
"""port_connect_hint_cli.py — CONNECT-HINT integrity gate (W456).

Read-only, stdlib, offline, deterministic. Audits local HTML for
`rel=preconnect` / `rel=dns-prefetch` declarations and their JOIN against
preload/modulepreload CORS requests. Schema: l3-portfolio/connect-hint-integrity/v1.

WHY THIS AXIS — the census (Wave 456, executed not remembered): the three
literally-named axes are already owned inside this repo: duplicate preload tags
(`tools/check_preload_font_budget.py` P1 (rel,href); W138 A2 in the sibling
tree), missing `as=` (P2 `preload_as_missing`), unused font preloads
(`font_preload_coverage_cli.py` W266 F1/F2 — preload<->@font-face join). And
`site/` currently ships ZERO preload or connect hints, so a preload-only linter
would audit an empty set. What the overhaul (video CDN + font preloads) WILL
ship is connect hints, and no owner reads them except W418 E7 (asset attrs on
connect tags) and W172 X5 (off-origin disclosure). Duplicates, path-bearing
hrefs, self-origin warming, late placement, socket-pool budget and — the big
one — the CORS-mode handoff between an `as=font` preload and its preconnect
are all unowned. web.dev: font requests are made in CORS mode, so a
preconnect WITHOUT `crossorigin` warms a socket the font fetch will never
use; the browser opens a second connection and the hint did nothing.

Laws (errors):
  E1 connect_hint_target_invalid — connect hint whose href is missing, is not
     an absolute http(s) URL with a host, or fails to parse. The hint can
     never warm anything.
  E2 cors_font_handoff_mismatch — a preload/modulepreload fetched in CORS mode
     (as=font, or as=script crossorigin on modulepreload) targets origin X,
     X IS preconnected on the page, but that preconnect carries no bare
     `crossorigin` / crossorigin="anonymous": the warmed socket is the wrong
     mode and the real request opens a second connection.

Advisories:
  A1 duplicate_origin_hint — one origin receives more than one connect hint
     (exact repeats and the preconnect+dns-prefetch redundancy pair; the
     spec runs DNS as part of preconnect, so the dns-prefetch is dead markup).
  A2 target_beyond_origin — href carries path/query/fragment: preconnect only
     uses the origin, the rest is silently ignored, which usually means the
     author meant a preload.
  A3 late_placement — connect hint outside <head> or after the first
     render-blocking <link rel=stylesheet> / <script src> in head: by then
     the connection race is already lost.
  A4 self_origin_hint — connect hint whose origin == --origin (when given):
     the browser already owns that connection; the hint wastes pool slots.
  A5 hint_budget — more than --max-preconnect distinct preconnect origins on
     one page (socket pool is ~6; evicting useful sockets is worse than no
     hint).
  A6 crossorigin_value_mode — preconnect with crossorigin="use-credentials":
     it opens a credentialed socket that anonymous font/script requests
     cannot reuse.

rc 0 clean / 1 findings (advisories count with --strict) / 2 input law.
No clock, no network, no writes. Output sorted by (page, line, law).
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from collections import OrderedDict
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/connect-hint-integrity/v1"
CONNECT_RELS = {"preconnect", "dns-prefetch"}


def _origin_of(href: str) -> tuple[str, str] | None:
    """(scheme, host[:port]) lowercased, or None if not a parseable http(s) origin."""
    try:
        parts = urlsplit(href.strip())
    except ValueError:
        return None
    scheme = (parts.scheme or "").lower()
    if scheme not in ("http", "https"):
        return None
    try:
        host = parts.hostname
    except ValueError:
        return None
    if not host:
        return None
    netloc = host.lower()
    if parts.port:
        netloc = f"{netloc}:{parts.port}"
    return (scheme, netloc)


class _Scan(HTMLParser):
    """Collect link tags, head window and first-blocking position per page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[dict] = []
        self.blocking_pos: tuple[int, int] | None = None
        self.head_open = -1
        self.head_close = -1
        self._in_body = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        line, offset = self.getpos()
        pos = (line, offset)
        if tag == "head" and self.head_open < 0:
            self.head_open = line
        elif tag == "body":
            self._in_body = True
        if tag == "link":
            raw = dict(attrs)
            rels = {r.lower() for r in (raw.get("rel") or "").split()}
            xo = raw.get("crossorigin")
            if "crossorigin" in raw and xo is None:
                xo = ""  # bare attribute = anonymous mode
            self.links.append({
                "line": line,
                "pos": pos,
                "in_body": self._in_body,
                "rel": rels,
                "href": raw.get("href"),
                "as": (raw.get("as") or "").lower(),
                "crossorigin": xo,
            })
            if self.blocking_pos is None and "stylesheet" in rels:
                self.blocking_pos = pos
        elif tag == "script" and self.blocking_pos is None:
            if dict(attrs).get("src"):
                self.blocking_pos = pos
        elif tag == "style" and self.blocking_pos is None:
            self.blocking_pos = pos

    def handle_endtag(self, tag: str) -> None:
        if tag == "head" and self.head_close < 0:
            self.head_close = self.getpos()[0]

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)


def _crossorigin_mode(value: str | None) -> str:
    """Normalise the attribute: absent -> none; ''/keyword -> anonymous."""
    if value is None:
        return "none"
    v = value.strip().lower()
    if v in ("", "anonymous", "anon"):
        return "anonymous"
    if v == "use-credentials":
        return "use-credentials"
    return "invalid"


def scan_page(path: str, text: str, origin: str | None,
              max_preconnect: int) -> tuple[list[dict], int]:
    findings: list[dict] = []

    def add(law: str, level: str, line: int, detail: str) -> None:
        findings.append({"page": path, "line": line, "law": law,
                         "level": level, "detail": detail})

    parser = _Scan()
    try:
        parser.feed(text)
        parser.close()
    except Exception as exc:  # malformed markup: disclose, keep partial data
        add("A0", "advisory", 0, f"parse stopped early: {exc.__class__.__name__}")
    links = parser.links
    head_close = parser.head_close

    blocking = parser.blocking_pos
    connect: "OrderedDict[tuple, list[dict]]" = OrderedDict()
    cors_origins: dict[tuple, dict] = {}
    preconnect_modes: dict[tuple, set] = {}

    for link in links:
        rels = link["rel"]
        is_connect = bool(rels & CONNECT_RELS)
        is_cors_request = ("preload" in rels and link["as"] == "font") or "modulepreload" in rels
        # module scripts are fetched in CORS mode whether or not crossorigin is present
        if not is_connect and not is_cors_request:
            continue
        href = (link["href"] or "").strip()
        origin_pair = _origin_of(href) if href else None
        is_external_href = origin_pair is not None
        line = link["line"]
        pos = link["pos"]

        if is_connect:
            if not href or origin_pair is None:
                add("E1", "error", line,
                    f"rel={sorted(rels & CONNECT_RELS) or ['?']} href={href!r} is not an "
                    "absolute http(s) origin — the hint can never open a socket")
            else:
                parts = urlsplit(href)
                if parts.path not in ("", "/") or parts.query or parts.fragment:
                    add("A2", "advisory", line,
                        f"preconnect/dns-prefetch href={href!r} carries "
                        "path/query/fragment; only the origin is used — a preload was probably meant")
                if origin and origin_pair == _origin_of(origin):
                    add("A4", "advisory", line,
                        f"connect hint targets the site's own origin {origin!r}; the browser "
                        "already owns this connection and the hint wastes a pool slot")
                mode = _crossorigin_mode(link["crossorigin"])
                if mode == "use-credentials":
                    add("A6", "advisory", line,
                        f"preconnect to {origin_pair[1]!r} with crossorigin=use-credentials "
                        "warms a credentialed socket anonymous requests cannot reuse")
                elif mode == "invalid":
                    add("A6", "advisory", line,
                        f"crossorigin value {link['crossorigin']!r} on a connect hint is "
                        "not a spec keyword; browsers treat it as anonymous")
                connect.setdefault(origin_pair, []).append(link)
                if "preconnect" in rels:
                    preconnect_modes.setdefault(origin_pair, set()).add(mode)

            if link["in_body"] or (head_close >= 0 and line > head_close):
                add("A3", "advisory", line,
                    "connect hint placed outside <head>; browsers ignore hints far from "
                    "the critical path and this one cannot race the first request")
            elif blocking is not None and pos > blocking:
                add("A3", "advisory", line,
                    f"connect hint appears after the first render-blocking element "
                    f"(line {blocking[0]}); the connection it should have warmed was "
                    "already needed")
        elif "preload" in rels and is_external_href and is_cors_request:
            cors_origins.setdefault(origin_pair, link)

    for opair, group in connect.items():
        rels_seen = []
        for link in group:
            rels_seen.extend(sorted(link["rel"] & CONNECT_RELS))
        if len(group) > 1:
            both = {"preconnect", "dns-prefetch"}.issubset(rels_seen)
            kinds = "redundant preconnect+dns-prefetch pair" if both else \
                f"{len(group)} duplicate connect hints"
            add("A1", "advisory", group[-1]["line"],
                f"origin {opair[1]!r} receives {kinds} ({rels_seen}); the socket is "
                "opened once anyway — keep one preconnect")

    pre_origins = [opair for opair, group in connect.items()
                   if any("preconnect" in link["rel"] for link in group)]
    if len(pre_origins) > max_preconnect:
        add("A5", "advisory", connect[pre_origins[-1]][-1]["line"],
            f"{len(pre_origins)} distinct preconnect origins on one page exceeds the "
            f"--max-preconnect budget of {max_preconnect}; the socket pool evicts "
            "useful connections when overfilled")

    for opair, link in cors_origins.items():
        if opair not in connect:
            continue
        modes = preconnect_modes.get(opair, set())
        if "anonymous" not in modes:
            add("E2", "error", link["line"],
                f"CORS-mode {link['rel']}/{link['as'] or 'module'} request to "
                f"{opair[1]!r} is preconnected without crossorigin — fonts are always "
                "fetched in CORS mode, so the warmed socket is not the one used; "
                "add crossorigin to the preconnect")

    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    hint_count = sum(1 for link in links if link["rel"] & CONNECT_RELS)
    return findings, hint_count


def _iter_pages(root: str, files: list[str] | None) -> list[str]:
    import os
    if files:
        return sorted(files)
    out = []
    for dirpath, dirnames, names in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in (".git", "__pycache__"))
        for n in sorted(names):
            if n.endswith((".html", ".htm")):
                out.append(os.path.join(dirpath, n))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="port_connect_hint_cli", description=__doc__.splitlines()[0])
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--root", help="directory tree of local HTML to audit (read-only)")
    src.add_argument("--page", help="single HTML file")
    ap.add_argument("--origin", default=None,
                    help="the site's own canonical origin, e.g. https://example.com "
                         "(enables A4 self-origin law; omitted = law skipped)")
    ap.add_argument("--max-preconnect", type=int, default=6,
                    help="distinct preconnect origins allowed per page (A5)")
    ap.add_argument("--md", action="store_true", help="Markdown report to stdout")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also fail the run (rc 1)")
    ap.add_argument("--json", dest="json_out", default=None,
                    help="also write the full finding set as JSON to this path")
    args = ap.parse_args(argv)

    import os
    if args.page:
        if not os.path.isfile(args.page):
            print(f"input law: --page {args.page!r} is not a file", file=sys.stderr)
            return 2
        paths = [args.page]
    else:
        if not os.path.isdir(args.root):
            print(f"input law: --root {args.root!r} is not a directory", file=sys.stderr)
            return 2
        paths = _iter_pages(args.root, None)
    if args.origin is not None and _origin_of(args.origin) is None:
        print(f"input law: --origin {args.origin!r} is not an absolute http(s) origin",
              file=sys.stderr)
        return 2

    pages = 0
    hints = 0
    findings: list[dict] = []
    for p in paths:
        try:
            with open(p, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            print(f"input law: cannot read {p}: {exc}", file=sys.stderr)
            return 2
        pages += 1
        found, page_hints = scan_page(p, text, args.origin, args.max_preconnect)
        hints += page_hints
        findings.extend(found)

    errors = [f for f in findings if f["level"] == "error"]
    advisories = [f for f in findings if f["level"] == "advisory"]
    rc = 0
    if errors or (args.strict and advisories):
        rc = 1

    if args.md:
        print(f"# Connect-hint integrity report (`{SCHEMA}`)")
        print()
        print(f"pages={pages} connect_hints={hints} errors={len(errors)} "
              f"advisories={len(advisories)} rc={rc}")
        print()
        if findings:
            print("| page | line | law | level | detail |")
            print("|---|---|---|---|---|")
            for f in findings:
                detail = f["detail"].replace("|", "\\|")
                print(f"| {f['page']} | {f['line']} | {f['law']} | {f['level']} | {detail} |")
        else:
            print("No connect-hint findings.")
    else:
        for f in findings:
            print(f"{f['level'].upper()} {f['law']} [{f['page']}:{f['line']}] {f['detail']}")
        print(f"pages={pages} connect_hints={hints} errors={len(errors)} "
              f"advisories={len(advisories)} rc={rc}")
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"schema": SCHEMA, "pages": pages, "connect_hints": hints,
                       "errors": len(errors), "advisories": len(advisories),
                       "findings": findings}, fh, indent=1, sort_keys=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
