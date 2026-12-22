#!/usr/bin/env python3
"""W309 — cohen_kappa_md.py: Cohen kappa & confusion table CLI (JSON -> Markdown).

Pure-stdlib. Reads a dual-rater label payload (JSON) and emits a Markdown
judge-agreement report: percent agreement, Cohen's kappa, a confusion
matrix (rows = rater A, columns = rater B), and per-item violations.
No third-party imports, no network.

Payload shape::

    {"title": str?, "raters": [str, str]?,
     "pairs": [{"a": str, "b": str}, ...]}

Statistical laws pinned by test_kappa_confusion_md.py (25 tests):
  - po   = agreements / n                     (percent agreement, 1 dp)
  - pe   = sum(marg_a[l] * marg_b[l]) / n^2   (chance agreement)
  - kappa = (po - pe) / (1 - pe)              (3 dp); pe == 1.0 -> 0/0 law:
    kappa = po (single label used by both raters)
  - Landis-Koch-style interpretation bands on the RAW kappa, inclusive:
    <0 Poor, <=0.20 Slight, <=0.40 Fair, <=0.60 Moderate,
    <=0.80 Substantial, else Almost perfect.
  - Violations never block scoring; each malformed item yields exactly one
    {row, kind, detail} record; sorted by (kind, str(detail)).

Citations (search_hub --mode web, 2026-12-21):
  https://casrai.org/guides/cohens-kappa  (formula + pe law)
  https://www.statscalculators.com/interrater-reliability (bands)
  https://metricgate.com (Landis-Koch strata)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/cohen-kappa-md/v1"

DEFAULT_RATERS = ("judge-a", "judge-b")

# Synthetic smoke payload: pass/pass x6, pass/fail x2, fail/pass x1,
# fail/fail x3 -> n=12, agreements=9, disagreements=3, po=75.0,
# pe=76/144, kappa=0.470588... -> 0.471 "Moderate".
DEFAULT_PAIRS = (
    [{"a": "pass", "b": "pass"}] * 6
    + [{"a": "pass", "b": "fail"}] * 2
    + [{"a": "fail", "b": "pass"}]
    + [{"a": "fail", "b": "fail"}] * 3
)


def interpret(kappa: float) -> str:
    """Landis-Koch-style band for a RAW kappa value (inclusive bounds)."""
    if kappa < 0:
        return "Poor"
    if kappa <= 0.20:
        return "Slight"
    if kappa <= 0.40:
        return "Fair"
    if kappa <= 0.60:
        return "Moderate"
    if kappa <= 0.80:
        return "Substantial"
    return "Almost perfect"


def compute(payload: dict) -> dict:
    """Score a dual-rater payload. Never blocks on violations."""
    raters_raw = payload.get("raters")
    if (isinstance(raters_raw, (list, tuple)) and len(raters_raw) == 2
            and all(isinstance(r, str) for r in raters_raw)):
        raters = (raters_raw[0], raters_raw[1])
    else:
        raters = DEFAULT_RATERS

    pairs = payload.get("pairs")
    if not isinstance(pairs, list):
        pairs = []

    violations = []
    valid = []
    for row, item in enumerate(pairs):
        if not isinstance(item, dict):
            violations.append({"row": row, "kind": "item_not_object",
                               "detail": str(item)})
            continue
        missing = [key for key in ("a", "b") if key not in item]
        if missing:
            violations.append({"row": row, "kind": "item_missing_label",
                               "detail": ",".join(missing)})
            continue
        if not isinstance(item["a"], str) or not isinstance(item["b"], str):
            bad = item["a"] if not isinstance(item["a"], str) else item["b"]
            violations.append({"row": row, "kind": "label_not_string",
                               "detail": str(bad)})
            continue
        valid.append((item["a"], item["b"]))
    violations.sort(key=lambda v: (v["kind"], str(v["detail"])))

    labels = sorted({a for a, _ in valid} | {b for _, b in valid})
    marg_a = {lab: 0 for lab in labels}
    marg_b = {lab: 0 for lab in labels}
    confusion = {a: {b: 0 for b in labels} for a in labels}
    for a, b in valid:
        marg_a[a] += 1
        marg_b[b] += 1
        confusion[a][b] += 1

    n = len(valid)
    agreements = sum(confusion[lab][lab] for lab in labels)
    disagreements = n - agreements
    po_frac = (agreements / n) if n else 0.0
    percent_agreement = round(po_frac * 100.0, 1)
    pe = (sum(marg_a[lab] * marg_b[lab] for lab in labels) / (n * n)) if n else 0.0
    if n == 0:
        kappa_raw = 0.0
    elif pe == 1.0:
        kappa_raw = po_frac  # 0/0 law: single label -> kappa = po
    else:
        kappa_raw = (po_frac - pe) / (1.0 - pe)
    kappa = round(kappa_raw, 3)

    return {
        "n": n,
        "agreements": agreements,
        "disagreements": disagreements,
        "percent_agreement": percent_agreement,
        "kappa": kappa,
        "interpretation": interpret(kappa_raw),
        "labels": labels,
        "confusion": confusion,
        "marginals_a": marg_a,
        "marginals_b": marg_b,
        "violations": violations,
        "raters": raters,
    }


def _esc(label: str) -> str:
    """Escape a label for a Markdown table cell."""
    return label.replace("|", "\\|").replace("\n", " ")


def render_md(result: dict, title: str | None = None) -> str:
    """Render a scored result as Markdown (deterministic byte output)."""
    ra, rb = result["raters"]
    n = result["n"]
    if title is None:
        title = f"{ra} vs {rb} (n={n})"
    lines = [f"# Judge agreement — {title}", ""]
    if n == 0:
        lines.append("_No pairs to score._")
        return "\n".join(lines) + "\n"

    lines.append(f"- Raters: {ra} vs {rb}")
    lines.append(f"- Items: {n} | Agreements: {result['agreements']} "
                 f"({result['percent_agreement']}%) | "
                 f"Disagreements: {result['disagreements']}")
    lines.append(f"- Cohen kappa: {result['kappa']} "
                 f"({result['interpretation']})")
    lines.append("")
    lines.append("## Confusion matrix (rows = A, columns = B)")
    lines.append("")

    labels = result["labels"]
    header = ("| " + _esc(ra) + " \\ " + _esc(rb) + " |"
              + "".join(" " + _esc(lab) + " |" for lab in labels))
    lines.append(header)
    lines.append("|---|" + "".join("---:|" for _ in labels))
    for lab in labels:
        row = result["confusion"][lab]
        lines.append("| " + _esc(lab) + " |"
                     + "".join(" " + str(row[col]) + " |" for col in labels))

    if result["violations"]:
        lines.append("")
        lines.append(f"## Violations ({len(result['violations'])})")
        lines.append("")
        for v in result["violations"]:
            lines.append(f"- row {v['row']}: {v['kind']} — {v['detail']}")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    """CLI entry point. 0 = scored, 1 = bad input, 2 = zero scorable pairs."""
    ap = argparse.ArgumentParser(
        prog="cohen_kappa_md",
        description=("Cohen kappa + confusion table from dual-rater "
                     "JSON labels (pure stdlib)."))
    ap.add_argument("--json", help="payload JSON path (default: synthetic pairs)")
    ap.add_argument("--title", help="report title (overrides payload title)")
    ap.add_argument("--out", help="write Markdown here (stdout stays empty)")
    ap.add_argument("--report", action="store_true",
                    help="emit JSON summary on stderr")
    args = ap.parse_args(argv)

    if args.json:
        try:
            with open(args.json, encoding="utf-8") as fh:
                payload = json.load(fh)
        except (OSError, ValueError):
            print(f"error: unreadable or invalid JSON: {args.json}",
                  file=sys.stderr)
            return 1
        if not isinstance(payload, dict):
            print("error: top-level JSON must be an object", file=sys.stderr)
            return 1
        if not isinstance(payload.get("pairs"), list):
            print("error: 'pairs' must be a list", file=sys.stderr)
            return 1
    else:
        payload = {"pairs": DEFAULT_PAIRS}

    result = compute(payload)
    title = args.title or payload.get("title")
    md = render_md(result, title=title if isinstance(title, str) else None)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    else:
        sys.stdout.write(md)

    if args.report:
        report = {
            "schema": SCHEMA,
            "n": result["n"],
            "agreements": result["agreements"],
            "disagreements": result["disagreements"],
            "percent_agreement": result["percent_agreement"],
            "kappa": result["kappa"],
            "interpretation": result["interpretation"],
            "violations": len(result["violations"]),
            "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        }
        sys.stderr.write(json.dumps(report, sort_keys=True) + "\n")

    return 2 if result["n"] == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
