#!/usr/bin/env python3
"""Wave 270 — structured-output JSON repair rate summary (JSONL -> Markdown).

Reads JSONL records {model, raw_ok, repair_ok} — synthetic structured-output
generations where each record states whether the RAW model output passed the
JSON schema (raw_ok) and whether the output passed AFTER a JSON repair pass
(trailing commas, single quotes, truncation healing; repair_ok). Groups
records by model FAMILY (first dash-token of model, lowercased) and renders
a deterministic Markdown report: verdict banner + summary metric table +
per-family raw-vs-repaired pass-rate table + findings + pinned md_sha256.

Rate laws (all exact Fractions, no timestamps, deterministic):
- Each line must parse as a JSON object (bad_json); model a non-empty
  string (bad_model); raw_ok/repair_ok strict JSON booleans (bad_bool).
- family = model.strip().split("-")[0].lower(); empty family or family
  containing "|" (would break the MD table) -> bad_family.
- Per family (sorted family asc): n, raw_pass, repaired_pass,
  raw_rate = raw_pass/n, repaired_rate = repaired_pass/n,
  delta = repaired_rate - raw_rate (exact Fraction; signed display
  "+0.3333" / "0.0000" / "-0.2500"); rescues = #(raw fail, repair pass);
  breaks = #(raw pass, repair fail).
- Gate: min family delta >= --min-delta (default "0") INCLUSIVE, else rc 3;
  worst family = argmin delta, ties smallest family name.
- findings: ["rescues"] when any family rescued >= 1 record; ["breaks"]
  when any family broke >= 1 record (both can fire).
- MAX_RECORDS 400 (bad_max_records); empty file -> bad_rows.

Structural failures (rc 2, one code): bad_name, bad_json, bad_model,
bad_bool, bad_family, bad_rows, bad_max_records, bad_title, bad_min_delta.

Exit codes: 0 clean (no findings, gate passes) / 1 PASS with findings /
2 structural / 3 gate breach (min delta below --min-delta) / 4 breach with
--fail-on-verdict.

Determinism: utf-8-sig BOM first char, no timestamps, record-order
invariant (families sorted; per-family counts order-insensitive); the
``md_sha256`` stat pins the report with the placeholder removed.

Sources (search_hub web 2026-12-22): jsonprism.com/learn/fixing-llm-json;
enhancelearning.ai "Building Retry Logic for LLM Structured Output
Failures"; quantaintelligence.ai "Repairing Invalid JSON from LLM
Responses"; flyingfishspace.com "Fixing Malformed JSON from LLM Output: A
Field Guide"; ilirivezaj.com "Structured Outputs and Constrained
Decoding"; blog.datatool.dev/blog/fix-malformed-json.

Usage:
  python3 json_repair_rate_summary_md.py \
      --jsonl json_repair_rate_summary_example.jsonl \
      --out runs/json-repair-rate/report.md
"""

import argparse
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path

PREFIX = "jrrs"
MAX_RECORDS = 400
DEFAULT_MIN_DELTA = "0"
FINDING_TEXT = {
    "rescues": "failed the raw schema but passed after JSON repair",
    "breaks": "passed the raw schema but failed after JSON repair",
}


class Structural(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code = code
        self.detail = detail


def _dec(x):
    d = Decimal(x.numerator) / Decimal(x.denominator)
    return str(d.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP))


def _sdelta(fr):
    return ("+" if fr > 0 else "") + _dec(fr)


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_records(path):
    """Read JSONL records; every law violation raises Structural."""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        raise Structural("bad_name", str(path))
    records = []
    for ln, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except ValueError:
            raise Structural("bad_json", "line %d" % ln)
        if not isinstance(rec, dict):
            raise Structural("bad_json", "line %d" % ln)
        model = rec.get("model")
        if not isinstance(model, str) or not model.strip():
            raise Structural("bad_model", "line %d" % ln)
        for key in ("raw_ok", "repair_ok"):
            if not isinstance(rec.get(key), bool):
                raise Structural("bad_bool", "%s line %d" % (key, ln))
        family = model.strip().split("-")[0].lower()
        if not family or "|" in family:
            raise Structural("bad_family", "%s line %d" % (family, ln))
        records.append({"family": family, "raw_ok": rec["raw_ok"],
                        "repair_ok": rec["repair_ok"]})
    if not records:
        raise Structural("bad_rows")
    if len(records) > MAX_RECORDS:
        raise Structural("bad_max_records", str(len(records)))
    return records


def analyze(records, min_delta):
    """Per-family raw-vs-repaired census; exact Fractions; sorted output."""
    acc = {}
    for r in records:
        row = acc.setdefault(r["family"], {"n": 0, "raw": 0, "rep": 0,
                                           "resc": 0, "brk": 0})
        row["n"] += 1
        row["raw"] += 1 if r["raw_ok"] else 0
        row["rep"] += 1 if r["repair_ok"] else 0
        if not r["raw_ok"] and r["repair_ok"]:
            row["resc"] += 1
        if r["raw_ok"] and not r["repair_ok"]:
            row["brk"] += 1
    families = []
    for name in sorted(acc):
        row = acc[name]
        raw_rate = Fraction(row["raw"], row["n"])
        rep_rate = Fraction(row["rep"], row["n"])
        families.append({"family": name, "n": row["n"], "raw": row["raw"],
                         "rep": row["rep"], "raw_rate": raw_rate,
                         "rep_rate": rep_rate, "delta": rep_rate - raw_rate,
                         "resc": row["resc"], "brk": row["brk"]})
    worst_fam = min(families, key=lambda f: (f["delta"], f["family"]))
    gate_passed = worst_fam["delta"] >= min_delta
    rescues = sum(f["resc"] for f in families)
    breaks = sum(f["brk"] for f in families)
    findings = []
    if rescues:
        findings.append("rescues")
    if breaks:
        findings.append("breaks")
    return {"families": families, "n_records": len(records),
            "raw_total": sum(f["raw"] for f in families),
            "rep_total": sum(f["rep"] for f in families),
            "min_delta": worst_fam["delta"], "worst": worst_fam["family"],
            "gate_passed": gate_passed, "rescues": rescues, "breaks": breaks,
            "findings": findings}


def render_md(env, a):
    verdict = "PASS" if env["gate_passed"] else "FAIL"
    min_disp = _dec(env["min_delta"])
    nf = len(env["families"])
    parts = [
        "\ufeff# " + a.title.strip(),
        "",
        "**VERDICT:** %s - min family delta %s >= --min-delta %s (inclusive); "
        "families %d; records %d; rescues %d; breaks %d; worst family %s "
        "delta %s." % (verdict, min_disp, a.min_delta, nf, env["n_records"],
                        env["rescues"], env["breaks"], env["worst"], min_disp),
        "",
        "## Summary",
        "",
        "| metric | value |",
        "|---|---|",
        "| families | %d |" % nf,
        "| records | %d |" % env["n_records"],
        "| raw schema pass | %s (%d/%d) |" % (_dec(Fraction(env["raw_total"],
                                                      env["n_records"])),
                                              env["raw_total"], env["n_records"]),
        "| repaired schema pass | %s (%d/%d) |" % (_dec(Fraction(env["rep_total"],
                                                                 env["n_records"])),
                                                   env["rep_total"], env["n_records"]),
        "| rescue count | %d |" % env["rescues"],
        "| break count | %d |" % env["breaks"],
        "| min family delta | %s |" % min_disp,
        "| worst family | %s |" % env["worst"],
        "",
        "## Families",
        "",
        "| family | n | raw pass | repaired pass | delta | rescues | breaks |",
        "|---|---|---|---|---|---|---|",
    ]
    for f in env["families"]:
        parts.append("| %s | %d | %s (%d/%d) | %s (%d/%d) | %s | %d | %d |"
                     % (f["family"], f["n"], _dec(f["raw_rate"]), f["raw"], f["n"],
                        _dec(f["rep_rate"]), f["rep"], f["n"],
                        _sdelta(f["delta"]), f["resc"], f["brk"]))
    parts += ["", "## Findings", ""]
    if env["findings"]:
        counts = {"rescues": env["rescues"], "breaks": env["breaks"]}
        for f in env["findings"]:
            parts.append("- `%s` (%d) - %s" % (f, counts[f], FINDING_TEXT[f]))
    else:
        parts.append("- _none_")
    parts += [
        "",
        "n_records: %d | min_delta: %s | gate: %s | findings: %s | "
        "md_sha256: {SHA}" % (env["n_records"], min_disp, verdict,
                              ",".join(env["findings"]) or "none"),
        "",
    ]
    text = "\n".join(parts)
    sha = _sha(text.replace("{SHA}", ""))
    return text.replace("{SHA}", sha)


def _frac_or_none(raw):
    try:
        v = Fraction(raw)
    except (ValueError, ZeroDivisionError):
        return None
    return v if v >= 0 else None


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Structured-output JSON repair rate summary "
                    "(JSONL -> Markdown).")
    ap.add_argument("--jsonl", required=True,
                    help="input JSONL records {model, raw_ok, repair_ok}")
    ap.add_argument("--out", required=True, help="output Markdown path")
    ap.add_argument("--min-delta", default=DEFAULT_MIN_DELTA,
                    help="gate on the worst family delta, exact Fraction, "
                         "INCLUSIVE (default %s)" % DEFAULT_MIN_DELTA)
    ap.add_argument("--title", default="Structured-output JSON repair rate summary",
                    help="report title")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="exit 4 instead of 3 on gate breach")
    args = ap.parse_args(argv)

    try:
        records = load_records(Path(args.jsonl))
    except Structural as exc:
        print("%s: rc=2 %s %s" % (PREFIX, exc.code, exc.detail))
        return 2

    min_delta = _frac_or_none(args.min_delta)
    if min_delta is None:
        print("%s: rc=2 bad_min_delta %s" % (PREFIX, args.min_delta))
        return 2
    if not args.title.strip():
        print("%s: rc=2 bad_title" % PREFIX)
        return 2

    env = analyze(records, min_delta)
    text = render_md(env, args)
    out = Path(args.out)
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
    except OSError as exc:
        print("%s: rc=2 bad_name %s" % (PREFIX, exc))
        return 2

    rc = 0
    if env["findings"]:
        rc = 1
    if not env["gate_passed"]:
        rc = 3
    if not env["gate_passed"] and args.fail_on_verdict:
        rc = 4
    line = ("%s: rc=%d verdict=%s families=%d records=%d min_delta=%s "
            "worst=%s rescues=%d"
            % (PREFIX, rc, "PASS" if env["gate_passed"] else "FAIL",
               len(env["families"]), env["n_records"], _dec(env["min_delta"]),
               env["worst"], env["rescues"]))
    if env["findings"]:
        line += " findings=" + ",".join(env["findings"])
    print(line)
    return rc


if __name__ == "__main__":
    import sys
    sys.exit(main())
