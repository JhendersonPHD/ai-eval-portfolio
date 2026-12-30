"""Wave 1469: promptdiff lab — hardware/seed caveat footnotes under charts."""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
HTML = (REPO / "site/benchmark-promptdiff-telemetry-lab.html").read_text(encoding="utf-8")
CSS = (REPO / "site/benchmark-promptdiff-telemetry-lab.css").read_text(encoding="utf-8")


def test_two_caveats_inside_figures():
    assert HTML.count('class="bpt-caveat"') == 2
    for fig in re.findall(r'<figure class="bpt-card">.*?</figure>', HTML, re.S):
        if 'bpt-caveat' in fig:
            assert 'bpt-card-note' in fig  # caveat follows the note, inside figure
    assert HTML.count('class="bpt-caveat"') <= HTML.count('<figure class="bpt-card">')


def test_hardware_caveat_exact():
    assert "<strong>Hardware / seed caveat:</strong> 9 synthetic runs on committed fixtures" in HTML
    assert "no GPU, clock, or driver dependence" in HTML
    assert "not hardware benchmarks" in HTML


def test_seed_caveat_exact():
    assert "<strong>Seed caveat:</strong> 7 prompts &times; 6 seeds = 42 possible cells; only 29 recorded (13 ragged" in HTML
    assert "a missing seed is not a pass or a fail" in HTML
    assert "no hardware timing is involved" in HTML


def test_caveat_css_defined():
    assert ".bpt-caveat {" in CSS and ".bpt-caveat strong" in CSS


def test_no_air_gap_leaks():
    assert "GlassThorn" not in HTML
    assert not re.search(r"\b(?:10|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+\b", HTML)
