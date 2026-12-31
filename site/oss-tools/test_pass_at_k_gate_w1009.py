"""W1009: pass_at_k_gate on a reproducible seeded synthetic fixture.

Distinct from W408 (hand-picked values): a deterministic LCG fixture
(n in 1..20, c in 0..n) with pass@k recomputed independently via
math.comb, plus zero-leak pins (input ids/prompts never surface) and
the pass@1 == c/n identity.
"""

from __future__ import annotations

import json
import math

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pass_at_k_gate import main, pass_at_k, score_pass_at_k  # noqa: E402


def synthetic_problems(seed: int = 20261231, count: int = 25) -> list[dict]:
    """Deterministic LCG fixture — same seed, same problems, every run."""
    state = seed & 0x7FFFFFFF
    problems = []
    for i in range(count):
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        n = 1 + state % 20
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        c = state % (n + 1)
        problems.append({"n": n, "c": c, "id": f"prob-{i}", "prompt": f"synthetic prompt {i}"})
    return problems


def independent_pass_at_k(n: int, c: int, k: int) -> float:
    if c == 0:
        return 0.0
    if n - c < k:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def test_fixture_is_reproducible_and_well_formed():
    a, b = synthetic_problems(), synthetic_problems()
    assert a == b and len(a) == 25
    assert all(1 <= p["n"] <= 20 and 0 <= p["c"] <= p["n"] for p in a)


def test_pass_at_k_matches_independent_comb_for_all_fixture_rows():
    for p in synthetic_problems():
        for k in (1, 2, 3):
            if k <= p["n"]:
                assert pass_at_k(p["n"], p["c"], k) == independent_pass_at_k(p["n"], p["c"], k)


def test_pass_at_1_equals_c_over_n():
    for p in synthetic_problems():
        assert pass_at_k(p["n"], p["c"], 1) == pytest.approx(p["c"] / p["n"])


def test_score_matches_independent_mean_and_is_zero_leak():
    problems = [p for p in synthetic_problems() if p["n"] >= 2]  # k=2 needs n>=2
    r = score_pass_at_k(problems, k=2, min_pass_at_k=0.0)
    expected = round(sum(independent_pass_at_k(p["n"], p["c"], 2) for p in problems) / len(problems), 4)
    assert r["mean_pass_at_k"] == expected
    assert r["n_problems"] == len(problems)
    blob = json.dumps(r)
    assert "prob-" not in blob and "synthetic prompt" not in blob


def test_cli_input_json_zero_leak(tmp_path, capsys):
    p = tmp_path / "fixture.json"
    p.write_text(json.dumps({"problems": synthetic_problems()}))
    assert main(["--input", str(p), "--k", "1", "--min-pass-at-k", "0.0", "--json"]) == 0
    out = capsys.readouterr().out
    assert "prob-" not in out and "synthetic prompt" not in out
    assert json.loads(out)["k"] == 1
