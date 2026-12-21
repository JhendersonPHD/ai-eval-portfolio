#!/usr/bin/env python3
"""bbox_overlay_preview.py — Wave 201 (wt4_cua_grounding_v2).

Bbox-overlay annotation preview: pure-stdlib JSON -> accessible
DARK-THEME inline-SVG HTML preview drawing ground-truth (solid) vs
predicted (dashed) boxes on synthetic canvas frames. ZERO external CDN:
no <link>, no src=, no @import, no http refs; inline <style> only.

LAWS (pinned by test_bbox_overlay_preview_pins.py):
- SCHEMA  l3-portfolio/bbox-overlay-preview/v1 exact.
- MODES   explicit ``frames`` XOR synthetic (``seed`` + ``n_frames``);
  one-of-gate ``synthetic_incomplete``; synthetic ids ``frm_%03d``.
- VALIDATION  dup_frame_id / bad_frame / bad_frame_id / bad_width /
  bad_height / bad_objects / bad_object / bad_label / bad_box (4 finite
  numbers, bool-rejected, x,y >= 0, w,h > 0, x+w <= W, y+h <= H) /
  bad_pred (same box law) / bad_score (finite [0,1] bool-rejected).
  PRED is OPTIONAL: missing pred renders gt-only, IoU null, never
  counted in matches.
- IOU     intersection/union round4. MATCH law: IoU >= 0.5
  boundary-INCLUSIVE (Wave 197 COCO law).
- A11Y TRIAD  every <svg> role="img" + aria-labelledby pointing at a
  unique <title id> + <desc id> (Wave 198 law). Title = "Frame {id} —
  N objects"; desc lists per object "label IoU=x (match|miss|no-pred)".
- GEOMETRY  viewBox="0 0 W H"; canvas rect; gt rect solid
  (class bop-gt, color #58a6ff), pred rect dashed
  (class bop-pred, stroke-dasharray="6 4", color #f78166 — the
  colorblind-safe pair); LABEL TEXT law: y >= 12 -> text at y-4
  (above box), else y+14 (inside top); text = "{label} IoU={iou}"
  or "{label}" when no pred; escaped exactly once.
- DARK THEME  page defaults dark (#0d1117 bg / #e6e8ea text) with
  prefers-color-scheme light inversion; legend explains solid=GT,
  dashed=Pred.
- ZERO-CDN  no <link / src= / @import / http anywhere in markup.
- TABLES  per-frame object table: caption + scope="col" x4
  (Label/IoU/Match/Score) + scope="row" per label cell.
- SNIPPET  --snippet emits ONLY <style> + figures (no doctype/head/
  h1/footer); default emits the full page.
- DETERMINISM  byte-identical; footer carries schema + determinism
  note; NO clock, NO /home path.
- CLI     rc 0 ok / 2 named failures; --out atomic .tmp-bop write +
  stderr "wrote" receipt; --json envelope-only stdout; --out + --json
  combinable; --quiet kills the receipt.

Grounding: search_hub web 2026-12-21 — weak hits disclosed
(docs.thi.ng/umbrella SVG visualization patterns); the a11y triad and
first-appearance laws reuse Wave 198 (svg_aria_enhancer) and Wave 197
(grounding_filter_table COCO boundary-inclusive match law).

Usage:
  bbox_overlay_preview.py INPUT.json [--snippet] [--out DIR]
                          [--json] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/bbox-overlay-preview/v1"
MATCH_IOU = 0.5

SYN_LABELS = ("cat", "dog", "person", "car")


class Fail(Exception):
    def __init__(self, kind: str, detail: str = "") -> None:
        super().__init__(f"{kind}: {detail}" if detail else kind)
        self.kind = kind


# --------------------------------------------------------------------------
# load + validate
# --------------------------------------------------------------------------

def _num(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _synth(seed: int, n: int) -> list[dict]:
    import random

    rng = random.Random(seed)
    W, H = 320, 240
    out = []
    for i in range(n):
        objs = []
        k = 1 + (i % 3)
        for j in range(k):
            w = 40 + rng.randint(0, 80)
            h = 30 + rng.randint(0, 60)
            x = rng.randint(0, W - w)
            y = rng.randint(0, H - h)
            gt = [x, y, w, h]
            if rng.random() < 0.3:  # deliberate miss
                px = min(max(0, x + rng.randint(-60, 60)), W - w)
                py = min(max(0, y + rng.randint(-40, 40)), H - h)
                pred = [px, py, w, h]
            else:
                pred = [x + rng.randint(-3, 3), y + rng.randint(-3, 3),
                        max(4, w + rng.randint(-6, 6)),
                        max(4, h + rng.randint(-6, 6))]
                pred[2] = min(pred[2], W - pred[0])
                pred[3] = min(pred[3], H - pred[1])
            objs.append({"label": SYN_LABELS[(i + j) % len(SYN_LABELS)],
                         "gt": gt, "pred": pred,
                         "score": round(0.5 + rng.random() * 0.49, 2)})
        out.append({"id": f"frm_{i:03d}", "width": W, "height": H,
                    "objects": objs})
    return out


def _box(v: object, W: int, H: int, kind: str, where: str) -> list:
    if not isinstance(v, list) or len(v) != 4 or not all(_num(c) for c in v):
        raise Fail(kind, f"{where}: not a 4-number box")
    x, y, w, h = (float(c) for c in v)
    if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > W or y + h > H:
        raise Fail(kind, f"{where}: box {v} outside canvas {W}x{H}")
    return [x, y, w, h]


def load(doc: dict) -> tuple[str, list[dict]]:
    """Validate; return (mode, frames). Frames: {id,width,height,objects:
    [{label,gt,pred|None,score|None,iou|None,match|None}]}. """
    if not isinstance(doc, dict):
        raise Fail("not_object")
    if doc.get("schema") != SCHEMA:
        raise Fail("bad_schema")
    explicit = "frames" in doc
    synth = "seed" in doc or "n_frames" in doc
    if explicit:
        frames = doc["frames"]
        if not isinstance(frames, list) or not frames:
            raise Fail("empty_frames")
        mode = "explicit"
    elif synth:
        if "seed" not in doc or "n_frames" not in doc:
            raise Fail("synthetic_incomplete")
        seed, n = doc["seed"], doc["n_frames"]
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise Fail("bad_seed")
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise Fail("bad_n_frames")
        frames = _synth(seed, n)
        mode = "synthetic"
    else:
        raise Fail("empty_frames")

    if "version" in doc and (not isinstance(doc["version"], str)
                             or not doc["version"].strip()):
        raise Fail("bad_version")
    if "title" in doc and (not isinstance(doc["title"], str)
                           or not doc["title"].strip()):
        raise Fail("bad_title")

    seen: set[str] = set()
    out: list[dict] = []
    for fi, fr in enumerate(frames):
        where = f"frames[{fi}]"
        if not isinstance(fr, dict):
            raise Fail("bad_frame", where)
        fid = fr.get("id")
        if not isinstance(fid, str) or not fid.strip():
            raise Fail("bad_frame_id", f"{where}.id")
        if fid in seen:
            raise Fail("dup_frame_id", fid)
        seen.add(fid)
        W = fr.get("width", 320)
        H = fr.get("height", 240)
        if not _num(W) or W < 1 or not _num(H) or H < 1:
            raise Fail("bad_width" if not _num(W) or W < 1 else "bad_height",
                       f"{where}")
        W, H = int(W), int(H)
        objs = fr.get("objects", [])
        if not isinstance(objs, list):
            raise Fail("bad_objects", f"{where}.objects")
        clean = []
        for oj, ob in enumerate(objs):
            owhere = f"{where}.objects[{oj}]"
            if not isinstance(ob, dict):
                raise Fail("bad_object", owhere)
            label = ob.get("label")
            if not isinstance(label, str) or not label.strip():
                raise Fail("bad_label", f"{owhere}.label")
            gt = _box(ob.get("gt"), W, H, "bad_box", f"{owhere}.gt")
            pred = None
            if "pred" in ob and ob["pred"] is not None:
                pred = _box(ob["pred"], W, H, "bad_pred", f"{owhere}.pred")
            score = None
            if "score" in ob and ob["score"] is not None:
                s = ob["score"]
                if not _num(s) or not (0.0 <= float(s) <= 1.0):
                    raise Fail("bad_score", f"{owhere}.score={s!r}")
                score = round(float(s), 2)
            iou = None
            match = None
            if pred is not None:
                iou = _iou(gt, pred)
                match = iou >= MATCH_IOU
            clean.append({"label": label, "gt": gt, "pred": pred,
                          "score": score, "iou": iou, "match": match})
        out.append({"id": fid, "width": W, "height": H, "objects": clean})
    return mode, out


def _iou(a: list, b: list) -> float:
    ax2, ay2 = a[0] + a[2], a[1] + a[3]
    bx2, by2 = b[0] + b[2], b[1] + b[3]
    ix = max(0.0, min(ax2, bx2) - max(a[0], b[0]))
    iy = max(0.0, min(ay2, by2) - max(a[1], b[1]))
    inter = ix * iy
    union = a[2] * a[3] + b[2] * b[3] - inter
    return round(inter / union, 4) if union > 0 else 0.0


def _title(doc: dict) -> str:
    t = doc.get("title")
    return t.strip() if isinstance(t, str) and t.strip() \
        else "Bbox Overlay Preview"


def _version(doc: dict) -> str:
    v = doc.get("version")
    return v.strip() if isinstance(v, str) and v.strip() else ""


# --------------------------------------------------------------------------
# stats
# --------------------------------------------------------------------------

def stats(frames: list[dict]) -> dict:
    fr_stats = []
    all_ious = []
    matches = 0
    n_with_pred = 0
    n_objects = 0
    for fr in frames:
        ious = [o["iou"] for o in fr["objects"] if o["iou"] is not None]
        m = sum(1 for o in fr["objects"] if o["match"])
        fr_stats.append({"id": fr["id"], "width": fr["width"],
                         "height": fr["height"],
                         "n_objects": len(fr["objects"]),
                         "mean_iou": round(sum(ious) / len(ious), 4)
                         if ious else None,
                         "matches": m})
        all_ious.extend(ious)
        matches += m
        n_with_pred += len(ious)
        n_objects += len(fr["objects"])
    return {"frames": fr_stats,
            "totals": {"n_objects": n_objects, "n_with_pred": n_with_pred,
                       "mean_iou": round(sum(all_ious) / len(all_ious), 4)
                       if all_ious else None,
                       "matches": matches}}


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------

_CSS = """
:root{color-scheme:dark}
body{font:15px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1000px;
padding:1.5rem;color:#e6e8ea;background:#0d1117}
@media (prefers-color-scheme:light){body{color:#1b1f24;background:#fbfbfd}
.bop-canvas{fill:#ffffff}
.bop-gt{stroke:#0969da}
.bop-pred{stroke:#bc4c00}
.bop-lbl{fill:#1b1f24}}
h1{font-size:1.4rem;margin:0 0 .25rem}
.sub{color:#9198a1;margin:0 0 1rem}
@media (prefers-color-scheme:light){.sub{color:#57606a}}
h2{font-size:1.05rem;margin:1.4rem 0 .5rem}
.bop-fig{margin:0 0 1.6rem}
.bop-canvas{fill:#161b22}
.bop-gt{fill:none;stroke:#58a6ff;stroke-width:2}
.bop-pred{fill:none;stroke:#f78166;stroke-width:2;stroke-dasharray:6 4}
.bop-lbl{fill:#e6e8ea;font:12px system-ui,sans-serif}
.bop-legend{display:flex;gap:1.2rem;align-items:center;font-size:.85rem;
color:#9198a1;margin:.4rem 0 1rem}
.bop-legend svg{width:34px;height:16px}
table{border-collapse:collapse;width:100%;font-size:.9rem;margin:.4rem 0}
caption{text-align:left;font-weight:600;padding:.3rem 0;color:inherit}
th,td{border:1px solid #30363d;padding:.35rem .55rem;text-align:left}
th{background:#161b22}
@media (prefers-color-scheme:light){th,td{border-color:#d0d7de}
th{background:#f0f3f6}}
td.num{text-align:right;font-variant-numeric:tabular-nums}
.bop-hit{color:#3fb950;font-weight:600}
.bop-miss{color:#f85149;font-weight:600}
footer{margin-top:1.6rem;color:#9198a1;font-size:.8rem;
border-top:1px solid #30363d;padding-top:.6rem}
@media (prefers-color-scheme:light){footer{color:#57606a;
border-top-color:#d0d7de}}
@media print{body{background:#fff;color:#000}}
"""

_LEGEND = """<div class="bop-legend"><span><svg viewBox="0 0 34 16" role="img" aria-label="ground truth swatch"><rect class="bop-gt" x="1" y="1" width="32" height="14"/></svg> ground truth (solid)</span><span><svg viewBox="0 0 34 16" role="img" aria-label="prediction swatch"><rect class="bop-pred" x="1" y="1" width="32" height="14"/></svg> prediction (dashed)</span></div>"""


def _esc(s: object) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _fmt(v) -> str:
    return "—" if v is None else (f"{v:.4f}".rstrip("0").rstrip(".")
                                  if isinstance(v, float) else str(v))


def _label_y(box: list) -> float:
    x, y, w, h = box
    return y - 4 if y >= 12 else y + 14


def _frame_svg(fi: int, fr: dict) -> str:
    W, H = fr["width"], fr["height"]
    tid, did = f"bop-t-{fi}", f"bop-d-{fi}"
    n = len(fr["objects"])
    parts = [f'<title id="{tid}">Frame {_esc(fr["id"])} — {n} objects</title>']
    desc = []
    for o in fr["objects"]:
        if o["iou"] is None:
            desc.append(f"{o['label']} no-pred")
        else:
            desc.append(f"{o['label']} IoU={o['iou']:.4f} "
                        f"({'match' if o['match'] else 'miss'})")
    parts.append(f'<desc id="{did}">{_esc("; ".join(desc)) or "empty frame"}</desc>')
    parts.append(f'<rect class="bop-canvas" x="0" y="0" width="{W}" '
                 f'height="{H}"/>')
    for o in fr["objects"]:
        gx, gy, gw, gh = o["gt"]
        parts.append(f'<rect class="bop-gt" x="{_fmt(gx)}" y="{_fmt(gy)}" '
                     f'width="{_fmt(gw)}" height="{_fmt(gh)}"/>')
        if o["pred"] is not None:
            px, py, pw, ph = o["pred"]
            parts.append(f'<rect class="bop-pred" x="{_fmt(px)}" '
                         f'y="{_fmt(py)}" width="{_fmt(pw)}" '
                         f'height="{_fmt(ph)}"/>')
        txt = (f"{o['label']} IoU={o['iou']:.4f}" if o["iou"] is not None
               else o["label"])
        parts.append(f'<text class="bop-lbl" x="{_fmt(o["gt"][0] + 4)}" '
                     f'y="{_fmt(_label_y(o["gt"]))}">{_esc(txt)}</text>')
    return (f'<svg viewBox="0 0 {W} {H}" role="img" '
            f'aria-labelledby="{tid} {did}">'
            f'{"".join(parts)}</svg>')


def _frame_table(fr: dict) -> str:
    rows = []
    for o in fr["objects"]:
        if o["iou"] is None:
            cell = '<td>no pred</td><td>—</td>'
        else:
            cls = "bop-hit" if o["match"] else "bop-miss"
            word = "match" if o["match"] else "miss"
            cell = (f'<td class="num">{o["iou"]:.4f}</td>'
                    f'<td><span class="{cls}">{word}</span></td>')
        score = "—" if o["score"] is None else f"{o['score']:.2f}"
        rows.append(f'<tr><th scope="row">{_esc(o["label"])}</th>{cell}'
                    f'<td class="num">{score}</td></tr>')
    return ('<table><caption>Object matches — IoU boundary-inclusive '
            f'(&ge; {MATCH_IOU})</caption><tr><th scope="col">Label</th>'
            '<th scope="col" class="num">IoU</th>'
            '<th scope="col">Match</th>'
            '<th scope="col" class="num">Score</th></tr>'
            + "".join(rows) + "</table>")


def _figures(frames: list[dict]) -> str:
    out = []
    for fi, fr in enumerate(frames):
        out.append(f'<figure class="bop-fig"><h2>Frame {_esc(fr["id"])} '
                   f'({_esc(str(fr["width"]))}&times;{_esc(str(fr["height"]))})'
                   f'</h2>{_frame_svg(fi, fr)}{_frame_table(fr)}</figure>')
    return "".join(out)


def render_html(doc: dict, mode: str, frames: list[dict],
                snippet: bool = False) -> str:
    st = stats(frames)
    t = st["totals"]
    title = _esc(_title(doc))
    version = _version(doc)
    style = f"<style>{_CSS}</style>"
    if snippet:
        return (style + _LEGEND + _figures(frames))
    sub = (f'{t["n_objects"]} objects &middot; {len(frames)} frames &middot; '
           f'mode {_esc(mode)} &middot; mean IoU {_esc(_fmt(t["mean_iou"]))}'
           f' &middot; {t["matches"]} matches'
           f'{f" &middot; v{_esc(version)}" if version else ""}')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
{style}
</head>
<body>
<h1>{title}</h1>
<p class="sub">{sub}</p>
{_LEGEND}
{_figures(frames)}
<footer>schema {_esc(SCHEMA)} &middot; deterministic output (no clock, no
paths) &middot; zero-CDN single file</footer>
</body>
</html>
"""


def render(doc: dict, snippet: bool = False) -> tuple[str, str, dict]:
    mode, frames = load(doc)
    st = stats(frames)
    html = render_html(doc, mode, frames, snippet)
    env = {
        "schema": SCHEMA,
        "title": _title(doc),
        "version": _version(doc),
        "mode": mode,
        "n_frames": len(frames),
        "frames": st["frames"],
        "totals": st["totals"],
        "html_bytes": len(html.encode("utf-8")),
    }
    return mode, html, env


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp-bop")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="bbox-overlay frames JSON")
    ap.add_argument("--snippet", action="store_true",
                    help="emit only <style> + figures (no page chrome)")
    ap.add_argument("--out", metavar="DIR", help="write preview.html here")
    ap.add_argument("--json", action="store_true",
                    help="print the stats envelope as JSON")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        src = Path(args.input)
        doc = json.loads(src.read_text(encoding="utf-8"))
        mode, html, env = render(doc, args.snippet)
    except FileNotFoundError:
        print(f"bop: no such file: {args.input}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"bop: bad_json: {e}", file=sys.stderr)
        return 2
    except Fail as e:
        print(f"bop: {e}", file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out)
        try:
            out.mkdir(parents=True, exist_ok=True)
            _atomic_write(out / "preview.html", html)
        except OSError as e:
            print(f"bop: io: {e}", file=sys.stderr)
            return 2
        if not args.quiet:
            print(f"wrote {out / 'preview.html'}", file=sys.stderr)
    elif not args.json:
        print(html, end="")

    if args.json:
        print(json.dumps(env, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
