#!/usr/bin/env python3
"""Explainer poster / VideoObject / mobile-CWV gate (Wave 1581).

Audits the two explainer surfaces, stdlib only:

- index.html: every <video> carries poster + preload="none" +
  width/height + aspect-ratio (no CLS, no eager fetch); every poster
  is a VideoObject thumbnailUrl; every <table> sits inside a
  focusable .tw scroll region.
- videos.html: the #videos-catalog JSON and the nested VideoObject
  ItemList are 1:1 on contentUrl, with poster parity and ISO-8601
  duration within 1.0s of catalog duration_s; all posters are
  WebP <= 100 KiB and every referenced file exists.
- HTML budget: pages over the 90 KiB soft budget must be on the
  allowlist and under their recorded cap (growth guard, not a
  rewrite mandate). Exit 0 = clean, 1 = drift.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
BASE = "https://jonathonhendersonphd.com/"
BUDGET_KIB = 90
POSTER_MAX_BYTES = 100 * 1024
# Current >90 KiB pages with ~10% headroom caps (KiB).
HTML_CAPS_KIB = {
    "index.html": 310,
    "videos.html": 215,
    "oss-tools-hub.html": 210,
    "jepa-vs-llm-eval-translation-matrix.html": 170,
    "playground.html": 160,
    "proof-matrix.html": 130,
    "recruiter-pack.html": 105,
    # Case studies found by the W1031 rglob fix (was top-level glob only).
    "qwen4-3toad-mtp-cache-agent914.html": 110,
    "streaming-voice-vision-taint-a11y-verification.html": 115,
    "zero-flicker-viseme-motion-graph-avatar.html": 110,
}
REQUIRED_VO = ("name", "description", "thumbnailUrl", "contentUrl",
               "uploadDate", "duration")

# Wave 435: focusable scroll wrapper for tables — .tw or .table-wrap, either quote style.
_TW_RE = re.compile(r"<div\s+class=[\"'][^\"']*\b(?:tw|table-wrap)\b[^\"']*[\"'][^>]*tabindex=[\"']0[\"'][^>]*role=[\"']region[\"']")


def _local(url: str) -> str:
    return url[len(BASE):] if url.startswith(BASE) else url


def _walk_video_objects(node, out):
    if isinstance(node, dict):
        if node.get("@type") == "VideoObject":
            out.append(node)
        for value in node.values():
            _walk_video_objects(value, out)
    elif isinstance(node, list):
        for value in node:
            _walk_video_objects(value, out)


def _video_objects(html: str) -> list[dict]:
    out: list[dict] = []
    for match in re.finditer(
            r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            _walk_video_objects(json.loads(match.group(1)), out)
        except json.JSONDecodeError:
            pass
    return out


def _parse_duration(value: str):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?", value or "")
    if not m or not any(m.groups()):
        return None
    hours, minutes, seconds = m.groups()
    return float(hours or 0) * 3600 + float(minutes or 0) * 60 + float(seconds or 0)


def _check_video_object(site: Path, vo: dict, issues: list[str], label: str):
    for key in REQUIRED_VO:
        if not vo.get(key):
            issues.append(f"{label}: VideoObject missing {key}: {vo.get('name', '?')[:50]}")
    if vo.get("duration") and _parse_duration(vo["duration"]) is None:
        issues.append(f"{label}: bad duration {vo['duration']!r}")
    # Wave 435: "30-Second Explainer" titles must actually be 30s (+/-1s).
    if "30-Second Explainer" in str(vo.get("name", "")) and vo.get("duration"):
        secs = _parse_duration(vo["duration"])
        if secs is not None and abs(secs - 30.0) > 1.0:
            issues.append(f"{label}: 30-Second Explainer duration drift {vo['duration']} ({vo.get('name', '?')[:50]})")
    for key in ("thumbnailUrl", "contentUrl"):
        rel = _local(vo.get(key, ""))
        if rel and not (site / rel).is_file():
            issues.append(f"{label}: {key} missing file {rel}")
    thumb = _local(vo.get("thumbnailUrl", ""))
    if thumb.endswith(".webp") and (site / thumb).is_file():
        size = (site / thumb).stat().st_size
        if size > POSTER_MAX_BYTES:
            issues.append(f"{label}: poster {thumb} {size}B > {POSTER_MAX_BYTES}B")


def check(site: Path = SITE) -> list[str]:
    issues: list[str] = []
    index = site / "index.html"
    videos = site / "videos.html"
    if index.is_file():
        html = index.read_text(encoding="utf-8", errors="replace")
        vos = _video_objects(html)
        thumbs = {_local(v.get("thumbnailUrl", "")) for v in vos}
        for vo in vos:
            _check_video_object(site, vo, issues, "index.html")
        for tag in re.findall(r"<video\b[^>]*>", html):
            for attr in ('poster="', 'preload="none"', "width=", "height=",
                         "aspect-ratio"):
                if attr not in tag:
                    issues.append(f"index.html: <video> missing {attr}: {tag[:120]}")
            poster = re.search(r'poster="([^"]+)"', tag)
            if poster and poster.group(1) not in thumbs:
                issues.append(f"index.html: poster not a VideoObject thumbnail: {poster.group(1)}")
        for match in re.finditer(r"<table\b", html):
            window = html[max(0, match.start() - 400):match.start()]
            if not _TW_RE.search(window):
                issues.append("index.html: <table> not inside focusable .tw scroll region")
    if videos.is_file():
        html = videos.read_text(encoding="utf-8", errors="replace")
        vos = _video_objects(html)
        for vo in vos:
            _check_video_object(site, vo, issues, "videos.html")
        catalog_match = re.search(
            r'<script type="application/json" id="videos-catalog">(.*?)</script>',
            html, re.S)
        if not catalog_match:
            issues.append("videos.html: #videos-catalog JSON missing")
        else:
            try:
                catalog = json.loads(catalog_match.group(1))
            except json.JSONDecodeError as exc:
                issues.append(f"videos.html: catalog JSON invalid: {exc}")
                catalog = []
            by_mp4 = {entry.get("mp4"): entry for entry in catalog}
            vo_mp4s = {_local(v.get("contentUrl", "")) for v in vos}
            for entry in catalog:
                if entry.get("mp4") not in vo_mp4s:
                    issues.append(f"videos.html: catalog mp4 has no VideoObject: {entry.get('mp4')}")
                if not entry.get("poster", "").endswith(".webp"):
                    issues.append(f"videos.html: catalog poster not WebP: {entry.get('poster')}")
                if not entry.get("width") or not entry.get("height"):
                    issues.append(f"videos.html: catalog entry missing dimensions: {entry.get('slug')}")
                for key in ("poster", "mp4"):
                    if not (site / entry.get(key, "")).is_file():
                        issues.append(f"videos.html: catalog {key} missing file {entry.get(key)}")
            for vo in vos:
                entry = by_mp4.get(_local(vo.get("contentUrl", "")))
                if not entry:
                    continue
                if entry.get("poster") != _local(vo.get("thumbnailUrl", "")):
                    issues.append(f"videos.html: poster parity drift {entry.get('mp4')}")
                parsed = _parse_duration(vo.get("duration", ""))
                if parsed is not None and entry.get("duration_s") is not None \
                        and abs(parsed - entry["duration_s"]) > 1.0:
                    issues.append(
                        f"videos.html: duration drift {entry.get('mp4')}: "
                        f"JSON-LD {vo['duration']} vs catalog {entry['duration_s']}")
    # Site-wide (W1031): every static <video> (not data-js-managed, whose
    # poster is set by JS) needs a WebP poster <= 100 KiB on disk.
    for path in sorted(site.rglob("*.html")):
        html = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(site)
        for tag in re.findall(r"<video\b[^>]*>", html):
            if "data-js-managed" in tag:
                continue
            poster = re.search(r'poster="([^"]+)"', tag)
            if not poster:
                issues.append(f"{rel}: static <video> missing poster")
                continue
            if not poster.group(1).endswith(".webp"):
                issues.append(f"{rel}: poster not WebP: {poster.group(1)}")
            f = path.parent / poster.group(1)
            if not f.is_file():
                issues.append(f"{rel}: poster missing file {poster.group(1)}")
            elif f.stat().st_size > POSTER_MAX_BYTES:
                issues.append(f"{rel}: poster {poster.group(1)} "
                              f"{f.stat().st_size}B > {POSTER_MAX_BYTES}B")
    for path in sorted(site.rglob("*.html")):
        kib = path.stat().st_size // 1024
        if kib > BUDGET_KIB:
            cap = HTML_CAPS_KIB.get(path.name)
            if cap is None:
                issues.append(f"{path.relative_to(site)}: {kib} KiB over {BUDGET_KIB} KiB budget, not allowlisted")
            elif kib > cap:
                issues.append(f"{path.relative_to(site)}: {kib} KiB over cap {cap} KiB")
    # Wave 435: site-wide table scroll (quote-agnostic .tw / .table-wrap) + static video dims.
    _tw_re = _TW_RE
    for path in sorted(site.rglob("*.html")):
        html = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(site)
        for match in re.finditer(r"<table\b", html):
            if not _tw_re.search(html[max(0, match.start() - 400):match.start()]):
                issues.append(f"{rel}: <table> not inside focusable .tw scroll region")
        for tag in re.findall(r"<video\b[^>]*>", html):
            if "data-js-managed" in tag:
                continue
            for attr in ('poster="', 'preload="none"', "width=", "height="):
                if attr not in tag:
                    issues.append(f"{rel}: static <video> missing {attr}: {tag[:120]}")
    return issues


def main() -> int:
    issues = check()
    if issues:
        for issue in issues:
            print("DRIFT", issue)
        print(f"{len(issues)} issue(s)")
        return 1
    print("OK explainer posters: VideoObject parity, poster hygiene, "
          "table scroll, HTML budgets clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
