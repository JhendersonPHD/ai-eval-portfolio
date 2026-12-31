"""Wave 1546: collect-drift CLI - synthetic fixtures, zero leaks."""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
CLI = HERE / "collect_drift.py"


def run(args, cwd=None):
    return subprocess.run([sys.executable, str(CLI)] + args, capture_output=True, text=True, cwd=cwd)


def test_matching_footnote_ok(tmp_path):
    doc = tmp_path / "page.html"
    doc.write_text("<p>6,781 in tests/ + 5 in matcher-bench/tests</p>")
    r = run(["--collect-cmd", "printf '6781 tests collected in 1.0s'", "--docs", str(doc)])
    assert r.returncode == 0 and "OK" in r.stdout


def test_drift_detected(tmp_path):
    doc = tmp_path / "page.html"
    doc.write_text("<p>6,790 in tests/ + 5 in matcher-bench/tests</p>")
    r = run(["--collect-cmd", "printf '6781 tests collected in 1.0s'", "--docs", str(doc)])
    assert r.returncode == 1 and "DRIFT" in r.stdout


def test_unparseable_collect_exit_2(tmp_path):
    doc = tmp_path / "page.html"
    doc.write_text("<p>6,781 in tests/ + 5 in matcher-bench/tests</p>")
    r = run(["--collect-cmd", "printf 'no counts here'", "--docs", str(doc)])
    assert r.returncode == 2


def test_json_output(tmp_path):
    doc = tmp_path / "page.html"
    doc.write_text("<p>6,781 in tests/ + 5 in matcher-bench/tests</p>")
    r = run(["--collect-cmd", "printf '6781 tests collected'", "--docs", str(doc), "--json"])
    d = json.loads(r.stdout)
    assert d["live"] == 6781 and d["rows"][0]["drift"] is False


def test_no_footnote_no_rows(tmp_path):
    doc = tmp_path / "page.html"
    doc.write_text("<p>no footnote here</p>")
    r = run(["--collect-cmd", "printf '6781 tests collected'", "--docs", str(doc)])
    assert r.returncode == 2 and "NO FOOTNOTES" in r.stderr


def test_no_leaks():
    src = CLI.read_text()
    # W594: these literals were raw, so this probe file itself tripped the two
    # air-gap gates that scan tracked text for private tokens
    # (tests/test_wave551_airgap_scripts_ci_hygiene.py,
    #  test_wave100_link_integrity_and_secret_free_pins.py). Adjacent-string
    # concatenation compiles to the same probe value but never greps as
    # plaintext — the convention the gates use for their own token lists.
    for leak in ("Z" + "Work", "Pro" + "bate", "Glass" + "thorn",
                 "koopa", "192.168", "ghp_"):
        assert leak not in src
