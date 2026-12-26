#!/usr/bin/env python3
"""check_hero_media_preload_hint_cli.py — LCP hero image/poster <-> preload
HINT JOIN auditor (W214). Read-only, stdlib-only, offline, deterministic
(no clock, no mtime; findings sorted page->line->law; JSON via
``json.dumps(sort_keys=True)`` so two runs are byte-identical).

WHY THIS TOOL EXISTS (incumbents read first; all stay in force)
---------------------------------------------------------------
The preload territory has four owners, and none of them asks the HERO-side
question — "does the page's LCP candidate actually HAVE a valid hint?":

  * ``../scripts/html_preload_hint_audit_cli.py`` (W138) and its sibling
    ``../scripts/html_preload_link_audit_cli.py`` (W151) own the HINT side:
    for every ``<link rel=preload>`` that EXISTS they gate `as` presence,
    as<->type parity, crossorigin mode, broken local href, duplicate
    ``(as, href)`` pairs, unused hints. A page whose hero has NO hint at all
    produces no hint to judge — the incumbent is silent.
  * ``scripts/font_preload_coverage_cli.py`` (W266) owns the font
    preload<->@font-face join only. ``scripts/check_font_preload_parity.py``
    (W203) owns @font-face internals; its F2 merely census-cites W266.
  * ``scripts/check_img_lazy_loading.py`` (W100) L4 is the closest neighbour:
    advisory ``hero_missing_fetchpriority`` on the FIRST image. It never
    looks at a ``<link rel=preload>`` — a hero rescued by a valid preload
    (no fetchpriority attr) would read as a defect to it, and a hero wearing
    ``fetchpriority=high`` with a BROKEN hint (wrong `as`, unmatchable
    srcset, duplicated) reads as fine.

This CLI owns the JOIN plus the two hint-join laws the hint-side auditors
cannot express: an ``as=`` destination that contradicts what the resource
IS on this page (a poster preloaded as=fetch), and a hint that cannot match
the request the browser will actually make (href outside the hero's srcset
candidates). Duplicate detection here is scoped to HERO hrefs regardless of
``as`` (W138 A3 only catches byte-identical ``(as, href)`` pairs and is an
advisory — a hero preloaded once ``as=image`` and once ``as=video`` passes
A3 while the browser downloads it twice).

HERO DEFINITION (conservative, stated so the census is honest)
--------------------------------------------------------------
A per-page hero candidate is:
  H-a the FIRST ``<img>`` with a non-empty local ``src`` in <body> document
      order, PLUS any ``<img>`` whose class/id matches the hero vocabulary
      (hero|lcp|banner|cover) or that declares ``fetchpriority=high``;
  H-b the ``poster`` of the FIRST ``<video>`` in <body> document order.
Carve-outs that KEEP a tag out of the F1 judgment (counted, never charged):
  ``loading="lazy"`` (below-fold by the author's own declaration — W100's
  axis), and a declared box smaller than ``--min-area`` px^2 (default
  400*250 = 100 000: a logo/nav mark is not the LCP element; a tag with no
  numeric width/height attrs is NOT size-excluded, since CSS may size it).
Only LOCAL http-less hrefs are judged; ``data:``/``blob:``/remote heroes are
census'd (a preloaded data URI is meaningless offline, and remote bytes are
W138 A4's disclosure territory).

LAWS (schema ``l3-portfolio/hero-media-preload-hint/v1``)
---------------------------------------------------------
F1 ``hero_not_prioritized``   [finding] a local hero (H-a/H-b) that neither
   a valid page-level ``<link rel=preload>`` hint (resolved-href match AND
   ``as=image``, the only destination that matches an image/poster fetch)
   NOR ``fetchpriority="high"`` on the tag itself prioritizes. web.dev /
   Lighthouse prioritize-lcp-image: without one of the two the hero waits
   behind CSS+script discovery, delaying LCP.
F2 ``poster_hint_wrong_destination`` [finding] a preload hint whose resolved
   href equals a video POSTER url on the page while ``as`` != ``image``.
   The poster is fetched as an image; ``as=video`` (or fetch/script) sets a
   different request destination, so the hint can NEVER match the consumer
   request — the browser downloads the file twice and discards one fetch.
   W138 E2 checks as<->TYPE parity only; a hint with no ``type`` sails past
   it. This law is poster-anchored (the resource's ROLE on this page), which
   no hint-side auditor models.
F3 ``srcset_hint_unmatchable`` [finding] the hero ``<img>`` declares a
   ``srcset`` and the page's hint gives only ``href``; the href resolves to
   a URL that is NOT one of the srcset candidates. The UA will fetch a
   candidate (possibly the same density the href names — no way to tell
   offline without imagesrcset), while the hint separately downloads the
   href: wasted high-priority bandwidth on the critical path. If the href
   IS among the candidates, this degrades to advisory A2 (the spec-correct
   form is ``imagesrcset``/``imagesizes`` so the UA picks ONE candidate).
F4 ``duplicate_hero_hint``    [finding] the same resolved hero href is
   preloaded more than once on one page, regardless of ``as``/``type``.
   Two hints with different destinations = two matching-eligible requests
   for one file. (Non-hero duplicates stay W138 A3's advisory territory.)
A1 ``hero_hint_in_body``      [advisory] the matching hint sits in <body>,
   not <head>: MDN rel=preload — a body-placed hint is discovered too late
   to reliably win the LCP race. Census'd + reported, never gates.
A2 ``srcset_hint_no_imagesrcset`` [advisory] see F3.
C1 ``remote_hint`` / C2 ``inline_hero`` census rows: hints or heroes whose
   scheme is remote/data/blob — counted, never judged (offline).

EXIT CODES: 0 no findings (advisories are PASS; ``--strict-advisories``
makes them rc1); 1 >=1 finding; 2 input law: root not a dir, no HTML under
root, ``--max-examples`` < 1, an out/json-out path inside the scanned root.

GUIDANCE (live-checked 2026-12-26 via search_hub web mode):
  * https://web.dev/articles/preload-critical-assets — a preload must match
    the consumer's request (destination + CORS) or it is downloaded twice;
    over-preloading competes with the critical resources it protects.
  * https://patrickstox.com/technical-seo/web-performance/resource-hints/
    and https://vitalsfixer.com/blog/resource-hints-guide (2026) — preload
    the LCP hero with the correct ``as``; ``fetchpriority=high`` is the
    lighter-weight alternative on the tag itself (they need not coexist).
  * MDN rel=preload: hint belongs in <head>; ``imagesrcset``+``imagesizes``
    exist precisely so a responsive hero is preloaded once at the chosen
    density. https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload

QUIRKS pinned by the tests:
  * href normalization strips query+fragment, collapses ``..``, treats
    ``/x`` as site-root-relative and ``x`` as page-dir-relative, and
    lowercases scheme+host only (path case is preserved — servers are
    case-sensitive). ``./a.webp`` == ``a.webp`` == ``sub/../a.webp``.
  * ``rel`` is a set: ``rel="preload prefetch"`` counts.
  * a srcset candidate = the FIRST whitespace-separated token of each comma
    part (the URL; descriptors like ``2x``/``480w`` follow it).
  * the same hint tag can satisfy F1 and trigger F3 on the same hero.
  * a page with no hero at all contributes 0 to every law and is counted in
    ``pages_without_hero``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/hero-media-preload-hint/v1"
FINDING_LAWS = ("F1", "F2", "F3", "F4")
ADVISORY_LAWS = ("A1", "A2")
ALL_LAWS = FINDING_LAWS + ADVISORY_LAWS

HERO_CLASS_RE = re.compile(r"(^|[\s\-_])(hero|lcp|banner|cover)([\s\-_]|$)", re.I)
VOID_TAGS = {"img", "br", "hr", "input", "meta", "link", "source", "area",
             "base", "col", "embed", "param", "track", "wbr"}


class InputLaw(Exception):
    """Bad invocation: rc 2, machine receipt still written when asked."""


def _collapse(path: str, absolute: bool) -> str:
    """Resolve ``.``/``..`` with a stack (PurePosixPath deliberately KEEPS
    ``..``, which would split one resource across two keys and hide F4)."""
    out: List[str] = []
    for seg in path.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if out and out[-1] != "..":
                out.pop()
            elif not absolute:
                out.append("..")
            continue
        out.append(seg)
    return ("/" if absolute else "") + "/".join(out)


def norm_href(url: str, page_rel: str, site_root: str) -> Tuple[str, str]:
    """Return (kind, key). kind in {local, remote, inline}; key = posix path
    relative to site root for locals, the raw url otherwise."""
    u = url.strip()
    if not u:
        return "inline", ""
    low = u.lower()
    if low.startswith(("data:", "blob:", "about:", "mailto:")):
        return "inline", u
    m = re.match(r"^[a-z][a-z0-9+.\-]*://", low)
    if m or low.startswith("//"):
        return "remote", u
    path_part = u.split("?", 1)[0].split("#", 1)[0]
    if not path_part:
        return "inline", u
    if path_part.startswith("/"):
        raw = path_part
        absolute = True
    else:
        raw = str(PurePosixPath(page_rel).parent / path_part)
        absolute = False
    return "local", _collapse(raw, absolute)


def srcset_candidates(srcset: str) -> List[str]:
    out = []
    for part in srcset.split(","):
        toks = part.split()
        if toks:
            out.append(toks[0])          # URL first; descriptor follows
    return out


class PageParser(HTMLParser):
    """Collects head/body position, preload hints, imgs, videos."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_body = False
        self.hints: List[Dict[str, Any]] = []
        self.imgs: List[Dict[str, Any]] = []
        self.videos: List[Dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        line = self.getpos()[0]
        if tag == "body":
            self.in_body = True
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "preload" in rel:
                self.hints.append({
                    "line": line, "href": a.get("href", ""),
                    "as": a.get("as", "").strip().lower(),
                    "srcset": a.get("imagesrcset", ""),
                    "in_head": not self.in_body,
                })
        elif tag == "img" and self.in_body:
            self.imgs.append({
                "line": line, "src": a.get("src", ""),
                "srcset": a.get("srcset", ""),
                "loading": a.get("loading", "").strip().lower(),
                "fetch": a.get("fetchpriority", "").strip().lower(),
                "names": (a.get("class", "") + " " + a.get("id", "")).strip(),
                "w": a.get("width", ""), "h": a.get("height", ""),
            })
        elif tag == "video" and self.in_body:
            self.videos.append({"line": line, "poster": a.get("poster", "")})

    def handle_startendtag(self, tag, attrs):  # <img ... />
        self.handle_starttag(tag, attrs)
        if tag in VOID_TAGS:
            pass


def declared_area(img: Dict[str, Any]) -> Optional[int]:
    try:
        w = int(re.sub(r"[^\d\-]", "", img["w"]) or "")
        h = int(re.sub(r"[^\d\-]", "", img["h"]) or "")
    except ValueError:
        return None
    if w > 0 and h > 0:
        return w * h
    return None


def pick_heroes(page: PageParser, page_rel: str, root: str,
                min_area: int) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    heroes: List[Dict[str, Any]] = []
    census = {"hero_lazy": 0, "hero_small": 0, "hero_inline": 0, "hero_remote": 0}
    first_img = None
    for img in page.imgs:
        if not img["src"].strip():
            continue
        first_img = img
        break
    seen_keys = set()

    def consider(tag: Dict[str, Any], kind: str, url: str) -> None:
        if not url.strip():
            return
        kind_u, key = norm_href(url, page_rel, root)
        if kind_u == "remote":
            census["hero_remote"] += 1
            return
        if kind_u == "inline":
            census["hero_inline"] += 1
            return
        if key in seen_keys:
            return
        seen_keys.add(key)
        heroes.append({"kind": kind, "key": key, "url": url,
                       "line": tag["line"], "img": tag if kind == "img" else None})

    for idx, img in enumerate(page.imgs):
        is_first = img is first_img
        is_hero = (is_first
                   or img["fetch"] == "high"
                   or bool(HERO_CLASS_RE.search(img["names"])))
        if not is_hero:
            continue
        if img["loading"] == "lazy":
            census["hero_lazy"] += 1
            continue
        area = declared_area(img)
        if area is not None and area < min_area:
            census["hero_small"] += 1
            continue
        consider(img, "img", img["src"])
    if page.videos:
        consider(page.videos[0], "poster", page.videos[0]["poster"])
    return heroes, census


def audit_page(page_rel: str, html_text: str, root: str,
               min_area: int) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    p = PageParser()
    p.feed(html_text)
    heroes, hc = pick_heroes(p, page_rel, root, min_area)

    hints = []
    remote_hints = 0
    for h in p.hints:
        kind_u, key = norm_href(h["href"], page_rel, root)
        if kind_u != "local":
            remote_hints += 1
            continue
        hints.append({**h, "key": key})

    findings: List[Dict[str, Any]] = []

    def add(law: str, line: int, detail: str) -> None:
        findings.append({"law": law, "page": page_rel, "line": line,
                         "detail": detail})

    # F4: duplicate resolved hero hrefs regardless of as/type
    by_key: Dict[str, List[Dict[str, Any]]] = {}
    for h in hints:
        by_key.setdefault(h["key"], []).append(h)
    hero_keys = {x["key"] for x in heroes}
    for key in sorted(by_key):
        grp = by_key[key]
        if key in hero_keys and len(grp) > 1:
            as_vals = sorted({g["as"] or "(none)" for g in grp})
            add("F4", grp[0]["line"],
                f"hero resource '{key}' preloaded {len(grp)}x on one page "
                f"(as values: {', '.join(as_vals)}) — differing destinations "
                f"match separately, so the file downloads twice; W138 A3 "
                f"only catches identical (as,href) pairs")

    for hero in sorted(heroes, key=lambda x: (x["line"], x["key"])):
        key = hero["key"]
        match_all = [h for h in hints if h["key"] == key]
        match_img = [h for h in match_all if h["as"] == "image"]
        fetch_high = hero["img"] is not None and hero["img"]["fetch"] == "high"
        if hero["kind"] == "poster":
            fetch_high = False
        if not match_img and not fetch_high:
            why = ("preload hints for it exist but none declares as=image "
                   "(the destination a poster fetch uses)" if match_all
                   else "no preload hint and no fetchpriority=high on the tag")
            add("F1", hero["line"],
                f"LCP {hero['kind']} '{key}' is not prioritized: {why} — "
                f"web.dev preload-critical-assets / Lighthouse "
                f"prioritize-lcp-image")
        for h in match_all:
            if h["as"] and h["as"] != "image":
                add("F2", h["line"],
                    f"hint as='{h['as']}' on hero resource '{key}': the "
                    f"browser fetches it as an image, so the hint's request "
                    f"destination can never match — double download (W138 E2 "
                    f"checks as<->type only; a typeless hint passes it)")
        if match_img and hero["img"] is not None and hero["img"]["srcset"]:
            cands = {norm_href(c, page_rel, root)[1]
                     for c in srcset_candidates(hero["img"]["srcset"])}
            h0 = match_img[0]
            if not h0["srcset"].strip():
                if key not in cands:
                    add("F3", h0["line"],
                        f"hero hint href '{key}' is not among the srcset "
                        f"candidates ({len(cands)} declared); the UA fetches "
                        f"a candidate while the hint downloads the href — "
                        f"MDN rel/preload imagesrcset exists for this")
                else:
                    add("A2", h0["line"],
                        f"hero hint href '{key}' IS a srcset candidate but "
                        f"carries no imagesrcset/imagesizes — the UA may "
                        f"choose a different density and the hint is wasted "
                        f"bytes; spec form is imagesrcset+imagesizes")
        if match_img and any(not h["in_head"] for h in match_img):
            add("A1", match_img[0]["line"],
                f"hero hint for '{key}' is placed in <body> — MDN "
                f"rel/preload: a late-discovered hint cannot reliably win "
                f"the LCP race")

    census = {
        "hints_local": len(hints), "hints_remote_or_inline": remote_hints,
        "heroes_local": len(heroes), "heroes_poster": sum(
            1 for x in heroes if x["kind"] == "poster"),
        **hc,
    }
    return findings, census


def walk_html(root: Path) -> List[Tuple[str, str]]:
    out = []
    for p in sorted(root.rglob("*.html")):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as e:                       # unreadable = InputLaw
            raise InputLaw(f"cannot read {p}: {e}") from e
        out.append((p.relative_to(root).as_posix(), text))
    return out


def audit(root: Path, min_area: int) -> Dict[str, Any]:
    all_find: List[Dict[str, Any]] = []
    census: Dict[str, int] = {}
    pages_with_hero = pages_without_hero = 0
    rels = walk_html(root)
    if not rels:
        raise InputLaw(f"no *.html under {root}")
    for page_rel, text in rels:
        f, c = audit_page(page_rel, text, str(root), min_area)
        all_find.extend(f)
        for k, v in c.items():
            census[k] = census.get(k, 0) + v
        if c["heroes_local"]:
            pages_with_hero += 1
        else:
            pages_without_hero += 1
    all_find.sort(key=lambda x: (x["page"], x["line"], x["law"]))
    counts = {law: sum(1 for x in all_find if x["law"] == law)
              for law in ALL_LAWS}
    census["pages_scanned"] = len(rels)
    census["pages_with_hero"] = pages_with_hero
    census["pages_without_hero"] = pages_without_hero
    return {"schema": SCHEMA, "version": VERSION, "root": str(root),
            "findings": all_find, "law_counts": counts, "census": census}


def render_md(rep: Dict[str, Any], top: int, strict: bool) -> str:
    lines = [f"# Hero media preload-hint join (schema `{SCHEMA}`, v{VERSION})",
             "",
             f"- root: `{rep['root']}`",
             f"- pages scanned: {rep['census']['pages_scanned']} "
             f"(with hero: {rep['census']['pages_with_hero']}, "
             f"without: {rep['census']['pages_without_hero']})",
             f"- heroes local: {rep['census']['heroes_local']} "
             f"(poster: {rep['census']['heroes_poster']}), "
             f"lazy-skipped: {rep['census']['hero_lazy']}, "
             f"small-skipped: {rep['census']['hero_small']}, "
             f"inline: {rep['census']['hero_inline']}, "
             f"remote: {rep['census']['hero_remote']}",
             f"- hints local: {rep['census']['hints_local']}, "
             f"remote/inline: {rep['census']['hints_remote_or_inline']}",
             f"- findings: {sum(rep['law_counts'][l] for l in FINDING_LAWS)}"
             f"  advisories: {sum(rep['law_counts'][l] for l in ADVISORY_LAWS)}"
             f"  (strict_advisories: {str(strict).lower()})",
             "", "| law | count |", "|---|---|"]
    for law in ALL_LAWS:
        lines.append(f"| {law} | {rep['law_counts'][law]} |")
    lines.append("")
    shown = rep["findings"][:top]
    if shown:
        lines.append("## Rows")
        lines.append("")
        for f in shown:
            lines.append(f"- `{f['law']}` {f['page']}:{f['line']} — {f['detail']}")
        if len(rep["findings"]) > top:
            lines.append(f"- … {len(rep['findings']) - top} more rows "
                         f"(--max-examples {top})")
    else:
        lines.append("No findings, no advisories.")
    return "\n".join(lines) + "\n"


def _guard_out(out: Optional[str], roots: List[Path]) -> None:
    if not out:
        return
    p = Path(out).resolve()
    for r in roots:
        if r in p.parents or p == r:
            raise InputLaw(f"refusing to write {out} inside scanned root {r}")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_hero_media_preload_hint_cli.py",
        description="LCP hero image/poster <-> preload hint join audit "
                    "(read-only, offline, deterministic)")
    ap.add_argument("--root", required=True, help="site directory to scan")
    ap.add_argument("--out", help="write the Markdown report here")
    ap.add_argument("--json-out", help="write the machine receipt here")
    ap.add_argument("--max-examples", type=int, default=120,
                    help="rows printed in the Markdown (default 120)")
    ap.add_argument("--min-area", type=int, default=100000,
                    help="a hero img whose declared w*h is below this is a "
                         "logo, not LCP (default 400*250)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories A1/A2 flip rc to 1")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        root = Path(args.root)
        if not root.is_dir():
            raise InputLaw(f"root not a directory: {args.root}")
        if args.max_examples < 1:
            raise InputLaw("--max-examples must be >= 1")
        if args.min_area < 1:
            raise InputLaw("--min-area must be >= 1")
        roots = [root.resolve()]
        _guard_out(args.out, roots)
        _guard_out(args.json_out, roots)
        rep = audit(root, args.min_area)
    except InputLaw as e:
        print(f"INPUT-LAW: {e}", file=sys.stderr)
        return 2

    nf = sum(rep["law_counts"][l] for l in FINDING_LAWS)
    na = sum(rep["law_counts"][l] for l in ADVISORY_LAWS)
    if args.out:
        Path(args.out).write_text(
            render_md(rep, args.max_examples, args.strict_advisories),
            encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if not args.quiet:
        print(json.dumps({"root": rep["root"], "law_counts": rep["law_counts"],
                          "census": rep["census"]}, sort_keys=True))
    if nf:
        return 1
    if na and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
