#!/usr/bin/env python3
"""explainer_sheet_html.py — 30s explainer video shot-list & script sheet (JSON -> HTML).

Schema: l3-portfolio/explainer-sheet/v1

    {
      "schema": "l3-portfolio/explainer-sheet/v1",
      "title": "Video title",
      "product": "optional product/URL line",     # optional string
      "target_seconds": 30,                        # required finite > 0
      "beats": [                                   # 1..12, input order
        {"label": "hook", "seconds": 4,
         "voiceover": "line read by the VO artist",
         "caption": "on-screen caption cue",
         "shot": "camera/visual direction"}        # shot optional string
      ]
    }

Emits ONE single-file printable HTML production sheet in the classic
two-column A/V script tradition (storyflow.so two-column script template;
animationexplainers.com video-script template): every beat gets a row with
cumulative TIMECODE (m:ss), the SHOT/visual direction, the VOICEOVER line,
and the ON-SCREEN CAPTION cue. House dark palette (same hex family as
site/eval-tier-cards.html / tools/impact_tile_html.py — bg #070b13, card
#101828, obsidian accent #a882ff), inline <style> only, zero external CDN,
zero JavaScript, @media print styles (print-color-adjust: exact) so the
sheet prints as a crisp production document.

Complements tools/storyboard_html.py (schema storyboard-html/v1, frame
storyboards): THIS tool is the timed script/shot-list SHEET — beats carry
voiceover + caption text and the sheet proves the runtime against a target
(e.g. the 30s H3 overview brief).

Laws (all fail-closed with rc 2 and a pinned kind on stderr):

  SCHEMA     spec must be a dict with schema == l3-portfolio/explainer-sheet/v1.
  TITLE      non-empty string (or --title override). PRODUCT optional string.
  TARGET     target_seconds required, finite number > 0 (bools rejected).
  BEAT-COUNT 1..12 beats inclusive (boundary-exact: 0 and 13 fail).
  BEAT-ORDER beats render in INPUT order, never sorted.
  BEAT-ROW   label/voiceover/caption required non-empty strings; seconds
             required finite > 0; shot optional string.
  RUNTIME    verdict ON-TARGET iff 0.8*target <= total <= 1.2*target
             (boundary-INCLUSIVE), else UNDER / OVER — rendered as a text
             badge, never fail-closed (the sheet still prints).
  TIMECODE   cumulative per-beat m:ss ranges ("0:00-0:04", "1:05-1:12").
  TABLE      one <table> row per beat: index cell is <th scope="row">;
             <caption> carries title/target/runtime; empty shot cells
             render as an em dash so columns stay aligned.
  FORMAT     seconds shown "%g s"; timecode integer m:ss zero-padded.
  ESCAPE     &, <, > escaped in every text node.
  ACCESSIBILITY  doctype + lang="en" + charset + <main> + <h1>.
  DARK-PALETTE  pinned house hexes (#070b13 bg, #101828 card, #e6edf7
             text, #a882ff obsidian, #38bdf8 pass, #fb7185 warn).
  PRINT-CSS  "@media print" + print-color-adjust present.
  NO-JS      output contains zero "<script".
  DETERMINISM same input -> byte-identical output (no clock/randomness).
  rc         0 success; 2 usage / bad-spec-json / first fail-closed violation.
"""

from __future__ import annotations

import json
import math
import sys

SCHEMA = "l3-portfolio/explainer-sheet/v1"

MIN_BEATS = 1
MAX_BEATS = 12

# --- house palette (pinned, obsidian-editorial family) -----------------------
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_PASS = "#38bdf8"
C_WARN = "#fb7185"

STYLE = (
    ":root{--bg:%(bg)s;--card:%(card)s;--line:%(line)s;--text:%(text)s;"
    "--muted:%(muted)s;--dim:%(dim)s;--obsidian:%(obsidian)s;--pass:%(pass)s;"
    "--warn:%(warn)s}"
    "*{box-sizing:border-box}"
    "body{margin:0;background:var(--bg);color:var(--text);"
    "font-family:Georgia,'Times New Roman',serif;line-height:1.5}"
    ".es{max-width:60rem;margin:2rem auto;background:var(--card);"
    "border:1px solid var(--line);border-radius:12px;padding:2rem 1.5rem;"
    "font-family:ui-monospace,SFMono-Regular,Menlo,monospace}"
    ".es h1{font-size:1.3rem;letter-spacing:0.02em;color:var(--obsidian);margin:0 0 0.3rem}"
    ".es-product{color:var(--muted);font-size:0.85rem;margin:0 0 1.2rem}"
    ".es table{width:100%%;border-collapse:collapse;font-size:0.88rem}"
    ".es caption{text-align:left;color:var(--dim);font-size:0.72rem;"
    "text-transform:uppercase;letter-spacing:0.08em;padding-bottom:0.5rem}"
    ".es th{text-align:left;color:var(--obsidian);padding:0.5rem 0.6rem;"
    "border-bottom:1px solid var(--line);font-weight:600}"
    ".es td{padding:0.5rem 0.6rem;border-bottom:1px solid var(--line);"
    "color:var(--text);vertical-align:top}"
    ".es td.es-vo{color:var(--text)}"
    ".es td.es-cap{color:var(--muted)}"
    ".es td.es-shot{color:var(--dim)}"
    ".es td.es-time{white-space:nowrap;color:var(--dim)}"
    ".es .b{display:inline-block;border-radius:999px;padding:0.05rem 0.55rem;"
    "font-size:0.72rem;font-weight:800;margin-left:0.4rem}"
    ".es .b-pass{background:rgba(56,189,248,0.14);color:var(--pass);"
    "border:1px solid rgba(56,189,248,0.4)}"
    ".es .b-warn{background:rgba(251,113,133,0.12);color:var(--warn);"
    "border:1px solid rgba(251,113,133,0.4)}"
    ".es tfoot td{font-weight:800;color:var(--obsidian);border-top:2px solid var(--line)}"
    "@media print{body{background:#fff;color:#111}.es{max-width:100%%;margin:0;"
    "border:none;background:#fff;-webkit-print-color-adjust:exact;print-color-adjust:exact}"
    ".es h1,.es th{color:#4c1d95}.es td{color:#111}.es td.es-cap{color:#333}"
    ".es th,.es td{border-color:#ccc}.es tfoot td{color:#4c1d95}}"
) % {
    "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
    "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN,
    "pass": C_PASS, "warn": C_WARN,
}


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""
    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def validate(spec: object, title_override: str | None) -> dict:
    """Return the validated document dict."""
    if not isinstance(spec, dict):
        raise Fail("bad-schema")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")
    title = title_override if title_override is not None else spec.get("title")
    if not isinstance(title, str) or not title.strip():
        raise Fail("bad-title")
    doc_title = title.strip()
    product = spec.get("product")
    if product is not None:
        if not isinstance(product, str):
            raise Fail("bad-product")
        product = product.strip()
    else:
        product = ""
    target_raw = spec.get("target_seconds")
    if isinstance(target_raw, bool) or not isinstance(target_raw, (int, float)):
        raise Fail("bad-target-type")
    target = float(target_raw)
    if not math.isfinite(target):
        raise Fail("bad-target-finite")
    if target <= 0:
        raise Fail("bad-target-range")
    beats_raw = spec.get("beats")
    if not isinstance(beats_raw, list):
        raise Fail("beats-not-list")
    if not (MIN_BEATS <= len(beats_raw) <= MAX_BEATS):
        raise Fail("beat-count")
    beats: list[dict] = []
    for b in beats_raw:
        if not isinstance(b, dict):
            raise Fail("bad-beat-entry")
        label = b.get("label")
        if not isinstance(label, str) or not label.strip():
            raise Fail("bad-beat-label")
        if isinstance(b.get("seconds"), bool) or not isinstance(b.get("seconds"), (int, float)):
            raise Fail("bad-beat-seconds")
        seconds = float(b["seconds"])
        if not math.isfinite(seconds):
            raise Fail("seconds-nonfinite")
        if seconds <= 0:
            raise Fail("seconds-nonpositive")
        voiceover = b.get("voiceover")
        if not isinstance(voiceover, str) or not voiceover.strip():
            raise Fail("bad-beat-voiceover")
        caption = b.get("caption")
        if not isinstance(caption, str) or not caption.strip():
            raise Fail("bad-beat-caption")
        shot = b.get("shot")
        if shot is not None and not isinstance(shot, str):
            raise Fail("bad-beat-shot")
        beats.append({
            "label": label.strip(),
            "seconds": seconds,
            "voiceover": voiceover.strip(),
            "caption": caption.strip(),
            "shot": shot.strip() if isinstance(shot, str) else "",
        })
    return {
        "title": doc_title,
        "product": product,
        "target_seconds": target,
        "beats": beats,
    }


def fmt_seconds(v: float) -> str:
    return "%g s" % v


def fmt_timecode(total: float) -> str:
    s = int(round(total))
    return "%d:%02d" % (s // 60, s % 60)


def verdict_of(total: float, target: float) -> str:
    if total < 0.8 * target:
        return "UNDER"
    if total > 1.2 * target:
        return "OVER"
    return "ON-TARGET"


def render(spec: object, title_override: str | None = None) -> tuple[str, dict]:
    """Return (html_text, payload). Raises Fail(kind) on the first violation."""
    doc = validate(spec, title_override)
    beats = doc["beats"]
    target = doc["target_seconds"]
    total = sum(b["seconds"] for b in beats)
    verdict = verdict_of(total, target)
    caption_text = "%s | target %g s | runtime %g s | %s" % (
        doc["title"], target, total, verdict,
    )
    lines: list[str] = []
    lines.append("<!doctype html>")
    lines.append('<html lang="en">')
    lines.append("<head>")
    lines.append('<meta charset="utf-8">')
    lines.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    lines.append("<title>%s</title>" % esc(doc["title"]))
    lines.append("<style>%s</style>" % STYLE)
    lines.append("</head>")
    lines.append("<body>")
    lines.append('<main class="es">')
    lines.append("<h1>%s</h1>" % esc(doc["title"]))
    if doc["product"]:
        lines.append('<p class="es-product">%s</p>' % esc(doc["product"]))
    lines.append("<table>")
    lines.append("<caption>%s</caption>" % esc(caption_text))
    lines.append("<thead><tr><th scope=\"col\">#</th>"
                 "<th scope=\"col\">Timecode</th><th scope=\"col\">Beat</th>"
                 "<th scope=\"col\">Shot / Visual</th>"
                 "<th scope=\"col\">Voiceover</th>"
                 "<th scope=\"col\">On-screen Caption</th></tr></thead>")
    lines.append("<tbody>")
    t = 0.0
    for i, b in enumerate(beats, start=1):
        start, end = t, t + b["seconds"]
        t = end
        tc = "%s&ndash;%s" % (fmt_timecode(start), fmt_timecode(end))
        shot = esc(b["shot"]) if b["shot"] else "&mdash;"
        lines.append(
            "<tr><th scope=\"row\">%d</th><td class=\"es-time\">%s</td>"
            "<th scope=\"row\">%s</th>"
            "<td class=\"es-shot\">%s</td>"
            "<td class=\"es-vo\">%s</td>"
            "<td class=\"es-cap\">%s</td></tr>"
            % (i, tc, esc(b["label"]), shot,
               esc(b["voiceover"]), esc(b["caption"])))
    lines.append("</tbody>")
    lines.append("<tfoot><tr><td colspan=\"2\">Total</td>"
                 "<td colspan=\"4\">%s of %g s target"
                 "<span class=\"b %s\">%s</span></td></tr></tfoot>"
                 % (fmt_seconds(total), target,
                    "b-pass" if verdict == "ON-TARGET" else "b-warn", verdict))
    lines.append("</table>")
    lines.append("</main>")
    lines.append("</body>")
    lines.append("</html>")
    out = "\n".join(lines) + "\n"

    payload = {
        "schema": SCHEMA,
        "title": doc["title"],
        "beats": len(beats),
        "target_seconds": target,
        "total_seconds": total,
        "verdict": verdict,
        "bytes": len(out.encode("utf-8")),
    }
    return out, payload


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    title_override: str | None = None
    as_json = False
    pos: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            as_json = True
            i += 1
        elif a == "--title" and i + 1 < len(argv):
            title_override = argv[i + 1]
            i += 2
        else:
            pos.append(a)
            i += 1
    if len(pos) != 1:
        print("usage: explainer_sheet_html.py <spec.json> [--json] [--title T]", file=sys.stderr)
        return 2
    try:
        with open(pos[0], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError):
        print("explainer_sheet_html: bad-spec-json", file=sys.stderr)
        return 2
    try:
        out, payload = render(spec, title_override)
    except Fail as f:
        print("explainer_sheet_html: %s" % f.kind, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
