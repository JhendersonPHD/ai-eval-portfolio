"""Wave 308: machine-readable recruiter benchmark card JSON.

The JSON is generated from site/recruiter-benchmark-card.html, so it must
never drift from the HTML: same commands, Expect lines, footnote counts,
pinned date, audit-90s links, and a clean heading outline.
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "site" / "recruiter-benchmark-card.html"
JSON_PATH = ROOT / "site" / "recruiter-benchmark-card.json"
BUILDER = ROOT / "scripts" / "build_recruiter_benchmark_card_json.py"


def _load():
    return json.loads(JSON_PATH.read_text(encoding="utf-8"))


def test_json_in_sync_with_html_extraction():
    result = subprocess.run([sys.executable, str(BUILDER), "--check"],
                           capture_output=True, text=True, cwd=ROOT)
    assert result.returncode == 0, result.stdout + result.stderr


def test_json_commands_and_expect_match_html():
    import html as _html
    data = _load()
    html_text = _html.unescape(PAGE.read_text(encoding="utf-8"))
    assert data["commands"] == [
        "python3 run_all_benchmarks.py --summary",
        "pytest -q && pytest -q matcher-bench/tests",
        "python3 ../build/preflight_publish_audit.py --dry-run",
    ]
    assert len(data["expect"]) == len(data["commands"]) == 3
    for command in data["commands"]:
        assert command in html_text
    for expect in data["expect"]:
        assert expect in html_text
    assert data["audit_90s_pages"] == [
        "eval-reproduction-guide.html#audit-90s",
        "index.html#audit-90s",
        "proof-matrix.html#audit-90s",
        "recruiter-pack.html#audit-90s",
    ]


def test_json_footnote_and_pinned_dates_agree():
    data = _load()
    assert data["footnote"]["matcher_bench_collected"] == 5
    assert data["pinned_subset"]["passed"] == 498
    assert data["pinned_subset"]["verified_date"] == data["footnote"]["measured_date"]
    assert data["footnote"]["tests_collected"] > data["pinned_subset"]["passed"]


def test_json_heading_outline_and_air_gap():
    data = _load()
    outline = data["heading_outline"]
    assert [h["level"] for h in outline] == [1, 2, 2, 2, 2]
    assert outline[0]["text"] == "Recruiter Benchmark Card"
    assert data["air_gap_leaks"] == []
    assert 'rel="alternate" type="application/json"' in PAGE.read_text(encoding="utf-8")
