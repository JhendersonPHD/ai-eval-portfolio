#!/usr/bin/env python3
"""Screenshot-diff region digest CLI (JSON -> Markdown).

Prefix sdrd:. Schema l3-portfolio/screenshot-diff-region-digest/v1.

Aggregates synthetic visual-regression diff regions (region_id, label,
bbox [x0,y0,x1,y1], changed_px) into a ranked Markdown digest:
  * regions ranked by area (desc; ties -> region_id asc),
  * overlapping pairs by IoU (desc; ties -> ids asc), IoU > 0 only,
  * near-duplicate findings (pair IoU >= DUPLICATE_IOU),
  * census + verdict header.

Laws (grounded 2026-12-22 via search_hub IoU glossaries: learnml.io,
voxel51.com, pyimagesearch.com, supervisely.com — IoU = inter / union):
  * IoU(a,b) = inter_area / (area_a + area_b - inter_area).
  * share = area / canvas_area; changed_ratio = changed_px / area; %.3f.
  * bbox law: 0 <= x0 < x1 <= canvas_width, 0 <= y0 < y1 <= canvas_height.
  * VERDICT law: PASS iff no pair has IoU >= DUPLICATE_IOU (0.5).
  * Determinism: no timestamps; input region order is irrelevant.
rc: 0 PASS / 3 FAIL / 4 --fail-on-verdict on FAIL / 2 parse-or-io error.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import sys
from collections import namedtuple

PREFIX = "sdrd:"
SCHEMA = "l3-portfolio/screenshot-diff-region-digest/v1"
DUPLICATE_IOU = 0.5
DEFAULT_TITLE = "Screenshot diff region digest"
REGION_KEYS = {"region_id", "label", "bbox", "changed_px"}

Pair = namedtuple("Pair", "a b iou inter")


class SdrdError(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _is_int(v):
    return type(v) is int


def _validate(payload):
    """-> (title, cw, ch, regions). Raises SdrdError(code) on violation."""
    if not isinstance(payload, dict):
        raise SdrdError("bad_payload")
    regions = payload.get("regions")
    if not isinstance(regions, list):
        raise SdrdError("bad_regions")
    if not regions:
        raise SdrdError("empty_regions")
    canvas = payload.get("canvas")
    if not isinstance(canvas, dict):
        raise SdrdError("bad_canvas")
    cw, ch = canvas.get("width"), canvas.get("height")
    if not _is_int(cw) or not _is_int(ch) or cw < 1 or ch < 1:
        raise SdrdError("bad_canvas")
    out = []
    for r in regions:
        if not isinstance(r, dict) or set(r.keys()) != REGION_KEYS:
            raise SdrdError("bad_region_keys")
        rid, label = r["region_id"], r["label"]
        if not isinstance(rid, str) or not rid or not isinstance(label, str):
            raise SdrdError("bad_region_id")
        bbox = r["bbox"]
        if (not isinstance(bbox, list) or len(bbox) != 4
                or not all(_is_int(v) for v in bbox)):
            raise SdrdError("bad_bbox")
        x0, y0, x1, y1 = bbox
        if not (0 <= x0 < x1 <= cw and 0 <= y0 < y1 <= ch):
            raise SdrdError("bad_bbox")
        area = (x1 - x0) * (y1 - y0)
        cpx = r["changed_px"]
        if not _is_int(cpx) or cpx < 0 or cpx > area:
            raise SdrdError("bad_changed_px")
        out.append({"region_id": rid, "label": label, "bbox": list(bbox),
                    "area": area, "changed_px": cpx})
    ids = [r["region_id"] for r in out]
    if len(set(ids)) != len(ids):
        raise SdrdError("duplicate_region_id")
    title = payload.get("title")
    if title is not None and not isinstance(title, str):
        raise SdrdError("bad_title")
    return (title or DEFAULT_TITLE), cw, ch, out


def rank_regions(regions):
    """Ranking law: area desc, ties -> region_id asc."""
    return sorted(regions, key=lambda r: (-r["area"], r["region_id"]))


def overlap_pairs(regions):
    """All IoU > 0 pairs; sorted (-IoU, region_a, region_b)."""
    by_id = sorted(regions, key=lambda r: r["region_id"])
    pairs = []
    for a, b in itertools.combinations(by_id, 2):
        ax0, ay0, ax1, ay1 = a["bbox"]
        bx0, by0, bx1, by1 = b["bbox"]
        ix0, iy0 = max(ax0, bx0), max(ay0, by0)
        ix1, iy1 = min(ax1, bx1), min(ay1, by1)
        iw, ih = ix1 - ix0, iy1 - iy0
        if iw <= 0 or ih <= 0:
            continue
        inter = iw * ih
        iou = inter / (a["area"] + b["area"] - inter)
        pairs.append(Pair(a["region_id"], b["region_id"], iou, inter))
    pairs.sort(key=lambda p: (-p.iou, p.a, p.b))
    return pairs


def _md(title, cw, ch, ranked, pairs, findings, total_changed, verdict):
    lines = ["# %s" % title, ""]
    lines.append(
        "census: regions %d · canvas %dx%d · overlapping_pairs %d"
        " · duplicate_pairs %d · total_changed_px %d · verdict **%s**"
        % (len(ranked), cw, ch, len(pairs), len(findings), total_changed,
           verdict))
    lines.append("")
    lines.append("## Regions ranked by area")
    lines.append("")
    lines.append("| rank | region_id | label | bbox | area | share"
                 " | changed_px | changed_ratio |")
    lines.append("|---|---|---|---|---|---|---|---|")
    canvas_area = cw * ch
    for i, r in enumerate(ranked, 1):
        x0, y0, x1, y1 = r["bbox"]
        lines.append(
            "| %d | %s | %s | %d,%d,%d,%d | %d | %.3f | %d | %.3f |"
            % (i, r["region_id"], r["label"], x0, y0, x1, y1, r["area"],
               r["area"] / canvas_area, r["changed_px"],
               r["changed_px"] / r["area"]))
    lines.append("")
    lines.append("## Overlapping region pairs (IoU > 0)")
    lines.append("")
    if pairs:
        lines.append("| region_a | region_b | iou | intersection_px |")
        lines.append("|---|---|---|---|")
        for p in pairs:
            lines.append("| %s | %s | %.3f | %d |"
                         % (p.a, p.b, p.iou, p.inter))
    else:
        lines.append("_No overlapping region pairs — all regions"
                     " disjoint._")
    lines.append("")
    lines.append("## Near-duplicate findings (IoU >= %.1f)" % DUPLICATE_IOU)
    lines.append("")
    if findings:
        lines.append("| region_a | region_b | iou |")
        lines.append("|---|---|---|")
        for p in findings:
            lines.append("| %s | %s | %.3f |" % (p.a, p.b, p.iou))
    else:
        lines.append("_No near-duplicate pairs — every IoU < %.1f._"
                     % DUPLICATE_IOU)
    lines.append("")
    lines.append("schema %s · %d regions" % (SCHEMA, len(ranked)))
    return "\n".join(lines) + "\n", verdict


def run(text, title=None):
    """Parse + digest; returns (envelope, markdown)."""
    try:
        payload = json.loads(text)
    except ValueError:
        raise SdrdError("bad_json")
    dtitle, cw, ch, regions = _validate(payload)
    title = title or dtitle
    ranked = rank_regions(regions)
    pairs = overlap_pairs(regions)
    findings = [p for p in pairs if p.iou >= DUPLICATE_IOU]
    verdict = "FAIL" if findings else "PASS"
    total_changed = sum(r["changed_px"] for r in regions)
    md, verdict = _md(title, cw, ch, ranked, pairs, findings,
                      total_changed, verdict)
    canvas_area = cw * ch
    env = {
        "schema": SCHEMA,
        "title": title,
        "census": {
            "regions": len(ranked),
            "canvas_width": cw,
            "canvas_height": ch,
            "overlapping_pairs": len(pairs),
            "duplicate_pairs": len(findings),
            "total_changed_px": total_changed,
        },
        "regions": [
            {"region_id": r["region_id"], "label": r["label"],
             "bbox": r["bbox"], "area": r["area"],
             "share": round(r["area"] / canvas_area, 3),
             "changed_px": r["changed_px"],
             "changed_ratio": round(r["changed_px"] / r["area"], 3)}
            for r in ranked
        ],
        "pairs": [
            {"region_a": p.a, "region_b": p.b, "iou": round(p.iou, 3),
             "intersection_px": p.inter} for p in pairs
        ],
        "findings": [
            {"region_a": p.a, "region_b": p.b, "iou": round(p.iou, 3)}
            for p in findings
        ],
        "verdict": verdict,
        "markdown_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
    }
    return env, md


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="screenshot_diff_region_digest.py",
        description="Synthetic screenshot-diff region digest (JSON->MD).")
    ap.add_argument("input", help="JSON with canvas + regions")
    ap.add_argument("--out", help="also write the Markdown to this path")
    ap.add_argument("--json", action="store_true",
                    help="emit the JSON envelope instead of Markdown")
    ap.add_argument("--title", help="override the digest title")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 on FAIL instead of 3")
    a = ap.parse_args(argv)
    try:
        with open(a.input, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        print("%s: bad_input" % PREFIX, file=sys.stderr)
        return 2
    try:
        env, md = run(text, title=a.title)
    except SdrdError as e:
        print("%s: %s" % (PREFIX, e.code), file=sys.stderr)
        return 2
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(md)
        print("%s: wrote %s (sha256 %s) verdict %s"
              % (PREFIX, a.out, env["markdown_sha256"][:12],
                 env["verdict"]), file=sys.stderr)
    if a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    else:
        sys.stdout.write(md)
    if a.fail_on_verdict and env["verdict"] == "FAIL":
        return 4
    return 0 if env["verdict"] == "PASS" else 3


if __name__ == "__main__":
    sys.exit(main())
