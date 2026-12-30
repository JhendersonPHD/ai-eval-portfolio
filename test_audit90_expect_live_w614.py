import importlib.util
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("cae", HERE / "scripts" / "check_audit90_expect_live.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def test_audit90_expect_live():
    assert mod.audit(HERE) == []
