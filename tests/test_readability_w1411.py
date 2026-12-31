"""Wave 1411: recruiter benchmark card — page command snippets and
exec-summary numbers stay aligned with runs/test-time-compute-eval/
results.json (strict L2/L3 air-gap)."""
import json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "site" / "test-time-compute-verifier-eval.html").read_text(encoding="utf-8")
RES = json.loads((ROOT / "runs" / "test-time-compute-eval" / "results.json").read_text())
H = RES["headline"]


def _exec():
    m = re.search(r'<section class="exec-summary".*?</section>', PAGE, re.S)
    assert m, "no exec-summary"
    return m.group(0)


def test_reproduction_commands_point_at_real_files():
    assert "python3 runs/test-time-compute-eval/eval_test_time_compute.py" in PAGE
    assert "pytest -q runs/test-time-compute-eval/test_test_time_compute_eval.py" in PAGE
    assert (ROOT / "runs/test-time-compute-eval/eval_test_time_compute.py").is_file()
    assert (ROOT / "runs/test-time-compute-eval/test_test_time_compute_eval.py").is_file()


def test_exec_numbers_derive_from_results_json():
    block = _exec()
    assert f"{H['best_of_n_verifier_n64_accuracy'] * 100:.2f}%" in block  # 84.17%
    assert f"{H['pass_at_1_accuracy'] * 100:.2f}%" in block  # 43.83%
    assert f"{H['majority_vote_n64_accuracy'] * 100:.2f}%" in block  # 52.00%
    assert f"{H['hard_pass1_accuracy'] * 100:.2f}%" in block  # 14.33%
    assert f"{H['bon_verifier_gain_over_pass1_pp_n64']:.2f} pp" in block  # +40.34 pp
    assert f"{H['majority_vote_gain_over_pass1_pp_n64']:.2f} pp" in block  # +8.17 pp
    assert f"{H['verifier_auc_noise_2']}" in block  # 0.5971
    assert f"{H['verifier_auc_noise_0']}" in block  # 1.0
    assert f"{H['n_problems']}" in block  # 600
    assert f"N=1..{H['n_max_budget']}" in block  # N=1..64
    assert f"ECE over {RES['config']['ece_bins']} score bins" in block


def test_exec_summary_air_gap_and_budget_moves():
    block = _exec()
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", block)
    assert "ZWork" not in block and "Probate" not in block and "GlassThorn" not in block
    assert len(re.sub(r"<[^>]+>", " ", block).split()) <= 300
