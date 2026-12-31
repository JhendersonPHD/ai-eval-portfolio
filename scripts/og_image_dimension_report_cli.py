#!/usr/bin/env python3
"""og_image_dimension_report_cli.py — cross-page og:image INVENTORY report.

Wave 185 (mm2_visual_media_qa, 2026-12-25). STRICTLY SFW, read-only,
pure stdlib, deterministic, offline, zero network.

WHAT THIS IS (and the incumbency carve-out, grep-verified 2026-12-25)
--------------------------------------------------------------------
Six incumbents already police og:image, each one narrow verdict-law:

  * W405 scripts/check_og_image_dims.py        G1-G9 per-asset pixels vs FB
        floors (errors+advisories, SFW rc 3).
  * W?  scripts/open_graph_image_dims_cli.py   H1-H4 actual pixels vs the
        1200x630 guideline page-census.
  * W249 scripts/check_social_card_image_assets.py  A1-A8 asset bytes/format/
        ratio vs twitter:card type; B1 declared-pair ABSENCE.
  * W326 scripts/social_card_declaration_integrity_cli.py  E1 declared hint
        vs ACTUAL pixels as a boolean pass/fail law.
  * W258/W327/W293/W343/W248/W170 card presence, parity, canonical.

None of them ANSWERS THE OPERATING QUESTION: "what is the full current
dimension state of every share card on this site, page by page?"  The last
artifact that did (reports/W178-OG-IMAGE-DIMENSIONS.md) was hand-written
against a 126-page site that is now 137 pages deep — hand reports rot.
This CLI is the regeneration lever: it JOINS, per og:image instance, the
declared block (og:image URL + og:image:type + og:image:width +
og:image:height + og:image:alt) with the ACTUAL header-decoded pixels
(PNG IHDR / JPEG SOF / GIF LSD / WebP VP8|VP8L|VP8X / SVG viewBox via the
W405 ``dims_of`` probe, importlib reuse exactly like
open_graph_image_dims_cli.py delegates) plus file bytes and ratio.

NO LAWS, NO VERDICTS, NO rc SIGNAL FROM CONTENT. ``hint_matches_pixels``
is DATA (true/false/None), never an error: declaration truth is W326 E1's
exclusive ownership; pixels-vs-guideline is W405/dims_cli's. This module
re-reports their inputs as one stable table so a human (or the W178-style
report) can be REGENERATED in one command instead of hand-assembled.

Exit codes: 0 = report written (regardless of what it shows) · 2 = usage
error (missing root / zero pages / probe module absent) · 3 = SFW law
violation (fail-closed BEFORE any output write; same token vocabulary and
``sfw_scan`` as W405 — an NSFW asset name shipped into the SFW site means
the inventory must not print it).

Outputs: Markdown to --md-out (or stdout when omitted), JSON payload to
--json-out. Schema ``l3-portfolio/og-image-dimension-report/v1``. No clock,
no randomness: byte-deterministic across runs.

Spec basis for the columns reported (live-cited 2026-12-25, search_hub):
  * ogp.me property table — og:image:width/:height/:alt are the declared
    hint surfaces.
  * developers.facebook.com/documentation/sharing/webmasters/images/ —
    1200x630 hi-res, 600x314 min usable, 200x200 hard floor, ~1.91:1.
  * opengraph.to/articles/missing-image-dimensions — declared dims let
    crawlers lay out before fetching; wrong hint reserves the wrong box.
  * og-image.org/learn/og-image-size — 1200x630 / 1.91:1 convention.

CLI:
    --root PATH      HTML root (default: repo ``site/``)
    --md-out PATH    write Markdown here (default: stdout)
    --json-out PATH  also write the JSON payload
    --quiet          suppress the stdout one-line summary
Importable: collect_meta, resolve_asset, build_rows, summarize, render_md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from importlib import util
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

SCHEMA = "l3-portfolio/og-image-dimension-report/v1"
SITE_HOST = "https://jonathonhendersonphd.com"

_probe = None  # lazy: check_og_image_dims supplies dims_of + sfw_scan


def _load_probe():
    global _probe
    if _probe is None:
        sibling = Path(__file__).resolve().parent / "check_og_image_dims.py"
        if not sibling.is_file():
            raise FileNotFoundError(f"probe module missing: {sibling}")
        spec = util.spec_from_file_location("_og_dims_probe_w185", sibling)
        if spec is None or spec.loader is None:
            raise FileNotFoundError(f"probe module unloadable: {sibling}")
        mod = util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _probe = mod
    return _probe


HINT_SURFACES = ("og:image:type", "og:image:width", "og:image:height",
                 "og:image:alt")


class _MetaCollector(HTMLParser):
    """One pass: og:image instances + the page's hint surfaces.

    Script/style rawtext is tracked so a <meta> phantom inside a template
    literal is NOT counted as a declaration (the W326 collection law).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.og_images: List[Tuple[int, str]] = []      # (line, content)
        self.hints: Dict[str, str] = {}                  # first value each
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: List) -> None:
        if tag in ("script", "style"):
            self._skip_depth += 1
            return
        if tag != "meta" or self._skip_depth:
            return
        merged: Dict[str, Optional[str]] = {}
        for name, value in attrs:
            if name not in merged:
                merged[name] = value
        prop = (merged.get("property") or merged.get("name") or "").strip()
        content = (merged.get("content") or "").strip()
        low = prop.lower()
        if low == "og:image":
            self.og_images.append((self.getpos()[0], content))
        elif low in HINT_SURFACES and low not in self.hints:
            self.hints[low] = content

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip_depth:
            self._skip_depth -= 1


def collect_meta(html_text: str) -> _MetaCollector:
    col = _MetaCollector()
    col.feed(html_text)
    col.close()
    return col


def resolve_asset(url: str, page_dir: Path, root: Path) -> Tuple[Optional[Path], str]:
    """og:image content URL -> (local file or None, kind).

    kind: 'local' path resolved under root (host-independent, like the
    dims_cli mapping) · 'external' resolvable path but no local copy under
    a different host · 'data' URI · 'empty'.
    """
    if not url:
        return None, "empty"
    if url.startswith("data:"):
        return None, "data"
    parsed = urlparse(url)
    if parsed.scheme in ("http", "https"):
        rel = unquote(parsed.path).lstrip("/")
        cand = (root / rel).resolve()
        try:
            cand.relative_to(root.resolve())
        except ValueError:
            return None, "external"
        return (cand if cand.is_file() else None), ("local" if cand.is_file() else "missing")
    rel = unquote(parsed.path or url)
    base = root if rel.startswith("/") else page_dir
    cand = (base / rel.lstrip("/")).resolve()
    try:
        cand.relative_to(root.resolve())
    except ValueError:
        return None, "external"
    return (cand if cand.is_file() else None), ("local" if cand.is_file() else "missing")


def fmt_dims(d: Optional[Tuple[int, int]]) -> str:
    return f"{d[0]}x{d[1]}" if d else "-"


def ratio_of(d: Optional[Tuple[int, int]]) -> Optional[float]:
    return round(d[0] / d[1], 4) if d and d[1] else None


def declared_hint(col: _MetaCollector) -> Tuple[Optional[Tuple[int, int]], Optional[str], str]:
    """(declared wh or None, declared type or None, alt-present marker)."""
    h = col.hints
    wm = re.fullmatch(r"\s*(\d+)\s*", h.get("og:image:width", ""))
    hm = re.fullmatch(r"\s*(\d+)\s*", h.get("og:image:height", ""))
    wh = (int(wm.group(1)), int(hm.group(1))) if (wm and hm) else None
    typ = h.get("og:image:type") or None
    alt = "yes" if h.get("og:image:alt") else "no"
    return wh, typ, alt


def build_rows(root: Path) -> Tuple[List[Dict[str, Any]], List[str]]:
    """One row per og:image instance per page. Returns (rows, sfw_hits)."""
    probe = _load_probe()
    pages = sorted(p for p in root.rglob("*.html")
                   if p.is_file() and "<html" in p.read_text(
                       encoding="utf-8", errors="replace").lower()[:4000])
    rows: List[Dict[str, Any]] = []
    sfw_hits: List[str] = []
    for page in pages:
        text = page.read_text(encoding="utf-8", errors="replace")
        rel_page = page.relative_to(root).as_posix()
        hit = probe.sfw_scan(rel_page)
        if hit:
            sfw_hits.append(f"page:{rel_page}:{hit}")
        col = collect_meta(text)
        if not col.og_images:
            continue
        wh, typ, alt = declared_hint(col)
        for line, url in col.og_images:
            path, kind = resolve_asset(url, page.parent, root)
            actual: Optional[Tuple[int, int]] = None
            size = None
            if path is not None:
                hit2 = probe.sfw_scan(path.relative_to(root).as_posix())
                if hit2:
                    sfw_hits.append(f"asset:{path.relative_to(root).as_posix()}:{hit2}")
                actual = probe.dims_of(path)
                size = path.stat().st_size
            rows.append({
                "page": rel_page,
                "line": line,
                "og_image": url,
                "asset_kind": kind,
                "asset": (path.relative_to(root).as_posix()
                          if path is not None else None),
                "declared_wh": list(wh) if wh else None,
                "declared_type": typ,
                "declared_alt": alt,
                "actual_wh": list(actual) if actual else None,
                "actual_ratio": ratio_of(actual),
                "asset_bytes": size,
                "hint_matches_pixels": (
                    wh == actual if (wh and actual) else None),
            })
    return rows, sfw_hits


def summarize(rows: List[Dict[str, Any]], pages_total: int) -> Dict[str, Any]:
    assets = sorted({r["asset"] for r in rows if r["asset"]})
    pages_with = len({r["page"] for r in rows})
    def _n(pred) -> int:
        return sum(1 for r in rows if pred(r))
    fmt_hist: Dict[str, int] = {}
    size_hist: Dict[str, int] = {}
    for r in rows:
        ext = (Path(r["og_image"]).suffix.lower() or "?") if r["og_image"] else "?"
        fmt_hist[ext] = fmt_hist.get(ext, 0) + 1
        d = r["actual_wh"]
        cls = ("1200x630" if d == [1200, 630] else
               "1280x720" if d == [1280, 720] else
               "1280x704" if d == [1280, 704] else
               "undecoded" if not d else "other")
        size_hist[cls] = size_hist.get(cls, 0) + 1
    return {
        "pages_scanned": pages_total,
        "pages_with_og_image": pages_with,
        "og_image_instances": len(rows),
        "unique_assets": len(assets),
        "assets_resolved": _n(lambda r: r["asset_kind"] == "local"),
        "assets_missing": _n(lambda r: r["asset_kind"] == "missing"),
        "assets_undecoded": _n(lambda r: r["asset_kind"] == "local"
                               and not r["actual_wh"]),
        "with_declared_wh": _n(lambda r: r["declared_wh"]),
        "without_declared_wh": _n(lambda r: not r["declared_wh"]),
        "hint_matches": _n(lambda r: r["hint_matches_pixels"] is True),
        "hint_mismatches": _n(lambda r: r["hint_matches_pixels"] is False),
        "hint_unjudged": _n(lambda r: r["hint_matches_pixels"] is None),
        "with_declared_type": _n(lambda r: r["declared_type"]),
        "with_declared_alt": _n(lambda r: r["declared_alt"] == "yes"),
        "extension_hist": fmt_hist,
        "size_class_hist": size_hist,
        "max_asset_bytes": max((r["asset_bytes"] or 0 for r in rows), default=0),
    }


def render_md(payload: Dict[str, Any], title: str) -> str:
    s = payload["summary"]
    L = [f"# {title}", "",
         f"Schema `{payload['schema']}` · root `{payload['root']}` · "
         "read-only, stdlib, deterministic, strictly SFW. This is an "
         "INVENTORY join (declared og:image block vs header-decoded real "
         "pixels); verdict laws live in the owner CLIs listed under "
         "Ownership below.", "",
         "## Summary", "",
         "| metric | value |", "|---|---|"]
    for k in ("pages_scanned", "pages_with_og_image", "og_image_instances",
              "unique_assets", "assets_resolved", "assets_missing",
              "assets_undecoded", "with_declared_wh", "without_declared_wh",
              "hint_matches", "hint_mismatches", "hint_unjudged",
              "with_declared_type", "with_declared_alt", "max_asset_bytes"):
        L.append(f"| {k.replace('_', ' ')} | {s[k]} |")
    L += ["",
          f"- extensions: `{json.dumps(s['extension_hist'], sort_keys=True)}`",
          f"- size classes: `{json.dumps(s['size_class_hist'], sort_keys=True)}`",
          "", "## Per-page inventory", "",
          "| page | line | asset | declared | actual | ratio | hint=pixels? | type | alt | bytes |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for r in payload["rows"]:
        L.append("| {page} | {line} | `{asset}` | {dec} | {act} | {ratio} "
                 "| {ok} | {typ} | {alt} | {size} |".format(
                     page=r["page"], line=r["line"],
                     asset=r["asset"] or r["og_image"] or "(empty)",
                     dec=fmt_dims(tuple(r["declared_wh"]) if r["declared_wh"] else None),
                     act=fmt_dims(tuple(r["actual_wh"]) if r["actual_wh"] else None),
                     ratio=r["actual_ratio"] if r["actual_ratio"] else "-",
                     ok={True: "yes", False: "NO", None: "n/j"}[
                         r["hint_matches_pixels"]],
                     typ=r["declared_type"] or "-",
                     alt=r["declared_alt"],
                     size=r["asset_bytes"] if r["asset_bytes"] is not None else "-"))
    assets = sorted({r["asset"] for r in payload["rows"] if r["asset"]})
    L += ["", "## Unique assets", "", f"{len(assets)} distinct files.", ""]
    for a in assets:
        rs = [r for r in payload["rows"] if r["asset"] == a]
        d = rs[0]["actual_wh"]
        L.append(f"- `{a}` — {fmt_dims(tuple(d) if d else None)}"
                 f" ({rs[0]['actual_ratio'] or '-'}, "
                 f"{rs[0]['asset_bytes']} bytes) — "
                 f"{len(rs)} page instance(s)")
    L += ["", "## Ownership (no law duplication)", "",
          "- pixels vs FB floors: `scripts/check_og_image_dims.py` (G1-G9).",
          "- pixels vs 1200x630 guideline: `scripts/open_graph_image_dims_cli.py` (H1-H4).",
          "- declared-hint truth as PASS/FAIL: `scripts/social_card_declaration_integrity_cli.py` (E1).",
          "- asset bytes/format/ratio vs twitter:card type: `scripts/check_social_card_image_assets.py` (A1-A8/B1).",
          "- presence/parity: W293/W343/W258/W327/W170 card CLIs.",
          "", "## Sources", "",
          "- https://ogp.me/ — og:image:width/:height/:alt declared surfaces.",
          "- https://developers.facebook.com/documentation/sharing/webmasters/images/ — 1200x630 / 600x314 / 200x200.",
          "- https://www.opengraph.to/articles/missing-image-dimensions — layout-before-fetch rationale.",
          "- https://og-image.org/learn/og-image-size — 1200x630 convention.",
          ""]
    return "\n".join(L)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="og:image cross-page dimension inventory (report CLI)")
    ap.add_argument("--root", default="site")
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: root not a directory: {root}", file=sys.stderr)
        return 2
    try:
        _load_probe()
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    pages_total = sum(1 for p in root.rglob("*.html") if p.is_file())
    if pages_total == 0:
        print("ERROR: zero html pages under root", file=sys.stderr)
        return 2
    rows, sfw_hits = build_rows(root)
    if sfw_hits:
        print(f"SFW LAW VIOLATION (nothing written): {len(sfw_hits)} hit(s): "
              + "; ".join(sfw_hits[:4]), file=sys.stderr)
        return 3
    payload = {
        "schema": SCHEMA,
        "tool": "og-image-dimension-report",
        "root": root.name,
        "rows": rows,
        "summary": summarize(rows, pages_total),
    }
    md = render_md(payload, "OG:image dimension inventory (W185)")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        sys.stdout.write(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8")
    if not args.quiet:
        s = payload["summary"]
        print(f"pages={s['pages_scanned']} with_og={s['pages_with_og_image']} "
              f"instances={s['og_image_instances']} assets={s['unique_assets']} "
              f"hint_match={s['hint_matches']} hint_mismatch={s['hint_mismatches']} "
              f"no_hint={s['without_declared_wh']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
