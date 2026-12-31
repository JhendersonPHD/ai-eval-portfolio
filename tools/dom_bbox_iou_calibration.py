#!/usr/bin/env python3
"""DOM-bbox IoU calibration table CLI (wave 240).

Reads a synthetic CUA prediction record (JSON), computes per-resolution
bounding-box IoU calibration tables + pass-rate deltas across resolutions,
and renders a deterministic Markdown report. Pure stdlib, zero CDN, no
timestamps (byte-identical reruns).

Laws (pinned in test_dom_bbox_iou_calibration.py):
  1. Fixture dogfood census is exact (24 predictions, 3 resolutions,
     overall mean_iou 0.5965, median 0.6, pass@0.50 0.7083, PASS, rc 0).
  2. IoU law: identical boxes -> 1.0; disjoint -> 0.0; concentric
     containment scaled by k -> k^2; same-size offset by d -> (w-d)/(w+d).
  3. Box law: [x0, y0, x1, y1] with x1 > x0 and y1 > y0 (positive
     extents); non-numeric / wrong length / collapsed -> violations.
  4. Resolution law: "<w>x<h>" with both parts positive integers;
     per-resolution rows sorted by (w, h) numerically ascending.
  5. Identity laws: non-empty str id (duplicate -> duplicate_id);
     non-empty str category.
  6. Pass-rate delta laws: deltas vs baseline (0.50) and vs overall are
     computed from the ROUNDED (4dp) pass rates, then rounded to 4dp.
  7. Threshold laws: closed set {0.50, 0.75, 0.90}; bench-level
     min_mean_iou / min_pass_rate override CLI defaults; non-numeric ->
     bad_threshold.
  8. Verdict law: PASS iff overall mean_iou >= min_mean_iou AND
     overall pass@0.50 >= min_pass_rate (both inclusive).
  9. rc laws: 0 PASS, 3 FAIL, 4 FAIL under --fail-on-verdict,
     2 invalid record or missing file.
 10. All 15 violation codes reachable via the CLI (rc 2).
 11. Determinism: two runs produce byte-identical Markdown + envelope.
 12. Per-category rows sorted by category name ascending with exact
     counts + mean IoU + pass@0.50.
 13. Envelope carries schema, census, overall/per_resolution/per_category,
     per-call details and md_sha256 matching the rendered Markdown.
 14. Median law: even n -> mean of the two middle sorted IoU values,
     rounded 4dp (odd n -> middle value).
 15. Markdown structure: title, overall + per-resolution + per-category +
     per-prediction tables, verdict section, footer schema stamp; zero
     external references (no <link>/<script>/http images).
 16. Zero-IoU census: disjoint predictions counted in census.zero_iou.
 17. Both runners agree: __main__ prints "17 passed"; pytest collects all.

Usage:
    python3 tools/dom_bbox_iou_calibration.py FIXTURE.json \
        [--out calibration.md] [--json] [--title T] \
        [--min-mean-iou X] [--min-pass-rate Y] [--fail-on-verdict]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass

PREFIX = "dbic"
SCHEMA = "l3-portfolio/dom-bbox-iou-calibration/v1"
DEFAULT_TITLE = "DOM-BBox IoU Calibration"
DEFAULT_MIN_MEAN_IOU = 0.55
DEFAULT_MIN_PASS_RATE = 0.65
THRESHOLDS = (0.50, 0.75, 0.90)
RESOLUTION_RE = re.compile(r"^(\d+)x(\d+)$")


class DbicError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class Pred:
    id: str
    resolution: str
    category: str
    truth: tuple
    pred: tuple


def _labels() -> list:
    return ["%.2f" % t for t in THRESHOLDS]


def _str_field(rec: dict, key: str, code: str) -> str:
    val = rec.get(key)
    if not isinstance(val, str) or not val.strip():
        raise DbicError(code, "%s must be a non-empty string, got %r" % (key, val))
    return val


def _num_field(bench: dict, key: str, default: float) -> float:
    val = bench.get(key, default)
    if not isinstance(val, (int, float)) or isinstance(val, bool):
        raise DbicError("bad_threshold", "%s must be a number, got %r" % (key, val))
    return float(val)


def _box(val, code: str) -> tuple:
    """Validate a [x0, y0, x1, y1] box with positive extents."""
    if not isinstance(val, (list, tuple)) or len(val) != 4:
        raise DbicError(code, "box must be a 4-list [x0, y0, x1, y1], got %r" % (val,))
    for v in val:
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            raise DbicError("bbox_not_numeric", "box coords must be numbers, got %r" % (val,))
    x0, y0, x1, y1 = (float(v) for v in val)
    if x1 <= x0 or y1 <= y0:
        raise DbicError("bbox_malformed",
                        "box needs x1 > x0 and y1 > y0, got %r" % (val,))
    return (x0, y0, x1, y1)


def validate_record(obj) -> dict:
    """Validate the top-level record; returns the benchmark dict."""
    if not isinstance(obj, dict):
        raise DbicError("missing_benchmark", "top level must be an object")
    bench = obj.get("benchmark")
    if not isinstance(bench, dict):
        raise DbicError("missing_benchmark", "missing 'benchmark' object")
    _str_field(bench, "name", "bad_name")
    preds = bench.get("predictions")
    if not isinstance(preds, list):
        raise DbicError("bad_predictions", "predictions must be a list")
    if not preds:
        raise DbicError("empty_predictions", "predictions must be non-empty")
    return bench


def parse_preds(bench: dict) -> list:
    seen: set = set()
    out: list = []
    for rec in bench["predictions"]:
        if not isinstance(rec, dict):
            raise DbicError("bad_pred", "prediction must be an object, got %r" % (rec,))
        pid = _str_field(rec, "id", "bad_id")
        if pid in seen:
            raise DbicError("duplicate_id", "duplicate prediction id %r" % pid)
        seen.add(pid)
        res = _str_field(rec, "resolution", "bad_resolution")
        m = RESOLUTION_RE.match(res)
        if not m or int(m.group(1)) <= 0 or int(m.group(2)) <= 0:
            raise DbicError("bad_resolution",
                            "resolution must be <w>x<h> with positive ints, got %r" % res)
        cat = _str_field(rec, "category", "bad_category")
        truth = _box(rec.get("truth"), "bad_truth_box")
        pred = _box(rec.get("pred"), "bad_pred_box")
        out.append(Pred(pid, res, cat, truth, pred))
    return out


def iou(a: tuple, b: tuple) -> float:
    """Intersection-over-union of two axis-aligned boxes."""
    ix0 = max(a[0], b[0])
    iy0 = max(a[1], b[1])
    ix1 = min(a[2], b[2])
    iy1 = min(a[3], b[3])
    iw = ix1 - ix0
    ih = iy1 - iy0
    if iw <= 0 or ih <= 0:
        return 0.0
    inter = iw * ih
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _median(vals: list) -> float:
    s = sorted(vals)
    n = len(s)
    if not n:
        return 0.0
    mid = n // 2
    if n % 2:
        return round(s[mid], 4)
    return round((s[mid - 1] + s[mid]) / 2, 4)


def _mean(vals: list) -> float:
    return round(sum(vals) / len(vals), 4) if vals else 0.0


def _res_key(res: str):
    w, h = res.split("x")
    return (int(w), int(h))


def score(preds: list) -> dict:
    """Per-resolution + overall + per-category metrics. Pure, deterministic."""
    labels = _labels()
    ious = {p.id: iou(p.truth, p.pred) for p in preds}
    zero_iou = sum(1 for v in ious.values() if v == 0.0)

    def block(items: list) -> dict:
        vals = [ious[p.id] for p in items]
        n = len(vals)
        pass_rates = {}
        for t, lab in zip(THRESHOLDS, labels):
            hits = sum(1 for v in vals if v >= t)
            pass_rates[lab] = round(hits / n, 4) if n else 0.0
        base = pass_rates[labels[0]]
        deltas_baseline = {lab: round(pass_rates[lab] - base, 4)
                           for lab in labels[1:]}
        return {
            "n": n,
            "mean_iou": _mean(vals),
            "median_iou": _median(vals),
            "pass_rates": pass_rates,
            "deltas_vs_baseline": deltas_baseline,
        }

    by_res: dict = {}
    for res in sorted({p.resolution for p in preds}, key=_res_key):
        by_res[res] = block([p for p in preds if p.resolution == res])

    overall = block(preds)
    for res, entry in by_res.items():
        entry["deltas_vs_overall"] = {
            lab: round(entry["pass_rates"][lab] - overall["pass_rates"][lab], 4)
            for lab in labels
        }

    by_cat: dict = {}
    for cat in sorted({p.category for p in preds}):
        items = [p for p in preds if p.category == cat]
        vals = [ious[p.id] for p in items]
        hits = sum(1 for v in vals if v >= THRESHOLDS[0])
        by_cat[cat] = {
            "n": len(vals),
            "mean_iou": _mean(vals),
            "pass_rate_050": round(hits / len(vals), 4) if vals else 0.0,
        }

    pass_at = {lab: sum(1 for v in ious.values() if v >= t)
               for t, lab in zip(THRESHOLDS, labels)}
    by_res_counts = {res: sum(1 for p in preds if p.resolution == res)
                     for res in sorted(by_res, key=_res_key)}
    by_cat_counts = {cat: sum(1 for p in preds if p.category == cat)
                     for cat in sorted(by_cat)}

    details = [{"id": p.id, "resolution": p.resolution, "category": p.category,
                "iou": round(ious[p.id], 4), "pass_at_050": ious[p.id] >= THRESHOLDS[0]}
               for p in sorted(preds, key=lambda p: p.id)]

    census = {
        "predictions": len(preds),
        "zero_iou": zero_iou,
        "pass_at": pass_at,
        "by_resolution": by_res_counts,
        "by_category": by_cat_counts,
    }
    return {"census": census, "overall": overall,
            "per_resolution": by_res, "per_category": by_cat,
            "details": details}


def _esc_md(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def render_md(title: str, name: str, scored: dict, verdict: str,
              min_mi: float, min_pr: float) -> str:
    """Deterministic zero-CDN Markdown report."""
    labels = _labels()
    c = scored["census"]
    ov = scored["overall"]
    L: list = []
    A = L.append
    A("# %s" % _esc_md(title))
    A("")
    A("**Benchmark:** `%s`  ·  **predictions:** %d  ·  **resolutions:** %d"
      % (_esc_md(name), c["predictions"], len(c["by_resolution"])))
    A("")
    A("IoU thresholds: %s · baseline @ %s · verdict PASS iff mean_iou >= %.4f AND "
      "pass@%s >= %.4f (inclusive)."
      % (", ".join(labels), labels[0], min_mi, labels[0], min_pr))
    A("")
    A("## Overall")
    A("")
    A("| metric | value |")
    A("|---|---|")
    A("| predictions | %d |" % ov["n"])
    A("| mean_iou | %.4f |" % ov["mean_iou"])
    A("| median_iou | %.4f |" % ov["median_iou"])
    for lab in labels:
        A("| pass@%s | %.4f |" % (lab, ov["pass_rates"][lab]))
    for lab, d in ov["deltas_vs_baseline"].items():
        A("| Δ@%s vs @%s | %+.4f |" % (lab, labels[0], d))
    A("| zero_iou predictions | %d |" % c["zero_iou"])
    A("")
    A("## Per-Resolution Calibration")
    A("")
    A("| resolution | n | mean_iou | median_iou | pass@%s | pass@%s | pass@%s | "
      "Δ@%s vs @%s | Δ@%s vs @%s | Δ pass@%s vs overall |"
      % tuple([labels[0], labels[1], labels[2], labels[1], labels[0],
               labels[2], labels[0], labels[0]]))
    A("|---|---|---|---|---|---|---|---|---|---|")
    for res in sorted(scored["per_resolution"], key=_res_key):
        e = scored["per_resolution"][res]
        pr = e["pass_rates"]
        db = e["deltas_vs_baseline"]
        do = e["deltas_vs_overall"]
        A("| %s | %d | %.4f | %.4f | %.4f | %.4f | %.4f | %+.4f | %+.4f | %+.4f |"
          % (_esc_md(res), e["n"], e["mean_iou"], e["median_iou"],
             pr[labels[0]], pr[labels[1]], pr[labels[2]],
             db[labels[1]], db[labels[2]], do[labels[0]]))
    A("")
    A("## Per-Category")
    A("")
    A("| category | n | mean_iou | pass@%s |" % labels[0])
    A("|---|---|---|---|")
    for cat in sorted(scored["per_category"]):
        e = scored["per_category"][cat]
        A("| %s | %d | %.4f | %.4f |"
          % (_esc_md(cat), e["n"], e["mean_iou"], e["pass_rate_050"]))
    A("")
    A("## Per-Prediction Detail")
    A("")
    A("| id | resolution | category | iou | pass@%s |" % labels[0])
    A("|---|---|---|---|---|")
    for d in scored["details"]:
        A("| %s | %s | %s | %.4f | %s |"
          % (_esc_md(d["id"]), _esc_md(d["resolution"]), _esc_md(d["category"]),
             d["iou"], "yes" if d["pass_at_050"] else "no"))
    A("")
    A("## Verdict")
    A("")
    A("**%s** — mean_iou %.4f (min %.4f), pass@%s %.4f (min %.4f)."
      % (verdict, ov["mean_iou"], min_mi, labels[0],
         ov["pass_rates"][labels[0]], min_pr))
    A("")
    A("---")
    A("")
    A("`%s` · %s · deterministic (no timestamps)" % (SCHEMA, PREFIX))
    A("")
    return "\n".join(L)


def run(text: str, title: str | None = None,
        min_mean_iou: float = DEFAULT_MIN_MEAN_IOU,
        min_pass_rate: float = DEFAULT_MIN_PASS_RATE) -> tuple:
    """Parse + score; returns (envelope, markdown). Raises DbicError."""
    title = (title or DEFAULT_TITLE).strip() or DEFAULT_TITLE
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DbicError("bad_json", "invalid JSON: %s" % exc) from exc
    bench = validate_record(obj)
    _num_field(bench, "min_mean_iou", min_mean_iou)
    _num_field(bench, "min_pass_rate", min_pass_rate)
    min_mi = float(bench.get("min_mean_iou", min_mean_iou))
    min_pr = float(bench.get("min_pass_rate", min_pass_rate))
    preds = parse_preds(bench)
    scored = score(preds)
    ov = scored["overall"]
    verdict = "PASS" if (ov["mean_iou"] >= min_mi
                         and ov["pass_rates"][_labels()[0]] >= min_pr) else "FAIL"
    md = render_md(title, bench["name"], scored, verdict, min_mi, min_pr)
    env = {
        "schema": SCHEMA,
        "name": bench["name"],
        "thresholds": _labels(),
        "min_mean_iou": min_mi,
        "min_pass_rate": min_pr,
        "verdict": verdict,
        "census": scored["census"],
        "overall": ov,
        "per_resolution": scored["per_resolution"],
        "per_category": scored["per_category"],
        "details": scored["details"],
        "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
    }
    return env, md


def parse_args(argv=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="DOM-bbox IoU calibration table CLI "
                    "(JSON -> per-resolution IoU calibration + pass-rate deltas in Markdown)."
    )
    ap.add_argument("json_path", help="path to the prediction record JSON")
    ap.add_argument("--out", help="write the Markdown report to this path")
    ap.add_argument("--json", action="store_true", help="print the JSON envelope")
    ap.add_argument("--title", help="report title (default: %s)" % DEFAULT_TITLE)
    ap.add_argument("--min-mean-iou", type=float, default=DEFAULT_MIN_MEAN_IOU,
                    help="verdict threshold (default %.2f)" % DEFAULT_MIN_MEAN_IOU)
    ap.add_argument("--min-pass-rate", type=float, default=DEFAULT_MIN_PASS_RATE,
                    help="verdict threshold on pass@0.50 (default %.2f)" % DEFAULT_MIN_PASS_RATE)
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="exit 4 instead of 3 when the verdict is FAIL")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        with open(args.json_path, encoding="utf-8") as fh:
            text = fh.read()
        env, md = run(text, title=args.title,
                      min_mean_iou=args.min_mean_iou, min_pass_rate=args.min_pass_rate)
    except FileNotFoundError as exc:
        print("%s not found: %s" % (PREFIX, exc.filename), file=sys.stderr)
        return 2
    except DbicError as exc:
        print("%s %s: %s" % (PREFIX, exc.code, exc.message), file=sys.stderr)
        return 2
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        print(json.dumps(env, indent=2))
    else:
        lab0 = _labels()[0]
        print("%s wrote %s (sha256 %s) verdict %s mean_iou %.4f pass@%s %.4f"
              % (PREFIX, args.out, env["md_sha256"][:12], env["verdict"],
                 env["overall"]["mean_iou"], lab0,
                 env["overall"]["pass_rates"][lab0]))
    if env["verdict"] == "FAIL":
        return 4 if args.fail_on_verdict else 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
