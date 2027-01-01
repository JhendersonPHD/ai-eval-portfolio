#!/usr/bin/env python3
"""Calibration slope/intercept CLI — logistic recalibration diagnostics.

Fits logit(y) ~ intercept + slope * logit(p) by IRLS (Newton-Raphson)
on JSON/JSONL records {"p"|"prob"|"probability": 0..1,
"outcome"|"label"|"y": 0/1}. Perfect calibration: slope=1, intercept=0.
Slope <1: overconfident (predictions too extreme); >1: underconfident.
Intercept != 0: calibration-in-the-large shift. Probabilities 0/1 are
clipped to [1e-6, 1-1e-6] for the logit. Reports Wald 95% CIs from the
observed-information inverse. Stdlib only. Exit 0 ok, 2 bad input.
"""
import argparse, json, math, sys
from pathlib import Path

SCHEMA = "l3-portfolio/cal-slope/v1"
P_KEYS = ("p", "prob", "probability", "forecast", "pred")
Y_KEYS = ("outcome", "label", "y", "truth", "event")
EPS = 1e-6
Z95 = 1.959963984540054


class InputError(ValueError):
    pass


def _pick(row, keys, where):
    for k in keys:
        if k in row and row[k] is not None:
            return row[k]
    raise InputError(f"{where}: missing one of {'/'.join(keys)}")


def _prob(v, where):
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise InputError(f"{where}: probability not numeric: {v!r}")
    if not 0.0 <= f <= 1.0:
        raise InputError(f"{where}: probability out of [0,1]: {v!r}")
    return f


def _outcome(v, where):
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)) and v in (0, 1):
        return float(v)
    if isinstance(v, str) and v.strip().lower() in ("1", "true", "yes", "pass"):
        return 1.0
    if isinstance(v, str) and v.strip().lower() in ("0", "false", "no", "fail"):
        return 0.0
    raise InputError(f"{where}: outcome not binary: {v!r}")


def ingest(text):
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        rows = []
        for ln, line in enumerate(text.splitlines(), 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise InputError(f"line {ln}: bad JSON: {e}")
    else:
        rows = data.get("rows", data.get("data", data)) if isinstance(data, dict) else data
    if not isinstance(rows, list) or not rows:
        raise InputError("no records found")
    out = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise InputError(f"record {i}: not an object")
        out.append((_prob(_pick(r, P_KEYS, f"record {i}"), f"record {i}"),
                    _outcome(_pick(r, Y_KEYS, f"record {i}"), f"record {i}")))
    return out


def _logit(p):
    p = min(max(p, EPS), 1.0 - EPS)
    return math.log(p / (1.0 - p))


def fit(pairs, max_iter=100, tol=1e-10):
    """IRLS for y ~ a + b*logit(p). Returns dict; raises on degenerate input."""
    if len(pairs) < 3:
        raise InputError("need at least 3 records")
    if len({y for _, y in pairs}) < 2:
        raise InputError("need both outcomes present")
    xs = [_logit(p) for p, _ in pairs]
    ys = [y for _, y in pairs]
    a, b = 0.0, 0.0
    converged = False
    for _ in range(max_iter):
        # Gradient g and Hessian H of log-likelihood.
        g0 = g1 = h00 = h01 = h11 = 0.0
        for x, y in zip(xs, ys):
            mu = 1.0 / (1.0 + math.exp(-(a + b * x)))
            w = mu * (1.0 - mu)
            g0 += y - mu; g1 += x * (y - mu)
            h00 += w; h01 += w * x; h11 += w * x * x
        det = h00 * h11 - h01 * h01
        if det <= 0:
            raise InputError("singular Hessian (no variation in logit(p))")
        da = (h11 * g0 - h01 * g1) / det
        db = (-h01 * g0 + h00 * g1) / det
        a += da; b += db
        if abs(da) < tol and abs(db) < tol:
            converged = True
            break
    # Final observed information at the estimate -> SEs.
    h00 = h01 = h11 = ll = 0.0
    for x, y in zip(xs, ys):
        eta = a + b * x
        mu = 1.0 / (1.0 + math.exp(-eta))
        w = mu * (1.0 - mu)
        h00 += w; h01 += w * x; h11 += w * x * x
        ll += y * eta - math.log1p(math.exp(eta)) if eta < 35 else y * eta - (eta + math.log1p(math.exp(-eta)))
    det = h00 * h11 - h01 * h01
    if det <= 0:
        raise InputError("singular Hessian at estimate")
    se_a = math.sqrt(h11 / det); se_b = math.sqrt(h00 / det)
    return {"intercept": a, "slope": b, "intercept_se": se_a, "slope_se": se_b,
            "intercept_ci": [a - Z95 * se_a, a + Z95 * se_a],
            "slope_ci": [b - Z95 * se_b, b + Z95 * se_b],
            "log_likelihood": ll, "converged": converged, "iterations": _,
            "n": len(pairs)}


def compute(pairs):
    r = fit(pairs)
    return {"schema": SCHEMA, **{k: (round(v, 12) if isinstance(v, float) else
            [round(x, 12) for x in v] if isinstance(v, list) else v)
            for k, v in r.items()}}


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON/JSONL file, or '-' for stdin")
    ap.add_argument("--json", action="store_true")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8-sig")
        result = compute(ingest(text))
    except (InputError, OSError) as e:
        print(f"cal_slope_cli: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"calibration slope={result['slope']} intercept={result['intercept']} "
              f"converged={result['converged']} n={result['n']}")
        print(f"slope 95% CI [{result['slope_ci'][0]}, {result['slope_ci'][1]}] "
              f"intercept 95% CI [{result['intercept_ci'][0]}, {result['intercept_ci'][1]}]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
