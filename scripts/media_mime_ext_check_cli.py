#!/usr/bin/env python3
"""media_mime_ext_check_cli.py — magic-bytes vs file-extension auditor.

Schema: l3-portfolio/media-mime-ext-check/v1

W120. Read-only, stdlib-only, no network, no clock, deterministic. Walks a
media corpus (default ``site/media``) and asks the one question no sibling
tool asks: **does what the bytes ARE match what the filename CLAIMS?** The
extension is how every static host, CDN and ``<source type=...>`` hint picks a
``Content-Type``; the bytes are what the decoder actually gets. When they
disagree the asset previews locally and breaks in production.

Why a new tool (gap proof, sibling docstrings read 2026-12-24):
  asset_budget_linter.py (W253) parses image headers for DIMENSIONS and byte
    budgets; its D2 fires when a header will not PARSE at all, so a valid JPEG
    published as ``.webp`` passes it outright — the header reads fine.
  check_asset_budgets.py (W239) prices JS/CSS transfer and states "no image
    decoder"; bytes only, never format identity.
  check_og_image_dims.py probes the same formats but scoped to the og:image
    meta of HTML pages — it never audits the media corpus as files.
  audit_video_manifest_faststart.py reads the MP4 box list for the moov
    position; it assumes the file IS an MP4 and never compares to the name.
  check_social_card_image_assets.py matches card manifest entries to paths —
    existence, not format identity.
  => nothing in the portfolio detects a MIME from magic bytes and checks it
  against the extension. The overhaul ships ~40 mp4/webp pairs plus posters,
  charts (SVG/PNG), a PDF brief and fonts from exactly these files.

Detection model (offset signatures; no external libs):
  PNG    89 50 4E 47 0D 0A 1A 0A
  JPEG   FF D8 FF
  GIF    GIF87a / GIF89a
  WebP   RIFF ???? WEBP          WAV  RIFF ???? WAVE
  AIFF   FORM ???? AIFF/AIFC     AVI  RIFF ???? LIST AVI
  ISO base media  ???? ftyp + brand at +8 (avif/heic/qt/M4A/3GP/isom family);
                   compatible brands at +12/+16/... are also consulted, since
                   avif files routinely carry brand ``mif1`` first.
  Matroska/WebM  1A 45 DF A3, then the DocType ASCII within the head window
  Ogg    OggS, then the codec node (OpusHead / vorbis / theora / Speex)
  FLAC   fLaC        MP3  ID3 or a frame sync FF Ex    MIDI MThd
  BMP BM   TIFF II 2A 00 / MM 00 2A   ICO 00 00 01 00
  WOFF   wOFF / wOF2   SFNT 00 01 00 00 / OTTO / true / ttcf
  PDF    %PDF-      ZIP  PK 03 04 (05/06, 07/08)
  gzip/bzip2/xz/zstd/7z/RAR archive magics (the ``archive`` corpus dir)
  SVG    no byte magic: BOM/whitespace-stripped text starting ``<?xml``/``<svg``

Laws — findings (rc 1):
  E1 magic_extension_mismatch  the bytes resolve to a format whose accepted
      extensions do not include this file's extension. The mislabeled asset is
      the classic silent production break: Chrome sniffs ``<img>`` content and
      paints it, so the bug survives local QA, while ``<source type=...>``,
      ``fetch()`` + ``createObjectURL`` and any CDN that derives
      ``Content-Type`` from the path all take the filename at its word.
  E2 header_unreadable         the extension belongs to the media taxonomy but
      no signature matches and the file is long enough to judge. Either a
      truncated render, a text error page saved under a media name, or a
      format this tool does not know yet (see A5).
  E3 empty_or_truncated        fewer bytes than that extension's signature
      needs (a 0-byte poster from a failed ffmpeg pass is the live case).

Advisories (rc-neutral unless --strict-advisories):
  A3 subtype_drift             the container family matches the extension but
      the codec/brand inside does not: ``.mov`` carrying an isom video brand,
      ``.mp4`` whose brand is ``qt  `` (QuickTime), ``.m4a`` with a video
      brand, ``.ogv`` carrying Opus audio. Browsers accept these;
      ``type="video/ogg"`` and iOS do not reliably.
  A4 svg_text_sniffed          image/svg+xml judged from a text prefix rather
      than a byte magic — stated so the count is visible, not assumed detected.
  A5 skipped_extension         extension outside the media taxonomy, reported
      once per DISTINCT extension with a file count, so a new asset type shows
      up in the report instead of passing silently.

Grounding (search_hub.py --mode web, fetched live 2026-12-24, per fleet rule):
  https://mimesniff.spec.whatwg.org/ — the sniffing algorithm is exactly the
    byte-prefix model above, and it is why the mismatch matters: browsers
    sniff ``<img>`` content but never an explicit ``type=`` attribute.
  https://file-extensions.com/docs/mov,
  https://datafield.dev/data-recovery-and-digital-forensics/appendices/appendix-a-file-signatures-reference.html
    and https://viewjson.net/blog/what-is-file-magic-number — signature tables
    cross-checked against the map below.
  ISO 14496-12 (ftyp brand semantics) + nokiatech HEIF notes: major brand at
    offset 8 plus compatible brands; basis for the avif/heic/qt/M4A split and
    for consulting +16 rather than only the major brand.
  https://www.matroska.org/technical/syntax.html — EBML DocType separates
    WebM from Matroska; same container magic at offset 0.
  https://wiki.xiph.org/MIME_Types_and_File_Extensions — Ogg codec-vs-extension
    mapping (``.oga`` audio / ``.ogv`` video), the basis for A3.

Exit codes (lane convention, as in W115/W118/W119): 0 clean / 1 findings (or
any advisory under --strict-advisories) / 2 bad invocation or IO fault / 3 SFW
law violated. Nothing is ever written on rc 3: the L2/L3 air-gap holds by
refusing to name an L2 path inside an L3 report. The CLI never writes inside
the scanned tree and never opens a file for anything but a bounded header read.

Usage:
  scripts/media_mime_ext_check_cli.py --root site/media
  scripts/media_mime_ext_check_cli.py --root site/media --json
  scripts/media_mime_ext_check_cli.py --root . --ext png --ext webp \
      --md-out reports/media-mime-ext-check.md \
      --json-out reports/media-mime-ext-check.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

SCHEMA = "l3-portfolio/media-mime-ext-check/v1"

# Header window. 4 KiB is generous: every signature here lives in the first
# 41 bytes, and the Matroska DocType / Ogg codec node sit well inside it. The
# read is bounded so a 1.1 GB render costs 4 KiB of RAM.
HEAD_BYTES = 4096

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})


class InputLaw(Exception):
    """Bad invocation: missing root, no candidates, unreadable file."""


class SfwViolation(Exception):
    """L2/L3 air-gap law: an explicit token in a path or in the report."""


@dataclass(frozen=True)
class Format:
    """One detected format: identity, the extensions that are legal for it,
    the minimum header bytes needed to be conclusive, and (for container
    families) the narrower extension set the inner codec/brand supports."""

    name: str
    mime: str
    exts: frozenset
    need: int
    narrow: Optional[frozenset] = None
    note: str = ""


# --------------------------------------------------------------------------
# Signature probes. Each takes the head window, returns a Format or None.
# Order matters: the RIFF/ftyp families must be tested before the short
# magics that could shadow them.
# --------------------------------------------------------------------------

ISO_VIDEO_BRANDS = frozenset({
    "isom", "iso2", "iso4", "iso5", "iso6", "avc1", "mp41", "mp42", "mp4v",
    "hvc1", "hev1", "dash", "msdh", "msvi", "msvh", "M4V ", "m4v ", "f4v ",
    "avx1", "XAVC", "mmp4", "caep",
})
ISO_AVIF_BRANDS = frozenset({"avif", "avis"})
ISO_HEIF_BRANDS = frozenset({"heic", "heix", "heim", "heis", "hevc", "hevm",
                             "hevs", "mif1", "msf1", "heom"})
ISO_AUDIO_BRANDS = frozenset({"M4A ", "M4B ", "M4P ", "m4a ", "mp4a"})
ISO_3GP_BRANDS = frozenset({"3gp4", "3gp5", "3gp6", "3gp7", "3g2a", "3g2b",
                            "3g2c", "KDDI", "MA12", "mma1", "vvc1"})


def _brands(head: bytes) -> List[str]:
    """Major brand at +8 plus the compatible-brands list inside the box."""
    out = [head[8:12].decode("latin-1", "replace")]
    size = int.from_bytes(head[0:4], "big")
    if 16 <= size <= len(head):
        for off in range(16, size - 3, 4):
            out.append(head[off:off + 4].decode("latin-1", "replace"))
    return out


def _iso_base_media(head: bytes) -> Format:
    brands = _brands(head)
    joined = set(brands)
    if joined & ISO_AVIF_BRANDS:
        return Format("avif", "image/avif", frozenset({"avif"}), 12)
    if joined & ISO_HEIF_BRANDS:
        return Format("heif", "image/heic", frozenset({"heic", "heif"}), 12)
    if "qt  " in joined:
        return Format("quicktime", "video/quicktime", frozenset({"mov", "qt"}),
                      12)
    if joined & ISO_AUDIO_BRANDS:
        return Format("aac-in-mp4", "audio/mp4", frozenset({"m4a", "m4b"}), 12,
                      narrow=frozenset({"m4a", "m4b"}),
                      note="audio-only ftyp brand")
    if joined & ISO_3GP_BRANDS:
        return Format("3gpp", "video/3gpp", frozenset({"3gp", "3g2"}), 12)
    if joined & ISO_VIDEO_BRANDS or any(b[:2] == "mp" for b in brands):
        # Family-wide legal extensions: .mov/.m4a files with an isom brand read
        # fine in browsers, so only an out-of-family name is an E1. The exact
        # brand is a narrower claim -> A3.
        return Format("mp4", "video/mp4",
                      frozenset({"mp4", "m4v", "mov", "m4a", "m4b"}), 12,
                      narrow=frozenset({"mp4", "m4v"}),
                      note=f"brand {brands[0]!r}")
    return Format("iso-base-media", "video/mp4",
                  frozenset({"mp4", "m4v", "mov"}), 12,
                  note=f"brand {brands[0]!r}")


def _riff(head: bytes) -> Optional[Format]:
    form = head[8:12]
    if form == b"WEBP":
        return Format("webp", "image/webp", frozenset({"webp"}), 12)
    if form == b"WAVE":
        return Format("wav", "audio/wav", frozenset({"wav"}), 12)
    if form == b"AVI " and head[12:16] == b"LIST":
        return Format("avi", "video/x-msvideo", frozenset({"avi"}), 16)
    return None


def _form(head: bytes) -> Optional[Format]:
    if head[0:4] == b"FORM" and head[8:12] in (b"AIFF", b"AIFC"):
        return Format("aiff", "audio/aiff", frozenset({"aiff", "aif"}), 12)
    return None


def _matroska(head: bytes) -> Optional[Format]:
    if head[0:4] != b"\x1a\x45\xdf\xa3":
        return None
    # DocType is the second EBML element and lands in the first ~40 bytes.
    if b"webm" in head[:64]:
        return Format("webm", "video/webm", frozenset({"webm"}), 4)
    if b"matroska" in head[:64]:
        return Format("mkv", "video/x-matroska", frozenset({"mkv", "mka"}), 4)
    return Format("matroska-family", "video/x-matroska",
                  frozenset({"mkv", "mka", "webm"}), 4,
                  note="DocType not found in head window")


def _ogg(head: bytes) -> Optional[Format]:
    if head[0:4] != b"OggS":
        return None
    family = frozenset({"ogg", "oga", "ogv", "opus", "spx"})
    if b"OpusHead" in head:
        return Format("ogg-opus", "audio/ogg", family, 4,
                      narrow=frozenset({"opus", "oga", "ogg"}),
                      note="Opus stream")
    if b"theora" in head:
        return Format("ogg-theora", "video/ogg", family, 4,
                      narrow=frozenset({"ogv"}), note="Theora video")
    if b"vorbis" in head:
        return Format("ogg-vorbis", "audio/ogg", family, 4,
                      narrow=frozenset({"oga", "ogg"}), note="Vorbis audio")
    if b"Speex  " in head:
        return Format("ogg-speex", "audio/ogg", family, 4,
                      narrow=frozenset({"spx", "ogg"}), note="Speex audio")
    return Format("ogg", "audio/ogg", family, 4)


def _mp3(head: bytes) -> Optional[Format]:
    if head[0:3] == b"ID3":
        return Format("mp3", "audio/mpeg", frozenset({"mp3"}), 3)
    b0, b1, b2 = head[0], head[1], head[2]
    if b0 == 0xFF and (b1 & 0xE0) == 0xE0 and (b1 & 0x18) != 0 \
            and (b2 & 0xE0) != 0xE0:
        return Format("mp3", "audio/mpeg", frozenset({"mp3"}), 3,
                      note="frame sync, no ID3 tag")
    return None


def _svg(head: bytes) -> Optional[Format]:
    body = head.lstrip(b"\xef\xbb\xbf \t\r\n")
    if body.startswith(b"<svg") or (body.startswith(b"<?xml")
                                    and b"<svg" in head[:HEAD_BYTES]):
        return Format("svg", "image/svg+xml", frozenset({"svg"}), 5,
                      note="text-sniffed, no byte magic")
    return None


def _probe(head: bytes) -> Optional[Format]:
    if len(head) >= 8 and head[0:8] == b"\x89PNG\r\n\x1a\n":
        return Format("png", "image/png", frozenset({"png", "apng"}), 8)
    if len(head) >= 3 and head[0:3] == b"\xff\xd8\xff":
        return Format("jpeg", "image/jpeg", frozenset({"jpg", "jpeg", "jfif"}),
                      3)
    if len(head) >= 6 and head[0:6] in (b"GIF87a", b"GIF89a"):
        return Format("gif", "image/gif", frozenset({"gif"}), 6)
    if len(head) >= 12 and head[0:4] == b"RIFF":
        return _riff(head)
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return _iso_base_media(head)
    if len(head) >= 12:
        form = _form(head)
        if form is not None:
            return form
    if len(head) >= 4:
        mkv = _matroska(head)
        if mkv is not None:
            return mkv
        ogg = _ogg(head)
        if ogg is not None:
            return ogg
    if len(head) >= 4 and head[0:4] == b"fLaC":
        return Format("flac", "audio/flac", frozenset({"flac"}), 4)
    if len(head) >= 4 and head[0:4] == b"MThd":
        return Format("midi", "audio/midi", frozenset({"mid", "midi"}), 4)
    if len(head) >= 2 and head[0:2] == b"BM":
        return Format("bmp", "image/bmp", frozenset({"bmp", "dib"}), 2)
    if len(head) >= 4 and head[0:4] in (b"II\x2a\x00", b"MM\x00\x2a"):
        return Format("tiff", "image/tiff", frozenset({"tif", "tiff"}), 4)
    if len(head) >= 4 and head[0:4] == b"\x00\x00\x01\x00":
        return Format("ico", "image/vnd.microsoft.icon", frozenset({"ico"}), 4)
    if len(head) >= 4 and head[0:4] in (b"wOFF", b"wOF2"):
        two = head[0:4] == b"wOF2"
        return Format("woff2" if two else "woff",
                      "font/woff2" if two else "font/woff",
                      frozenset({"woff2"}) if two else frozenset({"woff"}), 4)
    if len(head) >= 4 and head[0:4] in (b"\x00\x01\x00\x00", b"OTTO",
                                        b"true", b"ttcf"):
        return Format("opentype", "font/sfnt", frozenset({"ttf", "otf", "ttc"}),
                      4)
    if len(head) >= 5 and head[0:5] == b"%PDF-":
        return Format("pdf", "application/pdf", frozenset({"pdf"}), 5)
    if len(head) >= 4 and head[0:4] in (b"PK\x03\x04", b"PK\x05\x06",
                                        b"PK\x07\x08"):
        return Format("zip", "application/zip", frozenset({"zip"}), 4)
    if len(head) >= 2 and head[0:2] == b"\x1f\x8b":
        return Format("gzip", "application/gzip", frozenset({"gz", "tgz"}), 2)
    if len(head) >= 3 and head[0:3] == b"BZh":
        return Format("bzip2", "application/x-bzip2", frozenset({"bz2"}), 3)
    if len(head) >= 6 and head[0:6] == b"\xfd7zXZ\x00":
        return Format("xz", "application/x-xz", frozenset({"xz"}), 6)
    if len(head) >= 4 and head[0:4] == b"\x28\xb5\x2f\xfd":
        return Format("zstd", "application/zstd", frozenset({"zst"}), 4)
    if len(head) >= 6 and head[0:6] == b"7z\xbc\xaf\x27\x1c":
        return Format("7z", "application/x-7z-compressed", frozenset({"7z"}), 6)
    if len(head) >= 7 and head[0:7] in (b"Rar!\x1a\x07\x00",
                                        b"Rar!\x1a\x07\x01"):
        return Format("rar", "application/vnd.rar", frozenset({"rar"}), 7)
    if len(head) >= 3:
        mp3 = _mp3(head)
        if mp3 is not None:
            return mp3
    if len(head) >= 5:
        svg = _svg(head)
        if svg is not None:
            return svg
    return None


# --------------------------------------------------------------------------
# Extension taxonomy, derived from the probes above so the two can never
# drift apart. `need` is the per-extension minimum conclusive header length.
# --------------------------------------------------------------------------

_EXT_TO_FORMATS: Dict[str, Set[str]] = {}
_EXT_NEED: Dict[str, int] = {}


def _seed_taxonomy() -> None:
    samples = [
        b"\x89PNG\r\n\x1a\n" + b"\x00" * 8,
        b"\xff\xd8\xff\xe0" + b"\x00" * 8,
        b"GIF89a" + b"\x00" * 8,
        b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 8,
        b"RIFF\x00\x00\x00\x00WAVEfmt " + b"\x00" * 8,
        b"RIFF\x00\x00\x00\x00AVI LIST" + b"\x00" * 8,
        b"FORM\x00\x00\x00\x08AIFF" + b"\x00" * 8,
        b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00" + b"\x00" * 32,
        b"\x00\x00\x00\x18ftypqt  \x00\x00\x02\x00" + b"\x00" * 32,
        b"\x00\x00\x00\x20ftypmif1\x00\x00\x00\x00avif" + b"\x00" * 32,
        b"\x00\x00\x00\x20ftypmif1\x00\x00\x00\x00heic" + b"\x00" * 32,
        b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00mp42" + b"\x00" * 32,
        b"\x00\x00\x00\x20ftyp3gp5\x00\x00\x00\x00isom" + b"\x00" * 32,
        b"\x1a\x45\xdf\xa3\x01\x00\x00\x00\x00\x00\x00\x1f\x42\x82\x84"
        b"webm" + b"\x00" * 8,
        b"\x1a\x45\xdf\xa3\x01\x00\x00\x00\x00\x00\x00\x22\x42\x82\x88"
        b"matroska" + b"\x00" * 8,
        b"OggS\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00OpusHead" + b"\x00" * 8,
        b"OggS\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00theora" + b"\x00" * 8,
        b"OggS\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00vorbis" + b"\x00" * 8,
        b"OggS\x00\x02\x00\x00\x00\x00\x00\x00\x00\x00Speex  " + b"\x00" * 8,
        b"fLaC" + b"\x00" * 8,
        b"MThd" + b"\x00\x00\x00\x06",
        b"BM" + b"\x00" * 8,
        b"II\x2a\x00" + b"\x00" * 8,
        b"\x00\x00\x01\x00" + b"\x00" * 8,
        b"wOFF\x00\x00\x00\x00",
        b"wOF2\x00\x00\x00\x00",
        b"\x00\x01\x00\x00" + b"\x00" * 8,
        b"OTTO\x00\x01\x00\x00" + b"\x00" * 8,
        b"%PDF-1.7\n",
        b"PK\x03\x04\x14\x00\x00\x00",
        b"\x1f\x8b\x08\x00",
        b"BZh9",
        b"\xfd7zXZ\x00",
        b"\x28\xb5\x2f\xfd\x00\x00",
        b"7z\xbc\xaf\x27\x1c\x00",
        b"Rar!\x1a\x07\x01\x00",
        b"ID3\x03\x00\x00\x00",
        b"<svg xmlns='http://www.w3.org/2000/svg'/>",
    ]
    for blob in samples:
        fmt = _probe(blob)
        if fmt is None:  # pragma: no cover - guard against taxonomy drift
            raise RuntimeError(f"sample probe failed for {blob[:8]!r}")
        for ext in fmt.exts:
            _EXT_TO_FORMATS.setdefault(ext, set()).add(fmt.name)
            _EXT_NEED[ext] = max(_EXT_NEED.get(ext, 0), fmt.need)


_seed_taxonomy()

# Extension -> legal format names (inverse of the probe table; the two can
# never drift because this map is DERIVED from it, not hand-copied).
EXT_TO_FORMATS: Dict[str, frozenset] = {
    ext: frozenset(names) for ext, names in _EXT_TO_FORMATS.items()
}

MEDIA_EXTS: frozenset = frozenset(EXT_TO_FORMATS)

# Container families: an extension legal for one family member but carrying a
# DIFFERENT member's bytes is A3 (subtype drift), not E1. Only genuinely
# interchangeable containers live here — riff is deliberately absent, since a
# WAV named .webp is a real break, not a cousin.
FAMILY_OF: Dict[str, str] = {
    "mp4": "iso-base-media", "quicktime": "iso-base-media",
    "aac-in-mp4": "iso-base-media", "3gpp": "iso-base-media",
    "iso-base-media": "iso-base-media",
    "webm": "ebml", "mkv": "ebml", "matroska-family": "ebml",
    "ogg": "ogg", "ogg-opus": "ogg", "ogg-theora": "ogg",
    "ogg-vorbis": "ogg", "ogg-speex": "ogg",
}

LAWS = {
    "E1": "magic_extension_mismatch",
    "E2": "header_unreadable",
    "E3": "empty_or_truncated",
    "A3": "subtype_drift",
    "A4": "svg_text_sniffed",
    "A5": "skipped_extension",
}
ERROR_LAWS = ("E1", "E2", "E3")


@dataclass
class Finding:
    law: str
    path: str
    detail: str
    ext: str
    mime: str

    def as_dict(self) -> dict:
        return {"law": self.law, "name": LAWS[self.law], "path": self.path,
                "ext": self.ext, "mime": self.mime, "detail": self.detail}


@dataclass
class Report:
    census: Dict[str, Any]
    findings: List[Finding]

    @property
    def errors(self) -> List[Finding]:
        return [f for f in self.findings if f.law in ERROR_LAWS]

    @property
    def advisories(self) -> List[Finding]:
        return [f for f in self.findings if f.law not in ERROR_LAWS]


def sfw_scan(text: str) -> Optional[str]:
    low = text.lower()
    for tok in sorted(BANNED_SFW_TOKENS):
        if tok in low:
            return tok
    return None


def iter_candidates(root: Path, ext_filters: Sequence[str],
                    exclude: Sequence[str]) -> List[Path]:
    if not root.exists():
        raise InputLaw(f"root does not exist: {root}")
    if not root.is_dir():
        raise InputLaw(f"root is not a directory: {root}")
    out: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            rel = os.path.relpath(os.path.join(dirpath, name), root)
            low = rel.lower()
            if any(x in low for x in exclude):
                continue
            if name.startswith("."):
                continue
            sfw = sfw_scan(rel)
            if sfw:
                raise SfwViolation(f"{sfw} in path {rel}")
            ext = Path(name).suffix.lower().lstrip(".")
            if ext_filters and ext not in ext_filters:
                continue
            out.append(Path(rel))
    return out


def ext_family(ext: str) -> str:
    """Family key of an extension's first claimed format (for A3 vs E1)."""
    names = EXT_TO_FORMATS.get(ext)
    if not names:
        return ""
    return FAMILY_OF.get(sorted(names)[0], "")


def judge(rel: Path, root: Path) -> Tuple[List[Finding], dict]:
    """Read one header, return (findings for this file, census facts)."""
    ext = rel.suffix.lower().lstrip(".")
    facts = {"ext": ext, "size": 0, "detected": "", "mime": ""}
    path = root / rel
    try:
        with path.open("rb") as fh:
            head = fh.read(HEAD_BYTES)
        facts["size"] = path.stat().st_size
    except OSError as exc:
        raise InputLaw(f"unreadable {rel}: {exc}") from exc

    if ext not in MEDIA_EXTS:
        return [Finding("A5", str(rel),
                        f".{ext} is outside the media taxonomy; skipped",
                        ext, "")], facts

    fmt = _probe(head)
    need = _EXT_NEED.get(ext, 12)
    if fmt is None:
        if len(head) < need:
            return [Finding(
                "E3", str(rel),
                f"{len(head)} bytes is shorter than the {need}-byte .{ext} "
                f"signature; nothing to judge", ext, "")], facts
        return [Finding(
            "E2", str(rel),
            f".{ext} name, but no known signature in the first "
            f"{min(len(head), HEAD_BYTES)} bytes "
            f"(starts {head[:8].hex() or 'empty'})", ext, "")], facts

    facts["detected"] = fmt.name
    facts["mime"] = fmt.mime
    findings: List[Finding] = []
    if ext not in fmt.exts:
        if ext_family(ext) and ext_family(ext) == FAMILY_OF.get(fmt.name):
            findings.append(Finding(
                "A3", str(rel),
                f".{ext} is legal in {ext_family(ext)} but the bytes are "
                f"{fmt.name} ({fmt.note or fmt.mime})", ext, fmt.mime))
        else:
            findings.append(Finding(
                "E1", str(rel),
                f"bytes are {fmt.name} ({fmt.mime}); legal extensions are "
                f"{sorted(fmt.exts)}, not .{ext}", ext, fmt.mime))
        return findings, facts

    if fmt.note.startswith("text-sniffed"):
        findings.append(Finding(
            "A4", str(rel),
            f"image/svg+xml from a text prefix, not a byte magic "
            f"({fmt.note})", ext, fmt.mime))
    if fmt.narrow is not None and ext not in fmt.narrow:
        findings.append(Finding(
            "A3", str(rel),
            f".{ext} accepted for the container, but the stream is "
            f"{fmt.note or fmt.name}; prefer {sorted(fmt.narrow)}",
            ext, fmt.mime))
    return findings, facts


def build_report(root: Path, ext_filters: Sequence[str],
                 exclude: Sequence[str]) -> Report:
    cands = iter_candidates(root, ext_filters, exclude)
    if not cands:
        raise InputLaw(f"no candidate files under {root} "
                       f"(--ext {list(ext_filters) or 'media taxonomy'})")
    findings: List[Finding] = []
    census: Dict[str, Any] = {
        "files_scanned": len(cands),
        "judged": 0,
        "matched": 0,
        "mismatched": 0,
        "unreadable": 0,
        "truncated": 0,
        "by_extension": {},
        "ext_formats": {},
        "by_detected_format": {},
        "by_mime": {},
        "bytes_read": 0,
        "head_bytes": HEAD_BYTES,
    }
    by_ext: Dict[str, int] = {}
    ext_fmt: Dict[str, Dict[str, int]] = {}
    by_fmt: Dict[str, int] = {}
    by_mime: Dict[str, int] = {}
    skipped_ext: Dict[str, int] = {}
    for rel in cands:
        file_findings, facts = judge(rel, root)
        by_ext[facts["ext"]] = by_ext.get(facts["ext"], 0) + 1
        if facts["detected"]:
            by_fmt[facts["detected"]] = by_fmt.get(facts["detected"], 0) + 1
            by_mime[facts["mime"]] = by_mime.get(facts["mime"], 0) + 1
            ext_fmt.setdefault(facts["ext"], {})
            ext_fmt[facts["ext"]][facts["detected"]] = \
                ext_fmt[facts["ext"]].get(facts["detected"], 0) + 1
            census["judged"] = int(census["judged"]) + 1
        census["bytes_read"] = int(census["bytes_read"]) + min(
            facts["size"], HEAD_BYTES)
        laws = {f.law for f in file_findings}
        if "E1" in laws or "A3" in laws:
            census["mismatched"] = int(census["mismatched"]) + 1
        elif "E2" in laws:
            census["unreadable"] = int(census["unreadable"]) + 1
        elif "E3" in laws:
            census["truncated"] = int(census["truncated"]) + 1
        elif facts["detected"]:
            census["matched"] = int(census["matched"]) + 1
        for f in file_findings:
            if f.law == "A5":
                skipped_ext[f.ext] = skipped_ext.get(f.ext, 0) + 1
        findings.extend(f for f in file_findings if f.law != "A5")
    # A5 aggregates: one row per distinct skipped extension, not per file.
    for ext in sorted(skipped_ext):
        findings.append(Finding(
            "A5", f"*.{ext}",
            f"{skipped_ext[ext]} file(s) skipped: outside the media taxonomy",
            ext, ""))
    census["by_extension"] = dict(sorted(by_ext.items()))
    census["ext_formats"] = {k: dict(sorted(v.items()))
                             for k, v in sorted(ext_fmt.items())}
    census["by_detected_format"] = dict(sorted(by_fmt.items()))
    census["by_mime"] = dict(sorted(by_mime.items()))
    census["skipped_extensions"] = dict(sorted(skipped_ext.items()))
    findings.sort(key=lambda f: (f.law, f.path))
    return Report(census, findings)


def _law_summary(items: Sequence[Finding]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for f in items:
        out[f.law] = out.get(f.law, 0) + 1
    return dict(sorted(out.items()))


def as_json(rep: Report, root: Path, strict: bool) -> Dict[str, Any]:
    errs = rep.errors
    advs = rep.advisories
    return {
        "schema": SCHEMA,
        "root": str(root),
        "census": rep.census,
        "law_names": dict(LAWS),
        "error_laws": list(ERROR_LAWS),
        "errors_by_law": _law_summary(errs),
        "advisories_by_law": _law_summary(advs),
        "errors": [f.as_dict() for f in errs],
        "advisories": [f.as_dict() for f in advs],
        "counts": {"errors": len(errs), "advisories": len(advs)},
        "strict_advisories": strict,
        "exit_code": 1 if (errs or (strict and advs)) else 0,
    }


def _table(rows: List[List[str]], header: List[str]) -> List[str]:
    out = ["| " + " | ".join(header) + " |",
           "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return out


def render_md(census: Dict[str, Any], errors: List[Finding],
              advisories: List[Finding], limit: int, strict: bool,
              root: Path) -> str:
    lines: List[str] = ["# Media MIME / extension check", ""]
    lines.append(f"Schema `{SCHEMA}` · root `{root}`")
    lines.append("")
    lines.append(f"**Scanned** {census['files_scanned']} files · "
                 f"**detected** {census['judged']} · "
                 f"**matched** {census['matched']} · "
                 f"**mismatched** {census['mismatched']} · "
                 f"**unreadable** {census['unreadable']} · "
                 f"**truncated** {census['truncated']} · "
                 f"**skipped** "
                 f"{len(census.get('skipped_extensions', {}))} extensions")
    lines.append("")
    err_laws = _law_summary(errors)
    adv_laws = _law_summary(advisories)
    lines.append(
        f"Errors **{len(errors)}** "
        f"({', '.join(f'{k} {v}' for k, v in err_laws.items()) or 'none'})"
        f" · Advisories **{len(advisories)}** "
        f"({', '.join(f'{k} {v}' for k, v in adv_laws.items()) or 'none'})"
        + (" · advisories GATE the exit code (--strict-advisories)"
           if strict else ""))
    lines.append("")
    lines.append("## Extension census")
    lines.append("")
    ext_fmt = dict(census["ext_formats"])  # type: ignore[arg-type]
    ext_rows = []
    for k, v in sorted(dict(census["by_extension"]).items()):
        fmts = ext_fmt.get(k) or {}
        claim = ", ".join(f"{n}×{c}" for n, c in
                          sorted(fmts.items(), key=lambda kv: (-kv[1], kv[0])))
        ext_rows.append([k, str(v), claim or "—"])
    lines += _table(ext_rows, ["extension", "files",
                               "detected format(s) in the corpus"])
    lines.append("")
    if errors:
        lines.append("## Findings")
        lines.append("")
        rows = [[f.law, f"`{f.path}`", f"`{f.mime or '—'}`", f.detail]
                for f in errors[:limit]]
        lines += _table(rows, ["law", "file", "mime from bytes", "why"])
        if len(errors) > limit:
            lines.append("")
            lines.append(f"_{len(errors) - limit} more finding row(s) in the "
                         f"JSON payload; raise `--limit` to print them._")
        lines.append("")
    if advisories:
        lines.append("## Advisories")
        lines.append("")
        rows = [[f.law, f"`{f.path}`", f.detail] for f in advisories[:limit]]
        lines += _table(rows, ["law", "file", "note"])
        if len(advisories) > limit:
            lines.append("")
            lines.append(f"_{len(advisories) - limit} more advisory row(s) in "
                         f"the JSON payload._")
        lines.append("")
    lines.append("## Detected formats")
    lines.append("")
    mime_rows = [[k, str(v)] for k, v in sorted(
        dict(census["by_mime"]).items())]
    lines += _table(mime_rows, ["mime", "files"])
    lines.append("")
    lines.append("_Read-only: file headers only (first "
                 f"{HEAD_BYTES} bytes), nothing written inside the scanned "
                 "tree, no network, no clock._")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="media_mime_ext_check_cli.py",
        description="Check media file magic bytes against their extensions.")
    ap.add_argument("--root", default="site/media",
                    help="directory to scan (default site/media)")
    ap.add_argument("--ext", action="append", default=[],
                    help="extension filter, no dot (repeatable)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="substring path filter (repeatable)")
    ap.add_argument("--limit", type=int, default=40,
                    help="rows per table in the Markdown report")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories fail the gate like errors")
    ap.add_argument("--json", action="store_true", dest="json_stdout",
                    help="print the JSON payload instead of Markdown")
    ap.add_argument("--json-out", default=None, help="write JSON payload here")
    ap.add_argument("--md-out", default=None, help="write Markdown report here")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout")
    try:
        args = ap.parse_args(argv)
    except SystemExit:
        return 2
    if args.limit < 0:
        print("usage: --limit must be >= 0", file=sys.stderr)
        return 2
    root = Path(args.root)
    try:
        rep = build_report(root, [e.lower().lstrip(".") for e in args.ext],
                           args.exclude)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation as exc:
        print(f"SFW fail-closed: {exc}. No report written.", file=sys.stderr)
        return 3
    payload = as_json(rep, root, args.strict_advisories)
    md = render_md(rep.census, rep.errors, rep.advisories, args.limit,
                   args.strict_advisories, root)
    blob = json.dumps(payload, indent=1, sort_keys=True)
    if sfw_scan(md) or sfw_scan(blob):
        print("SFW fail-closed: banned token in report. No report written.",
              file=sys.stderr)
        return 3
    if args.md_out:
        try:
            Path(args.md_out).write_text(md, encoding="utf-8")
        except OSError as exc:
            print(f"IO fault: {exc}", file=sys.stderr)
            return 2
    if args.json_out:
        try:
            Path(args.json_out).write_text(blob + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"IO fault: {exc}", file=sys.stderr)
            return 2
    if not args.quiet:
        print(blob if args.json_stdout else md)
    return int(payload["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
