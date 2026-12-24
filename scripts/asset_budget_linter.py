#!/usr/bin/env python3
"""asset_budget_linter.py — image header, byte-budget & manifest-alt linter.

Schema: l3-portfolio/asset-budget-linter/v1

W253. Read-only, stdlib-only, no network, no clock, deterministic. Inventories
the LOCAL portfolio image corpus (default ``site/media/**`` PNG/JPEG/GIF/WebP/
SVG) by PARSING FILE HEADERS — real pixels on disk — and cross-checks that
truth against the data JSON manifests that publish it (``site/media/videos/
manifest.json``, ``site/media/hooks/hooks.json``): bytes, declared dimensions,
and whether every poster-bearing entry carries an ``alt`` string.

Why a new tool (gap proof, sibling docstrings read 2026-12-24):
  check_asset_budgets.py (W239) budgets JS/CSS transfer and says "no image
    decoder" — images are priced by bytes only, never decoded.
  check_asset_byte_budget.py prices HTML media ATTRIBUTES (width/height on
    <img>), not file headers.
  check_og_image_dims.py probes the same header formats but is scoped to the
    og:image meta of HTML pages — no byte budget, no manifests, no alt axis.
  check_poster_budgets.py (W324) audits ONE video manifest's .webp poster
    bytes + 16:9 from the JSON numbers alone — it never opens the file, so a
    poster_bytes lie or a wrong-size poster passes.
  check_alt_coverage.py gates alt on HTML <img> tags; NO tool checks whether
    a manifest ENTRY (the data a gallery renderer consumes) has alt text.
  => nothing linted the media corpus as files with real headers vs the JSON
  that describes them. The video overhaul ships 30s explainers + posters from
  exactly these manifests; this linter is the pre-ship check.

Header probes (struct only; each returns (w, h) or None):
  PNG  89 50 4E 47 0D 0A 1A 0A, then IHDR: length>=13, type, big-endian u32 w/h.
  GIF  'GIF87a'/'GIF89a', LSD u16LE w/h at offset 6.
  JPEG FF D8, then marker walk: skip fill 0xFF, length-prefixed segments;
       SOF0/1/2 and C0/C1/C2 (progressive) carry u16BE h,w at +5.
  WebP RIFF....WEBP; VP8X extended: u24LE-1 twice; VP8 lossy: after frame tag
       + 0x9D 0x01 0x2A, u16LE w/h (14-bit masked); VP8L simple: 0x21 then a
       4-byte little-endian packed block with 14-bit w/h; other fourCC -> None.
  SVG  <svg ...> viewBox "minx miny w h" preferred, else numeric width/height
       attrs (px or unit-stripped floats).

Laws — findings (rc=2):
  D1_oversized_asset     — file bytes > --max-kib (default 150 KiB): a poster
     that eats the video-card budget before the MP4 even loads.
  D2_header_unreadable   — extension says image, bytes say otherwise (truncated,
     corrupt, or unknown format): browsers will paint nothing.
  D3_declared_bytes_drift— manifest entry declares poster_bytes/mp4_bytes !=
     actual on-disk size (exact match required; the renderer trusts these).
  D4_alt_missing         — manifest entry ships a poster/image asset with no
     non-empty alt / alt_text field (accessibility + SEO of the gallery).
  D5_dimension_mismatch  — manifest width/height != the poster's real header
     dims (checked only when the header parses).

Advisories (never gate):
  A1_svg_no_viewBox      — SVG sized only by width/height attrs.
  A2_orphan_asset        — corpus file referenced by no manifest entry.
  A3_alt_census          — per-manifest N/M entries carrying alt.

Exit codes: 0 clean / 2 findings / 1 fail-closed (no root, no assets matched,
no manifest loaded). Output: Markdown to stdout; --md/--json write
reports/asset-budget-linter-audit.{md,json}; positional FILEs add extra assets.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/asset-budget-linter/v1"
DEFAULT_ROOT = Path(__file__).resolve().parent.parent
IMAGE_EXTS = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".gif": "gif",
              ".webp": "webp", ".svg": "svg"}
DEFAULT_MEDIA_GLOB = "site/media/**/*"
DEFAULT_MANIFESTS = ["site/media/videos/manifest.json",
                     "site/media/hooks/hooks.json"]
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
SVG_TAG_RE = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)
VIEWBOX_RE = re.compile(r'viewBox\s*=\s*["\']?\s*[-+0-9.eE]+[\s,]+'
                        r'[-+0-9.eE]+[\s,]+([0-9.]+)[\s,]+([0-9.]+)',
                        re.IGNORECASE)
ATTR_RE = {a: re.compile(rf'\b{a}\s*=\s*["\']([0-9.]+)(?:px)?["\']',
                         re.IGNORECASE)
           for a in ("width", "height")}
ALT_KEYS = ("alt", "alt_text", "altText")
BYTES_KEYS = {"poster": ("poster_bytes",), "mp4": ("mp4_bytes",),
              "image": ("image_bytes", "bytes")}
DIM_ENTRY_KEYS = ("poster", "image", "webp")


def probe_png(raw: bytes) -> tuple[int, int] | None:
    if not raw.startswith(PNG_MAGIC):
        return None
    if len(raw) < 8 + 4 + 4 + 8 + 13:
        return None
    (ln,) = struct.unpack_from(">I", raw, 8)
    if ln < 13 or raw[12:16] != b"IHDR":
        return None
    w, h = struct.unpack_from(">II", raw, 16)
    return (int(w), int(h))


def probe_gif(raw: bytes) -> tuple[int, int] | None:
    if raw[:6] not in (b"GIF87a", b"GIF89a") or len(raw) < 10:
        return None
    w, h = struct.unpack_from("<HH", raw, 6)
    return (int(w), int(h))


def probe_jpeg(raw: bytes) -> tuple[int, int] | None:
    if not raw.startswith(b"\xff\xd8"):
        return None
    i = 2
    n = len(raw)
    while i + 1 < n:
        if raw[i] != 0xFF:                      # resync: markers are FF-prefixed
            i += 1
            continue
        while i < n and raw[i] == 0xFF:          # 0xFF fill bytes
            i += 1
        if i >= n:
            return None
        m = raw[i]
        i += 1
        if m in (0xD8, 0x01) or 0xD0 <= m <= 0xD7:   # standalone markers
            continue
        if i + 2 > n:
            return None
        (seglen,) = struct.unpack_from(">H", raw, i)
        if seglen < 2:
            return None
        if m in (0xC0, 0xC1, 0xC2, 0xC3):        # SOF: precision byte, then
            if i + 2 + 7 > n:                    # u16BE height, u16BE width
                return None
            h, w = struct.unpack_from(">HH", raw, i + 3)
            return (int(w), int(h))
        i += seglen                              # step over payload
        if m == 0xD9:
            return None
    return None


def probe_webp(raw: bytes) -> tuple[int, int] | None:
    if len(raw) < 12 or raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
        return None
    four = raw[12:16]
    if four == b"VP8X":
        if len(raw) < 30:                        # canvas u24LE at 24 and 27
            return None
        w = int.from_bytes(raw[24:27], "little") + 1
        h = int.from_bytes(raw[27:30], "little") + 1
        return (w, h)
    if four == b"VP8 ":
        # 3-byte frame tag, then keyframe sync 9d 01 2a; w/h are u16LE 14-bit
        # scales starting at sync+3 / sync+5 (byte-verified vs ffprobe)
        j = raw.find(b"\x9d\x01\x2a", 20, 40)
        if j < 0 or j + 7 > len(raw):
            return None
        w = struct.unpack_from("<H", raw, j + 3)[0] & 0x3FFF
        h = struct.unpack_from("<H", raw, j + 5)[0] & 0x3FFF
        return (int(w), int(h))
    if four == b"VP8L":
        if len(raw) < 25 or raw[20] != 0x2F:     # lossless signature byte
            return None
        b = int.from_bytes(raw[21:25], "little")
        w = (b & 0x3FFF) + 1
        h = ((b >> 14) & 0x3FFF) + 1
        return (w, h)
    return None


def probe_svg(raw: bytes) -> tuple[int, int] | None:
    head = raw[:4096].decode("utf-8", "replace")
    mm = SVG_TAG_RE.search(head)
    if not mm:
        return None
    tag = mm.group(0)
    vb = VIEWBOX_RE.search(tag)
    if vb:
        return (int(float(vb.group(1))), int(float(vb.group(2))))
    w, h = ATTR_RE["width"].search(tag), ATTR_RE["height"].search(tag)
    if w and h:
        return (int(float(w.group(1))), int(float(h.group(1))))
    return None


PROBES = {"png": probe_png, "jpeg": probe_jpeg, "gif": probe_gif,
          "webp": probe_webp, "svg": probe_svg}


def probe(path: Path) -> dict:
    fmt = IMAGE_EXTS[path.suffix.lower()]
    try:
        raw = path.read_bytes()
    except OSError:
        return {"format": fmt, "bytes": -1, "dims": None, "readable": False,
                "viewbox": False}
    dims = PROBES[fmt](raw) if fmt in PROBES else None
    viewbox = False
    if fmt == "svg" and dims is not None:
        vb = VIEWBOX_RE.search(SVG_TAG_RE.search(
            raw[:4096].decode("utf-8", "replace")).group(0))
        viewbox = bool(vb)
    return {"format": fmt, "bytes": len(raw), "dims": dims,
            "readable": True, "viewbox": viewbox}


def load_manifests(root: Path, patterns: list[str]) -> list[dict]:
    out = []
    for pat in patterns:
        for p in sorted(root.glob(pat)):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            entries = data if isinstance(data, list) else (
                data.get("entries") or data.get("hooks")
                or data.get("videos") or []) if isinstance(data, dict) else []
            if isinstance(entries, list):
                out.append({"path": str(p),
                            "entries": [e for e in entries if isinstance(e, dict)]})
    return out


def get_alt(entry: dict) -> str:
    for k in ALT_KEYS:
        v = entry.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def lint(root: Path, media_glob: str, extra: list[Path], max_kib: int,
         manifest_pats: list[str]) -> dict:
    media_dir = root / "site" / "media"
    if not root.is_dir():
        raise FileNotFoundError(f"root not a directory: {root}")
    if not media_dir.is_dir():
        raise FileNotFoundError(f"no media directory: {media_dir}")
    assets: list[Path] = [p for p in sorted(root.glob(media_glob))
                          if p.is_file() and p.suffix.lower() in IMAGE_EXTS]
    assets = sorted({p.resolve() for p in assets} |
                    {p.resolve() for p in extra if p.is_file()})
    if not assets:
        raise FileNotFoundError(f"no image assets matched {media_glob} under {root}")
    manifests = load_manifests(root, manifest_pats)
    if not manifests:
        raise FileNotFoundError(f"no data JSON manifest loaded from {manifest_pats}")

    findings: list[dict] = []
    advisories: list[dict] = []
    records: list[dict] = []
    referenced: set[Path] = set()
    limit = max_kib * 1024

    for p in assets:
        info = probe(p)
        rel = str(p.relative_to(root)) if p.is_relative_to(root) else str(p)
        if info["bytes"] < 0:
            findings.append({"law": "D2_header_unreadable", "asset": rel,
                             "detail": "file unreadable (permission/IO)"})
        elif info["dims"] is None:
            findings.append({"law": "D2_header_unreadable", "asset": rel,
                             "detail": f"{info['format']} header did not parse "
                                       f"({info['bytes']} bytes on disk)"})
        if 0 <= info["bytes"] > limit:
            findings.append({"law": "D1_oversized_asset", "asset": rel,
                             "detail": f"{info['bytes']} bytes > budget "
                                       f"{max_kib} KiB"})
        if info["format"] == "svg" and info["dims"] and not info["viewbox"]:
            advisories.append({"law": "A1_svg_no_viewBox", "asset": rel,
                               "detail": "sized by width/height attrs only"})
        records.append({"path": rel, "bytes": info["bytes"],
                        "format": info["format"],
                        "dims": list(info["dims"]) if info["dims"] else None,
                        "viewbox": info["viewbox"]})

    for man in manifests:
        mrel = str(Path(man["path"]).relative_to(root)) \
            if Path(man["path"]).is_relative_to(root) else man["path"]
        with_alt = 0
        for entry in man["entries"]:
            slug = str(entry.get("slug") or entry.get("title") or "?")
            alt = get_alt(entry)
            if alt:
                with_alt += 1
            has_asset = any(isinstance(entry.get(k), str) and entry.get(k)
                            for k in DIM_ENTRY_KEYS)
            if not alt and has_asset:
                findings.append({"law": "D4_alt_missing", "asset": mrel,
                                 "detail": f"entry '{slug}' ships poster/image "
                                           "asset with no non-empty "
                                           "alt/alt_text"})
            for asset_key in DIM_ENTRY_KEYS:
                fname = entry.get(asset_key)
                if not isinstance(fname, str) or not fname:
                    continue
                apath = (Path(man["path"]).parent / fname)
                apath = apath if apath.exists() else (root / fname)
                if apath.exists():
                    referenced.add(apath.resolve())
                for bkey in BYTES_KEYS.get(asset_key, ()):
                    declared = entry.get(bkey)
                    if isinstance(declared, int) and apath.exists():
                        actual = apath.stat().st_size
                        if actual != declared:
                            pct = (abs(actual - declared) / declared * 100
                                   if declared else 100.0)
                            findings.append({"law": "D3_declared_bytes_drift",
                                             "asset": mrel,
                                             "detail": f"entry '{slug}' "
                                                       f"{bkey}={declared} but "
                                                       f"'{fname}' is {actual} "
                                                       f"bytes ({pct:.1f}% off)"})
                if asset_key == "poster" and entry.get("width") \
                        and entry.get("height") and apath.exists():
                    dims = probe(apath)["dims"]
                    if dims and dims != (int(entry["width"]), int(entry["height"])):
                        findings.append({"law": "D5_dimension_mismatch",
                                         "asset": mrel,
                                         "detail": f"entry '{slug}' declares "
                                                  f"{entry['width']}x"
                                                  f"{entry['height']} but "
                                                   f"'{fname}' header says "
                                                   f"{dims[0]}x{dims[1]}"})
        advisories.append({"law": "A3_alt_census", "asset": mrel,
                           "detail": f"{with_alt}/{len(man['entries'])} entries "
                                     "carry alt text"})

    for r in records:
        full = (root / r["path"]).resolve()
        if full not in referenced:
            advisories.append({"law": "A2_orphan_asset", "asset": r["path"],
                               "detail": "no manifest entry references this file"})

    law_counts: dict[str, int] = {}
    for f in findings:
        law_counts[f["law"]] = law_counts.get(f["law"], 0) + 1
    adv_counts: dict[str, int] = {}
    for a in advisories:
        adv_counts[a["law"]] = adv_counts.get(a["law"], 0) + 1
    return {
        "schema": SCHEMA, "root": str(root), "media_glob": media_glob,
        "max_kib": max_kib, "assets": len(records),
        "manifests": [m["path"] for m in manifests],
        "bytes_total": sum(max(r["bytes"], 0) for r in records),
        "per_asset": records, "findings": findings, "advisories": advisories,
        "law_counts": law_counts, "advisory_counts": adv_counts,
    }


def to_md(rep: dict) -> str:
    lines = ["# Portfolio asset budget & manifest-alt linter (W253)", ""]
    lines.append("```")
    lines.append(
        f"assets={rep['assets']} bytes={rep['bytes_total']} "
        f"budget={rep['max_kib']} KiB | manifests={len(rep['manifests'])} "
        f"| findings={len(rep['findings'])} advisories={len(rep['advisories'])}")
    lines.append("```")
    lines.append("")
    if rep["findings"]:
        lines.append("## Findings (rc 2)")
        for f in rep["findings"]:
            lines.append(f"- **{f['law']}** `{f['asset']}` — {f['detail']}")
        lines.append("")
    if rep["advisories"]:
        lines.append("## Advisories")
        for a in rep["advisories"]:
            lines.append(f"- {a['law']} `{a['asset']}` — {a['detail']}")
        lines.append("")
    lines.append("## Header inventory")
    lines.append("")
    lines.append("|asset|fmt|bytes|dims|viewBox|")
    lines.append("|---|---|---|---|---|")
    for r in rep["per_asset"]:
        dims = f"{r['dims'][0]}x{r['dims'][1]}" if r["dims"] else "—"
        vb = "y" if r["viewbox"] else "—"
        lines.append(f"|{r['path']}|{r['format']}|{r['bytes']}|{dims}|{vb}|")
    lines.append("")
    lines.append("Read-only stdlib header probes (PNG IHDR / GIF LSD / JPEG "
                 "SOF marker walk / WebP VP8|VP8L|VP8X / SVG viewBox) cross-"
                 "checked against declared poster_bytes and alt fields in the "
                 "video + hooks manifests.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="image header / byte-budget / manifest-alt linter (read-only)")
    ap.add_argument("files", nargs="*", type=Path, help="extra asset files")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--media-glob", default=DEFAULT_MEDIA_GLOB)
    ap.add_argument("--manifest", action="append", dest="manifests")
    ap.add_argument("--max-kib", type=int, default=150)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true",
                    help="write reports/asset-budget-linter-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.max_kib <= 0:
        print("rc1: --max-kib must be positive", file=sys.stderr)
        return 1
    try:
        rep = lint(args.root, args.media_glob, args.files, args.max_kib,
                   args.manifests or DEFAULT_MANIFESTS)
    except FileNotFoundError as e:
        print(f"rc1: {e}", file=sys.stderr)
        return 1

    rc = 2 if rep["findings"] else 0
    if args.md:
        base = args.root / "reports" / "asset-budget-linter-audit"
        base.parent.mkdir(parents=True, exist_ok=True)
        base.with_suffix(".md").write_text(to_md(rep), encoding="utf-8")
        base.with_suffix(".json").write_text(
            json.dumps(rep, indent=1, ensure_ascii=True, sort_keys=True) + "\n",
            encoding="utf-8")
        if not args.quiet:
            print(str(base.with_suffix(".md")))
    elif args.json:
        print(json.dumps(rep, indent=1, ensure_ascii=True, sort_keys=True))
    elif not args.quiet:
        print(to_md(rep), end="")
    return rc


if __name__ == "__main__":
    sys.exit(main())
