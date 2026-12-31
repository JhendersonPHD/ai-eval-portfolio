#!/usr/bin/env python3
"""W335 (mm2, 2026-12-28) — RENDERED-vs-INTRINSIC image ratio drift auditor.

Pure-stdlib offline detector over a local metadata JSON: one record per
``<img>`` carrying the box the page ACTUALLY laid out and the intrinsic size
the asset actually decodes to. Judges the population every static checker in
this lane has to leave unresolved.

Why this axis is unowned. Three siblings sit adjacent to it and none spans it:

* ``scripts/check_image_crop_fit.py`` (W173) resolves the image box from CSS
  TEXT — own/ancestor ``aspect-ratio``, declared ``width``/``height``, its own
  ``@media`` subset — and by its own boundary note refuses to apply
  container queries, ``prefers-*``, flex/grid track sizing and ancestor
  ``max-height``, reporting those as ``unresolved`` rather than guessed.
* ``scripts/check_html_media.py`` (W58) R4 compares DECLARED attributes to
  the intrinsic ratio decoded from the file header, and skips every image
  whose matching rule sets ``object-fit``.
* ``scripts/check_svg_viewbox_aspect_cli.py`` (W213) is the same argument for
  inline vector boxes, not raster layout.

An ``<img>`` sized by a flex row, a container query, a JS-set ``style.height``
or a grid track has a real rendered box that no static pass can name. This CLI
measures it in a browser once (``--capture``, ``file://`` only, zero network)
and then audits the MEASUREMENT with a deterministic stdlib pass that needs no
browser at all — so CI and the offline tests judge the same artifact a live
capture produces.

Input schema ``l3-portfolio/img-render-ratio-drift-input/v1`` (see
``scripts/img_render_ratio_drift_example.json``):

  { "schema": ..., "viewport": {"width": 1280, "height": 720, "dpr": 1},
    "images": [ { "page", "src", "intrinsic_width", "intrinsic_height",
                  "rendered_width", "rendered_height",
                  "object_fit"?, "hidden"?, "complete"?,
                  "attr_width"?, "attr_height"?, "alt"? } ] }

Canonical quantity: ``scale = rendered_ratio / intrinsic_ratio`` where a ratio
is ``width / height``. ``drift = 100 * abs(1 - scale)`` percent: how far the
pixels were rescaled NON-UNIFORMLY. ``scale > 1`` means the box is WIDER than
the asset (vertical squash / horizontal stretch), ``scale < 1`` the converse.

Laws (output schema ``l3-portfolio/img-render-ratio-drift/v1``).

Errors (rc 1):

D1 fill_distortion      ``object-fit`` absent/``fill``/unknown and
                        drift > ``--max-drift``: the UA default ``fill``
                        scales the two axes independently, so the image is
                        stretched (MDN object-fit: "the replaced content is
                        resized to fill the specified dimension(s) ... the
                        content is stretched").
D2 crop_axis_loss       ``cover`` with drift > ``--max-crop``: uniform scale
                        to cover discards ``axis_loss_percent`` of one axis.
D3 letterbox_gap        ``contain`` with drift > ``--max-crop``: uniform scale
                        to fit leaves ``bar_percent`` of one axis empty bars.
D4 collapsed_box        a VISIBLE image with a positive intrinsic size whose
                        rendered box is zero (or below ``--min-box-px``) on any
                        axis: the asset loaded but paints nothing.
D5 undecoded_asset      ``complete`` is false, or an intrinsic axis is missing
                        /non-positive: the image never decoded, so drift is
                        unmeasurable and the asset itself is the defect.
D6 impossible_record    a rendered axis exceeds ``--max-render-px`` (default
                        100000) or is non-finite: a capture taken before
                        layout settled, or a corrupt record. Never gated as a
                        distortion; convicted as bad measurement.

Hidden records (``hidden: true``) are census'd and skipped from D1-D4 and
A1-A3 — a non-painting box has no rendered ratio to judge — while D5/D6 still
convict them as asset / measurement defects.

Advisories (rc-neutral unless ``--strict-advisories``):

A1 drift_within_fit     drift above ``--tol`` but at or below the axis's own
                        gate (``--max-drift`` for ``fill``, ``--max-crop`` for
                        ``cover``/``contain``); ``scale-down`` is advisory-only.
A2 hint_reservation_drift  declared ``width``/``height`` ATTRIBUTES give a
                        ratio differing from the RENDERED box ratio beyond
                        ``--tol``: the browser reserves the attribute aspect
                        ratio for CLS, so the reservation is wrong even when
                        the pixels look fine.
A3 none_overflow        ``object-fit: none`` renders the asset at intrinsic
                        size inside the box: if the box is smaller the
                        overflow is CLIPPED (with ``overflow: hidden``), if
                        larger the remainder is empty. Both invisible to a
                        static pass; reported with the clipped/empty percent.

Boundary and air-gap laws (rc 2 input, rc 3 boundary):

rc 2  input file missing / not a directory-only problem / not valid JSON;
      ``images`` not a list; a record that is not an object or whose numeric
      fields are not numbers; ``object_fit`` outside the CSS vocabulary; knobs
      out of range (``--tol``/``--max-drift``/``--max-crop`` must be > 0 with
      ``--max-drift`` >= ``--tol``, ``--min-box-px`` >= 0); ``--capture`` root
      not a directory or containing no HTML; ``--out`` resolving inside the
      capture root (a capture must never land in the tree it measures).
rc 3  a protected tree (``ZWork``, ``Probate``, ``koopa:/mnt/backup``) named in
      argv — the path is NEVER echoed; a raw RFC1918 quad in argv or in a
      ``page``/``src``/``url`` field of the metadata (the metadata of a capture
      over a LAN-served site would embed fleet IPs — that is an air-gap leak,
      so both the capture and the audit refuse it).

``--capture`` uses Playwright only over ``file://`` URLs, forces lazy images
eager, waits for decode, and writes ``images.json`` + a chart-free summary; it
imports Playwright LAZILY so the audit path stays stdlib-only and the offline
tests never need a browser.

CLI: ``--input`` (audit mode) ``--capture ROOT`` ``--out DIR`` ``--limit N``
``--page-include SUBSTR`` (repeatable) ``--viewport WxH`` ``--dpr F``
``--settle-ms N`` ``--tol`` ``--max-drift`` ``--max-crop`` ``--min-box-px``
``--max-render-px`` ``--strict-advisories`` ``--json`` ``--json-out``
``--md-out`` ``--quiet``. Deterministic byte output (sort_keys, stable sort);
writes nothing outside ``--json-out``/``--md-out``/``--out``.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

TOOL = "img_render_ratio_drift_cli.py"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/img-render-ratio-drift/v1"
INPUT_SCHEMA = "l3-portfolio/img-render-ratio-drift-input/v1"

PROTECTED = ("ZWork", "Probate", "koopa:/mnt/backup")
FIT_VOCAB = {"fill", "contain", "cover", "none", "scale-down"}
# W325 lesson restated: octets are integers here, so no raw quad literal sits
# in this source, and the pattern needs a FULL 4-octet address — the W324
# false-positive class ("10.5pt", "--tol 10.5") never trips it.
_OCT = (10, 168, 192, 172)


def _rfc1918_re() -> re.Pattern:
    tail = r"(?:\.\d{1,3})"
    alts = [
        r"%d%s%s%s" % (_OCT[0], tail, tail, tail),
        r"%d\.%d%s%s" % (_OCT[2], _OCT[1], tail, tail),
        r"%d\.(?:1[6-9]|2\d|3[01])%s%s" % (_OCT[3], tail, tail),
    ]
    return re.compile(r"(?<![\d.])(?:" + "|".join(alts) + r")(?![\d.])")


def boundary_violations(argv_values: List[str]) -> List[str]:
    """Protected-tree hits and raw RFC1918 quads in user-supplied strings."""
    hits: List[str] = []
    rx = _rfc1918_re()
    for raw in argv_values:
        text = str(raw)
        for token in PROTECTED:
            if token in text:
                hits.append("protected-tree")
        if rx.search(text):
            hits.append("rfc1918")
    return hits


# --------------------------------------------------------------------------
# audit core
# --------------------------------------------------------------------------


def num(rec: Dict[str, Any], key: str) -> Optional[float]:
    val = rec.get(key)
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    if isinstance(val, float) and not math.isfinite(val):
        return None
    return float(val)


def scale_of(iw: float, ih: float, rw: float, rh: float) -> Optional[float]:
    if iw <= 0 or ih <= 0 or rw <= 0 or rh <= 0:
        return None
    intrinsic = iw / ih
    rendered = rw / rh
    if intrinsic <= 0 or not math.isfinite(rendered):
        return None
    return rendered / intrinsic


def audit(recs: List[Dict[str, Any]], *, tol: float, max_drift: float,
          max_crop: float, min_box: float,
          max_render: float) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    census = {
        "records": len(recs),
        "measured": 0,
        "hidden": 0,
        "undecoded": 0,
        "impossible": 0,
        "by_fit": {},
        "no_object_fit": 0,
        "attr_pairs": 0,
        "pages": set(),
        "srcs": set(),
    }
    drifts: List[float] = []

    for rec in recs:
        page = str(rec.get("page") or "")
        src = str(rec.get("src") or "")
        fit_raw = rec.get("object_fit")
        fit = str(fit_raw).strip().lower() if fit_raw is not None else None
        hidden = bool(rec.get("hidden"))
        complete = rec.get("complete")
        iw, ih = num(rec, "intrinsic_width"), num(rec, "intrinsic_height")
        rw, rh = num(rec, "rendered_width"), num(rec, "rendered_height")
        aw, ah = num(rec, "attr_width"), num(rec, "attr_height")

        if page:
            census["pages"].add(page)
        if src:
            census["srcs"].add(src)
        key = fit if fit in FIT_VOCAB else ("absent" if fit is None else "other")
        census["by_fit"][key] = census["by_fit"].get(key, 0) + 1
        if fit is None:
            census["no_object_fit"] += 1
        if aw is not None and ah is not None and aw > 0 and ah > 0:
            census["attr_pairs"] += 1

        located = {"page": page, "src": src}
        if hidden:
            census["hidden"] += 1  # census is complete; conviction is not
        # D6 first: an impossible box invalidates every other judgement.
        impossible = (rw is not None and rh is not None
                      and (rw > max_render or rh > max_render))
        if impossible:
            census["impossible"] += 1
            findings.append({
                "law": "D6", "code": "impossible_record", **located,
                "detail": "rendered box %.1fx%.1f exceeds --max-render-px "
                          "%.0f: the capture ran before layout settled" % (
                              rw, rh, max_render),
                "rendered": [rw, rh],
            })
            continue

        # D5 next: no decode means no ratio to compare.
        undecoded = (complete is False) or iw is None or ih is None \
            or iw <= 0 or ih <= 0
        if undecoded:
            census["undecoded"] += 1
            why = ("never finished loading (complete=false)"
                   if complete is False else
                   "intrinsic size missing or non-positive")
            findings.append({
                "law": "D5", "code": "undecoded_asset", **located,
                "detail": "asset %s, so ratio drift is unmeasurable" % why,
                "intrinsic": [iw, ih], "rendered": [rw, rh],
            })
            continue

        if hidden:
            # A non-painting image cannot distort anything: D5/D6 (asset and
            # measurement defects) still stand, ratio laws cannot.
            continue

        if rw is None or rh is None:
            continue

        # D4: visible, decoded, paints nothing.
        if rw < min_box or rh < min_box:
            findings.append({
                "law": "D4", "code": "collapsed_box", **located,
                "detail": "decoded %dx%d asset renders in a %.1fx%.1f box"
                          " (below --min-box-px %.1f): it paints nothing" % (
                              iw, ih, rw, rh, min_box),
                "intrinsic": [iw, ih], "rendered": [rw, rh],
            })
            continue

        scale = scale_of(iw, ih, rw, rh)
        if scale is None or scale <= 0:
            continue
        drift = abs(1.0 - scale) * 100.0
        fit_effective = fit if fit in FIT_VOCAB else "fill"

        # A2 and A3 are ORTHOGONAL to the drift gate: a hint pair can be wrong
        # and an ``object-fit: none`` box can overflow even when the rendered
        # ratio matches the intrinsic ratio exactly (drift 0). Both fire there.
        if aw is not None and ah is not None and aw > 0 and ah > 0:
            hint_scale = (rw / rh) / (aw / ah)
            hint_drift = abs(1.0 - hint_scale) * 100.0
            if hint_drift > tol:
                advisories.append({
                    "law": "A2", "code": "hint_reservation_drift", **located,
                    "detail": "width/height attrs %dx%d reserve ratio %.4f but"
                              " the element renders %.1fx%.1f (%.4f): drift"
                              " %.2f%% defeats the CLS reservation" % (
                                  aw, ah, aw / ah, rw, rh, rw / rh,
                                  hint_drift),
                    "hint_drift_percent": round(hint_drift, 3),
                    "attrs": [aw, ah],
                })
        if fit_effective == "none":
            over_w = max(0.0, iw - rw) / iw * 100.0
            over_h = max(0.0, ih - rh) / ih * 100.0
            gap_w = max(0.0, rw - iw) / rw * 100.0
            gap_h = max(0.0, rh - ih) / rh * 100.0
            advisories.append({
                "law": "A3", "code": "none_overflow", **located,
                "detail": "object-fit:none at %.1fx%.1f for a %dx%d asset"
                          " clips %.2f%% of width / %.2f%% of height, or"
                          " leaves %.2f%% / %.2f%% empty" % (
                              rw, rh, iw, ih, over_w, over_h, gap_w, gap_h),
                "clipped_percent": [round(over_w, 3), round(over_h, 3)],
                "empty_percent": [round(gap_w, 3), round(gap_h, 3)],
                "drift_percent": round(drift, 3), "scale": round(scale, 5),
            })

        if drift <= tol:
            continue
        census["measured"] += 1
        drifts.append(drift)
        if fit_effective == "fill":
            if drift > max_drift:
                findings.append({
                    "law": "D1", "code": "fill_distortion", **located,
                    "detail": "intrinsic %dx%d (%.4f) drawn into %.1fx%.1f "
                              "(%.4f): %s by %.2f%% beyond --max-drift %.2f%%"
                              " with object-fit %s" % (
                                  iw, ih, iw / ih, rw, rh, rw / rh,
                                  "stretched wide" if scale > 1 else
                                  "stretched tall", drift, max_drift,
                                  "absent (UA default fill)" if fit is None
                                  else "= " + fit_effective),
                    "drift_percent": round(drift, 3), "scale": round(scale, 5),
                    "intrinsic": [iw, ih], "rendered": [rw, rh],
                    "object_fit": fit_effective,
                })
            else:
                advisories.append({
                    "law": "A1", "code": "drift_within_fit", **located,
                    "detail": "fill distortion %.2f%% at or below --max-drift"
                              " %.2f%%" % (drift, max_drift),
                    "drift_percent": round(drift, 3), "scale": round(scale, 5),
                })
        elif fit_effective == "cover":
            # cover keeps the box filled: uniform scale to max(), so the
            # asset's overflowing axis is the one partly discarded.
            s = max(rw / iw, rh / ih)
            axis_loss = (1.0 - 1.0 / max(iw * s / rw, ih * s / rh)) * 100.0
            payload = {
                "law": "D2" if drift > max_crop else "A1",
                "code": "crop_axis_loss" if drift > max_crop
                        else "drift_within_fit",
                **located,
                "detail": "cover into %.1fx%.1f discards %.2f%% of one axis"
                          " of a %dx%d asset (drift %.2f%%)" % (
                              rw, rh, axis_loss, iw, ih, drift),
                "axis_loss_percent": round(axis_loss, 3),
                "drift_percent": round(drift, 3), "scale": round(scale, 5),
            }
            (findings if drift > max_crop else advisories).append(payload)
        elif fit_effective == "contain":
            s = min(rw / iw, rh / ih)
            # one axis fits exactly at s; the other is under-filled by bars
            bar = (1.0 - min(iw * s / rw, ih * s / rh)) * 100.0
            payload = {
                "law": "D3" if drift > max_crop else "A1",
                "code": "letterbox_gap" if drift > max_crop
                        else "drift_within_fit",
                **located,
                "detail": "contain into %.1fx%.1f leaves %.2f%% of one axis"
                          " as empty bars for a %dx%d asset (drift %.2f%%)" % (
                              rw, rh, bar, iw, ih, drift),
                "bar_percent": round(bar, 3),
                "drift_percent": round(drift, 3), "scale": round(scale, 5),
            }
            (findings if drift > max_crop else advisories).append(payload)
        elif fit_effective == "scale-down":
            # scale-down is min(none, contain): uniform, so the axis penalty
            # is empty space, never discarded pixels.
            s = min(1.0, rw / iw, rh / ih)
            gap = (1.0 - min(iw * s / rw, ih * s / rh)) * 100.0
            advisories.append({
                "law": "A1", "code": "drift_within_fit", **located,
                "detail": "scale-down drift %.2f%%; the uniform fit leaves up"
                          " to %.2f%% of one axis empty" % (drift, gap),
                "drift_percent": round(drift, 3), "scale": round(scale, 5),
            })

    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_code: Dict[str, int] = {}
    for f in findings + advisories:
        by_code[f["code"]] = by_code.get(f["code"], 0) + 1

    findings.sort(key=lambda f: (f["law"], f["page"], f["src"],
                                 str(f.get("detail", ""))))
    advisories.sort(key=lambda f: (f["law"], f["page"], f["src"],
                                   str(f.get("detail", ""))))
    drifts.sort()

    def pct(q: float) -> Optional[float]:
        if not drifts:
            return None
        idx = min(len(drifts) - 1, max(0, int(math.ceil(q * len(drifts))) - 1))
        return round(drifts[idx], 3)

    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "version": VERSION,
        "census": {
            "records": census["records"],
            "measured": census["measured"],
            "hidden": census["hidden"],
            "undecoded": census["undecoded"],
            "impossible": census["impossible"],
            "no_object_fit": census["no_object_fit"],
            "attr_pairs": census["attr_pairs"],
            "pages": len(census["pages"]),
            "unique_srcs": len(census["srcs"]),
            "by_fit": dict(sorted(census["by_fit"].items())),
            "drift_percent": {"p50": pct(0.5), "p90": pct(0.9),
                              "max": pct(1.0)},
        },
        "findings": findings,
        "advisories": advisories,
        "by_law": dict(sorted(by_law.items())),
        "by_code": dict(sorted(by_code.items())),
        "knobs": {"tol": tol, "max_drift": max_drift, "max_crop": max_crop,
                  "min_box_px": min_box, "max_render_px": max_render,
                  "strict_advisories": None},
    }


def render_md(rep: Dict[str, Any]) -> str:
    c = rep["census"]
    lines = [
        "# Rendered-vs-intrinsic image ratio drift (%s v%s)" % (TOOL,
                                                                VERSION),
        "",
        "Schema `%s`. Records **%d** over **%d** pages / **%d** unique srcs;"
        " **%d** measured with drift above tol, %d undecoded (D5), %d"
        " impossible (D6), %d hidden, %d with no `object-fit`, %d with an"
        " attribute hint pair." % (
            rep["schema"], c["records"], c["pages"], c["unique_srcs"],
            c["measured"], c["undecoded"], c["impossible"], c["hidden"],
            c["no_object_fit"], c["attr_pairs"]),
        "",
        "|fit|count|", "|---|---|",
    ]
    for k, v in c["by_fit"].items():
        lines.append("|%s|%d|" % (k, v))
    lines += [
        "",
        "Drift percent of measured images: p50 %s · p90 %s · max %s." % (
            c["drift_percent"]["p50"], c["drift_percent"]["p90"],
            c["drift_percent"]["max"]),
        "",
        "## Findings (%d)" % len(rep["findings"]),
        "",
    ]
    if not rep["findings"]:
        lines.append("None.")
    for f in rep["findings"][:400]:
        lines.append("- **%s %s** `%s` — `%s`: %s" % (
            f["law"], f["code"], f["page"], f["src"], f["detail"]))
    if len(rep["findings"]) > 400:
        lines.append("- … %d more" % (len(rep["findings"]) - 400))
    lines += ["", "## Advisories (%d)" % len(rep["advisories"]), ""]
    if not rep["advisories"]:
        lines.append("None.")
    for f in rep["advisories"][:200]:
        lines.append("- **%s %s** `%s` — `%s`: %s" % (
            f["law"], f["code"], f["page"], f["src"], f["detail"]))
    if len(rep["advisories"]) > 200:
        lines.append("- … %d more" % (len(rep["advisories"]) - 200))
    lines.append("")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# capture (lazy Playwright; file:// only)
# --------------------------------------------------------------------------

CAPTURE_JS = r"""
() => {
  const out = [];
  for (const el of document.querySelectorAll('img')) {
    const cs = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    let hidden = cs.display === 'none' || cs.visibility === 'hidden';
    if (!hidden) {
      for (let p = el; p && p !== document.documentElement; p = p.parentElement) {
        const pc = getComputedStyle(p);
        if (pc.display === 'none' || pc.visibility === 'hidden') { hidden = true; break; }
      }
    }
    if (!hidden && (el.closest('[hidden]') || el.closest('[aria-hidden="true"]'))) hidden = true;
    const src = el.getAttribute('src') || el.currentSrc || '';
    // numeric attrs only: the audit input law rejects non-number fields
    const numAttr = v => { const n = parseFloat(v); return Number.isFinite(n) ? n : null; };
    out.push({
      src: src.split('/').pop(),
      src_ref: src,
      complete: el.complete,
      intrinsic_width: el.naturalWidth,
      intrinsic_height: el.naturalHeight,
      rendered_width: Math.round(r.width * 1000) / 1000,
      rendered_height: Math.round(r.height * 1000) / 1000,
      object_fit: cs.objectFit,
      hidden: hidden,
      attr_width: numAttr(el.getAttribute('width')),
      attr_height: numAttr(el.getAttribute('height')),
      alt: (el.getAttribute('alt') || '').slice(0, 60)
    });
  }
  return out;
}
"""

FORCE_EAGER_JS = r"""
async () => {
  const imgs = Array.from(document.querySelectorAll('img[loading="lazy"]'));
  imgs.forEach(i => { i.loading = 'eager'; });
  const deadline = Date.now() + 4000;
  while (Date.now() < deadline && !imgs.every(i => i.complete)) {
    await new Promise(r => setTimeout(r, 50));
  }
  return imgs.length;
}
"""


def capture(root: str, out_dir: str, *, viewport: Tuple[int, int], dpr: float,
            limit: Optional[int], includes: List[str],
            settle_ms: int, quiet: bool) -> Dict[str, Any]:
    from playwright.sync_api import sync_playwright  # noqa: E402  lazy

    pages: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames
                             if d not in {"__pycache__", "node_modules",
                                          ".git", "vendor"})
        for fn in sorted(filenames):
            if not fn.endswith((".html", ".htm")):
                continue
            rel = os.path.relpath(os.path.join(dirpath, fn), root)
            if includes and not any(h in rel for h in includes):
                continue
            pages.append(rel)
    if limit is not None:
        pages = pages[:limit]

    images: List[Dict[str, Any]] = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": viewport[0],
                                           "height": viewport[1]},
                                 device_scale_factor=dpr)
        page = ctx.new_page()
        for rel in pages:
            url = "file://" + os.path.abspath(os.path.join(root, rel))
            try:
                page.goto(url, wait_until="load", timeout=15000)
            except Exception as exc:  # noqa: BLE001  recorded, never fatal
                if not quiet:
                    print("capture skip %s: %s" % (rel, exc), file=sys.stderr)
                continue
            try:
                page.evaluate(FORCE_EAGER_JS)
            except Exception:  # noqa: BLE001
                pass
            if settle_ms:
                page.wait_for_timeout(settle_ms)
            try:
                rows = page.evaluate(CAPTURE_JS)
            except Exception as exc:  # noqa: BLE001
                if not quiet:
                    print("capture eval fail %s: %s" % (rel, exc),
                          file=sys.stderr)
                continue
            for row in rows:
                row["page"] = rel
                images.append(row)
            if not quiet:
                print("%s: %d img" % (rel, len(rows)), file=sys.stderr)
        ctx.close()
        browser.close()

    payload = {
        "schema": INPUT_SCHEMA,
        "generated_by": "%s --capture" % TOOL,
        "viewport": {"width": viewport[0], "height": viewport[1],
                     "dpr": dpr},
        "root": os.path.relpath(os.path.abspath(root)),
        "pages_captured": len(pages),
        "images": images,
    }
    os.makedirs(out_dir, exist_ok=True)
    meta = os.path.join(out_dir, "images.json")
    with open(meta, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, indent=1, sort_keys=True) + "\n")
    return {"metadata": meta, "records": len(images), "pages": len(pages)}


# --------------------------------------------------------------------------
# input validation
# --------------------------------------------------------------------------


def load_input(path: str) -> Tuple[Optional[Dict[str, Any]], Optional[str],
                                   int]:
    if not os.path.isfile(path):
        return None, "input not a file: %s" % path, 2
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except (OSError, ValueError) as exc:
        return None, "input not valid JSON: %s" % exc, 2
    if isinstance(raw, list):
        raw = {"schema": INPUT_SCHEMA, "images": raw}
    if not isinstance(raw, dict):
        return None, "input must be a JSON object, not %s" % type(
            raw).__name__, 2
    recs = raw.get("images")
    if not isinstance(recs, list):
        return None, "input has no 'images' list", 2
    if not recs:
        return None, "input 'images' list is empty (no-op run refused)", 2
    for i, rec in enumerate(recs):
        if not isinstance(rec, dict):
            return None, "images[%d] is not an object" % i, 2
        for key in ("intrinsic_width", "intrinsic_height", "rendered_width",
                    "rendered_height", "attr_width", "attr_height"):
            if key in rec and num(rec, key) is None:
                return None, ("images[%d].%s is not a finite number"
                              % (i, key)), 2
        fit = rec.get("object_fit")
        if fit is not None and str(fit).strip().lower() not in FIT_VOCAB:
            return None, ("images[%d].object_fit %r outside the CSS "
                          "vocabulary %s" % (i, fit, sorted(FIT_VOCAB))), 2
    for i, rec in enumerate(recs):
        for key in ("page", "src", "src_ref", "url"):
            val = rec.get(key)
            if isinstance(val, str) and _rfc1918_re().search(val):
                return None, ("images[%d].%s carries a raw private-network "
                              "address" % (i, key)), 3
    return raw, None, 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL, description=__doc__.splitlines()[0])
    ap.add_argument("--input", help="metadata JSON to audit")
    ap.add_argument("--capture", metavar="ROOT",
                    help="capture metadata JSON from local HTML under ROOT "
                         "(file:// only, no network)")
    ap.add_argument("--out", default="runs/img-render-ratio-drift",
                    help="capture output directory")
    ap.add_argument("--limit", type=int, help="capture at most N pages")
    ap.add_argument("--page-include", action="append", default=[],
                    help="capture only paths containing SUBSTR (repeatable)")
    ap.add_argument("--viewport", default="1280x720")
    ap.add_argument("--dpr", type=float, default=1.0)
    ap.add_argument("--settle-ms", type=int, default=120)
    ap.add_argument("--tol", type=float, default=0.5)
    ap.add_argument("--max-drift", dest="max_drift", type=float, default=2.0)
    ap.add_argument("--max-crop", dest="max_crop", type=float, default=12.0)
    ap.add_argument("--min-box-px", dest="min_box_px", type=float, default=1.0)
    ap.add_argument("--max-render-px", dest="max_render_px", type=float,
                    default=100000.0)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true", help="print full JSON")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if boundary_violations([v for v in (argv if argv is not None
                                        else sys.argv[1:])
                            if isinstance(v, str)]):
        print("boundary: protected tree or raw LAN address in arguments",
              file=sys.stderr)
        return 3

    if not args.input and not args.capture:
        print("law: pass --input FILE or --capture ROOT", file=sys.stderr)
        return 2

    for name in ("tol", "max_drift", "max_crop"):
        if getattr(args, name) <= 0:
            print("knob: --%s must be > 0" % name.replace("_", "-"),
                  file=sys.stderr)
            return 2
    if args.max_drift < args.tol:
        print("knob: --max-drift must be >= --tol", file=sys.stderr)
        return 2
    if args.min_box_px < 0 or args.max_render_px <= 0 or args.dpr <= 0:
        print("knob: --min-box-px >= 0, --max-render-px > 0, --dpr > 0",
              file=sys.stderr)
        return 2
    m = re.fullmatch(r"(\d+)x(\d+)", args.viewport)
    if not m:
        print("knob: --viewport must be WxH", file=sys.stderr)
        return 2
    viewport = (int(m.group(1)), int(m.group(2)))

    if args.capture:
        if not os.path.isdir(args.capture):
            print("law: --capture root not a directory", file=sys.stderr)
            return 2
        if not any(fn.endswith((".html", ".htm"))
                   for _, _, fns in os.walk(args.capture) for fn in fns):
            print("law: no HTML under --capture root", file=sys.stderr)
            return 2
        root_abs = os.path.abspath(args.capture)
        out_abs = os.path.abspath(args.out)
        if out_abs == root_abs or out_abs.startswith(root_abs + os.sep):
            print("law: --out must not sit inside the captured tree",
                  file=sys.stderr)
            return 2
        info = capture(args.capture, args.out, viewport=viewport, dpr=args.dpr,
                       limit=args.limit, includes=args.page_include,
                       settle_ms=args.settle_ms, quiet=args.quiet)
        print(json.dumps(info, indent=1, sort_keys=True))
        args.input = info["metadata"]

    data, err, rc = load_input(args.input)
    if err:
        print("law: %s" % err, file=sys.stderr)
        return rc

    rep = audit(data["images"], tol=args.tol, max_drift=args.max_drift,
                max_crop=args.max_crop, min_box=args.min_box_px,
                max_render=args.max_render_px)
    rep["knobs"]["strict_advisories"] = bool(args.strict_advisories)
    rep["input"] = os.path.relpath(os.path.abspath(args.input))
    if isinstance(data.get("viewport"), dict):
        rep["viewport"] = data["viewport"]
    rep["rc"] = 1 if (rep["findings"] or (args.strict_advisories
                                          and rep["advisories"])) else 0

    if not args.quiet or args.json:
        if args.json:
            print(json.dumps(rep, indent=1, sort_keys=True))
        else:
            c = rep["census"]
            print("%s: %d records / %d pages · %d findings %s · %d advisories"
                  " · rc %d" % (
                      TOOL, c["records"], c["pages"], len(rep["findings"]),
                      json.dumps(rep["by_law"], sort_keys=True),
                      len(rep["advisories"]), rep["rc"]))
            for f in rep["findings"][:25]:
                print("  %s %s %s :: %s" % (f["law"], f["page"], f["src"],
                                            f["detail"]))

    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)) or ".",
                    exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(rep, indent=1, sort_keys=True) + "\n")
    if args.md_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.md_out)) or ".",
                    exist_ok=True)
        with open(args.md_out, "w", encoding="utf-8") as fh:
            fh.write(render_md(rep))
    return rep["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
