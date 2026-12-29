#!/usr/bin/env python3
"""video_codec_mime_parity_cli.py — HTML video codec-fallback & MIME parity gate.

Schema: l3-portfolio/video-codec-mime-parity/v1

Wave 505. Read-only, stdlib-only, offline (no network, no clock), byte-
deterministic. Input: a ``--root`` of local HTML (plus optional positional
files). Output: whether every ``<video>``/``<audio>`` element actually ships a
WORKING codec-fallback chain, and whether each ``<source>`` tells the truth
about what it points at.

WHY THIS IS NOT THE NTH VIDEO TOOL (census 2026-12-29, siblings read first)
---------------------------------------------------------------------------
  * ``media_mime_ext_check_cli.py`` (W120, this repo) reads MAGIC BYTES of the
    media corpus and compares them to the FILENAME. It never opens an HTML
    page, so a page can lie about a file that is itself honest.
  * ``port_media_manifest_cli.py`` (W456) parses the codec fourcc list inside
    MP4 boxes — file side, manifest-driven, never markup.
  * ``audit_video_manifest_faststart.py`` (W125) reads the MP4 box ORDER for
    ``moov`` position; assumes the file is an MP4.
  * ``port_video_tag_gate_cli.py`` (W457) owns the ATTRUTE contract: poster,
    width/height integers, caption track, playsinline, disk existence.
  * ``portfolio_video_track_cli.py`` / ``portfolio_video_poster_cli.py``
    (W269/W273, lane tree) autoplay/muted/preload attribute laws.
  * ``check_video_explainer_parity.py`` / ``check_video_meta_parity.py`` /
    ``check_video_sitemap.py`` / ``check_video_deepdive_coverage.py``
    coverage & JSON-LD parity: which videos EXIST, not how they are declared.
  => NOTHING compares a ``<source>``'s declared ``type`` against the
  ``src`` it names, parses the RFC 6381 ``codecs`` parameter, or asks whether
  the fallback ORDER lets a browser reach the cheap stream. The overhaul is
  about to ship ~47 explainer clips into these tags, so that gap is now
  load-bearing.

The decisive mechanic (MDN, <source> / codecs parameter; WHATWG html#
the-video-element): a browser walks the ``<source>`` children in DOM order and
commits to the FIRST one whose ``type`` it believes it can play. It judges from
the MIME string ALONE — it does not open the file. Therefore:

  * a wrong ``type`` makes a playable file unreachable (source skipped);
  * a missing ``codecs`` param on a multi-codec container answers
    ``canPlayType`` as "maybe", so the browser pre-selects the source blind,
    pays the full download, and only learns the bitstream is absent once the
    bytes arrive;
  * a ``src`` attribute on the ``<video>`` itself makes every ``<source>``
    child dead markup, fallback chain included;
  * sources ordered legacy-first make capable browsers download the biggest
    file they were never going to need.

Laws (severity in brackets). ERRORs are rc 1; ADVISORYs are informational
unless ``--strict-advisories``:

  E1 source_missing_type       [ERROR]    ``<source>`` under ``<video>``/
      ``<audio>`` with no ``type``: the UA cannot preflight, so it downloads
      the bytes to decide — and if a later source is the playable one, the
      dead bytes are paid first.
  E2 type_src_mismatch         [ERROR]    declared container disagrees with
      what ``src`` names: ``video/mp4`` on ``.webm``, ``video/webm`` on
      ``.mp4``, ``video/mp4`` on ``.mov``/``.mkv``, or a different MIME than
      the ``data:`` prefix. The browser trusts ``type`` and SKIPS the source:
      this source is never selected, so the file is never played as intended
      (the player falls through to later sources or shows nothing).
  E3 src_shadows_sources       [ERROR]    ``<video src=...>`` together with
      ``<source>`` children: per WHATWG the ``src`` attribute wins and the
      children are never consulted — the whole fallback chain is decoration.
  E4 type_param_malformed      [ERROR]    ``type`` is not a well-formed media
      range: no ``/``, empty sub/super-type, an unknown parameter name (only
      ``codecs`` is defined for media types), an empty ``codecs=`` value, a
      codec id with illegal characters, or an UNQUOTED comma list
      (``;codecs=vp9,opus``) — the comma then terminates the id, so the UA
      reads one codec and the author meant two. Multiple ids must be
      ``;codecs="vp9,opus"``.
  E5 mime_unknown_subtype      [ERROR]    well-formed but not a video/audio
      container any UA maps: ``video/mpeg-4``, ``video/MP4`` case is fine,
      ``video/x-m4v2`` is not. A type the UA does not recognise is skipped
      outright (MDN: unsupported type = try the next source).
  E6 container_never_playable  [ERROR]    a real container no mainstream
      browser decodes from ``<video>``: Matroska (``.mkv``), AVI, FLV, WMV,
      MPEG-PS (``.mpg``/``.mpeg``), Real. Ships a guaranteed-broken player.
  A1 codecs_param_missing      [ADVISORY] ``video/mp4`` / ``video/webm`` /
      ``video/ogg`` with no ``codecs`` param. Those containers carry many
      codecs; ``canPlayType`` answers "maybe", the browser commits, and if the
      bitstream is HEVC or AV1 the video stalls with no fallback source left.
  A2 codec_container_mismatch  [ADVISORY] a codec declared in a container the
      relevant registration does not allow: AVC/HEVC under ``video/webm``
      (WebM Container Guidelines: VP8/VP9/AV1 + Vorbis/Opus only), Theora
      under ``video/webm``, AAC/AC-3/ALAC under ``video/ogg``. VP8/VP9/AV1/
      Opus under ``video/mp4`` are NOT flagged — vp08/vp09 are registered
      ISO-BMFF sample entries (VP Codec ISO Media File Format Binding v1.0)
      and AV1-in-MP4 is the DASH/MSE standard pairing.
  A3 no_cross_container_fallback [ADVISORY] a ``<video>`` whose sources are all
      the SAME container family: no fallback chain exists, so a browser
      without that container's decoder shows nothing. The modern pairing is
      WebM/AV1-or-VP9 first with H.264 MP4 last.
  A4 duplicate_container_codec [ADVISORY] two sources in one ``<video>`` with
      identical container AND identical codec set: the UA commits to the
      first, so the second is unreachable dead markup (and dead bytes).
  A5 fallback_order_legacy_first [ADVISORY] within one ``<video>``, a source
      whose declared codecs are known-cheaper/more-modern (AV1 < VP9 < VP8 <
      HEVC < AVC) sits AFTER one that is known-heavier: capable browsers
      download the large legacy file they were never going to need. Only
      fires between two DECLARED codec sets, never against an unknown, so it
      cannot guess.

Usage:
  python3 scripts/video_codec_mime_parity_cli.py --root site \
      [--json-out r.json] [--md-out r.md] [--strict-advisories]
Exit codes: 0 clean · 1 ERROR (or ADVISORY under --strict-advisories) ·
2 bad input (root not a directory) · 3 banned path.
"""
from __future__ import annotations

import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRIPTS = Path(__file__).resolve().parent
SCHEMA = "l3-portfolio/video-codec-mime-parity/v1"
BANNED = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
          "koopa:/mnt/backup")

MEDIA_ELEMENTS = ("video", "audio")

# extension -> container family
EXT_FAMILY = {
    "mp4": "mp4", "m4v": "mp4", "m4a": "mp4", "mp4v": "mp4",
    "webm": "webm", "mkv": "matroska", "mk3d": "matroska",
    "ogg": "ogg", "oga": "ogg", "ogv": "ogg", "opus": "ogg",
    "mov": "quicktime", "qt": "quicktime",
    "3gp": "3gpp", "3g2": "3gpp",
    "avi": "avi", "divx": "avi",
    "flv": "flv", "f4v": "flv",
    "wmv": "wmv", "asf": "wmv",
    "mpg": "mpeg-ps", "mpeg": "mpeg-ps", "m2v": "mpeg-ps", "vob": "mpeg-ps",
    "mp3": "mpeg-audio", "m4b": "mp4", "m3u8": "hls", "ts": "hls",
}

# MIME subtype -> (family, browser-deliverable)
MIME_FAMILY: Dict[str, Tuple[str, bool]] = {
    "mp4": ("mp4", True), "m4v": ("mp4", True), "x-m4v": ("mp4", True),
    "mp4v": ("mp4", True),
    "webm": ("webm", True),
    "ogg": ("ogg", True), "x-theora": ("ogg", True), "theora": ("ogg", True),
    "x-pn-realaudio": ("real", False),
    "quicktime": ("quicktime", True), "x-quicktime": ("quicktime", True),
    "x-matroska": ("matroska", False), "matroska": ("matroska", False),
    "x-msvideo": ("avi", False), "avi": ("avi", False), "msvideo": ("avi", False),
    "x-flv": ("flv", False), "flv": ("flv", False),
    "x-ms-wmv": ("wmv", False), "wmv": ("wmv", False),
    "mpeg": ("mpeg-ps", False), "mpg": ("mpeg-ps", False),
    "x-mpegurl": ("hls", True), "vnd.apple.mpegurl": ("hls", True),
    "mpeg3": ("mpeg-audio", True), "mp3": ("mpeg-audio", True),
    "m4a": ("mp4", True), "aac": ("mp4", True), "mpa": ("mpeg-audio", True),
    "opus": ("ogg", True), "vorbis": ("ogg", True),
    "3gpp": ("3gpp", True), "3gpp2": ("3gpp", True),
}

# never-deliverable families, for E6's message
NONPLAYABLE = {"matroska": "Matroska", "avi": "AVI", "flv": "Flash Video",
               "wmv": "Windows Media", "mpeg-ps": "MPEG program stream",
               "real": "RealMedia"}

# RFC 6381 codec-id prefix -> (conventional container families, rank)
# rank: lower = cheaper/more modern = belongs EARLIER in the fallback chain.
CODEC_RULES = {
    # vp08/vp09 are registered ISO-BMFF sample entries (VP Codec ISO Media
    # File Format Binding v1.0, 'vp_xx_' in stsd), so VP-in-MP4 is LEGAL;
    # the bare "vp8"/"vp9" spellings are the WebM-canonical ids but every
    # shipping UA answers "probably" to them under video/mp4 as well.
    "av01": ({"webm", "mp4"}, 0), "av00": ({"webm", "mp4"}, 0),
    "vp09": ({"webm", "mp4"}, 1), "vp9": ({"webm", "mp4"}, 1),
    "vp08": ({"webm", "mp4"}, 2), "vp8": ({"webm", "mp4"}, 2),
    "hev1": ({"mp4"}, 3), "hvc1": ({"mp4"}, 3), "dvh1": ({"mp4"}, 3),
    "dvhe": ({"mp4"}, 3),
    "avc1": ({"mp4", "quicktime", "3gpp"}, 4),
    "avc2": ({"mp4"}, 4), "avc3": ({"mp4"}, 4), "avc4": ({"mp4"}, 4),
    # WebM Container Guidelines allow VP8/VP9/AV1 video and Vorbis/Opus
    # audio ONLY: Theora never belongs under video/webm.
    "theora": ({"ogg"}, 5),
    "vorbis": ({"ogg", "webm"}, 6),
    "opus": ({"ogg", "webm", "mp4"}, 6),
    # AAC has no Ogg mapping (Ogg carries Vorbis/Opus/FLAC/Theora).
    "mp4a": ({"mp4", "quicktime", "3gpp"}, 6),
    "mp4v": ({"mp4", "quicktime"}, 6),
    "ac-3": ({"mp4"}, 6), "ec-3": ({"mp4"}, 6),
    "flac": ({"ogg", "mp4"}, 6), "alac": ({"mp4", "quicktime"}, 6),
}

# ISO base-media containers: interchangeable enough that mis-declaring one as
# another is wasteful but not automatically unplayable.
ISO_GROUP = {"mp4", "quicktime", "3gpp"}

CODEC_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
TYPE_RE = re.compile(r"^\s*([A-Za-z0-9!#$&^_.+-]+)\s*/\s*"
                     r"([A-Za-z0-9!#$&^_.+-]+)\s*(.*)$", re.S)
PARAM_RE = re.compile(r"^\s*([A-Za-z0-9!#$&^_.+-]+)\s*=\s*(.*)$", re.S)
QUOTED_RE = re.compile(r'^\s*"([^"]*)"\s*$')
VOID_TAGS = {"source", "track", "img", "br", "hr", "input", "meta", "link",
             "area", "base", "col", "embed", "param"}


def src_family(src: str) -> Optional[str]:
    """Container family implied by a src (extension or data: MIME)."""
    if not src:
        return None
    s = src.strip()
    if s.lower().startswith("data:"):
        return parse_type(s[5:])[0]
    s = s.split("#", 1)[0].split("?", 1)[0]
    if "." not in s.rsplit("/", 1)[-1]:
        return None
    return EXT_FAMILY.get(s.rsplit(".", 1)[-1].lower())


def parse_type(value: str) -> Tuple[Optional[str], List[str],
                                    Optional[str], Optional[str]]:
    """Decode a type media range: (family, codec_ids, err_kind, err_detail).

    err_kind 'malformed' = not a media range; 'param' = a broken or
    non-standard parameter; 'unknown' = well-formed but no container maps.
    A 'param' failure means the codecs= tail cannot be trusted, so the
    caller stops container checks for that source.
    """
    m = TYPE_RE.match(value)
    if not m:
        return None, [], "malformed", "not a type/subtype pair"
    top, sub, rest = m.group(1).lower(), m.group(2).lower(), m.group(3)
    if top not in ("video", "audio", "application"):
        return None, [], "unknown", f"top-level type '{top}' is not a media type"
    hit = MIME_FAMILY.get(sub)
    if hit is None:
        return None, [], "unknown", (
            f"subtype '{sub}' maps to no container any browser knows "
            f"(register it as video/mp4 or video/webm)")
    fam = hit[0]
    # audio/mpeg is MP3 (plays everywhere); video/mpeg is MPEG-PS (does not).
    if sub == "mpeg" and top == "audio":
        fam = "mpeg-audio"
    if not rest.strip():
        return fam, [], None, None
    ids: List[str] = []
    for chunk in rest.split(";"):
        if not chunk.strip():
            continue
        pm = PARAM_RE.match(chunk)
        if not pm:
            return fam, [], "param", (
                f"parameter '{chunk.strip()[:24]}' is not name=value")
        name, val = pm.group(1).lower(), pm.group(2)
        if name != "codecs":
            return fam, [], "param", (
                f"unknown media-type parameter '{name}' ('codecs' is the only "
                f"parameter defined for media types)")
        quoted = QUOTED_RE.match(val)
        if quoted:
            parts: List[str] = quoted.group(1).split(",")
        else:
            parts = val.split(",")
            if len(parts) > 1:
                return fam, [], "param", (
                    f"the codecs list is not quoted, so the UA reads only "
                    f"'{parts[0].strip()}' and drops "
                    f"{', '.join(p.strip() for p in parts[1:])} — write "
                    f"codecs=\"{','.join(p.strip() for p in parts)}\"")
        for p in parts:
            p = p.strip()
            if not p:
                return fam, [], "param", (
                    "codecs= carries an empty entry" if len(parts) > 1 else
                    "codecs= with no codec id: the browser is told a container "
                    "and zero codecs")
            if not CODEC_ID_RE.match(p):
                return fam, [], "param", (
                    f"codec id '{p[:20]}' breaks RFC 6381 (letters, digits, "
                    f"'.', '_' and '-' only)")
            ids.append(p.lower())
    return fam, ids, None, None


def codec_family(cid: str) -> Optional[str]:
    """Longest matching registered prefix for an RFC 6381 id."""
    best: Optional[str] = None
    for prefix in CODEC_RULES:
        if cid == prefix or cid.startswith(prefix):
            if best is None or len(prefix) > len(best):
                best = prefix
    return best


def codec_rank(ids: List[str]) -> Optional[int]:
    """The heaviest VIDEO codec rank declared; None if nothing is declared."""
    ranks = []
    for cid in ids:
        f = codec_family(cid)
        if f in CODEC_RULES and CODEC_RULES[f][1] <= 4:
            ranks.append(CODEC_RULES[f][1])
    return max(ranks) if ranks else None


def codec_mismatches(ids: List[str], family: Optional[str]) -> List[str]:
    out = []
    for cid in ids:
        f = codec_family(cid)
        if f is None or family is None:
            continue
        allowed, _rank = CODEC_RULES[f]
        if family not in allowed:
            out.append(f"{cid} in {family}")
    return sorted(out)


class MediaElement:
    __slots__ = ("tag", "attrs", "line", "sources")

    def __init__(self, tag: str, attrs: Dict[str, str], line: int) -> None:
        self.tag = tag
        self.attrs = attrs
        self.line = line
        self.sources: List[Tuple[int, Dict[str, str]]] = []


def extract_media(html_text: str) -> List[MediaElement]:
    """Every <video>/<audio> block with its <source> children, in document order."""
    found: List[MediaElement] = []
    stack: List[MediaElement] = []

    class P(HTMLParser):
        def handle_starttag(self, tag, attrs):
            tag = tag.lower()
            d = {}
            for k, v in attrs:
                if k is not None and k.lower() not in d:
                    d[k.lower()] = v if v is not None else ""
            if tag in MEDIA_ELEMENTS:
                el = MediaElement(tag, d, self.getpos()[0])
                found.append(el)
                stack.append(el)          # source must be a DESCENDANT
            elif tag in VOID_TAGS:
                if tag == "source" and stack:
                    stack[-1].sources.append((self.getpos()[0], d))
            else:
                pass

        def handle_startendtag(self, tag, attrs):
            self.handle_starttag(tag, attrs)
            if tag.lower() in MEDIA_ELEMENTS and stack:
                stack.pop()               # <video/> closes at once

        def handle_endtag(self, tag):
            if tag.lower() in MEDIA_ELEMENTS:
                for i in range(len(stack) - 1, -1, -1):
                    if stack[i].tag == tag.lower():
                        del stack[i]
                        break

    try:
        P(convert_charrefs=True).feed(html_text)
    except Exception:                     # malformed HTML: best-effort result
        pass
    return found


def judge(el: MediaElement) -> List[dict]:
    """Findings for one media element, in line order."""
    out: List[dict] = []
    direct = el.attrs.get("src", "").strip()

    def add(law: str, sev: str, line: int, name: str, detail: str) -> None:
        out.append({"law": law, "sev": sev, "line": line, "name": name,
                    "detail": detail})

    # E3: the src attribute makes every child source dead markup.
    if direct and el.sources:
        add("E3", "ERROR", el.line, f"<{el.tag}>",
            f"<{el.tag} src=\"{direct[:48]}\"> also has {len(el.sources)} "
            f"<source> child/children: per WHATWG the src attribute wins and "
            f"the children are never consulted — the fallback chain is "
            f"decoration")
    decls: List[Tuple[int, str, Dict[str, str], Optional[str]]] = []
    if direct:
        decls.append((el.line, direct, el.attrs, "src attribute"))
    for line, d in el.sources:
        decls.append((line, d.get("src", "").strip(), d, "<source>"))

    ranks: List[Tuple[int, Optional[int]]] = []
    seen: Dict[str, int] = {}
    for line, src, attrs, what in decls:
        fam_src = src_family(src)
        if what == "src attribute":
            # <video>/<audio> takes no type attribute: the UA guesses from
            # the URL, so only the container itself is checkable here.
            if fam_src in NONPLAYABLE:
                add("E6", "ERROR", line, what,
                    f"{NONPLAYABLE[fam_src]} container: no mainstream browser "
                    f"decodes it from <{el.tag}>, so every visitor gets a "
                    f"dead player — transcode to WebM/MP4")
            continue
        tv = attrs.get("type")
        if tv is None or not tv.strip():
            add("E1", "ERROR", line, what,
                f"<source src=\"{src[:48] or '-'}\"> declares no type= media "
                f"range: the UA cannot preflight, so it downloads these "
                f"bytes before deciding whether to play them")
            continue
        fam, ids, kind, why = parse_type(tv)
        if fam is None:
            add("E5" if kind == "unknown" else "E4", "ERROR", line, what,
                f"type=\"{tv[:60]}\": {why}")
            continue
        if kind == "param":
            add("E4", "ERROR", line, what, f"type=\"{tv[:60]}\": {why}")
            continue
        if fam_src is not None and fam_src != fam and not (
                fam_src in ISO_GROUP and fam in ISO_GROUP):
            add("E2", "ERROR", line, what,
                f"type=\"{tv[:44]}\" says {fam} but src points at "
                f"'{src.rsplit('/',1)[-1][:44]}' ({fam_src}): the browser "
                f"trusts type and SKIPS the source, so this playable file "
                f"is never selected (fall-through to later sources or an "
                f"empty player)")
        if fam in NONPLAYABLE:
            add("E6", "ERROR", line, what,
                f"{NONPLAYABLE[fam]} container: no mainstream browser decodes "
                f"it from <{el.tag}>, so every visitor gets a dead player — "
                f"transcode to WebM/MP4")
        if not ids and fam in ("mp4", "webm", "ogg"):
            add("A1", "ADVISORY", line, what,
                f"type=\"{tv[:40]}\" carries no codecs= parameter: "
                f"canPlayType answers \"maybe\", so the browser pre-selects "
                f"this source blind and pays its full download before "
                f"learning whether the bitstream (HEVC/AV1) is decodable — "
                f"a fallback chain below it only fires after those bytes")
        bad = codec_mismatches(ids, fam)
        if bad:
            add("A2", "ADVISORY", line, what,
                f"codec/container mismatch: {', '.join(bad)} — RFC 6381 ids "
                f"are container-specific registrations, so that pairing is "
                f"either unplayable or skipped")
        key = fam + "|" + ",".join(sorted(ids))
        if key in seen:
            add("A4", "ADVISORY", line, what,
                f"identical to the source at line {seen[key]} "
                f"({fam}{';codecs=' + ','.join(sorted(ids)) if ids else ''}): "
                f"the UA commits to the first match, so this one is "
                f"unreachable markup and dead bytes")
        else:
            seen[key] = line
        ranks.append((line, codec_rank(ids)))

    # A3: does the element's source list span two container families?
    child_fams = [fam for fam in
                  (src_family(d.get("src", "")) for _, d in el.sources) if fam]
    if el.sources and len(set(child_fams)) <= 1:
        only = child_fams[0] if child_fams else "an unrecognised container"
        if only in ("mp4", "quicktime", "3gpp"):
            add("A3", "ADVISORY", el.line, f"<{el.tag}>",
                f"{len(el.sources)} source(s), all {only}: it plays in every "
                f"mainstream browser, but AV1/VP9-capable browsers still "
                f"download the larger H.264 file — add a WebM source "
                f"(codecs=av01 or vp9) BEFORE the MP4 and keep MP4 last as "
                f"the safety net")
        else:
            add("A3", "ADVISORY", el.line, f"<{el.tag}>",
                f"{len(el.sources)} source(s), all {only}: no cross-container "
                f"fallback, so Safari/iOS visitors without the {only} decoder "
                f"get an empty player — add an H.264 MP4 source last")
    known = [(ln, r) for ln, r in ranks if r is not None]
    for i in range(len(known) - 1):
        for j in range(i + 1, len(known)):
            if known[i][1] > known[j][1]:
                add("A5", "ADVISORY", known[i][0], f"<{el.tag}>",
                    f"the source at line {known[i][0]} is the heavier stream "
                    f"of this pair (line {known[j][0]} is cheaper/more "
                    f"modern): browsers that can decode both download the "
                    f"legacy file first — order AV1 < VP9 < VP8 < HEVC < AVC")
                break
    seen_laws = set()
    dedup = []
    for f in out:
        k = (f["law"], f["line"], f["detail"][:60])
        if k not in seen_laws:
            seen_laws.add(k)
            dedup.append(f)
    return sorted(dedup, key=lambda f: (f["line"], f["law"]))


def rel(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def walk_html(root: Path) -> List[Path]:
    return sorted(p for p in root.rglob("*.html") if p.is_file())


def run(root: Path, files: List[Path]) -> dict:
    findings: List[dict] = []
    pages = 0
    media_elements = 0
    sources = 0
    targets = files if files else walk_html(root)
    for page in targets:
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        pages += 1
        els = extract_media(text)
        media_elements += len(els)
        sources += sum(len(e.sources) for e in els)
        for el in els:
            for f in judge(el):
                f["file"] = rel(page, root)
                findings.append(f)
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    errors = sum(1 for f in findings if f["sev"] == "ERROR")
    advisories = sum(1 for f in findings if f["sev"] == "ADVISORY")
    return {
        "schema": SCHEMA,
        "root": root.name if root.is_dir() else str(root),
        "census": {"pages_audited": pages, "media_elements": media_elements,
                   "source_tags": sources, "errors": errors,
                   "advisories": advisories, "by_law": by_law},
        "findings": sorted(
            findings, key=lambda f: (f["file"], f["line"], f["law"])),
        "laws": {
            "E1": "source_missing_type", "E2": "type_src_mismatch",
            "E3": "src_shadows_sources", "E4": "type_param_malformed",
            "E5": "mime_unknown_subtype", "E6": "container_never_playable",
            "A1": "codecs_param_missing", "A2": "codec_container_mismatch",
            "A3": "no_cross_container_fallback",
            "A4": "duplicate_container_codec",
            "A5": "fallback_order_legacy_first"},
    }


def to_md(rep: dict) -> str:
    c = rep["census"]
    L = ["# HTML video codec-fallback & MIME parity audit (W505)", "",
         f"Schema `{SCHEMA}` · root `{rep['root']}` · {c['pages_audited']} "
         f"pages, {c['media_elements']} media elements, {c['source_tags']} "
         f"<source> tags · **{c['errors']} ERROR, {c['advisories']} "
         f"ADVISORY**", "",
         "|law|name|count|", "|---|---|---|"]
    for k in ("E1", "E2", "E3", "E4", "E5", "E6", "A1", "A2", "A3", "A4", "A5"):
        L.append(f"|{k}|{rep['laws'][k]}|{c['by_law'].get(k, 0)}|")
    L.append("")
    if rep["findings"]:
        L += ["|file|line|law|sev|what||", "|---|---|---|---|---|---|"]
        for f in rep["findings"]:
            L.append(f"|{f['file']}|{f['line']}|{f['law']}|{f['sev']}|"
                     f"{f['name']}|{f['detail'][:180]}|")
        L.append("")
    L.append("_ERROR = the source is skipped, shadowed or undecodable: the "
             "clip does not play. ADVISORY = it plays somewhere, badly or "
             "wastefully._")
    return "\n".join(L) + "\n"


def is_banned(p: Path) -> bool:
    s = str(p)
    return any(s == b or s.startswith(b.rstrip("/") + "/") or b in s
               for b in BANNED)


def main(argv: Optional[List[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(
        description="HTML video codec-fallback & MIME parity checker")
    ap.add_argument("--root", default="site", help="directory of *.html")
    ap.add_argument("files", nargs="*", type=Path,
                    help="specific HTML files instead of walking --root")
    ap.add_argument("--json-out", type=Path)
    ap.add_argument("--md-out", type=Path)
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also fail the run")
    a = ap.parse_args(argv)
    root = Path(a.root)
    if is_banned(root) or any(is_banned(f) for f in a.files):
        print("REFUSED: banned path", file=sys.stderr)
        return 3
    files: List[Path] = []
    for f in a.files:
        if is_banned(f):
            print(f"REFUSED: banned path {f}", file=sys.stderr)
            return 3
        if f.is_file():
            files.append(f)
    if not files:
        if not root.is_dir():
            print(f"error: --root is not a directory: {root}", file=sys.stderr)
            return 2
    rep = run(root, files)
    c = rep["census"]
    print(f"{c['pages_audited']} pages, {c['media_elements']} media elements, "
          f"{c['source_tags']} sources, {c['errors']} ERROR, "
          f"{c['advisories']} advisories")
    if a.json_out:
        a.json_out.parent.mkdir(parents=True, exist_ok=True)
        a.json_out.write_text(json.dumps(rep, indent=2, ensure_ascii=False)
                             .rstrip() + "\n", encoding="utf-8")
    if a.md_out:
        a.md_out.parent.mkdir(parents=True, exist_ok=True)
        a.md_out.write_text(to_md(rep), encoding="utf-8")
    bad = c["errors"] + (c["advisories"] if a.strict_advisories else 0)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
