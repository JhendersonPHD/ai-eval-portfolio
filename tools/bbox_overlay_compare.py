#!/usr/bin/env python3
"""bbox_overlay_compare.py — Wave 204 (wt4_cua_grounding_v2).

SISTER of w201 bbox_overlay_preview.py: the dispatch focus duplicated the
w201 product, so this wave adds the NEW AXIS — two prediction sets
(A vs B) on the SAME frames — instead of a copy. Predicted-vs-GT overlay
stays; the compare axis adds per-object IoU delta + verdict census +
frame-level regression verdicts.

Pure stdlib (argparse/json/random/pathlib/sys). JSON in -> self-contained
ACCESSIBLE DARK-THEME inline-SVG HTML out. ZERO external CDN: no <link>,
no src=, no @import, no http anywhere (SVG xmlns removed like w201).
Inline <style> only; deterministic (no clock, no paths).

Schema: l3-portfolio/bbox-overlay-compare/v1

MODES (one-of-gate, mode_exclusive when both present):
  explicit  frames[{id,width?,height?,objects[{label,gt,pred_a?,score_a?,
            pred_b?,score_b?}]}] — width defaults 320, height 240 (w201)
  synthetic seed(int>=0) + n_frames(int>=1) -> deterministic cmp_%03d ids,
            k=1+(i%3) objects, gt random boxes, pred_a jittered gt,
            pred_b jittered pred_a (40% chance of a big shift so deltas
            vary); scores round2 via random.Random(seed).
            Gate: synthetic_incomplete when either key missing.

VALIDATION (rc-2 Fail kinds): not_object / bad_schema / mode_exclusive /
  empty_frames / synthetic_incomplete / bad_seed / bad_n_frames /
  bad_version / bad_title / bad_names (dict, keys subset {a,b}, values
  non-empty strings; defaults names = {"a": "A", "b": "B"}) /
  dup_frame_id / bad_frame / bad_frame_id / bad_width / bad_height /
  bad_objects / bad_object / bad_label / bad_box (gt: 4 finite numbers
  bool-rejected, x,y>=0 w,h>0 x+w<=W y+h<=H) / bad_pred_a / bad_pred_b
  (same box law) / bad_score_a / bad_score_b (finite [0,1], rounded 2) /
  io / bad_json (CLI).

COMPUTE LAWS:
  IoU round4 (w201 _iou law). Each pred OPTIONAL independently: iou_x
  None -> never counted in that side's means; verdict "na" when either
  side missing (delta defined only when BOTH preds present).
  MATCH boundary-INCLUSIVE iou >= 0.5 per side (W197 COCO law).
  DELTA = iou_b - iou_a round4 signed; -0.0 normalized to 0.0;
  verdict: >0 "b_better", <0 "a_better", ==0 "flat" EXACT boundary.
  FRAME verdict from match-count delta matches_b - matches_a:
  >0 improved / <0 regressed / ==0 flat (ints, boundary-exact);
  no_data when NEITHER side has any pred on the frame.
  OVERALL verdict same law over totals.
  CENSUS SUMS: obj_census {b_better,a_better,flat,na} sums == n_objects;
  frame_census {improved,regressed,flat,no_data} sums == n_frames;
  delta_mean = mean of non-None object deltas round4 (None when empty).

RENDER LAWS (w201 lineage):
  A11Y TRIAD every frame svg role="img" + aria-labelledby -> unique
  <title id="boc-t-N"> + <desc id="boc-d-N"> (W198 law); desc lists every
  object label / A IoU match-miss-no-pred / B same / delta+verdict,
  escaped-exactly-once; empty frame -> desc "empty frame".
  GEOMETRY viewBox + canvas rect; gt solid #58a6ff; pred_a dashed #f78166
  stroke-dasharray 6 4; pred_b dotted #d2a8ff stroke-dasharray 2 3
  (dash patterns carry the side identity too, colorblind-safe trio).
  LABEL TEXT LAW y-4 when gt y>=12 else y+14, x = gt.x+4.
  Legend: 3 swatches (solid/dashed/dotted) with the display names.
  Tables: per-object IoU A / Match A / IoU B / Match B / Delta (+.4f
  signed, em-dash when None) / Verdict TEXT (never color-only); match
  cells hit/miss classes; frame h2 carries the UPPERCASE verdict word.
  Dark theme #0d1117 + prefers-color-scheme light inversion + @media print.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/bbox-overlay-compare/v1"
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
            pa = [min(max(0, x + rng.randint(-3, 3)), W - w),
                  min(max(0, y + rng.randint(-3, 3)), H - h), w, h]
            shift = rng.randint(-40, 40) if rng.random() < 0.4 \
                else rng.randint(-3, 3)
            pb = [min(max(0, pa[0] + shift), W - w),
                  min(max(0, pa[1] + rng.randint(-6, 6)), H - h), w, h]
            objs.append({
                "label": SYN_LABELS[(i + j) % len(SYN_LABELS)],
                "gt": gt, "pred_a": pa, "pred_b": pb,
                "score_a": round(0.5 + rng.random() * 0.49, 2),
                "score_b": round(0.5 + rng.random() * 0.49, 2)})
        out.append({"id": f"cmp_{i:03d}", "width": W, "height": H,
                    "objects": objs})
    return out


def _box(v: object, W: int, H: int, kind: str, where: str) -> list:
    if not isinstance(v, list) or len(v) != 4 or not all(_num(c) for c in v):
        raise Fail(kind, f"{where}: not a 4-number box")
    x, y, w, h = (float(c) for c in v)
    if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > W or y + h > H:
        raise Fail(kind, f"{where}: box {v} outside canvas {W}x{H}")
    return [x, y, w, h]


def _score(ob: dict, key: str, owhere: str):
    if key not in ob or ob[key] is None:
        return None
    s = ob[key]
    if not _num(s) or not (0.0 <= float(s) <= 1.0):
        raise Fail(f"bad_{key}", f"{owhere}.{key}={s!r}")
    return round(float(s), 2)


def _names(doc: dict) -> dict:
    names = {"a": "A", "b": "B"}
    if "names" not in doc:
        return names
    nm = doc["names"]
    if not isinstance(nm, dict):
        raise Fail("bad_names", "not an object")
    for k in nm:
        if k not in names:
            raise Fail("bad_names", f"unknown key {k!r}")
        v = nm[k]
        if not isinstance(v, str) or not v.strip():
            raise Fail("bad_names", f"names.{k}")
    return {"a": nm["a"].strip() if "a" in nm else "A",
            "b": nm["b"].strip() if "b" in nm else "B"}


def load(doc: dict) -> tuple[str, list[dict], dict]:
    """Validate; return (mode, frames, names). Frames: {id,width,height,
    objects: [{label,gt,pred_a|None,pred_b|None,score_a,score_b,
    iou_a,iou_b,match_a,match_b,delta,verdict}]}."""
    if not isinstance(doc, dict):
        raise Fail("not_object")
    if doc.get("schema") != SCHEMA:
        raise Fail("bad_schema")
    explicit = "frames" in doc
    synth = "seed" in doc or "n_frames" in doc
    if explicit and synth:
        raise Fail("mode_exclusive")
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
    names = _names(doc)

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
            pa = None
            if "pred_a" in ob and ob["pred_a"] is not None:
                pa = _box(ob["pred_a"], W, H, "bad_pred_a",
                          f"{owhere}.pred_a")
            pb = None
            if "pred_b" in ob and ob["pred_b"] is not None:
                pb = _box(ob["pred_b"], W, H, "bad_pred_b",
                          f"{owhere}.pred_b")
            sa = _score(ob, "score_a", owhere)
            sb = _score(ob, "score_b", owhere)
            iou_a = _iou(gt, pa) if pa is not None else None
            iou_b = _iou(gt, pb) if pb is not None else None
            match_a = iou_a >= MATCH_IOU if iou_a is not None else None
            match_b = iou_b >= MATCH_IOU if iou_b is not None else None
            delta = None
            verdict = "na"
            if iou_a is not None and iou_b is not None:
                delta = round(iou_b - iou_a, 4)
                if delta == 0:
                    delta = 0.0  # normalize -0.0
                verdict = ("b_better" if delta > 0
                           else "a_better" if delta < 0 else "flat")
            clean.append({"label": label, "gt": gt,
                          "pred_a": pa, "pred_b": pb,
                          "score_a": sa, "score_b": sb,
                          "iou_a": iou_a, "iou_b": iou_b,
                          "match_a": match_a, "match_b": match_b,
                          "delta": delta, "verdict": verdict})
        out.append({"id": fid, "width": W, "height": H, "objects": clean})
    return mode, out, names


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
        else "Bbox Overlay Compare"


def _version(doc: dict) -> str:
    v = doc.get("version")
    return v.strip() if isinstance(v, str) and v.strip() else ""


# --------------------------------------------------------------------------
# stats
# --------------------------------------------------------------------------

def _frame_verdict(na: int, nb: int, has_a: bool, has_b: bool) -> str:
    if not has_a and not has_b:
        return "no_data"
    return "improved" if nb > na else "regressed" if nb < na else "flat"


def stats(frames: list[dict]) -> dict:
    fr_stats = []
    all_a: list[float] = []
    all_b: list[float] = []
    deltas: list[float] = []
    obj_census = {"b_better": 0, "a_better": 0, "flat": 0, "na": 0}
    frame_census = {"improved": 0, "regressed": 0, "flat": 0, "no_data": 0}
    n_objects = n_pred_a = n_pred_b = 0
    matches_a = matches_b = 0
    for fr in frames:
        objs = fr["objects"]
        ious_a = [o["iou_a"] for o in objs if o["iou_a"] is not None]
        ious_b = [o["iou_b"] for o in objs if o["iou_b"] is not None]
        ma = sum(1 for o in objs if o["match_a"])
        mb = sum(1 for o in objs if o["match_b"])
        v = _frame_verdict(ma, mb, bool(ious_a), bool(ious_b))
        fr_stats.append({"id": fr["id"], "width": fr["width"],
                         "height": fr["height"],
                         "n_objects": len(objs),
                         "n_pred_a": len(ious_a), "n_pred_b": len(ious_b),
                         "mean_iou_a": round(sum(ious_a) / len(ious_a), 4)
                         if ious_a else None,
                         "mean_iou_b": round(sum(ious_b) / len(ious_b), 4)
                         if ious_b else None,
                         "matches_a": ma, "matches_b": mb,
                         "verdict": v})
        all_a.extend(ious_a)
        all_b.extend(ious_b)
        frame_census[v] += 1
        n_objects += len(objs)
        n_pred_a += len(ious_a)
        n_pred_b += len(ious_b)
        matches_a += ma
        matches_b += mb
        for o in objs:
            obj_census[o["verdict"]] += 1
            if o["delta"] is not None:
                deltas.append(o["delta"])
    overall = _frame_verdict(matches_a, matches_b,
                             n_pred_a > 0, n_pred_b > 0)
    return {"frames": fr_stats,
            "totals": {
                "n_objects": n_objects,
                "n_pred_a": n_pred_a, "n_pred_b": n_pred_b,
                "mean_iou_a": round(sum(all_a) / len(all_a), 4)
                if all_a else None,
                "mean_iou_b": round(sum(all_b) / len(all_b), 4)
                if all_b else None,
                "delta_mean": round(sum(deltas) / len(deltas), 4)
                if deltas else None,
                "matches_a": matches_a, "matches_b": matches_b,
                "obj_census": obj_census,
                "frame_census": frame_census,
                "verdict": overall}}


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------

_CSS = """
:root{color-scheme:dark}
body{font:15px/1.5 system-ui,sans-serif;margin:0 auto;max-width:1000px;
padding:1.5rem;color:#e6e8ea;background:#0d1117}
@media (prefers-color-scheme:light){body{color:#1b1f24;background:#fbfbfd}
.boc-canvas{fill:#ffffff}
.boc-gt{stroke:#0969da}
.boc-preda{stroke:#bc4c00}
.boc-predb{stroke:#8250df}
.boc-lbl{fill:#1b1f24}}
h1{font-size:1.4rem;margin:0 0 .25rem}
.sub{color:#9198a1;margin:0 0 1rem}
@media (prefers-color-scheme:light){.sub{color:#57606a}}
h2{font-size:1.05rem;margin:1.4rem 0 .5rem}
.boc-fig{margin:0 0 1.6rem}
.boc-canvas{fill:#161b22}
.boc-gt{fill:none;stroke:#58a6ff;stroke-width:2}
.boc-preda{fill:none;stroke:#f78166;stroke-width:2;stroke-dasharray:6 4}
.boc-predb{fill:none;stroke:#d2a8ff;stroke-width:2;stroke-dasharray:2 3}
.boc-lbl{fill:#e6e8ea;font:12px system-ui,sans-serif}
.boc-legend{display:flex;gap:1.2rem;align-items:center;font-size:.85rem;
color:#9198a1;margin:.4rem 0 1rem;flex-wrap:wrap}
.boc-legend svg{width:34px;height:16px}
table{border-collapse:collapse;width:100%;font-size:.85rem;margin:.4rem 0}
caption{text-align:left;font-weight:600;padding:.3rem 0;color:inherit}
th,td{border:1px solid #30363d;padding:.3rem .5rem;text-align:left}
th{background:#161b22}
@media (prefers-color-scheme:light){th,td{border-color:#d0d7de}
th{background:#f0f3f6}}
td.num{text-align:right;font-variant-numeric:tabular-nums}
.boc-hit{color:#3fb950;font-weight:600}
.boc-miss{color:#f85149;font-weight:600}
.boc-flat{color:#9198a1}
.boc-na{color:#6e7681}
footer{margin-top:1.6rem;color:#9198a1;font-size:.8rem;
border-top:1px solid #30363d;padding-top:.6rem}
@media (prefers-color-scheme:light){footer{color:#57606a;
border-top-color:#d0d7de}}
@media print{body{background:#fff;color:#000}}
"""


def _legend(names: dict) -> str:
    return ('<div class="boc-legend">'
            '<span><svg viewBox="0 0 34 16" role="img" '
            'aria-label="ground truth swatch"><rect class="boc-gt" '
            'x="1" y="1" width="32" height="14"/></svg> ground truth '
            '(solid)</span>'
            f'<span><svg viewBox="0 0 34 16" role="img" '
            f'aria-label="{_esc(names["a"])} swatch"><rect '
            'class="boc-preda" x="1" y="1" width="32" height="14"/></svg> '
            f'{_esc(names["a"])} (dashed)</span>'
            f'<span><svg viewBox="0 0 34 16" role="img" '
            f'aria-label="{_esc(names["b"])} swatch"><rect '
            'class="boc-predb" x="1" y="1" width="32" height="14"/></svg> '
            f'{_esc(names["b"])} (dotted)</span></div>')


def _esc(s: object) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _fmt(v) -> str:
    return "—" if v is None else (f"{v:.4f}".rstrip("0").rstrip(".")
                                  if isinstance(v, float) else str(v))


def _label_y(box: list) -> float:
    x, y, w, h = box
    return y - 4 if y >= 12 else y + 14


_VERDICT_WORDS = {"improved": "IMPROVED", "regressed": "REGRESSED",
                  "flat": "FLAT", "no_data": "NO_DATA"}


def _frame_svg(fi: int, fr: dict, names: dict) -> str:
    W, H = fr["width"], fr["height"]
    tid, did = f"boc-t-{fi}", f"boc-d-{fi}"
    n = len(fr["objects"])
    parts = [f'<title id="{tid}">Frame {_esc(fr["id"])} — {n} '
             f'objects</title>']
    desc = []
    for o in fr["objects"]:
        if o["iou_a"] is None and o["iou_b"] is None:
            desc.append(f"{o['label']} no-pred")
            continue
        seg = [o["label"]]
        for side, iou, match in (("A", o["iou_a"], o["match_a"]),
                                 ("B", o["iou_b"], o["match_b"])):
            if iou is None:
                seg.append(f"{side}=no-pred")
            else:
                seg.append(f"{side}={iou:.4f} "
                           f"({'match' if match else 'miss'})")
        if o["delta"] is not None:
            who = names["b"] if o["verdict"] == "b_better" \
                else names["a"] if o["verdict"] == "a_better" else "flat"
            seg.append(f"delta={o['delta']:+.4f} ({who})")
        desc.append(" ".join(seg))
    parts.append(f'<desc id="{did}">'
                 f'{_esc("; ".join(desc)) or "empty frame"}</desc>')
    parts.append(f'<rect class="boc-canvas" x="0" y="0" width="{W}" '
                 f'height="{H}"/>')
    for o in fr["objects"]:
        gx, gy, gw, gh = o["gt"]
        parts.append(f'<rect class="boc-gt" x="{_fmt(gx)}" y="{_fmt(gy)}" '
                     f'width="{_fmt(gw)}" height="{_fmt(gh)}"/>')
        for key, cls in (("pred_a", "boc-preda"), ("pred_b", "boc-predb")):
            if o[key] is not None:
                px, py, pw, ph = o[key]
                parts.append(f'<rect class="{cls}" x="{_fmt(px)}" '
                             f'y="{_fmt(py)}" width="{_fmt(pw)}" '
                             f'height="{_fmt(ph)}"/>')
        txt = (f"{o['label']} A={_fmt(o['iou_a'])} B={_fmt(o['iou_b'])}")
        parts.append(f'<text class="boc-lbl" x="{_fmt(o["gt"][0] + 4)}" '
                     f'y="{_fmt(_label_y(o["gt"]))}">{_esc(txt)}</text>')
    return (f'<svg viewBox="0 0 {W} {H}" role="img" '
            f'aria-labelledby="{tid} {did}">'
            f'{"".join(parts)}</svg>')


def _side_cells(iou, match) -> str:
    if iou is None:
        return '<td>no pred</td><td>—</td>'
    cls = "boc-hit" if match else "boc-miss"
    word = "match" if match else "miss"
    return (f'<td class="num">{iou:.4f}</td>'
            f'<td><span class="{cls}">{word}</span></td>')


def _verdict_cell(o: dict, names: dict) -> str:
    if o["verdict"] == "na":
        return '<td class="boc-na">n/a</td>'
    if o["verdict"] == "flat":
        return '<td class="boc-flat">flat</td>'
    who = names["b"] if o["verdict"] == "b_better" else names["a"]
    cls = "boc-hit" if o["verdict"] == "b_better" else "boc-miss"
    return f'<td class="{cls}">{_esc(who)} better</td>'


def _frame_table(fr: dict, names: dict) -> str:
    rows = []
    for o in fr["objects"]:
        delta = ("—" if o["delta"] is None
                 else f'<td class="num">{o["delta"]:+.4f}</td>')
        rows.append(f'<tr><th scope="row">{_esc(o["label"])}</th>'
                    + _side_cells(o["iou_a"], o["match_a"])
                    + _side_cells(o["iou_b"], o["match_b"])
                    + delta + _verdict_cell(o, names) + "</tr>")
    return ('<table><caption>Object compare — IoU boundary-inclusive '
            f'(&ge; {MATCH_IOU}) per side; &Delta; = '
            f'{_esc(names["b"])} &minus; {_esc(names["a"])}</caption>'
            '<tr><th scope="col">Label</th>'
            f'<th scope="col" class="num">IoU {_esc(names["a"])}</th>'
            f'<th scope="col">Match {_esc(names["a"])}</th>'
            f'<th scope="col" class="num">IoU {_esc(names["b"])}</th>'
            f'<th scope="col">Match {_esc(names["b"])}</th>'
            '<th scope="col" class="num">&Delta;</th>'
            '<th scope="col">Verdict</th></tr>'
            + "".join(rows) + "</table>")


def _figures(frames: list[dict], names: dict) -> str:
    out = []
    for fi, fr in enumerate(frames):
        v = _frame_verdict(
            sum(1 for o in fr["objects"] if o["match_a"]),
            sum(1 for o in fr["objects"] if o["match_b"]),
            any(o["iou_a"] is not None for o in fr["objects"]),
            any(o["iou_b"] is not None for o in fr["objects"]))
        out.append(f'<figure class="boc-fig"><h2>Frame {_esc(fr["id"])} '
                   f'({_esc(str(fr["width"]))}&times;'
                   f'{_esc(str(fr["height"]))}) &mdash; '
                   f'{_VERDICT_WORDS[v]}</h2>'
                   f'{_frame_svg(fi, fr, names)}'
                   f'{_frame_table(fr, names)}</figure>')
    return "".join(out)


def render_html(doc: dict, mode: str, frames: list[dict], names: dict,
                snippet: bool = False) -> str:
    st = stats(frames)
    t = st["totals"]
    title = _esc(_title(doc))
    version = _version(doc)
    style = f"<style>{_CSS}</style>"
    if snippet:
        return style + _legend(names) + _figures(frames, names)
    sub = (f'{t["n_objects"]} objects &middot; {len(frames)} frames '
           f'&middot; mode {_esc(mode)} &middot; mean IoU '
           f'{_esc(_fmt(t["mean_iou_a"]))} vs {_esc(_fmt(t["mean_iou_b"]))}'
           f' &middot; overall {_VERDICT_WORDS[t["verdict"]]}'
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
{_legend(names)}
{_figures(frames, names)}
<footer>schema {_esc(SCHEMA)} &middot; deterministic output (no clock, no
paths) &middot; zero-CDN single file</footer>
</body>
</html>
"""


def render(doc: dict, snippet: bool = False) -> tuple[str, str, dict]:
    mode, frames, names = load(doc)
    st = stats(frames)
    html = render_html(doc, mode, frames, names, snippet)
    env = {
        "schema": SCHEMA,
        "title": _title(doc),
        "version": _version(doc),
        "mode": mode,
        "names": names,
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
    tmp = path.with_name(path.name + ".tmp-boc")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="bbox-overlay compare frames JSON")
    ap.add_argument("--snippet", action="store_true",
                    help="emit only <style> + legend + figures (no chrome)")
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
        print(f"boc: no such file: {args.input}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as e:
        print(f"boc: bad_json: {e}", file=sys.stderr)
        return 2
    except Fail as e:
        print(f"boc: {e}", file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out)
        try:
            out.mkdir(parents=True, exist_ok=True)
            _atomic_write(out / "preview.html", html)
        except OSError as e:
            print(f"boc: io: {e}", file=sys.stderr)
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