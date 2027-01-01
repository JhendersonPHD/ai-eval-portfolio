import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from hallucination_rate_cli import build_report, main, parse_claims, wilson_interval  # noqa: E402


def test_wilson_interval_edges():
    # 0/10 and 10/10 stay inside [0, 1] and exclude the opposite edge.
    lo, hi = wilson_interval(0, 10, 95)
    assert lo == 0.0 and 0 < hi < 1
    lo, hi = wilson_interval(10, 10, 95)
    assert abs(hi - 1.0) < 1e-12 and 0 < lo < 1
    lo, hi = wilson_interval(5, 10, 95)
    assert abs(lo + hi - 1.0) < 1e-12 and lo < 0.5 < hi
    assert wilson_interval(0, 0, 95) == (None, None)


def test_parse_claims_aliases():
    text = ('{"supported": true, "slice": "retrieval"}\n'
            '{"verdict": "Unsupported", "group": "generation"}\n'
            '{"grounded": 1}\n')
    assert parse_claims(text) == [(True, "retrieval"), (False, "generation"), (True, "unspecified")]
    try:
        parse_claims('[{"supported": "maybe"}]')
    except ValueError:
        pass
    else:
        raise AssertionError("bad verdict")


def test_build_report_slices_and_complement():
    claims = [(True, "retrieval")] * 3 + [(False, "retrieval")] + [(False, "generation")] * 2
    report = build_report(claims, level=95)
    assert report["overall"]["n"] == 6 and report["overall"]["n_supported"] == 3
    assert report["overall"]["supported_rate"] == 0.5
    retrieval = report["slices"]["retrieval"]
    assert retrieval["supported_rate"] == 0.75 and retrieval["unsupported_rate"] == 0.25
    # Unsupported CI is the complement of the supported CI (bounds swapped).
    assert abs(retrieval["unsupported_ci"]["lo"] - (1 - retrieval["supported_ci"]["hi"])) < 1e-12
    assert report["slices"]["generation"]["supported_rate"] == 0.0


def _write(tmp_path, payload, suffix=".jsonl"):
    src = tmp_path / f"claims{suffix}"
    src.write_text(payload if isinstance(payload, str) else json.dumps(payload))
    return src


def test_main_exit_codes_and_out(tmp_path):
    src = _write(tmp_path, [{"supported": True, "slice": "a"},
                            {"supported": False, "slice": "a"}])
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--out", str(dest)]) == 0
    assert json.loads(dest.read_text())["overall"]["supported_rate"] == 0.5
    assert main([str(tmp_path / "missing.jsonl")]) == 2
