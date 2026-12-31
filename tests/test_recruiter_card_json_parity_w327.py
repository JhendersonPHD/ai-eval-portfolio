"""Wave 327 — semantic JSON/HTML parity for the recruiter benchmark card."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_recruiter_benchmark_card_json import extract  # noqa: E402
from check_recruiter_card_json_parity import check_parity, main  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "site/recruiter-benchmark-card.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "site/recruiter-benchmark-card.json").read_text(encoding="utf-8"))


def test_committed_json_matches_html():
    assert check_parity(HTML, DATA) == []


def test_cli_ok():
    assert main(["--root", str(ROOT)]) == 0


def test_stale_collect_count_names_field():
    stale = json.loads(json.dumps(DATA))
    stale["footnote"]["tests_collected"] = 5904
    issues = check_parity(HTML, stale)
    assert any(i.startswith("footnote:") for i in issues)


def test_pinned_date_must_equal_measured_date():
    drift = json.loads(json.dumps(DATA))
    drift["pinned_subset"]["verified_date"] = "2026-12-29"
    issues = check_parity(HTML, drift)
    assert any("pinned verified_date" in i for i in issues)


def test_air_gap_leak_flagged():
    leaky = json.loads(json.dumps(DATA))
    leaky["air_gap_leaks"] = ["192.168."]
    issues = check_parity(HTML, leaky)
    assert any("air_gap_leaks" in i for i in issues)


def test_extract_is_source_of_truth():
    # The JSON on disk must equal a fresh extraction, field for field.
    assert DATA == extract(HTML)
