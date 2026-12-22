#!/usr/bin/env python3
"""W281 — CUA form-validation error-recovery benchmark report (JSONL -> MD).

Scores synthetic computer-use-agent (CUA) form-error retry trajectories on
three axes — FIELD FOCUS (did the agent focus the target field on each
attempt?), MESSAGE CAPTURE (did the agent observe the validation message on
each attempt?), and FIX CONVERGENCE (did the episode end with the field
fixed, and how many attempts did that take?) — and renders a Markdown
census plus a JSON envelope.

Laws (one per bullet, each pinned by a test):
  * ORDER — fields alphabetical; episodes sorted by episode_id; input line
    order never matters.
  * FOCUS — focus_rate = steps whose ``focused`` equals the episode field /
    attempts, rounded 3dp.
  * CAPTURE — capture_rate = steps with a non-empty ``message`` / attempts,
    rounded 3dp.
  * CONVERGENCE — an episode converges iff its LAST attempt has
    ``fixed == true``; retries_to_fix = the step of the FIRST fixed attempt
    (None when never fixed); per-field mean_retries averages retries over
    CONVERGED episodes only and is n/a when a field has none.
  * VERDICT — PASS iff overall convergence_rate >= CONV_MIN (0.75) AND
    worst-field capture_rate >= CAP_MIN (0.5); else FAIL with reasons.
  * WORST — worst field = lowest rate (focus or capture); ties break
    alphabetically (fields are already sorted).
  * VALIDATION — bad JSON, missing/duplicate episode_id, missing field,
    empty attempts, non-int step < 1, duplicate step inside an episode,
    non-bool ``fixed``, non-str/non-None ``focused``/``message`` -> rc 3.
  * GATE — --fail-on-worst-focus N -> rc 4 when the worst-field focus rate
    is BELOW N (focus is higher-is-better); N < 0 -> rc 3; rc 4 precedes
    the verdict rc.
  * DETERMINISM — same input bytes -> byte-identical MD; --json exports the
    envelope with md_sha256 bound to the rendered MD.
  * ZERO-HTTP — citations are scheme-less text; the MD carries no URL
    scheme.

Usage:
  python3 ops/evals/cua_form_error_recovery_report.py \
      [--in fixture.jsonl] [--out runs/.../report.md] \
      [--json runs/.../envelope.json] [--title T] \
      [--fail-on-worst-focus N]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_IN = ROOT / "ops" / "evals" / "cua_form_error_recovery_example.jsonl"
DEFAULT_OUT = ROOT / "runs" / "cua-form-error-recovery" / "report.md"
DEFAULT_TITLE = "CUA form-validation error-recovery benchmark"
SCHEMA = "l3-portfolio/cua-form-error-recovery/v1"

CONV_MIN = 0.75
CAP_MIN = 0.5

CITATIONS = [
    "blog.logrocket.com/ux-design/ux-form-validation-inline-after-submission",
    "reform.app/blog/inline-validation-improves-form-ux",
    "agentmarketcap.ai/blog/2026/04/06/openai-operator-vs-computer-use-vs-project-astra-browser-agent-race",
    "menuagentic.com/blogs/ui-tars-vs-agent-s3-vs-cua-vs-openadapt",
]


def _esc(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;"))


def _rate(hits: int, total: int):
    if total <= 0:
        return None
    return round(hits / total, 3)


def load_records(path: Path) -> list:
    recs = []
    seen_ids = set()
    for ln, line in enumerate(path.read_text(encoding="utf-8").splitlines(),
                             1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"rc 3: {path}:{ln} bad JSON: {exc}")
        eid = rec.get("episode_id")
        field = rec.get("field")
        if not eid or not field:
            raise SystemExit(f"rc 3: {path}:{ln} missing episode_id/field")
        eid, field = str(eid), str(field)
        if eid in seen_ids:
            raise SystemExit(f"rc 3: {eid} duplicate episode_id")
        seen_ids.add(eid)
        att = rec.get("attempts")
        if not isinstance(att, list) or not att:
            raise SystemExit(f"rc 3: {eid} attempts must be a non-empty "
                             "list")
        steps = set()
        for a in att:
            step = a.get("step")
            if type(step) is not int or step < 1:
                raise SystemExit(f"rc 3: {eid} attempt step must be int "
                                 f">= 1, got {step!r}")
            if step in steps:
                raise SystemExit(f"rc 3: {eid} duplicate step {step}")
            steps.add(step)
            if type(a.get("fixed")) is not bool:
                raise SystemExit(f"rc 3: {eid} step {step} fixed must be "
                                 "bool")
            focused = a.get("focused")
            if focused is not None and not isinstance(focused, str):
                raise SystemExit(f"rc 3: {eid} step {step} focused must be "
                                 "str or null")
            msg = a.get("message")
            if msg is not None and not isinstance(msg, str):
                raise SystemExit(f"rc 3: {eid} step {step} message must be "
                                 "str or null")
        recs.append({"episode_id": eid, "field": field, "attempts": att})
    return recs


def score_episode(rec: dict) -> dict:
    att = rec["attempts"]
    field = rec["field"]
    focus_hits = sum(1 for a in att if a.get("focused") == field)
    cap_hits = sum(1 for a in att if a.get("message"))
    converged = att[-1].get("fixed") is True
    retries = next((a["step"] for a in att if a.get("fixed") is True),
                   None)
    return {"episode_id": rec["episode_id"], "field": field,
            "attempts": len(att),
            "focus_rate": _rate(focus_hits, len(att)),
            "capture_rate": _rate(cap_hits, len(att)),
            "converged": converged, "retries_to_fix": retries}


def build_cen(recs: list) -> dict:
    eps = [score_episode(r) for r in recs]
    eps.sort(key=lambda e: e["episode_id"])
    fields = sorted({e["field"] for e in eps})
    per_field = {}
    for f in fields:
        fr = [e for e in eps if e["field"] == f]
        att = sum(e["attempts"] for e in fr)
        focus_hits = round(sum((e["focus_rate"] or 0) * e["attempts"]
                               for e in fr))
        cap_hits = round(sum((e["capture_rate"] or 0) * e["attempts"]
                             for e in fr))
        conv = sum(1 for e in fr if e["converged"])
        retries = [e["retries_to_fix"] for e in fr
                   if e["converged"] and e["retries_to_fix"] is not None]
        per_field[f] = {
            "episodes": len(fr), "attempts": att,
            "focus_rate": _rate(focus_hits, att),
            "capture_rate": _rate(cap_hits, att),
            "converged": conv,
            "convergence_rate": _rate(conv, len(fr)),
            "mean_retries": (round(sum(retries) / len(retries), 3)
                             if retries else None),
        }
    total_att = sum(e["attempts"] for e in eps)
    tot_focus = round(sum((e["focus_rate"] or 0) * e["attempts"]
                          for e in eps))
    tot_cap = round(sum((e["capture_rate"] or 0) * e["attempts"]
                        for e in eps))
    tot_conv = sum(1 for e in eps if e["converged"])

    def _worst(key):
        worst_f, worst_r = None, None
        for f in fields:  # fields sorted -> alphabetical tie-break
            r = per_field[f][key]
            if r is not None and (worst_r is None or r < worst_r):
                worst_f, worst_r = f, r
        return worst_f, worst_r

    wf_f, wf_r = _worst("focus_rate")
    wc_f, wc_r = _worst("capture_rate")
    conv_rate = _rate(tot_conv, len(eps))
    reasons = []
    if conv_rate is None or conv_rate < CONV_MIN:
        reasons.append(f"convergence {conv_rate} < {CONV_MIN}")
    if wc_r is None or wc_r < CAP_MIN:
        reasons.append(f"worst-field capture {wc_r} ({wc_f}) < {CAP_MIN}")
    verdict = "PASS" if not reasons else "FAIL"
    return {"fields": fields, "episodes": eps, "per_field": per_field,
            "n_episodes": len(eps), "total_attempts": total_att,
            "overall": {"focus_rate": _rate(tot_focus, total_att),
                        "capture_rate": _rate(tot_cap, total_att),
                        "convergence_rate": conv_rate},
            "worst_focus_field": wf_f, "worst_focus_rate": wf_r,
            "worst_capture_field": wc_f, "worst_capture_rate": wc_r,
            "verdict": verdict, "reasons": reasons}


def _fmt(r):
    return "n/a" if r is None else f"{r * 100:.1f}%"


def render_md(title: str, src: Path, cen: dict) -> str:
    lines = []
    lines.append(f"# {_esc(title)}")
    lines.append("")
    ov = cen["overall"]
    lines.append(
        f"{cen['n_episodes']} episodes across {len(cen['fields'])} fields "
        f"({cen['total_attempts']} attempts); overall focus "
        f"{_fmt(ov['focus_rate'])}, message capture "
        f"{_fmt(ov['capture_rate'])}, convergence "
        f"{_fmt(ov['convergence_rate'])}; worst-field capture "
        f"{cen['worst_capture_field']} at "
        f"{_fmt(cen['worst_capture_rate'])}.")
    lines.append("")
    if cen["verdict"] == "PASS":
        lines.append(
            f"**VERDICT: PASS** — convergence >= {CONV_MIN} and every "
            f"field's capture rate >= {CAP_MIN}.")
    else:
        lines.append("**VERDICT: FAIL** — " + "; ".join(cen["reasons"])
                     + ".")
    lines.append("")
    lines.append("## Per-field census")
    lines.append("")
    lines.append("| field | episodes | attempts | focus rate | "
                 "capture rate | convergence | mean retries |")
    lines.append("|---|---|---|---|---|---|---|")
    for f in cen["fields"]:
        pf = cen["per_field"][f]
        mr = ("n/a" if pf["mean_retries"] is None
              else f"{pf['mean_retries']:.3f}")
        lines.append(
            f"| {_esc(f)} | {pf['episodes']} | {pf['attempts']} "
            f"| {_fmt(pf['focus_rate'])} | {_fmt(pf['capture_rate'])} "
            f"| {_fmt(pf['convergence_rate'])} | {mr} |")
    lines.append("")
    lines.append("## Episode table")
    lines.append("")
    lines.append("| episode | field | attempts | focus rate | "
                 "capture rate | converged | retries_to_fix |")
    lines.append("|---|---|---|---|---|---|---|")
    for e in cen["episodes"]:
        rt = ("n/a" if e["retries_to_fix"] is None
              else str(e["retries_to_fix"]))
        lines.append(
            f"| {_esc(e['episode_id'])} | {_esc(e['field'])} "
            f"| {e['attempts']} | {_fmt(e['focus_rate'])} "
            f"| {_fmt(e['capture_rate'])} "
            f"| {'yes' if e['converged'] else 'no'} | {rt} |")
    lines.append("")
    nonconv = [e for e in cen["episodes"] if not e["converged"]]
    lines.append("## Non-converged detail")
    lines.append("")
    if not nonconv:
        lines.append("Every episode converged — nothing to detail.")
    else:
        for e in nonconv:
            lines.append(
                f"- **{e['episode_id']}** (field `{_esc(e['field'])}`): "
                f"{e['attempts']} attempts, last attempt still unfixed; "
                f"focus {_fmt(e['focus_rate'])}, capture "
                f"{_fmt(e['capture_rate'])}.")
    lines.append("")
    lines.append("## Laws")
    lines.append("")
    lines.append("* **ORDER** — fields alphabetical; episodes sorted by "
                 "episode_id; input line order never matters.")
    lines.append("* **FOCUS** — focus_rate = steps whose focused field "
                 "equals the episode field / attempts, rounded 3dp.")
    lines.append("* **CAPTURE** — capture_rate = steps with a non-empty "
                 "message / attempts, rounded 3dp.")
    lines.append("* **CONVERGENCE** — converged iff the LAST attempt has "
                 "fixed == true; retries_to_fix = first fixed step "
                 "(n/a when never fixed); mean_retries averages converged "
                 "episodes only (n/a when a field has none).")
    lines.append(f"* **VERDICT** — PASS iff convergence_rate >= "
                 f"{CONV_MIN} AND worst-field capture_rate >= {CAP_MIN}.")
    lines.append("* **WORST** — lowest rate wins; ties break "
                 "alphabetically.")
    lines.append("* **VALIDATION** — bad JSON, missing/duplicate "
                 "episode_id, missing field, empty attempts, step < 1 or "
                 "non-int, duplicate step, non-bool fixed, non-str "
                 "focused/message -> rc 3.")
    lines.append("* **GATE** — --fail-on-worst-focus N -> rc 4 when the "
                 "worst-field focus rate is BELOW N; N < 0 -> rc 3; rc 4 "
                 "precedes the verdict rc.")
    lines.append("* **DETERMINISM** — same input bytes -> byte-identical "
                 "MD; --json exports the envelope with md_sha256 bound "
                 "to the rendered MD.")
    lines.append("* **ZERO-HTTP** — citations are scheme-less text; the "
                 "MD carries no URL scheme.")
    lines.append("")
    lines.append("## Provenance")
    lines.append("")
    src_disp = (str(src.relative_to(Path.cwd()))
                if src.is_relative_to(Path.cwd()) else str(src))
    lines.append(f"* fixture: `{src_disp}` ({cen['n_episodes']} episodes)")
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
    ap.add_argument("--fail-on-worst-focus", type=float, default=None)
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
    md = render_md(args.title, args.inp.resolve(), cen)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(md, encoding="utf-8")
    print(f"wrote {args.out} (verdict={cen['verdict']} "
          f"episodes={cen['n_episodes']} "
          f"worst_focus={cen['worst_focus_rate']})", file=sys.stderr)

    if args.json:
        env = {"schema": SCHEMA, "title": args.title,
               "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
               "n_episodes": cen["n_episodes"],
               "total_attempts": cen["total_attempts"],
               "fields": cen["fields"], "per_field": cen["per_field"],
               "episodes": cen["episodes"], "overall": cen["overall"],
               "worst_focus_field": cen["worst_focus_field"],
               "worst_focus_rate": cen["worst_focus_rate"],
               "worst_capture_field": cen["worst_capture_field"],
               "worst_capture_rate": cen["worst_capture_rate"],
               "verdict": cen["verdict"], "reasons": cen["reasons"]}
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(env, indent=2, sort_keys=True)
                             + "\n", encoding="utf-8")

    if args.fail_on_worst_focus is not None:
        n = args.fail_on_worst_focus
        if n < 0:
            print("rc 3: gate N < 0", file=sys.stderr)
            return 3
        if (cen["worst_focus_rate"] is not None
                and cen["worst_focus_rate"] < n):
            print(f"rc 4: worst focus {cen['worst_focus_rate']} < {n}",
                  file=sys.stderr)
            return 4
    return 0 if cen["verdict"] == "PASS" else 3


if __name__ == "__main__":
    raise SystemExit(main())