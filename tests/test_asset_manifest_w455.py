"""Wave 455: tools/asset_manifest.py — reproducible asset inventory.

Fixtures pin determinism (same tree, byte-identical JSON), hash/size/
kind correctness, sorted entries, and added/removed/changed diffs.
Real-site test inventories all 147 HTML pages and checks a saved
manifest round-trips identical.
"""

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "tools" / "asset_manifest.py"

_spec = importlib.util.spec_from_file_location("asset_manifest", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def _tree(tmp_path: Path) -> Path:
    root = tmp_path / "site"
    (root / "sub").mkdir(parents=True)
    (root / "index.html").write_bytes(b"<html></html>")
    (root / "app.js").write_bytes(b"console.log(1)")
    (root / "sub" / "pic.png").write_bytes(b"\x89PNG")
    (root / "sub" / "note.txt").write_bytes(b"hi")
    return root


def test_manifest_hashes_kinds_and_sorting(tmp_path):
    root = _tree(tmp_path)
    m = mod.build_manifest(root)
    assert m["schema"] == "l3-portfolio/asset-manifest/v1"
    assert m["count"] == 4 and m["total_bytes"] == sum(
        p.stat().st_size for p in root.rglob("*") if p.is_file())
    assert [a["path"] for a in m["assets"]] == sorted(
        a["path"] for a in m["assets"])
    by_path = {a["path"]: a for a in m["assets"]}
    assert by_path["index.html"]["sha256"] == hashlib.sha256(b"<html></html>").hexdigest()
    assert by_path["app.js"]["kind"] == "js"
    assert by_path["sub/pic.png"]["kind"] == "image"
    assert by_path["sub/note.txt"]["kind"] == "doc"
    assert m["by_kind"] == {"doc": 1, "html": 1, "image": 1, "js": 1}


def test_manifest_is_deterministic(tmp_path):
    root = _tree(tmp_path)
    first = json.dumps(mod.build_manifest(root), indent=1, sort_keys=True)
    second = json.dumps(mod.build_manifest(root), indent=1, sort_keys=True)
    assert first == second


def test_diff_added_removed_changed(tmp_path):
    root = _tree(tmp_path)
    old = mod.build_manifest(root)
    (root / "new.css").write_bytes(b"a{}")
    (root / "sub" / "pic.png").write_bytes(b"\x89PNG-changed")
    (root / "sub" / "note.txt").unlink()
    diff = mod.diff_manifests(old, mod.build_manifest(root))
    assert diff == {"added": ["new.css"], "removed": ["sub/note.txt"],
                    "changed": ["sub/pic.png"]}


def test_cli_check_roundtrip(tmp_path):
    root = _tree(tmp_path)
    saved = tmp_path / "manifest.json"
    assert subprocess.run([sys.executable, str(SCRIPT), "--root", str(root),
                           "--out", str(saved)], capture_output=True).returncode == 0
    ok = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root),
                         "--check", str(saved)], capture_output=True, text=True)
    assert ok.returncode == 0, ok.stdout + ok.stderr
    (root / "app.js").write_bytes(b"changed")
    changed = subprocess.run([sys.executable, str(SCRIPT), "--root", str(root),
                              "--check", str(saved)], capture_output=True, text=True)
    assert changed.returncode == 1
    assert json.loads(changed.stdout)["changed"] == ["app.js"]


def test_real_site_inventory():
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", "site"],
        capture_output=True, text=True, cwd=REPO,
    )
    assert result.returncode == 0, result.stderr
    manifest = json.loads(result.stdout)
    assert manifest["by_kind"]["html"] == 147
    assert manifest["count"] >= 1000
    assert [a["path"] for a in manifest["assets"]] == sorted(
        a["path"] for a in manifest["assets"])
