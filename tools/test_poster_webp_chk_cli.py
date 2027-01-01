import json
import subprocess
import sys
from pathlib import Path

from tools.poster_webp_chk_cli import InputError, audit_entries, main

CLI = Path(__file__).with_name("poster_webp_chk_cli.py")
GOOD = {"posters": [{"id": "hero", "alt": "Eval accuracy chart",
                     "formats": [{"format": "png", "src": "hero.png", "bytes": 400000},
                                 {"format": "webp", "src": "hero.webp", "bytes": 90000},
                                 {"format": "avif", "src": "hero.avif", "bytes": 60000}]}]}


def test_clean_pairing_passes():
    rows, summary = audit_entries(GOOD)
    assert summary["pass"] == 1 and rows[0]["formats"] == ["avif", "png", "webp"]
    rows, _ = audit_entries({"posters": [{"id": "direct", "alt": "Chart",
                                          "png": "d.png", "webp": "d.webp"}]})
    assert rows[0]["ok"]


def test_missing_and_compactness():
    rows, _ = audit_entries([{"id": "only-png", "alt": "x", "formats": ["only.png"]}])
    assert {i["kind"] for i in rows[0]["issues"]} == {"missing_modern"}
    rows, _ = audit_entries([{"id": "fat", "alt": "x", "formats": [
        {"format": "png", "src": "f.png", "bytes": 100000},
        {"format": "webp", "src": "f.webp", "bytes": 120000}]}])
    assert any(i["kind"] == "not_compact" for i in rows[0]["issues"])
    rows, _ = audit_entries([{"id": "no-png", "alt": "x", "formats": ["n.webp"]}])
    assert any(i["kind"] == "missing_png" for i in rows[0]["issues"])


def test_flags_and_validation():
    rows, _ = audit_entries([{"id": "x", "formats": ["x.png", "x.webp"]}])
    assert any(i["kind"] == "missing_alt" for i in rows[0]["issues"])
    rows, _ = audit_entries([{"id": "x", "alt": "L2 GlassThorn poster",
                              "formats": ["x.png", "x.webp"]}])
    assert any(i["kind"] == "air_gap" for i in rows[0]["issues"])
    rows, _ = audit_entries([{"id": "x", "alt": "Chart",
                              "formats": ["x.png", "x.webp"]}], require_avif=True)
    assert any(i["kind"] == "missing_avif" for i in rows[0]["issues"])
    rows, _ = audit_entries([{"id": "x", "alt": "Chart",
                              "formats": [{"format": "png", "src": "x.png", "bytes": 1000},
                                          {"format": "webp", "src": "x.webp", "bytes": 900}]}],
                            max_ratio=0.8)
    assert any(i["kind"] == "not_compact" for i in rows[0]["issues"])
    for bad in ([], {"posters": []}, {"posters": [{"alt": "x"}]}, [{"id": 42, "formats": ["x.png"]}]):
        try:
            audit_entries(bad)
            raise AssertionError(f"expected InputError for {bad!r}")
        except InputError:
            pass

def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "manifest.json"
    src.write_text(json.dumps(GOOD))
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["pass"] == 1
    out = tmp_path / "report.json"
    assert main([str(src), "--json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["schema"] == "l3-portfolio/poster-webp-chk/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]",
                       capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, str(CLI), str(src)], capture_output=True, text=True)
    assert r.returncode == 0 and "hero: PASS" in r.stdout
