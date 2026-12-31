"""Behaviour tests for tools/length_accuracy_corr.py (Wave 491, mm2_visual_media_qa).

The contract under test is the STATISTICAL OUTPUT and the CLI exit codes:
rank/tau math pinned against worked tables, the t/beta inference against
published critical values, Wilson score intervals against an independently
solved quadratic, the Cochran-Armitage z against the logistic score-test
identity (an independent derivation, not a copy of the formula), binning and
pooling semantics, aggregate (ecological) handling, the self-audit laws,
and the shipped repo SVG auditors agreeing with our own renders.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))

import length_accuracy_corr as m  # noqa: E402

Z95 = 1.959963984540054

def args(**kw):
    parser = m.build_arg_parser()
    defaults = vars(parser.parse_args([]))
    defaults.update(kw)
    return argparse.Namespace(**defaults)


def model_of(rows_text: str, **kw):
    rows, _ = m.normalize_rows(rows_text, kw.pop("which", "response"),
                               kw.pop("length_field", None), None)
    return m.build_model(rows, args(**kw))


# ---------------------------------------------------------------------------
# ranks / correlations
# ---------------------------------------------------------------------------

def test_average_ranks_midpoints():
    assert m.average_ranks([10, 20, 20, 30]) == [1.0, 2.5, 2.5, 4.0]
    assert m.average_ranks([5, 5, 5]) == [2.0, 2.0, 2.0]
    assert m.average_ranks([3, 1, 2]) == [3.0, 1.0, 2.0]


def test_pearson_exact_values():
    assert m.pearson([1, 2, 3], [1, 2, 3]) == pytest.approx(1.0)
    assert m.pearson([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)
    r = m.pearson([1, 2, 3, 4], [2, 4, 1, 8])
    # hand: sxy=7.5, sxx=5, syy=28.75 -> r = 7.5/sqrt(143.75)
    assert r == pytest.approx(7.5 / math.sqrt(143.75))
    assert m.pearson([1, 1, 1], [1, 2, 3]) is None      # constant -> L6 None
    assert m.pearson([1], [1]) is None


def test_pearson_weights_shift_value():
    unweighted = m.pearson([1, 2], [0.0, 1.0])
    weighted = m.pearson([1, 2, 3], [0.0, 1.0, 0.0], [1.0, 1.0, 5.0])
    assert unweighted is not None and weighted is not None
    assert weighted < unweighted                       # tail mass pulls down
    assert m.pearson([1, 2], [0, 1], [0.0, 0.0]) is None


def test_spearman_monotone_and_ties():
    assert m.spearman([1, 2, 3, 4, 10], [1, 2, 3, 4, 90]) == pytest.approx(1.0)
    # worked: xs ranks 1..4, ys ranks [1,3,2,4] -> pearson of ranks
    rho = m.spearman([1, 2, 3, 4], [10, 30, 20, 40])
    assert rho == pytest.approx(0.8)
    assert m.spearman([1, 1, 1], [1, 0, 1]) is None


def test_kendall_tau_b_worked_table():
    # 4 points, one swapped pair: C=5, D=1, n0=6 -> tau_b = 4/6
    t = m.kendall_tau_b([1, 2, 3, 4], [1, 3, 2, 4])
    assert t["concordant"] == 5 and t["discordant"] == 1
    assert t["tau_b"] == pytest.approx(4 / 6)
    assert t["tied_pairs_x"] == 0 and t["tied_pairs_y"] == 0
    s, n = 4, 4
    z = s / math.sqrt(n * (n - 1) * (2 * n + 5) / 18.0)
    assert t["z"] == pytest.approx(z, abs=1e-5)
    assert t["p"] == pytest.approx(math.erfc(abs(z) / math.sqrt(2)), abs=1e-6)


def test_kendall_tau_b_ties():
    # pairs: (x tie), (concordant), (y tie): C=1,D=0,tx=1,ty=1,n0=3
    t = m.kendall_tau_b([1, 1, 2], [0, 1, 1])
    assert t["tau_b"] == pytest.approx(0.5)
    assert t["concordant"] == 1 and t["discordant"] == 0
    assert t["tied_pairs_x"] == 1 and t["tied_pairs_y"] == 1


def test_kendall_degenerate_and_small():
    assert m.kendall_tau_b([1, 1, 1], [0, 1, 0]) is None   # constant column
    assert m.kendall_tau_b([1, 2], [0, 1]) is None         # n < 3


# ---------------------------------------------------------------------------
# beta/t inference
# ---------------------------------------------------------------------------

def test_betainc_known_values():
    assert m.betainc(1.0, 1.0, 0.5) == pytest.approx(0.5)
    assert m.betainc(2.0, 1.0, 0.5) == pytest.approx(0.25)  # x^2
    assert m.betainc(1.0, 2.0, 0.5) == pytest.approx(0.75)
    assert m.betainc(3.0, 1.0, 0.4) == pytest.approx(0.4 ** 3)
    # symmetry I_x(a,b) = 1 - I_{1-x}(b,a)
    a = m.betainc(2.0, 3.0, 0.3)
    b = m.betainc(3.0, 2.0, 0.7)
    assert a + b == pytest.approx(1.0, abs=1e-10)
    assert m.betainc(2, 2, 0.0) == 0.0 and m.betainc(2, 2, 1.0) == 1.0


def test_t_p_matches_published_critical_values():
    # two-sided 0.05 critical t for df=3 is 3.182; df=10 is 2.228
    assert m.t_p_two_tailed(3.182, 3) == pytest.approx(0.05, abs=2e-3)
    assert m.t_p_two_tailed(2.228, 10) == pytest.approx(0.05, abs=2e-3)
    # two-sided 0.01 critical t for df=5 is 4.032
    assert m.t_p_two_tailed(4.032, 5) == pytest.approx(0.01, abs=2e-3)
    assert m.t_p_two_tailed(0.0, 5) == pytest.approx(1.0)
    assert m.t_p_two_tailed(1.0, 0) is None


def test_corr_inference_rules():
    out = m.corr_inference(0.5, 10, Z95)
    assert out["df"] == 8
    assert out["ci"] is not None and out["ci"][0] < 0.5 < out["ci"][1]
    t = 0.5 * math.sqrt(8 / (1 - 0.25))
    assert out["t"] == pytest.approx(t, abs=1e-5)
    small = m.corr_inference(0.5, 3, Z95)               # L7: Fisher needs n>=4
    assert small["ci"] is None and small["df"] == 1
    perfect = m.corr_inference(1.0, 8, Z95)
    assert perfect["p"] == 0.0 and perfect["t"] is None
    none = m.corr_inference(None, 50, Z95)
    assert none["r"] is None and none["p"] is None and none["ci"] is None


def test_wilson_ci_matches_score_interval_roots():
    # independent: Wilson == score interval == roots of (p-p0)^2 = z^2 p(1-p)/n
    def roots(k, n):
        p0 = k / n
        A = 1 + Z95 ** 2 / n
        B = -2 * (p0 + Z95 ** 2 / (2 * n))
        C = p0 ** 2
        disc = B * B - 4 * A * C
        lo = (-B - math.sqrt(disc)) / (2 * A)
        hi = (-B + math.sqrt(disc)) / (2 * A)
        return max(0.0, lo), min(1.0, hi)
    for k, n in [(1, 10), (250, 1000), (7, 24), (60, 120)]:
        assert m.wilson_ci(k, n, Z95) == pytest.approx(roots(k, n), abs=1e-9)
    assert m.wilson_ci(0, 10, Z95)[0] == 0.0
    assert m.wilson_ci(10, 10, Z95)[1] == 1.0
    assert m.wilson_ci(0, 0, Z95) == (0.0, 0.0)
    lo5, hi5 = m.wilson_ci(5, 10, Z95)
    assert 0 < lo5 < 0.5 < hi5 < 1


def test_boot_rho_deterministic_and_rules():
    xs = list(range(20))
    ys = [x + (i % 3) for i, x in enumerate(xs)]
    a = m.boot_rho(xs, ys, 400, 11)
    b = m.boot_rho(xs, ys, 400, 11)
    assert a == b and a[0] < a[1]
    assert m.boot_rho(xs, ys, 400, 12) != a             # seed matters
    assert m.boot_rho([1, 2, 3], [1, 2, 3], 400, 1) is None   # n < 4
    assert m.boot_rho(xs, ys, 0, 1) is None


# ---------------------------------------------------------------------------
# binning
# ---------------------------------------------------------------------------

def test_quantile_edges_pins_and_ties():
    assert m.quantile_edges(list(range(1, 11)), 5) == [3.0, 5.0, 7.0, 9.0]
    assert m.quantile_edges([7] * 50, 5) == [7.0]   # ties dedupe to one edge
    assert m.quantile_edges([1, 2, 3, 4], 2) == [3.0]  # lower-index rule


def test_bin_names_and_bin_of_edges_exclusive_upper():
    names = m.bin_names([3, 5])
    assert names == ["< 3", "3-5", ">= 5"]
    assert m.bin_of(2.9, [3, 5]) == 0
    assert m.bin_of(3.0, [3, 5]) == 1                   # edge -> upper bin
    assert m.bin_of(4.99, [3, 5]) == 1
    assert m.bin_of(5.0, [3, 5]) == 2
    assert m.bin_names([]) == ["all"]


def test_bin_rows_pooling_and_drop():
    rows = ([{"length": 1.0, "passed": 1}] * 30
            + [{"length": 4.0, "passed": 0}] * 30
            + [{"length": 9.0, "passed": 1}] * 4)
    bins, notes = m.bin_rows(rows, [3, 5], 10, Z95, m.POOLED_LABEL)
    labels = [b["label"] for b in bins]
    assert m.POOLED_LABEL in labels                     # n=4 bin pooled
    assert any("pooled" in s for s in notes)
    assert bins[-1]["n"] == 4 and bins[-1]["label"] == m.POOLED_LABEL
    total = sum(b["n"] for b in bins)
    assert total == 64                                  # pooling keeps mass
    bins2, notes2 = m.bin_rows(rows, [3, 5, 20], 0, Z95, m.POOLED_LABEL)
    assert any("empty bin" in s for s in notes2)        # >=20 empty dropped


def test_weighted_slope_sign():
    good = [{"length": x * 1000.0, "n": 10, "k": 8 - x}
            for x in range(5)]
    # xs 0..4 (length/1000), ys 0.8..0.4 -> sxy=-1, sxx=10 -> slope -0.1
    assert m.weighted_slope(good) == pytest.approx(-0.1)
    assert m.weighted_slope([{"length": 5.0, "n": 4, "k": 2}]) is None


# ---------------------------------------------------------------------------
# Cochran-Armitage (pinned to the logistic score test at beta=0, an
# independent derivation: U = sum s_i(a_i - n_i p), I = p q sum n_i (s_i-sbar)^2)
# ---------------------------------------------------------------------------

def score_test_z(n_i, a_i):
    N, A = sum(n_i), sum(a_i)
    p = A / N
    sbar = sum(n * s for n, s in zip(n_i, range(len(n_i)))) / N
    U = sum(s * (a - n * p) for s, (a, n) in enumerate(zip(a_i, n_i)))
    info = p * (1 - p) * sum(n * (s - sbar) ** 2
                              for n, s in zip(n_i, range(len(n_i))))
    return U / math.sqrt(info)


def trend_from(n_i, a_i):
    rows = []
    for i, (n, a) in enumerate(zip(n_i, a_i)):
        rows += [{"length": float(i), "passed": 1}] * a
        rows += [{"length": float(i), "passed": 0}] * (n - a)
    edges = [i + 0.5 for i in range(len(n_i) - 1)]   # length i -> bin i
    bins = [{"label": lbl, "n": n, "passes": a}
            for lbl, (n, a) in zip(m.bin_names(edges), zip(n_i, a_i))]
    return m.cochrane_armitage(rows, edges, bins)


def test_cochran_armitage_hand_pin():
    t = trend_from([10, 10, 10], [2, 5, 8])
    assert t is not None
    assert t["z"] == pytest.approx(score_test_z([10, 10, 10], [2, 5, 8]),
                                   abs=1e-6)          # z rounds to 6dp
    assert t["z"] == pytest.approx(6 / math.sqrt(5), abs=1e-6)  # by hand
    assert t["direction"] == "increasing"
    assert t["bins_used"] == 3
    assert t["endpoint_delta"] == pytest.approx(0.6)


def test_cochran_armitage_matches_score_test_on_random_tables():
    import random
    rng = random.Random(7)
    checked = 0
    for _ in range(40):
        nb = rng.choice([3, 4, 5])
        n_i = [rng.randint(6, 40) for _ in range(nb)]
        a_i = [rng.randint(1, n - 1) for n in n_i]
        t = trend_from(n_i, a_i)
        assert t["z"] == pytest.approx(score_test_z(n_i, a_i), abs=1e-6)
        checked += 1
    assert checked >= 30


def test_cochran_armitage_degenerate():
    assert trend_from([10, 10], [3, 8]) is None          # < 3 bins
    assert trend_from([10, 10, 10], [0, 0, 0]) is None   # a == 0
    assert trend_from([10, 10, 10], [10, 10, 10]) is None  # a == n


# ---------------------------------------------------------------------------
# normalize_rows / load_rows contract (L1-L3)
# ---------------------------------------------------------------------------

def test_normalize_aliases_and_string_bools():
    text = ('{"response_len": 10, "passed": "true"}\n'
            '{"len": 20, "correct": 0}\n'
            '{"output_tokens": 30, "pass": 1}\n')
    rows, notes = m.normalize_rows(text, "response", None, None)
    assert [r["length"] for r in rows] == [10.0, 20.0, 30.0]
    assert [r["passed"] for r in rows] == [1, 0, 1]


def test_normalize_prompt_axis_and_override():
    rows, _ = m.normalize_rows('{"prompt_len": 5, "passed": 1}', "prompt",
                               None, None)
    assert rows[0]["length"] == 5.0
    rows2, _ = m.normalize_rows('{"qq": 5, "passed": 1}', "prompt", "qq", None)
    assert rows2[0]["length"] == 5.0
    with pytest.raises(m.ContractError):
        m.normalize_rows('{"len": 5, "passed": 1}', "prompt", None, None)


def test_normalize_rejects_bad_input():
    with pytest.raises(m.ContractError, match="rank_corr"):
        m.normalize_rows('{"len": 5, "score": 0.7}', "response", None, None)
    with pytest.raises(m.ContractError, match="mixed granularity"):
        m.normalize_rows('{"len": 5, "passed": 1}\n{"len": 6, "n": 4, '
                         '"passes": 2}', "response", None, None)
    with pytest.raises(m.ContractError, match="BOTH"):
        m.normalize_rows('{"len": 6, "n": 4}', "response", None, None)
    with pytest.raises(m.ContractError, match="0 <= passes <= n"):
        m.normalize_rows('{"len": 6, "n": 4, "passes": 9}', "response",
                         None, None)
    with pytest.raises(m.ContractError, match=">= 0"):
        m.normalize_rows('{"len": -2, "passed": 1}', "response", None, None)
    with pytest.raises(m.ContractError, match="invalid JSON"):
        m.normalize_rows("not json at all", "response", None, None)
    with pytest.raises(m.EmptyData):
        m.normalize_rows("", "response", None, None)


def test_normalize_doc_shapes():
    rows, _ = m.normalize_rows(json.dumps([{"len": 1, "passed": 1},
                                          {"len": 2, "passed": 0}]),
                               "response", None, None)
    assert len(rows) == 2
    rows, _ = m.normalize_rows(json.dumps({"items": [{"len": 1,
                                                      "passed": 1}]}),
                               "response", None, None)
    assert len(rows) == 1


def test_load_rows_protected_and_missing(tmp_path):
    with pytest.raises(m.ContractError, match="protected"):
        m.load_rows("/home/jonathon/ZWork/x.jsonl", "response", None, None)
    with pytest.raises(m.ContractError, match="protected"):
        m.load_rows("/home/jonathon/Probate/x.jsonl", "response", None, None)
    with pytest.raises(m.ContractError, match="cannot read"):
        m.load_rows(str(tmp_path / "nope.jsonl"), "response", None, None)


# ---------------------------------------------------------------------------
# build_model (L4/L6/L7/L9 + gates)
# ---------------------------------------------------------------------------

ITEMS = "\n".join(json.dumps(r) for r in m.generate_fixture(60, 5, 0.35))


def test_item_model_shapes():
    model = model_of(ITEMS, bins=4, min_bin_n=0, boot=0)
    assert model["schema"] == m.SCHEMA
    assert model["aggregated"] is False
    assert model["n_items"] == 60 == model["n_rows"]
    for key in ("pearson", "spearman"):
        assert -1 <= model[key]["r"] <= 1
        assert 0 <= model[key]["p"] <= 1
    assert model["kendall"]["tau_b"] is not None
    assert len(model["bins"]) == 4
    assert all(b["ci"][0] <= (b["accuracy"] or 0) <= b["ci"][1]
               for b in model["bins"])
    assert sum(b["n"] for b in model["bins"]) == 60


def test_constant_outcome_undefined_and_gate():
    text = "\n".join('{"len": %d, "passed": 1}' % i for i in range(1, 9))
    model = model_of(text, bins=4, min_bin_n=0, boot=0)
    assert model["pearson"]["r"] is None
    assert model["spearman"]["r"] is None
    assert model["kendall"] is None
    assert any("undefined" in g for g in
               model_of(text, bins=4, min_bin_n=0, boot=0,
                        min_abs_corr=0.1)["gate_failures"])
    assert any("undefined" in n for n in model["notes"])


def test_max_tau_n_skips_kendall():
    model = model_of(ITEMS, bins=3, min_bin_n=0, boot=0, max_tau_n=10)
    assert model["kendall"] is None
    assert any("max-tau-n" in n for n in model["notes"])


def test_aggregate_model_ecological():
    text = ('{"len": 100, "n": 10, "passes": 8}\n'
            '{"len": 500, "n": 20, "passes": 12}\n'
            '{"len": 900, "n": 10, "passes": 4}\n'
            '{"len": 1300, "n": 25, "passes": 9}\n'
            '{"len": 1800, "n": 15, "passes": 3}\n')
    model = model_of(text, bins=2, min_bin_n=0, boot=0)
    assert model["aggregated"] is True
    assert model["spearman"]["r"] is None               # L4
    assert model["kendall"] is None
    assert model["pearson"]["n"] == 5                   # df = groups
    assert any("ECOLOGICAL" in n for n in model["notes"])
    assert model["n_items"] == 80 and model["passes"] == 36


def test_explicit_edges_and_gate_failure():
    model = model_of(ITEMS, bins=9, min_bin_n=0, boot=0,
                     edges=[500.0, 1500.0], min_abs_corr=0.9)
    assert [b["label"] for b in model["bins"]] == ["< 500", "500-1500",
                                                   ">= 1500"]
    assert any("--min-abs-corr" in g for g in model["gate_failures"])
    strict = model_of(ITEMS, bins=3, min_bin_n=0, boot=0, max_p=1e-9)
    assert any("--max-p" in g for g in strict["gate_failures"])


def test_require_monotone_and_slope_gates():
    flat = "\n".join(json.dumps({"len": 10 + (i * 37) % 900,
                                 "passed": i % 2}) for i in range(40))
    model = model_of(flat, bins=4, min_bin_n=0, boot=0, require_monotone=True)
    seq = [b["accuracy"] for b in model["bins"]]
    monotone = (all(a <= b for a, b in zip(seq, seq[1:]))
                or all(a >= b for a, b in zip(seq, seq[1:])))
    assert bool(any("--require-monotone" in g
                    for g in model["gate_failures"])) == (not monotone)
    slope = model_of(ITEMS, bins=3, min_bin_n=0, boot=0, max_slope_abs=0.0001)
    assert any("--max-slope-abs" in g for g in slope["gate_failures"])


# ---------------------------------------------------------------------------
# fixture generator
# ---------------------------------------------------------------------------

def test_generate_fixture_deterministic_and_directed():
    a = m.generate_fixture(80, 3, 0.9)
    b = m.generate_fixture(80, 3, 0.9)
    assert a == b
    assert len(m.generate_fixture(80, 4, 0.9)) == 80
    rows, _ = m.normalize_rows(m.rows_to_jsonl(a), "response", None, None)
    lengths = [r["length"] for r in rows]
    passes = [float(r["passed"]) for r in rows]
    strong = m.pearson(lengths, passes)
    rows0, _ = m.normalize_rows(
        m.rows_to_jsonl(m.generate_fixture(200, 3, 0.0)), "response", None,
        None)
    weak = m.pearson([r["length"] for r in rows0],
                     [float(r["passed"]) for r in rows0])
    assert strong is not None and weak is not None
    assert strong < -0.35 < weak                       # strength -> negative
    assert all(r["response_len"] >= 1 for r in a)


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------

def test_render_text_and_markdown():
    model = model_of(ITEMS, bins=3, min_bin_n=0, boot=0)
    text = m.render_text(model, 12)
    assert "pearson" in text and "kendall" in text and "trend" in text
    assert "undefined" not in text
    md = m.render_markdown(model, 12)
    assert md.count("\n| ") >= 3                       # header + rows
    assert md.count("[") >= 3                           # CI brackets
    agg = model_of('{"len": 5, "n": 10, "passes": 9}\n'
                   '{"len": 50, "n": 10, "passes": 1}\n'
                   '{"len": 90, "n": 10, "passes": 5}', bins=3, min_bin_n=0,
                   boot=0)
    assert "ecological" in m.render_markdown(agg, 12).lower()


def test_escape_helpers():
    assert m.esc_xml('<a & "b">') == "&lt;a &amp; &quot;b&quot;&gt;"
    assert m.md_esc("a|b") == "a\\|b"
    assert m._pct(None) == "n/a" and m._pct(0.5) == "50.0%"
    assert m._rs(None) == "undefined"
    assert m._pp(1e-9) == "1.00e-09"


def test_render_svg_structure_and_id_contract():
    model = model_of(ITEMS, bins=3, min_bin_n=0, boot=0)
    svg = m.render_svg(model, "T & <x>", "lac-test", 12)
    assert svg.count('<rect class="bar"') == 3
    assert svg.count('class="whisk"') == 9
    assert 'role="img"' in svg and 'aria-label="T &amp; &lt;x&gt;"' in svg
    assert 'aria-describedby="lac-test-desc"' in svg
    assert 'id="lac-test-desc"' in svg
    for b in model["bins"]:
        assert m.esc_xml(b["label"]) in svg       # rendered escaped
    assert "<script" not in svg
    with pytest.raises(m.ContractError):
        m.render_svg(model, "t", "bad id", 12)
    with pytest.raises(m.ContractError):
        m.render_svg(model, "t", "9lives", 12)


def test_repo_svg_auditors_accept_our_render(tmp_path):
    model = model_of(ITEMS, bins=5, min_bin_n=0, boot=0)
    svg = m.render_svg(model, "Accuracy by length", "lac", 12)
    f = tmp_path / "lac.svg"
    f.write_text(svg, encoding="utf-8")
    for checker in ("check_svg_a11y.py", "check_svg_desc_a11y.py"):
        rc = subprocess.run(
            [sys.executable, str(HERE / checker), str(f)],
            capture_output=True, text=True).returncode
        assert rc == 0, f"{checker} rejected our SVG"


# ---------------------------------------------------------------------------
# self-audit (L10)
# ---------------------------------------------------------------------------

def fresh(**kw):
    rows, _ = m.normalize_rows(ITEMS, "response", None, None)
    kw.setdefault("bins", 4)
    kw.setdefault("min_bin_n", 0)
    kw.setdefault("boot", 0)
    model = m.build_model(rows, args(**kw))
    return model, rows


def test_audit_clean_model_passes():
    model, rows = fresh()
    assert m.audit(model, rows) == []
    agg_rows, _ = m.normalize_rows('{"len": 100, "n": 10, "passes": 8}\n'
                                   '{"len": 500, "n": 20, "passes": 12}\n'
                                   '{"len": 900, "n": 10, "passes": 4}\n'
                                   '{"len": 1300, "n": 25, "passes": 9}',
                                   "response", None, None)
    model = m.build_model(agg_rows, args(bins=2, min_bin_n=0, boot=0))
    assert m.audit(model, agg_rows) == []


def test_audit_catches_tampering():
    model, rows = fresh()
    tampered = json.loads(json.dumps(model))
    tampered["n_rows"] -= 1
    assert "L1" in {p["law"] for p in m.audit(tampered, rows)}
    tampered = json.loads(json.dumps(model))
    tampered["pearson"]["r"] += 0.2
    assert m.audit(tampered, rows)
    tampered = json.loads(json.dumps(model))
    tampered["bins"][0]["passes"] += 1
    laws = {p["law"] for p in m.audit(tampered, rows)}
    assert "L8" in laws
    tampered = json.loads(json.dumps(model))
    tampered["spearman"]["ci"] = None
    assert any("L7" == p["law"] for p in m.audit(tampered, rows))
    tampered = json.loads(json.dumps(model))
    tampered["spearman"]["r"] = abs(tampered["spearman"]["r"]) or 0.5
    if tampered["trend"] and (tampered["spearman"]["r"] > 0) != \
            (tampered["trend"]["z"] > 0):
        assert any("L9" == p["law"] for p in m.audit(tampered, rows))


def test_audit_svg_catches_structural_damage():
    model, _ = fresh(bins=3)
    svg = m.render_svg(model, "T", "lac", 12)
    assert m.audit_svg(svg, model, 12, "lac") == []
    broken = svg.replace('role="img"', "", 1)
    assert m.audit_svg(broken, model, 12, "lac")
    dropped = re.sub(r"<desc[^>]*>.*?</desc>", "", svg, count=1, flags=re.S)
    assert any("desc" in p["detail"] for p in
               m.audit_svg(dropped, model, 12, "lac"))
    extra = svg.replace("</svg>", '<rect class="bar" x="0" y="0" width="1" '
                                  'height="1"/>\n</svg>')
    assert any("bars" in p["detail"] for p in
               m.audit_svg(extra, model, 12, "lac"))
    nan = re.sub(r'height="[\d.]+"', 'height="NaN"', svg, count=1)
    assert nan != svg
    assert any("non-finite" in p["detail"] for p in
               m.audit_svg(nan, model, 12, "lac"))
    script = svg.replace("</svg>", "<script>x()</script></svg>")
    assert any("script" in p["detail"] for p in
               m.audit_svg(script, model, 12, "lac"))


# ---------------------------------------------------------------------------
# CLI exit codes (rc 0 clean, 1 gate, 2 contract, 3 empty)
# ---------------------------------------------------------------------------

def run_cli(*argv):
    return m.main(list(argv))


def test_cli_rc_matrix(tmp_path, capsys):
    good = tmp_path / "items.jsonl"
    good.write_text(ITEMS, encoding="utf-8")
    assert run_cli(str(good), "--bins", "3", "--min-bin-n", "0",
                   "--boot", "0") == 0
    assert run_cli(str(good), "--min-abs-corr", "0.999", "--boot", "0") == 1
    assert run_cli(str(tmp_path / "missing.jsonl")) == 2
    assert run_cli("--generate", "2") == 2
    assert run_cli(str(good), "--which", "response", "--bins", "1") == 2
    assert run_cli(str(good), "--edges", "9", "5") == 2
    empty = tmp_path / "e.json"
    empty.write_text("[]", encoding="utf-8")
    assert run_cli(str(empty)) == 3
    capsys.readouterr()


def test_cli_json_stdout_is_pure_json(tmp_path, capsys):
    good = tmp_path / "items.jsonl"
    good.write_text(ITEMS, encoding="utf-8")
    rc = run_cli(str(good), "--json", "--bins", "3", "--min-bin-n", "0",
                 "--boot", "0")
    out = capsys.readouterr().out
    assert rc == 0
    doc = json.loads(out)                    # must parse with no trailing text
    assert doc["schema"] == m.SCHEMA
    assert doc["audit_problems"] == []
    assert len(doc["bins"]) == 3


def test_cli_generate_and_emit(tmp_path, capsys):
    rc = run_cli("--generate", "40", "--seed", "9", "--emit-jsonl")
    out = capsys.readouterr().out
    assert rc == 0
    lines = [json.loads(x) for x in out.splitlines()]
    assert len(lines) == 40
    rc2 = run_cli("--generate", "40", "--seed", "9", "--emit-jsonl")
    out2 = capsys.readouterr().out
    assert (rc2, out2) == (rc, out)           # deterministic


def test_cli_svg_file_and_protected_out(tmp_path, capsys):
    out = tmp_path / "chart.svg"
    rc = run_cli("--generate", "30", "--seed", "1", "--boot", "0", "--svg",
                 "--check", "--out", str(out))
    assert rc == 0
    text = out.read_text(encoding="utf-8")
    assert text.startswith("<svg ") or text.lstrip().startswith("<svg")
    assert 'role="img"' in text
    assert run_cli("--generate", "30", "--boot", "0", "--svg", "--out",
                   "/home/jonathon/ZWork/x.svg") == 2


def test_cli_aggregate_flags_ecological(tmp_path, capsys):
    f = tmp_path / "agg.jsonl"
    f.write_text('{"len": 100, "n": 10, "passes": 8}\n'
                 '{"len": 500, "n": 20, "passes": 12}\n'
                 '{"len": 900, "n": 10, "passes": 4}\n'
                 '{"len": 1300, "n": 25, "passes": 9}\n', encoding="utf-8")
    rc = run_cli(str(f), "--json", "--bins", "2", "--min-bin-n", "0",
                 "--boot", "0")
    doc = json.loads(capsys.readouterr().out)
    assert rc == 0 and doc["aggregated"] is True
    assert doc["spearman"]["r"] is None
    assert any("ECOLOGICAL" in n for n in doc["notes"])
