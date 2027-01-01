"""Prompt revision diff summarizer: line-level counts and token deltas.

Pure Python, stdlib only. Lines are compared with
``difflib.SequenceMatcher`` (autojunk off, so short prompts diff
deterministically); tokens are whitespace-delimited runs. The summary
reports added / removed / unchanged lines, changed blocks, token
counts and delta, a similarity ratio, and a verdict
(``unchanged`` / ``expanded`` / ``trimmed`` / ``reworded``).
"""

import difflib
import re

SCHEMA = "l3-portfolio/prompt-diff-summary/v1"

_TOKEN_RE = re.compile(r"\S+")


class DiffError(ValueError):
    pass


def count_tokens(text):
    """Count whitespace-delimited tokens in ``text``."""
    if not isinstance(text, str):
        raise DiffError("text must be a string")
    return len(_TOKEN_RE.findall(text))


def _lines(text, field):
    if not isinstance(text, str):
        raise DiffError(f"{field} must be a string")
    return text.splitlines()


def _matcher(old, new):
    return difflib.SequenceMatcher(a=_lines(old, "old"), b=_lines(new, "new"), autojunk=False)


def diff_hunks(old, new):
    """Non-equal opcodes as hunks: ``{op, old_start, old_end, new_start,
    new_end, removed, added}`` (1-based starts in the report fields are
    the raw opcode indices; ``removed``/``added`` hold the line texts).
    """
    old_lines, new_lines = _lines(old, "old"), _lines(new, "new")
    hunks = []
    for op, i1, i2, j1, j2 in _matcher(old, new).get_opcodes():
        if op == "equal":
            continue
        hunks.append(
            {
                "op": op,
                "old_start": i1,
                "old_end": i2,
                "new_start": j1,
                "new_end": j2,
                "removed": old_lines[i1:i2],
                "added": new_lines[j1:j2],
            }
        )
    return hunks


def summarize_diff(old, new):
    """Summarize the revision from ``old`` to ``new`` prompt text.

    Returns ``{old_lines, new_lines, added_lines, removed_lines,
    unchanged_lines, changed_blocks, old_tokens, new_tokens,
    token_delta, token_delta_pct, line_delta, similarity, verdict,
    summary}``.
    """
    old_lines, new_lines = _lines(old, "old"), _lines(new, "new")
    matcher = _matcher(old, new)
    added = removed = unchanged = 0
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            unchanged += i2 - i1
        else:
            removed += i2 - i1
            added += j2 - j1
    old_tokens, new_tokens = count_tokens(old), count_tokens(new)
    token_delta = new_tokens - old_tokens
    if old == new:
        verdict = "unchanged"
    elif token_delta > 0:
        verdict = "expanded"
    elif token_delta < 0:
        verdict = "trimmed"
    else:
        verdict = "reworded"
    pct = None if old_tokens == 0 else round(token_delta / old_tokens * 100.0, 1)
    pct_text = f" ({pct:+.1f}%)" if pct is not None else ""
    summary = (
        f"Prompt {verdict}: +{added} line{'s' if added != 1 else ''}, "
        f"-{removed} line{'s' if removed != 1 else ''}; "
        f"tokens {old_tokens} -> {new_tokens} ({token_delta:+d}){pct_text}."
    )
    return {
        "old_lines": len(old_lines),
        "new_lines": len(new_lines),
        "added_lines": added,
        "removed_lines": removed,
        "unchanged_lines": unchanged,
        "changed_blocks": len(diff_hunks(old, new)),
        "old_tokens": old_tokens,
        "new_tokens": new_tokens,
        "token_delta": token_delta,
        "token_delta_pct": pct,
        "line_delta": len(new_lines) - len(old_lines),
        "similarity": round(matcher.ratio(), 4),
        "verdict": verdict,
        "summary": summary,
    }


def render_diff_summary_markdown(record):
    """Render a summary record as Markdown bullets."""
    lines = [
        f"- Verdict: **{record['verdict']}**",
        f"- Lines: {record['old_lines']} -> {record['new_lines']} "
        f"(+{record['added_lines']}, -{record['removed_lines']}, "
        f"{record['unchanged_lines']} unchanged)",
        f"- Tokens: {record['old_tokens']} -> {record['new_tokens']} "
        f"({record['token_delta']:+d})",
        f"- Similarity: {record['similarity']:.4f}",
    ]
    return "\n".join(lines)


def render_unified_diff(old, new, *, fromfile="before", tofile="after"):
    """Standard unified diff text between two prompt versions."""
    return "\n".join(
        difflib.unified_diff(
            _lines(old, "old"),
            _lines(new, "new"),
            fromfile=fromfile,
            tofile=tofile,
            lineterm="",
        )
    )


def summarize_prompt_revisions(revisions):
    """Summarize a batch of ``{label, old, new}`` revisions, in order.

    Each record gains a ``label`` field (default ``"revision N"``).
    """
    if not isinstance(revisions, (list, tuple)) or not revisions:
        raise DiffError("revisions must be a non-empty list")
    records = []
    for position, revision in enumerate(revisions, start=1):
        if not isinstance(revision, dict) or "old" not in revision or "new" not in revision:
            raise DiffError(f"revision {position} requires old and new text")
        record = summarize_diff(revision["old"], revision["new"])
        label = revision.get("label") or revision.get("name") or f"revision {position}"
        record["label"] = str(label)
        records.append(record)
    return records
