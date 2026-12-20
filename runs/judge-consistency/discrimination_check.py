#!/usr/bin/env python3
"""discrimination_check.py — the check the agreement metric implies.

WHY THIS EXISTS (MEASURED 2026-12-01 02:55, co_ceo)

  The judge-consistency study measured `po = 1.000` over 36 run-pairs and
  reported it as the judge being "stable on the binary identity verdict". That
  reading was WRONG, and the adversary script caught it:

      "The 'perfect stability' is an artifact of the metric, not the model."

  The 12 clips are a 3x4 IDENTITY MATRIX: 3 reference characters (A, B, C) x
  4 videos each. A discriminating judge must answer "no" for the 48
  CROSS-CHARACTER pairs. This one answered "yes" to all of them.

  So it is a degenerate always-yes classifier, and `po = 1.000` measures that
  it repeats itself - nothing more.

  THE TRANSFERABLE LESSON: a stability metric must be paired with a
  DISCRIMINATION check. Run the judge against pairs it SHOULD reject. If it
  never rejects anything, its agreement is uninformative, and no number of
  repeated runs will reveal that.

  This script computes that check from the same results.json, so the claim in
  the case study is verifiable rather than asserted.

  READ-ONLY. It reads results.json and prints; it writes nothing.

  Usage:
    python3 discrimination_check.py
    python3 discrimination_check.py --json
"""

import argparse
import itertools
import json
import pathlib
import sys

DEFAULT = str(pathlib.Path(__file__).resolve().parent / "results.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", default=DEFAULT)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        d = json.load(open(args.path))
    except OSError as e:
        print(f"ERROR: cannot read {args.path}: {e}")
        return 1

    pv = d.get("per_video", {})
    if not pv:
        print("ERROR: results.json has no per_video block")
        return 1

    # The identity matrix: the leading letter is the reference character, the
    # digit is the video. Same letter = same person; different letter = a
    # DIFFERENT person, so the judge should answer "no".
    def char_of(vid):
        return vid[0].upper()

    def answers(vid):
        return [r.get("q5_same") for r in pv[vid]["runs"]]

    same_char, cross_char = [], []
    for a, b in itertools.combinations(sorted(pv), 2):
        (same_char if char_of(a) == char_of(b) else cross_char).append((a, b))

    def rate(pairs):
        if not pairs:
            return 0, 0
        rejected = 0
        for a, b in pairs:
            # a pair is "correctly rejected" if ANY run of either clip says no
            if "no" in answers(a) or "no" in answers(b):
                rejected += 1
        return rejected, len(pairs)

    rej_same, n_same = rate(same_char)
    rej_cross, n_cross = rate(cross_char)

    # The stability metric, recomputed: identical answers across run-pairs.
    def stability(pairs):
        agree = 0
        total = 0
        for a, b in pairs:
            for x, y in itertools.combinations(range(3), 2):
                ra, rb = pv[a]["runs"], pv[b]["runs"]
                total += 1
                if ra[x].get("q5_same") == rb[y].get("q5_same"):
                    agree += 1
        return agree, total

    ag_same, t_same = stability(same_char)
    ag_cross, t_cross = stability(cross_char)

    out = {
        "the_clips": len(pv),
        "the_same_character_pairs": n_same,
        "the_cross_character_pairs": n_cross,
        "the_cross_pairs_correctly_rejected": rej_cross,
        "the_cross_pair_rejection_rate": round(rej_cross / n_cross, 4) if n_cross else None,
        "the_same_pairs_correctly_rejected": rej_same,
        "the_same_pair_rejection_rate": round(rej_same / n_same, 4) if n_same else None,
        "the_stability_same_character_pairs": f"{ag_same}/{t_same}",
        "the_stability_cross_character_pairs": f"{ag_cross}/{t_cross}",
        "the_verdict": (
            "DEGENERATE - the judge rejects NOTHING, including the "
            f"{n_cross} cross-character pairs it should reject. Its agreement "
            "number is uninformative."
            if rej_cross == 0 else
            "the judge discriminates: it rejects some cross-character pairs."
        ),
    }

    if args.json:
        print(json.dumps(out, indent=1))
        return 0

    print("the discrimination check - can the judge tell characters apart?")
    print()
    print(f"  the clips:                         {out['the_clips']}")
    print(f"  the same-character pairs:          {n_same}")
    print(f"  the cross-character pairs:         {n_cross}")
    print()
    print(f"  the stability, same-char pairs:    {out['the_stability_same_character_pairs']}")
    print(f"  the stability, cross-char pairs:   {out['the_stability_cross_character_pairs']}")
    print()
    print(f"  the cross pairs REJECTED:          {rej_cross}/{n_cross} "
          f"({out['the_cross_pair_rejection_rate']})")
    print(f"  the same pairs rejected:           {rej_same}/{n_same} "
          f"({out['the_same_pair_rejection_rate']})")
    print()
    print(f"  VERDICT: {out['the_verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
