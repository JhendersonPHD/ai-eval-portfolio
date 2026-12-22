#!/usr/bin/env python3
"""17 pins for tools/cua_iou_calibration_card.py (wave 233).

Coverage: census + resolution order law, per-resolution stats, histogram
bucket law + boundaries, miss-threshold boundary, ceiling boundary +
verdict law, peak bucket law, row-order irrelevance, error taxonomy
(bad_iou, bad_resolution, bad_sample_id, duplicate_row, bad_field_count,
empty_rows, bad_header), envelope + html_sha256 + schema, title/escape +
zero-CDN law, rc law, stdout law, determinism, stdlib-only scan.
"""
from __future__ import annotations

import ast
import hashlib
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cua_iou_calibration_card as ioucal  # noqa: E402

EXAMPLE = (HERE / "cua_iou_calibration_card_example.csv").read_text()

PASS_CSV = (
    "resolution,sample_id,iou\n"
    "1280x720,s1,0.9\n"
    "1280x720,s2,0.8\n"
    "1280x720,s3,0.7\n"
    "1280x720,s4,0.6\n"
)


def test_example_census_verdict_order_and_stats():
    env, _html = ioucal.run(EXAMPLE)
    assert env["schema"] == "l3-portfolio/cua-iou-calibration-card/v1"
    assert env["verdict"] == "FAIL"
    assert env["census"] == {"resolutions": 3, "samples": 12, "misses": 5}
    assert env["title"] == ioucal.DEFAULT_TITLE
    rows = env["resolutions"]
    # Resolution order law: pixels asc (640*360=230400 < 480*640=307200
    # < 1280*720=921600), NOT string order.
    assert [r["resolution"] for r in rows] == ["640x360", "480x640",
                                               "1280x720"]
    assert rows[0] == {
        "resolution": "640x360", "samples": 4, "mean_iou": 0.593,
        "miss_rate": 0.25, "misses": 1, "peak_bucket": "[0.4,0.5)",
        "within_ceiling": True,
        "histogram": [0, 0, 0, 0, 1, 1, 1, 1, 0, 0],
    }
    assert rows[1]["mean_iou"] == 0.335
    assert rows[1]["miss_rate"] == 1.0
    assert rows[1]["within_ceiling"] is False
    assert rows[2]["mean_iou"] == 0.797
    assert rows[2]["miss_rate"] == 0.0
    assert rows[2]["within_ceiling"] is True
    for r in rows:
        assert sum(r["histogram"]) == r["samples"]


def test_bucket_law_and_boundaries():
    assert ioucal.bucket_index(0.0) == 0
    assert ioucal.bucket_index(0.3) == 3       # floor law
    assert ioucal.bucket_index(0.699) == 6
    assert ioucal.bucket_index(0.7) == 7       # float trap pinned
    assert ioucal.bucket_index(1.0) == 9       # capped
    assert ioucal.bucket_label(0) == "[0.0,0.1)"
    assert ioucal.bucket_label(9) == "[0.9,1.0]"


def test_miss_threshold_boundary():
    # 0.5 hits, 0.499 misses (MISS_THRESHOLD law).
    env, _ = ioucal.run("resolution,sample_id,iou\n640x360,s1,0.5\n")
    assert env["census"]["misses"] == 0
    assert env["verdict"] == "PASS"
    env2, _ = ioucal.run("resolution,sample_id,iou\n640x360,s1,0.499\n")
    assert env2["census"]["misses"] == 1


def test_ceiling_boundary_and_verdict_law():
    # miss_rate exactly 0.25 -> within_ceiling True; 1/3 -> False.
    rows4 = ("resolution,sample_id,iou\n640x360,s1,0.6\n640x360,s2,0.6\n"
             "640x360,s3,0.6\n640x360,s4,0.1\n")
    env, _ = ioucal.run(rows4)
    assert env["resolutions"][0]["miss_rate"] == 0.25
    assert env["resolutions"][0]["within_ceiling"] is True
    assert env["verdict"] == "PASS"
    rows3 = ("resolution,sample_id,iou\n640x360,s1,0.6\n640x360,s2,0.6\n"
             "640x360,s3,0.1\n")
    env2, _ = ioucal.run(rows3)
    assert env2["resolutions"][0]["miss_rate"] == 0.333
    assert env2["resolutions"][0]["within_ceiling"] is False
    assert env2["verdict"] == "FAIL"


def test_peak_bucket_law_first_maximum():
    # Two buckets tie at 1: peak is the FIRST (lowest) index; label law.
    env, _ = ioucal.run(
        "resolution,sample_id,iou\n"
        "640x360,s1,0.45\n640x360,s2,0.65\n"
        "640x360,s3,0.95\n")
    r = env["resolutions"][0]
    assert r["histogram"] == [0, 0, 0, 0, 1, 0, 1, 0, 0, 1]
    assert r["peak_bucket"] == "[0.4,0.5)"


def test_resolution_order_law_pixels_vs_string():
    # String order would put 1280x720 first; pixel order must not.
    env, _ = ioucal.run(
        "resolution,sample_id,iou\n"
        "1280x720,s1,0.9\n"
        "300x200,s2,0.9\n")
    assert [r["resolution"] for r in env["resolutions"]] == ["300x200",
                                                             "1280x720"]


def test_row_order_irrelevance():
    env_a, html_a = ioucal.run(EXAMPLE)
    lines = EXAMPLE.splitlines()
    shuffled = "\n".join([lines[0]] + list(reversed(lines[1:])) + [""])
    env_b, html_b = ioucal.run(shuffled)
    assert env_a == env_b
    assert html_a == html_b


def test_bad_iou():
    for bad in ("1.2", "-0.1", "abc"):
        try:
            ioucal.run("resolution,sample_id,iou\n640x360,s1,%s\n" % bad)
            raise AssertionError("expected bad_iou for %r" % bad)
        except ioucal.IoucalError as e:
            assert e.code == "bad_iou"


def test_bad_resolution_and_sample_id():
    for bad_res in ("720p", "", "0x100", "1280x0"):
        try:
            ioucal.run("resolution,sample_id,iou\n%s,s1,0.5\n" % bad_res)
            raise AssertionError("expected bad_resolution for %r" % bad_res)
        except ioucal.IoucalError as e:
            assert e.code == "bad_resolution"
    try:
        ioucal.run("resolution,sample_id,iou\n640x360,,0.5\n")
        raise AssertionError("expected bad_sample_id")
    except ioucal.IoucalError as e:
        assert e.code == "bad_sample_id"


def test_duplicate_row():
    try:
        ioucal.run("resolution,sample_id,iou\n"
                   "640x360,s1,0.5\n640x360,s1,0.9\n")
        raise AssertionError("expected duplicate_row")
    except ioucal.IoucalError as e:
        assert e.code == "duplicate_row"


def test_empty_header_and_field_count():
    for text, code in (("", "empty_rows"),
                       ("\n\n", "empty_rows"),
                       ("resolution,sample_id\n640x360,s1\n",
                        "bad_header"),
                       ("resolution,sample_id,iou\n640x360,s1\n",
                        "bad_field_count"),
                       ("resolution,sample_id,iou\n640x360,s1,0.5,x\n",
                        "bad_field_count")):
        try:
            ioucal.run(text)
            raise AssertionError("expected %s for %r" % (code, text))
        except ioucal.IoucalError as e:
            assert e.code == code, e.code


def test_envelope_keys_sha256_and_schema():
    env, html = ioucal.run(EXAMPLE)
    assert set(env) == {"schema", "title", "census", "resolutions",
                        "verdict", "html_sha256"}
    assert set(env["census"]) == {"resolutions", "samples", "misses"}
    for r in env["resolutions"]:
        assert set(r) == {"resolution", "samples", "mean_iou", "miss_rate",
                          "misses", "peak_bucket", "within_ceiling",
                          "histogram"}
    assert env["html_sha256"] == hashlib.sha256(
        html.encode("utf-8")).hexdigest()
    assert env["schema"] == ioucal.SCHEMA


def test_title_override_and_escaping():
    env, html = ioucal.run(EXAMPLE, title="A < b & c > d")
    assert env["title"] == "A < b & c > d"
    assert "A &lt; b &amp; c &gt; d" in html


def test_zero_cdn_law():
    _env, html = ioucal.run(EXAMPLE)
    # Zero-CDN law: no <script>, no <link>, no src=; http appears ONLY
    # inside the SVG xmlns.
    assert "<script" not in html
    assert "<link" not in html
    assert "src=" not in html
    assert html.count("http") == html.count(ioucal.SVG_NS)
    assert "<!doctype html>" in html
    assert 'role="img"' in html


def test_rc_laws():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "in.csv"
        p.write_text(EXAMPLE)
        r_fail = subprocess.run(
            [sys.executable, str(HERE / "cua_iou_calibration_card.py"),
             str(p)], capture_output=True, text=True)
        assert r_fail.returncode == 3
        p.write_text(PASS_CSV)
        r_pass = subprocess.run(
            [sys.executable, str(HERE / "cua_iou_calibration_card.py"),
             str(p)], capture_output=True, text=True)
        assert r_pass.returncode == 0
        p.write_text(EXAMPLE)
        r_fov = subprocess.run(
            [sys.executable, str(HERE / "cua_iou_calibration_card.py"),
             str(p), "--fail-on-verdict"], capture_output=True, text=True)
        assert r_fov.returncode == 4
        p.write_text(PASS_CSV)
        r_fov_pass = subprocess.run(
            [sys.executable, str(HERE / "cua_iou_calibration_card.py"),
             str(p), "--fail-on-verdict"], capture_output=True, text=True)
        assert r_fov_pass.returncode == 0
        p.write_text("resolution,sample_id,iou\n720p,s1,0.5\n")
        r_bad = subprocess.run(
            [sys.executable, str(HERE / "cua_iou_calibration_card.py"),
             str(p)], capture_output=True, text=True)
        assert r_bad.returncode == 2
        assert "bad_resolution" in r_bad.stderr
        r_missing = subprocess.run(
            [sys.executable, str(HERE / "cua_iou_calibration_card.py"),
             str(pathlib.Path(td) / "nope.csv")],
            capture_output=True, text=True)
        assert r_missing.returncode == 2
        assert "bad_input" in r_missing.stderr


def test_stdout_laws():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "in.csv"
        p.write_text(EXAMPLE)
        base = [sys.executable, str(HERE / "cua_iou_calibration_card.py"),
                str(p)]
        r_html = subprocess.run(base, capture_output=True, text=True)
        out_path = pathlib.Path(td) / "card.html"
        r_out = subprocess.run(base + ["--out", str(out_path)],
                               capture_output=True, text=True)
        assert out_path.read_text() == r_html.stdout
        assert "wrote" in r_out.stderr
        assert r_out.stdout == r_html.stdout
        r_json = subprocess.run(base + ["--json"],
                                capture_output=True, text=True)
        env = json.loads(r_json.stdout)
        assert env["verdict"] == "FAIL"
        assert env["html_sha256"] == hashlib.sha256(
            r_html.stdout.encode("utf-8")).hexdigest()


def test_determinism_and_stdlib_only():
    _, html1 = ioucal.run(EXAMPLE)
    _, html2 = ioucal.run(EXAMPLE)
    assert html1 == html2
    assert "202" not in html1.replace(SCHEMA_YEARS, "")  # no timestamps
    src = pathlib.Path(HERE / "cua_iou_calibration_card.py").read_text()
    mods = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    allowed = {"argparse", "hashlib", "json", "sys", "__future__"}
    assert mods <= allowed, mods - allowed


SCHEMA_YEARS = ioucal.SCHEMA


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
