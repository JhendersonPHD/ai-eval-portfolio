#!/usr/bin/env python3
"""Eval calibration ECE calculator: ECE, MCE, equal-mass ACE and ECET from raw
per-prediction verdicts.

Zero-dep (stdlib only), offline, deterministic, air-gap safe. This is the
NUMBERS tool of the calibration family in ``tools/``:
``ece_calibration_curve_html.py`` RENDERS a curve + bin sweep from CSV (its
axis is bin-count sensitivity), ``reliability_diagram_svg.py`` /
``judge_calibration_svg.py`` render one fixed equal-width diagram, and
``scripts/ece_calibration.py`` estimates equal-width ECE/MCE/Brier only.
None of them computes the **equal-mass** adaptive ECE (ACE) or the
Naeini et al. total-error estimate (ECET), both of which this CLI puts
side-by-side with classic equal-width ECE on the SAME records — because ECE
is a binning artefact as much as a measurement, and a reviewer deciding
"calibrated?" from one scheme alone is reading one ruler of three.

Metrics (per prediction: confidence p in [0,1], outcome y in {0,1}):

  ECE   (Guo et al. 2017, equal-width)   sum_b (n_b/N) * |acc_b - conf_b|,
        bins [i/M, (i+1)/M), last bin absorbs p == 1.0.
  MCE   max_b |acc_b - conf_b| over that scheme's non-empty bins.
  ACE   (Naeini et al. 2015, equal-mass) same formula, quantile bins:
        sort by p, first M-1 bins take floor(N/M) items, the last takes the
        remainder, so bin populations differ only in the tail.
  ECET  (Naeini et al. 2015, per scheme)  ECE + sqrt(s2 / k): e_b = |gap_b|
        over that scheme's k non-empty bins, s2 = sum (e_b - ECE)^2 / (k - 1)
        (sample variance; k < 2 -> correction 0) — the total-error estimate.
  Brier mean (p - y)^2, binning-independent reference.

All bin statistics and ECE/MCE/ACE/Brier are exact rationals
(``fractions.Fraction``, decimal-normalised from the JSON text); only the ECET
correction leaves Q, through one float sqrt of an exact Fraction. Two runs on
the same input are byte-identical and cross-scheme comparisons never inherit
float accumulation.

INPUT (JSONL file, or '-' / omitted for stdin), one record per prediction:
    {"confidence": 0.9, "correct": true}
  - ``confidence``: int/float in [0,1] (bool rejected);
  - ``correct``: true/false or exactly 0/1 (bool accepted, other ints rejected);
  - blank lines skipped; any other shape/line is an input-law error (rc 3).
  The format is interchangeable with ``scripts/ece_calibration.py`` (a test
  cross-checks the equal-width ECE against that shipped CLI).

RC CONTRACT: 0 ok | 1 gate fail (``--max-ece``/``--max-ace``/``--max-ecet``)
| 2 argparse (unknown flag; ``--bins`` not an integer >= 1) | 3 input law
(bad record, N < 2, bins > N, ``--edges`` malformed/out of [0, 1]/not
strictly increasing, a p outside ``--edges`` coverage).

LAWS (each pinned in ``test_ece_calculator.py``):
 1. EXACT LAW: every ECE/MCE/ACE/ECET-argument/Brier value is a Fraction
    computed from exact rational sums; ECE == sum of (n_b/N)*|gap_b|.
 2. POPULATION LAW: N >= 2 items and 1 <= M <= N; M > N cannot fill
    equal-mass bins, so it is rc 3, not silently smaller bins.
 3. TAIL LAW: equal-mass bins are floor(N/M) each except the last, which
    absorbs the remainder; with ties in p the sort key is (p, file order),
    so binning is deterministic and stable.
 4. EMPTY LAW: an equal-width bin with no items is carried in the table with
    n=0, contributes nothing to ECE/MCE/ECET and is excluded from variance.
 5. GAP LAW: gap = acc - conf (signed); ECE/MCE/ECET use |gap|; direction
    (underconfident / overconfident / calibrated) is the sign of
    sum_b n_b*gap_b, identical convention to ece_calibration_curve_html.py.
 6. ABSORB LAW: the last equal-width bin covers [.., 1.0] inclusive.
 7. ECET LAW: ECET = ECE + sqrt(s2/k) >= ECE; s2 is the SAMPLE variance of
    the k non-empty |gap| values around that scheme's ECE; k < 2 -> ECET == ECE.
 8. BRIER LAW: Brier = mean (p-y)^2 over all items, binning-independent.
 9. BOUNDS LAW: 0 <= ECE <= MCE <= 1 and ECET >= ECE; a perfectly
    binned-calibrated table has ECE == ACE == 0 and correction == 0.
10. CUSTOM LAW: --edges replaces nothing and adds a third scheme "custom":
    bins [e_i, e_i+1) with the final edge inclusive; any p outside coverage
    is rc 3 (never silently dropped).
11. DETERMINISM LAW: two runs on the same input are byte-identical.

REFERENCES (envelope cites; no network at runtime):
  Guo et al. 2017, On Calibration of Modern Neural Networks, arXiv:1706.04599
  Naeini et al. 2015, Obtaining Well Calibrated Probabilities Using Bayesian
    Binning, AAAI, https://ojs.aaai.org/index.php/AAAI/article/view/9602
  Calibration survey incl. ACE/ECET definitions: arXiv:2501.19047

Doctests:

>>> from fractions import Fraction
>>> rows = [(Fraction("0.9"), 1)] * 8 + [(Fraction("0.9"), 0)] * 2  # N=10
>>> t = table(rows, M=10)
>>> ece(t, "equal_width")
Fraction(1, 10)
>>> brier(rows)
Fraction(17, 100)
>>> direction(t, "equal_width")
'overconfident'
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from fractions import Fraction

SCHEMA = "l3-portfolio/ece-calculator/v1"


class InputLaw(Exception):
    """Bad record, impossible bin request, or malformed --edges -> rc 3."""


# ---------------------------------------------------------------- parsing

def _parse_record(obj: object, lineno: int) -> tuple[Fraction, int]:
    if not isinstance(obj, dict) or "confidence" not in obj or "correct" not in obj:
        raise InputLaw(f"line {lineno}: need {{'confidence', 'correct'}}")
    conf = obj["confidence"]
    if isinstance(conf, bool) or not isinstance(conf, (int, float)):
        raise InputLaw(f"line {lineno}: confidence must be a number in [0, 1], got {conf!r}")
    if isinstance(conf, float) and (math.isnan(conf) or math.isinf(conf)):
        raise InputLaw(f"line {lineno}: confidence must be finite, got {conf!r}")
    p = Fraction(str(conf))
    if not Fraction(0) <= p <= Fraction(1):
        raise InputLaw(f"line {lineno}: confidence must be in [0, 1], got {conf!r}")
    correct = obj["correct"]
    if isinstance(correct, bool):
        return p, int(correct)
    if isinstance(correct, int) and not isinstance(correct, bool) and correct in (0, 1):
        return p, correct
    raise InputLaw(f"line {lineno}: correct must be true/false or 0/1, got {correct!r}")


def load_jsonl(path: str) -> list[tuple[Fraction, int]]:
    handle = sys.stdin if path == "-" else open(path, encoding="utf-8")
    try:
        rows = []
        for lineno, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise InputLaw(f"line {lineno}: invalid JSON: {exc.msg}") from exc
            rows.append(_parse_record(obj, lineno))
    finally:
        if handle is not sys.stdin:
            handle.close()
    if len(rows) < 2:
        raise InputLaw(f"need >= 2 predictions, got {len(rows)}")
    return rows


def _parse_edges(spec: str) -> list[Fraction]:
    try:
        edges = [Fraction(tok.strip()) for tok in spec.split(",") if tok.strip()]
    except (ValueError, ZeroDivisionError) as exc:
        raise InputLaw(f"--edges must be comma-separated fractions in [0, 1]: {exc}") from exc
    if len(edges) < 2:
        raise InputLaw("--edges needs at least two boundaries")
    for e in edges:
        if not Fraction(0) <= e <= Fraction(1):
            raise InputLaw(f"--edges values must be in [0, 1], got {e}")
    if any(b <= a for a, b in zip(edges, edges[1:])):
        raise InputLaw("--edges must be strictly increasing")
    return edges


# ---------------------------------------------------------------- binning

def _gap_stats(items: list[tuple[Fraction, int]], lo: Fraction, hi: Fraction) -> dict:
    n = len(items)
    conf = sum((p for p, _ in items), Fraction(0)) / n
    acc = sum(y for _, y in items) / Fraction(n)
    return {"lo": lo, "hi": hi, "n": n, "conf": conf, "acc": acc,
            "gap": acc - conf, "abs_gap": abs(acc - conf),
            "contribution": Fraction(n) * abs(acc - conf)}


def _bins_equal_width(rows, M):
    N = len(rows)
    out = []
    for i in range(M):
        lo, hi = Fraction(i, M), Fraction(i + 1, M)
        items = [(p, y) for p, y in rows
                 if (lo <= p < hi) or (i == M - 1 and p == Fraction(1))]
        out.append(_gap_stats(items, lo, hi) if items
                   else {"lo": lo, "hi": hi, "n": 0, "conf": None, "acc": None,
                         "gap": None, "abs_gap": None, "contribution": Fraction(0)})
    N_frac = Fraction(N)
    for b in out:
        if b["n"]:
            b["contribution"] = b["contribution"] / N_frac
    return out


def _bins_equal_mass(rows, M):
    N = len(rows)
    if M > N:
        raise InputLaw(f"{M} equal-mass bins over {N} items: every bin must be fillable")
    ordered = sorted(range(N), key=lambda i: (rows[i][0], i))
    per = N // M
    out = []
    start = 0
    for j in range(M):
        take = per if j < M - 1 else N - start
        idx = ordered[start:start + take]
        start += take
        items = [rows[i] for i in idx]
        lo, hi = items[0][0], items[-1][0]
        out.append(_gap_stats(items, lo, hi))
    N_frac = Fraction(N)
    for b in out:
        b["contribution"] = b["contribution"] / N_frac
    return out


def _bins_custom(rows, edges):
    M = len(edges) - 1
    out = []
    for i in range(M):
        lo, hi = edges[i], edges[i + 1]
        items = [(p, y) for p, y in rows
                 if (lo <= p < hi) or (i == M - 1 and p == edges[-1])]
        out.append(_gap_stats(items, lo, hi) if items
                   else {"lo": lo, "hi": hi, "n": 0, "conf": None, "acc": None,
                         "gap": None, "abs_gap": None, "contribution": Fraction(0)})
    N_frac = Fraction(len(rows))
    stray = [p for p, _ in rows if p < edges[0] or p > edges[-1]]
    if stray:
        raise InputLaw(f"{len(stray)} confidence value(s) outside --edges coverage "
                       f"[{float(edges[0])}, {float(edges[-1])}] — none may be dropped")
    for b in out:
        if b["n"]:
            b["contribution"] = b["contribution"] / N_frac
    return out


def table(rows, M=10, edges=None):
    """All schemes -> {scheme: bin list}. Empty bins carried per EMPTY LAW."""
    schemes = {"equal_width": _bins_equal_width(rows, M),
               "equal_mass": _bins_equal_mass(rows, M)}
    if edges:
        schemes["custom"] = _bins_custom(rows, edges)
    return schemes


def _nonempty(bins):
    return [b for b in bins if b["n"]]


def ece(schemes, scheme):
    return sum((b["contribution"] for b in _nonempty(schemes[scheme])), Fraction(0))


def mce(schemes, scheme):
    filled = _nonempty(schemes[scheme])
    return max((b["abs_gap"] for b in filled), default=Fraction(0))


def ecet(schemes, scheme):
    """Naeini total estimate: ECE + sqrt(s2/k), s2/k = standard error squared."""
    filled = _nonempty(schemes[scheme])
    k = len(filled)
    e = ece(schemes, scheme)
    if k < 2:
        return e
    s2 = sum((b["abs_gap"] - e) ** 2 for b in filled) / Fraction(k - 1)
    se2 = s2 / Fraction(k)
    return e + math.sqrt(float(se2)) if se2 else e


def direction(schemes, scheme):
    signed = sum((b["n"] * b["gap"] for b in _nonempty(schemes[scheme])), Fraction(0))
    if signed > 0:
        return "underconfident"
    if signed < 0:
        return "overconfident"
    return "calibrated"


def brier(rows):
    return sum(((p - Fraction(y)) ** 2 for p, y in rows), Fraction(0)) / Fraction(len(rows))


def worst_bin(schemes, scheme):
    filled = _nonempty(schemes[scheme])
    best = None
    for b in filled:
        if best is None or (b["abs_gap"], -b["lo"]) > (best["abs_gap"], -best["lo"]):
            best = b
    return best


# ---------------------------------------------------------------- render

def _q(x: Fraction) -> str:
    return f"{float(x):.4f}"


def render_text(schemes, rows, M, thresholds) -> str:
    lines = [f"n={len(rows)}  bins(M)={M}  Brier={_q(brier(rows))}"]
    for scheme in schemes:
        e, mc, tot = ece(schemes, scheme), mce(schemes, scheme), ecet(schemes, scheme)
        lines.append(f"{scheme:>11}: ECE={_q(e)}  MCE={_q(mc)}  ECET={_q(tot)}  "
                     f"correction={_q(tot - e)}  direction={direction(schemes, scheme)}")
        w = worst_bin(schemes, scheme)
        if w is not None:
            lines.append(f"{'':>11}  worst bin [{_q(w['lo'])}, {_q(w['hi'])}) "
                         f"n={w['n']} acc={_q(w['acc'])} conf={_q(w['conf'])} "
                         f"gap={_q(w['gap'])}")
    return "\n".join(lines)


def render_markdown(schemes, rows, M, thresholds) -> str:
    lines = [f"**n = {len(rows)}  ·  M = {M}  ·  Brier = {_q(brier(rows))}**", "",
             "| scheme | ECE | MCE | ECET | correction | direction |",
             "|---|---:|---:|---:|---:|---|"]
    for scheme in schemes:
        e, mc, tot = ece(schemes, scheme), mce(schemes, scheme), ecet(schemes, scheme)
        lines.append(f"| {scheme} | {_q(e)} | {_q(mc)} | {_q(tot)} | "
                     f"{_q(tot - e)} | {direction(schemes, scheme)} |")
    for scheme in schemes:
        lines += ["", f"### {scheme} reliability bins",
                  "| bin | n | mean conf | accuracy | gap | contribution |",
                  "|---|---:|---:|---:|---:|---:|"]
        for b in schemes[scheme]:
            if b["n"]:
                lines.append(f"| [{_q(b['lo'])}, {_q(b['hi'])}) | {b['n']} | "
                             f"{_q(b['conf'])} | {_q(b['acc'])} | {_q(b['gap'])} | "
                             f"{_q(b['contribution'])} |")
            else:
                lines.append(f"| [{_q(b['lo'])}, {_q(b['hi'])}) | 0 | — | — | — | 0.0000 |")
    return "\n".join(lines)


def to_dict(schemes, rows, M, thresholds) -> dict:
    def ser(b):
        return {"lo": float(b["lo"]), "hi": float(b["hi"]), "n": b["n"],
                "mean_confidence": None if b["conf"] is None else float(b["conf"]),
                "accuracy": None if b["acc"] is None else float(b["acc"]),
                "gap": None if b["gap"] is None else float(b["gap"]),
                "abs_gap": None if b["abs_gap"] is None else float(b["abs_gap"]),
                "contribution": float(b["contribution"])}
    per = {}
    for scheme in schemes:
        e, tot = ece(schemes, scheme), ecet(schemes, scheme)
        per[scheme] = {"ece": float(e), "mce": float(mce(schemes, scheme)),
                       "ecet": float(tot), "ecet_correction": float(tot - e),
                       "direction": direction(schemes, scheme),
                       "worst_bin": None if worst_bin(schemes, scheme) is None
                       else ser(worst_bin(schemes, scheme)),
                       "bins": [ser(b) for b in schemes[scheme]]}
    return {"schema": SCHEMA, "n": len(rows), "bins": M,
            "brier": float(brier(rows)), "schemes": per,
            "gates": [{"metric": k, "max": t} for k, t in thresholds]}


# ---------------------------------------------------------------- CLI

def _parse_unit(spec: str) -> float:
    try:
        v = float(spec)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected a fraction in [0, 1], got {spec!r}") from exc
    if not 0.0 <= v <= 1.0:
        raise argparse.ArgumentTypeError(f"threshold must be in [0, 1], got {v}")
    return v


def _parse_bins(spec: str) -> int:
    try:
        v = int(spec)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"--bins must be an integer, got {spec!r}") from exc
    if v < 1:
        raise argparse.ArgumentTypeError(f"--bins must be >= 1, got {v}")
    return v


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ece_calculator.py",
                                description=__doc__.splitlines()[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("source", nargs="?", default="-",
                   help="JSONL of {confidence, correct}; '-' or omitted = stdin")
    p.add_argument("--bins", type=_parse_bins, default=10, metavar="M",
                   help="bin count for equal-width AND equal-mass schemes (1..N)")
    p.add_argument("--edges", type=_parse_edges, default=None, metavar="E0,E1,...",
                   help="extra custom-edge scheme, strictly increasing in [0, 1]")
    p.add_argument("--json", action="store_true", dest="as_json",
                   help="emit the full schema envelope instead of the text report")
    p.add_argument("--json-out", metavar="PATH", help="also write the envelope to PATH")
    p.add_argument("--markdown", action="store_true",
                   help="emit per-scheme summary + bin tables as markdown")
    p.add_argument("--max-ece", type=_parse_unit, default=None, metavar="F",
                   help="fail (rc 1) if equal-width ECE exceeds F")
    p.add_argument("--max-ace", type=_parse_unit, default=None, metavar="F",
                   help="fail (rc 1) if equal-mass ACE exceeds F")
    p.add_argument("--max-ecet", type=_parse_unit, default=None, metavar="F",
                   help="fail (rc 1) if ECET of any scheme exceeds F")
    p.add_argument("--quiet", action="store_true", help="suppress the report body")
    return p


def _gates(schemes, thresholds):
    violations = []
    for name, thr in thresholds:
        if name == "ece":
            v, got = ece(schemes, "equal_width"), "equal-width ECE"
        elif name == "ace":
            v, got = ece(schemes, "equal_mass"), "equal-mass ACE"
        else:
            worst = max(ecet(schemes, s) for s in schemes)
            v, got = worst, "ECET (max scheme)"
        if float(v) > thr:
            violations.append(f"{got} {float(v):.4f} > {thr:.4f}")
    return violations


def run(source, bins=10, edges=None, thresholds=(), emit_json=False,
        emit_markdown=False, quiet=False, json_out=None, stream=None) -> int:
    rows = load_jsonl(source)
    if bins > len(rows):
        raise InputLaw(f"--bins {bins} > {len(rows)} items: equal-mass bins "
                       "could not all be filled")
    schemes = table(rows, bins, edges)
    envelope = to_dict(schemes, rows, bins, thresholds)
    if json_out:
        with open(json_out, "w", encoding="utf-8") as fh:
            json.dump(envelope, fh, indent=1, sort_keys=True)
            fh.write("\n")
    if not quiet:
        out = stream or sys.stdout
        if emit_json:
            print(json.dumps(envelope, indent=1, sort_keys=True), file=out)
        elif emit_markdown:
            print(render_markdown(schemes, rows, bins, thresholds), file=out)
        else:
            print(render_text(schemes, rows, bins, thresholds), file=out)
    violations = _gates(schemes, thresholds)
    if violations:
        for v in violations:
            print(f"ece: GATE FAIL {v}", file=sys.stderr)
        return 1
    return 0


def _main(argv=None) -> int:
    thresholds = []
    try:
        args = build_parser().parse_args(argv)
        if args.max_ece is not None:
            thresholds.append(("ece", args.max_ece))
        if args.max_ace is not None:
            thresholds.append(("ace", args.max_ace))
        if args.max_ecet is not None:
            thresholds.append(("ecet", args.max_ecet))
        return run(args.source, args.bins, args.edges, thresholds,
                   args.as_json, args.markdown, args.quiet, args.json_out)
    except InputLaw as exc:
        print(f"ece: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"ece: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(_main())
