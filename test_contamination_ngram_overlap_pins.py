#!/usr/bin/env python3
"""Wave 182 pins — tools/contamination_ngram_overlap.py (queue head w2540-4).

15 pins over the contamination n-gram overlap report CLI (JSONL -> Markdown):
distinct-n-gram overlap golden law (75/66.7/50/0 on the classic quick-brown-fox
pair), tokenizer law ([a-z0-9]+ lowercased; "1.5" -> 1,5; "n-gram" -> n,gram),
the full violation taxonomy (bad_json / bad_record / empty_prompt /
empty_corpus / empty_input) with deterministic (kind, name) sort, verdict law
(clean / light / contaminated) with the >= threshold boundary, unigram
overlap reported but never verdict-driving, zero-division law (1-token prompt),
Markdown structure + pipe-escape law, input-order + byte determinism, rc law
+ JSON reporter schema + --out write, inline-JSONL CLI law, and the
corpus-superset 100% law.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import pytest
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "contamination_ngram_overlap.py"

_spec = importlib.util.spec_from_file_location("contamination_ngram_overlap", TOOL)
cno = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cno)

EXAMPLE = REPO / "tools" / "contamination_ngram_overlap_example.jsonl"


def _rep(records, threshold=cno.DEFAULT_THRESHOLD):
    return cno.build_report(records, threshold)


def _one(prompt, corpus, name="r"):
    return [{"name": name, "prompt": prompt, "corpus": corpus}]


# ---------------------------------------------------------------- golden law


def test_pin01_overlap_golden_values_and_verdict():
    md, violations, out, rc = _rep(_one(
        "the quick brown fox", "quick brown fox jumps over lazy dog"))
    assert rc == 0 and violations == []
    assert len(out) == 1
    ov = out[0]["overlaps"]
    assert ov["1"] == {"matched": 3, "total": 4, "pct": pytest.approx(75.0)}
    assert ov["2"]["matched"] == 2 and ov["2"]["total"] == 3
    assert ov["2"]["pct"] == pytest.approx(200.0 / 3.0)
    assert ov["3"] == {"matched": 1, "total": 2, "pct": pytest.approx(50.0)}
    assert ov["4"] == {"matched": 0, "total": 1, "pct": 0.0}
    assert out[0]["max_overlap_pct"] == pytest.approx(200.0 / 3.0)
    assert out[0]["verdict"] == "contaminated"
    # the same numbers land in the Markdown table
    assert "| 75.0% | 66.7% | 50.0% | 0.0% | 66.7% | contaminated |" in md


# ---------------------------------------------------------------- violations


def test_pin02_violation_taxonomy_and_deterministic_sort():
    records = [
        None,                                   # bad_json (line idx 0)
        "not-a-dict",                           # bad_record (line idx 1)
        {},                                     # bad_record (line idx 2)
        {"name": "e", "prompt": "", "corpus": "x"},   # empty_prompt
        {"name": "e2", "prompt": "x", "corpus": ""},  # empty_corpus
        {"name": 7, "prompt": "x", "corpus": "y"},    # bad_record (line idx 5)
    ]
    md, violations, out, rc = _rep(records)
    assert rc == 2 and not out
    kinds = [(v["kind"], v["name"]) for v in violations]
    assert kinds == sorted(kinds)  # deterministic (kind, name) sort
    assert ("bad_json", "0") in kinds
    assert kinds.count(("bad_record", "1")) == 1
    assert kinds.count(("bad_record", "2")) == 1
    assert kinds.count(("bad_record", "5")) == 1
    assert ("empty_corpus", "e2") in kinds
    assert ("empty_prompt", "e") in kinds
    assert ("empty_input", "") in kinds


def test_pin03_parse_jsonl_law():
    text = '\n'.join([
        '{"name": "a", "prompt": "x", "corpus": "y"}',
        '   ',                                   # blank skipped
        '{broken json',                          # None placeholder
        '{"name": "b", "prompt": "z", "corpus": "w"}',
    ])
    recs = cno.parse_jsonl(text)
    assert len(recs) == 3
    assert recs[0]["name"] == "a" and recs[1] is None and recs[2]["name"] == "b"


# ---------------------------------------------------------------- tokenizer


def test_pin04_tokenizer_law():
    assert cno.tokenize("Fox, jumps! 1.5 n-gram") \
        == ["fox", "jumps", "1", "5", "n", "gram"]
    assert cno.tokenize("") == []


# ---------------------------------------------------------------- verdict law


def test_pin05_verdict_law_clean_light_contaminated():
    # clean: unigram overlap 33.3% but NO n>=2 shared -> verdict ignores uni
    _, _, out, rc = _rep(_one("alpha beta gamma", "alpha delta epsilon"))
    assert rc == 0
    assert out[0]["overlaps"]["1"]["pct"] == pytest.approx(100.0 / 3.0)
    assert out[0]["verdict"] == "clean"
    # light: (a,b) shared = 1/3 = 33.3% < 50 threshold
    _, _, out2, rc2 = _rep(_one("a b c d", "a b x y"), threshold=50.0)
    assert rc2 == 0 and out2[0]["verdict"] == "light"
    # contaminated: same numbers, threshold lowered to 33.0
    _, _, out3, _ = _rep(_one("a b c d", "a b x y"), threshold=33.0)
    assert out3[0]["verdict"] == "contaminated"


# ---------------------------------------------------------------- markdown


def test_pin06_markdown_structure_law():
    md, _, out, rc = _rep(_one("a b c", "a b c d") + _one("x y z", "q r s"))
    assert rc == 0 and len(out) == 2
    lines = md.splitlines()
    assert lines[0] == "# Contamination n-gram overlap report"
    assert "| prompt | n=1 | n=2 | n=3 | n=4 | max(n>=2) | verdict |" in lines
    assert "|---|---|---|---|---|---|---|" in lines
    data_rows = [ln for ln in lines if ln.startswith("| ")
                 and not ln.startswith("| prompt")
                 and not ln.startswith("|---")]
    assert len(data_rows) == 2
    assert "Summary: 2 records" in md
    assert md.endswith("\n")


def test_pin07_input_order_and_byte_determinism():
    recs = [
        {"name": "first-rec", "prompt": "the quick brown fox",
         "corpus": "quick brown fox jumps"},
        {"name": "second-rec", "prompt": "alpha beta",
         "corpus": "beta alpha gamma"},
    ]
    md1, _, out1, _ = _rep(recs)
    md2, _, out2, _ = _rep(json.loads(json.dumps(recs)))
    assert md1 == md2  # byte determinism
    assert out1[0]["name"] == "first-rec" and out1[1]["name"] == "second-rec"
    rows = [ln for ln in md1.splitlines() if ln.startswith("| ")
            and not ln.startswith("| prompt") and not ln.startswith("|---")]
    assert len(rows) == 2
    assert rows[0].split("|")[1].strip() == "first-rec"   # input order kept
    assert rows[1].split("|")[1].strip() == "second-rec"


# ---------------------------------------------------------------- CLI + schema


def test_pin08_rc_law_reporter_and_out_write(tmp_path):
    assert cno.main([str(EXAMPLE)]) == 0
    out_file = tmp_path / "report.md"
    assert cno.main([str(EXAMPLE), "--out", str(out_file)]) == 0
    assert out_file.exists() and "# Contamination" in out_file.read_text()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cno.main([str(EXAMPLE), "--json"])
    assert rc == 0
    doc = json.loads(buf.getvalue())
    assert doc["schema"] == "l3-portfolio/contamination-ngram-overlap/v1"
    assert doc["threshold"] == 10.0
    assert doc["violations"] == []
    assert [r["name"] for r in doc["records"]] == [
        "math-word-problem-01", "summarize-quote-02", "code-debug-03"]
    assert doc["summary"]["n_records"] == 3
    assert doc["summary"]["clean"] == 1 and doc["summary"]["contaminated"] == 2


# ---------------------------------------------------------------- degenerate


def test_pin09_zero_division_law_single_token_prompt():
    _, _, out, rc = _rep(_one("x", "x y z"))
    assert rc == 0
    ov = out[0]["overlaps"]
    assert ov["1"]["pct"] == 100.0
    for n in ("2", "3", "4"):
        assert ov[n] == {"matched": 0, "total": 0, "pct": 0.0}  # never None
    assert out[0]["verdict"] == "clean"  # no n>=2 match


def test_pin10_threshold_ge_boundary_law():
    pct = 1 / 3 * 100  # bit-identical to the tool's matched/total*100.0
    _, _, out_at, _ = _rep(_one("a b c d", "a b x y"), threshold=pct)
    assert out_at[0]["verdict"] == "contaminated"   # >= law: equality counts
    _, _, out_above, _ = _rep(_one("a b c d", "a b x y"), threshold=pct + 0.1)
    assert out_above[0]["verdict"] == "light"


# ---------------------------------------------------------------- escaping


def test_pin11_pipe_escape_law():
    recs = [{"name": "a|b\nc d", "prompt": "x y", "corpus": "x y z"}]
    md, _, _, rc = _rep(recs)
    assert rc == 0
    assert "a\\|b c d" in md      # pipe escaped, newline flattened
    assert "a|b" not in md        # raw pipe gone from the name cell


# ---------------------------------------------------------------- empty + rc


def test_pin12_empty_input_laws():
    md, violations, out, rc = _rep([])
    assert rc == 2 and not out
    assert violations == [{"kind": "empty_input", "name": ""}]
    assert cno.parse_jsonl("") == []
    assert cno.parse_jsonl("  \n \n") == []


def test_pin13_cli_usage_and_bad_threshold_rc1():
    assert cno.main([]) == 1
    assert cno.main([str(EXAMPLE), "--threshold", "abc"]) == 1


# ---------------------------------------------------------------- superset


def test_pin14_corpus_superset_hundred_percent_law():
    _, _, out, rc = _rep(_one("a b c", "a b c d e"))
    assert rc == 0
    ov = out[0]["overlaps"]
    assert ov["1"]["pct"] == 100.0 and ov["2"]["pct"] == 100.0
    assert ov["3"]["pct"] == 100.0
    assert out[0]["max_overlap_pct"] == 100.0
    assert out[0]["verdict"] == "contaminated"


# ---------------------------------------------------------------- inline CLI


def test_pin15_inline_jsonl_and_example_verdicts():
    inline = '{"name": "q", "prompt": "alpha beta", "corpus": "alpha beta gamma"}'
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cno.main([inline])
    assert rc == 0
    assert "contaminated" in buf.getvalue()
    # example file verdicts: rec1 quad-match contaminated, rec2 (n,gram)+
    # (contamination,detection) = 20% contaminated, rec3 no bigram -> clean
    buf2 = io.StringIO()
    with contextlib.redirect_stdout(buf2):
        assert cno.main([str(EXAMPLE), "--json"]) == 0
    doc = json.loads(buf2.getvalue())
    verdicts = {r["name"]: r["verdict"] for r in doc["records"]}
    assert verdicts["math-word-problem-01"] == "contaminated"
    assert verdicts["summarize-quote-02"] == "contaminated"
    assert verdicts["code-debug-03"] == "clean"
    assert doc["records"][1]["overlaps"]["2"]["pct"] == pytest.approx(20.0)
