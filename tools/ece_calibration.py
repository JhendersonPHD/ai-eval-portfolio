#!/usr/bin/env python3
"""ece_calibration.py — expected calibration error (ECE) + reliability bins
from confidence/label JSONL, with a JSON envelope AND one accessible SVG.

Schema ``l3-portfolio/ece-calibration/v1``. Stdlib only, offline, clockless,
deterministic, no RNG, no subprocess. This is the JSONL-native member of the
calibration family in this repo, and it exists because the neighbours split
the job in half:

  * ``scripts/ece_calibration.py``       JSONL -> ECE/MCE/Brier + bin JSON.
                                         Numbers only, no picture, and it
                                         hard-codes ``confidence``/``correct``
                                         with no key aliases.
  * ``tools/ece_calculator.py``          JSONL -> ECE/MCE/ACE/ECET numbers
                                         (text / markdown / JSON). No picture.
  * ``tools/reliability_diagram_svg.py`` a diagram, but its input is a
                                         ``{"confidences": [...], "labels":
                                         [...]}`` ARRAY object, it writes three
                                         files into a run directory, and its
                                         per-bin markers are uniform, so a bin
                                         holding 4 of 400 predictions looks
                                         exactly as important as the bin
                                         holding 190.
  * ``tools/ece_calibration_curve_html.py``  CSV -> a whole HTML page.
  * ``tools/reliability_overlay_svg.py``    audits/overlays ALREADY-aggregated
                                         v1 envelopes, never raw records.

Nothing takes raw per-prediction JSONL and returns, in one call, both the bin
table and a reliability diagram that also shows each bin's POPULATION and its
SHARE of the ECE. ECE is a weighted average of per-bin gaps: a reader who sees
only the gaps cannot tell whether the headline number is driven by one huge
bin or by a sparse outlier, and that is the difference between "recalibrate
the model" and "collect more data".

Input (``--input`` PATH or ``-`` for stdin), either form accepted:

  JSONL, one record per prediction
      {"confidence": 0.9, "correct": true}
  or one JSON document
      [{"confidence": 0.9, "label": 1}, ...]
      {"predictions": [ ... ]}

``confidence`` aliases: prob / probability / p.  ``label`` aliases: correct /
ok / passed / outcome, and may be ``true``/``false`` or ``1``/``0``. Confidence
must be a real (non-bool) finite number in [0, 1].

Metric law (Guo et al. 2017, "On Calibration of Modern Neural Networks",
https://proceedings.mlr.press/v70/guo17a.html — equal-width bins over [0, 1]):

  bin index      ``min(floor(p * M), M - 1)``; the last bin absorbs p == 1.0
  per bin        n, positives, mean_confidence, accuracy = positives / n,
                 gap = accuracy - mean_confidence (SIGNED: positive means the
                 model was underconfident, negative means overconfident),
                 abs_gap, contribution = (n / N) * abs_gap,
                 direction in {underconfident, overconfident, calibrated,
                 empty} (``|gap| <= 1e-12`` counts as calibrated, so float
                 dust never invents a direction)
  ECE            sum of contributions over non-empty bins
  MCE            max abs_gap over non-empty bins
  Brier          mean (p - y)^2, binning-independent reference
  empty bins     kept in the envelope with n == 0 and null statistics; they
                 are excluded from ECE / MCE / worst-bin (accuracy undefined)
  worst_bin      max by (abs_gap, -index): ties resolve to the LOWEST index
  top_contributor max by (contribution, -index), plus its share of ECE

Accessibility law of the emitted SVG (the repo's own auditors own each rule):
  A1 root = ``<svg xmlns viewBox role="img" aria-label="SHORT"
     aria-describedby="{id}-d" preserveAspectRatio="xMidYMid meet">`` with NO
     width/height attributes, so the host sizes it (responsive). The accessible
     NAME is ``aria-label``; the long description is the ``<desc>`` wired by
     ``aria-describedby``, the only way AT reaches ``<desc>`` under
     ``role="img"`` (tools/check_svg_desc_a11y.py D1/D2).
  A2 ``<title id="{id}-t">`` and ``<desc id="{id}-d">`` are the FIRST TWO
     children, both non-empty, and the desc is the complete text alternative:
     every populated bin with its range, n, confidence, accuracy, signed gap
     and direction, plus the headline numbers and what each shape means. The
     desc never equals the title (D3). ``<title>`` is kept because
     scripts/check_svg_contrast.py A2 requires a non-empty title; that makes
     tools/check_svg_a11y.py report its rc-neutral ``A1 svg_double_name``
     advisory — a deliberate trade, since the title is the standalone ``.svg``
     fallback and the browser tooltip.
  A3 ids match ``[A-Za-z][A-Za-z0-9_-]*`` and the ``aria-describedby`` target
     exists by construction.
  A4 every user string is escaped exactly once via ``xml.sax.saxutils``
     (``&``, ``<``, ``>`` in text; ``"`` too in attributes).
  A5 never colour alone — ONE hue is used for every mark, so hue carries
     nothing: direction is carried by SHAPE (up triangle = underconfident,
     down triangle = overconfident, circle = gap of zero), the gap magnitude
     by the vertical connector from the 45-degree perfect-calibration line to
     the marker, and bin population by marker AREA
     (``r = R_MIN + (R_MAX - R_MIN) * sqrt(n / n_max)``, so area is
     proportional to n). This is docs/chart-palette-a11y.md §5.1 with the
     risky-hue question removed rather than answered.

Exit codes: 0 emitted · 1 read/write IO error · 2 input law violated (no SVG
is written) · 3 ``--max-ece`` / ``--max-mce`` gate exceeded (outputs ARE still
written — the artifact is what the reviewer needs to see).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

SCHEMA = "l3-portfolio/ece-calibration/v1"
VERSION = "1.0.0"

CONF_KEYS = ("confidence", "prob", "probability", "p")
LABEL_KEYS = ("label", "correct", "ok", "passed", "outcome")

MAX_NAME = 24            # the series name is truncated to this many characters
DEFAULT_BINS = 10
DEFAULT_MIN_BIN_COUNT = 5
DEFAULT_W, DEFAULT_H = 440.0, 300.0
PAD_L, PAD_R, PAD_T, PAD_B = 44.0, 156.0, 18.0, 42.0
MIN_W, MIN_H = 260.0, 200.0
R_MIN, R_MAX = 3.0, 7.0
GAP_TOL = 1e-12
ROUND_DP = 10
TICKS = (0.0, 0.5, 1.0)
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")

# docs/chart-palette-a11y.md committed dark set, measured in W483:
# LINE vs BACKDROP 7.37:1 (>= 3.0 non-text), MARK vs BACKDROP 15.86:1 (>= 4.5).
LINE = "#58a6ff"
MARK = "#e9edf4"
BACKDROP = "#0f1319"


def _num(v: Any) -> Optional[float]:
    """True float iff v is a real (non-bool) number; None otherwise."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def _px(v: float) -> str:
    out = f"{v:.3g}"
    return "0" if out == "-0" else out


def _r(v: Optional[float]) -> Optional[float]:
    """Round for emission so the JSON carries no float dust."""
    if v is None:
        return None
    out = round(v, ROUND_DP)
    return 0.0 if out == 0 else out


def _esc_text(s: str) -> str:
    return escape(s)


def _esc_attr(s: str) -> str:
    return escape(s, {'"': "&quot;"})


def _short(s: str) -> str:
    return s if len(s) <= MAX_NAME else s[:MAX_NAME - 1] + "\u2026"


class _Bad(Exception):
    def __init__(self, row: int, kind: str, detail: str) -> None:
        super().__init__(detail)
        self.violation = {"row": row, "kind": kind, "detail": detail}


def _pick(obj: Dict[str, Any], keys: Tuple[str, ...], row: int,
          what: str) -> Any:
    for key in keys:
        if key in obj and obj[key] is not None:
            return obj[key]
    raise _Bad(row, f"missing_{what}",
               f"need one of {list(keys)}, got keys {sorted(obj)}")


def _parse_record(obj: Any, row: int) -> Tuple[float, int]:
    if not isinstance(obj, dict):
        raise _Bad(row, "not_object",
                   f"expected a JSON object, got {type(obj).__name__}")
    conf_raw = _pick(obj, CONF_KEYS, row, "confidence")
    conf = _num(conf_raw)
    if conf is None or not math.isfinite(conf) or not 0.0 <= conf <= 1.0:
        raise _Bad(row, "bad_confidence",
                   f"confidence must be a finite number in [0, 1], "
                   f"got {conf_raw!r}")
    lab_raw = _pick(obj, LABEL_KEYS, row, "label")
    if isinstance(lab_raw, bool):
        label = int(lab_raw)
    elif isinstance(lab_raw, int) and lab_raw in (0, 1):
        label = lab_raw
    else:
        raise _Bad(row, "bad_label",
                   f"label must be true/false or 0/1, got {lab_raw!r}")
    return conf, label


def _rows_from_doc(doc: Any) -> Optional[List[Any]]:
    if isinstance(doc, list):
        return doc
    if isinstance(doc, dict) and isinstance(doc.get("predictions"), list):
        return doc["predictions"]
    return None


def parse_payload(payload: Any) -> List[Tuple[float, int]]:
    """Validate the wire shape into [(confidence, label), ...]."""
    rows = _rows_from_doc(payload)
    if rows is None:
        raise _Bad(-1, "bad_payload",
                   "expected a JSONL stream, a JSON array of records, or "
                   f"{{'predictions': [...]}}, got {type(payload).__name__}")
    records = [_parse_record(obj, i) for i, obj in enumerate(rows, start=1)]
    if not records:
        raise _Bad(-1, "no_records", "zero predictions")
    return records


def load_text(text: str, source: str) -> List[Tuple[float, int]]:
    """Parse a whole input file: one JSON document if it is one, else JSONL."""
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        doc = None
    else:
        rows = _rows_from_doc(doc)
        if rows is not None:
            return parse_payload(doc)
    records: List[Tuple[float, int]] = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise _Bad(lineno, "bad_json",
                       f"{source} line {lineno}: {exc.msg}") from exc
        records.append(_parse_record(obj, lineno))
    if not records:
        raise _Bad(-1, "no_records", f"{source}: zero predictions")
    return records


def bin_index(p: float, bins: int) -> int:
    """Equal-width bin law: floor(p * M), last bin absorbs p == 1.0."""
    return min(int(math.floor(p * bins)), bins - 1)


def _direction(gap: Optional[float]) -> str:
    if gap is None:
        return "empty"
    if gap > GAP_TOL:
        return "underconfident"
    if gap < -GAP_TOL:
        return "overconfident"
    return "calibrated"


def analyse(records: List[Tuple[float, int]], bins: int = DEFAULT_BINS,
            min_bin_count: int = DEFAULT_MIN_BIN_COUNT) -> Dict[str, Any]:
    """Bin records + headline metrics. Pure; never touches the filesystem."""
    if isinstance(bins, bool) or not isinstance(bins, int) or bins < 1:
        raise _Bad(-1, "bad_bins", f"bins must be an int >= 1, got {bins!r}")
    if (isinstance(min_bin_count, bool) or not isinstance(min_bin_count, int)
            or min_bin_count < 1):
        raise _Bad(-1, "bad_min_bin_count",
                   f"min_bin_count must be an int >= 1, got {min_bin_count!r}")
    if not records:
        raise _Bad(-1, "no_records", "zero predictions")

    counts = [0] * bins
    positives = [0] * bins
    conf_sums = [0.0] * bins
    brier_sum = 0.0
    for conf, label in records:
        idx = bin_index(conf, bins)
        counts[idx] += 1
        positives[idx] += label
        conf_sums[idx] += conf
        brier_sum += (conf - label) ** 2

    total = len(records)
    recs: List[Dict[str, Any]] = []
    ece = 0.0
    for i in range(bins):
        lower = i / bins
        upper = (i + 1) / bins
        if counts[i] == 0:
            recs.append({
                "index": i, "lower": _r(lower), "upper": _r(upper), "n": 0,
                "positives": 0, "mean_confidence": None, "accuracy": None,
                "gap": None, "abs_gap": None, "contribution": 0.0,
                "share": None, "direction": "empty", "sparse": True,
            })
            continue
        mean_conf = conf_sums[i] / counts[i]
        accuracy = positives[i] / counts[i]
        gap = accuracy - mean_conf
        contribution = (counts[i] / total) * abs(gap)
        ece += contribution
        recs.append({
            "index": i, "lower": _r(lower), "upper": _r(upper),
            "n": counts[i], "positives": positives[i],
            "mean_confidence": _r(mean_conf), "accuracy": _r(accuracy),
            "gap": _r(gap), "abs_gap": _r(abs(gap)),
            "contribution": _r(contribution), "share": None,
            "direction": _direction(gap),
            "sparse": counts[i] < min_bin_count,
        })

    populated = [r for r in recs if r["n"]]
    for rec in populated:
        rec["share"] = _r(rec["contribution"] / ece) if ece > 0 else 0.0
    mce = max(r["abs_gap"] for r in populated)
    worst = max(populated, key=lambda r: (r["abs_gap"], -r["index"]))
    top = max(populated, key=lambda r: (r["contribution"], -r["index"]))
    mean_conf_all = sum(c for c, _ in records) / total
    accuracy_all = sum(y for _, y in records) / total
    return {
        "n": total,
        "bins": bins,
        "nonempty_bins": len(populated),
        "sparse_bins": sum(1 for r in recs if r["sparse"]),
        "min_bin_count": min_bin_count,
        "ece": _r(ece),
        "mce": _r(mce),
        "brier": _r(brier_sum / total),
        "mean_confidence": _r(mean_conf_all),
        "accuracy": _r(accuracy_all),
        "signed_overconfidence": _r(mean_conf_all - accuracy_all),
        "worst_bin": {"index": worst["index"], "n": worst["n"],
                      "abs_gap": worst["abs_gap"],
                      "direction": worst["direction"]},
        "top_contributor": {"index": top["index"], "n": top["n"],
                            "contribution": top["contribution"],
                            "share": top["share"],
                            "direction": top["direction"]},
        "bin_records": recs,
    }


def _tri(cx: float, cy: float, r: float, up: bool) -> str:
    dy = r if up else -r
    return (f"M{_px(cx)} {_px(cy - dy)}L{_px(cx - 0.9 * r)} {_px(cy + 0.75 * dy)}"
            f"L{_px(cx + 0.9 * r)} {_px(cy + 0.75 * dy)}Z")


def render(summary: Dict[str, Any], title: Optional[str] = None,
           ident: str = "ece", name: str = "model",
           width: float = DEFAULT_W, height: float = DEFAULT_H,
           opaque: bool = True) -> Tuple[str, List[Dict[str, Any]]]:
    """Return (svg_text, violations). Pure: never touches the filesystem."""
    try:
        if not ID_RE.match(ident):
            raise _Bad(-1, "bad_id",
                       f"--id {ident!r} must match [A-Za-z][A-Za-z0-9_-]*")
        if not (_num(width) and width >= MIN_W and _num(height)
                and height >= MIN_H):
            raise _Bad(-1, "bad_size",
                       f"box {width}x{height} needs width>={MIN_W:g}, "
                       f"height>={MIN_H:g}")
    except _Bad as bad:
        return "", [bad.violation]

    recs = summary["bin_records"]
    populated = [r for r in recs if r["n"]]
    n_max = max(r["n"] for r in populated)
    side = min(width - PAD_L - PAD_R, height - PAD_T - PAD_B)
    x0 = PAD_L
    x1 = x0 + side
    y0 = PAD_T
    y1 = y0 + side
    lx = x1 + 14.0

    def x_of(p: float) -> float:
        return x0 + p * side

    def y_of(a: float) -> float:
        return y1 - a * side

    def radius(n: int) -> float:
        return R_MIN + (R_MAX - R_MIN) * math.sqrt(n / n_max)

    label = title or (
        f"Reliability diagram for {_short(name)}: ECE {summary['ece']:.4f} "
        f"over {summary['n']} predictions")
    desc = (
        f"Reliability diagram of {summary['n']} predictions from "
        f"{_short(name)} in {summary['bins']} equal-width confidence bins, "
        f"{summary['nonempty_bins']} populated and {summary['sparse_bins']} "
        f"sparse (fewer than {summary['min_bin_count']} predictions). "
        f"ECE {summary['ece']:.4f}, MCE {summary['mce']:.4f}, Brier "
        f"{summary['brier']:.4f}; mean stated confidence "
        f"{summary['mean_confidence'] * 100:.1f}% against empirical accuracy "
        f"{summary['accuracy'] * 100:.1f}%, so the model is "
        f"{'over' if summary['signed_overconfidence'] > 0 else 'under'}"
        f"confident by {abs(summary['signed_overconfidence']) * 100:.1f} "
        f"percentage points. One hue is used, so colour carries nothing: an "
        f"up triangle marks an underconfident bin (accuracy above stated "
        f"confidence), a down triangle an overconfident bin (accuracy below "
        f"it), a circle a bin whose gap is zero, and marker area is "
        f"proportional to the bin's share of the predictions. Each marker's "
        f"vertical connector runs from the dashed 45-degree "
        f"perfect-calibration line to the bin. Bins: "
        + "; ".join(
            f"bin {r['index']} [{r['lower'] * 100:.0f}-"
            f"{r['upper'] * 100:.0f}%] n={r['n']} confidence "
            f"{r['mean_confidence'] * 100:.1f}% accuracy "
            f"{r['accuracy'] * 100:.1f}% gap {r['gap'] * 100:+.1f}pp "
            f"{r['direction']}" for r in populated)
        + ". The x axis is mean stated confidence and the y axis empirical "
          "accuracy, both running 0 to 1.")

    out: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_px(width)} '
        f'{_px(height)}" role="img" aria-label="{_esc_attr(label)}" '
        f'aria-describedby="{_esc_attr(ident)}-d" '
        f'preserveAspectRatio="xMidYMid meet">',
        f'<title id="{_esc_attr(ident)}-t">'
        f'{_esc_text("Reliability diagram: empirical accuracy vs stated confidence")}'
        f'</title>',
        f'<desc id="{_esc_attr(ident)}-d">{_esc_text(desc)}</desc>',
    ]
    if opaque:
        out.append(f'<rect width="{_px(width)}" height="{_px(height)}" '
                   f'fill="{BACKDROP}"/>')
    out.append(f'<line x1="{_px(x_of(0.0))}" y1="{_px(y_of(0.0))}" '
               f'x2="{_px(x_of(1.0))}" y2="{_px(y_of(1.0))}" '
               f'stroke="{MARK}" stroke-width="1" stroke-dasharray="4 3"/>')

    for rec in populated:
        cx = x_of(rec["mean_confidence"])
        cy = y_of(rec["accuracy"])
        if rec["direction"] != "calibrated":
            out.append(f'<line x1="{_px(cx)}" y1="{_px(y_of(rec["mean_confidence"]))}" '
                       f'x2="{_px(cx)}" y2="{_px(cy)}" stroke="{LINE}" '
                       f'stroke-width="1.5"/>')
    for rec in populated:
        cx = x_of(rec["mean_confidence"])
        cy = y_of(rec["accuracy"])
        r = radius(rec["n"])
        if rec["direction"] == "underconfident":
            out.append(f'<path d="{_tri(cx, cy, r, True)}" fill="{LINE}"/>')
        elif rec["direction"] == "overconfident":
            out.append(f'<path d="{_tri(cx, cy, r, False)}" fill="{LINE}"/>')
        else:
            out.append(f'<circle cx="{_px(cx)}" cy="{_px(cy)}" r="{_px(r)}" '
                       f'fill="{LINE}"/>')

    out.append(f'<g font-family="system-ui,sans-serif" font-size="10" '
               f'fill="{MARK}">')
    for tick in TICKS:
        out.append(f'<text x="{_px(x_of(tick))}" y="{_px(y1 + 13)}" '
                   f'text-anchor="middle">{tick:g}</text>')
        out.append(f'<text x="{_px(x0 - 6)}" y="{_px(y_of(tick) + 3)}" '
                   f'text-anchor="end">{tick:g}</text>')
    out.append(f'<text x="{_px((x0 + x1) / 2)}" y="{_px(y1 + 29)}" '
               f'text-anchor="middle">mean confidence</text>')
    out.append(f'<text x="{_px(x0)}" y="{_px(y0 - 5)}">accuracy</text>')

    legend_y = y0 + 6.0
    for kind, word in (("up", "underconfident"),
                       ("down", "overconfident"),
                       ("dot", "calibrated")):
        if kind == "dot":
            out.append(f'<circle cx="{_px(lx + 4)}" cy="{_px(legend_y - 3)}" '
                       f'r="4" fill="{LINE}"/>')
        else:
            out.append(f'<path d="{_tri(lx + 4, legend_y - 3, 4.0, kind == "up")}" '
                       f'fill="{LINE}"/>')
        out.append(f'<text x="{_px(lx + 13)}" y="{_px(legend_y)}">{word}</text>')
        legend_y += 14.0

    worst = summary["worst_bin"]
    top = summary["top_contributor"]
    lines = [
        f"ECE {summary['ece']:.4f}",
        f"MCE {summary['mce']:.4f}",
        f"Brier {summary['brier']:.4f}",
        f"n={summary['n']} in {summary['bins']} bins",
        f"{summary['nonempty_bins']} populated",
        f"worst: bin {worst['index']}",
        f"gap {worst['abs_gap'] * 100:.1f}pp {worst['direction']}",
        f"top ECE share: bin {top['index']}",
        f"{top['share'] * 100:.0f}% of ECE, n={top['n']}",
    ]
    for text in lines:
        out.append(f'<text x="{_px(lx)}" y="{_px(legend_y)}">{_esc_text(text)}</text>')
        legend_y += 13.0
    out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n", []


def build(payload: Any, bins: int = DEFAULT_BINS,
          min_bin_count: int = DEFAULT_MIN_BIN_COUNT,
          title: Optional[str] = None, ident: str = "ece", name: str = "model",
          width: float = DEFAULT_W, height: float = DEFAULT_H,
          opaque: bool = True) -> Tuple[str, Dict[str, Any],
                                         List[Dict[str, Any]]]:
    """(svg, summary, violations) in one call; svg == "" when violated."""
    try:
        summary = analyse(parse_payload(payload), bins, min_bin_count)
    except _Bad as bad:
        return "", {}, [bad.violation]
    svg, violations = render(summary, title=title, ident=ident, name=name,
                             width=width, height=height, opaque=opaque)
    if violations:
        return "", {}, violations
    return svg, summary, []


def envelope(svg: str, summary: Dict[str, Any], name: str) -> Dict[str, Any]:
    """Strict-JSON envelope (allow_nan=False: RFC 8259, no NaN/Infinity)."""
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "name": _short(name),
        "sha256": hashlib.sha256(svg.encode("utf-8")).hexdigest(),
        "bytes": len(svg.encode("utf-8")),
        **summary,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="ece_calibration.py",
        description="ECE + reliability bins from confidence/label JSONL, with "
                    "a JSON envelope and one accessible SVG")
    ap.add_argument("--input", required=True,
                    help="JSONL records, a JSON array, or {'predictions': [...]} "
                         "('-'=stdin)")
    ap.add_argument("--out", help="write the SVG here (default stdout)")
    ap.add_argument("--json-out", help="also write the envelope here")
    ap.add_argument("--bins", type=int, default=DEFAULT_BINS,
                    help="equal-width bins over [0, 1] (default 10)")
    ap.add_argument("--min-bin-count", type=int, default=DEFAULT_MIN_BIN_COUNT,
                    help="a bin with fewer predictions is flagged sparse "
                         "(default 5)")
    ap.add_argument("--name", default="model", help="series name for the "
                                                    "accessible name and desc")
    ap.add_argument("--title", help="override the accessible name")
    ap.add_argument("--id", default="ece", help="id namespace")
    ap.add_argument("--width", type=float, default=DEFAULT_W)
    ap.add_argument("--height", type=float, default=DEFAULT_H)
    ap.add_argument("--transparent", action="store_true",
                    help="do not paint the backdrop rect")
    ap.add_argument("--max-ece", type=float, default=None,
                    help="exit 3 when ECE exceeds this")
    ap.add_argument("--max-mce", type=float, default=None,
                    help="exit 3 when MCE exceeds this")
    ap.add_argument("--json", action="store_true",
                    help="one-line envelope on stdout instead of the SVG")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)

    if args.input == "-":
        text = sys.stdin.read()
        source = "<stdin>"
    else:
        try:
            text = Path(args.input).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"ece: read_error {args.input}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 1
        source = args.input

    try:
        records = load_text(text, source)
        summary = analyse(records, args.bins, args.min_bin_count)
    except _Bad as bad:
        print(f"ece: [{bad.violation['row']}] {bad.violation['kind']}: "
              f"{bad.violation['detail']}", file=sys.stderr)
        return 2

    svg, violations = render(summary, title=args.title, ident=args.id,
                             name=args.name, width=args.width,
                             height=args.height, opaque=not args.transparent)
    if violations:
        for v in violations:
            print(f"ece: [{v['row']}] {v['kind']}: {v['detail']}",
                  file=sys.stderr)
        return 2

    env = envelope(svg, summary, args.name)
    for path, body in ((args.out, svg), (args.json_out,
                                         json.dumps(env, sort_keys=True,
                                                    allow_nan=False) + "\n")):
        if not path:
            continue
        try:
            Path(path).write_text(body, encoding="utf-8")
        except OSError as exc:
            print(f"ece: write_error {path}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 1

    if args.json:
        sys.stdout.write(json.dumps(env, sort_keys=True, allow_nan=False) + "\n")
    elif not args.out:
        sys.stdout.write(svg)

    gates = [("ece", summary["ece"], args.max_ece),
             ("mce", summary["mce"], args.max_mce)]
    failed = [f"{name} {value:.4f} > {limit:g}"
              for name, value, limit in gates
              if limit is not None and value > limit]
    if failed:
        for line in failed:
            print(f"ece: gate_exceeded {line}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
