#!/usr/bin/env python3
"""dataset_contamination_matrix.py — JSONL -> Markdown cross-contamination
report (wave 246).

Computes EXACT distinct n-gram overlap percentages between synthetic eval
prompts and a SUITE of named reference corpora (every prompt x every corpus
pair that exists in the record), and renders a clean Markdown report:
summary + overlap matrix + per-pair detail + verdict law. Stdlib only,
deterministic (no timestamps), strict L2/L3 air-gap.

Input: JSONL, one record per line (schema
l3-portfolio/dataset-contamination-matrix/v1)::

    {"name": "math-word-problem-01",
     "prompt": "A train travels 90 km in 1.5 hours. ...",
     "corpora": {"web-corpus": "A train travels 90 km ...",
                 "book-corpus": "Trains cover ..."}}

Laws (shared with contamination_ngram_overlap.py, wave 182):
  - tokenizer: ``[a-z0-9]+`` on lowercased text (punctuation AND the decimal
    point split: "1.5" -> "1", "5"; "n-gram" -> "n", "gram")
  - overlap(n) = |prompt n-grams ∩ corpus n-grams| / |prompt n-grams| * 100
    over DISTINCT n-gram sets; n = 1..4; empty prompt n-gram set -> pct 0.0
  - pair verdict: clean = no n>=2 shared; light = some n>=2 shared but
    max overlap (n>=2) < threshold; contaminated = max overlap (n>=2) >=
    threshold (default 10.0, >= law)
  - unigram overlap is REPORTED but never drives the verdict
  - worst-pair law: max max_ge2 over pairs; ties -> first in sorted
    (name, corpus_id) order; pairs of a record are corpus-id-sorted
  - gate: verdict PASS iff contaminated-pair count <= max_contaminated
    (inclusive, default 0); CLI --max-contaminated K, --threshold T
  - record-level violations (empty_prompt, empty_corpora, bad_corpora_map,
    bad_record, bad_json) never crash: they are collected, (kind, name)
    sorted, and force rc 2
  - a corpus present in the suite but absent from one record yields NO pair
    (matrix cell "-"); empty corpus TEXT is a valid 0.0%/clean pair
  - Markdown pipes escaped (``|`` -> ``\\|``), newlines flattened in cells

Codes: bad_json, bad_record, empty_input, empty_prompt, empty_corpora,
bad_corpora_map (violation kinds, rc 2) + bad_threshold,
bad_max_contaminated (DcmError, rc 2). Exit codes (house law):
0 rendered + PASS; 3 gate FAIL; 4 gate FAIL with --fail-on-verdict;
2 violations / bad payload / unreadable input. --json emits the envelope;
--out writes the Markdown report. Prefix "dcm:".

Grounding: arxiv.org/html/2311.09154v2 (decontamination via n-gram matching);
github.com/Ayubjon/decontam; latenteval.ai/tools/eval/n-gram-overlap-checker;
arxiv.org/html/2407.12772v1; arxiv.org/html/2506.12286.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

PREFIX = "dcm:"
SCHEMA = "l3-portfolio/dataset-contamination-matrix/v1"
DEFAULT_NAME = "dataset-contamination-matrix"
MAX_N = 4
DEFAULT_THRESHOLD = 10.0
_TOKEN = re.compile(r"[a-z0-9]+")


class DcmError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(msg)
        self.code = code


def _num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def tokenize(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def ngrams(tokens: list[str], n: int) -> set[tuple]:
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def pair_detail(prompt: str, corpus: str,
                threshold: float = DEFAULT_THRESHOLD) -> tuple:
    """-> (overlaps {"1".."4": {matched,total,pct}}, max_ge2, verdict)."""
    pt, ct = tokenize(prompt), tokenize(corpus)
    overlaps: dict = {}
    for n in range(1, MAX_N + 1):
        pg = ngrams(pt, n)
        matched = len(pg & ngrams(ct, n)) if pg else 0
        overlaps[str(n)] = {"matched": matched, "total": len(pg),
                            "pct": (matched / len(pg) * 100.0) if pg else 0.0}
    max_ge2 = max(overlaps[str(n)]["pct"] for n in range(2, MAX_N + 1))
    flagged = any(overlaps[str(n)]["matched"] > 0
                  for n in range(2, MAX_N + 1))
    if not flagged:
        verdict = "clean"
    elif max_ge2 >= threshold:
        verdict = "contaminated"
    else:
        verdict = "light"
    return overlaps, max_ge2, verdict


# ---------------------------------------------------------------- input
def parse(text: str, name: str | None = None,
          threshold: float = DEFAULT_THRESHOLD,
          max_contaminated: int = 0) -> tuple:
    """-> (records, violations, nm, th, mc). records: validated dicts with
    name/prompt/corpora (corpora keys stripped, values str)."""
    if not _num(threshold) or float(threshold) < 0:
        raise DcmError("bad_threshold", "threshold must be a non-negative number")
    if not _num(max_contaminated) or float(max_contaminated) < 0 \
            or float(max_contaminated) != int(max_contaminated):
        raise DcmError("bad_max_contaminated",
                       "max_contaminated must be a non-negative int")
    violations: list[dict] = []
    records: list[dict] = []
    for idx, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            violations.append({"kind": "bad_json", "name": str(idx)})
            continue
        if not isinstance(rec, dict):
            violations.append({"kind": "bad_record", "name": str(idx)})
            continue
        raw_name = rec.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            violations.append({"kind": "bad_record", "name": str(idx)})
            continue
        nm = raw_name.strip()
        prompt = rec.get("prompt")
        corpora = rec.get("corpora")
        if not isinstance(prompt, str) or not isinstance(corpora, dict):
            violations.append({"kind": "bad_record", "name": nm})
            continue
        if not tokenise_ok(prompt):
            violations.append({"kind": "empty_prompt", "name": nm})
            continue
        if not corpora:
            violations.append({"kind": "empty_corpora", "name": nm})
            continue
        clean_corpora: dict = {}
        bad = False
        for k, v in corpora.items():
            if not isinstance(k, str) or not k.strip() or not isinstance(v, str):
                violations.append({"kind": "bad_corpora_map", "name": nm})
                bad = True
                break
            clean_corpora[k.strip()] = v
        if bad:
            continue
        records.append({"name": nm, "prompt": prompt,
                        "corpora": clean_corpora})
    if not records and not violations:
        violations.append({"kind": "empty_input", "name": "-"})
    records.sort(key=lambda r: r["name"])
    violations.sort(key=lambda v: (v["kind"], v["name"]))
    nm2 = name.strip() if isinstance(name, str) and name.strip() else DEFAULT_NAME
    return records, violations, nm2, float(threshold), int(max_contaminated)


def tokenise_ok(prompt: str) -> bool:
    return bool(tokenize(prompt))


# --------------------------------------------------------------- payload
def build(records: list[dict], violations: list[dict], nm: str,
          threshold: float, max_contaminated: int) -> tuple:
    pairs: list[dict] = []
    corpora: set[str] = set()
    for r in records:
        for cid in sorted(r["corpora"]):
            corpora.add(cid)
            ov, mg2, verdict = pair_detail(r["prompt"], r["corpora"][cid],
                                           threshold)
            pairs.append({"name": r["name"], "corpus": cid, "overlaps": ov,
                          "max_ge2": mg2, "verdict": verdict})
    counts = {"clean": 0, "light": 0, "contaminated": 0}
    worst = None
    for p in pairs:                     # pairs are (name, corpus) sorted
        counts[p["verdict"]] += 1
        if worst is None or p["max_ge2"] > worst["max_ge2"]:
            worst = {"name": p["name"], "corpus": p["corpus"],
                     "max_ge2": p["max_ge2"]}
    if worst is None:
        worst = {"name": None, "corpus": None, "max_ge2": 0.0}
    verdict = ("PASS" if counts["contaminated"] <= max_contaminated
               else "FAIL")
    env = {
        "schema": SCHEMA,
        "prefix": PREFIX,
        "name": nm,
        "census": {"n_prompts": len(records), "n_corpora": len(corpora),
                   "n_pairs": len(pairs)},
        "corpora_sorted": sorted(corpora),
        "records": [{"name": r["name"],
                     "pairs": [p for p in pairs if p["name"] == r["name"]]}
                    for r in records],
        "violations": violations,
        "worst_pair": worst,
        "counts": counts,
        "verdict": verdict,
        "thresholds": {"threshold": threshold,
                       "max_contaminated": max_contaminated},
    }
    return env, pairs, sorted(corpora), counts, worst, verdict


def _cell(s: object) -> str:
    return str(s).replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def render_md(env: dict, pairs: list[dict], corpora: list[str]) -> str:
    c = env["census"]
    w = env["worst_pair"]
    t = env["thresholds"]
    out: list[str] = []
    out.append("# Dataset contamination n-gram matrix report")
    out.append("")
    out.append("- benchmark: %s" % _cell(env["name"]))
    out.append("- prompts: %d | corpora: %d | pairs: %d"
               % (c["n_prompts"], c["n_corpora"], c["n_pairs"]))
    out.append("- threshold: %.1f%% (inclusive >= law) | max_contaminated: %d"
               % (t["threshold"], t["max_contaminated"]))
    out.append("- counts: clean %d / light %d / contaminated %d"
               % (env["counts"]["clean"], env["counts"]["light"],
                  env["counts"]["contaminated"]))
    if w["name"] is not None:
        out.append("- worst pair: %s x %s (max n>=2 overlap %.1f%%)"
                   % (_cell(w["name"]), _cell(w["corpus"]), w["max_ge2"]))
    else:
        out.append("- worst pair: none (no pairs)")
    out.append("- verdict: %s" % env["verdict"])
    out.append("")
    out.append("## Overlap matrix (max n>=2 overlap %)")
    out.append("")
    out.append("| prompt | %s |" % " | ".join(_cell(x) for x in corpora))
    out.append("|%s|" % "|".join("---" for _ in range(len(corpora) + 1)))
    for rec in env["records"]:
        cells = []
        pmap = {p["corpus"]: p for p in rec["pairs"]}
        for cid in corpora:
            p = pmap.get(cid)
            cells.append("%.1f" % p["max_ge2"] if p else "-")
        out.append("| %s | %s |" % (_cell(rec["name"]), " | ".join(cells)))
    out.append("")
    out.append("## Per-pair detail")
    out.append("")
    out.append("| prompt | corpus | n1 | n2 | n3 | n4 | max n>=2 | verdict |")
    out.append("|---|---|---:|---:|---:|---:|---:|---|")
    for p in pairs:
        row = [p["name"], p["corpus"]]
        for n in range(1, MAX_N + 1):
            row.append("%.1f" % p["overlaps"][str(n)]["pct"])
        row.append("%.1f" % p["max_ge2"])
        row.append(p["verdict"])
        out.append("| %s |" % " | ".join(_cell(x) for x in row))
    out.append("")
    out.append("## Verdict law")
    out.append("")
    out.append("clean = no n>=2 shared with the corpus; light = some n>=2 "
               "shared but max n>=2 overlap < threshold; contaminated = max "
               "n>=2 overlap >= threshold (inclusive). Unigram overlap is "
               "reported but never drives the verdict. Gate: PASS iff "
               "contaminated count <= max_contaminated (inclusive). "
               "Tokenizer: `[a-z0-9]+` on lowercased text; distinct n-gram "
               "sets; n = 1..%d." % MAX_N)
    out.append("")
    return "\n".join(out)


def run(text: str, name: str | None = None,
        threshold: float = DEFAULT_THRESHOLD,
        max_contaminated: int = 0) -> tuple:
    """-> (env, md). Raises DcmError for bad_threshold/bad_max_contaminated."""
    records, violations, nm, th, mc = parse(text, name=name,
                                            threshold=threshold,
                                            max_contaminated=max_contaminated)
    env, pairs, corpora, _c, _w, _v = build(records, violations, nm, th, mc)
    md = render_md(env, pairs, corpora)
    env["md_sha256"] = hashlib.sha256(md.encode()).hexdigest()
    return env, md


# ------------------------------------------------------------------- CLI
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("path", help="input JSONL path")
    ap.add_argument("--out", help="Markdown output path")
    ap.add_argument("--json", action="store_true", help="print envelope JSON")
    ap.add_argument("--name", help="override benchmark name")
    ap.add_argument("--threshold", type=float, default=DEFAULT_THRESHOLD,
                    help="inclusive verdict threshold (default 10.0)")
    ap.add_argument("--max-contaminated", type=int, default=0,
                    help="inclusive gate: PASS iff contaminated <= K")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 when verdict is FAIL")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        text = Path(args.path).read_text()
    except OSError:
        print("%sinput not readable: %s" % (PREFIX, args.path),
              file=sys.stderr)
        return 2
    try:
        env, md = run(text, name=args.name, threshold=args.threshold,
                      max_contaminated=args.max_contaminated)
    except DcmError as exc:
        print("%s%s: %s" % (PREFIX, exc.code, exc), file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(md)
    else:
        sys.stdout.write(md)
    if args.json:
        print(json.dumps(env, indent=2, sort_keys=True))
    if env["violations"]:
        return 2
    if env["verdict"] == "FAIL":
        return 4 if args.fail_on_verdict else 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
