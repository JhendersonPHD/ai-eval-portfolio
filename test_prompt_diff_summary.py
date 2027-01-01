import pytest

from prompt_diff_summary import (
    DiffError,
    count_tokens,
    diff_hunks,
    render_diff_summary_markdown,
    render_unified_diff,
    summarize_diff,
    summarize_prompt_revisions,
)

OLD = "You are helpful.\nAnswer briefly."
NEW = "You are helpful.\nAnswer thoroughly.\nCite sources."


def test_summarize_added_removed_and_token_delta():
    record = summarize_diff(OLD, NEW)
    assert record["added_lines"] == 2
    assert record["removed_lines"] == 1
    assert record["unchanged_lines"] == 1
    assert record["changed_blocks"] == 1
    assert record["old_tokens"] == 5 and record["new_tokens"] == 7
    assert record["token_delta"] == 2 and record["token_delta_pct"] == 40.0
    assert record["verdict"] == "expanded"
    assert record["similarity"] == pytest.approx(0.4)  # 2*1 matching line / (2+3) lines
    assert record["summary"] == (
        "Prompt expanded: +2 lines, -1 line; tokens 5 -> 7 (+2) (+40.0%)."
    )


def test_verdicts_unchanged_trimmed_reworded():
    assert summarize_diff(OLD, OLD)["verdict"] == "unchanged"
    trimmed = summarize_diff(NEW, OLD)
    assert trimmed["verdict"] == "trimmed" and trimmed["token_delta"] == -2
    reworded = summarize_diff("Answer briefly.", "Answer concisely.")
    assert reworded["verdict"] == "reworded"
    assert reworded["token_delta"] == 0
    assert reworded["added_lines"] == 1 and reworded["removed_lines"] == 1


def test_hunks_and_unified_diff():
    hunks = diff_hunks(OLD, NEW)
    assert [h["op"] for h in hunks] == ["replace"]
    assert hunks[0]["removed"] == ["Answer briefly."]
    assert hunks[0]["added"] == ["Answer thoroughly.", "Cite sources."]
    unified = render_unified_diff(OLD, NEW)
    assert "--- before" in unified and "+++ after" in unified
    assert "-Answer briefly." in unified and "+Cite sources." in unified
    assert count_tokens("  a  b\tc ") == 3
    with pytest.raises(DiffError):
        summarize_diff("x", 42)


def test_batch_and_markdown_render():
    records = summarize_prompt_revisions([
        {"label": "v1->v2", "old": OLD, "new": NEW},
        {"old": "Answer briefly.", "new": "Answer concisely."},
    ])
    assert [r["label"] for r in records] == ["v1->v2", "revision 2"]
    assert records[1]["verdict"] == "reworded"
    markdown = render_diff_summary_markdown(records[0])
    assert "- Verdict: **expanded**" in markdown
    assert "- Tokens: 5 -> 7 (+2)" in markdown
    with pytest.raises(DiffError):
        summarize_prompt_revisions([])
