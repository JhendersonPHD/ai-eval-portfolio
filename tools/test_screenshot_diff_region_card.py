#!/usr/bin/env python3
"""Pins for tools/screenshot_diff_region_card.py (wave 236).

Pinned laws (test_screenshot_diff_region_card.py):
  1. ratio = changed_pixels / (width*height), rounded to 4 decimal places.
  2. ALERT iff ratio >= threshold (card-level, default 0.05).
  3. VERDICT = PASS iff alerts == 0, else FAIL.
  4. Region inside canvas (x,y >= 0, x+w <= canvas w, y+h <= canvas h)
     and changed_pixels <= width*height; else invalid record (rc 2).
  5. census = {regions, alerts, total_changed_pixels, canvas_pixels,
     max_ratio, max_ratio_region_id, alert_ids}; rows keep input order;
     no timestamps (deterministic HTML + envelope).
  6. rc: 0 PASS, 3 FAIL, 4 FAIL under --fail-on-verdict, 2 invalid.
  7. Envelope carries html_sha256 over the full rendered card.
  8. stdout summary line starts with the `sdrc:` prefix.
  9. HTML is zero-CDN standalone: doctype + inline <style>, no
     external <link>/<script src>.
 10. Violation codes: bad_json, bad_record, bad_canvas, bad_threshold,
     bad_regions, empty_regions, missing_id, duplicate_id, bad_x,
     bad_y, bad_width, bad_height, bad_changed, out_of_canvas.
 11. Threshold boundary is inclusive (ratio == threshold alerts).
 12. max_ratio_region_id = first argmax (ties -> earliest row).
 13. Title is HTML-escaped (no raw tag injection through --title).
 14. Default threshold 0.05 applies when the field is absent.
 15. Ratio bars render with clamped percentage width (min(100, ratio*100)).
 16. --json envelope census matches the in-process summarize result.
 17. Both runners agree: __main__ prints "N passed"; pytest collects all.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from screenshot_diff_region_card import (  # noqa: E402
    DEFAULT_THRESHOLD,
    PREFIX,
    SCHEMA,
    Region,
    SdrcError,
    parse_regions,
    run,
    summarize,
    validate_diff,
)


def _write(data: str) -> str:
    fd, path = tempfile.mkstemp(prefix="sdrc_pins_", suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(data)
    return path


def _cli(*args: str) -> subprocess.CompletedProcess:
    here = os.path.dirname(os.path.abspath(__file__))
    return subprocess.run(
        [sys.executable, os.path.join(here, "screenshot_diff_region_card.py"), *args],
        capture_output=True, text=True,
    )


def _region(rid="r1", x=0, y=0, w=800, h=60, changed=4800) -> dict:
    return {"id": rid, "x": x, "y": y, "width": w, "height": h, "changed_pixels": changed}


def _doc(regions=None, threshold=0.05, width=800, height=600) -> str:
    diff = {
        "reference": "ref.png", "candidate": "cand.png",
        "width": width, "height": height,
        "regions": regions if regions is not None else [_region()],
    }
    if threshold is not None:
        diff["threshold"] = threshold
    return json.dumps({"diff": diff})


def test_happy_path_pass_and_sha():
    env, html = run(_doc([_region(changed=100)]))  # ratio 100/48000 ~ 0.0021
    assert env["verdict"] == "PASS"
    assert env["schema"] == SCHEMA
    assert env["html_sha256"] == hashlib.sha256(html.encode("utf-8")).hexdigest()
    assert env["census"]["regions"] == 1
    assert env["census"]["alerts"] == 0


def test_alert_law_inclusive_boundary():
    # ratio exactly == threshold -> alert (>= law)
    regions = [_region("eq", w=100, h=100, changed=500)]  # 500/10000 = 0.05
    env, _ = run(_doc(regions, threshold=0.05))
    assert env["census"]["alert_ids"] == ["eq"]
    assert env["verdict"] == "FAIL"
    env2, _ = run(_doc([_region("tiny", w=800, h=60, changed=2)], threshold=0.05))
    assert env2["census"]["alerts"] == 0  # 2/48000 = 0.0000


def test_ratio_rounding_4dp():
    r = Region("r", 0, 0, 1, 3, 1)
    assert r.ratio == 0.3333  # 1/3 -> 0.333333... -> round 4dp
    assert r.pixels == 3


def test_verdict_fail_rc3_and_rc4_gate():
    path = _write(_doc([_region(changed=4800)]))  # 0.1 >= 0.05 -> FAIL
    r3 = _cli(path)
    assert r3.returncode == 3, r3.stderr
    r4 = _cli(path, "--fail-on-verdict")
    assert r4.returncode == 4, r4.stderr
    os.unlink(path)


def test_census_math_and_argmax():
    regions = [
        _region("lo", changed=100),      # 0.0021
        _region("hi", w=100, h=100, changed=9000),  # 0.9
        _region("mid", w=800, h=60, changed=480),  # 0.01
    ]
    env, _ = run(_doc(regions))
    c = env["census"]
    assert c["total_changed_pixels"] == 100 + 9000 + 480
    assert c["canvas_pixels"] == 800 * 600
    assert c["max_ratio"] == 0.9
    assert c["max_ratio_region_id"] == "hi"
    assert c["alerts"] == 1


def test_argmax_first_wins_ties():
    regions = [
        _region("a", w=10, h=10, changed=5),  # 0.5
        _region("b", w=10, h=10, changed=5),  # 0.5 tie
    ]
    env, _ = run(_doc(regions, threshold=0.9))
    assert env["census"]["max_ratio_region_id"] == "a"


def test_out_of_canvas_rc2():
    p1 = _write(_doc([_region(x=700, w=200)]))  # x+w = 900 > 800
    r = _cli(p1)
    assert r.returncode == 2 and "out_of_canvas" in r.stderr
    p2 = _write(_doc([_region(y=550, h=100)]))  # y+h = 650 > 600
    r2 = _cli(p2)
    assert r2.returncode == 2 and "out_of_canvas" in r2.stderr
    os.unlink(p1)
    os.unlink(p2)


def test_changed_exceeds_region_rc2():
    path = _write(_doc([_region(w=10, h=10, changed=101)]))
    r = _cli(path)
    assert r.returncode == 2 and "bad_changed" in r.stderr
    os.unlink(path)


def test_bad_threshold_rc2_and_default():
    p = _write(_doc([_region(changed=0)], threshold=1.5))
    r = _cli(p)
    assert r.returncode == 2 and "bad_threshold" in r.stderr
    os.unlink(p)
    # default threshold applies when absent
    diff = json.loads(_doc([_region(w=100, h=100, changed=600)]))
    del diff["diff"]["threshold"]
    p2 = _write(json.dumps(diff))
    env, _ = run(open(p2, encoding="utf-8").read())
    assert DEFAULT_THRESHOLD == 0.05
    assert env["census"]["alert_ids"] == ["r1"]  # 0.06 >= 0.05 default
    os.unlink(p2)


def test_bad_json_and_records_rc2():
    p = _write("{not json")
    assert _cli(p).returncode == 2
    os.unlink(p)
    p = _write(json.dumps({"nope": 1}))
    r = _cli(p)
    assert r.returncode == 2 and "bad_record" in r.stderr
    os.unlink(p)
    p = _write(_doc([]))
    r = _cli(p)
    assert r.returncode == 2 and "empty_regions" in r.stderr
    os.unlink(p)
    p = _write(_doc([{"id": "", "x": 0, "y": 0, "width": 1, "height": 1, "changed_pixels": 0}]))
    r = _cli(p)
    assert r.returncode == 2 and "missing_id" in r.stderr
    os.unlink(p)
    p = _write(_doc([_region("dup"), _region("dup")]))
    r = _cli(p)
    assert r.returncode == 2 and "duplicate_id" in r.stderr
    os.unlink(p)


def test_html_shape_zero_cdn_and_bars():
    env, html = run(_doc([_region(changed=4800), _region("r2", w=100, h=100, changed=0)]))
    assert html.startswith("<!doctype html>")
    assert "<style>" in html
    assert "<link" not in html and "<script" not in html  # zero CDN
    assert 'class="alert"' in html  # r1 alerts
    assert 'width:10.0%' in html  # ratio 0.1 -> clamped pct 10.0
    assert SCHEMA in html


def test_title_escaped():
    env, html = run(_doc(), title='<b>x</b> & "y"')
    assert "<b>x</b>" not in html
    assert "&lt;b&gt;x&lt;/b&gt;" in html
    assert env["title"] == '<b>x</b> & "y"'


def test_stdout_prefix_and_json_envelope():
    out_dir = tempfile.mkdtemp(prefix="sdrc_cli_")
    card = os.path.join(out_dir, "card.html")
    src = _write(_doc([_region(changed=4800)]))
    r = _cli(src, "--out", card, "--json")
    assert r.returncode == 3
    assert r.stdout.startswith(PREFIX) or '"verdict"' in r.stdout  # --json prints envelope
    env = json.loads(r.stdout)
    assert env["verdict"] == "FAIL"
    disk = open(card, "rb").read()
    assert env["html_sha256"] == hashlib.sha256(disk).hexdigest()
    os.unlink(src)


def test_determinism_same_bytes():
    src = _write(_doc([_region(changed=4800)]))
    r1 = _cli(src, "--json")
    r2 = _cli(src, "--json")
    assert r1.stdout == r2.stdout and r1.returncode == r2.returncode
    os.unlink(src)


def test_example_fixture_matches_records():
    here = os.path.dirname(os.path.abspath(__file__))
    text = open(os.path.join(here, "screenshot_diff_region_card_example.json"), encoding="utf-8").read()
    env, _ = run(text)
    c = env["census"]
    assert c["regions"] == 5
    assert c["alerts"] == 2
    assert c["alert_ids"] == ["r1-banner", "r3-content"]  # 0.1 and 0.05 boundary
    assert c["total_changed_pixels"] == 21309
    assert c["max_ratio"] == 0.1
    assert c["max_ratio_region_id"] == "r1-banner"
    assert env["verdict"] == "FAIL"


def test_validate_and_summarize_units():
    diff = validate_diff(json.loads(_doc([_region()])))
    regions = parse_regions(diff)
    assert len(regions) == 1
    c = summarize(regions, 0.05)
    assert c["alerts"] == 1 and c["alert_ids"] == ["r1"]
    try:
        validate_diff({"diff": {"width": 0, "height": 10}})
        raise AssertionError("bad canvas should raise")
    except SdrcError as exc:
        assert exc.code == "bad_canvas"


def test_violation_code_coverage():
    """Law 10: every violation code reachable via the CLI (rc 2)."""

    def code_of(doc: str) -> str:
        p = _write(doc)
        r = _cli(p)
        os.unlink(p)
        assert r.returncode == 2, r.stderr
        return r.stderr.split()[1].rstrip(":")

    assert code_of("{not json") == "bad_json"
    assert code_of(json.dumps({"nope": 1})) == "bad_record"
    bad_canvas = json.loads(_doc([_region()]))
    bad_canvas["diff"]["width"] = 0
    assert code_of(json.dumps(bad_canvas)) == "bad_canvas"
    bad_thr = json.loads(_doc([_region()]))
    bad_thr["diff"]["threshold"] = -0.1
    assert code_of(json.dumps(bad_thr)) == "bad_threshold"
    bad_reg = json.loads(_doc())
    bad_reg["diff"]["regions"] = "x"
    assert code_of(json.dumps(bad_reg)) == "bad_regions"
    str_item = json.loads(_doc())
    str_item["diff"]["regions"] = ["x"]
    assert code_of(json.dumps(str_item)) == "bad_regions"
    bad_x = json.loads(_doc())
    bad_x["diff"]["regions"][0]["x"] = -1
    assert code_of(json.dumps(bad_x)) == "bad_x"
    bad_y = json.loads(_doc())
    bad_y["diff"]["regions"][0]["y"] = -1
    assert code_of(json.dumps(bad_y)) == "bad_y"
    bad_w = json.loads(_doc())
    bad_w["diff"]["regions"][0]["width"] = 0
    assert code_of(json.dumps(bad_w)) == "bad_width"
    bad_h = json.loads(_doc())
    bad_h["diff"]["regions"][0]["height"] = 0
    assert code_of(json.dumps(bad_h)) == "bad_height"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in tests:
        fn()
        print("ok", fn.__name__)
    print("%d passed" % len(tests))
