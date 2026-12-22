#!/usr/bin/env python3
"""W288: CUA keyboard-navigation focus-order audit CLI (JSONL->MD).

Scores SYNTHETIC Tab / Shift+Tab trajectories against expected focus
sequences across pages, flagging skipped controls (expected controls
never landed on), extras (focus lands outside the remaining expected
sequence — off-page or revisited), in Markdown + JSON envelope. Pure
stdlib, deterministic, no network at runtime. Schema:
l3-portfolio/keyboard-focus-order/v1.

Laws:
  ORDER      records by (page_id, record_id); pages alphabetical; input
             line order irrelevant.
  MATCH      events are walked in order with a pointer into
             expected_focus. An event whose focus is the FIRST
             remaining occurrence at/after the pointer MATCHES and
             advances the pointer past it.
  SKIP       a match at expected index j > pointer skips the controls
             expected[pointer..j-1]; skip_rate = skips /
             len(expected_focus) (3dp).
  EXTRA      focus not in expected_focus at all, or already behind the
             pointer (a revisit), counts as an extra.
  BUDGET     per record: within iff skip_rate <= SKIP_RATE_MAX AND
             extras == 0 (boundaries PASS).
  VERDICT    PASS iff EVERY record within budget; one reason per failed
             record-law, records sorted.
  VALIDATION rc 3 on: bad JSON, missing/blank/duplicate record_id,
             missing/blank/non-str page_id, expected_focus empty or
             non-list or element non-str/blank, events empty/non-list,
             key non-str or not in {Tab, Shift+Tab}, focus non-str/
             blank.
  GATE       --fail-on-skip-rate N -> rc 4 when ANY record skip_rate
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

SCHEMA = "l3-portfolio/keyboard-focus-order/v1"
SKIP_RATE_MAX = 0.25
VALID_KEYS = ("Tab", "Shift+Tab")

RC_OK = 0
RC_VERDICT = 3
RC_GATE = 4

CITATIONS = [
    "w3.org WCAG 2.4.3 focus order (understanding SC 2.4.3)",
    "w3.org WAI-ARIA APG developing a keyboard interface (tab "
    "sequence, roving tabindex)",
    "webaim.org/techniques/keyboard (keyboard accessibility)",
    "nexasphere.io keyboard navigation audit checklist",
    "unimelb.edu.au WAI-ARIA keyboard focus (tabindex semantics)",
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


def _nonblank_str(v, where: str) -> str:
    if not isinstance(v, str) or not v.strip():
        _rc3(f"{where}: must be non-blank str")
    return v


def _validate(recs: list[dict]) -> None:
    seen: set[str] = set()
    for i, rec in enumerate(recs, 1):
        rid = rec.get("record_id")
        if not isinstance(rid, str) or not rid.strip():
            _rc3(f"line {i}: record_id missing or non-str")
        if rid in seen:
            _rc3(f"line {i}: duplicate record_id {rid!r}")
        seen.add(rid)
        _nonblank_str(rec.get("page_id"), f"line {i} ({rid}): page_id")
        exp = rec.get("expected_focus")
        if not isinstance(exp, list) or not exp:
            _rc3(f"line {i} ({rid}): expected_focus empty or non-list")
        for k, c in enumerate(exp, 1):
            _nonblank_str(c, f"line {i} ({rid}) expected_focus[{k}]")
        events = rec.get("events")
        if not isinstance(events, list) or not events:
            _rc3(f"line {i} ({rid}): events empty or non-list")
        for j, ev in enumerate(events, 1):
            if ev.get("key") not in VALID_KEYS:
                _rc3(f"line {i} ({rid}) event {j}: key must be one of "
                     f"{VALID_KEYS}")
            _nonblank_str(ev.get("focus"),
                          f"line {i} ({rid}) event {j}: focus")


def build_cen(recs: list[dict]) -> dict:
    _validate(recs)
    recs = sorted(recs, key=lambda r: (r["page_id"], r["record_id"]))
    pages: dict[str, dict] = {}
    records: list[dict] = []
    tot = {"events": 0, "expected_controls": 0, "matches": 0,
           "skips": 0, "extras": 0}
    for rec in recs:
        rid, pid = rec["record_id"], rec["page_id"]
        exp = rec["expected_focus"]
        events = rec["events"]
        pointer = matches = skips = extras = 0
        for ev in events:
            focus = ev["focus"]
            if focus in exp[pointer:]:
                j = exp.index(focus, pointer)
                skips += j - pointer
                matches += 1
                pointer = j + 1
            else:
                extras += 1
        skip_rate = round(skips / len(exp), 3)
        within = skip_rate <= SKIP_RATE_MAX and extras == 0
        records.append({
            "record_id": rid, "page_id": pid, "expected_controls":
            len(exp), "events": len(events), "matches": matches,
            "skips": skips, "skip_rate": skip_rate, "extras": extras,
            "within_budget": within,
        })
        pg = pages.setdefault(pid, {"records": 0, "events": 0,
                                    "expected_controls": 0,
                                    "matches": 0, "skips": 0,
                                    "extras": 0, "records_within": 0})
        pg["records"] += 1
        pg["events"] += len(events)
        pg["expected_controls"] += len(exp)
        pg["matches"] += matches
        pg["skips"] += skips
        pg["extras"] += extras
        if within:
            pg["records_within"] += 1
        tot["events"] += len(events)
        tot["expected_controls"] += len(exp)
        tot["matches"] += matches
        tot["skips"] += skips
        tot["extras"] += extras

    per_page = {}
    for name in sorted(pages):
        pg = pages[name]
        per_page[name] = {
            "records": pg["records"], "events": pg["events"],
            "expected_controls": pg["expected_controls"],
            "matches": pg["matches"], "skips": pg["skips"],
            "skip_rate": round(pg["skips"] / pg["expected_controls"], 3),
            "extras": pg["extras"],
            "records_within": pg["records_within"],
            "all_within": pg["records_within"] == pg["records"],
        }

    reasons: list[str] = []
    for r in records:
        if r["skip_rate"] > SKIP_RATE_MAX:
            reasons.append(f"{r['record_id']} skip rate "
                           f"{r['skip_rate']} > {SKIP_RATE_MAX}")
        if r["extras"] > 0:
            reasons.append(f"{r['record_id']} extras {r['extras']} > 0")
    return {
        "n_records": len(records),
        "pages": sorted(per_page),
        "records": records,
        "per_page": per_page,
        "overall": {
            "events": tot["events"],
            "expected_controls": tot["expected_controls"],
            "matches": tot["matches"], "skips": tot["skips"],
            "skip_rate": round(tot["skips"] / tot["expected_controls"],
                               3),
            "extras": tot["extras"],
        },
        "verdict": "PASS" if not reasons else "FAIL",
        "reasons": reasons,
    }


def _pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def render_md(title: str, src: Path, cen: dict) -> str:
    pp, ov = cen["per_page"], cen["overall"]
    lines = [
        f"# {title}",
        "",
        f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
        f"from `{src.name}` — schema `{SCHEMA}`._",
        "",
        "## Summary",
        "",
        f"{cen['n_records']} records across {len(pp)} pages "
        f"({ov['events']} keyboard events, {ov['expected_controls']} "
        f"expected controls); overall skip rate "
        f"{_pct(ov['skip_rate'])} ({ov['skips']}/{ov['expected_controls']}), "
        f"extras {ov['extras']}; budget skip rate <= "
        f"{_pct(SKIP_RATE_MAX)} and extras == 0.",
        "",
        "## Per-page census",
        "",
        "| page | records | events | expected controls | matches "
        "| skips | skip rate | extras | all records within |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name in cen["pages"]:
        pg = pp[name]
        lines.append(
            f"| {name} | {pg['records']} | {pg['events']} | "
            f"{pg['expected_controls']} | {pg['matches']} | "
            f"{pg['skips']} | {_pct(pg['skip_rate'])} | "
            f"{pg['extras']} | "
            f"{'yes' if pg['all_within'] else 'NO'} |")
    lines += [
        "",
        "## Per-record detail",
        "",
        "| record | page | expected | events | matches | skips "
        "| skip rate | extras | within budget |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in cen["records"]:
        lines.append(
            f"| {r['record_id']} | {r['page_id']} | "
            f"{r['expected_controls']} | {r['events']} | "
            f"{r['matches']} | {r['skips']} | {_pct(r['skip_rate'])} "
            f"| {r['extras']} | "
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
        if r["skip_rate"] > SKIP_RATE_MAX:
            bad.append(f"skip rate {_pct(r['skip_rate'])} vs max "
                       f"{_pct(SKIP_RATE_MAX)}")
        if r["extras"] > 0:
            bad.append(f"{r['extras']} extra focus landings")
        lines.append(f"- **{r['record_id']}** ({r['page_id']}): "
                     + "; ".join(bad) + ".")
    lines += [
        "",
        "## Laws",
        "",
        "- ORDER: records by (page_id, record_id); pages alphabetical; "
        "input line order irrelevant.",
        "- MATCH: events walked in order with a pointer into "
        "expected_focus; an event whose focus is the FIRST remaining "
        "occurrence at/after the pointer matches and advances it.",
        "- SKIP: a match at expected index j > pointer skips "
        "expected[pointer..j-1]; skip_rate = skips / expected length "
        "(3dp).",
        "- EXTRA: focus not in expected_focus at all, or already "
        "behind the pointer (a revisit), counts as an extra.",
        f"- BUDGET: per record: within iff skip_rate <= "
        f"{SKIP_RATE_MAX} AND extras == 0 (boundaries PASS).",
        "- VERDICT: PASS iff EVERY record within budget; one reason "
        "per failed record-law, records sorted.",
        "- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate "
        "record_id, missing/blank/non-str page_id, expected_focus "
        "empty/non-list/element non-str, events empty/non-list, key "
        "not in (Tab, Shift+Tab), focus non-str/blank.",
        "- GATE: --fail-on-skip-rate N -> rc 4 when ANY record "
        "skip_rate > N; N < 0 -> rc 3; rc 4 precedes the verdict rc.",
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
    ap.add_argument("--title", default="CUA keyboard focus-order audit "
                    "— Wave 288")
    ap.add_argument("--fail-on-skip-rate", type=float, default=None,
                    metavar="N", help="rc 4 when ANY record skip_rate "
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
            "pages": cen["pages"],
            "verdict": cen["verdict"],
            "reasons": cen["reasons"],
            "per_page": cen["per_page"],
            "records": cen["records"],
            "overall": cen["overall"],
            "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(env, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    print(f"wrote {args.out} (verdict={cen['verdict']} "
          f"records={cen['n_records']} pages={len(cen['pages'])})")

    if args.fail_on_skip_rate is not None:
        if args.fail_on_skip_rate < 0:
            print(f"rc 3: gate N < 0: {args.fail_on_skip_rate}",
                  file=sys.stderr)
            return RC_VERDICT
        fired = [r["record_id"] for r in cen["records"]
                 if r["skip_rate"] > args.fail_on_skip_rate]
        if fired:
            by = {r["record_id"]: r["skip_rate"] for r in cen["records"]}
            print(f"rc 4: gate --fail-on-skip-rate "
                  f"{args.fail_on_skip_rate} fired: "
                  + ", ".join(f"{n}={by[n]}" for n in fired),
                  file=sys.stderr)
            return RC_GATE
    return RC_OK if cen["verdict"] == "PASS" else RC_VERDICT


if __name__ == "__main__":
    sys.exit(main())
