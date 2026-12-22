"""Pin suite for tools/bbox_overlay_compare.py — Wave 204
(wt4_cua_grounding_v2). 24 laws, first-pass-green target.

Sister-of-w201 axis: two prediction sets (A vs B) on the same frames —
per-object IoU delta + verdict census + frame-level regression verdicts.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "bbox_overlay_compare.py"
EXAMPLE = ROOT / "tools" / "bbox_overlay_compare_example.json"

_spec = importlib.util.spec_from_file_location("boc_tool", TOOL)
boc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(boc)

PY = sys.executable or "/usr/bin/python3"


def _tmp(d) -> Path:
    fd, name = tempfile.mkstemp(suffix=".json")
    with open(fd, "w") as fh:
        json.dump(d, fh)
    return Path(name)


def _raw_tmp(text: str) -> Path:
    fd, name = tempfile.mkstemp(suffix=".json")
    with open(fd, "w") as fh:
        fh.write(text)
    return Path(name)


def doc(**over):
    d = json.loads(EXAMPLE.read_text())
    d.update(over)
    return d


def run(*args):
    return subprocess.run([PY, str(TOOL), *args], capture_output=True,
                          text=True, cwd=ROOT)


def html_of(d, snippet=False) -> str:
    return boc.render(d, snippet)[1]


def env_of(d) -> dict:
    return boc.render(d)[2]


def one_frame(**fover):
    fr = {"id": "f1", "width": 100, "height": 100,
          "objects": [{"label": "x", "gt": [0, 0, 10, 10],
                       "pred_a": [0, 0, 10, 10], "pred_b": [0, 0, 10, 5]}]}
    fr.update(fover)
    return {"schema": boc.SCHEMA, "frames": [fr]}


def vdoc(pa, pb):
    ob = {"label": "x", "gt": [0, 0, 10, 10]}
    if pa is not None:
        ob["pred_a"] = pa
    if pb is not None:
        ob["pred_b"] = pb
    return {"schema": boc.SCHEMA,
            "frames": [{"id": "f1", "width": 100, "height": 100,
                        "objects": [ob]}]}


# 1 — schema gate
def test_pin01_bad_schema():
    r = run(str(_tmp(doc(schema="nope"))))
    assert r.returncode == 2 and "bad_schema" in r.stderr
    assert "not_object" in run(str(_raw_tmp("[1,2]"))).stderr


# 2 — mode gates
def test_pin02_mode_gates():
    assert "empty_frames" in run(str(_tmp({"schema": boc.SCHEMA}))).stderr
    both = {"schema": boc.SCHEMA, "seed": 3, "frames": []}
    assert "mode_exclusive" in run(str(_tmp(both))).stderr
    assert "synthetic_incomplete" in run(
        str(_tmp({"schema": boc.SCHEMA, "seed": 3}))).stderr
    assert "synthetic_incomplete" in run(
        str(_tmp({"schema": boc.SCHEMA, "n_frames": 2}))).stderr


# 3 — synthetic determinism + ids + counts
def test_pin03_synthetic():
    d = {"schema": boc.SCHEMA, "seed": 11, "n_frames": 3}
    p = _tmp(d)
    a, b = run(str(p)).stdout, run(str(p)).stdout
    assert a == b and "cmp_000" in a and "cmp_002" in a
    assert "cmp_003" not in a
    assert run(str(_tmp(dict(d, seed=12)))).stdout != a
    e = env_of(d)
    assert e["mode"] == "synthetic"
    assert e["totals"]["n_objects"] == 1 + 2 + 3 == 6
    # synthetic always emits BOTH preds -> no na verdicts
    assert e["totals"]["obj_census"]["na"] == 0


# 4 — validation kinds
def test_pin04_validation_kinds():
    cases = [
        ({"frames": [{"id": "a"}, {"id": "a"}]}, "dup_frame_id"),
        ({"frames": [{"id": " "}]}, "bad_frame_id"),
        ({"frames": ["nope"]}, "bad_frame"),
        ({"frames": [{"id": "f", "objects": [{"label": "", "gt": [0, 0, 5, 5]}]}]},
         "bad_label"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [0, 0, 5]}]}]},
         "bad_box"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [0, 0, 0, 5]}]}]},
         "bad_box"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [True, 0, 5, 5]}]}]},
         "bad_box"),
        ({"frames": [{"id": "f", "width": 100, "height": 100,
                      "objects": [{"label": "l", "gt": [96, 0, 5, 5]}]}]},
         "bad_box"),
        ({"frames": [{"id": "f", "width": 100, "height": 100,
                      "objects": [{"label": "l", "gt": [0, 0, 5, 5],
                                   "pred_a": [99, 0, 5, 5]}]}]},
         "bad_pred_a"),
        ({"frames": [{"id": "f", "width": 100, "height": 100,
                      "objects": [{"label": "l", "gt": [0, 0, 5, 5],
                                   "pred_b": [0, 0, 5]}]}]},
         "bad_pred_b"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [0, 0, 5, 5],
                                              "score_a": 1.5}]}]},
         "bad_score_a"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [0, 0, 5, 5],
                                              "score_a": True}]}]},
         "bad_score_a"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [0, 0, 5, 5],
                                              "score_b": 2}]}]},
         "bad_score_b"),
        ({"frames": [{"id": "f", "width": 0}]}, "bad_width"),
        ({"frames": [{"id": "f", "height": "x"}]}, "bad_height"),
        ({"frames": [{"id": "f", "objects": {}}]}, "bad_objects"),
        ({"frames": [{"id": "f", "objects": [5]}]}, "bad_object"),
        (doc(version=" "), "bad_version"),
        (doc(title=3), "bad_title"),
        (doc(names="x"), "bad_names"),
        (doc(names={"c": "v"}), "bad_names"),
        (doc(names={"a": ""}), "bad_names"),
        (doc(names={"a": 3}), "bad_names"),
    ]
    for d, kind in cases:
        assert kind in run(str(_tmp({"schema": boc.SCHEMA, **d}))).stderr, (kind, d)


# 5 — delta + IoU exact + match boundary-inclusive (0.5 counts)
def test_pin05_delta_exact_and_boundary():
    _mode, frames, names = boc.load(one_frame())
    o = frames[0]["objects"][0]
    assert names == {"a": "A", "b": "B"}
    assert o["iou_a"] == 1.0 and o["match_a"] is True
    assert o["iou_b"] == 0.5 and o["match_b"] is True  # boundary-INCLUSIVE
    assert o["delta"] == -0.5 and o["verdict"] == "a_better"


# 6 — partial preds never counted; verdict na; delta None
def test_pin06_partial_pred_law():
    d = vdoc([0, 0, 10, 10], None)  # pred_a only
    o = boc.load(d)[1][0]["objects"][0]
    assert o["iou_b"] is None and o["delta"] is None and o["verdict"] == "na"
    e = env_of(d)
    fr = e["frames"][0]
    assert fr["mean_iou_a"] == 1.0 and fr["mean_iou_b"] is None
    assert fr["n_pred_a"] == 1 and fr["n_pred_b"] == 0
    t = e["totals"]
    assert t["delta_mean"] is None and t["n_pred_b"] == 0
    assert t["obj_census"]["na"] == 1
    # symmetric: pred_b only -> mean_iou_a None
    e2 = env_of(vdoc(None, [0, 0, 10, 10]))
    assert e2["frames"][0]["mean_iou_a"] is None


# 7 — frame + overall verdicts (improved/regressed/flat/no_data)
def test_pin07_frame_verdicts():
    cases = [
        (([50, 50, 10, 10], [0, 0, 10, 10]), "improved"),
        (([0, 0, 10, 10], [50, 50, 10, 10]), "regressed"),
        (([0, 0, 10, 10], [0, 0, 10, 10]), "flat"),
        ((None, None), "no_data"),
    ]
    for (pa, pb), want in cases:
        e = env_of(vdoc(pa, pb))
        assert e["frames"][0]["verdict"] == want, (pa, pb)
        assert e["totals"]["verdict"] == want, (pa, pb)


# 8 — verdict TEXT never color-only (h2 + object cells)
def test_pin08_verdict_text_law():
    h = html_of(one_frame())
    assert "A better</td>" in h          # default names, a_better object
    assert "FLAT</h2>" in h              # frame h2 carries the word
    e = env_of(doc())
    h2 = html_of(doc())
    assert "IMPROVED</h2>" in h2         # frm-001 is improved
    assert e["frames"][0]["verdict"] == "improved"


# 9 — example fixture exact totals + census sum laws
def test_pin09_example_totals_and_sums():
    e = env_of(doc())
    t = e["totals"]
    assert t["n_objects"] == 6
    assert t["n_pred_a"] == 4 and t["n_pred_b"] == 4
    assert t["matches_a"] == 2 and t["matches_b"] == 3
    assert t["mean_iou_a"] == 0.5534 and t["mean_iou_b"] == 0.6766
    assert t["delta_mean"] == 0.172
    assert t["verdict"] == "improved"
    oc = t["obj_census"]
    assert (oc["b_better"], oc["a_better"], oc["flat"], oc["na"]) == (2, 0, 1, 3)
    assert sum(oc.values()) == t["n_objects"]
    fc = t["frame_census"]
    assert (fc["improved"], fc["regressed"], fc["flat"], fc["no_data"]) == (1, 0, 2, 0)
    assert sum(fc.values()) == e["n_frames"] == 3
    assert [f["verdict"] for f in e["frames"]] == ["improved", "flat", "flat"]


# 10 — A11Y TRIAD (W198 law): labelledby + unique title/desc ids
def test_pin10_a11y_triad():
    h = html_of(doc())
    assert h.count("aria-labelledby") == 3          # one per frame svg
    assert h.count('role="img"') == 6               # 3 frames + 3 legend
    for i in range(3):
        assert f'id="boc-t-{i}"' in h and f'id="boc-d-{i}"' in h
    assert h.count('id="boc-t-') == 3 and h.count('id="boc-d-') == 3


# 11 — escape laws: label 3 surfaces, title 2 surfaces
def test_pin11_escape_laws():
    h = html_of(doc())
    assert h.count("cat &lt;b&gt;&amp;") == 3       # svg text + th + desc
    assert h.count("&lt;compare &amp; drilldown&gt;") == 2  # <title> + <h1>


# 12 — zero-CDN law (no <link>, src=, @import, http ANYWHERE)
def test_pin12_zero_cdn():
    h = html_of(doc())
    for bad in ("<link", "src=", "@import", "http"):
        assert bad not in h, bad
    assert "<style>" in h


# 13 — dark theme + light inversion + print
def test_pin13_dark_theme():
    h = html_of(doc())
    assert "#0d1117" in h and "color-scheme:dark" in h
    assert "prefers-color-scheme:light" in h
    assert "@media print" in h


# 14 — legend: 3 swatches with display names
def test_pin14_legend_names():
    h = html_of(doc())  # names baseline/candidate
    assert "ground truth (solid)" in h
    assert "baseline (dashed)" in h
    assert "candidate (dotted)" in h
    d = doc()
    del d["names"]
    h2 = html_of(d)
    assert "A (dashed)" in h2 and "B (dotted)" in h2


# 15 — geometry classes + dash-pattern identity law
def test_pin15_geometry():
    h = html_of(doc())
    for cls in ("boc-canvas", "boc-gt", "boc-preda", "boc-predb"):
        assert f'class="{cls}"' in h, cls
    assert "stroke-dasharray:6 4" in h    # A dashed
    assert "stroke-dasharray:2 3" in h    # B dotted
    assert "#58a6ff" in h and "#f78166" in h and "#d2a8ff" in h


# 16 — LABEL TEXT LAW (y-4 when gt y>=12 else y+14)
def test_pin16_label_y_law():
    h = html_of(doc())
    assert 'y="26"' in h    # frm-001 cat gt y=30 -> 26
    assert 'y="14"' in h    # frm-003 cat gt y=0  -> 14


# 17 — delta cell rendering: signed +.4f, em-dash when None
def test_pin17_delta_cells():
    h = html_of(doc())
    assert "+0.1009" in h and "+0.4151" in h   # b_better deltas
    assert "—" in h                             # em-dash for na objects
    h2 = html_of(one_frame())
    assert "-0.5000" in h2                      # a_better signed cell


# 18 — CLI --out / --json laws
def test_pin18_cli_out_json():
    with tempfile.TemporaryDirectory() as td:
        r = run(str(EXAMPLE), "--out", td, "--json")
        assert r.returncode == 0
        assert "wrote" in r.stderr
        assert (Path(td) / "preview.html").exists()
        env = json.loads(r.stdout)             # stdout = envelope only
        assert env["n_frames"] == 3
        r2 = run(str(EXAMPLE), "--json")
        assert json.loads(r2.stdout)["mode"] == "explicit"


# 19 — determinism: byte-identical reruns
def test_pin19_determinism():
    a = run(str(EXAMPLE), "--json").stdout
    b = run(str(EXAMPLE), "--json").stdout
    assert a == b
    assert json.loads(a)["html_bytes"] == len(html_of(doc()).encode("utf-8"))


# 20 — envelope shape law
def test_pin20_envelope_shape():
    e = env_of(doc())
    assert set(e) == {"schema", "title", "version", "mode", "names",
                      "n_frames", "frames", "totals", "html_bytes"}
    assert e["schema"] == "l3-portfolio/bbox-overlay-compare/v1"
    assert e["names"] == {"a": "baseline", "b": "candidate"}
    fr = e["frames"][0]
    for k in ("id", "width", "height", "n_objects", "n_pred_a", "n_pred_b",
              "mean_iou_a", "mean_iou_b", "matches_a", "matches_b", "verdict"):
        assert k in fr, k


# 21 — names law: custom names in verdict text + table headers
def test_pin21_names_law():
    h = html_of(doc())
    assert "candidate better" in h       # verdict TEXT carries the name
    assert "IoU baseline" in h           # table headers carry the names
    d = doc(names={"a": "v1"})           # partial names legal
    e = boc.render(d)[2]
    assert e["names"] == {"a": "v1", "b": "B"}


# 22 — empty frame: desc law + no_data verdict, rc 0
def test_pin22_empty_frame():
    d = {"schema": boc.SCHEMA,
         "frames": [{"id": "e", "width": 100, "height": 100, "objects": []}]}
    h = html_of(d)
    assert "empty frame" in h
    e = env_of(d)
    assert e["frames"][0]["verdict"] == "no_data"
    assert e["totals"]["verdict"] == "no_data"
    assert e["totals"]["n_objects"] == 0 and e["totals"]["delta_mean"] is None


# 23 — CLI error kinds
def test_pin23_cli_errors():
    r = run(str(ROOT / "tools" / "no_such_file.json"))
    assert r.returncode == 2 and "boc: no such file" in r.stderr
    r2 = run(str(_raw_tmp("{not json")))
    assert r2.returncode == 2 and "bad_json" in r2.stderr


# 24 — snippet mode + zero-delta normalization
def test_pin24_snippet_and_zero_delta():
    h = html_of(doc(), snippet=True)
    assert h.startswith("<style>")
    assert "boc-legend" in h and "<figure" in h
    assert "<!doctype" not in h and "<html" not in h
    full = html_of(doc())
    assert "+0.0000" in full                       # frm-003 identical preds
    assert 'boc-flat">flat</td>' in full           # flat verdict TEXT cell