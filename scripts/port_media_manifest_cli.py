#!/usr/bin/env python3
"""port_media_manifest_cli.py — media-manifest codec / poster / size-cap gate (W454).

Standalone pure-stdlib CLI. Input: a portfolio **video manifest** (the shape of
``site/media/videos/manifest.json`` — a JSON list of card entries with ``slug``,
``mp4``, ``mp4_bytes``, ``poster``, ``poster_bytes``, ``duration_s``,
``deep_dive``). Output: whether every entry is actually **web-safe** — an H.264
(``avc1``) stream in ``yuv420p`` 8-bit inside an MP4 container Safari will
decode, under the byte budget, with a poster and a click-to-open target that
exist — plus a Markdown table. No ffprobe, no Pillow, no network.

Why this gate exists (incumbent census 2026-12-28, run before writing a line)
-----------------------------------------------------------------------------
The media chain is deep but **no one reads the bytes that decide playback**:

- ``tools/video_asset_validator.py`` (W350) — <video> poster/src vs disk vs
  manifest membership. Never opens an mp4.
- ``scripts/audit_video_manifest_faststart.py`` (W318) — struct-based MP4 walk,
  but only ``mvhd`` duration, ``moov``-before-``mdat``, RIFF/WEBP magic.
  grep ``codec|avc1|h264|yuv420|pixel`` across it and the validator: **zero hits**.
- ``scripts/check_poster_budgets.py`` (W324) — poster canvas/aspect/bytes only.
- ``scripts/check_video_meta_parity.py`` (W141) — og:video/sitemap parity.

So an entry can pass **every standing gate** while pointing at an ``hev1``
(HEVC) or ``mp4v`` stream, a 10-bit ``yuv444p`` encode, or an ``avc1`` whose SPS
says 4:2:2 — Chrome plays it (software decode path), Safari on macOS/iOS shows
a **black <video> with no error**. 24 manifest entries, all silent: the exact
failure the 30s-explainer rollout in PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md
cannot afford.

The web-safe law (cited): MP4 + H.264 + AAC + ``yuv420p`` 8-bit + faststart.
Neither the profile nor the pixel format is a field in the MP4 container —
``avcC`` carries profile/level bytes, and the chroma format lives inside the
H.264 **SPS** bitstream (ITU-T H.264 §7.3.2.1.1). Reading them means parsing
``moov>trak>mdia>minf>stbl>stsd>avc1>avcC>SPS`` and exp-Golomb stepping to
``chroma_format_idc`` / ``bit_depth_luma_minus8``. That is why this is a CLI,
not a grep.

Exit codes: ``0`` clean, ``1`` findings (--strict: advisories alone also fail),
``2`` usage/input error. Deterministic, stdlib only, READ-ONLY.

Usage:
    python3 scripts/port_media_manifest_cli.py --manifest site/media/videos/manifest.json
    python3 scripts/port_media_manifest_cli.py --root site/media --md reports/x.md
"""

from __future__ import annotations

import argparse
import json
import re
import struct
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/media-manifest-gate/v1"

# --- laws --------------------------------------------------------------------
LAW_TITLES = {
    "E1_manifest_shape": "manifest shape (slug missing/blank/duplicate/not URL-safe, non-object entry, non-list root)",
    "E2_no_h264_track": "mp4 parses but has no avc1/avc3 video sample entry",
    "E3_non_web_codec": "video sample entry is a codec browsers will not decode (hev1/mp4v/vp09/...)",
    "E4_not_yuv420p": "H.264 stream is not yuv420p 8-bit (SPS chroma_format_idc/bit_depth)",
    "E5_profile_level_unsafe": "H.264 profile/level outside the web-safe set (4:2:2/10-bit profiles, level > 5.2)",
    "E6_container_not_mp4": "ftyp brand set has no MP4-family member",
    "E7_mp4_bytes_stale": "manifest mp4_bytes absent or != size on disk",
    "E8_poster_unusable": "poster ref missing / unknown extension / not on disk",
    "E9_poster_bytes_stale": "manifest poster_bytes != poster size on disk",
    "E10_deep_dive_missing": "deep_dive click-to-open target does not resolve on disk",
    "E11_mp4_file_missing": "mp4 file named by the manifest is not on disk",
    "E12_size_over_cap": "mp4 or poster over the hard byte cap",
    "A1_mp4_over_budget": "mp4 over the soft byte budget",
    "A2_poster_over_budget": "poster over the soft byte budget",
    "A3_duration_off_window": "duration_s outside the 25-35s card window (W318 owns the hard bound)",
    "A4_parse_notes": "mp4 readable but some structure unparseable (reported, entry not silently trusted)",
}
ERROR_LAWS = frozenset(k for k in LAW_TITLES if k.startswith("E"))
ADVISORY_LAWS = frozenset(k for k in LAW_TITLES if k.startswith("A"))
SUPPORTED_LAWS = tuple(sorted(LAW_TITLES))

WEB_SAFE_PROFILES = frozenset({66, 77, 88, 100, 110, 122, 244})   # CB..High
MAX_LEVEL_IDC = 52                                               # avcC level byte = level*10 (5.2)
MP4_BRANDS = ("mp41", "mp42", "isom", "iso2", "avc1", "dash")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")   # charset only; length NOT judged
POSTER_EXTS = (".webp", ".jpg", ".jpeg", ".png", ".avif")
DEFAULTS = {"mp4_cap": 8 * 1024 * 1024, "mp4_soft": 6 * 1024 * 1024,
            "poster_cap": 128 * 1024, "poster_soft": 96 * 1024}


class InputError(Exception):
    pass


class Finding:
    __slots__ = ("law", "severity", "entry", "detail")

    def __init__(self, law: str, entry: str, detail: str) -> None:
        self.law = law
        self.severity = "error" if law in ERROR_LAWS else "advisory"
        self.entry = entry
        self.detail = detail

    def __str__(self) -> str:
        return f"{self.severity.upper():8s} {self.law} [{self.entry}] {self.detail}"


# --- MP4 box walking -----------------------------------------------------------

def boxes(buf: bytes, start: int, end: int) -> List[Tuple[bytes, int, int]]:
    """(type, payload_start, payload_end) for sibling boxes in [start, end)."""
    out: List[Tuple[bytes, int, int]] = []
    p = start
    while p + 8 <= end:
        size = struct.unpack_from(">I", buf, p)[0]
        btype = buf[p + 4:p + 8]
        head = 8
        if size == 1:
            if p + 16 > end:
                break
            size = struct.unpack_from(">Q", buf, p + 8)[0]
            head = 16
        elif size == 0:
            size = end - p
        if size < head or p + size > end:
            break
        out.append((btype, p + head, p + size))
        p += size
    return out


def descend(buf: bytes, start: int, end: int, keys: List[bytes]) -> List[Tuple[int, int]]:
    """All payload ranges matching a container path; stsd skips version+flags."""
    if not keys:
        return [(start, end)]
    key, rest = keys[0], keys[1:]
    hits: List[Tuple[int, int]] = []
    for btype, ps, pe in boxes(buf, start, end):
        if btype == key:
            if key == b"stsd":
                ps += 4                       # version + flags
            hits.extend(descend(buf, ps, pe, rest))
    return hits


def video_sample_entries(buf: bytes) -> List[Tuple[str, int, int]]:
    """(codec_fourcc, avcC_search_start, entry_end) for every visual sample entry."""
    out: List[Tuple[str, int, int]] = []
    for stsd_s, stsd_e in descend(buf, 0, len(buf), [b"moov", b"trak", b"mdia", b"minf", b"stbl", b"stsd"]):
        if stsd_s + 4 > stsd_e:
            continue
        n = struct.unpack_from(">I", buf, stsd_s)[0]
        p = stsd_s + 4
        for _ in range(n):
            if p + 8 > stsd_e:
                break
            size = struct.unpack_from(">I", buf, p)[0]
            fourcc = buf[p + 4:p + 8].decode("latin-1")
            if size < 16 or p + size > stsd_e:
                break
            if fourcc not in ("mp4a", "enca", "tx3g", "meta"):   # audio/subtitle skip
                out.append((fourcc, p + 8 + 78, p + size))       # 78B fixed visual fields
            p += size
    return out


class BitReader:
    """MSB-first reader with Exp-Golomb, over an EBSP-stripped NAL payload."""

    def __init__(self, data: bytes) -> None:
        self.data, self.pos = data, 0

    def u(self, n: int) -> int:
        v = 0
        for _ in range(n):
            b = self.pos >> 3
            if b >= len(self.data):
                raise EOFError("SPS truncated")
            v = (v << 1) | ((self.data[b] >> (7 - (self.pos & 7))) & 1)
            self.pos += 1
        return v

    def ue(self) -> int:
        zeros = 0
        while self.u(1) == 0:
            zeros += 1
            if zeros > 31:
                raise ValueError("exp-golomb prefix too long")
        return (1 << zeros) - 1 + (self.u(zeros) if zeros else 0)


def ebsp_to_nal(payload: bytes) -> bytes:
    out = bytearray()
    i = 0
    while i + 2 < len(payload):
        if payload[i] == 0 and payload[i + 1] == 0 and payload[i + 2] == 3:
            out += payload[i:i + 2]
            i += 3
        else:
            out.append(payload[i])
            i += 1
    out += payload[i:]
    return bytes(out)


def parse_sps(nal: bytes) -> Dict[str, int]:
    """profile_idc, level_idc, chroma_format_idc, bit_depth_luma from an SPS NAL.

    ``nal`` still carries the 1-byte NAL header (0x67); dropping it and the
    emulation-prevention 03 bytes leaves the RBSP, where b[0]=profile_idc,
    b[1]=constraint flags, b[2]=level_idc, b[3..]=the §7.3.2.1.1 bitstream.
    """
    if len(nal) < 5 or (nal[0] & 0x1F) != 7:
        raise ValueError("not an SPS NAL")
    b = ebsp_to_nal(nal[1:])
    profile_idc, level_idc = b[0], b[2]
    r = BitReader(b[3:])
    chroma, bitdepth = 1, 8                       # H.264 §7.4.2.1.1 inferred defaults
    r.ue()                                        # seq_parameter_set_id (FIRST)
    if profile_idc in (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135):
        chroma = r.ue()                           # chroma_format_idc
        if chroma == 3:
            r.u(1)                                # separate_colour_plane_flag
        bitdepth = r.ue() + 8                     # bit_depth_luma_minus8
        r.ue()                                    # bit_depth_chroma_minus8
        r.u(1)                                    # qpprime_y_zero_transform_bypass_flag
    return {"profile_idc": profile_idc, "level_idc": level_idc,
            "chroma_format_idc": chroma, "bit_depth_luma": bitdepth}


def inspect_mp4(path: Path) -> Tuple[Dict[str, object], List[str]]:
    facts: Dict[str, object] = {"codecs": [], "profile_idc": None, "level_idc": None,
                                "chroma_format_idc": None, "bit_depth_luma": None,
                                "brands": [], "major": ""}
    notes: List[str] = []
    buf = path.read_bytes()
    if len(buf) < 16:
        return facts, ["file too small to be mp4"]
    for btype, ps, pe in boxes(buf, 0, len(buf)):
        if btype == b"ftyp":
            facts["major"] = buf[ps:ps + 4].decode("latin-1")
            facts["brands"] = [buf[i:i + 4].decode("latin-1") for i in range(ps + 8, pe - 3, 4)]  # skip major+minor_version
    entries = video_sample_entries(buf)
    if not entries:
        notes.append("no visual sample entry in any trak")
        return facts, notes
    for fourcc, es, ee in entries:
        if fourcc not in facts["codecs"]:          # type: ignore[operator]
            facts["codecs"].append(fourcc)          # type: ignore[union-attr]
        if fourcc not in ("avc1", "avc3"):
            continue
        avcc = next(((ps, pe) for bt, ps, pe in boxes(buf, es, ee) if bt == b"avcC"), None)
        if avcc is None or avcc[1] - avcc[0] < 7:
            notes.append(f"{fourcc}: avcC missing/truncated (profile unreadable)")
            continue
        ps = avcc[0]
        facts["profile_idc"] = buf[ps + 1]
        facts["level_idc"] = buf[ps + 3]
        # avcC: ver, profile, compat, level, lenSize(1) | numSPS(1), then u16 len + NAL
        num_sps = buf[ps + 5] & 0x1F
        off = ps + 6
        sps: bytes = b""
        for _ in range(max(num_sps, 1)):
            if off + 2 > avcc[1]:
                notes.append("avcC SPS length overrun")
                break
            ln = struct.unpack_from(">H", buf, off)[0]
            off += 2
            cand = buf[off:off + ln]
            off += ln
            if len(cand) >= 4 and (cand[0] & 0x1F) == 7:
                sps = cand
                break
        if not sps:
            notes.append("avcC carries no SPS NAL")
            continue
        try:
            facts.update(parse_sps(sps))
        except (ValueError, EOFError) as exc:
            notes.append(f"SPS parse failed: {exc}")
    return facts, notes


# --- the gate ------------------------------------------------------------------

def _resolve(ref: str, base: Path) -> Optional[Path]:
    p = Path(ref)
    if p.is_absolute():
        return p if p.is_file() else None
    for cand in (base / p, base.parent.parent / p, base.parent / p):
        if cand.is_file():
            return cand
    return None


def check_entry(entry: Dict[str, object], base: Path, idx: int,
                caps: Dict[str, int]) -> Tuple[List[Finding], Dict[str, object]]:
    findings: List[Finding] = []
    slug = entry.get("slug")
    name = slug if isinstance(slug, str) and slug.strip() else f"#{idx}"
    if not isinstance(slug, str) or not slug.strip():
        findings.append(Finding("E1_manifest_shape", name, "slug missing/blank — no join key for index.html"))
    elif not SLUG_RE.match(slug):
        findings.append(Finding("E1_manifest_shape", name, f"slug {slug!r} not URL-safe [a-z0-9._-]"))

    mp4_ref = entry.get("mp4")
    if not isinstance(mp4_ref, str) or not mp4_ref.strip():
        findings.append(Finding("E1_manifest_shape", name, "no mp4 field"))
        return findings, {}
    mp4 = _resolve(mp4_ref, base)
    if mp4 is None:
        findings.append(Finding("E11_mp4_file_missing", name, f"mp4 {mp4_ref!r} not on disk (spec: zero 404s)"))
        return findings, {}

    size = mp4.stat().st_size
    claimed = entry.get("mp4_bytes")
    if not isinstance(claimed, int):
        findings.append(Finding("E7_mp4_bytes_stale", name, f"mp4_bytes absent/not int ({claimed!r}); disk {size}"))
    elif claimed != size:
        findings.append(Finding("E7_mp4_bytes_stale", name, f"mp4_bytes claims {claimed}, disk {size} (delta {size - claimed:+d})"))
    if size > caps["mp4_cap"]:
        findings.append(Finding("E12_size_over_cap", name, f"mp4 {size:,}B over hard cap {caps['mp4_cap']:,}B"))
    elif size > caps["mp4_soft"]:
        findings.append(Finding("A1_mp4_over_budget", name, f"mp4 {size:,}B over soft budget {caps['mp4_soft']:,}B"))

    facts, notes = inspect_mp4(mp4)
    codecs = list(facts["codecs"])                     # type: ignore[arg-type]
    brands = [facts["major"]] + list(facts["brands"])   # type: ignore[operator]
    if not any(b in MP4_BRANDS for b in brands if b):
        findings.append(Finding("E6_container_not_mp4", name, f"ftyp brands {brands or '?'} have no MP4-family member"))
    if not codecs:
        findings.append(Finding("E2_no_h264_track", name, f"no video track ({'; '.join(notes) or 'stsd empty'})"))
    else:
        bad = [c for c in codecs if c not in ("avc1", "avc3")]
        if bad:
            findings.append(Finding("E3_non_web_codec", name,
                                    f"codec {','.join(bad)}: Safari renders a black player, Chrome may mask it"))
        elif facts["profile_idc"] is None:
            findings.append(Finding("E2_no_h264_track", name, "avc1 entry but profile/SPS unreadable — playback UNVERIFIED"))
        else:
            prof, lvl = int(facts["profile_idc"]), int(facts["level_idc"] or 0)
            chroma, depth = facts["chroma_format_idc"], facts["bit_depth_luma"]
            if chroma != 1 or depth != 8:
                findings.append(Finding("E4_not_yuv420p", name,
                                        f"SPS chroma_format_idc={chroma} bit_depth={depth}; web needs 1/8 (yuv420p)"))
            if prof not in WEB_SAFE_PROFILES:
                findings.append(Finding("E5_profile_level_unsafe", name,
                                        f"profile_idc={prof} outside web-safe set (Main10/4:2:2/4:4:4 profiles)"))
            elif lvl > MAX_LEVEL_IDC:
                findings.append(Finding("E5_profile_level_unsafe", name, f"level_idc={lvl} > {MAX_LEVEL_IDC} (5.2)"))
    if notes:
        findings.append(Finding("A4_parse_notes", name, "; ".join(notes)))

    poster_ref = entry.get("poster")
    if not isinstance(poster_ref, str) or not poster_ref.strip():
        findings.append(Finding("E8_poster_unusable", name, "no poster — LCP has nothing before playback"))
    else:
        poster = _resolve(poster_ref, base)
        ext = Path(poster_ref).suffix.lower()
        if ext not in POSTER_EXTS:
            findings.append(Finding("E8_poster_unusable", name, f"poster ext {ext or '(none)'} not a web image format"))
        elif poster is None:
            findings.append(Finding("E8_poster_unusable", name, f"poster {poster_ref!r} not on disk (404)"))
        else:
            psz = poster.stat().st_size
            pclaim = entry.get("poster_bytes")
            if isinstance(pclaim, int) and pclaim != psz:
                findings.append(Finding("E9_poster_bytes_stale", name, f"poster_bytes claims {pclaim}, disk {psz}"))
            if psz > caps["poster_cap"]:
                findings.append(Finding("E12_size_over_cap", name, f"poster {psz:,}B over hard cap {caps['poster_cap']:,}B"))
            elif psz > caps["poster_soft"]:
                findings.append(Finding("A2_poster_over_budget", name, f"poster {psz:,}B over soft budget {caps['poster_soft']:,}B"))

    dd = entry.get("deep_dive")
    if isinstance(dd, str) and dd.strip() and not dd.startswith(("http://", "https://", "/")):
        if _resolve(dd, base) is None:
            findings.append(Finding("E10_deep_dive_missing", name, f"deep_dive {dd!r} unresolvable — click-to-open is dead"))
    dur = entry.get("duration_s")
    if isinstance(dur, (int, float)) and not 25.0 <= float(dur) <= 35.0:
        findings.append(Finding("A3_duration_off_window", name, f"duration_s={dur} outside 25-35s card window"))

    census = {"slug": name, "codecs": ",".join(codecs) or "-",
              "profile": facts["profile_idc"], "level": facts["level_idc"],
              "chroma": facts["chroma_format_idc"], "depth": facts["bit_depth_luma"],
              "bytes": size, "faststart": None, "notes": notes}
    return findings, census


def check_manifest(manifest: Path, caps: Dict[str, int]) -> Tuple[List[Finding], Dict[str, object]]:
    try:
        raw = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InputError(f"{manifest}: {exc}") from exc
    findings: List[Finding] = []
    rows: List[Dict[str, object]] = []
    if not isinstance(raw, list):
        findings.append(Finding("E1_manifest_shape", manifest.name,
                                f"root is {type(raw).__name__}, expected a list of card entries"))
        return findings, {"entries": 0, "rows": []}
    base = manifest.parent
    seen: Dict[str, int] = {}
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            findings.append(Finding("E1_manifest_shape", f"#{i}", f"entry is {type(entry).__name__}, expected object"))
            continue
        slug = entry.get("slug")
        if isinstance(slug, str) and slug.strip():
            seen[slug] = seen.get(slug, 0) + 1
        f, census = check_entry(entry, base, i, caps)
        findings.extend(f)
        if census:
            rows.append(census)
    for slug, n in sorted(seen.items()):
        if n > 1:
            findings.append(Finding("E1_manifest_shape", slug, f"slug appears {n}x — lookup would render the wrong card"))
    stats = {"entries": len(raw), "rows": rows,
             "codecs": sorted({c for r in rows for c in str(r["codecs"]).split(",") if c and c != "-"}),
             "profiles": sorted({str(r["profile"]) for r in rows if r["profile"] is not None}),
             "levels": sorted({str(r["level"]) for r in rows if r["level"] is not None}),
             "chromas": sorted({str(r["chroma"]) for r in rows if r["chroma"] is not None})}
    return findings, stats


def render_md(findings: List[Finding], stats: Dict[str, object], label: str,
              caps: Dict[str, int], max_rows: int, strict: bool) -> str:
    errs = [f for f in findings if f.severity == "error"]
    advs = [f for f in findings if f.severity == "advisory"]
    rc = 1 if (errs or (strict and advs)) else 0
    L = [f"# Media manifest gate — {label}", "",
         f"schema `{SCHEMA}` · caps mp4 {caps['mp4_cap']:,}B / poster {caps['poster_cap']:,}B "
         f"(soft {caps['mp4_soft']:,}B / {caps['poster_soft']:,}B) · rc {rc}", "",
         "|metric|value|", "|---|---|",
         f"|entries|{stats.get('entries', 0)}|",
         f"|mp4s byte-parsed|{len(stats.get('rows', []))}|",
         f"|errors|{len(errs)}|", f"|advisories|{len(advs)}|",
         f"|codecs_seen|{', '.join(stats.get('codecs', [])) or '-'}|",
         f"|profile_idc_seen|{', '.join(stats.get('profiles', [])) or '-'}|",
         f"|level_idc_seen|{', '.join(stats.get('levels', [])) or '-'}|",
         f"|chroma_format_idc_seen|{', '.join(stats.get('chromas', [])) or '-'}|", ""]
    if findings:
        L += ["|law|severity|entry|detail|", "|---|---|---|---|"]
        for f in sorted(errs + advs, key=lambda x: (x.severity, x.law, x.entry))[:max_rows]:
            L.append(f"|`{f.law}`|{f.severity}|{f.entry}|{f.detail}|")
        if len(findings) > max_rows:
            L.append(f"|…|…|…|{len(findings) - max_rows} more findings|")
    else:
        L.append("Clean: every entry is avc1 / yuv420p / 8-bit in an MP4 container, under budget, "
                 "with poster and deep-dive on disk.")
    L += ["", "## Codec census (what the bytes actually say)", "",
          "|slug|codecs|profile|level|chroma|bitdepth|mp4 bytes|", "|---|---|---|---|---|---|---|"]
    for r in sorted(stats.get("rows", []), key=lambda x: str(x["slug"]))[:max_rows]:
        L.append(f"|{r['slug']}|{r['codecs']}|{r['profile']}|{r['level']}|{r['chroma']}|{r['depth']}|{r['bytes']:,}|")
    L.append("")
    return "\n".join(L) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="portfolio media-manifest codec/poster/size gate")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--manifest", help="one video manifest JSON")
    g.add_argument("--root", help="directory scanned recursively for *.json manifests")
    ap.add_argument("--md", help="write the Markdown report here")
    ap.add_argument("--max-mp4-bytes", type=int, default=DEFAULTS["mp4_cap"])
    ap.add_argument("--mp4-soft-bytes", type=int, default=DEFAULTS["mp4_soft"])
    ap.add_argument("--max-poster-bytes", type=int, default=DEFAULTS["poster_cap"])
    ap.add_argument("--poster-soft-bytes", type=int, default=DEFAULTS["poster_soft"])
    ap.add_argument("--max-rows", type=int, default=40)
    ap.add_argument("--strict", action="store_true", help="advisories alone fail the gate")
    args = ap.parse_args(argv)
    caps = {"mp4_cap": args.max_mp4_bytes, "mp4_soft": args.mp4_soft_bytes,
            "poster_cap": args.max_poster_bytes, "poster_soft": args.poster_soft_bytes}

    if args.root:
        root = Path(args.root)
        if not root.is_dir():
            print(f"input error: --root {root} is not a directory", file=sys.stderr)
            return 2
        manifests = sorted(root.rglob("*.json"))
    else:
        m = Path(args.manifest)
        if not m.is_file():
            print(f"input error: --manifest {m} does not exist", file=sys.stderr)
            return 2
        manifests = [m]

    all_findings: List[Finding] = []
    merged: Dict[str, object] = {"entries": 0, "rows": [], "codecs": set(),
                                 "profiles": set(), "levels": set(), "chromas": set()}
    for mf in manifests:
        try:
            findings, stats = check_manifest(mf, caps)
        except InputError as exc:
            print(f"input error: {exc}", file=sys.stderr)
            return 2
        all_findings.extend(findings)
        merged["entries"] += stats["entries"]
        merged["rows"] += stats.get("rows", [])
        for k in ("codecs", "profiles", "levels", "chromas"):
            merged[k] |= set(stats.get(k, []))
    for k in ("codecs", "profiles", "levels", "chromas"):
        merged[k] = sorted(merged[k])
    merged["mp4s"] = len(manifests)

    errs = [f for f in all_findings if f.severity == "error"]
    advs = [f for f in all_findings if f.severity == "advisory"]
    rc = 1 if (errs or (args.strict and advs)) else 0
    label = args.manifest if args.manifest else f"{args.root} (all manifests)"
    print(f"manifests={len(manifests)} entries={merged['entries']} parsed={len(merged['rows'])} "
          f"codecs={','.join(merged['codecs']) or '-'} errors={len(errs)} advisories={len(advs)} rc={rc}")
    for f in sorted(errs + advs, key=lambda x: (x.severity, x.law, x.entry))[: args.max_rows]:
        print("  " + str(f))
    if args.md:
        out = Path(args.md)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_md(all_findings, merged, label, caps, args.max_rows, args.strict), encoding="utf-8")
        print(f"report: {out}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
