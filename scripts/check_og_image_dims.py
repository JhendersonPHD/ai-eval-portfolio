#!/usr/bin/env python3
"""check_og_image_dims.py — STRICT SFW og:image dimension audit (report CLI).

Pure stdlib (``html.parser`` + ``struct`` + ``pathlib``), read-only, offline.
No network, no browser, no third-party image library: image dimensions come
from file-header probes only (PNG IHDR, GIF LSD, JPEG SOF, WebP
VP8/VP8L/VP8X, SVG viewBox), the same technique as ``check_html_media.py``
(W58) but self-contained here.

Why (live-cited 2026-12-24): Facebook's "Images in Link Shares" doc wants
>= 1200x630 for hi-res display, >= 600x314 minimum usable, ratio ~1.91:1 and
hard minimum 200x200 (https://developers.facebook.com/documentation/sharing/webmasters/images/);
the OG protocol itself mandates no size — the 1200x630 figure is a
platform convention (https://og-image.org/learn/og-image-size,
https://screenhance.com/blog/og-image-size-guide). Open Graph spec for the
tag: https://ogp.me/

Laws
----
G1 og_meta_missing          [error]  page has zero ``og:image`` meta.
G2 og_duplicate             [error]  more than one ``og:image`` meta (crawlers
                                     pick one; duplicates signal drift).
G3 og_asset_missing         [error]  the content URL's site-relative path does
                                     not resolve to a file under --site
                                     (absolute https URLs are mapped to
                                     site/<path>; data:/external hosts are
                                     checked as MISSING only when no local
                                     copy exists).
G4 og_dims_unreadable       [error]  asset exists but its intrinsic dims cannot
                                     be decoded (truncated/unknown format).
G5 og_below_hard_floor      [error]  min(w,h) < 200 (FB hard minimum).
G6 og_small                 [advisory] w < 600 or h < 314 (below FB's minimum
                                     usable preview size).
G7 og_not_hi_res            [advisory] w < 1200 or h < 630 (below the
                                     recommended hi-res card).
G8 og_ratio_drift           [advisory] ratio outside 1.91 +/- --ratio-tol and
                                     outside 1:1..2.4:1 sane band — the card
                                     WILL be cropped or letterboxed by
                                     platforms (FB/LinkedIn 1.91:1, X 2:1).
G9 og_bad_extension         [advisory] og:image points at .gif/.svg/.avif —
                                     crawlers (FB, X) historically fetch only
                                     PNG/JPEG/WebP reliably.

SFW gate (fail-closed, BEFORE any output write): every og:image URL path and
page rel-name is token-scanned against the banned explicit vocabulary; a hit
means either the report would name an NSFW asset or an NSFW file got shipped
into the SFW site -> rc 3, nothing written. Same law as W98/W99/W100.

Payload schema: l3-portfolio/og-image-dims/v1 (canonical + per-unique-asset
dims table). No clock, no randomness -> byte-deterministic JSON.

Exit codes: 0 clean (no errors) · 1 errors, or any finding under
--strict-advisories · 2 usage/IO error · 3 SFW law violation.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

SCHEMA = "l3-portfolio/og-image-dims/v1"

HI_RES = (1200, 630)
MIN_USABLE = (600, 314)
HARD_FLOOR = 200
IDEAL_RATIO = 1.91
RATIO_BANDS = ((1.0, 1.05), (1.8, 2.05))   # square-safe, wide-card safe
OG_EXT_OK = {"png", "jpg", "jpeg", "webp"}

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_ERR_LAWS = {"G1", "G2", "G3", "G4", "G5"}


class SfwViolation(RuntimeError):
    """Banned explicit vocabulary in an og:image path; report NOT written."""


# --------------------------------------------------------------- dim probes

def png_dims(b: bytes) -> Optional[Tuple[int, int]]:
    if len(b) < 24 or b[:8] != b"\x89PNG\r\n\x1a\n" or b[12:16] != b"IHDR":
        return None
    w, h = struct.unpack(">II", b[16:24])
    return (w, h) if w and h else None


def gif_dims(b: bytes) -> Optional[Tuple[int, int]]:
    if len(b) < 10 or b[:6] not in (b"GIF87a", b"GIF89a"):
        return None
    w, h = struct.unpack("<HH", b[6:10])
    return (w, h) if w and h else None


def jpeg_dims(b: bytes) -> Optional[Tuple[int, int]]:
    if len(b) < 4 or b[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(b):
        if b[i] != 0xFF:
            i += 1
            continue
        marker = b[i + 1]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9,
                     0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            h, w = struct.unpack(">HH", b[i + 5:i + 9])
            return (w, h) if w and h else None
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    return None


def webp_dims(b: bytes) -> Optional[Tuple[int, int]]:
    if len(b) < 30 or b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        return None
    chunk = b[12:16]
    if chunk == b"VP8X":
        return (int.from_bytes(b[24:27], "little") + 1,
                int.from_bytes(b[27:30], "little") + 1)
    if chunk == b"VP8 ":
        w, h = struct.unpack("<HH", b[26:30])
        return (w & 0x3FFF, h & 0x3FFF)
    if chunk == b"VP8L" and len(b) >= 25:
        bits = int.from_bytes(b[21:25], "little")
        return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
    return None


def svg_dims(text: str) -> Optional[Tuple[int, int]]:
    m = re.search(r"<svg\b[^>]*>", text, re.I | re.S)
    if not m:
        return None
    vb = re.search(r"""\bviewBox\s*=\s*["']([^"']+)["']""", m.group(0), re.I)
    if vb:
        parts = re.split(r"[\s,]+", vb.group(1).strip())
        if len(parts) == 4:
            try:
                w, h = float(parts[2]), float(parts[3])
            except ValueError:
                return None
            if w > 0 and h > 0:
                return (int(round(w)), int(round(h)))
    wm = re.search(r"""\bwidth\s*=\s*["'](\d+)["']""", m.group(0), re.I)
    hm = re.search(r"""\bheight\s*=\s*["'](\d+)["']""", m.group(0), re.I)
    if wm and hm:
        return (int(wm.group(1)), int(hm.group(1)))
    return None


def dims_of(path: Path) -> Optional[Tuple[int, int]]:
    """Intrinsic dims of a local asset file, or None if undecidable."""
    try:
        head = path.read_bytes()[:65536]
    except OSError:
        return None
    for probe in (png_dims, gif_dims, jpeg_dims, webp_dims):
        got = probe(head)
        if got:
            return got
    if path.suffix.lower() == ".svg" or b"<svg" in head[:512].lower():
        return svg_dims(head.decode("utf-8", "replace"))
    return None


# ----------------------------------------------------------------- scraping

class _MetaCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.og_images: List[Tuple[int, str]] = []   # (line, content)

    def handle_starttag(self, tag: str, attrs: List) -> None:
        if tag != "meta":
            return
        merged: Dict[str, Optional[str]] = {}
        for name, value in attrs:
            if name not in merged:
                merged[name] = value
        prop = (merged.get("property") or merged.get("name") or "").strip()
        if prop.lower() == "og:image":
            content = (merged.get("content") or "").strip()
            self.og_images.append((self.getpos()[0], content))


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall((text or "").lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def site_rel(url: str) -> Optional[str]:
    """Map an og:image content URL to a site-relative path (or None: external)."""
    s = url.strip()
    if not s or s.startswith("data:"):
        return None
    p = urlparse(s)
    path = unquote(p.path or "")
    if p.netloc and p.scheme not in ("http", "https"):
        return None
    if not p.netloc and p.scheme:
        return None
    return path.lstrip("/") or None


def judge_site(site: Path, *, pages: Optional[List[Path]] = None,
               ratio_tol: float = 0.15) -> Dict[str, Any]:
    """Scan og:image tags; raise SfwViolation before producing any payload."""
    if pages is None:
        pages = sorted(site.rglob("*.html"))
    findings: List[Dict[str, Any]] = []
    assets: Dict[str, Dict[str, Any]] = {}

    def add(page_rel: str, line: int, law: str, detail: str) -> None:
        findings.append({"page": page_rel, "line": line, "law": law,
                         "detail": detail})

    for page in pages:
        rel = page.relative_to(site).as_posix()
        parser = _MetaCollector()
        parser.feed(page.read_text(encoding="utf-8", errors="replace"))
        parser.close()
        if not parser.og_images:
            add(rel, 1, "G1 og_meta_missing", "no og:image meta tag")
            continue
        if len(parser.og_images) > 1:
            add(rel, parser.og_images[1][0], "G2 og_duplicate",
                f"{len(parser.og_images)} og:image metas")
        for line, content in parser.og_images:
            hit = sfw_scan(re.sub(r"[/\\._\-%]+", " ", content)) \
                or sfw_scan(rel)
            if hit:
                raise SfwViolation(f"{rel}:{line}: banned token {hit!r}")
            srel = site_rel(content)
            if srel is None:
                add(rel, line, "G3 og_asset_missing",
                    f"external/data URL not locally resolvable: {content[:80]}")
                continue
            entry = assets.get(srel)
            if entry is None:
                fpath = site / srel
                dims = dims_of(fpath) if fpath.is_file() else None
                entry = {"exists": fpath.is_file(), "dims": dims,
                         "pages": []}
                assets[srel] = entry
            entry["pages"].append(rel)
            if not entry["exists"]:
                add(rel, line, "G3 og_asset_missing", f"no file: {srel}")
                continue
            w, h = entry["dims"] if entry["dims"] else (None, None)
            if entry["dims"] is None:
                add(rel, line, "G4 og_dims_unreadable", srel)
                continue
            assert w is not None and h is not None
            if min(w, h) < HARD_FLOOR:
                add(rel, line, "G5 og_below_hard_floor",
                    f"{w}x{h} < {HARD_FLOOR}px floor ({srel})")
            elif w < MIN_USABLE[0] or h < MIN_USABLE[1]:
                add(rel, line, "G6 og_small",
                    f"{w}x{h} < {MIN_USABLE[0]}x{MIN_USABLE[1]} ({srel})")
            elif w < HI_RES[0] or h < HI_RES[1]:
                add(rel, line, "G7 og_not_hi_res",
                    f"{w}x{h} < {HI_RES[0]}x{HI_RES[1]} ({srel})")
            ratio = w / h
            band_ok = any(lo <= ratio <= hi for lo, hi in RATIO_BANDS)
            if abs(ratio - IDEAL_RATIO) > ratio_tol and not band_ok:
                add(rel, line, "G8 og_ratio_drift",
                    f"ratio {ratio:.2f} vs 1.91 ideal ({srel})")
            ext = Path(srel).suffix.lower().lstrip(".")
            if ext not in OG_EXT_OK:
                add(rel, line, "G9 og_bad_extension",
                    f".{ext or 'no-ext'} unreliable for crawlers ({srel})")
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    errors = sum(n for law, n in by_law.items() if law[:2] in _ERR_LAWS)
    asset_rows = []
    for srel in sorted(assets):
        e = assets[srel]
        asset_rows.append({
            "asset": srel, "exists": e["exists"],
            "w": e["dims"][0] if e["dims"] else None,
            "h": e["dims"][1] if e["dims"] else None,
            "pages": len(e["pages"]),
        })
    return {
        "schema": SCHEMA,
        "pages": len(pages),
        "og_tags": sum(len(v["pages"]) for v in assets.values()),
        "unique_assets": len(asset_rows),
        "summary": {"findings": len(findings), "errors": errors,
                    "advisories": len(findings) - errors,
                    "by_law": dict(sorted(by_law.items()))},
        "assets": asset_rows,
        "findings": findings,
        "clean": errors == 0,
        "clean_strict": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    s = payload["summary"]
    lines = [
        "# Portfolio og:image dimension audit (mm2 W101)",
        "",
        f"Schema: `{payload['schema']}` · pages {payload['pages']} · unique "
        f"og:image assets {payload['unique_assets']} · errors {s['errors']} · "
        f"advisories {s['advisories']}",
        "",
        "Targets (live-cited): FB hi-res 1200x630, min usable 600x314, hard "
        "floor 200x200, ratio ~1.91:1 — developers.facebook.com/documentation"
        "/sharing/webmasters/images · ogp.me",
        "",
        "## Assets (unique)",
        "",
        "| asset | exists | dims | ratio | pages |",
        "|---|---|---|---|---|",
    ]
    for a in payload["assets"]:
        dims = f"{a['w']}x{a['h']}" if a["w"] else "unreadable"
        ratio = f"{a['w']/a['h']:.2f}" if a["w"] and a["h"] else "—"
        lines.append(f"| `{a['asset']}` | {'y' if a['exists'] else 'n'} | "
                     f"{dims} | {ratio} | {a['pages']} |")
    if not payload["assets"]:
        lines.append("| — | — | none found | — | 0 |")
    lines += ["", "## Findings", "", "| page | line | law | detail |",
              "|---|---|---|---|"]
    for f in payload["findings"]:
        lines.append(f"| `{f['page']}` | {f['line']} | {f['law']} "
                     f"| {f['detail']} |")
    if not payload["findings"]:
        lines.append("| — | — | clean | every page ships one resolvable "
                     "crawler-safe og:image at >= 1200x630 |")
    lines += ["", "## Counts by law", ""]
    if s["by_law"]:
        lines += [f"- `{law}`: {n}" for law, n in s["by_law"].items()]
    else:
        lines.append("- none")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="strict SFW og:image dimension auditor (HTML -> MD + JSON)")
    ap.add_argument("--site", default=None,
                    help="site dir to sweep (default: <repo>/site)")
    ap.add_argument("--page", default=None,
                    help="audit ONE page (relative to --site)")
    ap.add_argument("--ratio-tol", type=float, default=0.15,
                    help="tolerance around the 1.91 ideal ratio (default 0.15)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="non-zero exit on advisories too (G6-G9)")
    ap.add_argument("--json", action="store_true", help="JSON payload on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report here")
    ap.add_argument("--json-out", default=None, help="write the JSON payload here")
    args = ap.parse_args(argv)

    repo = Path(__file__).resolve().parent.parent
    site = Path(args.site) if args.site else repo / "site"
    try:
        if not site.is_dir():
            raise OSError(f"site dir not found: {site}")
        if args.ratio_tol <= 0:
            raise OSError(f"--ratio-tol must be > 0: {args.ratio_tol}")
        pages = None
        if args.page:
            target = site / args.page
            if not target.is_file():
                raise OSError(f"page not found: {target}")
            pages = [target]
        try:
            payload = judge_site(site, pages=pages, ratio_tol=args.ratio_tol)
        except SfwViolation as exc:
            print(f"check_og_image_dims: SFW LAW VIOLATION — report NOT "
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
