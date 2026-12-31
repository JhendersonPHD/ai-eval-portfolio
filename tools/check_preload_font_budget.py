#!/usr/bin/env python3
"""check_preload_font_budget.py — preload-hint / font-display / hero-byte
auditor for static HTML pages (stdlib only, read-only, deterministic).

Laws checked on every scanned page:

  P1 preload_duplicate          — the same ``(rel, href)`` hint emitted more
                                  than once; the browser fetches once and the
                                  extra tag is pure parse work.
  P2 preload_as_missing         — ``rel=preload`` without a usable ``as``
                                  token; the browser cannot prioritise it.
  P3 preload_font_no_crossorigin— ``as=font`` preload without ``crossorigin``;
                                  font fetches are always CORS-mode, so the
                                  preloaded response is discarded and the
                                  font is fetched twice.
  F1 font_display_missing       — ``@font-face`` block without ``font-display``
                                  (initial value ``auto`` => UA default block
                                  period => invisible text / FOIT).
  F2 font_display_blocking      — ``font-display: block`` (or ``auto``) on a
                                  ``@font-face`` used for body copy.
  B1 hero_budget_exceeded       — preloaded images plus the first in-body
                                  ``<img>`` / ``<video poster>`` candidate
                                  exceed ``--hero-budget-kb``.
  B2 font_budget_exceeded       — distinct local font files referenced by
                                  ``@font-face src`` / ``as=font`` preloads
                                  exceed ``--font-budget-kb``.

Advisories (never change the exit code):
  A1 preload_unreferenced       — preloaded href is not referenced by any
                                  ``src``/``href``/``srcset``/``url()`` in the
                                  page or its linked stylesheets.
  A2 font_display_auto          — ``font-display: auto``; explicit ``swap``
                                  is preferable.
  A3 hero_budget_unknown        — hero candidate has unmeasurable bytes
                                  (remote URL or missing local file).

Exit codes: 0 = clean, 2 = findings, 1 = usage/IO error.

CLI:
    --root PATH           directory scanned recursively for ``*.html``
    --hero-budget-kb N    hero byte budget (default 300)
    --font-budget-kb N    font byte budget (default 150)
    --json                print JSON payload
    --md                  print Markdown report
    --quiet               suppress stdout payload (exit code only)

Importable API: ``analyze_html(text, fname, root, ...)`` -> page dict;
``audit(root, ...)`` -> full payload. No network, no writes, no git.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/preload-font-budget/v1"

_HREF_STRIP = re.compile(r"[?#].*$")
_FONT_FACE = re.compile(r"@font-face\s*\{([^{}]*)\}", re.I)
_URL = re.compile(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", re.I)
_DISPLAY = re.compile(r"font-display\s*:\s*([a-z]+)", re.I)
_AS_OK = {
    "audio", "document", "embed", "fetch", "font", "image", "object",
    "script", "style", "track", "video", "worker",
}
_PRELOAD_RELS = {"preload", "modulepreload", "prefetch"}


class _Collector(HTMLParser):
    """Collects link hints, media candidates and inline styles with lines."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[dict] = []
        self.images: list[dict] = []
        self.posters: list[dict] = []
        self.inline_css: list[tuple[int, str]] = []
        self.refs: set[str] = set()
        self._style_line: int | None = None
        self._style_buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        line, _ = self.getpos()
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        # link hrefs are hints/manifests, not references: a preload must be
        # matched by a real consumer (img/src, script/src, url(), ...).
        for key in ("src", "poster") if tag != "link" else ("poster",):
            if a.get(key):
                self.refs.add(_norm(a[key]))
        if a.get("srcset"):
            for part in a["srcset"].split(","):
                cand = part.strip().split()
                if cand:
                    self.refs.add(_norm(cand[0]))
        if tag == "link":
            rels = {r.lower() for r in a.get("rel", "").split()}
            if rels & _PRELOAD_RELS or "stylesheet" in rels:
                self.links.append({
                    "line": line,
                    "rels": sorted(rels),
                    "href": a.get("href", ""),
                    "as": a.get("as", "").strip().lower(),
                    "crossorigin": "crossorigin" in a,
                    "fetchpriority": a.get("fetchpriority", "").lower(),
                })
        elif tag == "img":
            self.images.append({"line": line, "src": a.get("src", "")})
        elif tag == "video" and a.get("poster"):
            self.posters.append({"line": line, "src": a["poster"]})
        elif tag == "style":
            self._style_line = line
            self._style_buf = []

    def handle_data(self, data):
        if self._style_line is not None:
            self._style_buf.append(data)

    def handle_endtag(self, tag):
        if tag == "style" and self._style_line is not None:
            self.inline_css.append((self._style_line, "".join(self._style_buf)))
            self._style_line = None
            self._style_buf = []


def _norm(href: str) -> str:
    return _HREF_STRIP.sub("", href.strip())


def _is_remote(href: str) -> bool:
    return href.startswith(("http://", "https://", "//", "data:", "blob:"))


def _resolve(root: str, base_dir: str, href: str) -> str | None:
    """Root-confined path for a relative href, or None when unusable."""
    href = _norm(href)
    if not href or _is_remote(href):
        return None
    if href.startswith("/"):
        candidate = os.path.join(root, href.lstrip("/"))
    else:
        candidate = os.path.join(base_dir, href)
    real_root = os.path.realpath(root)
    real = os.path.realpath(candidate)
    if real != real_root and not real.startswith(real_root + os.sep):
        return None
    return real


def _size(path: str | None) -> int | None:
    if path is None or not os.path.isfile(path):
        return None
    return os.path.getsize(path)


def _css_blocks(css_text: str, start_line: int) -> list[dict]:
    """Extract @font-face declarations as {line, family, display, urls}."""
    out = []
    for m in _FONT_FACE.finditer(css_text):
        body = m.group(1)
        line = start_line + css_text.count("\n", 0, m.start())
        fam = re.search(r"font-family\s*:\s*['\"]?([^;'\"]+)", body, re.I)
        disp = _DISPLAY.search(body)
        urls = [_norm(u) for u in _URL.findall(body)]
        out.append({
            "line": line,
            "family": fam.group(1).strip() if fam else "",
            "display": disp.group(1).lower() if disp else None,
            "urls": [u for u in urls if u],
        })
    return out


def analyze_html(text: str, fname: str, root: str,
                 hero_budget_kb: int = 300,
                 font_budget_kb: int = 150) -> dict:
    """Audit one page. Returns {file, findings, advisories, stats}."""
    col = _Collector()
    col.feed(text)
    col.close()
    base_dir = os.path.dirname(os.path.join(root, fname))
    findings: list[dict] = []
    advisories: list[dict] = []

    def add(bucket, line, kind, detail):
        bucket.append({"file": fname, "line": line, "kind": kind,
                       "detail": detail})

    # --- linked stylesheets (local only) + inline styles -> CSS corpus
    css_corpus: list[tuple[int, str]] = list(col.inline_css)
    for link in col.links:
        if "stylesheet" not in link["rels"]:
            continue
        path = _resolve(root, base_dir, link["href"])
        if path is None or not os.path.isfile(path):
            continue
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            css_corpus.append((1, fh.read()))
    font_faces: list[dict] = []
    for start_line, css_text in css_corpus:
        font_faces.extend(_css_blocks(css_text, start_line))
        for u in _URL.findall(css_text):
            col.refs.add(_norm(u))

    # --- P1/P2/P3 + A1 over preload hints
    seen: dict[tuple, int] = {}
    hero_hrefs: list[str] = []
    font_hrefs: set[str] = set()
    for link in col.links:
        rels = set(link["rels"])
        if not (rels & _PRELOAD_RELS):
            continue
        href = _norm(link["href"])
        key = (tuple(sorted(rels)), href)
        if key in seen:
            add(findings, link["line"], "preload_duplicate",
                f"{'/'.join(sorted(rels))} {href} already hinted at line "
                f"{seen[key]}")
        else:
            seen[key] = link["line"]
        if "preload" in rels:
            if link["as"] not in _AS_OK:
                add(findings, link["line"], "preload_as_missing",
                    f"preload {href} has as={link['as']!r}")
            if link["as"] == "font" and not link["crossorigin"]:
                add(findings, link["line"], "preload_font_no_crossorigin",
                    f"font preload {href} lacks crossorigin; double fetch")
            if link["as"] == "image":
                hero_hrefs.append(href)
        if link["as"] == "font":
            font_hrefs.add(href)
        if href and href not in col.refs:
            add(advisories, link["line"], "preload_unreferenced",
                f"{href} is preloaded but never referenced")

    # --- F1/F2/A2 over @font-face blocks
    for ff in font_faces:
        disp = ff["display"]
        label = ff["family"] or "?"
        if disp is None:
            add(findings, ff["line"], "font_display_missing",
                f"@font-face {label} has no font-display (auto => FOIT risk)")
        elif disp == "block":
            add(findings, ff["line"], "font_display_blocking",
                f"@font-face {label} uses font-display:block (invisible text)")
        elif disp == "auto":
            add(advisories, ff["line"], "font_display_auto",
                f"@font-face {label} uses font-display:auto; prefer swap")
        for u in ff["urls"]:
            font_hrefs.add(u)

    # --- B1 hero budget: preloaded images + first in-body candidate
    hero_candidates: list[str] = list(hero_hrefs)
    first_media = None
    if col.images:
        first_media = col.images[0]
    elif col.posters:
        first_media = col.posters[0]
    if first_media and _norm(first_media["src"]) not in hero_candidates:
        hero_candidates.append(_norm(first_media["src"]))

    hero_bytes = 0
    hero_measured: list[str] = []
    hero_unknown: list[str] = []
    for href in hero_candidates:
        if not href:
            continue
        size = _size(_resolve(root, base_dir, href))
        if size is None:
            hero_unknown.append(href)
        else:
            hero_bytes += size
            hero_measured.append(href)
    if hero_bytes > hero_budget_kb * 1024:
        add(findings, first_media["line"] if first_media else 0,
            "hero_budget_exceeded",
            f"{hero_bytes} B across {len(hero_measured)} hero asset(s) > "
            f"{hero_budget_kb} KiB budget")
    for href in hero_unknown:
        shown = href if len(href) <= 120 else href[:117] + "..."
        add(advisories, 0, "hero_budget_unknown",
            f"hero candidate {shown} has unmeasurable bytes")

    # --- B2 font budget
    font_bytes = 0
    font_measured: list[str] = []
    for href in sorted(font_hrefs):
        size = _size(_resolve(root, base_dir, href))
        if size is not None:
            font_bytes += size
            font_measured.append(href)
    if font_bytes > font_budget_kb * 1024:
        add(findings, 0, "font_budget_exceeded",
            f"{font_bytes} B across {len(font_measured)} font file(s) > "
            f"{font_budget_kb} KiB budget")

    key = lambda v: (v["file"], v["line"], v["kind"], v["detail"])
    return {
        "file": fname,
        "findings": sorted(findings, key=key),
        "advisories": sorted(advisories, key=key),
        "stats": {
            "preload_hints": sum(1 for l in col.links
                                 if set(l["rels"]) & _PRELOAD_RELS),
            "font_faces": len(font_faces),
            "hero_bytes": hero_bytes,
            "hero_assets": len(hero_measured),
            "font_bytes": font_bytes,
            "font_files": len(font_measured),
        },
    }


def audit(root: str, hero_budget_kb: int = 300,
          font_budget_kb: int = 150) -> dict:
    pages = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if not name.lower().endswith((".html", ".htm")):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            try:
                with open(full, "r", encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError as exc:
                pages.append({"file": rel, "findings": [
                    {"file": rel, "line": 0, "kind": "read_error",
                     "detail": str(exc)}], "advisories": [], "stats": {}})
                continue
            pages.append(analyze_html(text, rel, root, hero_budget_kb,
                                      font_budget_kb))
    findings = [f for p in pages for f in p["findings"]]
    advisories = [a for p in pages for a in p["advisories"]]
    by_kind: dict[str, int] = {}
    for item in findings + advisories:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": root,
        "hero_budget_kb": hero_budget_kb,
        "font_budget_kb": font_budget_kb,
        "pages": pages,
        "findings": findings,
        "advisories": advisories,
        "by_kind": dict(sorted(by_kind.items())),
        "counts": {
            "pages": len(pages),
            "findings": len(findings),
            "advisories": len(advisories),
        },
    }


def render_md(payload: dict) -> str:
    c = payload["counts"]
    out = [
        "# Preload & font-budget audit",
        "",
        f"- root: `{payload['root']}`",
        f"- pages: {c['pages']}",
        f"- hero budget: {payload['hero_budget_kb']} KiB · "
        f"font budget: {payload['font_budget_kb']} KiB",
        f"- findings: {c['findings']} · advisories: {c['advisories']}",
        "",
        "## Findings",
        "",
    ]
    if payload["findings"]:
        out += ["| file | line | kind | detail |", "|---|---|---|---|"]
        for f in payload["findings"]:
            out.append(f"| `{f['file']}` | {f['line']} | {f['kind']} | "
                       f"{f['detail']} |")
    else:
        out.append("_none_")
    out += ["", "## Advisories", ""]
    if payload["advisories"]:
        out += ["| file | line | kind | detail |", "|---|---|---|---|"]
        for a in payload["advisories"]:
            out.append(f"| `{a['file']}` | {a['line']} | {a['kind']} | "
                       f"{a['detail']} |")
    else:
        out.append("_none_")
    out += ["", "## Pages", "", "| file | hints | @font-face | hero B | "
            "font B |", "|---|---|---|---|---|"]
    for p in payload["pages"]:
        s = p["stats"]
        out.append(f"| `{p['file']}` | {s.get('preload_hints', 0)} | "
                   f"{s.get('font_faces', 0)} | {s.get('hero_bytes', 0)} | "
                   f"{s.get('font_bytes', 0)} |")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site")
    ap.add_argument("--hero-budget-kb", type=int, default=300)
    ap.add_argument("--font-budget-kb", type=int, default=150)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if not os.path.isdir(args.root):
        print(f"error: root not a directory: {args.root}", file=sys.stderr)
        return 1
    payload = audit(args.root, args.hero_budget_kb, args.font_budget_kb)
    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        if args.md or not args.json:
            print(render_md(payload), end="")
    return 2 if payload["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
