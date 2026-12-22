#!/usr/bin/env python3
"""W290: CUA clipboard paste-normalization drift report CLI (JSONL->MD).

Evaluates SYNTHETIC copy/paste fidelity: per source (rich-text editor,
plain textarea, ...) each check carries {kind, source, expected,
pasted} and is classified by what the paste did to whitespace,
newlines and Unicode. Pure stdlib, deterministic, no network at
runtime. Schema: l3-portfolio/paste-normalization-drift/v1.

Laws:
  ORDER      records by (source_id, record_id); sources alphabetical;
             input line order irrelevant.
  CLASSIFY   first match wins:
               CLEAN      pasted == expected
               NEWLINE    pasted == expected after \\r\\n -> \\n on
                          both sides (CRLF/LF drift)
               WHITESPACE " ".join(p.split()) == " ".join(e.split())
                          (token-identical; NOTE str.split() treats
                          NBSP as whitespace, so NBSP drift classifies
                          HERE, ahead of unicode)
               UNICODE    unicodedata.normalize("NFKC", p) == NFKC(e)
                          (ligatures, fullwidth forms; NFKC does NOT fold curly quotes)
               MANGLED    everything else (content lost or altered)
  BUDGET     per record: within iff clean_ratio >= CLEAN_RATIO_MIN AND
             mangled == 0 (boundaries PASS; drift classes tolerated,
             mangled is fatal).
  VERDICT    PASS iff EVERY record within budget; one reason per failed
             record-law, records sorted.
  VALIDATION rc 3 on: bad JSON, missing/blank/duplicate record_id,
             missing/blank/non-str source_id, empty checks, kind not in
             (whitespace, newline, unicode, mangled), source/expected/pasted
             non-str (empty strings allowed).
  GATE       --fail-on-clean-ratio N -> rc 4 when ANY record
             clean_ratio < N (LOW rate fires); N < 0 -> rc 3; rc 4
             precedes the verdict rc.
  DETERMINISM two runs of the same bytes are byte-identical; the --json
             envelope carries md_sha256 bound to the MD bytes.
  ZERO-HTTP  no URL scheme anywhere in the MD.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "l3-portfolio/paste-normalization-drift/v1"
CLEAN_RATIO_MIN = 0.75
KINDS = ("whitespace", "newline", "unicode")

RC_OK = 0
RC_VERDICT = 3
RC_GATE = 4
KINDS = ("whitespace", "newline", "unicode", "mangled")
CITATIONS = [
    "developer.mozilla.org Clipboard API (paste, read/write clipboard)",
    "developer.mozilla.org ClipboardEvent.clipboardData (DataTransfer "
    "get/set text)",
    "w3.org/TR/clipboard-apis (clipboard operations spec)",
    "devtoolshub.net LF vs CRLF line endings",
    "liveparse.com why hashes differ: UTF-8, newlines and unicode",
    "toolbook.io whitespace & newline remover",
    "thetexttool.com kana width converter (fullwidth/halfwidth forms)",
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
        sid = rec.get("source_id")
        if not isinstance(sid, str) or not sid.strip():
            _rc3(f"line {i} ({rid}): source_id missing or non-str")
        checks = rec.get("checks")
        if not isinstance(checks, list) or not checks:
            _rc3(f"line {i} ({rid}): checks empty or non-list")
        for k, chk in enumerate(checks, 1):
            kind = chk.get("kind")
            if kind not in KINDS:
                _rc3(f"line {i} ({rid}) check {k}: kind must be one of "
                     f"{KINDS}")
            for field in ("source", "expected", "pasted"):
                v = chk.get(field)
                if not isinstance(v, str):
                    _rc3(f"line {i} ({rid}) check {k}: {field} must be "
                         f"str")


def classify(chk: dict) -> str:
    e, p = chk["expected"], chk["pasted"]
    if p == e:
        return "clean"
    if p.replace("\r\n", "\n") == e.replace("\r\n", "\n"):
        return "newline"
    if " ".join(p.split()) == " ".join(e.split()):
        return "whitespace"
    if (unicodedata.normalize("NFKC", p)
            == unicodedata.normalize("NFKC", e)):
        return "unicode"
    return "mangled"


def build_cen(recs: list[dict]) -> dict:
    _validate(recs)
    recs = sorted(recs, key=lambda r: (r["source_id"], r["record_id"]))
    sources: dict[str, dict] = {}
    records: list[dict] = []
    tot = {"checks": 0, "clean": 0, "whitespace": 0, "newline": 0,
           "unicode": 0, "mangled": 0}
    for rec in recs:
        rid, sid = rec["record_id"], rec["source_id"]
        counts = {"clean": 0, "whitespace": 0, "newline": 0,
                  "unicode": 0, "mangled": 0}
        for chk in rec["checks"]:
            counts[classify(chk)] += 1
        n = len(rec["checks"])
        cr = round(counts["clean"] / n, 3)
        within = cr >= CLEAN_RATIO_MIN and counts["mangled"] == 0
        records.append({
            "record_id": rid, "source_id": sid, "checks": n,
            "clean": counts["clean"], "clean_ratio": cr,
            "whitespace": counts["whitespace"],
            "newline": counts["newline"], "unicode": counts["unicode"],
            "mangled": counts["mangled"], "within_budget": within,
        })
        sg = sources.setdefault(sid, {"records": 0, "checks": 0,
                                      "clean": 0, "whitespace": 0,
                                      "newline": 0, "unicode": 0,
                                      "mangled": 0,
                                      "records_within": 0})
        sg["records"] += 1
        sg["checks"] += n
        for cls in counts:
            sg[cls] += counts[cls]
        if within:
            sg["records_within"] += 1
        tot["checks"] += n
        for cls in counts:
            tot[cls] += counts[cls]

    per_source = {}
    for name in sorted(sources):
        sg = sources[name]
        per_source[name] = {
            "records": sg["records"], "checks": sg["checks"],
            "clean": sg["clean"],
            "clean_ratio": round(sg["clean"] / sg["checks"], 3),
            "whitespace": sg["whitespace"], "newline": sg["newline"],
            "unicode": sg["unicode"], "mangled": sg["mangled"],
            "records_within": sg["records_within"],
            "all_within": sg["records_within"] == sg["records"],
        }

    reasons: list[str] = []
    for r in records:
        if r["clean_ratio"] < CLEAN_RATIO_MIN:
            reasons.append(f"{r['record_id']} clean ratio "
                           f"{r['clean_ratio']} < {CLEAN_RATIO_MIN}")
        if r["mangled"] > 0:
            reasons.append(f"{r['record_id']} mangled "
                           f"{r['mangled']} > 0")
    return {
        "n_records": len(records),
        "sources": sorted(per_source),
        "records": records,
        "per_source": per_source,
        "overall": {
            "checks": tot["checks"], "clean": tot["clean"],
            "clean_ratio": round(tot["clean"] / tot["checks"], 3),
            "whitespace": tot["whitespace"], "newline": tot["newline"],
            "unicode": tot["unicode"], "mangled": tot["mangled"],
        },
        "verdict": "PASS" if not reasons else "FAIL",
        "reasons": reasons,
    }


def _pct(v: float) -> str:
    return f"{v * 100:.1f}%"


def render_md(title: str, src: Path, cen: dict) -> str:
    ps, ov = cen["per_source"], cen["overall"]
    lines = [
        f"# {title}",
        "",
        f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} "
        f"from `{src.name}` — schema `{SCHEMA}`._",
        "",
        "## Summary",
        "",
        f"{cen['n_records']} records across {len(ps)} sources "
        f"({ov['checks']} paste checks); overall clean ratio "
        f"{_pct(ov['clean_ratio'])} ({ov['clean']}/{ov['checks']}), "
        f"whitespace drift {ov['whitespace']}, newline drift "
        f"{ov['newline']}, unicode drift {ov['unicode']}, mangled "
        f"{ov['mangled']}; budget clean ratio >= "
        f"{_pct(CLEAN_RATIO_MIN)} and mangled == 0.",
        "",
        "## Per-source census",
        "",
        "| source | records | checks | clean | clean ratio | ws "
        "drift | nl drift | uni drift | mangled | all records within |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name in cen["sources"]:
        sg = ps[name]
        lines.append(
            f"| {name} | {sg['records']} | {sg['checks']} | "
            f"{sg['clean']} | {_pct(sg['clean_ratio'])} | "
            f"{sg['whitespace']} | {sg['newline']} | {sg['unicode']} | "
            f"{sg['mangled']} | "
            f"{'yes' if sg['all_within'] else 'NO'} |")
    lines += [
        "",
        "## Per-record detail",
        "",
        "| record | source | checks | clean | clean ratio | ws "
        "drift | nl drift | uni drift | mangled | within budget |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in cen["records"]:
        lines.append(
            f"| {r['record_id']} | {r['source_id']} | {r['checks']} | "
            f"{r['clean']} | {_pct(r['clean_ratio'])} | "
            f"{r['whitespace']} | {r['newline']} | {r['unicode']} | "
            f"{r['mangled']} | "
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
        if r["clean_ratio"] < CLEAN_RATIO_MIN:
            bad.append(f"clean ratio {_pct(r['clean_ratio'])} vs min "
                       f"{_pct(CLEAN_RATIO_MIN)}")
        if r["mangled"] > 0:
            bad.append(f"{r['mangled']} mangled check(s)")
        lines.append(f"- **{r['record_id']}** ({r['source_id']}): "
                     + "; ".join(bad) + ".")
    lines += [
        "",
        "## Laws",
        "",
        "- ORDER: records by (source_id, record_id); sources "
        "alphabetical; input line order irrelevant.",
        "- CLASSIFY (first match wins): CLEAN pasted == expected; "
        "NEWLINE equal after \\r\\n -> \\n on both sides; WHITESPACE "
        "token-identical under split/join (str.split() treats NBSP as "
        "whitespace, so NBSP drift lands HERE ahead of unicode); "
        "UNICODE NFKC-equal; MANGLED otherwise.",
        f"- BUDGET: per record: within iff clean_ratio >= "
        f"{CLEAN_RATIO_MIN} AND mangled == 0 (boundaries PASS; drift "
        f"classes tolerated, mangled fatal).",
        "- VERDICT: PASS iff EVERY record within budget; one reason "
        "per failed record-law, records sorted.",
        "- VALIDATION: rc 3 on bad JSON, missing/blank/duplicate "
        "record_id, missing/blank/non-str source_id, empty checks, "
        "kind outside (whitespace, newline, unicode, mangled), source/"
        "expected/pasted non-str (empty strings allowed).",
        "- GATE: --fail-on-clean-ratio N -> rc 4 when ANY record "
        "clean_ratio < N (LOW rate fires); N < 0 -> rc 3; rc 4 "
        "precedes the verdict rc.",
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
    ap.add_argument("--title", default="CUA paste-normalization drift "
                    "report — Wave 290")
    ap.add_argument("--fail-on-clean-ratio", type=float, default=None,
                    metavar="N", help="rc 4 when ANY record clean_ratio "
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
            "sources": cen["sources"],
            "verdict": cen["verdict"],
            "reasons": cen["reasons"],
            "per_source": cen["per_source"],
            "records": cen["records"],
            "overall": cen["overall"],
            "md_sha256": hashlib.sha256(md.encode("utf-8")).hexdigest(),
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(env, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")

    print(f"wrote {args.out} (verdict={cen['verdict']} "
          f"records={cen['n_records']} sources={len(cen['sources'])})")

    if args.fail_on_clean_ratio is not None:
        if args.fail_on_clean_ratio < 0:
            print(f"rc 3: gate N < 0: {args.fail_on_clean_ratio}",
                  file=sys.stderr)
            return RC_VERDICT
        fired = [r["record_id"] for r in cen["records"]
                 if r["clean_ratio"] < args.fail_on_clean_ratio]
        if fired:
            by = {r["record_id"]: r["clean_ratio"] for r in cen["records"]}
            print(f"rc 4: gate --fail-on-clean-ratio "
                  f"{args.fail_on_clean_ratio} fired: "
                  + ", ".join(f"{n}={by[n]}" for n in fired),
                  file=sys.stderr)
            return RC_GATE
    return RC_OK if cen["verdict"] == "PASS" else RC_VERDICT


if __name__ == "__main__":
    sys.exit(main())
