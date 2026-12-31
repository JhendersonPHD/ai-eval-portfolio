"""Pins for the wave-211 screenshot element-crop coverage tool.

One law per test, fixture math hand-verified + re-checked by an
independent script BEFORE pinning:
  coverage: el_right_clip 0.4 · el_frac_top 0.95 · el_top_clip 0.667 ·
            el_bot_clip 0.5 · el_left_clip 0.75 · el_off_* 0.0
  census:   desktop 6 (2F/2C/2O, 55.8) · tablet 3 (1F/2C/0O, 72.2) ·
            mobile 4 (2F/1C/1O, 68.8) · overall 63.6 · n 13
  fails (coverage asc, id asc): el_off_both, el_off_left, el_off_right,
            el_right_clip, el_bot_clip, el_top_clip, el_left_clip,
            el_frac_top
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "screenshot_crop_coverage.py"
EXAMPLE = ROOT / "tools" / "screenshot_crop_coverage_example.json"


def _load():
    spec = importlib.util.spec_from_file_location("scc_tool", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


scc = _load()
DOC = json.loads(EXAMPLE.read_text(encoding="utf-8"))
TMP = Path("/tmp/scc_pins_report.md")
CENSUS_KEYS = ("desktop", "tablet", "mobile")


def run(doc, *extra):
    src = Path("/tmp/scc_pins_in.json")
    src.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    import subprocess
    import sys
    p = subprocess.run(
        [sys.executable, str(TOOL), "--in", str(src), "--out", str(TMP),
         "--json", *extra],
        capture_output=True, text=True)
    return p


def run_env(doc, *extra):
    p = run(doc, *extra)
    return p, (json.loads(p.stdout) if p.stdout.strip() else None)


def base_doc():
    return json.loads(json.dumps(DOC))


# ---------------------------------------------------------------- laws

def test_01_schema_constant():
    assert scc.SCHEMA == "l3-portfolio/screenshot-crop-coverage/v1"


def test_02_validation_errors():
    d = base_doc()
    d["elements"] = []
    p, _ = run_env(d)
    assert p.returncode == 3 and "no_elements" in p.stderr
    d = base_doc()
    d["viewports"] = []
    p, _ = run_env(d)
    assert p.returncode == 3 and "no_viewports" in p.stderr
    d = base_doc()
    d["elements"][0]["viewport"] = "ghost"
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_viewport_ref" in p.stderr
    d = base_doc()
    d["elements"].append(json.loads(json.dumps(d["elements"][0])))
    p, _ = run_env(d)
    assert p.returncode == 3 and "dup_element" in p.stderr
    d = base_doc()
    d["viewports"].append(json.loads(json.dumps(d["viewports"][0])))
    p, _ = run_env(d)
    assert p.returncode == 3 and "dup_viewport" in p.stderr
    d = base_doc()
    d["viewports"][0]["width"] = 0
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_size" in p.stderr
    d = base_doc()
    d["elements"][0]["box"]["w"] = 0
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_box" in p.stderr
    d = base_doc()
    d["elements"][0]["box"]["x"] = "ten"
    p, _ = run_env(d)
    assert p.returncode == 3 and "bad_box" in p.stderr


def test_03_bucket_law_thresholds():
    assert scc.bucket_of(1280) == "desktop"
    assert scc.bucket_of(1024) == "desktop"
    assert scc.bucket_of(1023) == "tablet"
    assert scc.bucket_of(768) == "tablet"
    assert scc.bucket_of(767) == "mobile"
    assert scc.bucket_of(390) == "mobile"


def test_04_bucket_law_ignores_names():
    # a viewport NAMED mobile but 1280 wide is desktop (width law)
    d = base_doc()
    d["viewports"] = [{"name": "mobile 1280", "width": 1280, "height": 800}]
    d["elements"] = [{"id": "x", "viewport": "mobile 1280",
                      "box": {"x": 0, "y": 0, "w": 10, "h": 10}}]
    p, env = run_env(d)
    assert p.returncode == 0
    assert env["rows"][0]["bucket"] == "desktop"


def test_05_coverage_math():
    p, env = run_env(base_doc())
    cov = {r["id"]: r["coverage_pct"] for r in env["rows"]}
    assert cov["el_right_clip"] == 0.4
    assert cov["el_frac_top"] == 0.95
    assert cov["el_top_clip"] == 0.667
    assert cov["el_bot_clip"] == 0.5
    assert cov["el_left_clip"] == 0.75
    assert cov["el_off_right"] == 0.0
    assert cov["el_ok1"] == 1.0


def test_06_status_laws():
    p, env = run_env(base_doc())
    st = {r["id"]: r["status"] for r in env["rows"]}
    assert st["el_ok1"] == "FULLY_VISIBLE"
    assert st["el_frac_ok"] == "FULLY_VISIBLE"   # fractional box, exact fit
    assert st["el_right_clip"] == "CLIPPED"
    assert st["el_frac_top"] == "CLIPPED"        # 0.95 != 1.0 (no epsilon)
    assert st["el_off_both"] == "OFFSCREEN"


def test_07_clipped_sides_law():
    p, env = run_env(base_doc())
    sides = {r["id"]: r["clipped_sides"] for r in env["rows"]}
    assert sides["el_right_clip"] == "right"
    assert sides["el_off_both"] == "right+bottom"  # FIXED order
    assert sides["el_top_clip"] == "top"
    assert sides["el_bot_clip"] == "bottom"
    assert sides["el_left_clip"] == "left"
    assert sides["el_off_left"] == "left"
    assert sides["el_ok1"] == "(none)"


def test_08_census_law():
    p, env = run_env(base_doc())
    c = env["bucket_census"]
    assert set(c) == {"desktop", "tablet", "mobile"}
    assert c["desktop"] == {"n_elements": 6, "n_fully": 2, "n_clipped": 2,
                            "n_offscreen": 2, "mean_coverage_pct": 55.8}
    assert c["tablet"] == {"n_elements": 3, "n_fully": 1, "n_clipped": 2,
                           "n_offscreen": 0, "mean_coverage_pct": 72.2}
    assert c["mobile"] == {"n_elements": 4, "n_fully": 2, "n_clipped": 1,
                           "n_offscreen": 1, "mean_coverage_pct": 68.8}
    assert sum(v["n_elements"] for v in c.values()) == env["n_elements"]
    for v in c.values():
        assert v["n_fully"] + v["n_clipped"] + v["n_offscreen"] \
            == v["n_elements"]


def test_09_overall_mean():
    p, env = run_env(base_doc())
    assert env["overall_mean_coverage_pct"] == 63.6
    assert env["n_elements"] == 13
    assert env["n_viewports"] == 3


def test_10_envelope_laws():
    p, env = run_env(base_doc())
    md = TMP.read_text(encoding="utf-8")
    assert env["md_bytes"] == len(md.encode("utf-8"))
    import hashlib
    assert env["md_sha256"] == hashlib.sha256(md.encode("utf-8")).hexdigest()
    assert [r["id"] for r in env["rows"]] == [e["id"] for e in DOC["elements"]]
    for r in env["rows"]:
        assert set(r) == {"id", "viewport", "bucket", "coverage_pct",
                          "status", "clipped_sides"}


def test_11_summary_line_law():
    p, env = run_env(base_doc())
    md = TMP.read_text(encoding="utf-8")
    assert ("13 elements across 3 viewports: 5 fully visible, 5 clipped, "
            "3 offscreen. Mean coverage 63.6%.") in md


def test_12_md_escape_law():
    p, env = run_env(base_doc())
    md = TMP.read_text(encoding="utf-8")
    assert "desk \\| tab \\| phone" in md       # title pipes escaped
    assert "el\\|pipe" in md                    # element id escaped
    assert env["rows"][7]["id"] == "el|pipe"    # envelope keeps raw id


def test_13_failure_sort_law():
    p, env = run_env(base_doc())
    md = TMP.read_text(encoding="utf-8")
    ranks = [ln.split("|")[1].strip() for ln in md.splitlines()
             if ln.startswith("| ") and ln.split("|")[1].strip().isdigit()]
    fails = md.split("## Actionable failures")[1].split("## All elements")[0]
    order = [ln.split("|")[2].strip() for ln in fails.splitlines()
             if ln.startswith("| ") and ln.split("|")[2].strip()
             and not ln.split("|")[2].strip().isdigit()
             and "Element" not in ln and "---" not in ln]
    assert order == ["el_off_both", "el_off_left", "el_off_right",
                     "el_right_clip", "el_bot_clip", "el_top_clip",
                     "el_left_clip", "el_frac_top"]


def test_14_no_failure_placeholder():
    d = {"title": "all good", "viewports": [{"name": "v", "width": 1280,
                                             "height": 800}],
         "elements": [{"id": "a", "viewport": "v",
                       "box": {"x": 0, "y": 0, "w": 10, "h": 10}}]}
    p, env = run_env(d)
    assert p.returncode == 0
    md = TMP.read_text(encoding="utf-8")
    assert "_None — every element is fully visible._" in md


def test_15_zero_coverage_empty_bucket():
    d = {"title": "one bucket", "viewports": [{"name": "v", "width": 1280,
                                               "height": 800}],
         "elements": [{"id": "a", "viewport": "v",
                       "box": {"x": 0, "y": 0, "w": 10, "h": 10}}]}
    p, env = run_env(d)
    c = env["bucket_census"]
    assert c["tablet"]["mean_coverage_pct"] == 0.0
    assert c["mobile"]["n_elements"] == 0


def test_16_mirror_table_law():
    p, env = run_env(base_doc())
    md = TMP.read_text(encoding="utf-8")
    # per-viewport rows mirror the census text
    assert "| desktop | desk 1280 | 1280x800 | 6 | 2 | 2 | 2 | 55.8 |" in md
    assert "| **desktop (all)** | — | — | 6 | 2 | 2 | 2 | 55.8 |" in md
    assert "| mobile | phone 390 | 390x844 | 4 | 2 | 1 | 1 | 68.8 |" in md


def test_17_footer_law():
    p, env = run_env(base_doc())
    md = TMP.read_text(encoding="utf-8")
    assert md.rstrip().endswith(
        "screenshot-crop-coverage v1 · deterministic · zero-CDN")


def test_18_cli_rc_and_prefix():
    p, _ = run_env(base_doc())
    assert p.returncode == 0 and p.stderr.startswith("scc:")
    p2, _ = run_env({"title": 5, "viewports": [], "elements": []})
    assert p2.returncode == 3 and p2.stderr.startswith("scc:")


def test_19_cli_bad_json_and_io():
    import subprocess
    import sys
    bad = Path("/tmp/scc_pins_bad.json")
    bad.write_text("{oops", encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), "--in", str(bad),
                        "--out", str(TMP)], capture_output=True, text=True)
    assert p.returncode == 2 and "json_error" in p.stderr
    p = subprocess.run([sys.executable, str(TOOL), "--in", "/nope.json",
                        "--out", str(TMP)], capture_output=True, text=True)
    assert p.returncode == 2 and "unreadable input" in p.stderr


def test_20_usage_prefix_law():
    import subprocess
    import sys
    p = subprocess.run([sys.executable, str(TOOL), "--help"],
                       capture_output=True, text=True)
    assert p.returncode == 0
    assert p.stdout.startswith("usage: screenshot_crop_coverage.py")
    assert "screenshot-crop-coverage/v1" in p.stdout


def test_21_quiet_law():
    import subprocess
    import sys
    src = Path("/tmp/scc_pins_in.json")
    src.write_text(json.dumps(base_doc()), encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), "--in", str(src),
                        "--out", str(TMP), "--quiet"],
                       capture_output=True, text=True)
    assert p.returncode == 0 and p.stderr == ""


def test_22_determinism_law():
    import subprocess
    import sys
    src = Path("/tmp/scc_pins_in.json")
    src.write_text(json.dumps(base_doc()), encoding="utf-8")
    a, b = Path("/tmp/scc_pins_a.md"), Path("/tmp/scc_pins_b.md")
    for out in (a, b):
        p = subprocess.run([sys.executable, str(TOOL), "--in", str(src),
                            "--out", str(out), "--quiet"],
                           capture_output=True, text=True)
        assert p.returncode == 0
    assert a.read_bytes() == b.read_bytes()


def test_23_example_envelope_laws():
    import subprocess
    import sys
    p = subprocess.run([sys.executable, str(TOOL), "--in", str(EXAMPLE),
                        "--out", str(TMP), "--json"],
                       capture_output=True, text=True)
    env = json.loads(p.stdout)
    assert env["schema"] == scc.SCHEMA
    assert env["title"] == "Checkout page grounding coverage — desk | tab | phone"
    assert env["n_elements"] == 13 and env["n_viewports"] == 3
    assert env["overall_mean_coverage_pct"] == 63.6
    assert env["bucket_census"]["desktop"]["mean_coverage_pct"] == 55.8


def test_24_bucket_census_all_keys_even_empty_doc():
    d = {"title": "t", "viewports": [{"name": "v", "width": 500,
                                      "height": 700}],
         "elements": [{"id": "a", "viewport": "v",
                       "box": {"x": 0, "y": 0, "w": 5, "h": 5}}]}
    p, env = run_env(d)
    assert set(env["bucket_census"]) == {"desktop", "tablet", "mobile"}
    assert env["rows"][0]["bucket"] == "mobile"
    assert env["bucket_census"]["mobile"]["mean_coverage_pct"] == 100.0