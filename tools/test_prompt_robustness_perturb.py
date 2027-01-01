"""Tests for tools/prompt_robustness_perturb.py — normalisation-ladder pins,
an independent solve of the Wilson bounds, ingest alias/conflict handling,
scored-aggregate pins, the CLI exit-code matrix and both audit paths.

Stdlib only. Every pinned constant is derived independently of the module:
the Wilson cross-check re-solves the score-test quadratic from exact
Fraction coefficients, and the score()/CLI expectations were written out by
hand from the fixture documented inline below (fixture legend: gold is
"alpha beta"; each variant is exactly one rung of the ladder, so the flip
kind of every comparison is knowable by inspection, never by calling
norm_level()).
"""

import argparse
import gzip
import io
import json
import math
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from xml.etree import ElementTree

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import prompt_robustness_perturb as P  # noqa: E402

TOOL = str(HERE / "prompt_robustness_perturb.py")


def cli(*args, stdin=None):
    return subprocess.run([sys.executable, TOOL, *args], input=stdin,
                          capture_output=True, text=True)


# ----------------------------------------------------------------- ladder

def test_norm_level_chain_is_prefix_monotone():
    """Rung k is rung k-1 plus one step, and every rung is idempotent: a
    comparison can never un-agree as the ladder deepens."""
    s = "  Hello,   WORLD!!  "
    chain = ["  Hello,   WORLD!!  ", "Hello, WORLD!!", "hello, world!!",
             "hello world"]
    assert [P.norm_level(s, k) for k in range(4)] == chain
    for k in range(4):
        assert P.norm_level(P.norm_level(s, k), 4) == chain[3]
        assert P.norm_level(chain[k], k) == chain[k]
    assert P.step_ws(s) == "Hello, WORLD!!"
    assert P.step_case("Hello, WORLD!!") == "hello, world!!"
    assert P.step_punct("hello, world!!") == "hello world"


def test_agree_level_pins_per_rung():
    """Hand-written rung expectations (see fixture legend above)."""
    cases = [
        ("alpha beta", "alpha beta", 0),       # identical -> level 0
        ("alpha  beta", "alpha beta", 1),      # whitespace only
        ("\talpha beta \n", "alpha beta", 1),
        ("ALPHA BETA", "alpha beta", 2),       # case only
        ("Alpha Beta", "alpha beta", 2),
        ("alpha beta!!", "alpha beta", 3),     # punctuation only
        ("alpha . beta", "alpha beta", 3),
        ("alpha beta", "gamma beta", 4),       # word differs -> semantic
        ("alpha", "alpha beta", 4),            # token count differs
    ]
    for a, b, want in cases:
        assert P.agree_level(a, b) == want, (a, b, want)


def test_agree_level_symmetric_and_reflexive():
    sample = ("alpha beta", "A.B", "  x  y ", "z", "")
    for a in sample:
        assert P.agree_level(a, a) == 0
        for b in sample:
            assert P.agree_level(a, b) == P.agree_level(b, a), (a, b)


def test_scan_path_matches_ladder_path():
    """The independent char-scan must reproduce agree_level on adversarial
    strings, including underscores (kept by both paths) and NBSP."""
    sample = ["alpha beta", "ALPHA BETA", "alpha  beta", "alpha\tbeta",
              "alpha beta!", "alpha .beta", "alpha, beta.", "a_b c",
              "a b_c", "gamma beta", "", "  ", "...", "Alpha   Beta!!",
              "alpha\u00a0beta", "beta alpha", "A_b!", "a__b"]
    for a in sample:
        for b in sample:
            assert P.agree_level_scan(a, b) == P.agree_level(a, b), (a, b)


def test_punctuation_rung_does_not_eat_underscores():
    """_PUNCT_RE is [^\\w\\s]+, so '_' survives to level 3 and 'a_b' is a
    semantic partner of 'ab' — pinned so the regex is never widened."""
    assert P.norm_level("a_b", 3) == "a_b"
    assert P.agree_level("a_b", "ab") == 4
    assert P.agree_level("a_b", "a_B") == 2


# ------------------------------------------------------------------ stats

def wilson_quadratic(k, n, z=P.Z95):
    """Independent derivation. The endpoints are the p solving
    n(p_hat - p)^2 = z^2 p(1-p), i.e.
    (n + z^2)p^2 - (2k + z^2)p + k^2/n = 0
    with a = n + z^2, b = -(2k + z^2), c = k^2/n. Built with exact Fraction
    coefficients; one float sqrt at the end."""
    zz = Fraction(z).limit_denominator(10 ** 12) ** 2
    a = Fraction(n) + zz
    b = -(2 * k + zz)
    c = Fraction(k * k, n)
    disc = float(b * b - 4 * a * c)
    sq = math.sqrt(disc)
    af, bf = float(a), float(b)
    return ((-bf - sq) / (2 * af), (-bf + sq) / (2 * af))


def test_wilson_matches_independent_quadratic_solve():
    for n in (1, 2, 5, 17, 40, 100, 333):
        for k in range(n + 1):
            lo, hi = P.wilson(k, n)
            qlo, qhi = wilson_quadratic(k, n)
            if k == 0:
                assert lo == 0.0
                qlo = 0.0
            if k == n:
                assert hi == 1.0
                qhi = 1.0
            assert abs(lo - qlo) < 1e-12, (k, n, lo, qlo)
            assert abs(hi - qhi) < 1e-12, (k, n, hi, qhi)
    assert P.wilson(0, 0) == (None, None)
    assert P.wilson(3, 0) == (None, None)


def test_wilson_pinned_against_scipy_values():
    """Bounds recorded from scipy.stats.binomtest(k, n).proportion_ci(
    method='wilson'): k=60/n=100 -> (0.5020025867910618, 0.6905987135675411)."""
    assert P.wilson(60, 100) == (0.5020025867910618, 0.6905987135675411)
    assert P.wilson(0, 100) == (0.0, 0.03699349820698568)
    assert P.wilson(100, 100) == (0.9630065017930143, 1.0)
    assert P.wilson(0, 1) == (0.0, 0.7934506856227626)
    assert P.wilson(1, 1) == (0.20654931437723745, 1.0)


def test_wilson_symmetry_and_coverage():
    """Wilson is exact-symmetric (upper(k,n) == 1 - lower(n-k,n)) and always
    brackets p_hat; the lower bound is monotone in k."""
    assert abs(P.wilson(30, 100)[1] - (1 - P.wilson(70, 100)[0])) < 1e-15
    for n in (3, 9, 50, 101):
        for k in range(n + 1):
            lo, hi = P.wilson(k, n)
            assert 0.0 <= lo <= k / n <= hi <= 1.0, (k, n)
    prev = -1.0
    for k in range(0, 60):
        lo, _ = P.wilson(k, 60)
        assert lo >= prev - 1e-15
        prev = lo


def test_wilson_solve_agrees_with_closed_form():
    """The --check audit path root-solves the score statistic; it must land on
    the closed form (this is what caught inverted bisection branches)."""
    for n in (1, 4, 30, 100, 1024):
        for k in range(n + 1):
            lo, hi = P.wilson(k, n)
            slo, shi = P.wilson_solve(k, n)
            assert abs(lo - slo) < 1e-9, (k, n, lo, slo)
            assert abs(hi - shi) < 1e-9, (k, n, hi, shi)
    assert P.wilson_solve(0, 0) == (None, None)
    assert P.wilson_solve(0, 50)[0] == 0.0
    assert P.wilson_solve(50, 50)[1] == 1.0


# ----------------------------------------------------------------- ingest

def test_parse_rows_accepts_every_input_shape():
    row = {"item_id": "a", "variant": "original", "answer": "x"}
    js = json.dumps(row)
    assert P.parse_rows("\n".join(["# comment", "", js, js])) == [row, row]
    assert P.parse_rows(f"[{js},{js}]") == [row, row]
    assert P.parse_rows(f'{{"rows": [{js}]}}') == [row]
    assert P.parse_rows(f'{{"data": [{js}]}}') == [row]
    assert P.parse_rows(js) == [row]                     # bare single row
    # JSONL whose FIRST line is a bare object must not be parsed as one doc
    assert P.parse_rows(js + "\n" + js + "\n#c\n") == [row, row]
    assert P.parse_rows("") == []
    assert P.parse_rows("# only a comment\n\n") == []


def test_parse_rows_rejects_malformed_documents():
    with pytest.raises(P.InputError):
        P.parse_rows('{"foo": 1}')                       # no row wrapper
    with pytest.raises(P.InputError):
        P.parse_rows("not json at all\n")
    with pytest.raises(P.InputError):
        P.parse_rows('["a"]')                            # row must be object
    with pytest.raises(P.InputError):
        P.parse_rows('{"item_id": "a", "variant": "v"\n')  # truncated JSON


def test_ingest_key_aliases_are_equivalent():
    variants = [("item", "perturbation", "prediction", "expected",
                 "category", "slice"),
                ("query_id", "attack", "response", "answer_key",
                 "perturb_class", "dimension"),
                ("prompt_id", "noise", "output", "reference", "class",
                 "slice")]
    for item_k, var_k, ans_k, gold_k, cls_k, sl_k in variants:
        rows = [{item_k: "i1", var_k: "upper_case", ans_k: "A B",
                 gold_k: "a b", cls_k: "case", sl_k: "easy"},
                {"id": "i1", "variant": "original", "answer": "a b"}]
        answers, golds, classes, slices = P.ingest(rows, {}, "slice")
        assert answers[("i1", "upper_case")] == "A B"
        assert answers[("i1", "original")] == "a b"
        assert golds["i1"] == "a b"
        assert classes["upper_case"] == "case"
        assert slices["i1"] == "easy"


def test_ingest_rejects_conflicts_and_unknown_classes():
    with pytest.raises(P.InputError):        # same (item, variant) differs
        P.ingest([{"item_id": "a", "variant": "v", "answer": "x"},
                  {"item_id": "a", "variant": "v", "answer": "y"}], {}, None)
    with pytest.raises(P.InputError):        # item carries two golds
        P.ingest([{"item_id": "a", "variant": "v", "answer": "x",
                   "gold": "p"},
                  {"item_id": "a", "variant": "w", "answer": "x",
                   "gold": "q"}], {}, None)
    with pytest.raises(P.InputError):        # unknown perturbation class
        P.ingest([{"item_id": "a", "variant": "v", "answer": "x",
                   "class": "grammar"}], {}, None)
    with pytest.raises(P.InputError):        # variant in two classes
        P.ingest([{"item_id": "a", "variant": "v", "answer": "x",
                   "class": "case"},
                  {"item_id": "a", "variant": "v", "answer": "x",
                   "class": "other"}], {}, None)
    with pytest.raises(P.InputError):        # item in two slices
        P.ingest([{"item_id": "a", "variant": "v", "answer": "x",
                   "slice": "easy"},
                  {"item_id": "a", "variant": "w", "answer": "x",
                   "slice": "hard"}], {}, "slice")
    with pytest.raises(P.InputError):        # no item id at all
        P.ingest([{"variant": "v", "answer": "x"}], {}, None)
    dup = [{"item_id": "a", "variant": "v", "answer": "x"}] * 3
    assert P.ingest(dup, {}, None)[0] == {("a", "v"): "x"}


def test_ingest_prefers_explicit_class_map_and_infers_rest():
    rows = [{"item_id": "a", "variant": "shuffle", "answer": "x"},
            {"item_id": "a", "variant": "upper_case", "answer": "x"},
            {"item_id": "a", "variant": "collapse_ws", "answer": "x"},
            {"item_id": "a", "variant": "add_commas", "answer": "x"},
            {"item_id": "a", "variant": "emoji_dash", "answer": "x"},
            {"item_id": "a", "variant": "typo_injection", "answer": "x"}]
    _, _, classes, _ = P.ingest(rows, {"shuffle": "other"}, "slice")
    assert classes["shuffle"] == "other"             # map beats inference
    assert classes["upper_case"] == "case"
    assert classes["collapse_ws"] == "whitespace"
    assert classes["add_commas"] == "punctuation"
    assert classes["emoji_dash"] == "punctuation"    # emoji/dash lexicon
    assert classes["typo_injection"] == "other"


def test_infer_class_lexicon():
    assert P.infer_class("LOWER_TITLE") == "case"
    assert P.infer_class("double_space") == "whitespace"
    assert P.infer_class("tab_indent") == "whitespace"
    assert P.infer_class("strip_punct") == "punctuation"
    assert P.infer_class("quote_wrap") == "punctuation"
    assert P.infer_class("random") == "other"
    for name in ("case", "whitespace", "punctuation", "other"):
        assert name in P.CLASSES


def test_parse_class_map_validation():
    assert P.parse_class_map("a=case, b=other ,") == {"a": "case",
                                                      "b": "other"}
    for bad in ("a", "a=grammar", "=", ",,", ","):
        with pytest.raises(P.InputError):
            P.parse_class_map(bad)


# ------------------------------------------------------------------ score

def fixture_rows():
    """i1: full ladder against gold 'alpha beta'. i2: gold, no baseline row.
    i3: baseline row with no gold (exercises graded<n)."""
    return [
        {"item_id": "i1", "variant": "original", "answer": "alpha beta",
         "gold": "alpha beta", "slice": "easy"},
        {"item_id": "i1", "variant": "upper_case", "answer": "ALPHA BETA"},
        {"item_id": "i1", "variant": "wide_space", "answer": "alpha   beta"},
        {"item_id": "i1", "variant": "add_commas", "answer": "alpha, beta."},
        {"item_id": "i1", "variant": "emoji_dash", "answer": "gamma beta"},
        {"item_id": "i2", "variant": "upper_case", "answer": "alpha beta",
         "gold": "alpha beta", "slice": "hard"},
        {"item_id": "i3", "variant": "original", "answer": "no gold here",
         "slice": "hard"},
        {"item_id": "i3", "variant": "upper_case", "answer": "whatever"},
    ]


def scored(class_map=None, by="slice", baseline="original"):
    answers, golds, classes, slices = P.ingest(
        fixture_rows(), class_map or {}, by)
    return P.score(answers, golds, classes, slices, baseline, by)


def test_score_variant_rows_count_graded_separately():
    """n counts scored-item rows; acc/Wilson divide by graded (gold-carrying)
    rows only, so an unlabelled item never dilutes accuracy."""
    head, _, _ = scored()
    pv = head["per_variant"]
    assert head["variants"] == ["add_commas", "emoji_dash", "original",
                                "upper_case", "wide_space"]
    assert head["unbaselined_items"] == ["i2"]
    assert pv["original"] == {"n": 2, "graded": 1, "ok": 1, "acc": 1.0,
                              "ci_low": 0.20654931437723745, "ci_high": 1.0,
                              "drop": 0.0}
    assert pv["upper_case"]["n"] == 2 and pv["upper_case"]["graded"] == 1
    assert pv["upper_case"]["ok"] == 1          # i1 case-flip still correct
    assert pv["upper_case"]["acc"] == 1.0       # NOT 0.5: i3 is ungraded
    assert pv["emoji_dash"]["ok"] == 0 and pv["emoji_dash"]["acc"] == 0.0
    assert pv["emoji_dash"]["ci_low"] == 0.0
    assert pv["emoji_dash"]["drop"] == 1.0
    assert pv["add_commas"]["n"] == 1 and pv["wide_space"]["n"] == 1


def test_score_overall_aggregates():
    head, _, _ = scored()
    ov = head["overall"]
    assert ov["n_items"] == 2 and ov["n_variants"] == 5
    assert ov["comparisons"] == 5               # i1 has 4, i3 has 1
    assert ov["flip_counts"] == {"none": 0, "whitespace": 1, "case": 1,
                                 "punctuation": 1, "semantic": 2}
    assert ov["semantic_items"] == 2 and ov["semantic_rate"] == 0.4
    assert ov["robust_acc"] == 0.0              # i1 fails, i3 ungraded
    assert abs(ov["mean_consistency"] - 0.65) < 1e-12
    assert ov["mean_drop"] == 0.25 and ov["worst_drop"] == 1.0
    assert ov["has_gold"] is True
    assert head["baseline"] == "original"


def test_score_class_and_slice_rows():
    _, class_rows, slice_rows = scored()
    assert [r["class"] for r in class_rows] == ["case", "whitespace",
                                                "punctuation"]
    assert {r["class"]: r for r in class_rows}["case"] == {
        "class": "case", "variants": 1, "comparisons": 2, "semantic_flips": 1,
        "semantic_rate": 0.5, "benign_rate": 0.5, "acc_mean": 1.0,
        "drop_mean": 0.0}
    assert {r["class"]: r for r in class_rows}["punctuation"] == {
        "class": "punctuation", "variants": 2, "comparisons": 2,
        "semantic_flips": 1, "semantic_rate": 0.5, "benign_rate": 0.5,
        "acc_mean": 0.5, "drop_mean": 0.5}
    assert [r["slice"] for r in slice_rows] == ["easy", "hard"]
    assert slice_rows[0] == {"slice": "easy", "items": 1, "robust_acc": 0.0,
                             "semantic_flips": 1, "comparisons": 4,
                             "semantic_rate": 0.25}
    assert slice_rows[1]["robust_acc"] is None  # hard items carry no gold


def test_class_map_reroutes_aggregation():
    """--class-map moves a variant's comparisons between class rows; the
    per-variant accuracy is untouched (mapping is labelling, not scoring)."""
    head, class_rows, _ = scored(class_map={"upper_case": "other"})
    by_class = {r["class"]: r for r in class_rows}
    assert "case" not in by_class
    assert [r["class"] for r in class_rows] == ["whitespace", "punctuation",
                                               "other"]
    assert by_class["other"] == {"class": "other", "variants": 1,
                                 "comparisons": 2, "semantic_flips": 1,
                                 "semantic_rate": 0.5, "benign_rate": 0.5,
                                 "acc_mean": 1.0, "drop_mean": 0.0}
    assert head["per_variant"]["upper_case"]["acc"] == 1.0
    assert head["overall"]["comparisons"] == 5


def test_score_without_gold_never_fabricates_accuracy():
    answers, golds, classes, slices = P.ingest(
        [{"item_id": "a", "variant": "original", "answer": "x y"},
         {"item_id": "a", "variant": "v1", "answer": "x y"}], {}, None)
    head, class_rows, slice_rows = P.score(answers, golds, classes, slices,
                                          "original", None)
    assert head["has_gold"] is False
    assert head["overall"]["robust_acc"] is None
    assert head["overall"]["mean_drop"] is None
    assert head["per_variant"]["v1"]["acc"] is None
    assert head["per_variant"]["v1"]["ci_low"] is None
    assert head["per_variant"]["v1"]["drop"] is None
    assert slice_rows == []                       # no slices were supplied
    assert len(class_rows) == 1 and class_rows[0]["class"] == "other"
    assert class_rows[0]["acc_mean"] is None       # flips need no gold
    assert head["overall"]["mean_consistency"] == 1.0


def test_score_with_missing_baseline_or_no_by():
    answers, golds, classes, slices = P.ingest(fixture_rows(), {}, None)
    head = P.score(answers, golds, classes, slices, "absent", None)[0]
    assert head["overall"]["n_items"] == 0
    assert head["unbaselined_items"] == ["i1", "i2", "i3"]
    assert head["per_variant"]["original"]["acc"] is None   # nothing scored
    head2 = scored(by=None)
    assert head2[2] == [] and head2[0]["variants"]


# -------------------------------------------------------------------- cli

def test_cli_generate_is_deterministic_per_seed():
    a = cli("--generate", "25", "--seed", "7", "--quiet", "--json")
    b = cli("--generate", "25", "--seed", "7", "--quiet", "--json")
    c = cli("--generate", "25", "--seed", "8", "--quiet", "--json")
    assert a.returncode == b.returncode == c.returncode == 0
    assert a.stdout == b.stdout
    assert json.loads(a.stdout)["overall"] != json.loads(c.stdout)["overall"]


def test_cli_generate_pinned_aggregates():
    out = json.loads(cli("--generate", "120", "--quiet", "--json").stdout)
    ov = out["overall"]
    assert out["schema"] == P.SCHEMA and out["version"] == P.VERSION
    assert ov["n_items"] == 120 and ov["n_variants"] == 8
    assert ov["comparisons"] == 840
    assert ov["flip_counts"] == {"none": 102, "whitespace": 240, "case": 240,
                                 "punctuation": 240, "semantic": 18}
    assert ov["robust_acc"] == 0.85 and ov["semantic_items"] == 18
    assert abs(ov["worst_drop"] - 0.15) < P.GATE_EPS
    assert abs(ov["mean_drop"] - 1.5 / 70) < P.GATE_EPS
    assert abs(ov["mean_consistency"] - 0.98125) < 1e-12
    benign = ("upper_case", "lower_case", "collapse_ws", "double_space",
              "add_commas", "strip_punct")
    assert all(out["per_variant"][v]["acc"] == 1.0 for v in benign)
    assert out["per_variant"]["emoji_dash"]["ci_low"] == 0.775324706432755
    assert [r["class"] for r in out["classes"]] == ["case", "whitespace",
                                                   "punctuation"]
    assert [r["slice"] for r in out["slices"]] == ["easy", "hard"]
    assert out["unbaselined_items"] == [] and out["has_gold"] is True


def test_cli_stdin_rows_and_shapes():
    stdin = "".join(json.dumps(r) + "\n" for r in fixture_rows())
    r = cli("--quiet", "--json", stdin=stdin)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["overall"]["comparisons"] == 5
    assert out["slices"][1]["slice"] == "hard"
    assert cli("--quiet", stdin=stdin).returncode == 0      # JSONL first line


def test_cli_reads_files_stdin_and_gzip(tmp_path):
    rows = fixture_rows()
    payload = "".join(json.dumps(r) + "\n" for r in rows)
    path = tmp_path / "rows.jsonl"
    path.write_text(payload, "utf-8")
    gz = tmp_path / "rows.jsonl.gz"
    with gzip.open(gz, "wt", encoding="utf-8") as fh:
        fh.write(payload)
    ref = json.dumps(json.loads(cli("--quiet", "--json",
                                    stdin=payload).stdout), sort_keys=True)
    for src in (str(path), str(gz), "-"):
        got = cli("--quiet", "--json", *(["-"] if src == "-" else [src]),
                  stdin=payload)
        assert got.returncode == 0, got.stderr
        assert json.dumps(json.loads(got.stdout), sort_keys=True) == ref


def test_cli_by_flag_controls_slice_table():
    payload = "".join(json.dumps(r) + "\n" for r in fixture_rows())
    assert json.loads(cli("--quiet", "--json", stdin=payload).stdout)["slices"]
    off = json.loads(cli("--quiet", "--json", "--by", "-",
                         stdin=payload).stdout)
    assert off["slices"] == []


def test_cli_exit_codes_input_and_scoreability():
    stdin = json.dumps({"item_id": "a", "variant": "original",
                        "answer": "x y", "gold": "x y"}) + "\n"
    assert cli("--quiet", stdin=stdin).returncode == 0
    assert cli("--check", "--quiet", stdin=stdin).returncode == 0
    assert cli("--json", "--markdown", "--quiet", stdin=stdin).returncode == 0
    assert cli("--help").returncode == 0
    assert cli("--quiet", stdin="").returncode == 3            # no rows
    assert cli("--generate", "0", "--quiet", stdin="").returncode == 3
    assert cli("--baseline", "zzz", "--quiet",
               stdin=stdin).returncode == 3                    # no baseline
    assert cli("--quiet", stdin="{oops\n").returncode == 2      # bad JSON
    assert cli("--class-map", "a=grammar", "--quiet",
              stdin=stdin).returncode == 2
    assert cli("--quiet", stdin=json.dumps({"variant": "v",
                                            "answer": "x"})).returncode == 2
    assert cli("/nonexistent/perturb-rows.jsonl", "--quiet").returncode == 2
    assert "no rows" in cli("--quiet", stdin="").stderr
    assert "no item carries the baseline" in cli(
        "--baseline", "zzz", "--quiet", stdin=stdin).stderr


def test_cli_gate_matrix():
    gen = ("--generate", "120", "--quiet")
    assert cli(*gen, "--min-robust-acc", "0.85").returncode == 0
    assert cli(*gen, "--min-robust-acc", "0.9").returncode == 1
    assert cli(*gen, "--max-acc-drop", "0.15").returncode == 0
    assert cli(*gen, "--max-acc-drop", "0.1").returncode == 1
    assert cli(*gen, "--max-semantic-flips", "18").returncode == 0
    assert cli(*gen, "--max-semantic-flips", "17").returncode == 1
    assert "robust accuracy" in cli(*gen, "--min-robust-acc", "0.99").stderr
    assert "worst drop" in cli(*gen, "--max-acc-drop", "0.01").stderr
    assert "semantic flips" in cli(*gen, "--max-semantic-flips", "0").stderr


def test_cli_gates_on_unlabelled_or_absent_metrics():
    nogold = json.dumps({"item_id": "a", "variant": "original",
                         "answer": "x"}) + "\n"
    for flag in ("--min-robust-acc", "--max-acc-drop"):
        r = cli(flag, "0.5", "--quiet", stdin=nogold)
        assert r.returncode == 1 and "no gold" in r.stderr
    r = cli("--max-semantic-flips", "0", "--quiet", stdin=nogold)
    assert r.returncode == 0                      # 0 semantic flips observed
    out = json.loads(cli("--generate", "120", "--quiet", "--json",
                         "--min-robust-acc", "0.5",
                         "--max-semantic-flips", "99").stdout)
    assert out["gates"] == {"min_robust_acc": 0.5, "max_semantic_flips": 99}


def test_cli_rejects_out_of_range_gates():
    gen = ("--generate", "12", "--quiet")
    assert cli(*gen, "--min-robust-acc", "1.5").returncode == 2
    assert cli(*gen, "--min-robust-acc", "-0.5").returncode == 2
    assert cli(*gen, "--max-acc-drop", "-0.1").returncode == 2
    assert cli(*gen, "--max-semantic-flips", "-1").returncode == 2


def test_cli_check_audit_passes_on_generated_data():
    r = cli("--generate", "90", "--check", "--quiet")
    assert r.returncode == 0, r.stderr
    assert "AUDIT" not in r.stderr
    svg = cli("--generate", "60", "--check", "--quiet", "--svg", "/dev/stdout")
    assert svg.returncode == 0, svg.stderr


def test_run_check_flags_tampered_aggregates(monkeypatch, capsys):
    """--check re-enumerates from raw rows; a wrong aggregate must exit 2."""
    args = argparse.Namespace(generate=None, seed=P.DEFAULT_SEED, input="-",
                              baseline="original", class_map=None,
                              by="slice", min_robust_acc=None,
                              max_acc_drop=None, max_semantic_flips=None,
                              svg=None, markdown=False, json=False,
                              quiet=True, check=True, title=None)
    real_score = P.score

    def tampered(*a, **kw):
        head, cr, sr = real_score(*a, **kw)
        head["overall"]["robust_acc"] = 0.12345
        head["overall"]["flip_counts"]["semantic"] += 3
        return head, cr, sr

    monkeypatch.setattr(P, "score", tampered)
    monkeypatch.setattr(sys, "stdin", io.StringIO(
        "".join(json.dumps(r) + "\n" for r in fixture_rows())))
    assert P.run(args) == 2
    err = capsys.readouterr().err
    assert "robust recount" in err and "semantic recount" in err


def test_to_json_dict_is_plain_and_finite():
    head, cr, sr = scored()
    doc = P.to_json_dict(head, cr, sr, {"min_robust_acc": 0.5})
    assert doc["schema"] == "l3-portfolio/prompt-robustness-perturb/v1"
    assert doc["gates"] == {"min_robust_acc": 0.5}
    assert doc["classes"] == cr and doc["slices"] == sr
    assert doc["baseline"] == "original"
    text = json.dumps(doc, allow_nan=False, sort_keys=True)
    assert "NaN" not in text and "Infinity" not in text
    for row in doc["per_variant"].values():
        assert set(row) == {"n", "graded", "ok", "acc", "ci_low", "ci_high",
                            "drop"}
        assert isinstance(row["ok"], int) and isinstance(row["n"], int)
        assert not isinstance(row["ok"], bool)


def test_build_svg_structure_and_audit():
    head, cr, _ = scored()
    svg = P.build_svg(head, cr, "Robustness <&> title")
    assert svg.startswith('<?xml version="1.0"') and svg.endswith("</svg>")
    assert 'role="img"' in svg and 'aria-labelledby="ttl dsc"' in svg
    assert "<title id=\"ttl\">" in svg and "<desc id=\"dsc\">" in svg
    assert "Robustness &lt;&amp;&gt; title" in svg
    assert "nan" not in svg.lower()
    assert P.audit_svg(svg, head) == []


def test_audit_svg_flags_broken_dom():
    head, cr, _ = scored()
    svg = P.build_svg(head, cr, None)
    assert any("prolog" in f for f in P.audit_svg("<svg/>", head))
    assert any("does not parse" in f for f in P.audit_svg(
        '<?xml version="1.0"?><svg><unclosed>', head))
    assert P.audit_svg(svg.replace('role="img"', 'role="presentation"'), head)
    assert any("dsc" in f for f in P.audit_svg(
        svg.replace('<desc id="dsc">', "<desc>"), head))


def test_cli_svg_flag_writes_valid_report(tmp_path):
    out = tmp_path / "robustness.svg"
    r = cli("--generate", "40", "--check", "--quiet", "--svg", str(out),
            "--title", "Perturbation report")
    assert r.returncode == 0, r.stderr
    text = out.read_text("utf-8")
    assert text.startswith('<?xml version="1.0"') and text.endswith("</svg>")
    assert "Perturbation report" in text
    root = ElementTree.fromstring(text)
    assert root.get("role") == "img"
    assert root.find("{http://www.w3.org/2000/svg}title") is not None


def test_audit_flips_flags_ladder_scan_divergence():
    answers = {("a", "original"): "alpha beta", ("a", "v1"): "alpha beta!"}
    assert P.audit_flips(answers, ["a"], ["original", "v1"], "original") == []
    real = P.agree_level_scan
    P.agree_level_scan = lambda _a, _b: 4        # scan claims a semantic flip
    try:
        found = P.audit_flips(answers, ["a"], ["original", "v1"], "original")
    finally:
        P.agree_level_scan = real
    assert any("path disagreement" in f for f in found)


def test_audit_wilson_flags_stale_bounds():
    head, _, _ = scored()
    assert P.audit_wilson(head["per_variant"]) == []
    lo, hi = P.wilson(19, 20)
    contradict = {"v": {"acc": 0.5, "graded": 20, "ok": 19,
                        "ci_low": lo, "ci_high": hi}}
    assert any("covering acc" in f for f in P.audit_wilson(contradict))
    stale = {"v": {"acc": 0.95, "graded": 20, "ok": 19,
                   "ci_low": lo - 0.02, "ci_high": hi}}
    assert any("stored" in f for f in P.audit_wilson(stale))
    ungraded = {"v": {"acc": None, "graded": 0, "ok": 0,
                      "ci_low": None, "ci_high": None}}
    assert P.audit_wilson(ungraded) == []


def test_render_text_and_markdown_cover_all_tables():
    head, cr, sr = scored()
    txt = P.render_text(head, cr, sr, "MY TITLE")
    assert txt.startswith("MY TITLE")
    for col in ("variant", "class", "slice"):
        assert col in txt
    assert "excluded (no baseline answer, L3): " in txt
    assert "robust accuracy" in txt and "semantic flip rate" in txt
    md = P.render_markdown(head, cr, sr)
    assert md.startswith("# Prompt robustness")
    seps = [l for l in md.splitlines() if l.startswith("|---")]
    assert len(seps) == 2                        # variant + class tables
    assert "**semantic 2**" in md and "Robust accuracy" in md
    bare = P.score({("a", "original"): "x"}, {}, {}, {}, "original", None)
    assert "n/a" in P.render_text(*bare[:3], "t")
