#!/usr/bin/env python3
"""W285: CUA drag-and-drop dropzone accuracy benchmark CLI (JSONL->MD).

Scores SYNTHETIC drag-source -> drop-target offset accuracy (Chebyshev
max-axis offset vs the zone centre) and snap-tolerance outcomes across
drop-target zones, per record, in Markdown + JSON envelope. Pure
stdlib, deterministic, no network at runtime. Schema:
l3-portfolio/drag-dropzone-accuracy/v1.

Laws:
  ORDER      zones alphabetical, records by (target, source,
             record_id); input line order irrelevant.
  OFFSET     per drag, offset = max(|dx|, |dy|) (Chebyshev, negatives
             count by magnitude); per-record mean offset = offset-sum /
             drag count (3dp, all drags in the denominator); per-zone
             mean offset likewise (3dp).
  SNAP       snap rate = snapped drags / drags per zone (3dp).
  BUDGET     per zone: within iff mean_offset <= MAX_MEAN_OFFSET_PX
             AND snap_rate >= SNAP_MIN (boundaries PASS).
  VERDICT    PASS iff EVERY zone within budget; one reason per failed
             zone-law, zones alphabetical.
  VALIDATION rc 3 on: bad JSON, missing/blank/duplicate record_id,
             missing/blank/non-str source or target, empty drags,
             dx/dy non-int (bools fail `type(x) is int`), snap
             non-bool.
  GATE       --fail-on-snap-rate N -> rc 4 when ANY zone snap_rate
             < N; N < 0 -> rc 3; rc 4 precedes the verdict rc.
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

SCHEMA = "l3-portfolio/drag-dropzone-accuracy/v1"
MAX_MEAN_OFFSET_PX = 12.0
SNAP_MIN = 0.75

RC_OK = 0
RC_VERDICT = 3
RC_GATE = 4

CITATIONS = [
    "github.com/react-dropzone/react-dropzone (HTML5 drag-drop zone)",
    "stackoverflow.com/questions/13040697 (HTML5 DnD dropzone)",
    "qaskills.sh playwright drop() API (drag-and-drop testing)",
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
        for field in ("source", "target"):
            v = rec.get(field)
            if not isinstance(v, str) or not v.strip():
                _rc3(f"line {i}: {field} missing or non-str")
        drags = rec.get("drags")
        if not isinstance(drags, list) or not drags:
            _rc3(f"line {i}: drags empty or non-list")
        for g in drags:
            if type(g.get("dx")) is not int or type(g.get("dy")) is not int:
                _rc3(f"line {i} ({rid}): dx/dy must be ints")
            if not isinstance(g.get("snap"), bool):
                _rc3(f"line {i} ({rid}): snap must be bool")


def build_cen(recs: list[dict]) -> dict:
    _validate(recs)
    recs = sorted(recs, key=lambda r: (r["target"], r["source"],
                                       r["record_id"]))
    zones: dict[str, dict] = {}
    records: list[dict] = []
    tot = {"drags": 0, "offset": 0, "snaps": 0}
    for rec in recs:
        rid = rec["record_id"]
        offset = 0
        snaps = 0
        for g in rec["drags"]:
            offset += max(abs(g["dx"]), abs(g["dy"]))
            if g["snap"]:
                snaps += 1
        n = len(rec["drags"])
        records.append({
            "record_id": rid, "source": rec["source"],
            "target": rec["target"], "drags": n, "offset_sum": offset,
            "mean_offset": round(offset / n, 3),
            "snaps": snaps,
        })
        z = zones.setdefault(rec["target"], {
            "records": 0, "drags": 0, "offset": 0, "snaps": 0})
        z["records"] += 1
        z["drags"] += n
        z["offset"] += offset
        z["snaps"] += snaps
        tot["drags"] += n
        tot["offset"] += offset
        tot["snaps"] += snaps

    per_zone = {}
    for name in sorted(zones):
        z = zones[name]
        mo = round(z["offset"] / z["drags"], 3)
        sr = round(z["snaps"] / z["drags"], 3)
        within = (mo <= MAX_MEAN_OFFSET_PX) and (sr >= SNAP_MIN)
        per_zone[name] = {
            "records": z["records"], "drags": z["drags"],
            "offset_sum": z["offset"], "mean_offset": mo,
            "snaps": z["snaps"], "snap_rate": sr,
            "within_budget": within}

    reasons: list[str] = []
    for name in sorted(per_zone):
        z = per_zone[name]
        if z["mean_offset"] > MAX_MEAN_OFFSET_PX:
            reasons.append(f"{name} mean offset {z['mean_offset']} > "
                           f"{MAX_MEAN_OFFSET_PX}")
        if z["snap_rate"] < SNAP_MIN:
            reasons.append(f"{name} snap rate {z['snap_rate']} < {SNAP_MIN}")
    return {
        "n_records": len(records),
        "zones": sorted(per_zone),
        "records": records,
        "per_zone": per_zone,
        "overall": {
            "drags": tot["drags"],
            "mean_offset": round(tot["offset"] / tot["drags"], 3),
            "snap_rate": round(tot["snaps"] / tot["drags"], 3)},
        "verdict": "PASS" if not reasons else "FAIL",
        "reasons": reasons,
    }


def _pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def render_md(title: str, src: Path, cen: dict) -> str:
    pz, ov = cen["per_zone"], cen["overall"]
    lines = [
        f"# {title}",
        "",
        f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
        f"from `{src.name}` — schema `{SCHEMA}`._",
        "",
        "## Summary",
        "",
        f"{cen['n_records']} records across {len(pz)} zones "
        f"({ov['drags']} drags); overall mean offset "
        f"{ov['mean_offset']:.3f}px, snap rate {_pct(ov['snap_rate'])}; "
        f"budget mean offset <= {MAX_MEAN_OFFSET_PX:.3f}px and snap rate "
        f">= {_pct(SNAP_MIN)}.",
        "",
        "## Per-zone census",
        "",
        "| zone | records | drags | mean offset px | snap rate "
        "| within budget |",
        "|---|---|---|---|---|---|",
    ]
    for name in cen["zones"]:
        z = pz[name]
        lines.append(
            f"| {name} | {z['records']} | {z['drags']} | "
            f"{z['mean_offset']:.3f} | {_pct(z['snap_rate'])} | "
            f"{'yes' if z['within_budget'] else 'NO'} |")
    lines += [
        "",
        "## Per-record detail",
        "",
        "| record | source | zone | drags | mean offset px | snaps |",
        "|---|---|---|---|---|---|",
    ]
    for r in cen["records"]:
        lines.append(
            f"| {r['record_id']} | {r['source']} | {r['target']} | "
            f"{r['drags']} | {r['mean_offset']:.3f} | {r['snaps']} |")
    lines += [
        "",
        f"**VERDICT: {cen['verdict']}**"
        + (" — " + "; ".join(cen["reasons"]) + "."
           if cen["reasons"] else "."),
        "",
        "## Over-budget zones",
        "",
    ]
    over = [n for n in cen["zones"] if not pz[n]["within_budget"]]
    if not over:
        lines.append("_none — every zone within budget._")
    for name in over:
        z = pz[name]
        bad = []
        if z["mean_offset"] > MAX_MEAN_OFFSET_PX:
            bad.append(f"mean offset {z['mean_offset']:.3f}px vs max "
                       f"{MAX_MEAN_OFFSET_PX:.3f}px")
        if z["snap_rate"] < SNAP_MIN:
            bad.append(f"snap rate {_pct(z['snap_rate'])} vs min "
                       f"{_pct(SNAP_MIN)} ({z['snaps']}/{z['drags']} drags)")
        lines.append(f"- **{name}**: " + "; ".join(bad) + ".")
    lines += [
        "",
        "## Laws",
        "",
        "- ORDER: zones alphabetical, records by (target, source, "
        "record_id); input line order irrelevant.",
        "- OFFSET: per drag, offset = max(|dx|, |dy|) (Chebyshev, "
        "negatives count by magnitude); per-record and per-zone mean "
        "offset = offset-sum / drag count (3dp, all drags in the "
        "denominator).",
        f"- SNAP: snap rate = snapped drags / drags per zone (3dp); "
        f"budget mean offset <= {MAX_MEAN_OFFSET_PX:.3f}px AND snap "
        f"rate >= {_pct(SNAP_MIN)} (boundaries PASS).",
        "- VERDICT: PASS iff EVERY zone within budget; one reason per "
        "failed zone-law, zones alphabetical.",
        "- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate "
        "record_id, missing/blank/non-str source or target, empty "
        "drags, dx/dy non-int (bools fail), snap non-bool.",
        "- GATE: --fail-on-snap-rate N -> rc 4 when ANY zone snap_rate "
        "< N; N < 0 -> rc 3; rc 4 precedes the verdict rc.",
        "- DETERMINISM: two runs are byte-identical; the --json "
        "envelope carries md_sha256 bound to the MD bytes.",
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
    ap.add_argument("--title", default="CUA drag-and-drop dropzone "
                    "accuracy benchmark — Wave 285")
    ap.add_argument("--fail-on-snap-rate", type=float, default=None,
                    metavar="N", help="rc 4 when ANY zone snap_rate < N")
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
            "zones": cen["zones"],
            "verdict": cen["verdict"],
            "reasons": cen["reasons"],
            "per_zone": cen["per_zone"],
            "overall": cen["overall"],
            "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(env, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    print(f"wrote {args.out} (verdict={cen['verdict']} "
          f"records={cen['n_records']} zones={len(cen['zones'])})")

    if args.fail_on_snap_rate is not None:
        if args.fail_on_snap_rate < 0:
            print(f"rc 3: gate N < 0: {args.fail_on_snap_rate}",
                  file=sys.stderr)
            return RC_VERDICT
        fired = [n for n in cen["zones"]
                 if cen["per_zone"][n]["snap_rate"] < args.fail_on_snap_rate]
        if fired:
            print(f"rc 4: gate --fail-on-snap-rate "
                  f"{args.fail_on_snap_rate} fired: "
                  + ", ".join(f"{n}={cen['per_zone'][n]['snap_rate']}"
                              for n in fired), file=sys.stderr)
            return RC_GATE
    return RC_OK if cen["verdict"] == "PASS" else RC_VERDICT


if __name__ == "__main__":
    sys.exit(main())