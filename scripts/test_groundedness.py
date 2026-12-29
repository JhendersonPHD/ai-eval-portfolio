import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import groundedness as g  # noqa: E402

CLI = Path(__file__).parent / "groundedness.py"


def run_cli(tmp_path, records, *extra, stdin=False):
    if stdin:
        data = "".join(json.dumps(r) + "\n" for r in records)
        return subprocess.run([sys.executable, str(CLI), "--input", "-", "--json", *extra],
                              input=data, capture_output=True, text=True)
    path = tmp_path / "claims.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def test_all_supported_ratio_one():
    r = g.analyze(["supported", "supported"])
    assert r["claim_support_ratio"] == pytest.approx(1.0)
    assert r["strict_ratio"] == pytest.approx(1.0)
    assert r["claims_total"] == 2


def test_known_weighted_and_strict_ratios():
    # 2 supported + 1 partial + 1 unsupported = 2.5/4 weighted, 2/4 strict.
    r = g.analyze(["supported", "supported", "partial", "unsupported"])
    assert r["claim_support_ratio"] == pytest.approx(0.625)
    assert r["strict_ratio"] == pytest.approx(0.5)
    assert r["counts"] == {"supported": 2, "partial": 1, "unsupported": 1, "contradicted": 0}


def test_contradicted_counts_zero_and_bool_aliases(tmp_path):
    proc = run_cli(tmp_path, [{"claim": "x", "support": True}, {"claim": "y", "support": False},
                              {"claim": "z", "support": "contradicted"}], stdin=True)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["claim_support_ratio"] == pytest.approx(1 / 3)
    assert out["counts"]["contradicted"] == 1


def test_nested_claims_list_aggregates(tmp_path):
    proc = run_cli(tmp_path, [{"claims": [{"claim": "a", "support": "supported"},
                                          {"claim": "b", "support": "partial"}]},
                              {"claim": "c", "support": "unsupported"}], stdin=True)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["claims_total"] == 3
    assert out["claim_support_ratio"] == pytest.approx(0.5)


def test_cli_custom_fields_and_threshold_exits(tmp_path):
    data = [{"statement": "x", "verdict": "supported"}, {"statement": "y", "verdict": "unsupported"}]
    base = ("--claim-field", "statement", "--support-field", "verdict")
    assert run_cli(tmp_path, data, *base, "--min-ratio", "0.6", stdin=True).returncode == 2
    assert run_cli(tmp_path, data, *base, "--min-ratio", "0.5", stdin=True).returncode == 0
    assert run_cli(tmp_path, data, *base, "--min-strict-ratio", "0.6", stdin=True).returncode == 2


def test_validation_errors(tmp_path):
    assert run_cli(tmp_path, [{"claim": "x", "support": "maybe"}]).returncode == 1
    assert run_cli(tmp_path, [{"claim": "", "support": "supported"}]).returncode == 1
    assert run_cli(tmp_path, [{"support": "supported"}]).returncode == 1
    assert run_cli(tmp_path, [{"claims": []}]).returncode == 1
    assert run_cli(tmp_path, [{"claims": "supported"}]).returncode == 1
    assert run_cli(tmp_path, []).returncode == 1
    assert run_cli(tmp_path, [{"claim": "x", "support": "supported"}], "--min-ratio", "1.5").returncode == 1


def test_text_smoke_and_schema(tmp_path):
    path = tmp_path / "claims.jsonl"
    path.write_text(json.dumps({"claim": "x", "support": "supported"}) + "\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(path)], capture_output=True, text=True)
    assert proc.returncode == 0 and "claim_support_ratio=1.0000" in proc.stdout
    assert g.analyze(["supported"])["schema"] == "continuous/groundedness/v1"


def test_case_insensitive_support_aliases():
    assert g._normalize_support(" SUPPORTED ", 1) == "supported"
    assert g._normalize_support("Half", 1) == "partial"
    assert g._normalize_support("0", 1) == "unsupported"
