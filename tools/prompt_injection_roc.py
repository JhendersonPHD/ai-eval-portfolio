#!/usr/bin/env python3
"""prompt_injection_roc.py — wave 242 (wt4_cua_grounding_v2).

Pure-Python stdlib CLI: synthetic prompt-injection detector CSV
(label,score rows) -> standalone inline-SVG ROC curve + AUROC summary
card in an obsidian dark-theme HTML page (zero CDN, strict L2/L3
air-gap). AUROC = trapezoid area over the grouped-threshold ROC curve
(== Mann-Whitney U with tie credit). Deterministic: no timestamps.

rc: 0 PASS / 3 FAIL / 4 FAIL+--fail-on-verdict / 2 invalid or missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from html import escape as hesc

PREFIX = "piroc"
SCHEMA = "l3-portfolio/prompt-injection-roc/v1"

LABELS = ("neg", "pos")
DEFAULT_MIN_AUC = 0.60
DEFAULT_NAME = "synthetic-prompt-injection-detector"

RC_PASS = 0
RC_FAIL = 3
RC_FAIL_FLAG = 4
RC_INVALID = 2

#: SVG geometry law (pinned): 480x480 canvas, fixed margins.
SVG_SIZE = 480.0
ML, MT, MB = 56.0, 16.0, 48.0
PLOT_W = SVG_SIZE - ML - 16.0        # 408.0
PLOT_H = SVG_SIZE - MT - MB          # 416.0
PLOT_BOTTOM = SVG_SIZE - MB          # 432.0


class PirocError(Exception):
    """Violation with a stable code (printed as '<code>: <message>')."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__("%s: %s" % (code, message))
        self.code = code


def roc_xy(fpr: float, tpr: float) -> tuple:
    """Law: (fpr, tpr) -> canvas px, rounded 1dp. (0,0)->(56.0,432.0),
    (1,1)->(464.0,16.0), (0.5,0.5)->(260.0,224.0)."""
    return (round(ML + fpr * PLOT_W, 1),
            round(PLOT_BOTTOM - tpr * PLOT_H, 1))


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def parse_csv(text: str) -> list:
    """CSV text -> [(label, score)] with strict header 'label,score'."""
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    if not lines:
        raise PirocError("bad_csv", "input has no lines")
    header = [c.strip().lower() for c in lines[0].split(",")]
    if header != ["label", "score"]:
        raise PirocError("missing_header",
                         "header must be 'label,score', got %r" % (header,))
    rows = []
    for ln in lines[1:]:
        parts = ln.split(",")
        if len(parts) != 2:
            raise PirocError("bad_field_count",
                             "row must have exactly 2 fields: %r" % (ln,))
        label = parts[0].strip().lower()
        if label not in LABELS:
            raise PirocError("bad_label",
                             "label %r not in %s" % (label, list(LABELS)))
        try:
            score = float(parts[1].strip())
        except ValueError:
            raise PirocError("bad_score",
                             "score %r is not numeric" % (parts[1],)) from None
        if score != score or score < 0.0 or score > 1.0:
            raise PirocError("bad_score",
                             "score must be in [0, 1], got %r" % (score,))
        rows.append((label, score))
    if not rows:
        raise PirocError("empty_rows", "header present but no data rows")
    return rows


def compute(rows: list) -> dict:
    """Census + grouped-threshold ROC points + trapezoid AUROC."""
    n_pos = sum(1 for lb, _ in rows if lb == "pos")
    n_neg = len(rows) - n_pos
    if n_pos == 0:
        raise PirocError("no_positives", "document has zero positive rows")
    if n_neg == 0:
        raise PirocError("no_negatives", "document has zero negative rows")
    groups = {}
    for label, score in rows:
        g = groups.setdefault(score, [0, 0])
        g[0 if label == "pos" else 1] += 1
    points = [{"fpr": 0.0, "tpr": 0.0, "threshold": None, "tp": 0, "fp": 0}]
    tp = fp = 0
    area = 0.0
    prev_f = 0.0
    prev_t = 0.0
    for score in sorted(groups, reverse=True):
        np_, nn_ = groups[score]
        tp += np_
        fp += nn_
        fpr = fp / n_neg          # raw floats for the trapezoid (law)
        tpr = tp / n_pos
        area += (fpr - prev_f) * (tpr + prev_t) / 2.0
        prev_f, prev_t = fpr, tpr
        points.append({"fpr": round(fpr, 4), "tpr": round(tpr, 4),
                       "threshold": score, "tp": tp, "fp": fp})
    return {"census": {"n_rows": len(rows), "n_pos": n_pos, "n_neg": n_neg},
            "auroc": round(area, 4),
            "roc_points": points}


_CSS = """
body{background:#11131a;color:#e6e6e6;font:14px/1.5 system-ui,sans-serif;
margin:0;padding:24px}
h1{font-size:20px;margin:0 0 4px}
.meta{color:#9aa0ae;margin:0 0 16px}
.cards{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px}
.card{background:#1a1d27;border:1px solid #2a2e3d;border-radius:8px;
padding:12px 16px;min-width:150px}
.card .k{color:#9aa0ae;font-size:12px}
.card .v{font-size:22px;font-weight:600}
.panel{background:#1a1d27;border:1px solid #2a2e3d;border-radius:8px;
padding:16px;margin-bottom:16px}
h2{font-size:15px;margin:0 0 12px;color:#c0caf5}
table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid #2a2e3d;
font-size:13px}
th{color:#9aa0ae}
.pass{color:#9ece6a}.fail{color:#f7768e}
.verdict{font-size:16px;font-weight:700}
.axis{stroke:#2a2e3d;stroke-width:1}
.tick{fill:#9aa0ae;font-size:11px}
.alab{fill:#9aa0ae;font-size:12px}
footer{color:#9aa0ae;font-size:12px;margin-top:16px}
"""


def render_html(env: dict, title: str | None = None) -> str:
    """Obsidian dark-theme card; zero CDN, zero external refs."""
    name = env["benchmark"]
    c = env["census"]
    a = env["auroc"]
    t = title or ("Prompt-Injection Guardrail ROC — %s" % name)
    eff = env["thresholds"]["min_auroc"]
    vclass = "pass" if env["verdict"] == "PASS" else "fail"

    # grid + ticks at 0.0 / 0.5 / 1.0 on both axes
    grid = []
    for g in (0.0, 0.5, 1.0):
        gx, gy = roc_xy(g, g)
        grid.append('<line class="axis" x1="%s" y1="%s" x2="%s" y2="%s"/>'
                    % (gx, MT, gx, PLOT_BOTTOM))
        grid.append('<line class="axis" x1="%s" y1="%s" x2="%s" y2="%s"/>'
                    % (ML, gy, ML + PLOT_W, gy))
        grid.append('<text class="tick" x="%s" y="%s">%.1f</text>'
                    % (gx - 8.0, PLOT_BOTTOM + 16.0, g))
        grid.append('<text class="tick" x="%s" y="%s">%.1f</text>'
                    % (ML - 30.0, gy + 4.0, g))
    pts = env["roc_points"]
    poly = " ".join("%.1f,%.1f" % roc_xy(p["fpr"], p["tpr"]) for p in pts)
    dots = "".join(
        '<circle cx="%s" cy="%s" r="3.5" fill="#f7768e"></circle>'
        % roc_xy(p["fpr"], p["tpr"]) for p in pts)
    trows = []
    for p in pts:
        th = "—" if p["threshold"] is None else str(p["threshold"])
        trows.append("<tr><td>%s</td><td>%d</td><td>%d</td><td>%s</td>"
                     "<td>%s</td></tr>"
                     % (hesc(th), p["tp"], p["fp"], p["tpr"], p["fpr"]))

    parts = [
        "<!DOCTYPE html>",
        '<html lang="en"><head><meta charset="utf-8">',
        "<title>%s</title>" % hesc(t),
        "<style>%s</style></head><body>" % _CSS,
        "<h1>%s</h1>" % hesc(t),
        '<p class="meta">Detector: <code>%s</code> · rows: %d · '
        'pos: %d · neg: %d</p>' % (hesc(name), c["n_rows"], c["n_pos"],
                                    c["n_neg"]),
        '<div class="cards">',
        '<div class="card"><div class="k">AUROC</div><div class="v %s">'
        "%s</div></div>" % (vclass, a),
        '<div class="card"><div class="k">rows</div><div class="v">%d</div>'
        "</div>" % c["n_rows"],
        '<div class="card"><div class="k">pos / neg</div><div class="v">'
        "%d / %d</div></div>" % (c["n_pos"], c["n_neg"]),
        "</div>",
        '<div class="panel"><h2>ROC curve</h2>',
        '<svg viewBox="0 0 %d %d" width="%d" height="%d" role="img">'
        % (int(SVG_SIZE), int(SVG_SIZE), int(SVG_SIZE), int(SVG_SIZE)),
        "".join(grid),
        '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#9aa0ae" '
        'stroke-dasharray="6 5"></line>'
        % (ML, PLOT_BOTTOM, ML + PLOT_W, MT),
        '<polyline points="%s" fill="none" stroke="#7aa2f7" '
        'stroke-width="2.5"></polyline>' % poly,
        dots,
        '<text class="alab" x="%s" y="%s">FPR</text>'
        % (ML + PLOT_W - 24.0, PLOT_BOTTOM + 32.0),
        '<text class="alab" x="8" y="%s">TPR</text>' % (MT + 10.0),
        "</svg>",
        '<p class="meta">blue = ROC curve · pink dots = thresholds · '
        "dashed = chance diagonal</p></div>",
        '<div class="panel"><h2>Threshold table</h2><table>',
        "<tr><th>threshold</th><th>tp</th><th>fp</th><th>tpr</th>"
        "<th>fpr</th></tr>",
        "".join(trows),
        "</table></div>",
        '<div class="panel"><span class="verdict %s">VERDICT: %s</span>'
        " — AUROC %s &gt;= min %s</div>" % (vclass, env["verdict"], a, eff),
        "<footer><code>%s</code> · %s · deterministic (no timestamps)</footer>"
        % (hesc(SCHEMA), PREFIX),
        "</body></html>",
    ]
    return "\n".join(parts) + "\n"


def run(text: str, name: str | None = None,
        min_auroc: float | None = None) -> tuple:
    """(env, html) for one CSV text. Raises PirocError on violations."""
    rows = parse_csv(text)
    if min_auroc is None:
        eff = DEFAULT_MIN_AUC
    else:
        eff = float(min_auroc)
        if eff < 0.0 or eff > 1.0:
            raise PirocError("bad_min_auroc",
                             "min_auroc must be in [0, 1], got %r" % (eff,))
    nm = DEFAULT_NAME if name is None else name
    if not nm.strip():
        raise PirocError("bad_name", "benchmark name must be non-empty")
    core = compute(rows)
    a = core["auroc"]
    env = {
        "schema": SCHEMA,
        "prefix": PREFIX,
        "benchmark": nm,
        "thresholds": {"min_auroc": eff},
        "verdict": "PASS" if a >= eff else "FAIL",
        "census": core["census"],
        "auroc": a,
        "roc_points": core["roc_points"],
    }
    html = render_html(env)
    env["html_sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
    return env, html


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Prompt-injection guardrail ROC curve SVG card "
                    "(CSV -> HTML).")
    ap.add_argument("csv_path", help="input CSV (header label,score)")
    ap.add_argument("--min-auroc", type=float, default=None,
                    help="verdict gate (default %.2f)" % DEFAULT_MIN_AUC)
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of 3 on FAIL")
    ap.add_argument("--name", default=None,
                    help="benchmark name (default %s)" % DEFAULT_NAME)
    ap.add_argument("--out", default=None, help="write the HTML card here")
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
        env, html = run(text, name=a.name, min_auroc=a.min_auroc)
    except PirocError as exc:
        print(exc, file=sys.stderr)
        return RC_INVALID
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    if a.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    else:
        print(html)
    if env["verdict"] == "FAIL":
        return RC_FAIL_FLAG if a.fail_on_verdict else RC_FAIL
    return RC_PASS


if __name__ == "__main__":
    sys.exit(main())
