import hashlib
import json
from pathlib import Path

import pytest

from fixture_checksum import main, verify

ROOT = Path(__file__).resolve().parent.parent


def _write(tmp_path, name, data: bytes, manifest):
    (tmp_path / name).write_bytes(data)
    m = tmp_path / "manifest.json"
    m.write_text(json.dumps(manifest))
    return m


def test_ok_mismatch_missing_and_bare_hex(tmp_path):
    data = b"hello fixture\n"
    good = hashlib.sha256(data).hexdigest()
    m = _write(tmp_path, "a.txt", data, {"a.txt": good, "gone.txt": good})
    r = verify(m)
    assert r["n"] == 2 and r["n_ok"] == 1 and r["ok"] is False
    by = {e["path"]: e for e in r["entries"]}
    assert by["a.txt"]["status"] == "ok" and by["gone.txt"]["status"] == "missing"

    m = _write(tmp_path, "a.txt", data, {"a.txt": {"sha256": good, "md5": "0" * 32}})
    assert verify(m)["entries"][0]["status"] == "mismatch"
    assert verify(m)["entries"][0]["actual"]["md5"] == hashlib.md5(data).hexdigest()


def test_bad_manifests(tmp_path):
    m = _write(tmp_path, "a.txt", b"x", {"a.txt": "zz"})
    with pytest.raises(ValueError, match="bad sha256"):
        verify(m)
    m = _write(tmp_path, "a.txt", b"x", {"a.txt": {"sha1": "0" * 40}})
    with pytest.raises(ValueError, match="unknown algorithm"):
        verify(m)
    with pytest.raises(ValueError, match="cannot read manifest"):
        verify(tmp_path / "nope.json")


def test_cli_json_and_rc(tmp_path, capsys):
    data = b"abc"
    m = _write(tmp_path, "a.txt", data, {"a.txt": hashlib.sha256(data).hexdigest()})
    assert main([str(m), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/fixture-checksum/v1" and out["ok"] is True
    assert main([str(tmp_path / "nope.json")]) == 2
    assert main([str(m)]) == 0 and "all_ok=True" in capsys.readouterr().out


def test_real_fixture_manifest_matches_disk():
    r = verify(ROOT / "fixtures" / "checksums.json")
    assert r["n"] == 9 and r["n_ok"] == 9 and r["ok"] is True
    assert all(e["status"] == "ok" for e in r["entries"])
