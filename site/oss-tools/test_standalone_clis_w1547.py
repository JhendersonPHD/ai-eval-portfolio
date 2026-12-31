"""Wave 1547: standalone oss-tools CLIs stay stdlib-only and test-bearing."""
import ast, subprocess, sys
from pathlib import Path

HERE = Path(__file__).parent
CLIS = ["collect_drift.py", "retry_latency_budget.py", "mcp_recovery_scorer.py"]


def _imports(path):
    tree = ast.parse(Path(path).read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_clis_exist_and_have_tests():
    for cli in CLIS:
        assert (HERE / cli).is_file(), cli
        stem = cli[:-3]
        assert any(p.name.startswith(f"test_{stem}") and p.suffix == ".py"
                   for p in HERE.glob("test_*.py")), stem


def test_clis_stdlib_only():
    stdlib = set(sys.stdlib_module_names)
    for cli in CLIS:
        extra = _imports(HERE / cli) - stdlib - {"__future__"}
        assert not extra, (cli, extra)


def test_collect_drift_runs_standalone():
    r = subprocess.run([sys.executable, str(HERE / "collect_drift.py"), "--help"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and "--collect-cmd" in r.stdout
