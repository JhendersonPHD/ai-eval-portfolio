#!/usr/bin/env python3
"""iou_error_histogram.py — grounding bounding-box IoU error histogram SVG CLI.

Wave 194 (wt4_cua_grounding_v2): synthetic pred-vs-gt bounding-box pairs
(JSON document, schema ``l3-portfolio/iou-error-histogram/v1``) -> IoU
error distribution -> an EMBEDDABLE dark-theme HTML SNIPPET with an
inline-SVG histogram (zero external CDN), COCO-0.5 threshold law, summary
statistics, and a visually-hidden a11y mirror table. Pure stdlib
(json/argparse/html/os/random/sys); no clock -> byte-deterministic.

Two input modes:
- EXPLICIT: ``samples`` = [{"gt": [x,y,w,h], "pred": [x,y,w,h]}, ...]
  (xywh boxes, pixels or any unit); IoU computed per pair. ``seed`` /
  ``n_samples`` ignored.
- SYNTHETIC: ``seed`` (int >= 0) + ``n_samples`` (int >= 1), no
  ``samples``; ground-truth boxes laid on a deterministic grid and
  predictions perturbed by ``random.Random(seed)`` jitter (shift +-25px,
  scale 0.75-1.25x) -> a reproducible grounding-error distribution.

Complements tools/benchmark_bars_svg.py (metric-vs-metric bars) — this
tool targets the grounding-error use case: where does the IoU mass sit
relative to the COCO detection threshold, and every CSS rule is scoped
under ``.ieh``.

Search grounding (search_hub --mode web, 2026-12-21): COCO detection
evaluation uses IoU >= 0.5 as the canonical positive-match threshold
(rafaelpadilla/review_object_detection_metrics; kharshit.github.io
evaluation-metrics-for-object-detection-and-segmentation) -> the 0.5
threshold line is a first-class render law, not decoration.

LAWS (each pinned in test_iou_error_histogram_pins.py):
- INPUT: positional JSON file ``{"title": str?, "samples": [...]? ,
  "seed": int?, "n_samples": int?, "bins": int?}``; box = ``[x,y,w,h]``
  four finite numbers, ``w >= 0`` and ``h >= 0`` (x,y may be any finite
  value); ``bins`` int in 1..50, default 10.
- MODE: ``samples`` present and non-empty -> EXPLICIT (seed/n_samples
  ignored); else ``seed`` or ``n_samples`` present -> SYNTHETIC (both
  REQUIRED, else ``synthetic_incomplete``); else -> ``empty_samples``.
- IOU: intersection/union of xywh boxes; disjoint or touching -> 0.0;
  zero-area box -> 0.0 (both-zero union -> 0.0, never div-by-zero);
  clamped to [0, 1].
- BIN LAW: bin k covers ``[k/bins, (k+1)/bins)``; edge snap
  ``int(v*bins + 1e-9)`` (float dust like 0.3*10 = 2.999... lands in the
  correct bin); ``v == 1.0`` -> LAST bin (inclusive upper edge).
- STATS: n; mean = sum/n ``'%.4f'``; median = middle value, even n ->
  mean of the two middles; ``pct >= 0.50`` and ``pct >= 0.75`` boundary
  INCLUSIVE, ``'%.1f'``.
- SYNTHETIC: gt box i = grid formula (deterministic in i); pred = gt
  shifted by ``rng.uniform(-25,25)`` x/y and scaled ``rng.uniform(0.75,
  1.25)`` w/h, rng = ``random.Random(seed)``; same seed -> byte-identical
  output (no dict/clock dependence anywhere).
- GEOMETRY: W=720 H=400 ML=56 MR=16 MT=48 MB=64; bar width =
  plot_w/bins - 6 with 3px inset; bar height = round(count/max *
  plot_h) (max-count bar reaches full plot height); zero-count bin ->
  3px dashed-outline stub (attack-surface zero-cell precedent) + muted
  ``0`` label; count label printed above EVERY bar incl. zero (same
  precedent).
- RAMP: bar fill = mix(#161b22, #3fb950, count/max) round-per-channel
  ``#rrggbb`` (judge_agreement mix() precedent); zero bar -> stub.
- THRESHOLD: dashed vertical line at IoU 0.5, color #e3b341, label
  ``COCO 0.5``.
- AXES: y gridlines at 0/50/100% of max count (deduped int labels);
  x labels at bin edges, step 1 when bins <= 20 else ceil(bins/10),
  ``'%.1f'`` when bins <= 20 else ``'%.2f'``; axis captions "count" and
  "IoU (intersection / union)".
- ACCESSIBILITY: svg ``role="img"`` + numeric-only aria-label +
  ``<title>`` + ``<desc>``; visually-hidden mirror ``<table class="ieh-sr">``
  with ``<caption>``, ``scope="col"`` x2, ``scope="row"`` per bin + tfoot
  (total/mean/median/>=0.50/>=0.75); visible stats line
  ``n=.. mean IoU .. median .. >=0.50 .. >=0.75``.
- SNIPPET: output starts ``<div class="ieh">`` and ends ``</div>``; no
  DOCTYPE/html/body/script/link/@import; zero CDN (xmlns only);
  ``html.escape`` every node + attribute.
- PRINT: ``@media print`` paper inversion + ``print-color-adjust: exact``.
- CLI: ``--out PATH`` atomic (tmp + os.replace) + stdout receipt
  ``wrote PATH (N bytes)``; no ``--out`` -> snippet on stdout;
  ``--json`` -> payload-only ``{schema,title,mode,n,mean_iou,median_iou,
  pct_ge_0_50,pct_ge_0_75,bins,total,bytes}``; ``--title`` / ``--bins``
  override the document; rc 0 success / 2 validation+IO.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/iou-error-histogram/v1"
DEFAULT_TITLE = "Grounding IoU error histogram"

W, H = 720, 400
ML, MR, MT, MB = 56, 16, 48, 64
PLOT_W = W - ML - MR
PLOT_H = H - MT - MB

BASE_RGB = (0x16, 0x1B, 0x22)  # #161b22 — zero bar
PEAK_RGB = (0x3F, 0xB9, 0x50)  # #3fb950 — max-count bar
PANEL = "#0d1117"
GRID = "#21262d"
AXIS = "#30363d"
STUB_STROKE = "#30363d"
THR_COLOR = "#e3b341"
TEXT = "#e6edf3"
LABEL = "#c9d1d9"
MUTED = "#8b949e"

EDGE_SNAP = 1e-9


def fail(kind: str, detail: str) -> None:
    print(f"ieh: {kind}: {detail}", file=sys.stderr)
    raise SystemExit(2)


def mix(t: float) -> str:
    """Linear #161b22 -> #3fb950 blend at intensity t in [0,1], exact hex."""
    r, g, b = (round(a + (z - a) * t) for a, z in zip(BASE_RGB, PEAK_RGB))
    return f"#{r:02x}{g:02x}{b:02x}"


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v) -> bool:
    return _is_num(v) and v == v and v not in (float("inf"), float("-inf"))


def _overlap(a, b) -> float:
    ax2, ay2 = a[0] + a[2], a[1] + a[3]
    bx2, by2 = b[0] + b[2], b[1] + b[3]
    ix = min(ax2, bx2) - max(a[0], b[0])
    iy = min(ay2, by2) - max(a[1], b[1])
    if ix <= 0 or iy <= 0:
        return 0.0
    return float(ix * iy)


def compute_iou(gt, pred) -> float:
    """IoU of two xywh boxes; zero-area or disjoint -> 0.0; clamped [0,1]."""
    inter = _overlap(gt, pred)
    union = gt[2] * gt[3] + pred[2] * pred[3] - inter
    if union <= 0:
        return 0.0
    return min(1.0, max(0.0, inter / union))


def _check_box(v, where: str) -> list:
    if not isinstance(v, (list, tuple)) or len(v) != 4 or not all(_finite(x) for x in v):
        fail("bad_box", f"{where} must be 4 finite numbers, got {v!r}")
    if v[2] < 0 or v[3] < 0:
        fail("bad_box_dims", f"{where} w/h must be >= 0, got {v[2]!r}/{v[3]!r}")
    return [float(x) for x in v]


def synth_samples(seed: int, n: int) -> list:
    """Deterministic grid gt boxes + seeded jitter preds (law: SYNTHETIC)."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        gx = ((i * 37) % 13) * 80.0
        gy = ((i * 53) % 11) * 70.0
        gw = 90.0 + (i * 29) % 60
        gh = 70.0 + (i * 17) % 50
        dx = rng.uniform(-25.0, 25.0)
        dy = rng.uniform(-25.0, 25.0)
        sw = rng.uniform(0.75, 1.25)
        sh = rng.uniform(0.75, 1.25)
        out.append({"gt": [gx, gy, gw, gh],
                    "pred": [gx + dx, gy + dy, gw * sw, gh * sh]})
    return out


def validate(payload, bins_override=None):
    """Return (title, bins, ious, mode). Fail-closed with named kinds."""
    if not isinstance(payload, dict):
        fail("not_object", f"top-level JSON must be an object, got {type(payload).__name__}")
    title = payload.get("title", DEFAULT_TITLE)
    if not isinstance(title, str) or not title.strip():
        fail("bad_title", f"title must be a non-empty string, got {title!r}")
    bins = payload.get("bins", 10)
    if bins_override is not None:
        bins = bins_override
    if not _is_num(bins) or int(bins) != bins or not (1 <= bins <= 50):
        fail("bad_bins", f"bins must be int in 1..50, got {bins!r}")
    bins = int(bins)

    if "samples" in payload:
        samples = payload["samples"]
        if not isinstance(samples, list):
            fail("bad_samples", f"samples must be a list, got {type(samples).__name__}")
        if not samples:
            fail("empty_samples", "samples is empty and no seed/n_samples given")
        ious = []
        for i, s in enumerate(samples):
            if not isinstance(s, dict) or "gt" not in s or "pred" not in s:
                fail("bad_box", f"samples[{i}] must be an object with gt and pred")
            gt = _check_box(s["gt"], f"samples[{i}].gt")
            pred = _check_box(s["pred"], f"samples[{i}].pred")
            ious.append(compute_iou(gt, pred))
        return title, bins, ious, "explicit"

    has_seed = "seed" in payload
    has_n = "n_samples" in payload
    if not (has_seed or has_n):
        fail("empty_samples", "no samples and no seed/n_samples")
    if not (has_seed and has_n):
        fail("synthetic_incomplete",
             f"synthetic mode needs BOTH seed and n_samples (have "
             f"{'seed' if has_seed else 'n_samples'})")
    seed = payload["seed"]
    if not _is_num(seed) or int(seed) != seed or seed < 0:
        fail("bad_seed", f"seed must be int >= 0, got {seed!r}")
    n = payload["n_samples"]
    if not _is_num(n) or int(n) != n or n < 1:
        fail("bad_n_samples", f"n_samples must be int >= 1, got {n!r}")
    ious = [compute_iou(g, p) for g, p in
            ((s["gt"], s["pred"]) for s in synth_samples(int(seed), int(n)))]
    return title, bins, ious, "synthetic"


def histogram(ious, bins: int) -> list:
    """Counts per bin; edge snap int(v*bins + 1e-9); v==1.0 -> last bin."""
    counts = [0] * bins
    for v in ious:
        k = int(v * bins + EDGE_SNAP)
        if k >= bins:
            k = bins - 1
        counts[k] += 1
    return counts


def summarize(ious) -> dict:
    n = len(ious)
    s = sorted(ious)
    mid = n // 2
    median = s[mid] if n % 2 else (s[mid - 1] + s[mid]) / 2.0
    return {
        "n": n,
        "mean": sum(ious) / n,
        "median": median,
        "ge50": 100.0 * sum(1 for v in ious if v >= 0.5) / n,
        "ge75": 100.0 * sum(1 for v in ious if v >= 0.75) / n,
    }


def _fmt_edge(v: float, bins: int) -> str:
    return f"{v:.2f}" if bins > 20 else f"{v:.1f}"


def render(title: str, bins: int, counts: list, st: dict) -> str:
    n = st["n"]
    max_c = max(counts)
    esc = html.escape
    bar_slot = PLOT_W / bins
    bar_w = bar_slot - 6
    baseline = MT + PLOT_H

    parts = []
    parts.append('<div class="ieh">')
    parts.append("<style>.ieh{background:%s;color:%s;font:14px system-ui,sans-serif;"
                 "padding:12px;border:1px solid %s;border-radius:8px}"
                 ".ieh svg{width:100%%;height:auto;display:block}"
                 ".ieh-stats{color:%s;margin:2px 0 8px;font-size:13px}"
                 ".ieh-sr{position:absolute;width:1px;height:1px;overflow:hidden;"
                 "clip:rect(0 0 0 0);white-space:nowrap;border:0}"
                 "@media print{.ieh{background:#fff;color:#111;"
                 "print-color-adjust:exact;-webkit-print-color-adjust:exact}}</style>"
                 % (PANEL, TEXT, AXIS, LABEL))
    parts.append(
        '<p class="ieh-stats">n=%d &middot; mean IoU %.4f &middot; median %.4f '
        "&middot; &gt;=0.50: %.1f%% &middot; &gt;=0.75: %.1f%%</p>"
        % (n, st["mean"], st["median"], st["ge50"], st["ge75"]))

    aria = ("%d; mean %.4f; median %.4f; ge050 %.1f; ge075 %.1f"
            % (n, st["mean"], st["median"], st["ge50"], st["ge75"]))
    parts.append(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" role="img" '
        'aria-label="%s">' % (W, H, esc(aria)))
    parts.append("<title>%s</title>" % esc(title))
    parts.append(
        "<desc>Histogram of %d pred-vs-gt bounding-box IoU values in %d bins "
        "over [0,1]. Mean IoU %.4f. %.1f%% at or above the COCO 0.5 threshold."
        "</desc>" % (n, bins, st["mean"], st["ge50"]))
    parts.append('<rect x="0" y="0" width="%d" height="%d" fill="%s"/>' % (W, H, PANEL))
    parts.append('<text x="%d" y="26" fill="%s" font-size="15" font-weight="bold">%s</text>'
                 % (ML, TEXT, esc(f"{title} — IoU error histogram (n={n})")))

    # y gridlines + labels at 0/50/100% of max count (deduped ints)
    ticks = sorted({round(max_c * f) for f in (0.0, 0.5, 1.0)})
    for t in ticks:
        y = baseline - (t / max_c * PLOT_H if max_c else 0)
        parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s"/>'
                     % (ML, y, ML + PLOT_W, y, GRID))
        parts.append('<text x="%d" y="%.1f" fill="%s" font-size="11" text-anchor="end">%d</text>'
                     % (ML - 6, y + 4, MUTED, t))
    parts.append('<text x="%d" y="%d" fill="%s" font-size="11">count</text>'
                 % (ML - 40, MT - 8, MUTED))

    # bars + per-bar count labels (EVERY bar incl. zero)
    for k, c in enumerate(counts):
        x = ML + k * bar_slot + 3
        if c == 0:
            parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="3" fill="%s" '
                         'stroke="%s" stroke-dasharray="3 2"/>'
                         % (x, baseline - 3, bar_w, PANEL, STUB_STROKE))
            parts.append('<text x="%.1f" y="%.1f" fill="%s" font-size="11" '
                         'text-anchor="middle">0</text>' % (x + bar_w / 2, baseline - 7, MUTED))
            continue
        h = round(c / max_c * PLOT_H)
        y = baseline - h
        parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%d" fill="%s"/>'
                     % (x, y, bar_w, h, mix(c / max_c)))
        parts.append('<text x="%.1f" y="%.1f" fill="%s" font-size="11" '
                     'text-anchor="middle">%d</text>' % (x + bar_w / 2, y - 4, TEXT, c))

    # baseline + x-axis edge labels + caption
    parts.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" stroke="%s"/>'
                 % (ML, baseline, ML + PLOT_W, baseline, AXIS))
    step = 1 if bins <= 20 else -(-bins // 10)
    for k in range(bins + 1):
        if k % step:
            continue
        x = ML + k * bar_slot
        parts.append('<text x="%.1f" y="%.1f" fill="%s" font-size="11" '
                     'text-anchor="middle">%s</text>'
                     % (x, baseline + 18, MUTED, _fmt_edge(k / bins, bins)))
    parts.append('<text x="%d" y="%d" fill="%s" font-size="12" text-anchor="middle">'
                 "IoU (intersection / union)</text>"
                 % (ML + PLOT_W // 2, H - 14, LABEL))

    # COCO 0.5 threshold law
    x05 = ML + 0.5 * PLOT_W
    parts.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%.1f" stroke="%s" '
                 'stroke-dasharray="5 4"/>' % (x05, MT, x05, baseline, THR_COLOR))
    parts.append('<text x="%.1f" y="%d" fill="%s" font-size="11">COCO 0.5</text>'
                 % (x05 + 5, MT + 12, THR_COLOR))
    parts.append("</svg>")

    # visually-hidden a11y mirror table
    parts.append('<table class="ieh-sr"><caption>IoU histogram data for %s</caption>' % esc(title))
    parts.append('<thead><tr><th scope="col">IoU bin</th><th scope="col">Count</th></tr></thead>')
    parts.append("<tbody>")
    for k, c in enumerate(counts):
        lo = _fmt_edge(k / bins, bins)
        hi = _fmt_edge((k + 1) / bins, bins)
        br = "]" if k == bins - 1 else ")"
        parts.append('<tr><th scope="row">[%s, %s%s</th><td>%d</td></tr>' % (lo, hi, br, c))
    parts.append("</tbody>")
    parts.append("<tfoot>")
    parts.append('<tr><th scope="row">Total</th><td>%d</td></tr>' % n)
    parts.append('<tr><th scope="row">Mean IoU</th><td>%.4f</td></tr>' % st["mean"])
    parts.append('<tr><th scope="row">Median IoU</th><td>%.4f</td></tr>' % st["median"])
    parts.append('<tr><th scope="row">Share &gt;= 0.50</th><td>%.1f%%</td></tr>' % st["ge50"])
    parts.append('<tr><th scope="row">Share &gt;= 0.75</th><td>%.1f%%</td></tr>' % st["ge75"])
    parts.append("</tfoot></table></div>")
    return "\n".join(parts) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="pred-vs-gt box IoU error histogram -> dark-theme inline-SVG HTML snippet")
    ap.add_argument("input", help="JSON document (schema %s)" % SCHEMA)
    ap.add_argument("--out", help="write snippet here (atomic) + receipt on stdout")
    ap.add_argument("--json", action="store_true", help="payload-only JSON on stdout")
    ap.add_argument("--title", help="override document title")
    ap.add_argument("--bins", type=int, help="override histogram bin count (1..50)")
    args = ap.parse_args(argv)

    p = Path(args.input)
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError as e:
        fail("io", f"cannot read {p}: {e}")
    try:
        payload = json.loads(raw)
    except ValueError as e:
        fail("bad_json", f"{p.name}: {e}")

    title, bins, ious, mode = validate(payload, bins_override=args.bins)
    if args.title is not None:
        if not isinstance(args.title, str) or not args.title.strip():
            fail("bad_title", f"--title must be a non-empty string, got {args.title!r}")
        title = args.title

    counts = histogram(ious, bins)
    st = summarize(ious)
    frag = render(title, bins, counts, st)

    if args.json:
        payload_out = {
            "schema": SCHEMA,
            "title": title,
            "mode": mode,
            "n": st["n"],
            "mean_iou": round(st["mean"], 4),
            "median_iou": round(st["median"], 4),
            "pct_ge_0_50": round(st["ge50"], 1),
            "pct_ge_0_75": round(st["ge75"], 1),
            "bins": [{"lo": k / bins, "hi": (k + 1) / bins, "count": c}
                     for k, c in enumerate(counts)],
            "total": st["n"],
            "bytes": len(frag.encode("utf-8")),
        }
        print(json.dumps(payload_out, indent=2))
        return 0

    if args.out:
        out = Path(args.out)
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(frag, encoding="utf-8")
        os.replace(tmp, out)
        print(f"wrote {out} ({len(frag.encode('utf-8'))} bytes)")
        return 0

    sys.stdout.write(frag)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
