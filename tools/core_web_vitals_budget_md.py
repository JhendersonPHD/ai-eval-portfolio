#!/usr/bin/env python3
"""core_web_vitals_budget_md.py — Core Web Vitals budget auditor (JSON -> MD).

Schema: l3-portfolio/cwv-budget-audit/v1. Pure stdlib, zero external CDN.

Input spec JSON:
  {"schema": "l3-portfolio/cwv-budget-audit/v1",
   "title": "...",
   "origin": str (OPTIONAL, default ""),
   "metrics": {"lcp": num, "cls": num, "inp": num},
   "budgets": {"lcp": num, "cls": num, "inp": num} (OPTIONAL, positive numbers)}

Output: a concise Markdown audit report on stdout — one table row per vital
(value, band, budget, status) + one overall verdict line.

LAWS
  SCHEMA/TITLE/METRICS/ENTRY fail-closed kinds (rc 2), first failure wins.
  METRICS              all three keys lcp/cls/inp REQUIRED; values finite
                       numbers >= 0 (bools rejected).
  BANDS                Google Web Vitals two-boundary thresholds,
                       boundary-INCLUSIVE into the BETTER band:
                         LCP  GOOD <=2500 ms,  NEEDS-WORK <=4000 ms, else POOR
                         CLS  GOOD <=0.1,      NEEDS-WORK <=0.25,  else POOR
                         INP  GOOD <=200 ms,   NEEDS-WORK <=500 ms, else POOR
                       (sources: web.dev Core Web Vitals thresholds, as
                       mirrored by flareapp.io/docs/flare/performance/web-vitals
                       and the LobeHub core-web-vitals-audit skill).
  METRIC-ORDER         rows render LCP, CLS, INP — always that order.
  BUDGET               optional per-metric positive budget; WITHIN iff
                       value <= budget (boundary inclusive); over_pct =
                       100*(value-budget)/budget, "%+.1f%%" when OVER.
  VERDICT              any POOR -> BLOCKED; else all-three-GOOD and
                       zero-over -> ON-BUDGET; else AT-RISK.
  MD-FORMAT            "# {title}" + optional "Origin: {origin}" line +
                       pinned 5-column table + "**Overall: {verdict}** —
                       {good}/3 good, {over} over budget."
  DETERMINISM          no clock, no randomness; byte-identical re-renders.

rc: 0 ok; 2 fail-closed kinds: usage, bad-spec-json, bad-schema, bad-title,
bad-metrics, missing-lcp, missing-cls, missing-inp, bad-value, bad-budget.
"""

from __future__ import annotations

import json
import sys

SCHEMA = "l3-portfolio/cwv-budget-audit/v1"

# (good_max, needs_work_max, unit_suffix) — boundary-INCLUSIVE good band.
BANDS = {
    "lcp": (2500.0, 4000.0, " ms"),
    "cls": (0.1, 0.25, ""),
    "inp": (200.0, 500.0, " ms"),
}
ORDER = ["lcp", "cls", "inp"]
LABELS = {"lcp": "LCP", "cls": "CLS", "inp": "INP"}

VERDICTS = {"ON-BUDGET": "ON-BUDGET", "AT-RISK": "AT-RISK", "BLOCKED": "BLOCKED"}


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def band_for(key: str, v: float) -> str:
    good, niw, _ = BANDS[key]
    if v <= good:
        return "GOOD"
    if v <= niw:
        return "NEEDS-WORK"
    return "POOR"


def _num(v: object, kind: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Fail(kind)
    f = float(v)
    if f != f or f in (float("inf"), float("-inf")) or f < 0:
        raise Fail(kind)
    return f


def validate(spec: object, title_override: str | None) -> tuple[str, str, dict, dict]:
    """Return (title, origin, values, budgets)."""
    if not isinstance(spec, dict):
        raise Fail("bad-schema")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")
    title = title_override if title_override is not None else spec.get("title")
    if not isinstance(title, str) or not title.strip():
        raise Fail("bad-title")
    origin = spec.get("origin", "")
    if not isinstance(origin, str):
        raise Fail("bad-title")
    metrics = spec.get("metrics")
    if not isinstance(metrics, dict):
        raise Fail("bad-metrics")
    values: dict[str, float] = {}
    for key in ORDER:
        if key not in metrics:
            raise Fail("missing-" + key)
        values[key] = _num(metrics[key], "bad-value")
    budgets: dict[str, float] = {}
    raw_budgets = spec.get("budgets", {})
    if not isinstance(raw_budgets, dict):
        raise Fail("bad-budget")
    for key in ORDER:
        if key in raw_budgets:
            b = _num(raw_budgets[key], "bad-budget")
            if b == 0:
                raise Fail("bad-budget")
            budgets[key] = b
    return title, origin, values, budgets


def audit(spec: object, title_override: str | None = None) -> tuple[str, dict]:
    """Return (markdown, payload). Raises Fail(kind) on the first violation."""
    title, origin, values, budgets = validate(spec, title_override)

    rows: list[dict] = []
    good = poor = over = 0
    for key in ORDER:
        v = values[key]
        band = band_for(key, v)
        good += band == "GOOD"
        poor += band == "POOR"
        row = {
            "metric": LABELS[key],
            "value": v,
            "band": band,
            "budget": budgets.get(key),
            "status": "—",
            "over_pct": None,
        }
        if key in budgets:
            b = budgets[key]
            if v <= b:
                row["status"] = "WITHIN"
            else:
                row["status"] = "OVER"
                row["over_pct"] = 100.0 * (v - b) / b
                over += 1
        rows.append(row)

    if poor >= 1:
        verdict = "BLOCKED"
    elif good == 3 and over == 0:
        verdict = "ON-BUDGET"
    else:
        verdict = "AT-RISK"

    lines: list[str] = ["# %s" % title, ""]
    if origin:
        lines += ["Origin: %s" % origin, ""]
    lines += [
        "| Metric | Value | Band | Budget | Status |",
        "|---|---|---|---|---|",
    ]
    for key, row in zip(ORDER, rows):
        suffix = BANDS[key][2]
        val_s = "%g%s" % (row["value"], suffix)
        bud_s = ("%g%s" % (row["budget"], suffix)) if row["budget"] is not None else "—"
        lines.append(
            "| %s | %s | %s | %s | %s |"
            % (row["metric"], val_s, row["band"], bud_s, row["status"])
        )
    lines += [
        "",
        "**Overall: %s** — %d/3 good, %d over budget." % (verdict, good, over),
    ]
    md = "\n".join(lines) + "\n"

    payload = {
        "schema": SCHEMA,
        "title": title,
        "origin": origin,
        "metrics": {
            row["metric"].lower(): {
                "value": row["value"],
                "band": row["band"],
                "budget": row["budget"],
                "status": row["status"],
                "over_pct": row["over_pct"],
            }
            for row in rows
        },
        "overall": {"verdict": verdict, "good": good, "poor": poor, "over": over},
        "bytes": len(md.encode("utf-8")),
    }
    return md, payload


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    title_override: str | None = None
    as_json = False
    pos: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            as_json = True
            i += 1
        elif a == "--title" and i + 1 < len(argv):
            title_override = argv[i + 1]
            i += 2
        else:
            pos.append(a)
            i += 1
    if len(pos) != 1:
        print("usage: core_web_vitals_budget_md.py <spec.json> [--json] [--title T]", file=sys.stderr)
        return 2
    try:
        with open(pos[0], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError):
        print("core_web_vitals_budget_md: bad-spec-json", file=sys.stderr)
        return 2
    try:
        md, payload = audit(spec, title_override)
    except Fail as f:
        print("core_web_vitals_budget_md: %s" % f.kind, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        sys.stdout.write(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())