#!/usr/bin/env python3
"""Wave 184 — LLM judge calibration reliability-curve SVG generator CLI.

Pure-Python stdlib, offline, deterministic. Converts a JSONL roster of
synthetic judge scores against human labels into a dark-theme accessible
SVG calibration diagram (reliability curve) plus an ECE/MCE/Brier summary
envelope.

Input: JSONL, one record per line:
  {"name": str, "judge_score": float in [0, 1],
   "human_label": bool or str}

Label law (deterministic):
  - bool: True -> positive (y=1), False -> negative (y=0).
  - str, case-insensitive:
      POSITIVE = {"pass", "good", "correct", "yes", "true"}  -> y=1
      NEGATIVE = {"fail", "bad", "wrong", "no", "false"}     -> y=0
      anything else -> unknown_label violation, record excluded.

Binning law (equal-width, stated in the diagram because ECE moves with the
bin count and scheme -- latenteval.ai judge-calibration law):
  - bin index = min(floor(p * M), M - 1): equal-width bins over [0, 1],
    the last bin absorbs p == 1.0; default M = 10 (--bins).
  - per non-empty bin: accuracy = positives / n,
    mean_score = mean(judge_score) over the bin,
    gap = accuracy - mean_score (positive = underconfident judge,
    negative = overconfident judge).
  - ECE  = sum over non-empty bins of (n_b / N) * |gap_b|.
  - MCE  = max over non-empty bins of |gap_b|.
  - Brier = mean((p - y)^2) over scored items (binning-independent).
  - worst bin = largest |gap_b|; tie-break = lowest bin index.
  - empty bins are carried in the envelope with n == 0 and excluded from
    ECE / MCE / worst-bin (no defined accuracy).

Violations (deterministic (kind, name) sort):
  bad_json (name = str(line index)), bad_record (name/judge_score/
  human_label missing or wrong type), score_out_of_range (non-finite or
  outside [0, 1]), unknown_label, empty_input.

SVG laws:
  - zero-external: no href/src/http references; inline attrs only.
  - role="img" + aria-labelledby; <title> and <desc> are the first two
    children (text alternative); direct legend words, never colour alone.
  - 45-degree perfect-calibration line dashed; per-bin markers at
    (mean_score, accuracy); calibration-gap connectors marker<->diagonal.
  - integer crisp geometry (round()); deterministic: no timestamps, no
    hashes, input order preserved.

Envelope: schema l3-portfolio/judge-calibration/v1 with title, bin spec,
summary (ece/mce/brier/worst_bin/n_scored), per-bin rows, violations.
CLI rc: 0 clean, 2 violations, 1 main failure (missing file, bad --bins,
write failure).

Usage:
  python3 judge_calibration_svg.py judge_rows.jsonl --out cal.svg
  python3 judge_calibration_svg.py judge_rows.jsonl --json
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "judge-calibration"
SCHEMA = "l3-portfolio/judge-calibration/v1"
DEFAULT_BINS = 10

POSITIVE_LABELS = frozenset({"pass", "good", "correct", "yes", "true"})
NEGATIVE_LABELS = frozenset({"fail", "bad", "wrong", "no", "false"})

BG = "#0f1319"
PANEL = "#141922"
GRID = "#242c38"
TEXT = "#e9edf4"
MUTED = "#98a6bc"
ACCENT = "#5b9dff"
GOOD = "#34d399"
WARN = "#f0a35c"


def _label_to_y(label: object) -> int | None:
    """bool -> 1/0; known str -> 1/0; else None (unknown_label)."""
    if isinstance(label, bool):
        return 1 if label else 0
    if isinstance(label, str):
        low = label.strip().lower()
        if low in POSITIVE_LABELS:
            return 1
        if low in NEGATIVE_LABELS:
            return 0
    return None


def parse_records(lines: list[str]) -> tuple[list[dict], list[dict], list[str]]:
    """JSONL -> (scored rows, violations, errors).

    scored row: {"name": str, "judge_score": float, "human_label": str,
                 "y": int, "bin": int}
    violations: {"kind": str, "name": str}
    """
    scored: list[dict] = []
    viol: list[dict] = []
    for idx, raw in enumerate(lines):
        text = raw.strip()
        if not text:
            continue
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            viol.append({"kind": "bad_json", "name": str(idx)})
            continue
        if not isinstance(obj, dict):
            viol.append({"kind": "bad_record", "name": str(idx)})
            continue
        name = obj.get("name")
        if not isinstance(name, str) or not name.strip():
            viol.append({"kind": "bad_record", "name": str(idx)})
            continue
        name = name.strip()
        score = obj.get("judge_score")
        label = obj.get("human_label")
        bad = False
        if (not isinstance(score, (int, float)) or isinstance(score, bool)
                or not math.isfinite(float(score))
                or not 0.0 <= float(score) <= 1.0):
            viol.append({"kind": "score_out_of_range", "name": name})
            bad = True
        y = _label_to_y(label)
        if y is None and "human_label" in obj:
            viol.append({"kind": "unknown_label", "name": name})
            bad = True
        if "human_label" not in obj:
            viol.append({"kind": "bad_record", "name": name})
            bad = True
        if bad:
            continue
        scored.append({"name": name, "judge_score": float(score),
                       "human_label": label, "y": y,
                       "bin": -1})  # assigned in build_report once --bins known
    viol.sort(key=lambda v: (v["kind"], v["name"]))
    if not scored and not viol:
        viol.append({"kind": "empty_input", "name": ""})
    return scored, viol, []


def bin_index(p: float, bins: int) -> int:
    """Equal-width bin law; last bin absorbs p == 1.0."""
    if p >= 1.0:
        return bins - 1
    return min(int(math.floor(p * bins)), bins - 1)


def summarize(scored: list[dict], bins: int) -> dict:
    """Per-bin rows + ECE/MCE/Brier/worst-bin summary. Deterministic."""
    rows: list[dict] = []
    for b in range(bins):
        lo, hi = b / bins, (b + 1) / bins
        members = [r for r in scored if bin_index(r["judge_score"], bins) == b]
        n = len(members)
        row = {"bin": b, "lo": lo, "hi": hi, "n": n, "positives": 0,
               "accuracy": None, "mean_score": None, "gap": None}
        if n:
            pos = sum(r["y"] for r in members)
            mean_s = sum(r["judge_score"] for r in members) / n
            acc = pos / n
            row.update({"positives": pos, "accuracy": acc,
                        "mean_score": mean_s, "gap": acc - mean_s})
        rows.append(row)
    nonempty = [r for r in rows if r["n"]]
    n_scored = len(scored)
    ece = mce = 0.0
    worst = None
    if nonempty and n_scored:
        ece = sum((r["n"] / n_scored) * abs(r["gap"]) for r in nonempty)
        mce = max(abs(r["gap"]) for r in nonempty)
        worst = min((r for r in nonempty
                     if abs(r["gap"]) == mce), key=lambda r: r["bin"])["bin"]
    brier = (sum((r["judge_score"] - r["y"]) ** 2 for r in scored) / n_scored
             if n_scored else None)
    return {"rows": rows, "summary": {
        "n_scored": n_scored,
        "bins_specified": bins,
        "ece": ece, "mce": mce, "brier": brier, "worst_bin": worst}}


def build_report(lines: list[str], title: str, bins: int = DEFAULT_BINS
                 ) -> tuple[str, list[dict], dict, int]:
    """(svg_text, violations, envelope, rc). rc 0 clean, 2 violations."""
    scored_raw, viol, _ = parse_records(lines)
    for r in scored_raw:
        r["bin"] = bin_index(r["judge_score"], bins)
    data = summarize(scored_raw, bins)
    env = {"schema": SCHEMA, "title": title, "bins": bins,
           "summary": data["summary"], "bins_detail": data["rows"],
           "violations": viol,
           "records": [{"name": r["name"], "judge_score": r["judge_score"],
                        "human_label": r["human_label"], "y": r["y"],
                        "bin": r["bin"]} for r in scored_raw]}
    svg = render_svg(env, data)
    rc = 2 if viol else 0
    return svg, viol, env, rc


# ------------------------------------------------------------------ SVG

W, H = 880, 620
ML, MR, MT, MB = 70, 30, 60, 70  # margins
PW, PH = W - ML - MR, H - MT - MB


def _f(v: float) -> str:
    return f"{v:.4f}"


def _x(p: float) -> int:
    return round(ML + p * PW)


def _y(a: float) -> int:
    return round(MT + (1.0 - a) * PH)


def _esc(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def render_svg(env: dict, data: dict) -> str:
    rows: list[dict] = data["rows"]
    s: dict = data["summary"]
    title = _esc(env["title"])
    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" '
        f'aria-labelledby="jc-title jc-desc">',
        f'<title id="jc-title">{title}</title>',
        '<desc id="jc-desc">Calibration reliability diagram: judge score '
        f'(x axis) versus human-label positive rate (y axis) across '
        f'{s["bins_specified"]} equal-width bins. Expected calibration '
        f'error {_f(s["ece"])}, maximum calibration error {_f(s["mce"])}, '
        f'Brier score {_f(s["brier"]) if s["brier"] is not None else "n/a"}. '
        'Dashed diagonal is perfect calibration; markers above it mean an '
        'underconfident judge, below it an overconfident judge.</desc>',
        f'<rect width="{W}" height="{H}" fill="{BG}"/>',
    ]
    # plot panel + grid
    out.append(f'<rect x="{ML}" y="{MT}" width="{PW}" height="{PH}" '
               f'fill="{PANEL}" stroke="{GRID}"/>')
    for t in range(0, 11):
        gx = _x(t / 10)
        gy = _y(t / 10)
        out.append(f'<line x1="{gx}" y1="{MT}" x2="{gx}" y2="{MT + PH}" '
                   f'stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<line x1="{ML}" y1="{gy}" x2="{ML + PW}" y2="{gy}" '
                   f'stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{gx}" y="{MT + PH + 20}" fill="{MUTED}" '
                   f'font-size="12" text-anchor="middle">{t / 10:.1f}</text>')
        out.append(f'<text x="{ML - 8}" y="{gy + 4}" fill="{MUTED}" '
                   f'font-size="12" text-anchor="end">{t / 10:.1f}</text>')
    # axis titles
    out.append(f'<text x="{ML + PW // 2}" y="{H - 24}" fill="{MUTED}" '
               f'font-size="13" text-anchor="middle">judge score '
               '(mean per bin)</text>')
    out.append(f'<text x="18" y="{MT + PH // 2}" fill="{MUTED}" '
               f'font-size="13" text-anchor="middle" '
               f'transform="rotate(-90 18 {MT + PH // 2})">'
               'human-label positive rate</text>')
    # 45-degree perfect-calibration line
    out.append(f'<line x1="{_x(0)}" y1="{_y(0)}" x2="{_x(1)}" y2="{_y(1)}" '
               f'stroke="{MUTED}" stroke-width="2" stroke-dasharray="6 5"/>')
    # reliability polyline (non-empty bins only) + markers + gap connectors
    pts = [(r["mean_score"], r["accuracy"]) for r in rows if r["n"]]
    if len(pts) > 1:
        poly = " ".join(f"{_x(p)},{_y(a)}" for p, a in pts)
        out.append(f'<polyline points="{poly}" fill="none" '
                   f'stroke="{ACCENT}" stroke-width="2"/>')
    for r in rows:
        if not r["n"]:
            continue
        mx, my = _x(r["mean_score"]), _y(r["accuracy"])
        dx, dy = _x(r["mean_score"]), _y(r["mean_score"])
        color = GOOD if abs(r["gap"]) <= 0.05 else WARN
        out.append(f'<line x1="{mx}" y1="{my}" x2="{dx}" y2="{dy}" '
                   f'stroke="{color}" stroke-width="1" stroke-dasharray="3 3"/>')
        tip = (f'bin {r["bin"]}: n={r["n"]}, accuracy={_f(r["accuracy"])}, '
               f'mean score={_f(r["mean_score"])}, gap={_f(r["gap"])}')
        out.append(f'<circle cx="{mx}" cy="{my}" r="5" fill="{color}" '
                   f'stroke="{TEXT}" stroke-width="1">'
                   f'<title>{_esc(tip)}</title></circle>')
    # summary block (direct words, never colour alone)
    yb = MT + 18
    lines_txt = [
        f'ECE = {_f(s["ece"])}   MCE = {_f(s["mce"])}'
        + (f'   Brier = {_f(s["brier"])}' if s["brier"] is not None
           else '   Brier = n/a'),
        f'n scored = {s["n_scored"]}   bins = {s["bins_specified"]} '
        '(equal-width)'
        + (f'   worst bin = {s["worst_bin"]}'
           if s["worst_bin"] is not None else ''),
        'markers: green = |gap| <= 0.05, amber = larger; dashed diagonal = '
        'perfect calibration',
    ]
    for t in lines_txt:
        out.append(f'<text x="{ML + 8}" y="{yb}" fill="{TEXT}" '
                   f'font-size="13">{_esc(t)}</text>')
        yb += 18
    out.append('</svg>')
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", nargs="?", type=Path, default=None,
                    help="JSONL of {name, judge_score, human_label}")
    ap.add_argument("--out", type=Path,
                    default=RUN_DIR / "judge_calibration.svg")
    ap.add_argument("--summary-out", type=Path, default=None,
                    help="envelope JSON path (default: next to --out)")
    ap.add_argument("--title", default="LLM judge calibration")
    ap.add_argument("--bins", type=int, default=DEFAULT_BINS)
    ap.add_argument("--json", action="store_true",
                    help="print envelope JSON to stdout")
    args = ap.parse_args(argv)
    if args.bins < 1:
        print("error: --bins must be >= 1", file=sys.stderr)
        return 1
    if args.input is None:
        print("error: input JSONL required", file=sys.stderr)
        return 1
    try:
        lines = args.input.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    svg, viol, env, rc = build_report(lines, args.title, args.bins)
    summary_out = args.summary_out or args.out.with_suffix(".json")
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(svg, encoding="utf-8")
        summary_out.write_text(json.dumps(env, indent=2) + "\n",
                               encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(env, indent=2))
    if rc == 2:
        kinds = sorted({v["kind"] for v in viol})
        print(f"violations: {len(viol)} ({', '.join(kinds)})",
              file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())