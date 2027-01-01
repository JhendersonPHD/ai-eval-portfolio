#!/usr/bin/env python3
"""err_break_svg.py — eval JSONL -> accessible horizontal error-category bar chart SVG.

Pure-Python stdlib, offline, deterministic. Reads per-item eval results (JSONL or
a JSON array), tallies which error category each failing item hit, and renders a
horizontal bar chart SVG with a full text alternative, a machine-readable JSON
summary, pass/fail gates, and a self-audit that re-derives every published number
from the same rows. No network, no browser, no CDN.

    python3 tools/err_break_svg.py runs/eval.jsonl --out runs/err-break.svg
    cat runs/eval.jsonl | python3 tools/err_break_svg.py - --json
    python3 tools/err_break_svg.py runs/eval.jsonl --max-error-rate 0.20 --check

Why a horizontal bar chart and not the existing neighbours: error_taxonomy_-
treemap.py (W189) and failure_taxonomy_treemap_svg.py (W187) take PRE-COUNTED
category JSON and need area-ratio perception; error_cooccurrence_svg.py (W19x)
audits multi-tag co-occurrence as a heatmap; pareto_svg.py (W301) plots cost vs
accuracy. None counts raw per-item eval rows by a single error category and
emits a share-axis bar ranking — the shape a lane actually has after a run
(one row per item) — so this tool claims exactly that.

Input contract
--------------
Rows arrive as JSONL (one object per line) or a single JSON array / {"items"|
"rows"|"data"|"records": [...]} doc. Each row's error label is the first hit
among --error-field and the aliases error, error_category, failure_mode,
category, err. Values that denote success (none/null/empty string/"ok"/"pass"/
"success"/"no_error"/"no-error", case-insensitive, extendable via --success)
are counted as successes, not categories. Categories merge case-insensitively;
the display name is the first spelling seen. Exit codes: 0 ok, 1 gate failure,
2 contract/usage error.

Accessibility
-------------
The root <svg> carries role="img", a <title>/<desc> pair wired with
aria-labelledby/aria-describedby (per W3C SVG-AAM, https://www.w3.org/TR/
svg-aam-1.0/), and a visible summary caption restating the headline number in
text. Every bar carries its own <title> so hover/accessibility trees report
"name: n rows, p.p% of share". Bar fills cycle the Okabe-Ito colour-blind-safe
palette (the axis this repo's cvd_palette_chk.py, W511, audits). Category and
value are also printed as text beside each bar, so the chart never relies on
colour or position alone.

Schema of --json output: l3-portfolio/err-break-svg/v1.
"""

import argparse
import json
import os
import sys
from xml.sax.saxutils import escape as _esc

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/err-break-svg/v1"

ERROR_FIELD_ALIASES = ("error", "error_category", "failure_mode", "category", "err")
SUCCESS_TOKENS = {"", "none", "null", "ok", "pass", "success", "no_error", "no-error",
                  "no error", "correct"}
OTHER_COLOR = "#767676"
# Okabe-Ito colour-blind-safe set (Okabe 2008, colorblindable.org palette),
# the same set W511's cvd_palette_chk audits by default.
OKABE_ITO = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00",
             "#56B4E9", "#803E75", "#C8565C")
# Longest category label rendered in text; longer labels truncate with an
# ellipsis and the full name stays in the bar's <title>.
MAX_LABEL_CHARS = 34

# Protected paths (fleet rule): never write onto the historical record.
PROTECTED_PREFIXES = (
    "/home/jonathon/ZWork", "/home/jonathon/Probate", "koopa:/mnt/backup",
)


class InputError(Exception):
    """Contract violation: usage, unreadable, malformed, or protected path."""


# ----------------------------------------------------------------- utilities
def _protected(path):
    ap = os.path.abspath(os.path.expanduser(path))
    return any(ap.startswith(p) for p in PROTECTED_PREFIXES) or path in PROTECTED_PREFIXES


def _nice_step(raw):
    """Smallest 1/2/5*10^k step >= raw — honest axis ticks, never fractional noise."""
    if raw <= 0:
        return 1.0
    import math
    exp = math.floor(math.log10(raw))
    base = 10.0 ** exp
    for mult in (1.0, 2.0, 5.0, 10.0):
        if base * mult >= raw - 1e-12:
            return base * mult
    return base * 10.0


def _fmt_pct(p):
    """Deterministic fixed-point percentage text."""
    return "%.1f%%" % p


def _truncate(label):
    if len(label) <= MAX_LABEL_CHARS:
        return label
    return label[: MAX_LABEL_CHARS - 1].rstrip() + "\u2026"


# -------------------------------------------------------------------- reading
def load_rows(text, error_field, success_tokens, no_success_detection):
    """Parse JSONL or JSON-array text into (n_rows, counts, error_total, first_seen).

    Returns dict category->count with case-insensitive merging and first-seen
    display spelling. Raises InputError on malformed rows.
    """
    text = text.strip()
    if not text:
        raise InputError("input is empty")
    docs = []
    try:
        whole = json.loads(text)
    except ValueError:
        whole = None
    if whole is not None:
        if isinstance(whole, dict):
            for key in ("items", "rows", "data", "records"):
                if isinstance(whole.get(key), list):
                    whole = whole[key]
                    break
        if isinstance(whole, dict):
            # a bare object with no items key is one JSONL row of one object
            whole = [whole]
        if not isinstance(whole, list):
            raise InputError("input is a JSON %s, not an array, items doc, or "
                             "JSONL rows" % type(whole).__name__)
        docs = [(1, d) for d in whole]
    else:
        for lineno, line in enumerate(text.splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                docs.append((lineno, json.loads(line)))
            except ValueError as exc:
                raise InputError("line %d is not valid JSON: %s" % (lineno, exc))
        if not docs:
            raise InputError("no JSON rows found in input")

    counts = {}          # lower -> display name
    totals = {}          # lower -> count
    n_rows = 0
    error_total = 0
    for lineno, doc in docs:
        if not isinstance(doc, dict):
            raise InputError("line/row %d is %s, expected an object"
                             % (lineno, type(doc).__name__))
        field = None
        if error_field is not None:
            if error_field not in doc:
                raise InputError("row %d has no field %r" % (lineno, error_field))
            field = error_field
        else:
            for alias in ERROR_FIELD_ALIASES:
                if alias in doc:
                    field = alias
                    break
        if field is None:
            raise InputError("row %d has no error field (tried %s); pass --error-field"
                             % (lineno, ", ".join(ERROR_FIELD_ALIASES)))
        raw = doc[field]
        n_rows += 1
        if raw is None:
            val = ""
        elif isinstance(raw, str):
            val = raw
        else:
            raise InputError("row %d field %r is %s; expected string or null"
                             % (lineno, field, type(raw).__name__))
        low = val.strip().lower()
        is_success = (not no_success_detection) and (low in success_tokens)
        if is_success:
            continue
        key = low if low else "empty-string"
        # an empty non-detected string is still a labelled category
        if key not in counts:
            counts[key] = val.strip() or "(empty)"
            totals[key] = 0
        totals[key] += 1
        error_total += 1
    return n_rows, counts, totals, error_total


# -------------------------------------------------------------------- building
def build_entries(counts, totals, sort_mode, max_categories, min_share, share_total,
                  share_of):
    """Rank categories, fold the tail, return the final ordered entries list."""
    items = [(counts[k], totals[k]) for k in totals]
    if sort_mode == "count":
        items.sort(key=lambda kv: (-kv[1], kv[0]))
    else:  # name
        items.sort(key=lambda kv: (kv[0].lower(), -kv[1]))
    rest = []
    if min_share is not None and share_total > 0:
        keep = []
        for name, cnt in items:
            if 100.0 * cnt / share_total >= min_share - 1e-9:
                keep.append((name, cnt))
            else:
                rest.append((name, cnt))
        items = keep
    if max_categories is not None and len(items) > max_categories:
        # tail = everything beyond the first N in CURRENT order (count: smallest
        # counts; name: alphabetically last — documented, pinned by tests)
        head, tail = items[:max_categories], items[max_categories:]
        rest = tail + rest
        items = head
    folded = len(rest)
    if rest:
        # one synthetic bar keeps counts summing to error_total
        items = items + [("other (%d more)" % folded, sum(c for _, c in rest))]
    entries = []
    for rank, (name, cnt) in enumerate(items):
        pct = 100.0 * cnt / share_total if share_total else 0.0
        entries.append({"name": name, "count": cnt, "pct": pct, "rank": rank,
                        "is_other": name.startswith("other (")})
    return entries, folded


def render_svg(title, entries, n_rows, error_total, share_of, share_total,
               width, bar_h, gap, label_w, note):
    """Deterministic accessible SVG; returns (svg_text, summary_line)."""
    plot_w = width - label_w - 90
    top = 64
    if entries:
        max_pct = max(e["pct"] for e in entries)
        axis_max = min(100.0, max_pct) if max_pct >= 0 else 0.0
        step = _nice_step(axis_max / 4.0 if axis_max > 0 else 1.0)
        # extend to a clean ceiling
        ceiling = axis_max if axis_max <= step else step * int(axis_max // step)
        if ceiling < axis_max:
            ceiling += step
        ceiling = max(ceiling, step)
    else:
        axis_max, step, ceiling = 0.0, 25.0, 100.0
    height = top + max(len(entries), 1) * (bar_h + gap) + 46

    total_pct = 100.0 * error_total / n_rows if n_rows else 0.0
    summary = "%d of %d rows (%s) carry an error across %d category bar%s" % (
        error_total, n_rows, _fmt_pct(total_pct), len(entries),
        "" if len(entries) == 1 else "s")

    t = _esc(title)
    lines = []
    lines.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
                 'viewBox="0 0 %d %d" role="img" aria-labelledby="t" aria-describedby="d">'
                 % (width, height, width, height))
    lines.append("<title id=\"t\">%s</title>" % t)
    lines.append("<desc id=\"d\">Horizontal bar chart. %s. Share measured against %s "
                 "(%d rows).%s</desc>"
                 % (_esc(summary), "all rows" if share_of == "all" else "error rows only",
                    share_total, (" " + _esc(note)) if note else ""))
    lines.append('<rect width="100%" height="100%" fill="#ffffff"/>')
    lines.append('<text x="%d" y="26" font-family="DejaVu Sans, sans-serif" '
                 'font-size="17" font-weight="bold" fill="#1a1a1a">%s</text>'
                 % (label_w, t))
    lines.append('<text x="%d" y="46" font-family="DejaVu Sans, sans-serif" '
                 'font-size="12" fill="#444444">%s</text>' % (label_w, _esc(summary)))

    # axis ticks + gridlines
    y_end = top + max(len(entries), 1) * (bar_h + gap) - gap
    v = 0.0
    while v <= ceiling + 1e-9:
        x = label_w + (plot_w * v / ceiling if ceiling else 0.0)
        lines.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#d9d9d9" '
                     'stroke-width="1"/>' % (x, top - 6, x, y_end))
        lines.append('<text x="%.1f" y="%d" font-family="DejaVu Sans, sans-serif" '
                     'font-size="11" text-anchor="middle" fill="#666666">%s</text>'
                     % (x, y_end + 16, ("%g%%" % v)))
        v += step

    if not entries:
        lines.append('<text x="%d" y="%d" font-family="DejaVu Sans, sans-serif" '
                     'font-size="14" fill="#444444">zero errors \u2014 no category bars '
                     'to draw</text>' % (label_w, top + 20))
    ci = 0
    for e in entries:
        if e["is_other"]:
            color = OTHER_COLOR
        else:
            color = OKABE_ITO[ci % len(OKABE_ITO)]
            ci += 1
        y = top + e["rank"] * (bar_h + gap)
        w = plot_w * e["pct"] / ceiling if ceiling else 0.0
        label = _esc(_truncate(e["name"]))
        pct_txt = _fmt_pct(e["pct"])
        lines.append('<g>')
        lines.append('<title>%s: %d row%s, %s of %s</title>'
                     % (_esc(e["name"]), e["count"], "" if e["count"] == 1 else "s",
                        pct_txt, "all rows" if share_of == "all" else "error rows"))
        lines.append('<rect x="%d" y="%d" width="%.1f" height="%d" fill="%s"/>'
                     % (label_w, y, w, bar_h, color))
        lines.append('<text x="%d" y="%d" font-family="DejaVu Sans, sans-serif" '
                     'font-size="12" text-anchor="end" fill="#1a1a1a">%s</text>'
                     % (label_w - 8, y + bar_h * 0.68, label))
        lines.append('<text x="%.1f" y="%d" font-family="DejaVu Sans, sans-serif" '
                     'font-size="12" fill="#1a1a1a">%d \u00b7 %s</text>'
                     % (label_w + w + 6, y + bar_h * 0.68, e["count"], pct_txt))
        lines.append("</g>")
    lines.append("</svg>")
    return "\n".join(lines) + "\n", summary


# ----------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="err_break_svg.py",
        description="Eval JSONL -> accessible horizontal error-category bar SVG.")
    ap.add_argument("input", help="JSONL/JSON array path, or '-' for stdin")
    ap.add_argument("--out", help="write SVG here (default: print to stdout)")
    ap.add_argument("--title", default="Eval error breakdown")
    ap.add_argument("--error-field",
                    help="fixed field name instead of alias probing")
    ap.add_argument("--success", action="append", default=[],
                    metavar="TOKEN", help="extra success token (repeatable)")
    ap.add_argument("--no-success-detection", action="store_true",
                    help="treat every present value, including 'none', as a category")
    ap.add_argument("--share-of", choices=("all", "errors"), default="all",
                    help="denominator for percentages (default all rows)")
    ap.add_argument("--total", type=int, metavar="N",
                    help="explicit denominator (>= error rows)")
    ap.add_argument("--sort", choices=("count", "name"), default="count")
    ap.add_argument("--max-categories", type=int, metavar="N",
                    help="fold ranks beyond N into a single 'other (k more)' bar")
    ap.add_argument("--min-share", type=float, metavar="PCT",
                    help="fold categories under PCT%% of the share into 'other'")
    ap.add_argument("--width", type=int, default=780)
    ap.add_argument("--bar-height", type=int, default=22)
    ap.add_argument("--label-width", type=int, default=210)
    ap.add_argument("--note", default="", help="one-line methodology note in <desc>")
    ap.add_argument("--json", action="store_true", help="summary JSON to stdout")
    ap.add_argument("--check", action="store_true",
                    help="self-audit re-parses the emitted SVG; rc2 on drift")
    ap.add_argument("--max-error-rate", type=float, metavar="PCT",
                    help="gate: fail (rc1) if error rows exceed PCT%% of all rows")
    ap.add_argument("--max-category-share", type=float, metavar="PCT",
                    help="gate: fail (rc1) if one category exceeds PCT%% of the share")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)

    try:
        for p in (args.input, args.out):
            if p and p != "-" and _protected(p):
                raise InputError("refusing to touch protected path: %s" % p)
        if args.input == "-":
            text = sys.stdin.read()
        else:
            if not os.path.isfile(args.input):
                raise InputError("no such file: %s" % args.input)
            with open(args.input, "r", encoding="utf-8") as fh:
                text = fh.read()
        if args.max_categories is not None and args.max_categories < 1:
            raise InputError("--max-categories must be >= 1")
        if args.min_share is not None and not (0.0 <= args.min_share <= 100.0):
            raise InputError("--min-share must be within 0..100")
        if args.total is not None and args.total < 0:
            raise InputError("--total must be >= 0")
        if args.width < 300 or args.bar_height < 6 or args.label_width < 40:
            raise InputError("geometry flags out of sane bounds")

        success_tokens = set(SUCCESS_TOKENS)
        success_tokens.update(tok.strip().lower() for tok in args.success)
        n_rows, counts, totals, error_total = load_rows(
            text, args.error_field, success_tokens, args.no_success_detection)

        if args.share_of == "errors":
            share_total = error_total
        else:
            share_total = n_rows
        if args.total is not None:
            if args.total < error_total:
                raise InputError("--total %d is below the %d error rows counted"
                                 % (args.total, error_total))
            share_total = args.total

        entries, folded = build_entries(
            counts, totals, args.sort, args.max_categories, args.min_share,
            share_total, args.share_of)

        svg, summary = render_svg(
            args.title, entries, n_rows, error_total, args.share_of, share_total,
            args.width, args.bar_height, max(8, args.bar_height // 3),
            args.label_width, args.note)
    except InputError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2

    if args.out:
        if _protected(args.out):
            sys.stderr.write("error: refusing to touch protected path: %s\n" % args.out)
            return 2
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(svg)

    if args.check:
        import xml.etree.ElementTree as ET
        problems = []
        try:
            root = ET.fromstring(svg)
        except ET.ParseError as exc:
            sys.stderr.write("check: SVG is not well-formed XML: %s\n" % exc)
            return 2
        if root.get("role") != "img":
            problems.append("root svg lost role=img")
        if root.find("{http://www.w3.org/2000/svg}title") is None:
            problems.append("missing <title>")
        rects = [r for r in root.iter("{http://www.w3.org/2000/svg}rect")
                 if r.get("fill") not in (None, "#ffffff")]
        if entries and len(rects) != len(entries):
            problems.append("bar rect count %d != entries %d"
                            % (len(rects), len(entries)))
        recomputed = sum(e["count"] for e in entries)
        if recomputed != error_total:
            problems.append("entry counts sum %d != error_total %d"
                            % (recomputed, error_total))
        if args.share_of == "all" and share_total and entries:
            top = max(e["pct"] for e in entries)
            hi = 100.0 * max(e["count"] for e in entries) / share_total
            if abs(top - hi) > 1e-9:
                problems.append("published max pct %.4f != recomputed %.4f" % (top, hi))
        if folded and not any(e["is_other"] for e in entries):
            problems.append("folded %d categories but no 'other' bar rendered" % folded)
        if problems:
            for p in problems:
                sys.stderr.write("check: %s\n" % p)
            return 2

    if args.json:
        body = {
            "schema": SCHEMA,
            "version": VERSION,
            "title": args.title,
            "rows": n_rows,
            "errors": error_total,
            "error_rate_pct": 100.0 * error_total / n_rows if n_rows else 0.0,
            "share_of": args.share_of,
            "share_total": share_total,
            "sort": args.sort,
            "folded_categories": folded,
            "categories": [{"name": e["name"], "count": e["count"],
                            "pct": round(e["pct"], 4)} for e in entries],
        }
        print(json.dumps(body, indent=2, sort_keys=True))
    elif not args.out:
        sys.stdout.write(svg)

    rc = 0
    if args.max_error_rate is not None:
        rate = 100.0 * error_total / n_rows if n_rows else 0.0
        if rate > args.max_error_rate + 1e-9:
            sys.stderr.write("gate: error rate %.1f%% exceeds %.1f%%\n"
                             % (rate, args.max_error_rate))
            rc = 1
    if args.max_category_share is not None and entries:
        top = max((e["pct"] for e in entries if not e["is_other"]),
                  default=0.0)
        if top > args.max_category_share + 1e-9:
            sys.stderr.write("gate: top category share %.1f%% exceeds %.1f%%\n"
                             % (top, args.max_category_share))
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
