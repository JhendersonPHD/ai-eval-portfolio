#!/usr/bin/env python3
"""W213 (mm2, 2026-12-26) — INLINE SVG viewBox-vs-box ASPECT linter.

Read-only, pure-stdlib, offline. Walks HTML under ``--root`` (repeatable,
default ``site``), finds every inline ``<svg ...>`` tag, and audits whether
the viewBox's user-space ratio AGREES with the box the element is actually
given by width/height — and, when it does not, what preserveAspectRatio
turns the disagreement into.

Divergence. ``check_html_media.py`` R5 owns viewBox PRESENCE (missing or
non-parseable 4-number viewBox = error; it never compares ratios).
``check_image_crop_fit.py`` (W173) owns the ratio axis for ``<img>`` raster
assets, not inline vector boxes. ``check_inline_svg_a11y.py`` owns naming
(role/title/desc) and ``check_svg_charts.py`` owns STANDALONE *.svg files —
both explicitly document inline markup as the other half's scope. Nobody
owns this axis.

Spec laws (schema ``l3-portfolio/svg-viewbox-aspect/v1``), findings:

F1 aspect_mismatch_letterbox   viewBox ratio and the absolute w/h box ratio
   differ beyond --tol, and preserveAspectRatio is absent or a meet value:
   the default xMidYMid meet uniformly scales to fit and pads the rest with
   dead space (MDN preserveAspectRatio) — the chart silently shrinks inside
   its own frame.
F2 aspect_mismatch_distortion  same mismatch with preserveAspectRatio=none:
   non-uniform scaling stretches content; text and strokes distort.
F3 box_non_positive            an absolute width/height <= 0 with a valid
   viewBox: the element collapses and renders invisible.

Advisories (rc-neutral):

A1 aspect_mismatch_slice       mismatch + slice keyword: the element covers
   the box and CROPS the viewBox overflow — a legitimate technique, flagged
   so intent is confirmed, never an error.
A2 style_overrides_attr_box    inline style width/height take precedence over
   the attributes (CSS wins); F1/F2/F3 were judged on the style box and the
   now-dead attribute pair is named here.

Deliberate non-duplication: tags with no viewBox or an unparseable one
(e.g. JS template strings like viewBox="0 0 ' + W + '") are counted in
census.viewbox_unparseable and NEVER gated — that is R5's error axis.
Relative-unit boxes (%, em, rem, vw, vh, ch, auto) depend on the container
and are census'd as relative_box, never gated. Only absolute units (px,
unitless, pt, pc, in, cm, mm, q) are compared, converted to px.

CLI: ``--root`` (repeatable) ``--out`` ``--json-out`` ``--max-examples``
``--tol`` ``--quiet``. rc: 0 no findings, 1 >= 1 finding, 2 input law
(missing root / no HTML, tol outside [0,1), output inside scanned root).
Deterministic byte output; zero writes under scanned trees.
"""
import argparse
import json
import os
import re
import sys

TOOL = "check_svg_viewbox_aspect_cli.py"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/svg-viewbox-aspect/v1"

SVG_TAG = re.compile(r"<svg\b[^>]*>", re.I | re.S)
ATTR = re.compile(r"""([\w:-]+)\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""")
NUM = re.compile(r"^([+-]?\d*\.?\d+)([a-zA-Z%]*)$")
ABS_TO_PX = {"px": 1.0, "": 1.0, "pt": 96 / 72, "pc": 16.0, "in": 96.0,
             "cm": 96 / 2.54, "mm": 96 / 25.4, "q": 96 / 25.4 / 4}
REL_UNITS = {"%", "em", "rem", "vw", "vh", "vmin", "vmax", "ch", "ex",
             "auto"}


def attrs(tag):
    out = {}
    for m in ATTR.finditer(tag):
        key = m.group(1).lower()
        val = m.group(3) if m.group(3) is not None else (m.group(5) or "")
        out.setdefault(key, val)
    return out


def to_px(value):
    """Return (px, kind): kind in abs/rel/none/bad for a length attribute."""
    if value is None or not value.strip():
        return None, "none"
    m = NUM.match(value.strip())
    if not m:
        return None, "bad"
    n, unit = float(m.group(1)), (m.group(2) or "").lower()
    if unit in REL_UNITS:
        return None, "rel"
    if unit in ABS_TO_PX:
        return n * ABS_TO_PX[unit], "abs"
    return None, "bad"


def style_lengths(tag):
    a = attrs(tag)
    style = a.get("style", "")
    out = {}
    for prop in ("width", "height"):
        m = re.search(r"(?:^|;)\s*%s\s*:\s*([^;]+)" % prop, style, re.I)
        if m:
            out[prop] = m.group(1).strip()
    return out


def par_class(tag):
    """none / slice / meet (default when absent or bare alignment)."""
    v = attrs(tag).get("preserveaspectratio", "").strip().lower()
    if v == "defer":
        v = ""
    if v == "none":
        return "none"
    if v.endswith("slice"):
        return "slice"
    return "meet"


def parse_viewbox(tag):
    raw = attrs(tag).get("viewbox")
    if raw is None:
        return None
    parts = [x for x in re.split(r"[,\s]+", raw.strip()) if x]
    if len(parts) != 4:
        return None
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        return None
    if not all(n == n and abs(n) != float("inf") for n in nums):
        return None
    if nums[2] <= 0 or nums[3] <= 0:
        return None
    return nums


def collect(roots):
    rows = []
    for root in roots:
        for dirpath, dirnames, names in os.walk(root):
            dirnames.sort()
            for name in sorted(names):
                if not name.lower().endswith((".html", ".htm")):
                    continue
                path = os.path.join(dirpath, name)
                try:
                    html = open(path, encoding="utf-8",
                                errors="replace").read()
                except OSError:
                    continue
                for m in SVG_TAG.finditer(html):
                    rows.append((os.path.relpath(path),
                                 html[:m.start()].count("\n") + 1, m.group(0)))
    return rows


def scan(roots, tol=0.01):
    rows = collect(roots)
    findings, advisories = [], []
    census = {"inline_svgs": len(rows), "viewbox_ok": 0,
              "viewbox_unparseable": 0, "both_abs_box": 0,
              "relative_box": 0, "one_axis_box": 0, "par_none": 0,
              "par_slice": 0, "style_box": 0}

    def note(bucket, code, rel, line, detail, stat):
        row = {"code": code, "file": rel, "line": line, "detail": detail,
               "stat": stat[:160]}
        (findings if bucket == "f" else advisories).append(row)

    for rel, line, tag in rows:
        a = attrs(tag)
        vb = parse_viewbox(tag)
        if vb is None:
            census["viewbox_unparseable"] += 1  # R5's axis; never gated here
            continue
        census["viewbox_ok"] += 1
        kind = par_class(tag)
        if kind == "none":
            census["par_none"] += 1
        elif kind == "slice":
            census["par_slice"] += 1
        st = style_lengths(tag)
        if st:
            census["style_box"] += 1
        wsrc, hsrc = a.get("width"), a.get("height")
        origin = "attr"
        if "width" in st:
            wsrc, origin = st["width"], "style"
        if "height" in st:
            hsrc = st["height"]
            origin = "style"
        wp, wk = to_px(wsrc)
        hp, hk = to_px(hsrc)
        if origin == "style" and ("width" in st or "height" in st):
            note("a", "A2", rel, line,
                 "inline style width/height overrides the attribute box "
                 "(CSS precedence); aspect laws judged on the style box: "
                 "style(%s) vs attr(%s x %s)"
                 % (", ".join("%s:%s" % kv for kv in sorted(st.items())),
                    wsrc or "-", hsrc or "-"), tag)
        if "rel" in (wk, hk) or "bad" in (wk, hk):
            census["relative_box"] += 1
            continue
        if wp is None or hp is None:
            census["one_axis_box"] += 1
            continue
        census["both_abs_box"] += 1
        if wp <= 0 or hp <= 0:
            note("f", "F3", rel, line,
                 "%s box is %sx%s with a valid viewBox %g %g — element "
                 "collapses and renders invisible"
                 % (origin, wp, hp, vb[2], vb[3]), tag)
            continue
        vr, br = vb[2] / vb[3], wp / hp
        drift = abs(vr - br) / vr
        if drift > tol:
            detail = ("viewBox ratio %g:%g (%.3f) vs box ratio %.3f drift "
                      "%.1f%% > %.1f%% tol, preserveAspectRatio=%s"
                      % (vb[2], vb[3], vr, br, drift * 100, tol * 100, kind))
            if kind == "none":
                note("f", "F2", rel, line, detail + " -> non-uniform scale "
                     "distorts text and strokes", tag)
            elif kind == "slice":
                note("a", "A1", rel, line, detail + " -> intentional cover: "
                     "content fills the box and crops viewBox overflow "
                     "(confirm intent)", tag)
            else:
                note("f", "F1", rel, line, detail + " -> default meet "
                     "letterboxes: chart shrinks inside dead space in its "
                     "own frame", tag)
    order = lambda r: (r["file"], r["line"], r["code"])
    return (sorted(findings, key=order), sorted(advisories, key=order), census)


def render_md(findings, advisories, census, totals, rc):
    L = ["# inline svg viewBox-vs-box aspect (W213)", ""]
    L.append("schema `%s` v%s · read-only stdlib · letterbox (F1), "
             "distortion (F2), collapse (F3), slice-cover advisory (A1), "
             "style-override advisory (A2)" % (SCHEMA, VERSION))
    L.append("")
    L.append("|census|value|")
    L.append("|---|---|")
    for k in sorted(census):
        L.append("|%s|%s|" % (k, census[k]))
    L.append("")
    L.append("**Findings:** %d  |  **Advisories:** %d  |  **rc:** %d"
             % (totals["findings"], totals["advisories"], rc))
    L.append("")
    for r in findings:
        L.append("- (%s) %s:%d %s" % (r["code"], r["file"], r["line"],
                                      r["detail"]))
    for r in advisories:
        L.append("- (%s) %s:%d %s" % (r["code"], r["file"], r["line"],
                                      r["detail"]))
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="W213 inline svg viewBox-vs-box "
                                 "aspect linter (read-only stdlib, offline)")
    ap.add_argument("--root", action="append", default=None)
    ap.add_argument("--out")
    ap.add_argument("--json-out")
    ap.add_argument("--max-examples", type=int, default=20)
    ap.add_argument("--tol", type=float, default=0.01)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    roots = args.root or ["site"]

    def bail(msg):
        sys.stderr.write("%s: error: %s\n" % (TOOL, msg))
        return 2

    if args.max_examples < 1:
        return bail("--max-examples must be >= 1")
    if not (0.0 <= args.tol < 1.0):
        return bail("--tol must be in [0, 1)")
    for r in roots:
        if not os.path.isdir(r):
            return bail("root not a directory: %s" % r)
    any_html = False
    for r in roots:
        for _d, _n, names in os.walk(r):
            if any(n.lower().endswith((".html", ".htm")) for n in names):
                any_html = True
                break
    if not any_html:
        return bail("no HTML under roots: %s" % ", ".join(roots))
    scanned = [os.path.abspath(r) for r in roots]
    for out in (args.out, args.json_out):
        if out:
            ab = os.path.abspath(out)
            if any(ab == s or ab.startswith(s + os.sep) for s in scanned):
                return bail("output path inside scanned root: %s" % out)

    findings, advisories, census = scan(roots, args.tol)
    totals = {c: sum(1 for f in findings if f["code"] == c)
              for c in ("F1", "F2", "F3")}
    totals.update({c: sum(1 for a in advisories if a["code"] == c)
                   for c in ("A1", "A2")})
    totals["findings"] = len(findings)
    totals["advisories"] = len(advisories)
    rc = 1 if findings else 0
    payload = {"tool": TOOL, "version": VERSION, "schema": SCHEMA,
               "roots": roots, "tol": args.tol, "exit_code": rc,
               "totals": totals, "census": census,
               "findings": findings[:args.max_examples],
               "findings_total": len(findings),
               "advisories": advisories[:args.max_examples],
               "advisories_total": len(advisories)}
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=1, sort_keys=True)
            fh.write("\n")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(render_md(payload["findings"], payload["advisories"],
                               census, totals, rc))
    if not args.quiet:
        print("W213 svg viewBox aspect: svgs=%d viewBox_ok=%d both_abs=%d "
              "findings=%d (F1=%d F2=%d F3=%d) advisories=%d (A1=%d A2=%d) "
              "rc=%d" % (census["inline_svgs"], census["viewbox_ok"],
                         census["both_abs_box"], totals["findings"],
                         totals["F1"], totals["F2"], totals["F3"],
                         totals["advisories"], totals["A1"], totals["A2"], rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
