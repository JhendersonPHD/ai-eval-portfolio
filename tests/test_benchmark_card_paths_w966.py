#!/usr/bin/env python3
"""W966: pasted benchmark-card commands resolve + --help smoke."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_benchmark_card_paths_w966 as gate  # noqa: E402


def test_real_commands_resolve_and_help():
    assert gate.check() == []


def test_missing_script_flagged(tmp_path):
    (tmp_path / "run_all_benchmarks.py").write_text("print('x')\n")
    issues = gate.check(tmp_path)
    assert any("preflight_publish_audit.py" in i for i in issues)
    assert any("matcher-bench" in i for i in issues)


def test_cli_smoke():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_benchmark_card_paths_w966.py")],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "OK" in r.stdout, r.stdout + r.stderr
