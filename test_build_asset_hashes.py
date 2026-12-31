import hashlib
import importlib.util
import json
import pathlib

import pytest

SPEC = importlib.util.spec_from_file_location(
    "bah", pathlib.Path(__file__).parent / "scripts" / "build_asset_hashes.py")
BAH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BAH)


def _tree(tmp_path):
    root = tmp_path / "site"
    (root / "__pycache__").mkdir(parents=True)
    (root / "a.html").write_bytes(b"<html></html>")
    (root / "b.css").write_bytes(b"body{}")
    (root / "c.py").write_bytes(b"print(1)")  # not a web asset
    (root / "__pycache__" / "d.pyc").write_bytes(b"\x00\x01")
    (root / "sub").mkdir()
    (root / "sub" / "e.png").write_bytes(b"\x89PNG")
    return root


def test_manifest_sorted_and_hashed(tmp_path):
    root = _tree(tmp_path)
    manifest = BAH.build_manifest(root, tmp_path / "site" / "asset-hashes.json")
    assert manifest["schema"] == "l3-portfolio/asset-hashes/v1"
    assert [a["path"] for a in manifest["assets"]] == [
        "a.html", "b.css", "sub/e.png"]
    assert manifest["assets"][0]["sha256"] == hashlib.sha256(b"<html></html>").hexdigest()
    assert manifest["assets"][0]["media_type"] == "text/html"
    assert manifest["asset_count"] == 3
    assert manifest["total_bytes"] == len(b"<html></html>") + len(b"body{}") + 4


def test_deterministic_render(tmp_path):
    root = _tree(tmp_path)
    out = tmp_path / "site" / "asset-hashes.json"
    assert BAH.render(BAH.build_manifest(root, out)) == \
        BAH.render(BAH.build_manifest(root, out))


def test_out_file_excluded_and_check(tmp_path, capsys):
    root = _tree(tmp_path)
    out = root / "asset-hashes.json"
    assert BAH.main(["--root", str(root), "--out", str(out)]) == 0
    assert "asset-hashes.json" not in out.read_text()
    assert BAH.main(["--root", str(root), "--out", str(out), "--check"]) == 0
    (root / "a.html").write_bytes(b"<html>changed</html>")
    assert BAH.main(["--root", str(root), "--out", str(out), "--check"]) == 1


def test_stdout_writes_nothing(tmp_path, capsys):
    root = _tree(tmp_path)
    assert BAH.main(["--root", str(root), "--stdout"]) == 0
    assert json.loads(capsys.readouterr().out)["asset_count"] == 3
    assert not (root / "asset-hashes.json").exists()


def test_main_live_site_check():
    assert BAH.main(["--check"]) == 0


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
