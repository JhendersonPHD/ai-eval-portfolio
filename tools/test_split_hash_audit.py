#!/usr/bin/env python3
"""Pins for split_hash_audit.py — exact + normalized duplicate-hash audit
across train/val/test JSONL splits. Standalone (no pytest plugins), tmp_path
fixtures only, offline, no clock. Every expected number is derived in the
test from the definition, never pasted from a tool run.

Run: python3 -m pytest tools/test_split_hash_audit.py -q
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import split_hash_audit as sha  # noqa: E402

TOOL = Path(__file__).resolve().parent / "split_hash_audit.py"


# ------------------------------------------------------------------ helpers

def write_jsonl(path: Path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def mk(tmp_path, name, rows):
    return write_jsonl(tmp_path / f"{name}.jsonl", rows)


def run_cli(args):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True)


def split_obj(tmp_path, name, rows, **kw):
    opts = {"text_key": None, "id_key": "id", "strip_punct": False,
            "allow_dup_ids": False}
    opts.update(kw)
    return sha.Split(name, mk(tmp_path, name, rows), opts["text_key"],
                     opts["id_key"], opts["strip_punct"], opts["allow_dup_ids"])


TRAIN = [{"id": "q1", "text": "A train travels 90 km."},
         {"id": "q2", "text": "What is 2+2?"},
         {"id": "q3", "text": "  HELLO   WORLD "},
         {"id": "q4", "text": "unique train only"}]
VAL = [{"id": "q2", "text": "what is 2 + 2?"}, {"id": "v1", "text": "brand new val"}]
TEST = [{"id": "q1", "text": "A train travels 90 km."},
        {"id": "t1", "text": "hello world"}, {"id": "q9", "text": "other"}]


# ---------------------------------------------------------------- normalization

def test_normalize_casefold_and_ws_collapse():
    assert sha.normalize("  HELLO   WORLD ") == "hello world"


def test_normalize_nfkc_before_casefold():
    # NFKC maps the fi ligature to "fi", so a compatibility character and its
    # decomposition must normalize to the same hash.
    assert sha.normalize("\ufb01sh") == sha.normalize("fish")


def test_normalize_punct_kept_by_default():
    assert sha.normalize("2+2") != sha.normalize("2 2")
    assert sha.normalize("\uff21\uff22") == "ab"       # fullwidth: NFKC, not casefold
    assert sha.normalize("\u33a1") == "m2"             # ㎡ -> m2
    assert sha.normalize("\u2460") == "1"              # circled one -> 1


def test_normalize_strip_punct_removes_punct():
    # punctuation-only differences merge; interior whitespace stays — the tool
    # never re-joins tokens that punctuation merely separated.
    assert sha.normalize("2+2?", strip_punct=True) == "22"
    assert sha.normalize("What is 2+2?!", strip_punct=True) == \
        sha.normalize("what is 2+2", strip_punct=True)
    assert sha.normalize("What is 2 + 2?", strip_punct=True) == "what is 2 2"
    assert sha.normalize("What is 2 + 2?") != sha.normalize("What is 2+2?")


def test_sha256_hex_stable_and_full_length():
    h = sha.sha256_hex("abc")
    assert h == hashlib.sha256(b"abc").hexdigest()
    assert len(h) == 64


# ---------------------------------------------------------------------- roles

def test_role_train_family():
    for n in ["train", "training", "fit", "finetune", "fine_tune-2024",
              "TRAIN", "train_v3"]:
        assert sha.role_of(n) == "train", n


def test_role_eval_family():
    for n in ["test", "dev", "val", "validation", "eval", "holdout",
              "golden", "held_out", "TEST", "eval-2026"]:
        assert sha.role_of(n) == "eval", n


def test_role_other():
    for n in ["pool", "raw", "backup", "production", "neutral"]:
        assert sha.role_of(n) == "other", n


def test_role_train_claimed_before_eval():
    # a name in both families is claimed as train (the dangerous role), so an
    # overlap involving it still raises the directional L2 finding.
    assert sha.role_of("train_test_overlap") == "train"


# -------------------------------------------------------------------- loader

def test_split_parses_records_and_hashes(tmp_path):
    s = split_obj(tmp_path, "train", TRAIN)
    assert len(s.records) == 4
    for r in s.records:
        assert len(r["exact"]) == 64 and len(r["norm"]) == 64
    q3 = next(r for r in s.records if r["id"] == "q3")
    # "  HELLO   WORLD " normalizes to the same string as "hello world"
    assert q3["norm"] == sha.sha256_hex("hello world")
    assert q3["exact"] != sha.sha256_hex("hello world")  # raw bytes differ


def test_I1_empty_split(tmp_path):
    try:
        split_obj(tmp_path, "train", [])
        assert False
    except sha.AuditError as e:
        assert e.code == "I1"


def test_I2_non_object_line(tmp_path):
    p = tmp_path / "train.jsonl"
    p.write_text('{"id":"a","text":"x"}\n[1,2]\n', encoding="utf-8")
    try:
        sha.Split("train", p, None, "id", False, False)
        assert False
    except sha.AuditError as e:
        assert e.code == "I2" and "line 2" in str(e)


def test_I3_missing_text_field(tmp_path):
    try:
        split_obj(tmp_path, "train", [{"id": "a", "nope": "x"}])
        assert False
    except sha.AuditError as e:
        assert e.code == "I3"


def test_I3_explicit_text_key_respects_it(tmp_path):
    s = split_obj(tmp_path, "train", [{"id": "a", "text": "x", "prompt": "y"}],
                  text_key="prompt")
    assert s.records[0]["raw"] == "y"
    try:
        split_obj(tmp_path, "other", [{"id": "a", "text": "x"}], text_key="prompt")
        assert False
    except sha.AuditError as e:
        assert e.code == "I3"


def test_I4_duplicate_ids_within_split(tmp_path):
    try:
        split_obj(tmp_path, "train", [{"id": "a", "text": "x"},
                                     {"id": "a", "text": "y"}])
        assert False
    except sha.AuditError as e:
        assert e.code == "I4" and "lines 1 and 2" in str(e)


def test_allow_dup_ids_downgrades_to_L3(tmp_path):
    s = split_obj(tmp_path, "train", [{"id": "a", "text": "x"},
                                     {"id": "a", "text": "y"}],
                  allow_dup_ids=True)
    assert s.dup_id_lines == [("a", 1, 2)]


def test_I5_bad_json_with_line_number(tmp_path):
    p = tmp_path / "train.jsonl"
    p.write_text('{"id":"a","text":"x"}\n{oops\n', encoding="utf-8")
    try:
        sha.Split("train", p, None, "id", False, False)
        assert False
    except sha.AuditError as e:
        assert e.code == "I5" and "line 2" in str(e)


def test_I5_missing_file(tmp_path):
    try:
        sha.Split("train", tmp_path / "nope.jsonl", None, "id", False, False)
        assert False
    except sha.AuditError as e:
        assert e.code == "I5"

def test_I6_split_spec_forms():
    assert sha._parse_split_spec("a=b") == ("a", "b")
    for bad in ["noequals", "=path", "a=b=c"]:
        try:
            sha._parse_split_spec(bad)
            assert False, bad
        except sha.AuditError as e:
            assert e.code == "I6", bad


def test_I7_all_empty_normalized(tmp_path):
    try:
        split_obj(tmp_path, "train", [{"id": "a", "text": "   "}])
        assert False
    except sha.AuditError as e:
        assert e.code == "I7"


def test_I7_only_applies_when_every_record_is_empty(tmp_path):
    # one empty + one real record is legal: the empty one is excluded and
    # reported as L5, the audit still runs.
    s = split_obj(tmp_path, "train", [{"id": "a", "text": "  "},
                                     {"id": "b", "text": "real"}])
    assert s.records[0]["norm"] is None and s.records[0]["empty"] is True
    assert s.records[1]["norm"] is not None


def test_comments_and_blank_lines_skipped(tmp_path):
    p = tmp_path / "train.jsonl"
    p.write_text('# header\n\n{"id":"a","text":"x"}\n', encoding="utf-8")
    s = sha.Split("train", p, None, "id", False, False)
    assert len(s.records) == 1 and s.records[0]["line"] == 3


def test_id_defaults_to_line_label(tmp_path):
    s = split_obj(tmp_path, "train", [{"text": "x"}, {"text": "y"}])
    assert [r["id"] for r in s.records] == ["line:1", "line:2"]


def test_id_key_override(tmp_path):
    s = split_obj(tmp_path, "train", [{"uid": "u7", "text": "x"}], id_key="uid")
    assert s.records[0]["id"] == "u7"


# ----------------------------------------------------------------- pair audit

def test_pair_exact_counts_within_normalized(tmp_path):
    a = split_obj(tmp_path, "train", TRAIN)
    b = split_obj(tmp_path, "test", TEST)
    p = sha._pair_audit(a, b)
    # q1 byte-identical (exact); "  HELLO   WORLD " vs "hello world" is
    # normalized-only => normalized set = {q1, q3} = 2, exact = 1
    assert p["duplicates_normalized"] == 2
    assert p["duplicates_exact"] == 1
    assert p["duplicates_exact"] <= p["duplicates_normalized"]
    assert p["pair"] == "train|test" and p["role_pair"] == "train|eval"


def test_leak_rate_denominator_is_min_matchable(tmp_path):
    a = split_obj(tmp_path, "train", TRAIN)          # 4 matchable
    b = split_obj(tmp_path, "test", TEST)            # 3 matchable
    p = sha._pair_audit(a, b)
    assert p["leak_rate"] == round(2 / min(4, 3), 6)
    small = split_obj(tmp_path, "tiny",
                      [{"id": "z", "text": "A train travels 90 km."}])
    p2 = sha._pair_audit(a, small)
    assert p2["duplicates_normalized"] == 1 and p2["leak_rate"] == 1.0


def test_empty_normalized_records_never_match(tmp_path):
    a = split_obj(tmp_path, "train", [{"id": "a", "text": "   "},
                                      {"id": "b", "text": "real"}])
    b = split_obj(tmp_path, "test", [{"id": "c", "text": "  \t "},
                                     {"id": "d", "text": "other"}])
    p = sha._pair_audit(a, b)
    assert p["duplicates_normalized"] == 0          # blanks excluded
    assert p["matchable_a"] == 1 and p["matchable_b"] == 1


def test_strip_punct_merges_punct_only_diff(tmp_path):
    a_rows = [{"id": "q2", "text": "What is 2+2?"}, {"id": "z", "text": "other"}]
    b_rows = [{"id": "t2", "text": "what is 2+2?!"}]
    assert sha._pair_audit(split_obj(tmp_path, "train", a_rows),
                           split_obj(tmp_path, "test", b_rows)
                           )["duplicates_normalized"] == 0    # punct kept
    a2 = split_obj(tmp_path, "train", a_rows, strip_punct=True)
    b2 = split_obj(tmp_path, "test", b_rows, strip_punct=True)
    p = sha._pair_audit(a2, b2)
    assert p["duplicates_normalized"] == 1
    assert p["samples"][0]["tier"] == "normalized"   # raw bytes differ


def test_sample_tiers_and_cap(tmp_path):
    rows_a = [{"id": f"a{i}", "text": f"dup {i}"} for i in range(40)]
    rows_b = [{"id": f"b{i}", "text": f"dup {i}"} for i in range(40)]
    p = sha._pair_audit(split_obj(tmp_path, "train", rows_a),
                        split_obj(tmp_path, "test", rows_b))
    assert p["duplicates_exact"] == 40
    assert len(p["samples"]) == sha.SAMPLE_CAP
    assert p["truncated_samples"] == 40 - sha.SAMPLE_CAP
    assert all(s["tier"] == "exact" for s in p["samples"])


def test_sample_preview_is_capped_at_60_chars(tmp_path):
    long_text = "x" * 200
    p = sha._pair_audit(
        split_obj(tmp_path, "train", [{"id": "a", "text": long_text}]),
        split_obj(tmp_path, "test", [{"id": "b", "text": long_text}]))
    assert p["samples"][0]["preview"] == "x" * 60


# ------------------------------------------------------------------ id reuse

def test_id_reuse_same_vs_changed(tmp_path):
    a = split_obj(tmp_path, "train", TRAIN)
    b = split_obj(tmp_path, "test", TEST)
    reuse = {u["id"]: u for u in sha._id_reuse([a, b])}
    # q1 is byte-identical in train+test; q2 lives only in TRAIN and VAL, so a
    # train/test audit structurally cannot see it.
    assert set(reuse) == {"q1"}
    assert reuse["q1"]["kind"] == "same_content"
    assert reuse["q1"]["splits"] == ["test", "train"]
    reuse2 = {u["id"]: u for u in sha._id_reuse([a, split_obj(tmp_path, "val", VAL)])}
    # q2 normalizes differently across train/val ("what is 2+2?" vs the spaced
    # form) -> flagged as changed content, not silent reuse.
    assert reuse2["q2"]["kind"] == "changed_content"


def test_id_reuse_requires_two_splits(tmp_path):
    assert sha._id_reuse([split_obj(tmp_path, "train", [{"id": "x", "text": "one"}])]) == []


def test_id_reuse_normalized_only_match_is_same_content(tmp_path):
    a = split_obj(tmp_path, "train", [{"id": "x", "text": "  HI  THERE "}])
    b = split_obj(tmp_path, "test", [{"id": "x", "text": "hi there"}])
    (u,) = sha._id_reuse([a, b])
    assert u["kind"] == "same_content"


def test_id_reuse_line_label_never_collides(tmp_path):
    # records without ids get line:<n> labels per file, so the SAME label in
    # two files is the same content position, not a shared sample id.
    a = split_obj(tmp_path, "train", [{"text": "one"}, {"text": "two"}])
    b = split_obj(tmp_path, "test", [{"text": "one"}, {"text": "two"}])
    reuse = {u["id"]: u for u in sha._id_reuse([a, b])}
    assert set(reuse) == {"line:1", "line:2"}   # reported, as designed
    assert all(u["kind"] == "same_content" for u in reuse.values())


# ---------------------------------------------------------------------- audit

def full_audit(tmp_path, **kw):
    splits = [split_obj(tmp_path, "train", TRAIN),
              split_obj(tmp_path, "val", VAL),
              split_obj(tmp_path, "test", TEST)]
    return sha.audit(splits, kw.get("leak_threshold", 0.0),
                     kw.get("require_disjoint", False))


def test_audit_findings_L1_L2_L4(tmp_path):
    codes = [f["code"] for f in full_audit(tmp_path)["findings"]]
    assert "L1" in codes and "L2" in codes and "L4" in codes
    assert "L3" not in codes and "L5" not in codes


def test_audit_only_directional_pair_flagged(tmp_path):
    d = full_audit(tmp_path)
    # train|test overlaps; train|val and val|test are clean, and val|test
    # would be eval|eval (never L2) even if it overlapped.
    assert d["summary"]["pairs_with_duplicates"] == 1
    l2 = next(f for f in d["findings"] if f["code"] == "L2")
    assert "train|test" in l2["message"] and l2["severity"] == "fail"


def test_audit_directional_requires_roles(tmp_path):
    other = split_obj(tmp_path, "pool", [{"id": "p", "text": "A train travels 90 km."}])
    train = split_obj(tmp_path, "train", TRAIN)
    codes = [f["code"] for f in sha.audit([train, other], 1.0, False)["findings"]]
    assert "L1" in codes          # overlap exists
    assert "L2" not in codes      # but pool is not an eval role


def test_audit_eval_vs_eval_overlap_is_not_L2(tmp_path):
    v = split_obj(tmp_path, "val", [{"id": "1", "text": "shared"}])
    t = split_obj(tmp_path, "test", [{"id": "2", "text": "shared"}])
    codes = [f["code"] for f in sha.audit([v, t], 1.0, False)["findings"]]
    assert "L1" in codes and "L2" not in codes


def test_audit_L5_and_L3(tmp_path):
    a = split_obj(tmp_path, "train", [{"id": "e", "text": "   "},
                                      {"id": "f", "text": "keep"}])
    b = split_obj(tmp_path, "test", [{"id": "g", "text": "x"}, {"id": "h", "text": "y"}])
    codes = [f["code"] for f in sha.audit([a, b], 1.0, False)["findings"]]
    assert "L5" in codes and "L3" not in codes
    dup = split_obj(tmp_path, "holdout", [{"id": "k", "text": "u"},
                                         {"id": "k", "text": "v"}],
                    allow_dup_ids=True)
    d2 = sha.audit([a, dup], 1.0, False)
    l3 = next(f for f in d2["findings"] if f["code"] == "L3")
    assert l3["severity"] == "warn" and "1 duplicate id within" in l3["message"]
    # the line-level detail is attached by the CLI (main), not audit()
    r = run_cli(["--split", f"train2={mk(tmp_path, 'train2', [{'id': 'e', 'text': '   '}, {'id': 'f', 'text': 'keep'}])}",
                 "--split", f"holdout={mk(tmp_path, 'holdout', [{'id': 'k', 'text': 'u'}, {'id': 'k', 'text': 'v'}])}",
                 "--allow-dup-ids", "--quiet", "--json"])
    dd = json.loads(r.stdout)
    l3j = next(f for f in dd["findings"] if f["code"] == "L3")
    assert l3j["details"] == [{"split": "holdout", "id": "k", "lines": [1, 2]}]
    l5j = next(f for f in dd["findings"] if f["code"] == "L5")
    assert l5j["details"] == [{"split": "train2", "id": "e", "line": 1}]


def test_gate_require_disjoint(tmp_path):
    assert full_audit(tmp_path, require_disjoint=True)["gate"]["passed"] is False
    a = split_obj(tmp_path, "train", [{"id": "1", "text": "alpha"}])
    b = split_obj(tmp_path, "test", [{"id": "2", "text": "beta"}])
    assert sha.audit([a, b], 0.0, True)["gate"]["passed"] is True


def test_gate_threshold_is_strict(tmp_path):
    # train|test rate = 2/3 exactly. A threshold of exactly 2/3 must PASS
    # (strict >), and the gate must not be fooled by the rounded display value
    # 0.666667 < 2/3 — that is why exact_leak_rate exists.
    assert full_audit(tmp_path, leak_threshold=2 / 3)["gate"]["passed"] is True
    assert full_audit(tmp_path, leak_threshold=2 / 3 - 1e-9)["gate"]["passed"] is False
    assert full_audit(tmp_path)["gate"]["passed"] is False      # default 0.0


def test_gate_uses_max_across_pairs(tmp_path):
    # one clean pair and one fully leaked pair: the gate keys off the worst.
    a = split_obj(tmp_path, "train", [{"id": "1", "text": "x"}])
    b = split_obj(tmp_path, "val", [{"id": "2", "text": "y"}])
    c = split_obj(tmp_path, "test", [{"id": "3", "text": "x"}])
    d = sha.audit([a, b, c], 0.5, False)
    assert d["summary"]["max_pair_leak_rate"] == 1.0
    assert d["gate"]["passed"] is False


def test_clean_corpus_rate_zero_passes_default_gate(tmp_path):
    a = split_obj(tmp_path, "train", [{"id": "1", "text": "alpha"}])
    b = split_obj(tmp_path, "test", [{"id": "2", "text": "beta"}])
    d = sha.audit([a, b], 0.0, False)
    assert d["summary"]["max_pair_leak_rate"] == 0.0
    assert d["gate"]["passed"] is True        # 0.0 > 0.0 is False (strict)
    assert d["findings"] == []


def test_I6_duplicate_names(tmp_path):
    a = split_obj(tmp_path, "train", TRAIN)
    b = split_obj(tmp_path, "train", VAL)
    try:
        sha.audit([a, b], 0.0, False)
        assert False
    except sha.AuditError as e:
        assert e.code == "I6"


def test_per_split_within_counts(tmp_path):
    a = split_obj(tmp_path, "train", [{"id": "1", "text": "x"}, {"id": "2", "text": "x"},
                                      {"id": "3", "text": "y"}])
    b = split_obj(tmp_path, "test", [{"id": "9", "text": "z"}])
    sp = {s["name"]: s for s in sha.audit([a, b], 1.0, False)["splits"]}
    assert sp["train"]["records"] == 3
    assert sp["train"]["within_exact_dups"] == 1
    assert sp["train"]["unique_normalized"] == 2
    assert sp["train"]["ids_unique"] is True


def test_summary_totals(tmp_path):
    s = full_audit(tmp_path)["summary"]
    assert s["n_splits"] == 3 and s["n_pairs"] == 3
    assert s["n_records"] == len(TRAIN) + len(VAL) + len(TEST)
    assert s["total_duplicates_exact"] == 1
    assert s["total_duplicates_normalized"] == 2
    assert s["ids_reused_across_splits"] == 2
    assert s["ids_reused_changed_content"] == 1


# ---------------------------------------------------------------- protected

def test_read_protected_raises():
    try:
        sha.Split("train", Path("/home/jonathon/ZWork/nope.jsonl"), None, "id",
                  False, False)
        assert False
    except sha.AuditError as e:
        assert e.code == "PROTECTED"


def test_read_probate_raises():
    try:
        sha._check_protected(Path("/home/jonathon/Probate/x.jsonl"))
        assert False
    except sha.AuditError as e:
        assert e.code == "PROTECTED"


def test_backup_host_path_raises():
    try:
        sha._check_protected(Path("koopa:/mnt/backup/train.jsonl"))
        assert False
    except sha.AuditError as e:
        assert e.code == "PROTECTED"


# -------------------------------------------------------------------- render

def test_render_text_contains_roles_and_gate(tmp_path):
    t = sha.render_text(full_audit(tmp_path))
    assert "role=train" in t and "role=eval" in t
    assert "L2 [FAIL]" in t and "gate: FAIL" in t


def test_render_markdown_tables(tmp_path):
    d = full_audit(tmp_path)
    md = sha.render_markdown(d)
    assert md.startswith("# Split hash audit")
    assert md.count("|---") >= 2
    assert "train|test" in md
    d["gate"]["passed"] = True
    assert "Gate: PASS" in sha.render_markdown(d)


def test_svg_structure(tmp_path):
    d = full_audit(tmp_path)
    svg = sha.render_svg(d)
    n = len(d["splits"])
    assert svg.count("<rect") >= n * n
    assert 'role="img"' in svg
    assert svg.count("<title>") >= 1 + n * (n - 1)   # root + every pair cell
    assert "<desc>" in svg
    assert "n=4" in svg                              # diagonal sizes rendered
    assert svg.index("<title>") < svg.index("<desc>")


def test_svg_escapes_names(tmp_path):
    a = split_obj(tmp_path, "tr<ain>", [{"id": "1", "text": "x"}])
    b = split_obj(tmp_path, "te st&2", [{"id": "2", "text": "y"}])
    svg = sha.render_svg(sha.audit([a, b], 1.0, False))
    assert "tr<ain>" not in svg and "te st&2" not in svg
    assert "tr&lt;ain&gt;" in svg and "te st&amp;2" in svg


def test_markdown_escapes_pipes_in_pair_names(tmp_path):
    # "train|eval" contains the table separator; unescaped it silently splits
    # every row into extra columns (found by dogfooding on real fixture data).
    d = full_audit(tmp_path)
    md = sha.render_markdown(d)
    pair_rows = [ln for ln in md.splitlines()
                 if ln.startswith("| ") and "\\|" in ln.split(" | ")[0]]
    assert pair_rows, "no pair row rendered"
    assert all(ln.count("|") == 6 for ln in pair_rows), pair_rows   # 5 + the escaped one
    assert any(ln.startswith("| train\\|test |") for ln in pair_rows)
    # sampled rows escape ids and previews too
    weird = split_obj(tmp_path, "tr|ain", [{"id": "a|b", "text": "x|y"}])
    other = split_obj(tmp_path, "te|st", [{"id": "c", "text": "x|y"}])
    md2 = sha.render_markdown(sha.audit([weird, other], 1.0, False))
    assert "| tr\\|ain |" in md2 and "| a\\|b |" in md2 and "x\\|y |" in md2



def test_gate_require_disjoint_catches_normalized_only(tmp_path):
    # threshold 1.0 + exact dups 0: the leak-rate clause cannot fire (rate is
    # 1.0, strict > is false), so ONLY require_disjoint can fail this gate.
    a = split_obj(tmp_path, "alpha", [{"id": "1", "text": "hello world"}])
    b = split_obj(tmp_path, "beta", [{"id": "2", "text": "HELLO   WORLD"}])
    d = sha.audit([a, b], 1.0, True)
    p = d["pairs"][0]
    assert p["duplicates_exact"] == 0 and p["duplicates_normalized"] == 1
    assert p["exact_leak_rate"] == 1.0
    assert d["gate"]["passed"] is False
    assert sha.audit([a, b], 1.0, False)["gate"]["passed"] is True


def test_svg_mid_cell_ink_diagonal_size_and_title(tmp_path):
    tr = split_obj(tmp_path, "train", [
        {"id": "t1", "text": "one"}, {"id": "t2", "text": "two"},
        {"id": "t3", "text": "three"}, {"id": "t4", "text": "one"}])   # 4 recs, 3 unique
    te = split_obj(tmp_path, "test", [
        {"id": "e1", "text": "ONE"}, {"id": "e2", "text": "two"}])     # 2/2 -> t=1.0 dark
    va = split_obj(tmp_path, "val", [
        {"id": "v1", "text": "THREE"}, {"id": "v2", "text": "xyz"}])   # 1/2 -> t=0.5 mid
    svg = sha.render_svg(sha.audit([tr, te, va], 0.0, False))
    # dark pair paints 2 white-ink cells; the mid-luminance (~0.64) pair and
    # the zero pair stay near-black: 4. ink threshold 0.99 -> white13 == 4.
    assert svg.count('font-size="13" fill="#ffffff"') == 2, svg
    assert svg.count('font-size="13" fill="#111111"') == 4
    # diagonal shows records, not unique_normalized (train: 4, not 3)
    assert ">n=4<" in svg and ">n=3<" not in svg
    # cell title carries the rate, not the exact-dup count
    assert "leak rate 0.5000" in svg and "leak rate 0.0000" in svg


def test_svg_desc_and_scale_track_max_pair_rate(tmp_path):
    tr = split_obj(tmp_path, "train", [{"id": f"t{i}", "text": f"x{i}"} for i in range(10)])
    te = split_obj(tmp_path, "test", [{"id": f"e{i}", "text": f"x{i}"} for i in range(3)]
                   + [{"id": f"u{i}", "text": f"u{i}"} for i in range(2)])   # 3/5 shared
    va = split_obj(tmp_path, "val", [{"id": "v", "text": "solo"}])
    d = sha.audit([tr, te, va], 0.0, False)
    assert d["summary"]["max_pair_leak_rate"] == 0.6          # 3 / min(10,5)
    rates = sorted(p["leak_rate"] for p in d["pairs"])
    assert rates == [0.0, 0.0, 0.6]
    svg = sha.render_svg(d)
    # scale = max pair rate: the 0.6 cell is t=1.0 dark -> 2 white-ink cells
    assert svg.count('font-size="13" fill="#ffffff"') == 2
    assert 'cell shade = leak rate (0 … 0.6000)' in svg
    assert '0.6000</text>' in svg                             # legend max label


def test_gate_boundary_uses_unrounded_rate(tmp_path):
    # 7 shared of min(20,12): exact float 7/12 = 0.5833333333333334; reported
    # rate rounds to 0.583333. With threshold == the exact unrounded rate the
    # gate MUST pass (strict >); a gate on the rounded value compares
    # 0.583333 < 0.5833334 and invents a FAIL at a threshold only reached.
    tr = split_obj(tmp_path, "train", [{"id": f"t{i}", "text": f"x{i}"} for i in range(20)])
    te = split_obj(tmp_path, "test", [{"id": f"e{i}", "text": f"x{i}"} for i in range(7)]
                   + [{"id": f"u{i}", "text": f"u{i}"} for i in range(5)])
    thr = 7 / 12
    d = sha.audit([tr, te], thr, False)
    assert d["pairs"][0]["exact_leak_rate"] == thr
    assert d["pairs"][0]["leak_rate"] != thr                   # rounded differs
    assert d["gate"]["passed"] is True
    # just BELOW the exact rate the gate must fail: kills >= / > confusions
    assert sha.audit([tr, te], thr - 1e-9, False)["gate"]["passed"] is False


def test_svg_marks_directional_cell(tmp_path):
    a = split_obj(tmp_path, "train", [{"id": "1", "text": "shared"}])
    b = split_obj(tmp_path, "test", [{"id": "2", "text": "shared"}])
    svg = sha.render_svg(sha.audit([a, b], 1.0, False))
    assert "⚠" in svg
    # a full train<->eval overlap paints BOTH symmetric cells dark: white
    # 13px ink on each, near-black on neither
    assert svg.count('font-size="13" fill="#ffffff"') == 2
    assert 'font-size="13" fill="#111111"' not in svg


def test_svg_ink_switches_with_cell_darkness():
    # ramp endpoints: t=1.0 is model blue (dark) -> white ink; t=0 is white.
    assert sha._ramp_color(1.0) == "#1b4f9c"
    assert sha._luminance((27, 79, 156)) < 0.45
    assert sha._luminance((255, 255, 255)) > 0.45


def test_ramp_color_monotonic_blue():
    assert sha._ramp_color(0.0) == "#ffffff"
    mid = sha._ramp_color(0.5)
    assert int(mid[3:5], 16) < 255 and int(mid[5:7], 16) < 255
    assert sha._ramp_color(-1) == "#ffffff" and sha._ramp_color(2) == "#1b4f9c"


# ----------------------------------------------------------------------- CLI

def test_cli_end_to_end_gate_fail(tmp_path):
    r = run_cli(["--split", f"train={mk(tmp_path, 'train', TRAIN)}",
                 "--split", f"test={mk(tmp_path, 'test', TEST)}",
                 "--require-disjoint"])
    assert r.returncode == 1 and "gate: FAIL" in r.stdout


def test_cli_clean_passes(tmp_path):
    r = run_cli(["--split", f"train={mk(tmp_path, 'train', [{'id': 'a', 'text': 'x'}])}",
                 "--split", f"test={mk(tmp_path, 'test', [{'id': 'b', 'text': 'y'}])}"])
    assert r.returncode == 0 and "no findings" in r.stdout


def test_cli_requires_two_splits():
    r = run_cli(["--split", "train=/tmp/whatever.jsonl"])
    assert r.returncode == 2 and "at least two" in r.stderr


def test_cli_bad_spec_rc2(tmp_path):
    r = run_cli(["--split", "oops", "--split", f"a={mk(tmp_path, 'a', VAL)}"])
    assert r.returncode == 2 and "[I6]" in r.stderr


def test_cli_protected_rc3(tmp_path):
    r = run_cli(["--split", f"train={mk(tmp_path, 'train', TRAIN)}",
                 "--split", "test=/home/jonathon/ZWork/nope.jsonl"])
    assert r.returncode == 3 and "protected" in r.stderr.lower()


def test_cli_json_envelope_schema(tmp_path):
    r = run_cli(["--split", f"train={mk(tmp_path, 'train', TRAIN)}",
                 "--split", f"test={mk(tmp_path, 'test', TEST)}",
                 "--quiet", "--json"])
    assert r.returncode == 1                     # gate fails on this corpus
    d = json.loads(r.stdout)                     # --quiet must NOT suppress --json
    assert d["schema"] == "l3-portfolio/split-hash-audit/v1"
    assert d["version"] == "1.0.0"
    assert d["hash"] == "sha256"
    assert "_dup_ids" not in d and "_empties" not in d
    blob = json.dumps(d)
    assert "timestamp" not in blob.lower()


def test_cli_quiet_suppresses_only_text_summary(tmp_path):
    args = ["--split", f"train={mk(tmp_path, 'train', TRAIN)}",
            "--split", f"test={mk(tmp_path, 'test', TEST)}"]
    assert run_cli(args).stdout.strip() != ""
    assert run_cli(args + ["--quiet"]).stdout == ""
    assert run_cli(args + ["--quiet", "--markdown"]).stdout.startswith("# Split")


def test_cli_markdown_mode(tmp_path):
    r = run_cli(["--split", f"train={mk(tmp_path, 'train', TRAIN)}",
                 "--split", f"test={mk(tmp_path, 'test', TEST)}", "--markdown"])
    assert r.returncode == 1 and "# Split hash audit" in r.stdout


def test_cli_svg_written(tmp_path):
    out = tmp_path / "heat.svg"
    r = run_cli(["--split", f"train={mk(tmp_path, 'train', TRAIN)}",
                 "--split", f"test={mk(tmp_path, 'test', TEST)}",
                 "--quiet", "--svg", str(out)])
    assert r.returncode == 1 and out.is_file()
    body = out.read_text()
    assert body.startswith("<svg") and body.rstrip().endswith("</svg>")


def test_cli_svg_protected_refused(tmp_path):
    r = run_cli(["--split", f"train={mk(tmp_path, 'train', TRAIN)}",
                 "--split", f"test={mk(tmp_path, 'test', TEST)}",
                 "--quiet", "--svg", "/home/jonathon/ZWork/heat.svg"])
    assert r.returncode == 3


def test_cli_strip_punct_flag(tmp_path):
    r = run_cli(["--split",
                 f"train={mk(tmp_path, 'train', [{'id': 'q', 'text': 'What is 2+2?'}])}",
                 "--split",
                 f"val={mk(tmp_path, 'val', [{'id': 'v', 'text': 'what is 2+2?!'}])}",
                 "--strip-punct", "--quiet", "--json"])
    d = json.loads(r.stdout)
    assert d["strip_punct"] is True
    assert d["normalization"].endswith("+strip-punct")
    assert d["pairs"][0]["duplicates_normalized"] == 1


def test_cli_threshold_gate_boundary(tmp_path):
    args = ["--split", f"train={mk(tmp_path, 'train', TRAIN)}",
            "--split", f"test={mk(tmp_path, 'test', TEST)}", "--quiet"]
    assert run_cli(args + ["--leak-threshold", repr(2 / 3)]).returncode == 0
    assert run_cli(args + ["--leak-threshold", repr(2 / 3 - 1e-6)]).returncode == 1


def test_cli_duplicate_names_input_error(tmp_path):
    p = mk(tmp_path, "x", VAL)
    r = run_cli(["--split", f"train={p}", "--split", f"train={p}", "--quiet"])
    assert r.returncode == 2 and "[I6]" in r.stderr


def test_cli_deterministic(tmp_path):
    args = ["--split", f"train={mk(tmp_path, 'train', TRAIN)}",
            "--split", f"val={mk(tmp_path, 'val', VAL)}",
            "--split", f"test={mk(tmp_path, 'test', TEST)}"]
    assert run_cli(args).stdout == run_cli(args).stdout
