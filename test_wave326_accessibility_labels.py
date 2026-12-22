"""W326 — 6 pins for scripts/check_accessibility_labels.py (nested repo root).

ROOT convention: this file lives at the nested repo root
(l3-portfolio/ai-eval-portfolio/), so ROOT = Path(__file__).resolve().parent
(same convention as test_wave325_video_sitemap_validator.py).

Pins: (1) schema + CLI surface, (2) fixture planted findings (8 exact),
(3) good fixture clean, (4) MD/JSON determinism, (5) fail-closed laws,
(6) real-site dogfood (56 pages, single-kind video_label_missing debt).
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLI = ROOT / "scripts" / "check_accessibility_labels.py"
FIXTURES = ROOT / "fixtures" / "accessibility"

LAW_OF_KIND = {
    "img_alt_missing": "A1",
    "img_alt_blank": "A1",
    "video_label_missing": "A2",
    "heading_empty": "A3",
    "control_label_missing": "A4",
    "label_ref_unresolved": "A4",
}


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "check_accessibility_labels_w326", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(site_root: Path, tmp: Path):
    out = tmp / "audit.md"
    js = tmp / "audit.json"
    cmd = [sys.executable, str(CLI), "--site-root", str(site_root),
           "--out", str(out), "--json", str(js)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc, out, js


def test_pin1_schema_and_cli_surface():
    mod = _load_module()
    assert mod.SCHEMA == "l3-portfolio/accessibility-label-audit/v1"
    assert set(LAW_OF_KIND) <= set(mod.KNOWN_KINDS)
    for kind, law in LAW_OF_KIND.items():
        assert mod.KIND_LAW[kind] == law, kind
    proc = subprocess.run([sys.executable, str(CLI), "--help"],
                          capture_output=True, text=True)
    assert proc.returncode == 0
    assert "--site-root" in proc.stdout


def test_pin2_fixture_findings_planted(tmp_path):
    proc, _out, js = _run(FIXTURES, tmp_path)
    assert proc.returncode == 2, proc.stderr
    data = json.loads(js.read_text())
    assert data["schema"] == "l3-portfolio/accessibility-label-audit/v1"
    assert data["pages_audited"] == 2
    assert data["total_findings"] == 8
    assert data["counts_by_kind"] == {
        "img_alt_blank": 1, "img_alt_missing": 1, "video_label_missing": 1,
        "heading_empty": 2, "control_label_missing": 2,
        "label_ref_unresolved": 1,
    }
    assert data["clean"] is False
    for f in data["findings"]:
        assert f["file"] == "bad.html"
        assert f["law"] == LAW_OF_KIND[f["kind"]]
    ordered = sorted(data["findings"],
                     key=lambda f: (f["file"], f["law"], f["kind"],
                                    f["line"], f["detail"]))
    assert data["findings"] == ordered  # deterministic sort pinned


def test_pin3_good_fixture_clean(tmp_path):
    solo = tmp_path / "good-only"
    solo.mkdir()
    shutil.copy(FIXTURES / "good.html", solo / "good.html")
    proc, out, js = _run(solo, tmp_path / "run")
    assert proc.returncode == 0, proc.stderr
    data = json.loads(js.read_text())
    assert data["total_findings"] == 0
    assert data["clean"] is True
    assert "(no findings)" in out.read_text()


def test_pin4_determinism(tmp_path):
    proc_a, out_a, js_a = _run(FIXTURES, tmp_path / "a")
    proc_b, out_b, js_b = _run(FIXTURES, tmp_path / "b")
    assert proc_a.returncode == proc_b.returncode == 2
    assert out_a.read_bytes() == out_b.read_bytes()
    assert js_a.read_bytes() == js_b.read_bytes()


def test_pin5_fail_closed(tmp_path):
    proc, _o1, j1 = _run(tmp_path / "missing-root", tmp_path)
    assert proc.returncode == 2
    assert json.loads(j1.read_text())["counts_by_kind"] == {"site_root_missing": 1}
    empty = tmp_path / "empty"
    empty.mkdir()
    proc2, _o2, j2 = _run(empty, tmp_path / "r2")
    assert proc2.returncode == 2
    assert json.loads(j2.read_text())["counts_by_kind"] == {"no_pages": 1}


def test_pin6_live_site_dogfood(tmp_path):
    proc, _out, js = _run(ROOT / "site", tmp_path)
    assert proc.returncode == 2, proc.stderr
    data = json.loads(js.read_text())
    assert data["pages_audited"] >= 56
    assert data["total_findings"] == 27
    # Single-kind debt at W326: every <video> shell lacks aria-label;
    # the site is otherwise alt/heading/name-clean (A1/A3/A4 all zero).
    assert data["counts_by_kind"] == {"video_label_missing": 27}
    assert all(f["law"] == "A2" for f in data["findings"])
