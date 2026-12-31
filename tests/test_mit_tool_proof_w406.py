import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_mit_tool_proof_w406 import TOOLS, check_card, check_tool, main  # noqa: E402

GOOD_CARD = ("MIT OSS tool proof MIT-licensed judge_kappa_gate.py kappa=0.5238 "
             "retry_latency_budget.py p90=4500.0ms pass_at_k_gate.py pass@3=0.3542 wilson_ci_gate.py Wilson CI [0.7149, 0.9166] f1_gate.py F1=0.7755 auroc_gate.py AUROC 0.875 ece_gate.py ECE=0.08 brier_gate.py Brier 0.025 bootstrap_ci_gate.py Bootstrap CI [0.7400, 0.9400] mcc_gate.py MCC=0.5604 logloss_gate.py Log-loss 0.1643 "
             "mcnemar_gate.py chi2=4.2667 p=0.0389 "
             "rouge_l_gate.py mean_f1=0.5833 token_f1_gate.py mean token F1=0.8364")


def test_good_card_passes():
    assert check_card(GOOD_CARD) == []


def test_twelfth_tool_is_load_bearing():
    """W598: the roster entry added after et1 W1571 must actually be checked.

    Without this, adding mcnemar_gate.py to TOOLS while leaving GOOD_CARD at
    eleven entries is indistinguishable from a gate that ignores the tool.
    """
    stale = GOOD_CARD.replace("mcnemar_gate.py chi2=4.2667 p=0.0389", "")
    issues = check_card(stale)
    assert "card does not name mcnemar_gate.py" in issues
    assert ("card does not cite mcnemar_gate.py demo output "
            "'chi2=4.2667 p=0.0389'") in issues
    wrong_quote = GOOD_CARD.replace("chi2=4.2667 p=0.0389", "chi2=9.9999 p=0.9999")
    assert ("card does not cite mcnemar_gate.py demo output "
            "'chi2=4.2667 p=0.0389'") in check_card(wrong_quote)


def test_latest_roster_entries_are_load_bearing():
    """W462: rouge_l + token_f1 joined after mcnemar; each must be checked.

    Same law as test_twelfth_tool_is_load_bearing, over the two newest:
    a stale GOOD_CARD (or a gate that ignores a tool) must fail, and a
    wrong quote must fail.
    """
    for name, out in TOOLS[-2:]:
        stale = GOOD_CARD.replace(f"{name} {out}", "")
        assert f"card does not name {name}" in check_card(stale)
        assert f"card does not cite {name} demo output {out!r}" in check_card(stale)
        wrong = GOOD_CARD.replace(out, out.replace("0.", "9."))
        assert f"card does not cite {name} demo output {out!r}" in check_card(wrong)

def test_missing_tool_and_demo_output():
    issues = check_card("MIT OSS tool proof MIT-licensed judge_kappa_gate.py")
    assert "card does not cite judge_kappa_gate.py demo output 'kappa=0.5238'" in issues
    assert "card does not name retry_latency_budget.py" in issues


def test_tool_on_disk(tmp_path):
    d = tmp_path / "site" / "oss-tools"
    d.mkdir(parents=True)
    p = d / "judge_kappa_gate.py"
    p.write_text('#!/usr/bin/env python3\n"""x (MIT-licensed)."""\n')
    p.chmod(0o755)
    assert check_tool(tmp_path, "judge_kappa_gate.py") == []
    p.chmod(0o644)
    assert check_tool(tmp_path, "judge_kappa_gate.py") == ["judge_kappa_gate.py not executable"]
    assert check_tool(tmp_path, "nope.py") == ["nope.py missing"]


def test_real_site_ok():
    assert main([]) == 0
