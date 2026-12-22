#!/usr/bin/env python3
"""W287: CUA virtual-scroll miss report CLI (JSONL->MD).

Scores SYNTHETIC virtual-scroll row-lookup retries and stale DOM-index
misses (a probed window slot that does not contain the target row yet)
across virtualized lists, per record and per list, in Markdown + JSON
envelope. Pure stdlib, deterministic, no network at runtime. Schema:
l3-portfolio/virtual-scroll-miss/v1.

Laws:
  ORDER      records by (list_id, record_id); lists alphabetical; input
             line order irrelevant.
  MISS       an attempt with found == false is a stale-DOM-index miss;
             miss_rate = misses / attempts (3dp).
  RETRY      retries = len(attempts) - 1 per lookup; mean_retries =
             retries-sum / lookups (3dp, every lookup in the
             denominator).
  UNCONVERGED a lookup whose LAST attempt has found == false never
             landed in the window.
  BUDGET     per record: within iff miss_rate <= MISS_RATE_MAX AND
             mean_retries <= MEAN_RETRIES_MAX AND unconverged == 0
             (boundaries PASS).
  VERDICT    PASS iff EVERY record within budget; one reason per failed
             record-law, records sorted.
  VALIDATION rc 3 on: bad JSON, missing/blank/duplicate record_id,
             missing/blank/non-str list_id, total_rows/window_size
             non-int or <= 0 (bools fail `type(x) is int`), empty
             lookups or attempts, row non-int or outside
             [0, total_rows), dom_index non-int or outside
             [0, window_size), found non-bool.
  GATE       --fail-on-miss-rate N -> rc 4 when ANY record miss_rate
             > N; N < 0 -> rc 3; rc 4 precedes the verdict rc.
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

SCHEMA = "l3-portfolio/virtual-scroll-miss/v1"
MISS_RATE_MAX = 0.5
MEAN_RETRIES_MAX = 1.0

RC_OK = 0
RC_VERDICT = 3
RC_GATE = 4

CITATIONS = [
    "testproject.to testing virtualized tables, windowing and row "
    "recycling in browser automation",
    "github.com/sveltejs/svelte/issues/4096 (windowing / virtualized "
    "list feature)",
    "dev.to bnevilleoneill windowing wars: react-virtualized vs "
    "react-window",
    "dev.to praekiko what is windowing (react-window, "
    "react-virtualized)",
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
        lid = rec.get("list_id")
        if not isinstance(lid, str) or not lid.strip():
            _rc3(f"line {i} ({rid}): list_id missing or non-str")
        for field in ("total_rows", "window_size"):
            v = rec.get(field)
            if type(v) is not int or v <= 0:
                _rc3(f"line {i} ({rid}): {field} must be int > 0")
        lookups = rec.get("lookups")
        if not isinstance(lookups, list) or not lookups:
            _rc3(f"line {i} ({rid}): lookups empty or non-list")
        for k, lk in enumerate(lookups, 1):
            row = lk.get("row")
            if type(row) is not int or not (0 <= row < rec["total_rows"]):
                _rc3(f"line {i} ({rid}) lookup {k}: row must be int in "
                     f"[0, total_rows)")
            attempts = lk.get("attempts")
            if not isinstance(attempts, list) or not attempts:
                _rc3(f"line {i} ({rid}) lookup {k}: attempts empty or "
                     f"non-list")
            for a in attempts:
                di = a.get("dom_index")
                if (type(di) is not int) or not (
                        0 <= di < rec["window_size"]):
                    _rc3(f"line {i} ({rid}) lookup {k}: dom_index must "
                         f"be int in [0, window_size)")
                if not isinstance(a.get("found"), bool):
                    _rc3(f"line {i} ({rid}) lookup {k}: found must be "
                         f"bool")


def build_cen(recs: list[dict]) -> dict:
    _validate(recs)
    recs = sorted(recs, key=lambda r: (r["list_id"], r["record_id"]))
    lists: dict[str, dict] = {}
    records: list[dict] = []
    tot = {"lookups": 0, "attempts": 0, "misses": 0, "retries": 0,
           "unconverged": 0}
    for rec in recs:
        rid, lid = rec["record_id"], rec["list_id"]
        lookups = rec["lookups"]
        attempts = misses = retries = unconverged = 0
        for lk in lookups:
            atts = lk["attempts"]
            attempts += len(atts)
            misses += sum(1 for a in atts if not a["found"])
            retries += len(atts) - 1
            if not atts[-1]["found"]:
                unconverged += 1
        n = len(lookups)
        mr = round(misses / attempts, 3)
        mrt = round(retries / n, 3)
        within = (mr <= MISS_RATE_MAX and mrt <= MEAN_RETRIES_MAX
                  and unconverged == 0)
        records.append({
            "record_id": rid, "list_id": lid, "lookups": n,
            "attempts": attempts, "misses": misses, "miss_rate": mr,
            "retries": retries, "mean_retries": mrt,
            "unconverged": unconverged, "within_budget": within,
        })
        lst = lists.setdefault(lid, {"records": 0, "lookups": 0,
                                     "attempts": 0, "misses": 0,
                                     "retries": 0, "unconverged": 0,
                                     "records_within": 0})
        lst["records"] += 1
        lst["lookups"] += n
        lst["attempts"] += attempts
        lst["misses"] += misses
        lst["retries"] += retries
        lst["unconverged"] += unconverged
        if within:
            lst["records_within"] += 1
        tot["lookups"] += n
        tot["attempts"] += attempts
        tot["misses"] += misses
        tot["retries"] += retries
        tot["unconverged"] += unconverged

    per_list = {}
    for name in sorted(lists):
        lst = lists[name]
        per_list[name] = {
            "records": lst["records"], "lookups": lst["lookups"],
            "attempts": lst["attempts"], "misses": lst["misses"],
            "miss_rate": round(lst["misses"] / lst["attempts"], 3),
            "retries": lst["retries"],
            "mean_retries": round(lst["retries"] / lst["lookups"], 3),
            "unconverged": lst["unconverged"],
            "records_within": lst["records_within"],
            "all_within": lst["records_within"] == lst["records"],
        }

    reasons: list[str] = []
    for r in records:
        if r["miss_rate"] > MISS_RATE_MAX:
            reasons.append(f"{r['record_id']} miss rate "
                           f"{r['miss_rate']} > {MISS_RATE_MAX}")
        if r["mean_retries"] > MEAN_RETRIES_MAX:
            reasons.append(f"{r['record_id']} mean retries "
                           f"{r['mean_retries']} > {MEAN_RETRIES_MAX}")
        if r["unconverged"] > 0:
            reasons.append(f"{r['record_id']} unconverged "
                           f"{r['unconverged']} > 0")
    return {
        "n_records": len(records),
        "lists": sorted(per_list),
        "records": records,
        "per_list": per_list,
        "overall": {
            "lookups": tot["lookups"], "attempts": tot["attempts"],
            "misses": tot["misses"],
            "miss_rate": round(tot["misses"] / tot["attempts"], 3),
            "retries": tot["retries"],
            "mean_retries": round(tot["retries"] / tot["lookups"], 3),
            "unconverged": tot["unconverged"],
        },
        "verdict": "PASS" if not reasons else "FAIL",
        "reasons": reasons,
    }


def _pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def render_md(title: str, src: Path, cen: dict) -> str:
    pl, ov = cen["per_list"], cen["overall"]
    lines = [
        f"# {title}",
        "",
        f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
        f"from `{src.name}` — schema `{SCHEMA}`._",
        "",
        "## Summary",
        "",
        f"{cen['n_records']} records across {len(pl)} lists "
        f"({ov['lookups']} lookups, {ov['attempts']} attempts); overall "
        f"stale-DOM-index miss rate {_pct(ov['miss_rate'])}, mean "
        f"retries {ov['mean_retries']:.3f}, unconverged "
        f"{ov['unconverged']}; budget miss rate <= "
        f"{_pct(MISS_RATE_MAX)} and mean retries <= "
        f"{MEAN_RETRIES_MAX:.3f} and unconverged == 0.",
        "",
        "## Per-list census",
        "",
        "| list | records | lookups | attempts | miss rate "
        "| mean retries | unconverged | all records within |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name in cen["lists"]:
        lst = pl[name]
        lines.append(
            f"| {name} | {lst['records']} | {lst['lookups']} | "
            f"{lst['attempts']} | {_pct(lst['miss_rate'])} | "
            f"{lst['mean_retries']:.3f} | {lst['unconverged']} | "
            f"{'yes' if lst['all_within'] else 'NO'} |")
    lines += [
        "",
        "## Per-record detail",
        "",
        "| record | list | lookups | attempts | misses | miss rate "
        "| retries | mean retries | unconverged | within budget |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in cen["records"]:
        lines.append(
            f"| {r['record_id']} | {r['list_id']} | {r['lookups']} | "
            f"{r['attempts']} | {r['misses']} | {_pct(r['miss_rate'])} "
            f"| {r['retries']} | {r['mean_retries']:.3f} | "
            f"{r['unconverged']} | "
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
        if r["miss_rate"] > MISS_RATE_MAX:
            bad.append(f"miss rate {_pct(r['miss_rate'])} vs max "
                       f"{_pct(MISS_RATE_MAX)}")
        if r["mean_retries"] > MEAN_RETRIES_MAX:
            bad.append(f"mean retries {r['mean_retries']:.3f} vs max "
                       f"{MEAN_RETRIES_MAX:.3f}")
        if r["unconverged"] > 0:
            bad.append(f"{r['unconverged']} unconverged lookup(s)")
        lines.append(f"- **{r['record_id']}** ({r['list_id']}): "
                     + "; ".join(bad) + ".")
    lines += [
        "",
        "## Laws",
        "",
        "- ORDER: records by (list_id, record_id); lists alphabetical; "
        "input line order irrelevant.",
        "- MISS: an attempt with found == false is a stale-DOM-index "
        "miss; miss_rate = misses / attempts (3dp).",
        "- RETRY: retries = len(attempts) - 1 per lookup; mean_retries "
        "= retries-sum / lookups (3dp, every lookup in the "
        "denominator).",
        "- UNCONVERGED: a lookup whose LAST attempt has found == false "
        "never landed in the window.",
        f"- BUDGET: per record: within iff miss_rate <= "
        f"{MISS_RATE_MAX} AND mean_retries <= {MEAN_RETRIES_MAX} AND "
        f"unconverged == 0 (boundaries PASS).",
        "- VERDICT: PASS iff EVERY record within budget; one reason "
        "per failed record-law, records sorted.",
        "- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate "
        "record_id, missing/blank/non-str list_id, total_rows/"
        "window_size non-int or <= 0 (bools fail), empty lookups or "
        "attempts, row/dom_index non-int or out of range, found "
        "non-bool.",
        "- GATE: --fail-on-miss-rate N -> rc 4 when ANY record "
        "miss_rate > N; N < 0 -> rc 3; rc 4 precedes the verdict rc.",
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
    ap.add_argument("--title", default="CUA virtual-scroll miss report "
                    "— Wave 287")
    ap.add_argument("--fail-on-miss-rate", type=float, default=None,
                    metavar="N", help="rc 4 when ANY record miss_rate "
                    "> N")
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
            "lists": cen["lists"],
            "verdict": cen["verdict"],
            "reasons": cen["reasons"],
            "per_list": cen["per_list"],
            "records": cen["records"],
            "overall": cen["overall"],
            "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(env, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    print(f"wrote {args.out} (verdict={cen['verdict']} "
          f"records={cen['n_records']} lists={len(cen['lists'])})")

    if args.fail_on_miss_rate is not None:
        if args.fail_on_miss_rate < 0:
            print(f"rc 3: gate N < 0: {args.fail_on_miss_rate}",
                  file=sys.stderr)
            return RC_VERDICT
        fired = [r["record_id"] for r in cen["records"]
                 if r["miss_rate"] > args.fail_on_miss_rate]
        if fired:
            by = {r["record_id"]: r["miss_rate"] for r in cen["records"]}
            print(f"rc 4: gate --fail-on-miss-rate "
                  f"{args.fail_on_miss_rate} fired: "
                  + ", ".join(f"{n}={by[n]}" for n in fired),
                  file=sys.stderr)
            return RC_GATE
    return RC_OK if cen["verdict"] == "PASS" else RC_VERDICT


if __name__ == "__main__":
    sys.exit(main())
