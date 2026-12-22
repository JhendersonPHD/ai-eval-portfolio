#!/usr/bin/env python3
"""build_prompt_diff.py — eval prompt-template diff viewer HTML builder (wave 308).

Pure-Python stdlib CLI (argparse / difflib / hashlib / html / json / sys /
pathlib — zero external deps, ZERO CDN): renders the unified diff between two
eval prompt templates as a clean dark-theme SIDE-BY-SIDE HTML snippet.

Input law: two templates — the built-in synthetic eval-judge pair
(DEFAULT_BEFORE_TEMPLATE / DEFAULT_AFTER_TEMPLATE) or ``--before`` /
``--after`` UTF-8 text files. The diff engine is difflib
(SequenceMatcher, autojunk=False); presentation laws:

  * HUNK law: change groups merge while the unchanged gap between them is
    <= 2*context (--context, default 3, must be >= 0); otherwise a new hunk
    starts and a skip row ("... N unchanged lines") marks the uncovered
    middle between hunks.
  * HUNK HEADER law: "@@ -old,+count +new,+count @@" following the
    difflib.unified_diff count-omission rule (a count of 1 renders as the
    bare number).
  * Row taxonomy: equal / del / ins / chg. A replace block pairs old<->new
    rows up to min(len); the unpaired tails become del / ins rows. Every
    content row carries data-kind plus 1-based per-side line numbers (the
    missing side of a del/ins row renders as an empty pad cell).
  * Gutter law (WCAG 1.4.1): colour is never the only channel — every
    content row carries a sign gutter (equal " ", del "-", ins "+",
    chg "~") next to the line numbers.
  * Dark-theme law (w301/w304 palette): #101418 background, #e5e7eb text,
    #86efac ins, #fca5a5 del, #fcd34d chg, #7dd3fc hunk headers — one
    embedded <style>; no <link>, no src=, no @import.
  * Determinism: no wall clock anywhere; identical inputs -> identical bytes.

rc law: 0 = rendered at least one hunk; 2 = templates identical (zero hunks,
a "No differences" notice renders instead of the table); 1 = input error
(unreadable file, --context < 0).

``--report`` prints the payload JSON (schema l3-portfolio/prompt-diff-html/v1:
counts, hunks, identical, html_sha256 of the rendered snippet) to stderr.

Importable API: ``diff_rows(before_text, after_text, context=3)`` ->
(rows, stats) and ``render(rows, stats, ...)`` -> str.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import html
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/prompt-diff-html/v1"

DEFAULT_BEFORE_LABEL = "baseline v1"
DEFAULT_AFTER_LABEL = "candidate v2"

DEFAULT_BEFORE_TEMPLATE = """You are an eval judge for the AI Systems Architecture portfolio.

## Task
Score the candidate answer against the rubric below.

## Rubric
- correctness: 0-10
- clarity: 0-10

## Output format
Return one JSON object: {"correctness": int, "clarity": int}.

## Grading policy
Scores are integers; ties break toward the lower score.
A missing field is a hard zero for that field.
Judge once; never re-score the same answer twice.
Cite evidence from the candidate answer for every field.
Escalate ambiguous cases to a second judge pass.
Log the rubric version with every score.
Never average across rubric versions.

## Notes
Keep judgments terse; one sentence per field.
Quote the rubric line that drove each score.
Sign every judgment with the rubric version."""

DEFAULT_AFTER_TEMPLATE = """You are an eval judge for the AI Systems Architecture portfolio.

## Task
Score the candidate answer against the rubric below, then justify.

## Rubric
- correctness: 0-10
- clarity: 0-10
- calibration: does the score match the evidence quoted?

## Output format
Return one JSON object: {"correctness": int, "clarity": int,
"calibration": str}.

## Grading policy
Scores are integers; ties break toward the lower score.
A missing field is a hard zero for that field.
Judge once; never re-score the same answer twice.
Cite evidence from the candidate answer for every field.
Escalate ambiguous cases to a second judge pass.
Log the rubric version with every score.
Never average across rubric versions.

## Notes
Quote the rubric line that drove each score, with calibration.
Sign every judgment with the rubric version.
Calibration below 7 requires a counter-example."""

_CSS = """
.pdx{background:#101418;color:#e5e7eb;padding:12px 14px;border-radius:8px;
font:12px/1.55 ui-monospace,SFMono-Regular,Menlo,Consolas,"Liberation Mono",monospace}
.pdx-head{display:flex;gap:6px 14px;flex-wrap:wrap;align-items:baseline;
margin-bottom:10px;font:600 13px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
.pdx-title{font-size:15px;color:#e5e7eb}
.pdx-meta,.pdx-stats{color:#94a3b8;font-weight:400}
.pdx-table{border-collapse:collapse;width:100%;table-layout:fixed}
.pdx-table th{color:#94a3b8;text-align:left;font:600 12px/1.4 system-ui,sans-serif;
padding:4px 8px;border-bottom:1px solid #334155}
.pdx td{vertical-align:top}
.pdx-cell{padding:1px 8px 1px 5px;border-left:3px solid transparent}
.pdx-n{display:inline-block;min-width:2.2em;margin-right:0.8em;color:#94a3b8;
text-align:right;user-select:none}
.pdx-g{display:inline-block;min-width:1em;margin-right:0.5em;color:#94a3b8;
text-align:center}
.pdx-l{white-space:pre-wrap;word-break:break-word}
.pdx-del{background:#2a1416;border-left-color:#7f1d1d}
.pdx-del .pdx-n,.pdx-del .pdx-g,.pdx-del .pdx-l{color:#fca5a5}
.pdx-ins{background:#12291a;border-left-color:#14532d}
.pdx-ins .pdx-n{color:#94a3b8}
.pdx-ins .pdx-g,.pdx-ins .pdx-l{color:#86efac}
.pdx-chg{background:#2b2410;border-left-color:#78350f}
.pdx-chg .pdx-n{color:#94a3b8}
.pdx-chg .pdx-g,.pdx-chg .pdx-l{color:#fcd34d}
.pdx-hunkrow td{background:#0b0e12;color:#7dd3fc;padding:3px 8px;
border-top:1px solid #334155;font-weight:600}
.pdx-skiprow td{background:#0b0e12;color:#94a3b8;padding:3px 8px}
.pdx-pad{background:#0d1117}
.pdx-identical{color:#86efac;margin:6px 0}
"""

_GUTTER = {"equal": " ", "del": "-", "ins": "+", "chg": "~"}
_CLS = {"equal": "eq", "del": "del", "ins": "ins", "chg": "chg"}


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _span(sign: str, start: int, count: int) -> str:
    """unified-diff span law: a count of 1 renders as the bare number."""
    return (f"{sign}{start + 1}" if count == 1
            else f"{sign}{start + 1},{count}")


def _in_window(tag: str, oi1: int, oi2: int,
               a_start: int, a_end: int) -> bool:
    """Opcode inclusion law for a hunk's [a_start, a_end) old-side window."""
    if oi1 == oi2:  # zero-width insert: position must sit inside the window
        return a_start <= oi1 <= a_end
    return oi1 < a_end and oi2 > a_start


def diff_rows(before_text: str, after_text: str, context: int = 3):
    """Diff two templates -> (rows, stats).

    Row kinds: hunk (header text), skip (unchanged middle between hunks),
    equal / del / ins / chg (content rows with per-side numbers + text).
    Stats keys: added, removed, changed, hunks, identical.
    """
    a = before_text.splitlines()
    b = after_text.splitlines()
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    opcodes = sm.get_opcodes()
    changes = [op for op in opcodes if op[0] != "equal"]
    if not changes:
        return [], {"added": 0, "removed": 0, "changed": 0,
                    "hunks": 0, "identical": True}
    # HUNK merge law: groups merge while the unchanged gap <= 2*context.
    hunks: list[list[int]] = []
    cur: list[int] | None = None
    for _tag, i1, i2, j1, j2 in changes:
        if cur is None:
            cur = [i1, j1, i2, j2]
        elif i1 - cur[2] <= 2 * context:
            cur[2] = i2
            cur[3] = j2
        else:
            hunks.append(cur)
            cur = [i1, j1, i2, j2]
    hunks.append(cur)

    rows: list[dict] = []
    added = removed = changed = 0
    prev_a_end: int | None = None
    for i1, j1, i2, j2 in hunks:
        a_start = max(0, i1 - context)
        b_start = max(0, j1 - context)
        a_end = min(len(a), i2 + context)
        b_end = min(len(b), j2 + context)
        if prev_a_end is not None and a_start > prev_a_end:
            rows.append({"kind": "skip", "count": a_start - prev_a_end})
        prev_a_end = a_end
        rows.append({"kind": "hunk",
                     "header": "@@ %s %s @@"
                     % (_span("-", a_start, a_end - a_start),
                        _span("+", b_start, b_end - b_start))})
        for tag, oi1, oi2, oj1, oj2 in opcodes:
            if not _in_window(tag, oi1, oi2, a_start, a_end):
                continue
            if tag == "equal":
                for k in range(max(oi1, a_start), min(oi2, a_end)):
                    oj = oj1 + (k - oi1)
                    if oj >= b_end:
                        break
                    rows.append({"kind": "equal", "old_no": k + 1,
                                 "new_no": oj + 1, "old_text": a[k],
                                 "new_text": b[oj]})
            elif tag == "delete":
                for k in range(oi1, oi2):
                    rows.append({"kind": "del", "old_no": k + 1,
                                 "old_text": a[k], "new_no": None,
                                 "new_text": None})
                    removed += 1
            elif tag == "insert":
                for oj in range(oj1, oj2):
                    rows.append({"kind": "ins", "old_no": None,
                                 "old_text": None, "new_no": oj + 1,
                                 "new_text": b[oj]})
                    added += 1
            else:  # replace: pair up to min length, tails become del/ins
                n_pair = min(oi2 - oi1, oj2 - oj1)
                for k in range(n_pair):
                    rows.append({"kind": "chg", "old_no": oi1 + k + 1,
                                 "new_no": oj1 + k + 1, "old_text": a[oi1 + k],
                                 "new_text": b[oj1 + k]})
                    changed += 1
                for k in range(n_pair, oi2 - oi1):
                    rows.append({"kind": "del", "old_no": oi1 + k + 1,
                                 "old_text": a[oi1 + k], "new_no": None,
                                 "new_text": None})
                    removed += 1
                for oj in range(oj1 + n_pair, oj2):
                    rows.append({"kind": "ins", "old_no": None,
                                 "old_text": None, "new_no": oj + 1,
                                 "new_text": b[oj]})
                    added += 1
    stats = {"added": added, "removed": removed, "changed": changed,
             "hunks": len(hunks), "identical": False}
    return rows, stats


def _cell(kind: str, no, text) -> str:
    if no is None:
        return '<td class="pdx-cell pdx-pad"></td>'
    return ('<td class="pdx-cell pdx-%s" data-kind="%s">'
            '<span class="pdx-n">%d</span>'
            '<span class="pdx-g">%s</span>'
            '<span class="pdx-l">%s</span></td>'
            % (_CLS[kind], kind, no, _GUTTER[kind], _esc(text)))


def render(rows: list[dict], stats: dict,
           before_label: str = DEFAULT_BEFORE_LABEL,
           after_label: str = DEFAULT_AFTER_LABEL,
           title: str | None = None) -> str:
    """Render the side-by-side dark-theme HTML snippet (zero CDN)."""
    ttl = title or f"Prompt template diff: {before_label} -> {after_label}"
    out = ['<section class="pdx" aria-label="%s">' % _esc(ttl),
           "<style>" + _CSS + "</style>",
           '<div class="pdx-head">',
           '<strong class="pdx-title">%s</strong>' % _esc(ttl),
           '<span class="pdx-meta">%s &rarr; %s</span>'
           % (_esc(before_label), _esc(after_label)),
           '<span class="pdx-stats">+%d added &middot; &minus;%d removed'
           ' &middot; ~%d changed &middot; %d hunk%s</span>'
           % (stats["added"], stats["removed"], stats["changed"],
              stats["hunks"], "s" if stats["hunks"] != 1 else ""),
           "</div>"]
    if stats["identical"]:
        out.append('<p class="pdx-identical">No differences — the two '
                   "templates are identical.</p>")
        out.append("</section>")
        return "\n".join(out) + "\n"
    out.append('<table class="pdx-table" aria-label="%s">' % _esc(ttl))
    out.append("<thead><tr>"
               '<th scope="col">%s</th><th scope="col">%s</th>'
               "</tr></thead>" % (_esc(before_label), _esc(after_label)))
    out.append("<tbody>")
    for r in rows:
        if r["kind"] == "hunk":
            out.append('<tr class="pdx-hunkrow"><td colspan="2">%s</td></tr>'
                       % _esc(r["header"]))
        elif r["kind"] == "skip":
            n = r["count"]
            out.append('<tr class="pdx-skiprow"><td colspan="2">... '
                       "%d unchanged line%s</td></tr>"
                       % (n, "s" if n != 1 else ""))
        else:
            out.append("<tr>%s%s</tr>"
                       % (_cell(r["kind"], r["old_no"], r["old_text"]),
                          _cell(r["kind"], r["new_no"], r["new_text"])))
    out.append("</tbody></table></section>")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--before", type=Path, default=None,
                    help="baseline template text file "
                         "(default: the built-in synthetic eval-judge pair)")
    ap.add_argument("--after", type=Path, default=None,
                    help="candidate template text file (default: built-in)")
    ap.add_argument("--before-label", default=DEFAULT_BEFORE_LABEL,
                    help="display name for the old side")
    ap.add_argument("--after-label", default=DEFAULT_AFTER_LABEL,
                    help="display name for the new side")
    ap.add_argument("--title", default=None,
                    help="snippet heading (default carries both labels)")
    ap.add_argument("--context", type=int, default=3,
                    help="unified-diff context lines per side (>= 0)")
    ap.add_argument("--out", type=Path, default=None,
                    help="write the snippet here (default stdout)")
    ap.add_argument("--report", action="store_true",
                    help="print the payload JSON (schema, counts, sha256) "
                         "to stderr")
    args = ap.parse_args(argv)
    if args.context < 0:
        print("build_prompt_diff: --context must be >= 0", file=sys.stderr)
        return 1
    try:
        before_text = (args.before.read_text(encoding="utf-8")
                       if args.before else DEFAULT_BEFORE_TEMPLATE)
        after_text = (args.after.read_text(encoding="utf-8")
                      if args.after else DEFAULT_AFTER_TEMPLATE)
    except OSError as exc:
        print(f"build_prompt_diff: {exc}", file=sys.stderr)
        return 1
    rows, stats = diff_rows(before_text, after_text, context=args.context)
    snippet = render(rows, stats,
                     before_label=args.before_label,
                     after_label=args.after_label,
                     title=args.title)
    if args.out:
        args.out.write_text(snippet, encoding="utf-8")
    else:
        sys.stdout.write(snippet)
    if args.report:
        payload = {"schema": SCHEMA,
                   "added": stats["added"], "removed": stats["removed"],
                   "changed": stats["changed"], "hunks": stats["hunks"],
                   "identical": stats["identical"],
                   "html_sha256": hashlib.sha256(
                       snippet.encode("utf-8")).hexdigest()}
        print(json.dumps(payload, indent=1), file=sys.stderr)
    return 2 if stats["identical"] else 0


if __name__ == "__main__":
    sys.exit(main())
