"""Wave 1465: judge-drift-check README — per-step expected output.

Quickstart steps 2 and 3 each carry their own copy-paste bash block
followed by a text expected-output block, verified live 2026-12-30
(fixture score 204 rc=2; --bootstrap 200 score 214 rc=2).
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
README = (REPO / "site/oss-tools/judge-drift-check/README.md").read_text(encoding="utf-8")

FIXTURE = ("BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, "
           "mean kappa 0.430, rubric max-delta 0.921, verbosity signals 1 | "
           "score 204 | report report.html")
BOOTSTRAP = ("BLOCK: 11 swap pairs, 4 flips (36.4%), alpha 0.421 unreliable, "
             "alpha 95% CI [-0.250, 1.000], mean kappa 0.430, rubric max-delta "
             "0.921, verbosity signals 1 | score 214 | report report.html")


def _section(heading: str) -> str:
    start = README.index(heading)
    nxt = README.find("\n## ", start + len(heading))
    return README[start:nxt if nxt > 0 else None]


def test_expected_output_sections_exist_in_order():
    heads = ["## Expected output — step 2 (fixture, rc=2)",
             "## Expected output — step 3 (bootstrap, rc=2)"]
    pos = [README.index(h) for h in heads]
    assert pos == sorted(pos)
    assert README.index("## Quickstart") < pos[0]


def test_step2_expected_output_exact_and_after_command():
    sec = _section("## Expected output — step 2 (fixture, rc=2)")
    assert "judge-drift-check --fixture --out report.html" in sec
    assert FIXTURE in sec
    assert sec.index("judge-drift-check --fixture --out report.html") < sec.index(FIXTURE)
    assert "```text" in sec


def test_step3_expected_output_exact_and_after_command():
    sec = _section("## Expected output — step 3 (bootstrap, rc=2)")
    assert "--bootstrap 200" in sec
    assert BOOTSTRAP in sec
    assert sec.index("--bootstrap 200") < sec.index(BOOTSTRAP)
    assert "```text" in sec


def test_top_verified_block_agrees_with_quickstart():
    assert FIXTURE in README and BOOTSTRAP in README
    assert README.count(FIXTURE) >= 2 and README.count(BOOTSTRAP) >= 2


def test_no_air_gap_leaks():
    assert "GlassThorn" not in README
    assert not re.search(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b", README)
