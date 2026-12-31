#!/usr/bin/env python3
"""Per-element-type grounding hit-rate CLI (Wave 615). Stdlib only.

Reads JSONL predictions, one per line:
  {"id": "...", "element_type": "button", "pred": [x0,y0,x1,y1], "gold": [x0,y0,x1,y1]}
Reports hit rate (IoU >= threshold) overall and per element_type,
plus mean IoU per slice. Deterministic; no network.

CLI: python3 tools/grounding_slice_hit_rate.py --input preds.jsonl [--threshold 0.5] [--json]
Exit 0 on success, 2 on bad input/threshold.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

def iou(a, b):
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix1 - ix0) * max(0.0, iy1 - iy0)
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - inter
    return inter / union if union > 0 else 0.0

def _box(v, field, line_no):
    if not isinstance(v, list) or len(v) != 4 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in v):
        raise ValueError(f"line {line_no}: {field} must be [x0,y0,x1,y1] numbers")
    if not (v[2] > v[0] and v[3] > v[1]):
        raise ValueError(f"line {line_no}: {field} must have positive extents")
    return tuple(float(x) for x in v)

def parse_jsonl(text):
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as e:
            raise ValueError(f"line {n}: invalid JSON: {e}") from None
        if not isinstance(rec, dict):
            raise ValueError(f"line {n}: record must be an object")
        et = rec.get("element_type")
        if not isinstance(et, str) or not et.strip():
            raise ValueError(f"line {n}: element_type must be a non-empty string")
        rows.append({"id": rec.get("id", f"row-{n}"), "element_type": et.strip(),
                     "pred": _box(rec.get("pred"), "pred", n), "gold": _box(rec.get("gold"), "gold", n)})
    if not rows:
        raise ValueError("no records")
    return rows

def score(rows, threshold=0.5):
    if not (0.0 < threshold <= 1.0):
        raise ValueError("threshold must be in (0, 1]")
    slices = {}
    for r in rows:
        s = slices.setdefault(r["element_type"], {"n": 0, "hits": 0, "iou_sum": 0.0})
        v = iou(r["pred"], r["gold"]); s["n"] += 1; s["iou_sum"] += v
        if v >= threshold: s["hits"] += 1
    def agg(s):
        return {"n": s["n"], "hits": s["hits"],
                "hit_rate": round(s["hits"] / s["n"], 4) if s["n"] else 0.0,
                "mean_iou": round(s["iou_sum"] / s["n"], 4) if s["n"] else 0.0}
    overall = {"n": len(rows), "hits": sum(s["hits"] for s in slices.values()),
               "iou_sum": sum(s["iou_sum"] for s in slices.values())}
    return {"threshold": threshold, "overall": agg(overall),
            "by_element_type": {k: agg(slices[k]) for k in sorted(slices)}}

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", required=True, help="JSONL predictions file")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text table")
    args = ap.parse_args(argv)
    try:
        result = score(parse_jsonl(Path(args.input).read_text(encoding="utf-8")), args.threshold)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True)); return 0
    o = result["overall"]
    print(f"threshold={result['threshold']} overall n={o['n']} hits={o['hits']} hit_rate={o['hit_rate']} mean_iou={o['mean_iou']}")
    for k, v in result["by_element_type"].items():
        print(f"{k}: n={v['n']} hits={v['hits']} hit_rate={v['hit_rate']} mean_iou={v['mean_iou']}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
