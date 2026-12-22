#!/usr/bin/env python3
"""prompt_ablation_matrix_interactive.py — wave 247 (wt4_cua_grounding_v2).

Pure-Python stdlib CLI: synthetic prompt-ablation JSON (prompt variant x
task category) -> self-contained INTERACTIVE accessible HTML heatmap table
(obsidian dark theme, zero CDN, zero external refs, strict L2/L3 air-gap).

Interactive law (new vs wave-243 prompt_ablation_matrix.py): every score
cell is keyboard-focusable (tabindex="0") and click/Enter/Space-activatable;
a single inline vanilla-JS block routes selection into an aria-live detail
panel (role="status"). Progressive-enhancement law: all scores already live
in the DOM text — the script only decorates selection, never renders data.
One <script> block exactly; zero <link>, zero external src/href.

Carried laws: scope headers + aria-labels + score as text (color never
alone); cell_fill base->hot blend; contrast text law; per-variant mean
column + per-category mean row; best-variant law (max variant mean, ties ->
first in sorted id order); inclusive verdict gate (best_variant_mean >=
min_mean, default 0.50, CLI --min-mean). Deterministic: no timestamps.

Schema: l3-portfolio/prompt-ablation-interactive-matrix/v1   (prefix pai:)
rc: 0 PASS / 3 FAIL / 4 FAIL+--fail-on-verdict / 2 invalid or missing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from html import escape as hesc

PREFIX = "pai"
SCHEMA = "l3-portfolio/prompt-ablation-interactive-matrix/v1"

DEFAULT_MIN_MEAN = 0.50
DEFAULT_NAME = "synthetic-prompt-ablation-interactive"

RC_PASS = 0
RC_FAIL = 3
RC_FAIL_FLAG = 4
RC_INVALID = 2

#: cell color blend law (pinned): base #1a1d27 -> hot #9ece6a, per channel.
_CELL_BASE = (26, 29, 39)
_CELL_HOT = (158, 206, 106)

#: detail-panel default text (pinned; no-JS and pre-selection state).
NO_SELECTION = "no cell selected"


class PaiError(Exception):
    """Violation with a stable code (printed as '<code>: <message>')."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__("%s: %s" % (code, message))
        self.code = code


def cell_fill(score: float) -> str:
    """Law: score -> 'rgb(r, g, b)' base->hot blend, channels rounded."""
    s = min(max(float(score), 0.0), 1.0)
    return "rgb(%d, %d, %d)" % tuple(
        _CELL_BASE[i] + round((_CELL_HOT[i] - _CELL_BASE[i]) * s)
        for i in range(3))


def cell_text_color(score: float) -> str:
    """Contrast law: light text below 0.5, dark at/above 0.5."""
    return "#e6e6e6" if float(score) < 0.5 else "#11131a"


def _id_list(raw, code: str) -> list:
    if not isinstance(raw, list) or not raw:
        raise PaiError(code, "must be a non-empty list, got %r" % (raw,))
    out = []
    for x in raw:
        if not isinstance(x, str) or not x.strip():
            raise PaiError(code, "ids must be non-empty strings, got %r" % (x,))
        if x in out:
            raise PaiError(code, "duplicate id %r" % (x,))
        out.append(x)
    return out


def parse_doc(doc) -> dict:
    """Validate the JSON document -> {name, variants, categories, cells}."""
    if not isinstance(doc, dict):
        raise PaiError("bad_json", "document must be an object, got %r" % (doc,))
    name = doc.get("name")
    if not isinstance(name, str) or not name.strip():
        raise PaiError("bad_name", "name must be a non-empty string")
    variants = _id_list(doc.get("variants"), "bad_variants")
    categories = _id_list(doc.get("categories"), "bad_categories")
    raw_cells = doc.get("cells")
    if not isinstance(raw_cells, list):
        raise PaiError("bad_cells", "cells must be a list, got %r" % (raw_cells,))
    cells = []
    seen = set()
    for c in raw_cells:
        if not isinstance(c, dict):
            raise PaiError("bad_cell", "cell must be an object, got %r" % (c,))
        v = c.get("variant")
        cat = c.get("category")
        if v not in variants:
            raise PaiError("bad_cell_variant",
                           "cell variant %r not in variants" % (v,))
        if cat not in categories:
            raise PaiError("bad_cell_category",
                           "cell category %r not in categories" % (cat,))
        s = c.get("score")
        if isinstance(s, bool) or not isinstance(s, (int, float)):
            raise PaiError("bad_score",
                           "cell score must be numeric, got %r" % (s,))
        if s != s or s < 0.0 or s > 1.0:
            raise PaiError("bad_score",
                           "cell score must be in [0, 1], got %r" % (s,))
        if (v, cat) in seen:
            raise PaiError("bad_duplicate_cells",
                           "duplicate cell %s x %s" % (v, cat))
        seen.add((v, cat))
        cells.append({"variant": v, "category": cat, "score": float(s)})
    if not cells:
        raise PaiError("empty_cells", "cells list is empty")
    expected = {(v, c) for v in variants for c in categories}
    if seen != expected:
        raise PaiError("bad_missing_cells",
                       "cells must cover every variant x category pair "
                       "(missing %d)" % (len(expected - seen),))
    return {"name": name, "variants": variants, "categories": categories,
            "cells": cells}


def compute(norm: dict) -> dict:
    """Sorted cells + mean laws + best-variant law (all rounded 4dp)."""
    variants = sorted(norm["variants"])
    categories = sorted(norm["categories"])
    cells = sorted(norm["cells"], key=lambda c: (c["variant"], c["category"]))
    lookup = {(c["variant"], c["category"]): c["score"] for c in cells}
    variant_means = {
        v: round(sum(lookup[(v, c)] for c in categories) / len(categories), 4)
        for v in variants}
    category_means = {
        c: round(sum(lookup[(v, c)] for v in variants) / len(variants), 4)
        for c in categories}
    total = sum(lookup.values())
    grand = round(total / len(lookup), 4)
    best = None
    best_mean = None
    for v in variants:                      # sorted order -> tie law: first
        if best_mean is None or variant_means[v] > best_mean:
            best, best_mean = v, variant_means[v]
    return {"census": {"n_variants": len(variants),
                       "n_categories": len(categories),
                       "n_cells": len(cells)},
            "cells": cells,
            "variant_means": variant_means,
            "category_means": category_means,
            "grand_mean": grand,
            "best_variant": best,
            "best_variant_mean": best_mean}


_CSS = """
body{background:#11131a;color:#e6e6e6;font:14px/1.5 system-ui,sans-serif;
margin:0;padding:24px}
h1{font-size:20px;margin:0 0 4px}
.meta{color:#9aa0ae;margin:0 0 16px}
.panel{background:#1a1d27;border:1px solid #2a2e3d;border-radius:8px;
padding:16px;margin-bottom:16px}
h2{font-size:15px;margin:0 0 12px;color:#c0caf5}
table{border-collapse:collapse}
caption{text-align:left;color:#9aa0ae;padding-bottom:8px}
th,td{padding:8px 10px;border:1px solid #2a2e3d;font-size:13px;
text-align:center}
th{color:#9aa0ae}
td.mean,th.mean{background:#161a24;font-weight:600}
.pass{color:#9ece6a}.fail{color:#f7768e}
.verdict{font-size:16px;font-weight:700}
.legend{color:#9aa0ae;font-size:12px}
td[data-score]{cursor:pointer}
td[data-score]:focus-visible{outline:2px solid #7aa2f7;outline-offset:-2px}
td[data-selected]{outline:2px solid #7aa2f7;outline-offset:-2px;
font-weight:700}
#pai-detail{min-height:1.5em;font-family:ui-monospace,monospace}
footer{color:#9aa0ae;font-size:12px;margin-top:16px}
"""

_JS = """
(function(){
var cells=document.querySelectorAll("td[data-score]");
var panel=document.getElementById("pai-detail");
function select(td){
for(var i=0;i<cells.length;i++){cells[i].removeAttribute("data-selected");}
td.setAttribute("data-selected","");
panel.textContent="variant="+td.getAttribute("data-variant")+
" category="+td.getAttribute("data-category")+
" score="+td.getAttribute("data-score");
}
for(var i=0;i<cells.length;i++){(function(td){
td.addEventListener("click",function(){select(td);});
td.addEventListener("keydown",function(e){
if(e.key==="Enter"||e.key===" "){e.preventDefault();select(td);}
});
})(cells[i]);}
})();
"""


def render_html(env: dict, title: str | None = None) -> str:
    """Interactive dark-theme heatmap; zero CDN, one inline script."""
    name = env["benchmark"]
    c = env["census"]
    vm = env["variant_means"]
    cm = env["category_means"]
    t = title or ("Prompt-Ablation Matrix — %s" % name)
    eff = env["thresholds"]["min_mean"]
    vclass = "pass" if env["verdict"] == "PASS" else "fail"
    lookup = {(x["variant"], x["category"]): x["score"] for x in env["cells"]}
    variants = sorted(vm)
    categories = sorted(cm)

    head = ["<tr><th scope=\"col\">variant</th>"]
    head += ["<th scope=\"col\">%s</th>" % hesc(x) for x in categories]
    head.append("<th scope=\"col\" class=\"mean\">mean</th></tr>")

    body = []
    for v in variants:
        row = ["<tr><th scope=\"row\">%s</th>" % hesc(v)]
        for cat in categories:
            s = lookup[(v, cat)]
            label = "variant %s, category %s: score %s" % (v, cat, s)
            row.append(
                "<td style=\"background:%s; color:%s\" tabindex=\"0\" "
                "data-variant=\"%s\" data-category=\"%s\" data-score=\"%s\" "
                "aria-label=\"%s\" title=\"%s\">%s</td>"
                % (cell_fill(s), cell_text_color(s), hesc(v), hesc(cat),
                   s, hesc(label), hesc(label), s))
        row.append("<td class=\"mean\">%s</td>" % vm[v])
        row.append("</tr>")
        body.append("".join(row))

    foot = ["<tr><th scope=\"row\" class=\"mean\">mean</th>"]
    foot += ["<td class=\"mean\">%s</td>" % cm[x] for x in categories]
    foot.append("<td class=\"mean\">%s</td></tr>" % env["grand_mean"])

    parts = [
        "<!DOCTYPE html>",
        '<html lang="en"><head><meta charset="utf-8">',
        "<title>%s</title>" % hesc(t),
        "<style>%s</style></head><body>" % _CSS,
        "<h1>%s</h1>" % hesc(t),
        '<p class="meta">Benchmark: <code>%s</code> · variants: %d · '
        'categories: %d · cells: %d · best: <code>%s</code> (%s)</p>'
        % (hesc(name), c["n_variants"], c["n_categories"], c["n_cells"],
           hesc(env["best_variant"]), env["best_variant_mean"]),
        '<div class="panel"><h2>Score heatmap</h2>',
        "<table>",
        "<caption>Mean score per prompt variant (rows) x task category "
        "(columns); darker-to-greener cells = higher scores; mean column "
        "and mean row are aggregates. Click a cell (or Tab to it and press "
        "Enter/Space) to inspect it in the detail panel.</caption>",
        "<thead>%s</thead>" % "".join(head),
        "<tbody>%s</tbody>" % "".join(body),
        "<tfoot>%s</tfoot>" % "".join(foot),
        "</table>",
        '<p class="legend">cells carry their score as text (color is never '
        "the only channel) · every cell has an aria-label and tabindex=0 · "
        "progressive enhancement: the script decorates selection only</p>"
        "</div>",
        '<div class="panel"><h2>Cell detail</h2>'
        '<div id="pai-detail" role="status" aria-live="polite">%s</div>'
        '<p class="legend">click / Enter / Space on a heat cell routes its '
        "variant, category and score here</p></div>" % NO_SELECTION,
        '<div class="panel"><span class="verdict %s">VERDICT: %s</span>'
        " — best variant %s mean %s &gt;= min %s</div>"
        % (vclass, env["verdict"], hesc(env["best_variant"]),
           env["best_variant_mean"], eff),
        "<footer><code>%s</code> · %s · deterministic (no timestamps)</footer>"
        % (hesc(SCHEMA), PREFIX),
        "<script>%s</script>" % _JS,
        "</body></html>",
    ]
    return "\n".join(parts) + "\n"


def run(text: str, name: str | None = None,
        min_mean: float | None = None) -> tuple:
    """(env, html) for one JSON text. Raises PaiError on violations."""
    try:
        doc = json.loads(text)
    except ValueError:
        raise PaiError("bad_json", "input is not valid JSON") from None
    norm = parse_doc(doc)
    if min_mean is None:
        eff = DEFAULT_MIN_MEAN
    else:
        eff = float(min_mean)
        if eff < 0.0 or eff > 1.0:
            raise PaiError("bad_min_mean",
                           "min_mean must be in [0, 1], got %r" % (eff,))
    nm = norm["name"] if name is None else name
    if not nm.strip():
        raise PaiError("bad_name", "benchmark name must be non-empty")
    core = compute(norm)
    env = {
        "schema": SCHEMA,
        "prefix": PREFIX,
        "benchmark": nm,
        "thresholds": {"min_mean": eff},
        "verdict": "PASS" if core["best_variant_mean"] >= eff else "FAIL",
        "census": core["census"],
        "cells": core["cells"],
        "variant_means": core["variant_means"],
        "category_means": core["category_means"],
        "grand_mean": core["grand_mean"],
        "best_variant": core["best_variant"],
        "best_variant_mean": core["best_variant_mean"],
    }
    html = render_html(env)
    env["html_sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
    return env, html


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Interactive prompt-ablation matrix accessible HTML "
                    "heatmap (JSON -> HTML).")
    ap.add_argument("json_path", help="input ablation JSON")
    ap.add_argument("--min-mean", type=float, default=None,
                    help="verdict gate (default %.2f)" % DEFAULT_MIN_MEAN)
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of 3 on FAIL")
    ap.add_argument("--name", default=None, help="benchmark name override")
    ap.add_argument("--out", default=None, help="write the HTML card here")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON instead of the HTML")
    a = ap.parse_args(argv)
    try:
        with open(a.json_path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError:
        print("%s: cannot read %s" % (PREFIX, a.json_path), file=sys.stderr)
        return RC_INVALID
    try:
        env, html = run(text, name=a.name, min_mean=a.min_mean)
    except PaiError as exc:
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
