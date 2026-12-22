"""Targeted unit tests for screenshot_diff_region_digest.py (wave 232).

17 pins over the region-digest laws: census/aggregation re-derivation,
area ranking + tie law, IoU pair ordering + boundary law (>= 0.5 -> FAIL),
row-order irrelevance, share/changed_ratio %.3f math, envelope + sha256
determinism, title law, verdict + rc gate laws, CLI stdout laws,
stdlib-only import scan.
"""
from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import screenshot_diff_region_digest as sdrd  # noqa: E402

CLI = HERE / "screenshot_diff_region_digest.py"
EXAMPLE = HERE / "screenshot_diff_regions_example.json"

RANKED_IDS = ["r02", "r03", "r04", "r05", "r01", "r06", "r08", "r07"]
PAIRS = [("r04", "r05", "0.898", 150800),
         ("r06", "r08", "0.094", 12000),
         ("r05", "r07", "0.085", 12800),
         ("r04", "r07", "0.076", 12800)]


def load_example():
    return EXAMPLE.read_text(encoding="utf-8")


def _code(payload):
    text = payload if isinstance(payload, str) else json.dumps(payload)
    try:
        sdrd.run(text)
    except sdrd.SdrdError as e:
        return e.code
    return None


def _j(regions, cw=1280, ch=720):
    return json.dumps({"canvas": {"width": cw, "height": ch},
                       "regions": regions})


def _reg(rid, bbox, cpx=0, label="x"):
    return {"region_id": rid, "label": label, "bbox": bbox,
            "changed_px": cpx}


def _example():
    env, md = sdrd.run(load_example())
    return env, md


def test_example_census_and_verdict():
    env, md = _example()
    assert env["census"] == {
        "regions": 8, "canvas_width": 1280, "canvas_height": 720,
        "overlapping_pairs": 4, "duplicate_pairs": 1,
        "total_changed_px": 17160}
    assert env["verdict"] == "FAIL"
    assert env["schema"] == sdrd.SCHEMA
    assert "census: regions 8" in md and "verdict **FAIL**" in md
    assert md.splitlines()[-1] == "schema %s · 8 regions" % sdrd.SCHEMA


def test_ranked_order_and_tie_law():
    env, md = _example()
    ids = [r["region_id"] for r in env["regions"]]
    assert ids == RANKED_IDS
    areas = [r["area"] for r in env["regions"]]
    assert areas == sorted(areas, reverse=True)
    # tie law: equal areas (r02/r03, r01/r06) ordered by region_id asc
    assert ids.index("r02") < ids.index("r03")
    assert ids.index("r01") < ids.index("r06")
    rows = [line for line in md.splitlines()
            if line.startswith("| ")
            and line.split("|")[1].strip().isdigit()]
    assert [line.split("|")[2].strip() for line in rows] == RANKED_IDS


def test_pair_order_and_iou_strings():
    env, md = _example()
    got = [(p["region_a"], p["region_b"], "%.3f" % p["iou"],
            p["intersection_px"]) for p in env["pairs"]]
    assert got == PAIRS
    rows = [line for line in md.splitlines() if line.startswith("| r0")]
    parsed = [tuple(c.strip() for c in line.strip("|").split("|"))
              for line in rows[:4]]
    assert parsed == [(a, b, iou, str(n)) for a, b, iou, n in PAIRS]


def test_shuffled_input_identity():
    payload = json.loads(load_example())
    payload["regions"] = list(reversed(payload["regions"]))
    env1, md1 = _example()
    env2, md2 = sdrd.run(json.dumps(payload))
    assert md1 == md2
    assert env1 == env2


def test_share_and_changed_ratio_math():
    env, md = _example()
    by_id = {r["region_id"]: r for r in env["regions"]}
    canvas = 1280 * 720
    assert by_id["r04"]["share"] == round(168000 / canvas, 3)
    assert by_id["r04"]["changed_ratio"] == round(9600 / 168000, 3)
    assert by_id["r07"]["share"] == round(12800 / canvas, 3)
    assert by_id["r03"]["changed_ratio"] == 0.0
    row = [line for line in md.splitlines()
           if line.startswith("| 1 | r02 ")][0]
    assert "%.3f" % (172800 / canvas) in row
    assert "%.3f" % (1800 / 172800) in row


def test_iou_exact_case():
    env, md = sdrd.run(
        _j([_reg("a", [0, 0, 10, 10]), _reg("b", [5, 5, 15, 15])],
           cw=20, ch=20))
    p = env["pairs"][0]
    assert (p["region_a"], p["region_b"]) == ("a", "b")
    assert p["iou"] == round(25 / 175, 3)
    assert p["intersection_px"] == 25
    assert "| a | b | %.3f | 25 |" % (25 / 175) in md
    assert env["verdict"] == "PASS"


def test_duplicate_boundary_law():
    # IoU exactly 0.5 -> FAIL (>= law)
    env, md = sdrd.run(
        _j([_reg("a", [0, 0, 10, 10]), _reg("b", [0, 0, 20, 10])],
           cw=20, ch=10))
    assert env["pairs"][0]["iou"] == 0.5
    assert env["verdict"] == "FAIL"
    assert env["findings"] == [{"region_a": "a", "region_b": "b",
                                "iou": 0.5}]
    assert "| a | b | 0.500 |" in md


def test_just_below_boundary_passes():
    env, md = sdrd.run(
        _j([_reg("a", [0, 0, 10, 10]), _reg("b", [0, 0, 21, 10])],
           cw=21, ch=10))
    assert env["pairs"][0]["iou"] == round(100 / 210, 3)
    assert env["verdict"] == "PASS"
    assert env["findings"] == []
    assert "_No near-duplicate pairs" in md


def test_disjoint_regions_no_pairs():
    env, md = sdrd.run(
        _j([_reg("a", [0, 0, 10, 10]), _reg("b", [50, 50, 60, 60])],
           cw=100, ch=100))
    assert env["census"]["overlapping_pairs"] == 0
    assert env["pairs"] == []
    assert "_No overlapping region pairs" in md
    assert env["verdict"] == "PASS"


def test_bad_bbox_law():
    base = {"canvas": {"width": 10, "height": 10}}
    assert _code({**base, "regions": [_reg("a", [0, 0, 11, 5])]}) \
        == "bad_bbox"
    assert _code({**base, "regions": [_reg("a", [5, 0, 5, 5])]}) \
        == "bad_bbox"
    assert _code({**base, "regions": [_reg("a", [0, 0, 10, "5"])]}) \
        == "bad_bbox"


def test_duplicate_region_id():
    payload = _j([_reg("a", [0, 0, 5, 5]), _reg("a", [5, 5, 9, 9])])
    assert _code(payload) == "duplicate_region_id"


def test_shape_errors():
    base = {"canvas": {"width": 10, "height": 10}}
    assert _code({**base, "regions": []}) == "empty_regions"
    assert _code(dict(base)) == "bad_regions"
    assert _code("not json") == "bad_json"
    assert _code({"canvas": {"width": 0, "height": 10},
                  "regions": [_reg("a", [0, 0, 5, 5])]}) == "bad_canvas"
    assert _code({**base, "regions": [{"region_id": "a"}]}) \
        == "bad_region_keys"
    assert _code({**base, "regions": [_reg("", [0, 0, 5, 5])]}) \
        == "bad_region_id"


def test_bad_changed_px():
    base = {"canvas": {"width": 10, "height": 10}}
    assert _code({**base, "regions": [_reg("a", [0, 0, 5, 5], -1)]}) \
        == "bad_changed_px"
    assert _code({**base, "regions": [_reg("a", [0, 0, 5, 5], 26)]}) \
        == "bad_changed_px"
    assert _code({**base, "regions": [_reg("a", [0, 0, 5, 5], 3.5)]}) \
        == "bad_changed_px"
    assert _code({**base, "regions": [_reg("a", [0, 0, 5, 5], "9")]}) \
        == "bad_changed_px"
    # boundary: changed_px == area is legal
    env, _ = sdrd.run(_j([_reg("a", [0, 0, 5, 5], 25)]))
    assert env["census"]["total_changed_px"] == 25


def test_envelope_laws_and_title():
    env, md = _example()
    assert set(env.keys()) == {
        "schema", "title", "census", "regions", "pairs", "findings",
        "verdict", "markdown_sha256"}
    assert env["markdown_sha256"] == hashlib.sha256(
        md.encode("utf-8")).hexdigest()
    assert env["title"] == "Checkout page visual regression — regions"
    env2, md2 = sdrd.run(load_example(), title="Override T")
    assert env2["title"] == "Override T"
    assert md2.startswith("# Override T\n")
    assert env2["markdown_sha256"] != env["markdown_sha256"]


def test_cli_rc_laws(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                       capture_output=True, text=True)
    assert r.returncode == 3
    r4 = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--fail-on-verdict"],
        capture_output=True, text=True)
    assert r4.returncode == 4 and r4.stdout == r.stdout
    ok = tmp_path / "pass.json"
    ok.write_text(_j([_reg("solo", [0, 0, 100, 100], 50)]),
                  encoding="utf-8")
    r0 = subprocess.run([sys.executable, str(CLI), str(ok)],
                        capture_output=True, text=True)
    assert r0.returncode == 0
    r0b = subprocess.run(
        [sys.executable, str(CLI), str(ok), "--fail-on-verdict"],
        capture_output=True, text=True)
    assert r0b.returncode == 0 and r0b.stdout == r0.stdout
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    rb = subprocess.run([sys.executable, str(CLI), str(bad)],
                        capture_output=True, text=True)
    assert rb.returncode == 2 and "bad_json" in rb.stderr


def test_cli_stdout_and_out_laws(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                       capture_output=True, text=True)
    assert r.stdout.startswith("# ")
    assert "sdrd:" not in r.stdout
    out = tmp_path / "digest.md"
    r2 = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--out", str(out)],
        capture_output=True, text=True)
    assert r2.stdout == r.stdout
    assert out.read_text(encoding="utf-8") == r.stdout
    assert "wrote" in r2.stderr and "FAIL" in r2.stderr
    rj = subprocess.run([sys.executable, str(CLI), str(EXAMPLE), "--json"],
                        capture_output=True, text=True)
    env = json.loads(rj.stdout)
    assert env["verdict"] == "FAIL" and "markdown_sha256" in env
    rjo = subprocess.run(
        [sys.executable, str(CLI), str(EXAMPLE), "--json", "--out",
         str(tmp_path / "d2.md")], capture_output=True, text=True)
    assert json.loads(rjo.stdout) == env
    assert (tmp_path / "d2.md").read_text(encoding="utf-8") == r.stdout
    # determinism: envelope sha is the sha of the emitted markdown
    assert hashlib.sha256(r.stdout.encode("utf-8")).hexdigest() \
        == env["markdown_sha256"]


def test_stdlib_only_imports():
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    stdlib = {"__future__", "argparse", "hashlib", "itertools", "json",
              "sys", "collections"}
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(n.name.split(".")[0] for n in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    assert mods <= stdlib, mods - stdlib
