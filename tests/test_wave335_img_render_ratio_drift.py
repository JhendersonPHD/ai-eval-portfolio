"""tests for scripts/img_render_ratio_drift_cli.py (mm2 wave 335) — 9 pins.

Loaded in-process with an importlib spec (the sibling W112-W117 idiom) so
main(argv) runs against tmp_path fixtures only. The AUDIT path is pure stdlib:
no browser, no network, no repo tree copied. ``--capture`` needs Chromium and
is exercised live in the wave log, never here.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "img_render_ratio_drift_cli.py"


def _load():
    spec = _ilu.spec_from_file_location("w335_irrd", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ird = _load()


def _run(argv: List[str]) -> Tuple[int, Dict[str, Any], str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = ird.main(argv)
    text = out.getvalue()
    return rc, (json.loads(text) if text.strip().startswith("{") else {}), err.getvalue()


def _meta(tmp_path: Path, images: List[Dict[str, Any]]) -> str:
    p = tmp_path / "images.json"
    p.write_text(json.dumps({"schema": ird.INPUT_SCHEMA, "images": images},
                            indent=1), encoding="utf-8")
    return str(p)


def _laws(rep: Dict[str, Any]) -> List[str]:
    return sorted(f["law"] for f in rep["findings"])


def _adv(rep: Dict[str, Any]) -> List[str]:
    return sorted(a["law"] for a in rep["advisories"])


# 1. the exact drift/crop/bar arithmetic of D1/D2/D3, each independently.
def test_ratio_law_arithmetic(tmp_path: Path) -> None:
    meta = _meta(tmp_path, [
        {"page": "d.html", "src": "hero.png", "intrinsic_width": 1600,
         "intrinsic_height": 900, "rendered_width": 1600,
         "rendered_height": 600, "complete": True},
        {"page": "c.html", "src": "portrait.webp", "intrinsic_width": 900,
         "intrinsic_height": 1600, "rendered_width": 300,
         "rendered_height": 300, "object_fit": "cover", "complete": True},
        {"page": "b.html", "src": "wide.png", "intrinsic_width": 2400,
         "intrinsic_height": 800, "rendered_width": 600,
         "rendered_height": 600, "object_fit": "contain", "complete": True},
    ])
    rc, rep, _ = _run(["--input", meta, "--json"])
    assert rc == 1 and rep["rc"] == 1
    assert _laws(rep) == ["D1", "D2", "D3"]
    by = {f["law"]: f for f in rep["findings"]}
    # 16:9 into 8:3 -> rendered ratio is 1.5x the intrinsic: 50% drift.
    assert by["D1"]["drift_percent"] == 50.0
    assert by["D1"]["scale"] == 1.5 and by["D1"]["object_fit"] == "fill"
    # cover scales 900x1600 by 1/3 -> 300x533: 233 of 533 height discarded.
    assert by["D2"]["axis_loss_percent"] == 43.75
    # contain scales 2400x800 by 1/4 -> 600x200 in a 600x600 box: 2/3 bars.
    assert by["D3"]["bar_percent"] == 66.667
    assert rep["census"]["by_fit"] == {"absent": 1, "contain": 1, "cover": 1}


# 2. a uniform (drift-0) render is silent on D1 but still reports A2 (wrong
#    CLS reservation) and A3 (object-fit:none overflow) — orthogonal to drift.
def test_zero_drift_still_reports_orthogonal_advisories(tmp_path: Path) -> None:
    meta = _meta(tmp_path, [
        {"page": "h.html", "src": "thumb.png", "intrinsic_width": 1200,
         "intrinsic_height": 800, "rendered_width": 600,
         "rendered_height": 400, "attr_width": 1200, "attr_height": 1200,
         "complete": True},
        {"page": "n.html", "src": "badge.png", "intrinsic_width": 200,
         "intrinsic_height": 200, "rendered_width": 100,
         "rendered_height": 100, "object_fit": "none", "complete": True},
    ])
    rc, rep, _ = _run(["--input", meta, "--json"])
    assert rc == 0, rep["findings"]
    assert _laws(rep) == [] and _adv(rep) == ["A2", "A3"]
    assert rep["census"]["measured"] == 0  # drift <= tol never counted
    a2 = [a for a in rep["advisories"] if a["law"] == "A2"][0]
    assert a2["hint_drift_percent"] == 50.0
    a3 = [a for a in rep["advisories"] if a["law"] == "A3"][0]
    assert a3["clipped_percent"] == [50.0, 50.0]


# 3. D4 collapsed box, D5 undecoded asset, D6 impossible measurement.
def test_measurement_and_asset_laws(tmp_path: Path) -> None:
    meta = _meta(tmp_path, [
        {"page": "z.html", "src": "zero.png", "intrinsic_width": 800,
         "intrinsic_height": 600, "rendered_width": 0.4,
         "rendered_height": 300, "complete": True},
        {"page": "g.html", "src": "gone.png", "intrinsic_width": 0,
         "intrinsic_height": 0, "rendered_width": 640,
         "rendered_height": 360, "complete": False},
        {"page": "s.html", "src": "stale.png", "intrinsic_width": 800,
         "intrinsic_height": 600, "rendered_width": 900000,
         "rendered_height": 700000, "complete": True},
    ])
    rc, rep, _ = _run(["--input", meta, "--json"])
    assert rc == 1
    assert _laws(rep) == ["D4", "D5", "D6"]
    assert rep["census"]["undecoded"] == 1 and rep["census"]["impossible"] == 1
    d5 = [f for f in rep["findings"] if f["law"] == "D5"][0]
    assert "complete=false" in d5["detail"]


# 4. hidden records are census'd, never convicted by a ratio law; a hidden
#    broken asset still gets D5.
def test_hidden_records_are_skipped_by_ratio_laws(tmp_path: Path) -> None:
    meta = _meta(tmp_path, [
        {"page": "p.html", "src": "unused.png", "intrinsic_width": 1600,
         "intrinsic_height": 900, "rendered_width": 0, "rendered_height": 0,
         "hidden": True, "complete": True},
        {"page": "p.html", "src": "deadhidden.png", "intrinsic_width": 0,
         "intrinsic_height": 0, "rendered_width": 0, "rendered_height": 0,
         "hidden": True, "complete": False},
    ])
    rc, rep, _ = _run(["--input", meta, "--json"])
    assert rc == 1
    assert _laws(rep) == ["D5"]
    assert rep["findings"][0]["src"] == "deadhidden.png"
    assert rep["census"]["hidden"] == 2 and rep["census"]["measured"] == 0


# 5. the gate knobs actually move the verdicts: high tol mutes everything,
#    max-crop turns A1 into D2, strict-advisories flips rc.
def test_knob_sensitivity_and_strict_flip(tmp_path: Path) -> None:
    meta = _meta(tmp_path, [
        {"page": "c.html", "src": "a.webp", "intrinsic_width": 1000,
         "intrinsic_height": 1000, "rendered_width": 1000,
         "rendered_height": 900, "object_fit": "cover", "complete": True},
    ])
    # drift 11.11%: over the default tol, under the default max-crop -> A1
    rc, rep, _ = _run(["--input", meta, "--json"])
    assert rc == 0 and _laws(rep) == [] and _adv(rep) == ["A1"]
    a1 = rep["advisories"][0]
    assert a1["axis_loss_percent"] == 10.0
    # tightening max-crop below the drift makes it a convicted crop loss
    rc, rep, _ = _run(["--input", meta, "--json", "--max-crop", "5"])
    assert rc == 1 and _laws(rep) == ["D2"]
    # a tol above the drift mutes every ratio law, finding or advisory
    rc, rep, _ = _run(["--input", meta, "--json", "--tol", "50",
                       "--max-drift", "60"])
    assert rc == 0 and _laws(rep) == [] and _adv(rep) == []
    # strict-advisories flips an advisory-only report to rc 1
    rc, rep, _ = _run(["--input", meta, "--json", "--strict-advisories"])
    assert rc == 1 and rep["rc"] == 1


# 6. the rc-2 input matrix: every malformed input is refused, never half-run.
def test_input_law_matrix(tmp_path: Path) -> None:
    good = _meta(tmp_path, [{"page": "a", "src": "x", "intrinsic_width": 10,
                             "intrinsic_height": 10, "rendered_width": 10,
                             "rendered_height": 10, "complete": True}])
    cases = [
        (["--input", str(tmp_path / "nope.json")], "not a file"),
        (["--input", str(tmp_path)], "not a file"),
        ([], "pass --input"),
    ]
    for argv, needle in cases:
        rc, _, err = _run(argv)
        assert rc == 2, argv
        assert needle in err, (argv, err)
    empty = tmp_path / "empty.json"
    empty.write_text('{"images": []}', encoding="utf-8")
    junk = tmp_path / "junk.json"
    junk.write_text("{not json", encoding="utf-8")
    scalar = tmp_path / "scalar.json"
    scalar.write_text("5", encoding="utf-8")
    badfit = tmp_path / "badfit.json"
    badfit.write_text(json.dumps(
        {"images": [{"page": "a", "src": "x", "intrinsic_width": 1,
                     "intrinsic_height": 1, "rendered_width": 1,
                     "rendered_height": 1, "object_fit": "stretch"}]}),
        encoding="utf-8")
    badnum = tmp_path / "badnum.json"
    badnum.write_text(json.dumps(
        {"images": [{"page": "a", "src": "x", "intrinsic_width": "wide",
                     "intrinsic_height": 1, "rendered_width": 1,
                     "rendered_height": 1}]}), encoding="utf-8")
    for p, why in ((empty, "empty"), (junk, "JSON"), (scalar, "object"),
                   (badfit, "vocabulary"), (badnum, "finite number")):
        rc, _, err = _run(["--input", str(p)])
        assert rc == 2, (p.name, why)
        assert "law:" in err, (p.name, err)
    # knob laws
    for argv in (["--input", good, "--tol", "0"],
                 ["--input", good, "--max-drift", "0.1"],
                 ["--input", good, "--min-box-px", "-1"],
                 ["--input", good, "--viewport", "wide"],
                 ["--input", good, "--dpr", "0"]):
        rc, _, err = _run(argv)
        assert rc == 2, argv
        assert ("knob:" in err or "law:" in err), (argv, err)


# 7. air gap: a private-network address inside the METADATA is rc 3, and the
#    offending value is never echoed back.
def test_metadata_private_address_is_boundary_rc3(tmp_path: Path) -> None:
    ip = "%d.%d.%d.%d" % (ird._OCT[2], 168, 1, 20)  # 192.168.1.20 assembled
    meta = _meta(tmp_path, [
        {"page": "leak.html", "src": "http://%s/x.png" % ip,
         "intrinsic_width": 100, "intrinsic_height": 100,
         "rendered_width": 100, "rendered_height": 100, "complete": True}])
    rc, _, err = _run(["--input", meta, "--json"])
    assert rc == 3, err
    assert ip not in err and "private-network" in err
    # a decimal that merely looks like a prefix must NOT trip it (W324 lesson)
    plain = _meta(tmp_path, [
        {"page": "10.5pt.html", "src": "a.png", "intrinsic_width": 100,
         "intrinsic_height": 100, "rendered_width": 100,
         "rendered_height": 100, "complete": True}])
    rc, _, err = _run(["--input", plain, "--json"])
    assert rc == 0, err


# 8. subprocess boundary: protected trees and raw LAN quads in argv are
#    refused rc 3 BEFORE any file I/O, and the path is never echoed.
def test_argv_boundary_refusals() -> None:
    home = str(Path.home())
    for token in ("Z" + "Work", "Pro" + "bate"):
        proc = subprocess.run([sys.executable, str(SCRIPT), "--capture",
                              "%s/%s" % (home, token), "--out", "/tmp/none"],
                              capture_output=True, text=True, timeout=60)
        assert proc.returncode == 3, (token, proc.stderr)
        assert token not in proc.stderr and home not in proc.stderr
    proc = subprocess.run([sys.executable, str(SCRIPT), "--input",
                          "10.5pt-of-plain-text.json"],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 2, proc.stderr  # not a boundary hit: no such file
    proc = subprocess.run([sys.executable, str(SCRIPT), "--capture",
                          "192.168.1.20/site"], capture_output=True,
                          text=True, timeout=60)
    assert proc.returncode == 3 and "192.168" not in proc.stderr, proc.stderr


# 9. byte determinism + the write paths; a bare record list is accepted too.
def test_determinism_and_outputs(tmp_path: Path) -> None:
    p = tmp_path / "images.json"
    p.write_text(json.dumps([
        {"page": "d.html", "src": "hero.png", "intrinsic_width": 1600,
         "intrinsic_height": 900, "rendered_width": 1600,
         "rendered_height": 600, "complete": True},
        {"page": "c.html", "src": "p.webp", "intrinsic_width": 900,
         "intrinsic_height": 1600, "rendered_width": 300,
         "rendered_height": 300, "object_fit": "cover", "complete": True},
    ]), encoding="utf-8")
    j1, md1 = tmp_path / "r1.json", tmp_path / "r1.md"
    j2, md2 = tmp_path / "r2.json", tmp_path / "r2.md"
    for j, md in ((j1, md1), (j2, md2)):
        rc, _, _ = _run(["--input", str(p), "--json-out", str(j),
                        "--md-out", str(md)])
        assert rc == 1
    assert j1.read_bytes() == j2.read_bytes()
    assert md1.read_bytes() == md2.read_bytes()
    text = md1.read_text(encoding="utf-8")
    assert "D1 fill_distortion" in text and "D2 crop_axis_loss" in text
    assert "img-render-ratio-drift/v1" in text
    # capture must not land inside the tree it measures
    site = tmp_path / "site"
    site.mkdir()
    (site / "a.html").write_text("<html><body><img src='x.png'></body></html>",
                                encoding="utf-8")
    rc, _, err = _run(["--capture", str(site), "--out", str(site / "runs")])
    assert rc == 2 and "inside the captured tree" in err
    rc, _, err = _run(["--capture", str(tmp_path / "missing"), "--out",
                       str(tmp_path / "runs")])
    assert rc == 2 and "not a directory" in err
    empty = tmp_path / "empty-site"
    empty.mkdir()
    rc, _, err = _run(["--capture", str(empty), "--out",
                      str(tmp_path / "runs2")])
    assert rc == 2 and "no HTML" in err
