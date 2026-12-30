"""Wave 331 — exec-summary total length + signposting."""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_summary_length import exec_length_issues, main  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def _block(words, strongs=0):
    body = " ".join(["evidence"] * words)
    for _ in range(strongs):
        body += " <strong>signpost</strong>"
    return f'<section class="exec-summary"><p>{body}</p></section>'


def test_site_clean():
    assert main(["--root", str(ROOT / "site")]) == 0


def test_over_max_flagged():
    issues = exec_length_issues(_block(321, strongs=10))
    assert issues and issues[0]["kind"] == "over-max"


def test_long_unsignposted_flagged():
    issues = exec_length_issues(_block(201, strongs=4))
    assert issues and issues[0]["kind"] == "long-unsignposted"


def test_long_signposted_passes():
    assert exec_length_issues(_block(201, strongs=5)) == []


def test_short_block_passes_without_signposts():
    assert exec_length_issues(_block(50)) == []


def test_cli_exit_zero():
    r = subprocess.run([sys.executable, "scripts/check_exec_summary_length.py"],
                       cwd=ROOT, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
