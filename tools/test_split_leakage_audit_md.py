#!/usr/bin/env python3
"""Pins for tools/split_leakage_audit_md.py (wave 132)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "split_leakage_audit_md.py"
TRAIN = HERE / "split_leakage_audit_train_example.jsonl"
EVAL = HERE / "split_leakage_audit_eval_example.jsonl"

_spec = importlib.util.spec_from_file_location("slam", TOOL)
slam = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(slam)


def run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def recs(pairs: list[tuple[str, str]], prefix: str = "x") -> str:
    return "\n".join(json.dumps({"id": f"{prefix}-{i}", "text": t})
                     for i, (_, t) in enumerate(pairs)) + "\n"


def txt(*texts: str, prefix: str = "x") -> str:
    return "\n".join(json.dumps({"id": f"{prefix}-{i}", "text": t})
                     for i, t in enumerate(texts)) + "\n"


def fixture_env() -> dict:
    return slam.build(TRAIN.read_text(), EVAL.read_text())[1]


# ------------------------------------------------------------ schema / rc


def test_schema_constant():
    assert slam.SCHEMA == "l3-portfolio/split-leakage-audit-md/v1"


def test_defaults():
    assert slam.TEXT_KEYS == ("text", "prompt", "question", "input", "content")
    assert slam.DEFAULT_MIN_CONTAINED == 20
    assert slam.DEFAULT_MAX_MATCHES == 3
    assert slam.DEFAULT_EXCERPT == 60
    assert slam.TIERS == ("exact", "normalized", "contained")
    assert slam.VIOLATION_KINDS == ("bad_json", "bad_record", "missing_text",
                                    "empty_text")


def test_cli_missing_file_rc1():
    p = run(["/nope/train.jsonl", str(EVAL)])
    assert p.returncode == 1 and p.stderr.startswith("cmdd:")


def test_cli_clean_split_rc0(tmp_path: Path):
    tr = tmp_path / "t.jsonl"
    ev = tmp_path / "e.jsonl"
    tr.write_text(txt("alpha one two three four", prefix="t"))
    ev.write_text(txt("completely different words here", prefix="e"))
    p = run([str(tr), str(ev)])
    assert p.returncode == 0
    assert "Verdict: **CLEAN**" in p.stdout


def test_cli_leaky_rc2(tmp_path: Path):
    tr = tmp_path / "t.jsonl"
    ev = tmp_path / "e.jsonl"
    tr.write_text(txt("alpha one two three four", prefix="t"))
    ev.write_text(txt("alpha one two three four", prefix="e"))
    p = run([str(tr), str(ev)])
    assert p.returncode == 2
    assert "Verdict: **LEAKY**" in p.stdout


def test_cli_violations_only_rc2(tmp_path: Path):
    tr = tmp_path / "t.jsonl"
    ev = tmp_path / "e.jsonl"
    tr.write_text(txt("alpha one two three four", prefix="t"))
    ev.write_text("{oops\n")
    p = run([str(tr), str(ev)])
    assert p.returncode == 2 and "bad_json" in p.stdout


def test_cli_negative_flags_rc1():
    p = run([str(TRAIN), str(EVAL), "--min-contained", "-1"])
    assert p.returncode == 1 and "must be >= 0" in p.stderr


def test_cli_unwritable_out_rc1(tmp_path: Path):
    p = run([str(TRAIN), str(EVAL), "--out", "/nope/dir/a.md"])
    assert p.returncode == 1


# ------------------------------------------------------- normalization law


def test_normalize_casefold_and_whitespace():
    assert slam.normalize("  A   TRAIN\ttravels\n90 KM ") == \
        "a train travels 90 km"


def test_normalize_nfkc_ligature():
    assert slam.normalize("\ufb01ne") == "fine"          # ﬁ ligature
    assert slam.normalize("\uff41\uff42") == "ab"        # full-width a b


def test_normalize_is_idempotent():
    once = slam.normalize("  Mixed   CASE\tTEXT ")
    assert slam.normalize(once) == once


def test_normalize_strips_only_ends():
    assert slam.normalize("a  b  c") == "a b c"          # inner runs collapse
    assert slam.normalize(" spaced ") == "spaced"


# --------------------------------------------------------------- tier laws


def test_exact_tier_is_byte_identical():
    env = slam.build(txt("Same Text Here", prefix="t"),
                     txt("Same Text Here", prefix="e"))[1]
    assert env["counts"]["exact"] == 1
    assert env["leaked"][0]["tier"] == "exact"
    assert env["leaked"][0]["containment_ratio"] == Fraction(1)


def test_normalized_tier_is_case_or_whitespace_only():
    env = slam.build(txt("Same Text Here", prefix="t"),
                     txt("same   text\there", prefix="e"))[1]
    assert env["counts"]["normalized"] == 1
    assert env["counts"]["exact"] == 0
    assert env["leaked"][0]["tier"] == "normalized"


def test_contained_tier_is_proper_substring():
    env = slam.build(
        txt("the quick brown fox jumps over the lazy dog again and again",
            prefix="t"),
        txt("quick brown fox jumps", prefix="e"))[1]
    assert env["counts"]["contained"] == 1
    row = env["leaked"][0]
    assert row["tier"] == "contained"
    short = len(slam.normalize("quick brown fox jumps"))
    long_ = len(slam.normalize(
        "the quick brown fox jumps over the lazy dog again and again"))
    assert row["containment_ratio"] == Fraction(short, long_)


def test_both_directions_count_as_contained():
    """The eval text may be the LONGER one (train holds a fragment)."""
    short = "quick brown fox jumps over"
    long_ = ("the quick brown fox jumps over the lazy dog and then "
             "walks home")
    env = slam.build(txt(short, prefix="t"), txt(long_, prefix="e"))[1]
    assert env["counts"]["contained"] == 1
    row = env["leaked"][0]
    assert row["containment_ratio"] == Fraction(len(short), len(long_))
    assert row["containment_ratio"] < 1


def test_tiers_are_mutually_exclusive_and_strongest_wins():
    """An eval record identical to one train text AND a substring of another
    is reported ONCE, at its strongest tier."""
    env = slam.build(
        txt("Same Text Here",
            "a much longer document that contains Same Text Here inside it "
            "and keeps going", prefix="t"),
        txt("Same Text Here", prefix="e"))[1]
    assert env["counts"]["exact"] == 1
    assert env["counts"]["contained"] == 0
    assert sum(env["counts"].values()) == len(env["leaked"]) == 1


def test_min_contained_threshold_kills_containment():
    long_eval = "the quick brown fox jumps over the lazy dog again and again"
    env = slam.build(txt("the quick brown fox jumps over the lazy dog",
                         prefix="t"),
                     txt(long_eval, prefix="e"), min_contained=500)
    assert env[1]["counts"]["contained"] == 0


def test_min_contained_zero_allows_tiny_fragments():
    env = slam.build(txt("alpha beta gamma delta epsilon zeta eta", prefix="t"),
                     txt("beta", prefix="e"), min_contained=0)
    assert env[1]["counts"]["contained"] == 1


def test_identical_short_texts_are_not_containment():
    """A proper substring excludes equality, so equal short texts land in
    exact/normalized, never contained."""
    env = slam.build(txt("ab", prefix="t"), txt("ab", prefix="e"),
                     min_contained=0)
    assert env[1]["counts"]["exact"] == 1
    assert env[1]["counts"]["contained"] == 0


# -------------------------------------------------------------- match laws


def test_twins_ordered_by_train_line_number():
    env = fixture_env()
    row = [r for r in env["leaked"] if r["eval_id"] == "e-01"][0]
    assert row["train_ids"] == ["t-01", "t-06"]
    assert row["train_lines"] == [1, 6]


def test_max_matches_truncates_and_reports_remainder():
    env = slam.build(
        txt("Same Text Here", "Same Text Here", "Same Text Here",
            "Same Text Here", prefix="t"),
        txt("Same Text Here", prefix="e"), max_matches=2)
    row = env[1]["leaked"][0]
    assert len(row["train_ids"]) == 2
    assert row["hidden_matches"] == 2


def test_max_matches_zero_is_unlimited():
    env = slam.build(
        txt("Same Text Here", "Same Text Here", "Same Text Here", prefix="t"),
        txt("Same Text Here", prefix="e"), max_matches=0)
    row = env[1]["leaked"][0]
    assert len(row["train_ids"]) == 3 and row["hidden_matches"] == 0


def test_max_matches_larger_than_candidate_list_is_safe():
    env = slam.build(txt("Same Text Here", prefix="t"),
                     txt("Same Text Here", prefix="e"), max_matches=99)
    row = env[1]["leaked"][0]
    assert len(row["train_ids"]) == 1 and row["hidden_matches"] == 0


def test_containment_twins_ordered_and_truncated():
    """Two train fragments both contain the eval text: the containment channel
    reports BOTH, in ascending train-line order, and truncates with a count."""
    eval_text = "the quick brown fox jumps over the lazy dog"
    # Distinct ids: the txt() helper numbers from zero per call, so calling it
    # twice with the same prefix would hand both train records the id "t-0".
    train = (json.dumps({"id": "t-a", "text": eval_text
                         + " and then walks home to rest"}) + "\n"
             + json.dumps({"id": "t-b", "text": eval_text
                           + " and then walks home again"}) + "\n")
    env = slam.build(train, txt(eval_text, prefix="e"))[1]
    row = env["leaked"][0]
    assert row["tier"] == "contained"
    assert row["train_lines"] == [1, 2]
    assert row["train_ids"] == ["t-a", "t-b"]
    assert row["hidden_matches"] == 0

    env2 = slam.build(train, txt(eval_text, prefix="e"), max_matches=1)[1]
    row2 = env2["leaked"][0]
    assert row2["train_lines"] == [1] and row2["hidden_matches"] == 1


def test_id_key_override_and_line_fallback():
    """No `id` field anywhere and no --id-key -> the line number labels rows."""
    env = slam.build('{"name": "train-one", "text": "Same Text Here"}\n',
                     '{"name": "eval-one", "text": "Same Text Here"}\n')[1]
    row = env["leaked"][0]
    assert row["eval_id"] == "line:1"
    assert row["train_ids"] == ["line:1"]


def test_id_key_flag_selects_the_field(tmp_path: Path):
    tr = tmp_path / "t.jsonl"
    ev = tmp_path / "e.jsonl"
    tr.write_text('{"name": "train-one", "text": "Same Text Here"}\n')
    ev.write_text('{"name": "eval-one", "text": "Same Text Here"}\n')
    p = run([str(tr), str(ev), "--id-key", "name"])
    assert p.returncode == 2
    assert "`train-one`" in p.stdout and "`eval-one`" in p.stdout


def test_text_key_flag_selects_the_field(tmp_path: Path):
    tr = tmp_path / "t.jsonl"
    ev = tmp_path / "e.jsonl"
    tr.write_text('{"id": "t", "question": "Shared wording here"}\n')
    ev.write_text('{"id": "e", "question": "Shared wording here"}\n')
    p = run([str(tr), str(ev), "--text-key", "question"])
    assert p.returncode == 2


def test_first_present_text_key_wins_in_default_order():
    """With no --text-key, `text` beats `prompt` when both are present."""
    line = json.dumps({"id": "t", "prompt": "PROMPT WINNER",
                       "text": "TEXT WINNER"})
    env = slam.build(line + "\n", line + "\n")[1]
    assert env["counts"]["exact"] == 1


def test_text_key_falls_through_to_later_keys():
    train = json.dumps({"id": "t", "content": "Shared content here ok"})
    evl = json.dumps({"id": "e", "content": "Shared content here ok"})
    env = slam.build(train + "\n", evl + "\n")[1]
    assert env["counts"]["exact"] == 1


# --------------------------------------------------------------- rate laws


def test_rates_are_exact_fractions():
    env = fixture_env()
    assert env["rates"]["exact"] == Fraction(2, 6)
    assert env["rates"]["normalized"] == Fraction(1, 6)
    assert env["rates"]["contained"] == Fraction(1, 6)
    assert env["overall_rate"] == Fraction(4, 6)


def test_rate_display_is_half_up_one_place():
    assert slam.ratio_display(Fraction(4, 6)) == "66.7"
    assert slam.ratio_display(Fraction(2, 6)) == "33.3"
    assert slam.ratio_display(Fraction(1, 6)) == "16.7"
    assert slam.ratio_display(Fraction(1, 8)) == "12.5"
    assert slam.ratio_display(Fraction(1, 3)) == "33.3"
    assert slam.ratio_display(Fraction(5, 6)) == "83.3"


def test_rate_display_none_is_em_dash():
    assert slam.ratio_display(None) == "\u2014"


def test_zero_record_eval_split_renders_em_dash_not_crash():
    env = slam.build(txt("alpha beta gamma", prefix="t"), "")[1]
    assert env["total_eval"] == 0
    assert env["overall_rate"] is None
    page = slam.build(txt("alpha beta gamma", prefix="t"), "")[0]
    assert "| **any** | strongest tier only, never double-counted | 0 | \u2014% |" in page


def test_zero_record_train_split_is_clean():
    page, env = slam.build("", txt("alpha beta gamma", prefix="e"))
    assert env["total_train"] == 0 and env["overall_rate"] == Fraction(0, 1)
    assert "Verdict: **CLEAN**" in page


# ------------------------------------------------------------ intra-split law


def test_intra_split_duplicates_counted():
    """The fixture has TWO eval-internal duplicate pairs: e-01/e-02 (the
    case-and-whitespace variant of one another) and e-04/e-06."""
    env = fixture_env()
    assert env["intra_eval_duplicates"] == 2


def test_intra_split_line_is_reported_on_the_card():
    page, env = slam.build(TRAIN.read_text(), EVAL.read_text())
    assert (f"Eval-internal duplicate records: "
            f"{env['intra_eval_duplicates']} (they inflate the rate above).") \
        in page


def test_intra_duplicates_do_not_create_leaked_rows():
    env = slam.build(txt("alpha beta gamma delta", prefix="t"),
                     txt("alpha beta gamma delta", "alpha beta gamma delta",
                         prefix="e"))[1]
    assert env["intra_eval_duplicates"] == 1
    assert len(env["leaked"]) == 2      # both leak; the count is per record


# -------------------------------------------------------------- verdict law


def test_verdict_clean_requires_no_leak_and_no_violation():
    page, env = slam.build(txt("alpha one two three", prefix="t"),
                           txt("nothing alike at all here", prefix="e"))
    assert "Verdict: **CLEAN**" in page
    assert env["leaked"] == [] and env["violations"] == []


def test_verdict_leaky_names_count_and_rate():
    page, _ = slam.build(TRAIN.read_text(), EVAL.read_text())
    assert "Verdict: **LEAKY** — 4 of 6 eval records" in page
    assert "(66.7%)" in page


def test_verdict_has_no_score_or_grade_flag():
    """Law 7: no score, no grade, no threshold — the verdict is a fact."""
    src = TOOL.read_text()
    assert "--fail-over" not in src
    assert "--grade" not in src and "--score" not in src


def test_verdict_words_are_exclusive():
    clean, _ = slam.build(txt("alpha one two three", prefix="t"),
                          txt("nothing alike at all here", prefix="e"))
    assert "LEAKY" not in clean
    leaky, _ = slam.build(txt("alpha one two three", prefix="t"),
                          txt("alpha one two three", prefix="e"))
    assert "CLEAN" not in leaky


# -------------------------------------------------------- violation taxonomy


def test_violation_kinds_on_fixture():
    env = fixture_env()
    kinds = [(v["split"], v["line"], v["kind"]) for v in env["violations"]]
    # sorted by (split, line, kind): line 7 bad_json, 8 missing_text, 9 empty_text
    assert kinds == [("eval", 7, "bad_json"), ("eval", 8, "missing_text"),
                     ("eval", 9, "empty_text")]


def test_violations_sorted_by_split_line_kind():
    tr = '{oops\n{"id": "t", "text": "   "}\n{"id": "t2", "text": "real text"}\n'
    ev = '{"id": "e", "text": "real text"}\n{oops\n'
    env = slam.build(tr, ev)[1]
    order = [(v["split"], v["line"], v["kind"]) for v in env["violations"]]
    assert order == [("eval", 2, "bad_json"), ("train", 1, "bad_json"),
                     ("train", 2, "empty_text")]


def test_bad_record_violation():
    env = slam.build('{"id": "t", "text": "real text here"}\n',
                     '["not", "an", "object"]\n')[1]
    assert ("eval", 1, "bad_record") in [
        (v["split"], v["line"], v["kind"]) for v in env["violations"]]


def test_missing_text_violation():
    env = slam.build('{"id": "t", "text": "real text here"}\n',
                     '{"id": "e", "other": 1}\n')[1]
    assert ("eval", 1, "missing_text") in [
        (v["split"], v["line"], v["kind"]) for v in env["violations"]]


def test_non_string_text_is_missing_not_empty():
    env = slam.build('{"id": "t", "text": "real text here"}\n',
                     '{"id": "e", "text": 42}\n')[1]
    assert [v["kind"] for v in env["violations"]] == ["missing_text"]


def test_violating_line_never_matches():
    """An empty-text eval record cannot leak even though it is 'in' train."""
    env = slam.build('{"id": "t", "text": "   "}\n',
                     '{"id": "e", "text": "   "}\n')[1]
    assert env["leaked"] == []
    assert [v["kind"] for v in env["violations"]] == ["empty_text",
                                                      "empty_text"]


def test_blank_lines_are_skipped_not_violations():
    env = slam.build('\n{"id": "t", "text": "alpha beta"}\n\n',
                     '\n{"id": "e", "text": "alpha beta"}\n\n')[1]
    assert env["violations"] == [] and env["counts"]["exact"] == 1


def test_violations_section_renders_none_when_clean():
    page, _ = slam.build(txt("alpha one two three", prefix="t"),
                         txt("nothing alike at all here", prefix="e"))
    assert "## Violations\n\nNone.\n" in page


def test_violations_section_lists_every_kind():
    page, _ = slam.build(TRAIN.read_text(), EVAL.read_text())
    for kind in ("bad_json", "empty_text", "missing_text"):
        assert f"| {kind} |" in page


# ------------------------------------------------------------ markdown laws


def test_pipe_in_id_is_escaped():
    page, _ = slam.build('{"id": "t|one", "text": "alpha beta gamma"}\n',
                         '{"id": "e|two", "text": "alpha beta gamma"}\n')
    assert "e\\|two" in page
    for line in page.splitlines():
        if line.startswith("|"):
            # escaped pipes are \| so the column count stays 6
            cells = line.replace("\\|", "").split("|")
            assert len(cells) in (4, 6, 8), line


def test_newlines_in_text_are_flattened():
    page, _ = slam.build('{"id": "t", "text": "alpha\\nbeta gamma"}\n',
                         '{"id": "e", "text": "alpha\\nbeta gamma"}\n')
    assert "\\nbeta" not in page
    assert "alpha beta gamma" in page


def test_excerpt_truncates_with_ellipsis():
    long_text = "z" * 200
    page, env = slam.build(txt(long_text, prefix="t"), txt(long_text,
                                                           prefix="e"))
    row = [r for r in page.splitlines() if r.startswith("| `e-0")][0]
    assert "\u2026" in row
    assert env["leaked"][0]["eval_excerpt"] == \
        "z" * slam.DEFAULT_EXCERPT + "\u2026"


def test_excerpt_width_is_constant_driven():
    """The body is cut to DEFAULT_EXCERPT characters, then the ellipsis is
    appended -- so the stored excerpt is 61 characters, not 60."""
    env = slam.build(txt("abcdefghij" * 10, prefix="t"),
                     txt("abcdefghij" * 10, prefix="e"))[1]
    shown = env["leaked"][0]["eval_excerpt"]
    assert shown == "abcdefghij" * 6 + "\u2026"
    assert len(shown) == slam.DEFAULT_EXCERPT + 1
    assert "--excerpt" in TOOL.read_text()


def test_excerpt_flag_truncates_the_rendered_cell(tmp_path: Path):
    ev = tmp_path / "e.jsonl"
    tr = tmp_path / "t.jsonl"
    tr.write_text(txt("w" * 300, prefix="t"))
    ev.write_text(txt("w" * 300, prefix="e"))
    p = run([str(tr), str(ev), "--excerpt", "12"])
    row = [ln for ln in p.stdout.splitlines() if ln.startswith("| `e-0")][0]
    cell = row.split("|")[6].strip()
    assert cell == "w" * 12 + "\u2026"


def test_excerpt_zero_is_ellipsis_only():
    env = slam.build(txt("abcdefghij", prefix="t"),
                     txt("abcdefghij", prefix="e"), excerpt=0)[1]
    assert env["leaked"][0]["eval_excerpt"] == "\u2026"


def test_md_cell_empty_is_em_dash():
    assert slam.md_cell("", 60) == "\u2014"
    assert slam.md_cell("  \t ", 60) == "\u2014"


def test_md_cell_escapes_and_truncates():
    assert slam.md_cell("a|b", 60) == "a\\|b"
    assert slam.md_cell("x" * 100, 10) == "x" * 10 + "\u2026"


def test_md_cell_negative_limit_is_unlimited():
    assert slam.md_cell("x" * 500, -1) == "x" * 500


def test_header_names_the_real_paths():
    page, _ = slam.build_files(TRAIN, EVAL)
    assert str(TRAIN) in page and str(EVAL) in page


def test_literal_build_names_the_splits():
    page, _ = slam.build(txt("alpha beta", prefix="t"),
                         txt("alpha beta", prefix="e"))
    assert "<train split>" in page and "<eval split>" in page


def test_title_override_changes_only_the_h1():
    page, _ = slam.build(TRAIN.read_text(), EVAL.read_text(),
                         title="H3 eval decontamination")
    assert page.startswith("# H3 eval decontamination\n")
    assert "# Split leakage audit" not in page


def test_default_title():
    page, _ = slam.build(txt("alpha", prefix="t"), txt("alpha", prefix="e"))
    assert page.startswith("# Split leakage audit\n")


# -------------------------------------------------------------- output modes


def test_out_mode_writes_and_silences_stdout(tmp_path: Path):
    o = tmp_path / "audit.md"
    p = run([str(TRAIN), str(EVAL), "--out", str(o)])
    assert p.returncode == 2 and p.stdout == ""
    assert o.read_text().startswith("# Split leakage audit")


def test_json_mode_emits_the_envelope():
    p = run([str(TRAIN), str(EVAL), "--json"])
    assert p.returncode == 2
    env = json.loads(p.stdout)
    assert env["schema"] == slam.SCHEMA
    assert env["total_train"] == 6 and env["total_eval"] == 6
    assert env["counts"] == {"exact": 2, "normalized": 1, "contained": 1}
    assert env["overall_rate"] == 4 / 6
    assert env["min_contained"] == 20 and env["max_matches"] == 3
    assert len(env["leaked"]) == 4 and len(env["violations"]) == 3


def test_json_and_markdown_modes_are_disjoint():
    h = run([str(TRAIN), str(EVAL)])
    j = run([str(TRAIN), str(EVAL), "--json"])
    assert h.stdout.strip() != j.stdout.strip()
    assert j.stdout.startswith("{")


def test_fraction_is_serialisable_in_json():
    p = run([str(TRAIN), str(EVAL), "--json"])
    env = json.loads(p.stdout)
    for row in env["leaked"]:
        assert row["containment_ratio"] is None or \
            isinstance(row["containment_ratio"], float)


def test_markdown_table_column_counts_are_consistent():
    page, _ = slam.build(TRAIN.read_text(), EVAL.read_text())
    lines = [ln for ln in page.splitlines() if ln.startswith("|")]
    widths = {ln.replace("\\|", "").count("|") for ln in lines}
    assert len(widths) <= 3          # summary(5), audit(7), violations(4)


# ------------------------------------------------------------- determinism


def test_determinism_same_bytes():
    a = slam.build(TRAIN.read_text(), EVAL.read_text())[0]
    b = slam.build(TRAIN.read_text(), EVAL.read_text())[0]
    assert a == b


def test_no_clock_no_random():
    src = TOOL.read_text()
    assert "datetime" not in src and "time.time" not in src
    assert "random" not in src and "hash(" not in src


def test_cli_determinism_across_runs():
    a = run([str(TRAIN), str(EVAL)])
    b = run([str(TRAIN), str(EVAL)])
    assert a.stdout == b.stdout and a.returncode == b.returncode


# ------------------------------------------------------------ fixture laws


def test_fixture_train_split_shape():
    env = fixture_env()
    assert env["total_train"] == 6 and env["total_eval"] == 6


def test_fixture_containment_ratio_matches_the_texts():
    env = fixture_env()
    row = [r for r in env["leaked"] if r["eval_id"] == "e-03"][0]
    short = len(slam.normalize(
        "Quantify the effect of test set contamination on generative "
        "evaluation harnesses"))
    long_ = len(slam.normalize(
        "Quantify the effect of test set contamination on generative "
        "evaluation harnesses, then report the delta."))
    assert row["containment_ratio"] == Fraction(short, long_)
    assert row["containment_ratio"] < 1


def test_fixture_summary_rows():
    page, _ = slam.build(TRAIN.read_text(), EVAL.read_text())
    assert "| exact | byte-identical raw text | 2 | 33.3% |" in page
    assert ("| normalized | identical after NFKC + casefold + whitespace "
            "collapse | 1 | 16.7% |") in page
    assert "| contained | one normalized text is a proper substring of the " \
        "other (>= 20 chars) | 1 | 16.7% |" in page
    assert "| **any** | strongest tier only, never double-counted | 4 | " \
        "66.7% |" in page


def test_fixture_audit_rows_name_the_twins():
    page, _ = slam.build(TRAIN.read_text(), EVAL.read_text())
    assert "| `e-01` | 1 | exact | `t-01`, `t-06` | 100.0% |" in page
    assert "| `e-02` | 2 | normalized | `t-01`, `t-06` | 100.0% |" in page
    assert "| `e-05` | 5 | exact | `t-05` | 100.0% |" in page


def test_fixture_clean_record_absent_from_audit_table():
    page, _ = slam.build(TRAIN.read_text(), EVAL.read_text())
    assert "`e-04`" not in page.split("## Audit table")[1].split("## Violations")[0]


def test_no_leak_renders_placeholder_row():
    page, _ = slam.build(txt("alpha one two three", prefix="t"),
                         txt("nothing alike at all here", prefix="e"))
    assert "no leaked eval records" in page


def test_normalize_drops_zero_width_and_bom():
    assert slam.normalize("\u200bHello\ufeff World\u200d") == "hello world"

    page, env = slam.build(txt("the quick brown fox"),
                           txt("the\u200b quick brown fox", prefix="e"))
    assert env["counts"]["normalized"] == 1
    assert env["counts"]["exact"] == 0
    # The audit table quotes RAW text, so the invisible character stays
    # visible in the excerpt even though the tier that fired is normalized.
    assert "the\u200b quick brown fox" in page.split("## Audit table")[1]


def test_report_discloses_its_scope_and_text_keys():
    page, _ = slam.build(txt("x"), txt("x", prefix="e"))
    assert "surface-text overlap only" in page
    assert "NOT detected" in page
    assert "not no duplication in distribution" in page
    for key in slam.TEXT_KEYS:
        assert f"`{key}`" in page
    assert "`prompt`" in page.split("## Summary")[0]
