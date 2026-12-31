#!/usr/bin/env python3
"""svg_legend_contrast_audit.py — WCAG audit of RENDERED SVG chart LEGENDS
(steelman: dark-theme panels), stdlib, offline, deterministic.

SCHEMA mm2.svg_legend_contrast_audit/1

WHAT THIS LANE ALREADY HAS, AND WHY THIS IS NOT A DUPLICATE
  scripts/check_svg_contrast.py (W173) audits *.svg FILES — text fills
      against the diagram's own background. It never sees the ~212 INLINE
      <svg> blocks embedded in site/*.html, never pairs a swatch with the
      label it keys, and never compares adjacent legend swatches.
  tools/check_chart_palette_contrast.py (W?) audits JSON palette OBJECTS
      (series-vs-series adjacency) — not rendered markup.
  scripts/check_css_contrast.py (W74), check_css_contrast_pairs.py (W219),
      tools/check_color_contrast.py (W359), dark-token CLIs (W108/W119/
      W130/W170) — all CSS rule/token pairs; none parses SVG geometry.

THE UNOWNED AXIS: a legend is a GEOMETRIC construct — a small solid swatch
paired with a nearby label, stacked with its siblings. Three distinct WCAG
failures live there, and a naive "fill vs #ffffff" scan of this dark-first
portfolio drowns in false positives (117 bogus pairs) because the panel is
not white. So the audit's real work is BACKDROP RESOLUTION first:
  panel = full-cover <rect> fill inside the svg  (a chart painting its own
          dark card, e.g. eval-reproduction-guide #0e1117)
        else host-page background chain:
          inline body{background:#hex}  ->  :root --bg:#hex (page <style>,
          then first linked stylesheet)  ->  #ffffff fallback
<text> label sits beside it on the same row (baseline +-14, label start in
[swatch.x-6, swatch.x+86]), and the entries form a CLUSTER: >=2 pairs
sharing a column (dy 8..48) or a row (dx 8..48). Isolated chips, sparkline
bars, numeric axis ticks and data-point circles never qualify.

LAWS (all fail -> rc 1):
  LEGEND_SWATCH_LOW_CONTRAST  SC 1.4.11: entry swatch vs panel < 3.0
  LEGEND_SWATCH_AMBIGUOUS_ADJ the TWO swatches of a 2-entry legend < 3.0
                              against each other (luminance is then the
                              only channel; >=3-entry legends are bounded
                              by hue and the law is unsatisfiable: pairwise
                              3:1 needs a 9x luminance span, a dark panel's
                              3:1 floor leaves 8.5x). Palette-level series
                              adjacency stays with check_chart_palette_contrast.
  LEGEND_TEXT_AA              SC 1.4.3: legend label vs panel < 4.5
                              (3.0 if font-size>=24 or >=18.66+bold)

Exit codes: 0 clean / 1 violations / 2 missing site directory.
--out DIR writes deterministic results.json + report.md (tracked evidence).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "mm2.svg_legend_contrast_audit/1"
SWATCH_MIN = 3.0   # SC 1.4.11 non-text
TEXT_AA = 4.5      # SC 1.4.3 normal text
TEXT_LARGE = 3.0   # SC 1.4.3 large text (>=24px or >=18.66 bold)
ROOT = Path(__file__).resolve().parent.parent

RECT_RE = re.compile(r"<rect\b([^>]*)>")
TEXT_RE = re.compile(r"<text\b([^>]*)>(.*?)</text>", re.S)
SVG_RE = re.compile(r"<svg\b[^>]*>.*?</svg>", re.S)
VIEWBOX_RE = re.compile(r'viewBox\s*=\s*"([\d.\s-]+)"')
LINE_RE = re.compile(r"<line\b([^>]*)>")


def _attr(blob: str, name: str) -> str | None:
    m = re.search(rf'\b{name}\s*=\s*"([^"]*)"', blob) or \
        re.search(rf"\b{name}\s*=\s*'([^']*)'", blob)
    return m.group(1) if m else None


def norm_hex(c: str | None) -> str | None:
    if not c:
        return None
    c = c.strip().lower()
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", c)
    if not m:
        return None
    h = m.group(1)
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return "#" + h


def _lin(v: float) -> float:
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def lum(hex6: str) -> float:
    r, g, b = (int(hex6[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def ratio(a: str, b: str) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _fnum(blob: str, name: str) -> float | None:
    v = _attr(blob, name)
    if v is None:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def page_background(html: str, css_dir: Path) -> str:
    """Host-page backdrop chain: inline body literal hex (attribute or rule),
    then :root --bg in page style, then the first linked stylesheet, then the
    site style.css beside the page, else #ffffff."""
    m = re.search(r"<body[^>]*style=[\"'][^\"']*?background(?:-color)?:\s*"
                  r"(#[0-9a-fA-F]{3,8})", html)
    if m:
        v = norm_hex(m.group(1))
        if v:
            return v
    m = re.search(r"(?m)(^|\n|\}|<style[^>]*>\s*)body\s*\{[^}]*?"
                  r"background(?:-color)?\s*:\s*(#[0-9a-fA-F]{3,8})", html)
    if m:
        v = norm_hex(m.group(2))
        if v:
            return v
    m = re.search(r":root\s*\{[^}]*?--bg\s*:\s*(#[0-9a-fA-F]{6})", html)
    if m:
        v = norm_hex(m.group(1))
        if v:
            return v
    sheets: list[Path] = []
    for link in re.findall(r'<link[^>]*rel="stylesheet"[^>]*>', html)[:1]:
        href = _attr(link, "href") or ""
        if href and not href.startswith(("http", "//")):
            sheets.append((css_dir / href).resolve())
    sheets.append(css_dir / "style.css")
    for f in sheets:
        if not f.is_file():
            continue
        css = f.read_text(encoding="utf8", errors="replace")
        m = re.search(r":root\s*\{[^}]*?--bg\s*:\s*(#[0-9a-fA-F]{6})", css)
        if m:
            v = norm_hex(m.group(1))
            if v:
                return v
    return "#ffffff"


def composite(fg: str, bg: str, alpha: float) -> str:
    """source-over: what the translucent paint actually looks like."""
    out = []
    for i in (1, 3, 5):
        f, b = int(fg[i:i + 2], 16), int(bg[i:i + 2], 16)
        out.append(round(f * alpha + b * (1 - alpha)))
    return "#%02x%02x%02x" % tuple(out)


def eff(r: dict, panel: str) -> str:
    """Effective swatch color: fill-opacity composited over the panel."""
    op = r.get("opacity")
    if op is None or op >= 1:
        return r["fill"]
    return composite(r["fill"], panel, max(op, 0.0))


def panel_of(svg: str, page_bg: str) -> str:
    """A chart card painting its own backdrop wins over the page."""
    vb = VIEWBOX_RE.search(svg)
    area = 0.0
    if vb:
        p = vb.group(1).split()
        if len(p) == 4:
            try:
                area = float(p[2]) * float(p[3])
            except ValueError:
                area = 0.0
    for m in RECT_RE.finditer(svg):
        blob = m.group(1)
        w, h = _fnum(blob, "width"), _fnum(blob, "height")
        fill = norm_hex(_attr(blob, "fill"))
        if w and h and fill and area and w * h >= 0.55 * area:
            return fill
    return page_bg


def legend_entries(svg: str) -> list[dict]:
    """Swatch+label pairs: a small solid-hex rect (4..26px) or circle (r 3..14)
    with a <text> label on its row (baseline within +-14 of the swatch centre,
    starting from the swatch left edge to +86 right of it)."""
    rects = []
    for m in RECT_RE.finditer(svg):
        blob = m.group(1)
        x, y = _fnum(blob, "x"), _fnum(blob, "y")
        w, h = _fnum(blob, "width"), _fnum(blob, "height")
        fill = norm_hex(_attr(blob, "fill"))
        if x is None or y is None or w is None or h is None or not fill:
            continue
        if not (4 <= w <= 26 and 4 <= h <= 26 and w * h <= 400):
            continue
        rects.append({"x": x, "y": y + h / 2, "fill": fill,
                      "opacity": _fnum(blob, "fill-opacity")})
    for m in re.finditer(r"<circle\b([^>]*)>", svg):
        blob = m.group(1)
        cx, cy, r = (_fnum(blob, "cx"), _fnum(blob, "cy"), _fnum(blob, "r"))
        fill = norm_hex(_attr(blob, "fill"))
        if cx is None or cy is None or r is None or not fill:
            continue
        if not (3 <= r <= 14):
            continue
        rects.append({"x": cx - r, "y": cy, "fill": fill,
                      "opacity": _fnum(blob, "fill-opacity")})
    for m in LINE_RE.finditer(svg):
        blob = m.group(1)
        x1, y1, x2, y2 = (_fnum(blob, "x1"), _fnum(blob, "y1"),
                          _fnum(blob, "x2"), _fnum(blob, "y2"))
        stroke = norm_hex(_attr(blob, "stroke"))
        if None in (x1, y1, x2, y2) or not stroke:
            continue
        if abs(y2 - y1) > 1:  # horizontal keys only, not axes/gridlines
            continue
        if not (10 <= abs(x2 - x1) <= 40):
            continue
        rects.append({"x": min(x1, x2), "y": (y1 + y2) / 2, "fill": stroke,
                      "opacity": _fnum(blob, "stroke-opacity")})
    rects.sort(key=lambda s: (round(s["y"], 1), round(s["x"], 1)))
    texts = []
    for m in TEXT_RE.finditer(svg):
        blob, body = m.group(1), m.group(2)
        x, y = _fnum(blob, "x"), _fnum(blob, "y")
        fill = norm_hex(_attr(blob, "fill"))
        if x is None or y is None or not fill:
            continue
        size = _fnum(blob, "font-size") or 16.0
        try:
            weight = float(_attr(blob, "font-weight") or 400)
        except ValueError:
            weight = 400.0
        label = re.sub(r"<[^>]+>|\s+", " ", body).strip()
        if label:
            texts.append({"x": x, "y": y, "fill": fill, "size": size,
                          "weight": weight, "label": label[:60]})
    out, used = [], set()
    for r in rects:
        for j, t in enumerate(texts):
            if j in used:
                continue
            if not (-6 <= t["x"] - r["x"] <= 86 and abs(t["y"] - r["y"]) <= 14):
                continue
            if re.fullmatch(r"[\d.,%\s-]+", t["label"]):
                continue  # axis tick, never a legend label
            out.append({"rect": r, "text": t})
            used.add(j)
            break
    return legend_cluster(out)


def legend_cluster(entries: list[dict]) -> list[dict]:
    """The legend proper: the largest stack of swatch pairs sharing a column
    (|dx|<=2, consecutive dy 8..96) or a row (|dy|<=2, consecutive dx 8..96).
    Isolated chips and scattered data-point circles never form a legend."""
    best: list[dict] = []
    for axis, other in (("x", "y"), ("y", "x")):
        chain: list[dict] = []
        for e in sorted(entries, key=lambda e: (round(e["rect"][axis], 1),
                                                round(e["rect"][other], 1))):
            if chain:
                last = chain[-1]
                same_lane = abs(e["rect"][axis] - last["rect"][axis]) <= 2
                step = e["rect"][other] - last["rect"][other]
                if same_lane and 8 <= step <= 96:
                    chain.append(e)
                    continue
            if len(chain) > len(best):
                best = list(chain)
            chain = [e]
        if len(chain) > len(best):
            best = list(chain)
    if len(best) < 2:
        return []
    return sorted(best, key=lambda e: (round(e["rect"]["y"], 1),
                                       round(e["rect"]["x"], 1)))


def audit_block(page: str, idx: int, svg: str, page_bg: str) -> list[dict]:
    panel = panel_of(svg, page_bg)
    entries = legend_entries(svg)
    viol = []
    if len(entries) < 2:
        return viol
    for i, e in enumerate(entries):
        sw, tx = eff(e["rect"], panel), e["text"]["fill"]
        r_bg = round(ratio(sw, panel), 2)
        if r_bg < SWATCH_MIN:
            viol.append({"law": "LEGEND_SWATCH_LOW_CONTRAST", "page": page,
                         "svg": idx, "panel": panel, "swatch": sw,
                         "label": e["text"]["label"], "ratio": r_bg})
        large = e["text"]["size"] >= 24 or (e["text"]["size"] >= 18.66
                                            and e["text"]["weight"] >= 700)
        thr = TEXT_LARGE if large else TEXT_AA
        r_t = round(ratio(tx, panel), 2)
        if r_t < thr:
            viol.append({"law": "LEGEND_TEXT_AA", "page": page, "svg": idx,
                         "panel": panel, "swatch": sw,
                         "label": e["text"]["label"], "ratio": r_t,
                         "threshold": thr})
        if len(entries) == 2 and i:
            prev = eff(entries[i - 1]["rect"], panel)
            r_adj = round(ratio(sw, prev), 2)
            if r_adj < SWATCH_MIN:
                viol.append({"law": "LEGEND_SWATCH_AMBIGUOUS_ADJ", "page": page,
                             "svg": idx, "panel": panel, "swatch": sw,
                             "adjacent": prev, "label": e["text"]["label"],
                             "ratio": r_adj})
    return viol


def audit(site: Path) -> dict:
    stats = {"schema": SCHEMA, "pages_scanned": 0, "svg_blocks": 0,
             "legend_blocks": 0, "legend_entries": 0, "violations": []}
    if not site.is_dir():
        return stats
    for page in sorted(site.rglob("*.html")):
        html = page.read_text(encoding="utf8", errors="replace")
        blocks = SVG_RE.findall(html)
        stats["pages_scanned"] += 1
        if not blocks:
            continue
        bg = page_background(html, page.parent)
        for idx, svg in enumerate(blocks):
            stats["svg_blocks"] += 1
            n = len(legend_entries(svg))
            if n >= 2:
                stats["legend_blocks"] += 1
                stats["legend_entries"] += n
            stats["violations"].extend(audit_block(page.name, idx, svg, bg))
    for f in sorted(site.rglob("*.svg")):
        if f.name == "favicon.svg":
            continue
        svg = f.read_text(encoding="utf8", errors="replace")
        stats["svg_blocks"] += 1
        rel = str(f.relative_to(site))
        n = len(legend_entries(svg))
        if n >= 2:
            stats["legend_blocks"] += 1
            stats["legend_entries"] += n
        stats["violations"].extend(audit_block(rel, 0, svg, "#ffffff"))
    stats["violations"].sort(key=lambda v: (v["page"], v["svg"], v["law"],
                                            v.get("swatch", "")))
    return stats


def render_md(stats: dict) -> str:
    v = stats["violations"]
    lines = [
        "# SVG chart legend contrast audit (dark-panel resolution)",
        "",
        f"schema: {SCHEMA}",
        f"pages scanned: {stats['pages_scanned']}  inline svg blocks: "
        f"{stats['svg_blocks']}  legend blocks: {stats['legend_blocks']}  "
        f"entries: {stats['legend_entries']}",
        f"**Verdict: {'CLEAN' if not v else 'DIRTY'} — {len(v)} violation(s).**",
        "",
        "## FINDINGS" if v else "## NO FINDINGS",
        "",
    ]
    if v:
        lines += ["|law|page|svg#|panel|swatch(s)|ratio|label|",
                  "|---|---|---|---|---|---|---|"]
        for x in v:
            sw = x.get("swatch", "") + (f"/{x['adjacent']}"
                                        if x.get("adjacent") else "")
            lines.append(f"|{x['law']}|{x['page']}|{x['svg']}|{x['panel']}|"
                         f"{sw}|{x['ratio']}|{x['label']}|")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".", help="repo root (default cwd)")
    ap.add_argument("--site", default="site", help="site dir rel. to --root")
    ap.add_argument("--out", default=None,
                    help="dir for results.json + report.md")
    ap.add_argument("--json", action="store_true", help="stdout JSON summary")
    a = ap.parse_args(argv)
    site = Path(a.root) / a.site
    if not site.is_dir():
        print(f"LEGEND_CONTRAST ERROR: no site dir {site}", file=sys.stderr)
        return 2
    stats = audit(site)
    if a.out:
        od = Path(a.out)
        od.mkdir(parents=True, exist_ok=True)
        (od / "results.json").write_text(
            json.dumps(stats, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf8")
        (od / "report.md").write_text(render_md(stats), encoding="utf8")
    n = len(stats["violations"])
    print(f"LEGEND_CONTRAST {'DIRTY' if n else 'CLEAN'} "
          f"blocks={stats['svg_blocks']} legends={stats['legend_blocks']} "
          f"entries={stats['legend_entries']} violations={n}")
    if a.json:
        print(json.dumps(stats, ensure_ascii=False, sort_keys=True))
    return 1 if n else 0


if __name__ == "__main__":
    raise SystemExit(main())
