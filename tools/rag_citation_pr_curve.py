#!/usr/bin/env python3
"""RAG citation faithfulness precision-recall curve — CSV -> HTML SVGs.

Wave 253 (wt4_cua_grounding_v2). Pure-Python stdlib CLI: reads synthetic
claim-level citation-support CSV (model,claim_id,score,label) and
renders, per model, a precision-recall curve SVG (x = recall,
y = precision) with trapezoidal PR-AUC inside a standalone accessible
dark-theme zero-CDN HTML report.

Laws:
  1. CSV header must declare model,claim_id,score,label (order-free);
     every row has exactly those four fields.
  2. Rows sort by (model, -score, claim_id); equal scores MERGE into a
     single threshold point (ties -> claim_id ascending).
  3. score is a float in [0, 1] (NaN out); label is one of
     {supported, unsupported}; claim_id is unique per model.
  4. CURVE law: points = [[0.0, 1.0]] + threshold points, where each
     threshold point is [recall = TP/P (0.0 when P = 0), precision =
     runTP/runK]; AUC = trapezoidal area over the point list (recall is
     monotone by construction). Zero positives -> AUC 0.0.
  5. Worst model = MIN AUC (ties -> id-sorted first); verdict PASS when
     worst AUC >= ``--min-auc`` (default 0.60, inclusive, 1e-12
     tolerance); rc 3 FAIL, rc 4 with --fail-on-verdict, rc 2 invalid
     input (RccError).
  6. Deterministic hash envelope: per-model ``svg_sha256`` (12-hex
     prefix in the figcaption) + document ``html_sha256``.
  7. A11y: per-SVG ``role="img"`` + ``<title>``/``<desc>`` via
     aria-labelledby; figure/figcaption per model; quarter gridlines;
     1dp SVG geometry; zero script/link/img tags and zero ``url(``;
     no adult refs (strict L2/L3 air-gap).

Grounding (search_hub web, 2026-12-22): RAG citation faithfulness /
claim-level support and PR-curve AUC conventions — live URLs cited in
the wave report.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import sys

SCHEMA = "l3-portfolio/rag-citation-pr-curve/v1"
PREFIX = "rcc"
DEFAULT_NAME = "rag-citation-precision-recall"
DEFAULT_MIN_AUC = 0.60

RC_PASS = 0
RC_INVALID = 2
RC_FAIL = 3
RC_FAIL_FLAG = 4

FIELDS = ("model", "claim_id", "score", "label")
LABELS = ("supported", "unsupported")

PLOT_L, PLOT_R, PLOT_T, PLOT_B = 48.0, 456.0, 24.0, 312.0
GRID = (0.0, 0.25, 0.5, 0.75, 1.0)


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def x_of(recall: float) -> float:
    return PLOT_L + recall * (PLOT_R - PLOT_L)


def y_of(precision: float) -> float:
    return PLOT_B - precision * (PLOT_B - PLOT_T)


class RccError(Exception):
    """Invalid input. Carries a stable machine code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__("%s: %s" % (PREFIX, message))
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return "%s: %s" % (self.code, self.message)


def parse_csv(text: str) -> dict:
    """Parse + validate the input CSV. Raises RccError on violations."""
    reader = csv.DictReader(io.StringIO(text))
    fields = reader.fieldnames
    if not fields:
        raise RccError("bad_csv", "header row with %s required"
                                    % ",".join(FIELDS))
    if not set(FIELDS).issubset(set(fields)):
        raise RccError("bad_csv", "header must declare %s"
                                  % ",".join(sorted(FIELDS)))
    rows: list = []
    seen: set = set()
    for raw in reader:
        if (any(raw.get(k) is None for k in FIELDS)
                or raw.get(None) is not None):
            raise RccError("bad_row", "row must have exactly 4 fields: %r"
                           % (raw,))
        mid = raw["model"].strip()
        if not mid:
            raise RccError("bad_model", "model must be non-empty")
        cid = raw["claim_id"].strip()
        if not cid:
            raise RccError("bad_claim_id", "claim_id must be non-empty")
        try:
            score = float(raw["score"].strip())
        except ValueError:
            raise RccError("bad_score", "row %s: score %r is not a number"
                           % (cid, raw["score"])) from None
        if score != score or score < 0.0 or score > 1.0:
            raise RccError("bad_score", "row %s: score must be in [0, 1], "
                                        "got %r" % (cid, score))
        label = raw["label"].strip()
        if label not in LABELS:
            raise RccError("bad_label", "row %s: label %r must be one of "
                                        "%s" % (cid, label, "/".join(LABELS)))
        if (mid, cid) in seen:
            raise RccError("bad_duplicate",
                           "duplicate claim %s/%s" % (mid, cid))
        seen.add((mid, cid))
        rows.append({"model": mid, "claim_id": cid, "score": score,
                     "label": label})
    if not rows:
        raise RccError("bad_rows", "no data rows")
    return {"rows": rows}


def auc_of(points: list) -> float:
    """Trapezoidal area over an ordered point list [[recall, prec], ...]."""
    total = 0.0
    for (r1, p1), (r2, p2) in zip(points, points[1:]):
        total += (r2 - r1) * (p1 + p2) / 2.0
    return total


def compute(parsed: dict, min_auc: float) -> dict:
    """Envelope without hashes/svg shas. Models id-sorted."""
    rows = sorted(parsed["rows"],
                  key=lambda r: (r["model"], -r["score"], r["claim_id"]))
    models_env: list = []
    for mid in sorted({r["model"] for r in rows}):
        mrows = [r for r in rows if r["model"] == mid]
        pos = sum(1 for r in mrows if r["label"] == LABELS[0])
        points: list = [[0.0, 1.0]]
        run_score = None
        tp = 0
        cum_k = 0
        for r in mrows:
            if run_score is None or r["score"] != run_score:
                if cum_k:
                    points.append([(tp / pos) if pos else 0.0,
                                   tp / cum_k])
                run_score = r["score"]
            tp += r["label"] == LABELS[0]
            cum_k += 1
        if cum_k:
            points.append([(tp / pos) if pos else 0.0, tp / cum_k])
        models_env.append({
            "id": mid,
            "n_claims": len(mrows),
            "n_positives": pos,
            "n_points": len(points),
            "auc": auc_of(points),
            "points": points,
        })
    worst = min(models_env, key=lambda m: (m["auc"], m["id"]))
    return {
        "census": {"n_models": len(models_env),
                   "n_rows": len(parsed["rows"]),
                   "n_claims": len(parsed["rows"]),
                   "n_positives": sum(m["n_positives"]
                                      for m in models_env)},
        "models": models_env,
        "worst_model": {"id": worst["id"], "auc": worst["auc"]},
        "thresholds": {"min_auc": min_auc},
        "verdict": ("PASS" if worst["auc"] >= min_auc - 1e-12
                    else "FAIL"),
    }


def render_svg(menv: dict, idx: int) -> str:
    """Accessible dark-theme zero-CDN PR-curve SVG for one model."""
    pts = menv["points"]
    poly = " ".join("%.1f,%.1f" % (x_of(r), y_of(p)) for r, p in pts)
    parts = [
        '<svg viewBox="0 0 480 360" width="480" height="360" role="img" '
        'aria-labelledby="rcc-t%d rcc-d%d" '
        'xmlns="http://www.w3.org/2000/svg">' % (idx, idx),
        '<title id="rcc-t%d">%s precision-recall curve (AUC %.3f)</title>'
        % (idx, _esc(menv["id"]), menv["auc"]),
        '<desc id="rcc-d%d">Polyline through %d (recall, precision) '
        'points; x axis recall 0 to 1, y axis precision 0 to 1; '
        'trapezoidal AUC %.6f.</desc>' % (idx, len(pts), menv["auc"]),
    ]
    for g in GRID:
        parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" '
                     'stroke="#21262d"/>'
                     % (x_of(g), PLOT_T, x_of(g), PLOT_B))
        parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" '
                     'stroke="#21262d"/>'
                     % (PLOT_L, y_of(g), PLOT_R, y_of(g)))
    parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" '
                 'fill="none" stroke="#30363d"/>'
                 % (PLOT_L, PLOT_T, PLOT_R - PLOT_L, PLOT_B - PLOT_T))
    for g in GRID:
        parts.append('<text x="%.1f" y="330" text-anchor="middle" '
                     'font-size="11" fill="#8b949e">%.2f</text>'
                     % (x_of(g), g))
        parts.append('<text x="42" y="%.1f" text-anchor="end" '
                     'font-size="11" fill="#8b949e">%.2f</text>'
                     % (y_of(g) + 4, g))
    parts.append('<text x="252" y="352" text-anchor="middle" '
                 'font-size="12" fill="#8b949e">recall</text>')
    parts.append('<text x="14" y="168" text-anchor="middle" '
                 'font-size="12" fill="#8b949e" transform="rotate(-90 '
                 '14 168)">precision</text>')
    parts.append('<polyline points="%s" fill="none" stroke="#58a6ff" '
                 'stroke-width="2"/>' % poly)
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_html(env: dict, svgs: list) -> str:
    """Standalone accessible dark-theme HTML (zero script/link/img)."""
    census = env["census"]
    worst = env["worst_model"]
    lim = env["thresholds"]["min_auc"]
    vclass = "#3fb950" if env["verdict"] == "PASS" else "#f0883e"
    parts = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        "<title>%s — RAG citation precision-recall</title>"
        % _esc(env["benchmark"]),
        "<style>body{background:#0d1117;color:#c9d1d9;"
        "font-family:system-ui,sans-serif;margin:24px}"
        "figure{margin:20px 0}"
        "figcaption{color:#8b949e;font-size:13px;margin-top:6px}"
        "footer{color:#8b949e;font-size:12px;border-top:1px solid "
        "#21262d;margin-top:24px;padding-top:12px}"
        "h1{font-size:20px;color:#e6e6e6}p{font-size:14px}</style>",
        "</head><body>",
        "<h1>%s</h1>" % _esc(env["benchmark"]),
        "<p>RAG citation faithfulness: claim-level support precision-recall "
        "curves for %d models (%d claims, %d supported; synthetic CSV "
        "fixture)</p>" % (census["n_models"], census["n_claims"],
                          census["n_positives"]),
        '<p>gate: worst model AUC %.3f (%s) &gt;= min %.2f — '
        '<strong style="color:%s">VERDICT: %s</strong></p>'
        % (worst["auc"], _esc(worst["id"]), lim, vclass, env["verdict"]),
        "<section>",
    ]
    for i, menv in enumerate(env["models"]):
        parts.append("<figure>")
        parts.append(svgs[i])
        parts.append("<figcaption>%s — AUC %.3f · %d claims · %d "
                     "supported · svg sha256 %s</figcaption>"
                     % (_esc(menv["id"]), menv["auc"], menv["n_claims"],
                        menv["n_positives"], menv["svg_sha256"][:12]))
        parts.append("</figure>")
    parts += [
        "</section>",
        "<footer>rcc envelope: schema %s · html sha256 in the --json "
        "envelope</footer>" % SCHEMA,
        "</body></html>",
    ]
    return "\n".join(parts) + "\n"


def run(text: str, name: str | None = None,
        min_auc: float | None = None) -> tuple:
    """(env, html) for one CSV text. Raises RccError on violations."""
    parsed = parse_csv(text)
    if min_auc is None:
        ma = DEFAULT_MIN_AUC
    else:
        try:
            ma = float(min_auc)
        except (TypeError, ValueError):
            raise RccError("bad_min_auc",
                           "min_auc must be a number, got %r"
                           % (min_auc,)) from None
        if ma != ma or ma < 0.0 or ma > 1.0:
            raise RccError("bad_min_auc",
                           "min_auc must be in [0, 1], got %r"
                           % (min_auc,))
    nm = DEFAULT_NAME if name is None else name
    if not str(nm).strip():
        raise RccError("bad_name", "benchmark name must be non-empty")
    env = compute(parsed, ma)
    env["schema"] = SCHEMA
    env["prefix"] = PREFIX
    env["benchmark"] = nm
    svgs = []
    for i, menv in enumerate(env["models"]):
        svg = render_svg(menv, i)
        menv["svg_sha256"] = hashlib.sha256(svg.encode("utf-8")).hexdigest()
        svgs.append(svg)
    doc = render_html(env, svgs)
    env["html_sha256"] = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    return env, doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="RAG citation faithfulness precision-recall curve "
                    "(CSV -> HTML SVGs with PR-AUC).")
    ap.add_argument("csv_path", help="input claim-level support CSV")
    ap.add_argument("--min-auc", type=float, default=None,
                    help="worst-model AUC gate (default %.2f)"
                         % DEFAULT_MIN_AUC)
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of 3 on FAIL")
    ap.add_argument("--name", default=None, help="benchmark name override")
    ap.add_argument("--out", default=None, help="write the HTML here")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON instead of the HTML")
    a = ap.parse_args(argv)
    try:
        with open(a.csv_path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        print("%s: cannot read %s" % (PREFIX, a.csv_path), file=sys.stderr)
        return RC_INVALID
    try:
        env, doc = run(text, name=a.name, min_auc=a.min_auc)
    except RccError as exc:
        print(exc, file=sys.stderr)
        return RC_INVALID
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(doc)
    if a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    else:
        print(doc)
    if env["verdict"] == "FAIL":
        return RC_FAIL_FLAG if a.fail_on_verdict else RC_FAIL
    return RC_PASS


if __name__ == "__main__":
    sys.exit(main())