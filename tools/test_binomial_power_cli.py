import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from binomial_power_cli import build_report, main, minimum_n  # noqa: E402


def test_minimum_n_properties_lower():
    result = minimum_n(0.9, 0.7, alpha=0.05, power=0.8, direction="lower")
    assert result["n"] is not None and result["achieved_alpha"] <= 0.05
    assert result["achieved_power"] >= 0.8
    # Minimality: n-1 fails the power target (or has no valid critical k).
    smaller = minimum_n(0.9, 0.7, alpha=0.05, power=0.8, direction="lower", max_n=result["n"] - 1)
    assert smaller["n"] is None


def test_minimum_n_higher_mirrors_lower():
    lower = minimum_n(0.9, 0.7, alpha=0.05, power=0.8, direction="lower")
    higher = minimum_n(0.1, 0.3, alpha=0.05, power=0.8, direction="higher")  # complement of lower
    assert lower["n"] == higher["n"] and abs(lower["achieved_power"] - higher["achieved_power"]) < 1e-12


def test_minimum_n_unreachable():
    result = minimum_n(0.9, 0.89, alpha=0.05, power=0.8, direction="lower", max_n=10)
    assert result == {"n": None, "critical_k": None, "achieved_alpha": None, "achieved_power": None}


def test_main_exit_codes_and_out(tmp_path):
    dest = tmp_path / "nested" / "report.json"
    assert main(["--p0", "0.9", "--p1", "0.7", "--out", str(dest)]) == 0
    report = json.loads(dest.read_text())
    assert report["schema"] == "l3-portfolio/binomial-power/v1" and report["n"] is not None
    assert main(["--p0", "0.9", "--p1", "0.95"]) == 2  # p1 > p0 for lower
    assert main(["--p0", "1.0", "--p1", "0.7"]) == 2
    assert main(["--p0", "0.9", "--p1", "0.7", "--power", "1.0"]) == 2
