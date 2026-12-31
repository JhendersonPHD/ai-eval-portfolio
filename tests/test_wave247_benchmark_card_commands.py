"""Wave 247 — benchmark-card command paths + 498 Expect + air-gap."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import check_benchmark_card as cbc

ROOT = Path(__file__).resolve().parent.parent


def test_real_tree_command_paths_exist():
    assert cbc.check_commands(ROOT) == []


def test_missing_build_path_reported(tmp_path):
    (tmp_path / "run_all_benchmarks.py").touch()
    assert cbc.check_commands(tmp_path) == ["../build/preflight_publish_audit.py"]


def test_check_page_requires_498_and_broad_air_gap():
    text = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    issues, _ = cbc.check_page(text)
    assert not [i for i in issues if "498" in i or "air-gap" in i]
    drifted = text.replace("498 passed (0 failed, 0 network calls)", "499 passed")
    issues, _ = cbc.check_page(drifted)
    assert any("498" in i for i in issues)
    leaked = text.replace("Audit Me in 90 Seconds", "Audit Me in 90 Seconds 10.0.0.1")
    issues, _ = cbc.check_page(leaked)
    assert any("10.0." in i for i in issues)
