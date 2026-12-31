"""Pin suite for tools/bbox_overlay_preview.py — Wave 201
(wt4_cua_grounding_v2). 24 laws, first-pass-green target."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "bbox_overlay_preview.py"
EXAMPLE = ROOT / "tools" / "bbox_overlay_preview_example.json"

_spec = importlib.util.spec_from_file_location("bop_tool", TOOL)
bop = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bop)

PY = sys.executable or "/usr/bin/python3"


def _tmp(d) -> Path:
    fd, name = tempfile.mkstemp(suffix=".json")
    with open(fd, "w") as fh:
        json.dump(d, fh)
    return Path(name)


def doc(**over):
    d = json.loads(EXAMPLE.read_text())
    d.update(over)
    return d


def run(*args):
    return subprocess.run([PY, str(TOOL), *args], capture_output=True,
                          text=True, cwd=ROOT)


def html_of(d, snippet=False) -> str:
    return bop.render(d, snippet)[1]


def env_of(d) -> dict:
    return bop.render(d)[2]


def one_frame(**fover):
    fr = {"id": "f1", "width": 100, "height": 100,
          "objects": [{"label": "x", "gt": [0, 0, 10, 10],
                       "pred": [0, 0, 10, 20]}]}
    fr.update(fover)
    return {"schema": bop.SCHEMA, "frames": [fr]}


# 1 — schema gate
def test_pin01_bad_schema():
    r = run(str(_tmp(doc(schema="nope"))))
    assert r.returncode == 2 and "bad_schema" in r.stderr


# 2 — mode gates
def test_pin02_mode_gates():
    assert "empty_frames" in run(str(_tmp({"schema": bop.SCHEMA}))).stderr
    p = _tmp({"schema": bop.SCHEMA, "seed": 3})
    assert "synthetic_incomplete" in run(str(p)).stderr


# 3 — synthetic determinism + ids + counts
def test_pin03_synthetic():
    d = {"schema": bop.SCHEMA, "seed": 11, "n_frames": 3}
    p = _tmp(d)
    a, b = run(str(p)).stdout, run(str(p)).stdout
    assert a == b and "frm_000" in a and "frm_002" in a and "frm_003" not in a
    assert run(str(_tmp(dict(d, seed=12)))).stdout != a
    e = env_of(d)
    assert e["mode"] == "synthetic"
    assert e["totals"]["n_objects"] == 1 + 2 + 3 == 6


# 4 — validation kinds
def test_pin04_validation_kinds():
    cases = [
        ({"frames": [ {"id": "a"}, {"id": "a"} ]}, "dup_frame_id"),
        ({"frames": [{"id": " "}]}, "bad_frame_id"),
        ({"frames": ["nope"]}, "bad_frame"),
        ({"frames": [{"id": "f", "objects": [{"label": "", "gt": [0,0,5,5]}]}]}, "bad_label"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [0,0,5]}]}]}, "bad_box"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [0,0,0,5]}]}]}, "bad_box"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [True,0,5,5]}]}]}, "bad_box"),
        ({"frames": [{"id": "f", "width": 100, "height": 100, "objects": [{"label": "l", "gt": [96,0,5,5]}]}]}, "bad_box"),
        ({"frames": [{"id": "f", "width": 100, "height": 100, "objects": [{"label": "l", "gt": [0,0,5,5], "pred": [99,0,5,5]}]}]}, "bad_pred"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [0,0,5,5], "score": 1.5}]}]}, "bad_score"),
        ({"frames": [{"id": "f", "objects": [{"label": "l", "gt": [0,0,5,5], "score": True}]}]}, "bad_score"),
        ({"frames": [{"id": "f", "width": 0}]}, "bad_width"),
        ({"frames": [{"id": "f", "height": "x"}]}, "bad_height"),
        ({"frames": [{"id": "f", "objects": {}}]}, "bad_objects"),
        ({"frames": [{"id": "f", "objects": [5]}]}, "bad_object"),
    ]
    for d, kind in cases:
        assert kind in run(str(_tmp({"schema": bop.SCHEMA, **d}))).stderr, (kind, d)
    assert "bad_version" in run(str(_tmp(doc(version=" ")))).stderr
    assert "bad_title" in run(str(_tmp(doc(title=3)))).stderr


# 5 — hand-computed IoU envelope
def test_pin05_iou_values():
    e = env_of(doc())
    t = e["totals"]
    assert (t["n_objects"], t["n_with_pred"], t["mean_iou"], t["matches"]) \
        == (6, 5, 0.6224, 3)
    fm = {f["id"]: f for f in e["frames"]}
    assert (fm["frm-001"]["mean_iou"], fm["frm-001"]["matches"]) == (0.59, 1)
    assert fm["frm-002"]["mean_iou"] == 0.8906
    assert fm["frm-003"]["mean_iou"] == 0.5206


# 6 — match boundary INCLUSIVE at 0.5
def test_pin06_match_boundary():
    e = env_of(one_frame())  # gt[0,0,10,10] pred[0,0,10,20] -> IoU 0.5
    assert e["frames"][0]["matches"] == 1
    h = html_of(one_frame())
    assert 'class="bop-hit">match<' in h


# 7 — a11y triad
def test_pin07_triad():
    h = html_of(doc())
    assert h.count('role="img"') == 5  # 3 frames + 2 legend swatches
    for fi in range(3):
        assert f'aria-labelledby="bop-t-{fi} bop-d-{fi}"' in h
        assert f'<title id="bop-t-{fi}">' in h
        assert f'<desc id="bop-d-{fi}">' in h
    assert "car no-pred" in h  # gt-only object disclosed in desc


# 8 — geometry laws
def test_pin08_geometry():
    h = html_of(doc())
    assert 'viewBox="0 0 320 240"' in h and 'viewBox="0 0 640 480"' in h
    assert 'class="bop-canvas" x="0" y="0" width="320" height="240"' in h
    assert ".bop-pred{fill:none;stroke:#f78166;stroke-width:2;stroke-dasharray:6 4}" in h
    assert ".bop-gt{fill:none;stroke:#58a6ff;stroke-width:2}" in h
    # label y-law: y>=12 -> y-4 ; else y+14
    assert 'y="14"' in h   # frm-003 cat gt y=0
    assert 'y="26"' in h   # frm-001 cat gt y=30
    assert 'y="24"' in h   # frm-002 person gt y=10


# 9 — escape exactly once
def test_pin09_escape():
    h = html_of(doc())
    assert "cat &lt;b&gt;&amp;" in h and h.count("cat &lt;b&gt;&amp;") == 3  # svg text + table + desc
    assert h.count("&lt;preview &amp; drilldown&gt;") == 2  # title tag + h1
    assert "<preview" not in h


# 10 — zero CDN (strict: no http at all, xmlns removed)
def test_pin10_zero_cdn():
    h = html_of(doc())
    for bad in ("<link", "src=", "@import", "http"):
        assert bad not in h, bad


# 11 — dark theme + legend
def test_pin11_dark_theme():
    h = html_of(doc())
    assert ":root{color-scheme:dark}" in h and "background:#0d1117" in h
    assert "prefers-color-scheme:light" in h
    assert "ground truth (solid)" in h and "prediction (dashed)" in h


# 12 — table a11y
def test_pin12_tables():
    h = html_of(doc())
    assert h.count("<caption>") == 3
    assert h.count('scope="col"') == 12  # 4 per frame table
    assert h.count('scope="row"') == 6   # one per object row


# 13 — snippet law
def test_pin13_snippet():
    s = html_of(doc(), snippet=True)
    assert s.startswith("<style>") and "<!doctype" not in s
    assert "<h1>" not in s and "<footer>" not in s
    assert s.count("<figure") == 3 and "bop-legend" in s
    assert "<!doctype html>" in html_of(doc())


# 14 — --out / --json laws
def test_pin14_cli_laws(tmp_path):
    r = run(str(EXAMPLE), "--out", str(tmp_path))
    assert r.returncode == 0 and r.stdout == ""
    assert "wrote" in r.stderr and "preview.html" in r.stderr
    f = tmp_path / "preview.html"
    assert f.read_bytes() == run(str(EXAMPLE)).stdout.encode()
    assert not list(tmp_path.glob("*.tmp-bop"))
    e = json.loads(run(str(EXAMPLE), "--json").stdout)
    assert e["n_frames"] == 3 and e["html_bytes"] == len(run(str(EXAMPLE)).stdout.encode())
    r2 = run(str(EXAMPLE), "--out", str(tmp_path / "j"), "--json", "--quiet")
    assert json.loads(r2.stdout)["mode"] == "explicit" and r2.stderr == ""


# 15 — rc2 kinds
def test_pin15_rc2(tmp_path):
    junk = tmp_path / "j.json"
    junk.write_text("{oops")
    assert run(str(junk)).returncode == 2
    r = run(str(tmp_path / "nope.json"))
    assert r.returncode == 2 and "no such file" in r.stderr


# 16 — determinism + no leak
def test_pin16_determinism():
    a, b = run(str(EXAMPLE)).stdout, run(str(EXAMPLE)).stdout
    assert a == b and "/home" not in a
    assert "deterministic output" in a and bop.SCHEMA in a


# 17 — gt-only object rendering
def test_pin17_gt_only():
    h = html_of(doc())
    assert "<td>no pred</td><td>—</td>" in h
    assert h.count('class="bop-pred"') == 6  # 5 object rects + 1 legend swatch
    assert h.count('class="bop-gt"') == 7   # 6 object rects + 1 legend swatch


# 18 — number formatting
def test_pin18_formatting():
    h = html_of(doc())
    assert "IoU=0.8544" in h and "IoU=0.3256" in h and "IoU=0.1429" in h
    assert '<td class="num">0.8544</td>' in h
    assert '<td class="num">0.91</td>' in h  # score 2dp
    e = env_of(one_frame())
    assert e["frames"][0]["mean_iou"] == 0.5


# 19 — frame order = input order
def test_pin19_frame_order():
    h = html_of(doc())
    ix = [h.index(f"Frame {i} (") for i in
          ("frm-001", "frm-002", "frm-003")]
    assert ix == sorted(ix)


# 20 — default canvas 320x240
def test_pin20_default_canvas():
    d = {"schema": bop.SCHEMA, "frames": [
        {"id": "f", "objects": [{"label": "l", "gt": [0, 0, 5, 5]}]}]}
    e = env_of(d)
    assert e["frames"][0]["width"] == 320 and e["frames"][0]["height"] == 240


# 21 — boundary-fit box allowed (x+w == W)
def test_pin21_boundary_fit():
    d = one_frame()
    d["frames"][0]["objects"][0]["gt"] = [90, 90, 10, 10]  # x+w == W
    assert env_of(d)["totals"]["n_objects"] == 1


# 22 — envelope keys
def test_pin22_envelope_keys():
    e = env_of(doc())
    assert set(e) == {"schema", "title", "version", "mode", "n_frames",
                      "frames", "totals", "html_bytes"}
    assert set(e["totals"]) == {"n_objects", "n_with_pred", "mean_iou",
                                "matches"}
    assert set(e["frames"][0]) == {"id", "width", "height", "n_objects",
                                   "mean_iou", "matches"}


# 23 — match/miss CSS classes
def test_pin23_match_classes():
    h = html_of(doc())
    assert h.count('class="bop-hit">match<') == 3
    assert h.count('class="bop-miss">miss<') == 2


# 24 — legend swatches are svgs with aria-label
def test_pin24_legend_swatches():
    h = html_of(doc())
    assert 'aria-label="ground truth swatch"' in h
    assert 'aria-label="prediction swatch"' in h
    assert h.count('class="bop-gt" x="1"') == 1
    assert h.count('class="bop-pred" x="1"') == 1
