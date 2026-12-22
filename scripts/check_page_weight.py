#!/usr/bin/env python3
"""Wave 257 (2026-12-21) — read-only page-weight & image-dimension budget
checker for the ai-eval-portfolio site.

Scans every ``*.html`` under ``site/`` (default) and reports:

1. ``img_missing_dimensions`` — ``<img>`` with no ``width``/``height``
   attributes and no CSS ``aspect-ratio`` reservation (CLS law, web.dev
   /articles/optimize-cls).
2. ``img_missing_alt`` — ``<img>`` with no ``alt`` attribute at all
   (``alt=""`` is valid decorative markup and passes).
3. ``img_oversized_bytes`` — local image file larger than ``--max-image-kb``
   (default 256 KB).
4. ``img_oversized_pixels`` — intrinsic width or height larger than
   ``--max-dim-px`` (default 1920), read from PNG IHDR / JPEG SOF / SVG
   width-height attributes.
5. ``img_dimension_mismatch`` — declared ``width``/``height`` attributes
   disagree with the file's intrinsic pixel size (the CLS reserve lies).
6. ``media_missing_on_disk`` — a local ``src``/``poster``/``source src``
   reference with no file on disk.
7. ``page_weight_over_budget`` — total bytes of local assets referenced by
   one page (HTML + every local file it points at) over ``--max-page-kb``
   (default 20480 KB = 20 MB; videos included).

External (``http(s):``, ``data:``) references are skipped. Pure stdlib,
read-only, deterministic output (violations sorted by file, rule, detail).

Usage::

    python3 scripts/check_page_weight.py            # human summary, exit 0/2
    python3 scripts/check_page_weight.py --json     # JSON report on stdout
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"

_IMG_RE = re.compile(r"<img\b[^>]*>", re.I)
_VIDEO_RE = re.compile(r"<video\b[^>]*>", re.I)
_SOURCE_RE = re.compile(r"<source\b[^>]*>", re.I)
_SRC_RE = re.compile(r"\bsrc=[\"']([^\"']+)[\"']", re.I)
_SRCSET_RE = re.compile(r"\bsrcset=[\"']([^\"']+)[\"']", re.I)
_POSTER_RE = re.compile(r"\bposter=[\"']([^\"']+)[\"']", re.I)
_ALT_RE = re.compile(r"\balt=[\"']([^\"']*)[\"']", re.I)
_WIDTH_RE = re.compile(r"\bwidth=[\"']?(\d+)[\"']?", re.I)
_HEIGHT_RE = re.compile(r"\bheight=[\"']?(\d+)[\"']?", re.I)
_ASPECT_RE = re.compile(r"aspect-ratio", re.I)
_LINK_STYLE_RE = re.compile(r"<link\b[^>]*>", re.I)
_HREF_RE = re.compile(r"\bhref=[\"']([^\"']+)[\"']", re.I)

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif"}


class Violation(dict):
    """One failed check: {file, rule, detail}."""

    def __init__(self, file: str, rule: str, detail: str) -> None:
        super().__init__(file=file, rule=rule, detail=detail)


def _intrinsic_size(path: Path) -> Optional[Tuple[int, int]]:
    """(width, height) in px from PNG IHDR / JPEG SOF / SVG attributes, or
    None when the format is not parsable (GIF/AVIF/webp-extended: skipped,
    byte-budget still applies)."""
    try:
        head = path.read_bytes()[:4096]
    except OSError:
        return None
    if head.startswith(b"\x89PNG\r\n\x1a\n") and len(head) >= 24:
        import struct

        w, h = struct.unpack(">II", head[16:24])
        return (w, h)
    if head.startswith(b"\xff\xd8"):  # JPEG: walk markers for SOF0/SOF2
        i = 2
        while i + 9 < len(head):
            if head[i] != 0xFF:
                i += 1
                continue
            marker = head[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                import struct

                h, w = struct.unpack(">HH", head[i + 5 : i + 9])
                return (w, h)
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            seglen = int.from_bytes(head[i + 2 : i + 4], "big")
            i += 2 + seglen
        return None
    if path.suffix == ".svg":
        text = head.decode("utf-8", errors="ignore")
        wm = re.search(r"\bwidth=[\"'](\d+(?:\.\d+)?)(px)?[\"']", text, re.I)
        hm = re.search(r"\bheight=[\"'](\d+(?:\.\d+)?)(px)?[\"']", text, re.I)
        if wm and hm:
            return (int(float(wm.group(1))), int(float(hm.group(1))))
    return None


def _local_ref(ref: str) -> Optional[str]:
    """Normalise one URL-ish reference to a site-relative path, or None when
    external/data/anchor-only."""
    ref = ref.strip()
    if not ref or ref.startswith(("data:", "#", "mailto:", "javascript:")):
        return None
    parsed = urlparse(ref)
    if parsed.scheme in ("http", "https", "//"):
        return None
    path = unquote(parsed.path or ref)
    if not path:
        return None
    return path


def _first_srcset_url(value: str) -> Optional[str]:
    first = value.split(",")[0].strip().split(" ")[0].strip()
    return _local_ref(first) if first else None


def check_page(
    page: Path,
    site_dir: Path,
    *,
    max_image_kb: int,
    max_dim_px: int,
    max_page_kb: int,
) -> Tuple[List[Violation], Dict[str, Any]]:
    """Run all seven rules over one HTML page."""
    rel = page.relative_to(site_dir).as_posix()
    text = page.read_text(encoding="utf-8", errors="ignore")
    violations: List[Violation] = []
    asset_bytes = page.stat().st_size
    seen_assets: set = set()

    def _count_asset(local: Optional[str]) -> None:
        nonlocal asset_bytes
        if local is None or local in seen_assets:
            return
        seen_assets.add(local)
        f = (site_dir / local).resolve()
        try:
            if f.is_file():
                asset_bytes += f.stat().st_size
        except OSError:
            pass

    # -- <img> rules -------------------------------------------------------
    for tag in _IMG_RE.findall(text):
        src_m = _SRC_RE.search(tag) or _SRCSET_RE.search(tag)
        local = _local_ref(src_m.group(1)) if src_m else None
        if src_m and _SRCSET_RE.search(tag) and not _SRC_RE.search(tag):
            local = _first_srcset_url(src_m.group(1))
        if local is None:
            f = None
        else:
            f = site_dir / local
        if local is not None:
            _count_asset(local)
            if not f.is_file():
                violations.append(
                    Violation(rel, "media_missing_on_disk", f"src {local!r} not found")
                )
                continue
            size_kb = f.stat().st_size / 1024
            if size_kb > max_image_kb:
                violations.append(
                    Violation(
                        rel,
                        "img_oversized_bytes",
                        f"{local} is {size_kb:.0f} KB > {max_image_kb} KB",
                    )
                )
            intrinsic = _intrinsic_size(f) if f.suffix in IMAGE_SUFFIXES else None
            if intrinsic and (intrinsic[0] > max_dim_px or intrinsic[1] > max_dim_px):
                violations.append(
                    Violation(
                        rel,
                        "img_oversized_pixels",
                        f"{local} intrinsic {intrinsic[0]}x{intrinsic[1]} > {max_dim_px}px",
                    )
                )
            dw, dh = _WIDTH_RE.search(tag), _HEIGHT_RE.search(tag)
            if dw and dh and intrinsic:
                if (int(dw.group(1)), int(dh.group(1))) != intrinsic:
                    violations.append(
                        Violation(
                            rel,
                            "img_dimension_mismatch",
                            f"{local} declares {dw.group(1)}x{dh.group(1)} but intrinsic "
                            f"is {intrinsic[0]}x{intrinsic[1]}",
                        )
                    )
        if _ALT_RE.search(tag) is None:
            frag = (local or (src_m.group(1) if src_m else tag))[:60]
            violations.append(Violation(rel, "img_missing_alt", f"img {frag!r} has no alt"))
        if _WIDTH_RE.search(tag) is None or _HEIGHT_RE.search(tag) is None:
            if not _ASPECT_RE.search(tag):
                frag = (local or (src_m.group(1) if src_m else tag))[:60]
                violations.append(
                    Violation(
                        rel,
                        "img_missing_dimensions",
                        f"img {frag!r} has no width/height and no aspect-ratio reserve",
                    )
                )

    # -- <video>/<source>/<link> weight accounting --------------------------
    for rx in (_VIDEO_RE, _SOURCE_RE, _LINK_STYLE_RE):
        for tag in rx.findall(text):
            for m in list(_SRC_RE.finditer(tag)) + list(_POSTER_RE.finditer(tag)):
                _count_asset(_local_ref(m.group(1)))
            if rx is _LINK_STYLE_RE:
                for m in _HREF_RE.finditer(tag):
                    ref = _local_ref(m.group(1))
                    if ref and Path(ref).suffix in (".css", ".js"):
                        _count_asset(ref)

    if asset_bytes / 1024 > max_page_kb:
        violations.append(
            Violation(
                rel,
                "page_weight_over_budget",
                f"page references {asset_bytes / 1024:.0f} KB of local assets > "
                f"{max_page_kb} KB",
            )
        )

    stats = {
        "page": rel,
        "asset_bytes": asset_bytes,
        "asset_kb": round(asset_bytes / 1024, 1),
        "violations": sum(1 for v in violations if v["file"] == rel),
    }
    return violations, stats


def check_site(
    site_dir: Path,
    *,
    max_image_kb: int = 256,
    max_dim_px: int = 1920,
    max_page_kb: int = 20480,
) -> Tuple[List[Violation], List[Dict[str, Any]]]:
    """Run all rules over every ``*.html`` under ``site_dir`` (deterministic)."""
    violations: List[Violation] = []
    stats: List[Dict[str, Any]] = []
    for page in sorted(site_dir.rglob("*.html")):
        v, s = check_page(
            page,
            site_dir,
            max_image_kb=max_image_kb,
            max_dim_px=max_dim_px,
            max_page_kb=max_page_kb,
        )
        violations.extend(v)
        stats.append(s)
    violations.sort(key=lambda v: (v["file"], v["rule"], v["detail"]))
    return violations, stats


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site-dir", type=Path, default=DEFAULT_SITE)
    ap.add_argument("--max-image-kb", type=int, default=256)
    ap.add_argument("--max-dim-px", type=int, default=1920)
    ap.add_argument("--max-page-kb", type=int, default=20480)
    ap.add_argument("--json", action="store_true", help="emit the JSON report")
    args = ap.parse_args(argv)

    violations, stats = check_site(
        args.site_dir,
        max_image_kb=args.max_image_kb,
        max_dim_px=args.max_dim_px,
        max_page_kb=args.max_page_kb,
    )
    report = {
        "site_dir": str(args.site_dir),
        "budgets": {
            "max_image_kb": args.max_image_kb,
            "max_dim_px": args.max_dim_px,
            "max_page_kb": args.max_page_kb,
        },
        "pages_checked": len(stats),
        "heaviest_page_kb": max((s["asset_kb"] for s in stats), default=0.0),
        "violations": [dict(v) for v in violations],
        "violation_count": len(violations),
        "page_stats": stats,
    }
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=True))
    else:
        print(
            f"pages={report['pages_checked']} violations={report['violation_count']} "
            f"heaviest_page={report['heaviest_page_kb']} KB"
        )
        for v in report["violations"]:
            print(f"  [{v['rule']}] {v['file']}: {v['detail']}")
    return 2 if violations else 0


if __name__ == "__main__":
    sys.exit(main())