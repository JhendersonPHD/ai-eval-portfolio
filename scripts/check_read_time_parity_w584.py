#!/usr/bin/env python3
"""check_read_time_parity_w584.py — Wave 584: declared read-time badge vs measured word count.

Closes the parity gap that no existing gate covers. The case-study Markdown
sources carry an embedded HTML-comment badge emitted by
showcase_read_time_gen_cli.py:

    <!-- reading-time: N min | words: W -->

`showcase_read_time_gen_cli.py --check` compares only YAML *frontmatter* keys
(reading_time_minutes / word_count) against computed values, and 0 of the 33
case-studies have frontmatter. So a badge comment that goes STALE after an edit
(words added/removed but the badge never regenerated), a SELF-CONTRADICTORY badge
(N min does not follow from its own W), or a HAND-MANGLED badge (missing the
"| words: W" half) is invisible to every check in the repo. This gate owns that
surface. It recomputes words + minutes from the file body using gen's exact
documented counting law (imported, never re-implemented) and errors on drift.

Site HTML page *visible* "N min read" claims are owned by
check_case_study_word_budget.py (law B1_claim_mismatch, +/-25% tolerance); this
gate does NOT re-audit them. JSON-LD VideoObject duration is media metadata, not
reading time, and is out of scope.

Counting law (imported from showcase_read_time_gen_cli):
  word   = whitespace token containing >=1 alphanumeric char
  minutes = max(1, ceil(words / WPM)); WPM default 200; 0 words -> 0 min
  frontmatter / fenced code / HTML tags & comments excluded; link text + alt kept

WPM basis (live web search 2026-12-30):
  200-250 wpm is the accepted adult silent-reading range used by reading-time
  tools; 225 wpm is quoted as a "digital publishing standard"; careful technical
  reading is 100-150 wpm. gen's 200 wpm sits inside that range as the documented
  convention this gate enforces parity against, not a claim of a universal rate.
  https://toolqix.store/guides/how-to-calculate-reading-time
  https://gpakit.com/calculators/reading-speed-estimator

Exit codes: 0 = every declared badge agrees with measured counts (or absent,
advisory); 1 = >=1 parity ERROR; 2 = usage / IO / guarded-path. Air-gap guard
(ZWork, Probate, koopa:/mnt/backup) inherited from gen.guard_path. Stdlib only.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import showcase_read_time_gen_cli as gen  # noqa: E402

SCHEMA = "l3-portfolio/read-time-parity-w584/v1"
WPM = 200

# Any reading-time HTML comment (for detecting a present-but-mangled badge).
BADGE_LOOSE_RE = re.compile(r"<!--\s*reading-time\b.*?-->", re.I | re.S)
# The canonical, complete badge: N min | words: W
BADGE_PARSE_RE = re.compile(
    r"reading-time:\s*(\d+(?:\.\d+)?)\s*min\w*\s*\|\s*words:\s*(\d+)", re.I)

DEFAULT_GLOBS = ("case-studies/*.md",)


class InputError(Exception):
    pass


def parse_badge(text: str) -> dict:
    """Classify the badge state: none | malformed | ok(min,words).

    Takes the first `reading-time` comment as canonical (gen --write replaces at
    count=1, so at most one exists per file)."""
    blocks = BADGE_LOOSE_RE.findall(text)
    if not blocks:
        return {"state": "none", "minutes": None, "words": None}
    m = BADGE_PARSE_RE.search(blocks[0])
    if not m:
        return {"state": "malformed", "minutes": None, "words": None,
                "raw": blocks[0]}
    return {"state": "ok", "minutes": float(m.group(1)), "words": int(m.group(2))}


def audit_text(text: str, *, wpm: int = WPM) -> dict:
    """Recompute words/minutes and compare against any declared badge + frontmatter."""
    if wpm < 1:
        raise InputError("wpm must be >= 1")
    computed_words = gen.count_words(text, include_code=False)
    computed_min = gen.reading_minutes(computed_words, wpm)
    fm_lines, _body, _ = gen._split_frontmatter(text)
    declared = gen._declared(fm_lines) if fm_lines else {}
    badge = parse_badge(text)

    findings: list[dict] = []
    advisories: list[dict] = []

    if badge["state"] == "malformed":
        findings.append({
            "law": "E3_badge_malformed",
            "detail": f"reading-time comment present but not 'N min | words: W': "
                      f"'{badge['raw']}'"})
    elif badge["state"] == "ok":
        if badge["words"] != computed_words:
            findings.append({
                "law": "E1_badge_words_stale",
                "detail": f"badge words:{badge['words']:g} != measured "
                          f"{computed_words} (file edited since badge generated)"})
        if int(badge["minutes"]) != computed_min:
            findings.append({
                "law": "E2_badge_minutes_stale",
                "detail": f"badge '{badge['minutes']:g} min' != measured "
                          f"{computed_min} min ({computed_words} w @ {wpm} wpm)"})
    else:  # none
        if computed_words > 0:
            advisories.append({
                "law": "A1_missing_badge",
                "detail": f"no reading-time badge (measured {computed_words} w, "
                          f"{computed_min} min @ {wpm} wpm)"})
        else:
            advisories.append({
                "law": "A2_no_prose",
                "detail": "0 measured prose words; nothing to badge"})

    # Frontmatter keys must agree with the recomputed truth.
    for k in gen.MIN_KEYS:
        if declared.get(k) is not None and int(declared[k]) != computed_min:
            findings.append({
                "law": "E4_frontmatter_disagrees",
                "detail": f"frontmatter {k}={declared[k]} != measured "
                          f"{computed_min} min"})
    for k in gen.WORD_KEYS:
        if declared.get(k) is not None and int(declared[k]) != computed_words:
            findings.append({
                "law": "E4_frontmatter_disagrees",
                "detail": f"frontmatter {k}={declared[k]} != measured "
                          f"{computed_words} words"})

    return {"computed_words": computed_words, "computed_minutes": computed_min,
            "badge": badge, "frontmatter": declared, "findings": findings,
            "advisories": advisories}


def audit_file(path: str, *, wpm: int = WPM, strict_missing: bool = False) -> dict:
    p = gen.guard_path(path)
    if not p.is_file():
        raise InputError(f"not a file: {path}")
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as e:
        raise InputError(f"{path}: {e}")
    rep = audit_text(text, wpm=wpm)
    rep["file"] = str(p)
    if strict_missing:
        for a in [a for a in rep["advisories"] if a["law"] == "A1_missing_badge"]:
            rep["advisories"].remove(a)
            rep["findings"].append({
                "law": "E5_missing_badge_strict",
                "detail": a["detail"] + " (--strict-missing)"})
    rep["errors"] = len(rep["findings"])
    rep["advisory_count"] = len(rep["advisories"])
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="*",
                    help="Markdown files; default case-studies/*.md under repo root")
    ap.add_argument("--root", default=None, help="repo root for default glob")
    ap.add_argument("--wpm", type=int, default=WPM, help="words per minute (default 200)")
    ap.add_argument("--strict-missing", action="store_true",
                    help="treat a missing badge (with prose) as ERROR not advisory")
    ap.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)

    targets = list(args.targets)
    if not targets:
        root = args.root or str(Path(__file__).resolve().parent.parent)
        for g in DEFAULT_GLOBS:
            targets.extend(sorted(glob.glob(os.path.join(root, g))))
    if not targets:
        print("no target markdown files found", file=sys.stderr)
        return 2

    reports = []
    try:
        for t in targets:
            reports.append(audit_file(t, wpm=args.wpm,
                                      strict_missing=args.strict_missing))
    except (InputError, gen.InputError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    total_err = sum(r["errors"] for r in reports)
    total_adv = sum(r["advisory_count"] for r in reports)
    badges = sum(1 for r in reports if r["badge"]["state"] == "ok")
    malformed = sum(1 for r in reports if r["badge"]["state"] == "malformed")

    if args.as_json:
        out = {"schema": SCHEMA, "wpm": args.wpm,
               "strict_missing": args.strict_missing, "files": len(reports),
               "badges_ok": badges, "badges_malformed": malformed,
               "total_errors": total_err, "total_advisories": total_adv,
               "reports": reports}
        print(json.dumps(out, indent=2))
    else:
        for r in reports:
            flag = "OK " if not r["findings"] else "ERR"
            print(f"[{flag}] {os.path.basename(r['file'])}: "
                  f"{r['computed_words']}w/{r['computed_minutes']}min "
                  f"badge={r['badge']['state']} "
                  f"E={r['errors']} A={r['advisory_count']}")
            for f in r["findings"]:
                print(f"      {f['law']}: {f['detail']}")
        print(f"\n{len(reports)} files · {badges} badges · {total_err} errors "
              f"· {total_adv} advisories (wpm {args.wpm})")

    return 1 if total_err else 0


if __name__ == "__main__":
    raise SystemExit(main())
