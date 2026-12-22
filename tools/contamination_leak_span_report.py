#!/usr/bin/env python3
"""contamination_leak_span_report.py — JSONL -> Markdown (wave 250).

Pure-Python stdlib CLI: synthetic eval prompts x a suite of named reference
corpora -> clean Markdown contamination report with a NEW contiguous
LEAK-SPAN law on top of the carried set-overlap laws of
contamination_ngram_overlap.py (w182) and dataset_contamination_matrix.py
(w246). Deterministic (no timestamps); strict L2/L3 air-gap.

Input: JSONL, one record per line (schema
l3-portfolio/contamination-leak-span-report/v1)::

    {"name": "math-word-problem-01",
     "prompt": "A train travels 90 km in 1.5 hours. ...",
     "corpora": {"web-corpus": "A train travels 90 km ...",
                 "book-corpus": "Trains cover ..."}}

Laws:
  - tokenizer: ``[a-z0-9]+`` on lowercased text (punctuation AND the decimal
    point split: "1.5" -> "1", "5"; "n-gram" -> "n", "gram")
  - CARRIED set-overlap law: overlap(n) = |prompt n-grams INTERSECTION
    corpus n-grams| / |prompt n-grams| * 100 over DISTINCT sets, n = 1..4;
    empty prompt n-gram set -> pct 0.0 (never a division by zero);
    unigrams reported, never drive the verdict
  - CARRIED pair verdict: clean = no n>=2 shared; light = some n>=2 shared
    but max overlap (n>=2) < threshold; contaminated = max (n>=2) >=
    threshold (default 10.0, >= law); empty corpus TEXT is a valid
    0.0%/clean pair
  - NEW LEAK-SPAN law: streak = the LONGEST CONTIGUOUS token run shared by
    prompt and corpus (longest common substring over token sequences, DP);
    reported as streak_len (token count), streak_start (0-based prompt
    position of the earliest optimal run), streak_frac = start / len(prompt
    tokens) (3dp) and a POSITION BUCKET: frac < 1/3 -> "head", < 2/3 ->
    "mid", else "tail"; no shared run -> streak_len 0, frac None, bucket
    "-"
  - streak tie laws: among equally-long runs the EARLIEST prompt start
    wins; across corpora the corpus-id-sorted FIRST pair wins (worst-pair
    tie law carried: max max_ge2, ties -> (name, corpus) sorted order)
  - gate: PASS iff contaminated-pair count <= max_contaminated (inclusive,
    default 0); CLI --max-contaminated K, --threshold T
  - record violations (bad_json, bad_record, empty_prompt,
    empty_corpora, bad_corpora_map) + payload codes (bad_threshold,
    bad_max_contaminated) never crash: collected, (kind, name) sorted,
    rc 2; empty_input when zero good records
  - Markdown pipes escaped (``|`` -> ``\\|``), newlines flattened in cells

Exit codes (house law): 0 rendered + PASS; 3 gate FAIL; 4 gate FAIL with
--fail-on-verdict; 2 violations / bad payload / unreadable input. --json
emits the envelope (md_sha256 included); --out writes the Markdown report.
Prefix "lsr:".

Grounding: arxiv.org/html/2311.09154v2 (decontamination via n-gram
matching); github.com/ak495867/Contagio (contamination microscope);
weimeta.cn glossary data-contamination (leak overlap); search_hub web
2026-12-22.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

PREFIX = "lsr"
SCHEMA = "l3-portfolio/contamination-leak-span-report/v1"
DEFAULT_NAME = "contamination-leak-span-report"
MAX_N = 4
DEFAULT_THRESHOLD = 10.0
DEFAULT_MAX_CONTAMINATED = 0
_TOKEN = re.compile(r"[a-z0-9]+")


class LsrError(Exception):
    """Violation with a stable code (printed as '<code>: <message>')."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__("%s: %s" % (code, message))
        self.code = code


def tokenize(text) -> list:
    return _TOKEN.findall(str(text).lower())


def ngrams(tokens, n):
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def overlap(pt, ct, n) -> dict:
    pg = ngrams(pt, n)
    if not pg:
        return {"matched": 0, "total": 0, "pct": 0.0}
    cg = ngrams(ct, n)
    matched = len(pg & cg)
    return {"matched": matched, "total": len(pg),
            "pct": matched / len(pg) * 100.0}


def longest_streak(pt, ct):
    """(start_in_prompt, tokens) — longest CONTIGUOUS common run, DP.

    Tie law: earliest prompt start among equally-long runs (strict '>'
    keeps the first-found earliest when scanning prompt order... the DP
    below extends left-to-right per prompt position and only replaces on
    a strictly longer run, so the earliest start wins ties).
    """
    best_start, best_len = 0, 0
    n, m = len(pt), len(ct)
    if n == 0 or m == 0:
        return 0, []
    # dp[j] = length of common suffix ending at pt[i], ct[j]
    dp = [0] * (m + 1)
    for i in range(1, n + 1):
        new_dp = [0] * (m + 1)
        for j in range(1, m + 1):
            if pt[i - 1] == ct[j - 1]:
                new_dp[j] = dp[j - 1] + 1
                if new_dp[j] > best_len:
                    best_len = new_dp[j]
                    best_start = i - best_len
        dp = new_dp
    return best_start, pt[best_start:best_start + best_len]


def bucket_of(frac) -> str:
    if frac is None:
        return "-"
    if frac < 1.0 / 3.0:
        return "head"
    if frac < 2.0 / 3.0:
        return "mid"
    return "tail"


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def parse_jsonl(text) -> list:
    """Return list of parsed records (None = bad line)."""
    records = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            records.append(None)
    return records


def _pair(pt, ct, corpus_id, threshold) -> dict:
    overlaps = {str(n): overlap(pt, ct, n) for n in range(1, MAX_N + 1)}
    ge2 = [overlaps[str(n)]["pct"] for n in range(2, MAX_N + 1)]
    max_ge2 = max(ge2)
    flagged = any(overlaps[str(n)]["matched"] > 0
                  for n in range(2, MAX_N + 1))
    if not flagged:
        verdict = "clean"
    elif max_ge2 >= threshold:
        verdict = "contaminated"
    else:
        verdict = "light"
    start, streak = longest_streak(pt, ct)
    frac = round(start / len(pt), 3) if (pt and streak) else None
    return {"corpus": corpus_id, "overlaps": overlaps,
            "max_overlap_pct": max_ge2, "verdict": verdict,
            "streak_len": len(streak), "streak_start": start,
            "streak_frac": frac, "bucket": bucket_of(frac),
            "streak_tokens": streak}


def build_report(records, threshold=DEFAULT_THRESHOLD,
                 max_contaminated=DEFAULT_MAX_CONTAMINATED,
                 name=DEFAULT_NAME):
    """Returns (md, violations, out_records, summary, rc_gate)."""
    violations = []
    out = []
    for idx, rec in enumerate(records):
        if rec is None:
            violations.append({"kind": "bad_json", "name": str(idx)})
            continue
        if not isinstance(rec, dict):
            violations.append({"kind": "bad_record", "name": str(idx)})
            continue
        raw_name = rec.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            violations.append({"kind": "bad_record", "name": str(idx)})
            continue
        rec_name = raw_name.strip()
        prompt = rec.get("prompt")
        corpora = rec.get("corpora")
        if not isinstance(prompt, str):
            violations.append({"kind": "bad_record", "name": rec_name})
            continue
        if not isinstance(corpora, dict) or not corpora:
            violations.append({"kind": "empty_corpora", "name": rec_name})
            continue
        bad_map = [k for k, v in corpora.items() if not isinstance(v, str)]
        if bad_map:
            violations.append({"kind": "bad_corpora_map", "name": rec_name})
            continue
        pt = tokenize(prompt)
        if not pt:
            violations.append({"kind": "empty_prompt", "name": rec_name})
            continue
        pairs = [_pair(pt, tokenize(text), cid, threshold)
                 for cid, text in sorted(corpora.items())]
        worst = max(pairs, key=lambda p: p["max_overlap_pct"])
        ties = [p for p in pairs
                if p["max_overlap_pct"] == worst["max_overlap_pct"]]
        worst = ties[0]                      # corpus-sorted order -> first
        out.append({"name": rec_name, "pairs": pairs,
                    "worst_pair": {"corpus": worst["corpus"],
                                   "pct": worst["max_overlap_pct"],
                                   "verdict": worst["verdict"]}})
    if not out:
        violations.append({"kind": "empty_input", "name": ""})
    violations.sort(key=lambda v: (v["kind"], v["name"]))
    counts = {"clean": 0, "light": 0, "contaminated": 0}
    for r in out:
        for p in r["pairs"]:
            counts[p["verdict"]] += 1
    worst_rec = None
    for r in out:                            # sorted record order -> first
        w = r["worst_pair"]
        if worst_rec is None or w["pct"] > worst_rec["pct"] + 1e-12:
            worst_rec = {"name": r["name"], **w}
    summary = {"n_records": len(out),
               "n_pairs": sum(len(r["pairs"]) for r in out), **counts,
               "worst_pair": worst_rec}
    gate = "PASS" if counts["contaminated"] <= max_contaminated else "FAIL"
    md = render_md(name, out, summary, threshold, max_contaminated, gate)
    return md, violations, out, summary, gate


def _esc_md(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _span_cell(p) -> str:
    if p["streak_len"] == 0:
        return "-"
    return "%d tok @ %s (%s)" % (p["streak_len"],
                                 "%.2f" % p["streak_frac"], p["bucket"])


def render_md(name, out, summary, threshold, max_contaminated, gate) -> str:
    lines = [
        "# Contamination leak-span report — %s" % _esc_md(name),
        "",
        "Exact distinct n-gram overlap (n=1..%d, tokenizer ``[a-z0-9]+``) "
        "PLUS the contiguous leak-span law (longest shared token run, "
        "prompt position bucket). Verdict: clean = no n>=2 shared; light = "
        "shared but max(n>=2) < %.1f%%; contaminated = max(n>=2) >= "
        "%.1f%%. Gate: PASS iff contaminated pairs <= %d."
        % (MAX_N, threshold, threshold, max_contaminated),
        "",
        "| prompt | corpus | n=1 | n=2 | n=3 | n=4 "
        "| max(n>=2) | verdict | leak span |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in out:
        for p in r["pairs"]:
            cells = " | ".join(
                "%.1f%%" % p["overlaps"][str(n)]["pct"]
                for n in range(1, MAX_N + 1))
            lines.append(
                "| %s | %s | %s | %.1f%% | %s | %s |"
                % (_esc_md(r["name"]), _esc_md(p["corpus"]), cells,
                   p["max_overlap_pct"], p["verdict"], _span_cell(p)))
    if summary["worst_pair"]:
        w = summary["worst_pair"]
        lines.append("")
        lines.append("**Worst pair:** %s x %s — max(n>=2) %.1f%% (%s)."
                     % (_esc_md(w["name"]), _esc_md(w["corpus"]),
                        w["pct"], w["verdict"]))
    lines.append("")
    lines.append("Summary: %d records, %d pairs — clean %d, light %d, "
                 "contaminated %d. VERDICT: %s (contaminated <= %d)."
                 % (summary["n_records"], summary["n_pairs"],
                    summary["clean"], summary["light"],
                    summary["contaminated"], gate, max_contaminated))
    lines.append("")
    return "\n".join(lines)


def run(text, name=DEFAULT_NAME, threshold=None,
        max_contaminated=None) -> tuple:
    """(md, violations, out, summary, gate, rc) for one JSONL text."""
    th = DEFAULT_THRESHOLD if threshold is None else float(threshold)
    if th != th or th < 0.0 or th > 100.0:
        raise LsrError("bad_threshold",
                       "threshold must be a number in [0,100], got %r"
                       % (threshold,))
    mc = (DEFAULT_MAX_CONTAMINATED if max_contaminated is None
          else int(max_contaminated))
    if mc < 0:
        raise LsrError("bad_max_contaminated",
                       "max_contaminated must be >= 0, got %r"
                       % (max_contaminated,))
    nm = name if name and str(name).strip() else DEFAULT_NAME
    md, violations, out, summary, gate = build_report(
        parse_jsonl(text), th, mc, nm)
    rc = 2 if violations else (0 if gate == "PASS" else 3)
    return md, violations, out, summary, gate, rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="Contamination leak-span report (JSONL -> Markdown).")
    ap.add_argument("payload", help="JSONL text or path to .jsonl")
    ap.add_argument("--threshold", type=float, default=None,
                    help="contaminated gate in %% (default %.1f)"
                         % DEFAULT_THRESHOLD)
    ap.add_argument("--max-contaminated", type=int, default=None,
                    help="gate: contaminated-pair count (default %d)"
                         % DEFAULT_MAX_CONTAMINATED)
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of 3 on gate FAIL")
    ap.add_argument("--name", default=None, help="report name override")
    ap.add_argument("--out", default=None, help="write the Markdown here")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON instead of the report")
    a = ap.parse_args(argv)
    src = Path(a.payload)
    if src.is_file():
        try:
            text = src.read_text(encoding="utf-8")
        except OSError:
            print("%s: cannot read %s" % (PREFIX, a.payload),
                  file=sys.stderr)
            return 2
    else:
        text = a.payload
    try:
        md, violations, out, summary, gate, rc = run(
            text, name=a.name, threshold=a.threshold,
            max_contaminated=a.max_contaminated)
    except LsrError as exc:
        print(exc, file=sys.stderr)
        return 2
    if a.json:
        envelope = {"schema": SCHEMA, "prefix": PREFIX,
                    "name": a.name or DEFAULT_NAME,
                    "threshold": DEFAULT_THRESHOLD if a.threshold is None
                    else a.threshold,
                    "max_contaminated":
                    DEFAULT_MAX_CONTAMINATED
                    if a.max_contaminated is None else a.max_contaminated,
                    "records": out, "violations": violations,
                    "summary": summary, "gate": gate,
                    "md_sha256": hashlib.sha256(
                        md.encode("utf-8")).hexdigest()}
        print(json.dumps(envelope, indent=2, sort_keys=True,
                         ensure_ascii=False))
    elif a.out:
        Path(a.out).write_text(md, encoding="utf-8")
        print("wrote %s (%d bytes)" % (a.out, len(md)))
    else:
        sys.stdout.write(md)
    if gate == "FAIL" and not violations:
        return 4 if a.fail_on_verdict else 3
    return rc


if __name__ == "__main__":
    sys.exit(main())
