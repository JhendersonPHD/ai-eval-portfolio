import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from benchmark_card_gate import check_card, extract_headings, main  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
HTML = (REPO / "site/recruiter-benchmark-card.html").read_text()
CARD = json.loads((REPO / "site/recruiter-benchmark-card.json").read_text())
CMDS = ["python3 run_all_benchmarks.py --summary", "pytest -q", "python3 audit.py"]
GOOD_HTML = "<h1>Recruiter Benchmark Card</h1><h2>In 15 seconds</h2> " + " ".join(CMDS)


def _card(**over):
    c = {"heading_outline": [{"level": 1, "text": "Recruiter Benchmark Card"},
                             {"level": 2, "text": "In 15 seconds"}],
         "commands": list(CMDS), "air_gap_leaks": [],
         "footnote": {"tests_collected": 10, "matcher_bench_collected": 5, "total_collected": 15},
         "pinned_subset": {"passed": 3}}
    c.update(over)
    return c


def _root(tmp_path):
    (tmp_path / "site/oss-tools").mkdir(parents=True, exist_ok=True)
    (tmp_path / "site/oss-tools/token_f1_gate.py").write_text('"""MIT-licensed."""')
    lic = tmp_path / "site/oss-tools/demo"
    lic.mkdir(exist_ok=True)
    (lic / "LICENSE").write_text("MIT License")
    return tmp_path


def test_extract_headings_strips_tags_and_skips_h3():
    assert extract_headings("<h1>A <b>x</b></h1><h3>skip</h3><h2>B</h2>") == [
        {"level": 1, "text": "A x"}, {"level": 2, "text": "B"}]


def test_good_card_passes(tmp_path):
    assert check_card(_card(), GOOD_HTML, _root(tmp_path))["passes"]


def test_heading_drift_fails(tmp_path):
    r = check_card(_card(), "<h1>Other</h1>", _root(tmp_path))
    assert not r["passes"] and any("heading_outline" in e for e in r["errors"])


def test_footnote_arithmetic_and_pinned_bounds(tmp_path):
    bad = _card(footnote={"tests_collected": 10, "matcher_bench_collected": 5, "total_collected": 99})
    assert not check_card(bad, GOOD_HTML, _root(tmp_path))["passes"]
    assert not check_card(_card(pinned_subset={"passed": 11}), GOOD_HTML, _root(tmp_path))["passes"]


def test_air_gap_leak_fails(tmp_path):
    assert not check_card(_card(), GOOD_HTML + " Gla\u0073sThorn consulting", _root(tmp_path))["passes"]


def test_real_card_and_html_pass():
    r = check_card(CARD, HTML, REPO)
    assert r["passes"], r["errors"]


def test_cli_real_files_exit_0():
    p = subprocess.run([sys.executable, str(Path(__file__).parent / "benchmark_card_gate.py"),
                        "--html", str(REPO / "site/recruiter-benchmark-card.html"),
                        "--json", str(REPO / "site/recruiter-benchmark-card.json"),
                        "--root", str(REPO)], capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.startswith("PASS"), p.stdout + p.stderr


def test_cli_missing_file_exit_2(tmp_path):
    assert main(["--html", str(tmp_path / "nope.html"), "--json", str(tmp_path / "nope.json"),
                 "--root", str(tmp_path)]) == 2

def test_demo_data_passes_with_temp_root(tmp_path):
    from benchmark_card_gate import demo_data
    card, html = demo_data()
    (tmp_path / "site/oss-tools/demo").mkdir(parents=True)
    (tmp_path / "site/oss-tools/token_f1_gate.py").write_text('"""MIT-licensed."""')
    (tmp_path / "site/oss-tools/demo/LICENSE").write_text("MIT License")
    assert check_card(card, html, tmp_path)["passes"]


def test_cli_demo_exit_0():
    p = subprocess.run([sys.executable, str(Path(__file__).parent / "benchmark_card_gate.py"),
                        "--demo"], capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.startswith("PASS"), p.stdout + p.stderr
