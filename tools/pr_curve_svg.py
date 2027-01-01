#!/usr/bin/env python3
"""pr_curve_svg.py — score CSVs -> accessible stepwise precision-recall SVG + AUC labels.

Pure-Python stdlib, offline, deterministic. Each positional input is a CSV of
(score, label) rows; the tool ranks by descending score, walks the PR plane, and
renders one step curve per file — x=recall, y=precision — with the step area
(average precision) annotated in a legend, plus a dashed prevalence baseline so
a curve is judged against random, never read from colour alone.

    python3 tools/pr_curve_svg.py runs/modelA.csv runs/modelB.csv --out runs/pr.svg
    python3 tools/pr_curve_svg.py scores.csv --json --check
    python3 tools/pr_curve_svg.py good.csv bad.csv --min-auc 0.8

Why not the existing neighbours: pr_auc_cli.py consumes JSONL and emits numbers
plus bootstrap CIs but NO drawing; rag_citation_pr_curve.py (W253) draws PR SVGs
but only for the rigid 4-column RAG citation CSV (model,claim_id,score,label)
inside a dark HTML envelope with a hash ledger. Neither takes an ordinary
score,label CSV and returns a light-theme, legend-labelled PR SVG — so this tool
claims exactly that axis.

CSV contract
------------
Optional header row may name columns; aliases: score = score|probability|
confidence|p|probs, label = label|truth|y|class. No header: column order is
score,label for every row. Label truthiness: 1/true/yes/pos/positive/pass/+
(case-insensitive, extendable via --positive); anything else is negative.
Scores must parse as finite floats. Exit codes: 0 ok, 1 --min-auc gate failure,
2 contract/usage error.

PR convention (sklearn precision_recall_curve)
----------------------------------------------
Descending score; each equal-score run is ONE operating point evaluated at the
run's LAST index, so the curve is a step function from (0, p_first) to
(1, prevalence). AUC is the right-endpoint step area Σ (r_k − r_{k−1})·p_k,
which equals the mean precision at each positive's rank when no ties straddle
a cutoff — both derivations are computed independently and cross-checked.

Accessibility follows W3C SVG-AAM (https://www.w3.org/TR/svg-aam-1.0/): root
role="img" with wired <title>/<desc> summarizing every series numerically; each
curve path carries its own <title>. Legend text prints "name AP=0.806".

Schema of --json output: l3-portfolio/pr-curve-svg/v1.
"""

import argparse
import csv
import io
import json
import math
import os
import sys
from xml.sax.saxutils import escape


def _esc(text):
    """XML-escape text nodes, quotes included."""
    return escape(str(text), {'"': "&quot;", "'": "&apos;"})

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/pr-curve-svg/v1"
SVG_NS = "http://www.w3.org/2000/svg"

SCORE_ALIASES = ("score", "probability", "confidence", "p", "probs")
LABEL_ALIASES = ("label", "truth", "y", "class")
TRUTHY = frozenset(("1", "true", "yes", "pos", "positive", "pass", "+"))
# Okabe-Ito colour-blind-safe cycle — the same set W511's cvd_palette_chk audits.
OKABE_ITO = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00",
             "#56B4E9", "#803E75", "#C8565C")

PROTECTED_PREFIXES = (
    "/home/jonathon/ZWork", "/home/jonathon/Probate", "koopa:/mnt/backup",
)


class InputError(Exception):
    """Contract violation: usage, unreadable, malformed, or protected path."""


def _protected(path):
    ap = os.path.abspath(os.path.expanduser(path))
    return any(ap.startswith(p) for p in PROTECTED_PREFIXES) or path in PROTECTED_PREFIXES


def _is_truthy(token, extra):
    t = token.strip().lower()
    return t in TRUTHY or t in extra


def load_csv(text, source, positive_tokens):
    """Return ordered [(score, label_int)] rows; InputError on contract break."""
    if not text.strip():
        raise InputError("%s: file is empty" % source)
    try:
        delim = csv.Sniffer().sniff(text[:4096], delimiters=",;\t").delimiter
    except csv.Error:
        delim = ","
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim)
            if any(c.strip() for c in r)]
    if not rows:
        raise InputError("%s: no data rows" % source)
    si = li = None
    header = [c.strip().lower() for c in rows[0]]
    if any(h in SCORE_ALIASES for h in header) or any(h in LABEL_ALIASES for h in header):
        si = next((i for i, h in enumerate(header) if h in SCORE_ALIASES), None)
        li = next((i for i, h in enumerate(header) if h in LABEL_ALIASES), None)
        if si is None or li is None:
            raise InputError("%s: header names one of score/label but not both: %r"
                             % (source, header))
        data = rows[1:]
        first_line = 2
        if not data:
            raise InputError("%s: header only, no data rows" % source)
    else:
        data = rows
        first_line = 1
    pairs = []
    for n, row in enumerate(data, first_line):
        if len(row) < 2:
            raise InputError("%s line %d: expected >=2 columns, got %d"
                             % (source, n, len(row)))
        s_raw = row[si if si is not None else 0]
        l_raw = row[li if li is not None else 1]
        try:
            score = float(s_raw)
        except ValueError:
            raise InputError("%s line %d: score %r is not a number"
                             % (source, n, s_raw.strip()))
        if not math.isfinite(score):
            raise InputError("%s line %d: score must be finite" % (source, n))
        pairs.append((score, 1 if _is_truthy(l_raw, positive_tokens) else 0))
    return pairs


def curve_points(pairs):
    """Stepwise PR walk; returns (points, ap, prevalence, n_pos, n).

    points: (recall, precision) at each equal-score run end, prefixed with
    (0.0, p_first) so the step starts on the y-axis; last point is exactly
    (1.0, prevalence). ap: right-endpoint step area of the walk.
    """
    n = len(pairs)
    n_pos = sum(1 for _, y in pairs if y)
    if n_pos == 0:
        raise InputError("no positive labels in %d rows; AUC is undefined" % n)
    ranked = sorted(pairs, key=lambda sl: -sl[0])
    prevalence = n_pos / n
    points = []
    ap = 0.0
    tp = 0
    prev_recall = 0.0
    i = 0
    while i < n:
        j = i
        while j + 1 < n and ranked[j + 1][0] == ranked[i][0]:
            j += 1  # last index of the equal-score run
        tp += sum(1 for k in range(i, j + 1) if ranked[k][1])
        recall = tp / n_pos
        precision = tp / (j + 1)
        ap += (recall - prev_recall) * precision
        prev_recall = recall
        points.append((recall, precision))
        i = j + 1
    points.insert(0, (0.0, points[0][1]))
    return points, ap, prevalence, n_pos, n


def mean_precision_at_rank(pairs):
    """Independent AP derivation: mean over positives of precision at that
    positive's cutoff, ties sharing one cutoff. No shared code with
    curve_points() on purpose — --check cross-validates the two."""
    n = len(pairs)
    ranked = sorted(pairs, key=lambda sl: -sl[0])
    # run ends: for each row, its cutoff is its equal-score run's last index
    run_end = [0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and ranked[j + 1][0] == ranked[i][0]:
            j += 1
        for k in range(i, j + 1):
            run_end[k] = j
        i = j + 1
    tp_prefix = []
    run = 0
    for k in range(n):
        if ranked[k][1]:
            run += 1
        tp_prefix.append(run)
    precisions = [tp_prefix[run_end[k]] / (run_end[k] + 1)
                  for k in range(n) if ranked[k][1]]
    return sum(precisions) / len(precisions)


def _ticks():
    return [i / 5.0 for i in range(6)]


def render_svg(title, series, width=720, height=544, margin=64, baseline="auto",
               note=""):
    """Deterministic accessible SVG; series = [{name,color,points,ap,...}]."""
    plot_w = width - 2 * margin
    plot_h = height - 2 * margin - 74  # reserve the legend strip

    def X(r):
        return margin + r * plot_w

    def Y(p):
        return margin + (1.0 - p) * plot_h

    bits = ["%s: AP %.3f, %d positives, %d rows" % (s["name"], s["ap"],
                                                    s["n_pos"], s["n"])
            for s in series]
    summary = "Step precision-recall curves, %d series. %s." % (
        len(series), "; ".join(bits))
    lines = ['<svg xmlns="%s" width="%d" height="%d" viewBox="0 0 %d %d" '
             'role="img" aria-labelledby="t" aria-describedby="d">'
             % (SVG_NS, width, height, width, height),
             '<title id="t">%s</title>' % _esc(title),
             '<desc id="d">%s%s</desc>'
             % (_esc(summary), " " + _esc(note) if note else ""),
             '<rect width="100%" height="100%" fill="#ffffff"/>',
             '<text x="%d" y="30" font-family="DejaVu Sans, sans-serif" font-size="17" '
             'font-weight="bold" fill="#1a1a1a">%s</text>' % (margin, _esc(title))]
    for v in _ticks():
        gx, gy = X(v), Y(v)
        lines.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#ececec"/>'
                     % (gx, margin, gx, margin + plot_h))
        lines.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#ececec"/>'
                     % (margin, gy, margin + plot_w, gy))
        lines.append('<text x="%.1f" y="%d" font-size="11" fill="#666666" text-anchor="middle" '
                     'font-family="DejaVu Sans, sans-serif">%g</text>'
                     % (gx, margin + plot_h + 16, v))
        lines.append('<text x="%d" y="%.1f" font-size="11" fill="#666666" text-anchor="end" '
                     'font-family="DejaVu Sans, sans-serif">%g</text>'
                     % (margin - 8, gy + 4, v))
    lines.append('<text x="%.1f" y="%d" font-size="13" fill="#333333" text-anchor="middle" '
                 'font-family="DejaVu Sans, sans-serif">recall</text>'
                 % (margin + plot_w / 2, margin + plot_h + 36))
    lines.append('<text x="18" y="%.1f" font-size="13" fill="#333333" text-anchor="middle" '
                 'font-family="DejaVu Sans, sans-serif" transform="rotate(-90 18 %.1f)">'
                 'precision</text>' % (margin + plot_h / 2, margin + plot_h / 2))

    if baseline == "auto":
        prev = sum(s["n_pos"] for s in series) / sum(s["n"] for s in series)
        by = Y(prev)
        lines.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#767676" '
                     'stroke-width="1.5" stroke-dasharray="6 4"/>'
                     % (margin, by, margin + plot_w, by))
        lines.append('<text x="%.1f" y="%.1f" font-size="11" fill="#767676" '
                     'font-family="DejaVu Sans, sans-serif">prevalence %.3f</text>'
                     % (margin + 6, by - 6, prev))
    elif baseline != "none":
        prev = float(baseline)
        by = Y(prev)
        lines.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#767676" '
                     'stroke-width="1.5" stroke-dasharray="6 4"/>'
                     % (margin, by, margin + plot_w, by))
        lines.append('<text x="%.1f" y="%.1f" font-size="11" fill="#767676" '
                     'font-family="DejaVu Sans, sans-serif">baseline %.3f</text>'
                     % (margin + 6, by - 6, prev))

    for s in series:
        pts = [pt for i, pt in enumerate(s["points"])
               if s["keep"] is None or i in s["keep"]]
        # vertical-then-horizontal: the step at x=run_end lands on THIS p_k,
        # matching the right-endpoint area definition printed in the legend.
        d = ["M %.2f %.2f" % (X(0.0), Y(pts[0][1]))]
        for idx in range(1, len(pts)):
            r_prev, _ = pts[idx - 1]
            r, p = pts[idx]
            d.append("L %.2f %.2f" % (X(r_prev), Y(p)))   # vertical at previous x
            d.append("L %.2f %.2f" % (X(r), Y(p)))       # horizontal to this x
        lines.append("<g>")
        lines.append('<title>%s: AP=%.3f</title>' % (_esc(s["name"]), s["ap"]))
        lines.append('<path d="%s" fill="none" stroke="%s" stroke-width="2.2"/>'
                     % (" ".join(d), s["color"]))
        lines.append("</g>")

    ly = margin + plot_h + 58
    lx = margin
    for s in series:
        label = "%s AP=%.3f" % (s["name"], s["ap"])
        lines.append('<rect x="%d" y="%d" width="14" height="14" fill="%s"/>'
                     % (lx, ly - 11, s["color"]))
        lines.append('<text x="%d" y="%d" font-size="12" fill="#1a1a1a" '
                     'font-family="DejaVu Sans, sans-serif">%s</text>'
                     % (lx + 20, ly, _esc(label)))
        lx += 26 + 7.2 * len(label)
    lines.append("</svg>")
    return "\n".join(lines) + "\n", summary


def build_series(paths, texts, names, positive_tokens, decimate):
    series = []
    for i, (path, text) in enumerate(zip(paths, texts)):
        pairs = load_csv(text, path, positive_tokens)
        points, ap, prevalence, n_pos, n = curve_points(pairs)
        keep = None
        if decimate > 1:
            keep = set(range(0, len(points), decimate))
            keep.add(len(points) - 1)
            keep = sorted(keep)
        stem = os.path.splitext(os.path.basename(path))[0] if path != "-" else "stdin"
        series.append({"name": names[i] if i < len(names) else stem,
                       "color": OKABE_ITO[i % len(OKABE_ITO)],
                       "points": points, "keep": keep,
                       "ap": ap, "prevalence": prevalence,
                       "n_pos": n_pos, "n": n,
                       "ap_alt": mean_precision_at_rank(pairs)})
    return series


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="pr_curve_svg.py",
        description="Score CSVs -> accessible stepwise PR curve SVG with AUC labels.")
    ap.add_argument("csv", nargs="+", help="score,label CSV path(s); '-' = stdin")
    ap.add_argument("--out", help="write SVG here (default: stdout)")
    ap.add_argument("--name", action="append", default=[],
                    help="series name override (positional order)")
    ap.add_argument("--title", default="Precision-recall curves")
    ap.add_argument("--positive", action="append", default=[], metavar="TOKEN",
                    help="extra truthy label token (repeatable)")
    ap.add_argument("--baseline", default="auto", metavar="auto|none|VALUE",
                    help="dashed prevalence baseline (default auto)")
    ap.add_argument("--note", default="", help="methodology note inside <desc>")
    ap.add_argument("--decimate", type=int, default=1, metavar="N",
                    help="draw every Nth curve vertex (+last) for huge files")
    ap.add_argument("--json", action="store_true", help="summary JSON to stdout")
    ap.add_argument("--check", action="store_true",
                    help="re-parse SVG + cross-validate both AP derivations; rc2 on drift")
    ap.add_argument("--min-auc", type=float, metavar="A",
                    help="gate: rc1 if any series AP < A")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)

    try:
        for p in list(args.csv) + ([args.out] if args.out else []):
            if p != "-" and _protected(p):
                raise InputError("refusing to touch protected path: %s" % p)
        if args.decimate < 1:
            raise InputError("--decimate must be >= 1")
        if args.baseline not in ("auto", "none"):
            try:
                b = float(args.baseline)
            except ValueError:
                raise InputError("--baseline must be auto, none, or a number")
            if not (0.0 < b < 1.0):
                raise InputError("--baseline VALUE must be within (0,1)")
        if args.csv.count("-") > 1:
            raise InputError("'-' (stdin) may appear only once")
        texts = []
        for src in args.csv:
            if src == "-":
                texts.append(sys.stdin.read())
            else:
                if not os.path.isfile(src):
                    raise InputError("no such file: %s" % src)
                with open(src, "r", encoding="utf-8", newline="") as fh:
                    texts.append(fh.read())
        positive_tokens = {t.strip().lower() for t in args.positive}
        series = build_series(args.csv, texts, args.name, positive_tokens,
                              args.decimate)
        svg, _ = render_svg(args.title, series, baseline=args.baseline,
                            note=args.note)
    except InputError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(svg)

    if args.check:
        import xml.etree.ElementTree as ET
        problems = []
        try:
            root = ET.fromstring(svg)
        except ET.ParseError as exc:
            sys.stderr.write("check: SVG not well-formed: %s\n" % exc)
            return 2
        if root.get("role") != "img":
            problems.append("root lost role=img")
        if root.find("{%s}title" % SVG_NS) is None:
            problems.append("missing wired <title>")
        if root.find("{%s}desc" % SVG_NS) is None:
            problems.append("missing wired <desc>")
        paths = list(root.iter("{%s}path" % SVG_NS))
        if len(paths) != len(series):
            problems.append("path count %d != series %d" % (len(paths), len(series)))
        groups = list(root.iter("{%s}g" % SVG_NS))
        if len(groups) != len(series):
            problems.append("group count %d != series %d" % (len(groups), len(series)))
        for g in groups:
            if g.find("{%s}title" % SVG_NS) is None:
                problems.append("a series <g> has no <title>")
        for s in series:
            if abs(s["ap"] - s["ap_alt"]) > 1e-9:
                problems.append("series %r: step-area AP %.9f != rank-mean AP %.9f"
                                % (s["name"], s["ap"], s["ap_alt"]))
            last_r, last_p = s["points"][-1]
            if abs(last_r - 1.0) > 1e-12 or abs(last_p - s["prevalence"]) > 1e-12:
                problems.append("series %r: curve does not end at (1, prevalence)"
                                % s["name"])
            prev_r = -1.0
            for r, p in s["points"]:
                if r < prev_r - 1e-12:
                    problems.append("series %r: recall decreased mid-curve" % s["name"])
                    break
                prev_r = r
                if not (0.0 <= p <= 1.0):
                    problems.append("series %r: precision %f out of [0,1]" % (s["name"], p))
                    break
        if problems:
            for prob in problems:
                sys.stderr.write("check: %s\n" % prob)
            return 2

    if args.json:
        body = {
            "schema": SCHEMA,
            "version": VERSION,
            "title": args.title,
            "series": [{"name": s["name"], "ap": round(s["ap"], 6),
                        "prevalence": round(s["prevalence"], 6),
                        "n_pos": s["n_pos"], "n": s["n"],
                        "points": len(s["points"])} for s in series],
        }
        print(json.dumps(body, indent=2, sort_keys=True))
    elif not args.out:
        sys.stdout.write(svg)

    if args.min_auc is not None:
        worst = min(s["ap"] for s in series)
        if worst < args.min_auc - 1e-12:
            sys.stderr.write("gate: worst AP %.3f below %.3f\n" % (worst, args.min_auc))
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
