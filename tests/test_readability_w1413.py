"""Wave 1413: recruiter benchmark card — memory-eval page command snippets
and exec-summary numbers stay aligned with
runs/test-time-compute-memory-eval/results.json (strict L2/L3 air-gap)."""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "test-time-compute-memory-eval.html").read_text(encoding="utf-8")
RES = json.loads((ROOT / "runs" / "test-time-compute-memory-eval" / "results.json").read_text())
A = RES["experiment_a_ttc"]
B = RES["experiment_b_memory"]


def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', PAGE, re.S)
    assert m, "no exec-summary"
    return m.group(0)


def test_reproduction_commands_point_at_real_files():
    assert "python3 runs/test-time-compute-memory-eval/ttc_memory_bench.py" in PAGE
    assert "pytest runs/test-time-compute-memory-eval/test_ttc_memory_bench.py" in PAGE
    assert "(14 offline tests)" in PAGE
    assert (ROOT / "runs/test-time-compute-memory-eval/ttc_memory_bench.py").is_file()
    assert (ROOT / "runs/test-time-compute-memory-eval/test_ttc_memory_bench.py").is_file()
    assert (ROOT / "runs/test-time-compute-memory-eval/ci_replay_fixture.json").is_file()


def test_exec_numbers_derive_from_results_json():
    block = _exec()
    assert f"{A['sampled_pass_at_1'] * 100:.1f}%" in block  # 47.9%
    assert f"{A['greedy_pass_at_1'] * 100:.1f}%" in block  # 38.9%
    assert f"{A['verifier_bon_at_2'] * 100:.1f}%" in block  # 61.1%
    assert f"{A['majority_at_2'] * 100:.1f}%" in block  # 55.6%
    assert f"{A['verifier_bon_at_4'] * 100:.1f}%" in block  # 70.2%
    assert f"{A['majority_at_4'] * 100:.1f}%" in block  # 65.4%
    assert f"{A['token_budget_truncation_failures']}/{A['stochastic_failures']}" in block  # 57/75
    assert f"{A['finish_reason_length_failures']}/{A['stochastic_failures']}" in block  # 59/75
    rot = B["context_rot_overall"]
    assert f"{rot['compacted_scratchpad']['full_exact_match'] * 100:.1f}%" in block  # 90.0%
    assert f"{rot['raw_full_history']['full_exact_match'] * 100:.1f}%" in block  # 65.0%
    assert f"{rot['compacted_scratchpad']['stale_fact_rate'] * 100:.1f}%" in block  # 5.0%
    assert f"{A['total_tokens'] + B['total_tokens']:,}" in block  # 559,927
    assert f"seed={RES['seed']}" in PAGE and f"n_boot={RES['n_boot']}" in PAGE


def test_exec_summary_air_gap_and_budget_moves():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
