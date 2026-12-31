#!/usr/bin/env python3
"""17 pins for tools/cua_click_target_overlap_detector.py (wave 234).

Coverage: census + verdict law, overlap pair order + canonicalisation,
edge-touch no-overlap law, IoU/coverage goldens, containment law,
undersize boundary (== min_size passes) + id-asc sort law, inline
exemption, --min-size AAA knob, non-interactive exclusion, node-order
irrelevance (determinism), error taxonomy (bad_json, bad_viewport,
bad_nodes, bad_record, missing_id, duplicate_id, bad_bbox, bad_inline,
empty_nodes, bad_min_size), envelope + markdown_sha256 + schema footer,
MD escaping + _none_ empty-section law, rc law (0/3/4/2), --json/--out
laws, stdlib-only scan.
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
import cua_click_target_overlap_detector as ctod  # noqa: E402

EXAMPLE = (HERE / "cua_click_target_overlap_detector_example.json").read_text()

CLEAN = json.dumps({
    "viewport": {"width": 800, "height": 600},
    "nodes": [
        {"id": "c1", "role": "button", "name": "OK", "bbox": [10, 10, 74, 54]},
        {"id": "c2", "role": "link", "name": "Docs", "bbox": [100, 10, 300, 54]},
    ],
})


def _nodes(**over):
    base = {"id": "x1", "role": "button", "name": "X",
            "bbox": [0, 0, 40, 40]}
    base.update(over)
    return {"viewport": {"width": 640, "height": 480}, "nodes": [base]}


def test_example_census_verdict_and_pair_order():
    env, _md = ctod.run(EXAMPLE)
    assert env["schema"] == "l3-portfolio/cua-click-target-overlap-detector/v1"
    assert env["verdict"] == "FAIL"
    assert env["min_size"] == 24
    assert env["census"] == {"nodes": 11, "interactive": 10,
                             "overlapping_pairs": 2, "undersized": 2,
                             "inline_exempt": 1}
    # Order law: overlap_px desc -> contained pair (3000) before partial (960).
    assert [(r["id_a"], r["id_b"]) for r in env["overlaps"]] == \
        [("e03", "e04"), ("e01", "e02")]
    # Undersized order law: id asc (e04 h=15 shortfall 9 before e07).
    assert env["undersized"] == [
        {"id": "e04", "role": "link", "name": "Docs deep", "w": 200,
         "h": 15, "shortfall": 9},
        {"id": "e07", "role": "button", "name": "Icon button", "w": 16,
         "h": 16, "shortfall": 8}]


def test_edge_touch_is_not_overlap():
    env, _md = ctod.run(EXAMPLE)
    ids = {(r["id_a"], r["id_b"]) for r in env["overlaps"]}
    assert ("e05", "e06") not in ids  # x-touching, zero-area intersection


def test_iou_coverage_goldens():
    env, _md = ctod.run(EXAMPLE)
    r = next(r for r in env["overlaps"] if r["id_a"] == "e01")
    # inter 40x24=960; areas 5280 each; union 9600 -> iou exactly 0.1
    assert r["overlap_px"] == 960
    assert r["iou"] == 0.1
    assert r["coverage"] == 0.182  # 960/5280 rounded 3
    assert r["contained"] is False


def test_containment_law():
    env, _md = ctod.run(EXAMPLE)
    r = next(r for r in env["overlaps"] if r["id_a"] == "e03")
    assert r["contained"] is True
    assert r["overlap_px"] == 3000
    assert r["iou"] == 0.417  # 3000/7200
    assert r["coverage"] == 1.0


def test_pair_canonicalisation_and_node_order_irrelevance():
    payload = json.loads(EXAMPLE)
    shuffled = json.loads(EXAMPLE)
    shuffled["nodes"] = list(reversed(payload["nodes"]))
    env_a, md_a = ctod.run(EXAMPLE)
    env_b, md_b = ctod.run(shuffled)
    assert env_a["overlaps"] == env_b["overlaps"]
    assert env_a["undersized"] == env_b["undersized"]
    assert md_a == md_b
    # canonical (id_a, id_b) is lexicographic even when input order flips
    for r in env_a["overlaps"]:
        assert r["id_a"] < r["id_b"]


def test_undersize_boundary_and_sort_law():
    payload = {"viewport": {"width": 640, "height": 480}, "nodes": [
        {"id": "b2", "role": "button", "name": "23", "bbox": [0, 0, 50, 23]},
        {"id": "b1", "role": "button", "name": "24", "bbox": [0, 100, 50, 124]},
        {"id": "b3", "role": "button", "name": "10", "bbox": [0, 200, 10, 300]},
    ]}
    env, _md = ctod.run(payload)
    # == 24 passes (b1); 23 and 10 fail; rows sorted id asc, not bbox order
    assert [r["id"] for r in env["undersized"]] == ["b2", "b3"]
    assert env["undersized"][0]["shortfall"] == 1
    assert env["undersized"][1]["shortfall"] == 14


def test_inline_exemption_law():
    env, _md = ctod.run(EXAMPLE)
    assert env["census"]["inline_exempt"] == 1
    assert all(r["id"] != "e08" for r in env["undersized"])
    # inline=false behaves as non-exempt
    payload = _nodes(bbox=[0, 0, 60, 18], inline=False)
    env2, _ = ctod.run(payload)
    assert env2["census"]["inline_exempt"] == 0
    assert [r["id"] for r in env2["undersized"]] == ["x1"]


def test_min_size_aaa_knob():
    env, _md = ctod.run(EXAMPLE, min_size=44)
    assert env["min_size"] == 44
    # e01/e02 min side == 44 -> pass; e03,e04,e05,e06,e07,e09,e10 fail
    assert [r["id"] for r in env["undersized"]] == \
        ["e03", "e04", "e05", "e06", "e07", "e09", "e10"]
    assert env["undersized"][0]["shortfall"] == 20  # e03 h=24
    assert env["census"]["inline_exempt"] == 1  # e08 still exempt


def test_non_interactive_exclusion():
    env, _md = ctod.run(EXAMPLE)
    assert env["census"]["nodes"] == 11
    assert env["census"]["interactive"] == 10  # e11 role=text excluded
    assert all(r["id"] != "e11" for r in env["undersized"])
    assert all("e11" not in (r["id_a"], r["id_b"]) for r in env["overlaps"])


def test_verdict_pass_and_rc_law():
    env, _md = ctod.run(CLEAN)
    assert env["verdict"] == "PASS"
    assert env["census"]["overlapping_pairs"] == 0
    assert env["census"]["undersized"] == 0
    rc_pass = ctod.main([str(_write(CLEAN, "clean.json")), "--json"])
    assert rc_pass == 0
    rc_fail = ctod.main([str(_write(EXAMPLE, "ex.json"))])
    assert rc_fail == 3
    rc_gate = ctod.main([str(_write(EXAMPLE, "ex.json")),
                         "--fail-on-verdict"])
    assert rc_gate == 4
    rc_bad = ctod.main([str(_write("{oops", "bad.json"))])
    assert rc_bad == 2


def test_error_taxonomy_parse():
    def code(payload):
        try:
            ctod.run(payload)
        except ctod.CtodError as e:
            return e.code
        raise AssertionError("no error for %r" % (payload,))

    assert code("{oops") == "bad_json"
    assert code({"viewport": {"width": 0, "height": 10}, "nodes": []}) \
        == "bad_viewport"
    assert code({"viewport": {"width": 10, "height": 10},
                 "nodes": {}}) == "bad_nodes"
    assert code({"viewport": {"width": 10, "height": 10},
                 "nodes": ["x"]}) == "bad_record"
    assert code(_nodes(id="")) == "missing_id"
    assert code({"viewport": {"width": 10, "height": 10}, "nodes": [
        _nodes()["nodes"][0], _nodes()["nodes"][0]]}) == "duplicate_id"


def test_error_taxonomy_bbox_and_inline():
    def code(payload):
        try:
            ctod.run(payload)
        except ctod.CtodError as e:
            return e.code
        raise AssertionError("no error for %r" % (payload,))

    assert code(_nodes(bbox=[10, 0, 10, 40])) == "bad_bbox"  # x0 >= x1
    assert code(_nodes(bbox=[0, 0, 40.5, 40])) == "bad_bbox"  # float
    assert code(_nodes(bbox=[0, 0, True, 40])) == "bad_bbox"  # bool
    assert code(_nodes(inline="yes")) == "bad_inline"
    assert code({"viewport": {"width": 10, "height": 10},
                 "nodes": []}) == "empty_nodes"
    # (extra top-level keys are ignored; min_size is validated in run())
    try:
        ctod.run(CLEAN, min_size=0)
        raise AssertionError("no bad_min_size")
    except ctod.CtodError as e:
        assert e.code == "bad_min_size"


def test_envelope_sha_and_schema_footer():
    env, md = ctod.run(EXAMPLE)
    assert env["markdown_sha256"] == \
        hashlib.sha256(md.encode("utf-8")).hexdigest()
    assert "schema %s" % ctod.SCHEMA in md
    assert md.startswith("# CUA click-target overlap detector")
    assert "verdict **FAIL**" in md


def test_md_escaping_and_empty_section_law():
    payload = {"viewport": {"width": 640, "height": 480}, "nodes": [
        {"id": "a|1", "role": "button", "name": "<b> & |pipe</b>",
         "bbox": [0, 0, 30, 10]},  # undersized -> renders in table
    ]}
    _env, md = ctod.run(payload)
    assert "a&#124;1" in md          # pipe escaped in table cell
    assert "&lt;b&gt; &amp; &#124;pipe&lt;/b&gt;" in md  # name cell escaped
    env_clean, md_clean = ctod.run(CLEAN)
    assert "_none_" in md_clean      # both empty sections render _none_
    assert md_clean.count("_none_") == 2


def test_json_and_out_cli_laws():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        src = pathlib.Path(d) / "in.json"
        src.write_text(EXAMPLE)
        out = pathlib.Path(d) / "report.md"
        rc = ctod.main([str(src), "--out", str(out), "--json",
                        "--title", "T&<t>", "--min-size", "44"])
        assert rc == 3
        text = out.read_text()
        assert text.startswith("# T&amp;&lt;t&gt;")
        env = json.loads(subprocess.run(
            [sys.executable, str(HERE / "cua_click_target_overlap_detector.py"),
             str(src), "--json"], capture_output=True, text=True).stdout)
        assert env["min_size"] == 24  # CLI default, not the --out run's 44


def test_missing_input_rc2():
    rc = ctod.main(["/nonexistent/nope.json"])
    assert rc == 2


_TMPDIR = pathlib.Path(tempfile.mkdtemp(prefix="ctod_pins_"))


def _write(text, name):
    p = _TMPDIR / name
    p.write_text(text)
    return p


def test_stdlib_only_scan():
    tree = ast.parse((HERE / "cua_click_target_overlap_detector.py")
                     .read_text())
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mods.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    allowed = {"argparse", "hashlib", "json", "sys", "__future__"}
    assert mods <= allowed, mods - allowed


SCHEMA = ctod.SCHEMA


def main():
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok", t.__name__)
    print("%d passed" % len(tests))
    return 0


if __name__ == "__main__":
    sys.exit(main())