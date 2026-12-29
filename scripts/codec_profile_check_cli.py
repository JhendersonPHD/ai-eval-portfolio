#!/usr/bin/env python3
"""codec_profile_check_cli.py — ffprobe-shaped web-delivery codec gate (W516).

Schema: l3-portfolio/codec-profile-check/v1

Standalone, pure-stdlib, offline, clock-free, READ-ONLY. Input: one or more
**video probe specs** — the JSON an encoder pipeline emits from
``ffprobe -show_streams -show_format -of json``, optionally wrapped in a
delivery envelope carrying ``id`` / ``path`` / ``faststart`` / ``policy``.
Output: whether every clip is actually shippable to jonathonhendersonphd.com as
H.264 or AV1 web video — codec tag truthful, pixel format decodable,
profile/level provisioned for its own geometry, under the per-class bitrate cap,
faststart-ed — plus a Markdown table.

WHY THIS IS NOT THE NTH VIDEO TOOL (census 2026-12-29, siblings read first)
---------------------------------------------------------------------------
  * ``port_media_manifest_cli.py`` (W454/W456) opens the **MP4 bytes** and walks
    ``stsd>avc1>avcC`` to exp-Golomb the SPS. It never accepts a probe JSON, and
    ``grep -c av01`` across it returns **0**: AV1 has no ``avcC``, so every AV1
    explainer in the overhaul is outside its reach.
  * ``tools/keyframe_bitrate_budget.py`` (W193) validates bitrate bands and GOP
    caps, but only against **hand-declared** ``video_bitrate_bps`` /
    ``faststart`` booleans in its own manifest shape. It never parses an
    ``ffprobe`` document and never reads ``codec_tag_string``, ``profile``,
    ``level`` or ``pix_fmt``, so a stale copy-paste in the manifest passes.
  * ``scripts/audit_video_manifest_faststart.py`` (W318) finds ``moov`` position
    from box order. Needs the file, answers only faststart.
  * ``scripts/video_codec_mime_parity_cli.py`` (W505) owns the **markup** side:
    ``<source type>`` vs ``src`` and the RFC 6381 codecs parameter. It never
    opens a probe.
  * ``scripts/rebuild_intro_showcase_video.py`` runs ffprobe, but only to pin
    ``duration`` on its own output; ``check_video_explainer_parity.py`` consumes
    that duration, nothing else.
  => NOTHING validates a **probe artifact**. That is the load-bearing gap for
  this mission: the regenerations in PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md
  (the ~90 s intro re-cut plus a 30 s explainer per case study) are produced by
  ffmpeg/ComfyUI jobs that emit a probe per render, and a probe saying ``hev1``,
  ``yuv444p``, ``High 10`` or ``level=40`` at 1080p60 currently flows into the
  manifest unchecked by every standing gate.

The decisive mechanics (cited)
------------------------------
1. **Declared level is a claim; geometry is the fact.** H.264 Annex A bounds a
   level by ``MaxFS`` (macroblocks/frame) and ``MaxMBPS`` (macroblocks/second),
   and FFmpeg implements exactly that test in ``libavcodec/h264_levels.c``
   (https://ffmpeg.org/doxygen/7.0/h264__levels_8c_source.html —
   ``width_mbs * height_mbs > level->max_fs`` and
   ``framerate > level->max_mbps / (width_mbs * height_mbs)``). 1080p30 needs
   level 4.0; 1080p60 needs 4.2. A stream whose ``level_idc`` is below the level
   its own width/height/fps demands is **spec-illegal** — a conforming hardware
   decoder is entitled to refuse it, and because the bytes agree with
   themselves no byte-level gate can see it.
2. **A page cannot seek what it cannot front-load.** With default ffmpeg output
   ``moov`` sits after ``mdat``, so the player must receive essentially the whole
   file before the first frame; ``-movflags +faststart`` moves it to the head.
   (https://mpegflow.com/topics/containers/mp4-faststart)
3. **AV1 is not universal.** AV1 decode landed Chrome 70 / Firefox 67 / Edge 121,
   but Safari only from 17 and only on hardware-decoding Apple silicon
   (https://caniuse.com/av1). An AV1-only deliverable is a black rectangle on
   iOS 16 and older desktop Safari, so AV1 needs an H.264 sibling.
4. **``yuvj420p`` is full-range JPEG signalling**, deprecated in favour of
   ``yuv420p`` + ``color_range``; players disagree on clamping. Not a failure,
   not an OK.
5. **``level: -99`` / ``-1`` are FFmpeg's "unknown" sentinels**, not level 0.99.
   Treating them as a number would fabricate an E7 on every probe ffmpeg cannot
   read, so they resolve to absent (A8).

The Annex A **MaxBR** column is deliberately NOT encoded: published values
differ between the Baseline/Main and High-profile tables across sources, so E7
is geometry-only rather than a number this tool cannot verify. Bitrate ceilings
come from the standing W193 band table (720p 5.0 Mbps, 1080p 8.0 Mbps) so this
gate and the budget gate never disagree about where the ceiling sits.

Accepted input shapes (all three are real artifacts in this repo/CI):
    {"streams": [...], "format": {...}}             raw ffprobe -of json
    {"id": "x", "faststart": true, "probe": {...}}  delivery envelope
    {"videos": {"a.mp4": ["codec_name=h264", ...]}} kv-list spec (review-pack)

Laws (severity in brackets). ERRORs are rc 1; ADVISORYs are informational
unless ``--strict-advisories``:

  E1 probe_shape                 [ERROR]    a probe carries no video stream, or
      ``codec_type``/``streams`` is shaped so no law can bind.
  E2 required_field_absent       [ERROR]    width/height absent (nothing is
      evaluable) or no ``bit_rate`` anywhere (E9's cap cannot be checked) —
      fail-closed, the clip is NOT trusted.
  E3 non_web_video_codec         [ERROR]    codec_name browsers will not decode
      in an HTML5 element. HEVC/VP8 get A7, not E3: they decode *somewhere*.
  E4 codec_tag_mismatch          [ERROR]    ``codec_tag_string`` contradicts
      ``codec_name`` (h264 tagged ``hev1``, av1 tagged ``avc1``) or is not a
      recognised ISO BMFF video tag. The FourCC is what the demuxer hands the
      decoder, so the file is not what the probe says.
  E5 non_web_pix_fmt             [ERROR]    chroma/bit-depth outside the browser
      baseline: H.264/HEVC must be exactly ``yuv420p``; AV1/VP9 also accept
      10-bit. yuv444p/yuv422p/gbrp/rgb24 will not decode in Safari.
  E6 h264_profile_unsafe         [ERROR]    profile outside Baseline / Constrained
      Baseline / Main / High / Progressive High — High 10, High 4:2:2, Extended
      and 4:4:4 are not hardware-baseline on phones.
  E7 h264_level_under_provisioned [ERROR]   declared level below the Annex A
      minimum its own macroblock geometry demands (mechanic 1).
  E8 odd_dimensions              [ERROR]    odd width or height on a 4:2:0 codec:
      chroma cannot sub-sample, so the encode is corrupt by construction.
  E9 bitrate_over_cap            [ERROR]    summed video bitrate above the policy
      cap for its resolution class.
  E10 not_faststart              [ERROR]    faststart resolves false on an
      MP4-family container (mechanic 2).
  A1 deprecated_full_range       [ADVISORY] ``yuvj420p`` / ``yuvj444p`` etc.
  A2 bitrate_report_conflict     [ADVISORY] probe ``bit_rate`` and the envelope's
      declared value disagree past tolerance: manifest and render disagree.
  A3 audio_missing_or_non_web    [ADVISORY] no audio stream, or an audio codec
      outside aac/mp3/opus/vorbis/flac/ac3/eac3.
  A4 faststart_unverified        [ADVISORY] no faststart signal anywhere: E10
      could not be evaluated, which is recorded rather than assumed clean.
  A5 container_not_mp4           [ADVISORY] matroska/webm etc. — E10 does not
      apply (no ``moov``) and the spec's web-delivery form is MP4.
  A6 av1_no_h264_fallback        [ADVISORY] AV1 with no H.264 sibling in the same
      probe (mechanic 3).
  A7 hevc_or_vp8_codec           [ADVISORY] HEVC (Safari/Edge HW only) or VP8
      (superseded by VP9/AV1): not the spec's H.264/AV1 set.
  A8 level_or_profile_absent     [ADVISORY] ``level``/``profile`` absent or an
      FFmpeg unknown-sentinel: E6/E7 not evaluable from this probe.

Usage:
    python3 scripts/codec_profile_check_cli.py fixtures/codec-profile/*.json
    python3 scripts/codec_profile_check_cli.py --root fixtures/codec-profile --md out.md
    python3 scripts/codec_profile_check_cli.py notes/review-pack-2026-12-21/metrics.json
    python3 scripts/codec_profile_check_cli.py -p probe.json --policy policy.json --json-out r.json

Exit codes: ``0`` clean · ``1`` findings (advisories alone with
``--strict-advisories``) · ``2`` usage/input error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/codec-profile-check/v1"

LAW_TITLES = {
    "E1": "probe_shape",
    "E2": "required_field_absent",
    "E3": "non_web_video_codec",
    "E4": "codec_tag_mismatch",
    "E5": "non_web_pix_fmt",
    "E6": "h264_profile_unsafe",
    "E7": "h264_level_under_provisioned",
    "E8": "odd_dimensions",
    "E9": "bitrate_over_cap",
    "E10": "not_faststart",
    "A1": "deprecated_full_range",
    "A2": "bitrate_report_conflict",
    "A3": "audio_missing_or_non_web",
    "A4": "faststart_unverified",
    "A5": "container_not_mp4",
    "A6": "av1_no_h264_fallback",
    "A7": "hevc_or_vp8_codec",
    "A8": "level_or_profile_absent",
}
ERROR_LAWS = frozenset(k for k in LAW_TITLES if k.startswith("E"))
ADVISORY_LAWS = frozenset(k for k in LAW_TITLES if k.startswith("A"))
SUPPORTED_LAWS = tuple(sorted(LAW_TITLES, key=lambda k: (k[0], int(k[1:]))))

# --- codec knowledge ---------------------------------------------------------
CODEC_ALIASES = {"h264": "h264", "avc": "h264", "avc1": "h264",
                 "hevc": "hevc", "h265": "hevc", "hevc1": "hevc",
                 "vp8": "vp8", "libvpx": "vp8", "vp9": "vp9", "libvpx-vp9": "vp9",
                 "mp4a": "aac", "libfdk_aac": "aac", "aac_latm": "aac"}
WEB_VIDEO_CODECS = frozenset({"h264", "av1", "vp9", "vp8", "hevc"})   # decode somewhere
NEVER_WEB_VIDEO = frozenset({
    "mpeg1video", "mpeg2video", "mpeg4", "msmpeg4", "msmpeg4v1", "msmpeg4v2",
    "msmpeg4v3", "mp4v", "mjpeg", "prores", "dnxhd", "dnxhr", "ffv1", "ffvhuff",
    "rawvideo", "cinepak", "rv40", "rv30", "wmv1", "wmv2", "vc1", "indeo5",
    "indeo4", "hap", "hapalpha", "svq3", "flashsv", "flashsv2", "vqc", "theora"})
# FourCC the demuxer exposes -> codec_name it must belong to. ISO/IEC 14496-15
# (avc1/avc3, hev1/hvc1, mp4v) + AOM AV1 in ISOBMFF (av01) + WebM-in-MP4 (vp08/vp09).
TAG_TO_CODEC = {"avc1": "h264", "avc3": "h264", "davc": "h264",
                "hev1": "hevc", "hvc1": "hevc", "hev2": "hevc", "hvc2": "hevc",
                "dvh1": "hevc", "dvhe": "hevc", "av01": "av1", "dav1": "av1",
                "vp08": "vp8", "vp09": "vp9", "mp4v": "mpeg4", "mp4a": "aac"}
WEB_PIX_FMTS = {"h264": frozenset({"yuv420p"}),
                "hevc": frozenset({"yuv420p"}),
                "av1": frozenset({"yuv420p", "p010", "p012"}),
                "vp9": frozenset({"yuv420p", "yuv420p10le", "p010"}),
                "vp8": frozenset({"yuv420p"})}
FULL_RANGE = frozenset({"yuvj420p", "yuvj444p", "yuvj411p", "yuvj422p"})
H264_WEB_PROFILES = frozenset({"baseline", "constrained baseline", "main", "high",
                               "progressive high"})
PROFILE_IDC = {66: "Baseline", 77: "Main", 88: "Extended", 100: "High",
               110: "Progressive High", 122: "High 10", 244: "High 4:2:2",
               44: "CAVC High 4:4:4", 118: "High 4:4:4 Predictive",
               128: "High 4:4:4 Predictive", 134: "Multi-View High",
               135: "Stereo High"}
WEB_AUDIO_CODECS = frozenset({"aac", "mp3", "opus", "libopus", "vorbis", "libvorbis",
                              "flac", "ac3", "eac3"})
AUDIO_HINTS = frozenset({"aac", "mp3", "mp3adu", "opus", "libopus", "vorbis", "libvorbis",
                         "flac", "alac", "ac3", "eac3", "pcm_s16le", "pcm_f32le", "truehd", "dts"})
MP4_FORMAT_HINTS = ("mp4", "mov", "m4a", "3gp", "3g2", "mj2", "ismv", "f4v", "ipod")
UNKNOWN_LEVEL_SENTINELS = frozenset({-1, -99, 0})
BITRATE_TOLERANCE = 0.25
KV_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_.]*)\s*=\s*(.*?)\s*$")

# Annex A MaxFS / MaxMBPS as implemented by FFmpeg's h264_levels.c:
# level_idc -> (max_fs macroblocks/frame, max_mbps macroblocks/second).
LEVEL_LIMITS = {
    10: (99, 1620), 11: (396, 2535), 12: (396, 3000), 13: (396, 4000),
    20: (396, 4050), 21: (792, 8100), 22: (1620, 16200),
    30: (1620, 40500), 31: (3600, 108000), 32: (5120, 216000),
    40: (8192, 245760), 41: (8192, 245760), 42: (8704, 522240),
    50: (22080, 589824), 51: (36864, 983040), 52: (36864, 2073600),
    60: (139264, 4177920), 61: (139264, 8355840), 62: (139264, 16711680),
}
MB = 16                                        # H.264 macroblock edge
# Ceilings mirror tools/keyframe_bitrate_budget.py defaults (720p 5.0, 1080p 8.0).
DEFAULT_CAPS_KBPS = {"480p": 2500, "720p": 5000, "1080p": 8000, "4k": 14000,
                     "larger": 20000}
CAP_CLASS_CEILINGS = ((480, "480p"), (720, "720p"), (1080, "1080p"), (2160, "4k"))
BANNED_MARKERS = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "koopa:/mnt/backup")


class InputError(Exception):
    pass


class Finding:
    __slots__ = ("law", "severity", "entry", "detail")

    def __init__(self, law: str, entry: str, detail: str) -> None:
        self.law = law
        self.severity = "error" if law in ERROR_LAWS else "advisory"
        self.entry = entry
        self.detail = detail

    def sort_key(self) -> Tuple[int, str, str, str]:
        return (0 if self.severity == "error" else 1, self.law[0] == "A", int(self.law[1:]),
                self.entry, self.detail)

    def __str__(self) -> str:
        return "%-8s %-3s %-30s [%s] %s" % (self.severity.upper(), self.law,
                                           LAW_TITLES.get(self.law, "?"), self.entry, self.detail)


# --- numeric helpers (ffprobe stringifies nearly everything) ------------------
def num(val: object) -> Optional[float]:
    """Coerce a probe value to float; None when absent or unparseable."""
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        s = val.strip()
        if not s or s in ("N/A", "unknown"):
            return None
        try:
            return float(s)
        except ValueError:
            return None
    return None


def frac(val: object) -> Optional[float]:
    """Parse an ffprobe rate: '30000/1001', '29.97', '0/0'. None if unusable."""
    if isinstance(val, str):
        s = val.strip()
        if "/" in s:
            a, _, b = s.partition("/")
            an, bn = num(a), num(b)
            if an is None or bn is None or bn == 0:
                return None
            return an / bn
        return num(s)
    return num(val)


def norm_codec(raw: object) -> Optional[str]:
    """codec_name -> canonical lowercase id ('h264', 'av1', ...)."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = raw.strip().lower().replace(" ", "").replace(".", "")
    return CODEC_ALIASES.get(s, s)


def norm_tag(raw: object) -> Optional[str]:
    """codec_tag_string -> bare FourCC. ffprobe may append '(0x31637661)'."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    s = raw.strip().lower()
    s = re.split(r"[\s(]", s, 1)[0]
    return s.strip("[]") or None


def mbs(dim: int) -> int:
    """Macroblocks along one axis: ceil(dim/16), FFmpeg's (w+15)>>4."""
    return (dim + MB - 1) // MB


def required_level(width: int, height: int, fps: float) -> Tuple[int, int, int]:
    """Lowest Annex A level admitting (w,h,fps). idc 0 when the frame exceeds the table."""
    fs = mbs(width) * mbs(height)
    mbps = int(fs * fps)
    for idc in sorted(LEVEL_LIMITS):
        max_fs, max_mbps = LEVEL_LIMITS[idc]
        if fs <= max_fs and mbps <= max_mbps:
            return idc, fs, mbps
    return 0, fs, mbps


def res_class(height: int) -> str:
    for ceiling, name in CAP_CLASS_CEILINGS:
        if height <= ceiling:
            return name
    return "larger"


def as_int_idc(level: object) -> Optional[int]:
    """Probe level -> level_idc. Handles 4.2, '4.2', 42; None for unknown sentinels."""
    f = num(level)
    if f is None:
        return None
    idc = int(round(f * 10.0)) if f < 16 else int(round(f))
    if idc in UNKNOWN_LEVEL_SENTINELS or idc < 0:
        return None
    return idc


def profile_name(stream: Dict[str, object]) -> Tuple[Optional[str], bool]:
    """(lowercase profile name, recognised?). Numeric profile_idc is mapped."""
    raw = stream.get("profile")
    if isinstance(raw, str) and raw.strip():
        return re.sub(r"\s+", " ", raw.strip()).lower(), True
    idc = num(stream.get("profile_idc"))
    if idc is not None:
        i = int(idc)
        return (PROFILE_IDC[i].lower(), True) if i in PROFILE_IDC else (None, False)
    return None, False


# --- input normalisation -----------------------------------------------------
def from_kv_strings(seq: Sequence[object]) -> Dict[str, object]:
    """['codec_name=h264', 'width=1280'] -> {'codec_name': 'h264', 'width': '1280'}.

    The shape review-pack metrics.json stores probes in. Repeated keys (a video
    and an audio stream flattened together) keep the first, which is the video.
    """
    out: Dict[str, object] = {}
    for item in seq:
        if not isinstance(item, str):
            continue
        m = KV_RE.match(item)
        if m and m.group(1) not in out:
            out[m.group(1)] = m.group(2)
    return out


def looks_like_probe(obj: object) -> bool:
    return isinstance(obj, dict) and ("streams" in obj or "format" in obj
                                      or obj.get("codec_type") or obj.get("codec_name"))


def entries_from_root(root: object, src: str) -> List[Tuple[str, Dict[str, object], Dict[str, object]]]:
    """Flatten a probe file to (label, probe_doc, envelope) triples.

    The envelope keeps wrapper fields (faststart, declared bitrate, policy) that
    must NOT be dropped, because E10/A2 read them.
    """
    if isinstance(root, list):
        out = []
        for i, item in enumerate(root):
            out.extend(entries_from_root(item, "%s[%d]" % (src, i)))
        return out
    if not isinstance(root, dict):
        raise InputError("%s: root is %s, expected JSON object or list" % (src, type(root).__name__))
    label_hint = root.get("id") or root.get("slug") or root.get("path") or src
    if "streams" in root or "format" in root:
        return [(label_hint, root, {})]
    for key in ("probe", "ffprobe", "video_probe", "probe_json"):
        if key in root:
            payload = root[key]
            if isinstance(payload, list) and all(isinstance(x, str) for x in payload):
                payload = from_kv_strings(payload)
            if not looks_like_probe(payload):
                raise InputError("%s: '%s' member is not an ffprobe document" % (label_hint, key))
            env = {k: v for k, v in root.items() if k != key}
            if isinstance(payload, dict) and payload.get("codec_name") and "streams" not in payload:
                payload = {"streams": [payload]}
            return [(label_hint, payload if isinstance(payload, dict) else {}, env)]
    if isinstance(root.get("videos"), (list, dict)):
        vids = root["videos"]
        items = list(vids.items()) if isinstance(vids, dict) else [(None, v) for v in vids]
        out = []
        for k, v in items:
            label = k or src
            if isinstance(v, dict) and looks_like_probe(v):
                out.append((v.get("id") or label, v, {}))
            elif isinstance(v, dict) and any(k in v for k in ("probe", "ffprobe", "video_probe", "probe_json")):
                out.extend(entries_from_root(dict(v, id=v.get("id") or label), src))
            elif isinstance(v, (list, tuple)):
                stream = from_kv_strings(v)
                if not stream:
                    raise InputError("%s: videos['%s'] has no key=value probe fields" % (src, k))
                out.append((label, {"streams": [dict(stream)]}, {}))
            else:
                raise InputError("%s: videos['%s'] is %s, expected probe or kv list"
                                 % (src, k, type(v).__name__))
        return out
    if root.get("codec_name") or root.get("codec_type"):
        return [(label_hint, {"streams": [root]}, {})]
    raise InputError("%s: no 'streams', 'probe'/'ffprobe' or 'videos' member — not a probe spec" % src)


def pick_streams(payload: object) -> Tuple[List[Dict[str, object]], Dict[str, object]]:
    """(stream dicts, format dict)."""
    if not isinstance(payload, dict):
        raise InputError("probe payload is %s" % type(payload).__name__)
    raw = payload.get("streams")
    fmt = payload.get("format") if isinstance(payload.get("format"), dict) else {}
    streams: List[Dict[str, object]] = []
    if raw is not None:
        if not isinstance(raw, list):
            raise InputError("'streams' is %s, expected list" % type(raw).__name__)
        for s in raw:
            if not isinstance(s, dict):
                raise InputError("streams contains a %s, expected object" % type(s).__name__)
            streams.append(s)
    if not streams and (payload.get("codec_name") or payload.get("codec_type")):
        streams = [payload]
    return streams, dict(fmt)


def resolve_faststart(holders: Sequence[Tuple[str, Dict[str, object]]]
                      ) -> Tuple[Optional[bool], str]:
    """(flag, provenance) across envelope/payload/format; None means silent."""
    for name, d in holders:
        for key in ("faststart", "fast_start", "moov_before_mdat", "has_moov_at_head"):
            if isinstance(d.get(key), bool):
                return d[key], "%s.%s" % (name, key)
        tags = d.get("tags")
        if isinstance(tags, dict):
            low = {str(k).lower(): v for k, v in tags.items()}
            for key, val in low.items():
                if "faststart" in key or "fast_start" in key:
                    if isinstance(val, bool):
                        return val, "%s.tags.%s" % (name, key)
                    if isinstance(val, str):
                        return val.strip().lower() not in ("false", "0", "no", "off"), \
                            "%s.tags.%s" % (name, key)
                if key == "movflags" and isinstance(val, str):
                    return "faststart" in val.lower(), "%s.tags.movflags" % name
        moov, mdat = num(d.get("moov_offset")), num(d.get("mdat_offset"))
        if moov is not None and mdat is not None:
            return moov < mdat, "%s.moov_offset" % name
    return None, "absent"


def container_is_mp4(fmt: Dict[str, object], env: Dict[str, object],
                     payload: Dict[str, object]) -> Tuple[bool, bool]:
    """(is_mp4_family, format_name_was_given)."""
    name = None
    for d in (fmt, env, payload):
        if isinstance(d.get("format_name"), str) and d["format_name"].strip():
            name = d["format_name"]
            break
    if name is None:
        return True, False
    tokens = {t.strip().lower() for t in re.split(r"[,;/]", name) if t.strip()}
    return any(t in MP4_FORMAT_HINTS for t in tokens), True


def probe_bitrates(streams: Sequence[Dict[str, object]], fmt: Dict[str, object]
                   ) -> Tuple[Optional[int], float, bool]:
    """(video_bps, duration_s, any_stream_had_bit_rate). Video sums video streams only."""
    v = 0
    have_any = False
    dur = num(fmt.get("duration")) or 0.0
    for s in streams:
        ctype = s.get("codec_type")
        rate = num(s.get("bit_rate"))
        if rate:
            have_any = True
        if isinstance(ctype, str) and ctype.lower() == "audio":
            continue
        if rate:
            v += int(rate)
        if not dur:
            dur = num(s.get("duration")) or 0.0
    if not v:
        # Some pipelines only report a container bitrate. Subtract known audio to
        # get a video-side estimate instead of declaring the clip unmeasurable.
        fmt_bps = num(fmt.get("bit_rate"))
        if fmt_bps:
            aud = sum(int(num(s.get("bit_rate")) or 0) for s in streams
                      if isinstance(s.get("codec_type"), str)
                      and s["codec_type"].strip().lower() == "audio")
            est = int(fmt_bps) - aud
            if est > 0:
                v, have_any = est, True
    return (v if v else None), dur, have_any


def declared_bps(d: Dict[str, object]) -> Optional[int]:
    for key in ("declared_video_bitrate_bps", "expected_video_bitrate_bps",
                "video_bitrate_bps", "bitrate_bps"):
        n = num(d.get(key))
        if n:
            return int(n)
    exp = d.get("expected")
    if isinstance(exp, dict):
        for key in ("video_bitrate_bps", "bitrate_bps", "bit_rate"):
            n = num(exp.get(key))
            if n:
                return int(n)
    return None


# --- the gate ----------------------------------------------------------------
class Gate:
    """Policy holder + law evaluator. Per-clip policy merges over the parent."""

    def __init__(self, policy: Optional[Dict[str, object]] = None,
                 base: Optional["Gate"] = None) -> None:
        policy = policy if isinstance(policy, dict) else {}
        self.caps: Dict[str, int] = dict(base.caps) if base else dict(DEFAULT_CAPS_KBPS)
        caps = policy.get("codec_caps_kbps")
        if isinstance(caps, dict):
            for k, v in caps.items():
                n = num(v)
                if n and k in self.caps:
                    self.caps[k] = int(n)
        self.tolerance = num(policy.get("bitrate_tolerance")) or \
            (base.tolerance if base else BITRATE_TOLERANCE)
        sc = policy.get("strict_chroma")
        self.require_pix_fmt = bool(sc) if isinstance(sc, bool) else \
            (base.require_pix_fmt if base else True)

    def check(self, label: str, payload: Dict[str, object],
              env: Optional[Dict[str, object]] = None) -> Tuple[Dict[str, object], List[Finding]]:
        """One clip -> (facts, findings)."""
        env = env or {}
        gate = Gate(env.get("policy") if isinstance(env.get("policy"), dict) else None, base=self)
        findings: List[Finding] = []
        streams, fmt = pick_streams(payload)
        if not streams:
            return ({"id": label, "video_codecs": [], "streams": 0, "faststart": None,
                     "container_mp4": True},
                    [Finding("E1", label, "no stream array to evaluate (accepts 'streams', a flat "
                                   "codec object, or a codec=key=value list)")])
        video: List[Dict[str, object]] = []
        audio: List[Dict[str, object]] = []
        for s in streams:
            ct = (s.get("codec_type") or "").strip().lower()
            cn = norm_codec(s.get("codec_name"))
            if ct == "audio" or cn in AUDIO_HINTS:
                audio.append(s)
            elif ct in ("video", "") and (cn or ct == "video"):
                video.append(s)          # subtitle/data/attachment ignored
            elif not cn and ct not in ("subtitle", "data", "attachment"):
                video.append(s)          # codec_type video-shaped, name missing -> E1
        facts: Dict[str, object] = {
            "id": label,
            "video_codecs": [norm_codec(s.get("codec_name")) or s.get("codec_name") for s in video],
            "audio_codecs": [norm_codec(s.get("codec_name")) or s.get("codec_name") for s in audio],
            "streams": len(streams),
        }
        if not video:
            findings.append(Finding("E1", label, "no video stream (codec_type: %s)"
                                    % ",".join(sorted({str(s.get("codec_type")) for s in streams}))))
            facts.update({"faststart": None, "container_mp4": True, "video_bitrate_bps": None})
            return facts, findings

        is_mp4, fmt_named = container_is_mp4(fmt, env, payload)
        faststart, fs_src = resolve_faststart([("envelope", env), ("probe", payload),
                                               ("format", fmt)])
        facts.update({"container_mp4": is_mp4, "faststart": faststart,
                      "faststart_source": fs_src})
        if fmt_named and not is_mp4:
            findings.append(Finding("A5", label, "format_name=%s is not MP4-family; the spec ships MP4"
                                    % (fmt.get("format_name") or env.get("format_name"))))
        if is_mp4:
            if faststart is False:
                findings.append(Finding("E10", label,
                                        "faststart false (%s): moov sits after mdat, so the player must "
                                        "receive essentially the whole file before the first frame" % fs_src))
            elif faststart is None:
                findings.append(Finding("A4", label, "no faststart/movflags/moov_offset signal in this "
                                        "probe: E10 not evaluable, recorded rather than assumed clean"))
        vbps, dur, have_rate = probe_bitrates(streams, fmt)
        facts["video_bitrate_bps"] = vbps
        facts["duration_s"] = round(dur, 3) if dur else None
        declared = declared_bps(env) or declared_bps(payload)
        if declared:
            facts["declared_video_bitrate_bps"] = declared
        if vbps and declared:
            drift = abs(vbps - declared) / float(max(1, declared))
            if drift > gate.tolerance:
                findings.append(Finding("A2", label,
                                        "probe video bit_rate %.2f Mbps vs envelope-declared %.2f Mbps "
                                        "(%.0f%% apart, tolerance %.0f%%): manifest and render disagree"
                                        % (vbps / 1e6, declared / 1e6, drift * 100, gate.tolerance * 100)))
        if not audio:
            findings.append(Finding("A3", label, "no audio stream: an explainer clip ships silent"))
        else:
            bad = sorted({str(norm_codec(s.get("codec_name")) or s.get("codec_name")) for s in audio
                          if s.get("codec_name")
                          and norm_codec(s.get("codec_name")) not in WEB_AUDIO_CODECS})
            if bad:
                findings.append(Finding("A3", label, "audio codec %s outside the web set"
                                        % "/".join(bad)))
        names = {str(x) for x in facts["video_codecs"] if x}      # type: ignore[index]
        if "av1" in names and "h264" not in names:
            findings.append(Finding("A6", label,
                                    "AV1 with no H.264 sibling: Safari decodes AV1 only from 17 and only "
                                    "on hardware-decoding Apple silicon"))
        heights: List[int] = []
        for st in video:
            finds, h = gate.check_stream(label, st, vbps, have_rate)
            findings.extend(finds)
            if h:
                heights.append(h)
        facts["height"] = max(heights) if heights else None
        facts["class"] = res_class(max(heights)) if heights else None
        return facts, findings

    def check_stream(self, label: str, st: Dict[str, object], vbps: Optional[int],
                     have_rate: bool) -> Tuple[List[Finding], int]:
        out: List[Finding] = []
        codec = norm_codec(st.get("codec_name"))
        slabel = "%s:%s" % (label, st.get("index") if st.get("index") is not None else "v")
        if not codec:
            return [Finding("E1", slabel, "video stream has no codec_name")], 0
        w, h = num(st.get("width")), num(st.get("height"))
        if w is None or h is None or w <= 0 or h <= 0:
            return [Finding("E2", slabel, "width/height absent or non-positive (%r x %r): no law "
                            "about level, class or chroma can bind" % (st.get("width"), st.get("height")))], 0
        w, h = int(w), int(h)
        if codec in NEVER_WEB_VIDEO:
            out.append(Finding("E3", slabel, "codec_name=%s will not decode in an HTML5 <video> "
                               "(web set: h264/av1/vp9)" % codec))
        if codec in ("hevc", "vp8"):
            out.append(Finding("A7", slabel, "codec_name=%s is outside the spec's H.264/AV1 set: %s"
                               % (codec, "HEVC decodes only on Safari/Edge with HW, VP8 is superseded")))
        tag = norm_tag(st.get("codec_tag_string"))
        if tag:
            want = TAG_TO_CODEC.get(tag)
            if want is None:
                if tag != "[0][0][0][0]" and "[" not in tag:
                    out.append(Finding("E4", slabel, "codec_tag_string=%s is not a recognised ISO BMFF "
                                       "video FourCC" % st.get("codec_tag_string")))
            elif want != codec:
                out.append(Finding("E4", slabel, "codec_tag_string=%s belongs to %s but codec_name=%s: "
                                   "the demuxer hands the decoder the FourCC, so the file is not what "
                                   "the probe claims" % (tag, want, codec)))
        pix = st.get("pix_fmt")
        if isinstance(pix, str) and pix.strip():
            pix_n = pix.strip().lower()
            if pix_n in FULL_RANGE:
                out.append(Finding("A1", slabel, "pix_fmt=%s is deprecated full-range signalling; "
                                   "encode yuv420p with color_range=pc" % pix))
            else:
                allowed = WEB_PIX_FMTS.get(codec)
                if allowed is not None and pix_n not in allowed:
                    out.append(Finding("E5", slabel, "pix_fmt=%s outside the %s browser decode baseline "
                                       "(%s) — Safari shows a black player with no error"
                                       % (pix, codec, "/".join(sorted(allowed)))))
        elif codec in WEB_PIX_FMTS and self.require_pix_fmt:
            out.append(Finding("E2", slabel, "pix_fmt absent on a %s stream: chroma format unverifiable" % codec))
        if codec in ("h264", "hevc", "av1", "vp9") and (w % 2 or h % 2):
            out.append(Finding("E8", slabel, "%dx%d odd dimensions: a 4:2:0 codec sub-samples chroma by 2, "
                               "so the encode is corrupt by construction" % (w, h)))
        if not have_rate:
            out.append(Finding("E2", slabel, "no bit_rate in the probe (stream or format): the bitrate "
                               "cap cannot be checked, so the clip is not trusted"))
        elif vbps:
            cap_class = res_class(h)
            cap = self.caps.get(cap_class)
            if cap and vbps / 1000.0 > cap:
                out.append(Finding("E9", slabel, "video bitrate %.2f Mbps over the %s cap of %.1f Mbps"
                                   % (vbps / 1e6, cap_class, cap / 1000.0)))
        if codec == "h264":
            prof, recognised = profile_name(st)
            idc = as_int_idc(st.get("level"))
            if not recognised:
                out.append(Finding("A8", slabel, "profile absent or unrecognised (%r): E6 not evaluable"
                                   % st.get("profile")))
            elif prof not in H264_WEB_PROFILES:
                out.append(Finding("E6", slabel, "profile=%s is not web-safe; allowed Baseline / "
                                   "Constrained Baseline / Main / High / Progressive High"
                                   % st.get("profile")))
            if idc is None:
                out.append(Finding("A8", slabel, "level absent or an FFmpeg unknown-sentinel (%r): "
                                   "E7 not evaluable" % st.get("level")))
            elif idc not in LEVEL_LIMITS:
                out.append(Finding("E7", slabel, "level=%s is not an Annex A level (idc %d)"
                                   % (st.get("level"), idc)))
            else:
                fps = frac(st.get("avg_frame_rate")) or frac(st.get("r_frame_rate")) \
                    or frac(st.get("framerate"))
                if not fps:
                    out.append(Finding("A8", slabel, "no usable avg_frame_rate/r_frame_rate: level "
                                       "geometry (MaxMBPS) unverifiable"))
                else:
                    need, fs, mbps = required_level(w, h, fps)
                    if need == 0:
                        out.append(Finding("E7", slabel, "%dx%d@%.6g needs fs=%d / mbps=%d, beyond "
                                           "Annex A's highest level" % (w, h, fps, fs, mbps)))
                    elif idc < need:
                        out.append(Finding("E7", slabel, "declared level %.1f is below level %.1f, the "
                                           "minimum for %dx%d@%.6g (fs=%d of %d, mbps=%d of %d): "
                                           "spec-illegal, a conforming decoder may refuse it"
                                           % (idc / 10.0, need / 10.0, w, h, fps, fs,
                                              LEVEL_LIMITS[need][0], mbps, LEVEL_LIMITS[need][1])))
        elif codec in ("av1", "hevc") and as_int_idc(st.get("level")) is None:
            out.append(Finding("A8", slabel, "level absent on %s: level conformance unverified" % codec))
        return out, h



CONFIG_NAMES = frozenset({"policy.json", "codec_caps.json", "settings.json"})
# --- collection --------------------------------------------------------------
def collect_files(root: Path, limit: int) -> List[Path]:
    if not root.is_dir():
        raise InputError("%s: not a directory" % root)
    files = sorted(p for p in root.rglob("*.json") if p.is_file() and p.name not in CONFIG_NAMES)
    if len(files) > limit:
        raise InputError("%s: %d json files exceeds --max-files=%d" % (root, len(files), limit))
    return files


def load(path: Path) -> object:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise InputError("%s: no such file" % path)
    except IsADirectoryError:
        raise InputError("%s: is a directory; use --root" % path)
    except UnicodeDecodeError:
        raise InputError("%s: probe must be UTF-8 JSON" % path)
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise InputError("%s: not valid JSON (line %d column %d)" % (path, exc.lineno, exc.colno))


def run(sources: List[Path], policy: Dict[str, object], max_files: int,
        verbose: bool = True) -> Dict[str, object]:
    for s in sources:
        hit = [b for b in BANNED_MARKERS if b in str(s)]
        if hit:
            raise InputError("%s: banned path %s (read-only historical record)" % (s, hit[0]))
    files: List[Path] = []
    for s in sources:
        if str(s) == "-":
            files.append(Path("-"))
        elif s.is_dir():
            files.extend(collect_files(s, max_files))
        elif s.exists():
            files.append(s)
        else:
            raise InputError("%s: no such file or directory" % s)
    files = list(dict.fromkeys(str(f) and f for f in files)) or []
    if not files:
        raise InputError("no probe JSON in the given sources")
    if len(files) > max_files:
        raise InputError("%d probe files exceeds --max-files=%d" % (len(files), max_files))
    gate = Gate(policy)
    rows: List[Dict[str, object]] = []
    all_findings: List[Finding] = []
    pending: List[Tuple[str, Dict[str, object], List[Finding], Dict[str, object]]] = []
    for f in files:
        payload = json.loads(sys.stdin.read()) if str(f) == "-" else load(f)
        for label, doc, env in entries_from_root(payload, str(f)):
            facts, finds = gate.check(str(label), doc, env)
            facts["source"] = str(f)
            pending.append((str(label), facts, finds, env))
    h264_stems = set()
    for label, facts, _finds, env in pending:
        if "h264" in [str(x) for x in (facts.get("video_codecs") or [])]:
            h264_stems.add(pair_stem(label))
        if any(env.get(k) for k in ("fallback_h264", "h264_fallback", "paired_h264")):
            h264_stems.add(pair_stem(label))
    for label, facts, finds, _env in pending:
        if pair_stem(label) in h264_stems:
            finds = [x for x in finds if x.law != "A6"]
        rows.append(facts)
        all_findings.extend(finds)
    counts = {k: sum(1 for x in all_findings if x.law == k) for k in SUPPORTED_LAWS}
    ordered = sorted(all_findings, key=lambda y: (y.severity != "error", y.law[0] == "A",
                                                  int(y.law[1:]), y.entry, y.detail))
    if verbose:
        for x in ordered:
            print(x)
    return {
        "schema": SCHEMA,
        "files_read": len(files),
        "clips": len(rows),
        "error_count": sum(1 for x in all_findings if x.severity == "error"),
        "advisory_count": sum(1 for x in all_findings if x.severity == "advisory"),
        "law_counts": {k: v for k, v in counts.items() if v},
        "policy": {"codec_caps_kbps": gate.caps, "bitrate_tolerance": gate.tolerance,
                   "strict_chroma": gate.require_pix_fmt},
        "clips_detail": rows,
        "findings": [{"law": x.law, "name": LAW_TITLES.get(x.law, "?"), "severity": x.severity,
                      "entry": x.entry, "detail": x.detail} for x in ordered],
    }


CODEC_TOKENS = frozenset({"av1", "av01", "h264", "264", "h265", "hevc", "avc", "avc1",
                          "vp8", "vp9", "x264", "svt-av1", "svt"})


def pair_stem(label: str) -> str:
    """Clip label minus codec tokens, so '-av1' pairs with the h264 original."""
    toks = [t for t in re.split(r"[-_.]+", str(label).lower()) if t]
    return "-".join(t for t in toks if t not in CODEC_TOKENS) or str(label).lower()


def render(rep: Dict[str, object]) -> str:
    c = rep["law_counts"]
    caps = rep["policy"]["codec_caps_kbps"]
    lines = ["# Codec profile check — `%s`" % SCHEMA, "",
             "%d probe file(s) · %d clip(s) · **%d error(s)** · %d advisory(ies)"
             % (rep["files_read"], rep["clips"], rep["error_count"], rep["advisory_count"]), "",
             "Bitrate caps (video): " + " · ".join("%s ≤ %.1f Mbps" % (k, v / 1000.0)
                                                  for k, v in sorted(caps.items())), "",
             "| clip | container | codec | pix_fmt basis | faststart | video Mbps | class | findings |",
             "|---|---|---|---|---|---|---|---|"]
    for row in rep["clips_detail"]:
        rid = str(row["id"])
        laws = [f for f in rep["findings"]
                if f["entry"] == rid or f["entry"].startswith(rid + ":")]
        vb = row.get("video_bitrate_bps")
        lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
            rid.rsplit("/", 1)[-1],
            "mp4" if row.get("container_mp4") else "other",
            "/".join(str(x) for x in row.get("video_codecs") or []) or "—",
            {True: "yes", False: "**no**", None: "unknown"}[row.get("faststart")],
            "%.2f" % (vb / 1e6) if vb else "—",
            row.get("class") or "—",
            ", ".join("`%s`" % f["law"] for f in laws) or "clean"))
    if rep["findings"]:
        lines += ["", "## Findings", ""]
        for f in rep["findings"]:
            lines.append("- **%s %s** `%s` — %s" % (f["law"], f["name"], f["entry"], f["detail"]))
    lines += ["", "## Laws", ""]
    for k in SUPPORTED_LAWS:
        lines.append("- `%s` **%s** (%s)%s" % (k, LAW_TITLES[k],
                                              "error" if k in ERROR_LAWS else "advisory",
                                              " — **%d**" % c[k] if c.get(k) else ""))
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="codec_profile_check_cli.py",
                                 description="ffprobe-shaped H.264/AV1 web-delivery codec gate (W516)")
    ap.add_argument("sources", nargs="*", type=Path, help="probe JSON files or dirs ('-' = stdin)")
    ap.add_argument("-p", "--probe", action="append", type=Path, default=[], help="probe JSON file")
    ap.add_argument("-r", "--root", action="append", type=Path, default=[], help="directory of probe JSON")
    ap.add_argument("--policy", type=Path, help="JSON: codec_caps_kbps, bitrate_tolerance, strict_chroma")
    ap.add_argument("--md", type=Path, help="write the Markdown table here")
    ap.add_argument("--json-out", type=Path, help="write the machine payload here")
    ap.add_argument("--max-files", type=int, default=4096, help="cap on probe files walked (default 4096)")
    ap.add_argument("--strict-advisories", action="store_true", help="advisories alone return rc 1")
    ap.add_argument("-q", "--quiet", action="store_true", help="suppress per-finding stdout")
    args = ap.parse_args(argv)
    try:
        sources = list(args.sources) + list(args.probe) + list(args.root)
        if not sources:
            raise InputError("no input: pass probe files, --probe or --root")
        if args.max_files < 1:
            raise InputError("--max-files must be >= 1")
        policy: Dict[str, object] = {}
        if args.policy:
            pol = load(args.policy)
            if not isinstance(pol, dict):
                raise InputError("--policy must be a JSON object")
            policy = pol
        rep = run(sources, policy, args.max_files, verbose=not args.quiet)
    except InputError as exc:
        print("INPUT ERROR: %s" % exc, file=sys.stderr)
        return 2
    if args.md:
        if args.md.parent and not args.md.parent.exists():
            args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(render(rep), encoding="utf-8")
    if args.json_out:
        if args.json_out.parent and not args.json_out.parent.exists():
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if not args.quiet:
        print("\n%d file(s) · %d clip(s) · %d error(s) · %d advisory(ies)"
              % (rep["files_read"], rep["clips"], rep["error_count"], rep["advisory_count"]))
    if rep["error_count"]:
        return 1
    return 1 if (args.strict_advisories and rep["advisory_count"]) else 0


if __name__ == "__main__":
    sys.exit(main())
