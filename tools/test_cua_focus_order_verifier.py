#!/usr/bin/env python3
"""17 pins for tools/cua_focus_order_verifier.py (wave 235).

Law pins (both pytest and __main__ runners):
  1  example fixture census + FAIL verdict + trap/skip rows
  2  trap-law fields: trap flag, escaped-cycle flag, cycle vs trap census
  3  no-repeat tab order -> zero cycles
  4  single-node cycle law: [a,a] traps; escape hatch clears it
  5  heading-skip law: jump flagged, consecutive clean, descent clean,
     1->6 skips [2,3,4,5]
  6  skip rows keep document order across interleaved descents
  7  determinism: identical input -> identical envelope and MD bytes
  8  rc laws: 3 FAIL / 0 PASS / 4 --fail-on-verdict / 2 bad json + io
  9  --json envelope markdown_sha256 == sha256 of --out file bytes
 10  --out mirror: file bytes == stdout MD (no --json)
 11  --title overrides the first MD line
 12  parse violation codes (14 distinct codes)
 13  stdlib-only import scan (ast)
 14  unreached focusable is census-only, never a verdict factor
 15  overlapping-cycle semantics: [a,b,a,b] -> cycles (0,2) and (1,3)
 16  MD escapes pipes, ampersands and angle brackets in the title
 17  schema footer stamp line
"""
from __future__ import annotations

import ast
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cua_focus_order_verifier as fov  # noqa: E402

EXAMPLE = (HERE / "cua_focus_order_verifier_example.json").read_text()
TOOL = HERE / "cua_focus_order_verifier.py"

_TMPDIR = pathlib.Path(tempfile.mkdtemp(prefix="fov_pins_"))

PASS_DOC = json.dumps({"document": {
    "nodes": [
        {"id": "h1", "role": "heading", "name": "A", "level": 1},
        {"id": "h2", "role": "heading", "name": "B", "level": 2},
        {"id": "b1", "role": "button", "name": "Go", "focusable": True},
    ],
    "tab_order": ["b1"],
}})


def _write(text, name):
    p = _TMPDIR / name
    p.write_text(text)
    return p


def _cli(*args):
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True)


def _code(payload):
    try:
        fov.run(payload)
    except fov.FovError as e:
        return e.code
    return None


def _doc(nodes, tab):
    return json.dumps({"document": {"nodes": nodes, "tab_order": list(tab)}})


def _heads(levels):
    nodes = [{"id": "h%d" % i, "role": "heading", "name": "H", "level": lv}
             for i, lv in enumerate(levels)]
    nodes.append({"id": "b1", "role": "button", "name": "Go",
                  "focusable": True})
    return fov.run(_doc(nodes, ["b1"]))


def test_example_census_and_verdict():
    env, md = fov.run(EXAMPLE)
    assert env["census"] == {
        "nodes": 10, "headings": 4, "focusable": 6, "tab_stops": 7,
        "unique_tab_stops": 5, "cycles": 2, "traps": 1, "heading_skips": 1,
        "unreached_focusable": 1, "escape_hatches": 1}, env["census"]
    assert env["verdict"] == "FAIL"
    t = env["traps"][0]
    assert (t["start_pos"], t["end_pos"], t["length"]) == (0, 3, 4)
    assert t["ids"] == ["n05", "n06", "n08", "n05"]
    s = env["heading_skips"][0]
    assert (s["from_id"], s["from_level"]) == ("hd02", 2)
    assert (s["to_id"], s["to_level"]) == ("hd03", 4)
    assert s["skipped_levels"] == [3]
    assert md.startswith("# CUA focus-order path verifier\n")


def test_trap_law_fields():
    env, _ = fov.run(EXAMPLE)
    assert env["traps"][0]["trap"] is True
    assert env["traps"][0]["escaped"] is False
    assert env["cycles"][1]["trap"] is False
    assert env["cycles"][1]["escaped"] is True
    assert env["cycles"][1]["ids"] == ["n06", "n08", "n05", "n04", "n07",
                                       "n06"]
    assert env["census"]["cycles"] == 2 and env["census"]["traps"] == 1


def test_no_repeat_no_cycle():
    doc = _doc([{"id": "a", "role": "button", "name": "A",
                 "focusable": True},
                {"id": "b", "role": "button", "name": "B",
                 "focusable": True}], ["a", "b"])
    env, _ = fov.run(doc)
    assert env["census"]["cycles"] == 0
    assert env["verdict"] == "PASS"

def test_single_node_cycle_law():
    a = {"id": "a", "role": "button", "name": "A", "focusable": True}
    env, _ = fov.run(_doc([a], ["a", "a"]))
    assert env["census"]["cycles"] == 1 and env["census"]["traps"] == 1
    assert env["traps"][0]["ids"] == ["a", "a"]
    assert env["verdict"] == "FAIL"
    a2 = dict(a, trap_escape=True)
    env2, _ = fov.run(_doc([a2], ["a", "a"]))
    assert env2["census"]["cycles"] == 1 and env2["census"]["traps"] == 0
    assert env2["verdict"] == "PASS"


def test_heading_skip_law():
    env, _ = _heads([1, 3])
    assert env["heading_skips"][0]["skipped_levels"] == [2]
    env, _ = _heads([1, 2, 3])
    assert env["heading_skips"] == []
    env, _ = _heads([3, 1])
    assert env["heading_skips"] == [] and env["verdict"] == "PASS"
    env, _ = _heads([1, 6])
    assert env["heading_skips"][0]["skipped_levels"] == [2, 3, 4, 5]


def test_heading_rows_document_order():
    env, _ = _heads([1, 4, 2, 5])
    rows = env["heading_skips"]
    assert len(rows) == 2
    assert (rows[0]["from_id"], rows[0]["to_id"]) == ("h0", "h1")
    assert rows[0]["skipped_levels"] == [2, 3]
    assert (rows[1]["from_id"], rows[1]["to_id"]) == ("h2", "h3")
    assert rows[1]["skipped_levels"] == [3, 4]


def test_determinism():
    env1, md1 = fov.run(EXAMPLE)
    env2, md2 = fov.run(EXAMPLE)
    assert env1 == env2 and md1 == md2


def test_rc_laws():
    assert _cli(str(HERE / "cua_focus_order_verifier_example.json")
                ).returncode == 3
    assert _cli(str(_write(PASS_DOC, "rc_pass.json"))).returncode == 0
    assert _cli(str(HERE / "cua_focus_order_verifier_example.json"),
                "--fail-on-verdict").returncode == 4
    assert _cli(str(_write("{not json", "rc_bad.json"))).returncode == 2
    assert _cli("/nonexistent/fov.json").returncode == 2


def test_envelope_sha_matches_out():
    out = _TMPDIR / "sha_report.md"
    r = _cli(str(HERE / "cua_focus_order_verifier_example.json"),
             "--out", str(out), "--json")
    env = json.loads(r.stdout)
    assert hashlib.sha256(out.read_bytes()).hexdigest() == \
        env["markdown_sha256"]


def test_out_flag_mirror():
    out = _TMPDIR / "mirror.md"
    r = _cli(str(HERE / "cua_focus_order_verifier_example.json"),
             "--out", str(out))
    assert r.stdout == out.read_text()


def test_title_override():
    r = _cli(str(HERE / "cua_focus_order_verifier_example.json"),
             "--title", "ZZ override")
    assert r.stdout.startswith("# ZZ override\n")


def test_parse_violation_codes():
    assert _code("{bad") == "bad_json"
    assert _code("[]") == "bad_record"
    assert _code('{"title": "x"}') == "bad_record"
    assert _code('{"document": {"nodes": {}}}') == "bad_nodes"
    assert _code(_doc([{}], [])) == "missing_id"
    assert _code(_doc([{"id": "a", "role": "b"},
                       {"id": "a", "role": "c"}], ["a"])) == "duplicate_id"
    assert _code(_doc([{"id": "a", "role": 5}], ["a"])) == "bad_role"
    assert _code(_doc([{"id": "a", "name": 5}], ["a"])) == "bad_name"
    assert _code(_doc([{"id": "a", "focusable": "yes"}], ["a"])) == \
        "bad_focusable"
    assert _code(_doc([{"id": "a", "trap_escape": "yes"}], ["a"])) == \
        "bad_escape"
    assert _code(_doc([{"id": "a", "role": "heading", "name": "H"}],
                      ["a"])) == "bad_level"
    assert _code(_doc([{"id": "a", "role": "heading", "level": 7}],
                      ["a"])) == "bad_level"
    assert _code(_doc([{"id": "a", "level": 0}], ["a"])) == "bad_level"
    assert _code('{"document": {"nodes": [{"id": "a"}], "tab_order": "ab"}}'
                 ) == "bad_tab_order"
    assert _code(_doc([{"id": "a"}], [5])) == "bad_tab_entry"
    assert _code(_doc([{"id": "a"}], ["nope"])) == "bad_tab_ref"
    assert _code('{"document": {"nodes": [], "tab_order": []}}') == \
        "empty_nodes"


def test_stdlib_only_imports():
    tree = ast.parse(TOOL.read_text())
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                mods.add(al.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    assert mods <= {"argparse", "hashlib", "json", "sys", "__future__"}, mods


def test_unreached_focusable_census_only():
    doc = json.loads(PASS_DOC)
    doc["document"]["nodes"].append(
        {"id": "b2", "role": "button", "name": "X", "focusable": True})
    env, _ = fov.run(json.dumps(doc))
    assert env["census"]["unreached_focusable"] == 1
    assert env["census"]["tab_stops"] == 1
    assert env["verdict"] == "PASS"


def test_overlapping_cycle_semantics():
    a = {"id": "a", "role": "button", "name": "A", "focusable": True}
    b = {"id": "b", "role": "button", "name": "B", "focusable": True}
    env, _ = fov.run(_doc([a, b], ["a", "b", "a", "b"]))
    cycles = env["cycles"]
    assert len(cycles) == 2
    assert (cycles[0]["start_pos"], cycles[0]["end_pos"]) == (0, 2)
    assert cycles[0]["ids"] == ["a", "b", "a"]
    assert (cycles[1]["start_pos"], cycles[1]["end_pos"]) == (1, 3)
    assert cycles[1]["ids"] == ["b", "a", "b"]
    assert env["census"]["traps"] == 2


def test_md_escapes_names():
    _, md = fov.run(EXAMPLE, title="A | B & C <x>")
    assert md.startswith("# A &#124; B &amp; C &lt;x&gt;\n")


def test_schema_footer():
    _, md = fov.run(EXAMPLE)
    lines = md.rstrip("\n").split("\n")
    assert lines[-1] == ("schema l3-portfolio/cua-focus-order-verifier/v1"
                         " \u00b7 10 node rows"), lines[-1]


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    failed = []
    for n, f in tests:
        try:
            f()
            print("ok", n)
        except Exception as e:  # noqa: BLE001
            failed.append(n)
            print("FAIL", n, repr(e))
    print("%d passed" % (len(tests) - len(failed)))
    sys.exit(1 if failed else 0)
