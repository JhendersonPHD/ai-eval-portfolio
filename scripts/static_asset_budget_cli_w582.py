#!/usr/bin/env python3
"""static_asset_budget_cli_w582.py — CSS/JS/poster raw-byte budget + fix ledger.

Pure stdlib, read-only, offline, zero clock: byte-identical re-runs.
Strict L2/L3 air-gap — inputs are HTML pages and the local CSS/JS/poster
files they reference; nothing is downloaded, nothing is rewritten.

WHY THIS EXISTS (measured live 2026-12-31). The size-auditor family covers
everything EXCEPT the question a fixer actually asks: "which file do I
shrink first, and what is it worth?"
  * check_asset_budgets.py (W239) models *compressed transfer* of .js/.css
    and inline blocks; posters are explicitly out of scope.
  * check_page_asset_weight.py (W249) is the per-page load-class ledger; it
    classifies a <video poster> as eager but enforces no per-file ceiling.
  * check_poster_budgets.py (W324) budgets posters ONLY inside a card
    MANIFEST (site/media/videos/manifest.json). A poster referenced directly
    by <video poster="..."> in HTML — which is what index/recruiter-pack/
    jepa-matrix/videos do for the intro reel — is invisible to it.
  * check_page_weight.py (W257) totals page weight (20 MB) with no per-asset
    law and no fix ranking.
Live gap found on first run of this gate: site/media/
PORTFOLIO-INTRO-VIDEO-2026-12-10-poster.jpg is 203,831 raw bytes, referenced
eagerly by 2 HTML pages, while the SAME stem already exists as a 72,326-byte
.webp that index.html and videos.html use. 263,010 bytes of recruiter-facing
poster download are pure format waste, and no incumbent gate can name it.

Laws
----
P1 poster_over_budget            poster (HTML <video poster> attr, or media
                                 file named *poster*) larger than
                                 --max-poster-bytes.
P2 poster_format_waste           an over-budget poster whose same-stem
                                 sibling in another webp/avif/png/jpg format
                                 is on disk at <= --sibling-rel-fraction of
                                 its size: the repoint is a copy edit, not a
                                 re-encode, and its site saving is counted
                                 per referencing page.
P3 css_over_budget               raw .css larger than --max-css-bytes.
P4 js_over_budget                raw .js larger than --max-js-bytes.
Every finding also lands in `actions[]`, sorted by descending total saving,
so the report leads with the cheapest byte per unit of effort. (The
leverage-ranking shape follows the Lighthouse/PageSpeed "Opportunities"
ledger — fixes carry an estimated byte saving, not a flat violation list:
developer.chrome.com/docs/lighthouse/performance/uses-optimized-images
"potential savings in kibibytes", web.dev/learn/performance/image-performance.)

rc: 0 clean · 1 findings · 2 input law (no site root / no HTML pages / no
CSS+JS to budget) · 3 boundary (root under ZWork/Probate/mnt backup).
`--json-out PATH` writes the envelope; output is deterministic.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/static-asset-budget/v1"
POSTER_EXTS = ("webp", "avif", "png", "jpg", "jpeg")
POSTER_ATTR_RE = re.compile(r"""poster\s*=\s*["']([^"']+)["']""")
BOUNDARY_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "/mnt/backup")
KIB = 1024

LAW_IDS = {
    "P1": "poster_over_budget",
    "P2": "poster_format_waste",
    "P3": "css_over_budget",
    "P4": "js_over_budget",
}


def input_law_fail(code: str, detail: str) -> int:
    print(f"INPUT LAW {code}: {detail}", file=sys.stderr)
    return 2


def boundary_reject(root: Path) -> int:
    print(
        f"BOUNDARY: refusing to audit {root} (inside a protected tree)",
        file=sys.stderr,
    )
    return 3


def _pages(root: Path) -> list[Path]:
    skip = {".git", "node_modules", "__pycache__", "build", "dist", ".venv", "venv"}
    out = []
    for p in sorted(root.rglob("*.html")):
        if any(part in skip for part in p.parts):
            continue
        out.append(p)
    return out


def _poster_pages(pages: list[Path], site: Path) -> dict[Path, list[str]]:
    """Map poster file -> referencing page paths (posix, repo-relative)."""
    refs: dict[Path, list[str]] = {}
    for page in pages:
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for token in POSTER_ATTR_RE.findall(text):
            if token.startswith(("http:", "https:", "data:")):
                continue
            cand = (page.parent / token.split("?")[0].split("#")[0]).resolve()
            if cand.is_file():
                refs.setdefault(cand, []).append(page.relative_to(root_).as_posix())
    return refs


def _poster_files(site: Path, media_dir: Path, refs: dict) -> list[Path]:
    """Budgeted posters: HTML-referenced ones + any media file named *poster*
    (token match, case-insensitive). Manifest card posters are W324's."""
    files = set(refs)
    if media_dir.is_dir():
        for p in sorted(media_dir.rglob("*")):
            if (
                p.is_file()
                and p.suffix.lower().lstrip(".") in POSTER_EXTS
                and "poster" in p.name.lower()
            ):
                files.add(p)
    return sorted(files)


def run(args: argparse.Namespace) -> int:
    global root_
    root_ = Path(args.root).resolve()
    if any(str(root_).startswith(pre) for pre in BOUNDARY_PREFIXES):
        return boundary_reject(root_)
    site = (root_ / args.site_dir).resolve()
    if not site.is_dir():
        return input_law_fail("L1", f"no site dir at {site}")
    pages = _pages(site)
    if not pages:
        return input_law_fail("L2", f"no HTML pages under {site}")
    css = sorted(site.rglob("*.css"))
    js = sorted(site.rglob("*.js"))
    if not css and not js:
        return input_law_fail("L3", f"no CSS/JS to budget under {site}")

    findings: list[dict] = []
    actions: list[dict] = []

    def add(law: str, asset: Path, size: int, budget: int, pages_, extra=None):
        item = {
            "law": LAW_IDS[law],
            "asset": asset.relative_to(root_).as_posix(),
            "size_bytes": size,
            "budget_bytes": budget,
            "over_bytes": size - budget,
            "pages": sorted(pages_),
        }
        if extra:
            item.update(extra)
        findings.append(item)

    # ---- P1/P2 posters ----------------------------------------------------
    refs = _poster_pages(pages, site)
    media_dir = (root_ / args.media_dir).resolve()
    budget_posters = _poster_files(site, media_dir, refs)
    for asset in budget_posters:
        try:
            size = asset.stat().st_size
        except OSError:
            continue
        if size <= args.max_poster_bytes:
            continue
        add("P1", asset, size, args.max_poster_bytes, refs.get(asset, []))
        best = None
        for ext in POSTER_EXTS:
            sib = asset.with_suffix("." + ext)
            if sib == asset or not sib.is_file():
                continue
            sib_size = sib.stat().st_size
            if sib_size <= args.sibling_rel_fraction * size and (
                best is None or sib_size < best[1]
            ):
                best = (sib, sib_size)
        if best is not None:
            sib, sib_size = best
            per_page = size - sib_size
            n_pages = max(len(refs.get(asset, [])), 0)
            # referenced: saving per page that downloads it; unreferenced:
            # one-shot — pruning the file from the shipped tree once.
            total = per_page * (n_pages if n_pages else 1)
            extra = {
                "sibling": sib.relative_to(root_).as_posix(),
                "sibling_bytes": sib_size,
                "saving_bytes_per_page": per_page,
                "saving_bytes_total": total,
            }
            add("P2", asset, size, args.max_poster_bytes, refs.get(asset, []), extra)
            if n_pages:
                verb = (
                    f"repoint {n_pages} page(s) from {asset.name} to "
                    f"{sib.name} (already on disk)"
                )
                kind = "copy-edit (W565-A card/page gate owns site/ edits)"
            else:
                verb = (
                    f"delete {asset.name} or replace its prose mentions with "
                    f"{sib.name} — no poster=/src= attribute references it "
                    f"(basename survives only in page prose)"
                )
                kind = (
                    "asset-prune (orphan-adjacent class; W260 basename "
                    "token match hides it from the orphan gate)"
                )
            actions.append(
                {
                    "asset": asset.relative_to(root_).as_posix(),
                    "action": verb,
                    "kind": kind,
                    "saving_bytes": total,
                    "note": (
                        "format waste: same image, smaller encoding, zero "
                        "re-encode cost; saving counted per referencing page"
                    ),
                }
            )
        else:
            actions.append(
                {
                    "asset": asset.relative_to(root_).as_posix(),
                    "action": f"re-encode poster to webp <= {args.max_poster_bytes} B",
                    "kind": "media-pipeline",
                    "saving_bytes": size - args.max_poster_bytes,
                    "note": "no lighter sibling exists on disk",
                }
            )

    # ---- P3/P4 css + js ---------------------------------------------------
    for suffix, law, budget in (
        (".css", "P3", args.max_css_bytes),
        (".js", "P4", args.max_js_bytes),
    ):
        for asset in css if suffix == ".css" else js:
            size = asset.stat().st_size
            if size <= budget:
                continue
            add(law, asset, size, budget, [])
            actions.append(
                {
                    "asset": asset.relative_to(root_).as_posix(),
                    "action": f"split/defer {asset.name} (raw {size} B > {budget} B)",
                    "kind": "engineering",
                    "saving_bytes": size - budget,
                    "note": "raw on-disk bytes; transfer view is W239 T1",
                }
            )

    findings.sort(key=lambda f: (f["law"], f["asset"]))
    actions.sort(key=lambda a: (-a["saving_bytes"], a["asset"]))
    for i, a in enumerate(actions, 1):
        a["rank"] = i
        a["saving_kib"] = round(a["saving_bytes"] / KIB, 1)

    envelope = {
        "schema": SCHEMA,
        "root": root_.as_posix(),
        "budgets": {
            "max_poster_bytes": args.max_poster_bytes,
            "max_css_bytes": args.max_css_bytes,
            "max_js_bytes": args.max_js_bytes,
            "sibling_rel_fraction": args.sibling_rel_fraction,
        },
        "files_scanned": {
            "pages": len(pages),
            "css": len(css),
            "js": len(js),
            "posters_budgeted": len(budget_posters),
        },
        "findings": findings,
        "actions": actions,
    }
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(envelope, indent=1, sort_keys=True) + "\n")
    n_err = len(findings)
    print(
        f"static-asset-budget: {len(budget_posters)} posters, {len(css)} css, "
        f"{len(js)} js, {len(pages)} pages -> {n_err} finding(s), "
        f"{len(actions)} action(s)"
    )
    for a in actions:
        print(f"  #{a['rank']} -{a['saving_kib']} KiB [{a['kind']}] {a['action']}")
    for f in findings:
        print(f"  [{f['law']}] {f['asset']} {f['size_bytes']} B > {f['budget_bytes']} B")
    return 1 if findings else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="ai-eval-portfolio repo root")
    ap.add_argument("--site-dir", default="site")
    ap.add_argument("--media-dir", default="site/media")
    ap.add_argument("--max-poster-bytes", type=int, default=96 * KIB)
    ap.add_argument("--max-css-bytes", type=int, default=140 * KIB)
    ap.add_argument("--max-js-bytes", type=int, default=384 * KIB)
    ap.add_argument("--sibling-rel-fraction", type=float, default=0.75)
    ap.add_argument("--json-out", default=None)
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
