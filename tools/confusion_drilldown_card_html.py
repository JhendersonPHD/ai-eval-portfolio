#!/usr/bin/env python3
"""Wave 131 — confusion_drilldown_card_html.py: per-class metric DRILLDOWN card (JSON -> HTML).

Pure-Python stdlib (argparse, html, json, sys, pathlib), zero deps, zero CDN,
zero JS, no clock. Reads a confusion-count JSON document (rows = ACTUAL,
columns = PREDICTED) and writes ONE standalone dark-theme, printable HTML page
whose payload is an ACCESSIBLE TABLE, not a heatmap: per-class support,
precision, recall and F1 in exact rationals, macro and weighted averages, plus
a per-class DRILLDOWN naming the labels each class is actually mistaken for.

Input schema (``l3-portfolio/confusion-matrix-drilldown-card/v1``)::

    {"title": "optional",
     "row_label": "actual", "col_label": "predicted",
     "labels": ["cat", "dog", "bird"],
     "counts": [[10, 1, 0], [2, 8, 1], [0, 3, 7]]}

WHY THIS TOOL EXISTS NEXT TO ITS TWO SIBLINGS. `confusion_matrix_svg.py` (wave
57) paints a JSON matrix as an SVG HEATMAP with row shares; its question is
"what do the counts look like". `csv_confusion_matrix_heatmap_html.py` (wave
117) takes the wide CSV and answers "normalized by WHAT", with four modes.
Neither answers the question a reviewer actually asks next: **"which labels
does each class get confused with, and what does that cost per class?"** This
tool emits no SVG at all — it is a TABLE CARD. Every off-diagonal cell that
matters is named in words, ranked, with its count and its share of that class's
false negatives, and the per-class precision/recall/F1 sit beside it so a
dominated class cannot hide behind a good average.

Laws (each pinned by test_confusion_drilldown_card_html.py):

  1. SCHEMA LAW — top level an object; `labels` a list of 2..8 unique non-empty
     strings; `counts` an N x N list of lists of ints >= 0 with N ==
     len(labels); `title`/`row_label`/`col_label` strings when present;
     `top_k` an int >= 1 when present. bool is rejected everywhere an int is
     expected (`True` is not 1). Any break -> rc 1 + `cmdd:`-prefixed stderr
     line, nothing written.
  2. EMPTY LAW — a matrix whose grand total is 0 is not a matrix: rc 3, no
     page, no file written.
  3. ORIENTATION LAW — rows are ACTUAL, columns PREDICTED, printed as axis
     captions; the diagonal is correct; `accuracy == trace / total`.
  4. EXACT ARITHMETIC — TP, FP, FN, support, precision, recall, F1 and both
     averages are `fractions.Fraction`, so no binary float ever decides a
     rounding or a comparison. Display rounds HALF-UP to 3 decimal places at
     the LAST step only.
  5. ZERO-DENOMINATOR LAW — precision is undefined when TP + FP == 0 (the
     class was never predicted); recall is undefined when support == 0 (the
     class never occurs); F1 is undefined when either input is undefined or
     P + R == 0. Each undefined value prints an em dash and its row carries
     the reason, never `0.000` and never a ZeroDivisionError.
  6. AVERAGE LAW — macro is the unweighted mean over the classes whose metric
     is DEFINED; weighted is `sum(support * metric) / sum(support)` over the
     same set. An undefined class is EXCLUDED from both and its exclusion is
     DISCLOSED on the card and in the envelope (a hidden exclusion would let
     an all-zero column inflate the macro).
  7. DRILLDOWN LAW — per class, off-diagonal cells only, ranked by count
     DESCENDING then label ASCENDING, truncated to `top_k` (default 3). Each
     row prints the predicted label, the count, the share of that class's
     FALSE NEGATIVES (row direction: "how much of X's errors go to Y") AND
     the share of that predicted label's TOTAL (column direction: "how much
     of Y's predicted mass is really X") — two denominators because the two
     directions answer different questions; within one class they order the
     rows identically, so the column share is a second channel and never a
     competing sort. A class whose ENTIRE off-diagonal block is zero prints
     "no confusions — never misclassified" rather than a list of zero cells.
  8. FLAG LAW — a class is flagged WEAK when its F1 is below the macro F1 AND
     its F1 is defined; flagged classes are listed by name in the summary
     line, so a reader never has to scan the table to find the problem.
  9. ACCESSIBILITY — a real `<table>` with `<caption>`, `<th scope="col">` and
     `<th scope="row">`, `<thead>`/`<tbody>`, a diagonal cell marked with the
     text "correct" (colour is never the only channel), every page colour
     >= 4.5:1 against the page background (SC 1.4.3 AA), and an
     `@media print` ink set measured against white.
 10. NO WALL CLOCK; --date inserts a "- Generated: <STR>" line. rc 0 clean,
     1 schema violation, 3 empty matrix.

Usage:
  python3 confusion_drilldown_card_html.py counts.json --out card.html
  python3 confusion_drilldown_card_html.py counts.json --top-k 5 --json
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from fractions import Fraction
from pathlib import Path

SCHEMA = "l3-portfolio/confusion-matrix-drilldown-card/v1"
DEFAULT_TITLE = "Confusion-matrix drilldown"
DEFAULT_ROW_LABEL = "actual"
DEFAULT_COL_LABEL = "predicted"
DEFAULT_TOP_K = 3
MIN_LABELS = 2
MAX_LABELS = 8
PLACES = 3

BG = "#0f1319"          # page backdrop
PANEL = "#161b22"       # table surface
INK = "#e9edf4"         # body ink on BG/PANEL
MUTED = "#9aa7b4"       # secondary ink on BG/PANEL
ACCENT = "#58a6ff"      # diagonal + emphasis
WARN = "#f0883e"        # weak-class flag
PRINT_INK = "#111111"   # print ink on white
PRINT_ACCENT = "#0b5cad"
PRINT_WARN = "#8a4b08"
PRINT_MUTED = "#3f4a56"


class SchemaError(ValueError):
    """rc 1: the document is not a valid confusion-count matrix."""


class EmptyMatrix(ValueError):
    """rc 3: every count is zero."""


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def _int(value: object, where: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise SchemaError(f"{where}: expected an int, got {value!r}")
    return value


def _str(value: object, where: str, default: str) -> str:
    if value is None:
        return default
    if not isinstance(value, str):
        raise SchemaError(f"{where}: expected a string, got {value!r}")
    return value


def _nonempty_str(value: object, where: str) -> str:
    s = _str(value, where, "")
    if not s.strip():
        raise SchemaError(f"{where}: blank label")
    return s


def parse(doc: object) -> dict:
    """Validate the document and return its normalised form."""
    if not isinstance(doc, dict):
        raise SchemaError(f"top level: expected an object, got "
                         f"{type(doc).__name__}")
    labels = doc.get("labels")
    if not isinstance(labels, list):
        raise SchemaError("labels: expected a list")
    if not (MIN_LABELS <= len(labels) <= MAX_LABELS):
        raise SchemaError(f"labels: expected {MIN_LABELS}..{MAX_LABELS} "
                          f"entries, got {len(labels)}")
    clean: list[str] = []
    for i, lab in enumerate(labels):
        s = _nonempty_str(lab, f"labels[{i}]")
        if s in clean:
            raise SchemaError(f"labels[{i}]: duplicate {s!r}")
        clean.append(s)

    counts = doc.get("counts")
    if not isinstance(counts, list):
        raise SchemaError("counts: expected a list of lists")
    if len(counts) != len(clean):
        raise SchemaError(f"counts: expected {len(clean)} rows, got "
                         f"{len(counts)}")
    grid: list[list[int]] = []
    for r, row in enumerate(counts):
        if not isinstance(row, list):
            raise SchemaError(f"counts[{r}]: expected a list")
        if len(row) != len(clean):
            raise SchemaError(f"counts[{r}]: expected {len(clean)} cells, "
                              f"got {len(row)}")
        grid.append([_int(v, f"counts[{r}][{c}]") for c, v in enumerate(row)])
        for v in grid[-1]:
            if v < 0:
                raise SchemaError(f"counts[{r}]: negative count {v}")

    top_k = doc.get("top_k")
    if top_k is None:
        top_k = DEFAULT_TOP_K
    else:
        top_k = _int(top_k, "top_k")
        if top_k < 1:
            raise SchemaError(f"top_k: expected >= 1, got {top_k}")

    title = _str(doc.get("title"), "title", DEFAULT_TITLE)
    row_label = _str(doc.get("row_label"), "row_label", DEFAULT_ROW_LABEL)
    col_label = _str(doc.get("col_label"), "col_label", DEFAULT_COL_LABEL)
    if sum(sum(row) for row in grid) == 0:
        raise EmptyMatrix("counts: grand total is 0")
    return {"labels": clean, "counts": grid, "title": title,
            "row_label": row_label, "col_label": col_label,
            "top_k": top_k}


def _fmt(v: Fraction | None) -> str:
    """HALF-UP display of an exact rational, or an em dash when undefined."""
    if v is None:
        return "\u2014"
    scaled = v * 1000
    n = scaled.numerator
    d = scaled.denominator
    q, r = divmod(n, d)
    if 2 * r >= d:
        q += 1
    sign = "-" if q < 0 else ""
    q = abs(q)
    s = f"{q // 1000}.{q % 1000:03d}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s in ("", "-"):
        s = "0"
    return sign + s if s not in ("0",) else (sign + s if sign else "0")


def metrics(grid: list[list[int]], labels: list[str]) -> list[dict]:
    """Per-class TP/FP/FN/support and precision/recall/F1, exact."""
    n = len(labels)
    row_tot = [sum(grid[i]) for i in range(n)]
    col_tot = [sum(grid[i][j] for i in range(n)) for j in range(n)]
    out: list[dict] = []
    for i, lab in enumerate(labels):
        tp = grid[i][i]
        fn = row_tot[i] - tp
        fp = col_tot[i] - tp
        prec = Fraction(tp, tp + fp) if (tp + fp) else None
        rec = Fraction(tp, row_tot[i]) if row_tot[i] else None
        if prec is None or rec is None:
            f1 = None
        elif prec + rec == 0:
            f1 = None
        else:
            f1 = 2 * prec * rec / (prec + rec)
        reasons = []
        if prec is None:
            reasons.append("never predicted (TP + FP = 0)")
        if rec is None:
            reasons.append("never occurs as an actual label (support 0)")
        out.append({"label": lab, "tp": tp, "fp": fp, "fn": fn,
                    "support": row_tot[i], "predicted_total": col_tot[i],
                    "precision": prec, "recall": rec, "f1": f1,
                    "reasons": reasons})
    return out


def j_of(label: str, labels: list[str]) -> int:
    return labels.index(label)


def drilldown(grid: list[list[int]], labels: list[str],
              per_class: list[dict], top_k: int) -> list[dict]:
    """Top off-diagonal confusions per class, count DESC then label ASC."""
    out = []
    for i, lab in enumerate(labels):
        cells = [{"predicted": labels[j], "count": grid[i][j]}
                 for j in range(len(labels)) if j != i]
        cells.sort(key=lambda c: (-c["count"], c["predicted"]))
        fn = per_class[i]["fn"]
        nn = len(labels)
        col_tot = [sum(grid[r][j] for r in range(nn)) for j in range(nn)]
        kept = cells[:top_k]
        for c in kept:
            # Two denominators, because the two directions answer different
            # questions: "how much of X's errors go to Y" (row share of FN)
            # vs "how much of Y's predicted mass is really X" (column share).
            # Ranking by either within one class is the SAME order (the
            # denominator is constant across that class's cells), so the
            # column share is reported as a separate channel, not as a
            # competing sort.
            c["share_of_false_negatives"] = (Fraction(c["count"], fn)
                                             if fn else None)
            c["share_of_predicted_label"] = (
                Fraction(c["count"], col_tot[j_of(c["predicted"], labels)])
                if col_tot[j_of(c["predicted"], labels)] else None)
        hidden = sum(c["count"] for c in cells[top_k:])
        out.append({"label": lab, "confusions": kept,
                    "hidden_count": hidden,
                    "offdiag_total": sum(c["count"] for c in cells)})
    return out


def averages(per_class: list[dict]) -> dict:
    """Macro and weighted F1 over the classes whose F1 is defined."""
    defined = [r for r in per_class if r["f1"] is not None]
    excluded = [r["label"] for r in per_class if r["f1"] is None]
    if not defined:
        return {"macro_f1": None, "weighted_f1": None, "excluded": excluded}
    macro = sum(r["f1"] for r in defined) / len(defined)
    denom = sum(r["support"] for r in defined)
    weighted = (sum(r["support"] * r["f1"] for r in defined) / denom
                if denom else None)
    return {"macro_f1": macro, "weighted_f1": weighted,
            "excluded": sorted(excluded)}


def analyse(doc: dict) -> dict:
    grid, labels = doc["counts"], doc["labels"]
    per_class = metrics(grid, labels)
    total = sum(sum(row) for row in grid)
    trace = sum(grid[i][i] for i in range(len(labels)))
    avgs = averages(per_class)
    macro = avgs["macro_f1"]
    for row in per_class:
        row["weak"] = (row["f1"] is not None and macro is not None
                       and row["f1"] < macro)
    return {"schema": SCHEMA, "title": doc["title"],
            "row_label": doc["row_label"], "col_label": doc["col_label"],
            "labels": labels, "counts": grid, "top_k": doc["top_k"],
            "total": total, "trace": trace,
            "accuracy": Fraction(trace, total),
            # Single-label multiclass: micro-averaged P/R/F1 all collapse to
            # accuracy, so it is reported ONCE and named as micro F1
            # (sklearn.metrics.classification_report states the equivalence).
            "micro_f1": Fraction(trace, total),
            "per_class": per_class,
            "macro_f1": macro, "weighted_f1": avgs["weighted_f1"],
            "excluded_from_averages": avgs["excluded"],
            "weak_classes": [r["label"] for r in per_class if r["weak"]],
            "drilldown": drilldown(grid, labels, per_class, doc["top_k"])}


def render(env: dict, date: str | None) -> str:
    labels = env["labels"]
    weak = set(env["weak_classes"])
    out = ["<!DOCTYPE html>", '<html lang="en"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width">',
           f"<title>{esc(env['title'])}</title>", "<style>",
           f"body{{background:{BG};color:{INK};font:16px/1.5 system-ui,sans-serif;"
           "margin:0;padding:24px}}",
           "h1{font-size:1.35rem;margin:0 0 4px}",
           f".sub{{color:{MUTED};margin:0 0 16px}}",
           f".card{{background:{PANEL};border:1px solid #262c36;border-radius:10px;"
           "padding:16px;max-width:64rem}}",
           "table{border-collapse:collapse;width:100%}",
           "caption{text-align:left;color:%s;padding-bottom:8px;font-weight:600}"
           % ACCENT,
           "th,td{border:1px solid #262c36;padding:6px 10px;text-align:right}",
           "th{background:#1d242e;color:%s}" % INK,
           "th[scope=row]{text-align:left;color:%s}" % INK,
           "td.txt{text-align:left}",
           f".diag{{color:{ACCENT};font-weight:700}}",
           f".weak{{color:{WARN};font-weight:700}}",
           f".flag{{color:{WARN};margin:12px 0}}",
           f"h2{{font-size:1.05rem;color:{ACCENT};margin:20px 0 6px}}",
           "ul{margin:0;padding-left:20px}",
           "li{margin:2px 0}",
           f".foot{{color:{MUTED};margin-top:16px;font-size:.85rem}}",
           "@media print{body{background:#fff;color:%s}.card{background:#fff;"
           "border:1px solid #c9d1d9}th{background:#f2f5f8;color:%s}"
           "th[scope=row]{color:%s}caption{color:%s}.diag{color:%s}"
           ".weak{color:%s}.sub,.foot{color:%s}}"
           % (PRINT_INK, PRINT_INK, PRINT_INK, PRINT_ACCENT, PRINT_ACCENT,
              PRINT_WARN, PRINT_MUTED),
           "</style></head><body>", '<main class="card">',
           f"<h1>{esc(env['title'])}</h1>",
           f'<p class="sub">rows = {esc(env["row_label"])} · columns = '
           f'{esc(env["col_label"])} · {env["total"]} samples · accuracy '
           f'{_fmt(env["accuracy"])} · macro F1 {_fmt(env["macro_f1"])} · '
           f'weighted F1 {_fmt(env["weighted_f1"])}</p>']

    if env["weak_classes"]:
        out.append('<p class="flag">Below macro F1: '
                   + ", ".join(f'<span class="weak">{esc(w)}</span>'
                               for w in env["weak_classes"])
                   + ".</p>")
    if env["excluded_from_averages"]:
        out.append('<p class="sub">Excluded from both averages (no defined '
                   'F1): '
                   + ", ".join(f'<span class="weak">{esc(w)}</span>'
                               for w in env["excluded_from_averages"])
                   + ".</p>")

    out += ["<h2>Count matrix</h2>", "<table>",
            f"<caption>Counts: rows = {esc(env['row_label'])} (actual), "
            f"columns = {esc(env['col_label'])} (predicted). Diagonal cells "
            f"are correct predictions.</caption>", "<thead><tr>",
            f'<th scope="col">{esc(env["row_label"])} \\ '
            f'{esc(env["col_label"])}</th>']
    out += [f'<th scope="col">{esc(lab)}</th>' for lab in labels]
    out += ['<th scope="col">Row total</th>', "</tr></thead><tbody>"]
    for i, lab in enumerate(labels):
        cells = []
        for j in range(len(labels)):
            v = env["counts"][i][j]
            if i == j:
                cells.append(f'<td class="txt"><span class="diag">{v} '
                             f'correct</span></td>')
            else:
                cells.append(f"<td>{v}</td>")
        out.append(f'<tr><th scope="row">{esc(lab)}</th>'
                   + "".join(cells)
                   + f'<td>{sum(env["counts"][i])}</td></tr>')
    col_tot = [sum(env["counts"][i][j] for i in range(len(labels)))
               for j in range(len(labels))]
    out.append('<tr><th scope="row">Column total</th>'
               + "".join(f"<td>{v}</td>" for v in col_tot)
               + f"<td>{env['total']}</td></tr>")
    out += ["</tbody></table>"]

    out += ["<table>",
            "<caption>Per-class support, precision, recall and F1 "
            "(exact rationals, displayed to 3 places HALF-UP)</caption>",
            "<thead><tr>",
            f'<th scope="col">{esc(env["row_label"])} (actual)</th>',
            '<th scope="col">Support</th>',
            '<th scope="col">Predicted total</th>',
            '<th scope="col">TP</th><th scope="col">FP</th>'
            '<th scope="col">FN</th>',
            '<th scope="col">Precision</th><th scope="col">Recall</th>',
            '<th scope="col">F1</th><th scope="col">Flag</th>',
            "</tr></thead><tbody>"]
    for row in env["per_class"]:
        out.append("<tr>")
        out.append(f'<th scope="row">{esc(row["label"])}'
                   + (' <span class="weak">WEAK</span>' if row["label"]
                      in weak else "") + "</th>")
        out.append(f'<td>{row["support"]}</td><td>'
                   f'{row["predicted_total"]}</td><td>{row["tp"]}</td>'
                   f'<td>{row["fp"]}</td><td>{row["fn"]}</td>')
        out.append(f'<td>{_fmt(row["precision"])}</td>'
                   f'<td>{_fmt(row["recall"])}</td>'
                   f'<td>{_fmt(row["f1"])}</td>')
        out.append('<td class="txt">' + ("below macro" if row["label"]
                                         in weak else "—") + "</td>")
        out.append("</tr>")
    out += ["<tr>",
            '<th scope="row">Macro (defined classes only)</th>',
            "<td>—</td><td>—</td><td>—</td><td>—</td><td>—</td>",
            "<td>—</td><td>—</td>",
            f'<td>{_fmt(env["macro_f1"])}</td><td></td></tr>',
            "<tr>",
            '<th scope="row">Weighted by support</th>',
            "<td>—</td><td>—</td><td>—</td><td>—</td><td>—</td>",
            "<td>—</td><td>—</td>",
            f'<td>{_fmt(env["weighted_f1"])}</td><td></td></tr>',
            "</tbody></table>"]

    out.append('<h2>Drilldown — what each class is mistaken for</h2>')
    for blk in env["drilldown"]:
        out.append(f'<p class="sub">{esc(blk["label"])} · '
                   f'{blk["offdiag_total"]} off-diagonal · '
                   f'top {min(env["top_k"], len(blk["confusions"]))}</p>')
        out.append("<ul>")
        if blk["offdiag_total"] == 0:
            # Zero-count cells carry no information; NAME the fact instead
            # of listing N zero cells (law 7).
            out.append('<li>no confusions — never misclassified</li>')
        for c in (blk["confusions"] if blk["offdiag_total"] else []):
            share = _fmt(c["share_of_false_negatives"])
            cshare = _fmt(c["share_of_predicted_label"])
            out.append(f"<li>predicted <strong>{esc(c['predicted'])}</strong> "
                       f"×{c['count']} — {share} of this class's false "
                       f"negatives"
                       + (f"; and {cshare} of all "
                          f"{esc(c['predicted'])} predictions"
                          if c["share_of_predicted_label"] is not None
                          else "")
                       + "</li>")
        if blk["hidden_count"]:
            out.append(f'<li class="sub">+{blk["hidden_count"]} more '
                       f"off-diagonal beyond the top "
                       f"{env['top_k']}</li>")
        out.append("</ul>")

    out.append(f'<p class="foot">{esc(SCHEMA)} · accuracy = micro F1 = '
               f'trace / total = {env["trace"]} / {env["total"]}</p>')
    if date is not None:
        out.append(f'<p class="foot">- Generated: {esc(date)}</p>')
    out.append("</main></body></html>")
    return "\n".join(out) + "\n"


def build(text: str, date: str | None = None,
          top_k: int | None = None) -> tuple[str, dict]:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SchemaError(f"invalid JSON: {exc}") from exc
    norm = parse(doc)
    if top_k is not None:
        if top_k < 1:
            raise SchemaError(f"top_k: expected >= 1, got {top_k}")
        norm["top_k"] = top_k
    env = analyse(norm)
    return render(env, date), env


def _jsonable(value: object) -> object:
    if isinstance(value, Fraction):
        return None if value is None else float(value)
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("json_path")
    ap.add_argument("--out")
    ap.add_argument("--date")
    ap.add_argument("--top-k", type=int, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        text = Path(args.json_path).read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"cmdd: cannot read {args.json_path}: {exc}", file=sys.stderr)
        return 1
    try:
        page, env = build(text, args.date, args.top_k)
    except EmptyMatrix as exc:
        print(f"cmdd: {exc}", file=sys.stderr)
        return 3
    except SchemaError as exc:
        print(f"cmdd: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(_jsonable(env), indent=2, sort_keys=True))
    elif args.out:
        try:
            Path(args.out).write_text(page, encoding="utf-8")
        except OSError as exc:
            print(f"cmdd: cannot write {args.out}: {exc}", file=sys.stderr)
            return 1
    else:
        sys.stdout.write(page)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
