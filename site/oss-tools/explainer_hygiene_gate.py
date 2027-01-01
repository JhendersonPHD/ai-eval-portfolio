#!/usr/bin/env python3
"""Explainer poster / VideoObject JSON-LD / mobile table / HTML-budget hygiene gate.

Pure stdlib, offline. Checks HTML explainer pages (or --dir scan of *.html
files containing a <video> element):
- <video>: poster present, preload="none", playsinline, width+height set,
  aspect-ratio style set (CWV / layout-shift hygiene).
- VideoObject JSON-LD (incl. @graph): thumbnailUrl basename == poster
  basename, contentUrl basename == <source src> basename, duration ==
  --expect-duration (default PT30S).
- Every <table> inside a scroll wrapper: <div class="tw" tabindex="0"
  role="region"> immediately preceding it.
- HTML byte size <= --max-bytes (default 92160 = 90 KiB).
- Air-gap: src=/href= URLs must be relative or on jonathonhendersonphd.com.
Exit 0 clean, 1 any flag, 2 bad input. --json prints structured JSON;
otherwise a markdown table.

Usage:
    python3 explainer_hygiene_gate.py --input page.html [--json]
    python3 explainer_hygiene_gate.py --dir site [--json]
    python3 explainer_hygiene_gate.py --sample [--json]
"""
from __future__ import annotations

import argparse, json, re, sys
from pathlib import Path

VIDEO_RE = re.compile(r"<video\b([^>]*)>(.*?)</video>", re.S | re.I)
SOURCE_RE = re.compile(r"<source\b([^>]*)>", re.I)
LD_RE = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', re.S | re.I)
TABLE_RE = re.compile(r"<table\b", re.I)
WRAPPER_RE = re.compile(r'<div\b[^>]*class="[^"]*\btw\b[^"]*"[^>]*tabindex="0"[^>]*role="region"[^>]*>', re.I)
URL_ATTR_RE = re.compile(r'\b(?:src|href)="([^"]+)"', re.I)
ALLOWED_HOSTS = ("jonathonhendersonphd.com",)


def _attr(attrs, name):
    m = re.search(rf'\b{name}="([^"]*)"', attrs, re.I)
    return m.group(1) if m else None


def _basename(url):
    return url.rstrip("/").rsplit("/", 1)[-1] if url else None


def _video_objects(html):
    found = []
    for block in LD_RE.findall(html):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        nodes = data.get("@graph", [data]) if isinstance(data, dict) else []
        for node in nodes:
            if isinstance(node, dict) and node.get("@type") == "VideoObject":
                found.append(node)
    return found


def check_html(html, source="<html>", max_bytes=92160, expect_duration="PT30S"):
    flags = []
    if len(html.encode("utf-8")) > max_bytes:
        flags.append({"check": "HTML_OVER_BUDGET", "detail": f"{len(html.encode('utf-8'))} > {max_bytes} bytes"})
    videos = list(VIDEO_RE.finditer(html))
    if not videos:
        flags.append({"check": "NO_VIDEO", "detail": "no <video> element"})
    for vi, m in enumerate(videos, 1):
        attrs, inner = m.group(1), m.group(2)
        poster = _attr(attrs, "poster")
        if not poster:
            flags.append({"check": "POSTER_MISSING", "detail": f"video {vi}"})
        if _attr(attrs, "preload") != "none":
            flags.append({"check": "PRELOAD_NOT_NONE", "detail": f"video {vi}"})
        if not re.search(r"\bplaysinline\b", attrs, re.I):
            flags.append({"check": "PLAYSINLINE_MISSING", "detail": f"video {vi}"})
        if not (_attr(attrs, "width") and _attr(attrs, "height")):
            flags.append({"check": "DIMENSIONS_MISSING", "detail": f"video {vi}"})
        if "aspect-ratio" not in attrs:
            flags.append({"check": "ASPECT_RATIO_MISSING", "detail": f"video {vi}"})
        src_m = SOURCE_RE.search(inner)
        src = _attr(src_m.group(1), "src") if src_m else None
        if not src:
            flags.append({"check": "SOURCE_MISSING", "detail": f"video {vi}"})
    objects = _video_objects(html)
    if videos and not objects:
        flags.append({"check": "VIDEOOBJECT_MISSING", "detail": "no VideoObject JSON-LD"})
    for obj in objects:
        if obj.get("duration") != expect_duration:
            flags.append({"check": "DURATION_MISMATCH", "detail": f"{obj.get('duration')} != {expect_duration}"})
        if videos:
            poster = _attr(videos[0].group(1), "poster")
            src_m = SOURCE_RE.search(videos[0].group(2))
            src = _attr(src_m.group(1), "src") if src_m else None
            if poster and _basename(obj.get("thumbnailUrl", "")) != _basename(poster):
                flags.append({"check": "THUMBNAIL_MISMATCH", "detail": f"{obj.get('thumbnailUrl')} != {poster}"})
            if src and _basename(obj.get("contentUrl", "")) != _basename(src):
                flags.append({"check": "CONTENTURL_MISMATCH", "detail": f"{obj.get('contentUrl')} != {src}"})
    # Tables: wrapper div must be the nearest preceding <div> before each <table>.
    for tm in TABLE_RE.finditer(html):
        prefix = html[:tm.start()]
        last_div = prefix.rfind("<div")
        if last_div < 0 or not WRAPPER_RE.search(prefix[last_div:]):
            flags.append({"check": "TABLE_NO_SCROLL_WRAPPER", "detail": f"table at char {tm.start()}"})
    for url in URL_ATTR_RE.findall(html):
        if url.startswith(("http://", "https://")) and not any(h in url for h in ALLOWED_HOSTS):
            flags.append({"check": "EXTERNAL_URL", "detail": url})
    return {"source": source, "flags": flags, "counts": {"videos": len(videos),
            "video_objects": len(objects), "tables": len(TABLE_RE.findall(html)), "flags": len(flags)}}


def load_dir(directory, max_bytes=92160, expect_duration="PT30S"):
    results = []
    for f in sorted(Path(directory).rglob("*.html")):
        try:
            html = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if "<video" in html.lower():
            results.append(check_html(html, source=str(f), max_bytes=max_bytes, expect_duration=expect_duration))
    if not results:
        raise ValueError(f"{directory}: no HTML files with <video>")
    return {"pages": results, "counts": {"pages": len(results),
            "flags": sum(r["counts"]["flags"] for r in results)}}


GOOD_HTML = """<html><head><script type="application/ld+json">{"@type":"VideoObject","thumbnailUrl":"https://jonathonhendersonphd.com/media/x-30s.webp","contentUrl":"https://jonathonhendersonphd.com/media/x-30s.mp4","duration":"PT30S"}</script></head>
<body><video poster="media/x-30s.webp" preload="none" playsinline width="1280" height="720" style="aspect-ratio:1280/720"><source src="media/x-30s.mp4" type="video/mp4"></video>
<div class="tw" tabindex="0" role="region" aria-label="Scrollable data table"><table><tr><td>x</td></tr></table></div></body></html>"""
BAD_HTML = """<html><body><video><source src="media/y.mp4"></video><table><tr><td>x</td></tr></table>
<img src="https://cdn.example.com/z.png"></body></html>"""


def render_text(result):
    pages = result.get("pages", [result])
    lines = ["| Page | Flags |", "|---|---|"]
    for p in pages:
        detail = "; ".join(f"{f['check']} ({f['detail']})" for f in p["flags"]) or "-"
        lines.append(f"| {p['source']} | {detail} |")
    return "\n".join(lines).rstrip() + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", help="path to an explainer HTML file")
    ap.add_argument("--dir", help="directory scanned recursively for *.html with <video>")
    ap.add_argument("--sample", action="store_true", help="check built-in good + bad pages")
    ap.add_argument("--json", action="store_true", help="print structured JSON")
    ap.add_argument("--max-bytes", type=int, default=92160, help="HTML byte budget (default 92160)")
    ap.add_argument("--expect-duration", default="PT30S", help="expected VideoObject duration")
    args = ap.parse_args(argv)
    if sum(bool(x) for x in (args.sample, args.input, args.dir)) != 1:
        ap.error("exactly one of --input, --dir, or --sample is required")
    try:
        if args.sample:
            result = {"pages": [check_html(GOOD_HTML, source="sample-good", max_bytes=args.max_bytes, expect_duration=args.expect_duration),
                                check_html(BAD_HTML, source="sample-bad", max_bytes=args.max_bytes, expect_duration=args.expect_duration)],
                      "counts": {"pages": 2, "flags": 0}}
            result["counts"]["flags"] = sum(p["counts"]["flags"] for p in result["pages"])
        elif args.dir:
            result = load_dir(args.dir, max_bytes=args.max_bytes, expect_duration=args.expect_duration)
        else:
            result = check_html(Path(args.input).read_text(encoding="utf-8"), source=args.input,
                                max_bytes=args.max_bytes, expect_duration=args.expect_duration)
    except (ValueError, OSError, UnicodeDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2) if args.json else render_text(result), end="")
    return 1 if result["counts"]["flags"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
