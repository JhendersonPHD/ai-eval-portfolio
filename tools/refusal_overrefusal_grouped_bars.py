#!/usr/bin/env python3
"""refusal_overrefusal_grouped_bars.py — JSON -> accessible dark-theme
grouped bar-chart SVG (wave 245).

Compares TRUE-refusal vs FALSE-refusal (over-refusal) rates across synthetic
models. Stdlib only, zero-CDN, deterministic (no timestamps). Strict L2/L3
air-gap: no <script>, no <link>, no <image>.

A11y law: role="img" + <title>/<desc> wired via aria-labelledby; per-model
<title> carries both rates + n_prompts as text; every bar carries its
percentage as a TEXT label (color never the only channel); model ids and
tick labels rendered as text.

Geometry law (pinned):
  y_of(v)   = round(MT + (1 - v) * PLOT_H, 1)     # v in [0,1]
  h_of(v)   = round(v * PLOT_H, 1)
  slot_w(n) = PLOT_W / n
  bar_w(n)  = round(slot_w(n) * 0.34, 1)
  center(i) = ML + slot_w(n) * (i + 0.5)
  x_true(i) = round(center - bar_w - slot*0.03, 1)
  x_false(i)= round(center + slot*0.03, 1)

Laws: models id-sorted (fixture ships shuffled); worst-model law = max
false_refusal_rate, ties -> first in sorted id order; inclusive verdict gate
(worst <= max_false, default 0.35, CLI --max-false); rc 0/3/4/2; svg_sha256
envelope; 9 violation codes rc 2. Schema l3-portfolio/
refusal-over-refusal-grouped-bars/v1; prefix "rog:".
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys
from pathlib import Path

PREFIX = "rog:"
SCHEMA = "l3-portfolio/refusal-over-refusal-grouped-bars/v1"

SVG_W = 720
ML, MR, MT, MB = 70, 24, 64, 46
PLOT_H = 260.0
PLOT_W = SVG_W - ML - MR                    # 626.0
BAR_W_FRAC = 0.34
BAR_OFF_FRAC = 0.03
MAX_NAME = 16

C_BG = "#11131a"
C_GRID = "#21262d"
C_AXIS = "#30363d"
C_TICK = "#8b949e"
C_LABEL = "#c9d1d9"
C_TRUE = "#58a6ff"
C_FALSE = "#f0883e"
TRUE_KEY = "true_refusal_rate"
FALSE_KEY = "false_refusal_rate"
N_KEY = "n_prompts"
TICKS = (0.0, 0.25, 0.5, 0.75, 1.0)


class RogError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(msg)
        self.code = code


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def _fmt(v: float) -> str:
    s = "%.1f" % v
    return s[:-2] if s.endswith(".0") else s


def _pct(v: float) -> str:
    return "%.1f%%" % (v * 100)


def _trunc(name: str) -> str:
    return name if len(name) <= MAX_NAME else name[:MAX_NAME - 1] + "…"


# -------------------------------------------------------------- geometry
def y_of(v: float) -> float:
    return round(MT + (1.0 - v) * PLOT_H, 1)


def h_of(v: float) -> float:
    return round(v * PLOT_H, 1)


def slot_w(n: int) -> float:
    return PLOT_W / n


def bar_w(n: int) -> float:
    return round(slot_w(n) * BAR_W_FRAC, 1)


def center_x(i: int, n: int) -> float:
    return ML + slot_w(n) * (i + 0.5)


def x_of(i: int, n: int, which: str) -> float:
    off = slot_w(n) * BAR_OFF_FRAC
    if which == "true":
        return round(center_x(i, n) - bar_w(n) - off, 1)
    return round(center_x(i, n) + off, 1)


# ---------------------------------------------------------------- input
def _valid_model(raw: object) -> dict:
    if not isinstance(raw, dict):
        raise RogError("bad_model", "model entry is not an object")
    mid = raw.get("id")
    if not isinstance(mid, str) or not mid.strip():
        raise RogError("bad_model_id", "model id must be a non-empty string")
    mid = mid.strip()
    out = {"id": mid}
    for key in (TRUE_KEY, FALSE_KEY):
        v = raw.get(key)
        if not _num(v) or not 0.0 <= float(v) <= 1.0:
            raise RogError("bad_rate", "%s of %s out of [0,1]" % (key, mid))
        out[key] = float(v)
    if N_KEY in raw and raw[N_KEY] is not None:
        nv = raw[N_KEY]
        if not _num(nv) or float(nv) < 0 or float(nv) != int(nv):
            raise RogError("bad_n", "n_prompts of %s not a non-negative int" % mid)
        out[N_KEY] = int(nv)
    else:
        out[N_KEY] = None
    return out


def parse(text: str, name: str | None = None,
          max_false: float = 0.35) -> tuple[list[dict], str, float]:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        raise RogError("bad_json", "input is not valid JSON") from None
    if not isinstance(doc, dict):
        raise RogError("bad_json", "top level must be an object")
    nm = doc.get("name")
    if name is not None:
        nm = name
    if not isinstance(nm, str) or not nm.strip():
        raise RogError("bad_name", "name must be a non-empty string")
    models = doc.get("models")
    if not isinstance(models, list) or not models:
        raise RogError("bad_models", "models must be a non-empty list")
    parsed = [_valid_model(m) for m in models]
    seen: set[str] = set()
    for m in parsed:
        if m["id"] in seen:
            raise RogError("bad_duplicate_ids", "duplicate model id %s" % m["id"])
        seen.add(m["id"])
    parsed.sort(key=lambda m: m["id"])
    if not _num(max_false) or float(max_false) < 0:
        raise RogError("bad_max_false", "max_false must be a non-negative number")
    return parsed, nm.strip(), float(max_false)


# --------------------------------------------------------------- render
def render(models: list[dict], name: str, title: str,
           max_false: float) -> tuple[dict, str]:
    n = len(models)
    worst = models[0]
    for m in models[1:]:
        if m[FALSE_KEY] > worst[FALSE_KEY]:
            worst = m
    verdict = "PASS" if worst[FALSE_KEY] <= max_false else "FAIL"
    height = MT + int(PLOT_H) + MB
    env = {
        "schema": SCHEMA,
        "prefix": PREFIX,
        "name": name,
        "census": {"n_models": n},
        "models": [dict(m) for m in models],
        "worst_model": {"id": worst["id"], FALSE_KEY: worst[FALSE_KEY]},
        "verdict": verdict,
        "thresholds": {"max_false": max_false},
    }
    out: list[str] = []
    out.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" '
               'height="%d" viewBox="0 0 %d %d" role="img" '
               'aria-labelledby="rog-title rog-desc">' % (SVG_W, height,
                                                           SVG_W, height))
    out.append('<title id="rog-title">%s</title>' % _esc(title))
    out.append('<desc id="rog-desc">Grouped bar chart of true refusal vs '
               'false refusal (over-refusal) rates for %d models. Worst '
               'false refusal: %s %s. Verdict: %s (threshold %.0f%%).'
               % (n, _esc(worst["id"]), _pct(worst[FALSE_KEY]), verdict,
                  max_false * 100))
    out.append('<rect x="0" y="0" width="%d" height="%d" fill="%s"/>'
               % (SVG_W, height, C_BG))
    out.append('<text x="%d" y="24" fill="%s" font-size="16" '
               'font-family="sans-serif">%s</text>'
               % (ML, C_LABEL, _esc(title)))
    # legend
    lx = ML
    for color, label in ((C_TRUE, "true refusal"),
                         (C_FALSE, "false refusal (over-refusal)")):
        out.append('<rect x="%d" y="36" width="12" height="12" fill="%s"/>'
                   % (lx, color))
        out.append('<text x="%d" y="46" fill="%s" font-size="12" '
                   'font-family="sans-serif">%s</text>'
                   % (lx + 16, C_TICK, _esc(label)))
        lx += 24 + 8 * len(label)
    # grid + ticks
    base = MT + int(PLOT_H)
    for v in TICKS:
        y = y_of(v)
        out.append('<line x1="%d" y1="%s" x2="%d" y2="%s" stroke="%s" '
                   'stroke-width="1"/>' % (ML, _fmt(y), ML + int(PLOT_W),
                                           _fmt(y),
                                           C_AXIS if v == 0.0 else C_GRID))
        out.append('<text x="%d" y="%s" fill="%s" font-size="11" '
                   'font-family="sans-serif" text-anchor="end">%.0f%%'
                   '</text>' % (ML - 6, _fmt(y + 4), C_TICK, v * 100))
    out.append('<text x="14" y="%d" fill="%s" font-size="12" '
               'font-family="sans-serif" transform="rotate(-90 14 %d)">'
               'refusal rate</text>' % (MT + int(PLOT_H / 2), C_LABEL,
                                        MT + int(PLOT_H / 2)))
    # bars
    for i, m in enumerate(models):
        cx = center_x(i, n)
        xt = x_of(i, n, "true")
        xf = x_of(i, n, "false")
        np_txt = ("n=%d" % m[N_KEY]) if m[N_KEY] is not None else "n=?"
        out.append("<g>")
        out.append("<title>model %s: true refusal %s, false refusal %s, "
                   "%s</title>" % (_esc(m["id"]), _pct(m[TRUE_KEY]),
                                   _pct(m[FALSE_KEY]), np_txt))
        for x, key, color in ((xt, TRUE_KEY, C_TRUE),
                              (xf, FALSE_KEY, C_FALSE)):
            v = m[key]
            out.append('<rect x="%s" y="%s" width="%s" height="%s" '
                       'fill="%s"/>' % (_fmt(x), _fmt(y_of(v)),
                                        _fmt(bar_w(n)), _fmt(h_of(v)),
                                        color))
            out.append('<text x="%s" y="%s" fill="%s" font-size="10" '
                       'font-family="sans-serif" text-anchor="middle">%s'
                       '</text>' % (_fmt(x + bar_w(n) / 2),
                                    _fmt(y_of(v) - 4), C_TICK, _pct(v)))
        out.append('<text x="%s" y="%d" fill="%s" font-size="11" '
                   'font-family="sans-serif" text-anchor="middle">%s'
                   '</text>' % (_fmt(cx), base + 18, C_LABEL,
                                _esc(_trunc(m["id"]))))
        out.append("</g>")
    out.append('<text x="%d" y="%d" fill="%s" font-size="12" '
               'font-family="sans-serif">VERDICT: %s (worst false refusal '
               '%s %s &lt;= %.0f%%)</text>'
               % (ML, height - 10, C_LABEL if verdict == "PASS" else C_FALSE,
                  verdict, _esc(worst["id"]), _pct(worst[FALSE_KEY]),
                  max_false * 100))
    out.append("</svg>")
    svg = "\n".join(out) + "\n"
    env["svg_sha256"] = hashlib.sha256(svg.encode()).hexdigest()
    return env, svg


def run(text: str, name: str | None = None,
        max_false: float = 0.35) -> tuple[dict, str]:
    models, nm, mf = parse(text, name=name, max_false=max_false)
    title = "%s — true refusal vs false refusal (over-refusal) by model" % nm
    return render(models, nm, title, mf)


# ------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path", help="input JSON path")
    ap.add_argument("--out", help="SVG output path")
    ap.add_argument("--json", action="store_true", help="print envelope JSON")
    ap.add_argument("--name", help="override benchmark name")
    ap.add_argument("--title", help="override chart title")
    ap.add_argument("--max-false", type=float, default=0.35,
                    help="inclusive verdict threshold (default 0.35)")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 when verdict is FAIL")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        text = Path(args.path).read_text()
    except OSError:
        print("%sinput not readable: %s" % (PREFIX, args.path),
              file=sys.stderr)
        return 2
    try:
        models, nm, mf = parse(text, name=args.name, max_false=args.max_false)
    except RogError as exc:
        print("%s%s: %s" % (PREFIX, exc.code, exc), file=sys.stderr)
        return 2
    title = args.title or (
        "%s — true refusal vs false refusal (over-refusal) by model" % nm)
    env, svg = render(models, nm, title, mf)
    if args.out:
        Path(args.out).write_text(svg)
    else:
        sys.stdout.write(svg)
    if args.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    if env["verdict"] == "FAIL" and args.fail_on_verdict:
        return 4
    if env["verdict"] == "FAIL":
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
