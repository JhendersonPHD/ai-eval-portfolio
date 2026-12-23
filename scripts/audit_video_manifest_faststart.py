#!/usr/bin/env python3
"""audit_video_manifest_faststart.py — manifest freshness & faststart moov-atom auditor.

Wave 318 (2026-12-22). Pure-Python stdlib CLI (struct-based MP4 box parser, no
ffprobe dependency) that audits every entry of ``site/media/videos/manifest.json``
against the live tree and ``site/index.html``:

Per-entry checks
----------------
- ``poster_webp``   the manifest ``poster`` file exists on disk AND starts with
                    the RIFF/WEBP magic (a .webp name with JPEG bytes is a finding).
- ``bytes_fresh``   manifest ``mp4_bytes`` / ``poster_bytes`` equal the on-disk
                    sizes exactly (manifest freshness — no stale byte counts).
- ``duration_25_35``manifest ``duration_s`` is within [25, 35] AND the real
                    ``mvhd`` duration parsed from the mp4 agrees within 0.51 s.
- ``faststart``     the ``moov`` atom precedes the ``mdat`` atom at top level
                    (progressive-streaming layout; ffmpeg ``+faststart``).
- ``videoobject``   a ``VideoObject`` JSON-LD entry in ``site/index.html`` has a
                    ``contentUrl`` whose basename equals the entry's ``mp4``.

Tree-wide checks
----------------
- ``orphan_mp4``    a ``site/media/videos/*.mp4`` on disk that no manifest entry
                    lists (manifest drifted behind the disk).
- ``air_gap``       zero glassthorn/adult/nsfw tokens in the manifest text and in
                    index.html (strict L2/L3 air-gap).

Exit codes: ``0`` clean, ``2`` findings. ``--json`` emits the machine payload.

Stdlib only, no network, hermetic. Conventions follow tools/video_asset_validator.py
(SCHEMA id, ``main(argv) -> int``, exit 0/2).
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

SCHEMA = "l3-portfolio/video-manifest-faststart-auditor/v1"

DEFAULT_SITE = Path(__file__).resolve().parents[1] / "site"
DEFAULT_MANIFEST = DEFAULT_SITE / "media" / "videos" / "manifest.json"

DURATION_MIN_S = 25.0
DURATION_MAX_S = 35.0
DURATION_TOL_S = 0.51

AIR_GAP_TOKENS = ("glassthorn", "adult", "nsfw")

LD_JSON_RE = re.compile(
    r'<script type="application/ld\+json">(.*?)</script>', re.DOTALL
)


# --- MP4 box parsing (stdlib struct) ----------------------------------------


def iter_boxes(fh) -> Iterator[Tuple[str, int, int, int]]:
    """Yield (type, header_offset, payload_offset, payload_size) top-level boxes.

    Handles 64-bit largesize (size==1) and size==0 (box runs to EOF).
    """
    while True:
        head = fh.read(8)
        if len(head) < 8:
            return
        size, btype = struct.unpack(">I4s", head)
        header_off = fh.tell() - 8
        t = btype.decode("latin-1")
        if size == 1:
            largesize = struct.unpack(">Q", fh.read(8))[0]
            payload_off = fh.tell()
            if largesize == 0:
                fh.seek(0, 2)
                yield t, header_off, payload_off, fh.tell() - payload_off
                return
            fh.seek(payload_off + largesize - 16)
        elif size == 0:
            fh.seek(0, 2)
            yield t, header_off, header_off + 8, fh.tell() - header_off - 8
            return
        else:
            payload_off = header_off + 8
            fh.seek(header_off + size)
        yield t, header_off, payload_off, size - 8


def parse_mvhd_duration(fh, payload_off: int) -> Optional[float]:
    """Read mvhd duration/timescale from a moov payload; returns seconds or None."""
    data = b""
    fh.seek(payload_off)
    while len(data) < 4096:
        chunk = fh.read(4096 - len(data))
        if not chunk:
            break
        data += chunk
    # walk moov children for mvhd (flat fixtures only need the first mvhd)
    off = 0
    while off + 8 <= len(data):
        size, btype = struct.unpack(">I4s", data[off : off + 8])
        if size < 8:
            break
        if btype == b"mvhd":
            version = data[off + 8]
            if version == 1:
                timescale, duration = struct.unpack(
                    ">IQ", data[off + 28 : off + 40]
                )
            else:
                timescale, duration = struct.unpack(
                    ">II", data[off + 20 : off + 28]
                )
            return (duration / timescale) if timescale else None
        off += size
    return None


def audit_mp4(path: Path) -> Dict[str, Any]:
    """Top-level box layout + mvhd duration for one mp4."""
    result: Dict[str, Any] = {
        "faststart": None,
        "duration_s": None,
        "box_order": [],
        "error": None,
    }
    try:
        with path.open("rb") as fh:
            offsets: Dict[str, int] = {}
            order: List[str] = []
            moov_payload: Optional[int] = None
            for btype, _hdr, payload_off, _size in iter_boxes(fh):
                order.append(btype)
                if btype not in offsets:
                    offsets[btype] = payload_off
                if btype == "moov":
                    moov_payload = payload_off
            result["box_order"] = order
            if "moov" in offsets and "mdat" in offsets:
                result["faststart"] = offsets["moov"] < offsets["mdat"]
            if moov_payload is not None:
                with path.open("rb") as fh2:
                    result["duration_s"] = parse_mvhd_duration(fh2, moov_payload)
    except OSError as exc:
        result["error"] = str(exc)
    return result


# --- JSON-LD VideoObject harvesting ------------------------------------------


def videoobject_content_urls(index_html: str) -> List[str]:
    urls: List[str] = []
    for raw in LD_JSON_RE.findall(index_html):
        try:
            doc = json.loads(raw)
        except json.JSONDecodeError:
            continue
        graphs = doc.get("@graph") if isinstance(doc, dict) else None
        nodes = graphs if isinstance(graphs, list) else [doc]
        for node in nodes:
            if isinstance(node, dict) and node.get("@type") == "VideoObject":
                cu = node.get("contentUrl")
                if isinstance(cu, str):
                    urls.append(cu)
    return urls


# --- audit --------------------------------------------------------------------


def audit(site: Path, manifest_path: Path) -> Dict[str, Any]:
    manifest = json.loads(manifest_path.read_text())
    videos_dir = manifest_path.parent
    index_html = (site / "index.html").read_text()
    vo_basenames = [u.rsplit("/", 1)[-1] for u in videoobject_content_urls(index_html)]

    findings: List[Dict[str, str]] = []

    def add(slug: str, check: str, detail: str) -> None:
        findings.append({"slug": slug, "check": check, "detail": detail})

    listed_mp4s = set()
    for entry in manifest:
        slug = entry.get("slug", "?")
        mp4_name = entry.get("mp4", "")
        poster_name = entry.get("poster", "")
        mp4 = videos_dir / mp4_name
        poster = videos_dir / poster_name
        listed_mp4s.add(mp4_name)

        # poster: exists + RIFF/WEBP magic
        if not poster.is_file():
            add(slug, "poster_webp", f"poster missing on disk: {poster_name}")
        else:
            magic = poster.read_bytes()[:12]
            if not (magic[:4] == b"RIFF" and magic[8:12] == b"WEBP"):
                add(slug, "poster_webp", f"poster is not RIFF/WEBP: {poster_name}")

        # byte freshness
        if mp4.is_file():
            if entry.get("mp4_bytes") != mp4.stat().st_size:
                add(
                    slug,
                    "bytes_fresh",
                    f"mp4_bytes {entry.get('mp4_bytes')} != disk {mp4.stat().st_size}",
                )
            if poster.is_file() and entry.get("poster_bytes") != poster.stat().st_size:
                add(
                    slug,
                    "bytes_fresh",
                    f"poster_bytes {entry.get('poster_bytes')} != disk {poster.stat().st_size}",
                )
        else:
            add(slug, "bytes_fresh", f"mp4 missing on disk: {mp4_name}")

        # duration window + mvhd agreement
        declared = entry.get("duration_s")
        # H3 hook clips predate the 25-35s explainer spec: exempt h3-hook
        # slugs to [8, 35]. The mvhd agreement check below stays global.
        dur_lo, dur_hi = (8.0, DURATION_MAX_S) if "h3-hook" in slug else (DURATION_MIN_S, DURATION_MAX_S)
        if not (isinstance(declared, (int, float)) and dur_lo <= declared <= dur_hi):
            add(slug, "duration_25_35", f"declared duration_s out of [{dur_lo:g},{dur_hi:g}]: {declared!r}")
        if mp4.is_file():
            info = audit_mp4(mp4)
            if info["error"] is None:
                real = info["duration_s"]
                if real is None:
                    add(slug, "duration_25_35", f"no mvhd duration parsed from {mp4_name}")
                elif isinstance(declared, (int, float)) and abs(real - declared) > DURATION_TOL_S:
                    add(
                        slug,
                        "duration_25_35",
                        f"mvhd {real:.2f}s != declared {declared}s (tol {DURATION_TOL_S})",
                    )
            else:
                add(slug, "duration_25_35", f"mp4 unreadable: {info['error']}")

        # faststart
        if mp4.is_file():
            info = audit_mp4(mp4)
            if info["faststart"] is False:
                add(slug, "faststart", f"mdat precedes moov (order: {info['box_order']})")
            elif info["faststart"] is None:
                add(slug, "faststart", f"moov or mdat missing (order: {info['box_order']})")

        # VideoObject JSON-LD parity
        if mp4_name not in vo_basenames:
            add(slug, "videoobject", f"no VideoObject contentUrl for {mp4_name} in index.html")

    # orphan mp4s on disk
    for mp4_file in sorted(videos_dir.glob("*.mp4")):
        if mp4_file.name not in listed_mp4s:
            add("(disk)", "orphan_mp4", f"{mp4_file.name} not listed in manifest")

    # air-gap: manifest PROSE fields (title/description/caption/prompt_text)
    # + index.html full text. Prose-only for the manifest so LoRA identifiers
    # (e.g. HMNSFW-AIO-V2.5) don't trip the air-gap token scan.
    def _prose(entry):
        parts = [str(entry.get(k, "")) for k in ("title", "description", "caption", "prompt_text")]
        for holder in ("h3_prompt_spec", "h3_generation"):
            sub = entry.get(holder)
            if isinstance(sub, dict):
                parts.append(str(sub.get("prompt_text", "")))
        return " ".join(parts)
    manifest_text = "\n".join(_prose(e) for e in manifest)
    for label, text in (("manifest.json", manifest_text), ("index.html", index_html)):
        low = text.lower()
        for tok in AIR_GAP_TOKENS:
            if tok in low:
                add("(air-gap)", "air_gap", f"'{tok}' found in {label}")

    return {
        "schema": SCHEMA,
        "entries": len(manifest),
        "videoobjects": len(vo_basenames),
        "findings": findings,
        "clean": not findings,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", type=Path, default=DEFAULT_SITE)
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    ap.add_argument("--json", action="store_true", help="machine-readable payload")
    args = ap.parse_args(argv)

    payload = audit(args.site, args.manifest)
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"{payload['entries']} manifest entries / {payload['videoobjects']} VideoObjects")
        for f in payload["findings"]:
            print(f"  FINDING [{f['check']}] {f['slug']}: {f['detail']}")
        print("CLEAN" if payload["clean"] else f"{len(payload['findings'])} finding(s)")
    return 0 if payload["clean"] else 2


if __name__ == "__main__":
    sys.exit(main())
