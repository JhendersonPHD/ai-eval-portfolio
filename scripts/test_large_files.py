import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import large_files as cli  # noqa: E402


def _make(tmp_path, name, data: bytes):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return p


def test_classify_binary_json_other(tmp_path):
    assert cli.classify(_make(tmp_path, "a.bin", b"\x00\x01\x02")) == "binary"
    assert cli.classify(_make(tmp_path, "b.dat", b"\xff\xfe\xfd")) == "binary"  # invalid UTF-8
    assert cli.classify(_make(tmp_path, "c.json", b'{"a": 1}')) == "json"
    assert cli.classify(_make(tmp_path, "d.txt", b"hello")) == "other"


def test_scan_thresholds_per_kind(tmp_path):
    _make(tmp_path, "big.json", b"x" * 101)          # json limit 100 -> flagged
    _make(tmp_path, "ok.json", b"x" * 100)           # at limit, not over
    _make(tmp_path, "big.bin", b"\x00" + b"x" * 51)  # binary limit 50 -> flagged
    _make(tmp_path, "big.txt", b"x" * 201)           # other limit 200 -> flagged
    _make(tmp_path, "small.txt", b"hi")
    r = cli.scan(tmp_path, max_bytes=200, json_max=100, binary_max=50)
    assert r["counts"] == {"binary": 1, "json": 1, "other": 1}
    assert [f["path"] for f in r["flagged"]] == ["big.txt", "big.json", "big.bin"]  # size desc
    assert r["flagged"][0]["over_by"] == 1
    assert r["scanned"] == 5


def test_exclude_glob(tmp_path):
    _make(tmp_path, "vendor/big.json", b"x" * 101)
    _make(tmp_path, "src/big.json", b"x" * 101)
    r = cli.scan(tmp_path, 200, 100, 50, excludes=["vendor/*"])
    assert [f["path"] for f in r["flagged"]] == ["src/big.json"]


def test_cli_exit_codes_and_json(tmp_path):
    _make(tmp_path, "big.json", b"x" * 101)
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), str(tmp_path),
                        "--json-max-bytes", "100", "--json"], capture_output=True, text=True)
    assert j.returncode == 1, j.stderr
    assert json.loads(j.stdout)["schema"] == "continuous/large-files/v1"
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), str(tmp_path),
                            "--json-max-bytes", "1000"], capture_output=True, text=True)
    assert plain.returncode == 0 and "flagged=0" in plain.stdout
    bad = subprocess.run([sys.executable, str(Path(cli.__file__)), str(tmp_path / "nope")],
                         capture_output=True, text=True)
    assert bad.returncode == 2
