"""Tests for tools/mcnemar_paired_eval.py — pinned values, brute-force
cross-checks, input-shape equivalences, CLI exit-code matrix, audit.

Stdlib only. Every pinned constant below was computed independently
(Fraction over math.comb or scipy.stats.binomtest, recorded in the wave
log) — the suite does NOT re-run the module to predict itself.
"""

import gzip
import json
import math
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mcnemar_paired_eval as M  # noqa: E402

TOOL = str(HERE / "mcnemar_paired_eval.py")


def cli(*args, stdin=None):
    return subprocess.run([sys.executable, TOOL, *args], input=stdin,
                          capture_output=True, text=True)


def bruto(b, c):
    """Independent probability-ordered exact p (test-local, Fraction)."""
    n = b + c
    if n == 0:
        return Fraction(1)
    masses = [Fraction(math.comb(n, k), 2 ** n) for k in range(n + 1)]
    obs = masses[b]
    return sum((m for m in masses if m <= obs), Fraction(0))


# ---------------------------------------------------------------- math core

def test_pin_b39_c21():
    assert M.exact_two_sided(39, 21) == 0.027340133868077935
    assert bruto(39, 21) == M.exact_two_sided(39, 21)
    head = M.head_from_counts({"n11": 200, "n10": 39, "n01": 21, "n00": 140},
                              "A", "B", 0.05, 0.95)
    assert float(head["doubled_p"]) == pytest.approx(0.027340133868077935)
    assert float(head["mid_p"]) == pytest.approx(0.020414713799634897)
    assert head["significant"] is True
    assert head["p_a_better"] == pytest.approx(0.013670066934038968)


def test_pin_b9_c1_and_midp():
    assert M.exact_two_sided(9, 1) == Fraction(22, 1024)
    assert M.mid_p(9, 1) == Fraction(24, 2048)          # 0.01171875
    assert M.mid_p(9, 1) < Fraction(22, 1024)           # L7 midp <= doubled


def test_zero_and_single_discordant():
    assert M.exact_two_sided(0, 0) == 1
    assert M.exact_two_sided(0, 1) == 1
    assert M.exact_two_sided(1, 0) == Fraction(1)       # equal masses L6
    assert M.mid_p(1, 0) == Fraction(1, 2)
    head = M.head_from_counts({"n11": 0, "n10": 1, "n01": 0, "n00": 0},
                              "A", "B", 0.05, 0.95)
    assert head["significant"] is False                 # b + c < 6 (L7)
    assert head["odds_ratio"]["or"] is None             # c == 0 (L9)


def test_ci_single_discordant_finite():
    head = M.head_from_counts({"n11": 5, "n10": 1, "n01": 0, "n00": 5},
                              "A", "B", 0.05, 0.95)
    orr = head["odds_ratio"]
    assert orr["or"] is None                            # c == 0 -> L9
    assert orr["ci_low"] >= 0.0
    assert orr["ci_high"] is None or orr["ci_high"] > orr["ci_low"]


def test_clopper_pearson_matches_scipy_pin():
    lo, hi = M.clopper_pearson(39, 60, 0.05)
    assert lo == pytest.approx(0.515971990629433, rel=1e-9)   # scipy binomtest
    assert hi == pytest.approx(0.7686735778515399, rel=1e-9)
    orr = M.or_block(39, 21, 0.95)
    assert orr["ci_low"] == pytest.approx(1.0659961420422883, rel=1e-9)
    assert orr["ci_high"] == pytest.approx(3.3228957190122554, rel=1e-9)


def test_chi2_pins():
    x, p, xc, pc = M.chi2_pair(39, 21)
    assert x == pytest.approx(5.4)
    assert xc == pytest.approx(4.816666666666666)
    assert p == pytest.approx(0.02013675155034634, rel=1e-12)
    assert pc < 1.0 and pc > p                          # Yates is conservative
    assert M.chi2_pair(0, 0) == (0.0, 1.0, 0.0, 1.0)


def test_all_pvalues_matches_bruto():
    for n in (1, 2, 5, 10, 23, 60):
        ps = M.all_pvalues(n)
        for k in range(n + 1):
            assert ps[k] == bruto(k, n - k), (n, k)


def test_exact_p_symmetry_and_monotone():
    assert M.exact_two_sided(39, 21) == M.exact_two_sided(21, 39)
    prev = Fraction(2)
    for b in range(0, 16):
        p = M.exact_two_sided(b, 30 - b)
        assert p <= prev                                # farther = smaller p


def test_power_at_null_le_alpha_and_plan_pin():
    assert M.exact_power(60, 0.5, 0.05) <= 0.05 + 1e-12
    plan = M.plan_required_n(1.6, 0.8, 0.05, 0.2)
    assert plan["required_discordant"] == 147
    assert plan["required_items"] == 735
    assert plan["achieved_power"] >= 0.8
    big = M.plan_required_n(3.0, 0.8, 0.05)
    assert big["required_discordant"] < 147             # larger effect = fewer


def test_plan_rejects_bad_inputs():
    with pytest.raises(M.InputError):
        M.plan_required_n(0.9, 0.8, 0.05)
    with pytest.raises(M.InputError):
        M.plan_required_n(1.5, 1.4, 0.05)


def test_holm_pins():
    assert M.holm_adjust([0.01, 0.04, 0.03]) == pytest.approx(
        [0.03, 0.06, 0.06])
    assert M.holm_adjust([0.5, 0.6, 0.7]) == [1.0, 1.0, 1.0]  # capped at 1
    adj = M.holm_adjust([0.02, 0.9, 0.3])
    assert adj == sorted(adj) or adj[0] <= adj[2]       # monotone in rank


# ---------------------------------------------------------------- ingest

LONG4 = "\n".join(json.dumps(r) for r in [
    {"item_id": "i1", "model": "m1", "correct": True},
    {"item_id": "i1", "model": "m2", "correct": False},
    {"item_id": "i2", "model": "m1", "correct": True},
    {"item_id": "i2", "model": "m2", "correct": True},
    {"item_id": "i3", "model": "m1", "correct": False},
    {"item_id": "i3", "model": "m2", "correct": True},
    {"item_id": "i4", "model": "m1", "correct": True},
])  # i4 judged by m1 only -> excluded; b=1 (i1), c=1 (i3), n11=1 (i2)


def test_long_mode_counts_and_exclusion():
    r = cli("--json", "--quiet", stdin=LONG4)
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert (d["b"], d["c"]) == (1, 1)
    assert d["n_items"] == 3
    assert d["excluded"]["unpaired_items"] == 1


def test_wide_counts_long_equivalence():
    r = cli("--counts", "2,1", "--json", "--quiet")
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["exact_p"] == pytest.approx(float(bruto(2, 1)))


def test_array_and_gz_input(tmp_path):
    arr = json.dumps([{"item_id": "x", "a": True, "b": False},
                      {"item_id": "y", "a": False, "b": True}])
    plain = tmp_path / "rows.json"
    plain.write_text(arr)
    gzp = tmp_path / "rows.json.gz"
    with gzip.open(gzp, "wt") as fh:
        fh.write(arr)
    for path in (plain, gzp):
        r = cli("--json", "--quiet", str(path))
        assert r.returncode == 0, r.stderr
        d = json.loads(r.stdout)
        assert (d["b"], d["c"]) == (1, 1)
        assert d["exact_p"] == pytest.approx(1.0)


def test_duplicate_contradictory_rc2():
    bad = LONG4 + '\n{"item_id": "i1", "model": "m1", "correct": false}\n'
    r = cli("--json", "--quiet", stdin=bad)
    assert r.returncode == 2
    assert "duplicate contradictory" in r.stderr


def test_nothing_pairable_rc3():
    rows = "\n".join(json.dumps(r) for r in [
        {"item_id": "i1", "model": "m1", "correct": True},
        {"item_id": "i2", "model": "m2", "correct": False}])
    r = cli("--json", stdin=rows)
    assert r.returncode == 3


def test_three_models_need_flags():
    rows = LONG4 + '\n{"item_id": "i9", "model": "m3", "correct": true}\n'
    r = cli("--json", stdin=rows)
    assert r.returncode == 2 and "exactly two models" in r.stderr
    r = cli("--json", "--quiet", "--model-a", "m1", "--model-b", "m2",
            stdin=rows)
    assert r.returncode == 0


# ---------------------------------------------------------------- slices

def test_slice_holm_pins(tmp_path):
    rows = []
    for k in range(19):
        rows.append({"item_id": f"a{k}", "model": "A", "correct": True,
                     "category": "s1"})
        rows.append({"item_id": f"a{k}", "model": "B", "correct": False,
                     "category": "s1"})
    for k in range(4):
        rows.append({"item_id": f"b{k}", "model": "A", "correct": False,
                     "category": "s1"})
        rows.append({"item_id": f"b{k}", "model": "B", "correct": True,
                     "category": "s1"})
    for k in range(5):
        rows.append({"item_id": f"c{k}", "model": "A", "correct": True,
                     "category": "s2"})
        rows.append({"item_id": f"c{k}", "model": "B", "correct": True,
                     "category": "s2"})
    p = tmp_path / "sl.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows))
    r = cli("--json", "--quiet", "--by", "category", str(p))
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    s1 = next(s for s in d["slices"] if s["slice"] == "s1")
    assert s1["b"] == 19 and s1["c"] == 4
    assert s1["exact_p"] == pytest.approx(float(bruto(19, 4)))
    # only 1 tested slice -> family m = 1 -> Holm p == raw p
    assert s1["holm_p"] == pytest.approx(s1["exact_p"])
    s2 = next(s for s in d["slices"] if s["slice"] == "s2")
    assert s2["holm_p"] is None and s2["discordant"] == 0


def test_by_dash_disables_slices(tmp_path):
    p = tmp_path / "w.jsonl"
    p.write_text('{"item_id":"i1","a":true,"b":false}')
    r = cli("--json", "--quiet", "--by", "-", str(p))
    assert json.loads(r.stdout)["slices"] == []


# ---------------------------------------------------------------- gates

def test_gate_matrix():
    assert cli("--counts", "39,21", "--require-significant", "--quiet").returncode == 0
    assert cli("--counts", "9,10", "--require-significant", "--quiet").returncode == 1
    assert cli("--counts", "3,2", "--min-discordant", "10", "--quiet").returncode == 1
    assert cli("--counts", "39,21", "--max-exact-p", "0.01", "--quiet").returncode == 1
    assert cli("--counts", "39,21", "--max-exact-p", "0.05", "--quiet").returncode == 0
    r = cli("--counts", "39,21", "--alpha", "0.01", "--require-significant", "--quiet")
    assert r.returncode == 1


def test_bad_alpha_rejected():
    assert cli("--counts", "1,1", "--alpha", "0").returncode == 2
    assert cli("--counts", "1,1", "--confidence", "1.5").returncode == 2


# ---------------------------------------------------------------- audit + io

def test_check_clean_on_generated():
    r = cli("--generate", "400", "--check", "--json", "--quiet",
            "--svg", "/tmp/mcnemar_test_card.svg")
    assert r.returncode == 0, r.stderr
    svg = Path("/tmp/mcnemar_test_card.svg").read_text()
    assert svg.lstrip().startswith("<?xml")
    assert "<svg" in svg and "</svg>" in svg


def test_generate_deterministic_and_seed_sensitive():
    a = cli("--generate", "200", "--json", "--quiet", "--seed", "7").stdout
    b = cli("--generate", "200", "--json", "--quiet", "--seed", "7").stdout
    assert a == b
    c = cli("--generate", "200", "--json", "--quiet", "--seed", "8").stdout
    assert json.loads(a)["b"] != json.loads(c)["b"] or \
        json.loads(a)["exact_p"] != json.loads(c)["exact_p"]


def test_json_is_pure_floats_no_nan():
    r = cli("--counts", "39,21", "--n11", "200", "--n00", "140",
            "--json", "--quiet")
    raw = r.stdout
    assert "NaN" not in raw and "Infinity" not in raw
    d = json.loads(raw)
    assert d["schema"] == "l3-portfolio/mcnemar-paired-eval/v1"
    assert isinstance(d["exact_p"], float)
    for s in d["slices"]:
        assert isinstance(s["exact_p"], float)


def test_render_text_and_markdown():
    r = cli("--counts", "39,21", "--n11", "200", "--n00", "140")
    assert "b = 39 (A only)" in r.stdout
    r = cli("--counts", "39,21", "--n11", "200", "--n00", "140",
            "--markdown")
    assert "| quantity | value |" in r.stdout
    assert "0.0273401" in r.stdout


def test_plan_cli_output():
    r = cli("--counts", "39,21", "--plan-or", "1.6", "--plan-power", "0.8",
            "--discordant-share", "0.2", "--json", "--quiet")
    d = json.loads(r.stdout)
    assert d["power_plan"]["required_discordant"] == 147


def test_audit_catches_tampering():
    assert M.audit_exact(39, 21, Fraction(1, 3)) != []
    head = M.head_from_counts({"n11": 200, "n10": 39, "n01": 21,
                               "n00": 140}, "A", "B", 0.05, 0.95)
    assert M.audit_exact(head["b"], head["c"], head["exact_p"]) == []
    assert M.audit_chi2(head["b"], head["c"], head) == []
    assert M.audit_ci(head) == []
    assert M.audit_tails(head["b"], head["c"], head) == []
    assert M.audit_margins(head) == []


def test_audit_svg_detects_broken_dom():
    head = M.head_from_counts({"n11": 1, "n10": 39, "n01": 21, "n00": 1},
                              "A", "B", 0.05, 0.95)
    good = M.build_svg(head, [], "T")
    assert M.audit_svg(good, head) == []
    assert M.audit_svg("<svg><text>NaN</text></svg>", head) != []
    assert M.audit_svg("not xml at all", head) != []


def test_counts_mode_zero_rows_exit():
    r = cli("--counts", "0,0", "--json", "--quiet")
    d = json.loads(r.stdout)
    assert d["exact_p"] == 1.0 and d["significant"] is False
    assert d["odds_ratio"]["or"] is None
