#!/usr/bin/env python3
"""viewport_hitbox_margin_card.py — viewport hit-box margin card CLI (JSON -> HTML).

Pure stdlib. Reads a synthetic viewport document

    {"viewport_id": str,
     "viewport": {"width": int, "height": int},
     "targets": [{"target_id": str, "x": int, "y": int,
                  "width": int, "height": int, "label"?: str}]}

and renders a printable single-file dark-theme HTML card (zero external
CDN -- the strict law is that the literal substring ``http`` never appears,
so the inline ``<svg>`` carries no ``xmlns``):

* a totals strip (viewport dims, target census, verdict);
* an SVG hit-box card: the viewport rect plus one rect per target in
  document order, coloured by touch-target class; every rect carries an
  ``aria-label`` and a text label (colour is never the sole carrier);
* a findings table (per-target margins against the 24px / 44px standards)
  with scoped headers, so the summary survives without the graphic.

MARGIN LAW: ``min_dim = min(width, height)``; ``margin_vs_24 =
min_dim - 24`` (WCAG 2.2 SC 2.5.8 Target Size Minimum, Level AA);
``margin_vs_44 = min_dim - 44`` (WCAG 2.1 SC 2.5.5 Target Size, Level AAA
/ Apple HIG 44pt). Signed integers; 0 renders ``+0``.

CLASS LAW: ``aaa`` when ``min_dim >= 44``; ``aa`` when
``24 <= min_dim < 44``; ``fail`` when ``min_dim < 24``.

BLEED LAW: a target bleeds when ``x < 0`` or ``y < 0`` or
``x + width > viewport.width`` or ``y + height > viewport.height``.
Negative ``x``/``y`` are valid input (bleed left / top).

SPACING EXCEPTION LAW (WCAG 2.2 SC 2.5.8): a 24px-diameter circle centred
on each undersized target's bounding-box centre must intersect neither
another target's rect nor another undersized target's circle (centres
24px apart or more; tangent counts as clear). ``spacing_exception`` is
True for exempt undersized targets only (aaa/aa are never exempt);
``spacing_margin`` is the binding slack in px (``>= 0`` exempt), null when
no other target constrains it (vacuously exempt).

VERDICT LAW: ``PASS`` iff the UNRESOLVED fail count (fail minus
``spacing_exception``) AND the bleed count are both 0 (aa-only targets are
advisory, never defects; spacing-excepted undersized targets are advisory
too). Exit 0 on PASS, exit 3 on FAIL or validation failure.

SCALE LAW: ``scale = min(560 / vw, 420 / vh)``; every rect coordinate is
``round(native * scale, 1)`` rendered with ``%g`` (deterministic). The
viewport rect spans the whole scaled canvas.

TEXT LABEL LAW: each target's label text is ``"{label} {width}x{height}"``
placed above its rect (scaled y - 4) when the scaled y >= 14, else below
it (scaled y + scaled height + 12). ``label`` is the document's ``label``
when present, else the ``target_id``.

ORDER LAW: targets and findings in first-appearance (document) order;
no sorting anywhere; ``order`` is 1-based.

SCHEMA LAW (1-based codes, ``vhmc:`` prefix, rc 3): ``bad_json`` /
``bad_doc`` / ``bad_viewport_id`` / ``bad_viewport`` /
``bad_viewport_width`` / ``bad_viewport_height`` / ``bad_targets`` /
``bad_target_N`` / ``bad_target_id_N`` / ``dup_target_id_N`` /
``bad_x_N`` / ``bad_y_N`` / ``bad_width_N`` / ``bad_height_N`` /
``bad_label_N``. ``viewport.width``/``viewport.height`` are positive ints;
``x``/``y`` any int; ``width``/``height`` non-negative ints; bools are
rejected everywhere a number is expected; ``label`` (when present) a
non-blank string.

ZERO-HTTP LAW: the literal ``http`` never appears in the HTML.

DETERMINISM LAW: same input -> byte-identical HTML; the envelope reports
``html_sha256``.

CLI:

    python3 viewport_hitbox_margin_card.py doc.json \
        [--title TITLE] [--out FILE] [--json] [--quiet] \
        [--fail-on-verdict]

Exit codes: 0 PASS, 3 FAIL verdict (default) or validation failure
(messages prefixed ``vhmc:``), 4 FAIL verdict with ``--fail-on-verdict``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys

SCHEMA = "l3-portfolio/viewport-hitbox-margin-card/v2"
AA_MIN = 24
AAA_MIN = 44
SPACING_CIRCLE_D = 24  # SC 2.5.8 spacing-exception circle diameter (CSS px)
SPACING_R = SPACING_CIRCLE_D // 2  # circle radius (12 px)
CARD_MAX_W = 560.0
CARD_MAX_H = 420.0
DEFAULT_TITLE = "Viewport hit-box margin card"

CLASS_COLORS = {"aaa": "#3fb96a", "aa": "#d29922", "fail": "#f85149"}


def _fail(code: str) -> None:
    print(f"vhmc: {code}", file=sys.stderr)
    raise SystemExit(3)


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_pos_int(value) -> bool:
    return _is_int(value) and value > 0


def _is_nonneg_int(value) -> bool:
    return _is_int(value) and value >= 0


def parse(text: str) -> dict:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        _fail("bad_json")
    if not isinstance(doc, dict):
        _fail("bad_doc")
    vid = doc.get("viewport_id")
    if not isinstance(vid, str) or not vid.strip():
        _fail("bad_viewport_id")
    vp = doc.get("viewport")
    if not isinstance(vp, dict):
        _fail("bad_viewport")
    if not _is_pos_int(vp.get("width")):
        _fail("bad_viewport_width")
    if not _is_pos_int(vp.get("height")):
        _fail("bad_viewport_height")
    targets = doc.get("targets")
    if not isinstance(targets, list) or not targets:
        _fail("bad_targets")
    rows: list[dict] = []
    seen: set[str] = set()
    for n, t in enumerate(targets, start=1):
        if not isinstance(t, dict):
            _fail(f"bad_target_{n}")
        tid = t.get("target_id")
        if not isinstance(tid, str) or not tid.strip():
            _fail(f"bad_target_id_{n}")
        if tid in seen:
            _fail(f"dup_target_id_{n}")
        seen.add(tid)
        x = t.get("x")
        if not _is_int(x):
            _fail(f"bad_x_{n}")
        y = t.get("y")
        if not _is_int(y):
            _fail(f"bad_y_{n}")
        w = t.get("width")
        if not _is_nonneg_int(w):
            _fail(f"bad_width_{n}")
        h = t.get("height")
        if not _is_nonneg_int(h):
            _fail(f"bad_height_{n}")
        label = None
        if "label" in t:
            lab = t["label"]
            if not isinstance(lab, str) or not lab.strip():
                _fail(f"bad_label_{n}")
            label = lab.strip()
        rows.append({"target_id": tid, "x": x, "y": y, "width": w,
                     "height": h, "label": label})
    return {"viewport_id": vid.strip(), "viewport": {"width": vp["width"],
            "height": vp["height"]}, "targets": rows}


def analyze(doc: dict, title: str) -> dict:
    vw = doc["viewport"]["width"]
    vh = doc["viewport"]["height"]
    targets = doc["targets"]
    findings: list[dict] = []
    census = {"targets": len(targets), "aaa": 0, "aa": 0,
              "fail": 0, "spacing_exception": 0, "bleed": 0}
    # ORDER LAW: document order, first appearance; no sorting.
    for n, t in enumerate(targets, start=1):
        w, h = t["width"], t["height"]
        min_dim = min(w, h)
        m24 = min_dim - AA_MIN
        m44 = min_dim - AAA_MIN
        if min_dim >= AAA_MIN:
            klass = "aaa"
        elif min_dim >= AA_MIN:
            klass = "aa"
        else:
            klass = "fail"
        bleed = (t["x"] < 0 or t["y"] < 0
                 or t["x"] + w > vw or t["y"] + h > vh)
        census[klass] += 1
        if bleed:
            census["bleed"] += 1
        findings.append({
            "order": n,
            "target_id": t["target_id"],
            "label": t["label"] or t["target_id"],
            "x": t["x"], "y": t["y"], "width": w, "height": h,
            "min_dim": min_dim, "margin_vs_24": m24, "margin_vs_44": m44,
            "klass": klass, "bleed": bleed,
            # SPACING EXCEPTION LAW: filled in the pass below (undersized
            # targets only); aaa/aa keep the False/None defaults.
            "spacing_exception": False, "spacing_margin": None,
        })
    # SPACING EXCEPTION LAW (WCAG 2.2 SC 2.5.8): a 24px-diameter circle
    # centred on an undersized target's bounding-box centre must intersect
    # neither another target's rect nor another undersized target's circle.
    # Doubled-integer centres (exact for odd dims); slack in native px.
    cx2 = [2 * t["x"] + t["width"] for t in targets]
    cy2 = [2 * t["y"] + t["height"] for t in targets]
    for i, f in enumerate(findings):
        if f["klass"] != "fail":
            continue  # the exception applies to undersized targets only
        slack = None
        for j, o in enumerate(targets):
            if i == j:
                continue
            # circle(i) vs rect(j): centre i to the closest point of rect j.
            dx = max(2 * o["x"] - cx2[i], 0,
                     cx2[i] - (2 * o["x"] + 2 * o["width"]))
            dy = max(2 * o["y"] - cy2[i], 0,
                     cy2[i] - (2 * o["y"] + 2 * o["height"]))
            s = math.hypot(dx, dy) / 2 - SPACING_R
            if min(o["width"], o["height"]) < AA_MIN:
                # circle(i) vs circle(j): both radius SPACING_R.
                s = min(s, math.hypot(cx2[i] - cx2[j], cy2[i] - cy2[j]) / 2
                        - SPACING_CIRCLE_D)
            slack = s if slack is None else min(slack, s)
        f["spacing_exception"] = slack is None or slack >= 0
        f["spacing_margin"] = None if slack is None else round(slack, 2)
        if f["spacing_exception"]:
            census["spacing_exception"] += 1
    unresolved = census["fail"] - census["spacing_exception"]
    verdict = ("PASS" if unresolved == 0 and census["bleed"] == 0
               else "FAIL")
    return {
        "schema": SCHEMA,
        "title": title,
        "viewport_id": doc["viewport_id"],
        "viewport": {"width": vw, "height": vh},
        "findings": findings,
        "census": census,
        "verdict": verdict,
    }


def _esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _fmt(value: float) -> str:
    return f"{value:g}"


def _fmt_margin(m: int) -> str:
    return f"{m:+d}"


def render(env: dict) -> str:
    vw = env["viewport"]["width"]
    vh = env["viewport"]["height"]
    c = env["census"]
    scale = min(CARD_MAX_W / vw, CARD_MAX_H / vh)
    sw = round(vw * scale, 1)
    sh = round(vh * scale, 1)
    lines = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{_esc(env['title'])}</title>",
        "<style>",
        "body{background:#0d1117;color:#e6edf3;font-family:system-ui,sans-serif;"
        "margin:24px;max-width:960px}",
        "h1{font-size:22px}h2{font-size:17px;margin-top:28px}",
        ".totals{color:#8b949e;font-size:13px}",
        ".card{background:#161b22;border:1px solid #30363d;border-radius:8px;"
        "padding:12px 16px;margin:12px 0}",
        ".verdict{font-size:15px;font-weight:600}",
        ".verdict.pass{color:#3fb96a}.verdict.fail{color:#f85149}",
        ".legend{font-size:13px;color:#8b949e}",
        ".chip{display:inline-block;width:12px;height:12px;border-radius:3px;"
        "vertical-align:middle;margin-right:4px}",
        "table{border-collapse:collapse;font-size:13px;margin-top:8px}",
        "th,td{border:1px solid #30363d;padding:4px 10px;text-align:left}",
        "th{background:#161b22}",
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{_esc(env['title'])}</h1>",
        f'<p class="totals">viewport: {_esc(env["viewport_id"])} '
        f'{vw}&times;{vh} · targets: {c["targets"]} · aaa: {c["aaa"]} · '
        f'aa: {c["aa"]} · fail: {c["fail"]} · '
        f'spacing exc: {c["spacing_exception"]} · '
        f'bleed: {c["bleed"]}</p>',
        f'<p class="verdict {"pass" if env["verdict"] == "PASS" else "fail"}">'
        f'VERDICT: {env["verdict"]}</p>',
        '<h2>Hit-box card</h2>',
        "<section class=\"card\">",
        '<p class="legend">',
    ]
    for klass in ("aaa", "aa", "fail"):
        floor = AAA_MIN if klass == "aaa" else AA_MIN if klass == "aa" else 0
        tail = f" &ge; {floor}px" if klass != "fail" else " &lt; 24px"
        lines.append(
            f'<span class="chip" style="background:{CLASS_COLORS[klass]}" '
            f'role="img" aria-label="{klass} class: {c[klass]} targets"></span>'
            f'{klass}{tail}: {c[klass]}'
        )
    lines.append(
        '<span class="chip" style="background:#f85149;opacity:0.5" '
        f'role="img" aria-label="bleeding targets: {c["bleed"]}"></span>'
        f'bleed: {c["bleed"]}'
    )
    lines.append(
        '<span class="chip" style="background:#3fb96a;opacity:0.5" '
        f'role="img" aria-label="spacing-excepted undersized targets: '
        f'{c["spacing_exception"]}"></span>'
        f'spacing exc: {c["spacing_exception"]}</p>'
    )
    lines.append(
        f'<svg width="{_fmt(sw)}" height="{_fmt(sh)}" '
        f'viewBox="0 0 {_fmt(sw)} {_fmt(sh)}" role="img" '
        f'aria-label="viewport {vw} by {vh} px with {c["targets"]} touch '
        f'targets, verdict {env["verdict"]}">'
    )
    lines.append(
        f'<rect x="0" y="0" width="{_fmt(sw)}" height="{_fmt(sh)}" '
        'fill="#161b22" stroke="#30363d"/>'
    )
    # ORDER LAW: rects in document order.
    for f in env["findings"]:
        color = CLASS_COLORS[f["klass"]]
        rx = round(f["x"] * scale, 1)
        ry = round(f["y"] * scale, 1)
        rw = round(f["width"] * scale, 1)
        rh = round(f["height"] * scale, 1)
        dash = ' stroke-dasharray="4 3"' if f["bleed"] else ""
        bleed_note = "; bleeds viewport" if f["bleed"] else ""
        spacing_note = ("; spacing exception"
                        if f["spacing_exception"] else "")
        aria = (f'{f["label"]} {f["width"]} by {f["height"]} px at '
                f'{f["x"]},{f["y"]}; margin vs 24px '
                f'{_fmt_margin(f["margin_vs_24"])}; vs 44px '
                f'{_fmt_margin(f["margin_vs_44"])}; class {f["klass"]}'
                f'{bleed_note}{spacing_note}')
        lines.append(
            f'<rect x="{_fmt(rx)}" y="{_fmt(ry)}" width="{_fmt(rw)}" '
            f'height="{_fmt(rh)}" fill="{color}" fill-opacity="0.35" '
            f'stroke="{color}"{dash} role="img" '
            f'aria-label="{_esc(aria)}"/>'
        )
        # TEXT LABEL LAW: above the rect when the scaled y >= 14, else below.
        tx = rx
        ty = ry - 4 if ry >= 14 else ry + rh + 12
        lines.append(
            f'<text x="{_fmt(tx)}" y="{_fmt(ty)}" fill="#e6edf3" '
            f'font-size="11">{_esc(f["label"])} '
            f'{f["width"]}&times;{f["height"]}</text>'
        )
    lines.append("</svg>")
    lines.append("</section>")
    lines.extend(
        [
            "<h2>Target margin findings</h2>",
            "<table>",
            "<thead><tr>"
            "<th scope=\"col\">#</th>"
            "<th scope=\"col\">target</th>"
            "<th scope=\"col\">label</th>"
            "<th scope=\"col\">x</th><th scope=\"col\">y</th>"
            "<th scope=\"col\">width</th><th scope=\"col\">height</th>"
            "<th scope=\"col\">min dim</th>"
            "<th scope=\"col\">margin vs 24px</th>"
            "<th scope=\"col\">margin vs 44px</th>"
            "<th scope=\"col\">class</th>"
            "<th scope=\"col\">bleed</th>"
            "<th scope=\"col\">spacing</th></tr></thead>",
            "<tbody>",
        ]
    )
    for f in env["findings"]:
        lines.append(
            f'<tr><td>{f["order"]}</td>'
            f'<th scope="row">{_esc(f["target_id"])}</th>'
            f'<td>{_esc(f["label"])}</td>'
            f'<td>{f["x"]}</td><td>{f["y"]}</td>'
            f'<td>{f["width"]}</td><td>{f["height"]}</td>'
            f'<td>{f["min_dim"]}</td>'
            f'<td>{_fmt_margin(f["margin_vs_24"])}</td>'
            f'<td>{_fmt_margin(f["margin_vs_44"])}</td>'
            f'<td>{f["klass"]}</td>'
            f'<td>{"yes" if f["bleed"] else "no"}</td>'
            f'<td>{"yes" if f["spacing_exception"] else "no"}</td></tr>'
        )
    lines.extend(["</tbody>", "</table>", "</body>", "</html>", ""])
    return "\n".join(lines)


def run(text: str, title: str = DEFAULT_TITLE):
    doc = parse(text)
    env = analyze(doc, title)
    html = render(env)
    env["html_sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
    return env, html


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON viewport document (viewport + targets)")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", help="write the HTML card to this path")
    ap.add_argument("--json", action="store_true",
                    help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout HTML")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="exit 4 on a FAIL verdict (0 on PASS)")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"vhmc: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, html = run(text, args.title)
    except SystemExit as exc:  # _fail already printed the code
        return int(exc.code)
    rc = 0 if env["verdict"] == "PASS" else 3
    if args.fail_on_verdict and rc == 3:
        rc = 4
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(html, end="")
    if args.out and not args.quiet:
        print(
            f"vhmc: wrote {args.out} (sha256 {env['html_sha256'][:12]}) "
            f"verdict {env['verdict']}",
            file=sys.stderr,
        )
    return rc


if __name__ == "__main__":
    sys.exit(main())
