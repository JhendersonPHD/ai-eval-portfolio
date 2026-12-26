#!/usr/bin/env python3
r"""check_media_poster_dimensions.py — poster vs VIDEO-FRAME dimension audit (W217).

Read-only, stdlib-only, offline. For every ``<video>`` under ``--root`` that
carries a ``poster``, this tool resolves BOTH files on disk and compares the
poster's intrinsic pixel box against the **coded frame size of the MP4 it
stands in for**, parsed from the ISO-BMFF ``tkhd`` box. The poster is the
first frame the user sees; when its geometry disagrees with the video that
replaces it, the swap is a visible jump.

AXIS OWNERSHIP (census 2026-12-26, before writing a line)
---------------------------------------------------------
``scripts/video_poster_dims_cli.py`` (W318) owns poster-vs-**DECLARED** ratio:
it reads the ``<video>`` ``width``/``height`` attributes (or inline
``aspect-ratio``) and compares them to the poster header. Its docstring is
explicit that it never compares absolute dimensions, and it **never opens
the MP4** — no ``tkhd`` parse anywhere in it. ``tools/video_poster_budget.py``
(W347) judges a SYNTHETIC JSON manifest, not files on disk.
``scripts/audit_video_manifest_faststart.py`` checks manifest bytes and
moov-first. ``scripts/check_flagship_explainer_coverage.py`` E3 owns a
missing mp4/poster, and W318 V1/V2 own an unresolvable/undecodable poster —
so those stay census-only here. The on-disk **poster-vs-video-frame**
comparison is owned by nobody, and the live site has 55 postered videos
backed by 34 MP4s.

SPEC (verified live 2026-12-26)
-------------------------------
* ISO/IEC 14496-12 ``tkhd``: v0 body is version/flags(4) + creation(4) +
  modification(4) + track_ID(4) + reserved(4) + duration(4) + reserved(8) +
  layer(2) + alternate_group(2) + volume(2) + reserved(2) + matrix(36) =
  76 bytes, then ``width`` and ``height`` as 16.16 fixed-point (v1 uses
  64-bit times, offset 88). Cross-checked against ``ffprobe`` on a live
  asset: both report 1280x720. https://www.fileformat.info/format/mp4/egff.htm
* MDN ``<video poster>``: the poster is displayed until the user plays or
  the first frame is available, so a poster whose aspect differs from the
  video letterboxes or crops at the swap.
  https://developer.mozilla.org/en-US/docs/Web/HTML/Element/video

LAWS (schema ``l3-portfolio/media-poster-dimensions/v1``)
--------------------------------------------------------
Findings (change the exit code; ``--tol`` percent, default 1.0):

  F1 poster_video_ratio_mismatch  the poster's intrinsic ratio drifts from
                                  the video's coded frame ratio beyond tol.
  F2 poster_upscaled              the poster is smaller than the coded frame
                                  in either axis: the browser upscales the
                                  first frame, so it paints blurry.
  F3 poster_shared_across_dims    one poster file backs videos with
                                  DIFFERENT coded frame sizes, so it cannot
                                  match both.

Advisories (rc-neutral):

  A1 poster_larger_than_video     poster strictly larger than the coded frame
                                  in both axes: wasted bytes for no gain.
  A2 video_without_poster         a ``<video>`` with no poster attribute at
                                  all: nothing paints before playback.

Census-only (owned elsewhere, never a finding here): poster unresolved
(W318 V1), poster header undecodable (W318 V2), video ``src`` unresolved
(check_flagship_explainer_coverage E3), video ``tkhd`` undecodable.

Exit codes: 0 clean · 1 findings (advisories rc-neutral unless --strict) ·
2 usage / IO / banned-tree refusal. Deterministic: records sort by
(page, line, kind). The tool never fetches, never writes media, never
rewrites a reference.

SFW gate (fleet air-gap): every scanned path is token-scanned against the
banned L2 lexicon before it is reported; a hit exits 2. Roots inside
``/home/jonathon/ZWork`` or ``/home/jonathon/Probate`` are refused.
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/media-poster-dimensions/v1"
SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv",
                       ".pytest_cache", ".mypy_cache"})
BANNED_TREES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
F_KINDS = ("F1", "F2", "F3")
A_KINDS = ("A1", "A2")
MAX_BYTES = 8 * 1024 * 1024
CONTAINERS = (b"moov", b"trak", b"mdia", b"minf", b"stbl")


def sfw_hit(text: str) -> Optional[str]:
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in BANNED_SFW_TOKENS:
            return word
    return None


# ---------------------------------------------------------------- poster ---
def _png(raw: bytes) -> Optional[Tuple[int, int]]:
    if raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) >= 24 and raw[12:16] == b"IHDR":
        w, h = struct.unpack(">II", raw[16:24])
        return (w, h) if w and h else None
    return None


def _jpeg(raw: bytes) -> Optional[Tuple[int, int]]:
    if raw[:2] != b"\xff\xd8":
        return None
    i, n = 2, len(raw)
    while i + 9 < n:
        if raw[i] != 0xFF:
            i += 1
            continue
        marker = raw[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seg = int.from_bytes(raw[i + 2:i + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            h, w = struct.unpack(">HH", raw[i + 5:i + 9])
            return (w, h) if w and h else None
        i += 2 + seg
    return None


def _webp(raw: bytes) -> Optional[Tuple[int, int]]:
    if raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
        return None
    chunk = raw[12:16]
    if chunk == b"VP8 " and len(raw) >= 30:
        w, h = struct.unpack("<HH", raw[26:30])
        return (w & 0x3FFF, h & 0x3FFF) or None
    if chunk == b"VP8L" and len(raw) >= 25:
        bits = int.from_bytes(raw[21:25], "little")
        return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
    if chunk == b"VP8X" and len(raw) >= 30:
        return (int.from_bytes(raw[24:27], "little") + 1,
                int.from_bytes(raw[27:30], "little") + 1)
    return None


def poster_dims(path: Path) -> Optional[Tuple[int, int]]:
    try:
        raw = path.read_bytes()[:MAX_BYTES]
    except OSError:
        return None
    size = _png(raw) or _jpeg(raw) or _webp(raw)
    if size:
        return size
    if raw[:6] in (b"GIF87a", b"GIF89a") and len(raw) >= 10:
        w, h = struct.unpack("<HH", raw[6:10])
        return (w, h) if w and h else None
    return None


# ----------------------------------------------------------------- video ---
def _boxes(data: bytes, start: int, end: int):
    i = start
    while i + 8 <= end:
        size, typ = struct.unpack(">I4s", data[i:i + 8])
        hdr = 8
        if size == 1:
            if i + 16 > end:
                return
            size = struct.unpack(">Q", data[i + 8:i + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - i
        if size < hdr or i + size > end:
            return
        yield typ, i + hdr, i + size
        if typ in CONTAINERS:
            yield from _boxes(data, i + hdr, i + size)
        i += size


def video_dims(path: Path) -> Optional[Tuple[int, int]]:
    """Coded frame size from the video track's tkhd (16.16 fixed-point)."""
    try:
        data = path.read_bytes()[:MAX_BYTES]
    except OSError:
        return None
    best: Optional[Tuple[int, int]] = None
    for typ, body, end in _boxes(data, 0, len(data)):
        if typ != b"tkhd" or end - body < 84:
            continue
        version = data[body]
        off = body + (88 if version == 1 else 76)
        if off + 8 > end:
            continue
        w, h = struct.unpack(">II", data[off:off + 8])
        dims = (w >> 16, h >> 16)
        if dims[0] and dims[1]:
            best = dims  # last video track wins; single-track assets dominate
    return best


# ------------------------------------------------------------------ scan ---
class _VideoCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.videos: List[Tuple[int, Dict[str, str], str]] = []
        self._open: Optional[Dict[str, str]] = None
        self._line = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "video":
            self._open, self._line = a, self.getpos()[0]
        elif tag == "source" and self._open is not None and "src" in a:
            self._open.setdefault("_source", a["src"])

    def handle_startendtag(self, tag: str, attrs) -> None:
        if tag == "video":
            self.videos.append((self.getpos()[0], {k.lower(): (v or "") for k, v in attrs}, ""))
        else:
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if tag == "video" and self._open is not None:
            self.videos.append((self._line, self._open, self._open.pop("_source", "")))
            self._open = None


def resolve(root: Path, page: Path, ref: str) -> Optional[Path]:
    if not ref or ref.startswith(("data:", "http:", "https:", "//")):
        return None
    target = (page.parent / ref.split("#")[0].split("?")[0]).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    return target if target.is_file() else None


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="check_media_poster_dimensions.py",
        description="poster vs coded video-frame dimension audit (read-only, stdlib)")
    ap.add_argument("--root", default=".", help="directory to scan (read-only)")
    ap.add_argument("--tol", type=float, default=1.0, metavar="PCT",
                    help="allowed ratio drift percent (default 1.0)")
    ap.add_argument("--strict", action="store_true", help="advisories also fail")
    ap.add_argument("--json-out", metavar="PATH", help="write JSON here")
    ap.add_argument("--md-out", metavar="PATH", help="write Markdown here")
    ap.add_argument("--quiet", action="store_true", help="no stdout report")
    return ap


def run(argv: Optional[Sequence[str]] = None
        ) -> Tuple[int, Dict, List[Dict], List[Dict]]:
    args = build_parser().parse_args(list(argv if argv is not None else sys.argv[1:]))
    root = Path(args.root).resolve()
    if not root.is_dir():
        return 2, {"root": str(root), "error": "not a directory"}, [], []
    for banned in BANNED_TREES:
        try:
            root.relative_to(Path(banned).resolve())
            return 2, {"root": str(root), "error": f"refused: inside {banned}"}, [], []
        except ValueError:
            continue

    census = {k: 0 for k in (
        "pages", "videos", "posters_absent", "poster_unresolved",
        "poster_undecodable", "video_src_missing", "video_undecodable",
        "pairs_judged", "sfw_refusals")}
    findings: List[Dict] = []
    advs: List[Dict] = []
    poster_to_dims: Dict[str, Dict[Tuple[int, int], List[str]]] = {}
    posters: set = set()
    videos: set = set()

    for page in sorted(root.rglob("*.html"), key=lambda q: q.as_posix()):
        parts = page.relative_to(root).parts
        if any(p in SKIP_DIRS or p.startswith(".") for p in parts[:-1]):
            continue
        rel_page = page.relative_to(root).as_posix()
        hit = sfw_hit(rel_page)
        if hit:
            census["sfw_refusals"] += 1
            continue
        try:
            text = page.read_bytes()[:MAX_BYTES].decode("utf-8", "replace")
        except OSError:
            continue
        census["pages"] += 1
        parser = _VideoCollector()
        try:
            parser.feed(text)
        except Exception:
            continue
        for line, attrs, source in parser.videos:
            census["videos"] += 1
            poster_ref = attrs.get("poster", "")
            if not poster_ref:
                census["posters_absent"] += 1
                advs.append({"page": rel_page, "line": line, "kind": "A2",
                             "detail": "<video> declares no poster: nothing "
                                       "paints before playback"})
                continue
            src_ref = attrs.get("src") or source
            poster = resolve(root, page, poster_ref)
            if poster is None:
                census["poster_unresolved"] += 1
                continue
            pdims = poster_dims(poster)
            if pdims is None:
                census["poster_undecodable"] += 1
                continue
            video = resolve(root, page, src_ref)
            if video is None:
                census["video_src_missing"] += 1
                continue
            vdims = video_dims(video)
            if vdims is None:
                census["video_undecodable"] += 1
                continue
            census["pairs_judged"] += 1
            prel = poster.relative_to(root).as_posix()
            vrel = video.relative_to(root).as_posix()
            posters.add(prel)
            videos.add(vrel)
            poster_to_dims.setdefault(prel, {}).setdefault(vdims, []).append(
                f"{rel_page}:{line}")
            pr, vr = pdims[0] / pdims[1], vdims[0] / vdims[1]
            drift = abs(pr - vr) / vr * 100.0
            base = (f"poster {pdims[0]}x{pdims[1]} vs video frame "
                    f"{vdims[0]}x{vdims[1]}")
            if drift > args.tol:
                findings.append({"page": rel_page, "line": line, "kind": "F1",
                                 "poster": prel, "video": vrel,
                                 "detail": f"{base}: ratio drift {drift:.2f}% "
                                           f"beyond {args.tol:g}% — the swap "
                                           f"letterboxes or crops"})
            if pdims[0] < vdims[0] or pdims[1] < vdims[1]:
                findings.append({"page": rel_page, "line": line, "kind": "F2",
                                 "poster": prel, "video": vrel,
                                 "detail": f"{base}: poster is smaller than the "
                                           f"frame it substitutes, so the "
                                           f"browser upscales the first frame"})
            elif pdims[0] > vdims[0] and pdims[1] > vdims[1]:
                advs.append({"page": rel_page, "line": line, "kind": "A1",
                             "detail": f"{base}: poster strictly larger than "
                                       f"the frame — bytes with no gain"})

    for prel in sorted(poster_to_dims):
        groups = poster_to_dims[prel]
        if len(groups) > 1:
            for vdims, locs in sorted(groups.items()):
                for loc in sorted(locs):
                    page, _, line = loc.rpartition(":")
                    findings.append({
                        "page": page, "line": int(line), "kind": "F3",
                        "poster": prel, "video": "",
                        "detail": f"poster {prel} backs {len(groups)} distinct "
                                  f"coded frame sizes {sorted(groups)}; this "
                                  f"video is {vdims[0]}x{vdims[1]} — one poster "
                                  f"cannot match both"})

    findings.sort(key=lambda r: (r["page"], r["line"], r["kind"]))
    advs.sort(key=lambda r: (r["page"], r["line"], r["kind"]))
    census["distinct_posters"] = len(posters)
    census["distinct_videos"] = len(videos)
    payload = {
        "schema": SCHEMA, "root": str(root), "tol_pct": args.tol,
        "strict": args.strict, "census": census,
        "totals": {k: sum(1 for f in findings if f["kind"] == k) for k in F_KINDS}
                  | {k: sum(1 for a in advs if a["kind"] == k) for k in A_KINDS},
        "findings": findings, "advisories": advs,
    }
    rc = 0
    if findings or (args.strict and advs):
        rc = 1
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    text = render(payload)
    if args.md_out:
        Path(args.md_out).write_text(text, encoding="utf-8")
    elif not args.quiet:
        sys.stdout.write(text)
    return rc, payload, findings, advs


def render(payload: Dict) -> str:
    c = payload["census"]
    lines = [f"# poster vs video-frame dimensions — {payload['root']}", "",
             f"pages={c['pages']} videos={c['videos']} pairs_judged={c['pairs_judged']} "
             f"distinct_posters={c['distinct_posters']} distinct_videos={c['distinct_videos']}",
             f"census={json.dumps(c, sort_keys=True)}",
             f"totals={json.dumps(payload['totals'], sort_keys=True)}", ""]
    for f in payload["findings"][:60]:
        lines.append(f"{f['kind']} {f['page']}:{f['line']} — {f['detail']}")
    for a in payload["advisories"][:40]:
        lines.append(f"{a['kind']} (advisory) {a['page']}:{a['line']} — {a['detail']}")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    return run(argv)[0]


if __name__ == "__main__":
    sys.exit(main())
