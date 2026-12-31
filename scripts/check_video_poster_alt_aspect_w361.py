#!/usr/bin/env python3
"""ft7 Wave 361 — video poster alt-text & aspect parity.

Distinct from showcase_video_poster_check_cli.py (poster present, local,
preload, controls, playsinline, autoplay=>muted): here the poster is the
*image*, so every <video poster=...> in site/ must (a) carry an
aria-label poster description >=10 chars (not a bare "video"/"poster"),
(b) declare width AND height, and (c) the declared aspect must match the
poster file's actual pixel dimensions (parsed from the WebP header,
stdlib only) — 832x480 posters declare 832x480, not 1280x720.
Exit 0 = OK, 1 = findings, 2 = usage. --dir overrides site dir.
"""
import argparse
import re
import struct
import sys
from pathlib import Path

VIDEO_RE = re.compile(r"<video\b([^>]*)>", re.I)
ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')
GENERIC = {"video", "poster", "frame", "video poster", "poster frame"}


def webp_dimensions(path: Path):
    """Return (width, height) for VP8X / VP8L / VP8 WebP, else None."""
    try:
        data = path.read_bytes()[:40]
    except OSError:
        return None
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None
    chunk = data[12:16]
    if chunk == b"VP8X" and len(data) >= 30:
        w = struct.unpack("<I", data[24:27] + b"\x00")[0] + 1
        h = struct.unpack("<I", data[27:30] + b"\x00")[0] + 1
        return w, h
    if chunk == b"VP8L" and len(data) >= 25:
        bits = struct.unpack("<I", data[21:25])[0]
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if chunk == b"VP8 " and len(data) >= 30:
        w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
        h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
        return (w, h) if w and h else None
    return None


def check_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    findings = []
    for i, m in enumerate(VIDEO_RE.finditer(text)):
        attrs = dict(ATTR_RE.findall(m.group(1)))
        poster = attrs.get("poster")
        if not poster:
            continue
        label = attrs.get("aria-label", "").strip()
        if len(label) < 10 or label.lower() in GENERIC:
            findings.append(f"{path.name}:{i}:POSTER_ALT_MISSING_OR_GENERIC:{label[:30]}")
        w, h = attrs.get("width"), attrs.get("height")
        if not (w and h and w.isdigit() and h.isdigit()):
            findings.append(f"{path.name}:{i}:DECLARED_DIMS_MISSING")
            continue
        poster_path = path.parent / poster
        if not poster_path.is_file():
            findings.append(f"{path.name}:{i}:POSTER_FILE_MISSING:{poster}")
            continue
        actual = webp_dimensions(poster_path)
        if actual is None:
            findings.append(f"{path.name}:{i}:POSTER_DIMS_UNREADABLE:{poster}")
        elif int(w) * actual[1] != int(h) * actual[0]:
            findings.append(f"{path.name}:{i}:ASPECT_MISMATCH:declared {w}x{h} poster {actual[0]}x{actual[1]}")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "site"))
    args = ap.parse_args(argv)
    d = Path(args.dir)
    if not d.is_dir():
        print(f"dir not found: {d}", file=sys.stderr)
        return 2
    findings = []
    for f in sorted(d.rglob("*.html")):
        findings += check_file(f)
    for f in findings:
        print(f)
    print("VIDEO_POSTER_ALT_ASPECT_OK" if not findings else "VIDEO_POSTER_ALT_ASPECT_FINDINGS")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
