#!/usr/bin/env python3
"""W353 pins for tools/og_image_budget.py (JSON->MD og-image aspect & byte-cap CLI).

P1 clean rc 0 · P2 G1 ratio fire (2:1 + 16:9) · P3 G1 tolerance pass
(1180x620 within 1%) · P4 G2 strict-under boundary · P5 A1 near-cap boundary
rc-neutral · P6 G3 format law + case-insensitivity · P7 E0 incomplete/non-object
· P8 cap resolution entry>manifest>default · P9 determinism + sorted findings ·
P10 R0 IO/rc-2 laws · P11 --md artifacts · P12 --json/--quiet · P13 empty
manifest · P14 law independence (G1+G3 one entry) · P15 example CLI end-to-end ·
P16 finding_kinds counts. tmp_path fixtures only; NO dogfood paths; NO CLOCK.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "og_image_budget.py"
EXAMPLE = REPO / "tools" / "og_image_budget_example.json"


def _load():
    spec = importlib.util.spec_from_file_location("og_image_budget_w353",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()


def _entry(iid="og1", **over):
    rec = {"id": iid, "file": f"media/og/{iid}.png", "format": "png",
           "width": 1200, "height": 630, "bytes": 245760}
    rec.update(over)
    return rec


def _manifest(*entries):
    return {"images": list(entries)}


def _kinds(report):
    return sorted(f["kind"] for f in report["findings"])


# P1 clean -> rc 0, zero findings ---------------------------------------------
def test_p1_clean():
    r = M.audit_manifest(_manifest(_entry()))
    assert r["findings"] == [] and r["advisories"] == []
    assert r["entries_seen"] == 1 and r["error"] is None


# P2 G1 ratio fire: 2:1 and 16:9 both deviate > 1% ------------------------------
def test_p2_ratio_fire():
    r = M.audit_manifest(_manifest(_entry(width=1200, height=600)))
    assert _kinds(r) == ["ratio_off_og"]
    r2 = M.audit_manifest(_manifest(_entry(width=1920, height=1080)))
    assert "ratio_off_og" in _kinds(r2)


# P3 G1 tolerance: near-ratio dims pass ------------------------------------------
def test_p3_ratio_tolerance():
    r = M.audit_manifest(_manifest(_entry(width=1180, height=620)))
    assert r["findings"] == []   # 0.08% deviation <= 1% tolerance


# P4 G2 strict-under boundary ------------------------------------------------------
def test_p4_byte_cap_boundary():
    under = M.audit_manifest(_manifest(_entry(bytes=4_999_999)))
    assert under["findings"] == []          # strictly under 5 MB
    at = M.audit_manifest(_manifest(_entry(bytes=5_000_000)))
    assert _kinds(at) == ["byte_cap_exceeded"]   # == cap fires (under law)


# P5 A1 near-cap boundary is rc-neutral ---------------------------------------------
def test_p5_near_cap():
    near = M.audit_manifest(_manifest(_entry(bytes=4_500_000)))
    assert near["findings"] == []            # 90% of cap, still under
    assert len(near["advisories"]) == 1
    assert near["advisories"][0]["law"] == "A1"
    below = M.audit_manifest(_manifest(_entry(bytes=4_499_999)))
    assert below["advisories"] == []


# P6 G3 format law + case-insensitivity ------------------------------------------------
def test_p6_formats():
    for bad in ("webp", "gif", "bmp"):
        r = M.audit_manifest(_manifest(_entry(format=bad)))
        assert _kinds(r) == ["format_unsupported"], bad
    for good in ("png", "jpg", "jpeg", "JPG", "JPEG", "Png"):
        r = M.audit_manifest(_manifest(_entry(format=good)))
        assert r["findings"] == [], good


# P7 E0 incomplete entry + non-object record ------------------------------------------------
def test_p7_incomplete():
    e = _entry()
    del e["height"], e["bytes"]
    r = M.audit_manifest(_manifest(e))
    assert _kinds(r) == ["entry_incomplete", "entry_incomplete"]
    assert r["entries_seen"] == 1            # dict record still counted
    r2 = M.audit_manifest({"images": ["not-an-object"]})
    assert _kinds(r2) == ["entry_incomplete"]
    assert r2["entries_seen"] == 0


# P8 cap resolution: entry > manifest > default --------------------------------------------------
def test_p8_cap_resolution():
    r = M.audit_manifest({"byte_cap": 1_000_000,
                          "images": [_entry(bytes=1_200_000)]})
    assert _kinds(r) == ["byte_cap_exceeded"]
    assert "1000000" in r["findings"][0]["detail"]
    r2 = M.audit_manifest({"byte_cap": 1_000_000,
                           "images": [_entry(bytes=1_200_000,
                                             byte_cap=2_000_000)]})
    assert r2["findings"] == []              # entry override wins
    assert r2["advisories"] == []            # 1.2M < 90% of the 2M cap
    r2b = M.audit_manifest({"byte_cap": 1_000_000,
                            "images": [_entry(bytes=1_900_000,
                                              byte_cap=2_000_000)]})
    assert r2b["findings"] == []             # 1.9M under the entry cap
    assert "2000000" in r2b["advisories"][0]["detail"]   # 1.9M >= 90% of 2M
    r3 = M.audit_manifest(_manifest(_entry(bytes=5_000_000)))
    assert _kinds(r3) == ["byte_cap_exceeded"]   # default 5 MB applies


# P9 determinism + sorted findings -----------------------------------------------------------
def test_p9_determinism():
    m = _manifest(
        _entry("zeta", width=1200, height=600, format="gif"),
        _entry("alpha", bytes=6_000_000),
    )
    r1 = M.audit_manifest(m)
    r2 = M.audit_manifest(json.loads(json.dumps(m)))
    assert r1 == r2
    keys = [(f["id"], f["law"], f["kind"], f["detail"])
            for f in r1["findings"]]
    assert keys == sorted(keys)


# P10 R0 IO + rc-2 laws ---------------------------------------------------------------------------
def test_p10_io_rc(tmp_path, capsys):
    assert M.main(["--manifest", str(tmp_path / "nope.json"),
                   "--quiet"]) == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    assert M.main(["--manifest", str(bad), "--quiet"]) == 2
    nonobj = tmp_path / "list.json"
    nonobj.write_text("[1, 2]")
    assert M.main(["--manifest", str(nonobj), "--quiet"]) == 2
    noimages = tmp_path / "noimages.json"
    noimages.write_text(json.dumps({"videos": []}))
    assert M.main(["--manifest", str(noimages), "--quiet"]) == 2
    assert "not a list" in capsys.readouterr().err


# P11 --md artifacts ---------------------------------------------------------------------------------
def test_p11_md(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "REPO", tmp_path)
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps(_manifest(_entry())))
    rc = M.main(["--manifest", str(mf), "--md", "--quiet"])
    assert rc == 0
    md = tmp_path / "reports" / "og-image-budget-audit.md"
    js = tmp_path / "reports" / "og-image-budget-audit.json"
    assert md.is_file() and js.is_file()
    text = md.read_text(encoding="utf-8")
    assert "# Open-graph social-preview aspect & byte-cap audit" in text
    assert "_No findings._" in text
    rep = json.loads(js.read_text(encoding="utf-8"))
    assert rep["schema"] == M.SCHEMA


# P12 --json / --quiet ----------------------------------------------------------------------------------
def test_p12_json_quiet(tmp_path, capsys):
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps(_manifest(_entry())))
    assert M.main(["--manifest", str(mf), "--json"]) == 0
    out = capsys.readouterr().out
    rep = json.loads(out)
    assert rep["entries_seen"] == 1
    M.main(["--manifest", str(mf), "--quiet"])
    assert capsys.readouterr().out == ""


# P13 empty manifest ---------------------------------------------------------------------------------------
def test_p13_empty():
    r = M.audit_manifest({"images": []})
    assert r["entries_seen"] == 0 and r["findings"] == []


# P14 law independence: G1 + G3 fire on one entry ------------------------------------------------------------
def test_p14_independence():
    r = M.audit_manifest(_manifest(_entry(width=1200, height=600,
                                          format="webp")))
    assert _kinds(r) == ["format_unsupported", "ratio_off_og"]


# P15 CLI end-to-end on the shipped example (rc 1, 5 entries, 7 findings, 1 advisory) -------------------------
def test_p15_example_cli():
    proc = subprocess.run([sys.executable, str(TOOL),
                           "--manifest", str(EXAMPLE), "--json"],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 1
    rep = json.loads(proc.stdout)
    assert rep["entries_seen"] == 5
    assert len(rep["findings"]) == 7
    assert len(rep["advisories"]) == 1
    assert rep["finding_kinds"] == {"byte_cap_exceeded": 1,
                                    "entry_incomplete": 2,
                                    "format_unsupported": 2,
                                    "ratio_off_og": 2}


# P16 finding_kinds counts match the findings list ----------------------------------------------------------------
def test_p16_finding_kinds():
    r = M.audit_manifest(_manifest(
        _entry("a", width=1200, height=600),
        _entry("b", width=1920, height=1080),
        _entry("c", format="gif"),
    ))
    assert r["finding_kinds"] == {"ratio_off_og": 2,
                                  "format_unsupported": 1}
    assert len(r["findings"]) == sum(r["finding_kinds"].values())
