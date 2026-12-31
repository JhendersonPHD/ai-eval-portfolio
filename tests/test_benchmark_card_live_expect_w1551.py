"""Wave 1551: benchmark-card Expect lines verified live, not just pinned.

Prior waves pin the Expect strings textually. This one runs the first
command for real and checks the JSON twin's commands/expect order and
footnote arithmetic against the HTML page it claims to mirror.
"""
import json
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "site" / "recruiter-benchmark-card.html").read_text(encoding="utf-8")
CARD = json.loads((ROOT / "site" / "recruiter-benchmark-card.json").read_text(encoding="utf-8"))


def test_run_all_benchmarks_summary_matches_card_expect_live():
    r = subprocess.run([sys.executable, "run_all_benchmarks.py", "--summary"],
                       capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stderr[-500:]
    assert "SUMMARY: 5 not-reproducible \u00b7 14 reproduced" in r.stdout
    assert CARD["expect"][0] == "SUMMARY: 5 not-reproducible \u00b7 14 reproduced"


def test_json_commands_and_expect_order_match_html():
    expect_para = re.search(r"<p>Expect: (.*?)</p>", HTML, re.S).group(1)
    pre = re.search(r"<pre><code>(.*?)</code></pre>", HTML, re.S).group(1)
    html_cmds = [html.unescape(line.strip()) for line in pre.splitlines() if line.strip()]
    assert html_cmds == CARD["commands"], (html_cmds, CARD["commands"])
    html_expect = re.findall(r"<code>([^<]+)</code>", expect_para)
    assert html_expect == CARD["expect"], (html_expect, CARD["expect"])


def test_footnote_arithmetic_and_air_gap():
    fn = CARD["footnote"]
    assert fn["total_collected"] == fn["tests_collected"] + fn["matcher_bench_collected"]
    assert fn["measured_date"] == "2026-12-31"
    assert CARD["air_gap_leaks"] == []
    assert "consulting" not in HTML.lower() and "scope of work" not in HTML.lower()
