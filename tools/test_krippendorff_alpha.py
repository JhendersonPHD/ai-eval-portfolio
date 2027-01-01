"""Krippendorff's alpha CLI: pins, invariants, CLI contract.

Numbers are pinned against the Krippendorff (2004) / Wikipedia worked example
(3 coders x 15 units, 4 values, '*' = missing): nominal alpha = 0.691,
ordinal = 0.807, interval = 0.811, Do = 0.23077, De = 0.74769, n = 26
pairable values in 12 multiply-coded units; units 1, 2, 14 unpairable.
Recomputed exactly with Fraction before pinning (2026-12-31).
"""
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import krippendorff_alpha as KA  # noqa: E402

TOOL = str(Path(__file__).resolve().parent / "krippendorff_alpha.py")

# Wikipedia/Krippendorff table: '*' -> None (unit 2 and 14 have no
# information; unit 1 is coded once only).
WIKI = {
    "1": {"A": None, "B": "1", "C": None},
    "2": {"A": None, "B": None, "C": None},
    "3": {"A": None, "B": "2", "C": "2"},
    "4": {"A": None, "B": "1", "C": "1"},
    "5": {"A": None, "B": "3", "C": "3"},
    "6": {"A": "3", "B": "3", "C": "4"},
    "7": {"A": "4", "B": "4", "C": "4"},
    "8": {"A": "1", "B": "3", "C": None},
    "9": {"A": "2", "B": None, "C": "2"},
    "10": {"A": "1", "B": None, "C": "1"},
    "11": {"A": "1", "B": None, "C": "1"},
    "12": {"A": "3", "B": None, "C": "3"},
    "13": {"A": "3", "B": None, "C": "3"},
    "14": {"A": None, "B": None, "C": None},
    "15": {"A": "3", "B": None, "C": "4"},
}
CONF95 = Fraction(95, 100)


def wiki_rows():
    return [{"item_id": u, "rater": r, "label": lab}
            for u, coders in WIKI.items() for r, lab in coders.items()]


def write_rows(tmp_path, rows, name="data.jsonl"):
    p = tmp_path / name
    p.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    return str(p)


def model(rows=None, metric="nominal", order=None, bootstrap=0, seed=7,
          loo=False):
    items = KA.parse_records(json.dumps(rows if rows is not None else wiki_rows()))
    return KA.model_for(items, metric, order, bootstrap, seed, CONF95, loo)


# ---------------------------------------------------------------- pinned math


def test_wikipedia_nominal_pins():
    m = model()
    assert m["alpha"] == pytest.approx(0.691, abs=5e-4)
    assert m["do"] == pytest.approx(0.23077, abs=5e-5)
    assert m["de"] == pytest.approx(0.74769, abs=5e-5)
    assert m["band"] == "Tentative"


def test_wikipedia_ordinal_and_interval_pins():
    o = model(metric="ordinal")
    i = model(metric="interval")
    assert o["alpha"] == pytest.approx(0.807, abs=5e-4)
    assert i["alpha"] == pytest.approx(0.811, abs=5e-4)
    assert o["band"] == i["band"] == "Reliable"


def test_wikipedia_bookkeeping():
    m = model()
    assert m["n_pairable"] == 26           # not m*N = 45  (L2)
    assert m["units_pairable"] == 12       # not N = 15
    assert m["units_unpairable"] == 3
    assert set(m["unpairable_units"]) == {"1", "2", "14"}
    assert m["values_missing"] == 18       # 45 cells - 27 non-missing
    assert m["marginals"] == {"1": 7.0, "2": 4.0, "3": 10.0, "4": 5.0}
    assert m["m_min"] == 2 and m["m_max"] == 3


def test_coincidence_matches_published_matrix():
    m = model()
    # published matrix: o11=6, o22=4, o33=7, o44=3, o13=o31=1, o34=o43=2;
    # row sums 7/4/10/5 are the marginals.
    o, v = m["coincidence"], m["values"]
    idx = {val: k for k, val in enumerate(v)}
    assert o[idx["1"]][idx["1"]] == 6
    assert o[idx["2"]][idx["2"]] == 4
    assert o[idx["3"]][idx["3"]] == 7
    assert o[idx["4"]][idx["4"]] == 3
    assert o[idx["1"]][idx["3"]] == o[idx["3"]][idx["1"]] == 1
    assert o[idx["3"]][idx["4"]] == o[idx["4"]][idx["3"]] == 2


def test_brute_force_path_agrees():
    """L12: pair-enumeration path reproduces matrix alpha and Do exactly."""
    items = KA.parse_records(json.dumps(wiki_rows()))
    b = KA.brute_force(items, "nominal", None)
    m = model()
    assert b["alpha"] == m["exact"]["alpha"] == Fraction(56, 81)
    assert b["do"] == m["exact"]["do"]
    assert b["de"] == m["exact"]["de"]


# ---------------------------------------------------------------- edges


def test_perfect_agreement_is_one():
    rows = [{"item_id": "a", "rater": "1", "label": "x"},
            {"item_id": "a", "rater": "2", "label": "x"},
            {"item_id": "b", "rater": "1", "label": "y"},
            {"item_id": "b", "rater": "2", "label": "y"}]
    m = model(rows)
    assert m["alpha"] == pytest.approx(1.0)
    assert m["band"] == "Reliable"


def test_single_value_alpha_undefined_with_reason():
    rows = [{"item_id": u, "rater": r, "label": "a"}
            for u in ("x", "y") for r in ("1", "2")]
    m = model(rows)
    assert m["alpha"] is None
    assert "undefined rather than perfect" in m["reason"]
    assert m["band"] == "Undefined"


def test_negative_alpha_band():
    rows = [{"item_id": "a", "rater": "1", "label": "x"},
            {"item_id": "a", "rater": "2", "label": "y"},
            {"item_id": "b", "rater": "1", "label": "x"},
            {"item_id": "b", "rater": "2", "label": "y"},
            {"item_id": "c", "rater": "1", "label": "y"},
            {"item_id": "c", "rater": "2", "label": "x"},
            {"item_id": "d", "rater": "1", "label": "y"},
            {"item_id": "d", "rater": "2", "label": "x"}]
    m = model(rows)
    assert m["alpha"] == pytest.approx(-0.75)
    assert m["band"] == "Worse than chance"


def test_fleiss_congruence_equals_alpha_on_complete_m2():
    """L11: uniform m=2 -> (kappa_F - p_e)/(1 - p_e) == alpha (no missing)."""
    rows = [{"item_id": "a", "rater": "1", "label": "x"},
            {"item_id": "a", "rater": "2", "label": "x"},
            {"item_id": "b", "rater": "1", "label": "x"},
            {"item_id": "b", "rater": "2", "label": "y"},
            {"item_id": "c", "rater": "1", "label": "y"},
            {"item_id": "c", "rater": "2", "label": "y"},
            {"item_id": "d", "rater": "1", "label": "x"},
            {"item_id": "d", "rater": "2", "label": "x"},
            {"item_id": "e", "rater": "1", "label": "y"},
            {"item_id": "e", "rater": "2", "label": "x"}]
    m = model(rows)
    assert m["congruence"] is not None
    assert m["congruence"]["alpha"] == pytest.approx(m["alpha"], abs=1e-5)
    assert m["alpha"] == pytest.approx(0.25)


def test_shares_sum_to_one_where_disagreement_exists():
    m = model()
    assert sum(r["share"] for r in m["per_unit"]) == pytest.approx(1.0,
                                                                   abs=1e-4)
    assert sum(r["share"] for r in m["per_value"]) == pytest.approx(1.0,
                                                                    abs=1e-4)
    # units 6, 8, 15 each carry 2 of the 6 disagreement mass
    worst = {r["unit"]: r["share"] for r in m["per_unit"]}
    assert worst["6"] == pytest.approx(1 / 3)
    assert worst["8"] == pytest.approx(1 / 3)
    assert worst["15"] == pytest.approx(1 / 3)


# ---------------------------------------------------------------- input law


def test_duplicate_pair_is_input_error():
    rows = [{"item_id": "a", "rater": "1", "label": "x"},
            {"item_id": "a", "rater": "1", "label": "y"}]
    with pytest.raises(KA.InputError, match="duplicate"):
        KA.parse_records(json.dumps(rows))


def test_boolean_label_rejected():
    rows = [{"item_id": "a", "rater": "1", "label": True},
            {"item_id": "a", "rater": "2", "label": False}]
    with pytest.raises(KA.InputError, match="boolean"):
        KA.parse_records(json.dumps(rows))


def test_null_marker_label_becomes_missing():
    rows = [{"item_id": "a", "rater": "1", "label": "x"},
            {"item_id": "a", "rater": "2", "label": None},
            {"item_id": "b", "rater": "1", "label": "x"},
            {"item_id": "b", "rater": "2", "label": "x"}]
    items = KA.parse_records(json.dumps(rows))
    assert items["a"]["2"] is None


def test_vocab_filter_drops_out_of_vocabulary():
    rows = [{"item_id": "a", "rater": "1", "label": "ok"},
            {"item_id": "a", "rater": "2", "label": "weird"},
            {"item_id": "b", "rater": "1", "label": "ok"},
            {"item_id": "b", "rater": "2", "label": "ok"}]
    items = KA.parse_records(json.dumps(rows), values=["ok"])
    m = KA.model_for(items, "nominal", None, 0, 7, CONF95, False)
    assert m["units_pairable"] == 1
    assert m["units_unpairable"] == 1
    assert m["alpha"] is None            # one value left -> undefined


def test_empty_input_is_empty_data():
    with pytest.raises(KA.EmptyData):
        KA.parse_records("[]")
    rows = [{"item_id": "a", "rater": "1", "label": "x"}]
    with pytest.raises(KA.EmptyData):
        model(rows)                       # single value, nothing pairable


def test_missing_key_is_input_error():
    rows = [{"unit": "a", "rater": "1", "label": "x"},
            {"unit": "a", "rater": "2", "label": "x"}]
    with pytest.raises(KA.InputError, match="no item key"):
        KA.parse_records(json.dumps(rows))
    items = KA.parse_records(json.dumps(rows), item_key="unit")
    assert "a" in items


# ---------------------------------------------------------------- metrics


def test_ordinal_refuses_non_numeric_without_order():
    rows = [{"item_id": "a", "rater": "1", "label": "low"},
            {"item_id": "a", "rater": "2", "label": "mid"},
            {"item_id": "b", "rater": "1", "label": "mid"},
            {"item_id": "b", "rater": "2", "label": "hi"}]
    with pytest.raises(KA.InputError, match="needs a total order"):
        model(rows, metric="ordinal")


def test_ordinal_order_must_cover_values():
    rows = [{"item_id": "a", "rater": "1", "label": "low"},
            {"item_id": "a", "rater": "2", "label": "mid"},
            {"item_id": "b", "rater": "1", "label": "mid"},
            {"item_id": "b", "rater": "2", "label": "hi"}]
    with pytest.raises(KA.InputError, match="does not cover"):
        model(rows, metric="ordinal", order=["low", "mid"])
    m = model(rows, metric="ordinal", order=["low", "mid", "hi"])
    assert m["alpha"] is not None
    assert m["order_source"] == "explicit"


def test_interval_requires_numbers():
    rows = [{"item_id": "a", "rater": "1", "label": "x"},
            {"item_id": "a", "rater": "2", "label": "y"}]
    with pytest.raises(KA.InputError, match="numeric"):
        model(rows, metric="interval")


def test_ratio_rejects_zero_sum_pair():
    rows = [{"item_id": "a", "rater": "1", "label": 1},
            {"item_id": "a", "rater": "2", "label": -1},
            {"item_id": "b", "rater": "1", "label": 2},
            {"item_id": "b", "rater": "2", "label": 4}]
    with pytest.raises(KA.InputError, match="sum is 0"):
        model(rows, metric="ratio")
    m = model(rows, metric="interval")    # interval is fine here
    assert m["alpha"] is not None


def test_cross_metric_view_present():
    m = model()
    assert set(m["all_metrics"]) == {"ordinal", "interval", "ratio"}
    assert m["all_metrics"]["interval"]["alpha"] == pytest.approx(0.811,
                                                                  abs=5e-4)


# ---------------------------------------------------------------- bootstrap


def test_bootstrap_determinism_and_containment():
    m1 = model(bootstrap=400, seed=3)
    m2 = model(bootstrap=400, seed=3)
    assert m1["bootstrap"] == m2["bootstrap"]
    m3 = model(bootstrap=400, seed=11)
    assert m3["bootstrap"] != m1["bootstrap"]
    b = m1["bootstrap"]
    assert b["usable"] + b["degenerate"] == b["iterations"]
    if b["ci_low"] is not None:
        assert b["ci_low"] <= m1["alpha"] <= b["ci_high"]   # L10


def test_bootstrap_small_sample_degrades_loudly():
    rows = [{"item_id": u, "rater": r, "label": "x"}
            for u in ("a", "b") for r in ("1", "2")]
    m = model(rows, bootstrap=200)
    b = m["bootstrap"]
    assert b["ci_low"] is None and b["reason"]     # L10: nudge, not silence
    assert b["usable"] == 0 and b["degenerate"] == b["iterations"]


def test_leave_one_out_contract():
    rows = [{"item_id": f"u{k}", "rater": r, "label": lab}
            for k in range(6)
            for r, lab in ((f"r{j}", "x" if j != (k % 3) else "y")
                           for j in range(3))]
    m = model(rows, loo=True)
    assert len(m["leave_one_rater_out"]) == 3
    for row in m["leave_one_rater_out"]:
        if row["alpha"] is None:
            assert row["reason"]
        else:
            assert row["delta"] == pytest.approx(row["alpha"] - m["alpha"],
                                                 abs=2e-4)


# ---------------------------------------------------------------- audit + svg


def test_audit_clean_on_wiki_and_generated():
    items = KA.parse_records(json.dumps(wiki_rows()))
    m = model(bootstrap=300)
    assert KA.audit_model(m, items, None) == []
    raw = KA.generate_fixture(30, 3, 3, 0.2, 0.1, 5)
    gen_items = KA.parse_records(raw)
    gm = KA.model_for(gen_items, "nominal", None, 0, 7, CONF95, True)
    assert KA.audit_model(gm, gen_items, None) == []


def test_audit_detects_mutation():
    items = KA.parse_records(json.dumps(wiki_rows()))
    m = model()
    m["alpha"] = 0.99                       # lie about the number
    issues = KA.audit_model(m, items, None)
    assert any("drifted (L6)" in i for i in issues)


def test_generate_fixture_deterministic():
    a = KA.generate_fixture(20, 3, 3, 0.25, 0.1, 9)
    b = KA.generate_fixture(20, 3, 3, 0.25, 0.1, 9)
    assert a == b
    rows = json.loads("[" + ",".join(l for l in a.strip().split("\n")) + "]")
    labs = {r["label"] for r in rows}
    assert len(labs - {None}) <= 3
    assert None in labs                            # missing-rate respected


def test_svg_renders_and_audits_clean(tmp_path):
    m = model()
    svg = KA.make_svg(m, "test card")
    out = tmp_path / "card.svg"
    out.write_text(svg, encoding="utf-8")
    assert KA.audit_svg(svg, m) == []
    # undefined-alpha variant stays explainable
    rows = [{"item_id": u, "rater": r, "label": "a"}
            for u in ("x", "y") for r in ("1", "2")]
    flat = model(rows)
    assert KA.audit_svg(KA.make_svg(flat, "flat"), flat) == []


def test_svg_geometry_no_spill():
    m = model()
    svg = KA.make_svg(m, "t")
    root = __import__("xml.etree.ElementTree", fromlist=["ET"]).fromstring(svg)
    w, h = float(root.get("width")), float(root.get("height"))
    for el in root.findall(".//{*}rect"):
        assert float(el.get("x")) >= 0
        assert float(el.get("y")) >= 0
        assert float(el.get("x")) + float(el.get("width")) <= w + 0.5
        assert float(el.get("y")) + float(el.get("height")) <= h + 0.5


# ---------------------------------------------------------------- CLI


def run_cli(*args, stdin=None):
    return subprocess.run([sys.executable, TOOL, *args], input=stdin,
                          capture_output=True, text=True, timeout=120)


def test_cli_rc_matrix(tmp_path):
    p = write_rows(tmp_path, wiki_rows())
    r = run_cli(p, "--check", "--quiet")
    assert r.returncode == 0, r.stderr
    r = run_cli(p, "--min-alpha", "0.9")
    assert r.returncode == 1 and "min_alpha" in r.stdout
    lp = write_rows(tmp_path, [
        {"item_id": "a", "rater": "1", "label": "low"},
        {"item_id": "a", "rater": "2", "label": "mid"},
        {"item_id": "b", "rater": "1", "label": "mid"},
        {"item_id": "b", "rater": "2", "label": "hi"}], name="words.jsonl")
    r = run_cli(lp, "--metric", "ordinal")
    assert r.returncode == 2 and "total order" in r.stderr
    bad = tmp_path / "bad.jsonl"
    bad.write_text("not json\n", encoding="utf-8")
    r = run_cli(str(bad))
    assert r.returncode == 2 and "invalid json" in r.stderr
    empty = tmp_path / "empty.json"
    empty.write_text("[]", encoding="utf-8")
    r = run_cli(str(empty))
    assert r.returncode == 3
    r = run_cli(p, "--require-band", "Reliable")
    assert r.returncode == 1 and "gate:band" in r.stdout


def test_cli_stdin_and_flags(tmp_path):
    raw = json.dumps(wiki_rows())
    r = run_cli("-", "--bootstrap", "200", "--json",
                stdin=raw)
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["alpha"] == pytest.approx(0.691, abs=5e-4)
    assert d["bootstrap"]["iterations"] == 200
    assert "exact" not in d
    svg = tmp_path / "out.svg"
    r = run_cli("-", "--check", "--svg", str(svg), "--quiet", stdin=raw)
    assert r.returncode == 0, r.stdout + r.stderr
    assert svg.read_text().startswith("<svg")


def test_cli_markdown_and_leave_one_out(tmp_path):
    p = write_rows(tmp_path, wiki_rows())
    r = run_cli(p, "--markdown", "--leave-one-out")
    assert r.returncode == 0
    assert "## Krippendorff" in r.stdout
    assert "| value | n_c |" in r.stdout
    assert "12** pairable" in r.stdout


def test_cli_gzip(tmp_path):
    import gzip
    src = tmp_path / "data.jsonl.gz"
    with gzip.open(src, "wt", encoding="utf-8") as fh:
        fh.write("\n".join(json.dumps(r_) for r_ in wiki_rows()))
    r = run_cli(str(src), "--check", "--quiet")
    assert r.returncode == 0, r.stderr


def test_cli_generate_then_measure_roundtrip(tmp_path):
    r = run_cli("--generate", "25", "--raters", "3", "--disagree-rate", "0.2",
                "--seed", "4")
    assert r.returncode == 0
    p = tmp_path / "gen.jsonl"
    p.write_text(r.stdout, encoding="utf-8")
    r2 = run_cli(str(p), "--check", "--quiet")
    assert r2.returncode == 0, r2.stdout + r2.stderr
