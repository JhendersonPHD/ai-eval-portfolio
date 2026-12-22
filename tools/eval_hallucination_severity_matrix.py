"""Wave 255 - eval hallucination-severity confusion matrix CLI (hsm:).

Pure-Python stdlib CLI: CSV claim-verification rows (model,
claim_id, predicted_severity, actual_severity) -> zero-CDN HTML
dark-theme report: pooled severity confusion matrix (predicted x
actual, diagonal highlighted), per-class precision/recall/F1 with
support + predicted totals, per-model accuracy table, verdict
banner, figcaption census; plus deterministic envelope JSON.

Laws:
 1. Header exact: model,claim_id,predicted_severity,actual_severity
    (whitespace tolerated). Data rows: model non-empty str,
    claim_id non-empty str, predicted/actual in SEVERITIES
    ("none","minor","major","critical"). (model, claim_id) unique
    per file (bad_duplicate). >=1 data row (bad_rows).
 2. Matrix law: cell[pred][actual] counts; diagonal = TP. Per-class
    precision = TP/predicted-total, recall = TP/actual-total,
    f1 = 2pr/(p+r); zero totals -> 0.0. Classes pinned in
    SEVERITIES order; models sorted by id; rows sorted
    (model, claim_id).
 3. Verdict: worst-model accuracy >= ``--min-acc`` (default 0.50,
    inclusive, 1e-12 tolerance); rc 0 PASS, rc 3 FAIL, rc 4 with
    --fail-on-verdict, rc 2 invalid input (HsmError).
 4. rc-2 codes (10 stable): bad_csv, bad_header, bad_row,
    bad_model, bad_claim_id, bad_sev, bad_duplicate, bad_rows,
    bad_name, bad_min_acc.
 5. Envelope: schema
    ``l3-portfolio/eval-hallucination-severity-matrix/v1``, prefix
    ``hsm:``, benchmark default
    ``eval-hallucination-severity-matrix``, census {n_rows,
    n_models, n_classes}, ``accuracy`` (pooled), ``models``
    [{model, n, accuracy}] sorted, ``classes`` [{severity,
    precision, recall, f1, support, predicted}] in SEVERITIES
    order, ``matrix`` {pred: {actual: count}}, ``worst_accuracy``,
    ``thresholds``, ``verdict``, ``html_sha256``.
 6. HTML: zero-CDN dark theme (#0d1117 bg, #e6edf3 text); figure +
    figcaption census; 3 tables each with <caption> + th
    scope="col"/scope="row"; exactly n_classes diagonal cells
    class="diag"; zero script/link/img tags, zero url(.
"""

import argparse
import csv
import hashlib
import html
import io
import json
import math
import sys

SCHEMA = "l3-portfolio/eval-hallucination-severity-matrix/v1"
PREFIX = "hsm"
DEFAULT_NAME = "eval-hallucination-severity-matrix"
DEFAULT_MIN_ACC = 0.50

SEVERITIES = ("none", "minor", "major", "critical")
HEADER = ["model", "claim_id", "predicted_severity", "actual_severity"]

RC_PASS = 0
RC_INVALID = 2
RC_FAIL = 3
RC_FAIL_FLAG = 4

RC2_CODES = (
    "bad_csv", "bad_header", "bad_row", "bad_model", "bad_claim_id",
    "bad_sev", "bad_duplicate", "bad_rows", "bad_name", "bad_min_acc",
)


class HsmError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__("%s: %s" % (PREFIX, msg))
        self.code = code


def _num(value, lo: float, hi: float, code: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise HsmError(code, "must be a number, got %r" % (value,))
    v = float(value)
    if not math.isfinite(v) or v < lo or v > hi:
        raise HsmError(code, "out of range [%s, %s]: %r" % (lo, hi, value))
    return v


def parse(text: str) -> list:
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        raise HsmError("bad_csv", "empty input")
    header = [h.strip() for h in rows[0]]
    if header != HEADER:
        raise HsmError("bad_header", "header must be %s, got %r"
                       % (HEADER, header))
    seen = set()
    out = []
    for raw in rows[1:]:
        if not raw or (len(raw) == 1 and not raw[0].strip()):
            continue
        if len(raw) != 4:
            raise HsmError("bad_row", "need 4 fields: %r" % (raw,))
        model = raw[0].strip()
        claim = raw[1].strip()
        pred = raw[2].strip()
        act = raw[3].strip()
        if not model:
            raise HsmError("bad_model", "empty model: %r" % (raw,))
        if not claim:
            raise HsmError("bad_claim_id", "empty claim_id: %r" % (raw,))
        if pred not in SEVERITIES:
            raise HsmError("bad_sev",
                           "bad predicted_severity %r" % (pred,))
        if act not in SEVERITIES:
            raise HsmError("bad_sev", "bad actual_severity %r" % (act,))
        key = (model, claim)
        if key in seen:
            raise HsmError("bad_duplicate", "duplicate %r" % (key,))
        seen.add(key)
        out.append({"model": model, "claim_id": claim,
                    "predicted": pred, "actual": act})
    if not out:
        raise HsmError("bad_rows", "no data rows")
    out.sort(key=lambda r: (r["model"], r["claim_id"]))
    return out


def _class_stats(matrix: dict) -> list:
    out = []
    for s in SEVERITIES:
        tp = matrix[s][s]
        pred = sum(matrix[s][a] for a in SEVERITIES)
        sup = sum(matrix[p][s] for p in SEVERITIES)
        prec = tp / pred if pred else 0.0
        rec = tp / sup if sup else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        out.append({"severity": s, "precision": prec, "recall": rec,
                    "f1": f1, "support": sup, "predicted": pred})
    return out


def _envelope(rows: list, name: str, min_acc: float) -> dict:
    models = sorted({r["model"] for r in rows})
    per_model = []
    for mid in models:
        sub = [r for r in rows if r["model"] == mid]
        tp = sum(1 for r in sub if r["predicted"] == r["actual"])
        per_model.append({"model": mid, "n": len(sub),
                          "accuracy": tp / len(sub)})
    matrix = {p: {a: 0 for a in SEVERITIES} for p in SEVERITIES}
    for r in rows:
        matrix[r["predicted"]][r["actual"]] += 1
    classes = _class_stats(matrix)
    n = len(rows)
    acc = sum(1 for r in rows if r["predicted"] == r["actual"]) / n
    worst = min(pm["accuracy"] for pm in per_model)
    verdict = "PASS" if worst >= min_acc - 1e-12 else "FAIL"
    return {
        "schema": SCHEMA,
        "prefix": PREFIX,
        "benchmark": name,
        "census": {"n_rows": n, "n_models": len(models),
                   "n_classes": len(SEVERITIES)},
        "accuracy": acc,
        "models": per_model,
        "classes": classes,
        "matrix": matrix,
        "worst_accuracy": worst,
        "thresholds": {"min_acc": min_acc},
        "verdict": verdict,
    }


def render_html(env: dict) -> str:
    parts = []
    bench = html.escape(env["benchmark"])
    parts.append("<!doctype html>")
    parts.append('<html lang="en"><head><meta charset="utf-8">'
                 "<title>%s</title></head>" % bench)
    parts.append('<body style="background:#0d1117;color:#e6edf3;'
                 'font-family:monospace;padding:16px">')
    parts.append("<h1>%s</h1>" % bench)
    worst = env["worst_accuracy"]
    parts.append('<p class="verdict">verdict: %s — worst-model '
                 'accuracy %.4f vs min %.2f (inclusive, 1e-12 tol)</p>'
                 % (env["verdict"], worst, env["thresholds"]["min_acc"]))
    c = env["census"]
    diag = sum(env["matrix"][s][s] for s in SEVERITIES)
    parts.append("<figure>")
    parts.append("<figcaption>%d rows across %d models and %d classes; "
                 "pooled accuracy %.4f; worst-model accuracy %.4f; "
                 "diagonal TPs %d.</figcaption>"
                 % (c["n_rows"], c["n_models"], c["n_classes"],
                    env["accuracy"], worst, diag))
    parts.append("<table><caption>predicted vs actual severity counts "
                 "(pooled)</caption>")
    parts.append('<thead><tr><th scope="col">pred \\ actual</th>%s'
                 "</tr></thead>"
                 % "".join('<th scope="col">%s</th>' % s
                           for s in SEVERITIES))
    for p in SEVERITIES:
        cells = "".join('<td%s>%d</td>'
                        % (' class="diag"' if p == a else "",
                           env["matrix"][p][a])
                        for a in SEVERITIES)
        parts.append('<tr><th scope="row">%s</th>%s</tr>' % (p, cells))
    parts.append("</table>")
    parts.append("</figure>")
    parts.append("<table><caption>per-class precision / recall / F1 "
                 "(pooled)</caption>")
    parts.append('<thead><tr>%s</tr></thead>'
                 % "".join('<th scope="col">%s</th>' % s
                           for s in ("severity", "precision", "recall",
                                     "f1", "support", "predicted")))
    for cl in env["classes"]:
        parts.append('<tr><th scope="row">%s</th><td>%.4f</td>'
                     "<td>%.4f</td><td>%.4f</td><td>%d</td>"
                     "<td>%d</td></tr>"
                     % (cl["severity"], cl["precision"], cl["recall"],
                        cl["f1"], cl["support"], cl["predicted"]))
    parts.append("</table>")
    parts.append("<table><caption>per-model accuracy</caption>")
    parts.append('<thead><tr>%s</tr></thead>'
                 % "".join('<th scope="col">%s</th>' % s
                           for s in ("model", "rows", "accuracy")))
    for pm in env["models"]:
        parts.append('<tr><th scope="row">%s</th><td>%d</td>'
                     "<td>%.4f</td></tr>"
                     % (html.escape(pm["model"]), pm["n"],
                        pm["accuracy"]))
    parts.append("</table>")
    parts.append("</body></html>")
    return "\n".join(parts)


def run(text: str, name=None, min_acc=None):
    rows = parse(text)
    nm = DEFAULT_NAME if name is None else name
    if not isinstance(nm, str) or not nm.strip():
        raise HsmError("bad_name", "name must be a non-empty string")
    nm = nm.strip()
    if min_acc is None:
        min_acc = DEFAULT_MIN_ACC
    else:
        min_acc = _num(min_acc, 0.0, 1.0, "bad_min_acc")
    env = _envelope(rows, nm, min_acc)
    doc = render_html(env)
    env["html_sha256"] = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    return env, doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Eval hallucination-severity confusion matrix "
                    "(CSV -> zero-CDN HTML report + envelope JSON).")
    ap.add_argument("csv_path", help="input rows CSV")
    ap.add_argument("--min-acc", type=float, default=None,
                    help="worst-model accuracy gate (default %.2f)"
                         % DEFAULT_MIN_ACC)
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
        env, doc = run(text, name=a.name, min_acc=a.min_acc)
    except HsmError as exc:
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
