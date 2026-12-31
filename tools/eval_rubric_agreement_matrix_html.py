#!/usr/bin/env python3
"""eval_rubric_agreement_matrix_html — JSONL->HTML inter-rater agreement matrix card.

Pure-Python stdlib CLI. Reads synthetic grader-pair judgments (one JSON object
per line: item_id, rater_a, rater_b), computes exact-Fraction Cohen kappa plus
the disagreement confusion matrix, and renders a zero-CDN accessible HTML card.

Laws:
  - JSONL headerless; each record needs item_id (non-empty, unique), rater_a,
    rater_b (non-empty strings). Label universe = sorted union of observed.
  - po = agreement_count / n_items; pe = sum_c p_a(c) * p_b(c) (exact Fractions).
  - kappa = (po - pe) / (1 - pe); when pe == 1 (degenerate single-category
    marginals, which force po == 1) kappa := 1 and a finding is raised.
  - Confusion matrix rows = rater_a labels, cols = rater_b labels; the
    diagonal is agreement, every off-diagonal cell is a disagreement cell.
    largest_disagreement_cell = max count, ties broken by (label_a, label_b).
  - Landis-Koch bands on exact Fractions: <=0 poor, (0,0.20] slight,
    (0.20,0.40] fair, (0.40,0.60] moderate, (0.60,0.80] substantial,
    (0.80,1.00] almost perfect.
  - Gate: kappa < --min-kappa (default 0.60, exclusive) breaches.
  - rc 0 PASS / 1 advisory (findings only) / 2 structural / 3 gate breach /
    4 gate breach + --fail-on-verdict.
  - Envelope: schema l3-portfolio/eval-rubric-agreement-matrix/v1, html_sha256
    of the page, NO timestamps, record-order invariant (sort_keys, disagreement
    list sorted by item_id).

Exit codes: 0 ok, 1 advisory, 2 structural, 3 breach, 4 breach+fail-on-verdict.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import sys
from fractions import Fraction

SCHEMA = "l3-portfolio/eval-rubric-agreement-matrix/v1"
GENERATOR = "eval_rubric_agreement_matrix_html"
PREFIX = "eam"
MAX_RECORDS = 400
DEFAULT_MIN_KAPPA = Fraction(60, 100)  # 0.60, Landis-Koch substantial floor

_KAPPA_RE = re.compile(r"^-?\d+(?:\.\d+)?$")


class Structural(Exception):
    """rc-2 failure with a bad_* code."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


def _frac(text: str, code: str) -> Fraction:
    s = text.strip()
    if not _KAPPA_RE.match(s):
        raise Structural(code, text)
    return Fraction(s)


def _fixed4(fr: Fraction) -> str:
    """HALF-UP 4-decimal display of an exact Fraction; '-' prefix for negatives."""
    neg = fr < 0
    scaled = abs(fr) * 10000
    whole, rem = divmod(scaled.numerator, scaled.denominator)
    # HALF-UP on the remainder
    if rem * 2 >= scaled.denominator:
        whole += 1
    digits = str(whole).rjust(5, "0")
    out = f"{digits[:-4]}.{digits[-4:]}"
    return ("-" + out) if neg else out


def _band(kappa: Fraction) -> str:
    if kappa <= 0:
        return "poor"
    if kappa <= Fraction(20, 100):
        return "slight"
    if kappa <= Fraction(40, 100):
        return "fair"
    if kappa <= Fraction(60, 100):
        return "moderate"
    if kappa <= Fraction(80, 100):
        return "substantial"
    return "almost perfect"


def load_records(path: str) -> list[dict]:
    try:
        with open(path, encoding="utf-8-sig") as fh:
            raw = fh.read()
    except OSError:
        raise Structural("bad_name", path)
    records: list[dict] = []
    seen: set[str] = set()
    for lineno, line in enumerate(raw.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            raise Structural("bad_json", f"line {lineno}")
        if not isinstance(obj, dict):
            raise Structural("bad_record", f"line {lineno}")
        item_id = obj.get("item_id")
        ra = obj.get("rater_a")
        rb = obj.get("rater_b")
        if not isinstance(item_id, str) or not item_id.strip():
            raise Structural("bad_item_id", f"line {lineno}")
        if not isinstance(ra, str) or not ra.strip():
            raise Structural("bad_label", f"line {lineno} rater_a")
        if not isinstance(rb, str) or not rb.strip():
            raise Structural("bad_label", f"line {lineno} rater_b")
        if item_id in seen:
            raise Structural("bad_item_id", f"duplicate {item_id!r}")
        seen.add(item_id)
        records.append({"item_id": item_id, "rater_a": ra, "rater_b": rb})
    if not records:
        raise Structural("empty", path)
    if len(records) > MAX_RECORDS:
        raise Structural("bad_max_records", f"{len(records)} > {MAX_RECORDS}")
    return records


def compute(records: list[dict]) -> dict:
    n = len(records)
    labels = sorted({r["rater_a"] for r in records} | {r["rater_b"] for r in records})
    idx = {lab: i for i, lab in enumerate(labels)}
    m = len(labels)
    counts = [[0] * m for _ in range(m)]  # counts[a][b]
    agrees = 0
    for r in records:
        ia, ib = idx[r["rater_a"]], idx[r["rater_b"]]
        counts[ia][ib] += 1
        if ia == ib:
            agrees += 1
    po = Fraction(agrees, n)
    pe = Fraction(0)
    for c in range(m):
        col_a = sum(counts[c][j] for j in range(m))  # rater_a == label c
        col_b = sum(counts[j][c] for j in range(m))  # rater_b == label c
        pe += Fraction(col_a, n) * Fraction(col_b, n)
    findings: list[str] = []
    if pe == 1:
        kappa = Fraction(1)
        findings.append("degenerate_marginals: both raters single-category; pe=1, kappa fixed to 1")
    else:
        kappa = (po - pe) / (1 - pe)
    disagreements = sorted(
        (
            {"item_id": r["item_id"], "rater_a": r["rater_a"], "rater_b": r["rater_b"]}
            for r in records
            if r["rater_a"] != r["rater_b"]
        ),
        key=lambda d: d["item_id"],
    )
    disagree_count = len(disagreements)
    # largest disagreement cell (off-diagonal), ties by (label_a, label_b)
    best = None
    best_key = None
    for ia in range(m):
        for ib in range(m):
            if ia == ib or counts[ia][ib] == 0:
                continue
            key = (-counts[ia][ib], labels[ia], labels[ib])
            if best_key is None or key < best_key:
                best_key = key
                best = {"label_a": labels[ia], "label_b": labels[ib], "count": counts[ia][ib]}
    return {
        "n_items": n,
        "n_labels": m,
        "labels": labels,
        "counts": counts,
        "agree_count": agrees,
        "disagree_count": disagree_count,
        "po": po,
        "pe": pe,
        "kappa": kappa,
        "findings": findings,
        "disagreements": disagreements,
        "largest_disagreement_cell": best,
        "band": _band(kappa),
    }


def render_card(title: str, res: dict, min_kappa: Fraction, passed: bool) -> str:
    e = html.escape
    labels = res["labels"]
    counts = res["counts"]
    m = len(labels)
    n = res["n_items"]
    verdict = "KAPPA PASS" if passed else "KAPPA FAIL"
    vclass = "pass" if passed else "fail"
    k4 = _fixed4(res["kappa"])
    po4 = _fixed4(res["po"])
    pe4 = _fixed4(res["pe"])
    tol4 = _fixed4(min_kappa)
    parts: list[str] = []
    parts.append("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">")
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    parts.append(f"<title>{e(title)}</title>")
    parts.append(
        "<style>"
        "body{font-family:system-ui,sans-serif;background:#111418;color:#e8eaed;margin:0;padding:1.5rem;}"
        ".card{max-width:60rem;margin:0 auto;background:#1b1f24;border:1px solid #2c3138;border-radius:12px;padding:1.5rem;}"
        "h1{font-size:1.3rem;margin:0 0 .75rem;}"
        ".banner{display:inline-block;padding:.35rem .8rem;border-radius:999px;font-weight:700;}"
        ".pass{background:#1d3a24;color:#7ee2a0;}.fail{background:#3a1d22;color:#f2a0a8;}"
        ".stats{display:flex;flex-wrap:wrap;gap:1rem;margin:1rem 0;}"
        ".stat{background:#22262c;border:1px solid #2c3138;border-radius:8px;padding:.6rem .9rem;min-width:9rem;}"
        ".stat b{display:block;font-size:1.15rem;}.stat span{font-size:.75rem;color:#9aa0a6;}"
        "table{border-collapse:collapse;width:100%;margin:.75rem 0;font-size:.9rem;}"
        "caption{text-align:left;color:#9aa0a6;padding:.25rem 0;}"
        "th,td{border:1px solid #2c3138;padding:.35rem .55rem;text-align:center;}"
        "th{background:#22262c;}"
        "td.diag{background:#1d3a24;}td.dis{background:#2a2022;}"
        ".findings{color:#e6c07b;}"
        "footer{color:#6b7280;font-size:.75rem;margin-top:1rem;}"
        "</style>\n</head>\n<body>\n<main class=\"card\">\n"
    )
    parts.append(f"<h1>{e(title)}</h1>")
    parts.append(f'<p><span class="banner {vclass}">{e(verdict)}</span></p>')
    parts.append('<div class="stats">')
    for val, name in (
        (k4, "Cohen kappa"),
        (po4, "observed agreement po"),
        (pe4, "expected agreement pe"),
        (f"{res['band']}", "Landis-Koch band"),
        (f"{res['agree_count']}/{n}", "agree / items"),
        (f"{res['disagree_count']}/{n}", "disagree / items"),
        (f">= {tol4}", "min-kappa gate"),
    ):
        parts.append(f'<div class="stat"><b>{e(val)}</b><span>{e(name)}</span></div>')
    parts.append("</div>")
    # confusion matrix
    parts.append('<h2>Confusion matrix (rater_a rows x rater_b cols)</h2>')
    parts.append("<table>")
    parts.append("<caption>Cell counts; diagonal cells are agreement, off-diagonal cells are disagreement.</caption>")
    parts.append("<thead><tr><th scope=\"col\">rater_a \\ rater_b</th>")
    for lab in labels:
        parts.append(f'<th scope="col">{e(lab)}</th>')
    parts.append("</tr></thead>\n<tbody>")
    for ia, lab in enumerate(labels):
        parts.append(f'<tr><th scope="row">{e(lab)}</th>')
        for ib in range(m):
            cls = "diag" if ia == ib else ("dis" if counts[ia][ib] else "")
            parts.append(f'<td class="{cls}">{counts[ia][ib]}</td>')
        parts.append("</tr>")
    parts.append("</tbody>\n</table>")
    # disagreement census
    off = [
        {"label_a": labels[ia], "label_b": labels[ib], "count": counts[ia][ib]}
        for ia in range(m)
        for ib in range(m)
        if ia != ib and counts[ia][ib]
    ]
    off.sort(key=lambda d: (-d["count"], d["label_a"], d["label_b"]))
    parts.append("<h2>Disagreement cells</h2>")
    parts.append("<table>")
    parts.append("<caption>Off-diagonal confusion cells, largest first.</caption>")
    parts.append('<thead><tr><th scope="col">rater_a</th><th scope="col">rater_b</th><th scope="col">count</th><th scope="col">share of items</th></tr></thead>\n<tbody>')
    for d in off:
        share = _fixed4(Fraction(d["count"], n))
        parts.append(
            f'<tr><td>{e(d["label_a"])}</td><td>{e(d["label_b"])}</td>'
            f'<td>{d["count"]}</td><td>{share}</td></tr>'
        )
    parts.append("</tbody>\n</table>")
    # per-item disagreements
    parts.append("<h2>Per-item disagreements</h2>")
    parts.append("<table>")
    parts.append("<caption>Every item where the two graders disagreed, sorted by item_id.</caption>")
    parts.append('<thead><tr><th scope="col">item_id</th><th scope="col">rater_a</th><th scope="col">rater_b</th></tr></thead>\n<tbody>')
    for d in res["disagreements"]:
        parts.append(
            f'<tr><td>{e(d["item_id"])}</td><td>{e(d["rater_a"])}</td><td>{e(d["rater_b"])}</td></tr>'
        )
    parts.append("</tbody>\n</table>")
    if res["findings"]:
        parts.append('<h2>Findings</h2>\n<ul class="findings">')
        for f in res["findings"]:
            parts.append(f"<li>{e(f)}</li>")
        parts.append("</ul>")
    parts.append(
        f'<footer>generator {e(GENERATOR)} · schema {e(SCHEMA)} · exact Fraction math, '
        f"HALF-UP 4dp display · no timestamps, record-order invariant</footer>\n"
    )
    parts.append("</main>\n</body>\n</html>\n")
    return "".join(parts)


def build_envelope(title: str, res: dict, min_kappa: Fraction, page: str, rc: int, verdict: str) -> dict:
    return {
        "schema": SCHEMA,
        "generator": GENERATOR,
        "title": title,
        "n_items": res["n_items"],
        "n_labels": res["n_labels"],
        "labels": res["labels"],
        "confusion": {
            "rows_rater_a": res["labels"],
            "cols_rater_b": res["labels"],
            "counts": res["counts"],
        },
        "agree_count": res["agree_count"],
        "disagree_count": res["disagree_count"],
        "po": float(res["po"]),
        "pe": float(res["pe"]),
        "kappa": float(res["kappa"]),
        "band": res["band"],
        "largest_disagreement_cell": res["largest_disagreement_cell"],
        "disagreements": res["disagreements"],
        "findings": res["findings"],
        "gate": {"min_kappa": float(min_kappa), "passed": res["kappa"] >= min_kappa},
        "verdict": verdict,
        "rc": rc,
        "html_sha256": hashlib.sha256(page.encode("utf-8")).hexdigest(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("jsonl_file")
    ap.add_argument("--title", default="Eval rubric inter-rater agreement matrix")
    ap.add_argument("--out")
    ap.add_argument("--format", choices=("html", "json", "both"), default="html")
    ap.add_argument("--min-kappa", default="0.60")
    ap.add_argument("--report", action="store_true", help="print one summary line to stderr")
    ap.add_argument("--fail-on-verdict", action="store_true")
    args = ap.parse_args(argv)

    if not args.title.strip():
        print(f"{PREFIX}: rc=2 verdict=STRUCTURAL code=bad_title", file=sys.stderr)
        return 2
    try:
        min_kappa = _frac(args.min_kappa, "bad_min_kappa")
    except Structural as exc:
        print(f"{PREFIX}: rc=2 verdict=STRUCTURAL code={exc.code}", file=sys.stderr)
        return 2

    try:
        records = load_records(args.jsonl_file)
        res = compute(records)
    except Structural as exc:
        print(f"{PREFIX}: rc=2 verdict=STRUCTURAL code={exc.code}", file=sys.stderr)
        return 2

    passed = res["kappa"] >= min_kappa
    verdict = "KAPPA PASS" if passed else "KAPPA FAIL"
    if passed:
        rc = 1 if res["findings"] else 0
    else:
        rc = 4 if args.fail_on_verdict else 3

    page = render_card(args.title, res, min_kappa, passed)
    env = build_envelope(args.title, res, min_kappa, page, rc, verdict)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(page)
    if args.format in ("html", "both"):
        print(page, end="")
    if args.format in ("json", "both"):
        print(json.dumps(env, sort_keys=True, indent=2))
    if args.report:
        print(
            f"{PREFIX}: rc={rc} verdict={verdict} items={res['n_items']} "
            f"kappa={_fixed4(res['kappa'])} disagree={res['disagree_count']}",
            file=sys.stderr,
        )
    return rc


if __name__ == "__main__":
    sys.exit(main())
