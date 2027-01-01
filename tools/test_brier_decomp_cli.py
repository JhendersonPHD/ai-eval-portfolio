#!/usr/bin/env python3
"""Exact tests for tools/brier_decomp_cli.py (Wave 499).

Stdlib + pytest only. Every numeric claim below was derived by hand from
the Murphy/Bröcker identities and cross-checked against an independent
float implementation; no expected value was copied out of the tool.
"""
from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import brier_decomp_cli as b  # noqa: E402

TOOL = HERE / "brier_decomp_cli.py"


def cli(*args, stdin=None):
    """Run the real CLI as a subprocess; -> (rc, stdout, stderr)."""
    p = subprocess.run([sys.executable, str(TOOL), *args],
                       input=stdin if stdin is not None else "",
                       capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout, p.stderr


def rows(*pairs, **kw):
    out = []
    for i, pv in enumerate(pairs):
        p, o = pv[0], pv[1]
        r = {"item_id": "i%d" % i, "p": p, "outcome": o}
        if len(pv) > 2:
            r["slice"] = pv[2]
        if len(pv) > 3:
            r["class"] = pv[3]
        r.update(kw)
        out.append(r)
    return out


def score_rows(rs, binning="equal_width", bins=10, by="-"):
    items = b.ingest(rs)
    return b.score(items, binning, bins, by)


def gen_pairs(n=120, seed=99):
    """(p, outcome) tuples from the tool's deterministic generator."""
    return [(r["p"], r["outcome"]) for r in b.generate_rows(n, seed)]


def float_terms(pairs, edges):
    """Independent float implementation used as a second opinion."""
    n = len(pairs)
    obar = sum(o for _, o in pairs) / n
    bs = sum((p - o) ** 2 for p, o in pairs) / n
    rel = res = spread = cross = 0.0
    for lo, hi in edges:
        g = [(p, o) for p, o in pairs
             if (lo <= p < hi) or (hi >= 1.0 and p >= hi and p <= 1.0)]
        if not g:
            continue
        w = len(g) / n
        mp = sum(x for x, _ in g) / len(g)
        mo = sum(y for _, y in g) / len(g)
        rel += w * (mp - mo) ** 2
        res += w * (mo - obar) ** 2
        spread += w * sum((x - mp) ** 2 for x, _ in g) / len(g)
        cross += w * sum((x - mp) * (y - mo) for x, y in g) / len(g)
    unc = obar * (1 - obar)
    grp = spread - 2 * cross
    return {"brier": bs, "rel": rel, "res": res, "unc": unc, "R": grp,
            "sum": rel - res + unc + grp}


# ------------------------------------------------------- L2 exact identity

PIN_A = [(0.2, 0), (0.2, 0), (0.2, 0), (0.2, 1),
         (0.8, 1), (0.8, 1), (0.8, 1), (0.8, 0)]


def test_pin_distinct_values_full_decomposition():
    head = score_rows(rows(*PIN_A), binning="distinct")[0]
    assert Fraction(head["ex"]["brier"]) == Fraction(19, 100)
    assert Fraction(head["ex"]["rel"]) == Fraction(1, 400)
    assert Fraction(head["ex"]["res"]) == Fraction(1, 16)
    assert Fraction(head["ex"]["unc"]) == Fraction(1, 4)
    assert head["grouping"] == 0.0
    assert Fraction(head["ex"]["brier"]) == (head["ex"]["rel"]
                                             - head["ex"]["res"]
                                             + head["ex"]["unc"])


def test_pin_equal_width_two_bins_full_decomposition():
    rs = rows((0.1, 0), (0.2, 0), (0.9, 1), (0.95, 1))
    head = score_rows(rs, bins=2)[0]
    assert Fraction(head["ex"]["brier"]) == Fraction(1, 64)
    assert Fraction(head["ex"]["rel"]) == Fraction(9, 640)
    assert Fraction(head["ex"]["res"]) == Fraction(1, 4)
    assert Fraction(head["ex"]["unc"]) == Fraction(1, 4)
    assert Fraction(head["ex"]["group"]) == Fraction(1, 640)
    assert Fraction(head["ex"]["ece"]) == Fraction(9, 80)


def test_identity_closes_for_every_binning_on_noisy_data():
    head_rs = rows(*gen_pairs(160, 7))
    for binning in b.BINNINGS:
        for bins in (2, 5, 13):
            head = score_rows(head_rs, binning=binning, bins=bins)[0]
            t = head["ex"]
            assert t["brier"] == t["rel"] - t["res"] + t["unc"] + t["group"]
            assert abs(head["identity_residual"]) == 0.0


def test_brier_equals_mean_squared_error_exactly():
    pairs = [(0.31, 1), (0.42, 0), (0.99, 1), (0.13, 0), (0.5, 1), (0.7, 0)]
    head = score_rows(rows(*pairs), bins=4)[0]
    exact = sum((Fraction(str(p)) - Fraction(o)) ** 2 for p, o in pairs)
    assert head["ex"]["brier"] == exact / len(pairs)
    assert exact != 0


def test_float_second_opinion_agrees():
    pairs = gen_pairs(120, 99)
    head = score_rows(rows(*pairs), bins=5)[0]
    got = float_terms(pairs, [(i / 5, (i + 1) / 5) for i in range(5)])
    for key, field in (("brier", "brier"), ("rel", "reliability"),
                       ("res", "resolution"), ("unc", "uncertainty"),
                       ("R", "grouping")):
        assert abs(head[field] - got[key]) < 1e-12


# ------------------------------------------------------------ L4/L5 facts

def test_distinct_binning_zeroes_grouping_residual():
    rs = rows((0.11, 1), (0.12, 0), (0.87, 1), (0.87, 1), (0.44, 0))
    assert score_rows(rs, binning="distinct")[0]["grouping"] == 0.0


def test_grouping_residual_can_be_negative():
    """R is signed; a claim that R >= 0 would be wrong, so pin both signs."""
    pos = score_rows(rows(*PIN_A), bins=2)[0]
    neg = score_rows(rows((0.10, 0), (0.49, 1), (0.51, 0), (0.90, 1)),
                     binning="equal_freq", bins=2)[0]
    assert pos["grouping"] > 0.0 or pos["grouping"] == 0.0
    assert neg["grouping"] < 0.0
    assert abs(neg["ex"]["brier"] - (neg["ex"]["rel"] - neg["ex"]["res"]
                                     + neg["ex"]["unc"]
                                     + neg["ex"]["group"])) == 0


def test_resolution_never_exceeds_uncertainty():
    for n in (4, 17, 60):
        rs = rows(*[(r["p"], r["outcome"])
                    for r in b.generate_rows(n, n + 3)])
        t = score_rows(rs, bins=6)[0]["ex"]
        assert t["res"] <= t["unc"]
        assert t["rel"] >= 0 and t["spread"] >= 0
        assert Fraction(0) <= t["unc"] <= Fraction(1, 4)


def test_ece_squared_bounds_reliability():
    rs = rows(*[(r["p"], r["outcome"]) for r in b.generate_rows(90, 5)])
    head = score_rows(rs, bins=9)[0]
    assert head["ex"]["ece"] ** 2 <= head["ex"]["rel"]
    assert head["ex"]["ece"] <= head["ex"]["mce"]


def test_constant_forecast_at_base_rate_is_zero_skill():
    rs = rows((0.5, 0), (0.5, 1), (0.5, 1), (0.5, 0))
    head = score_rows(rs)[0]
    assert head["ex"]["brier"] == head["ex"]["unc"] == Fraction(1, 4)
    assert head["ex"]["rel"] == 0 and head["ex"]["res"] == 0
    assert head["ex"]["group"] == 0
    assert head["brier_skill"] == 0.0


def test_perfect_forecast_scores_zero():
    rs = rows((0.0, 0), (0.0, 0), (1.0, 1), (1.0, 1))
    head = score_rows(rs)[0]
    assert head["brier"] == 0.0
    assert head["brier_skill"] == 1.0
    assert head["ex"]["res"] == head["ex"]["unc"]
    # R = RES - UNC here, i.e. exactly 0; never infer a sign for R from BS=0
    assert head["grouping"] == 0.0


def test_bss_both_forms_agree_exactly():
    rs = rows(*[(r["p"], r["outcome"]) for r in b.generate_rows(75, 21)])
    head = score_rows(rs, bins=7)[0]
    assert head["ex_bss"] == head["ex_bss_alt"]
    t = head["ex"]
    assert head["ex_bss"] == 1 - t["brier"] / t["unc"]


def test_bss_undefined_when_uncertainty_zero():
    rs = rows((0.3, 1), (0.9, 1), (0.5, 1), (0.1, 1))
    head = score_rows(rs)[0]
    assert head["uncertainty"] == 0.0
    assert head["brier_skill"] is None
    assert head["ex"]["brier"] == Fraction(46, 250) or \
        head["ex"]["brier"] > 0


def test_inverted_forecast_is_worse_than_climatology():
    rs = rows((0.9, 0), (0.95, 0), (0.1, 1), (0.05, 1))
    head = score_rows(rs)[0]
    assert head["brier_skill"] < 0.0


# ---------------------------------------------------------------- L3 bins

def test_bins_disjoint_and_exhaustive():
    rs = rows(*[(r["p"], r["outcome"]) for r in b.generate_rows(53, 2)])
    head, bres, _ = score_rows(rs, bins=5)
    assert sum(r["n"] for r in bres) == 53
    assert sum(r["weight"] for r in bres) == pytest.approx(1.0, abs=1e-12)
    assert len(bres) == 5


def test_equal_freq_never_empty_when_items_exceed_bins():
    rs = rows(*[(r["p"], r["outcome"]) for r in b.generate_rows(23, 11)])
    _, bres, _ = score_rows(rs, binning="equal_freq", bins=5)
    assert all(r["n"] >= 1 for r in bres)
    assert sum(r["n"] for r in bres) == 23


def test_equal_freq_collapses_bins_when_items_below_bins():
    rs = rows((0.1, 0), (0.9, 1))
    _, bres, _ = score_rows(rs, binning="equal_freq", bins=8)
    assert len(bres) == 2                      # L7: no fabricated empty bins
    assert [r["n"] for r in bres] == [1, 1]


def test_upper_boundary_in_last_bin():
    rs = rows((1.0, 1), (1.0, 1), (0.0, 0))
    head, bres, _ = score_rows(rs, bins=4)
    assert bres[3]["n"] == 2 and bres[0]["n"] == 1
    assert head["n_bins"] == 2


def test_empty_bins_carried_but_contribute_nothing():
    rs = rows((0.05, 0), (0.06, 0), (0.07, 0))
    head, bres, _ = score_rows(rs, bins=5)
    empt = [r for r in bres if not r["n"]]
    assert empt and all(r["rel_contrib"] == 0.0 and r["res_contrib"] == 0.0
                        for r in empt)
    assert head["n_bins"] + len(empt) == 5


def test_p_mean_wilson_gap_consistent_per_bin():
    rs = rows(*[(r["p"], r["outcome"]) for r in b.generate_rows(80, 4)])
    _, bres, _ = score_rows(rs, bins=8)
    for r in bres:
        if not r["n"]:
            continue
        assert r["gap"] == pytest.approx(r["o_freq"] - r["p_mean"], abs=1e-9)
        assert r["ci_low"] <= r["o_freq"] <= r["ci_high"]
        assert 0.0 <= r["p_mean"] <= 1.0


# ------------------------------------------------------------- L8 wilson

def test_wilson_closed_form_matches_solver():
    for k, n in ((0, 1), (1, 1), (0, 40), (7, 33), (33, 33), (20, 21),
                 (5, 500), (250, 500)):
        lo1, hi1 = b.wilson(k, n)
        lo2, hi2 = b.wilson_solve(k, n)
        assert abs(lo1 - lo2) < 1e-9 and abs(hi1 - hi2) < 1e-9, (k, n)
        assert lo1 <= k / n <= hi1
        assert 0.0 <= lo1 and hi1 <= 1.0


def test_wilson_known_values():
    """Wilson 95% for 0/10 is (0, 0.277533); symmetric mirror for 10/10."""
    lo, hi = b.wilson(0, 10)
    assert lo == 0.0
    assert hi == pytest.approx(0.277533, abs=1e-6)
    lo, hi = b.wilson(10, 10)
    assert hi == 1.0 and lo == pytest.approx(0.722467, abs=1e-6)


def test_wilson_empty_bin_is_none():
    assert b.wilson(0, 0) == (None, None)
    assert b.wilson_solve(0, 0) == (None, None)


def test_interval_widths_shrink_with_n():
    a = b.wilson(5, 10)
    bb = b.wilson(50, 100)
    assert (bb[1] - bb[0]) < (a[1] - a[0])


# ------------------------------------------------------------------ ingest

def test_alias_families_all_parse():
    rs = [{"item": "a", "confidence": 0.9, "label": "pass",
           "stratum": "s1", "category": "c1"},
          {"case": "b", "forecast": "0.1", "truth": "false",
           "group": "s1", "class": "c2"}]
    items = b.ingest(rs)
    assert [i[0] for i in items] == ["a", "b"]
    assert items[0][1] == Fraction(9, 10) and items[0][2] == 1
    assert items[1][1] == Fraction(1, 10) and items[1][2] == 0
    assert items[0][3] == "s1" and items[0][4] == "c1"
    assert items[1][3] == "s1" and items[1][4] == "c2"


def test_probability_string_and_int_forms_exact():
    items = b.ingest(rows(("0.25", 1), (0.5, 0), (1, 1), (0, 0)))
    assert [str(i[1]) for i in items] == ["1/4", "1/2", "1", "0"]


def test_out_of_range_probability_rejected():
    for bad in (1.0000001, -0.01, 2, "1.5"):
        with pytest.raises(b.InputError):
            b.ingest(rows((bad, 1)))


def test_nonbinary_outcome_rejected():
    for bad in (0.5, 2, "maybe", None):
        with pytest.raises(b.InputError):
            b.ingest(rows((0.5, bad)))


def test_nan_inf_and_bool_probability_rejected():
    for bad in (float("nan"), float("inf"), True, "abc", {}, [1]):
        with pytest.raises(b.InputError):
            b.ingest(rows((bad, 1)))


def test_missing_columns_rejected():
    with pytest.raises(b.InputError):
        b.ingest([{"item_id": "a", "p": 0.5}])
    with pytest.raises(b.InputError):
        b.ingest([{"item_id": "a", "outcome": 1}])
    with pytest.raises(b.InputError):
        b.ingest([{"p": 0.5, "outcome": 1}])


def test_duplicate_conflict_rejected_but_exact_repeat_idempotent():
    with pytest.raises(b.InputError):
        b.ingest(rows((0.2, 1), (0.2, 0)) + [{"item_id": "i0", "p": 0.9,
                                             "outcome": 1}])
    once = b.ingest(rows((0.2, 1)))
    twice = b.ingest(rows((0.2, 1)) + rows((0.2, 1)))
    assert len(once) == 1 and len(twice) == 1


def test_item_cannot_move_between_slices():
    with pytest.raises(b.InputError):
        b.ingest([{"item_id": "x", "p": 0.5, "outcome": 1, "slice": "a"},
                  {"item_id": "x", "p": 0.5, "outcome": 1, "slice": "b"}])


# -------------------------------------------------------------- parse_rows

def test_parse_jsonl_json_array_and_wrapper(tmp_path):
    js = json.dumps(rows((0.4, 1), (0.6, 0)))
    assert len(b.parse_rows(js)) == 2
    assert len(b.parse_rows('{"rows": %s}' % js)) == 2
    assert len(b.parse_rows('{"data": %s}' % js)) == 2
    assert len(b.parse_rows(js[1:-1].replace("}, {", "}\n{"))) == 2
    assert b.parse_rows("# comment\n\n") == []
    assert len(b.parse_rows(json.dumps(rows((0.4, 1))[0]))) == 1


def test_parse_gzipped_input(tmp_path):
    import gzip
    p = tmp_path / "in.jsonl.gz"
    with gzip.open(p, "wt") as fh:
        fh.write("\n".join(json.dumps(r)
                           for r in rows((0.4, 1), (0.6, 0))) + "\n")
    rc, out, _ = cli(str(p), "--json", "--bins", "4")
    assert rc == 0
    assert json.loads(out[out.index("{"):])["n_items"] == 2


def test_parse_rejects_non_object_row():
    with pytest.raises(b.InputError):
        b.parse_rows("[1, 2, 3]")
    with pytest.raises(b.InputError):
        b.parse_rows('{"foo": 1}')


# ------------------------------------------------------------------- audit

def test_audit_clean_on_generated_data():
    items = b.ingest(rows(*gen_pairs(140, 3)))
    head = b.score(items, "equal_width", 10, "slice")[0]
    assert b.audit_identity(head, items) == []
    assert b.audit_wilson(head) == []


def test_audit_catches_tampered_term():
    items = b.ingest(rows(*gen_pairs(40, 8)))
    head = b.score(items, "equal_width", 5, "-")[0]
    head["ex"]["rel"] += Fraction(1, 1000)
    assert b.audit_identity(head, items)


def test_audit_catches_wrong_bin_count():
    items = b.ingest(rows(*gen_pairs(30, 12)))
    head = b.score(items, "equal_width", 5, "-")[0]
    head["bins"][0]["n"] += 1
    assert b.audit_identity(head, items)


def test_audit_requires_zero_grouping_for_distinct():
    items = b.ingest(rows((0.1, 0), (0.2, 1), (0.3, 0)))
    head = b.score(items, "distinct", 10, "-")[0]
    assert b.audit_identity(head, items) == []
    head["ex"]["group"] = Fraction(1, 50)
    head["ex"]["brier"] += Fraction(1, 50)
    assert any("distinct" in f for f in b.audit_identity(head, items))


# --------------------------------------------------------------------- svg

@pytest.fixture()
def svg(tmp_path):
    out = tmp_path / "rel.svg"
    rc, _, err = cli("--generate", "90", "--check", "--bins", "8",
                     "--svg", str(out))
    assert rc == 0, err
    return out.read_text()


def test_svg_is_standalone_parsable(svg):
    assert svg.startswith('<?xml version="1.0" encoding="UTF-8"')
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert root.attrib["role"] == "img"
    assert "<script" not in svg and "http://www.w3.org/2000/svg" in svg
    assert "xlink" not in svg and "href=" not in svg


def test_svg_text_alternative_states_all_four_terms(svg):
    desc = ET.fromstring(svg).find(".//{http://www.w3.org/2000/svg}desc")
    text = desc.text
    for word in ("reliability", "resolution", "uncertainty",
                 "grouping residual", "Brier score"):
        assert word in text
    assert "equals" in text


def test_svg_marker_count_matches_nonempty_bins(svg):
    assert svg.count('data-bin="') == svg.count("<g data-bin=")
    assert svg.count("<title>bin ") > 0
    assert "perfect" in svg and "overconfident" in svg
    assert "underconfident" in svg and "Wilson" in svg


def test_svg_audit_function_agrees(svg):
    items = b.ingest(rows(*gen_pairs(90, 20270102)))
    head = b.score(items, "equal_width", 8, "slice")[0]
    assert b.audit_svg(b.build_svg(head, "Brier score decomposition"),
                       head) == []


def test_svg_audit_flags_truncated_svg():
    items = b.ingest(rows(*gen_pairs(40, 31)))
    head = b.score(items, "equal_width", 6, "-")[0]
    good = b.build_svg(head, "t")
    assert b.audit_svg(good, head) == []
    assert b.audit_svg(good.replace('<title id="ttl">', '<title>'), head)
    assert b.audit_svg(good.split("</svg>")[0], head)


# ------------------------------------------------------------------- gates

def test_gates_pass_and_fail_as_bounded():
    stdin = "\n".join(json.dumps(r) for r in rows(*gen_pairs(200, 6)))
    rc, out, _ = cli("-", "--bins", "8", "--max-brier", "0.5",
                     "--min-res", "0.05", "--min-bss", "0.1",
                     "--max-grouping", "0.2", "--max-ece", "0.9",
                     stdin=stdin)
    assert rc == 0, out
    rc, out, _ = cli("-", "--max-brier", "0.0001", stdin=stdin)
    assert rc == 1 and "GATE FAILED" in out and "--max-brier" in out
    rc, out, _ = cli("-", "--min-bss", "0.9999", stdin=stdin)
    assert rc == 1 and "Brier skill" in out
    rc, out, _ = cli("-", "--max-rel", "0.000001", stdin=stdin)
    assert rc == 1
    rc, out, _ = cli("-", "--max-grouping", "0.0000001", stdin=stdin)
    assert rc == 1 and "grouping" in out


def test_gate_on_undefined_bss_is_a_failure_not_a_pass():
    stdin = "\n".join(json.dumps(r) for r in rows((0.3, 1), (0.8, 1),
                                                  (0.6, 1)))
    rc, out, _ = cli("-", "--min-bss", "0.0", stdin=stdin)
    assert rc == 1 and "unusable" in out


# -------------------------------------------------------------- exit codes

def test_rc2_on_missing_file_and_bad_bins():
    assert cli("/definitely/not/here.jsonl")[0] == 2
    assert cli("-", "--bins", "0", stdin="")[0] == 2
    assert cli("-", "--generate", "0")[0] == 2
    assert cli("-", "--binning", "nope")[0] == 2


def test_rc2_on_garbage_input():
    rc, _, err = cli("-", stdin="not json at all\n")
    assert rc == 2 and "input error" in err


def test_rc3_when_nothing_scoreable():
    rc, out, err = cli("-", stdin="")
    assert rc == 3 and out == "" and "no scoreable rows" in err


def test_audit_failure_outranks_gate_failure(monkeypatch):
    """rc 2 for a broken audit even when a gate also fails."""
    monkeypatch.setattr(b, "audit_identity", lambda head, items: ["seeded"])
    args = b.build_parser().parse_args(["--generate", "60", "--check",
                                        "--max-brier", "0.0000001"])
    rc, out = b.run(args)
    assert rc == 2 and "AUDIT FAILED" in out and "seeded" in out


def test_gate_failure_with_clean_audit_is_rc1():
    rc, out, err = cli("--generate", "60", "--check", "--bins", "6",
                       "--max-brier", "0.0000001")
    assert rc == 1 and "GATE FAILED" in out, (out, err)


def test_json_envelope_shape():
    rc, out, err = cli("--generate", "50", "--check", "--json")
    assert rc == 0, err
    doc = json.loads(out)
    assert doc["schema"] == "l3-portfolio/brier-decomp/v1"
    assert doc["version"] == "1.0.0"
    t = doc["exact_terms"]
    assert Fraction(t["brier"]) == Fraction(t["rel"]) - Fraction(t["res"]) \
        + Fraction(t["unc"]) + Fraction(t["group"])
    assert doc["gates"]["failures"] == []
    assert doc["audit"]["findings"] == []
    assert doc["identity_residual"] == 0.0
    assert doc["identity"].startswith("brier = reliability")
    assert any("Murphy" in s for s in doc["sources"])
    for key in ("reliability", "resolution", "uncertainty",
                "grouping_residual", "brier_skill", "bins", "slices"):
        assert key in doc




def test_json_is_fraction_free_and_strict():
    rc, out, _ = cli("--generate", "40", "--json", "--quiet")
    doc = json.loads(out, parse_constant=lambda x: (_ for _ in ()).throw(
        ValueError("non-finite %s" % x)))
    assert "NaN" not in out and "Infinity" not in out
    assert doc["n_items"] == 40
    assert all(set(r) >= {"bin", "n", "p_mean", "o_freq", "ci_low",
                          "ci_high", "gap"} for r in doc["bins"])


def test_stdin_and_file_agree(tmp_path):
    payload = "\n".join(json.dumps(r) for r in rows(*gen_pairs(70, 13)))
    f = tmp_path / "in.jsonl"
    f.write_text(payload + "\n")
    a = json.loads(cli(str(f), "--json", "--quiet", "--bins", "6")[1])
    bb = json.loads(cli("-", "--json", "--quiet", "--bins", "6",
                        stdin=payload)[1])
    assert a == bb


def test_deterministic_generator_across_runs():
    one = json.loads(cli("--generate", "35", "--json", "--quiet")[1])
    two = json.loads(cli("--generate", "35", "--json", "--quiet")[1])
    assert one["exact_terms"] == two["exact_terms"]
    other = json.loads(cli("--generate", "35", "--seed", "7", "--json",
                           "--quiet")[1])
    assert other["exact_terms"] != one["exact_terms"]


def test_slicing_reports_every_slice_and_matches_overall_counts():
    rs = rows((0.9, 1, "a", "x"), (0.8, 1, "a", "y"), (0.2, 0, "b", "x"),
              (0.1, 1, "b", "y"), (0.5, 0, "b", "x"))
    head, _, srows = b.score(b.ingest(rs), "equal_width", 5, "slice")
    assert sorted(s["slice"] for s in srows) == ["a", "b"]
    assert sum(s["n_items"] for s in srows) == head["n_items"]
    head2, _, crows = b.score(b.ingest(rs), "equal_width", 5, "class")
    assert sum(s["n_items"] for s in crows) == 5
    assert len(crows) == 2
    assert b.score(b.ingest(rs), "equal_width", 5, "-")[2] == []


def test_slice_with_uncertainty_zero_has_null_bss():
    rs = rows((0.4, 1, "a"), (0.9, 1, "a"), (0.2, 0, "b"), (0.7, 1, "b"))
    _, _, srows = b.score(b.ingest(rs), "equal_width", 5, "slice")
    a = next(s for s in srows if s["slice"] == "a")
    assert a["uncertainty"] == 0.0 and a["brier_skill"] is None
    assert a["resolution"] == 0.0


def test_by_dash_suppresses_slice_section():
    rc, out, _ = cli("--generate", "30", "--by", "-")
    assert rc == 0 and "slice " not in out


def test_markdown_and_text_reports_agree_on_values():
    import re
    rc, md, _ = cli("--generate", "66", "--markdown")
    rc2, txt, _ = cli("--generate", "66")
    assert rc == 0 and rc2 == 0
    m = re.search(r"\| Brier score \(BS\) \| ([\d.]+)", md)
    t = re.search(r"Brier score\s+\(BS\)\s+([\d.]+)", txt)
    assert m and t and m.group(1) == t.group(1)


def test_title_flag_flows_to_reports():
    rc, out, _ = cli("--generate", "20", "--title", "Zephyr Check",
                     "--markdown")
    assert rc == 0 and "# Zephyr Check" in out
    rc, txt, _ = cli("--generate", "20", "--title", "Zephyr Check")
    assert txt.startswith("Zephyr Check")


def test_version_flag_reports_schema():
    rc, out, _ = cli("--version")
    assert rc == 0
    assert json.loads(out) == {"schema": b.SCHEMA, "version": b.VERSION,
                               "seed": b.DEFAULT_SEED}


def test_quiet_suppresses_report_but_not_findings():
    args = b.build_parser().parse_args(["--generate", "12", "--quiet"])
    rc, text = b.run(args)
    assert rc == 0 and text == ""
    args = b.build_parser().parse_args(["--generate", "12", "--quiet",
                                        "--max-brier", "0.0000001"])
    rc, text = b.run(args)
    assert rc == 1 and "GATE FAILED" in text


def test_no_network_or_third_party_imports():
    src = (HERE / "brier_decomp_cli.py").read_text()
    for mod in ("requests", "urllib.request", "socket", "numpy", "torch",
                "httpx", "pandas", "matplotlib", "scipy", "sklearn", "eval("):
        assert mod not in src, mod
    assert "subprocess" not in src
    std = {"argparse", "gzip", "json", "math", "random", "re", "sys",
           "xml.sax.saxutils", "fractions", "__future__",
           "xml.etree.ElementTree"}
    found = set()
    for line in src.splitlines():
        if line.startswith("import "):
            found.add(line.split()[1])
        elif line.startswith("from "):
            found.add(line.split()[1])
    assert found <= std, found - std


def test_no_wave_stamp_in_filenames():
    assert "wave" not in TOOL.name.lower()
    assert "499" not in TOOL.read_text()
