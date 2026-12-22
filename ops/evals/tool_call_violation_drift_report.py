#!/usr/bin/env python3
"""W280 — tool-call argument schema violation drift report (JSONL -> MD).

Reads synthetic LLM tool-call traces (one JSON object per line: call_id,
family, version, tool, ok, violations[{kind, arg, expected?, found?}])
and renders a Markdown drift report BY MODEL FAMILY:

* a summary strip (records, families x versions, violations, overall rate,
  worst family) plus a verdict banner
* a per-family census table (calls / violations / rates per version and
  the first->last drift delta)
* a kind census (extra_arg / missing_key / wrong_type, fixed KIND_ORDER)
* a DRIFT section classifying every family improved / worsened / flat /
  n-a (single-version families never worsen)
* worst-family violation detail (call_id, kind, arg, expected -> found)
* laws and provenance with scheme-less citations

LAWS:

ORDER LAW: families sort alphabetically; kinds render in fixed
  KIND_ORDER (extra_arg, missing_key, wrong_type); versions sort as
  strings; all independent of JSONL line order.
RATE LAW: rate = violations / calls rounded to 3 decimals; n/a when a
  family-version has zero calls.
DRIFT LAW: delta = last-version rate - first-version rate (3 decimals);
  worsened iff delta > 0; a single-version family has delta n/a and
  never worsens.
VERDICT LAW: PASS iff no family worsened AND the worst last-version
  rate <= WORST_MAX (0.25); otherwise FAIL.
VALIDATION LAW: unknown kind, ok != (no violations), negative counts,
  or empty family/version -> rc 3 with the offending call_id.
GATE LAW: --fail-on-worst-family N -> rc 4 when the worst last-version
  rate > N; N < 0 is rc 3; an all-n/a census never fires.
DETERMINISM LAW: same input bytes -> byte-identical MD; --json exports
  the envelope (schema l3-portfolio/tool-call-violation-drift/v1).
ZERO-HTTP LAW: citations are scheme-less text; no literal http in MD.

Return codes: 0 PASS, 3 FAIL verdict or validation, 4 gate.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_IN = ROOT / "ops" / "evals" / "tool_call_violation_drift_example.jsonl"
DEFAULT_OUT = ROOT / "runs" / "tool-call-violation-drift" / "report.md"
DEFAULT_TITLE = "tool-call argument violation drift"
SCHEMA = "l3-portfolio/tool-call-violation-drift/v1"

KIND_ORDER = ["extra_arg", "missing_key", "wrong_type"]
WORST_MAX = 0.25

CITATIONS = [
    "jsonic.io/guides/json-llm-output",
    "arxiv.org/html/2403.12196",
    "futureagi.com/blog/what-is-llm-evaluator-2026",
    "shahidmalla.com/blog/llm-function-calling",
]


def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;"))


def _rate(viol: int, calls: int):
    if calls <= 0:
        return None
    return round(viol / calls, 3)


def load_records(path: Path) -> list:
    recs = []
    for ln, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"rc 3: {path}:{ln} bad JSON: {exc}")
        cid = str(rec.get("call_id", f"line {ln}"))
        family = rec.get("family")
        version = rec.get("version")
        if not family or not version:
            raise SystemExit(f"rc 3: {cid} missing family/version")
        viols = rec.get("violations") or []
        ok = rec.get("ok")
        if ok != (len(viols) == 0):
            raise SystemExit(f"rc 3: {cid} ok flag disagrees with violations")
        for v in viols:
            kind = v.get("kind")
            if kind not in KIND_ORDER:
                raise SystemExit(f"rc 3: {cid} unknown kind {kind!r}")
        recs.append({"call_id": cid, "family": str(family),
                     "version": str(version), "tool": str(rec.get("tool", "?")),
                     "violations": viols})
    return recs


def build_cen(recs: list) -> dict:
    families = sorted({r["family"] for r in recs})
    versions = sorted({r["version"] for r in recs})
    per_family = {}
    for fam in families:
        fr = [r for r in recs if r["family"] == fam]
        fvers = sorted({r["version"] for r in fr})
        stats = {}
        for v in fvers:
            vr = [r for r in fr if r["version"] == v]
            calls = len(vr)
            viol = sum(len(r["violations"]) for r in vr)
            stats[v] = {"calls": calls, "violations": viol,
                        "rate": _rate(viol, calls)}
        first, last = fvers[0], fvers[-1]
        rf, rl = stats[first]["rate"], stats[last]["rate"]
        if first == last or rf is None or rl is None:
            delta, state = None, "n/a"
        else:
            delta = round(rl - rf, 3)
            state = ("worsened" if delta > 0
                     else "improved" if delta < 0 else "flat")
        per_family[fam] = {"versions": fvers, "stats": stats,
                           "first": first, "last": last,
                           "delta": delta, "state": state}
    kind_census = {}
    for v in versions:
        vr = [r for r in recs if r["version"] == v]
        kind_census[v] = {k: sum(1 for r in vr for x in r["violations"]
                                 if x["kind"] == k)
                          for k in KIND_ORDER}
    total_calls = len(recs)
    total_viol = sum(len(r["violations"]) for r in recs)
    worst_fam, worst_rate = None, None
    for fam in families:
        rl = per_family[fam]["stats"][per_family[fam]["last"]]["rate"]
        if rl is not None and (worst_rate is None or rl > worst_rate):
            worst_fam, worst_rate = fam, rl
    worsened = [f for f in families
                if per_family[f]["state"] == "worsened"]
    verdict = ("PASS" if not worsened
               and (worst_rate is None or worst_rate <= WORST_MAX)
               else "FAIL")
    return {"families": families, "versions": versions,
            "per_family": per_family, "kind_census": kind_census,
            "total_calls": total_calls, "total_violations": total_viol,
            "overall_rate": _rate(total_viol, total_calls),
            "worst_family": worst_fam, "worst_rate": worst_rate,
            "worsened": worsened, "verdict": verdict}


def render_md(title: str, src: Path, cen: dict, recs: list) -> str:
    lines = []
    lines.append(f"# {_esc(title)}")
    lines.append("")
    overall = ("n/a" if cen["overall_rate"] is None
               else f"{cen['overall_rate'] * 100:.1f}%")
    worst = ("none" if cen["worst_family"] is None
             else f"{cen['worst_family']} at "
                  f"{cen['worst_rate'] * 100:.1f}%")
    lines.append(
        f"{cen['total_calls']} tool calls across "
        f"{len(cen['families'])} families x {len(cen['versions'])} versions; "
        f"{cen['total_violations']} violations (overall rate {overall}); "
        f"worst family {worst}.")
    lines.append("")
    if cen["verdict"] == "PASS":
        lines.append("**VERDICT: PASS** — no family worsened and the worst "
                     "last-version rate is within "
                     f"{WORST_MAX * 100:.0f}%.")
    else:
        reasons = []
        if cen["worsened"]:
            reasons.append("worsened: " + ", ".join(cen["worsened"]))
        if (cen["worst_rate"] is not None
                and cen["worst_rate"] > WORST_MAX):
            reasons.append(f"worst {cen['worst_rate'] * 100:.1f}% > "
                           f"{WORST_MAX * 100:.0f}%")
        lines.append("**VERDICT: FAIL** — " + "; ".join(reasons) + ".")
    lines.append("")
    lines.append("## Per-family census")
    lines.append("")
    hdr = "| family | " + " | ".join(
        f"calls {v} | viol {v} | rate {v}" for v in cen["versions"]
    ) + " | delta | state |"
    lines.append(hdr)
    lines.append("|" + "---|" * (3 * len(cen["versions"]) + 3))
    for fam in cen["families"]:
        pf = cen["per_family"][fam]
        cells = [fam]
        for v in cen["versions"]:
            st = pf["stats"].get(v)
            if st is None:
                cells += ["—", "—", "—"]
            else:
                rate = ("n/a" if st["rate"] is None
                        else f"{st['rate'] * 100:.1f}%")
                cells += [str(st["calls"]), str(st["violations"]), rate]
        delta = ("n/a" if pf["delta"] is None
                 else f"{pf['delta'] * 100:+.1f}pp")
        cells += [delta, pf["state"]]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("## Kind census")
    lines.append("")
    lines.append("| kind | " + " | ".join(
        f"{v}" for v in cen["versions"]) + " | delta |")
    lines.append("|" + "---|" * (len(cen["versions"]) + 2))
    for k in KIND_ORDER:
        vals = [cen["kind_census"][v][k] for v in cen["versions"]]
        delta = ("n/a" if len(vals) < 2 else vals[-1] - vals[0])
        lines.append("| " + k + " | " + " | ".join(map(str, vals))
                     + f" | {delta} |")
    lines.append("")
    lines.append("## Drift")
    lines.append("")
    for fam in cen["families"]:
        pf = cen["per_family"][fam]
        rf = pf["stats"][pf["first"]]["rate"]
        rl = pf["stats"][pf["last"]]["rate"]
        fmt = lambda r: "n/a" if r is None else f"{r * 100:.1f}%"
        if pf["delta"] is None:
            lines.append(f"- **{fam}**: {pf['state']} — single-version "
                         f"family ({pf['first']}), no drift measurable.")
        else:
            lines.append(
                f"- **{fam}**: {pf['state']} — {fmt(rf)} -> {fmt(rl)} "
                f"(delta {pf['delta'] * 100:+.1f}pp).")
    lines.append("")
    lines.append("## Worst-family detail")
    lines.append("")
    if cen["worst_family"] is None:
        lines.append("No violations anywhere — nothing to detail.")
    else:
        wf = cen["worst_family"]
        lines.append(f"Family **{wf}** (worst last-version rate "
                     f"{cen['worst_rate'] * 100:.1f}%):")
        lines.append("")
        lines.append("| call_id | version | tool | kind | arg | "
                     "expected -> found |")
        lines.append("|---|---|---|---|---|---|")
        wf_last = cen["per_family"][wf]["last"]
        det = sorted((r for r in recs
                      if r["family"] == wf and r["version"] == wf_last),
                     key=lambda r: r["call_id"])
        for r in det:
            for x in sorted(r["violations"],
                            key=lambda x: KIND_ORDER.index(x["kind"])):
                ef = (f"{x.get('expected', '?')} -> {x.get('found', '?')}"
                      if x["kind"] == "wrong_type" else "—")
                lines.append(f"| {r['call_id']} | {r['version']} | "
                             f"{r['tool']} | {x['kind']} | {x.get('arg', '—')} "
                             f"| {ef} |")
    lines.append("")
    lines.append("## Laws")
    lines.append("")
    lines.append(f"* **ORDER** — families alphabetical, kinds in "
                 f"KIND_ORDER ({', '.join(KIND_ORDER)}), versions "
                 "string-sorted; line order never matters.")
    lines.append("* **RATE** — violations / calls rounded 3dp; n/a on "
                 "zero-call family-versions.")
    lines.append("* **DRIFT** — delta = last - first version rate; "
                 "worsened iff delta > 0; single-version families are "
                 "n/a and never worsen.")
    lines.append(f"* **VERDICT** — PASS iff no family worsened AND worst "
                 f"last-version rate <= {WORST_MAX}.")
    lines.append("* **VALIDATION** — unknown kind, ok/violation "
                 "disagreement, negative counts, empty family/version "
                 "-> rc 3.")
    lines.append("* **GATE** — --fail-on-worst-family N -> rc 4 when the "
                 "worst last-version rate > N; N < 0 is rc 3; an all-n/a "
                 "census never fires.")
    lines.append("* **DETERMINISM** — same input bytes -> byte-identical "
                 "MD; --json exports the envelope.")
    lines.append("* **ZERO-HTTP** — citations are scheme-less text; the "
                 "MD carries no URL scheme.")
    lines.append("")
    lines.append("## Provenance")
    lines.append("")
    src_disp = (str(src.relative_to(Path.cwd()))
                if src.is_relative_to(Path.cwd()) else str(src))
    lines.append(f"* fixture: `{src_disp}` ({cen['total_calls']} records)")
    lines.append(f"* schema: `{SCHEMA}`")
    lines.append("* citations: " + "; ".join(CITATIONS))
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--in", dest="inp", type=Path, default=DEFAULT_IN)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--fail-on-worst-family", type=float, default=None)
    args = ap.parse_args(argv)

    try:
        recs = load_records(args.inp)
    except SystemExit as exc:
        print(exc.code, file=sys.stderr)
        return 3
    if not recs:
        print("rc 3: no records", file=sys.stderr)
        return 3
    cen = build_cen(recs)
    md = render_md(args.title, args.inp.resolve(), cen, recs)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(md, encoding="utf-8")
    print(f"wrote {args.out} (verdict={cen['verdict']} "
          f"families={len(cen['families'])} "
          f"worst={cen['worst_rate']})", file=sys.stderr)

    if args.json:
        env = {"schema": SCHEMA, "title": args.title,
               "n_records": cen["total_calls"],
               "families": cen["families"], "versions": cen["versions"],
               "per_family": cen["per_family"],
               "kind_census": cen["kind_census"],
               "overall": {"calls": cen["total_calls"],
                           "violations": cen["total_violations"],
                           "rate": cen["overall_rate"]},
               "worst_family": cen["worst_family"],
               "worst_rate": cen["worst_rate"],
               "worsened": cen["worsened"], "verdict": cen["verdict"]}
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(env, indent=2, sort_keys=True)
                             + "\n", encoding="utf-8")

    if args.fail_on_worst_family is not None:
        n = args.fail_on_worst_family
        if n < 0:
            print("rc 3: gate N < 0", file=sys.stderr)
            return 3
        if (cen["worst_rate"] is not None
                and cen["worst_rate"] > n):
            print(f"rc 4: worst {cen['worst_rate']} > {n}", file=sys.stderr)
            return 4
    return 0 if cen["verdict"] == "PASS" else 3


if __name__ == "__main__":
    raise SystemExit(main())
