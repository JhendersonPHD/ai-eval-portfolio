#!/usr/bin/env python3
"""eval_difficulty_stacked_bars.py — eval-dataset difficulty distribution chart CLI.

Reads a difficulty-split dataset (ordered tiers + suites with per-tier counts)
and renders ONE accessible dark-theme inline-SVG stacked-bar chart as a
self-contained HTML snippet (zero external CDN), plus a JSON receipt/envelope.

Schema: l3-portfolio/eval-difficulty-stacked-bars/v1
{
  "title":  str,
  "tiers":  [{"name": str, "color": "#rrggbb"}, ...]   # bottom-up stack order
  "suites": [{"name": str, "counts": {tier_name: int}}, ...]
}

Laws:
- Zero-CDN: no <link>, no src=, no @import, no http(s) URL; xmlns removed.
- Determinism: no clock, no randomness; identical input -> identical bytes.
- Tiers stack BOTTOM-UP in JSON order; share_pct rounded to 1 decimal.
- A11Y triad (W198): edb-t-0 title + edb-d-0 desc listing every suite, every
  segment and every tier total; role=img; aria-labelledby.
- In-segment count labels ONLY when the segment is >= LABEL_MIN_PX tall;
  smaller segments are carried by the desc instead.
- Gridlines: 5 quartile ticks of max_total, ids edb-grid-0..4.
- Legend: one group per tier (edb-lg-k) with swatch (edb-lgsw) + "name (total)".
- Envelope: n_suites, n_tiers, total_items, suite_totals (segments w/ shares),
  tier_totals, largest_suite, smallest_suite, max_total, html_bytes,
  html_sha256.
- CLI prefix edb:; rc 0 ok / 2 load / 3 validation; --out writes DIR.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/eval-difficulty-stacked-bars/v1"
PREFIX = "edb"

W, H = 760, 420
ML, MT, MR, MB = 56, 34, 18, 46
PW, PH = W - ML - MR, H - MT - MB          # 686 x 340
BASE_Y = MT + PH                            # 374
LEG_Y = 400
LABEL_MIN_PX = 16.0
GRID_FRACS = (0.0, 0.25, 0.5, 0.75, 1.0)

BG = "#0d1117"
FG = "#c9d1d9"
GRID = "#21262d"
AXIS = "#8b949e"
SEG_TEXT = "#0d1117"

HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

CSS = (
    "<style>"
    "body{background:" + BG + ";color:" + FG +
    ";font:13px/1.45 system-ui,sans-serif;margin:0;padding:16px}"
    "svg{max-width:100%;height:auto}"
    ".edb-title{font:600 13px system-ui,sans-serif;fill:" + FG + "}"
    ".edb-grid{stroke:" + GRID + ";stroke-width:1}"
    ".edb-gridtext{font:9px system-ui,sans-serif;fill:" + AXIS + "}"
    ".edb-base{stroke:" + AXIS + ";stroke-width:1.5}"
    ".edb-suite{font:11px system-ui,sans-serif;fill:" + AXIS +
    ";text-anchor:middle}"
    ".edb-seg{stroke:" + BG + ";stroke-width:1}"
    ".edb-segcount{font:600 10px system-ui,sans-serif;fill:" + SEG_TEXT +
    ";text-anchor:middle}"
    ".edb-lg{font:10px system-ui,sans-serif;fill:" + FG + "}"
    ".edb-lgsw{stroke:" + BG + ";stroke-width:1}"
    "</style>"
)

FOOTER = ("eval-difficulty-stacked-bars v1"
          " &middot; deterministic output (no clock, no paths)"
          " &middot; zero-CDN single file")


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def f2(v):
    return "%.2f" % v


def fnum(v):
    s = ("%.1f" % v).rstrip("0").rstrip(".")
    return s if s else "0"


def parse_doc(data):
    """Validate; return (doc, None) or (None, error_token)."""
    if not isinstance(data, dict):
        return None, "bad_schema"
    title = data.get("title")
    tiers = data.get("tiers")
    suites = data.get("suites")
    if not isinstance(title, str) or not isinstance(tiers, list) \
            or not isinstance(suites, list):
        return None, "bad_schema"
    if not tiers:
        return None, "no_tiers"
    if not suites:
        return None, "no_suites"
    seen_t, colors = set(), set()
    for t in tiers:
        if not isinstance(t, dict) or not isinstance(t.get("name"), str) \
                or not isinstance(t.get("color"), str):
            return None, "bad_schema"
        if t["name"] in seen_t:
            return None, "duplicate_tier"
        if not HEX_RE.match(t["color"]):
            return None, "bad_colors"
        if t["color"].lower() in colors:
            return None, "bad_colors"
        seen_t.add(t["name"])
        colors.add(t["color"].lower())
    seen_s = set()
    for s in suites:
        if not isinstance(s, dict) or not isinstance(s.get("name"), str) \
                or not isinstance(s.get("counts"), dict):
            return None, "bad_schema"
        if s["name"] in seen_s:
            return None, "duplicate_suite"
        seen_s.add(s["name"])
        total = 0
        for tier, c in s["counts"].items():
            if tier not in seen_t:
                return None, "bad_tier"
            if not isinstance(c, int) or isinstance(c, bool) or c < 0:
                return None, "bad_counts"
            total += c
        if total == 0:
            return None, "empty_suite"
    return {"title": title, "tiers": tiers, "suites": suites}, None


def build_desc(doc):
    tiers = [t["name"] for t in doc["tiers"]]
    suites = doc["suites"]
    grand = sum(sum(s["counts"].values()) for s in suites)
    bits = ["Stacked bar chart: difficulty distribution for %d eval suites "
            "across %d tiers. %d items total." % (len(suites), len(tiers),
                                                  grand)]
    for s in suites:
        total = sum(s["counts"].values())
        segs = ", ".join("%d %s" % (s["counts"].get(t, 0), t)
                         for t in tiers if s["counts"].get(t, 0) > 0)
        bits.append("%s: %s; total %d." % (s["name"], segs, total))
    tier_totals = ", ".join(
        "%s %d" % (t, sum(s["counts"].get(t, 0) for s in suites))
        for t in tiers)
    bits.append("Tier totals: %s." % tier_totals)
    return " ".join(bits)


def build_envelope(doc):
    tiers = [t["name"] for t in doc["tiers"]]
    colors = {t["name"]: t["color"] for t in doc["tiers"]}
    suite_totals = []
    tier_totals = {t: 0 for t in tiers}
    grand = 0
    for s in doc["suites"]:
        total = sum(s["counts"].values())
        grand += total
        segs = []
        for t in tiers:
            n = s["counts"].get(t, 0)
            tier_totals[t] += n
            segs.append({"tier": t, "count": n,
                         "share_pct": round(n * 100.0 / total, 1)})
        suite_totals.append({"suite": s["name"], "total": total,
                             "segments": segs})
    totals = {st["suite"]: st["total"] for st in suite_totals}
    max_total = max(totals.values())
    min_total = min(totals.values())
    largest = next(st["suite"] for st in suite_totals if st["total"] == max_total)
    smallest = next(st["suite"] for st in suite_totals
                    if st["total"] == min_total)
    return {"schema": SCHEMA, "title": doc["title"],
            "n_suites": len(doc["suites"]), "n_tiers": len(tiers),
            "tiers": [{"name": t, "color": colors[t]} for t in tiers],
            "total_items": grand, "suite_totals": suite_totals,
            "tier_totals": tier_totals, "largest_suite": largest,
            "smallest_suite": smallest, "max_total": max_total}


def render(doc):
    suites = doc["suites"]
    tiers = doc["tiers"]
    tier_names = [t["name"] for t in tiers]
    colors = {t["name"]: t["color"] for t in tiers}
    tier_totals = {t: sum(s["counts"].get(t, 0) for s in suites)
                   for t in tier_names}
    n = len(suites)
    slot = PW / n
    bar_w = min(64.0, slot * 0.62)
    off = (slot - bar_w) / 2.0
    max_total = max(sum(s["counts"].values()) for s in suites)
    scale = PH / max_total

    out = []
    out.append('<svg viewBox="0 0 %d %d" role="img" class="edb-chart" '
               'aria-labelledby="%s-t-0 %s-d-0">' % (W, H, PREFIX, PREFIX))
    out.append('<title id="%s-t-0">%s</title>' % (PREFIX, esc(doc["title"])))
    out.append('<desc id="%s-d-0">%s</desc>' % (PREFIX, esc(build_desc(doc))))
    out.append('<rect x="0" y="0" width="%d" height="%d" fill="%s"/>'
               % (W, H, BG))
    out.append('<text class="edb-title" x="%d" y="16">%s</text>'
               % (ML, esc(doc["title"])))
    for k, frac in enumerate(GRID_FRACS):
        y = BASE_Y - frac * PH
        out.append('<line class="edb-grid" id="%s-grid-%d" x1="%d" y1="%s" '
                   'x2="%d" y2="%s"/>' % (PREFIX, k, ML, f2(y), ML + PW, f2(y)))
        out.append('<text class="edb-gridtext" x="%d" y="%s" '
                   'text-anchor="end">%s</text>'
                   % (ML - 6, f2(y + 3), fnum(frac * max_total)))
    out.append('<line class="edb-base" x1="%d" y1="%s" x2="%d" y2="%s"/>'
               % (ML, f2(BASE_Y), ML + PW, f2(BASE_Y)))
    for i, s in enumerate(suites):
        x = ML + slot * i + off
        out.append('<g class="edb-bar" id="%s-bar-%d">' % (PREFIX, i))
        y_cursor = float(BASE_Y)
        for t in tier_names:
            c = s["counts"].get(t, 0)
            if c == 0:
                continue
            h = c * scale
            y = y_cursor - h
            out.append('<rect class="edb-seg" id="%s-seg-%d-%s" x="%s" y="%s" '
                       'width="%s" height="%s" fill="%s"/>'
                       % (PREFIX, i, t, f2(x), f2(y), f2(bar_w), f2(h),
                          colors[t]))
            if h >= LABEL_MIN_PX:
                out.append('<text class="edb-segcount" x="%s" y="%s">%d</text>'
                           % (f2(x + bar_w / 2.0), f2(y + h / 2.0 + 3.5), c))
            y_cursor = y
        out.append('<text class="edb-suite" x="%s" y="%s">%s</text>'
                   % (f2(x + bar_w / 2.0), f2(BASE_Y + 18), esc(s["name"])))
        out.append('</g>')
    for k, t in enumerate(tier_names):
        out.append('<g class="edb-lg" id="%s-lg-%d">' % (PREFIX, k))
        out.append('<rect class="edb-lgsw" x="%d" y="%d" width="12" height="12"'
                   ' fill="%s"/>' % (ML + 180 * k, LEG_Y, colors[t]))
        out.append('<text x="%d" y="%d">%s (%d)</text>'
                   % (ML + 180 * k + 17, LEG_Y + 11, esc(t), tier_totals[t]))
        out.append('</g>')
    out.append('</svg>')
    return "\n".join(out)


def wrap_html(svg, title):
    return ('<!doctype html>\n<html lang="en">\n<head>\n'
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, '
            'initial-scale=1">\n'
            '<title>' + esc(title) + '</title>\n' + CSS + '\n</head>\n<body>\n'
            + svg + '\n<footer>' + FOOTER + '</footer>\n</body>\n</html>\n')


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Eval-dataset difficulty distribution stacked-bar chart "
                    "CLI (JSON -> accessible dark-theme inline-SVG HTML).")
    ap.add_argument("data", help="dataset JSON path")
    ap.add_argument("--out", help="output DIR (preview.html[, results.json])")
    ap.add_argument("--json", action="store_true",
                    help="print envelope JSON on stdout")
    ap.add_argument("--snippet", action="store_true",
                    help="print only the <svg> snippet on stdout")
    ap.add_argument("--quiet", action="store_true", help="no stdout")
    a = ap.parse_args(argv)
    try:
        data = json.loads(Path(a.data).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        print("edb: load error: %s" % e, file=sys.stderr)
        return 2
    doc, err = parse_doc(data)
    if err:
        print("edb: %s" % err, file=sys.stderr)
        return 3
    svg = render(doc)
    env = build_envelope(doc)
    html = wrap_html(svg, doc["title"])
    env["html_bytes"] = len(html.encode("utf-8"))
    env["html_sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
    if a.out:
        outdir = Path(a.out)
        outdir.mkdir(parents=True, exist_ok=True)
        p = outdir / "preview.html"
        p.write_text(html, encoding="utf-8")
        print("edb: wrote %s (%d B)" % (p, env["html_bytes"]), file=sys.stderr)
        if a.json:
            jp = outdir / "results.json"
            jp.write_text(json.dumps(env, indent=2, sort_keys=True) + "\n",
                          encoding="utf-8")
            print("edb: wrote %s" % jp, file=sys.stderr)
    if a.quiet:
        pass
    elif a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    elif a.snippet:
        print(svg)
    else:
        sys.stdout.write(html)
    return 0


if __name__ == "__main__":
    sys.exit(main())