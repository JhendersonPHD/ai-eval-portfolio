#!/usr/bin/env python3
"""port_video_tag_gate_cli.py — <video> block markup<->disk playback gate (W457).

Standalone pure-stdlib CLI. Input: local HTML files (positional) or a
``--root`` directory of ``*.html``. Output: whether every ``<video>`` block
actually delivers the playback contract the overhaul promises — a poster
attribute, explicit width/height, a caption track, and the playsinline
flag — plus the disk join that makes the markup honest. Schema:
``l3-portfolio/video-tag-gate/v1``.

WHY THIS IS NOT THE NTH VIDEO TOOL (census 2026-12-28, run before writing)
--------------------------------------------------------------------------
The lane tree already owns single-axis laws, and this repo owns the
manifest-driven ones:

  * ``portfolio_video_track_cli.py`` (W269, lane tree): V1 autoplay-without-
    mute, V2 no pause control, V3 poster attribute missing, V4 no loadable
    src, A1 autoplay-without-playsinline — markup attributes only.
  * ``portfolio_video_poster_cli.py`` (W273, lane tree): P1 blank poster,
    P2 track-without-controls, P3 autoplay-without-default-track, P4
    preload invalid value — markup attributes only.
  * ``video_poster_aspect_cli.py`` (W134, lane tree): poster-vs-declared-
    tag-box ratio and inline ``style`` aspect drift.
  * ``port_video_poster_cli.py`` (W449, lane tree): manifest plan mode
    (P1..P11) plus a markup mode for poster presence / aspect / muted
    autoplay — plan root, not the page's own directory.
  * ``check_video_poster_caption_parity.py`` (W179, this repo): declared
    w/h 16:9 parity and C1-C3 caption coverage from the *manifest* dims.
  * ``check_html_media.py`` (W58, this repo): ``<img>`` dimensions (R1),
    not ``<video>``.

What none of them does is the one thing a reader of the HTML can actually
verify: resolve the attributes *against the filesystem next to the page*.
A poster can be renamed, a caption file deleted, a ``.vtt`` saved without
its WEBVTT header, and every attribute-only gate stays green. This CLI
joins each ``<video>`` block to the files its own attributes name, and
checks the two grammar laws the WHATWG spec makes load-bearing:

  * ``width``/``height`` are valid *non-negative integers* (ASCII digits
    only). ``"480px"``, ``"50%"``, ``"0"``, ``"-1"``, ``"auto"`` parse to
    nothing, so the UA reserves no box and the page shifts (CLS).
    https://html.spec.whatwg.org/multipage/embedded-content.html#dimension-attributes
  * Boolean attributes are true by *presence*: ``playsinline="false"``
    still plays inline, ``muted="false"`` is still muted. A generator
    writing ``="false"`` believes it turned the flag off; the player
    turns it on.

Laws (errors move rc; advisories only with --strict)
----------------------------------------------------
  E1 poster_attribute_missing  no ``poster`` attribute, or a blank one.
  E2 poster_unresolved         local ``poster`` does not resolve to a file
                               under the page directory (relative) or
                               ``--base`` (leading ``/``).
  E3 dims_missing              no ``width`` and no ``height`` attribute.
  E4 dims_invalid              width/height present but not a positive
                               ASCII-digit integer (``"0"``, ``"480px"``,
                               ``"50%"``, ``"auto"``).
  E5 dims_half_declared        exactly one of width/height is present.
  E6 captions_track_missing    no ``<track>`` with kind ``captions`` or
                               ``subtitles`` (default kind is subtitles).
  E7 track_src_unresolved      local ``<track src>`` does not resolve to a
                               file next to the page / under ``--base``.
  E8 track_not_webvtt          the track file exists but does not start
                               with a ``WEBVTT`` header (``WEBVTTX`` is
                               not a header: space, tab, or newline must
                               follow the word).
  E9 track_srclang_missing     a captions/subtitles track without
                               ``srclang`` (required by the spec).
  E10 preload_invalid          ``preload`` present but not one of
                               ``none``/``metadata``/``auto``.
  E11 boolean_false_string     a boolean flag (playsinline, muted,
                               autoplay, controls, loop, default) given
                               an explicit ``"false"``/``"no"``/``"off"``/
                               ``"0"`` value: presence is true, so the
                               author meant the opposite of what ships.
  A1 playsinline_missing       no ``playsinline`` on any ``<video>`` —
                               iOS Safari opens the native fullscreen
                               player instead of playing inline.
  A2 autoplay_unguarded        ``autoplay`` without both ``muted`` and
                               ``playsinline``.
  A3 dims_poster_aspect_drift  declared width/height ratio disagrees with
                               the poster's decoded pixel box beyond
                               ``--aspect-rel-tol``.
  A4 remote_asset_unjoined     poster/track is an absolute http(s) or
                               ``data:`` URL: no disk join possible.

rc 0 clean / 1 findings (advisories count with --strict) / 2 input error.
No clock, no network, no writes. Output sorted by (page, line, law).
"""
from __future__ import annotations

import argparse
import json
import re
import struct
import sys
import urllib.parse
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/video-tag-gate/v1"
VERSION = "1.0.0"

BOOLEAN_FLAGS = ("playsinline", "muted", "autoplay", "controls", "loop", "default")
FALSEISH = {"false", "no", "off", "0"}
PRELOAD_VALUES = {"none", "metadata", "auto"}
CAPTION_KINDS = {"captions", "subtitles"}

LAW_SEVERITY = {
    "E1": "error", "E2": "error", "E3": "error", "E4": "error",
    "E5": "error", "E6": "error", "E7": "error", "E8": "error",
    "E9": "error", "E10": "error", "E11": "error",
    "A1": "advisory", "A2": "advisory", "A3": "advisory", "A4": "advisory",
}
LAW_NAMES = {
    "E1": "poster_attribute_missing",
    "E2": "poster_unresolved",
    "E3": "dims_missing",
    "E4": "dims_invalid",
    "E5": "dims_half_declared",
    "E6": "captions_track_missing",
    "E7": "track_src_unresolved",
    "E8": "track_not_webvtt",
    "E9": "track_srclang_missing",
    "E10": "preload_invalid",
    "E11": "boolean_false_string",
    "A1": "playsinline_missing",
    "A2": "autoplay_unguarded",
    "A3": "dims_poster_aspect_drift",
    "A4": "remote_asset_unjoined",
}


# --------------------------------------------------------------------------
# HTML scraping: collect <video> blocks with their <track> children.
# --------------------------------------------------------------------------
class VideoBlock:
    """One <video> element plus the <track> children seen inside it."""

    def __init__(self, attrs: dict[str, str | None], line: int) -> None:
        self.attrs = attrs
        self.line = line
        self.tracks: list[tuple[dict[str, str | None], int]] = []


class VideoBlockScraper(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.videos: list[VideoBlock] = []
        self._open: VideoBlock | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "video":
            self._open = VideoBlock(dict(attrs), self.getpos()[0])
            self.videos.append(self._open)
        elif tag == "track" and self._open is not None:
            self._open.tracks.append((dict(attrs), self.getpos()[0]))

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # Self-closing <track ... /> and <video ... /> spellings.
        if tag == "track" and self._open is not None:
            self._open.tracks.append((dict(attrs), self.getpos()[0]))
        elif tag == "video":
            self._open = VideoBlock(dict(attrs), self.getpos()[0])
            self.videos.append(self._open)

    def handle_endtag(self, tag: str) -> None:
        if tag == "video":
            self._open = None


def scrape_videos(html: str) -> list[VideoBlock]:
    parser = VideoBlockScraper()
    parser.feed(html)
    parser.close()
    return parser.videos


# --------------------------------------------------------------------------
# Small pure helpers.
# --------------------------------------------------------------------------
def is_positive_int(value: str | None) -> bool:
    """WHATWG valid non-negative integer, plus > 0 (a 0 box reserves nothing)."""
    if value is None:
        return False
    text = value.strip()
    return bool(text) and text.isascii() and text.isdigit() and int(text) > 0


def is_remote_url(url: str) -> bool:
    return url.startswith(("http://", "https://", "data:", "//"))


def resolve_local(url: str, page_dir: Path, base: Path | None) -> Path | None:
    """Resolve a local URL against the page dir, or --base for '/'-URLs.

    Returns None when the URL is remote or a root-relative URL with no
    --base given. Query strings and fragments are dropped; percent
    escapes are decoded. The result is not checked for existence.
    """
    if is_remote_url(url):
        return None
    clean = urllib.parse.urlsplit(url).path
    if not clean:
        return None
    decoded = urllib.parse.unquote(clean)
    if decoded.startswith("/"):
        if base is None:
            return None
        return (base / decoded.lstrip("/")).resolve()
    return (page_dir / decoded).resolve()


def is_webvtt_header(head: bytes) -> bool:
    """First line is WEBVTT followed by space, tab, or newline (W3C WebVTT)."""
    line = head.split(b"\n", 1)[0].rstrip(b"\r")
    return line == b"WEBVTT" or line.startswith(b"WEBVTT ") or line.startswith(b"WEBVTT\t")


def intrinsic_size(head: bytes, suffix: str) -> tuple[int, int] | None:
    """Decode (width, height) from PNG/JPEG/WebP/GIF headers, stdlib only."""
    ext = suffix.lower()
    try:
        if ext in (".png", ".webp") and head[:8] == b"\x89PNG\r\n\x1a\n":
            if len(head) >= 24:
                return struct.unpack(">II", head[16:24])
        if ext == ".gif" and head[:6] in (b"GIF87a", b"GIF89a") and len(head) >= 10:
            return struct.unpack("<HH", head[6:10])
        if ext == ".jpeg" or ext == ".jpg":
            # Walk JPEG segments until a Start Of Frame marker.
            if head[:2] != b"\xff\xd8":
                return None
            i = 2
            while i + 4 <= len(head):
                if head[i] != 0xFF:
                    return None
                marker = head[i + 1]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                    if i + 9 > len(head):
                        return None
                    height, width = struct.unpack(">HH", head[i + 5:i + 9])
                    return width, height
                seg_len = struct.unpack(">H", head[i + 2:i + 4])[0]
                if seg_len < 2:
                    return None
                i += 2 + seg_len
            return None
        if ext == ".webp" and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            if head[12:16] == b"VP8X" and len(head) >= 30:
                width = int.from_bytes(head[24:27], "little") & 0xFFFFFF
                height = int.from_bytes(head[27:30], "little") & 0xFFFFFF
                return width, height
            if head[12:16] == b"VP8 " and len(head) >= 30:
                # Lossy bitstream: 14-bit width/height after the 3-byte
                # frame tag and 3-byte start code.
                width = struct.unpack("<H", head[26:28])[0] & 0x3FFF
                height = struct.unpack("<H", head[28:30])[0] & 0x3FFF
                return width, height
            if head[12:16] == b"VP8L" and len(head) >= 25:
                packed = struct.unpack("<I", head[17:21])[0]
                width = (packed & 0x3FFF) + 1
                height = ((packed >> 14) & 0x3FFF) + 1
                return width, height
        return None
    except (struct.error, IndexError):
        return None


# --------------------------------------------------------------------------
# Audit.
# --------------------------------------------------------------------------
def _finding(page: str, line: int, law: str, detail: str) -> dict:
    return {
        "page": page, "line": line, "law": law,
        "name": LAW_NAMES[law], "severity": LAW_SEVERITY[law],
        "detail": detail,
    }


def audit_video_block(video: VideoBlock, page: str, page_dir: Path,
                      base: Path | None, aspect_rel_tol: float) -> list[dict]:
    findings: list[dict] = []
    attrs = video.attrs
    line = video.line

    # --- poster attribute + disk join -------------------------------------
    poster = attrs.get("poster")
    poster_path: Path | None = None
    if poster is None or not poster.strip():
        findings.append(_finding(page, line, "E1",
                                 "<video> declares no poster attribute — "
                                 "the pre-play box is an empty hole."))
    elif is_remote_url(poster.strip()):
        findings.append(_finding(page, line, "A4",
                                 f"poster {poster!r} is remote; no disk join."))
    else:
        poster_path = resolve_local(poster.strip(), page_dir, base)
        if poster_path is not None:
            if not poster_path.is_file():
                findings.append(_finding(page, line, "E2",
                                         f"poster {poster!r} does not resolve "
                                         f"to a file next to the page."))
            elif poster_path.stat().st_size == 0:
                findings.append(_finding(page, line, "E2",
                                         f"poster {poster!r} resolves to an "
                                         "empty file."))
            poster_path = poster_path if poster_path.is_file() else None
        # poster_path is None with no --base: root-relative, unjudgeable.

    # --- explicit width/height grammar ------------------------------------
    width = attrs.get("width")
    height = attrs.get("height")
    if width is None and height is None:
        findings.append(_finding(page, line, "E3",
                                 "<video> declares neither width nor height — "
                                 "no reserved box, layout shifts on load."))
    elif width is None or height is None:
        missing = "width" if width is None else "height"
        findings.append(_finding(page, line, "E5",
                                 f"<video> declares only one of width/height "
                                 f"({missing} missing) — the pair reserves "
                                 "the box; one alone does not."))
    elif not is_positive_int(width) or not is_positive_int(height):
        findings.append(_finding(page, line, "E4",
                                 f"width={width!r} height={height!r} are not "
                                 "positive ASCII-digit integers — the UA "
                                 "ignores them and reserves no box."))

    # --- caption tracks ----------------------------------------------------
    caption_tracks = []
    for track_attrs, track_line in video.tracks:
        kind = (track_attrs.get("kind") or "subtitles").strip().lower()
        if kind in CAPTION_KINDS:
            caption_tracks.append((track_attrs, track_line))
    if not caption_tracks:
        findings.append(_finding(page, line, "E6",
                                 "<video> has no <track kind=captions|subtitles> "
                                 "— the 30s explainers ship captions."))
    for track_attrs, track_line in caption_tracks:
        if not (track_attrs.get("srclang") or "").strip():
            findings.append(_finding(page, track_line, "E9",
                                     "<track> has no srclang — required for "
                                     "captions/subtitles."))
        src = track_attrs.get("src")
        if src is None or not src.strip():
            continue  # blank src: attribute grammar, owned by W303.
        if is_remote_url(src.strip()):
            findings.append(_finding(page, track_line, "A4",
                                     f"track src {src!r} is remote; no disk join."))
            continue
        track_path = resolve_local(src.strip(), page_dir, base)
        if track_path is not None:
            if not track_path.is_file():
                findings.append(_finding(page, track_line, "E7",
                                         f"track src {src!r} does not resolve "
                                         "to a file next to the page."))
            else:
                with track_path.open("rb") as fh:
                    head = fh.read(64)
                if not is_webvtt_header(head):
                    findings.append(_finding(page, track_line, "E8",
                                             f"track src {src!r} does not start "
                                             "with a WEBVTT header."))

    # --- preload grammar ----------------------------------------------------
    preload = attrs.get("preload")
    if preload is not None and preload.strip().lower() not in PRELOAD_VALUES:
        findings.append(_finding(page, line, "E10",
                                 f"preload={preload!r} is not one of "
                                 "none/metadata/auto."))

    # --- boolean presence semantics ----------------------------------------
    for flag in BOOLEAN_FLAGS:
        if flag in attrs:
            value = attrs[flag]
            if value is not None and value.strip().lower() in FALSEISH:
                findings.append(_finding(page, line, "E11",
                                         f'{flag}="{value}" is still {flag} — '
                                         "boolean attributes are true by "
                                         "presence; the author meant off."))

    # --- playsinline / autoplay advisories ---------------------------------
    if "playsinline" not in attrs:
        findings.append(_finding(page, line, "A1",
                                 "<video> has no playsinline — iOS Safari "
                                 "opens the native fullscreen player."))
    if "autoplay" in attrs and ("muted" not in attrs or "playsinline" not in attrs):
        findings.append(_finding(page, line, "A2",
                                 "autoplay without both muted and "
                                 "playsinline — browsers pause it."))
    # --- declared box vs poster aspect --------------------------------------
    if poster_path is not None and is_positive_int(width) and is_positive_int(height):
        with poster_path.open("rb") as fh:
            head = fh.read(64)
        size = intrinsic_size(head, poster_path.suffix)
        if size is not None:
            declared = int(width) / int(height)
            actual = size[0] / size[1]
            if abs(actual / declared - 1.0) > aspect_rel_tol:
                findings.append(_finding(page, line, "A3",
                                         f"declared box {width}x{height} "
                                         f"(ratio {declared:.3f}) disagrees "
                                         f"with poster {size[0]}x{size[1]} "
                                         f"(ratio {actual:.3f})."))
    return findings


def audit_html(html: str, page: str, page_dir: Path,
               base: Path | None, aspect_rel_tol: float) -> dict:
    videos = scrape_videos(html)
    findings: list[dict] = []
    for video in videos:
        findings.extend(audit_video_block(video, page, page_dir, base,
                                          aspect_rel_tol))
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"]))
    return {
        "page": page,
        "videos": len(videos),
        "findings": findings,
        "errors": sum(1 for f in findings if f["severity"] == "error"),
        "advisories": sum(1 for f in findings if f["severity"] == "advisory"),
    }


def discover_html(root: Path) -> list[Path]:
    return sorted(p for p in root.glob("*.html") if p.is_file())


# --------------------------------------------------------------------------
# Output.
# --------------------------------------------------------------------------
def render_json(report: dict) -> str:
    return json.dumps(report, indent=2, sort_keys=True) + "\n"


def render_md(report: dict, title: str) -> str:
    lines = [f"# {title}", "",
             f"Schema: `{SCHEMA}` v{VERSION}. "
             "Read-only, stdlib, offline. "
             "Errors move rc; advisories only with --strict.", ""]
    for page in report["pages"]:
        lines.append(f"## {page['page']} — {page['videos']} video block(s), "
                     f"{page['errors']} error(s), {page['advisories']} advisory(ies)")
        if not page["findings"]:
            lines.append("Clean.")
        for f in page["findings"]:
            lines.append(f"- {f['law']} ({f['severity']}) line {f['line']} "
                         f"{f['name']}: {f['detail']}")
        lines.append("")
    lines.append(f"TOTAL: {report['totals']['videos']} video block(s), "
                 f"{report['totals']['errors']} error(s), "
                 f"{report['totals']['advisories']} advisory(ies).")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Validate <video> blocks: poster, width/height, "
                    "captions track, playsinline — joined to files on disk.")
    ap.add_argument("files", nargs="*", help="HTML files to audit.")
    ap.add_argument("--root", action="append", default=[],
                    help="Directory of *.html to audit (non-recursive). "
                         "Repeatable.")
    ap.add_argument("--base", default=None,
                    help="Site root for leading-'/' poster/track URLs.")
    ap.add_argument("--aspect-rel-tol", type=float, default=0.02,
                    help="Relative aspect tolerance for A3 (default 0.02).")
    ap.add_argument("--json", action="store_true", help="Emit JSON.")
    ap.add_argument("--md", action="store_true", help="Emit Markdown.")
    ap.add_argument("--out", default=None, help="Write output to PATH.")
    ap.add_argument("--strict", action="store_true",
                    help="Advisories also move rc to 1.")
    ap.add_argument("--quiet", action="store_true", help="Suppress stdout.")
    ap.add_argument("--title", default="Video tag gate",
                    help="Markdown title (default: 'Video tag gate').")
    args = ap.parse_args(argv)

    targets: list[Path] = []
    for raw in args.files:
        path = Path(raw)
        if not path.is_file():
            print(f"error: not a file: {raw}", file=sys.stderr)
            return 2
        targets.append(path)
    for root in args.root:
        root_path = Path(root)
        if not root_path.is_dir():
            print(f"error: not a directory: {root}", file=sys.stderr)
            return 2
        targets.extend(discover_html(root_path))
    if not targets:
        print("error: no HTML files given (positional or --root)", file=sys.stderr)
        return 2

    base = Path(args.base).resolve() if args.base else None
    pages: list[dict] = []
    for path in sorted(set(targets)):
        try:
            html = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print(f"error: cannot read {path}: {exc}", file=sys.stderr)
            return 2
        pages.append(audit_html(html, str(path), path.resolve().parent,
                                base, args.aspect_rel_tol))
    report = {
        "schema": SCHEMA, "version": VERSION,
        "pages": pages,
        "totals": {
            "pages": len(pages),
            "videos": sum(p["videos"] for p in pages),
            "errors": sum(p["errors"] for p in pages),
            "advisories": sum(p["advisories"] for p in pages),
        },
    }
    if args.json:
        text = render_json(report)
    elif args.md:
        text = render_md(report, args.title)
    else:
        text = render_md(report, args.title)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    if not args.quiet:
        print(text, end="")
    if report["totals"]["errors"]:
        return 1
    if args.strict and report["totals"]["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
