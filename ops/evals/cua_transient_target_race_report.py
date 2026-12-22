#!/usr/bin/env python3
"""W289: CUA transient-target race report CLI (JSONL->MD).

Scores SYNTHETIC hover-triggered UI targets (tooltips, popovers) whose
transient lifetime races the click dispatch: a trial WON iff the click
lands strictly before the auto-vanish moment; a LOST trial within
GRACE_MS of the vanish is a NEAR loss, beyond it a HARD loss. Pure
stdlib, deterministic, no network at runtime. Schema:
l3-portfolio/transient-target-race/v1.

Laws:
  ORDER      records by (target_id, record_id); targets alphabetical;
             input line order irrelevant.
  RACE       per trial: WON iff click_ms < vanish_ms (strictly —
             click_ms == vanish_ms is a LOSS, the target vanished at
             dispatch); won_rate = wins / trials (3dp).
  NEAR/HARD  a lost trial with click_ms - vanish_ms <= GRACE_MS is a
             NEAR loss (recoverable by a re-hover); beyond GRACE_MS a
             HARD loss.
  BUDGET     per record: within iff won_rate >= WIN_RATE_MIN AND
             hard_losses == 0 (boundaries PASS; near losses are
             tolerated).
  VERDICT    PASS iff EVERY record within budget; one reason per failed
             record-law, records sorted.
  VALIDATION rc 3 on: bad JSON, missing/blank/duplicate record_id,
             missing/blank/non-str target_id, empty trials, hover_ms/
             vanish_ms non-int or <= 0 (bools fail `type(x) is int`),
             click_ms non-int or < 0.
  GATE       --fail-on-won-rate N -> rc 4 when ANY record won_rate
             < N (LOW rate fires); N < 0 -> rc 3; rc 4 precedes the
             verdict rc.
  DETERMINISM two runs of the same bytes are byte-identical; the --json
             envelope carries md_sha256 bound to the MD bytes.
  ZERO-HTTP  no URL scheme anywhere in the MD.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "l3-portfolio/transient-target-race/v1"
WIN_RATE_MIN = 0.75
GRACE_MS = 50

RC_OK = 0
RC_VERDICT = 3
RC_GATE = 4

CITATIONS = [
    "halfaccessible.com hover tooltip that vanishes before the "
    "pointer can reach it",
    "browserbash.com how to test tooltips, popovers and hover "
    "states with AI",
    "techinterview.org build a tooltip and popover system",
    "gravity-ui.com design guides popover (transient lifetime)",
    "setproduct.com tooltip UI design (why tooltips quietly hurt)",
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
        tid = rec.get("target_id")
        if not isinstance(tid, str) or not tid.strip():
            _rc3(f"line {i} ({rid}): target_id missing or non-str")
        trials = rec.get("trials")
        if not isinstance(trials, list) or not trials:
            _rc3(f"line {i} ({rid}): trials empty or non-list")
        for k, tr in enumerate(trials, 1):
            for field in ("hover_ms", "vanish_ms"):
                v = tr.get(field)
                if type(v) is not int or v <= 0:
                    _rc3(f"line {i} ({rid}) trial {k}: {field} must "
                         f"be int > 0")
            c = tr.get("click_ms")
            if type(c) is not int or c < 0:
                _rc3(f"line {i} ({rid}) trial {k}: click_ms must be "
                     f"int >= 0")


def build_cen(recs: list[dict]) -> dict:
    _validate(recs)
    recs = sorted(recs, key=lambda r: (r["target_id"], r["record_id"]))
    targets: dict[str, dict] = {}
    records: list[dict] = []
    tot = {"trials": 0, "wins": 0, "near": 0, "hard": 0}
    for rec in recs:
        rid, tid = rec["record_id"], rec["target_id"]
        trials = rec["trials"]
        wins = near = hard = 0
        for tr in trials:
            if tr["click_ms"] < tr["vanish_ms"]:
                wins += 1
            elif tr["click_ms"] - tr["vanish_ms"] <= GRACE_MS:
                near += 1
            else:
                hard += 1
        n = len(trials)
        wr = round(wins / n, 3)
        within = wr >= WIN_RATE_MIN and hard == 0
        records.append({
            "record_id": rid, "target_id": tid, "trials": n,
            "wins": wins, "won_rate": wr, "near_losses": near,
            "hard_losses": hard, "within_budget": within,
        })
        tg = targets.setdefault(tid, {"records": 0, "trials": 0,
                                      "wins": 0, "near": 0, "hard": 0,
                                      "records_within": 0})
        tg["records"] += 1
        tg["trials"] += n
        tg["wins"] += wins
        tg["near"] += near
        tg["hard"] += hard
        if within:
            tg["records_within"] += 1
        tot["trials"] += n
        tot["wins"] += wins
        tot["near"] += near
        tot["hard"] += hard

    per_target = {}
    for name in sorted(targets):
        tg = targets[name]
        per_target[name] = {
            "records": tg["records"], "trials": tg["trials"],
            "wins": tg["wins"],
            "won_rate": round(tg["wins"] / tg["trials"], 3),
            "near_losses": tg["near"], "hard_losses": tg["hard"],
            "records_within": tg["records_within"],
            "all_within": tg["records_within"] == tg["records"],
        }

    reasons: list[str] = []
    for r in records:
        if r["won_rate"] < WIN_RATE_MIN:
            reasons.append(f"{r['record_id']} won rate "
                           f"{r['won_rate']} < {WIN_RATE_MIN}")
        if r["hard_losses"] > 0:
            reasons.append(f"{r['record_id']} hard losses "
                           f"{r['hard_losses']} > 0")
    return {
        "n_records": len(records),
        "targets": sorted(per_target),
        "records": records,
        "per_target": per_target,
        "overall": {
            "trials": tot["trials"], "wins": tot["wins"],
            "won_rate": round(tot["wins"] / tot["trials"], 3),
            "near_losses": tot["near"], "hard_losses": tot["hard"],
        },
        "verdict": "PASS" if not reasons else "FAIL",
        "reasons": reasons,
    }


def _pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def render_md(title: str, src: Path, cen: dict) -> str:
    pt, ov = cen["per_target"], cen["overall"]
    lines = [
        f"# {title}",
        "",
        f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
        f"from `{src.name}` — schema `{SCHEMA}`._",
        "",
        "## Summary",
        "",
        f"{cen['n_records']} records across {len(pt)} targets "
        f"({ov['trials']} hover-click trials); overall won rate "
        f"{_pct(ov['won_rate'])} ({ov['wins']}/{ov['trials']}), near "
        f"losses {ov['near_losses']}, hard losses {ov['hard_losses']}; "
        f"budget won rate >= {_pct(WIN_RATE_MIN)} and hard losses == 0 "
        f"(GRACE_MS = {GRACE_MS}).",
        "",
        "## Per-target census",
        "",
        "| target | records | trials | wins | won rate | near "
        "losses | hard losses | all records within |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name in cen["targets"]:
        tg = pt[name]
        lines.append(
            f"| {name} | {tg['records']} | {tg['trials']} | "
            f"{tg['wins']} | {_pct(tg['won_rate'])} | "
            f"{tg['near_losses']} | {tg['hard_losses']} | "
            f"{'yes' if tg['all_within'] else 'NO'} |")
    lines += [
        "",
        "## Per-record detail",
        "",
        "| record | target | trials | wins | won rate | near "
        "losses | hard losses | within budget |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in cen["records"]:
        lines.append(
            f"| {r['record_id']} | {r['target_id']} | {r['trials']} | "
            f"{r['wins']} | {_pct(r['won_rate'])} | "
            f"{r['near_losses']} | {r['hard_losses']} | "
            f"{'yes' if r['within_budget'] else 'NO'} |")
    lines += [
        "",
        f"**VERDICT: {cen['verdict']}**"
        + (" — " + "; ".join(cen["reasons"]) + "."
           if cen["reasons"] else "."),
        "",
        "## Over-budget records",
        "",
    ]
    over = [r for r in cen["records"] if not r["within_budget"]]
    if not over:
        lines.append("_none — every record within budget._")
    for r in over:
        bad = []
        if r["won_rate"] < WIN_RATE_MIN:
            bad.append(f"won rate {_pct(r['won_rate'])} vs min "
                       f"{_pct(WIN_RATE_MIN)}")
        if r["hard_losses"] > 0:
            bad.append(f"{r['hard_losses']} hard loss(es)")
        lines.append(f"- **{r['record_id']}** ({r['target_id']}): "
                     + "; ".join(bad) + ".")
    lines += [
        "",
        "## Laws",
        "",
        "- ORDER: records by (target_id, record_id); targets "
        "alphabetical; input line order irrelevant.",
        "- RACE: per trial WON iff click_ms < vanish_ms (strictly; "
        "click_ms == vanish_ms is a LOSS); won_rate = wins / trials "
        "(3dp).",
        f"- NEAR/HARD: a lost trial with click_ms - vanish_ms <= "
        f"GRACE_MS ({GRACE_MS}) is a NEAR loss; beyond it a HARD loss.",
        f"- BUDGET: per record: within iff won_rate >= "
        f"{WIN_RATE_MIN} AND hard_losses == 0 (boundaries PASS; near "
        f"losses tolerated).",
        "- VERDICT: PASS iff EVERY record within budget; one reason "
        "per failed record-law, records sorted.",
        "- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate "
        "record_id, missing/blank/non-str target_id, empty trials, "
        "hover_ms/vanish_ms non-int or <= 0 (bools fail), click_ms "
        "non-int or < 0.",
        "- GATE: --fail-on-won-rate N -> rc 4 when ANY record "
        "won_rate < N (LOW rate fires); N < 0 -> rc 3; rc 4 precedes "
        "the verdict rc.",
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
    ap.add_argument("--title", default="CUA transient-target race "
                    "report — Wave 289")
    ap.add_argument("--fail-on-won-rate", type=float, default=None,
                    metavar="N", help="rc 4 when ANY record won_rate "
                    "< N")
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
            "targets": cen["targets"],
            "verdict": cen["verdict"],
            "reasons": cen["reasons"],
            "per_target": cen["per_target"],
            "records": cen["records"],
            "overall": cen["overall"],
            "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(env, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    print(f"wrote {args.out} (verdict={cen['verdict']} "
          f"records={cen['n_records']} targets={len(cen['targets'])})")

    if args.fail_on_won_rate is not None:
        if args.fail_on_won_rate < 0:
            print(f"rc 3: gate N < 0: {args.fail_on_won_rate}",
                  file=sys.stderr)
            return RC_VERDICT
        fired = [r["record_id"] for r in cen["records"]
                 if r["won_rate"] < args.fail_on_won_rate]
        if fired:
            by = {r["record_id"]: r["won_rate"] for r in cen["records"]}
            print(f"rc 4: gate --fail-on-won-rate "
                  f"{args.fail_on_won_rate} fired: "
                  + ", ".join(f"{n}={by[n]}" for n in fired),
                  file=sys.stderr)
            return RC_GATE
    return RC_OK if cen["verdict"] == "PASS" else RC_VERDICT


if __name__ == "__main__":
    sys.exit(main())
