"""Wave 1554: collect_drift hardening — trailing collect line, live
validation, checked count. Synthetic tmp_path fixtures only."""
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from collect_drift import check_docs, run_collect  # noqa: E402

HERE = Path(__file__).parent
CLI = HERE / "collect_drift.py"


def _run(args):
    return subprocess.run([sys.executable, str(CLI)] + args,
                          capture_output=True, text=True)


def test_trailing_collect_line_wins():
    # An earlier stray count must not beat the trailing summary line.
    assert run_collect("printf '12 tests collected\\n9999 tests collected'") == 9999


def test_live_must_be_non_negative_int():
    for bad in (-1, 1.5, "6781", True, None):
        try:
            check_docs([], bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad!r}")


def test_json_checked_count(tmp_path):
    doc = tmp_path / "page.html"
    doc.write_text("<p>6,781 in tests/ + 5 in matcher-bench/tests</p>"
                   "<p>6,781 in tests/ + 5 in matcher-bench/tests</p>")
    r = _run(["--collect-cmd", "printf '6781 tests collected'",
              "--docs", str(doc), "--json"])
    d = json.loads(r.stdout)
    assert d["live"] == 6781 and d["checked"] == 2 and len(d["rows"]) == 2
