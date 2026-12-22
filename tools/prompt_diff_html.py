#!/usr/bin/env python3
"""Eval prompt-diff side-by-side HTML report CLI (JSONL -> HTML).

Pure-Python stdlib, offline: renders baseline-vs-candidate eval outputs as an
accessible dark-theme side-by-side HTML diff report with ZERO external CDN.
Word-level diff via difflib.SequenceMatcher (autojunk=False, deterministic).

Input: JSONL, one record per line:
  {"name": str, "prompt": str, "baseline": str, "candidate": str,
   "baseline_score": float in [0,1] (optional),
   "candidate_score": float in [0,1] (optional)}

Laws:
  - display tokens are whitespace-split then single-space joined (normalized).
  - diff: equal -> plain, delete -> <del> (baseline column), insert -> <ins>
    (candidate column), replace -> del+ins.
  - verdict priority (deterministic):
      identical  = baseline == candidate (exact strings)
      improved   = candidate_score > baseline_score  (both numeric)
      regressed  = candidate_score < baseline_score
      unchanged  = candidate_score == baseline_score
      unscored   = scores missing/partial/invalid
  - delta law: round(candidate - baseline, 4), rendered "%+.4f".
  - score display law: "%.4f".
  - violations: bad_json (name = str(line index)), bad_record (name/prompt/
    baseline/candidate missing or non-str), empty_prompt, non_numeric_score
    (absent-when-other-present, non-numeric, or outside [0,1]);
    empty_input. Deterministic (kind, name) sort.
  - zero-external law: no <link>, <script>, <img>, src=, href="http.
  - --json schema l3-portfolio/prompt-diff-html/v1 (title, summary counts,
    per-record verdict fields, violations).
  - CLI: --out <file.html> | --json | --title; rc 0 clean, 2 violations, 1 main failure.

Deterministic: input order preserved, no timestamps, no hashes.

Usage:
  python3 prompt_diff_html.py outputs.jsonl --out report.html
  python3 prompt_diff_html.py outputs.jsonl --json
"""
from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/prompt-diff-html/v1"

_CSS = """
:root { color-scheme: dark; }
body { background: #0d1117; color: #e6edf3; font-family: system-ui, sans-serif;
  margin: 0; padding: 1.5rem; line-height: 1.55; }
main { max-width: 72rem; margin: 0 auto; }
h1 { font-size: 1.5rem; border-bottom: 1px solid #30363d; padding-bottom: .5rem; }
h2 { font-size: 1.1rem; color: #79c0ff; margin: 1.5rem 0 .5rem; }
.summary { color: #8b949e; }
section.rec { border: 1px solid #30363d; border-radius: 8px; padding: 0 1rem 1rem;
  margin: 1rem 0; }
code { background: #161b22; padding: .1rem .3rem; border-radius: 4px; }
.prompt .lbl { color: #8b949e; }
table.diff { border-collapse: collapse; width: 100%; table-layout: fixed; }
table.diff caption { text-align: left; color: #8b949e; font-size: .85rem;
  padding-bottom: .3rem; }
table.diff th { text-align: left; border-bottom: 2px solid #30363d; padding: .35rem; }
table.diff td { border: 1px solid #30363d; padding: .5rem; vertical-align: top;
  overflow-wrap: anywhere; }
del { background: rgba(248, 81, 73, .2); color: #ffa198; text-decoration: none;
  border-radius: 3px; padding: 0 .15rem; }
ins { background: rgba(63, 185, 80, .2); color: #56d364; text-decoration: none;
  border-radius: 3px; padding: 0 .15rem; }
.verdict { color: #8b949e; font-size: .9rem; }
"""

_TEXT_KEYS = ("name", "prompt", "baseline", "candidate")


def _esc(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _word_diff(base_text: str, cand_text: str) -> tuple[str, str, int, int]:
    """Side-by-side diff HTML + (n_removed, n_added). Deterministic."""
    a = base_text.split()
    b = cand_text.split()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    base_out: list[str] = []
    cand_out: list[str] = []
    n_removed = n_added = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            joined = _esc(" ".join(a[i1:i2]))
            base_out.append(joined)
            cand_out.append(joined)
            continue
        removed = " ".join(a[i1:i2])
        added = " ".join(b[j1:j2])
        if removed:
            base_out.append(f"<del>{_esc(removed)}</del>")
            n_removed += i2 - i1
        if added:
            cand_out.append(f"<ins>{_esc(added)}</ins>")
            n_added += j2 - j1
    return "".join(base_out), "".join(cand_out), n_removed, n_added


def _score_verdict(base: object, cand: object) -> tuple[str, object, object, str]:
    """(verdict, base_score|None, cand_score|None, score_violation_kind|None).

    A score_violation of None means both-or-neither numeric and in range.
    Partial presence, non-numeric (incl. bool), or outside [0,1] ->
    'non_numeric_score' and verdict 'unscored'.
    """
    def _ok(v: object) -> bool:
        return isinstance(v, (int, float)) and not isinstance(v, bool) \
            and 0.0 <= float(v) <= 1.0

    if base is None and cand is None:
        return "unscored", None, None, None
    if base is None or cand is None or not _ok(base) or not _ok(cand):
        return "unscored", None, None, "non_numeric_score"
    bf, cf = float(base), float(cand)
    verdict = ("improved" if cf > bf else
               "regressed" if cf < bf else "unchanged")
    return verdict, bf, cf, None


def _verdict_line(verdict: str, bf: float | None, cf: float | None,
                  n_removed: int, n_added: int) -> str:
    bits = [f"verdict: {verdict}"]
    if bf is not None and cf is not None:
        delta = round(cf - bf, 4)
        bits.append(f"baseline {bf:.4f} -> candidate {cf:.4f} "
                    f"(delta {delta:+.4f})")
    else:
        bits.append("no valid score pair")
    bits.append(f"{n_removed} word(s) removed, {n_added} word(s) added")
    return "; ".join(bits)


def build_report(records: list[dict], title: str = "Eval prompt diff report"
                 ) -> tuple[str, list[dict], list[dict], int]:
    """Pure fold: (html, violations, out_records, rc)."""
    violations: list[dict] = []
    out_records: list[dict] = []
    sections: list[str] = []
    counts = {"improved": 0, "regressed": 0, "unchanged": 0,
              "identical": 0, "unscored": 0}

    for rec in records:
        if not isinstance(rec, dict):
            violations.append({"kind": "bad_record", "name": "?"})
            continue
        name = rec.get("name")
        name = name.strip() if isinstance(name, str) and name.strip() else "?"
        if any(not isinstance(rec.get(k), str) for k in _TEXT_KEYS):
            violations.append({"kind": "bad_record", "name": name})
            continue
        prompt, base, cand = rec["prompt"], rec["baseline"], rec["candidate"]
        if not prompt.strip():
            violations.append({"kind": "empty_prompt", "name": name})
            continue
        verdict, bf, cf, score_viol = _score_verdict(
            rec.get("baseline_score"), rec.get("candidate_score"))
        if score_viol is not None:
            violations.append({"kind": score_viol, "name": name})
        if base == cand:
            verdict = "identical"
            base_html = cand_html = _esc(" ".join(base.split()))
            n_removed = n_added = 0
        else:
            base_html, cand_html, n_removed, n_added = _word_diff(base, cand)
        counts[verdict] += 1
        vline = _verdict_line(verdict, bf, cf, n_removed, n_added)
        out_records.append({
            "name": name, "prompt": prompt, "verdict": verdict,
            "baseline_score": bf, "candidate_score": cf,
            "delta": (round(cf - bf, 4) if bf is not None and cf is not None
                      else None),
            "n_removed": n_removed, "n_added": n_added,
        })
        sections.append("\n".join([
            '<section class="rec">',
            f"<h2>{_esc(name)}</h2>",
            f'<p class="prompt"><span class="lbl">Prompt:</span> '
            f"<code>{_esc(prompt)}</code></p>",
            '<table class="diff">',
            f"<caption>Baseline vs candidate outputs for {_esc(name)}</caption>",
            '<thead><tr><th scope="col">Baseline</th>'
            '<th scope="col">Candidate</th></tr></thead>',
            f'<tbody><tr><td class="base">{base_html}</td>'
            f'<td class="cand">{cand_html}</td></tr></tbody>',
            "</table>",
            f'<p class="verdict">{_esc(vline)}</p>',
            "</section>",
        ]))

    if not records:
        violations.append({"kind": "empty_input", "name": ""})

    violations.sort(key=lambda v: (v["kind"], v["name"]))
    summary = {"n_records": len(out_records), **counts,
               "n_violations": len(violations)}
    summary_line = (f"{summary['n_records']} records - improved "
                    f"{counts['improved']}, regressed {counts['regressed']}, "
                    f"unchanged {counts['unchanged']}, identical "
                    f"{counts['identical']}, unscored {counts['unscored']}; "
                    f"violations {len(violations)}.")

    html = "\n".join([
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{_esc(title)}</title>",
        "<style>",
        _CSS,
        "</style>",
        "</head>",
        "<body>",
        "<main>",
        f"<h1>{_esc(title)}</h1>",
        f'<p class="summary">{_esc(summary_line)}</p>',
        *sections,
        "</main>",
        "</body>",
        "</html>",
    ]) + "\n"

    rc = 2 if violations else 0
    return html, violations, out_records, rc


def load_jsonl(path: str) -> tuple[list[dict], list[dict]]:
    records: list[dict] = []
    violations: list[dict] = []
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    for idx, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            violations.append({"kind": "bad_json", "name": str(idx)})
    return records, violations


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Render baseline-vs-candidate eval outputs as an "
                    "accessible dark-theme side-by-side HTML diff report.")
    ap.add_argument("jsonl")
    ap.add_argument("--out", help="write the HTML report to <path>")
    ap.add_argument("--title", default="Eval prompt diff report")
    ap.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args(argv)

    try:
        records, load_violations = load_jsonl(args.jsonl)
    except OSError as exc:
        print(f"prompt_diff_html: {args.jsonl}: {exc}", file=sys.stderr)
        return 1

    html, violations, out_records, rc = build_report(records, args.title)
    violations = sorted(load_violations + violations,
                        key=lambda v: (v["kind"], v["name"]))
    rc = 2 if violations else 0

    if args.as_json:
        summary = {"n_records": len(out_records),
                   **{k: sum(1 for r in out_records if r["verdict"] == k)
                      for k in ("improved", "regressed", "unchanged",
                                "identical", "unscored")},
                   "n_violations": len(violations)}
        print(json.dumps({"schema": SCHEMA, "title": args.title,
                          "summary": summary, "records": out_records,
                          "violations": violations},
                         sort_keys=True, indent=2))
    if args.out:
        Path(args.out).write_text(html, encoding="utf-8")
        if not args.as_json:
            print(f"wrote {args.out} ({len(html)} bytes)")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
