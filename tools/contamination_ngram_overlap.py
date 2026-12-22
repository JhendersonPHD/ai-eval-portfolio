#!/usr/bin/env python3
"""Contamination n-gram overlap report CLI (stdlib-only). JSONL -> Markdown.

W2540 / Wave 182 (wt4_cua_grounding_v2, queue head w2540-4).

Input: JSONL, one record per line (schema
l3-portfolio/contamination-ngram-overlap/v1)::

    {"name": "math-word-problem-01",
     "prompt": "A train travels 90 km in 1.5 hours. ...",
     "corpus": "Training note: a train travels 90 km ..."}

For each record the tool computes EXACT distinct n-gram overlap between the
eval prompt and its reference corpus for n = 1..4 (contamination-detection
standard, cf. Lee et al. decontamination via n-gram matching) and renders a
clean Markdown table + summary.

Laws:
  - tokenizer: ``[a-z0-9]+`` on lowercased text (punctuation AND the decimal
    point split: "1.5" -> "1", "5"; "n-gram" -> "n", "gram")
  - overlap(n) = |prompt n-grams ∩ corpus n-grams| / |prompt n-grams| * 100
    over DISTINCT n-gram sets; empty prompt n-gram set -> total 0, pct 0.0
    (never a division by zero)
  - verdict law: `clean` = no n-gram of length >= 2 shared with the corpus;
    `light` = some n>=2 shared but max overlap (n>=2) < threshold;
    `contaminated` = max overlap (n>=2) >= threshold (default 10.0%, >= law)
  - unigram overlap is REPORTED but never drives the verdict (function words)
  - violation taxonomy (deterministic (kind, name) sort): bad_json /
    bad_record / empty_prompt / empty_corpus / empty_input
  - Markdown pipes escaped (``|`` -> ``\\|``), newlines in names flattened

Exit codes (house law): 0 rendered; 2 violations present; 1 bad payload.
--json emits the reporter schema; --out writes the Markdown report.

Search grounding: arxiv.org/html/2406.13990 "Inference-Time Decontamination"
(n-gram-leak based), bestaiweb.ai "Benchmark Contamination: N-Gram Overlap
and Hard Limits", github.com/k-dickinson/evaltrust#86 (overlap detection).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/contamination-ngram-overlap/v1"
MAX_N = 4
DEFAULT_THRESHOLD = 10.0
_TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text):
    return _TOKEN.findall(text.lower())


def ngrams(tokens, n):
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def _overlap(pt, ct, n):
    pg = ngrams(pt, n)
    if not pg:
        return {"matched": 0, "total": 0, "pct": 0.0}
    cg = ngrams(ct, n)
    matched = len(pg & cg)
    return {"matched": matched, "total": len(pg),
            "pct": matched / len(pg) * 100.0}


def parse_jsonl(text):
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


def build_report(records, threshold=DEFAULT_THRESHOLD):
    """Returns (markdown, violations, out_records, rc)."""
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
        name = raw_name.strip()
        prompt, corpus = rec.get("prompt"), rec.get("corpus")
        if not isinstance(prompt, str) or not isinstance(corpus, str):
            violations.append({"kind": "bad_record", "name": name})
            continue
        pt, ct = tokenize(prompt), tokenize(corpus)
        if not pt:
            violations.append({"kind": "empty_prompt", "name": name})
            continue
        if not ct:
            violations.append({"kind": "empty_corpus", "name": name})
            continue
        overlaps = {str(n): _overlap(pt, ct, n) for n in range(1, MAX_N + 1)}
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
        out.append({"name": name, "overlaps": overlaps,
                    "max_overlap_pct": max_ge2, "verdict": verdict})
    if not out:
        violations.append({"kind": "empty_input", "name": ""})
    violations.sort(key=lambda v: (v["kind"], v["name"]))
    md = render_md(out, threshold)
    rc = 2 if violations else 0
    return md, violations, out, rc


def _esc_md(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def render_md(out, threshold):
    counts = {"clean": 0, "light": 0, "contaminated": 0}
    for r in out:
        counts[r["verdict"]] += 1
    lines = [
        "# Contamination n-gram overlap report",
        "",
        f"Exact distinct n-gram overlap between eval prompts and reference "
        f"corpora (n=1..{MAX_N}; tokenizer ``[a-z0-9]+`` on lowercased text). "
        f"Verdict law: `clean` = no n-gram of length >= 2 shared; "
        f"`light` = shared but max overlap (n>=2) < {threshold:.1f}%; "
        f"`contaminated` = max overlap (n>=2) >= {threshold:.1f}%.",
        "",
        "| prompt | n=1 | n=2 | n=3 | n=4 "
        "| max(n>=2) | verdict |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in out:
        cells = " | ".join(
            f"{r['overlaps'][str(n)]['pct']:.1f}%" for n in range(1, MAX_N + 1))
        lines.append(
            f"| {_esc_md(r['name'])} | {cells} "
            f"| {r['max_overlap_pct']:.1f}% | {r['verdict']} |")
    lines.append("")
    lines.append(
        f"Summary: {len(out)} records — clean {counts['clean']}, "
        f"light {counts['light']}, contaminated {counts['contaminated']}.")
    lines.append("")
    return "\n".join(lines)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    json_mode = "--json" in argv
    out_path = threshold = None
    args = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--out" and i + 1 < len(argv):
            out_path = argv[i + 1]
            i += 2
            continue
        if a == "--threshold" and i + 1 < len(argv):
            try:
                threshold = float(argv[i + 1])
            except ValueError:
                print(f"bad --threshold: {argv[i + 1]!r}", file=sys.stderr)
                return 1
            i += 2
            continue
        args.append(a)
        i += 1
    if not args:
        print("usage: contamination_ngram_overlap.py PAYLOAD_JSONL|PATH.jsonl "
              "[--threshold F] [--out FILE] [--json]", file=sys.stderr)
        return 1
    th = DEFAULT_THRESHOLD if threshold is None else threshold
    src = Path(args[0])
    text = src.read_text() if src.is_file() else args[0]
    records = parse_jsonl(text)
    md, violations, out, rc = build_report(records, th)
    if json_mode:
        counts = {"clean": 0, "light": 0, "contaminated": 0}
        for r in out:
            counts[r["verdict"]] += 1
        print(json.dumps({
            "schema": SCHEMA,
            "threshold": th,
            "records": out,
            "violations": violations,
            "summary": {"n_records": len(out), **counts},
        }, indent=2, sort_keys=True, ensure_ascii=False))
    elif out_path:
        Path(out_path).write_text(md)
        print(f"wrote {out_path} ({len(md)} bytes)")
    else:
        sys.stdout.write(md)
    return rc


if __name__ == "__main__":
    sys.exit(main())
