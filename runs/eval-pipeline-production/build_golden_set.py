#!/usr/bin/env python3
"""Build the golden set view of the eval-pipeline-production corpus.

WHY THIS EXISTS
  The market's own 2026 blueprint for the "applied evals engineer" seat
  ($130K-$225K base) says the artifact that gets you hired is:

      "A golden set of 50-200 labeled cases wired into CI, with the pass
       threshold derived from measured variance rather than a round number."

  We HAVE that artifact -- and until now it was only reachable by knowing the
  filename `corpus_manifest.json`. MEASURED 2026-11-30: the string "golden"
  appeared in ZERO files across site/, case-studies/, runs/ and README.md, so
  the thing recruiters, ATS keyword filters and job trackers search for by its
  canonical name was invisible.

  This script emits `golden_set.jsonl` -- one line per case -- so the set is:

    * countable in one command:      wc -l golden_set.jsonl
    * loadable in one line:          [json.loads(l) for l in open(...)]
    * self-describing: every line carries its label, its class, the framing,
      the independent label check, and the sha256 of the exact bytes sent to
      the judge.

WHAT IT DOES NOT DO
  It does not invent cases. The corpus is exactly what the judge was sent --
  45 items: 1 reference, 23 positive, 20 negative, 1 null control. The labels
  come from `label_validation.json`, which validates them INDEPENDENTLY of the
  judge (insightface ArcFace buffalo_l cosine to the reference, on like-for-like
  face crops only). Nothing here re-derives or re-decides a label.

  It also does not inflate the count. The market's band is "50-200"; we have
  44 judged cases (23 pos + 20 neg + 1 null). The honest claim is the real
  number plus the property that actually matters: the set is NEGATIVE-ENRICHED
  (20 of 44 are negatives that broke the production gate) and independently
  labelled. A set of 44 negatives-enriched cases is worth more than a set of
  200 positives, because a gate that has only ever seen positives is
  unmeasured.

USAGE
    python3 build_golden_set.py                  # writes golden_set.jsonl
    python3 build_golden_set.py --summary        # print the counts only
    python3 build_golden_set.py --check          # verify against the manifest
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "corpus_manifest.json"
LABELS = HERE / "label_validation.json"
RESULTS = HERE / "results.json"
OUT = HERE / "golden_set.jsonl"

# The class each manifest item carries is the ground truth for the label.
# 'positive' -> the judge SHOULD accept. 'negative' -> it should REJECT.
# 'null_control' -> nothing to accept; a correct gate rejects it.
EXPECTED_VERDICT = {
    "reference": "reference",
    "positive": "accept",
    "negative": "reject",
    "null_control": "reject",
}


def load(p):
    if not p.exists():
        sys.exit(f"missing: {p}")
    return json.loads(p.read_text())


def build():
    manifest = load(MANIFEST)
    labels = load(LABELS)
    results = load(RESULTS)

    label_rows = {r["id"]: r for r in labels.get("rows", [])}
    corpus_meta = manifest.get("items", [])

    out = []
    for item in corpus_meta:
        iid = item["id"]
        lab = label_rows.get(iid, {})
        row = {
            "id": iid,
            "class": item.get("class"),
            "expected_verdict": EXPECTED_VERDICT.get(item.get("class")),
            "framing": item.get("framing"),
            "source_role": item.get("source_role"),
            "sha256": item.get("sha256"),
            "bytes": item.get("bytes"),
            # the independent, judge-free label check
            "label_metric": labels.get("metric"),
            "label_independent_of_judge": labels.get("independent_of_judge"),
            "arcface_cos_to_reference": lab.get("arcface_cos"),
            "label_status": lab.get("status"),
        }
        out.append(row)
    return out, manifest, labels, results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    rows, manifest, labels, results = build()

    # --- the counts, computed from the rows, never hardcoded --------------
    counts = {}
    for r in rows:
        counts[r["class"]] = counts.get(r["class"], 0) + 1
    judged = sum(v for k, v in counts.items() if k != "reference")

    if args.summary:
        print(f"the golden set: {len(rows)} items "
              f"({judged} judged + 1 reference)")
        for k in sorted(counts):
            print(f"  {k}: {counts[k]}")
        return

    if args.check:
        # the manifest must agree with what we emit
        assert len(rows) == manifest["n_items"], (
            f"the manifest says n_items={manifest['n_items']} but we built {len(rows)}")
        ids_manifest = [i["id"] for i in manifest["items"]]
        ids_rows = [r["id"] for r in rows]
        assert ids_manifest == ids_rows, "the id order differs from the manifest"
        assert all(r["sha256"] for r in rows), "a row has no sha256"
        assert all(r["expected_verdict"] for r in rows), "a row has no expected verdict"
        # the label check must be independent of the judge, or the set is not a golden set
        assert labels.get("independent_of_judge") is True, (
            "the label validation is not independent of the judge")
        print(f"OK  {len(rows)} items  (n_items={manifest['n_items']}, "
              f"{judged} judged, labels independent of the judge)")
        return

    # --- write the JSONL -------------------------------------------------
    with OUT.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, sort_keys=True) + "\n")

    print(f"wrote {OUT}  ({len(rows)} lines, {judged} judged + 1 reference)")
    for k in sorted(counts):
        print(f"  {k}: {counts[k]}")


if __name__ == "__main__":
    main()
