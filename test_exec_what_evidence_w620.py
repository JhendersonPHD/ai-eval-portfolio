import importlib.util, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("cewe", HERE / "scripts" / "check_exec_what_evidence.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def test_all_exec_summaries_ordered_what_before_evidence():
    assert mod.audit(HERE) == []

def test_cli_rc0():
    out = subprocess.run([sys.executable, str(HERE / "scripts" / "check_exec_what_evidence.py")],
                         capture_output=True, text=True)
    assert out.returncode == 0 and "0 issue(s)" in out.stdout
