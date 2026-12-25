#!/usr/bin/env python3
"""mm2 wave 81 — build the cua-ruler-bench Retina DPR + sticky-header explorer card.

Grounded in the wt4 cua-ruler-bench W335-W341 laws (read-only source):
  * W336 dpr_matrix    — device = client * dpr; delta_vs_baseline ==
                         center * (dpr - 1) EXACT; device centers monotone
                         in dpr; containment census per viewport (half-open).
  * W335 scroll_sticky — client = doc - parent_scroll; sticky band
                         [0, header_px) occludes; iframe doc -> parent
                         client = origin + doc - iframe_scroll; composed
                         offset = origin + parent_scroll - iframe_scroll.
  * W340 offset_matrix — calibrated_click(device) == center (zero-offset
                         round-trip law) across the FULL 1x/1.5x/2x/3x ladder
                         (wave 94: the 3x rung was missing even though the
                         H1 claims 1x/1.5x/2x/3x coordinate-offset).

Emits THREE artifacts, all deterministic (no clock, no randomness):
  site/cua-dpr-sticky-explorer.html      zero-CDN interactive card
  site/cua-dpr-sticky-explorer-data.js   embedded payload (window.CUA_DPR_STICKY)
  site/cua-dpr-sticky-explorer-data.json payload as checked-in JSON

Payload schema: l3-portfolio/cua-dpr-sticky-explorer/v1

Exit codes: 0 ok, 2 usage/validation failure (fail-closed, writes nothing).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "l3-portfolio/cua-dpr-sticky-explorer/v1"
DPRS: Tuple[float, ...] = (1.0, 1.5, 2.0, 3.0)
OFFSET_DPRS: Tuple[float, ...] = (1.0, 1.5, 2.0, 3.0)
VIEWPORTS: Tuple[Tuple[str, int, int], ...] = (
    ("mobile-390x844", 390, 844),
    ("tablet-834x1194", 834, 1194),
    ("laptop-1280x800", 1280, 800),
)
ZERO_TOL = 1e-9


class BuildError(Exception):
    """Fail-closed validation error (rc 2)."""


# ---------------------------------------------------------------- W336 laws
def scaled(value: float, factor: float) -> Any:
    out = value * factor
    if isinstance(out, float) and out.is_integer():
        return int(out)
    return out


def scale_bbox(bbox: Sequence[float], factor: float) -> List[Any]:
    if len(bbox) != 4:
        raise BuildError(f"bbox must have 4 components, got {bbox!r}")
    if factor <= 0:
        raise BuildError(f"scale factor must be > 0, got {factor}")
    return [scaled(v, factor) for v in bbox]


def center_of(bbox: Sequence[float]) -> List[float]:
    x, y, w, h = bbox
    return [x + w / 2.0, y + h / 2.0]


def fully_contained(bbox: Sequence[float], width: int, height: int) -> bool:
    x, y, w, h = bbox
    return x >= 0 and y >= 0 and (x + w) <= width and (y + h) <= height


def dpr_matrix_rows(elements: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for el in elements:
        bbox = list(el["bbox"])
        center = center_of(bbox)
        for name, width, height in VIEWPORTS:
            for dpr in DPRS:
                bbox_device = scale_bbox(bbox, float(dpr))
                center_device = [c * float(dpr) for c in center]
                rows.append({
                    "element_id": el["id"],
                    "mark": el["mark"],
                    "label": el["label"],
                    "viewport": name,
                    "dpr": float(dpr),
                    "status": "visible" if fully_contained(bbox, width, height) else "oob",
                    "bbox": bbox,
                    "bbox_device": bbox_device,
                    "center": center,
                    "center_device": center_device,
                    "delta_vs_baseline": [center_device[i] - center[i] for i in (0, 1)],
                })
    return rows


def dpr_matrix_regression(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    order: List[str] = []
    by_el: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        if r["element_id"] not in by_el:
            by_el[r["element_id"]] = []
            order.append(r["element_id"])
        by_el[r["element_id"]].append(r)
    elements = []
    for eid in order:
        rs = by_el[eid]
        linearity = all(
            r["delta_vs_baseline"] == [c * (r["dpr"] - 1.0) for c in r["center"]]
            for r in rs
        )
        monotonic = True
        by_vp: Dict[str, List[Dict[str, Any]]] = {}
        vp_order: List[str] = []
        for r in rs:
            if r["viewport"] not in by_vp:
                by_vp[r["viewport"]] = []
                vp_order.append(r["viewport"])
            by_vp[r["viewport"]].append(r)
        for v in vp_order:
            vr = sorted(by_vp[v], key=lambda r: r["dpr"])
            for a, b in zip(vr, vr[1:]):
                if any(b["center_device"][i] < a["center_device"][i] for i in (0, 1)):
                    monotonic = False
        visible = sum(1 for r in rs if r["status"] == "visible")
        elements.append({
            "element_id": eid,
            "mark": rs[0]["mark"],
            "label": rs[0]["label"],
            "cells": len(rs),
            "linearity_exact": linearity,
            "monotonic_device_centers": monotonic,
            "visible_cells": visible,
            "oob_cells": len(rs) - visible,
        })
    return {
        "law": "center_device - center_baseline == center * (dpr - 1) exact; "
               "device centers monotone per viewport dpr ladder; containment census per viewport",
        "elements": elements,
        "cells_total": len(rows),
    }


# ---------------------------------------------------------------- W340 laws
def offset_matrix_rows(elements: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for el in elements:
        bbox = list(el["bbox"])
        center = center_of(bbox)
        for name, width, height in VIEWPORTS:
            for dpr in OFFSET_DPRS:
                dpr_f = float(dpr)
                device = [c * dpr_f for c in center]
                round_trip = [device[0] / dpr_f, device[1] / dpr_f]
                rows.append({
                    "element_id": el["id"],
                    "mark": el["mark"],
                    "viewport": name,
                    "dpr": dpr_f,
                    "status": "visible" if fully_contained(bbox, width, height) else "oob",
                    "center": center,
                    "center_device": device,
                    "round_trip": round_trip,
                    "offset": [round_trip[i] - center[i] for i in (0, 1)],
                })
    return rows


def offset_matrix_regression(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    zero = True
    order: List[Tuple[str, float]] = []
    groups: Dict[Tuple[str, float], List[float]] = {}
    for r in rows:
        for v in r["offset"]:
            if abs(v) > ZERO_TOL:
                zero = False
        key = (r["viewport"], r["dpr"])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].extend(abs(v) for v in r["offset"])
    summary = [{
        "viewport": k[0],
        "dpr": k[1],
        "cells": len(groups[k]) // 2,
        "all_zero": all(v <= ZERO_TOL for v in groups[k]),
        "max_abs_offset": max(groups[k]) if groups[k] else 0.0,
    } for k in order]
    return {
        "law": "calibrated_click(device) == center; device = center * dpr",
        "cells": len(rows),
        "zero_offset_law": zero,
        "summary": summary,
    }


# ---------------------------------------------------------------- W335 laws
def sticky_is_occluded(header_px: int, client_y: int) -> bool:
    return 0 <= client_y < header_px


def iframe_client_xy(origin: Sequence[int], iscroll: Sequence[int], doc_xy: Sequence[int]) -> Tuple[int, int]:
    return (origin[0] + doc_xy[0] - iscroll[0], origin[1] + doc_xy[1] - iscroll[1])


def composed_offset(origin: Sequence[int], iscroll: Sequence[int], pscroll: Sequence[int]) -> Tuple[int, int]:
    return (origin[0] + pscroll[0] - iscroll[0], origin[1] + pscroll[1] - iscroll[1])


def sticky_rows(fixture: Dict[str, Any]) -> Dict[str, Any]:
    st = fixture["sticky"]
    pscroll = fixture["parent_scroll"]
    header_px = st["header_px"]
    origin = st["iframe_origin"]
    iscroll = st["iframe_scroll"]
    rows = []
    for el in fixture["elements"]:
        x, y, w, h = el["bbox"]
        center = (x + w // 2, y + h // 2)
        in_frame = bool(el.get("in_iframe", False))
        if in_frame:
            client = iframe_client_xy(origin, iscroll, center)
            doc = (client[0] + pscroll[0], client[1] + pscroll[1])
        else:
            client = (center[0] - pscroll[0], center[1] - pscroll[1])
            doc = center
        rows.append({
            "id": el["id"],
            "mark": el["mark"],
            "label": el["label"],
            "in_iframe": in_frame,
            "bbox": el["bbox"],
            "center_doc_source": list(center),
            "iframe_client": list(client) if in_frame else None,
            "parent_client": list(client),
            "parent_doc": list(doc),
            "occluded": sticky_is_occluded(header_px, client[1]),
            "offscreen": client[1] < 0,
        })
    return {
        "law": "client = doc - parent_scroll; sticky band [0, header_px) occludes; "
               "iframe doc -> parent client = origin + doc - iframe_scroll; "
               "composed offset = origin + parent_scroll - iframe_scroll",
        "frame": {
            "header_px": header_px,
            "iframe_origin": origin,
            "iframe_scroll": iscroll,
            "parent_scroll": pscroll,
            "viewport": [fixture["viewport"]["width"], fixture["viewport"]["height"]],
        },
        "composed_offset": list(composed_offset(origin, iscroll, pscroll)),
        "first_clickable_y": header_px,
        "rows": rows,
    }


# ---------------------------------------------------------------- payload
def build_payload(dpr_fix: Dict[str, Any], sticky_fix: Dict[str, Any]) -> Dict[str, Any]:
    elements = dpr_fix["elements"]
    rows = dpr_matrix_rows(elements)
    dpr_reg = dpr_matrix_regression(rows)
    off_rows = offset_matrix_rows(elements)
    off_reg = offset_matrix_regression(off_rows)
    sticky = sticky_rows(sticky_fix)
    digest = hashlib.sha256(
        json.dumps([dpr_fix, sticky_fix], sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()[:12]
    return {
        "schema": SCHEMA,
        "source_sha256": digest,
        "dprs": list(DPRS),
        "offset_dprs": list(OFFSET_DPRS),
        "viewports": [{"name": n, "width": w, "height": h} for n, w, h in VIEWPORTS],
        "elements": elements,
        "dpr_matrix": {"rows": rows, "regression": dpr_reg},
        "offset_matrix": {"rows": off_rows, "regression": off_reg},
        "sticky": sticky,
    }


# ---------------------------------------------------------------- HTML
HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>cua-ruler-bench &mdash; Retina DPR 1x/1.5x/2x/3x coordinate-offset &amp; sticky-header explorer</title>
<meta name="description" content="Interactive explorer for the cua-ruler-bench W335-W341 laws: device = client x DPR across the 1x/1.5x/2x/3x ladder, zero-offset round-trip, and sticky-header / iframe composed offsets. Zero CDN, self-contained.">
<link rel="canonical" href="https://jonathonhendersonphd.com/cua-dpr-sticky-explorer.html">
<meta property="og:type" content="website">
<meta property="og:title" content="cua-ruler-bench &mdash; Retina DPR 1x/1.5x/2x/3x coordinate-offset &amp; sticky-header explorer">
<meta property="og:description" content="Interactive explorer for the cua-ruler-bench W335-W341 laws: device = client x DPR across the 1x/1.5x/2x/3x ladder, zero-offset round-trip, and sticky-header / iframe composed offsets. Zero CDN, self-contained.">
<meta property="og:url" content="https://jonathonhendersonphd.com/cua-dpr-sticky-explorer.html">
<meta property="og:image" content="https://jonathonhendersonphd.com/media/social/og/cua-dpr-sticky-explorer.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="cua-ruler-bench DPR 1x/1.5x/2x/3x coordinate-offset and sticky-header explorer preview card.">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="cua-ruler-bench &mdash; Retina DPR 1x/1.5x/2x/3x coordinate-offset &amp; sticky-header explorer">
<meta name="twitter:description" content="Interactive explorer for the cua-ruler-bench W335-W341 laws: device = client x DPR across the 1x/1.5x/2x/3x ladder, zero-offset round-trip, and sticky-header / iframe composed offsets. Zero CDN, self-contained.">
<meta name="twitter:image" content="https://jonathonhendersonphd.com/media/social/og/cua-dpr-sticky-explorer.png">
<meta name="twitter:image:alt" content="cua-ruler-bench DPR 1x/1.5x/2x/3x coordinate-offset and sticky-header explorer preview card.">
<style>
:root{
  --bg:#0d1b2a; --panel:#16283c; --panel2:#1b3149; --line:#2a4763;
  --fg:#e8f1f8; --mut:#9db4c8; --ok:#4ad295; --warn:#ffb454; --bad:#ff6b6b;
  --acc:#58a6ff; --acc2:#bc8cff; --dpr1:#8b949e; --dpr15:#58a6ff; --dpr2:#4ad295; --dpr3:#ffb454;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--fg);overflow-x:hidden;
  font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.wrap{max-width:1120px;margin:0 auto;padding:24px 18px 56px}
h1{font-size:clamp(20px,3vw,24px);margin:0 0 6px;line-height:1.25;overflow-wrap:break-word}
.sub{color:var(--mut);font-size:13.5px;margin:0 0 14px}
.badges{margin:0 0 18px}
.badge{display:inline-block;background:var(--panel);border:1px solid var(--line);border-radius:999px;
  padding:3px 11px;font-size:12px;color:var(--mut);margin:0 6px 6px 0}
.badge b{color:var(--fg)}
.badge.ok{border-color:var(--ok)} .badge.ok b{color:var(--ok)}
section{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin:0 0 18px;min-width:0}
section h2{font-size:17px;margin:0 0 4px}
.desc{color:var(--mut);font-size:13px;margin:0 0 12px}
.law{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12.5px;
  background:var(--panel2);border:1px solid var(--line);border-radius:6px;padding:8px 10px;margin:0 0 12px;color:var(--fg);overflow-x:auto;max-width:100%}
.presets-bar{background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:0 0 14px}
.presets-head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:6px 12px;margin:0 0 8px}
.presets-status{font-size:12px;color:var(--acc);font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.controls{display:flex;flex-wrap:wrap;gap:14px 18px;margin:0 0 12px}
.cg{min-width:0;max-width:100%}
.cg .cl{font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut);margin:0 0 6px}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{background:var(--panel2);border:1px solid var(--line);color:var(--fg);border-radius:999px;
  padding:8px 14px;font-size:13px;cursor:pointer;min-height:44px;min-width:44px;font-family:inherit;
  line-height:1.2;transition:border-color .15s ease,background-color .15s ease,color .15s ease}
.chip:hover{border-color:var(--acc)}
.chip:focus-visible,a:focus-visible,button:focus-visible,summary:focus-visible,[tabindex]:focus-visible{
  outline:2px solid var(--acc);outline-offset:2px}
.chip[aria-pressed="true"]{background:#1f6feb44;border-color:var(--acc);color:#eff6ff;font-weight:650;
  box-shadow:inset 0 0 0 1px #58a6ff55}
.hitbox-summary{background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin:0 0 12px}
.hb-head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin:0 0 8px}
.hb-head h3{font-size:14px;margin:0;color:var(--fg)}
.hb-pills{display:flex;flex-wrap:wrap;gap:6px}
.hb-pill{display:inline-flex;align-items:center;gap:5px;border-radius:999px;padding:3px 10px;
  font-size:12px;font-weight:650;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;border:1px solid var(--line)}
.hb-pill.pass{color:var(--ok);border-color:var(--ok);background:#4ad2951a}
.hb-pill.fail{color:var(--bad);border-color:var(--bad);background:#ff6b6b1f}
.hb-pill.warn{color:var(--warn);border-color:var(--warn);background:#ffb4541f}
.hb-bar{display:flex;height:14px;border-radius:999px;overflow:hidden;border:1px solid var(--line);background:#0a1522;margin:0 0 10px}
.hb-seg{height:100%;transition:width .2s ease}
.hb-seg.pass{background:var(--ok)}
.hb-seg.fail{background:var(--bad)}
.hb-seg.warn{background:var(--warn)}
.hb-rows{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:8px}
.hb-item{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 10px;
  border-radius:6px;background:var(--panel);border:1px solid var(--line);font-size:12.5px}
.hb-item.is-pass{border-left:3px solid var(--ok)}
.hb-item.is-fail{border-left:3px solid var(--bad)}
.hb-item.is-warn{border-left:3px solid var(--warn)}
.hb-item .hb-lbl{color:var(--fg);min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.hb-item .hb-st{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:11.5px;font-weight:700;white-space:nowrap}
.hb-item.is-pass .hb-st{color:var(--ok)}
.hb-item.is-fail .hb-st{color:var(--bad)}
.hb-item.is-warn .hb-st{color:var(--warn)}
table{border-collapse:collapse;width:100%;font-size:13px;margin:0 0 10px}
th,td{border:1px solid var(--line);padding:6px 9px;text-align:left}
th{background:var(--panel2);color:var(--mut);font-weight:600;font-size:12px}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
tr[data-oob="1"] td{color:var(--mut)}
.st{font-weight:650}
.st.visible{color:var(--ok)} .st.oob{color:var(--bad)} .st.offscreen{color:var(--warn)}
.kpi{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,145px),1fr));gap:10px;margin:0 0 12px}
.kpi .c{background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:10px 12px;min-width:0}
.kpi .k{font-size:11.5px;color:var(--mut);text-transform:uppercase;letter-spacing:.05em}
.kpi .v{font-size:20px;font-weight:650;margin-top:2px;overflow-wrap:break-word}
.kpi .v.ok{color:var(--ok)} .kpi .v.bad{color:var(--bad)}
.inspect{background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:12px 14px;margin:0 0 8px}
.inspect h3{font-size:14px;margin:0 0 8px}
.kv{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,170px),1fr));gap:8px}
.kv div{font-size:12.5px;min-width:0}
.kv .k{color:var(--mut);display:block;font-size:11px;text-transform:uppercase;letter-spacing:.04em}
.kv .v{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;overflow-wrap:anywhere}
.bar{height:10px;border-radius:3px;background:var(--panel2);border:1px solid var(--line);overflow:hidden;margin:4px 0 0}
.bar > span{display:block;height:100%;background:var(--acc)}
.stage{position:relative;width:100%;max-width:100%;background:#0a1522;border:1px solid var(--line);border-radius:8px;overflow:hidden;margin:0 0 8px}
.band{position:absolute;left:0;right:0;top:0;background:#ff6b6b22;border-bottom:1px dashed var(--bad)}
.band span{position:absolute;left:8px;right:8px;top:2px;font-size:11px;color:#ffb3b3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.stage-legend{display:flex;flex-wrap:wrap;gap:8px 16px;font-size:12px;color:var(--mut);margin:0 0 10px}
.stage-legend span{display:inline-flex;align-items:center;gap:6px}
.dot{display:inline-block;width:10px;height:10px;border-radius:2px;border:1px solid transparent}
.dot.clear{background:#4ad29533;border-color:var(--ok)}
.dot.occ{background:#ff6b6b33;border-color:var(--bad)}
.dot.off{background:#ffb45433;border-color:var(--warn)}
footer{color:var(--mut);font-size:12.5px;border-top:1px solid var(--line);padding-top:14px;margin-top:8px}
footer code{background:var(--panel2);padding:1px 5px;border-radius:3px;overflow-wrap:anywhere}
.scroll{overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}
.note{font-size:12px;color:var(--mut);margin:8px 0 0}
@media (prefers-reduced-motion: reduce){
  html{scroll-behavior:auto}
  *,*::before,*::after{transition:none!important;animation:none!important}
}
@media (max-width:640px){
  .wrap{padding:16px 12px 44px}
  section{padding:14px 12px}
  .presets-bar,.hitbox-summary,.inspect{padding:10px 11px}
  .chip{padding:8px 12px;font-size:12.5px}
  th,td{padding:5px 7px;font-size:12px}
  .kpi{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
  .kpi .v{font-size:17px}
  .band span{font-size:10px}
}
</style>
<link rel="icon" href="favicon.ico" sizes="any">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
</head>
<body>
<div class="wrap">
<header>
<h1>cua-ruler-bench &mdash; Retina DPR 1x / 1.5x / 2x / 3x coordinate-offset &amp; sticky-header explorer</h1>
<p class="sub">Every number below is recomputed client-side from the embedded W335&ndash;W341 law fixtures. Zero CDN, zero network, no build step at view time.</p>
<div class="badges" id="badges"></div>
</header>

<section aria-labelledby="s-dpr">
<h2 id="s-dpr">1. Responsive DPR ladder &mdash; client CSS px &rarr; device px</h2>
<p class="desc">The same element bbox expressed in device space across the 1x / 1.5x / 2x / 3x ladder (plus a live 1.25x Laptop scaling preset) and three responsive viewports. Pick a quick preset, or toggle viewport and DPR independently to inspect exact device-space numbers.</p>
<p class="law">bbox_device = bbox &times; dpr &nbsp;&middot;&nbsp; center_device = center &times; dpr &nbsp;&middot;&nbsp; delta_vs_baseline == center &times; (dpr &minus; 1) &nbsp;(exact)</p>
<div class="kpi" id="dpr-kpi"></div>
<div class="presets-bar">
  <div class="presets-head">
    <div class="cl" style="font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut)">Quick view presets</div>
    <span class="presets-status" id="preset-status" role="status" aria-live="polite">Active preset: 2x Retina</span>
  </div>
  <div class="chips" id="preset-chips" role="group" aria-label="Quick DPR and viewport presets"></div>
</div>
<div class="controls">
  <div class="cg"><div class="cl">Viewport</div><div class="chips" id="vp-chips" role="group" aria-label="Viewport"></div></div>
  <div class="cg"><div class="cl">DPR</div><div class="chips" id="dpr-chips" role="group" aria-label="Device pixel ratio"></div></div>
</div>
<div class="hitbox-summary" id="hitbox-summary" aria-label="Hitbox pass and fail visual summary"></div>
<div class="inspect" id="dpr-inspect"></div>
<div class="scroll"><table id="dpr-table"><caption class="note">Per-element device-space rows for the selected viewport &times; DPR cell.</caption></table></div>
<p class="note" id="dpr-census"></p>
</section>

<section aria-labelledby="s-off">
<h2 id="s-off">2. Zero-offset round-trip &mdash; the inverse law an agent must apply</h2>
<p class="desc">A VLM that measured on a device-pixel render emits <code>device = client &times; dpr</code>. Feeding those back to a CSS-pixel click API requires the inverse. The round-trip offset is exactly zero on every rung.</p>
<p class="law">calibrated_click(device) = device / dpr &nbsp;&rArr;&nbsp; offset == 0 &nbsp;(48/48 cells)</p>
<div class="kpi" id="off-kpi"></div>
<div class="scroll"><table id="off-table"><caption class="note">Round-trip offsets per viewport &times; DPR group (1x / 1.5x / 2x / 3x ladder).</caption></table></div>
</section>

<section aria-labelledby="s-sticky">
<h2 id="s-sticky">3. Sticky-header &amp; iframe composed offset</h2>
<p class="desc">Three offsets a coordinate ruler gets wrong at once: parent scroll, a stuck sticky header band, and an iframe origin with its own inner scroll.</p>
<p class="law">client = doc &minus; parent_scroll &nbsp;&middot;&nbsp; sticky band [0, header_px) occludes &nbsp;&middot;&nbsp; iframe doc &rarr; parent client = origin + doc &minus; iframe_scroll &nbsp;&middot;&nbsp; composed = origin + parent_scroll &minus; iframe_scroll</p>
<div class="kpi" id="st-kpi"></div>
<div class="stage" id="st-stage" role="img" aria-label="Scaled viewport map showing sticky header occlusion band and five element hitboxes"></div>
<div class="stage-legend" aria-label="Hitbox status legend">
  <span><i class="dot clear" aria-hidden="true"></i> PASS: clear clickable hitbox</span>
  <span><i class="dot occ" aria-hidden="true"></i> FAIL: occluded by sticky header</span>
  <span><i class="dot off" aria-hidden="true"></i> WARN: scrolled off-screen</span>
</div>
<div class="scroll"><table id="st-table"><caption class="note">Per-element composed rows: source doc center, parent client, parent doc, occlusion.</caption></table></div>
<p class="note" id="st-note"></p>
</section>

<footer>
<p>Source laws: <code>cua_ruler_bench.dpr_matrix</code> (W336), <code>cua_ruler_bench.scroll_sticky</code> (W335),
<code>cua_ruler_bench.offset_matrix</code> (W340) &mdash; fixture payload
<code>site/cua-dpr-sticky-explorer-data.json</code>, schema
<code>l3-portfolio/cua-dpr-sticky-explorer/v1</code>. Built by
<code>scripts/build_cua_dpr_sticky_explorer.py</code>. Self-contained: inline style + inline script only.</p>
</footer>
</div>
<script src="cua-dpr-sticky-explorer-data.js"></script>
<script>
(function(){
  "use strict";
  var D = window.CUA_DPR_STICKY;
  if (!D) { document.body.textContent = "Payload missing: cua-dpr-sticky-explorer-data.js"; return; }
  function el(t, a, kids){
    var n = document.createElement(t);
    if (a) for (var k in a) { if (k === "text") n.textContent = a[k]; else if (k === "cls") n.className = a[k]; else n.setAttribute(k, a[k]); }
    (kids || []).forEach(function(c){ n.appendChild(c); });
    return n;
  }
  function num(v){ return (Math.round(v * 100) / 100).toString(); }
  function dprName(d){ return d + "x"; }

  // ---- badges
  var reg = D.dpr_matrix.regression, orr = D.offset_matrix.regression, st = D.sticky;
  var allLin = reg.elements.every(function(e){ return e.linearity_exact; });
  var allMono = reg.elements.every(function(e){ return e.monotonic_device_centers; });
  var badges = document.getElementById("badges");
  [[reg.cells_total + " DPR cells", ""],
   [allLin ? "linearity exact" : "linearity BROKEN", allLin ? "ok" : ""],
   [allMono ? "monotone centers" : "monotone BROKEN", allMono ? "ok" : ""],
   [orr.cells + " round-trip cells", ""],
   [orr.zero_offset_law ? "zero-offset law holds" : "zero-offset BROKEN", orr.zero_offset_law ? "ok" : ""],
   ["sticky header " + st.frame.header_px + "px", ""],
   ["composed offset " + st.composed_offset.join(", "), ""],
   ["sha " + D.source_sha256, ""]
  ].forEach(function(b){
    badges.appendChild(el("span", {cls: "badge" + (b[1] ? " " + b[1] : "")}, [el("b", {text: b[0]})]));
  });

  // ---- DPR section + Quick Presets
  var PRESETS = [
    { id: "1x-desktop", label: "1x Desktop", vp: "laptop-1280x800", dpr: 1.0, live: false },
    { id: "1.25x-laptop", label: "1.25x Laptop", vp: "laptop-1280x800", dpr: 1.25, live: true },
    { id: "2x-retina", label: "2x Retina", vp: "laptop-1280x800", dpr: 2.0, live: false },
    { id: "mobile-390", label: "Mobile 390px", vp: "mobile-390x844", dpr: 2.0, live: false }
  ];
  var state = { vp: D.viewports[D.viewports.length - 1].name, dpr: 2.0 };
  var presetChips = document.getElementById("preset-chips");
  var presetStatus = document.getElementById("preset-status");
  var vpChips = document.getElementById("vp-chips"), dprChips = document.getElementById("dpr-chips");

  PRESETS.forEach(function(p){
    var c = el("button", {
      cls: "chip", type: "button",
      "data-preset": p.id, "aria-pressed": "false",
      text: p.label
    });
    c.addEventListener("click", function(){
      state.vp = p.vp;
      state.dpr = p.dpr;
      renderDpr();
    });
    presetChips.appendChild(c);
  });

  D.viewports.forEach(function(v){
    var c = el("button", {cls: "chip", type: "button", "data-vp": v.name, "aria-pressed": "false", text: v.name});
    c.addEventListener("click", function(){ state.vp = v.name; renderDpr(); });
    vpChips.appendChild(c);
  });
  D.dprs.forEach(function(d){
    var c = el("button", {cls: "chip", type: "button", "data-dpr": String(d), "aria-pressed": "false", text: dprName(d)});
    c.addEventListener("click", function(){ state.dpr = d; renderDpr(); });
    dprChips.appendChild(c);
  });

  function cellRows(){
    var exact = D.dpr_matrix.rows.filter(function(r){ return r.viewport === state.vp && r.dpr === state.dpr; });
    if (exact.length) return exact;
    // Live law calculation for non-fixture zoom steps (e.g. 1.25x Laptop)
    var base = D.dpr_matrix.rows.filter(function(r){ return r.viewport === state.vp && r.dpr === 1.0; });
    return base.map(function(r){
      return {
        element_id: r.element_id,
        label: r.label,
        mark: r.mark,
        viewport: r.viewport,
        dpr: state.dpr,
        bbox: r.bbox.slice(),
        bbox_device: r.bbox.map(function(v){ return Math.round(v * state.dpr * 100) / 100; }),
        center: r.center.slice(),
        center_device: r.center.map(function(v){ return Math.round(v * state.dpr * 100) / 100; }),
        delta_vs_baseline: r.center.map(function(v){ return Math.round(v * (state.dpr - 1.0) * 100) / 100; }),
        status: r.status
      };
    });
  }

  function renderHitboxSummary(rows){
    var host = document.getElementById("hitbox-summary");
    host.textContent = "";
    var total = rows.length || 1;
    var pass = rows.filter(function(r){ return r.status === "visible"; }).length;
    var fail = rows.length - pass;
    var stOcc = st.rows.filter(function(r){ return r.occluded; }).length;
    var stOff = st.rows.filter(function(r){ return r.offscreen; }).length;
    var stClr = st.rows.length - stOcc - stOff;

    var head = el("div", {cls: "hb-head"});
    head.appendChild(el("h3", {text: "Hitbox pass / fail summary — " + state.vp + " @ " + dprName(state.dpr)}));
    var pills = el("div", {cls: "hb-pills"});
    pills.appendChild(el("span", {cls: "hb-pill pass", text: "\u2713 " + pass + " pass (in viewport)"}));
    pills.appendChild(el("span", {cls: "hb-pill fail", text: "\u2717 " + fail + " fail (out of bounds)"}));
    pills.appendChild(el("span", {cls: "hb-pill warn", text: "Sticky: " + stClr + " clear / " + stOcc + " occluded / " + stOff + " off-screen"}));
    head.appendChild(pills);
    host.appendChild(head);

    var bar = el("div", {cls: "hb-bar", role: "img",
      "aria-label": pass + " of " + rows.length + " element hitboxes pass viewport containment; " + fail + " fail out of bounds."});
    if (pass > 0) bar.appendChild(el("span", {cls: "hb-seg pass", style: "width:" + ((pass / total) * 100).toFixed(2) + "%"}));
    if (fail > 0) bar.appendChild(el("span", {cls: "hb-seg fail", style: "width:" + ((fail / total) * 100).toFixed(2) + "%"}));
    host.appendChild(bar);

    var grid = el("div", {cls: "hb-rows"});
    rows.forEach(function(r){
      var ok = r.status === "visible";
      var item = el("div", {cls: "hb-item " + (ok ? "is-pass" : "is-fail")});
      item.appendChild(el("span", {cls: "hb-lbl", text: r.mark + " · " + r.label}));
      item.appendChild(el("span", {cls: "hb-st", text: ok ? "PASS" : "FAIL · OOB"}));
      grid.appendChild(item);
    });
    host.appendChild(grid);
  }

  function renderDpr(){
    var activePreset = null;
    PRESETS.forEach(function(p){
      if (p.vp === state.vp && p.dpr === state.dpr) activePreset = p;
    });
    Array.prototype.forEach.call(presetChips.children, function(c){
      var on = activePreset && c.getAttribute("data-preset") === activePreset.id;
      c.setAttribute("aria-pressed", on ? "true" : "false");
    });
    if (presetStatus) {
      presetStatus.textContent = activePreset
        ? "Active preset: " + activePreset.label + (activePreset.live ? " (live law scaling)" : "")
        : "Custom cell: " + state.vp + " @ " + dprName(state.dpr);
    }
    Array.prototype.forEach.call(vpChips.children, function(c){
      c.setAttribute("aria-pressed", c.getAttribute("data-vp") === state.vp ? "true" : "false");
    });
    Array.prototype.forEach.call(dprChips.children, function(c){
      c.setAttribute("aria-pressed", parseFloat(c.getAttribute("data-dpr")) === state.dpr ? "true" : "false");
    });
    var rows = cellRows();
    var kpi = document.getElementById("dpr-kpi");
    kpi.textContent = "";
    var vis = rows.filter(function(r){ return r.status === "visible"; }).length;
    var maxDelta = 0;
    rows.forEach(function(r){ maxDelta = Math.max(maxDelta, Math.abs(r.delta_vs_baseline[0]), Math.abs(r.delta_vs_baseline[1])); });
    [[state.vp, "viewport"], [dprName(state.dpr), "DPR"], [rows.length + " elements", "cells"],
     [vis + " / " + rows.length, "visible"], [num(maxDelta) + " px", "max |delta vs 1x|"]]
      .forEach(function(p){
        kpi.appendChild(el("div", {cls: "c"}, [el("div", {cls: "k", text: p[1]}), el("div", {cls: "v", text: p[0]})]));
      });

    renderHitboxSummary(rows);

    var ins = document.getElementById("dpr-inspect");
    ins.textContent = "";
    ins.appendChild(el("h3", {text: "Selected cell: " + state.vp + " @ " + dprName(state.dpr)}));
    var kv = el("div", {cls: "kv"});
    rows.forEach(function(r){
      var box = el("div");
      box.appendChild(el("span", {cls: "k", text: r.mark + " " + r.label}));
      box.appendChild(el("span", {cls: "v", text: "bbox " + r.bbox.join(",") + " \u2192 " + r.bbox_device.join(",")}));
      kv.appendChild(box);
    });
    ins.appendChild(kv);

    var t = document.getElementById("dpr-table");
    while (t.rows.length) t.deleteRow(0);
    var hr = t.insertRow(0);
    ["mark","element","status","client center","device center","delta vs 1x"].forEach(function(h, i){
      hr.appendChild(el("th", {scope: "col", cls: i > 2 ? "num" : "", text: h}));
    });
    rows.forEach(function(r){
      var tr = t.insertRow(-1);
      if (r.status === "oob") tr.setAttribute("data-oob", "1");
      tr.appendChild(el("th", {scope: "row", text: r.mark}));
      tr.appendChild(el("td", {text: r.label}));
      tr.appendChild(el("td", null, [el("span", {cls: "st " + r.status, text: r.status})]));
      tr.appendChild(el("td", {cls: "num", text: r.center.map(num).join(", ")}));
      tr.appendChild(el("td", {cls: "num", text: r.center_device.map(num).join(", ")}));
      tr.appendChild(el("td", {cls: "num", text: r.delta_vs_baseline.map(num).join(", ")}));
    });
    document.getElementById("dpr-census").textContent =
      "Containment census over all " + reg.cells_total + " fixture cells: " +
      reg.elements.map(function(e){ return e.mark + " " + e.visible_cells + " visible / " + e.oob_cells + " oob"; }).join(" · ") +
      ". An element is visible iff its client bbox is fully contained in [0,w) x [0,h).";
  }

  // ---- offset section
  (function(){
    var kpi = document.getElementById("off-kpi");
    var maxAbs = 0;
    orr.summary.forEach(function(s){ maxAbs = Math.max(maxAbs, s.max_abs_offset); });
    [[orr.cells + " cells", "round-trip census"],
     [orr.zero_offset_law ? "holds" : "BROKEN", "zero-offset law"],
     [num(maxAbs) + " px", "max |offset|"],
     [D.offset_dprs.map(dprName).join(" / "), "ladder"]]
      .forEach(function(p){
        kpi.appendChild(el("div", {cls: "c"}, [el("div", {cls: "k", text: p[1]}),
          el("div", {cls: "v" + (p[1] === "zero-offset law" ? (orr.zero_offset_law ? " ok" : " bad") : ""), text: p[0]})]));
      });
    var t = document.getElementById("off-table");
    var hr = t.insertRow(0);
    ["viewport","DPR","cells","all zero","max |offset|"].forEach(function(h, i){
      hr.appendChild(el("th", {scope: "col", cls: i > 1 ? "num" : "", text: h}));
    });
    orr.summary.forEach(function(s){
      var tr = t.insertRow(-1);
      tr.appendChild(el("th", {scope: "row", text: s.viewport}));
      tr.appendChild(el("td", {text: dprName(s.dpr)}));
      tr.appendChild(el("td", {cls: "num", text: String(s.cells)}));
      tr.appendChild(el("td", null, [el("span", {cls: "st " + (s.all_zero ? "visible" : "oob"), text: s.all_zero ? "yes" : "no"})]));
      tr.appendChild(el("td", {cls: "num", text: num(s.max_abs_offset)}));
    });
  })();

  // ---- sticky section
  (function(){
    var f = st.frame, rows = st.rows;
    var occ = rows.filter(function(r){ return r.occluded; }).length;
    var off = rows.filter(function(r){ return r.offscreen; }).length;
    var kpi = document.getElementById("st-kpi");
    [[f.header_px + " px", "sticky header"],
     [st.composed_offset.join(", "), "composed offset"],
     [st.first_clickable_y + " px", "first clickable y"],
     [occ + " / " + rows.length, "occluded"],
     [off + " / " + rows.length, "scrolled off-screen"]]
      .forEach(function(p){
        kpi.appendChild(el("div", {cls: "c"}, [el("div", {cls: "k", text: p[1]}), el("div", {cls: "v", text: p[0]})]));
      });

    var stage = document.getElementById("st-stage");
    var vh = f.viewport[1];
    stage.style.height = Math.max(160, Math.round(vh / 4)) + "px";
    var band = el("div", {cls: "band"});
    band.style.height = Math.round(f.header_px / 4) + "px";
    band.appendChild(el("span", {text: "sticky band [0, " + f.header_px + ") \u2014 clicks here hit the header"}));
    stage.appendChild(band);
    rows.forEach(function(r){
      var px = r.parent_client;
      var borderCol = r.occluded ? "var(--bad)" : (r.offscreen ? "var(--warn)" : "var(--ok)");
      var bgCol = r.occluded ? "#ff6b6b33" : (r.offscreen ? "#ffb45433" : "#4ad29533");
      var d = el("div");
      d.style.cssText = "position:absolute;border:1.5px solid " + borderCol + ";border-radius:3px;background:" + bgCol + ";" +
        "left:" + Math.round(px[0] / 4) + "px;top:" + Math.max(2, Math.round(px[1] / 4)) + "px;width:10px;height:10px";
      d.setAttribute("title", r.mark + " " + r.label + " @ client " + px.join(",") + (r.occluded ? " (occluded)" : (r.offscreen ? " (off-screen)" : " (clear)")));
      stage.appendChild(d);
    });

    var t = document.getElementById("st-table");
    var hr = t.insertRow(0);
    ["mark","element","iframe","source center","parent client","parent doc","occluded"].forEach(function(h, i){
      hr.appendChild(el("th", {scope: "col", cls: (i > 2 && i < 6) ? "num" : "", text: h}));
    });
    rows.forEach(function(r){
      var tr = t.insertRow(-1);
      tr.appendChild(el("th", {scope: "row", text: r.mark}));
      tr.appendChild(el("td", {text: r.label}));
      tr.appendChild(el("td", {text: r.in_iframe ? "yes" : "no"}));
      tr.appendChild(el("td", {cls: "num", text: r.center_doc_source.join(", ")}));
      tr.appendChild(el("td", {cls: "num", text: r.parent_client.join(", ")}));
      tr.appendChild(el("td", {cls: "num", text: r.parent_doc.join(", ")}));
      tr.appendChild(el("td", null, [el("span", {cls: "st " + (r.occluded ? "oob" : (r.offscreen ? "offscreen" : "visible")), text: r.occluded ? "occluded" : (r.offscreen ? "off-screen" : "clear")})]));
    });
    document.getElementById("st-note").textContent =
      "A ruler that ignores the frame is off by exactly the composed offset (" + st.composed_offset.join(", ") +
      "). Rows whose parent client y falls in [0, " + f.header_px + ") land on the sticky header, not the element.";
  })();

  renderDpr();
})();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------- main
def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build the cua DPR + sticky explorer card.")
    ap.add_argument("--dpr-fixture", default=str(ROOT / "fixtures" / "cua_dpr_matrix_session.json"))
    ap.add_argument("--sticky-fixture", default=str(ROOT / "fixtures" / "cua_scroll_sticky_session.json"))
    ap.add_argument("--out-html", default=str(ROOT / "site" / "cua-dpr-sticky-explorer.html"))
    ap.add_argument("--out-js", default=str(ROOT / "site" / "cua-dpr-sticky-explorer-data.js"))
    ap.add_argument("--out-json", default=str(ROOT / "site" / "cua-dpr-sticky-explorer-data.json"))
    ap.add_argument("--check", action="store_true", help="Verify on-disk artifacts match a fresh build; write nothing.")
    args = ap.parse_args(argv)

    try:
        dpr_fix = json.loads(Path(args.dpr_fixture).read_text())
        sticky_fix = json.loads(Path(args.sticky_fixture).read_text())
        payload = build_payload(dpr_fix, sticky_fix)
    except (OSError, json.JSONDecodeError, KeyError, TypeError, BuildError) as exc:
        print(f"VIOLATION {exc}", file=sys.stderr)
        return 2

    payload_json = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    js = ("/* generated by scripts/build_cua_dpr_sticky_explorer.py — do not edit */\n"
          "window.CUA_DPR_STICKY = " + json.dumps(payload, sort_keys=True, ensure_ascii=False) + ";\n")
    html = HTML_TEMPLATE

    if args.check:
        bad = []
        for path, want in ((args.out_html, html), (args.out_js, js), (args.out_json, payload_json)):
            p = Path(path)
            if not p.exists() or p.read_text() != want:
                bad.append(p.name)
        if bad:
            print("CHECK FAIL drifted: " + ", ".join(bad), file=sys.stderr)
            return 1
        print(f"OK {Path(args.out_html).name} cells={payload['dpr_matrix']['regression']['cells_total']} "
              f"offset_cells={payload['offset_matrix']['regression']['cells']} "
              f"zero_offset={payload['offset_matrix']['regression']['zero_offset_law']} "
              f"sha={payload['source_sha256']}")
        return 0

    Path(args.out_html).write_text(html)
    Path(args.out_js).write_text(js)
    Path(args.out_json).write_text(payload_json)
    print(f"OK {Path(args.out_html).name} {Path(args.out_html).stat().st_size} B "
          f"cells={payload['dpr_matrix']['regression']['cells_total']} "
          f"offset_cells={payload['offset_matrix']['regression']['cells']} "
          f"zero_offset={payload['offset_matrix']['regression']['zero_offset_law']} "
          f"sha={payload['source_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
