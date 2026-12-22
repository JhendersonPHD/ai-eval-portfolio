#!/usr/bin/env python3
"""Tool-call schema-violation breakdown heatmap — model x failure-mode matrix.

Wave 252 (wt4_cua_grounding_v2). Pure-Python stdlib CLI: reads synthetic
JSON-schema violation records (models x violation types x counts) and
renders an accessible dark-theme zero-CDN HTML heatmap matrix.

Laws:
  1. models and violation_types are id-sorted on input; the fixture
     ships shuffled models, types, and cells.
  2. Full coverage: every (model, violation_type) pair appears exactly
     once in cells; a missing or duplicated pair is a violation
     (bad_cells / bad_duplicate).
  3. counts are non-negative ints (bools, floats, NaN out -> bad_count);
     per-model calls are ints >= 1 (bad_calls).
  4. Heat shade: intensity = count / max_cell_count (0 when the matrix
     is all zero); background mixes #0d1117 toward #f85149 per channel
     (rounded). Text is #0d1117 when intensity >= 0.5, else #c9d1d9
     (readability invariant).
  5. rate = total_violations / calls per model; worst model = max
     total_violations (ties -> id-sorted first); verdict PASS when the
     worst rate <= ``--max-violation-rate`` (default 0.45, inclusive,
     1e-12 tolerance); rc 3 on FAIL, rc 4 with --fail-on-verdict,
     rc 2 invalid input (TcvError).
  6. Deterministic hash envelope: the table block carries ``table_sha256``
     (12-hex prefix printed in the footer) and the document carries
     ``html_sha256`` in the --json envelope.
  7. A11y: <caption>, th scope=col/row, every heat cell carries an
     aria-label + title with model/type/count/share; zero script/link/img
     tags and zero ``url(``; no adult refs (strict L2/L3 air-gap).

Grounding (search_hub web, 2026-12-22): tool-call schema failure
taxonomies (missing arg / type mismatch / hallucinated enum) and
accessible HTML heatmap tables — live URLs cited in the wave report.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys

SCHEMA = "l3-portfolio/tool-call-schema-violations/v1"
PREFIX = "tcv"
DEFAULT_MAX_RATE = 0.45

RC_PASS = 0
RC_INVALID = 2
RC_FAIL = 3
RC_FAIL_FLAG = 4

BG_RGB = (13, 17, 23)   # #0d1117
HOT_RGB = (248, 81, 73)  # #f85149
BG_HEX = "#0d1117"
HOT_HEX = "#f85149"
DARK_TEXT = "#0d1117"
LIGHT_TEXT = "#c9d1d9"

MODEL_KEY = "model"
TYPE_KEY = "violation_type"
COUNT_KEY = "count"
CALLS_KEY = "calls"


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _pct(v: float) -> str:
    return "%.1f%%" % (v * 100.0)


def _int(v) -> bool:
    """True when v is a real int (bools and floats excluded)."""
    return isinstance(v, int) and not isinstance(v, bool)


class TcvError(Exception):
    """Invalid input. Carries a stable machine code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__("%s: %s" % (PREFIX, message))
        self.code = code
        self.message = message

    def __str__(self) -> str:
        return "%s: %s" % (self.code, self.message)


def parse(text: str) -> dict:
    """Parse + validate the input JSON. Raises TcvError on violations."""
    try:
        doc = json.loads(text)
    except ValueError:
        raise TcvError("bad_json", "input must be a JSON object") from None
    if not isinstance(doc, dict):
        raise TcvError("bad_json", "input must be a JSON object")
    name = doc.get("name")
    if not isinstance(name, str) or not name.strip():
        raise TcvError("bad_name", "name must be a non-empty string")
    models_raw = doc.get("models")
    if not isinstance(models_raw, list) or not models_raw:
        raise TcvError("bad_models", "models must be a non-empty list")
    models: dict = {}
    for m in models_raw:
        if not isinstance(m, dict):
            raise TcvError("bad_models", "every model must be an object")
        mid = m.get("id")
        if not isinstance(mid, str) or not mid.strip():
            raise TcvError("bad_model_id",
                           "model id must be a non-empty string")
        if mid in models:
            raise TcvError("bad_model_id", "duplicate model id %r" % mid)
        calls = m.get(CALLS_KEY)
        if not _int(calls) or calls < 1:
            raise TcvError("bad_calls", "model %r: calls must be an "
                                        "integer >= 1" % mid)
        models[mid] = calls
    types_raw = doc.get("violation_types")
    if not isinstance(types_raw, list) or not types_raw:
        raise TcvError("bad_types",
                       "violation_types must be a non-empty list")
    types: list = []
    seen_t: set = set()
    for t in types_raw:
        if not isinstance(t, str) or not t.strip():
            raise TcvError("bad_types",
                           "violation types must be non-empty strings")
        if t in seen_t:
            raise TcvError("bad_types", "duplicate violation type %r" % t)
        seen_t.add(t)
        types.append(t)
    cells_raw = doc.get("cells")
    if not isinstance(cells_raw, list) or not cells_raw:
        raise TcvError("bad_cells", "cells must be a non-empty list")
    cells: dict = {}
    for c in cells_raw:
        if not isinstance(c, dict):
            raise TcvError("bad_cell", "every cell must be an object")
        mid = c.get(MODEL_KEY)
        if not isinstance(mid, str) or mid not in models:
            raise TcvError("bad_model_id", "cell model %r is not declared"
                           % (mid,))
        vid = c.get(TYPE_KEY)
        if not isinstance(vid, str) or vid not in seen_t:
            raise TcvError("bad_type_id", "cell violation_type %r is not "
                                          "declared" % (vid,))
        cnt = c.get(COUNT_KEY)
        if not _int(cnt) or cnt < 0 or cnt != cnt:
            raise TcvError("bad_count", "cell %s/%s: count must be an "
                                        "integer >= 0" % (mid, vid))
        if (mid, vid) in cells:
            raise TcvError("bad_duplicate",
                           "duplicate cell %s/%s" % (mid, vid))
        cells[(mid, vid)] = cnt
    missing = [(m, t) for m in sorted(models) for t in sorted(types)
               if (m, t) not in cells]
    if missing:
        raise TcvError("bad_cells", "matrix must cover every model x "
                                    "violation_type pair; missing %r"
                                    % (missing[0],))
    return {"name": name.strip(), "models": models, "types": types,
            "cells": cells}


def compute(parsed: dict, max_rate: float) -> dict:
    """Envelope without hashes. Models/types id-sorted."""
    models = [{"id": mid, "calls": parsed["models"][mid]}
              for mid in sorted(parsed["models"])]
    types = sorted(parsed["types"])
    matrix = {m["id"]: {t: parsed["cells"][(m["id"], t)] for t in types}
              for m in models}
    per_model = []
    for m in models:
        mid = m["id"]
        total = sum(matrix[mid][t] for t in types)
        per_model.append({"id": mid, "calls": m["calls"],
                          "total_violations": total,
                          "rate": total / m["calls"]})
    worst: dict | None = None
    for pm in per_model:  # id-sorted; strict > keeps FIRST id on ties
        if worst is None or pm["total_violations"] > worst["total_violations"]:
            worst = pm
    max_cell: dict | None = None
    for mid in sorted(matrix):  # id/type order; strict > keeps first tie
        for t in types:
            c = matrix[mid][t]
            if max_cell is None or c > max_cell["count"]:
                max_cell = {"model": mid, "violation_type": t, "count": c}
    return {
        "census": {"n_models": len(models), "n_types": len(types),
                   "n_cells": len(parsed["cells"]),
                   "total_calls": sum(m["calls"] for m in models),
                   "total_violations": sum(pm["total_violations"]
                                           for pm in per_model)},
        "models": models,
        "violation_types": types,
        "matrix": matrix,
        "per_model": per_model,
        "worst_model": {"id": worst["id"],
                        "total_violations": worst["total_violations"],
                        "rate": worst["rate"]},
        "max_cell": max_cell,
        "thresholds": {"max_violation_rate": max_rate},
        "verdict": ("PASS" if worst["rate"] <= max_rate + 1e-12
                    else "FAIL"),
    }


def heat_color(intensity: float) -> str:
    """Mix #0d1117 toward #f85149 per channel; rounded hex."""
    r, g, b = (round(BG_RGB[i] + (HOT_RGB[i] - BG_RGB[i]) * intensity)
               for i in range(3))
    return "#%02x%02x%02x" % (r, g, b)


def text_color(intensity: float) -> str:
    """Readability invariant: dark text on hot (>= 0.5) cells."""
    return DARK_TEXT if intensity >= 0.5 else LIGHT_TEXT


def render_table(env: dict) -> str:
    """Accessible dark-theme zero-CDN heatmap matrix <table> block."""
    types = env["violation_types"]
    matrix = env["matrix"]
    mx = env["max_cell"]["count"]
    parts = [
        "<table>",
        "<caption>model x schema-violation heatmap — counts; shade = "
        "share of worst cell (%d)</caption>" % mx,
        '<thead><tr><th scope="col">model</th>',
    ]
    for t in types:
        parts.append('<th scope="col">%s</th>' % _esc(t))
    parts.append('<th scope="col">total</th><th scope="col">rate</th>'
                 "</tr></thead><tbody>")
    for pm in env["per_model"]:
        mid = pm["id"]
        parts.append("<tr><th scope=\"row\">%s</th>" % _esc(mid))
        for t in types:
            c = matrix[mid][t]
            inten = (c / mx) if mx > 0 else 0.0
            label = "%s %s: %d violations (%s of worst cell)" % (
                mid, t, c, _pct(inten))
            parts.append('<td style="background:%s;color:%s" title="%s" '
                         'aria-label="%s">%d</td>'
                         % (heat_color(inten), text_color(inten),
                            _esc(label), _esc(label), c))
        parts.append("<td>%d</td><td>%s</td></tr>"
                     % (pm["total_violations"], _pct(pm["rate"])))
    parts.append('</tbody><tfoot><tr><th scope="row">type totals</th>')
    for t in types:
        parts.append("<td>%d</td>"
                     % sum(matrix[pm["id"]][t] for pm in env["per_model"]))
    parts.append("<td>%d</td><td></td></tr></tfoot></table>"
                 % env["census"]["total_violations"])
    return "\n".join(parts) + "\n"


def render_html(env: dict, table: str) -> str:
    """Standalone accessible dark-theme HTML (zero script/link/img)."""
    census = env["census"]
    worst = env["worst_model"]
    lim = env["thresholds"]["max_violation_rate"]
    vclass = "#3fb950" if env["verdict"] == "PASS" else "#f0883e"
    parts = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        "<title>%s — tool-call schema-violation heatmap</title>"
        % _esc(env["benchmark"]),
        "<style>body{background:#0d1117;color:#c9d1d9;"
        "font-family:system-ui,sans-serif;margin:24px}"
        "table{border-collapse:collapse}"
        "caption{color:#8b949e;font-size:13px;text-align:left;"
        "margin:8px 0}"
        "th,td{border:1px solid #30363d;padding:6px 10px;font-size:14px;"
        "text-align:right}"
        "th{background:#161b22;color:#e6e6e6;text-align:left}"
        "td{font-variant-numeric:tabular-nums}"
        "tfoot th{background:#161b22}"
        "footer{color:#8b949e;font-size:12px;border-top:1px solid "
        "#21262d;margin-top:24px;padding-top:12px}"
        "h1{font-size:20px;color:#e6e6e6}p{font-size:14px}</style>",
        "</head><body>",
        "<h1>%s</h1>" % _esc(env["benchmark"]),
        "<p>tool-call schema violations across %d models x %d violation "
        "types (%d calls, %d violations total; synthetic fixture)</p>"
        % (census["n_models"], census["n_types"], census["total_calls"],
           census["total_violations"]),
        '<p>gate: worst model rate %s (%s, %d violations / %d calls) '
        '&lt;= max %s — <strong style="color:%s">VERDICT: %s</strong></p>'
        % (_pct(worst["rate"]), _esc(worst["id"]),
           worst["total_violations"],
           next(m["calls"] for m in env["models"]
                if m["id"] == worst["id"]),
           _pct(lim), vclass, env["verdict"]),
        "<section>",
        table,
        "</section>",
        "<footer>tcv envelope: schema %s · matrix sha256 %s · html sha256 "
        "in the --json envelope</footer>"
        % (SCHEMA, env["table_sha256"][:12]),
        "</body></html>",
    ]
    return "\n".join(parts) + "\n"


def run(text: str, name: str | None = None,
        max_violation_rate: float | None = None) -> tuple:
    """(env, html) for one JSON text. Raises TcvError on violations."""
    parsed = parse(text)
    if max_violation_rate is None:
        mr = DEFAULT_MAX_RATE
    else:
        try:
            mr = float(max_violation_rate)
        except (TypeError, ValueError):
            raise TcvError("bad_max_rate",
                           "max_violation_rate must be a number, got %r"
                           % (max_violation_rate,)) from None
        if mr != mr or mr < 0.0 or mr > 1.0:
            raise TcvError("bad_max_rate",
                           "max_violation_rate must be in [0, 1], got %r"
                           % (max_violation_rate,))
    nm = parsed["name"] if name is None else name
    if not str(nm).strip():
        raise TcvError("bad_name", "benchmark name must be non-empty")
    env = compute(parsed, mr)
    env["schema"] = SCHEMA
    env["prefix"] = PREFIX
    env["benchmark"] = nm
    table = render_table(env)
    env["table_sha256"] = hashlib.sha256(table.encode("utf-8")).hexdigest()
    doc = render_html(env, table)
    env["html_sha256"] = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    return env, doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Tool-call schema-violation breakdown heatmap "
                    "(JSON -> HTML matrix).")
    ap.add_argument("json_path", help="input schema-violations JSON")
    ap.add_argument("--max-violation-rate", type=float, default=None,
                    help="worst-model rate gate (default %.2f)"
                         % DEFAULT_MAX_RATE)
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of 3 on FAIL")
    ap.add_argument("--name", default=None, help="benchmark name override")
    ap.add_argument("--out", default=None, help="write the HTML here")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON instead of the HTML")
    a = ap.parse_args(argv)
    try:
        with open(a.json_path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        print("%s: cannot read %s" % (PREFIX, a.json_path),
              file=sys.stderr)
        return RC_INVALID
    try:
        env, doc = run(text, name=a.name,
                       max_violation_rate=a.max_violation_rate)
    except TcvError as exc:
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