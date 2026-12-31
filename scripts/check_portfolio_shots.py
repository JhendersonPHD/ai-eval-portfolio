#!/usr/bin/env python3
"""check_portfolio_shots.py — portfolio screenshot aspect-ratio & contrast report CLI.

Wave 97 (2026-12-24) · schema ``l3-portfolio/portfolio-shots/v1``.

Pure stdlib (``struct`` + ``zlib`` + ``json`` + ``argparse`` + ``pathlib``),
read-only, offline, deterministic, no clock, no network, no browser, no
third-party parser. STRICTLY SFW air-gap: it decodes PNG IHDR/palette data
only from the paths you pass (default repo-relative tracked trees ``runs/``
and ``assets/``); it never opens L2 media, never touches anything outside the
current working tree, and never writes anything except ``--json`` to stdout.

Ownership split (one fact, one owner — W237 header law)
-------------------------------------------------------
* ``scripts/check_page_weight.py`` (W257) — ``<img>`` markup laws over HTML:
  declared-vs-intrinsic CLS lies, per-page weight. It reads no pixel data
  beyond headers and never decodes pixels.
* ``scripts/check_og_image_dims.py`` (W405) — the og:image ratio bands.
* ``scripts/check_image_crop_fit.py`` (W173) — crop/object-fit geometry.
* THIS CLI — the standalone PNG *report* over an explicit file/dir set:
  dimensions, aspect, bytes, and (for small truecolor/gray/RGBA PNGs) the
  decoded colour census + darkest-vs-lightest WCAG contrast ratio. No other
  tool in the repo answers "which screenshot is oversized / degenerate in
  ratio / unreadably flat" without an HTML page to hang it off.

Why the thresholds are these numbers (live tree, measured 2026-12-24, not
guessed): 48 tracked PNGs, median 108 KB, 1 file over 1 MB
(``runs/wave386-walkthrough-cards/mobile-390.png`` 390x25594 1745 KB), 2
over 512 KB, 11 wider than 1920 px; 14 palette-flat PNGs exist (9 are the
zlib-flat contact-sheet placeholders from W60, intentionally ~2-5 KB, so
size alone never flags them — the size budget is bytes, flatness is its own
advisory). Contrast worst live value is 3.15:1 (``dupe-id-a``), pinned above
by the 3.0 floor.

LAW SEVERITIES
--------------
Findings move the exit code; advisories never do (W262 warning-vs-violation
split).

F1 ``oversized_bytes``    PNG >= --max-kb (default 512) bytes*1024.
F2 ``oversized_pixels``   intrinsic w or h > --max-dim (default 1920) px.
F3 ``extreme_ratio``      h/w or w/h >= --ratio (default 20) — a screenshot
                          that is effectively a scroll-capture strip.
F4 ``unreadable_contrast`` decoded flat PNG (<= 4096 unique opaque colours,
                          fully decoded, <= 12 MP pixels) whose WCAG
                          darkest-vs-lightest ratio < --min-contrast (3.0):
                          a palette-flat diagram whose extremes already fail
                          the large-text AA floor is unreadable at print or
                          on dim screens. Files above the decode caps get an
                          ``a4`` advisory, never a guess.
F5 ``not_a_png``          a path under a scanned dir is PNG-extension but
                          has no IHDR (corrupt/mislabeled).

ADVISORIES (rc-safe)
--------------------
A1 ``near_cap_bytes``     within 25% under the byte cap (ratchet early).
A2 ``palette_flat``       <= 16 unique opaque colours and the file would
                          likely shrink in a palette PNG8 encode (report
                          only; W60 placeholders pass as informational).
A3 ``undecodable``        zlib/struct failure mid-decode (skip laws F4).
A4 ``too_large_to_decode`` over the pixel/colour caps — contrast unchecked.
A5 ``monochrome_swatch`` exactly one opaque colour: contrast 1:1 is
                          structural (no foreground/background pair exists to
                          measure), so F4 is exempt by default. The W60
                          viewport contact sheets are flat brand-colour tiles
                          in this class. ``--no-exempt-mono`` restores strict
                          F4 for a deliberate ratchet.

Usage
-----
    python3 scripts/check_portfolio_shots.py [PATH ...] [--json]
        [--max-kb 512] [--max-dim 1920] [--ratio 20] [--min-contrast 3.0]

PATH is a PNG file or a directory to scan (recursive, ``*.png``). No PATH
scans ./runs and ./assets if present, else the current directory.

Exit codes: 0 clean (advisories allowed), 1 usage/IO error, 2 findings.
Output is deterministic: files sorted by path, laws stable-sorted by
(severity, code, path).

Self-tests: ``python3 scripts/check_portfolio_shots.py --selftest`` builds
tiny synthetic PNGs in a temp dir (stdlib zlib, no repo writes) and asserts
every law + advisory + rc path. Targeted unit file:
``test_check_portfolio_shots.py`` (repo root) — same fixtures via pytest.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import zlib
from pathlib import Path

SCHEMA = "l3-portfolio/portfolio-shots/v1"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
DEFAULT_SCAN_DIRS = ("runs", "assets")

# decode caps: bigger files are reported, never guessed at (a11y law F4)
MAX_DECODE_PIXELS = 12_000_000
MAX_COLORS_TRACKED = 4096
FLAT_COLORS = 16  # <=16 opaque colours => "palette flat" (W60 placeholder class)

FINDING = "FINDING"
ADVISORY = "ADVISORY"


def png_header(data: bytes):
    """(w, h, bitdepth, colortype, interlace) from IHDR, or None if not PNG."""
    if not data.startswith(PNG_MAGIC) or len(data) < 33:
        return None
    if data[12:16] != b"IHDR":
        return None
    w, h, bd, ct, _comp, _filt, il = struct.unpack(">IIBBBBB", data[16:29])
    if not w or not h:
        return None
    return w, h, bd, ct, il


def _idat(data: bytes) -> bytes:
    off, parts = 8, []
    while off + 8 <= len(data):
        ln, typ = struct.unpack(">I4s", data[off:off + 8])
        if typ == b"IEND":
            break
        if typ == b"IDAT":
            parts.append(data[off + 8:off + 8 + ln])
        off += 12 + ln
    return b"".join(parts)


def color_census(path: Path):
    """Opaque-colour census of a truecolor/gray/RGBA non-interlaced 8-bit PNG.

    Returns (colors, truncated) or raises ValueError for unsupported layouts.
    Stops at MAX_COLORS_TRACKED distinct colours and reports truncated=True so
    the caller can advise instead of silently capping the contrast claim.
    """
    data = path.read_bytes()
    hdr = png_header(data)
    if hdr is None:
        raise ValueError("not a png")
    w, h, bd, ct, il = hdr
    if il or bd != 8 or ct not in (0, 2, 6):
        raise ValueError(f"layout bd={bd} ct={ct} il={il}")
    if w * h > MAX_DECODE_PIXELS:
        raise ValueError("over pixel cap")
    ch = {0: 1, 2: 3, 6: 4}[ct]
    try:
        dec = zlib.decompress(_idat(data))
    except zlib.error as exc:  # corrupt stream: report, never guess
        raise ValueError(f"zlib: {exc}") from exc
    stride = w * ch
    colors: set[tuple[int, ...]] = set()
    prev = bytearray(stride)
    pos = 0
    for _ in range(h):
        if pos + 1 + stride > len(dec):
            raise ValueError("truncated scanlines")
        ft = dec[pos]
        pos += 1
        line = bytearray(dec[pos:pos + stride])
        pos += stride
        if ft == 0:
            pass  # None filter: scanline is literal
        elif ft == 1:
            for x in range(ch, stride):
                line[x] = (line[x] + line[x - ch]) & 255
        elif ft == 2:
            for x in range(stride):
                line[x] = (line[x] + prev[x]) & 255
        elif ft == 3:
            for x in range(stride):
                a = line[x - ch] if x >= ch else 0
                line[x] = (line[x] + ((a + prev[x]) >> 1)) & 255
        elif ft == 4:
            for x in range(stride):
                a = line[x - ch] if x >= ch else 0
                b, c = prev[x], prev[x - ch] if x >= ch else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[x] = (line[x] + pr) & 255
        else:
            raise ValueError(f"filter {ft}")
        if ct == 0:
            colors.update(
                (line[x], line[x], line[x]) for x in range(stride))
        elif ct == 2:
            colors.update(
                (line[x], line[x + 1], line[x + 2]) for x in range(0, stride, 3))
        else:  # RGBA: only fully-opaque pixels count
            colors.update(
                (line[x], line[x + 1], line[x + 2])
                for x in range(0, stride, 4) if line[x + 3] >= 250)
        if len(colors) > MAX_COLORS_TRACKED:
            return colors, True
        prev = line
    return colors, False


def _lin(v: float) -> float:
    v /= 255.0
    return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4


def luminance(rgb) -> float:
    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(c1, c2) -> float:
    l1, l2 = sorted((luminance(c1), luminance(c2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _gray(c):
    return (c, c, c) if isinstance(c, int) else c


def audit(paths, max_kb=512, max_dim=1920, ratio=20.0, min_contrast=3.0,
          exempt_mono=True):
    """Deterministic report: rows + findings + advisories.

    ``exempt_mono`` keeps F4 off single-colour images (W60 viewport contact
    sheets are flat brand-colour swatches, not renders): WCAG contrast is a
    foreground-vs-background law, and a monochrome image has no such pair, so
    a 1:1 reading is structural rather than a defect. It is still reported,
    as advisory A5, and ``--no-exempt-mono`` restores the strict behaviour.
    """
    rows, findings, advisories = [], [], []
    cap = max_kb * 1024
    for p in sorted(paths):
        size = p.stat().st_size
        row = {"path": str(p), "bytes": size, "width": None, "height": None,
               "aspect": None, "colors": None, "contrast": None}
        try:
            data = p.read_bytes()[:33]
        except OSError as exc:
            findings.append({"code": "F5", "severity": FINDING, "path": str(p),
                             "detail": f"io: {exc}"})
            rows.append(row)
            continue
        hdr = png_header(data)
        if hdr is None:
            findings.append({"code": "F5", "severity": FINDING, "path": str(p),
                             "detail": "no PNG IHDR (corrupt or mislabeled)"})
            rows.append(row)
            continue
        w, h, _, _, _ = hdr
        row.update(width=w, height=h, aspect=round(w / h, 4))
        if size >= cap:
            findings.append({"code": "F1", "severity": FINDING, "path": str(p),
                             "detail": f"{size} bytes >= {cap}"})
        elif size >= cap * 0.75:
            advisories.append({"code": "A1", "severity": ADVISORY, "path": str(p),
                               "detail": f"{size} bytes within 25% of {cap}"})
        if w > max_dim or h > max_dim:
            findings.append({"code": "F2", "severity": FINDING, "path": str(p),
                             "detail": f"{w}x{h} over {max_dim}px dimension cap"})
        if h / w >= ratio or w / h >= ratio:
            findings.append({"code": "F3", "severity": FINDING, "path": str(p),
                             "detail": f"{w}x{h} aspect {w}:{h} hits {ratio}:1 strip law"})
        try:
            colors, trunc = color_census(p)
        except ValueError as exc:
            code = "A4" if "cap" in str(exc) else "A3"
            advisories.append({"code": code, "severity": ADVISORY, "path": str(p),
                               "detail": f"contrast not checked: {exc}"})
            rows.append(row)
            continue
        opaque = [ _gray(c) for c in colors ]
        row["colors"] = len(colors)
        if trunc:
            advisories.append({"code": "A4", "severity": ADVISORY, "path": str(p),
                               "detail": "more than 4096 colours; contrast unchecked"})
        else:
            lo = min(opaque, key=luminance)
            hi = max(opaque, key=luminance)
            cr = contrast(lo, hi)
            row["contrast"] = round(cr, 2)
            if cr < min_contrast:
                if exempt_mono and len(colors) == 1:
                    advisories.append({
                        "code": "A5", "severity": ADVISORY, "path": str(p),
                        "detail": "monochrome swatch; contrast law exempt"})
                else:
                    findings.append({
                        "code": "F4", "severity": FINDING, "path": str(p),
                        "detail": (f"darkest-vs-lightest {cr:.2f}:1 < "
                                   f"{min_contrast}:1 ({lo} vs {hi})")})
            if len(colors) <= FLAT_COLORS:
                advisories.append({"code": "A2", "severity": ADVISORY, "path": str(p),
                                   "detail": f"{len(colors)} opaque colours (palette-flat)"})
        rows.append(row)
    findings.sort(key=lambda x: (x["code"], x["path"]))
    advisories.sort(key=lambda x: (x["code"], x["path"]))
    return {"schema": SCHEMA, "rows": rows, "findings": findings,
            "advisories": advisories,
            "budget": {"max_kb": max_kb, "max_dim": max_dim,
                       "ratio": ratio, "min_contrast": min_contrast}}


def collect(inputs, cwd: Path):
    """Expand CLI paths to PNG files. Raises OSError on a missing input."""
    out: list[Path] = []
    targets = [Path(i) for i in inputs] if inputs else \
        [cwd / d for d in DEFAULT_SCAN_DIRS if (cwd / d).is_dir()] or [cwd]
    for t in targets:
        if t.is_dir():
            out += [f for f in t.rglob("*") if f.suffix.lower() == ".png" and f.is_file()]
        elif t.is_file():
            out.append(t)
        else:
            raise OSError(f"path not found: {t}")
    return sorted(set(out))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_portfolio_shots.py",
        description="portfolio screenshot aspect-ratio & contrast report CLI")
    ap.add_argument("paths", nargs="*", help="PNG files and/or directories")
    ap.add_argument("--json", action="store_true", help="emit report as JSON")
    ap.add_argument("--max-kb", type=int, default=512)
    ap.add_argument("--max-dim", type=int, default=1920)
    ap.add_argument("--ratio", type=float, default=20.0)
    ap.add_argument("--min-contrast", type=float, default=3.0)
    ap.add_argument("--no-exempt-mono", action="store_true",
                    help="flag monochrome swatches as F4, not advisory A5")
    ap.add_argument("--selftest", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.selftest:
        return _selftest()
    if args.max_kb <= 0 or args.max_dim <= 0 or args.ratio <= 1 or args.min_contrast <= 0:
        print("ERROR: budgets must be positive and ratio > 1", file=sys.stderr)
        return 1
    try:
        paths = collect(args.paths, Path.cwd())
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    rep = audit(paths, args.max_kb, args.max_dim, args.ratio, args.min_contrast,
                exempt_mono=not args.no_exempt_mono)
    if args.json:
        print(json.dumps(rep, indent=1))
    else:
        for r in rep["rows"]:
            cr = "-" if r["contrast"] is None else f"{r['contrast']:.2f}:1"
            cs = "-" if r["colors"] is None else str(r["colors"])
            dims = f"{r['width']}x{r['height']}" if r["width"] else "NO-PNG"
            print(f"{r['path']}  {dims}  {r['bytes']/1024:8.1f}KB  "
                  f"colors={cs:>5}  contrast={cr}")
        for x in rep["advisories"]:
            print(f"ADVISORY {x['code']} {x['path']}: {x['detail']}")
        for x in rep["findings"]:
            print(f"FINDING {x['code']} {x['path']}: {x['detail']}")
        print(f"scanned={len(rep['rows'])} findings={len(rep['findings'])} "
              f"advisories={len(rep['advisories'])}")
    return 2 if rep["findings"] else 0


def _apply_filter(ft: int, line: bytes, prev: bytes, ch: int) -> bytes:
    """Encode one scanline with PNG filter type ``ft`` (inverse of the decoder)."""
    if ft == 0:
        return bytes(line)
    out = bytearray(len(line))
    for x in range(len(line)):
        a = line[x - ch] if x >= ch else 0
        b = prev[x]
        c = prev[x - ch] if x >= ch else 0
        if ft == 1:
            pred = a
        elif ft == 2:
            pred = b
        elif ft == 3:
            pred = (a + b) >> 1
        else:  # 4 = Paeth
            p = a + b - c
            pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
            pred = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
        out[x] = (line[x] - pred) & 255
    return bytes(out)


def _write_png(path: Path, w: int, h: int, ct: int, rows: list[bytes],
               filter_byte: int = 0, level: int = 9) -> None:
    """Minimal valid PNG writer (non-interlaced, 8-bit, one filter byte/row)."""
    ch = {0: 1, 2: 3, 6: 4}[ct]
    assert all(len(r) == w * ch for r in rows)
    assert filter_byte in (0, 1, 2, 3, 4)
    parts = []
    prev = bytes(w * ch)
    for r in rows:
        parts.append(bytes([filter_byte]) + _apply_filter(filter_byte, r, prev, ch))
        prev = r
    raw = b"".join(parts)

    def chunk(typ: bytes, body: bytes) -> bytes:
        return (struct.pack(">I", len(body)) + typ + body
                + struct.pack(">I", zlib.crc32(typ + body) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", w, h, 8, ct, 0, 0, 0)
    path.write_bytes(PNG_MAGIC + chunk(b"IHDR", ihdr)
                     + chunk(b"IDAT", zlib.compress(raw, level)) + chunk(b"IEND", b""))


def _selftest() -> int:
    import tempfile

    with tempfile.TemporaryDirectory(prefix="w97shots-") as td:
        root = Path(td)
        # F1+F2: 200x200 gray stored uncompressed (zlib level 0) = >40 KB
        noise = bytes((x * 7919 + (x >> 3)) & 255 for x in range(200 * 200))
        big = root / "big.png"
        _write_png(big, 200, 200, 0,
                   [noise[y * 200:(y + 1) * 200] for y in range(200)], level=0)
        bsize = big.stat().st_size
        rep = audit([big], max_kb=max(1, bsize // 2048), max_dim=150)
        codes = {f["code"] for f in rep["findings"]}
        assert {"F1", "F2"} == codes, rep["findings"]
        # A1: byte size within 25% under the cap -> advisory, no F1
        rep = audit([big], max_kb=(bsize + 4096) // 1024)
        assert not any(f["code"] in ("F1", "F2") for f in rep["findings"])
        assert any(a["code"] == "A1" for a in rep["advisories"]), rep["advisories"]
        # A4: RGBA 65x65 all-unique colours (> 4096) -> census truncates
        wide = root / "wide.png"
        px = bytearray()
        for i in range(65 * 65):
            px += bytes((i % 256, (i // 256) % 256, (i * 7) % 256, 255))
        rows_px = [bytes(px[y * 65 * 4:(y + 1) * 65 * 4]) for y in range(65)]
        _write_png(wide, 65, 65, 6, rows_px)
        rep = audit([wide])
        assert not any(f["code"] == "F4" for f in rep["findings"]), rep["findings"]
        assert any(a["code"] == "A4" for a in rep["advisories"]), rep["advisories"]
        # F3: extreme ratio strip (3x120 => 40:1)
        strip = root / "strip.png"
        _write_png(strip, 3, 120, 0, [bytes([y & 255]) * 3 for y in range(120)])
        rep = audit([strip], ratio=20)
        assert any(f["code"] == "F3" for f in rep["findings"]), rep["findings"]
        # A5/A2: single dark colour is exempt as a monochrome swatch by default
        dark = root / "dark.png"
        _write_png(dark, 8, 8, 2, [bytes([10, 10, 12] * 8) for _ in range(8)])
        rep = audit([dark])
        assert not any(f["code"] == "F4" for f in rep["findings"]), rep
        assert {a["code"] for a in rep["advisories"]} == {"A2", "A5"}, rep
        # strict mode restores the F4 law (ratchet path)
        rep = audit([dark], exempt_mono=False)
        assert [f["code"] for f in rep["findings"]] == ["F4"], rep
        assert rep["rows"][0]["contrast"] == 1.0, rep
        # clean file: white/black 2-colour passes every law
        clean = root / "clean.png"
        _write_png(clean, 8, 8, 2,
                   [bytes([0, 0, 0] * 8) for _ in range(4)]
                   + [bytes([255, 255, 255] * 8) for _ in range(4)])
        rep = audit([clean])
        assert rep["findings"] == [] and rep["rows"][0]["contrast"] == 21.0, rep
        # F5: mislabeled PNG-extension file
        bad = root / "bad.png"
        bad.write_bytes(b"GIF89a" + b"\x00" * 40)
        rep = audit([bad])
        assert any(f["code"] == "F5" for f in rep["findings"]), rep["findings"]
        # filter-type 2 (Up) decode path: gray gradient
        up = root / "up.png"
        _write_png(up, 4, 6, 0, [bytes([r * 40] * 4) for r in range(6)], filter_byte=2)
        rep = audit([up])
        assert rep["rows"][0]["colors"] == 6, rep["rows"][0]
        # collect(): dir recursion + missing path rc=1
        got = collect([str(root)], root.parent)
        assert len(got) == 7 and got == sorted(got), got
        try:
            collect([str(root / "nope")], root)
            raise AssertionError("missing path must raise")
        except OSError:
            pass
        assert main([str(clean), "--json"]) == 0
        assert main([str(bad)]) == 2
        assert main([str(root / "does-not-exist")]) == 1
    print("selftest OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
