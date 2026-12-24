#!/usr/bin/env python3
"""img_lazy_loading_audit_cli.py — below-the-fold ``loading="lazy"`` +
``decoding="async"`` audit for local portfolio HTML pages.

Standardized read-only stdlib audit CLI (HTMLParser -> findings/advisories
-> Markdown/JSON), successor-shaped to ``link_target_rel_audit_cli.py``
(W437) and law-compatible with the W58-era
``check_img_lazy_loading.py`` (which keeps the SFW gate + rc 3; this CLI
carries no SFW list — the portfolio vocabulary law lives there).

Fold model (static, deterministic, no browser — same convention as the
W58 checker): within each page the first ``--fold-imgs`` RENDERED ``<img>``
elements in document order are ABOVE the fold (hero/LCP candidates);
everything past them is BELOW. Height estimation is deliberately not done:
it needs computed layout and would make the report irreproducible offline.

Laws
----
R1 ``below_fold_missing_lazy``          below-fold rendered ``<img>`` whose
   ``loading`` is not ``lazy`` (case-insensitive). Exempt: ``data:``/``blob:``
   src (bytes already in-document — web.dev); explicit ``loading="eager"``
   COMBINED WITH ``fetchpriority="high"`` (deliberate LCP candidate).
   Bare ``eager`` on an off-screen image IS flagged: that is exactly the
   bandwidth steal this gate exists to catch.
R2 ``below_fold_missing_async_decode``  below-fold rendered ``<img>`` whose
   ``decoding`` is not ``async`` (absent or ``sync``). MDN: async keeps
   image decoding off the main thread. One verdict per image per law, so
   one image missing BOTH yields two findings (R1 + R2).
A1 ``hero_lcp_lazy_risk`` [advisory]    the FIRST rendered image of a page
   has ``loading="lazy"`` without ``fetchpriority="high"`` — Lighthouse
   ``lcp-lazy-loaded``: the hero must be fetched at once. rc-neutral.

Exemptions (R1/R2): images inside a ``<noscript>``/``<template>``/``<dialog>``
subtree, or carrying ``hidden`` / ``aria-hidden="true"`` — never in a
rendered viewport. Above-fold images get no R1/R2 (eager is correct there);
only A1 can fire on them.

rc: 0 clean · 1 findings · 2 input law (root missing / not a directory /
zero pages / fold-imgs < 0). Schema ``l3-portfolio/img-lazy-audit/v1``.
Determinism: no clock, no randomness, pages sorted, records in document
order — two runs are byte-identical.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/img-lazy-audit/v1"

DEFAULT_FOLD_IMGS = 3

NOLOAD_PARENTS = {"noscript", "template", "dialog"}
VOID_ELEMENTS = {"img", "br", "hr", "input", "meta", "link", "source",
                 "track", "wbr", "area", "base", "col", "embed", "param"}


class _ImgCollector(HTMLParser):
    """One-pass collector of every ``<img>``, document order, with the
    exemption state (hidden / no-load subtree) resolved per tag."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: List[Dict[str, Any]] = []
        self._suppress: List[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        d = {(k or "").lower(): (v if v is not None else "")
             for k, v in attrs}
        if tag in NOLOAD_PARENTS:
            self._suppress.append(tag)
            return
        if tag != "img":
            return
        line, col = self.getpos()
        hidden = ("hidden" in d
                  or d.get("aria-hidden", "").strip().lower() == "true")
        self.imgs.append({"src": d.get("src"),
                          "loading": d.get("loading"),
                          "decoding": d.get("decoding"),
                          "fetchpriority": d.get("fetchpriority"),
                          "hidden": hidden,
                          "suppressed": bool(self._suppress),
                          "line": line, "col": col})

    def handle_endtag(self, tag: str) -> None:
        if tag in NOLOAD_PARENTS and self._suppress:
            # pop to the matching opener (tolerant of malformed nesting)
            for i in range(len(self._suppress) - 1, -1, -1):
                if self._suppress[i] == tag:
                    del self._suppress[i:]
                    break


def _is_inline_src(src: Optional[str]) -> bool:
    s = (src or "").strip().lower()
    return s.startswith("data:") or s.startswith("blob:")


def _attr(value: Optional[str]) -> str:
    return (value or "").strip().lower()


def audit_page(page: Path, root: Path, fold_imgs: int) -> Dict[str, Any]:
    """Audit one HTML page's images. Returns the per-page record."""
    collector = _ImgCollector()
    try:
        collector.feed(page.read_text(encoding="utf-8", errors="replace"))
    except OSError as exc:
        return {"page": str(page.relative_to(root)), "error": str(exc),
                "imgs": []}
    records: List[Dict[str, Any]] = []
    rendered = 0
    below_fold = 0
    for img in collector.imgs:
        rec: Dict[str, Any] = {"src": img["src"], "line": img["line"],
                               "loading": img["loading"],
                               "decoding": img["decoding"],
                               "fetchpriority": img["fetchpriority"],
                               "hidden": img["hidden"],
                               "suppressed": img["suppressed"]}
        if img["hidden"] or img["suppressed"]:
            rec["verdict"] = "exempt"
            records.append(rec)
            continue
        rendered += 1
        rec["ordinal"] = rendered
        in_fold = rendered <= fold_imgs
        rec["in_fold"] = in_fold
        if not in_fold:
            below_fold += 1
            eager_with_priority = (_attr(img["loading"]) == "eager"
                                   and _attr(img["fetchpriority"]) == "high")
            if _is_inline_src(img["src"]):
                rec["verdict"] = "exempt_inline_src"
            elif eager_with_priority:
                rec["verdict"] = "ok_lcp_priority"
            else:
                missing: List[str] = []
                if _attr(img["loading"]) != "lazy":
                    missing.append("below_fold_missing_lazy")
                if _attr(img["decoding"]) != "async":
                    missing.append("below_fold_missing_async_decode")
                rec["laws_missing"] = missing
                rec["verdict"] = ("below_fold_missing" if missing else "ok")
        else:
            rec["verdict"] = "ok_above_fold"
        records.append(rec)
    # A1 advisory: first rendered image lazy-loaded without fetchpriority
    first = next((r for r in records if "ordinal" in r), None)
    if (first is not None
            and _attr(first["loading"]) == "lazy"
            and _attr(first["fetchpriority"]) != "high"):
        first["lcp_lazy_risk"] = True
    return {"page": str(page.relative_to(root)), "imgs": records,
            "rendered_imgs": rendered, "below_fold_imgs": below_fold}


def summarize(root: Path, fold_imgs: int = DEFAULT_FOLD_IMGS
              ) -> Dict[str, Any]:
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    results = [audit_page(p, root, fold_imgs) for p in pages]
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    imgs_checked = 0
    rendered = 0
    below_fold = 0
    for res in results:
        for rec in res["imgs"]:
            imgs_checked += 1
            if rec["verdict"] == "below_fold_missing":
                for law in rec.get("laws_missing", []):
                    findings.append({"page": res["page"], "law": law, **rec})
            elif rec.get("lcp_lazy_risk"):
                advisories.append({"page": res["page"],
                                   "verdict": "hero_lcp_lazy_risk",
                                   "src": rec["src"], "line": rec["line"]})
        rendered += res["rendered_imgs"]
        below_fold += res["below_fold_imgs"]
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "root": str(root),
        "fold_imgs": fold_imgs,
        "summary": {
            "pages": len(pages),
            "imgs_checked": imgs_checked,
            "rendered_imgs": rendered,
            "below_fold_imgs": below_fold,
            "findings": len(findings),
            "advisories": len(advisories),
            "by_law": dict(sorted(by_law.items())),
            "clean": not findings,
        },
        "findings": findings,
        "advisories": advisories,
        "pages": results,
    }


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    lines = [f"# {title}", "",
             f"- schema: `{payload['schema']}`",
             f"- root: `{payload['root']}`  fold-imgs: {payload['fold_imgs']}",
             f"- pages: {s['pages']}  imgs checked: {s['imgs_checked']}"
             f"  rendered: {s['rendered_imgs']}"
             f"  below-fold: {s['below_fold_imgs']}",
             f"- findings: {s['findings']}  advisories: {s['advisories']}"
             f"  by_law: {json.dumps(s['by_law'], sort_keys=True)}",
             f"- verdict: {'CLEAN' if s['clean'] else 'FINDINGS'}", ""]
    if s["findings"]:
        lines += ["## Findings", "",
                  "|page|line|law|src|loading|decoding|fetchpriority|",
                  "|---|---|---|---|---|---|---|"]
        for f in payload["findings"]:
            lines.append(
                f"|{f['page']}|{f['line']}|{f['law']}"
                f"|{f.get('src') or '-'}|{f.get('loading') or '-'}"
                f"|{f.get('decoding') or '-'}|{f.get('fetchpriority') or '-'}|")
        lines.append("")
    if payload["advisories"]:
        lines += ["## Advisories (rc-neutral)", "",
                  "|page|line|law|src|", "|---|---|---|---|"]
        for a in payload["advisories"]:
            lines.append(f"|{a['page']}|{a['line']}|{a['verdict']}"
                         f"|{a.get('src') or '-'}|")
        lines.append("")
    lines += ["## Per-page rollup", "",
              "|page|imgs|rendered|below_fold|findings|advisories|",
              "|---|---|---|---|---|---|"]
    fmap: Dict[str, int] = {}
    amap: Dict[str, int] = {}
    for f in payload["findings"]:
        fmap[f["page"]] = fmap.get(f["page"], 0) + 1
    for a in payload["advisories"]:
        amap[a["page"]] = amap.get(a["page"], 0) + 1
    for res in payload["pages"]:
        lines.append(f"|{res['page']}|{len(res['imgs'])}"
                     f"|{res['rendered_imgs']}|{res['below_fold_imgs']}"
                     f"|{fmap.get(res['page'], 0)}"
                     f"|{amap.get(res['page'], 0)}|")
    lines.append("")
    return "\n".join(lines)


def _inputlaw(msg: str) -> int:
    print(f"img-lazy-audit InputLaw: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site",
                    help="HTML root to scan (default: site)")
    ap.add_argument("--fold-imgs", type=int, default=DEFAULT_FOLD_IMGS,
                    help="rendered imgs per page treated as above the fold"
                         " (default: 3)")
    ap.add_argument("--md-out", default=None,
                    help="write the Markdown report here (default: stdout)")
    ap.add_argument("--json-out", default=None,
                    help="write the JSON payload here")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.exists():
        return _inputlaw(f"root missing: {root}")
    if not root.is_dir():
        return _inputlaw(f"root not a directory: {root}")
    if args.fold_imgs < 0:
        return _inputlaw(f"fold-imgs must be >= 0: {args.fold_imgs}")
    payload = summarize(root, args.fold_imgs)
    if payload["summary"]["pages"] == 0:
        return _inputlaw(f"zero HTML pages under {root}")

    md = render_md(payload, "Img lazy-loading audit (below-fold lazy + async decode)")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    print(f"img-lazy-audit: pages={s['pages']} imgs={s['imgs_checked']}"
          f" rendered={s['rendered_imgs']} below_fold={s['below_fold_imgs']}"
          f" findings={s['findings']} advisories={s['advisories']}"
          f" by_law={json.dumps(s['by_law'], sort_keys=True)}")
    return 0 if s["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
