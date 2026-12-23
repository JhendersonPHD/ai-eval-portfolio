#!/usr/bin/env python3
"""W193 (2026-12-23) — hero-frame bitrate & GOP keyframe audit CLI (JSON->MD).

Reads a manifest of portfolio video deliverables (the ~90 s intro showcase and
the 30 s visual explainers for all 6 case studies + flagship projects), checks
every clip against its profile's **keyframe interval cap** and its resolution
class's **bitrate band**, and renders a Markdown audit.

Two questions this answers, and only these:

* **Scrub latency.** A keyframe (I-frame / IDR) is the only frame a decoder can
  enter the stream at, so the distance between keyframes IS the worst-case time
  a visitor waits when they drag the timeline. Apple, YouTube, Amazon IVS and
  Cloudflare all converge on 2 seconds; this tool enforces the cap per profile.
* **Time-to-first-painted-frame ("hero frame").** On a progressive MP4 the
  ``moov`` atom carries the sample index; without ``faststart`` it sits at the
  END of the file and the player must receive all of ``mdat`` before it can
  start. Plus the bitrate band that decides whether the first frame is clean or
  visibly blocked.

Pure stdlib; deterministic; NO CLOCK; fail-closed.

Manifest shape (l3-portfolio/keyframe-bitrate-budget/v1)::

    {"defaults": {"keyframe_max_s": 2.0,
                  "bitrate_band_mbps": {"720p": [2.5, 5.0],
                                        "1080p": [5.0, 8.0]}},
     "profiles": {"showcase-90s": {"band_s": [60.0, 120.0],
                                   "keyframe_max_s": 2.0}},
     "videos": [
       {"id": "intro-90s-showcase", "path": "media/intro.mp4",
        "profile": "showcase-90s",
        "duration_s": 91.4, "width": 1920, "height": 1080, "fps": 30.0,
        "codec": "avc1",
        "video_bitrate_bps": 7_400_000, "audio_bitrate_bps": 128_000,
        "keyframe_interval_s": 2.0, "keyframe_count": 46,
        "bytes": 86_200_000,
        "faststart": true, "hero_frame_bytes": 61_440}]}

Bitrate band resolution (first hit wins; every finding names its ``source``)
----------------------------------------------------------------------------
1. the clip's own ``bitrate_band_mbps`` (a ``[floor, ceiling]`` pair)
2. the profile's ``bitrate_band_mbps[<class>]``
3. the manifest's ``defaults.bitrate_band_mbps[<class>]``
4. the built-in ``LADDER``

Keyframe-cap resolution: clip ``keyframe_max_s`` > profile ``keyframe_max_s`` >
manifest ``defaults.keyframe_max_s`` > built-in 2.0 s.

A band is **inclusive** at both ends: landing exactly on the ceiling or the
floor is on budget and stays silent. Deliberate divergence from
``og_image_budget.py``'s G2 strictly-under law, and consistent with W192.

Laws
----
K1 ``keyframe_interval_over_cap``  — declared interval over the resolved cap.
                                     Scrub latency = up to one whole GOP.
K2 ``keyframe_count_short``        — ``keyframe_count`` below what the declared
                                     interval implies, so the interval on paper
                                     is not the interval on disk.
K3 ``bitrate_over_ceiling``        — total bitrate over the band ceiling.
K4 ``bitrate_under_floor``         — total bitrate under the band floor: the
                                     encoder threw away detail it was paid for.
K5 ``declared_bytes_mismatch``     — ``bytes * 8 / duration_s`` disagrees with
                                     the declared bitrate by more than the
                                     tolerance, so one of the two is wrong.
K6 ``hero_frame_not_faststart``    — ``faststart`` false on a progressive MP4:
                                     moov at the end, whole file before start.
K7 ``hero_frame_unmeasured``       — no ``hero_frame_bytes``: the first painted
                                     frame has no evidence behind it.
K8 ``off_the_bitrate_ladder``      — missing/zero dimensions, a long edge past
                                     4K, or ``fps`` past 60: no band resolves.
K9 ``duration_out_of_profile_band``— ``duration_s`` outside the profile's band,
                                     so the budget applied was not the profile's.
K10 ``profile_unknown``            — the clip names a profile that is neither
                                     built-in nor manifest-resolvable, so no
                                     duration band applies and K9 cannot fire.
E0 ``entry_incomplete``            — a clip that is not an object, or missing a
                                     required key, or non-numeric where numeric.
A1 ``keyframe_interval_near_cap``  — ADVISORY (rc-neutral): interval >= 80% of
                                     the resolved cap but not over it.
A2 ``bitrate_near_ceiling``        — ADVISORY (rc-neutral): total >= 90% of the
                                     resolved ceiling but not over it.
A3 ``gop_not_frame_aligned``       — ADVISORY (rc-neutral): ``interval_s * fps``
                                     is not a whole number of frames, so keyframes
                                     land mid-frame and the real interval drifts.
A4 ``audio_bitrate_dominant``      — ADVISORY (rc-neutral): audio over 25% of the
                                     total bitrate — a muted autoplay explainer
                                     pays for audio it never plays.
A5 ``hero_frame_oversized``        — ADVISORY (rc-neutral): the poster frame is
                                     over 25% of the whole clip's bytes.
A6 ``video_shared_across_profiles``— ADVISORY (rc-neutral): the same clip id
                                     declared under two profiles, so one of the
                                     two budgets is not the one being applied.
R0                                 — IO/parse fail-closed: manifest missing, bad
                                     JSON, top level not an object, or ``videos``
                                     not a list -> rc 1.

Exit codes: 0 clean (advisories never change rc) · 2 findings · 1 usage/IO error.
This is the lane's dominant convention (``route_weight_budget.py`` W192,
``check_reduced_motion.py`` W191); ``og_image_budget.py`` (W353) uses 0/1/2.

Grounding (search_hub web + fetch-url, 2026-12-23)
--------------------------------------------------
- videosdk.live/blog/what-is-a-keyframe — "Keyframes are the only frames a
  decoder can enter a stream at, which turns their spacing into a configuration
  decision rather than an encoder detail"; "A player can only begin decoding,
  seek, or switch rendition at one of those openings, so GOP length sets the
  granularity of all three." RFC 6184 defines the IDR picture as resetting the
  decoding process; RFC 8216 §3 wants an IDR in every H.264 media segment.
  Platform table: Apple HLS Authoring Spec item 1.13 "every 2 seconds (SHOULD)"
  (item 7.5: target durations 6 s); YouTube Live "2 seconds recommended, do not
  exceed 4"; Amazon IVS "2 seconds, or 1 for lower latency; avoid above 5" —
  above 5 s IVS "can no longer guarantee every playback segment begins with a
  keyframe"; Cloudflare Stream Live "2 to 8 seconds; 2 to 4 for Low-Latency HLS".
  The source's own conclusion: "Two seconds satisfies all four." The authority
  for DEFAULT_KEYFRAME_MAX_S and for K1/A1.
- videoconverterfactory.com/tips/video-bitrate-for-4k — the recommended ladder:
  720p (1280x720) 2.5-5 Mbps at 30fps and 4-7.5 Mbps at 60fps; 1080p
  (1920x1080) 5-8 Mbps at 30fps and 8-12 Mbps at 60fps; 4K (3840x2160) 35-80
  and 53-100. "YouTube recommends 5 Mbps for 720p SDR at standard frame rates,
  8 Mbps for 1080p, and 35-45 Mbps for 4K." Also "a higher frame rate means more
  frames per second, so the encoder needs more data" — the authority for the
  fps row split and for LADDER.
- mpegflow.com/topics/containers/mp4-faststart — "Default ffmpeg output: moov at
  the END of the file"; "If moov is at the end: player has to download the entire
  mdat (essentially the whole file) before reaching moov"; with faststart the
  moov is "typically 0.1-1% of total file" and "playback starts within ~1-2
  seconds of page load". "For progressive HTTP streaming ... faststart is
  essentially mandatory." The authority for K6 and for the hero-frame framing.
- gcore.com/blog/how-we-lowered-the-bitrate-for-live-and-vod-streaming-by-32-5 —
  per-title/per-class encoding lowered bitrate 32.5% without a quality loss.
  The reason a band has a FLOOR as well as a ceiling (K4): an under-encoded clip
  is as wrong as an over-encoded one.

Usage::

    python3 tools/keyframe_bitrate_budget.py --manifest tools/keyframe_bitrate_budget_example.json
    python3 tools/keyframe_bitrate_budget.py --manifest M.json --json
    python3 tools/keyframe_bitrate_budget.py --manifest M.json --md
    #   writes reports/keyframe-bitrate-budget-audit.{md,json}
    python3 tools/keyframe_bitrate_budget.py --manifest M.json --quiet
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/keyframe-bitrate-budget/v1"

# ---------------------------------------------------------------------------
# Budgets. Grounded in the citations above; every one is overridable by the
# manifest, because the budget a team writes down beats the lane default.
# ---------------------------------------------------------------------------

# Resolution class -> {fps band: (floor Mbps, ceiling Mbps)}.
# Keyed by the LONG edge of the frame, so portrait and landscape both classify.
LADDER: Dict[str, Dict[str, Tuple[float, float]]] = {
    "720p": {"fps30": (2.5, 5.0), "fps60": (4.0, 7.5)},
    "1080p": {"fps30": (5.0, 8.0), "fps60": (8.0, 12.0)},
    "4k": {"fps30": (35.0, 80.0), "fps60": (53.0, 100.0)},
}
CLASSES: Tuple[str, ...] = ("720p", "1080p", "4k")
LONG_EDGE_MAX: Dict[str, int] = {"720p": 1280, "1080p": 1920, "4k": 3840}

DEFAULT_KEYFRAME_MAX_S = 2.0   # Apple 1.13 / YouTube / IVS / Cloudflare consensus
NEAR_KEYFRAME_RATIO = 0.80     # A1 advisory threshold
NEAR_BITRATE_RATIO = 0.90      # A2 advisory threshold
BYTES_TOLERANCE_PCT = 5.0      # K5: declared bytes vs declared bitrate
AUDIO_SHARE_MAX_PCT = 25.0     # A4 advisory threshold
HERO_FRAME_SHARE_MAX_PCT = 25.0  # A5 advisory threshold

# The two profiles the overhaul actually ships. A profile supplies a duration
# band (K9) and a keyframe cap; the bitrate band comes from the resolution
# class, so a 1080p explainer is not held to a 720p budget.
PROFILES: Dict[str, Dict[str, Any]] = {
    "showcase-90s": {"band_s": (60.0, 120.0), "keyframe_max_s": DEFAULT_KEYFRAME_MAX_S},
    "explainer-30s": {"band_s": (15.0, 45.0), "keyframe_max_s": DEFAULT_KEYFRAME_MAX_S},
}

VIDEO_REQUIRED = ("id", "path", "profile", "duration_s", "width", "height",
                  "fps", "video_bitrate_bps", "keyframe_interval_s", "faststart")


# ---------------------------------------------------------------------------
# Formatting helpers (same contract as route_weight_budget.py)
# ---------------------------------------------------------------------------
def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _num_or_none(v: Any) -> Optional[float]:
    """A declared number, or None when the key is absent/blank/non-numeric."""
    if v is None:
        return None
    if _is_num(v):
        return float(v)
    if isinstance(v, str) and v.strip():
        try:
            return float(v.strip())
        except ValueError:
            return None
    return None


def _fmt_bytes(n: float) -> str:
    """Human bytes, deterministic, no locale, no clock."""
    if n < 1024:
        return f"{int(n)} B"
    for unit in ("KiB", "MiB", "GiB"):
        n /= 1024.0
        if n < 1024.0 or unit == "GiB":
            return f"{_num(n)} {unit}"
    return f"{_num(n)} GiB"


def _num(v: float, signed: bool = False) -> str:
    """A number with NO exponent notation.

    ``%g`` renders 1476659 as ``1.47666e+06``, which reads like a bug in a
    report about bytes. Integral values print bare; anything else gets one
    decimal place.
    """
    if v == int(v):
        return f"{int(v):,}" if abs(v) >= 10_000 else str(int(v))
    return f"{v:+,.1f}" if signed else f"{v:,.1f}"


def _fmt_mbps(v: float) -> str:
    """Mbps with one decimal — the unit every cited source uses."""
    return f"{v:.2f} Mbps" if v < 10.0 else f"{v:.1f} Mbps"


def _cell(v: Any) -> str:
    """One GFM table cell: collapse whitespace, then escape the pipe.

    W191/W192 lesson — a value that spanned source lines split the row in two,
    and a literal ``|`` inside a cell ends the cell early even inside a code
    span.
    """
    s = " ".join(str(v).split())
    return s.replace("|", "\\|")


# ---------------------------------------------------------------------------
# Resolution
# ---------------------------------------------------------------------------
def _res_class(width: Any, height: Any) -> Optional[str]:
    """Resolution class from the LONG edge, or None when it is off the ladder."""
    w = _num_or_none(width)
    h = _num_or_none(height)
    if w is None or h is None or w <= 0 or h <= 0:
        return None
    long_edge = max(w, h)
    for cls in CLASSES:
        if long_edge <= LONG_EDGE_MAX[cls]:
            return cls
    return None


def _fps_band(fps: Any) -> Optional[str]:
    f = _num_or_none(fps)
    if f is None or f <= 0:
        return None
    if f <= 30.0:
        return "fps30"
    if f <= 60.0:
        return "fps60"
    return None


def _band_pair(v: Any) -> Optional[Tuple[float, float]]:
    """A ``[floor, ceiling]`` Mbps pair, or None when it is not one."""
    if not isinstance(v, (list, tuple)) or len(v) != 2:
        return None
    if not _is_num(v[0]) or not _is_num(v[1]):
        return None
    lo, hi = float(v[0]), float(v[1])
    if lo <= 0 or hi < lo:
        return None
    return (lo, hi)


def _lookup_pair(container: Any, key: str) -> Optional[Tuple[float, float]]:
    """``container[key]`` as a band pair, when container is a mapping."""
    if isinstance(container, dict):
        return _band_pair(container.get(key))
    return None


def _resolve_bitrate_band(video: Dict[str, Any], profile: Dict[str, Any],
                          manifest: Dict[str, Any], cls: Optional[str],
                          band: Optional[str]) -> Dict[str, Any]:
    """Return {"floor_mbps": float, "ceiling_mbps": float, "source": str}."""
    own = _band_pair(video.get("bitrate_band_mbps"))
    if own is not None:
        return {"floor_mbps": own[0], "ceiling_mbps": own[1],
                "source": "clip bitrate_band_mbps"}
    if cls is not None and band is not None:
        prof = _lookup_pair(profile.get("band_ov"), cls)
        if prof is not None:
            return {"floor_mbps": prof[0], "ceiling_mbps": prof[1],
                    "source": f"profile bitrate_band_mbps.{cls}"}
        defs = _lookup_pair((manifest.get("defaults") or {}).get(
            "bitrate_band_mbps"), cls)
        if defs is not None:
            return {"floor_mbps": defs[0], "ceiling_mbps": defs[1],
                    "source": f"defaults.bitrate_band_mbps.{cls}"}
        row = LADDER[cls][band]
        return {"floor_mbps": row[0], "ceiling_mbps": row[1],
                "source": f"builtin LADDER.{cls}.{band}"}
    return {"floor_mbps": 0.0, "ceiling_mbps": 0.0, "source": "unresolved"}


def _resolve_keyframe_cap(video: Dict[str, Any], profile: Dict[str, Any],
                          manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Return {"max_s": float, "source": str} for the GOP cap in force."""
    own = _num_or_none(video.get("keyframe_max_s"))
    if own is not None and own > 0:
        return {"max_s": own, "source": "clip keyframe_max_s"}
    prof = _num_or_none(profile.get("keyframe_max_s"))
    if prof is not None and prof > 0:
        return {"max_s": prof, "source": "profile keyframe_max_s"}
    d = manifest.get("defaults")
    defs = _num_or_none(d.get("keyframe_max_s") if isinstance(d, dict) else None)
    if defs is not None and defs > 0:
        return {"max_s": defs, "source": "defaults.keyframe_max_s"}
    return {"max_s": DEFAULT_KEYFRAME_MAX_S, "source": "builtin DEFAULT_KEYFRAME_MAX_S"}


def _as_dict(v: Any) -> Dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _resolve_profile(video: Dict[str, Any], manifest: Dict[str, Any]) -> Dict[str, Any]:
    """The profile block in force for a clip.

    A profile is either built-in (PROFILES) or DECLARED by the manifest's
    ``profiles`` block — the manifest may add profiles, not only override them.
    An override wins over the built-in for the same profile id. When neither
    source has the id, nothing resolves (``known`` False) and K10 names it.
    """
    pid = video.get("profile")
    override = _as_dict(_as_dict(manifest.get("profiles")).get(pid))
    builtin = PROFILES.get(pid) if isinstance(pid, str) else None
    if builtin is None and not override:
        # An unresolvable profile is a defect, not a silent pass: the clip then
        # gets no duration band (K9 cannot fire) and only the default cap.
        return {"id": pid, "known": False, "band_s": None,
                "keyframe_max_s": None, "band_ov": None}
    band_s = builtin["band_s"] if builtin is not None else None
    kf = builtin["keyframe_max_s"] if builtin is not None else None
    own_band = _band_pair(override.get("band_s"))
    if own_band is not None:
        band_s = own_band
    own_kf = _num_or_none(override.get("keyframe_max_s"))
    if own_kf is not None and own_kf > 0:
        kf = own_kf
    band_ov = _as_dict(override.get("bitrate_band_mbps")) or None
    return {"id": pid, "known": True, "band_s": band_s, "keyframe_max_s": kf,
            "band_ov": band_ov}


def _merged_defaults(manifest: Dict[str, Any]) -> Dict[str, Any]:
    """The caps actually in force, for the report header."""
    defs = _as_dict(manifest.get("defaults"))
    kf = _num_or_none(defs.get("keyframe_max_s"))
    bands: Dict[str, Dict[str, Any]] = {}
    for cls in CLASSES:
        for fb in ("fps30", "fps60"):
            row = LADDER[cls][fb]
            # a per-fps-row override wins over a per-class override
            override = (_lookup_pair(_as_dict(defs.get("bitrate_band_mbps")),
                                     f"{cls}.{fb}")
                        or _lookup_pair(defs.get("bitrate_band_mbps"), cls))
            chosen = override if override is not None else row
            bands[f"{cls}/{fb}"] = {
                "floor_mbps": chosen[0], "ceiling_mbps": chosen[1],
                "source": "defaults" if override is not None else "builtin"}
    return {"keyframe_max_s": kf if (kf is not None and kf > 0)
            else DEFAULT_KEYFRAME_MAX_S,
            "keyframe_source": "defaults" if (kf is not None and kf > 0)
            else "builtin",
            "bitrate_bands": bands,
            "profiles": {p: {"band_s": list(PROFILES[p]["band_s"]),
                             "keyframe_max_s": PROFILES[p]["keyframe_max_s"]}
                         for p in sorted(PROFILES)}}


# ---------------------------------------------------------------------------
# Audit
# ---------------------------------------------------------------------------
def audit_manifest(manifest: Dict[str, Any]) -> Dict[str, Any]:
    videos = manifest.get("videos")
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []

    def add(bucket: List[Dict[str, Any]], vid: str, law: str, kind: str,
            detail: str) -> None:
        bucket.append({"video": vid, "law": law, "kind": kind, "detail": detail})

    if not isinstance(videos, list):
        return {"schema": SCHEMA, "videos_seen": 0, "videos": [],
                "findings": [], "advisories": [], "finding_kinds": {},
                "bands_in_use": _merged_defaults(manifest),
                "error": "videos is not a list" if videos is not None
                else "manifest has no videos list"}

    videos_seen = 0
    video_rows: List[Dict[str, Any]] = []
    id_owner: Dict[str, List[str]] = {}

    for i, video in enumerate(videos):
        vid = f"videos[{i}]"
        if not isinstance(video, dict):
            add(findings, vid, "E0", "entry_incomplete",
                "entry is not an object")
            continue
        raw_id = video.get("id")
        if isinstance(raw_id, str) and raw_id.strip():
            vid = raw_id.strip()
        missing = [k for k in VIDEO_REQUIRED if k not in video]

        dur = _num_or_none(video.get("duration_s"))
        fps = _num_or_none(video.get("fps"))
        w = _num_or_none(video.get("width"))
        h = _num_or_none(video.get("height"))
        vbr = _num_or_none(video.get("video_bitrate_bps"))
        abr = _num_or_none(video.get("audio_bitrate_bps")) or 0.0
        kf_interval = _num_or_none(video.get("keyframe_interval_s"))
        kf_count = _num_or_none(video.get("keyframe_count"))
        total_bytes = _num_or_none(video.get("bytes"))
        hero_bytes = _num_or_none(video.get("hero_frame_bytes"))
        faststart = video.get("faststart")
        if not isinstance(faststart, bool):
            faststart = None

        bad = [n for n, v in (("duration_s", dur), ("fps", fps),
                              ("width", w), ("height", h),
                              ("video_bitrate_bps", vbr),
                              ("keyframe_interval_s", kf_interval))
               if v is None]
        if missing or bad:
            # One E0 per entry, naming EVERY reason it could not be read: the
            # required keys that are absent, and the numeric keys that are
            # present but not numeric. Two findings for one unreadable row is
            # noise, and the detail is where the fixer looks.
            reasons = []
            if missing:
                reasons.append("missing required key(s): "
                               + ", ".join(sorted(missing)))
            if bad:
                reasons.append("non-numeric or absent: " + ", ".join(sorted(bad)))
            add(findings, vid, "E0", "entry_incomplete", "; ".join(reasons))
            video_rows.append({"id": vid, "profile": str(video.get("profile") or "—"),
                               "dur_s": dur, "class": "—", "band": "—", "fps": fps,
                               "total_mbps": None, "floor_mbps": None,
                               "ceiling_mbps": None, "band_source": "—",
                               "kf_interval_s": kf_interval, "kf_cap_s": None,
                               "kf_cap_source": "—", "kf_expected": None,
                               "kf_declared": kf_count, "faststart": faststart,
                               "hero_bytes": hero_bytes, "bytes": total_bytes,
                               "codec": video.get("codec"),
                               "audio_mbps": abr / 1_000_000.0})
            continue

        videos_seen += 1
        prof = _resolve_profile(video, manifest)
        pid = str(prof["id"])
        id_owner.setdefault(vid, []).append(pid)

        cls = _res_class(w, h)
        band = _fps_band(fps)
        if cls is None or band is None:
            add(findings, vid, "K8", "off_the_bitrate_ladder",
                f"{_num(w)}x{_num(h)} @ {_num(fps)}fps is off the ladder "
                "(long edge must be <= 3840 and fps must be in (0, 60]), so no "
                "bitrate band resolves")
        total_bps = vbr + abr
        total_mbps = total_bps / 1_000_000.0
        video_mbps = vbr / 1_000_000.0
        audio_mbps = abr / 1_000_000.0

        kf = _resolve_keyframe_cap(video, prof, manifest)
        cap_s = kf["max_s"]

        # -- K1 scrub latency: the GOP is the worst case ---------------------
        if kf_interval > cap_s:
            add(findings, vid, "K1", "keyframe_interval_over_cap",
                f"keyframe interval {_num(kf_interval)}s exceeds the cap "
                f"{_num(cap_s)}s ({kf['source']}); a visitor who drags the "
                "timeline can wait up to one whole GOP for the next IDR")

        # -- K2 the declared interval is not the encoded interval ------------
        expected_kf = None
        if kf_interval > 0:
            expected_kf = int(dur // kf_interval)
            if kf_count is not None and kf_count < expected_kf:
                real = (dur / kf_count) if kf_count > 0 else float("inf")
                add(findings, vid, "K2", "keyframe_count_short",
                    f"declared {int(kf_count)} keyframes for {_num(dur)}s at a "
                    f"{_num(kf_interval)}s interval implies >= {expected_kf}; "
                    f"the real average interval is {_num(real)}s")

        # -- K3 / K4 the bitrate band ----------------------------------------
        br = _resolve_bitrate_band(video, prof, manifest, cls, band)
        floor_mbps, ceiling_mbps = br["floor_mbps"], br["ceiling_mbps"]
        over = under = False
        if cls is not None and band is not None:
            if total_mbps > ceiling_mbps:
                over = True
                add(findings, vid, "K3", "bitrate_over_ceiling",
                    f"total bitrate {_fmt_mbps(total_mbps)} exceeds the "
                    f"{_fmt_mbps(ceiling_mbps)} ceiling for "
                    f"{cls}/{band} ({br['source']}); {_num(total_bytes or 0)} B "
                    "of file for a page that streams it")
            elif total_mbps < floor_mbps:
                under = True
                add(findings, vid, "K4", "bitrate_under_floor",
                    f"total bitrate {_fmt_mbps(total_mbps)} is under the "
                    f"{_fmt_mbps(floor_mbps)} floor for {cls}/{band} "
                    f"({br['source']}); detail is being thrown away the encoder "
                    "was paid for")

        # -- K5 bytes vs bitrate ---------------------------------------------
        if total_bytes is not None and dur > 0:
            implied = total_bytes * 8.0 / dur / 1_000_000.0
            if total_mbps > 0:
                rel = abs(implied - total_mbps) / total_mbps * 100.0
                if rel > BYTES_TOLERANCE_PCT:
                    add(findings, vid, "K5", "declared_bytes_mismatch",
                        f"bytes*8/duration implies {_fmt_mbps(implied)} but the "
                        f"declared bitrate is {_fmt_mbps(total_mbps)} "
                        f"({rel:.1f}% apart, tolerance "
                        f"{_num(BYTES_TOLERANCE_PCT)}%); one of the two is wrong")

        # -- K6 / K7 the hero frame ------------------------------------------
        if faststart is False:
            add(findings, vid, "K6", "hero_frame_not_faststart",
                "faststart is false: on a progressive MP4 the moov atom sits at "
                "the END of the file, so the player must receive all of mdat "
                "before the first frame can be painted")
        if hero_bytes is None:
            add(findings, vid, "K7", "hero_frame_unmeasured",
                "no hero_frame_bytes declared: the first painted frame has no "
                "measurement behind it")

        # -- K9 the profile's own duration band ------------------------------
        if prof["band_s"] is not None:
            lo, hi = prof["band_s"]
            if dur < lo or dur > hi:
                add(findings, vid, "K9", "duration_out_of_profile_band",
                    f"{_num(dur)}s is outside the {pid} band "
                    f"[{_num(lo)}s, {_num(hi)}s]; the budget applied is not the "
                    "profile's")

        # -- K10 the profile itself does not resolve --------------------------
        if not prof["known"] and "profile" not in missing:
            add(findings, vid, "K10", "profile_unknown",
                f"profile {pid!r} is neither a built-in profile "
                f"({', '.join(sorted(PROFILES))}) nor resolvable from the "
                "manifest, so no duration band applies and K9 cannot fire")

        # -- advisories ------------------------------------------------------
        if kf_interval > 0 and kf_interval <= cap_s \
                and kf_interval >= cap_s * NEAR_KEYFRAME_RATIO:
            add(advisories, vid, "A1", "keyframe_interval_near_cap",
                f"keyframe interval {_num(kf_interval)}s is "
                f"{kf_interval / cap_s * 100.0:.0f}% of the {_num(cap_s)}s cap "
                f"({kf['source']}) — one more I-frame and it is over")
        if ceiling_mbps > 0 and not under \
                and total_mbps <= ceiling_mbps \
                and total_mbps >= ceiling_mbps * NEAR_BITRATE_RATIO:
            add(advisories, vid, "A2", "bitrate_near_ceiling",
                f"total bitrate {_fmt_mbps(total_mbps)} is "
                f"{total_mbps / ceiling_mbps * 100.0:.0f}% of the "
                f"{_fmt_mbps(ceiling_mbps)} ceiling ({br['source']})")
        if fps > 0 and kf_interval > 0:
            frames = kf_interval * fps
            if abs(frames - round(frames)) > 1e-6:
                add(advisories, vid, "A3", "gop_not_frame_aligned",
                    f"{_num(kf_interval)}s x {_num(fps)}fps = {_num(frames)} "
                    "frames, not a whole number, so keyframes land mid-frame and "
                    "the real interval drifts")
        if total_mbps > 0 and audio_mbps / total_mbps * 100.0 > AUDIO_SHARE_MAX_PCT:
            add(advisories, vid, "A4", "audio_bitrate_dominant",
                f"audio is {_fmt_mbps(audio_mbps)} of "
                f"{_fmt_mbps(total_mbps)} total "
                f"({audio_mbps / total_mbps * 100.0:.1f}%, threshold "
                f"{_num(AUDIO_SHARE_MAX_PCT)}%) — a muted autoplay explainer "
                "pays for audio it never plays")
        if hero_bytes is not None and total_bytes and total_bytes > 0 \
                and hero_bytes / total_bytes * 100.0 > HERO_FRAME_SHARE_MAX_PCT:
            add(advisories, vid, "A5", "hero_frame_oversized",
                f"hero frame is {_fmt_bytes(hero_bytes)} of "
                f"{_fmt_bytes(total_bytes)} "
                f"({hero_bytes / total_bytes * 100.0:.1f}%, threshold "
                f"{_num(HERO_FRAME_SHARE_MAX_PCT)}%)")

        video_rows.append({
            "id": vid, "profile": pid, "dur_s": dur, "class": cls or "—",
            "band": band or "—", "fps": fps, "total_mbps": total_mbps,
            "video_mbps": video_mbps, "audio_mbps": audio_mbps,
            "floor_mbps": floor_mbps, "ceiling_mbps": ceiling_mbps,
            "band_source": br["source"],
            "over_ceiling": over, "under_floor": under,
            "kf_interval_s": kf_interval, "kf_cap_s": cap_s,
            "kf_cap_source": kf["source"],
            "kf_over_cap": kf_interval > cap_s,
            "kf_expected": expected_kf, "kf_declared": kf_count,
            "faststart": faststart, "hero_bytes": hero_bytes,
            "bytes": total_bytes, "codec": video.get("codec"),
            "implied_mbps": (total_bytes * 8.0 / dur / 1_000_000.0)
            if (total_bytes is not None and dur > 0) else None,
        })

    # -- A6 the same clip weighed twice --------------------------------------
    for cid, owners in sorted(id_owner.items()):
        uniq = sorted(set(owners))
        if len(uniq) > 1:
            add(advisories, cid, "A6", "video_shared_across_profiles",
                f"clip {cid} is declared under {len(uniq)} profiles "
                f"({', '.join(uniq)}); one of the two budgets is not the one "
                "being applied")

    findings.sort(key=lambda f: (f["video"], f["law"], f["kind"], f["detail"]))
    advisories.sort(key=lambda a: (a["video"], a["law"], a["kind"], a["detail"]))
    kind_counts: Dict[str, int] = {}
    for f in findings:
        kind_counts[f["kind"]] = kind_counts.get(f["kind"], 0) + 1
    return {"schema": SCHEMA, "videos_seen": videos_seen,
            "videos_declared": len(videos), "videos": video_rows,
            "findings": findings, "advisories": advisories,
            "finding_kinds": dict(sorted(kind_counts.items())),
            "bands_in_use": _merged_defaults(manifest),
            "error": None}


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------
def _render_md(report: Dict[str, Any], manifest_path: str) -> str:
    r = report
    lines = [
        "# Hero-frame bitrate & GOP keyframe audit (W193)",
        "",
        f"- schema: `{r['schema']}`",
        f"- manifest: `{manifest_path}`",
        f"- clips checked: {r['videos_seen']} of {r['videos_declared']} declared",
        f"- **findings: {len(r['findings'])}**"
        + (f" ({', '.join(f'{k} x{v}' for k, v in r['finding_kinds'].items())})"
           if r["finding_kinds"] else ""),
        f"- advisories (rc-neutral): {len(r['advisories'])}",
        "",
        "A keyframe is the only frame a decoder can enter at, so the distance "
        "between keyframes is the worst case a visitor waits when scrubbing. "
        "A band is inclusive at both ends. Resolution chain for a band: clip "
        "`bitrate_band_mbps` > profile > manifest `defaults` > built-in LADDER; "
        "for the cap: clip `keyframe_max_s` > profile > `defaults.keyframe_max_s` "
        "> built-in 2 s.",
        "",
        "## Caps in force",
        "",
        f"- keyframe cap (default): **{_num(r['bands_in_use']['keyframe_max_s'])} s** "
        f"({r['bands_in_use']['keyframe_source']})",
        "",
        "| profile | duration band (s) | keyframe cap (s) |",
        "|---|---|---|",
    ]
    for pid, p in sorted(r["bands_in_use"]["profiles"].items()):
        lo, hi = p["band_s"]
        lines.append(f"| `{_cell(pid)}` | {_num(lo)} – {_num(hi)} | "
                     f"{_num(p['keyframe_max_s'])} |")
    lines += [
        "",
        "## Bitrate ladder (Mbps)",
        "",
        "| class / fps band | floor | ceiling | source |",
        "|---|---|---|---|",
    ]
    for key in sorted(r["bands_in_use"]["bitrate_bands"]):
        b = r["bands_in_use"]["bitrate_bands"][key]
        lines.append(f"| `{_cell(key)}` | {_num(b['floor_mbps'])} | "
                     f"{_num(b['ceiling_mbps'])} | {_cell(b['source'])} |")
    lines += [
        "",
        "## Clips",
        "",
    ]
    hdr = ["clip", "profile", "dur (s)", "class", "fps", "total", "band",
           "verdict", "GOP (s)", "cap", "verdict", "keyframes", "faststart",
           "hero frame"]
    lines += ["| " + " | ".join(hdr) + " |",
              "|" + "|".join(["---"] * len(hdr)) + "|"]
    for v in r["videos"]:
        if v["total_mbps"] is None:
            lines.append("| " + " | ".join([
                f"`{_cell(v['id'])}`", _cell(v["profile"]), "—", "—", "—", "—",
                "—", "E0", "—", "—", "—", "—", "—", "—"]) + " |")
            continue
        verdict = ("**over**" if v["over_ceiling"]
                   else "**under**" if v["under_floor"] else "ok")
        gop_verdict = "**over**" if v["kf_over_cap"] else "ok"
        kf_txt = ("—" if v["kf_declared"] is None
                  else f"{_num(v['kf_declared'])} / {_num(v['kf_expected'])}")
        hero = "—" if v["hero_bytes"] is None else _fmt_bytes(v["hero_bytes"])
        fs = "—" if v["faststart"] is None else ("yes" if v["faststart"] else "**no**")
        lines.append("| " + " | ".join([
            f"`{_cell(v['id'])}`", _cell(v["profile"]),
            _num(v["dur_s"]), _cell(v["class"]), _num(v["fps"]),
            _cell(_fmt_mbps(v["total_mbps"])),
            _cell(f"{_num(v['floor_mbps'])}–{_num(v['ceiling_mbps'])}"),
            verdict,
            _num(v["kf_interval_s"]), _num(v["kf_cap_s"]), gop_verdict,
            kf_txt, fs, _cell(hero)]) + " |")
    lines += [
        "",
        "`keyframes` is declared / expected (`duration // interval`). "
        "`verdict` for bitrate compares total (video + audio) Mbps against the "
        "resolved band. `—` marks a clip E0 could not read.",
        "",
        "## Findings",
        "",
    ]
    if r["findings"]:
        lines += ["| clip | law | kind | detail |", "|---|---|---|---|"]
        for f in r["findings"]:
            lines.append(f"| `{_cell(f['video'])}` | {f['law']} | "
                         f"`{f['kind']}` | {_cell(f['detail'])} |")
    else:
        lines.append("_No findings._")
    if r["advisories"]:
        lines += ["", "## Advisories (rc-neutral)", ""]
        for a in r["advisories"]:
            lines.append(f"- `{_cell(a['video'])}` [{a['law']}] {a['kind']}: "
                         f"{_cell(a['detail'])}")
    return "\n".join(lines) + "\n"


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manifest", required=True,
                    help="path to the keyframe/bitrate manifest JSON")
    ap.add_argument("--json", action="store_true",
                    help="print the machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="emit reports/keyframe-bitrate-budget-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)

    mpath = Path(args.manifest)
    if not mpath.is_file():
        print(f"keyframe-bitrate-budget: manifest not found: {mpath}",
              file=sys.stderr)
        return 1
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        print(f"keyframe-bitrate-budget: bad manifest: {exc}", file=sys.stderr)
        return 1
    if not isinstance(manifest, dict):
        print("keyframe-bitrate-budget: manifest top level is not an object",
              file=sys.stderr)
        return 1

    report = audit_manifest(manifest)
    if report["error"]:
        print(f"keyframe-bitrate-budget: {report['error']}", file=sys.stderr)
        return 1

    if args.md:
        out = REPO / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "keyframe-bitrate-budget-audit.md").write_text(
            _render_md(report, str(mpath)), encoding="utf-8")
        (out / "keyframe-bitrate-budget-audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(f"clips={report['videos_seen']} "
              f"findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])}")
        for v in report["videos"]:
            if v["total_mbps"] is None:
                print(f"  {v['id']}: E0 (unreadable)")
                continue
            band_txt = ("unresolved" if v["ceiling_mbps"] <= 0
                        else f"{_num(v['floor_mbps'])}-{_num(v['ceiling_mbps'])}")
            print(f"  {v['id']}: {_fmt_mbps(v['total_mbps'])} band "
                  f"{band_txt} "
                  f"{'OVER' if v['over_ceiling'] else 'UNDER' if v['under_floor'] else 'ok'}; "
                  f"GOP {_num(v['kf_interval_s'])}s cap {_num(v['kf_cap_s'])}s "
                  f"{'OVER' if v['kf_over_cap'] else 'ok'}")
        for f in report["findings"][:40]:
            print(f"  [{f['law']}] {f['video']} {f['kind']}: {f['detail']}")
        if len(report["findings"]) > 40:
            print(f"  ... {len(report['findings']) - 40} more")

    return 2 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())