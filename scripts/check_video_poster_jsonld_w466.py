#!/usr/bin/env python3
"""Site-wide VideoObject <-> file truth gate (Wave 466).

W1581 audits index.html + videos.html and its duration law keys only on
"30-Second Explainer" name strings — which is exactly how the hero's
PT1M30S declaration shipped against a 96.71s file. This gate closes the
gap with laws measured against the actual bytes on disk:

  L1 duration-vs-file: every VideoObject whose contentUrl is a local
     .mp4 must declare an ISO-8601 duration within 1.0s of the mp4's
     mvhd container duration (stdlib parse, no ffprobe dependency).
  L2 poster hygiene: thumbnailUrl must exist, be WebP <= 100 KiB, and
     its intrinsic aspect must match the paired video's aspect (catalog
     width/height when the video is in the videos.html catalog, else
     16:9) within 2% — a 832x480 H3 hook poster is legal, a 16:9 poster
     on a 5:3 clip is not.
  L3 uploadDate: every VideoObject uploadDate must be ISO-8601
     (date or datetime).
  L4 HTML budget: every site/**/*.html <= 90 KiB, except pages pinned
     by RELATIVE path in HTML_CAPS_KIB (W1581 keys by basename, so a
     subdir page silently inherits a root page's cap — the latent
     rag-attack-matrix collision).
  L5 mobile table scroll: every <table> preceded (<=400 chars) by a
     focusable .tw / .table-wrap scroll region.

Stdlib only, offline, no clock, no RNG. Exit 0 clean, 1 drift, 2 config.
"""
from __future__ import annotations

import json
import re
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = ROOT / "site"
BASE = "https://jonathonhendersonphd.com/"
POSTER_MAX_BYTES = 100 * 1024
BUDGET_KIB = 90
DURATION_TOL_S = 1.0
ASPECT_TOL = 0.02
UPLOAD_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:?\d{2})?)?$")
_TW_RE = re.compile(
    r"<div\s+class=[\"'][^\"']*\b(?:tw|table-wrap)\b[^\"']*[\"'][^>]*tabindex=[\"']0[\"'][^>]*role=[\"']region[\"']"
)
# Relative-path caps (KiB) for >90 KiB pages — W1581's basename-keyed
# caps, re-keyed so subdir pages cannot inherit a root page's allowance.
HTML_CAPS_KIB = {
    "index.html": 310,
    "videos.html": 215,
    "oss-tools-hub.html": 210,
    "jepa-vs-llm-eval-translation-matrix.html": 170,
    "playground.html": 160,
    "proof-matrix.html": 130,
    "recruiter-pack.html": 105,
    "case-studies/qwen4-3toad-mtp-cache-agent914.html": 110,
    "case-studies/streaming-voice-vision-taint-a11y-verification.html": 115,
    "case-studies/zero-flicker-viseme-motion-graph-avatar.html": 110,
}


def mp4_duration(path: Path) -> float | None:
    """Container duration from the first mvhd atom (stdlib only)."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    for m in re.finditer(rb"mvhd", data):
        st = m.end()
        if st >= len(data):
            continue
        ver = data[st - 4]
        try:
            if ver == 1:
                ts, = struct.unpack(">I", data[st + 24:st + 28])
                du, = struct.unpack(">Q", data[st + 28:st + 36])
            else:
                ts, = struct.unpack(">I", data[st + 12:st + 16])
                du, = struct.unpack(">I", data[st + 16:st + 20])
            return du / ts if ts else None
        except (struct.error, IndexError):
            continue
    return None


def webp_dims(path: Path) -> tuple[int, int] | None:
    """Intrinsic (w, h) from VP8X / VP8 / VP8L headers (stdlib only)."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if not data.startswith(b"RIFF") or data[8:12] != b"WEBP":
        return None
    i = 12
    while i + 8 <= len(data):
        tag = data[i:i + 4]
        ln = int.from_bytes(data[i + 4:i + 8], "little")
        body = data[i + 8:i + 8 + ln]
        if tag == b"VP8X" and len(body) >= 10:
            return (int.from_bytes(body[4:7], "little") + 1,
                    int.from_bytes(body[7:10], "little") + 1)
        if tag == b"VP8 " and len(body) >= 10:
            return (int.from_bytes(body[6:8], "little") & 0x3FFF,
                    int.from_bytes(body[8:10], "little") & 0x3FFF)
        if tag == b"VP8L" and len(body) >= 5:
            bits = int.from_bytes(body[1:5], "little")
            return (1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF))
        i += 8 + ln + (ln & 1)
    return None


def iso_duration_s(value: str) -> float | None:
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", value or "")
    if not m or not any(m.groups()):
        return None
    return (float(m.group(1) or 0) * 3600 + float(m.group(2) or 0) * 60
            + float(m.group(3) or 0))


def _walk_video_objects(node, out):
    if isinstance(node, dict):
        if node.get("@type") == "VideoObject":
            out.append(node)
        for value in node.values():
            _walk_video_objects(value, out)
    elif isinstance(node, list):
        for value in node:
            _walk_video_objects(value, out)


def video_objects(html: str) -> list[dict]:
    out: list[dict] = []
    for match in re.finditer(
            r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            _walk_video_objects(json.loads(match.group(1)), out)
        except json.JSONDecodeError:
            pass
    return out


def _local(url: str) -> str | None:
    """Local site-relative path, or None when not BASE-qualified."""
    if url.startswith(BASE):
        return url[len(BASE):]
    return None


def _catalog_dims(site: Path) -> dict[str, tuple[int, int]]:
    """videos.html #videos-catalog mp4 -> (width, height) (ffprobe-pinned)."""
    videos = site / "videos.html"
    if not videos.is_file():
        return {}
    m = re.search(r'<script type="application/json" id="videos-catalog">(.*?)</script>',
                  videos.read_text(encoding="utf-8", errors="replace"), re.S)
    if not m:
        return {}
    try:
        entries = json.loads(m.group(1))
    except json.JSONDecodeError:
        return {}
    out = {}
    for entry in entries:
        if entry.get("mp4") and entry.get("width") and entry.get("height"):
            out[entry["mp4"]] = (int(entry["width"]), int(entry["height"]))
    return out


def check(site: Path = SITE) -> list[str]:
    issues: list[str] = []
    if not site.is_dir():
        return [f"site dir missing: {site}"]
    dims = _catalog_dims(site)
    for path in sorted(site.rglob("*.html")):
        rel = str(path.relative_to(site))
        html = path.read_text(encoding="utf-8", errors="replace")
        # L5 mobile table scroll
        for match in re.finditer(r"<table\b", html):
            if not _TW_RE.search(html[max(0, match.start() - 400):match.start()]):
                issues.append(f"{rel}: <table> not inside focusable .tw scroll region")
        # L1-L3 VideoObject <-> file truth
        for vo in video_objects(html):
            name = str(vo.get("name", "?"))[:50]
            ud = str(vo.get("uploadDate") or "")
            if not UPLOAD_RE.match(ud):
                issues.append(f"{rel}: uploadDate not ISO-8601: {ud!r} ({name})")
            cu = _local(str(vo.get("contentUrl") or ""))
            th = _local(str(vo.get("thumbnailUrl") or ""))
            if cu and cu.endswith(".mp4"):
                f = site / cu
                if not f.is_file():
                    issues.append(f"{rel}: contentUrl missing file {cu} ({name})")
                else:
                    declared = iso_duration_s(str(vo.get("duration") or ""))
                    actual = mp4_duration(f)
                    if declared is None:
                        issues.append(f"{rel}: duration not ISO-8601: {vo.get('duration')!r} ({name})")
                    elif actual is not None and abs(actual - declared) > DURATION_TOL_S:
                        issues.append(
                            f"{rel}: duration drift {cu}: declared {vo['duration']} "
                            f"vs file {actual:.2f}s ({name})")
                if th:
                    pf = site / th
                    if not pf.is_file():
                        issues.append(f"{rel}: thumbnailUrl missing file {th} ({name})")
                    elif not th.endswith(".webp"):
                        issues.append(f"{rel}: thumbnailUrl not WebP: {th} ({name})")
                    else:
                        if pf.stat().st_size > POSTER_MAX_BYTES:
                            issues.append(f"{rel}: poster {th} {pf.stat().st_size}B > {POSTER_MAX_BYTES}B ({name})")
                        wd = webp_dims(pf)
                        if wd is None:
                            issues.append(f"{rel}: poster unreadable WebP: {th} ({name})")
                        else:
                            exp = dims.get(cu) or (16, 9)
                            if abs((wd[0] / wd[1]) / (exp[0] / exp[1]) - 1) > ASPECT_TOL:
                                issues.append(
                                    f"{rel}: poster aspect {wd[0]}x{wd[1]} vs video "
                                    f"{exp[0]}x{exp[1]}: {th} ({name})")
        # L4 HTML budget, relative-path caps
        kib = path.stat().st_size // 1024
        if kib > BUDGET_KIB:
            cap = HTML_CAPS_KIB.get(rel)
            if cap is None:
                issues.append(f"{rel}: {kib} KiB over {BUDGET_KIB} KiB budget, not allowlisted")
            elif kib > cap:
                issues.append(f"{rel}: {kib} KiB over cap {cap} KiB")
    return issues


def main() -> int:
    issues = check()
    if issues:
        for issue in issues:
            print("DRIFT", issue)
        print(f"{len(issues)} issue(s)")
        return 1
    print("OK video poster/JSON-LD parity: duration-vs-file, poster aspect, "
          "uploadDate, table scroll, HTML budgets clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
