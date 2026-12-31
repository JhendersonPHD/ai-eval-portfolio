#!/usr/bin/env python3
"""check_chart_axis_labels.py — chart axis tick-label audit (SVG + JSON).

Judges the three defects a chart axis ships with and no lane tool reads:
tick labels that OVERLAP each other, a numeric scale that is not MONOTONIC
along its own axis, and MIXED unit suffixes on one scale. Offline,
stdlib-only, deterministic.

WHY THIS TOOL EXISTS (incumbents read before writing; none replaced):
  scripts/check_svg_contrast.py (W173) judges fills vs background;
  tools/check_chart_palette_contrast.py judges series colours; the W315
  srcset, W316 sparkline and W317 scroll-region gates judge markup around
  charts. Every geometry tool in the lane BUILDS charts
  (pass_at_k_curve_svg.py, latency_boxplot_svg.py, kv_pressure_latency_svg.py)
  — none validates the rendered tick geometry. Disjoint subject: tick
  LABEL GEOMETRY.

Findings (move the exit code)
  T1_tick_overlap        two labels on one axis whose estimated boxes
                      overlap by more than --tolerance px.
  M1_non_monotonic_scale  a numeric axis whose tick values are not strictly
                      increasing or strictly decreasing in positional order.
  U1_mixed_unit_suffix   one numeric axis whose labels carry more than one
                      distinct unit suffix (e.g. "10ms" and "2 s").

Advisories (never move the exit code)
  A1_axis_without_unit   a numeric axis whose file has no recognised unit
                      token in any tick-label text.
  A2_axis_census         per audited run: kind, ticks, rotation, font size.

Measurement laws (observable, heuristic where stated)
  * SVG parsing with html.parser: <text> elements only, attributes
    case-insensitive, first-wins, line numbers from getpos(). font-size from
    the style attribute (`font-size: 10px`) else the `font-size` attribute,
    default 10. text-anchor from style/attribute, default "start". Rotation
    from `transform="rotate(-45 cx cy)"` (degrees, default 0).
  * Axis grouping: labels whose y differ by <= 1.0 px form a HORIZONTAL
    cluster (ordered by x); labels whose x differ by <= 1.0 px form a
    VERTICAL cluster (ordered by y). A cluster is split into RUNS: same
    font size, anchor and angle, and each positional gap within 25% of the
    previous gap of the same run. Only runs of >= 2 ticks are audited, so
    legends and stacked panels that merely share a coordinate are dropped.
    A label may belong to one run of each orientation.
  * Label text is whitespace-collapsed; leading/trailing space is ignored.
  * ESTIMATED advance width = 0.6 x font-size x len(label) — a stated
    heuristic (matplotlib DejaVu Sans digits average ~0.55-0.6 em); it is
    not text shaping, so T1 is an estimate gate, not a pixel proof.
  * Box extent along the axis: w*|cos a| + fs*|sin a| for a horizontal axis
    (labels rotate in place); w*|sin a| + fs*|cos a| for a vertical axis.
    Anchor shifts the box: start -> [pos, pos+w]; middle -> centred;
    end -> [pos-w, pos].
  * Numeric tick: label matches `^[+-]?\\d[\\d,]*\\.?\\d*` after strip; its
    value is that prefix with commas removed; the remainder (stripped) is
    the unit suffix. An axis is NUMERIC when >= 2 ticks parse and ALL
    ticks parse. Category axes are exempt from M1/U1 but not from T1.
  * T1 fires when the overlap of two adjacent sorted boxes exceeds
    --tolerance (default 1.0 px). M1 requires strictly monotonic values
    (equal neighbours are a finding: duplicate ticks).
  * Deterministic: findings sorted by (law, file, line, detail).

JSON spec mode: a file whose first non-space byte is `{` is read as a spec
    {"axes": [{"name": "x", "ticks": [{"pos": 10, "label": "0", "fs": 10,
      "anchor": "middle", "angle": 0}]}]}
  Unknown keys are ignored; `fs` defaults 10, `anchor` "start", `angle` 0.

Exit contract: 0 = clean, 2 = findings, 1 = usage/IO error (fail-closed).
Same 0/2/1 family as tools/check_srcset_parity.py (W315).

Stdlib only: argparse, html.parser, json, math, os, re, sys.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/chart-axis-labels-audit/v1"
TOOL_NAME = "tools/check_chart_axis_labels.py"

FINDING_LAWS = ("T1_tick_overlap", "M1_non_monotonic_scale",
                "U1_mixed_unit_suffix")
ADVISORY_LAWS = ("A1_axis_without_unit", "A2_axis_census")

_NUM_RE = re.compile(r"^([+-]?\d[\d,]*\.?\d*)(.*)$")
_ROT_RE = re.compile(r"rotate\(\s*([+-]?\d+(?:\.\d+)?)")
_FS_RE = re.compile(r"font-size\s*:\s*([\d.]+)")
_ANCHOR_RE = re.compile(r"text-anchor\s*:\s*([a-z]+)")
_UNIT_TOKENS = ("%", "ms", "s", "sec", "min", "h", "gb", "mb", "kb", "tb",
                "req/s", "tok/s", "tokens/s", "$", "usd", "x", "fps", "hz")


def _num(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_tick(label: str):
    """Return (value, unit_suffix) or (None, '')."""
    m = _NUM_RE.match(label.strip())
    if not m:
        return None, ""
    try:
        return float(m.group(1).replace(",", "")), m.group(2).strip()
    except ValueError:
        return None, ""


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.texts = []
        self._cur = None

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "text":
            return
        ad = {}
        for k, v in attrs:
            if k.lower() not in ad:
                ad[k.lower()] = v or ""
        style = ad.get("style", "")
        fm = _FS_RE.search(style)
        fs = _num(fm.group(1) if fm else ad.get("font-size"), 10.0)
        am = _ANCHOR_RE.search(style)
        anchor = (am.group(1) if am
                  else ad.get("text-anchor", "start")).strip().lower()
        rot = _ROT_RE.search(ad.get("transform", ""))
        angle = _num(rot.group(1), 0.0) if rot else 0.0
        self._cur = {"line": self.getpos()[0], "x": _num(ad.get("x"), 0.0),
                     "y": _num(ad.get("y"), 0.0), "fs": fs,
                     "anchor": anchor, "angle": angle, "text": ""}
        self.texts.append(self._cur)

    def handle_data(self, data):
        if self._cur is not None:
            self._cur["text"] += data

    def handle_endtag(self, tag):
        if tag.lower() == "text" and self._cur is not None:
            self._cur["text"] = " ".join(self._cur["text"].split())
            self._cur = None


def _extent(tick, horizontal: bool):
    """(lo, hi) of the estimated box along the axis."""
    w = 0.6 * tick["fs"] * max(1, len(tick["text"].strip()))
    a = math.radians(abs(tick["angle"]))
    if horizontal:
        span = w * math.cos(a) + tick["fs"] * math.sin(a)
    else:
        span = w * math.sin(a) + tick["fs"] * math.cos(a)
    pos = tick["x"] if horizontal else tick["y"]
    anchor = tick["anchor"]
    if horizontal:
        if anchor == "middle":
            return pos - span / 2, pos + span / 2
        if anchor == "end":
            return pos - span, pos
        return pos, pos + span
    # vertical axis: SVG text sits on its baseline; the box hangs above y
    if anchor == "middle":
        return pos - span / 2, pos + span / 2
    return pos - span, pos


def _split_run(grp, pos_key):
    """Split a coordinate cluster into uniform, single-style runs.

    A cluster is NOT an axis by itself: annotations, legends and stacked
    panels share an x or a y. A run is an axis candidate only when every
    tick has the same font size, anchor and angle, and each positional gap
    stays within 25% of the previous gap of the same run.
    """
    runs, cur = [], [grp[0]]
    prev_gap = None
    for prev, t in zip(grp, grp[1:]):
        gap = abs(t[pos_key] - prev[pos_key])
        style_ok = (t["fs"] == cur[0]["fs"] and t["anchor"] == cur[0]["anchor"]
                    and t["angle"] == cur[0]["angle"])
        gap_ok = prev_gap is None or (
            gap > 0 and 0.75 * prev_gap <= gap <= 1.25 * prev_gap)
        if style_ok and gap_ok:
            cur.append(t)
            prev_gap = gap
        else:
            runs.append(cur)
            cur = [t]
            prev_gap = None
    runs.append(cur)
    return [r for r in runs if len(r) >= 2]


def _group_axes(ticks):
    """Return [(kind, ticks)] for horizontal and vertical alignments."""
    axes = []
    for key, kind in (("y", "horizontal"), ("x", "vertical")):
        other = "x" if key == "y" else "y"
        used = [False] * len(ticks)
        for i, t in enumerate(ticks):
            if used[i]:
                continue
            grp = [t]
            used[i] = True
            for j in range(i + 1, len(ticks)):
                if not used[j] and abs(ticks[j][key] - t[key]) <= 1.0:
                    grp.append(ticks[j])
                    used[j] = True
            if len(grp) >= 2:
                grp.sort(key=lambda g: g[other])
                for run in _split_run(grp, other):
                    axes.append((kind, run))
    return axes


def _audit_axis(path, kind, ticks, tol, label_corpus):
    findings, advisories = [], []
    horizontal = kind == "horizontal"
    boxes = [_extent(t, horizontal) for t in ticks]
    for i in range(len(ticks) - 1):
        overlap = min(boxes[i][1], boxes[i + 1][1]) - max(boxes[i][0],
                                                          boxes[i + 1][0])
        if overlap > tol:
            findings.append({
                "law": "T1_tick_overlap", "file": path,
                "line": ticks[i + 1]["line"],
                "detail": f"{kind} axis: {ticks[i]['text'].strip()!r} and "
                          f"{ticks[i + 1]['text'].strip()!r} overlap by "
                          f"~{overlap:.1f}px (> {tol:g}px)"})
    parsed = [parse_tick(t["text"]) for t in ticks]
    if all(v is not None for v, _ in parsed) and len(parsed) >= 2:
        values = [float(v) for v, _ in parsed]
        units = sorted({u.lower() for _, u in parsed if u})
        inc = all(b > a for a, b in zip(values, values[1:]))
        dec = all(b < a for a, b in zip(values, values[1:]))
        if not (inc or dec):
            findings.append({
                "law": "M1_non_monotonic_scale", "file": path,
                "line": ticks[0]["line"],
                "detail": f"{kind} axis values not strictly monotonic in "
                          f"positional order: {values}"})
        if len(units) > 1:
            findings.append({
                "law": "U1_mixed_unit_suffix", "file": path,
                "line": ticks[0]["line"],
                "detail": f"{kind} axis mixes unit suffixes {units}"})
        corpus = label_corpus.lower()
        has_unit = any(
            re.search(r"(?<![a-z])" + re.escape(u) + r"(?![a-z])", corpus)
            for u in _UNIT_TOKENS)
        if not has_unit:
            advisories.append({
                "law": "A1_axis_without_unit", "file": path,
                "line": ticks[0]["line"],
                "detail": f"{kind} numeric axis: no unit token in any "
                          "label text of the file"})
    advisories.append({
        "law": "A2_axis_census", "file": path, "line": ticks[0]["line"],
        "detail": f"{kind} axis ticks={len(ticks)} "
                  f"fs={ticks[0]['fs']:g} angle={ticks[0]['angle']:g} "
                  f"anchor={ticks[0]['anchor']}"})
    return findings, advisories


def audit_file(path: str, tol: float = 1.0) -> tuple:
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    if text.lstrip().startswith("{"):
        return _audit_json(path, text, tol)
    p = _TextParser()
    p.feed(text)
    p.close()
    ticks = [t for t in p.texts if t["text"].strip()]
    findings, advisories = [], []
    corpus = " ".join(t["text"] for t in ticks)
    for kind, grp in _group_axes(ticks):
        f, a = _audit_axis(path, kind, grp, tol, corpus)
        findings.extend(f)
        advisories.extend(a)
    return findings, advisories


def _audit_json(path, text, tol):
    findings, advisories = [], []
    try:
        spec = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"{path}: invalid JSON ({exc})")
    for axis in spec.get("axes", []) or []:
        name = axis.get("name", "axis")
        kind = "vertical" if name in ("y", "y2") else "horizontal"
        ticks = []
        for i, t in enumerate(axis.get("ticks", []) or []):
            ticks.append({"line": 1, "x": _num(t.get("pos"), 0.0),
                          "y": _num(t.get("pos"), 0.0),
                          "fs": _num(t.get("fs"), 10.0),
                          "anchor": str(t.get("anchor", "start")).lower(),
                          "angle": _num(t.get("angle"), 0.0),
                          "text": str(t.get("label", ""))})
        ticks = [t for t in ticks if t["text"].strip()]
        if len(ticks) < 2:
            continue
        if kind == "vertical":
            ticks.sort(key=lambda g: g["y"])
        else:
            ticks.sort(key=lambda g: g["x"])
        f, a = _audit_axis(path, kind, ticks, tol,
                           " ".join(t["text"] for t in ticks))
        findings.extend(f)
        advisories.extend(a)
    return findings, advisories


def audit(paths: list, tol: float = 1.0) -> dict:
    findings, advisories = [], []
    for p in paths:
        f, a = audit_file(p, tol)
        findings.extend(f)
        advisories.extend(a)
    key = lambda x: (x["law"], x["file"], x["line"], x["detail"])
    findings.sort(key=key)
    advisories.sort(key=key)
    return {"schema": SCHEMA, "tool": TOOL_NAME, "tolerance_px": tol,
            "findings": findings, "advisories": advisories,
            "counts": {"files": len(paths), "findings": len(findings),
                       "advisories": len(advisories)}}


def _esc(s: str) -> str:
    return s.replace("|", "\\|")


def render_md(env: dict, title: str) -> str:
    out = [f"# {title}", "",
           f"`{env['tool']}` — schema `{env['schema']}` — exit contract "
           "0 clean / 2 findings / 1 error", "",
           "## Summary", "",
           f"- Files scanned: {env['counts']['files']}",
           f"- Overlap tolerance: {env['tolerance_px']:g}px "
           "(advance estimate 0.6 x font-size x len)",
           f"- Findings: {env['counts']['findings']} | "
           f"Advisories: {env['counts']['advisories']}",
           f"- Verdict: {'FINDINGS' if env['counts']['findings'] else 'CLEAN'}",
           "", "## Findings", "",
           "| # | File | Line | Law | Detail |", "|---:|---|---:|---|---|"]
    for i, f in enumerate(env["findings"], 1):
        out.append(f"| {i} | {_esc(f['file'])} | {f['line']} | {f['law']} | "
                   f"{_esc(f['detail'])} |")
    if not env["findings"]:
        out.append("| — | — | — | — | none |")
    out += ["", "## Advisories", "",
            "| # | File | Line | Law | Detail |", "|---:|---|---:|---|---|"]
    for i, a in enumerate(env["advisories"], 1):
        out.append(f"| {i} | {_esc(a['file'])} | {a['line']} | {a['law']} | "
                   f"{_esc(a['detail'])} |")
    if not env["advisories"]:
        out.append("| — | — | — | — | none |")
    out.append("")
    return "\n".join(out) + "\n"


def _write_atomic(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Chart axis tick-label audit: overlap, monotonic "
                    "numeric scale, mixed unit suffixes.")
    ap.add_argument("files", nargs="*", help="SVG or JSON chart specs")
    ap.add_argument("--root", action="append", default=[],
                    help="directory whose *.svg and *.json files are audited "
                         "(repeatable)")
    ap.add_argument("--tolerance", type=float, metavar="PX", default=1.0,
                    help="allowed label overlap in px (default 1.0)")
    ap.add_argument("--json", action="store_true", help="print the envelope")
    ap.add_argument("--out", metavar="PATH",
                    help="write the Markdown report to PATH (atomic); with "
                         "--json also write <stem>.json")
    ap.add_argument("--quiet", action="store_true", help="suppress the report")
    ap.add_argument("--title", metavar="TEXT", help="report title")
    args = ap.parse_args(argv)
    if args.tolerance < 0:
        print("error: --tolerance must be >= 0", file=sys.stderr)
        return 1
    paths = list(args.files)
    for root in args.root:
        if not os.path.isdir(root):
            print(f"error: --root is not a directory: {root}", file=sys.stderr)
            return 1
        for dirpath, dirnames, names in os.walk(root):
            dirnames.sort()
            for n in sorted(names):
                if n.endswith((".svg", ".json")):
                    paths.append(os.path.join(dirpath, n))
    if not paths:
        print("error: no input files (pass FILE... or --root DIR)",
              file=sys.stderr)
        return 1
    for p in paths:
        if not os.path.isfile(p):
            print(f"error: not a file: {p}", file=sys.stderr)
            return 1
    try:
        env = audit(sorted(set(paths)), args.tolerance)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    title = args.title or "Chart Axis Label Audit"
    md = render_md(env, title)
    if args.out:
        _write_atomic(args.out, md)
        if args.json:
            stem = args.out[:-3] if args.out.endswith(".md") else args.out
            _write_atomic(stem + ".json", json.dumps(env, indent=2) + "\n")
    if args.json:
        print(json.dumps(env, indent=2))
    elif not args.quiet:
        print(md)
    return 2 if env["counts"]["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
