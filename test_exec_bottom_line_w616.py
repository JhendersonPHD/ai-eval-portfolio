import importlib.util, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ceb", HERE / "scripts" / "check_exec_bottom_line.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def test_all_exec_summaries_have_bottom_line_and_digit():
    assert mod.audit(HERE) == []

def test_cli_rc0_and_help():
    out = subprocess.run([sys.executable, str(HERE / "scripts" / "check_exec_bottom_line.py")],
                         capture_output=True, text=True)
    assert out.returncode == 0 and "0 issue(s)" in out.stdout
