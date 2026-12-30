import importlib.util, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("cdch", HERE / "tools" / "check_documented_cli_help.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def _fixture(tmp_path, html, script="tools/demo.py", body="import argparse\nargparse.ArgumentParser().parse_args(['--help'])\n"):
    (tmp_path / "site").mkdir(parents=True, exist_ok=True)
    (tmp_path / "site" / "p.html").write_text(html)
    if script:
        (tmp_path / script).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / script).write_text(body)
    return tmp_path

def test_help_ok_and_missing_file(tmp_path):
    assert mod.audit(_fixture(tmp_path, "python3 tools/demo.py --help")) == []
    assert mod.audit(_fixture(tmp_path, "python3 tools/nope.py --help", script=None)) == ["p.html: tools/nope.py --help missing file"]

def test_help_nonzero_rc(tmp_path):
    root = _fixture(tmp_path, "python3 tools/demo.py --help", body="import sys; sys.exit(3)\n")
    assert mod.audit(root) == ["p.html: tools/demo.py --help rc=3"]

def test_real_site_all_documented_commands_help_clean():
    assert mod.audit(HERE) == []
