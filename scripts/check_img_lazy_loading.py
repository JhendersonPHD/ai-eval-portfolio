#!/usr/bin/env python3
"""check_img_lazy_loading.py — STRICT SFW below-fold LAZY-LOAD + ASYNC-DECODE
audit for portfolio HTML (JSON + MD report).

Pure stdlib (``html.parser`` + ``json`` + ``re`` + ``pathlib``), read-only,
offline: no network, no browser, no third-party parser.

Why this exists next to ``scripts/check_html_media.py`` (W58). W58's R2 owns
"past the first N images must carry SOME loading attribute" — an explicit
``loading="eager"`` passes R2. This CLI is the STRICTER off-screen-fetch
gate: below-the-fold images must declare ``loading="lazy"`` (Chrome
modern-web-guidance: defer off-screen requests so bandwidth goes to the LCP
resource — https://developer.chrome.com/docs/modern-web-guidance/guides/performance/optimize-image-priority ;
web.dev fetch-priority — https://web.dev/articles/fetch-priority), and it
owns the DECODE axis W58 never touches: ``decoding="async"`` keeps image
decoding off the main thread (MDN
https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/img#decoding).
It also adds the inverse LCP law W58 lacks: lazy-loading the FIRST image
(the hero/LCP candidate) delays LCP — the Lighthouse ``lcp-lazy-loaded``
audit — reported here as advisory, never silently.

Fold model: static, deterministic, no browser. Within each page, the first
``--fold-imgs`` ``<img>`` elements in document order are ABOVE the fold
(default 3, the W58 convention); everything past them is BELOW. Height-based
estimation is deliberately NOT done: it needs computed layout and would make
the report irreproducible offline.

Laws
----
L1 ``below_fold_missing_lazy``      [error] below-fold ``<img>`` without
                                    ``loading="lazy"``. Exempt (never
                                    flagged): ``data:``/``blob:`` src (the
                                    bytes are already in-document, lazy is a
                                    no-op — web.dev); explicit
                                    ``loading="eager"`` COMBINED WITH
                                    ``fetchpriority="high"`` (a deliberate
                                    LCP candidate); tags inside a
                                    ``<noscript>``/``<template>``/``<dialog>``
                                    subtree or carrying ``hidden`` /
                                    ``aria-hidden="true"`` themselves (never
                                    in a rendered viewport). A bare
                                    ``loading="eager"`` with no
                                    fetchpriority IS flagged: eager on an
                                    off-screen image is exactly the bandwidth
                                    steal this gate exists to catch.
L2 ``below_fold_missing_async_decode`` [error] below-fold ``<img>`` whose
                                    ``decoding`` is absent or ``"sync"``.
                                    Same subtree exemptions as L1.
L3 ``lcp_lazy_risk``                [advisory] the FIRST image of a page has
                                    ``loading="lazy"`` without
                                    ``fetchpriority="high"`` — Lighthouse
                                    lcp-lazy-loaded: the hero must be fetched
                                    at once.
L4 ``hero_missing_fetchpriority``   [advisory] the FIRST image has no
                                    ``fetchpriority="high"`` and no
                                    ``loading="lazy"`` — it is the likely LCP
                                    candidate and deserves an explicit
                                    priority hint.
L5 ``lazy_without_dimensions``      [advisory] ``loading="lazy"`` image
                                    without BOTH positive ``width`` and
                                    ``height`` — no reserved box means the
                                    page jumps when the image lands (web.dev
                                    CLS law, complementing W99's C4 which is
                                    a strict error on every image).

SFW gate (fail-closed, checked BEFORE any output is written)
-----------------------------------------------------------
Every alt text and src path is word-tokenised against the banned
explicit-vocabulary list (same law as wave 98's
``showcase_readme_table.py`` and wave 99's ``check_alt_coverage.py``). Any
hit -> rc 3, offending page+token named on stderr, NO JSON/MD written. The
portfolio is strictly SFW by charter.

Findings are sorted by (page, line, law, detail); the payload carries no
clock and no randomness, so two runs are byte-identical. Payload paths are
site-relative POSIX — never absolute, never the home directory.

Payload schema: l3-portfolio/img-lazy-loading/v1
Exit codes: 0 clean · 1 findings (errors, or advisories with --strict-advisories)
· 2 usage / IO error · 3 SFW law violation.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/img-lazy-loading/v1"

DEFAULT_FOLD_IMGS = 3

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

_WORD_RE = re.compile(r"[a-z]+")
_INT_RE = re.compile(r"^\s*(\d+)\s*$")
_INLINE_HIDDEN_RE = re.compile(r"display\s*:\s*none", re.I)
NOLOAD_PARENTS = {"noscript", "template", "dialog"}
VOID_ELEMENTS = {"img", "br", "hr", "input", "meta", "link", "source",
                 "track", "wbr", "area", "base", "col", "embed", "param"}


def _tokens(text: str) -> List[str]:
    return _WORD_RE.findall((text or "").lower())


def sfw_scan(alt: str, src: str) -> Optional[str]:
    """Return the first banned token found in alt or src, else None."""
    for tok in _tokens(alt):
        if tok in BANNED_SFW_TOKENS:
            return tok
    for tok in _tokens(re.sub(r"[/\\._\-]+", " ", src or "")):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


class SfwViolation(RuntimeError):
    """Banned explicit vocabulary found; the report is NOT written."""


class _ImgCollector(HTMLParser):
    """Collect every rendered ``<img>`` with line, ordinal and exemptions."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: List[Dict[str, Any]] = []
        self._stack: List[str] = []
        self._suppress_depth: Optional[int] = None

    def _suppressed(self) -> bool:
        return self._suppress_depth is not None

    def handle_starttag(self, tag: str, attrs: List) -> None:
        merged: Dict[str, Any] = {}
        for name, value in attrs:
            if name not in merged:
                merged[name] = value
        if tag == "img":
            if not self._suppressed():
                merged["_line"] = self.getpos()[0]
                merged["_ordinal"] = len(self.imgs)
                self.imgs.append(merged)
            return
        if tag in VOID_ELEMENTS:
            return
        self._stack.append(tag)
        hide_here = (tag in NOLOAD_PARENTS
                     or ("hidden" in merged)
                     or (merged.get("aria-hidden") or "").strip().lower() == "true"
                     or bool(_INLINE_HIDDEN_RE.search(merged.get("style") or "")))
        if hide_here and self._suppress_depth is None:
            self._suppress_depth = len(self._stack)

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_ELEMENTS:
            return
        # pop to the nearest matching open (tolerate sloppy void/self-close)
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i] == tag:
                del self._stack[i:]
                break
        if self._suppress_depth is not None and len(self._stack) < self._suppress_depth:
            self._suppress_depth = None


def _positive_int(value: Optional[str]) -> bool:
    m = _INT_RE.match(value or "")
    return bool(m) and int(m.group(1)) > 0


def judge_page(imgs: List[Dict[str, Any]], *, fold_imgs: int
               ) -> List[Dict[str, Any]]:
    """Return sorted finding dicts (law/line/detail) for one page."""
    out: List[Dict[str, Any]] = []

    def add(ordinal: int, line: int, law: str, detail: str) -> None:
        out.append({"ordinal": ordinal, "line": line, "law": law,
                    "detail": detail})
    for img in imgs:
        ordinal = img["_ordinal"]
        line = img["_line"]
        src = img.get("src") or "(no src)"
        loading = (img.get("loading") or "").strip().lower()
        decoding = (img.get("decoding") or "").strip().lower()
        fetch = (img.get("fetchpriority") or "").strip().lower()
        hidden_self = ("hidden" in img
                       or (img.get("aria-hidden") or "").strip().lower() == "true")
        in_fold = ordinal < fold_imgs
        noop_src = (img.get("src") or "").strip().lower().startswith(("data:", "blob:"))
        if in_fold:
            if loading == "lazy" and fetch != "high":
                add(ordinal, line, "L3 lcp_lazy_risk", f"src={src}")
            elif fetch != "high" and loading != "lazy":
                add(ordinal, line, "L4 hero_missing_fetchpriority",
                    f"src={src}")
        else:
            deliberate_lcp = loading == "eager" and fetch == "high"
            if not hidden_self and not noop_src:
                if loading != "lazy" and not deliberate_lcp:
                    add(ordinal, line, "L1 below_fold_missing_lazy",
                        f"src={src} loading={loading or '(absent)'}")
                if decoding != "async":
                    add(ordinal, line, "L2 below_fold_missing_async_decode",
                        f"src={src} decoding={decoding or '(absent)'}")
            if loading == "lazy" and not (_positive_int(img.get("width"))
                                          and _positive_int(img.get("height"))):
                add(ordinal, line, "L5 lazy_without_dimensions", f"src={src}")
    return out


def audit_site(site: Path, *, pages: Optional[List[Path]] = None,
               fold_imgs: int = DEFAULT_FOLD_IMGS
               ) -> Dict[str, Any]:
    """Scan pages; raise SfwViolation before producing any payload text."""
    if pages is None:
        pages = sorted(site.rglob("*.html"))
    findings: List[Dict[str, Any]] = []
    img_count = 0
    for page in pages:
        rel = page.relative_to(site).as_posix()
        text = page.read_text(encoding="utf-8", errors="replace")
        parser = _ImgCollector()
        parser.feed(text)
        parser.close()
        img_count += len(parser.imgs)
        for img in parser.imgs:
            hit = sfw_scan(img.get("alt") or "", img.get("src") or "")
            if hit:
                raise SfwViolation(f"{rel}: banned token {hit!r}")
        for f in judge_page(parser.imgs, fold_imgs=fold_imgs):
            findings.append({"page": rel, "line": f["line"],
                             "law": f["law"], "detail": f["detail"]})
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    by_law = Counter(f["law"] for f in findings)
    errors = sum(n for law, n in by_law.items() if law.startswith(("L1", "L2")))
    return {
        "schema": SCHEMA,
        "pages": len(pages),
        "imgs": img_count,
        "fold_imgs": fold_imgs,
        "summary": {"findings": len(findings), "errors": errors,
                    "advisories": len(findings) - errors,
                    "by_law": dict(sorted(by_law.items()))},
        "findings": findings,
        "clean": errors == 0,
        "clean_strict": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    s = payload["summary"]
    lines = [
        "# Portfolio image lazy-loading audit (mm2 W100)",
        "",
        f"Schema: `{payload['schema']}` · pages {payload['pages']} · "
        f"<img> tags {payload['imgs']} · errors {s['errors']} · "
        f"advisories {s['advisories']}",
        "",
        f"Fold model: first {payload['fold_imgs']} <img> per page above the "
        "fold (document order, static; W58 convention).",
        "",
        "| page | line | law | detail |",
        "|---|---|---|---|",
    ]
    for f in payload["findings"]:
        lines.append(f"| `{f['page']}` | {f['line']} | {f['law']} "
                     f"| {f['detail']} |")
    if not payload["findings"]:
        lines.append("| — | — | clean | every below-fold <img> declares "
                     "loading=lazy + decoding=async |")
    lines += ["", "## Counts by law", ""]
    if s["by_law"]:
        lines += [f"- `{law}`: {n}" for law, n in s["by_law"].items()]
    else:
        lines.append("- none")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="strict SFW below-fold lazy-load + async-decode auditor "
                    "(HTML -> JSON + MD)")
    ap.add_argument("--site", default=None,
                    help="site dir to sweep (default: <repo>/site)")
    ap.add_argument("--page", default=None,
                    help="audit ONE page (relative to --site) instead of a sweep")
    ap.add_argument("--fold-imgs", type=int, default=DEFAULT_FOLD_IMGS,
                    help="images per page counted ABOVE the fold (default 3)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="non-zero exit on advisories too (L3/L4/L5)")
    ap.add_argument("--json", action="store_true", help="JSON payload on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report here")
    ap.add_argument("--json-out", default=None, help="write the JSON payload here")
    args = ap.parse_args(argv)

    repo = Path(__file__).resolve().parent.parent
    site = Path(args.site) if args.site else repo / "site"
    try:
        if not site.is_dir():
            raise OSError(f"site dir not found: {site}")
        if args.fold_imgs < 0:
            raise OSError(f"--fold-imgs must be >= 0: {args.fold_imgs}")
        pages = None
        if args.page:
            target = site / args.page
            if not target.is_file():
                raise OSError(f"page not found: {target}")
            pages = [target]
        try:
            payload = audit_site(site, pages=pages, fold_imgs=args.fold_imgs)
        except SfwViolation as exc:
            print(f"check_img_lazy_loading: SFW LAW VIOLATION — report NOT "
                  f"written: {exc}", file=sys.stderr)
            return 3
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    print(json.dumps(payload, indent=1) if args.json else render_md(payload))
    if args.strict_advisories:
        return 0 if payload["clean_strict"] else 1
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
