#!/usr/bin/env python3
"""eval_trace_redaction_verifier.py — eval trace redaction verifier (JSON -> MD).

Pure-stdlib CLI. Input: one JSON document describing a synthetic agent eval
trace — an ordered list of log RECORDS (`{id, span_type, text}`). Every record
is scanned for leaked placeholder patterns in three fixed families:

  email  [A-Za-z0-9][A-Za-z0-9_.+-]*@[A-Za-z0-9-]+(\\.[A-Za-z0-9-]+)+
  token  tok_[A-Za-z0-9]{6,}
  key    sk-[A-Za-z0-9]{8,}

A record is LEAKED when it holds >= 1 match, else CLEAN. Each leak yields one
remediation line naming the record, span type, family, matched text, byte
offset and the replacement token (`<email>` / `<token>` / `<key>`).

Output: ONE deterministic Markdown report (stdout, or --out FILE) plus a JSON
envelope (--json) with schema l3-portfolio/eval-trace-redaction-verifier/v1.

Laws (v1, documented, deterministic):
  RECORD LAW    records is a non-empty list of {id, span_type, text};
                span_type in system|user|assistant|tool_output; ids unique.
  FAMILY LAW    fixed ordered families email, token, key (regexes above);
                matches reported in (start offset, family order) sequence.
  VERDICT LAW   leaked iff >= 1 match; clean iff 0 matches; a record's
                verdict never depends on any other record.
  REMEDIATION LAW  one line per leak, records in document order, leaks in
                match order: `- [id] span=<span_type> family=<family>
                match='<text>' at=<offset> -> <token>`.
  CENSUS LAW    counts are records/clean/leaked plus per-family leak totals
                (a record with 2 families contributes to both).

rc: 0 ok · 3 validation error (stderr receipt, `etv:` prefix).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys

SCHEMA = "l3-portfolio/eval-trace-redaction-verifier/v1"

SPAN_TYPES = ("system", "user", "assistant", "tool_output")

# Fixed ordered families: (name, replacement token, compiled regex).
FAMILIES = (
    ("email", "<email>", re.compile(r"[A-Za-z0-9][A-Za-z0-9_.+-]*@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")),
    ("token", "<token>", re.compile(r"tok_[A-Za-z0-9]{6,}")),
    ("key", "<key>", re.compile(r"sk-[A-Za-z0-9]{8,}")),
)

FAMILY_NAMES = tuple(name for name, _, _ in FAMILIES)


class EtvError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _validate(doc):
    if not isinstance(doc, dict):
        raise EtvError("bad_schema")
    title = doc.get("title")
    if not isinstance(title, str) or not title.strip():
        raise EtvError("bad_title")
    records = doc.get("records")
    if not isinstance(records, list) or not records:
        raise EtvError("bad_records")
    seen = set()
    for rec in records:
        if not isinstance(rec, dict):
            raise EtvError("bad_record_id")
        rid = rec.get("id")
        if not isinstance(rid, str) or not rid:
            raise EtvError("bad_record_id")
        if rid in seen:
            raise EtvError("dup_record_id")
        seen.add(rid)
        if rec.get("span_type") not in SPAN_TYPES:
            raise EtvError("bad_span_type")
        text = rec.get("text")
        if not isinstance(text, str):
            raise EtvError("bad_text")


def _scan(rec):
    """Leaks for one record: list of {family, token, match, start, end} in
    (start, family order) sequence."""
    leaks = []
    text = rec["text"]
    for order, (family, token, rx) in enumerate(FAMILIES):
        for m in rx.finditer(text):
            leaks.append(
                {
                    "family": family,
                    "token": token,
                    "match": m.group(0),
                    "start": m.start(),
                    "end": m.end(),
                    "_order": order,
                }
            )
    leaks.sort(key=lambda x: (x["start"], x["_order"]))
    for leak in leaks:
        del leak["_order"]
    return leaks


def score(doc):
    _validate(doc)
    records_out = []
    remediation = []
    clean = leaked_n = 0
    family_totals = {name: 0 for name in FAMILY_NAMES}
    for rec in doc["records"]:
        leaks = _scan(rec)
        verdict = "leaked" if leaks else "clean"
        if leaks:
            leaked_n += 1
            for leak in leaks:
                family_totals[leak["family"]] += 1
                remediation.append(
                    f"- [{rec['id']}] span={rec['span_type']} "
                    f"family={leak['family']} match='{leak['match']}' "
                    f"at={leak['start']} -> {leak['token']}"
                )
        else:
            clean += 1
        records_out.append(
            {
                "id": rec["id"],
                "span_type": rec["span_type"],
                "verdict": verdict,
                "matches": leaks,
            }
        )
    census = {
        "records": len(doc["records"]),
        "clean": clean,
        "leaked": leaked_n,
        "families": family_totals,
    }
    env = {
        "schema": SCHEMA,
        "title": doc["title"],
        "census": census,
        "records": records_out,
        "remediation": remediation,
    }
    md = _render(doc["title"], census, records_out, remediation)
    env["markdown_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()
    return env, md


def _render(title, census, records_out, remediation):
    fam = census["families"]
    lines = [
        f"# Eval Trace Redaction Verifier — {title}",
        "",
        f"- records: {census['records']} · clean: {census['clean']} · "
        f"leaked: {census['leaked']} · family leak totals: "
        f"email {fam['email']}, token {fam['token']}, key {fam['key']}",
        "",
        "## Remediation lines",
        "",
    ]
    if remediation:
        lines.extend(remediation)
    else:
        lines.append("_none — every record is clean_")
    lines.extend(
        [
            "",
            "## Record census",
            "",
            "| record | span_type | verdict | leaks |",
            "|---|---|---|---|",
        ]
    )
    for r in records_out:
        lines.append(
            f"| {r['id']} | {r['span_type']} | {r['verdict']} | {len(r['matches'])} |"
        )
    lines.append("")
    return "\n".join(lines)


def run(doc):
    env, md = score(doc)
    return env, md


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON input document")
    ap.add_argument("--out", help="write the Markdown report to this path")
    ap.add_argument("--json", action="store_true", help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout report")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"etv: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, md = run(doc)
    except EtvError as exc:
        print(f"etv: {exc.code}", file=sys.stderr)
        return 3
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(md, end="")
    if args.out and not args.quiet:
        print(f"etv: wrote {args.out} (sha256 {env['markdown_sha256'][:12]})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())