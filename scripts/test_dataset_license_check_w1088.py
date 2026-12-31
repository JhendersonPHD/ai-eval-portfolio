"""Wave 1088: dataset license/attribution metadata."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dataset_license_check as dl

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "dataset_license_check.py"


def _run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_validate_dataset_fields():
    good = {"name": "ds", "license": "apache-2.0", "attribution": "X",
            "source_url": "https://example.invalid/ds"}
    assert dl.validate_dataset(good, 0) == []
    assert dl.validate_dataset({**good, "license": "WTFPL-ish"}, 0) == \
        ["datasets[0].license: unknown SPDX id 'WTFPL-ish'"]
    assert dl.validate_dataset({**good, "source_url": "ftp://x"}, 0) == \
        ["datasets[0].source_url: http(s) URL required"]
    assert len(dl.validate_dataset({}, 0)) == 4


def test_manifest_shapes_and_demo():
    assert dl.validate_manifest({"datasets": dl.DEMO})["errors"] == \
        ["datasets[1].attribution: required"]
    assert dl.validate_manifest(dl.DEMO)["total"] == 2
    try:
        dl.validate_manifest([])
    except ValueError:
        pass
    else:
        raise AssertionError("empty manifest must raise")


def test_cli_rc_and_formats(tmp_path):
    p = tmp_path / "manifest.json"
    p.write_text(json.dumps([{"name": "ds", "license": "MIT", "attribution": "X",
                              "source_url": "http://example.invalid"}]), encoding="utf-8")
    assert _run(str(p)).returncode == 0
    assert _run("--demo").returncode == 1
    assert json.loads(_run("--demo", "--format", "json").stdout)["total"] == 2
    assert _run(str(tmp_path / "nope.json")).returncode == 2
