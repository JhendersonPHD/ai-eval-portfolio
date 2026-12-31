#!/usr/bin/env python3
"""Side-by-side Markdown diff summarizer for eval prompt variants.

Compares two plain-text prompt files (baseline vs candidate) with
``difflib.SequenceMatcher`` (``autojunk=False``) and emits a
deterministic Markdown report: a summary table (line/word/character
deltas, similarity ratio, hunk count) followed by a side-by-side
table with a sign gutter (`` `` equal, ``-`` deleted, ``+`` inserted,
``~`` changed) and per-side line numbers. Only hunks with
``--context`` unchanged lines around them are shown; larger gaps
collapse to a ``... N unchanged lines`` row.

Distinct from ``build_prompt_diff.py`` (HTML) and
``prompt_regression_diff.py`` (JSON pass/fail results): this one
diffs the prompt *text* itself and renders Markdown.

Usage: python3 tools/prompt_diff_report.py --before BASE.txt
        --after CANDIDATE.txt [--context 3] [--format md|json]
        [--output PATH]
Exit 0 ok (identical or not), 2 bad input.
"""
import argparse
import difflib
import json
import sys
from pathlib import Path
_MARK = {"equal": " ", "delete": "-", "insert": "+", "replace": "~"}

def _lines(text):
    """Split text into lines (``splitlines`` drops the trailing newline)."""
    return text.splitlines()


def _word_count(text):
    return len(text.split())


def diff_summary(before, after):
    """Summary stats for two prompt texts (deterministic)."""
    before_lines, after_lines = _lines(before), _lines(after)
    matcher = difflib.SequenceMatcher(a=before_lines, b=after_lines,
                                      autojunk=False)
    added = removed = changed = 0
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "insert":
            added += j2 - j1
        elif tag == "delete":
            removed += i2 - i1
        elif tag == "replace":
            changed += max(i2 - i1, j2 - j1)
    return {
        "before_lines": len(before_lines),
        "after_lines": len(after_lines),
        "line_delta": len(after_lines) - len(before_lines),
        "before_words": _word_count(before),
        "after_words": _word_count(after),
        "word_delta": _word_count(after) - _word_count(before),
        "before_chars": len(before),
        "after_chars": len(after),
        "char_delta": len(after) - len(before),
        "similarity_ratio": round(matcher.ratio(), 4),
        "identical": before == after,
        "hunks": len(list(matcher.get_grouped_opcodes())),
    }


def _escape_cell(text):
    return text.replace("|", "\\|").replace("\n", " ")


def render_markdown(before, after, context=3, before_label="before",
                    after_label="after"):
    """Markdown report: summary table + side-by-side hunk tables."""
    if context < 0:
        raise ValueError(f"context must be >= 0: {context}")
    before_lines, after_lines = _lines(before), _lines(after)
    matcher = difflib.SequenceMatcher(a=before_lines, b=after_lines,
                                      autojunk=False)
    summary = diff_summary(before, after)
    lines = [
        "# Prompt diff report",
        "",
        f"- Before: `{before_label}` ({summary['before_lines']} lines, "
        f"{summary['before_words']} words)",
        f"- After: `{after_label}` ({summary['after_lines']} lines, "
        f"{summary['after_words']} words)",
        f"- Similarity ratio: {summary['similarity_ratio']:.4f} "
        f"({'identical' if summary['identical'] else 'changed'})",
        f"- Line delta: {summary['line_delta']:+d}; "
        f"word delta: {summary['word_delta']:+d}; "
        f"character delta: {summary['char_delta']:+d}",
        f"- Hunks: {summary['hunks']}",
        "",
    ]
    if summary["identical"]:
        lines.append("No differences.")
        return "\n".join(lines) + "\n"
    lines.append("## Side-by-side")
    lines.append("")
    lines.append("| | Before line | Before | After line | After |")
    lines.append("|---|---|---|---|---|")
    prev_end = None  # (i2, j2) of previous hunk, for skip rows
    for group in matcher.get_grouped_opcodes(context):
        if prev_end is not None and group[0][1] > prev_end[0]:
            lines.append(f"| ... | ... | {group[0][1] - prev_end[0]} "
                         f"unchanged lines | ... | ... |")
        for tag, i1, i2, j1, j2 in group:
            if tag == "equal":
                for offset in range(i2 - i1):
                    lines.append(
                        f"|  | {i1 + offset + 1} | "
                        f"{_escape_cell(before_lines[i1 + offset])} | "
                        f"{j1 + offset + 1} | "
                        f"{_escape_cell(after_lines[j1 + offset])} |")
            elif tag in ("delete", "insert", "replace"):
                pairs = list(zip(range(i1, i2), range(j1, j2)))
                for old_idx, new_idx in pairs:
                    lines.append(
                        f"| {_MARK[tag]} | {old_idx + 1} | "
                        f"{_escape_cell(before_lines[old_idx])} | "
                        f"{new_idx + 1} | "
                        f"{_escape_cell(after_lines[new_idx])} |")
                for old_idx in range(i1 + len(pairs), i2):
                    lines.append(
                        f"| {_MARK[tag]} | {old_idx + 1} | "
                        f"{_escape_cell(before_lines[old_idx])} |  |  |")
                for new_idx in range(j1 + len(pairs), j2):
                    lines.append(
                        f"| {_MARK[tag]} |  |  | {new_idx + 1} | "
                        f"{_escape_cell(after_lines[new_idx])} |")
        prev_end = (group[-1][2], group[-1][4])
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--before", type=Path, required=True)
    ap.add_argument("--after", type=Path, required=True)
    ap.add_argument("--context", type=int, default=3,
                    help="unchanged lines shown around each hunk")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--output", type=Path, default=None,
                    help="write here instead of stdout")
    args = ap.parse_args(argv)
    for path in (args.before, args.after):
        if not path.is_file():
            print(f"error: not a file: {path}", file=sys.stderr)
            return 2
    if args.context < 0:
        print("error: --context must be >= 0", file=sys.stderr)
        return 2
    before = args.before.read_text(encoding="utf-8", errors="replace")
    after = args.after.read_text(encoding="utf-8", errors="replace")
    if args.format == "json":
        text = json.dumps(diff_summary(before, after), indent=2) + "\n"
    else:
        text = render_markdown(before, after, args.context,
                               args.before.name, args.after.name)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
