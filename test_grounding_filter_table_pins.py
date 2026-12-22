"""Pins for tools/grounding_filter_table.py — wave 197 (interactive
grounding-eval filterable table page, JSON→HTML, zero external CDN).

Schema l3-portfolio/grounding-filter-table/v1. Discipline: importlib spec
(no sys.path), tmp_path fixtures, subprocess CLI pins. Every law in the tool
docstring has at least one pin here.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "grounding_filter_table.py"
PY = sys.executable

_spec = importlib.util.spec_from_file_location("grounding_filter_table", TOOL)
gft = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gft)


def _write(tmp_path, payload, name="in.json"):
    p = tmp_path / name
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def _run(path, *args):
    r = subprocess.run([PY, str(TOOL), str(path), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


SYN = {"seed": 20261221, "n_tasks": 24}
EXP = {"tasks": [
    {"model": "beta", "prompt": "point at the mug", "iou": 0.72},
    {"model": "alpha", "prompt": "locate the dog", "iou": 0.41},
    {"model": "beta", "prompt": "box the sign", "iou": 0.5},
]}


def test_01_constants():
    assert gft.SCHEMA == "l3-portfolio/grounding-filter-table/v1"
    assert gft.DEFAULT_TITLE == "Grounding benchmark tasks"
    assert gft.DEFAULT_MODELS == ("model-alpha", "model-beta", "model-gamma")
    assert gft.THRESHOLD == 0.5 and gft.SLIDER_STEP == 0.05
    assert gft.IOU_DEC == 4
    assert len(gft.PROMPT_TEMPLATES) == 6 and len(gft.OBJECTS) == 8


def test_02_synth_laws_and_determinism():
    tasks = gft.synth_tasks(20261221, 24, gft.DEFAULT_MODELS)
    assert [t["id"] for t in tasks] == [f"gt_{i:04d}" for i in range(24)]
    assert [t["model"] for t in tasks] == [
        gft.DEFAULT_MODELS[i % 3] for i in range(24)]  # round-robin ORDER
    assert all(0.05 <= t["iou"] <= 0.99 for t in tasks)
    assert tasks[0]["prompt"] == "point at the red mug in the image"
    assert tasks[6]["prompt"] == "point at the backpack in the image"  # cycle: template 0 x object 6
    assert tasks[1]["prompt"] == "locate the laptop mentioned in the utterance"
    assert gft.synth_tasks(20261221, 24, gft.DEFAULT_MODELS) == tasks
    assert gft.synth_tasks(7, 24, gft.DEFAULT_MODELS) != tasks


def test_03_synth_validation(tmp_path):
    p = _write(tmp_path, {"seed": 1})
    rc, _, err = _run(p)
    assert rc == 2 and "synthetic_incomplete" in err
    p2 = _write(tmp_path, {"seed": -1, "n_tasks": 3})
    rc2, _, err2 = _run(p2)
    assert rc2 == 2 and "bad_seed" in err2
    p3 = _write(tmp_path, {"seed": 1, "n_tasks": 0})
    rc3, _, err3 = _run(p3)
    assert rc3 == 2 and "bad_n_tasks" in err3
    p4 = _write(tmp_path, {"seed": 1, "n_tasks": 3, "models": []})
    rc4, _, err4 = _run(p4)
    assert rc4 == 2 and "bad_models" in err4
    p5 = _write(tmp_path, {"seed": 1, "n_tasks": 3, "models": ["a", "a"]})
    rc5, _, err5 = _run(p5)
    assert rc5 == 2 and "bad_models" in err5
    # custom models honored round-robin
    p6 = _write(tmp_path, {"seed": 5, "n_tasks": 4, "models": ["x", "y"]})
    rc6, out6, _ = _run(p6, "--json")
    assert rc6 == 0 and json.loads(out6)["models"] == {"x": 2, "y": 2}


def test_04_explicit_validation(tmp_path):
    cases = [
        ({"tasks": [{"model": "m", "prompt": "p"}]}, "bad_task"),
        ({"tasks": [{"model": " ", "prompt": "p", "iou": 0.5}]}, "bad_model"),
        ({"tasks": [{"model": "m", "prompt": "", "iou": 0.5}]}, "bad_prompt"),
        ({"tasks": [{"model": "m", "prompt": "p", "iou": -0.1}]}, "bad_iou"),
        ({"tasks": [{"model": "m", "prompt": "p", "iou": 1.5}]}, "bad_iou"),
        ({"tasks": [{"model": "m", "prompt": "p", "iou": True}]}, "bad_iou"),
        ({"tasks": "nope"}, "bad_tasks"),
        ({"tasks": []}, "empty_tasks"),
        ({"title": " ", "seed": 1, "n_tasks": 2}, "bad_title"),
    ]
    for i, (payload, kind) in enumerate(cases):
        p = _write(tmp_path, payload, name=f"v{i}.json")
        rc, _, err = _run(p)
        assert rc == 2 and kind in err, (kind, err)
    # integral float iou accepted; NaN rejected
    p_ok = _write(tmp_path, {"tasks": [
        {"model": "m", "prompt": "p", "iou": 1.0},
        {"model": "m", "prompt": "q", "iou": 0.0}]})
    rc_ok, _, _ = _run(p_ok)
    assert rc_ok == 0
    p_nan = _write(tmp_path, {"tasks": [
        {"model": "m", "prompt": "p", "iou": float("nan")},
        {"model": "m", "prompt": "q", "iou": 0.5}]}, name="nan.json")
    rc_nan, _, err_nan = _run(p_nan)
    assert rc_nan == 2 and "bad_iou" in err_nan


def test_05_cli_rc_kinds(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    rc, _, err = _run(bad)
    assert rc == 2 and "bad_json" in err
    rc2, _, err2 = _run(tmp_path / "missing.json")
    assert rc2 == 2 and "io" in err2
    p3 = _write(tmp_path, [1, 2], name="arr.json")
    rc3, _, err3 = _run(p3)
    assert rc3 == 2 and "not_object" in err3


def test_06_zero_cdn_law(tmp_path):
    p = _write(tmp_path, SYN)
    rc, html, _ = _run(p)
    assert rc == 0
    assert "<style>" in html and "<script>" in html
    assert "http" not in html          # ZERO-CDN: no remote refs at all
    assert "<link" not in html and "src=" not in html and "@import" not in html
    assert ".gft-" in html             # scoped style prefix


def test_07_model_filter_law(tmp_path):
    p = _write(tmp_path, SYN)
    rc, html, _ = _run(p)
    assert rc == 0
    assert "<legend>Model filter</legend>" in html
    for m in gft.DEFAULT_MODELS:
        assert f'<input type="checkbox" value="{m}" checked>' in html
    assert html.count('type="checkbox"') == 3


def test_08_slider_law(tmp_path):
    p = _write(tmp_path, SYN)
    rc, html, _ = _run(p)
    assert rc == 0
    assert '<label for="gft-thresh">IoU threshold</label>' in html
    assert ('<input type="range" id="gft-thresh" min="0" max="1" '
            'step="0.05" value="0.50">') in html
    assert '<output for="gft-thresh" id="gft-thresh-val">0.50</output>' in html


def test_09_keyboard_law(tmp_path):
    p = _write(tmp_path, SYN)
    rc, html, _ = _run(p)
    assert rc == 0
    n = 24
    assert html.count('<tr tabindex="0" ') == 1       # roving tabindex start
    assert html.count('<tr tabindex="-1" ') == n - 1
    js = html.split("<script>")[-1]
    for key in ("ArrowDown", "ArrowUp", "Home", "End", "Enter", "aria-selected",
                "gft-sel", "tabIndex"):
        assert key in js, key
    assert ":focus-visible" in html                  # visible focus ring
    assert 'aria-live="polite"' in html
    assert html.count('aria-selected="false"') == n  # never colour-only state


def test_10_a11y_table_law(tmp_path):
    p = _write(tmp_path, SYN)
    rc, html, _ = _run(p)
    assert rc == 0
    assert "<caption>Grounding benchmark tasks by model and IoU</caption>" in html
    assert html.count('<th scope="col">') == 5
    assert html.count('<th scope="row">gt_') == 24
    assert '<html lang="en">' in html and '<meta charset="utf-8">' in html


def test_11_data_embed_law(tmp_path):
    p = _write(tmp_path, SYN)
    rc, html, _ = _run(p)
    m = re.search(r'<script type="application/json" id="gft-data">(.*?)</script>',
                  html, re.S)
    assert m, "gft-data script block missing"
    data = json.loads(m.group(1))
    assert data == gft.synth_tasks(20261221, 24, gft.DEFAULT_MODELS)
    # EMBED-ESCAPE: "</" inside a string becomes "<\/" and round-trips
    p2 = _write(tmp_path, {"tasks": [
        {"model": "m", "prompt": "x</script>y", "iou": 0.5}]}, name="emb.json")
    rc2, html2, _ = _run(p2)
    assert rc2 == 0 and "x<\\/script>y" in html2
    m2 = re.search(r'id="gft-data">(.*?)</script>', html2, re.S)
    assert json.loads(m2.group(1))[0]["prompt"] == "x</script>y"


def test_12_row_attrs_law(tmp_path):
    p = _write(tmp_path, EXP)
    rc, html, _ = _run(p)
    assert rc == 0
    assert 'data-model="beta" data-iou="0.7200"' in html
    assert 'data-model="alpha" data-iou="0.4100"' in html
    assert "<td>0.5000</td><td>yes</td>" in html   # boundary INCLUSIVE (COCO)
    assert "<td>0.4100</td><td>no</td>" in html


def test_13_json_law(tmp_path):
    p = _write(tmp_path, EXP)
    rc, out, _ = _run(p, "--json")
    assert rc == 0
    d = json.loads(out)
    assert d["schema"] == gft.SCHEMA and d["mode"] == "explicit"
    assert d["n"] == 3 and sum(d["models"].values()) == d["n"]  # TOTALS
    assert d["models"] == {"beta": 2, "alpha": 1}
    assert d["pass_at_threshold"] == 2               # 0.72 and 0.5 >= 0.5
    assert d["mean_iou"] == round((0.72 + 0.41 + 0.5) / 3, 4)
    _, html, _ = _run(p)
    assert d["bytes"] == len(html.encode("utf-8"))


def test_14_out_atomic_and_receipt(tmp_path):
    p = _write(tmp_path, SYN)
    _, html, _ = _run(p)
    outp = tmp_path / "gft.html"
    rc, stdout, _ = _run(p, "--out", str(outp))
    assert rc == 0 and stdout.startswith("wrote ")
    assert outp.read_text(encoding="utf-8") == html
    assert not (tmp_path / "gft.html.tmp").exists()
    outp2 = tmp_path / "both.html"
    rc2, stdout2, _ = _run(p, "--out", str(outp2), "--json")
    assert rc2 == 0 and stdout2.startswith("wrote ")
    assert outp2.read_text(encoding="utf-8") == html
    assert json.loads(stdout2.splitlines()[-1])["n"] == 24  # combined law


def test_15_determinism(tmp_path):
    p = _write(tmp_path, SYN)
    _, a, _ = _run(p)
    _, b, _ = _run(p)
    assert a == b  # byte-identical across runs


def test_16_status_law(tmp_path):
    p = _write(tmp_path, SYN)
    rc, html, _ = _run(p)
    assert rc == 0
    assert ('<p class="gft-status" id="gft-status" aria-live="polite">'
            "24 of 24 tasks shown (IoU ≥ 0.50)</p>") in html


def test_17_no_leak_literals():
    src = TOOL.read_text(encoding="utf-8")
    assert "/home/jonathon" not in src  # w100 leak scanner law


def test_18_title_laws(tmp_path):
    p = _write(tmp_path, SYN)
    rc, html, _ = _run(p)
    assert rc == 0
    assert "<title>Grounding benchmark tasks — grounding filter table</title>" in html
    assert "<h1>Grounding benchmark tasks — grounding benchmark tasks</h1>" in html
    p2 = _write(tmp_path, {"title": "A & B <C>", "seed": 1, "n_tasks": 2})
    rc2, html2, _ = _run(p2)
    assert rc2 == 0 and "<h1>A &amp; B &lt;C&gt; — grounding benchmark tasks</h1>" in html2
    rc3, _, err3 = _run(p2, "--title", " ")
    assert rc3 == 2 and "bad_title" in err3
    rc4, html4, _ = _run(p2, "--title", "Override")
    assert rc4 == 0 and "<title>Override — grounding filter table</title>" in html4


def test_19_order_law(tmp_path):
    p = _write(tmp_path, EXP)
    rc, html, _ = _run(p)
    assert rc == 0
    # explicit tasks keep INPUT order; ids assigned in order
    assert html.index("gt_0000") < html.index("gt_0001") < html.index("gt_0002")
    rows = re.findall(r'<th scope="row">(gt_\d+)</th><td>(\w+)</td>', html)
    assert rows == [("gt_0000", "beta"), ("gt_0001", "alpha"),
                    ("gt_0002", "beta")]
    # filter controls in FIRST-APPEARANCE order (w179 precedent)
    assert html.index('value="beta"') < html.index('value="alpha"')
