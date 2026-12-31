"""W1583: pass@k snippet must carry the entered successes, not c=0.

Regression: both mirrors hardcoded "c": 0, so the copied command
reproduced pass@k for 0 successes regardless of the lab input.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "site" / "oss-tools"))
import pass_at_k_gate  # noqa: E402


def _load_lab():
    spec = importlib.util.spec_from_file_location("bcl", ROOT / "tools" / "benchmark_card_lab.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _snippet_payload(snippet: str) -> dict:
    # First line: printf '<json>\n' > /tmp/...  -> extract the JSON literal.
    first = snippet.splitlines()[0]
    return json.loads(first.split("'", 2)[1].replace("\\n", ""))


def test_python_snippet_reproduces_lab_value():
    lab = _load_lab()
    for successes, n, k in [(3, 10, 3), (0, 10, 1), (9, 10, 5), (5, 20, 4)]:
        snippet = lab.command_snippet("pass_at_k", n=n, k=k, successes=successes)
        payload = _snippet_payload(snippet)
        assert payload == {"problems": [{"n": n, "c": successes}]}
        gated = pass_at_k_gate.score_pass_at_k(payload, k=k)
        assert abs(gated["mean_pass_at_k"] - lab.pass_at_k(1, successes, n, k)) < 1e-4  # gate rounds to 4dp


def test_python_snippet_requires_successes():
    lab = _load_lab()
    try:
        lab.command_snippet("pass_at_k", n=10, k=3)
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError without successes")


def test_js_snippet_reproduces_lab_value():
    node = shutil.which("node")
    if not node:
        return
    script = (
        "const m=require('./site/benchmark-card-lab.js');"
        "console.log(m.commandSnippet('pass_at_k',{n:10,k:3,successes:3}));"
        "console.log(m.passAtK(3,10,3));"
    )
    out = subprocess.run([node, "-e", script], cwd=ROOT, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines(); snippet = "\n".join(lines[:2]); value = lines[2]
    assert _snippet_payload(snippet) == {"problems": [{"n": 10, "c": 3}]}
    assert abs(float(value) - 0.7083333333333333) < 1e-12
