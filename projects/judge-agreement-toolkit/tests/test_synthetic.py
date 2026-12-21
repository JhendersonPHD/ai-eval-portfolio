"""Synthetic eval logs: schema, reproducibility, agreement control."""
import json

import pytest

from judge_agreement import stats, synthetic


def test_reproducible_with_seed():
    a = synthetic.make_synthetic_eval_logs(n_units=50, n_judges=3, seed=11)
    b = synthetic.make_synthetic_eval_logs(n_units=50, n_judges=3, seed=11)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_different_seeds_differ():
    a = synthetic.make_synthetic_eval_logs(n_units=100, seed=1)
    b = synthetic.make_synthetic_eval_logs(n_units=100, seed=2)
    assert json.dumps(a) != json.dumps(b)


def test_unit_schema():
    logs = synthetic.make_synthetic_eval_logs(
        n_units=5, n_judges=3, n_categories=4, seed=5
    )
    cats = synthetic.category_names(4)
    for i, u in enumerate(logs):
        assert set(u) == {"id", "truth", "ratings"}
        assert u["id"] == i
        assert u["truth"] in cats
        assert set(u["ratings"]) == {"judge_0", "judge_1", "judge_2"}
        assert all(v in cats for v in u["ratings"].values())


def test_full_agreement_gives_perfect_statistics():
    logs = synthetic.make_synthetic_eval_logs(
        n_units=60, n_judges=3, agreement=1.0, seed=9
    )
    matrix = synthetic.as_rating_matrix(logs)
    assert stats.krippendorff_alpha(matrix) == pytest.approx(1.0)
    assert stats.mean_pairwise_kappa(matrix) == pytest.approx(1.0)


def test_higher_agreement_raises_kappa():
    low = synthetic.as_rating_matrix(
        synthetic.make_synthetic_eval_logs(n_units=300, agreement=0.4, seed=21)
    )
    high = synthetic.as_rating_matrix(
        synthetic.make_synthetic_eval_logs(n_units=300, agreement=0.95, seed=21)
    )
    assert stats.mean_pairwise_kappa(high) > stats.mean_pairwise_kappa(low)


def test_as_rating_matrix_matches_logs():
    logs = synthetic.make_synthetic_eval_logs(n_units=4, n_judges=2, seed=1)
    matrix = synthetic.as_rating_matrix(logs)
    assert matrix == [
        [u["ratings"]["judge_0"], u["ratings"]["judge_1"]] for u in logs
    ]


def test_validation():
    with pytest.raises(ValueError):
        synthetic.make_synthetic_eval_logs(n_units=0)
    with pytest.raises(ValueError):
        synthetic.make_synthetic_eval_logs(n_judges=1)
    with pytest.raises(ValueError):
        synthetic.make_synthetic_eval_logs(n_categories=0)
    with pytest.raises(ValueError):
        synthetic.make_synthetic_eval_logs(agreement=1.5)
    with pytest.raises(ValueError):
        synthetic.judge_ids([])
