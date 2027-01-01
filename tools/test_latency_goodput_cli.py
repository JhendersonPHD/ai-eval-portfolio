import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from latency_goodput_cli import build_report, main, parse_requests  # noqa: E402

# Ceilings 200/50: both, ttft_only, tpot_only, neither, plus one missing TPOT.
SAMPLE = [(100, 30), (100, 80), (300, 30), (300, 80), (100, None)]


def test_parse_requests_aliases_and_missing():
    text = ('{"ttft_ms": 100, "tpot_ms": 30}\n'
            '{"first_token_ms": 250, "token_ms": 10}\n'
            '{"ttft": 50}\n')
    assert parse_requests(text) == [(100.0, 30.0), (250.0, 10.0), (50.0, None)]
    assert parse_requests({"requests": [{"ttft": 1, "tpot": 2}]}) == [(1.0, 2.0)]
    assert parse_requests([{"ttft": -5, "tpot": 1}]) == [(None, 1.0)]  # negative ignored
    try:
        parse_requests([])
    except ValueError:
        pass
    else:
        raise AssertionError("need at least 1 request")


def test_build_report_breakdown_and_ratio():
    report = build_report(SAMPLE, ttft_ceiling=200.0, tpot_ceiling=50.0)
    assert report["schema"] == "l3-portfolio/latency-goodput/v1"
    assert report["n_requests"] == 5 and report["n_scored"] == 4 and report["n_missing"] == 1
    assert report["breakdown"] == {"both": 1, "ttft_only": 1, "tpot_only": 1, "neither": 1}
    assert report["goodput_ratio"] == 0.25
    assert report["ttft_pass_rate"] == 0.5 and report["tpot_pass_rate"] == 0.5
    # Nearest-rank p50 of [100,100,300,300] -> index ceil(0.5*4)-1 = 1 -> 100.
    assert report["ttft_percentiles_ms"]["p50"] == 100.0
    assert report["ttft_percentiles_ms"]["p99"] == 300.0
    assert build_report([(None, None)])["goodput_ratio"] is None


def _write(tmp_path, payload, suffix=".jsonl"):
    src = tmp_path / f"requests{suffix}"
    src.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    return src


def test_main_exit_codes_and_out(tmp_path):
    src = _write(tmp_path, "\n".join(json.dumps({"ttft_ms": t, "tpot_ms": p})
                                     for t, p in SAMPLE if p is not None))
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["goodput_ratio"] == 0.25
    assert main([str(src), "--ttft-ceiling", "0"]) == 2
    assert main([str(tmp_path / "missing.jsonl")]) == 2
