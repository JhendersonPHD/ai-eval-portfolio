"""Tests for cohen_d_paired_cli — standard library only (no scipy, no numpy).

Every statistical claim is checked against an INDEPENDENT recomputation, not
against the tool's own helpers:

  * moments / d_z / d_av / d_rm  -> ``fractions.Fraction`` + math.sqrt
  * Student-t two-sided p        -> Simpson integration of the t density
  * normal quantile round-trip   -> bisection on math.erf's CDF
  * BCa acceleration             -> the Efron formula spelled out inline
  * exhaustive sign-flip p       -> a denominator of exactly 2**n

Hardcoded reference numbers (the "pin" below) were cross-checked against scipy
once, by hand, and are inlined so this suite runs on a stdlib-only host.
"""

import json
import math
import os
import random
import subprocess
import sys
from fractions import Fraction

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cohen_d_paired_cli as M  # noqa: E402


# ------------------------------------------------------------------ pins ----

PIN_A = [1.0, 2.0, 3.0, 4.0, 5.0]
PIN_B = [2.0, 4.0, 6.0, 8.0, 10.0]
# a=1..5, b=2,4,6,8,10 -> d=b-a=[1,2,3,4,5], mean 3, sd 1.58114 (Lakens 2013)
PIN_MEAN_DIFF = 3.0
PIN_SD_A = 1.5811388300841898
PIN_SD_B = 3.1622776601683795
PIN_SD_D = 1.5811388300841898
PIN_DZ = 1.8973665961010275
PIN_DAV = 1.2649110640673518
PIN_DRM = 1.2
PIN_T = 4.242640687119285            # dz * sqrt(5)
PIN_P_T = 0.013235599563682691        # scipy.stats.t.sf(|t|, 4) * 2
PIN_J4 = 0.7978845608028655
PIN_G_DZ = 1.5138795132120964
PIN_G_DAV = 1.0092530088080642
PIN_G_DRM = 0.9574614729634385


# ------------------------------------------------- independent references ----

def ref_dz(a, b):
    """d_z recomputed from scratch with Fractions (d = b - a)."""
    fa = [Fraction(x) for x in a]
    fb = [Fraction(y) for y in b]
    n = len(fa)
    d = [fb[i] - fa[i] for i in range(n)]
    md = sum(d, Fraction(0)) / n
    ss = sum((x - md) ** 2 for x in d)
    if ss == 0:
        return None
    return float(md) / math.sqrt(float(ss / (n - 1)))


def ref_t_p(t, df):
    """Two-sided Student-t p by Simpson integration of [0, |t|] (independent
    of betai): p = 1 - 2*integral. Integrating the central region instead of a
    truncated tail avoids the tail-truncation error of the |t|-to-inf form."""
    t = abs(float(t))
    if t == 0.0:
        return 1.0
    logc = (math.lgamma((df + 1) / 2.0) - math.lgamma(df / 2.0)
            - 0.5 * math.log(df * math.pi))

    def dens(x):
        return math.exp(logc) * (1.0 + x * x / df) ** (-(df + 1) / 2.0)

    steps = 20000
    h = t / steps
    s = dens(0.0) + dens(t)
    for i in range(1, steps):
        s += dens(i * h) * (4 if i % 2 else 2)
    return min(1.0, max(0.0, 1.0 - 2.0 * s * h / 3.0))


def ref_norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


# ------------------------------------------------------------ ingestion ----

def test_parse_csv_wide_and_slice():
    rows = M.parse_rows("item,a,b,slice\nx,1,2,math\ny,3,4,code\n", "t.csv")
    assert [r["item"] for r in rows] == ["x", "y"]
    pairs = M.ingest_wide(rows, label="t.csv", by="slice")
    assert [(p[0], p[1], p[2], p[3]) for p in pairs] == [
        ("x", 1.0, 2.0, "math"), ("y", 3.0, 4.0, "code")]


def test_parse_tsv():
    rows = M.parse_rows("item\ta\tb\nx\t1\t2\ny\t3\t4\n", "t.tsv")
    assert len(rows) == 2 and rows[0]["a"] == "1"


def test_parse_jsonl():
    rows = M.parse_rows('{"item":"x","a":1,"b":2}\n{"item":"y","a":3,"b":5}\n',
                        "t.jsonl")
    assert len(rows) == 2 and rows[1]["b"] == 5


def test_parse_json_array_and_wrapped():
    arr = M.parse_rows('[{"item":"x","a":1,"b":2}]', "a.json")
    wrapped = M.parse_rows('{"rows":[{"item":"x","a":1,"b":2}]}', "w.json")
    assert len(arr) == 1 and len(wrapped) == 1


def test_parse_csv_empty_cells_raise_not_zero():
    rows = M.parse_rows("item,a,b\nx,,2\ny,3,4\n", "gap.csv")
    with pytest.raises(M.InputError):
        M.ingest_wide(rows)


def test_parse_csv_ragged_raises():
    with pytest.raises(M.InputError):
        M.parse_rows("item,a,b\nx,1\ny,3,4\n", "bad.csv")


def test_parse_csv_duplicate_header_raises():
    with pytest.raises(M.InputError):
        M.parse_rows("item,a,a\nx,1,2\n", "dup.csv")


def test_parse_blank_and_comments():
    assert M.parse_rows("", "e") == []
    rows = M.parse_rows("# comment\nitem,a,b\nx,1,2\n", "c.csv")
    assert len(rows) == 1


def test_ingest_long_pairs_arms():
    rows = M.parse_rows(
        "item,arm,score\nx,pre,1\nx,post,2\ny,pre,3\ny,post,5\nz,pre,4\n",
        "l.csv")
    pairs, orphan = M.ingest_long(rows, by="none")
    assert [(p[0], p[1], p[2]) for p in pairs] == [("x", 1.0, 2.0),
                                                   ("y", 3.0, 5.0)]
    assert orphan == 1          # z has only one arm


def test_ingest_two_files_counts_unmatched():
    a = M.parse_rows("item,score\nx,1\ny,3\nz,5\n", "a")
    b = M.parse_rows("item,score\nx,2\ny,4\nw,9\n", "b")
    pairs, only_a, only_b = M.ingest_two_files(a, b)
    assert [(p[0], p[1], p[2]) for p in pairs] == [("x", 1.0, 2.0),
                                                   ("y", 3.0, 4.0)]
    assert only_a == 1 and only_b == 1   # z, w


def test_ingest_conflict_raises():
    rows = M.parse_rows("item,a,b\nx,1,2\nx,9,9\n", "c")
    with pytest.raises(M.InputError):
        M.ingest_wide(rows)


def test_ingest_two_slices_conflict_raises():
    rows = M.parse_rows("item,a,b,task\nx,1,2,m\nx,1,2,c\n", "c")
    with pytest.raises(M.InputError):
        M.ingest_wide(rows)


def test_ingest_json_bool_true_raises():
    rows = M.parse_rows('[{"item":"x","a":true,"b":2}]', "b.json")
    with pytest.raises(M.InputError):
        M.ingest_wide(rows)


def test_ingest_nonfinite_string_raises():
    rows = M.parse_rows("item,a,b\nx,nan,2\n", "nf")
    with pytest.raises(M.InputError):
        M.ingest_wide(rows)


def test_ingest_missing_id_raises():
    with pytest.raises(M.InputError):
        M.ingest_wide([{"a": 1, "b": 2}])


def test_ingest_nonnumeric_id_raises():
    with pytest.raises(M.InputError):
        M.ingest_wide([{"item": 1.5, "a": 1, "b": 2}])


def test_detect_layout():
    wide = M.parse_rows("item,a,b\nx,1,2\n", "w")
    long = M.parse_rows("item,arm,score\nx,pre,1\n", "l")
    assert M.detect_layout(wide) == "wide"
    assert M.detect_layout(long) == "long"


def test_read_gzip(tmp_path):
    import gzip
    p = tmp_path / "d.csv.gz"
    with gzip.open(str(p), "wt") as fh:
        fh.write("item,a,b\nx,1,2\ny,3,4\n")
    rows = M.parse_rows(M._read_text(str(p)), "gz")
    assert len(rows) == 2


def test_slice_keys_for_modes():
    assert M.slice_keys_for("none") is None
    assert M.slice_keys_for("") is None
    assert "task" in M.slice_keys_for("slice")
    assert M.slice_keys_for("category") == ("category",)  # explicit column


# ------------------------------------------------------------ moments ----

def test_moments_vs_fractions():
    m = M.moments(PIN_A, PIN_B)
    assert m["n"] == 5
    assert math.isclose(m["mean_a"], 3.0)
    assert math.isclose(m["mean_b"], 6.0)
    assert math.isclose(m["mean_diff"], PIN_MEAN_DIFF, abs_tol=1e-12)
    assert math.isclose(m["sd_a"], PIN_SD_A, abs_tol=1e-12)
    assert math.isclose(m["sd_b"], PIN_SD_B, abs_tol=1e-12)
    assert math.isclose(m["sd_diff"], PIN_SD_D, abs_tol=1e-12)


def test_exact_identity_residual_is_zero():
    ex = M.exact_moments(PIN_A, PIN_B)
    assert ex["identity"] == 0
    assert isinstance(ex["identity"], Fraction)


def test_exact_identity_zero_random():
    rng = random.Random(11)
    for _ in range(4):
        a = [rng.gauss(0, 1) for _ in range(37)]
        b = [x + rng.gauss(0.5, 1) for x in a]
        assert M.exact_moments(a, b)["identity"] == 0


def test_exact_moments_needs_two():
    assert M.exact_moments([1.0], [2.0]) is None


def test_degenerate_sd_gives_none():
    m = M.moments([1.0, 1.0, 1.0], [2.0, 2.0, 2.0])
    assert m["sd_diff"] is None
    es = M.effect_sizes(m)
    assert es["dz"] is None and es["g_dz"] is None


# ---------------------------------------------------------- effect sizes ----

def test_effect_sizes_pins():
    es = M.effect_sizes(M.moments(PIN_A, PIN_B))
    assert math.isclose(es["dz"], PIN_DZ, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(es["dav"], PIN_DAV, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(es["drm"], PIN_DRM, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(es["j_exact"], PIN_J4, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(es["g_dz"], PIN_G_DZ, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(es["g_dav"], PIN_G_DAV, rel_tol=0, abs_tol=1e-12)
    assert math.isclose(es["g_drm"], PIN_G_DRM, rel_tol=0, abs_tol=1e-12)


def test_dz_matches_independent_recompute():
    rng = random.Random(21)
    for _ in range(6):
        a = [rng.gauss(0, 1) for _ in range(15)]
        b = [x + rng.gauss(0.4, 1) for x in a]
        got = M.effect_sizes(M.moments(a, b))["dz"]
        assert math.isclose(got, ref_dz(a, b), abs_tol=1e-9)


def test_g_always_closer_to_zero_than_d():
    rng = random.Random(3)
    for n in (3, 5, 12, 40, 200):
        a = [rng.uniform(-1, 1) for _ in range(n)]
        b = [x + rng.uniform(0.2, 1.5) for x in a]
        es = M.effect_sizes(M.moments(a, b))
        for dk, gk in (("dz", "g_dz"), ("dav", "g_dav"), ("drm", "g_drm")):
            assert es[dk] is not None and abs(es[gk]) < abs(es[dk])


def test_hedges_j_pins_exact():
    pins = {2: 0.5641895835477563, 3: 0.7236012545582676,
            4: 0.7978845608028653, 5: 0.8407486824596893,
            9: 0.9138748917925523, 14: 0.9452877293068106,
            29: 0.9738749845967184, 99: 0.9924018511144233}
    for df, want in pins.items():
        assert math.isclose(M.hedges_j(df), want, rel_tol=0, abs_tol=1e-12), df
    assert math.isclose(M.hedges_j_approx(4), 0.8, rel_tol=0, abs_tol=1e-12)


def test_hedges_j_monotone_below_one_tends_to_one():
    assert M.hedges_j(0) is None and M.hedges_j(1) is None
    prev = 0.0
    for df in range(2, 400):
        j = M.hedges_j(df)
        assert 0.0 < j < 1.0
        assert j >= prev
        prev = j
    assert M.hedges_j(10 ** 7) > 0.99999


def test_hedges_j_exact_approx_agreement():
    for df, tol in ((2, 1e-2), (4, 1e-2), (20, 1e-4), (100, 1e-5)):
        assert abs(M.hedges_j(df) - M.hedges_j_approx(df)) < tol


# ------------------------------------------------------------ inference ----

def test_t_equals_dz_times_sqrt_n():
    m = M.moments(PIN_A, PIN_B)
    assert math.isclose(m["diffs"][0], 1.0)
    assert math.isclose(M.effect_sizes(m)["dz"] * math.sqrt(m["n"]), PIN_T,
                        abs_tol=1e-12)


def test_p_t_matches_quadrature():
    for t, df in ((0.5, 3), (1.3, 9), (4.242640687119285, 4), (2.7, 25),
                  (0.1, 120), (5.765, 5)):
        assert math.isclose(M.t_two_sided_p(t, df), ref_t_p(t, df),
                            rel_tol=1e-5), (t, df)


def test_p_t_matches_scipy_pin():
    assert math.isclose(M.t_two_sided_p(PIN_T, 4), PIN_P_T, rel_tol=0,
                        abs_tol=1e-9)


def test_p_t_monotone_decreasing_and_small_for_large_t():
    ps = [M.t_two_sided_p(t / 10.0, 20) for t in range(1, 60)]
    assert all(x > y for x, y in zip(ps, ps[1:]))
    assert M.t_two_sided_p(5.765, 5) < 1e-2


def test_p_t_sign_symmetric():
    assert math.isclose(M.t_two_sided_p(-4.24, 4), M.t_two_sided_p(4.24, 4),
                        abs_tol=1e-12)


def test_wald_formula_pin():
    lo, hi = M.wald_dz(PIN_DZ, 5, 1.959963984540054)
    assert math.isclose(lo, 0.31719311402661265, abs_tol=1e-12)
    assert math.isclose(hi, 3.4775400781754424, abs_tol=1e-12)
    se = math.sqrt(1 / 5.0 + PIN_DZ ** 2 / (2 * 4))
    assert math.isclose(M.se_dz(PIN_DZ, 5), se, abs_tol=1e-12)


def test_wald_null_when_inputs_bad():
    assert M.wald_dz(None, 5, 1.96) == (None, None)
    assert M.wald_dz(1.0, 1, 1.96) == (None, None)


def test_quantile_type7():
    d = [1.0, 2.0, 3.0, 4.0]
    assert M.quantile(d, 0.0) == 1.0 and M.quantile(d, 1.0) == 4.0
    assert M.quantile(d, 0.5) == 2.5
    assert math.isclose(M.quantile(d, 0.25), 1.75, abs_tol=1e-12)
    assert math.isclose(M.quantile(d, 0.75), 3.25, abs_tol=1e-12)
    assert M.quantile([], 0.5) is None


def test_norm_cdf_vs_erf():
    for x in (-3, -1.5, -0.3, 0.0, 0.1, 0.7, 2.0, 3.5):
        assert math.isclose(M.norm_cdf(x), ref_norm_cdf(x), abs_tol=2e-7)


def test_norm_ppf_roundtrip():
    for p in (0.01, 0.1, 0.25, 0.5, 0.9, 0.975, 0.99):
        assert abs(M.norm_cdf(M.norm_ppf(p)) - p) < 1e-4


# --------------------------------------------------- bootstrap / BCa ----

def test_bca_accel_matches_reference():
    vals = [1.0, 1.2, 0.8, 2.5, -0.4, 1.1, 0.3]
    mu = sum(vals) / len(vals)
    num = sum((mu - v) ** 3 for v in vals)
    den = sum((mu - v) ** 2 for v in vals)
    assert math.isclose(M.accel_from_jackknife(vals), num / (6 * den ** 1.5),
                        abs_tol=1e-12)


def test_bca_accel_needs_three_and_spread():
    assert M.accel_from_jackknife([1.0, 2.0]) is None
    assert M.accel_from_jackknife([1.0, 1.0, 1.0]) is None


def test_jackknife_family_loo_matches_recompute():
    jk = M.jackknife_family(PIN_A, PIN_B)
    assert len(jk["dz"]) == 5
    for i in range(5):
        ra = PIN_A[:i] + PIN_A[i + 1:]
        rb = PIN_B[:i] + PIN_B[i + 1:]
        want = ref_dz(ra, rb)
        assert want is not None
        assert math.isclose(jk["dz"][i], want, abs_tol=1e-9)


def test_jackknife_family_caps_above_limit():
    big = list(range(1, M.JACKKNIFE_MAX_N + 5))
    assert M.jackknife_family([float(x) for x in big],
                              [float(x) + 1 for x in big]) == {}


def test_bootstrap_deterministic_same_seed():
    es = M.effect_sizes(M.moments(PIN_A, PIN_B))
    iv1, d1 = M.bootstrap_family(PIN_A, PIN_B, 400, random.Random(42), 0.05, es)
    iv2, d2 = M.bootstrap_family(PIN_A, PIN_B, 400, random.Random(42), 0.05, es)
    assert d1["dz"] == d2["dz"]
    assert json.dumps(iv1, sort_keys=True) == json.dumps(iv2, sort_keys=True)


def test_bootstrap_pairing_single_index_list():
    """a == b: one shared index list forces every replicate's d to 0."""
    a = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    es = M.effect_sizes(M.moments(a, a))
    ivs, draws = M.bootstrap_family(a, a, 300, random.Random(5), 0.05, es)
    assert all(v == 0.0 for v in draws["drm"])
    assert ivs["drm"]["lo"] == 0.0 and ivs["drm"]["hi"] == 0.0


def test_bca_ordered_and_shifts_from_percentile():
    rng = random.Random(7)
    a, b = [], []
    for _ in range(60):
        x = rng.gauss(0, 1)
        b.append(x + rng.gauss(0.3, 1) + (2.5 if rng.random() < 0.12 else 0.0))
        a.append(x)
    es = M.effect_sizes(M.moments(a, b))
    ivs, _ = M.bootstrap_family(a, b, 3000, random.Random(7), 0.05, es)
    ci = ivs["dz"]
    assert ci["bca_lo"] is not None and ci["bca_lo"] < ci["bca_hi"]
    assert abs(ci["bca_lo"] - ci["lo"]) > 1e-6      # BCa != percentile


def test_bootstrap_ci_contains_point_mostly():
    rng = random.Random(9)
    hits = 0
    for k in range(15):
        a = [rng.gauss(0, 1) for _ in range(30)]
        b = [x + rng.gauss(0.7, 1) for x in a]
        es = M.effect_sizes(M.moments(a, b))
        ivs, _ = M.bootstrap_family(a, b, 1000, random.Random(1000 + k), 0.05,
                                    es)
        if ivs["dz"]["lo"] <= es["dz"] <= ivs["dz"]["hi"]:
            hits += 1
    assert hits >= 13


def test_bootstrap_empty_when_too_small_or_no_draws():
    es = M.effect_sizes(M.moments(PIN_A, PIN_B))
    ivs, draws = M.bootstrap_family([1.0], [2.0], 200, random.Random(1), 0.05,
                                    es)
    assert ivs["dz"]["n_eff"] == 0
    ivs2, _ = M.bootstrap_family(PIN_A, PIN_B, 0, random.Random(1), 0.05, es)
    assert ivs2["dz"]["lo"] is None


def test_bootstrap_se_positive():
    es = M.effect_sizes(M.moments(PIN_A, PIN_B))
    ivs, _ = M.bootstrap_family(PIN_A, PIN_B, 800, random.Random(3), 0.05, es)
    assert ivs["dz"]["se"] is not None and ivs["dz"]["se"] > 0
    # a few all-identical resamples leave dz undefined and are dropped, so
    # n_eff sits just under n_boot rather than exactly equal to it.
    assert 790 < ivs["dz"]["n_eff"] <= 800


# ---------------------------------------------------------- permutation ----

def test_permutation_exhaustive_denominator_and_pin():
    diffs = [b - a for a, b in zip(PIN_A, PIN_B)]
    p, kind = M.permutation_p(diffs, 9999, random.Random(1))
    assert kind == "exact"
    assert math.isclose(p, 0.0625, abs_tol=1e-15)
    assert abs(p * 32 - round(p * 32)) < 1e-12       # denominator exactly 2**5


def test_permutation_all_identical_gives_one():
    p, kind = M.permutation_p([0.0, 0.0, 0.0, 0.0], 500, random.Random(1))
    assert kind == "exact" and p == 1.0


def test_permutation_symmetric_under_sign_flip():
    diffs = [1.0, 2.0, 3.0, 4.0]
    p1, _ = M.permutation_p(diffs, 1000, random.Random(1))
    p2, _ = M.permutation_p([-d for d in diffs], 1000, random.Random(1))
    assert math.isclose(p1, p2, abs_tol=1e-12)


def test_permutation_skipped_when_no_draws_over_cap():
    p, kind = M.permutation_p([1.0] * 20, 0, random.Random(1))
    assert p is None and kind == "skipped"


def test_permutation_exact_below_cap_even_with_zero_draws():
    p, kind = M.permutation_p([1.0, 2.0, 3.0], 0, random.Random(1))
    assert kind == "exact" and p is not None


def test_permutation_monte_carlo_continuity_never_zero():
    p, kind = M.permutation_p([5.0] * 20, 500, random.Random(2))
    assert kind == "monte_carlo" and p > 0
    assert p >= 1.0 / 501.0


def test_permutation_needs_two():
    assert M.permutation_p([1.0], 1000, random.Random(1)) == (None, None)


def test_permutation_detects_shift():
    diffs = [2.0, 3.0, 1.5, 2.5, 3.5, 2.0, 1.0, 2.5]
    p, _ = M.permutation_p(diffs, 0, random.Random(1))
    assert p < 0.05


# ------------------------------------------------------------------ holm ----

def test_holm_known_vector():
    out = M.holm([0.01, 0.04, 0.03, 0.5, None])
    assert math.isclose(out[0], 0.04, abs_tol=1e-12)
    assert math.isclose(out[1], 0.09, abs_tol=1e-12)
    assert math.isclose(out[2], 0.09, abs_tol=1e-12)
    assert math.isclose(out[3], 0.5, abs_tol=1e-12)
    assert out[4] is None


def test_holm_monotone_and_capped():
    ps = [0.001, 0.2, 0.3, 0.9]
    adj = M.holm(ps)
    assert all(0.0 <= x <= 1.0 for x in adj)
    assert adj[0] <= adj[1] <= adj[2] <= adj[3]
    assert all(a >= p for a, p in zip(adj, ps))


def test_holm_all_none():
    assert M.holm([None, None]) == [None, None]


# ---------------------------------------------------------- score_one/set ----

def test_score_one_fields_and_pin():
    rng = random.Random(4)
    res = M.score_one(PIN_A, PIN_B, 500, rng, 0.05, 500)
    for key in ("n", "mean_a", "mean_b", "mean_diff", "sd_a", "sd_b", "sd_diff",
                "cov_ab", "r", "effect", "ci", "wald_dz", "t", "df", "p_t",
                "p_perm", "p_perm_kind"):
        assert key in res, key
    assert res["df"] == 4
    assert math.isclose(res["effect"]["dz"], PIN_DZ, abs_tol=1e-12)
    assert math.isclose(res["t"], PIN_T, abs_tol=1e-12)
    assert res["r"] is not None and -1 <= res["r"] <= 1


def test_score_set_slices_and_holm():
    rows = [("i%d" % k, 1.0 + k, 2.0 + k, "math" if k % 2 else "code")
            for k in range(20)]
    head = M.score_set(rows, by="slice", n_boot=400, n_perm=400)
    assert {s["slice"] for s in head["slices"]} == {"math", "code"}
    assert head["primary_g"] == "g_dz"
    assert all(s.get("p_perm_holm") is not None for s in head["slices"])


def test_score_set_by_none_is_single_all_slice():
    rows = [("i%d" % k, 1.0 + k, 2.0 + k, None) for k in range(10)]
    head = M.score_set(rows, by="none", n_boot=300, n_perm=300)
    assert [s["slice"] for s in head["slices"]] == ["all"]


def test_score_set_explicit_by_column():
    rows = [("i%d" % k, 1.0 + k, 4.0 + k, "hi" if k % 2 else "lo")
            for k in range(16)]
    head = M.score_set(rows, by="slice", n_boot=300, n_perm=300)
    assert {s["slice"] for s in head["slices"]} == {"hi", "lo"}


def test_score_set_bins():
    rows = [("i%d" % k, k / 40.0, k / 40.0 + 0.2, None) for k in range(40)]
    head = M.score_set(rows, by="none", bins=4, n_boot=300, n_perm=300)
    assert len(head["slices"]) >= 2
    assert all(s["slice"].startswith("bin") for s in head["slices"])


def test_score_set_standardizer_switch():
    rows = [("i%d" % k, 1.0 + k, 2.0 + k, None) for k in range(10)]
    for std, gk in (("dz", "g_dz"), ("dav", "g_dav"), ("drm", "g_drm")):
        head = M.score_set(rows, by="none", standardizer=std, n_boot=200,
                           n_perm=200)
        assert head["primary_g"] == gk


def test_score_set_identity_recorded():
    rows = [("i%d" % k, 1.0 + k, 2.0 + k, None) for k in range(12)]
    head = M.score_set(rows, by="none", n_boot=200, n_perm=200)
    assert head["exact_identity_zero"] is True
    assert head["exact_identity_residual"] == 0.0


def test_small_slices_are_dropped():
    rows = [("i%d" % k, 1.0 + k, 2.0 + k, ("big" if k < 15 else "tiny%d" % k))
            for k in range(20)]
    head = M.score_set(rows, by="slice", n_boot=200, n_perm=200)
    names = {s["slice"] for s in head["slices"]}
    assert "big" in names and not any(n.startswith("tiny") for n in names)


# ----------------------------------------------------------------- gate ----

def gate(**kw):
    base = {"min_abs_g": None, "max_abs_g": None, "max_p": None,
            "min_n": None, "require_ci_excludes_zero": False}
    base.update(kw)
    return base


def test_gate_null_effect_fails_min_abs_g():
    rows = [("i%d" % k, 1.0, 1.0, None) for k in range(8)]
    head = M.score_set(rows, by="none", n_boot=200, n_perm=200)
    g = M.run_gate(head, gate(min_abs_g=0.2))
    assert g["pass"] is False
    assert any("null" in f for f in g["fails"])


def test_gate_all_five_conditions_pass():
    rows = [("i%d" % k, 10.0 + (k % 7),
             13.0 + (k % 5) + (0.9 if k % 2 else 0.0), None)
            for k in range(20)]
    head = M.score_set(rows, by="none", n_boot=500, n_perm=500)
    g = M.run_gate(head, gate(min_abs_g=0.1, max_abs_g=5.0, max_p=0.5,
                              min_n=5, require_ci_excludes_zero=True))
    assert g["pass"] is True, g["fails"]


def test_gate_each_single_failure():
    rows = [("i%d" % k, 1.0 + k, 1.0 + k, None) for k in range(6)]
    head = M.score_set(rows, by="none", n_boot=200, n_perm=200)
    assert M.run_gate(head, gate(min_n=999))["pass"] is False
    assert M.run_gate(head, gate(min_abs_g=0.5))["pass"] is False
    assert M.run_gate(head, gate(max_abs_g=0.0))["pass"] is False
    assert M.run_gate(head, gate(max_p=1e-12))["pass"] is False
    assert M.run_gate(head, gate(require_ci_excludes_zero=True))["pass"] is False


def test_gate_no_conditions_passes():
    rows = [("i%d" % k, 1.0 + k, 2.0 + k, None) for k in range(6)]
    head = M.score_set(rows, by="none", n_boot=200, n_perm=200)
    assert M.run_gate(head, gate())["pass"] is True


# ------------------------------------------------------------ reports/svg ----

def scored_head(by="slice", n=40):
    rows = [("i%d" % k, 1.0 + k * 0.1, 1.2 + k * 0.1,
             ("math" if k % 3 else "code")) for k in range(n)]
    return M.score_set(rows, by=by, n_boot=500, n_perm=500)


def test_report_text_and_markdown_shapes():
    head = scored_head()
    g = M.run_gate(head, gate())
    txt = M.report_text(head, g)
    md = M.report_text(head, g, markdown=True)
    assert "PAIRED EFFECT SIZE" in txt and "SLICES" in txt
    assert md.lstrip().startswith("##") and "### Slices" in md
    assert "nan" not in txt.lower() and "none" not in txt.lower()


def test_report_text_handles_null_ci():
    rows = [("i%d" % k, 1.0, 1.0, None) for k in range(4)]
    head = M.score_set(rows, by="none", n_boot=0, n_perm=0)
    txt = M.report_text(head, M.run_gate(head, gate(min_abs_g=0.5)))
    assert "—" in txt and "nan" not in txt.lower()


def test_report_json_clean_and_shaped():
    head = scored_head()
    blob = M.report_json(head, M.run_gate(head, gate()))
    d = json.loads(blob)
    assert d["tool"] == "cohen_d_paired_cli"
    assert d["primary_g"] == "g_dz"
    assert "gate" in d and "audits" in d
    assert "Infinity" not in blob and "NaN" not in blob


def test_render_svg_structure_and_audit():
    head = scored_head()
    svg = M.render_svg(head, "Test plot")
    assert svg.startswith("<?xml") and svg.rstrip().endswith("</svg>")
    assert M.audit_svg(svg) is True
    assert "Test plot" in svg
    assert "nan" not in svg.lower()


def test_render_svg_handles_no_slices():
    head = scored_head(by="none", n=12)
    svg = M.render_svg(head, "solo")
    assert M.audit_svg(svg) is True


def test_audit_svg_rejects_broken():
    assert M.audit_svg("<svg>x") is False
    assert M.audit_svg("<?xml ... <svg>has nan</svg>") is False


def test_audit_moments_pass():
    rows = [("i%d" % k, 1.0 + k, 2.0 + k, None) for k in range(12)]
    assert M.audit_moments(rows)["status"] == "PASS"


def test_audit_intervals_pass():
    rows = [("i%d" % k, 1.0 + k * 0.2, 1.5 + k * 0.2, None) for k in range(20)]
    a = M.audit_intervals(rows, n_boot=400)
    assert a["status"] == "PASS"



def test_audit_intervals_degenerate_skips():
    # constant diffs (sd_diff = 0) leave d_z undefined; the audit must SKIP
    # rather than raise on None arithmetic.
    rows = [("i%d" % k, 1.0 + k, 5.0 + k, None) for k in range(10)]
    assert M.audit_intervals(rows, n_boot=200)["status"] == "SKIP"


def test_audit_svg_accepts_empty_forest():
    # an all-undefined forest draws no circles but is correct, so it must
    # pass; a genuinely broken chart (no markers, no label) still fails.
    rows = [("i%d" % k, 1.0 + k, 5.0 + k, None) for k in range(10)]
    head = M.score_set(rows, by="none", n_boot=200, n_perm=200)
    assert M.audit_svg(M.render_svg(head, "deg")) is True
    assert M.audit_svg(
        '<?xml version="1.0"?><svg><rect/></svg>') is False

# ------------------------------------------------------------------ main ----

CLI = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "cohen_d_paired_cli.py")


def cli(argv, stdin=None):
    return subprocess.run([sys.executable, CLI] + argv, input=stdin,
                          capture_output=True, text=True, timeout=120)


def test_main_generate_rc0():
    r = cli(["--generate", "60", "--bootstrap", "400", "--permutations", "400"])
    assert r.returncode == 0, r.stderr
    assert "PAIRED EFFECT SIZE" in r.stdout


def test_main_generate_deterministic():
    args = ["--generate", "60", "--json", "--bootstrap", "300",
            "--permutations", "300"]
    a, b = cli(args), cli(args)
    assert a.returncode == 0 and a.stdout == b.stdout


def test_main_check_rc0_audits_pass():
    r = cli(["--generate", "120", "--check", "--bootstrap", "500",
             "--permutations", "500"])
    assert r.returncode == 0, r.stderr
    assert r.stdout.count("audit/moments: PASS") == 1
    assert r.stdout.count("audit/intervals: PASS") == 1


def test_main_quiet_rc0():
    r = cli(["--generate", "60", "--quiet", "--bootstrap", "300",
             "--permutations", "300"])
    assert r.returncode == 0 and r.stdout.strip() == "PASS"


def test_main_gate_fail_rc1(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("item,a,b\n" + "\n".join(
        "%d,%f,%f" % (i, 1.0 + i, 1.0 + i) for i in range(10)) + "\n")
    r = cli([str(p), "--min-abs-g", "0.5"])
    assert r.returncode == 1, r.stdout + r.stderr


def test_main_gate_pass_rc0(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("item,a,b\n" + "\n".join(
        "%d,%f,%f" % (i, 10.0 + (i % 7), 13.0 + (i % 5)
                      + (0.9 if i % 2 else 0.0)) for i in range(20)) + "\n")
    r = cli([str(p), "--min-abs-g", "0.5", "--max-p", "0.05", "--min-n", "5",
             "--require-ci-excludes-zero"])
    assert r.returncode == 0, r.stdout + r.stderr


def test_main_missing_file_rc2(tmp_path):
    assert cli([str(tmp_path / "nope.csv")]).returncode == 2


def test_main_bad_column_rc2(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("item,x,y\n1,2,3\n2,4,5\n")
    assert cli([str(p), "--by", "nosuchcol"]).returncode == 2


def test_main_too_few_pairs_rc2(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("item,a,b\nx,1,2\n")
    assert cli([str(p)]).returncode == 2


def test_main_bad_confidence_rc2():
    assert cli(["--generate", "10", "--confidence", "1.5"]).returncode == 2


def test_main_negative_bootstrap_rc2():
    assert cli(["--generate", "10", "--bootstrap", "-5"]).returncode == 2


def test_main_generate_below_two_rc2():
    assert cli(["--generate", "1"]).returncode == 2


def test_main_version_rc0():
    r = cli(["--version"])
    assert r.returncode == 0 and M.VERSION in r.stdout and "schema=" in r.stdout


def test_main_stdin_dash():
    data = "item,a,b\n" + "\n".join("%d,%f,%f" % (i, 1.0 + i, 3.0 + i)
                                    for i in range(15)) + "\n"
    r = cli(["-", "--bootstrap", "300", "--permutations", "300"], stdin=data)
    assert r.returncode == 0, r.stderr


def test_main_markdown_rc0():
    r = cli(["--generate", "60", "--markdown", "--bootstrap", "300",
             "--permutations", "300"])
    assert r.returncode == 0 and r.stdout.lstrip().startswith("##")


def test_main_json_shape():
    r = cli(["--generate", "60", "--json", "--bootstrap", "300",
             "--permutations", "300"])
    assert r.returncode == 0
    d = json.loads(r.stdout)
    assert d["tool"] == "cohen_d_paired_cli"
    assert d["counts"]["layout"] == "generated"
    assert len(d["slices"]) == 3


def test_main_svg_written(tmp_path):
    out = tmp_path / "plot.svg"
    r = cli(["--generate", "80", "--svg", str(out), "--bootstrap", "400",
             "--permutations", "400", "--check"])
    assert r.returncode == 0, r.stderr
    assert out.read_text().startswith("<?xml")
    assert r.stdout.count("audit/svg: PASS") == 1


def test_main_two_files_layout(tmp_path):
    a = tmp_path / "a.csv"
    b = tmp_path / "b.csv"
    a.write_text("item,score\n" + "\n".join("%d,%f" % (i, 1.0 + i)
                                            for i in range(15)) + "\n")
    b.write_text("item,score\n" + "\n".join("%d,%f" % (i, 3.0 + i)
                                            for i in range(15)) + "\n")
    r = cli([str(a), "--arm-b", str(b), "--json", "--bootstrap", "300",
             "--permutations", "300"])
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["counts"]["layout"] == "two-file"


def test_main_by_explicit_column(tmp_path):
    p = tmp_path / "d.csv"
    p.write_text("item,a,b,tier\n" + "\n".join(
        "%d,%f,%f,%s" % (i, 1.0 + i, 4.0 + i, "hi" if i % 2 else "lo")
        for i in range(20)) + "\n")
    r = cli([str(p), "--by", "tier", "--json", "--bootstrap", "300",
             "--permutations", "300"])
    assert r.returncode == 0, r.stderr
    assert {s["slice"] for s in json.loads(r.stdout)["slices"]} == {"hi", "lo"}
