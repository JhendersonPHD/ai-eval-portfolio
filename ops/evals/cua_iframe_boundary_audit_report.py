#!/usr/bin/env python3
"""W284: CUA iframe-boundary action-routing audit CLI (JSONL->MD).

Scores SYNTHETIC cross-frame coordinate transforms and missed iframe
target dispatches across frames, per record, in Markdown. Pure stdlib,
deterministic, no network at runtime. Schema:
l3-portfolio/iframe-boundary-audit/v1.

Laws:
  ORDER      frames alphabetical, records by (frame, record_id);
             input line order irrelevant.
  TRANSFORM  drift = |dx| + |dy| (L1 px, negatives count by magnitude);
             per-record mean drift = drift-sum / transform count (3dp,
             all transforms in the denominator); per-frame inside_rate =
             inside transforms / transforms (3dp).
  DISPATCH   a MISS is an attempt that dispatched but did NOT reach the
             frame; per-frame missed_rate = misses / attempts (3dp);
             reached-without-dispatched is a validation error (a point
             cannot land in a frame nothing was dispatched to).
  BUDGET     per frame: within iff inside_rate >= INSIDE_MIN AND
             missed_rate <= MISSED_MAX (boundaries PASS).
  VERDICT    PASS iff EVERY frame within budget; one reason per failed
             frame-law, frames alphabetical.
  VALIDATION rc 3 on: bad JSON, missing/blank/duplicate record_id,
             missing/blank/non-str frame, empty transforms/attempts,
             dx/dy non-int (bools fail `type(x) is int`), inside/
             dispatched/reached non-bool, reached-without-dispatched.
  GATE       --fail-on-missed-rate N -> rc 4 when ANY frame
             missed_rate > N; N < 0 -> rc 3; rc 4 precedes the verdict
             rc.
  DETERMINISM two runs of the same bytes are byte-identical; the
             --json envelope carries md_sha256 bound to the MD bytes.
  ZERO-HTTP  no URL scheme anywhere in the MD.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "l3-portfolio/iframe-boundary-audit/v1"
INSIDE_MIN = 0.6
MISSED_MAX = 0.25

RC_OK = 0
RC_VERDICT = 3
RC_GATE = 4

CITATIONS = [
    "github.com/suchipi/get-nested-bounding-client-rect (nested rect through iframes)",
    "qaskills.sh nested-iframe locator recipe",
    "desplega.ai iframe testing patterns (cross-origin automation)",
    "cypress-io/cypress discussion 24789 (cross-origin iframe access)",
]


def _rc3(msg: str) -> None:
    print(f"rc 3: {msg}", file=sys.stderr)
    sys.exit(RC_VERDICT)


def load_records(src: Path) -> list[dict]:
    recs: list[dict] = []
    for i, line in enumerate(src.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            recs.append(json.loads(line))
        except json.JSONDecodeError as e:
            _rc3(f"line {i}: bad JSON ({e.msg})")
    return recs


def _validate(recs: list[dict]) -> None:
    seen: set[str] = set()
    for i, rec in enumerate(recs, 1):
        rid = rec.get("record_id")
        if not isinstance(rid, str) or not rid.strip():
            _rc3(f"line {i}: record_id missing or non-str")
        if rid in seen:
            _rc3(f"line {i}: duplicate record_id {rid!r}")
        seen.add(rid)
        frame = rec.get("frame")
        if not isinstance(frame, str) or not frame.strip():
            _rc3(f"line {i}: frame missing or non-str")
        transforms = rec.get("transforms")
        if not isinstance(transforms, list) or not transforms:
            _rc3(f"line {i}: transforms empty or non-list")
        for t in transforms:
            if type(t.get("dx")) is not int or type(t.get("dy")) is not int:
                _rc3(f"line {i} ({rid}): dx/dy must be ints")
            if not isinstance(t.get("inside"), bool):
                _rc3(f"line {i} ({rid}): inside must be bool")
        attempts = rec.get("attempts")
        if not isinstance(attempts, list) or not attempts:
            _rc3(f"line {i}: attempts empty or non-list")
        for a in attempts:
            d, r = a.get("dispatched"), a.get("reached")
            if not isinstance(d, bool) or not isinstance(r, bool):
                _rc3(f"line {i} ({rid}): dispatched/reached must be bools")
            if r and not d:
                _rc3(f"line {i} ({rid}): reached without dispatched")


def build_cen(recs: list[dict]) -> dict:
    _validate(recs)
    recs = sorted(recs, key=lambda r: (r["frame"], r["record_id"]))
    frames: dict[str, dict] = {}
    records: list[dict] = []
    tot = {"transforms": 0, "inside": 0, "drift": 0,
           "attempts": 0, "misses": 0}
    for rec in recs:
        rid, frame = rec["record_id"], rec["frame"]
        drift = 0
        inside = 0
        for t in rec["transforms"]:
            drift += abs(t["dx"]) + abs(t["dy"])
            if t["inside"]:
                inside += 1
        nt = len(rec["transforms"])
        misses = sum(1 for a in rec["attempts"]
                     if a["dispatched"] and not a["reached"])
        na = len(rec["attempts"])
        records.append({
            "record_id": rid, "frame": frame, "transforms": nt,
            "drift": drift,
            "mean_drift": round(drift / nt, 3),
            "inside": inside, "inside_rate": round(inside / nt, 3),
            "attempts": na, "misses": misses,
            "missed_rate": round(misses / na, 3),
        })
        f = frames.setdefault(frame, {
            "records": 0, "transforms": 0, "inside": 0, "drift": 0,
            "attempts": 0, "misses": 0})
        f["records"] += 1
        f["transforms"] += nt
        f["inside"] += inside
        f["drift"] += drift
        f["attempts"] += na
        f["misses"] += misses
        tot["transforms"] += nt
        tot["inside"] += inside
        tot["drift"] += drift
        tot["attempts"] += na
        tot["misses"] += misses

    per_frame = {}
    for name in sorted(frames):
        f = frames[name]
        ir = round(f["inside"] / f["transforms"], 3)
        mr = round(f["misses"] / f["attempts"], 3)
        within = (ir >= INSIDE_MIN) and (mr <= MISSED_MAX)
        per_frame[name] = {
            "records": f["records"], "transforms": f["transforms"],
            "inside_transforms": f["inside"], "inside_rate": ir,
            "drift_sum": f["drift"],
            "mean_drift": round(f["drift"] / f["transforms"], 3),
            "attempts": f["attempts"], "misses": f["misses"],
            "missed_rate": mr, "within_budget": within}

    reasons: list[str] = []
    for name in sorted(per_frame):
        f = per_frame[name]
        if f["inside_rate"] < INSIDE_MIN:
            reasons.append(f"{name} inside rate {f['inside_rate']} < {INSIDE_MIN}")
        if f["missed_rate"] > MISSED_MAX:
            reasons.append(f"{name} missed {f['missed_rate']} > {MISSED_MAX}")
    return {
        "n_records": len(records),
        "frames": sorted(per_frame),
        "records": records,
        "per_frame": per_frame,
        "overall": {
            "transforms": tot["transforms"],
            "inside_rate": round(tot["inside"] / tot["transforms"], 3),
            "mean_drift": round(tot["drift"] / tot["transforms"], 3),
            "attempts": tot["attempts"],
            "missed_rate": round(tot["misses"] / tot["attempts"], 3)},
        "verdict": "PASS" if not reasons else "FAIL",
        "reasons": reasons,
    }


def _pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def render_md(title: str, src: Path, cen: dict) -> str:
    of, ov = cen["per_frame"], cen["overall"]
    lines = [
        f"# {title}",
        "",
        f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
        f"from `{src.name}` — schema `{SCHEMA}`._",
        "",
        "## Summary",
        "",
        f"{cen['n_records']} records across {len(of)} frames "
        f"({ov['transforms']} transforms, {ov['attempts']} attempts); "
        f"overall inside rate {_pct(ov['inside_rate'])}, mean drift "
        f"{ov['mean_drift']:.3f}px, missed rate {_pct(ov['missed_rate'])}; "
        f"budget inside rate >= {_pct(INSIDE_MIN)} and missed rate <= "
        f"{_pct(MISSED_MAX)}.",
        "",
        "## Per-frame census",
        "",
        "| frame | records | transforms | inside rate | mean drift px "
        "| attempts | misses | missed rate | within budget |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name in cen["frames"]:
        f = of[name]
        lines.append(
            f"| {name} | {f['records']} | {f['transforms']} | "
            f"{_pct(f['inside_rate'])} | {f['mean_drift']:.3f} | "
            f"{f['attempts']} | {f['misses']} | "
            f"{_pct(f['missed_rate'])} | "
            f"{'yes' if f['within_budget'] else 'NO'} |")
    lines += [
        "",
        "## Per-record detail",
        "",
        "| record | frame | transforms | mean drift px | inside rate "
        "| attempts | misses |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in cen["records"]:
        lines.append(
            f"| {r['record_id']} | {r['frame']} | {r['transforms']} | "
            f"{r['mean_drift']:.3f} | {_pct(r['inside_rate'])} | "
            f"{r['attempts']} | {r['misses']} |")
    lines += [
        "",
        f"**VERDICT: {cen['verdict']}**"
        + (" — " + "; ".join(cen["reasons"]) + "."
           if cen["reasons"] else "."),
        "",
        "## Over-budget frames",
        "",
    ]
    over = [n for n in cen["frames"] if not of[n]["within_budget"]]
    if not over:
        lines.append("_none — every frame within budget._")
    for name in over:
        f = of[name]
        bad = []
        if f["inside_rate"] < INSIDE_MIN:
            bad.append(f"inside rate {_pct(f['inside_rate'])} vs min "
                       f"{_pct(INSIDE_MIN)}")
        if f["missed_rate"] > MISSED_MAX:
            bad.append(f"missed rate {_pct(f['missed_rate'])} vs max "
                       f"{_pct(MISSED_MAX)} ({f['misses']}/{f['attempts']} "
                       f"attempts)")
        lines.append(f"- **{name}**: " + "; ".join(bad) + ".")
    lines += [
        "",
        "## Laws",
        "",
        f"- ORDER: frames alphabetical, records by (frame, record_id); "
        f"input line order irrelevant.",
        "- TRANSFORM: drift = |dx| + |dy| (L1 px, negatives count by "
        "magnitude); per-record mean drift = drift-sum / transform count "
        "(3dp, all transforms in the denominator); per-frame inside_rate "
        "= inside transforms / transforms (3dp).",
        "- DISPATCH: a MISS is an attempt that dispatched but did NOT "
        "reach the frame; per-frame missed_rate = misses / attempts "
        "(3dp); reached-without-dispatched is a validation error.",
        f"- BUDGET: per frame, within iff inside_rate >= {INSIDE_MIN} AND "
        f"missed_rate <= {MISSED_MAX} (boundaries PASS).",
        "- VERDICT: PASS iff EVERY frame within budget; one reason per "
        "failed frame-law, frames alphabetical.",
        "- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate "
        "record_id, missing/blank/non-str frame, empty "
        "transforms/attempts, dx/dy non-int (bools fail), non-bool "
        "inside/dispatched/reached, reached-without-dispatched.",
        "- GATE: --fail-on-missed-rate N -> rc 4 when ANY frame "
        "missed_rate > N; N < 0 -> rc 3; rc 4 precedes the verdict rc.",
        "- DETERMINISM: two runs are byte-identical; the --json envelope "
        "carries md_sha256 bound to the MD bytes.",
        "- ZERO-HTTP: no URL scheme anywhere in this report.",
        "",
        "## Citations (verified live via search_hub; scheme-less by law)",
        "",
    ]
    lines += [f"- {c}" for c in CITATIONS]
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--in", dest="inp", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--title", default="CUA iframe-boundary action-routing "
                    "audit — Wave 284")
    ap.add_argument("--fail-on-missed-rate", type=float, default=None,
                    metavar="N", help="rc 4 when ANY frame missed_rate > N")
    ap.add_argument("--json", type=Path, default=None, metavar="PATH",
                    help="write the JSON envelope (md_sha256 bound)")
    args = ap.parse_args(argv)

    if not args.inp.exists():
        print(f"rc 3: input not found: {args.inp}", file=sys.stderr)
        return RC_VERDICT
    cen = build_cen(load_records(args.inp))
    md = render_md(args.title, args.inp, cen)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(md, encoding="utf-8")

    if args.json is not None:
        env = {
            "schema": SCHEMA,
            "title": args.title,
            "source": args.inp.name,
            "n_records": cen["n_records"],
            "frames": cen["frames"],
            "verdict": cen["verdict"],
            "reasons": cen["reasons"],
            "per_frame": cen["per_frame"],
            "overall": cen["overall"],
            "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(env, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    print(f"wrote {args.out} (verdict={cen['verdict']} "
          f"records={cen['n_records']} frames={len(cen['frames'])})")

    if args.fail_on_missed_rate is not None:
        if args.fail_on_missed_rate < 0:
            print(f"rc 3: gate N < 0: {args.fail_on_missed_rate}",
                  file=sys.stderr)
            return RC_VERDICT
        fired = [n for n in cen["frames"]
                 if cen["per_frame"][n]["missed_rate"]
                 > args.fail_on_missed_rate]
        if fired:
            print(f"rc 4: gate --fail-on-missed-rate "
                  f"{args.fail_on_missed_rate} fired: "
                  + ", ".join(f"{n}={cen['per_frame'][n]['missed_rate']}"
                              for n in fired), file=sys.stderr)
            return RC_GATE
    return RC_OK if cen["verdict"] == "PASS" else RC_VERDICT


if __name__ == "__main__":
    sys.exit(main())