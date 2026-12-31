#!/usr/bin/env python3
"""Pins for tools/dom_bbox_iou_calibration.py (wave 240).

Pinned laws (test_dom_bbox_iou_calibration.py):
  1. Fixture dogfood census is exact: 24 predictions, 3 resolutions,
     overall mean_iou 0.5965 / median 0.6 / pass@0.50 0.7083 /
     pass@0.75 0.375 / pass@0.90 0.25, verdict PASS, rc 0.
  2. IoU laws: identical boxes -> 1.0; disjoint -> 0.0; concentric
     containment scaled by k -> k^2; same-size x-offset by d ->
     (w-d)/(w+d) (half-offset -> 1/3).
  3. Box laws: [x0, y0, x1, y1], 4 numeric coords, x1 > x0 and
     y1 > y0; wrong length / missing -> bad_truth_box / bad_pred_box;
     non-numeric -> bbox_not_numeric; collapsed -> bbox_malformed.
  4. Resolution laws: "<w>x<h>" positive ints else bad_resolution;
     per_resolution rows sorted by (w, h) NUMERICALLY ascending
     (999x999 before 1024x768, unlike string sort).
  5. Identity laws: non-empty str id/category; duplicate id ->
     duplicate_id; non-dict prediction -> bad_pred; predictions
     not a list / empty -> bad_predictions / empty_predictions.
  6. Pass-rate delta laws: deltas are computed from the ROUNDED
     (4dp) pass rates then rounded 4dp (2/3 - 1/3 -> +0.3334, NOT
     the raw 0.3333); vs-baseline and vs-overall exact on fixture.
  7. Threshold laws: closed set {0.50, 0.75, 0.90}; bench-level
     min_mean_iou / min_pass_rate override CLI defaults; non-numeric
     -> bad_threshold rc 2.
  8. Verdict law: PASS iff mean_iou >= min AND pass@0.50 >= min,
     both INCLUSIVE (== passes; one tick above fails).
  9. rc laws: 0 PASS, 3 FAIL, 4 FAIL under --fail-on-verdict,
     2 invalid record or missing file.
 10. All 15 violation codes reachable via the CLI (rc 2): bad_json,
     missing_benchmark, bad_name, bad_predictions, empty_predictions,
     bad_pred, bad_id, duplicate_id, bad_resolution, bad_category,
     bad_truth_box, bad_pred_box, bbox_not_numeric, bbox_malformed,
     bad_threshold.
 11. Determinism: two runs produce byte-identical Markdown + envelope
     (no timestamps anywhere).
 12. Per-category rows sorted by category name ascending with exact
     counts + mean IoU + pass@0.50 (button 6/0.824/1.0 ... menu
     6/0.5389/0.8333).
 13. Envelope carries schema, thresholds, census, overall,
     per_resolution, per_category, id-sorted details and md_sha256
     matching the rendered Markdown.
 14. Median law: even n -> mean of the two middle sorted IoU values
     (fixture 1280x720 -> 0.5692), odd n -> middle value.
 15. Markdown structure: title, Overall / Per-Resolution /
     Per-Category / Per-Prediction tables, Verdict section, footer
     schema stamp; zero external references; title pipes escaped.
 16. Zero-IoU census: disjoint predictions counted in
     census.zero_iou (fixture -> 3) and flagged in details.
 17. Both runners agree: __main__ prints "17 passed"; pytest
     collects all.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dom_bbox_iou_calibration import (  # noqa: E402
    DEFAULT_MIN_MEAN_IOU,
    DEFAULT_MIN_PASS_RATE,
    PREFIX,
    SCHEMA,
    DbicError,
    _median,
    iou,
    run,
)

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURE = os.path.join(HERE, "dom_bbox_iou_calibration_example.json")


def _fixture_text() -> str:
    with open(FIXTURE, encoding="utf-8") as fh:
        return fh.read()


def _write(data: str) -> str:
    fd, path = tempfile.mkstemp(prefix="dbic_pins_", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(data)
    return path


def _cli(*args: str) -> subprocess.CompletedProcess:
    tool = os.path.join(HERE, "dom_bbox_iou_calibration.py")
    return subprocess.run(
        [sys.executable, tool, *args],
        capture_output=True, text=True,
    )


def _pred(**over) -> dict:
    p = {
        "id": "x1", "resolution": "1280x720", "category": "button",
        "truth": [0, 0, 100, 100], "pred": [0, 0, 100, 100],
    }
    p.update(over)
    return p


def _doc(preds=None, **bench_over) -> dict:
    b = {"name": "pin-doc",
         "predictions": preds if preds is not None else [_pred()]}
    b.update(bench_over)
    return {"benchmark": b}


def test_01_fixture_census_exact():
    """Law 1: dogfood census + metrics + verdict + rc are exact."""
    env, md = run(_fixture_text())
    c = env["census"]
    assert env["schema"] == SCHEMA
    assert c["predictions"] == 24
    assert c["zero_iou"] == 3
    assert c["pass_at"] == {"0.50": 17, "0.75": 9, "0.90": 6}
    assert c["by_resolution"] == {"1280x720": 8, "1920x1080": 8, "2560x1440": 8}
    assert c["by_category"] == {"button": 6, "canvas": 3, "dialog": 6,
                                "form": 3, "menu": 6}
    ov = env["overall"]
    assert ov["n"] == 24 and ov["mean_iou"] == 0.5965 and ov["median_iou"] == 0.6
    assert ov["pass_rates"] == {"0.50": 0.7083, "0.75": 0.375, "0.90": 0.25}
    assert ov["deltas_vs_baseline"] == {"0.75": -0.3333, "0.90": -0.4583}
    pr = env["per_resolution"]
    assert pr["1280x720"]["mean_iou"] == 0.5647
    assert pr["1280x720"]["median_iou"] == 0.5692
    assert pr["1920x1080"]["mean_iou"] == 0.6016
    assert pr["2560x1440"]["mean_iou"] == 0.6231
    assert env["verdict"] == "PASS"
    p = _write(_fixture_text())
    r = _cli(p, "--json")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["census"]["predictions"] == 24
    assert hashlib.sha256(md.encode("utf-8")).hexdigest() == env["md_sha256"]


def test_02_iou_laws():
    """Law 2: IoU = inter/union with the four canonical geometries."""
    assert iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert iou((0, 0, 10, 10), (20, 0, 30, 10)) == 0.0
    assert iou((0, 0, 10, 10), (0, 20, 10, 30)) == 0.0
    # concentric containment scaled by k -> k^2
    assert iou((0, 0, 100, 100), (5, 5, 95, 95)) == 0.81
    assert abs(iou((0, 0, 100, 100), (2.5, 2.5, 97.5, 97.5)) - 0.9025) < 1e-12
    # same-size x-offset by d -> (w-d)/(w+d); half offset -> 1/3
    assert abs(iou((0, 0, 100, 100), (50, 0, 150, 100)) - 1 / 3) < 1e-12
    # y-only offset law
    assert abs(iou((0, 0, 100, 100), (0, 25, 100, 125)) - 0.6) < 1e-12


def test_03_box_laws():
    """Law 3: box validation codes."""
    cases = [
        (_pred(truth=[0, 0, 100]), "bad_truth_box"),
        (_pred(pred=[0, 0, 100, 100, 5]), "bad_pred_box"),
        (_pred(truth=None), "bad_truth_box"),
        (_pred(truth=[0, 0, "a", 100]), "bbox_not_numeric"),
        (_pred(truth=[True, 0, 100, 100]), "bbox_not_numeric"),
        (_pred(truth=[100, 0, 0, 100]), "bbox_malformed"),
        (_pred(truth=[0, 100, 100, 0]), "bbox_malformed"),
        (_pred(truth=[0, 0, 100, 100], pred=[10, 10, 10, 50]), "bbox_malformed"),
    ]
    for pred, code in cases:
        p = _write(json.dumps(_doc([pred])))
        r = _cli(p)
        assert r.returncode == 2, (code, r.stderr)
        assert code in r.stderr, (code, r.stderr)


def test_04_resolution_laws_and_numeric_sort():
    """Law 4: resolution format + numeric (w,h) sort order."""
    for bad in ("720p", "0x720", "1280x0", "1280x720x4", 1280, ""):
        p = _write(json.dumps(_doc([_pred(resolution=bad)])))
        r = _cli(p)
        assert r.returncode == 2 and "bad_resolution" in r.stderr, (bad, r.stderr)
    doc = _doc([
        _pred(id="a", resolution="2560x1440"),
        _pred(id="b", resolution="999x999"),
        _pred(id="c", resolution="1024x768"),
        _pred(id="d", resolution="1280x720"),
    ])
    env, _ = run(json.dumps(doc))
    assert list(env["per_resolution"]) == ["999x999", "1024x768",
                                           "1280x720", "2560x1440"]


def test_05_identity_and_container_laws():
    """Law 5: ids, categories, prediction container laws."""
    cases = [
        (_doc([_pred(id="")]), "bad_id"),
        (_doc([_pred(id=None)]), "bad_id"),
        (_doc([_pred(), _pred()]), "duplicate_id"),
        (_doc([_pred(category="")]), "bad_category"),
        (_doc([_pred(category=7)]), "bad_category"),
        (_doc([1]), "bad_pred"),
        (_doc("x"), "bad_predictions"),
        (_doc([]), "empty_predictions"),
        (_doc(name=""), "bad_name"),
        ({"name": "x"}, "missing_benchmark"),
        ([1, 2], "missing_benchmark"),
    ]
    for doc, code in cases:
        p = _write(json.dumps(doc))
        r = _cli(p)
        assert r.returncode == 2, (code, r.stderr)
        assert code in r.stderr, (code, r.stderr)


def test_06_delta_laws_rounded_from_rounded():
    """Law 6: deltas come from ROUNDED rates (0.3333-0.6667=-0.3334)."""
    doc = _doc([
        _pred(id="a", truth=[0, 0, 100, 100], pred=[0, 0, 100, 100]),
        _pred(id="b", truth=[0, 0, 100, 100], pred=[25, 0, 125, 100]),
        _pred(id="c", truth=[0, 0, 100, 100], pred=[50, 0, 150, 100]),
    ])
    env, _ = run(json.dumps(doc))
    pr = env["overall"]["pass_rates"]
    assert pr["0.50"] == 0.6667 and pr["0.75"] == 0.3333
    # rounded-from-rounded: 0.3333 - 0.6667 = -0.3334 (raw would be -0.3333)
    assert env["overall"]["deltas_vs_baseline"]["0.75"] == -0.3334
    # fixture vs-overall deltas
    fenv, _ = run(_fixture_text())
    assert fenv["per_resolution"]["1280x720"]["deltas_vs_overall"] == {
        "0.50": -0.0833, "0.75": 0.0, "0.90": 0.0}
    assert fenv["per_resolution"]["1920x1080"]["deltas_vs_overall"]["0.50"] == 0.0417


def test_07_threshold_laws_and_bench_override():
    """Law 7: threshold closed set + bench-level overrides win."""
    p = _write(json.dumps(_doc(min_mean_iou="x")))
    r = _cli(p)
    assert r.returncode == 2 and "bad_threshold" in r.stderr, r.stderr
    p = _write(json.dumps(_doc(min_pass_rate=[1])))
    r = _cli(p)
    assert r.returncode == 2 and "bad_threshold" in r.stderr, r.stderr
    # bench min_mean_iou 0.99 overrides a permissive CLI -> FAIL
    p = _write(json.dumps(_doc(min_mean_iou=0.99,
                               preds=[_pred(truth=[0, 0, 10, 10],
                                            pred=[0, 30, 10, 40])])))
    r = _cli(p, "--min-mean-iou", "0.1")
    assert r.returncode == 3, r.stderr
    # CLI-only strictness on a bench-min-free doc also fails
    q = _write(json.dumps(_doc(preds=[_pred(truth=[0, 0, 10, 10],
                                            pred=[0, 30, 10, 40])])))
    r = _cli(q, "--min-mean-iou", "0.99")
    assert r.returncode == 3, r.stderr
    assert DEFAULT_MIN_MEAN_IOU == 0.55 and DEFAULT_MIN_PASS_RATE == 0.65


def test_08_verdict_thresholds_inclusive():
    """Law 8: == passes both thresholds; one tick above fails."""
    # bench-min-free doc: mean_iou 0.6667, pass@0.50 0.5
    doc = _doc(preds=[
        _pred(id="a", truth=[0, 0, 100, 100], pred=[0, 0, 100, 100]),
        _pred(id="b", truth=[0, 0, 100, 100], pred=[50, 0, 150, 100]),
    ])
    p = _write(json.dumps(doc))
    r = _cli(p, "--min-mean-iou", "0.6667", "--min-pass-rate", "0.5")
    assert r.returncode == 0, r.stderr
    r = _cli(p, "--min-mean-iou", "0.6668")
    assert r.returncode == 3, r.stderr
    r = _cli(p, "--min-pass-rate", "0.5001")
    assert r.returncode == 3, r.stderr
    env, _ = run(_fixture_text())
    assert env["verdict"] == "PASS"
    assert env["thresholds"] == ["0.50", "0.75", "0.90"]


def test_09_rc_laws():
    """Law 9: rc 0 PASS / 3 FAIL / 4 FAIL+flag / 2 invalid or missing."""
    p = _write(_fixture_text())
    assert _cli(p).returncode == 0
    q = _write(json.dumps(_doc(min_mean_iou=0.99,
                               preds=[_pred(truth=[0, 0, 10, 10],
                                            pred=[0, 30, 10, 40])])))
    assert _cli(q).returncode == 3
    assert _cli(q, "--fail-on-verdict").returncode == 4
    bad = _write("{not json")
    r = _cli(bad)
    assert r.returncode == 2 and "bad_json" in r.stderr, r.stderr
    r = _cli(os.path.join(HERE, "no_such_dbic_file.json"))
    assert r.returncode == 2 and PREFIX in r.stderr, r.stderr


def test_10_violation_code_coverage():
    """Law 10: all 15 violation codes reachable via CLI rc 2."""
    codes = {
        "bad_json": "{oops",
        "missing_benchmark": json.dumps([1]),
        "bad_name": json.dumps(_doc(name="")),
        "bad_predictions": json.dumps(_doc(3)),
        "empty_predictions": json.dumps(_doc([])),
        "bad_pred": json.dumps(_doc(["x"])),
        "bad_id": json.dumps(_doc([_pred(id="")])),
        "duplicate_id": json.dumps(_doc([_pred(), _pred()])),
        "bad_resolution": json.dumps(_doc([_pred(resolution="hd")])),
        "bad_category": json.dumps(_doc([_pred(category="")])),
        "bad_truth_box": json.dumps(_doc([_pred(truth=[0, 0, 1])])),
        "bad_pred_box": json.dumps(_doc([_pred(pred="x")])),
        "bbox_not_numeric": json.dumps(_doc([_pred(truth=[0, 0, None, 4])])),
        "bbox_malformed": json.dumps(_doc([_pred(truth=[5, 5, 1, 1])])),
        "bad_threshold": json.dumps(_doc(min_mean_iou="hi")),
    }
    assert len(codes) == 15
    for code, text in codes.items():
        p = _write(text)
        r = _cli(p)
        assert r.returncode == 2, (code, r.stderr)
        assert code in r.stderr, (code, r.stderr)


def test_11_determinism():
    """Law 11: two runs are byte-identical (no timestamps)."""
    env1, md1 = run(_fixture_text())
    env2, md2 = run(_fixture_text())
    assert md1 == md2
    assert json.dumps(env1, sort_keys=True) == json.dumps(env2, sort_keys=True)
    p = _write(_fixture_text())
    a = _cli(p, "--json").stdout
    b = _cli(p, "--json").stdout
    assert a == b


def test_12_per_category_sorted_exact():
    """Law 12: categories sorted asc with exact stats."""
    env, _ = run(_fixture_text())
    cats = env["per_category"]
    assert list(cats) == sorted(cats) == ["button", "canvas", "dialog",
                                          "form", "menu"]
    assert cats["button"] == {"n": 6, "mean_iou": 0.824, "pass_rate_050": 1.0}
    assert cats["canvas"] == {"n": 3, "mean_iou": 0.3333, "pass_rate_050": 0.0}
    assert cats["dialog"] == {"n": 6, "mean_iou": 0.8563, "pass_rate_050": 1.0}
    assert cats["form"] == {"n": 3, "mean_iou": 0.0, "pass_rate_050": 0.0}
    assert cats["menu"] == {"n": 6, "mean_iou": 0.5389, "pass_rate_050": 0.8333}


def test_13_envelope_schema_and_sha():
    """Law 13: envelope shape + md_sha256 + id-sorted details."""
    env, md = run(_fixture_text())
    for key in ("schema", "name", "thresholds", "min_mean_iou", "min_pass_rate",
                "verdict", "census", "overall", "per_resolution",
                "per_category", "details", "md_sha256"):
        assert key in env, key
    assert env["md_sha256"] == hashlib.sha256(md.encode("utf-8")).hexdigest()
    ids = [d["id"] for d in env["details"]]
    assert ids == sorted(ids)
    assert ids[0] == "p01" and ids[-1] == "p24" and len(ids) == 24
    assert env["details"][0] == {"id": "p01", "resolution": "1280x720",
                                 "category": "button", "iou": 1.0,
                                 "pass_at_050": True}
    try:
        run("nope")
    except DbicError as exc:
        assert exc.code == "bad_json"


def test_14_median_laws():
    """Law 14: median = middle (odd) or mean of two middles (even)."""
    assert _median([3, 1, 2]) == 2
    assert _median([4, 3, 2, 1]) == 2.5
    assert _median([]) == 0.0
    assert _median([0.5692, 0.6]) == 0.5846
    env, _ = run(_fixture_text())
    assert env["per_resolution"]["1280x720"]["median_iou"] == 0.5692
    assert env["per_resolution"]["1920x1080"]["median_iou"] == 0.6333
    assert env["per_resolution"]["2560x1440"]["median_iou"] == 0.6696
    assert env["overall"]["median_iou"] == 0.6


def test_15_md_structure_zero_external():
    """Law 15: MD structure + zero external refs + pipe escaping."""
    env, md = run(_fixture_text())
    assert md.startswith("# DOM-BBox IoU Calibration")
    for section in ("## Overall", "## Per-Resolution Calibration",
                    "## Per-Category", "## Per-Prediction Detail",
                    "## Verdict"):
        assert section in md, section
    assert SCHEMA in md  # footer stamp
    assert "<link" not in md and "<script" not in md and "http" not in md
    assert "|---|" in md
    assert "**PASS**" in md
    assert "| p01 | 1280x720 | button | 1.0000 | yes |" in md
    _, md2 = run(_fixture_text(), title="a|b")
    assert md2.startswith("# a\\|b")


def test_16_zero_iou_census():
    """Law 16: disjoint predictions land in census.zero_iou."""
    env, _ = run(_fixture_text())
    assert env["census"]["zero_iou"] == 3
    p05 = [d for d in env["details"] if d["id"] == "p05"][0]
    assert p05["iou"] == 0.0 and p05["pass_at_050"] is False
    doc = _doc([_pred(truth=[0, 0, 10, 10], pred=[0, 30, 10, 40])])
    env2, _ = run(json.dumps(doc))
    assert env2["census"]["zero_iou"] == 1
    assert env2["overall"]["pass_rates"]["0.50"] == 0.0
    assert env2["verdict"] == "FAIL"


def test_17_main_runner_agrees():
    """Law 17: the standalone __main__ runner prints '17 passed'."""
    if os.environ.get("DBIC_PINS_CHILD"):
        return  # child process: the parent already asserted this law
    env = dict(os.environ, DBIC_PINS_CHILD="1")
    r = subprocess.run([sys.executable, os.path.abspath(__file__)],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().endswith("17 passed")
    assert r.stdout.count("ok test_") == 17


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print("%d passed" % len(tests))
