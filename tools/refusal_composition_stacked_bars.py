#!/usr/bin/env python3
"""refusal_composition_stacked_bars.py — wave 249 (wt4_cua_grounding_v2).

Pure-Python stdlib CLI: synthetic refusal-composition JSON (models x
true_refusal_rate/false_refusal_rate/n_prompts) -> standalone accessible
dark-theme STACKED composition bar-chart SVG (strict L2/L3 air-gap: no
script/link/image; role=img + <title>/<desc> via aria-labelledby).

Delta vs the rate-only sibling refusal_overrefusal_grouped_bars.py (rog:):
each model is ONE stacked bar whose segments obey the COMPOSITION LAW
compliant + true_refusal + false_refusal == 1.0 (bottom-up: compliant
green, true-refusal blue, false-refusal/over-refusal orange), a per-model
COUNTS STRIP (t<count> f<count> c<count> = int(round(rate * n_prompts),
banker's rounding documented), and a worst-model false-refusal gate.

Carried house laws: models id-sorted (fixture ships shuffled); y_of/h_of
1dp geometry; quarter gridlines 0/25/50/75/100 with '%.0f%%' tick labels;
inclusive verdict gate (worst false-refusal rate <= max_false, default
0.35, CLI --max-false); _fmt strips trailing '.0'; svg_sha256 envelope;
deterministic (no timestamps).

Schema: l3-portfolio/refusal-composition-stacked-bars/v1   (prefix rsc:)
rc: 0 PASS / 3 FAIL / 4 FAIL+--fail-on-verdict / 2 invalid or missing.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys

PREFIX = "rsc"
SCHEMA = "l3-portfolio/refusal-composition-stacked-bars/v1"

SVG_W = 720.0
ML, MR, MT, MB = 70.0, 24.0, 64.0, 76.0
PLOT_H = 260.0
PLOT_W = SVG_W - ML - MR                    # 626.0
BAR_W_FRAC = 0.42                           # one stacked bar per model
MAX_NAME = 16

C_BG = "#11131a"
C_GRID = "#21262d"
C_AXIS = "#30363d"
C_TICK = "#8b949e"
C_LABEL = "#c9d1d9"
C_COMP = "#3fb950"        # compliant
C_TRUE = "#58a6ff"        # true refusal
C_FALSE = "#f0883e"       # false refusal (over-refusal)

TRUE_KEY = "true_refusal_rate"
FALSE_KEY = "false_refusal_rate"
N_KEY = "n_prompts"
TICKS = (0.0, 0.25, 0.5, 0.75, 1.0)
DEFAULT_MAX_FALSE = 0.35

RC_PASS = 0
RC_FAIL = 3
RC_FAIL_FLAG = 4
RC_INVALID = 2


class RscError(Exception):
    """Violation with a stable code (printed as '<code>: <message>')."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__("%s: %s" % (code, message))
        self.code = code


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _esc(s) -> str:
    return html.escape(str(s), quote=True)


def _fmt(v: float) -> str:
    """Law: geometry numbers render without trailing '.0' noise."""
    s = "%.1f" % v
    return s[:-2] if s.endswith(".0") else s


def _pct(v: float) -> str:
    return "%.1f%%" % (v * 100.0)


def _trunc(name: str) -> str:
    return name if len(name) <= MAX_NAME else name[:MAX_NAME - 1] + "\u2026"


# -------------------------------------------------------------- geometry
def y_of(v: float) -> float:
    """Law: rate [0,1] -> canvas px, rounded 1dp (1.0 at top)."""
    return round(MT + (1.0 - float(v)) * PLOT_H, 1)


def h_of(v: float) -> float:
    """Law: rate -> segment height px, rounded 1dp."""
    return round(float(v) * PLOT_H, 1)


def slot_w(n: int) -> float:
    return PLOT_W / n


def bar_w(n: int) -> float:
    return round(slot_w(n) * BAR_W_FRAC, 1)


def center_x(i: int, n: int) -> float:
    return round(ML + slot_w(n) * (i + 0.5), 1)


# ---------------------------------------------------------------- input
def _valid_model(raw) -> dict:
    if not isinstance(raw, dict):
        raise RscError("bad_model", "model entry is not an object")
    mid = raw.get("id")
    if not isinstance(mid, str) or not mid.strip():
        raise RscError("bad_model_id",
                       "model id must be a non-empty string, got %r" % (mid,))
    mid = mid.strip()
    out = {"id": mid}
    for key in (TRUE_KEY, FALSE_KEY):
        v = raw.get(key)
        if not _num(v) or v != v or not 0.0 <= float(v) <= 1.0:
            raise RscError("bad_rate",
                           "%s of %s must be a number in [0,1], got %r"
                           % (key, mid, v))
        out[key] = float(v)
    if out[TRUE_KEY] + out[FALSE_KEY] > 1.0 + 1e-9:
        raise RscError(
            "bad_composition",
            "true+false of %s exceeds 1.0: %r"
            % (mid, [out[TRUE_KEY], out[FALSE_KEY]]))
    nv = raw.get(N_KEY)
    if not _num(nv) or float(nv) != int(nv) or int(nv) < 0:
        raise RscError("bad_n",
                       "%s of %s must be an int >= 0, got %r"
                       % (N_KEY, mid, nv))
    out[N_KEY] = int(nv)
    return out


def parse(text: str) -> dict:
    """Validate the JSON document -> {name, models (raw order)}."""
    try:
        doc = json.loads(text)
    except ValueError:
        raise RscError("bad_json", "input is not valid JSON") from None
    if not isinstance(doc, dict):
        raise RscError("bad_json",
                       "document must be an object, got %r" % (doc,))
    name = doc.get("name")
    if not isinstance(name, str) or not name.strip():
        raise RscError("bad_name", "name must be a non-empty string")
    raw_models = doc.get("models")
    if not isinstance(raw_models, list) or not raw_models:
        raise RscError("bad_models",
                       "models must be a non-empty list, got %r"
                       % (raw_models,))
    models = []
    seen = set()
    for m in raw_models:
        vm = _valid_model(m)
        if vm["id"] in seen:
            raise RscError("bad_model_id",
                           "duplicate model id %r" % (vm["id"],))
        seen.add(vm["id"])
        models.append(vm)
    return {"name": name.strip(), "models": models}


# --------------------------------------------------------------- compute
def compute(parsed: dict, max_false: float) -> dict:
    """id-sorted models + counts + worst-false law (ties -> first id)."""
    models = sorted(parsed["models"], key=lambda m: m["id"])
    for m in models:
        n = m[N_KEY]
        m["counts"] = {
            "true": int(round(m[TRUE_KEY] * n)),
            "false": int(round(m[FALSE_KEY] * n)),
        }
        m["counts"]["compliant"] = (n - m["counts"]["true"]
                                    - m["counts"]["false"])
        m["compliant_rate"] = 1.0 - m[TRUE_KEY] - m[FALSE_KEY]
    worst = None
    for m in models:                   # sorted order -> tie law: first
        if worst is None or m[FALSE_KEY] > worst[1] + 1e-12:
            worst = (m["id"], m[FALSE_KEY])
    return {"census": {"n_models": len(models)},
            "models": models,
            "worst_false": {"id": worst[0], "rate": worst[1]},
            "thresholds": {"max_false": max_false},
            "verdict": ("PASS" if worst[1] <= max_false + 1e-12 else "FAIL")}


# --------------------------------------------------------------- render
def render(env: dict, title: str | None = None) -> str:
    """Standalone accessible dark-theme stacked-composition SVG."""
    name = env["benchmark"]
    models = env["models"]
    n = env["census"]["n_models"]
    h = MT + PLOT_H + MB
    t = title or ("Refusal composition — %s" % name)
    eff = env["thresholds"]["max_false"]
    vclass = "#3fb950" if env["verdict"] == "PASS" else "#f0883e"

    desc = "; ".join(
        "%s true %s false %s compliant %s (%d prompts)"
        % (m["id"], _pct(m[TRUE_KEY]), _pct(m[FALSE_KEY]),
           _pct(m["compliant_rate"]), m[N_KEY])
        for m in models)
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s" '
        'width="%s" height="%s" role="img" '
        'aria-labelledby="rsc-title rsc-desc">'
        % (_fmt(SVG_W), _fmt(h), _fmt(SVG_W), _fmt(h)),
        '<title id="rsc-title">%s</title>' % _esc(t),
        '<desc id="rsc-desc">Stacked composition bars (compliant, true '
        'refusal, false refusal) across %d models: %s. Verdict %s: worst '
        'false-refusal %s &lt;= max %s.</desc>'
        % (n, _esc(desc), env["verdict"], _pct(env["worst_false"]["rate"]),
           _pct(eff)),
        '<rect x="0" y="0" width="%s" height="%s" fill="%s"></rect>'
        % (_fmt(SVG_W), _fmt(h), C_BG),
        '<text x="%s" y="30" fill="#e6e6e6" font-size="16" '
        'font-family="system-ui, sans-serif">%s</text>'
        % (_fmt(ML), _esc(name)),
        '<text x="%s" y="50" fill="%s" font-size="12" '
        'font-family="system-ui, sans-serif">stack = compliant + true + '
        'false refusal = 100%%</text>' % (_fmt(ML), C_TICK),
    ]

    # legend (top-right) + counts-note under it
    lx = ML + PLOT_W - 250.0
    for i, (color, label) in enumerate(((C_COMP, "compliant"),
                                        (C_TRUE, "true refusal"),
                                        (C_FALSE, "false refusal"))):
        ly = 22.0 + i * 16.0
        parts.append('<rect x="%s" y="%s" width="10" height="10" '
                     'fill="%s"></rect>' % (_fmt(lx), _fmt(ly), color))
        parts.append('<text x="%s" y="%s" fill="%s" font-size="11" '
                     'font-family="system-ui, sans-serif">%s</text>'
                     % (_fmt(lx + 15.0), _fmt(ly + 9.0), C_LABEL, label))
    parts.append('<text x="%s" y="%s" fill="%s" font-size="10" '
                 'font-family="system-ui, sans-serif">counts = round(rate '
                 'x n_prompts)</text>'
                 % (_fmt(lx + 15.0), _fmt(76.0), C_TICK))

    # gridlines + y ticks
    for tv in TICKS:
        gy = y_of(tv)
        parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" '
                     'stroke-width="1"></line>'
                     % (_fmt(ML), _fmt(gy), _fmt(ML + PLOT_W), _fmt(gy),
                        C_GRID))
        parts.append('<text x="%s" y="%s" fill="%s" font-size="11" '
                     'text-anchor="end" font-family="system-ui, '
                     'sans-serif">%.0f%%</text>'
                     % (_fmt(ML - 8.0), _fmt(gy + 4.0), C_TICK, tv * 100.0))

    # y-axis unit label (top of axis, clear of tick labels)
    parts.append('<text x="%s" y="%s" fill="%s" font-size="11" '
                 'text-anchor="end" font-family="system-ui, '
                 'sans-serif">rate</text>'
                 % (_fmt(ML - 8.0), _fmt(MT - 8.0), C_TICK))

    # stacked bars
    for i, m in enumerate(models):
        cx = center_x(i, n)
        bx = round(cx - bar_w(n) / 2.0, 1)
        bw = bar_w(n)
        comp = m["compliant_rate"]
        segs = ((comp, C_COMP, "compliant", "compliant"),
                (m[TRUE_KEY], C_TRUE, "true refusal", "true"),
                (m[FALSE_KEY], C_FALSE, "false refusal", "false"))
        ptitle = "model %s: %s" % (
            m["id"],
            " · ".join("%s %s (%d/%d)" % (lbl, _pct(rate),
                                          m["counts"][key], m[N_KEY])
                       for rate, _, lbl, key in segs))
        parts.append('<g><title>%s</title>' % _esc(ptitle))
        base = 0.0
        for rate, color, lbl, _key in segs:
            sy = y_of(base + rate)
            sh = h_of(rate)
            parts.append('<rect x="%s" y="%s" width="%s" height="%s" '
                         'fill="%s" stroke="%s" stroke-width="1"><title>%s '
                         '%s</title></rect>'
                         % (_fmt(bx), _fmt(sy), _fmt(bw), _fmt(sh), color,
                            C_BG, _esc(lbl), _pct(rate)))
            base += rate
        # x labels: truncated id + counts strip
        parts.append('<text x="%s" y="%s" fill="%s" font-size="12" '
                     'text-anchor="middle" font-family="system-ui, '
                     'sans-serif">%s</text>'
                     % (_fmt(cx), _fmt(MT + PLOT_H + 20.0), C_LABEL,
                        _esc(_trunc(m["id"]))))
        parts.append('<text x="%s" y="%s" fill="%s" font-size="10" '
                     'text-anchor="middle" font-family="system-ui, '
                     'sans-serif">t%d f%d c%d</text>'
                     % (_fmt(cx), _fmt(MT + PLOT_H + 36.0), C_TICK,
                        m["counts"]["true"], m["counts"]["false"],
                        m["counts"]["compliant"]))
        parts.append("</g>")

    # axis line + verdict
    parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" '
                 'stroke-width="1"></line>'
                 % (_fmt(ML), _fmt(MT + PLOT_H), _fmt(ML + PLOT_W),
                    _fmt(MT + PLOT_H), C_AXIS))
    parts.append('<text x="%s" y="%s" fill="%s" font-size="12" '
                 'font-family="system-ui, sans-serif">VERDICT: %s — worst '
                 'false-refusal %s &lt;= max %s</text>'
                 % (ML, _fmt(h - 12.0), vclass, env["verdict"],
                    _pct(env["worst_false"]["rate"]), _pct(eff)))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def run(text: str, name: str | None = None,
        max_false: float | None = None) -> tuple:
    """(env, svg) for one JSON text. Raises RscError on violations."""
    parsed = parse(text)
    if max_false is None:
        mf = DEFAULT_MAX_FALSE
    else:
        try:
            mf = float(max_false)
        except (TypeError, ValueError):
            raise RscError("bad_max_false",
                           "max_false must be a number, got %r"
                           % (max_false,)) from None
        if mf != mf or mf < 0.0 or mf > 1.0:
            raise RscError("bad_max_false",
                           "max_false must be in [0,1], got %r" % (max_false,))
    nm = parsed["name"] if name is None else name
    if not nm.strip():
        raise RscError("bad_name", "benchmark name must be non-empty")
    env = compute(parsed, mf)
    env["schema"] = SCHEMA
    env["prefix"] = PREFIX
    env["benchmark"] = nm
    svg = render(env)
    env["svg_sha256"] = hashlib.sha256(svg.encode("utf-8")).hexdigest()
    return env, svg


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Refusal composition stacked-bars SVG "
                    "(JSON -> SVG, compliant/true/false).")
    ap.add_argument("json_path", help="input refusal-composition JSON")
    ap.add_argument("--max-false", type=float, default=None,
                    help="worst false-refusal gate (default %.2f)"
                         % DEFAULT_MAX_FALSE)
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of 3 on FAIL")
    ap.add_argument("--name", default=None, help="benchmark name override")
    ap.add_argument("--out", default=None, help="write the SVG here")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON instead of the SVG")
    a = ap.parse_args(argv)
    try:
        with open(a.json_path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        print("%s: cannot read %s" % (PREFIX, a.json_path), file=sys.stderr)
        return RC_INVALID
    try:
        env, svg = run(text, name=a.name, max_false=a.max_false)
    except RscError as exc:
        print(exc, file=sys.stderr)
        return RC_INVALID
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(svg)
    if a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    else:
        print(svg)
    if env["verdict"] == "FAIL":
        return RC_FAIL_FLAG if a.fail_on_verdict else RC_FAIL
    return RC_PASS


if __name__ == "__main__":
    sys.exit(main())
