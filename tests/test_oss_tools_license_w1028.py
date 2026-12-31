import importlib.util, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "lic", ROOT / "scripts/check_oss_tools_license_w1028.py")
lic = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(lic)


def test_real_oss_tools_clean():
    assert lic.check(ROOT) == []


def test_has_task_id_nested():
    assert lic._has_task_id({"a": [{"task_id": "x"}]})
    assert not lic._has_task_id({"a": [1, {"b": "task_id"}]})


def test_cli_rc0_real():
    r = subprocess.run([sys.executable,
                        str(ROOT / "scripts/check_oss_tools_license_w1028.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "OK oss-tools LICENSE + zero-leak" in r.stdout
