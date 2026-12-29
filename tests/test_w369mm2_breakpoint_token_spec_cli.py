#!/usr/bin/env python3
"""W369 mm2 — offline tests for scripts/breakpoint_token_spec_cli.py.

Pure tmp_path fixtures, no network, no clock. Five tests:
  1. every law joins on one hand-built spec (S1 spacing + S1 touch + S2
     inversion + S3 collapse/gap + S4 shrink + T1 undersize + T2 hairline
     + A1 exempt) and findings sort law-major
  2. clean ladder + compliant targets -> rc 0; --strict-advisories -> rc 1;
     two identical invocations are byte-identical JSON
  3. input-law matrix: vacuous scale, undeclared viewport key, duplicate
     viewport name, required viewport absent, bad knobs, bad target dim,
     non-JSON file
  4. boundary rc 3: protected tree (literal assembled at runtime; the path
     must NEVER reach stderr), RFC1918 in --file, banned word in CONTENT
     with the token redacted
  5. unit probes: resolve_len rem/em/px/auto/calc and sfw whole-word rules
"""

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "scripts" / "breakpoint_token_spec_cli.py"

sys.path.insert(0, str(CLI.parent))
import breakpoint_token_spec_cli as bts  # noqa: E402

CLEAN = {
    "viewports": [{"name": "mobile", "min_width": 0},
                  {"name": "tablet", "min_width": 768},
                  {"name": "desktop", "min_width": 1280}],
    "spacing_scale": {
        "mobile": {"space-1": "4px", "space-2": "8px", "space-3": "12px",
                   "space-4": "16px"},
        "tablet": {"space-1": "4px", "space-2": "8px", "space-3": "12px",
                   "space-4": "16px"},
        "desktop": {"space-1": "4px", "space-2": "8px", "space-3": "16px",
                    "space-4": "24px"},
    },
    "touch_targets": {
        "mobile": {"button": {"width": 44, "height": 44},
                   "tag": {"width": 24, "height": 24, "inline": True}},
        "tablet": {"button": {"width": 48, "height": 48}},
    },
}


def run(tmp: Path, spec: dict, *extra: str) -> subprocess.CompletedProcess:
    f = tmp / "spec.json"
    f.write_text(json.dumps(spec), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(CLI), "--file", str(f), *extra],
        capture_output=True, text=True)


def report_of(tmp: Path, spec: dict, *extra: str) -> dict:
    j = tmp / "out.json"
    proc = run(tmp, spec, "--json-out", str(j), *extra)
    assert proc.returncode in (0, 1), proc.stderr
    return json.loads(j.read_text(encoding="utf-8"))


def test_laws_join_on_broken_spec(tmp_path):
    spec = json.loads(json.dumps(CLEAN))
    # S1 spacing: drop space-4 from tablet only
    del spec["spacing_scale"]["tablet"]["space-4"]
    # S2 inversion: mobile space-3 smaller than space-2
    spec["spacing_scale"]["mobile"]["space-3"] = "6px"
    # S3 collapse + gap: desktop space-2 sits next to space-3 and far above it
    spec["spacing_scale"]["desktop"]["space-2"] = "15.5px"
    # S4 shrink: token smaller at the LARGER viewport
    spec["spacing_scale"]["desktop"]["space-1"] = "2px"
    # T1 undersize + S1 touch: fab below 44 on mobile only
    spec["touch_targets"]["mobile"]["fab"] = {"width": 40, "height": 40}
    # T2 hairline: passes the floor by <= 4 px
    spec["touch_targets"]["tablet"]["chip"] = {"width": 46, "height": 46}
    rep = report_of(tmp_path, spec)
    fired = {k for k, v in rep["by_law"].items() if v}
    assert fired == {"S1", "S2", "S3", "S4", "T1", "T2", "A1"}, rep["by_law"]
    assert rep["exit"] == 1
    assert rep["counts"]["errors"] >= 5
    assert rep["census"]["components_exempt"] == 1
    a1 = [f for f in rep["findings"] if f["law"] == "A1"]
    assert a1[0]["component"] == "tag" and a1[0]["reason"] == "inline"
    assert {f["component"] for f in rep["findings"] if f["law"] == "T1"} == \
        {"fab"}
    kinds = {f["kind"] for f in rep["findings"] if f["law"] == "S3"}
    assert kinds == {"collapse", "gap"}, kinds
    s1 = [f for f in rep["findings"] if f["law"] == "S1"]
    assert any(f.get("axis") == "touch" for f in s1)   # fab absent on tablet
    assert {"space-4"} <= {f["token"] for f in s1 if "axis" not in f}
    idx = [bts.LAW_ORDER.index(f["law"]) for f in rep["findings"]]
    assert idx == sorted(idx)


def test_clean_run_and_strict_and_determinism(tmp_path):
    rep = report_of(tmp_path, CLEAN)
    assert rep["counts"]["errors"] == 0, rep["findings"]
    assert rep["exit"] == 0
    assert rep["by_law"]["A1"] == 1 and rep["by_law"]["T1"] == 0
    assert rep["by_law"]["T2"] == 2  # 44px exact + 48px are both hairline
    f = tmp_path / "spec.json"
    p1 = subprocess.run([sys.executable, str(CLI), "--file", str(f),
                         "--json-out", str(tmp_path / "a.json")],
                        capture_output=True, text=True)
    p2 = subprocess.run([sys.executable, str(CLI), "--file", str(f),
                         "--json-out", str(tmp_path / "b.json")],
                        capture_output=True, text=True)
    assert p1.returncode == p2.returncode == 0
    assert (tmp_path / "a.json").read_bytes() == \
        (tmp_path / "b.json").read_bytes()
    strict = run(tmp_path, CLEAN, "--strict-advisories")
    assert strict.returncode == 1
    # the inline exemption must not spawn a phantom S1 on tablet
    assert rep["by_law"]["S1"] == 0


def test_input_law_matrix(tmp_path):
    v = json.loads(json.dumps(CLEAN))
    v["spacing_scale"] = {"mobile": {}, "tablet": {}, "desktop": {}}
    assert run(tmp_path, v).returncode == 2           # vacuous never green

    v2 = json.loads(json.dumps(CLEAN))
    v2["spacing_scale"]["watch"] = {"space-1": 4}
    assert run(tmp_path, v2).returncode == 2          # undeclared viewport

    v3 = json.loads(json.dumps(CLEAN))
    v3["viewports"].append({"name": "mobile", "min_width": 100})
    assert run(tmp_path, v3).returncode == 2          # duplicate name

    v4 = json.loads(json.dumps(CLEAN))
    v4["viewports"] = v4["viewports"][:2]
    p = run(tmp_path, v4)
    assert p.returncode == 2 and "desktop" in p.stderr  # required absent

    assert run(tmp_path, CLEAN, "--min-ratio", "1.0").returncode == 2
    assert run(tmp_path, CLEAN, "--min-ratio", "4.0").returncode == 2
    assert run(tmp_path, CLEAN, "--min-target", "0").returncode == 2
    assert run(tmp_path, CLEAN, "--viewports", " , ").returncode == 2
    assert run(tmp_path, CLEAN, "--touch-viewports", "watch").returncode == 2
    v5 = json.loads(json.dumps(CLEAN))
    v5["touch_targets"]["mobile"]["button"]["width"] = "wide"
    assert run(tmp_path, v5).returncode == 2          # unparseable dim
    v6 = json.loads(json.dumps(CLEAN))
    v6["viewports"][0]["min_width"] = -4
    assert run(tmp_path, v6).returncode == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{nope", encoding="utf-8")
    p2 = subprocess.run([sys.executable, str(CLI), "--file", str(bad)],
                        capture_output=True, text=True)
    assert p2.returncode == 2
    p3 = subprocess.run([sys.executable, str(CLI), "--file",
                         str(tmp_path / "missing.json")],
                        capture_output=True, text=True)
    assert p3.returncode == 2


def test_boundary_rc3(tmp_path):
    prot = "/home/jonathon/" + "ZWork"   # literal assembled at runtime
    p = subprocess.run([sys.executable, str(CLI), "--file", prot + "/x.json"],
                       capture_output=True, text=True)
    assert p.returncode == 3
    assert "ZWork" not in p.stderr, p.stderr
    lan_dir = tmp_path / ("192.168" + ".1.20")  # quad assembled at runtime
    lan_dir.mkdir()                              # not glued to .json: (?![\d.])
    lan = lan_dir / "spec.json"
    lan.write_text(json.dumps(CLEAN), encoding="utf-8")
    p2 = subprocess.run([sys.executable, str(CLI), "--file", str(lan)],
                        capture_output=True, text=True)
    assert p2.returncode == 3 and "192.168" not in p2.stderr
    smut = json.loads(json.dumps(CLEAN))
    smut["comment"] = "an " + "ero" + "tic theme set"
    f = tmp_path / "smut.json"
    f.write_text(json.dumps(smut), encoding="utf-8")
    p3 = subprocess.run([sys.executable, str(CLI), "--file", str(f)],
                        capture_output=True, text=True)
    assert p3.returncode == 3
    assert ("ero" + "tic") not in p3.stderr, p3.stderr
    assert "[redacted]" in p3.stderr


def test_unit_probes():
    assert bts.resolve_len("1.5rem", 16.0) == (24.0, "ok")
    assert bts.resolve_len(8, 16.0) == (8.0, "ok")
    assert bts.resolve_len("2em", 20.0) == (40.0, "ok")
    assert bts.resolve_len("32", 16.0) == (32.0, "ok")
    assert bts.resolve_len("auto", 16.0) == (None, "unresolved")
    assert bts.resolve_len("calc(100% - 8px)", 16.0) == (None, "unresolved")
    assert bts.resolve_len("100%", 16.0) == (None, "unresolved")
    assert bts.resolve_len(True, 16.0) == (None, "bad")
    assert bts.resolve_len("wide", 16.0) == (None, "bad")
    assert bts.resolve_len(None, 16.0) == (None, "bad")
    assert bts.sfw_scan("the Analytics module") is None  # whole-word only
    assert bts.sfw_scan("analytics.html") is None
    assert bts.sfw_scan("a fetish-scale token") is not None
    assert bts.check_boundary_arg("/home/jonathon/Work2027/site") is None
