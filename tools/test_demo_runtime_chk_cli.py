import json
import subprocess
import sys
from pathlib import Path

from tools.demo_runtime_chk_cli import InputError, audit_demos, main, validate_schema

ROOT = Path(__file__).resolve().parent.parent
CLI = Path(__file__).with_name("demo_runtime_chk_cli.py")
SAMPLE = {"metrics": [{"label": "accuracy", "value": 94.2, "unit": "%",
                       "source": "eval/run-2026-12.json"}]}
SCHEMA = {"type": "object", "required": ["schema", "n"],
          "properties": {"schema": {"type": "string"}, "n": {"type": "integer"},
                         "metrics": {"type": "array", "items": {"type": "object",
                         "required": ["label", "display"]}}}}


def _demo(**overrides):
    demo = {"id": "score-badge-demo", "script": "tools/score_badge_svg_cli.py",
            "args": ["--json"], "input_via": "stdin", "sample_input": SAMPLE,
            "expected_exit": 0, "expected_schema": SCHEMA}
    demo.update(overrides)
    return demo


def test_audit_passes_real_demo():
    rows, summary = audit_demos({"demos": [_demo()]}, root=ROOT)
    assert summary == {"schema": "l3-portfolio/demo-runtime/v1", "demos": 1,
                       "pass": 1, "fail": 0}, rows
    assert rows[0]["ok"] and rows[0]["issues"] == []


def test_audit_file_input_and_flag_drift():
    rows, _ = audit_demos([_demo(input_via="file", args=["--json", "{input}"])], root=ROOT)
    assert rows[0]["ok"], rows
    rows, _ = audit_demos([_demo(args=["--json", "--no-such-flag"])], root=ROOT)
    assert not rows[0]["ok"] and any("--no-such-flag" in i for i in rows[0]["issues"])


def test_audit_schema_and_exit_mismatch():
    rows, _ = audit_demos([_demo(expected_schema={"type": "object",
                                                  "required": ["missing_key"]})], root=ROOT)
    assert not rows[0]["ok"] and any("missing_key" in i for i in rows[0]["issues"])
    rows, _ = audit_demos([_demo(expected_exit=1)], root=ROOT)
    assert not rows[0]["ok"] and any("rc=0, expected 1" in i for i in rows[0]["issues"])
    rows, _ = audit_demos([_demo(script="tools/nope_cli.py")], root=ROOT)
    assert not rows[0]["ok"] and any("missing" in i for i in rows[0]["issues"])


def test_validation():
    for bad in ([], {"demos": []}, [_demo(id="L2 demo")], [_demo(script="x.txt")],
                [_demo(input_via="pipe")], [_demo(expected_schema={"required": []})]):
        try:
            audit_demos(bad, root=ROOT)
            raise AssertionError(f"expected InputError for {bad!r}")
        except InputError:
            pass


def test_validate_schema_subset():
    assert validate_schema({"n": 2}, {"type": "object", "required": ["n"],
                                      "properties": {"n": {"type": "integer",
                                                           "minimum": 1}}}) == []
    assert validate_schema({"n": True}, {"type": "object",
                                         "properties": {"n": {"type": "integer"}}})
    assert validate_schema([1, "x"], {"type": "array",
                                      "items": {"type": "integer"}})
    assert validate_schema("red", {"type": "string", "enum": ["blue"]})
    assert validate_schema(5, {"type": "number", "maximum": 3})


def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "demos.json"
    src.write_text(json.dumps({"demos": [_demo()]}))
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["pass"] == 1
    out = tmp_path / "report.json"
    assert main([str(src), "--out", str(out)]) == 0
    assert json.loads(out.read_text())["schema"] == "l3-portfolio/demo-runtime/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]",
                       capture_output=True, text=True)
    assert r.returncode == 2
