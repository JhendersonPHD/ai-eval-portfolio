#!/usr/bin/env python3
"""storyboard_html.py — synthetic video scene-beats + narration-caption JSON →
printable dark-theme storyboard HTML sheet (zero external CDN).

Wave 279 (ft5_l3_jobhunt_outreach_packs, 2026-12-21): pure-Python stdlib
(argparse/json/html/sys/os + pathlib), zero deps, offline — turns one
storyboard JSON into ONE self-contained printable HTML sheet: inline
<style> only, no <script>, no <link>, no external URLs, print CSS with
exact color adjustment. Research anchor: 30s B2B voiceover convention
(~150 wpm / 2.5 words-per-second, notes/video-storyboards-30s.json
#/narration_convention) drives the caption timing law.

Storyboard input law (schema l3-portfolio/storyboard-html/v1):
  {"title": str,
   "slug": str?, "duration_s": number?,
   "scenes": [{"id": str, "t_start": number, "t_end": number,
               "shot": str, "on_screen": str?, "caption": str,
               "note": str?}, ...]}
  * "title" REQUIRED non-empty str; "scenes" REQUIRED non-empty list.
  * every scene a dict: str id (unique within the sheet), numeric
    (non-bool) t_start/t_end with t_end > t_start, str shot, str
    caption; on_screen/note optional str.
  * TIMING law — scene boundaries monotonic in INPUT order:
    t_start[i] >= t_end[i-1] (no overlap, no rewind; scenes are
    never re-sorted). Optional duration_s must equal the last t_end
    within 0.01 s.
  * Missing/unreadable file, bad JSON, non-UTF-8, or shape violation
    → rc 1 with a stderr reason.

Render laws (pinned by test_storyboard_html.py):
  * INPUT-ORDER law — scenes render in input order; ids never sorted.
  * TIMECODE law — timecode(t) = "%d:%04.1f" % (minutes, seconds);
    each scene shows "0:07.5 – 0:15.0".
  * PROGRESS law — per-scene timeline fill width = t_end/total*100
    rendered "%.1f" (total = last t_end); the last scene fills 100.0%.
  * CAPTION-TIMING law — estimated read time = len(caption.split())/2.5
    words-per-second (150 wpm narration convention); est <= dur + 0.05
    → badge "TIMING OK" (#4ade80), else "TIMING WARN over-narrated
    +X.Xs" (#d29922). Sign/word carried by text, never color alone.
  * ESCAPE law — html.escape on every text node and attribute.
  * DOCUMENT law — <!DOCTYPE html> + lang="en" + meta charset + inline
    <style> dark theme (#0d1117 bg / #e6edf3 fg), @media print with
    print-color-adjust: exact, <main>, H1 (title; --title override),
    meta line (scene count + total timecode), one <section> per scene
    (span.sid id, timecodes, timing badge, progress bar, shot /
    on_screen / caption / note rows), footer "Generated offline by
    tools/storyboard_html.py — no external CDN." No clock, no
    hostname → byte-identical reruns.
  * rc law — 0 rendered / 1 usage-IO (files, JSON, shape) / argparse 2.
  * --out writes the sheet (atomic: tmp + os.replace) and prints
    "wrote PATH (N bytes)"; --json prints ONLY the payload
    {schema, title, scenes, total_s, bytes} and suppresses the HTML
    stdout dump (receipt also suppressed under --json).

CLI::

    python3 tools/storyboard_html.py tools/storyboard_example.json \\
        --out runs/storyboard-html/storyboard.html
    python3 tools/storyboard_html.py tools/storyboard_example.json --json
"""
from __future__ import annotations

import argparse
import html
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

SCHEMA = "l3-portfolio/storyboard-html/v1"
WPS = 2.5  # words per second (150 wpm; narration_convention law)
TOL = 0.05  # caption-timing slack, seconds
DTOL = 0.01  # duration_s vs last t_end tolerance, seconds

GOOD = "#4ade80"
WARN = "#d29922"

_CSS = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { background:#0d1117; color:#e6edf3; margin:0; padding:2rem;
       font:15px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width:60rem; margin:0 auto; }
h1 { font-size:1.5rem; margin:0 0 .25rem; }
.meta { color:#8b949e; margin:0 0 1.5rem; font-size:.85rem; }
.scene { border:1px solid #30363d; border-radius:8px; padding:1rem;
         margin:0 0 1rem; background:#161b22; break-inside:avoid; }
.scene-head { display:flex; flex-wrap:wrap; gap:.6rem; align-items:center;
              margin-bottom:.5rem; }
.sid { font-weight:700; font-family:ui-monospace, monospace; }
.tc { color:#8b949e; font-family:ui-monospace, monospace; font-size:.85rem; }
.badge { border-radius:999px; padding:.1rem .6rem; font-size:.75rem;
         font-weight:700; color:#0d1117; }
.badge.ok { background:%(good)s; }
.badge.warn { background:%(warn)s; }
.bar { background:#21262d; border-radius:4px; height:8px; margin:.4rem 0 .8rem;
       overflow:hidden; }
.bar > div { background:%(accent)s; height:100%%; border-radius:4px; }
.row { margin:.3rem 0; }
.label { color:#8b949e; text-transform:uppercase; font-size:.7rem;
         letter-spacing:.05em; display:block; }
footer { color:#8b949e; font-size:.8rem; margin-top:1.5rem; }
@media print {
  body { background:#fff; color:#111; padding:0; }
  .scene { background:#fff; border-color:#999; break-inside:avoid; }
  .meta, .tc, .label, footer { color:#444; }
  .bar { background:#ddd; }
  * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}
""" % {"good": GOOD, "warn": WARN, "accent": "#60a5fa"}


class ShapeError(ValueError):
    """Input JSON violates the storyboard law."""


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def timecode(t: float) -> str:
    """TIMECODE law: "%d:%04.1f" minutes:seconds with one decimal."""
    return "%d:%04.1f" % (int(t // 60), t % 60)


def _esc(x: Any) -> str:
    return html.escape(str(x), quote=True)


def validate(doc: Any) -> List[Dict[str, Any]]:
    """Validate the storyboard law; return the scenes list."""
    if not isinstance(doc, dict):
        raise ShapeError("top level must be an object")
    title = doc.get("title")
    if not isinstance(title, str) or not title:
        raise ShapeError("title must be a non-empty string")
    scenes = doc.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ShapeError("scenes must be a non-empty list")
    seen: set = set()
    prev_end = None
    out: List[Dict[str, Any]] = []
    for i, s in enumerate(scenes):
        if not isinstance(s, dict):
            raise ShapeError("scene %d must be an object" % i)
        sid = s.get("id")
        if not isinstance(sid, str) or not sid:
            raise ShapeError("scene %d: id must be a non-empty string" % i)
        if sid in seen:
            raise ShapeError("duplicate scene id %r" % sid)
        seen.add(sid)
        for key in ("t_start", "t_end"):
            if not _num(s.get(key)):
                raise ShapeError("scene %r: %s must be a number" % (sid, key))
        t0, t1 = float(s["t_start"]), float(s["t_end"])
        if t1 <= t0:
            raise ShapeError("scene %r: t_end must be > t_start" % sid)
        if prev_end is not None and t0 < prev_end:
            raise ShapeError("scene %r overlaps/rewinds previous t_end" % sid)
        prev_end = t1
        for key in ("shot", "caption"):
            if not isinstance(s.get(key), str):
                raise ShapeError("scene %r: %s must be a string" % (sid, key))
        for key in ("on_screen", "note"):
            v = s.get(key)
            if v is not None and not isinstance(v, str):
                raise ShapeError("scene %r: %s must be a string" % (sid, key))
        out.append({"id": sid, "t_start": t0, "t_end": t1,
                    "shot": s["shot"], "caption": s["caption"],
                    "on_screen": s.get("on_screen"),
                    "note": s.get("note")})
    dur = doc.get("duration_s")
    if dur is not None:
        if not _num(dur):
            raise ShapeError("duration_s must be a number")
        if abs(float(dur) - out[-1]["t_end"]) > DTOL:
            raise ShapeError("duration_s %g != last t_end %g"
                             % (float(dur), out[-1]["t_end"]))
    return out


def _badge(scene: Dict[str, Any]) -> str:
    dur = scene["t_end"] - scene["t_start"]
    est = len(scene["caption"].split()) / WPS
    if est <= dur + TOL:
        return '<span class="badge ok">TIMING OK</span>'
    return ('<span class="badge warn">TIMING WARN over-narrated +%.1fs</span>'
            % (est - dur))


def _row(label: str, value: str) -> str:
    return ('<div class="row"><span class="label">%s</span>%s</div>'
            % (label, value))


def render_html(doc: Any, title_override: str | None = None) -> str:
    """Render the full sheet; raises ShapeError on law violation."""
    scenes = validate(doc)
    total = scenes[-1]["t_end"]
    title = title_override if title_override is not None else doc["title"]
    parts: List[str] = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="en"><head><meta charset="utf-8">')
    parts.append("<meta name=\"viewport\" content=\"width=device-width, "
                 "initial-scale=1\">")
    parts.append("<title>%s</title>" % _esc(title))
    parts.append("<style>%s</style>" % _CSS)
    parts.append("</head><body><main>")
    parts.append("<h1>%s</h1>" % _esc(title))
    parts.append('<p class="meta">%d scenes &middot; total %s &middot; '
                 "%s</p>" % (len(scenes), timecode(total), _esc(SCHEMA)))
    for s in scenes:
        width = "%.1f" % (s["t_end"] / total * 100)
        parts.append('<section class="scene">')
        parts.append(
            '<div class="scene-head"><span class="sid">%s</span>'
            '<span class="tc">%s &ndash; %s</span>%s</div>'
            % (_esc(s["id"]), timecode(s["t_start"]), timecode(s["t_end"]),
               _badge(s)))
        parts.append('<div class="bar"><div style="width:%s%%"></div></div>'
                     % width)
        parts.append(_row("shot", _esc(s["shot"])))
        if s["on_screen"] is not None:
            parts.append(_row("on screen", _esc(s["on_screen"])))
        parts.append(_row("narration caption", _esc(s["caption"])))
        if s["note"] is not None:
            parts.append(_row("note", _esc(s["note"])))
        parts.append("</section>")
    parts.append("<footer>Generated offline by tools/storyboard_html.py "
                 "&mdash; no external CDN.</footer>")
    parts.append("</main></body></html>")
    return "\n".join(parts) + "\n"


def _load(path: Path) -> Dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as e:
        raise ShapeError("cannot read %s: %s" % (path, e))
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise ShapeError("bad JSON in %s: %s" % (path, e))


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Storyboard JSON -> printable dark-theme HTML sheet.")
    ap.add_argument("input", type=Path, help="storyboard JSON path")
    ap.add_argument("--out", type=Path, default=None,
                    help="write the sheet here (atomic)")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload only (no HTML stdout)")
    ap.add_argument("--title", default=None,
                    help="override the H1 title")
    args = ap.parse_args(argv)

    try:
        doc = _load(args.input)
        sheet = render_html(doc, title_override=args.title)
        scenes = validate(doc)
    except ShapeError as e:
        print("storyboard_html: %s" % e, file=sys.stderr)
        return 1
    total = scenes[-1]["t_end"]
    body = sheet.encode("utf-8")

    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.out.with_suffix(args.out.suffix + ".tmp")
        tmp.write_bytes(body)
        os.replace(tmp, args.out)
        if not args.json:
            print("wrote %s (%d bytes)" % (args.out, len(body)))
    if args.json:
        print(json.dumps({"schema": SCHEMA, "title": doc["title"],
                          "scenes": len(scenes), "total_s": total,
                          "bytes": len(body)}, ensure_ascii=False))
    else:
        sys.stdout.write(sheet)
    return 0


if __name__ == "__main__":
    sys.exit(main())
