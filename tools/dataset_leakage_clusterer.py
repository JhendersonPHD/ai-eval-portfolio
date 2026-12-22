#!/usr/bin/env python3
"""dataset_leakage_clusterer.py -- pure-stdlib JSONL->MD near-dup clusterer.

Dataset-leakage screening for eval sets: every JSONL record is
{"id": str, "prompt": str}. ALL unordered prompt pairs are scored by
Jaccard token similarity (lowercase, split on non-alphanumerics, token
SETS); pairs with sim >= --min-jaccard (default 0.5, INCLUSIVE) become
near-duplicate edges; connected components over the edges (union-find on
sorted ids) become clusters named cluster-1.. in order of their first
(smallest, string-sorted) member; prompts in no edge are isolated. The
Markdown report carries a verdict banner, pooled summary, edges table
(id_a | id_b | jaccard | union | shared tokens), clusters table and the
isolated list; a JSON envelope sidecar (schema
l3-portfolio/dataset-leakage-clusterer/v1, md_sha256, NO timestamps)
lands next to it.

Laws (pinned):
- JSONL: one JSON object per non-blank line (bad_jsonl on parse failure
  or non-dict); "id" a non-empty str (bad_id); "prompt" a non-empty str
  (bad_prompt); ids unique (bad_duplicate); token set non-empty
  (bad_tokens); >= 1 record (bad_rows); file readable (bad_name).
- Tokenization: lowercase, split on [^a-z0-9]+, empties dropped, SET.
- Jaccard = |A&B| / |A|B|; edge iff sim >= --min-jaccard (inclusive).
- Pairs: all C(n,2) unordered over SORTED ids; n_pairs;
  dup_pair_rate = n_edges / n_pairs (0.0 when n_pairs == 0).
- Clusters: connected components with size >= 2, named cluster-k by
  order of min(members) (STRING sort; ties impossible); members sorted.
- Isolated: ids in no edge, sorted.
- Pooled: dup_pair_rate, max_sim / mean_edge_sim (null when no edges),
  n_edges, n_clusters, worst_cluster_size, n_isolated.
- Gate: PASS iff dup_pair_rate <= --max-dup-rate (default 0.20,
  inclusive 1e-12); rc 0 PASS / 2 input / 3 gate FAIL / 4 FAIL +
  --fail-on-verdict.
- Determinism: NO timestamps in md or envelope; record order invariant
  (pairs and clusters are sorted).
- 9 rc-2 codes: bad_name, bad_jsonl, bad_id, bad_prompt, bad_tokens,
  bad_duplicate, bad_rows, bad_min_jaccard, bad_max_dup_rate.

Adjacency + search grounding (2026-12-22):
- split_leakage_audit_md.py (JSONL->MD split-leakage audit),
  contamination_leak_span_report.py, eval_cua_error_cascade.py (JSONL->MD)
- prompt_leakage_report_html.py, eval_failure_cluster_browser.py (JSON)
- aclanthology.org/2022.acl-long.577 "Deduplicating Training Data Makes
  Language Models Better" (Jaccard dedup + train/test leakage)
- arxiv.org/html/2501.01046v4 SEDD (MinHash LSH vs exact Jaccard)
- arxiv.org/html/2210.04261 Noise-Robust De-Duplication at Scale
- vldb.org/pvldb/vol19/p1600-deng.pdf weighted-Jaccard near-dup alignment
- chirondatalabs.com near-duplicate templated-task detection;
  sciencedirect S2590005626008489 leakage-controlled evaluation;
  latenteval.ai near-duplicate row detector.

Usage:
  python3 tools/dataset_leakage_clusterer.py INPUT.jsonl \
      [--out OUT_MD] [--json OUT_JSON] [--min-jaccard F] \
      [--max-dup-rate F] [--fail-on-verdict] [--quiet]

Exit codes: 0 PASS / 2 input error / 3 gate FAIL / 4 gate FAIL + flag.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/dataset-leakage-clusterer/v1"
TOOL = "dataset_leakage_clusterer"
TOL = 1e-12
DEFAULT_MIN_JACCARD = 0.5
DEFAULT_MAX_DUP_RATE = 0.20
TOKEN_RE = re.compile(r"[^a-z0-9]+")


class ToolError(Exception):
    """Input error carrying an rc-2 code."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ------------------------------------------------------------------- parsing
def tokens_of(prompt: str) -> set[str]:
    return {t for t in TOKEN_RE.split(prompt.lower()) if t}


def load_records(path) -> list[tuple[str, str, set[str]]]:
    p = Path(path)
    if not p.is_file():
        raise ToolError("bad_name")
    try:
        raw = p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        raise ToolError("bad_name") from None
    recs: list[tuple[str, str, set[str]]] = []
    seen: set[str] = set()
    for ln in raw.splitlines():
        s = ln.strip()
        if not s:
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            raise ToolError("bad_jsonl") from None
        if not isinstance(obj, dict):
            raise ToolError("bad_jsonl")
        rid = obj.get("id")
        prompt = obj.get("prompt")
        if not isinstance(rid, str) or not rid:
            raise ToolError("bad_id")
        if not isinstance(prompt, str) or not prompt:
            raise ToolError("bad_prompt")
        if rid in seen:
            raise ToolError("bad_duplicate")
        seen.add(rid)
        toks = tokens_of(prompt)
        if not toks:
            raise ToolError("bad_tokens")
        recs.append((rid, prompt, toks))
    if not recs:
        raise ToolError("bad_rows")
    return recs


# --------------------------------------------------------------------- model
def build_report(records: list[tuple[str, str, set[str]]],
                 min_jaccard: float, max_dup_rate: float) -> tuple[dict, str]:
    if not (min_jaccard == min_jaccard and math.isfinite(min_jaccard)):
        raise ToolError("bad_min_jaccard")
    if not (max_dup_rate == max_dup_rate and math.isfinite(max_dup_rate)):
        raise ToolError("bad_max_dup_rate")
    recs = sorted(records, key=lambda r: r[0])
    ids = [r[0] for r in recs]
    toks = {r[0]: r[2] for r in recs}
    n = len(recs)
    n_pairs = n * (n - 1) // 2

    edges: list[dict] = []
    for i in range(n):
        for j in range(i + 1, n):
            a, b = ids[i], ids[j]
            inter = len(toks[a] & toks[b])
            union = len(toks[a] | toks[b])
            sim = inter / union
            if sim >= min_jaccard:
                edges.append({"id_a": a, "id_b": b, "jaccard": sim,
                              "shared": sorted(toks[a] & toks[b]),
                              "union_size": union})

    parent = {x: x for x in ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for e in edges:
        ra, rb = find(e["id_a"]), find(e["id_b"])
        if ra != rb:
            parent[rb] = ra
    comps: dict[str, set[str]] = {}
    for x in ids:
        comps.setdefault(find(x), set()).add(x)
    ordered = sorted(comps.values(), key=lambda m: min(m))
    clusters: list[dict] = []
    for members in ordered:
        if len(members) > 1:
            clusters.append({"cluster": f"cluster-{len(clusters) + 1}",
                             "members": sorted(members),
                             "size": len(members)})
    clustered = {m for c in clusters for m in c["members"]}
    isolated = sorted(x for x in ids if x not in clustered)

    n_edges = len(edges)
    dup_rate = n_edges / n_pairs if n_pairs else 0.0
    sims = [e["jaccard"] for e in edges]
    max_sim = max(sims) if sims else None
    mean_sim = sum(sims) / len(sims) if sims else None
    worst = max((c["size"] for c in clusters), default=0)
    passed = dup_rate <= max_dup_rate + TOL
    verdict = "PASS" if passed else "FAIL"

    envelope = {
        "schema": SCHEMA,
        "tool": TOOL,
        "n_records": n,
        "n_pairs": n_pairs,
        "min_jaccard": min_jaccard,
        "edges": edges,
        "clusters": clusters,
        "isolated": isolated,
        "pooled": {
            "dup_pair_rate": dup_rate,
            "max_sim": max_sim,
            "mean_edge_sim": mean_sim,
            "n_edges": n_edges,
            "n_clusters": len(clusters),
            "worst_cluster_size": worst,
            "n_isolated": len(isolated),
        },
        "gate": {"max_dup_rate": max_dup_rate, "passed": passed},
        "verdict": verdict,
    }
    md = build_md(envelope)
    envelope["md_sha256"] = hashlib.sha256(md.encode("utf-8")).hexdigest()
    return envelope, md


# ------------------------------------------------------------------------ md
def _fmt(x: float | None) -> str:
    return "null" if x is None else f"{x:.3f}"


def build_md(env: dict) -> str:
    p = env["pooled"]
    rel = "<=" if env["verdict"] == "PASS" else ">"
    lines = [
        "# Dataset leakage near-duplicate clusters",
        "",
        f"**{TOOL}** -- Jaccard token-similarity clustering over "
        f"{env['n_records']} prompts ({env['n_pairs']} pairs; threshold "
        f">= {env['min_jaccard']:g}).",
        "",
        f"- **verdict: {env['verdict']}** -- dup_pair_rate "
        f"{p['dup_pair_rate']:.3f} {rel} gate {env['gate']['max_dup_rate']:.3f} "
        f"({p['n_edges']} edges, {p['n_clusters']} clusters, worst cluster "
        f"size {p['worst_cluster_size']}, {p['n_isolated']} isolated)",
        f"- max_sim {_fmt(p['max_sim'])} | mean_edge_sim "
        f"{_fmt(p['mean_edge_sim'])}",
        "",
        f"## Near-duplicate edges (jaccard >= {env['min_jaccard']:g})",
        "",
        "| id_a | id_b | jaccard | union | shared tokens |",
        "|---|---|---|---|---|",
    ]
    if env["edges"]:
        for e in env["edges"]:
            lines.append(f"| {e['id_a']} | {e['id_b']} | {e['jaccard']:.3f} "
                         f"| {e['union_size']} | {', '.join(e['shared'])} |")
    else:
        lines.append("| _none_ | | | | |")
    lines += [
        "",
        "## Clusters (connected components, size >= 2)",
        "",
        "| cluster | size | members |",
        "|---|---|---|",
    ]
    if env["clusters"]:
        for c in env["clusters"]:
            lines.append(f"| {c['cluster']} | {c['size']} "
                         f"| {', '.join(c['members'])} |")
    else:
        lines.append("| _none_ | | |")
    lines += ["", "## Isolated prompts", ""]
    if env["isolated"]:
        lines += env["isolated"]
    else:
        lines.append("_none_")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------- main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSONL: {id, prompt} records")
    ap.add_argument("--out", default=None, help="output Markdown report")
    ap.add_argument("--json", default=None, help="output JSON envelope")
    ap.add_argument("--min-jaccard", type=float,
                    default=DEFAULT_MIN_JACCARD,
                    help="edge threshold (inclusive)")
    ap.add_argument("--max-dup-rate", type=float,
                    default=DEFAULT_MAX_DUP_RATE,
                    help="gate: dup_pair_rate <= this (inclusive 1e-12)")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="rc 4 instead of rc 3 on gate FAIL")
    ap.add_argument("--quiet", action="store_true", help="no stdout")
    args = ap.parse_args(argv)

    in_path = Path(args.input)
    out_path = Path(args.out) if args.out else in_path.with_suffix(".report.md")
    json_path = Path(args.json) if args.json else out_path.with_suffix(".json")

    try:
        records = load_records(in_path)
        envelope, md = build_report(records, args.min_jaccard,
                                    args.max_dup_rate)
    except ToolError as exc:
        print(f"{TOOL}: {exc.code}: {in_path}", file=sys.stderr)
        return 2

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(envelope, indent=2) + "\n",
                         encoding="utf-8")

    if not args.quiet:
        print(f"{TOOL}: {envelope['verdict']} dup_pair_rate="
              f"{envelope['pooled']['dup_pair_rate']:.3f} "
              f"gate={args.max_dup_rate:.3f} -> {out_path} + {json_path}")
    if envelope["verdict"] == "PASS":
        return 0
    return 4 if args.fail_on_verdict else 3


if __name__ == "__main__":
    sys.exit(main())