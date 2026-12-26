#!/usr/bin/env python3
"""check_img_lazy_policy.py — eager below-fold BYTE-DEBT gate (W200, 2026-12-26).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime in output;
findings sorted by page -> law -> line; JSON emitted with ``sort_keys=True``).
Walks every ``*.html`` under ``--root`` RECURSIVELY, collects ``<img>``
elements with ``html.parser`` and resolves each below-fold image that the page
does NOT defer against its real on-disk size, then fails pages whose eager
payload exceeds a budget.

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force).
The lane already ships FOUR lazy/CLS attribute auditors, and every PRESENCE
law is owned:

  * ``check_img_lazy_cls.py`` (FT5 w345) — L1 below-fold lazy presence,
    L2 CLS box reservation. Presence only; never reads a byte.
  * ``check_img_lazy_loading.py`` (W100) — L1 below-fold missing lazy
    [error], L2 missing async-decode, L3-L5 advisories. No file I/O.
  * ``check_img_loading_attrs.py`` (W113) — L1/L2 attribute legality,
    L3 missing lazy, L4 box unreserved, L5 reserved-box-LIES (reads raster
    HEADER dims for truth-vs-claim; never reads total file SIZE).
  * ``img_lazy_loading_audit_cli.py`` (W438) — below-fold lazy + async gate.
  * ``tools/cls_dimension_lint.py`` (ft5 W350) — img/video/iframe missing
    dimensions laws.
  * ``check_asset_byte_budget.py`` — page/asset KB budgets, but its budget is
    total media per page; it never splits bytes by LAZY POLICY, so a page can
    sit under budget while forcing every gallery byte through the critical
    path.
  * parent-repo ``html_img_lazy_audit_cli.py`` (W135) — attribute presence +
    fetchpriority conflicts in the PARENT tree, not this repo.

What nothing answers is the question the owner actually gets: "the attributes
are already flaggable — HOW MANY BYTES does fixing them save, and on which
pages?" web.dev measures that native lazy loading has "a very clear positive
effect on reducing the number of image bytes"
(https://web.dev/articles/lcp-lazy-loading); the lazy-loading guide instructs
"Lazy Load Below-the-Fold Images" and "Include Width and Height"
(https://web.dev/learn/performance/lazy-load-images-and-iframe-elements;
https://web.dev/articles/browser-level-image-lazy-loading; Chrome image
priority guidance
https://developer.chrome.com/docs/modern-web-guidance/guides/performance/optimize-image-priority
— all live-checked via search_hub 2026-12-26). This CLI turns that guidance
into a BUDGETED, RANKED error surface: per page, the sum of on-disk bytes of
below-fold images the browser will download eagerly, versus ``--max-eager-kb``.

Fold model (byte-comparable with the W100/W113 convention): within each page
the first ``--fold-imgs`` (default 3) collected ``<img>`` elements are the
above-fold/hero zone and never counted; everything past them is BELOW. An
image is EAGER (counted toward debt) when ``loading`` is absent, or is a value
outside {lazy} after strip+lower (``eager``, ``auto``, or an invalid token the
spec downgrades to auto = browser may load eagerly — the W113 L1 state).
Excluded from the debt census exactly as W100/W113 exclude them from their
lazy laws, so the tools never disagree about scope: ``data:``/``blob:``
sources (already in-document; lazy is a no-op), lazysizes-style placeholders
(no ``src`` + any ``data-src``/``data-srcset`` pending attribute — not fetched
yet), self-hidden images (``hidden`` or ``aria-hidden="true"`` — never reach a
rendered viewport), images inside ``<template>`` (never rendered) or
``<noscript>`` (not fetched when JS is on). Remote ``http(s)``/protocol-
relative sources and LOCAL FILES THAT DO NOT EXIST cannot be sized here: they
land in the ``uncounted`` census and raise advisory A3 when below-fold, so a
page never gets a clean bill of bytes for holes in the map.

Laws (schema ``l3-portfolio/img-lazy-policy/v1``):

Errors (rc 1):

 E1 eager_below_fold_byte_debt   page-level: the summed on-disk bytes of
      below-fold eager images exceed ``--max-eager-kb`` (default 200). One
      finding per page; detail lists the top contributors with exact KB.
 E2 fat_eager_below_fold_asset   a SINGLE below-fold eager local image whose
      file exceeds ``--max-single-eager-kb`` (default 150) — one fat file
      alone can starve the critical path (charts/PNG galleries are the usual
      culprits on this site).

Advisories (rc-neutral; ``--strict-advisories`` promotes them to rc 1):

 A1 debt_image_box_unreserved    an EAGER below-fold image in the debt set
      lacks width AND/OR height — it costs bytes NOW and shifts layout later.
      Intersection signal only: the standalone dimension laws stay owned by
      W113 L4 / W345 L2 / W350 L1; this law never fires for a deferred image.
 A2 far_below_fold_eager_bytes   eager below-fold image at ordinal >=
      fold+2 (safely out of any reasonable viewport margin) with its KB — the
      cheapest fix on the page: one attribute, measured payoff.
 A3 uncounted_below_fold_asset   below-fold img with a remote or MISSING
      local source: bytes unknown to this budget; resolve or defer it.

Input law: ``--root`` missing or not a directory -> rc 2 with stderr, no
traceback. SFW law: page text is scanned with the lane's single shared token
list imported from ``check_srcset_width_audit.BANNED_SFW_TOKENS`` (no third
copy in this repo, per the W199 convention), matched on WORD boundaries
exactly like the sibling W197 gate (analysis never trips 'anal'); a hit exits
rc 3 naming only the offending PAGE, never the matched text.
``site/page.html`` is NEVER READ (hard-excluded at walk time; owner
directive).

exit codes: 0 clean · 1 findings (or advisories with --strict-advisories)
· 2 input law · 3 SFW refusal.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from check_srcset_width_audit import BANNED_SFW_TOKENS  # noqa: E402

SCHEMA = "l3-portfolio/img-lazy-policy/v1"
DEFAULT_ROOT = "site"
DEFAULT_FOLD_IMGS = 3
DEFAULT_MAX_EAGER_KB = 200.0
DEFAULT_MAX_SINGLE_EAGER_KB = 150.0
EXCLUDED_NAME = "page.html"  # owner directive: never read

_PLACEHOLDER_ATTRS = ("data-src", "data-srcset", "data-original",
                      "data-lazy-src")
_ERROR_LAWS = ("E1", "E2")
_WORD_RE = re.compile(r"[a-z]+")


# ---------------------------------------------------------------------------
# SFW gate (shared list, word-boundary match, never echoed)
# ---------------------------------------------------------------------------

def sfw_scan(text: str) -> Optional[str]:
    """Same semantics as the sibling W197/W100 gates: the banned token must
    be a WHOLE word; returns the token, which callers never print."""
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


# ---------------------------------------------------------------------------
# img collection
# ---------------------------------------------------------------------------

class ImgCollector(HTMLParser):
    """Collect (line, attrs, dupes) for every rendered ``<img>`` element.

    Tracks ``<template>``/``<noscript>`` nesting so their images are excluded
    from the census exactly as browsers exclude them from eager fetching.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: List[Dict[str, Any]] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str,
                        attrs: List[Tuple[str, Optional[str]]]) -> None:
        if tag in ("template", "noscript"):
            self._skip_depth += 1
            return
        if tag != "img" or self._skip_depth:
            return
        d: Dict[str, str] = {}
        dupes: Dict[str, int] = {}
        for k, v in attrs:
            k = k.lower()
            dupes[k] = dupes.get(k, 0) + 1
            d[k] = (v if v is not None else "").strip()
        line, _ = self.getpos()
        self.imgs.append({"line": line, "attrs": d, "dupes": dupes})

    def handle_startendtag(self, tag: str,
                           attrs: List[Tuple[str, Optional[str]]]) -> None:
        # <img/> is not a container: template/noscript depth still governs.
        if tag == "img":
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("template", "noscript") and self._skip_depth:
            self._skip_depth -= 1


# ---------------------------------------------------------------------------
# classification helpers
# ---------------------------------------------------------------------------

def _norm(value: Optional[str]) -> str:
    return (value or "").strip().lower()


def _is_remote(url: Optional[str]) -> bool:
    u = (url or "").strip()
    low = u.lower()
    return low.startswith(("http:", "https:")) or u.startswith("//")


def _local_src(url: Optional[str]) -> Optional[str]:
    """Bare path of a local reference, or None for remote/data/blob/
    protocol-relative. Query/fragment stripped (W113 semantics)."""
    if not url:
        return None
    u = url.strip()
    if _is_remote(u) or u.lower().startswith(("data:", "blob:")):
        return None
    return u.split("#")[0].split("?")[0]


def _short(src: str) -> str:
    return src if len(src) <= 52 else src[:49] + "..."


def _kb(nbytes: int) -> str:
    return f"{nbytes / 1024:.1f} KB"


# ---------------------------------------------------------------------------
# per-page judgement
# ---------------------------------------------------------------------------

@dataclass
class ImgFact:
    ordinal: int
    line: int
    src: Optional[str]
    eager: bool          # not an explicit loading="lazy"
    below_fold: bool
    counted: bool        # inside the byte-debt census
    exists: bool = False
    size: int = 0
    box_ok: bool = True
    excluded_reason: Optional[str] = None


def collect_facts(imgs: List[Dict[str, Any]], *, page_dir: Path, root: Path,
                  fold_imgs: int) -> List[ImgFact]:
    facts: List[ImgFact] = []
    for ordinal, rec in enumerate(imgs):
        a = rec["attrs"]
        src = a.get("src") or a.get("data-src")
        loading = _norm(a.get("loading"))
        eager = loading != "lazy"
        f = ImgFact(ordinal=ordinal, line=rec["line"], src=src, eager=eager,
                    below_fold=ordinal >= fold_imgs, counted=False)
        f.box_ok = bool(a.get("width") and a.get("height"))
        low = (src or "").strip().lower()
        if not a.get("src") and any(k in a for k in _PLACEHOLDER_ATTRS):
            f.excluded_reason = "placeholder"
        elif low.startswith(("data:", "blob:")):
            f.excluded_reason = "in-document"
        elif "hidden" in a or _norm(a.get("aria-hidden")) == "true":
            f.excluded_reason = "self-hidden"
        elif not src:
            f.excluded_reason = "no-source"
        else:
            local = _local_src(src)
            if local is not None:
                p = (page_dir / local).resolve()
                inside = str(p) == str(root) or str(p).startswith(
                    str(root) + os.sep)
                if inside and p.is_file():
                    f.exists = True
                    f.size = p.stat().st_size
            if f.eager and f.exists:
                f.counted = True
        facts.append(f)
    return facts


def judge_page(path: Path, html_text: str, *, page_dir: Path, root: Path,
               fold_imgs: int, max_eager_kb: float,
               max_single_kb: float) -> Dict[str, Any]:
    parser = ImgCollector()
    parser.feed(html_text)
    parser.close()
    facts = collect_facts(parser.imgs, page_dir=page_dir, root=root,
                          fold_imgs=fold_imgs)
    findings: List[Dict[str, Any]] = []
    debt = [f for f in facts if f.below_fold and f.counted]
    debt_bytes = sum(f.size for f in debt)
    uncounted = [f for f in facts if f.below_fold and not f.counted
                 and f.excluded_reason is None and not f.exists]

    for f in debt:
        if f.size > max_single_kb * 1024:
            findings.append({
                "line": f.line, "law": "E2", "ordinal": f.ordinal,
                "detail": (f"below-fold eager <img {_short(f.src or '?')}> "
                           f"is a single {_kb(f.size)} asset (> "
                           f"{max_single_kb:g} KB budget): one fat file on "
                           f"the critical path")})
        if not f.box_ok:
            findings.append({
                "line": f.line, "law": "A1", "ordinal": f.ordinal,
                "detail": (f"debt image {_short(f.src or '?')} "
                           f"({_kb(f.size)}) lacks width/height: it costs "
                           f"bytes now AND shifts layout on load")})
        if f.ordinal >= fold_imgs + 2:
            findings.append({
                "line": f.line, "law": "A2", "ordinal": f.ordinal,
                "detail": (f"far-below-fold <img {_short(f.src or '?')}> "
                           f"loads eagerly: {_kb(f.size)} recoverable with "
                           f'loading="lazy"')})
    if debt_bytes > max_eager_kb * 1024:
        top = sorted(debt, key=lambda f: (-f.size, f.line))[:4]
        listing = ", ".join(f"{_short(t.src or '?')} {_kb(t.size)}"
                            for t in top)
        findings.append({
            "line": 0, "law": "E1", "ordinal": -1,
            "detail": (f"page forces {_kb(debt_bytes)} of below-fold eager "
                       f"image bytes through initial load (budget "
                       f"{max_eager_kb:g} KB). Top: {listing}")})
    for f in uncounted:
        kind = ("remote source" if _is_remote(f.src)
                else "missing local file")
        findings.append({
            "line": f.line, "law": "A3", "ordinal": f.ordinal,
            "detail": (f"below-fold <img {_short(f.src or '?')}> cannot be "
                       f"sized here ({kind}): bytes unaccounted in the "
                       f"budget")})
    findings.sort(key=lambda x: (x["law"], x["line"], x["detail"]))
    return {
        "findings": findings,
        "imgs": len(parser.imgs),
        "below_fold": sum(1 for f in facts if f.below_fold),
        "eager_debt_imgs": len(debt),
        "debt_bytes": debt_bytes,
        "uncounted": len(uncounted),
    }


# ---------------------------------------------------------------------------
# site walk
# ---------------------------------------------------------------------------

def audit_site(root: Path, *, fold_imgs: int, max_eager_kb: float,
               max_single_kb: float, strict: bool) -> Dict[str, Any]:
    root = root.resolve()
    pages = sorted((p for p in root.rglob("*.html")
                    if p.is_file() and p.name != EXCLUDED_NAME),
                   key=lambda p: str(p))
    law_counts: Dict[str, int] = {}
    sfw_pages: List[str] = []
    per_page: List[Dict[str, Any]] = []
    total_imgs = total_debt_imgs = total_debt_bytes = 0
    for p in pages:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return {"rc": 2, "error": f"cannot read {p}: {exc}"}
        if sfw_scan(text):
            sfw_pages.append(str(p.relative_to(root)))
            continue
        res = judge_page(p, text, page_dir=p.parent, root=root,
                         fold_imgs=fold_imgs, max_eager_kb=max_eager_kb,
                         max_single_kb=max_single_kb)
        rel = str(p.relative_to(root))
        total_imgs += res["imgs"]
        total_debt_imgs += res["eager_debt_imgs"]
        total_debt_bytes += res["debt_bytes"]
        for fd in res["findings"]:
            law_counts[fd["law"]] = law_counts.get(fd["law"], 0) + 1
            fd["page"] = rel
        per_page.append({"page": rel, **res})
    errors = sum(c for law, c in law_counts.items() if law in _ERROR_LAWS)
    advisories = sum(c for law, c in law_counts.items()
                     if law not in _ERROR_LAWS)
    findings_all: List[Dict[str, Any]] = []
    for pg in per_page:
        for fd in pg["findings"]:
            if fd["law"] in _ERROR_LAWS or strict:
                findings_all.append(fd)
    ranked = sorted(({"page": pg["page"], "debt_bytes": pg["debt_bytes"],
                      "eager_debt_imgs": pg["eager_debt_imgs"],
                      "uncounted": pg["uncounted"]}
                     for pg in per_page
                     if pg["debt_bytes"] or pg["uncounted"]),
                    key=lambda r: (-r["debt_bytes"], r["page"]))
    if sfw_pages:
        rc = 3
    elif errors or (strict and advisories):
        rc = 1
    else:
        rc = 0
    return {
        "schema": SCHEMA,
        "rc": rc,
        "args": {"root": str(root), "fold_imgs": fold_imgs,
                 "max_eager_kb": max_eager_kb,
                 "max_single_eager_kb": max_single_kb,
                 "strict_advisories": strict},
        "census": {"files_scanned": len(pages), "imgs_total": total_imgs,
                   "eager_debt_imgs": total_debt_imgs,
                   "eager_debt_bytes": total_debt_bytes,
                   "sfw_refused_pages": len(sfw_pages)},
        "law_counts": law_counts,
        "errors": errors,
        "advisories": advisories,
        "findings": findings_all,
        "pages_ranked_by_debt": ranked,
        "sfw_pages": sfw_pages,
        "budgets": {"max_eager_kb": max_eager_kb,
                    "max_single_eager_kb": max_single_kb},
    }


# ---------------------------------------------------------------------------
# reports
# ---------------------------------------------------------------------------

def render_md(rep: Dict[str, Any], top: int) -> str:
    c = rep["census"]
    L: List[str] = []
    L.append("# W200 — eager below-fold image byte-debt audit")
    L.append("")
    L.append(f"Schema `{SCHEMA}` · root `{rep['args']['root']}` · fold "
             f"{rep['args']['fold_imgs']} imgs · budgets "
             f"{rep['args']['max_eager_kb']:g}/"
             f"{rep['args']['max_single_eager_kb']:g} KB · rc "
             f"**{rep['rc']}**")
    L.append("")
    L.append(f"**{c['files_scanned']}** HTML files · **{c['imgs_total']}** "
             f"`<img>` · **{c['eager_debt_imgs']}** eager below-fold images "
             f"resolvable on disk · **{c['eager_debt_bytes'] / 1024:.1f} KB** "
             f"forced through initial load · **{c['sfw_refused_pages']}** "
             f"SFW-refused pages")
    if rep["sfw_pages"]:
        L.append("")
        L.append("SFW refusals (text never echoed): "
                 + ", ".join(rep["sfw_pages"]))
    L.append("")
    L.append("## Laws")
    L.append("")
    L.append("|law|class|meaning|count|")
    L.append("|---|---|---|---|")
    rows = [("E1", "error", "page eager below-fold bytes over budget"),
            ("E2", "error", "single eager below-fold asset over budget"),
            ("A1", "advisory", "debt image also lacks width/height"),
            ("A2", "advisory", "far-below-fold eager bytes"),
            ("A3", "advisory", "below-fold asset bytes uncountable")]
    for law, cls, meaning in rows:
        L.append(f"|{law}|{cls}|{meaning}|"
                 f"{rep['law_counts'].get(law, 0)}|")
    L.append("")
    L.append(f"## Top {top} pages by eager byte debt")
    L.append("")
    L.append("|page|eager debt KB|debt imgs|uncounted|")
    L.append("|---|---|---|---|")
    for r in rep["pages_ranked_by_debt"][:top]:
        L.append(f"|{r['page']}|{r['debt_bytes'] / 1024:.1f}|"
                 f"{r['eager_debt_imgs']}|{r['uncounted']}|")
    L.append("")
    L.append("## Findings")
    L.append("")
    if not rep["findings"]:
        L.append("None under the current budgets and scope rules.")
    else:
        L.append("|law|page|line|detail|")
        L.append("|---|---|---|---|")
        for fd in rep["findings"]:
            L.append(f"|{fd['law']}|{fd['page']}|{fd['line'] or '-'}|"
                     f"{fd['detail']}|")
    L.append("")
    L.append("Sources: web.dev browser-level-image-lazy-loading; web.dev "
             "articles/lcp-lazy-loading; web.dev learn/performance/"
             "lazy-load-images-and-iframe-elements; developer.chrome.com "
             "modern-web-guidance optimize-image-priority (live-checked "
             "2026-12-26).")
    return "\n".join(L) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="eager below-fold image byte-debt audit (W200)")
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--fold-imgs", type=int, default=DEFAULT_FOLD_IMGS)
    ap.add_argument("--max-eager-kb", type=float,
                    default=DEFAULT_MAX_EAGER_KB)
    ap.add_argument("--max-single-eager-kb", type=float,
                    default=DEFAULT_MAX_SINGLE_EAGER_KB)
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--md", dest="md_out", default=None)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"input law: --root {args.root!r} is not a directory",
              file=sys.stderr)
        return 2
    if args.fold_imgs < 1:
        print("input law: --fold-imgs must be >= 1", file=sys.stderr)
        return 2
    if args.max_eager_kb <= 0 or args.max_single_eager_kb <= 0:
        print("input law: byte budgets must be > 0", file=sys.stderr)
        return 2

    rep = audit_site(root, fold_imgs=args.fold_imgs,
                     max_eager_kb=args.max_eager_kb,
                     max_single_kb=args.max_single_eager_kb,
                     strict=args.strict_advisories)
    rc = rep["rc"]
    if rc == 2:
        print(f"input law: {rep['error']}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(rep, sort_keys=True, indent=1) + "\n",
            encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(rep, args.top),
                                     encoding="utf-8")
    if not args.quiet:
        c = rep["census"]
        print(f"img-lazy-policy {SCHEMA}: rc={rc} files={c['files_scanned']} "
              f"imgs={c['imgs_total']} debt_imgs={c['eager_debt_imgs']} "
              f"debt={c['eager_debt_bytes'] / 1024:.1f}KB "
              f"errors={rep['errors']} advisories={rep['advisories']} "
              f"laws={rep['law_counts']}")
        if rc == 3:
            print("SFW refusal — pages: " + ", ".join(rep["sfw_pages"]),
                  file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
