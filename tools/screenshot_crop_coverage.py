#!/usr/bin/env python3
"""Screenshot element-crop coverage (JSON -> single-file Markdown).

Wave 211 (l3-portfolio/ai-eval-portfolio): synthetic grounding boxes in
viewports in, ONE actionable Markdown coverage report out (zero external
CDN, zero images — pure text tables).

LAWS (pinned by test_screenshot_crop_coverage_pins.py):
- SCHEMA: l3-portfolio/screenshot-crop-coverage/v1; doc = {title,
  viewports, elements}; viewport = {name, width, height}; element =
  {id, viewport, box{x,y,w,h}}; order = INPUT order (no clock,
  deterministic).
- VALIDATION: errors bad_schema (doc/viewport/element/box shape,
  empty-or-non-str name/id/viewport ref), no_viewports, no_elements,
  dup_viewport, dup_element, bad_viewport_ref (element references an
  unknown viewport name), bad_size (width/height bool/neg/zero/non-
  number), bad_box (box values non-number; w/h <= 0) -> rc 3.
- BUCKET LAW: bucket is COMPUTED from viewport WIDTH, never from the
  name: width >= 1024 -> desktop; 768 <= width < 1024 -> tablet;
  width < 768 -> mobile. Thresholds inclusive at 1024 and 768.
- COVERAGE LAW: per element, intersect box with [0,W]x[0,H]:
  ix = min(x+w, W) - max(x, 0) (clamped >= 0), iy likewise;
  coverage = visible_area / box_area, ROUNDED TO 3 in the envelope AND
  every displayed string (single source of truth).
- STATUS LAW: FULLY_VISIBLE iff ix == w and iy == h (exact, no
  epsilon); OFFSCREEN iff coverage (exact) == 0.0; else CLIPPED.
- CLIPPED-SIDES LAW: sides crossed, FIXED order left,top,right,bottom,
  joined "+": left iff x < 0; top iff y < 0; right iff x+w > W;
  bottom iff y+h > H. Empty when none (FULLY_VISIBLE) -> "(none)".
- FAILURE-SORT LAW: actionable failure table = every non-FULLY_VISIBLE
  element, sorted by (coverage_pct asc, id asc) — worst first,
  deterministic tie-break.
- BUCKET CENSUS LAW: bucket_census lists ALL THREE buckets (desktop/
  tablet/mobile) with per-bucket {n_elements, n_fully, n_clipped,
  n_offscreen, mean_coverage_pct}; sums: n_elements == doc elements;
  n_fully+n_clipped+n_offscreen == n_elements per bucket; empty bucket
  mean_coverage_pct = 0.0.
- MD ESCAPE LAW: pipe chars in ids/names/viewport refs escape to backslash-pipe;
  newlines collapse to spaces.
- MIRROR LAW: the per-bucket table mirrors the census (text, counts);
  the report has a summary line
  "<n> elements across <m> viewports: F fully visible, C clipped, O
  offscreen. Mean coverage M%." with M = round(total coverage / n *
  100, 1).
- FOOTER LAW: "screenshot-crop-coverage v1 · deterministic ·
  zero-CDN".
- ENVELOPE: schema, title, n_elements, n_viewports, bucket_census,
  overall mean_coverage_pct, rows [{id, viewport, bucket,
  coverage_pct, status, clipped_sides}] in INPUT order, md_bytes,
  md_sha256.
- CLI: prefix "scc:"; --in DOC.json --out REPORT.md [--json] [--quiet];
  rc 0 ok, 2 bad args/IO/json, 3 bad doc; stderr receipt line.

stdlib only. Deterministic: same bytes every run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/screenshot-crop-coverage/v1"
BUCKETS = ("desktop", "tablet", "mobile")
STATUSES = ("FULLY_VISIBLE", "CLIPPED", "OFFSCREEN")
SIDE_ORDER = ("left", "top", "right", "bottom")


class DocError(Exception):
    """Raised for any law violation (rc 3)."""


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def esc_md(s):
    """MD ESCAPE LAW: pipes escaped, newlines collapsed."""
    return str(s).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def bucket_of(width):
    """BUCKET LAW (width thresholds inclusive at 1024 / 768)."""
    if width >= 1024:
        return "desktop"
    if width >= 768:
        return "tablet"
    return "mobile"


def parse_doc(doc):
    """Validate the doc. Returns (title, viewports, elements). Raises DocError."""
    if not isinstance(doc, dict):
        raise DocError("bad_schema")
    title = doc.get("title")
    vps = doc.get("viewports")
    els = doc.get("elements")
    if not isinstance(title, str) or not title:
        raise DocError("bad_schema")
    if not isinstance(vps, list):
        raise DocError("bad_schema")
    if not isinstance(els, list):
        raise DocError("bad_schema")
    if not vps:
        raise DocError("no_viewports")
    if not els:
        raise DocError("no_elements")
    vmap = {}
    for v in vps:
        if not isinstance(v, dict):
            raise DocError("bad_schema")
        name = v.get("name")
        if not isinstance(name, str) or not name:
            raise DocError("bad_schema")
        if name in vmap:
            raise DocError("dup_viewport")
        w, h = v.get("width"), v.get("height")
        if not _num(w) or w <= 0 or not _num(h) or h <= 0:
            raise DocError("bad_size")
        vmap[name] = (w, h)
    seen = set()
    for e in els:
        if not isinstance(e, dict):
            raise DocError("bad_schema")
        eid = e.get("id")
        if not isinstance(eid, str) or not eid:
            raise DocError("bad_schema")
        if eid in seen:
            raise DocError("dup_element")
        seen.add(eid)
        ref = e.get("viewport")
        if not isinstance(ref, str) or not ref:
            raise DocError("bad_schema")
        if ref not in vmap:
            raise DocError("bad_viewport_ref")
        box = e.get("box")
        if not isinstance(box, dict):
            raise DocError("bad_schema")
        for f in ("x", "y", "w", "h"):
            if not _num(box.get(f)):
                raise DocError("bad_box")
        if box["w"] <= 0 or box["h"] <= 0:
            raise DocError("bad_box")
    return title, vmap, els


def measure(el, vmap):
    """COVERAGE + STATUS + SIDES laws for one element. Returns dict."""
    W, H = vmap[el["viewport"]]
    b = el["box"]
    x, y, w, h = b["x"], b["y"], b["w"], b["h"]
    ix = max(0.0, min(x + w, W) - max(x, 0))
    iy = max(0.0, min(y + h, H) - max(y, 0))
    exact_cov = (ix * iy) / (w * h)
    if ix == w and iy == h:
        status = "FULLY_VISIBLE"
    elif exact_cov == 0.0:
        status = "OFFSCREEN"
    else:
        status = "CLIPPED"
    sides = []
    if x < 0:
        sides.append("left")
    if y < 0:
        sides.append("top")
    if x + w > W:
        sides.append("right")
    if y + h > H:
        sides.append("bottom")
    return {
        "id": el["id"],
        "viewport": el["viewport"],
        "bucket": bucket_of(W),
        "coverage": round(exact_cov, 3),
        "status": status,
        "clipped_sides": "+".join(sides) if sides else "(none)",
    }


def build_report(title, vmap, rows):
    """Returns (markdown text, census dict, overall stats)."""
    census = {b: {"n_elements": 0, "n_fully": 0, "n_clipped": 0,
                  "n_offscreen": 0, "_cov_sum": 0.0} for b in BUCKETS}
    for r in rows:
        c = census[r["bucket"]]
        c["n_elements"] += 1
        c["n_fully"] += r["status"] == "FULLY_VISIBLE"
        c["n_clipped"] += r["status"] == "CLIPPED"
        c["n_offscreen"] += r["status"] == "OFFSCREEN"
        c["_cov_sum"] += r["coverage"]
    out_census = {}
    for b in BUCKETS:
        c = census[b]
        mean = round(c["_cov_sum"] * 100.0 / c["n_elements"], 1) \
            if c["n_elements"] else 0.0
        out_census[b] = {
            "n_elements": c["n_elements"],
            "n_fully": c["n_fully"],
            "n_clipped": c["n_clipped"],
            "n_offscreen": c["n_offscreen"],
            "mean_coverage_pct": mean,
        }
    n = len(rows)
    total_cov = sum(r["coverage"] for r in rows)
    overall = round(total_cov * 100.0 / n, 1)
    n_full = sum(1 for r in rows if r["status"] == "FULLY_VISIBLE")
    n_clip = sum(1 for r in rows if r["status"] == "CLIPPED")
    n_off = sum(1 for r in rows if r["status"] == "OFFSCREEN")

    lines = []
    lines.append("# Screenshot crop coverage · " + esc_md(title))
    lines.append("")
    lines.append("%d elements across %d viewports: %d fully visible, "
                 "%d clipped, %d offscreen. Mean coverage %s%%."
                 % (n, len(vmap), n_full, n_clip, n_off, overall))
    lines.append("")
    lines.append("## Viewport buckets")
    lines.append("")
    lines.append("| Bucket | Viewport | Size | Elements | Fully | Clipped | "
                 "Offscreen | Mean cov % |")
    lines.append("|---|---|---|---|---|---|---|---|")
    # group viewports by bucket, input order within a bucket
    for b in BUCKETS:
        for vname, (W, H) in vmap.items():
            if bucket_of(W) != b:
                continue
            c = out_census[b]
            vrows = [r for r in rows if r["viewport"] == vname]
            vf = sum(1 for r in vrows if r["status"] == "FULLY_VISIBLE")
            vc = sum(1 for r in vrows if r["status"] == "CLIPPED")
            vo = sum(1 for r in vrows if r["status"] == "OFFSCREEN")
            vm = round(sum(r["coverage"] for r in vrows) * 100.0
                       / len(vrows), 1) if vrows else 0.0
            lines.append("| %s | %s | %sx%s | %d | %d | %d | %d | %s |"
                         % (b, esc_md(vname), W, H, len(vrows), vf, vc, vo, vm))
    for b in BUCKETS:
        c = out_census[b]
        lines.append("| **%s (all)** | — | — | %d | %d | %d | %d | %s |"
                     % (b, c["n_elements"], c["n_fully"], c["n_clipped"],
                        c["n_offscreen"], c["mean_coverage_pct"]))
    lines.append("")
    lines.append("## Actionable failures (worst first)")
    lines.append("")
    fails = [r for r in rows if r["status"] != "FULLY_VISIBLE"]
    fails.sort(key=lambda r: (r["coverage"], r["id"]))
    if not fails:
        lines.append("_None — every element is fully visible._")
    else:
        lines.append("| Rank | Element | Viewport | Bucket | Coverage % | "
                     "Status | Clipped sides |")
        lines.append("|---|---|---|---|---|---|---|")
        for i, r in enumerate(fails, 1):
            lines.append("| %d | %s | %s | %s | %s | %s | %s |"
                         % (i, esc_md(r["id"]), esc_md(r["viewport"]),
                            r["bucket"], r["coverage"], r["status"],
                            esc_md(r["clipped_sides"])))
    lines.append("")
    lines.append("## All elements (input order)")
    lines.append("")
    lines.append("| # | Element | Viewport | Bucket | Coverage % | Status | "
                 "Clipped sides |")
    lines.append("|---|---|---|---|---|---|---|")
    for i, r in enumerate(rows, 1):
        lines.append("| %d | %s | %s | %s | %s | %s | %s |"
                     % (i, esc_md(r["id"]), esc_md(r["viewport"]),
                        r["bucket"], r["coverage"], r["status"],
                        esc_md(r["clipped_sides"])))
    lines.append("")
    lines.append("screenshot-crop-coverage v1 · deterministic · zero-CDN")
    return "\n".join(lines) + "\n", out_census, overall


def envelope(title, vmap, rows, census, overall, md):
    return {
        "schema": SCHEMA,
        "title": title,
        "n_elements": len(rows),
        "n_viewports": len(vmap),
        "bucket_census": census,
        "overall_mean_coverage_pct": overall,
        "rows": [{"id": r["id"], "viewport": r["viewport"],
                  "bucket": r["bucket"], "coverage_pct": r["coverage"],
                  "status": r["status"],
                  "clipped_sides": r["clipped_sides"]} for r in rows],
        "md_bytes": len(md.encode("utf-8")),
        "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(prog="screenshot_crop_coverage.py",
                                 description=("usage: screenshot_crop_coverage.py "
                                              "--in DOC.json --out REPORT.md "
                                              "[--json] [--quiet]\nschema: " + SCHEMA))
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--out", dest="out", required=True)
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON on stdout")
    ap.add_argument("--quiet", action="store_true", help="no stderr receipt")
    args = ap.parse_args(argv)
    try:
        with open(args.inp, "r", encoding="utf-8") as fh:
            raw = fh.read()
    except OSError as exc:
        print("scc: unreadable input: %s" % exc, file=sys.stderr)
        return 2
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        print("scc: json_error: %s" % exc, file=sys.stderr)
        return 2
    try:
        title, vmap, els = parse_doc(doc)
    except DocError as exc:
        print("scc: %s" % exc, file=sys.stderr)
        return 3
    rows = [measure(e, vmap) for e in els]
    md, census, overall = build_report(title, vmap, rows)
    env = envelope(title, vmap, rows, census, overall, md)
    try:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    except OSError as exc:
        print("scc: unwritable output: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(env, indent=2, ensure_ascii=False))
    if not args.quiet:
        print("scc: wrote %s (%d B) mean %s%% elements %d"
              % (args.out, env["md_bytes"], env["overall_mean_coverage_pct"],
                 env["n_elements"]), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())