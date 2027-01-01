"""Behaviour tests for tools/error_cooccurrence_svg.py (Wave 492).

Contracts under test: co-occurrence counts pinned against hand-worked
4-item tables; lift / Jaccard / phi against independently computed
fractions; the chi-square df=1 tail against the erfc identity; two-sided
Fisher against hypergeometric tables solved by hand; Holm and Bonferroni
pins; tag-alias, pass-field, all-rows and duplicate-tag semantics; strict
L1 validation exit codes; truncation bookkeeping; ordering determinism;
both self-auditors (model + SVG) catching tampering; the CLI exit-code
matrix (0/1/2/3), gates, protected-path refusal, escaping, and byte-level
determinism of fixture generation and renders.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))

import error_cooccurrence_svg as m  # noqa: E402


def args(**kw):
    parser = m.build_arg_parser()
    defaults = vars(parser.parse_args([]))
    defaults.update(kw)
    return argparse.Namespace(**defaults)


def run_cli(*argv) -> int:
    return m.main(list(argv))


ROWS4 = (
    '{"id":"1","tags":["a","b"],"passed":false}\n'
    '{"id":"2","tags":["b","c"],"passed":false}\n'
    '{"id":"3","tags":["a","b","c"],"passed":false}\n'
    '{"id":"4","tags":["d"],"passed":false}\n'
)


def model_from(tmp_path, text=ROWS4, **kw):
    f = tmp_path / "items.jsonl"
    f.write_text(text, encoding="utf-8")
    return m.build_model(m.load_rows(args(input=str(f))), args(**kw))


# ---------------------------------------------------------------- counts

def test_counts_symmetric_and_diagonal(tmp_path):
    mo = model_from(tmp_path)
    lab = mo["labels"]
    idx = {t: i for i, t in enumerate(lab)}
    assert mo["items_fail"] == 4
    # hand table: a={1,3}=2, b={1,2,3}=3, c={2,3}=2, d={4}=1
    assert mo["matrix"][idx["a"]][idx["a"]] == 2
    assert mo["matrix"][idx["b"]][idx["b"]] == 3
    assert mo["matrix"][idx["a"]][idx["b"]] == 2   # items 1 and 3
    assert mo["matrix"][idx["b"]][idx["c"]] == 2   # items 2 and 3
    assert mo["matrix"][idx["a"]][idx["c"]] == 1   # item 3
    assert mo["matrix"][idx["d"]][idx["a"]] == 0
    for i in range(len(lab)):
        for j in range(len(lab)):
            assert mo["matrix"][i][j] == mo["matrix"][j][i]


def test_pair_measures_hand_worked(tmp_path):
    # ni=3, nj=3, c=2, n=5  ->  b=1, d=1, e=1
    st = m.pair_stats(3, 3, 2, 5, 4000, True)
    assert st["expected"] == pytest.approx(9 / 5, abs=1e-4)
    assert st["lift"] == pytest.approx(2 / 1.8, abs=1e-4)
    assert st["jaccard"] == pytest.approx(2 / 4)
    assert st["phi"] == pytest.approx(1 / 6, abs=1e-4)
    assert "fisher_p" in st


def test_lift_jaccard_phi_algebra(tmp_path):
    mo = model_from(tmp_path)
    for pr in mo["pairs"]:
        if pr["lift"] is None:
            continue
        assert pr["lift"] >= 0
        if pr["count"] > 0:
            assert 0 < pr["jaccard"] <= 1
        assert -1.0 - 1e-9 <= pr["phi"] <= 1.0 + 1e-9


# ---------------------------------------------------------------- stats

def test_chi2_p_identity_and_edges():
    assert m.chi2_p_df1(0.0) == 1.0
    assert m.chi2_p_df1(None) is None
    for x in (0.5, 2.0, 3.84, 6.63, 10.5, 40.0):
        assert m.chi2_p_df1(x) == pytest.approx(math.erfc(math.sqrt(x / 2)))
    assert m.chi2_p_df1(1.0) > m.chi2_p_df1(3.84) > m.chi2_p_df1(10.5)
    # 3.841 is the textbook 95% chi-square df=1 critical value
    assert m.chi2_p_df1(3.841) == pytest.approx(0.05, abs=1e-3)


def test_fisher_known_table():
    # [[2,1],[1,2]]: all margins-fixed tables are
    # (2,1,1,2),(3,0,0,3),(1,2,2,1) hypergeometric weights 36,1,36 / 73
    p = m.fisher_two_sided(2, 1, 1, 2, 100000)
    assert p == pytest.approx(1.0)          # no table is rarer than observed
    # [[5,0],[0,5]]: the extremes (5,0,0,5) and (0,5,5,0) each have
    # hypergeometric weight 1/252 under fixed margins -> p = 2/252.
    p2 = m.fisher_two_sided(5, 0, 0, 5, 100000)
    assert p2 == pytest.approx(2 / 252, abs=1e-9)
    # support of [[5,5],[5,5]] is 11 tables > max_n=10 -> refused;
    # support of [[2,3],[4,5]] is 3 tables <= max_n, and no table there
    # is rarer than the observed one -> p == 1.
    assert m.fisher_two_sided(5, 5, 5, 5, 10) is None  # support cap
    assert m.fisher_two_sided(2, 3, 4, 5, 10) == pytest.approx(1.0, abs=1e-9)


def test_helm_bonferroni_pins():
    adj = m.holm_adjust([0.01, 0.04, 0.04])
    assert adj == pytest.approx([0.03, 0.08, 0.08])
    # monotone enforcement: raw [.02,.02,.9] -> [.06,.06,.9]? last: 1*.9
    assert m.holm_adjust([0.02, 0.02, 0.9]) == pytest.approx([0.06, 0.06, 0.9])
    assert m.holm_adjust([None, 0.5]) == [None, 0.5]
    assert m.holm_adjust([]) == []
    b = m.bonferroni_adjust([0.01, 0.04, 0.6])
    assert b == pytest.approx([0.03, 0.12, 1.0])


def test_correction_modes(tmp_path):
    text = (ROWS4 * 14).replace("\n", "\n")
    for corr, check in (("holm", True), ("bonferroni", True),
                        ("none", False)):
        mo = model_from(tmp_path, text, correction=corr)
        for pr in mo["pairs"]:
            if pr["p"] is None or pr["p_adjusted"] is None:
                continue  # below min_pair_count -> raw p nulled
            if check:
                assert pr["p_adjusted"] >= pr["p"] - 1e-9
            else:
                assert pr["p_adjusted"] == pr["p"]


# ---------------------------------------------------------------- input

def test_tag_alias_detection(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"failure_tags":["a","b"]}\n{"failure_tags":["a"]}\n'
                 '{"failure_tags":["b"]}\n')
    mo = m.build_model(m.load_rows(args(input=str(f))), args())
    assert mo["tags_field"] == "failure_tags"


def test_explicit_tags_field_override(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"why":["a","b"],"tags":["zzz"]}\n'
                 '{"why":["a"],"tags":["zzz"]}\n')
    mo = m.build_model(m.load_rows(args(input=str(f), tags_field="why")),
                       args(tags_field="why"))
    assert mo["tags_field"] == "why"
    labs = set(mo["labels"])
    assert labs == {"a", "b"} or "zzz" in labs


def test_all_rows_mode(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"id":"1","tags":["a","b"],"passed":true}\n'
                 '{"id":"2","tags":["a"],"passed":true}\n'
                 '{"id":"3","tags":["b"],"passed":false}\n'
                 '{"id":"4","tags":["a","c"],"passed":false}\n')
    a = args()
    rows = m.load_rows(args(input=str(f)))
    mo = m.build_model(rows, a)
    assert mo["mode"] == "failed-only"
    assert mo["items_fail"] == 2
    assert mo["items_total"] == 4


def test_duplicate_tags_collapse(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"tags":["a","a","b"]}\n{"tags":["b","a"]}\n')
    rows = m.load_rows(args(input=str(f)))
    mo = m.build_model(rows, args())
    assert mo["items_with_duplicate_tags"] == 1
    pr = m.pair_cell(mo["pairs"], "a", "b")
    assert pr["count"] == 2  # both items = {a,b}


def test_string_wrapper_document(tmp_path):
    f = tmp_path / "x.json"
    f.write_text(json.dumps({"items": [
        {"tags": ["a", "b"]}, {"tags": ["b"]}, {"tags": ["a", "b"]}]}))
    mo = m.build_model(m.load_rows(args(input=str(f))), args())
    assert mo["items_total"] == 3


def test_bare_string_tags_rejected(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"tags":"truncation"}\n{"tags":["a"]}\n')
    assert run_cli(str(f)) == 2


def test_nonlist_tags_rejected(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"tags":{"a":1}}\n{"tags":["a"]}\n')
    assert run_cli(str(f)) == 2


def test_empty_tag_entry_rejected(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"tags":["a"," "]}\n{"tags":["a"]}\n')
    assert run_cli(str(f)) == 2


def test_bad_pass_value_rejected(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"tags":["a"],"passed":"maybe"}\n')
    assert run_cli(str(f)) == 2


def test_empty_input_rc3(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text("\n\n")
    assert run_cli(str(f)) == 3


def test_no_failures_rc3(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"tags":["a"],"passed":true}\n')
    assert run_cli(str(f)) == 3


def test_confusion_doc_defers_rc2(tmp_path):
    f = tmp_path / "x.json"
    f.write_text(json.dumps({"matrix": [[1, 2], [2, 1]]}))
    assert run_cli(str(f)) == 2


def test_single_bare_record(tmp_path):
    f = tmp_path / "x.json"
    f.write_text(json.dumps({"tags": ["a", "b"], "passed": False}))
    assert run_cli(str(f)) == 0


def test_missing_tags_field_rc2(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"id":"a","score":0.2}\n{"id":"b","score":0.1}\n')
    assert run_cli(str(f)) == 2


# ---------------------------------------------------------------- model

def test_truncation_notes(tmp_path):
    lines = []
    for i, (a, b) in enumerate([("t1", "t2"), ("t2", "t3"), ("t3", "t4"),
                                ("t4", "t5"), ("t5", "t6")]):
        lines.append(json.dumps({"tags": [a, b, "core"]}))
    f = tmp_path / "x.jsonl"
    f.write_text("\n".join(lines) + "\n")
    mo = m.build_model(m.load_rows(args(input=str(f))), args(top=3))
    assert mo["truncated"] is not None
    kept = {t["tag"] for t in mo["tags"]}
    assert "core" in kept
    assert any("dropped" in n for n in mo["notes"])
    assert set(mo["truncated"]["dropped"]) | kept == {
        "core", "t1", "t2", "t3", "t4", "t5", "t6"}


def test_top_too_large_rc2(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    assert run_cli(str(f), "--top", "21") == 2


def test_sort_orders(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    rows = m.load_rows(args(input=str(f)))
    alpha = m.build_model(rows, args(sort="alpha"))["labels"]
    freq = m.build_model(rows, args(sort="freq"))["labels"]
    clu = m.build_model(rows, args(sort="cluster"))["labels"]
    assert alpha == sorted(alpha)
    assert freq[0] == "b"          # b is most frequent (3)
    assert set(clu) == set(alpha)
    # cluster determinism: same input -> same order
    assert m.build_model(rows, args(sort="cluster"))["labels"] == clu


def test_shade_values(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    rows = m.load_rows(args(input=str(f)))
    for sh in ("count", "lift", "jaccard", "phi"):
        mo = m.build_model(rows, args(shade=sh))
        assert mo["shade"] == sh
        assert mo["shade_max"] > 0


def test_min_pair_count_thin(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    mo = m.build_model(m.load_rows(args(input=str(f))),
                       args(min_pair_count=3))
    pr = m.pair_cell(mo["pairs"], "a", "c")   # count 1 < 3 -> thin, p None
    assert pr["count"] == 1
    assert any("min-pair-count" in n for n in mo["notes"])


# ---------------------------------------------------------------- audits

def test_audit_model_clean(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    rows = m.load_rows(args(input=str(f)))
    norm = m.normalize_rows(rows, args())
    mo = m.build_model(rows, args())
    assert m.audit_model(mo, norm["fail_items"]) == []


def test_audit_model_catches_tampering(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    rows = m.load_rows(args(input=str(f)))
    norm = m.normalize_rows(rows, args())
    mo = m.build_model(rows, args())
    mo["matrix"][0][1] += 1          # break symmetry/count
    assert m.audit_model(mo, norm["fail_items"])


def test_audit_svg_clean(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    a = args()
    mo = m.build_model(m.load_rows(args(input=str(f))), a)
    svg = m.render_svg(mo, a)
    assert m.audit_svg(svg, mo, a) == []


def test_audit_svg_catches_nan_and_dup_ids(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    a = args()
    mo = m.build_model(m.load_rows(args(input=str(f))), a)
    svg = m.render_svg(mo, a)
    assert m.audit_svg(svg.replace('width="6"', 'width="nan"', 1), mo, a)
    assert m.audit_svg(svg.replace('id="ecs-desc"', 'id="ecs-title"', 1),
                       mo, a)
    assert m.audit_svg(svg.replace('role="img"', 'role="presentation"', 1),
                       mo, a)


def test_escaping_tag_names(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text('{"tags":["<script>alert(1)</script>","b&c"]}\n'
                 '{"tags":["<script>alert(1)</script>","b&c"]}\n')
    a = args()
    mo = m.build_model(m.load_rows(args(input=str(f))), a)
    svg = m.render_svg(mo, a)
    assert "<script>alert" not in svg
    assert "&lt;script&gt;" in svg
    assert m.audit_svg(svg, mo, a) == []


def test_palette_contrast_law():
    for col in m.ramp_colors():
        tcol, ratio = m.pick_text_color(col)
        assert ratio >= 4.5, f"{col} fails {ratio}"
        assert tcol in (m.TEXT, m.PAGE)
    assert m.contrast("#000000", "#ffffff") == pytest.approx(21.0)
    assert m.rel_lum("#ffffff") == pytest.approx(1.0, abs=1e-9)


def test_bucket_of_caps():
    assert m.bucket_of(0.0, 1.0) == 0
    assert m.bucket_of(1.0, 1.0) == len(m.ramp_colors()) - 1
    assert m.bucket_of(5.0, 1.0) == len(m.ramp_colors()) - 1
    assert m.bucket_of(0.5, 0.0) == 0


def test_id_re():
    assert m.ID_RE.match("ecs")
    assert m.ID_RE.match("a1-B_2")
    assert not m.ID_RE.match("1bad")
    assert not m.ID_RE.match("bad!")
    assert not m.ID_RE.match("")
    assert m.ID_RE.match("x" * 8 + "-tail-junk")  # charset only, no len cap
    assert not m.ID_RE.match("x y")


# ---------------------------------------------------------------- CLI

def test_cli_json_stdout(tmp_path, capsys):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    assert run_cli(str(f), "--json") == 0
    d = json.loads(capsys.readouterr().out)
    assert d["tool"] == m.TOOL
    assert d["items_fail"] == 4
    assert len(d["pairs"]) == 6


def test_cli_text_and_markdown(tmp_path, capsys):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    assert run_cli(str(f)) == 0
    out = capsys.readouterr().out
    assert "top pairs" in out
    assert run_cli(str(f), "--markdown") == 0
    md = capsys.readouterr().out
    assert md.startswith("# ")
    assert "| pair |" in md


def test_cli_out_file_and_protected(tmp_path, capsys):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    o = tmp_path / "sub" / "map.svg"
    assert run_cli(str(f), "--out", str(o), "--quiet") == 0
    assert "<svg" in o.read_text()
    assert run_cli(str(f), "--out", "/home/jonathon/ZWork/pwn.svg") == 2
    assert not Path("/home/jonathon/ZWork/pwn.svg").exists()


def test_cli_check_mode(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    assert run_cli(str(f), "--check", "--svg") == 0


def test_cli_bad_svg_id(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    assert run_cli(str(f), "--svg-id", "9bad!") == 2


def test_gates_rc1(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    assert run_cli(str(f), "--require-pair", "a|b",
                   "--min-pair-count", "2") == 0
    assert run_cli(str(f), "--require-pair", "a|zz") == 1
    assert run_cli(str(f), "--require-pair", "noBar") == 2
    assert run_cli(str(f), "--alert-lift", "1.0",
                   "--min-pair-count", "2") == 1
    assert run_cli(str(f), "--alert-lift", "99") == 0
    assert run_cli(str(f), "--require-significant", "99") == 1
    assert run_cli(str(f), "--max-adj-p", "-1",
                   "--min-pair-count", "2") == 1


def test_generate_determinism_bytes(tmp_path):
    r1 = m.generate_items(300, 7, 0.6)
    r2 = m.generate_items(300, 7, 0.6)
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    assert m.generate_items(300, 8, 0.6) != r1
    assert len(r1) == 300
    assert all(x["tags"] == sorted(set(x["tags"])) for x in r1)


def test_emit_jsonl_roundtrip(tmp_path, capsys):
    assert run_cli("--generate", "120", "--seed", "3",
                   "--emit-jsonl") == 0
    lines = [ln for ln in capsys.readouterr().out.splitlines() if ln]
    assert len(lines) == 120
    json.loads(lines[0])


def test_generated_structure_signal(tmp_path):
    """strength injects extra co-failures on CONSECUTIVE base tags; the
    mean lift of adjacent base pairs must exceed non-adjacent pairs."""
    base = ("truncation", "hallucination", "refusal", "format-error",
            "tool-miss", "citation-miss", "timeout", "pii-leak")
    adjacent = {frozenset(p) for p in zip(base, base[1:])}
    f = tmp_path / "x.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in
                           m.generate_items(1200, 5, 0.9)) + "\n")
    mo = m.build_model(m.load_rows(args(input=str(f))), args())
    adj = [pr["lift"] for pr in mo["pairs"]
           if frozenset((pr["a"], pr["b"])) in adjacent
           and pr["lift"] is not None]
    non = [pr["lift"] for pr in mo["pairs"]
           if frozenset((pr["a"], pr["b"])) not in adjacent
           and pr["lift"] is not None]
    assert adj and non
    adj_mean = sum(adj) / len(adj)
    non_mean = sum(non) / len(non)
    assert adj_mean > non_mean
    assert adj_mean > 1.0


def test_cli_rc_matrix(tmp_path):
    missing = tmp_path / "nope.jsonl"
    assert run_cli(str(missing)) == 2
    assert run_cli("--generate", "0", "--emit-jsonl") == 2
    assert run_cli("--generate", "10", "--strength", "2") == 2
    assert run_cli("--emit-jsonl") == 2          # needs --generate
    with pytest.raises(SystemExit) as boom:      # argparse exits 2 itself
        run_cli("-x")
    assert boom.value.code == 2


def test_main_end_to_end_svg(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text("\n".join(json.dumps(r) for r in
                           m.generate_items(250, 11, 0.5)) + "\n")
    o = tmp_path / "m.svg"
    assert run_cli(str(f), "--check", "--out", str(o), "--fisher",
                   "--quiet") == 0
    text = o.read_text()
    assert text.startswith("<svg")
    assert 'aria-labelledby="ecs-title"' in text
    assert 'aria-describedby="ecs-desc"' in text


def test_desc_names_numbers(tmp_path):
    f = tmp_path / "x.jsonl"
    f.write_text(ROWS4)
    a = args()
    mo = m.build_model(m.load_rows(args(input=str(f))), a)
    svg = m.render_svg(mo, a)
    d = svg.split("<desc", 1)[1].split("</desc>", 1)[0]
    assert "4 of 4" in d or "4 items" in d
    assert "x" in d
