import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_boundary_grounding_w363 import check_file, main

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

GOOD = """<section class="exec-summary"><p><strong>Bottom line:</strong> Demo verdict with a number.</p><p><strong>Boundary:</strong> Fixture-only seeded six-problem fixture; intervals are fixture-scoped, not live telemetry.</p></section>"""


def _write(tmp_path, text):
    p = tmp_path / "x.html"
    p.write_text(text, encoding="utf-8")
    return p


def test_real_site_clean():
    assert main(["--dir", str(SITE)]) == 0


def test_good_and_non_exec_pages(tmp_path):
    assert check_file(_write(tmp_path, GOOD)) == []
    assert check_file(_write(tmp_path, "<p>No exec summary here.</p>")) == []


def test_missing_short_and_no_cue(tmp_path):
    assert check_file(_write(tmp_path, '<section class="exec-summary"><p><strong>Bottom line:</strong> Demo verdict.</p></section>')) == [
        "x.html:BOUNDARY_MISSING"]
    short = GOOD.replace("Fixture-only seeded six-problem fixture; intervals are fixture-scoped, not live telemetry.",
                         "Fixture-only — no real-model ranking claimed.")
    assert check_file(_write(tmp_path, short)) == ["x.html:BOUNDARY_TOO_SHORT:6"]
    nocue = GOOD.replace("Fixture-only seeded six-problem fixture; intervals are fixture-scoped, not live telemetry.",
                         "Results are measured and published on this page for everyone to see.")
    assert check_file(_write(tmp_path, nocue)) == ["x.html:BOUNDARY_NO_CUE"]


def test_cli_missing_dir():
    assert main(["--dir", "/nonexistent-w363"]) == 2
