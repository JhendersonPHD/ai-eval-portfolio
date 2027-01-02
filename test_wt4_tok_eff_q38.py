import pytest

from wt4_tok_eff_q38 import config_efficiency, episode_tokens, rank_configs


def test_config_efficiency_known_values():
    result = config_efficiency("cfg-a", [
        {"success": True, "tokens": 100},
        {"success": True, "tokens": 300},
        {"success": False, "tokens": 200},
        {"success": False, "tokens": 200},
    ])
    assert result["pass_rate"] == 0.5 and result["mean_tokens"] == 200.0
    assert result["efficiency"] == pytest.approx(0.5 / 200)
    assert result["passes_per_1k_tokens"] == pytest.approx(2.5)
    assert result["mean_tokens_passed"] == 200.0


def test_token_aliases_and_pairs():
    assert episode_tokens({"prompt_tokens": 10, "completion_tokens": 5}) == 15.0
    assert episode_tokens({"input_tokens": 10, "output_tokens": 5}) == 15.0
    assert episode_tokens((True, 42)) == 42.0
    result = config_efficiency("cfg-b", [(True, 100), (False, 100)])
    assert result["pass_rate"] == 0.5 and result["mean_tokens"] == 100.0
    with pytest.raises(ValueError):
        config_efficiency("cfg", [{"success": True, "tokens": -1}])
    with pytest.raises(ValueError):
        config_efficiency("cfg", [{"tokens": 10}])  # no success flag
    empty = config_efficiency("cfg-empty", [])
    assert empty["efficiency"] == 0.0 and empty["mean_tokens"] == 0.0


def test_ranking():
    entries, report = rank_configs({
        "expensive": [{"success": True, "tokens": 1000}] * 2,
        "cheap": [{"success": True, "tokens": 100}, {"success": False, "tokens": 100}],
        "worse": [{"success": False, "tokens": 100}] * 2,
    })
    assert [e["config"] for e in entries] == ["cheap", "expensive", "worse"]
    assert report["best"] == "cheap" and entries[0]["rank"] == 1
    assert rank_configs([])[1]["best"] is None
