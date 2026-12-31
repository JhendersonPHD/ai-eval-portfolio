#!/usr/bin/env python3
"""W963: full JSON<->HTML parity for the recruiter benchmark card.

W320 pinned only the footnote. This pins commands, Expect lines,
pinned_subset, audit_90s_pages, heading_outline and air_gap_leaks
against a fresh extraction from site/recruiter-benchmark-card.html,
plus the committed file being byte-identical to a fresh render.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_recruiter_benchmark_card_json as b  # noqa: E402

HTML = ROOT / "site" / "recruiter-benchmark-card.html"
JSON = ROOT / "site" / "recruiter-benchmark-card.json"


def test_committed_json_is_fresh_render():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_recruiter_benchmark_card_json.py"),
                        "--root", str(ROOT), "--check"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


def test_json_fields_match_html_extraction():
    data = json.loads(JSON.read_text(encoding="utf-8"))
    assert data == json.loads(b.render(HTML.read_text(encoding="utf-8")))


def test_commands_expect_pinned_and_air_gap():
    data = json.loads(JSON.read_text(encoding="utf-8"))
    assert len(data["commands"]) == 3 and len(data["expect"]) == 3
    assert data["commands"][0] == "python3 run_all_benchmarks.py --summary"
    assert data["expect"][0].startswith("SUMMARY:")
    assert data["pinned_subset"]["passed"] == 498
    assert data["pinned_subset"]["verified_date"] == data["footnote"]["measured_date"]
    assert data["air_gap_leaks"] == []
    assert len(data["audit_90s_pages"]) == 4
    assert data["heading_outline"][0] == {"level": 1, "text": "Recruiter Benchmark Card"}
