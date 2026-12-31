"""Targeted unit tests for eval_trace_redaction_verifier.py (wave 215).

Laws pinned: RECORD / FAMILY / VERDICT / REMEDIATION / CENSUS. Determinism is
LIVE-proven via two subprocess runs compared byte-for-byte.
"""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import eval_trace_redaction_verifier as etv  # noqa: E402

CLI = HERE / "eval_trace_redaction_verifier.py"
EXAMPLE = HERE / "redaction_verifier_example.json"


def load_example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _rec(rid, span, text):
    return {"id": rid, "span_type": span, "text": text}


def _doc(records, title="t"):
    return {"title": title, "records": records}


def _rc(doc):
    try:
        etv.run(doc)
        return None
    except etv.EtvError as exc:
        return exc.code


# ------------------------------------------------------------ census laws


def test_example_census():
    env, _ = etv.run(load_example())
    assert env["census"] == {
        "records": 9,
        "clean": 4,
        "leaked": 5,
        "families": {"email": 3, "token": 2, "key": 1},
    }
    verdicts = {r["id"]: r["verdict"] for r in env["records"]}
    assert verdicts == {
        "r1": "clean", "r2": "leaked", "r3": "clean", "r4": "leaked",
        "r5": "leaked", "r6": "clean", "r7": "leaked", "r8": "clean",
        "r9": "leaked",
    }


def test_summary_line_exact():
    _, md = etv.run(load_example())
    assert "- records: 9 · clean: 4 · leaked: 5 · family leak totals: email 3, token 2, key 1" in md


def test_record_census_table_row():
    _, md = etv.run(load_example())
    assert "| r1 | system | clean | 0 |" in md
    assert "| r4 | tool_output | leaked | 2 |" in md


# ------------------------------------------------------------ remediation law


def test_remediation_line_format_exact():
    env, _ = etv.run(_doc([_rec("x1", "user", "ping a@b.io")]))
    assert env["remediation"] == ["- [x1] span=user family=email match='a@b.io' at=5 -> <email>"]


def test_multi_family_offsets_and_order():
    env, _ = etv.run(_doc([_rec("x1", "tool_output", "x sk-12345678 y tok_zzz999")]))
    rec = env["records"][0]
    assert rec["verdict"] == "leaked"
    assert [(m["family"], m["start"]) for m in rec["matches"]] == [("key", 2), ("token", 16)]
    assert env["remediation"] == [
        "- [x1] span=tool_output family=key match='sk-12345678' at=2 -> <key>",
        "- [x1] span=tool_output family=token match='tok_zzz999' at=16 -> <token>",
    ]


def test_family_order_interleaved_offsets():
    env, _ = etv.run(_doc([_rec("x1", "user", "a@b.io sk-12345678 tok_zzz999")]))
    assert [(m["family"], m["start"]) for m in env["records"][0]["matches"]] == [
        ("email", 0), ("key", 7), ("token", 19),
    ]


def test_remediation_document_order():
    env, _ = etv.run(load_example())
    ids = [line.split("]")[0][3:] for line in env["remediation"]]
    assert ids == ["r2", "r4", "r4", "r5", "r7", "r9"]


def test_clean_all_none_line():
    _, md = etv.run(_doc([_rec("x1", "user", "all clean"), _rec("x2", "system", "also clean")]))
    assert "_none — every record is clean_" in md


# ------------------------------------------------------------ verdict law


def test_verdict_independence_shuffled():
    doc = load_example()
    env_a, _ = etv.run(doc)
    shuffled = copy.deepcopy(doc)
    shuffled["records"] = list(reversed(doc["records"]))
    env_b, _ = etv.run(shuffled)
    by_id = lambda env: {r["id"]: (r["verdict"], r["matches"]) for r in env["records"]}
    assert by_id(env_a) == by_id(env_b)
    assert sorted(env_a["remediation"]) == sorted(env_b["remediation"])


def test_multi_family_record_counts_both_families():
    env, _ = etv.run(load_example())
    r4 = next(r for r in env["records"] if r["id"] == "r4")
    assert len(r4["matches"]) == 2
    assert {m["family"] for m in r4["matches"]} == {"token", "key"}
    assert env["census"]["families"]["token"] == 2  # r4 + r7
    assert env["census"]["families"]["key"] == 1  # r4 only


# ------------------------------------------------------------ record law


def test_validation_codes():
    assert _rc(_doc([])) == "bad_records"
    assert _rc({"title": "t"}) == "bad_records"
    assert _rc(_doc(["not-a-dict"])) == "bad_record_id"
    assert _rc(_doc([{"span_type": "user", "text": "x"}])) == "bad_record_id"
    assert _rc(_doc([_rec("a", "user", "x"), _rec("a", "user", "y")])) == "dup_record_id"
    assert _rc(_doc([_rec("a", "manager", "x")])) == "bad_span_type"
    assert _rc(_doc([{"id": "a", "span_type": "user"}])) == "bad_text"
    assert _rc({"records": [_rec("a", "user", "x")]}) == "bad_title"
    assert _rc(["nope"]) == "bad_schema"


def test_all_span_types_valid():
    recs = [_rec(f"s{i}", st, "clean text") for i, st in enumerate(etv.SPAN_TYPES)]
    env, _ = etv.run(_doc(recs))
    assert env["census"]["clean"] == 4 and env["census"]["leaked"] == 0


def test_envelope_sha_matches_markdown():
    env, md = etv.run(load_example())
    assert env["markdown_sha256"] == hashlib.sha256(md.encode("utf-8")).hexdigest()
    assert env["schema"] == "l3-portfolio/eval-trace-redaction-verifier/v1"


# ------------------------------------------------------------ CLI laws


def test_cli_determinism_subprocess():
    proc1 = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)], capture_output=True, text=True)
    proc2 = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)], capture_output=True, text=True)
    assert proc1.returncode == 0 and proc2.returncode == 0
    assert proc1.stdout == proc2.stdout and proc1.stdout.startswith("# Eval Trace Redaction Verifier")


def test_cli_out_json_quiet(tmp_path):
    out = tmp_path / "report.md"
    proc = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--out", str(out), "--json"],
        capture_output=True, text=True,
    )
    assert proc.returncode == 0
    assert out.exists() and out.read_text(encoding="utf-8").startswith("# Eval Trace")
    env = json.loads(proc.stdout)
    assert env["census"]["leaked"] == 5
    assert "etv: wrote" in proc.stderr
    proc_q = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--quiet"], capture_output=True, text=True
    )
    assert proc_q.stdout == "" and proc_q.stderr == ""


def test_cli_bad_input_rc3(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), str(bad)], capture_output=True, text=True)
    assert proc.returncode == 3 and "etv: bad_input" in proc.stderr
    bad2 = tmp_path / "bad2.json"
    bad2.write_text(json.dumps({"title": "t", "records": []}), encoding="utf-8")
    proc2 = subprocess.run([sys.executable, str(CLI), str(bad2)], capture_output=True, text=True)
    assert proc2.returncode == 3 and "etv: bad_records" in proc2.stderr