"""W309 — cohen_kappa_md.py behavior pins.

Root-level convention: importlib unique-spec load, tmp_path fixtures only,
NO live-census pin, NO network. 25 tests covering the stats laws (percent
agreement, exact Cohen kappa with the pe==1 0/0 law, Landis-Koch bands),
confusion-matrix orientation, sorted label union, pipe escaping, violation
taxonomy (sorted, non-blocking), rc 0/2/1 laws, --out/--title/--report
payloads, and byte-determinism.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "tools" / "cohen_kappa_md.py"
_spec = importlib.util.spec_from_file_location("w309_cohen_kappa_md", TOOL)
ckm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ckm)

main = ckm.main
compute = ckm.compute
render_md = ckm.render_md
interpret = ckm.interpret


def _payload(pairs, **kw):
    d = {"pairs": pairs}
    d.update(kw)
    return d


# ------------------------------------------------------------ stats laws


def test_default_pair_pins():
    res = compute(_payload(ckm.DEFAULT_PAIRS))
    assert res["n"] == 12
    assert res["agreements"] == 9
    assert res["disagreements"] == 3
    assert res["percent_agreement"] == 75.0
    assert res["kappa"] == 0.471  # (0.75 - 76/144) / (1 - 76/144) -> 3dp
    assert res["interpretation"] == "Moderate"
    assert res["labels"] == ["fail", "pass"]
    assert res["confusion"] == {"pass": {"pass": 6, "fail": 2},
                                "fail": {"pass": 1, "fail": 3}}


def test_perfect_agreement_and_pe_one_law():
    # single label used by both raters -> pe == 1.0 -> the 0/0 law pins
    # kappa = po (= 1.0), interpretation Almost perfect.
    res = compute(_payload([{"a": "pass", "b": "pass"}] * 4))
    assert res["percent_agreement"] == 100.0
    assert res["kappa"] == 1.0
    assert res["interpretation"] == "Almost perfect"


def test_chance_agreement_kappa_zero():
    pairs = [{"a": "pass", "b": "pass"}, {"a": "pass", "b": "fail"},
             {"a": "fail", "b": "pass"}, {"a": "fail", "b": "fail"}]
    res = compute(_payload(pairs))
    assert res["percent_agreement"] == 50.0
    assert res["kappa"] == 0.0
    assert res["interpretation"] == "Slight"


def test_below_chance_negative_kappa():
    pairs = [{"a": "pass", "b": "fail"}, {"a": "pass", "b": "fail"},
             {"a": "fail", "b": "pass"}, {"a": "fail", "b": "pass"}]
    res = compute(_payload(pairs))
    assert res["kappa"] == -1.0
    assert res["interpretation"] == "Poor"


def test_interpretation_band_law():
    assert interpret(-0.05) == "Poor"
    assert interpret(0.0) == "Slight"
    assert interpret(0.20) == "Slight"
    assert interpret(0.21) == "Fair"
    assert interpret(0.40) == "Fair"
    assert interpret(0.41) == "Moderate"
    assert interpret(0.60) == "Moderate"
    assert interpret(0.61) == "Substantial"
    assert interpret(0.80) == "Substantial"
    assert interpret(0.81) == "Almost perfect"
    assert interpret(1.0) == "Almost perfect"


def test_disagreement_law():
    res = compute(_payload(ckm.DEFAULT_PAIRS))
    off = sum(v for a, row in res["confusion"].items()
              for b, v in row.items() if a != b)
    assert off == res["disagreements"] == res["n"] - res["agreements"]


def test_marginals_law():
    res = compute(_payload(ckm.DEFAULT_PAIRS))
    assert res["marginals_a"] == {"pass": 8, "fail": 4}
    assert res["marginals_b"] == {"pass": 7, "fail": 5}


def test_percent_agreement_rounding_law():
    pairs = [{"a": "p", "b": "p"}, {"a": "p", "b": "q"}, {"a": "q", "b": "q"}]
    res = compute(_payload(pairs))
    assert res["percent_agreement"] == 66.7  # 2/3 -> 1dp
    assert res["agreements"] == 2
    assert res["disagreements"] == 1


# ------------------------------------------------------------ matrix laws


def test_matrix_orientation_law():
    res = compute(_payload(ckm.DEFAULT_PAIRS, raters=["JA", "JB"]))
    md = render_md(res)
    assert "| JA \\ JB |" in md
    # columns sorted; fail row precedes pass row
    assert md.index("\n| fail | 3 | 1 |") < md.index("\n| pass | 2 | 6 |")


def test_label_union_law():
    pairs = [{"a": "p", "b": "p"}, {"a": "p", "b": "q"}]
    res = compute(_payload(pairs))
    assert res["labels"] == ["p", "q"]
    md = render_md(res)
    # b-only label "q" keeps its (all-zero) row in the matrix
    assert "\n| q | 0 | 0 |" in md


def test_pipe_escaping_law():
    pairs = [{"a": "x|y", "b": "x|y"}, {"a": "x|y", "b": "z"}]
    res = compute(_payload(pairs))
    md = render_md(res)
    assert "x\\|y" in md
    assert res["labels"] == ["x|y", "z"]


# ------------------------------------------------------------ violation laws


def test_violations_dont_block():
    pairs = [{"a": "p", "b": "p"}, "oops", {"a": "p"},
             {"a": 1, "b": "p"}, {"a": "p", "b": "q"}]
    res = compute(_payload(pairs))
    assert res["n"] == 2  # only the two well-formed items score
    assert res["percent_agreement"] == 50.0
    kinds = [v["kind"] for v in res["violations"]]
    assert kinds == sorted(kinds)
    assert "item_not_object" in kinds
    assert "item_missing_label" in kinds
    assert "label_not_string" in kinds


def test_violation_sort_law():
    pairs = ["zzz", "aaa", {"a": 2, "b": "p"}, {"b": "p"}]
    res = compute(_payload(pairs))
    keys = [(v["kind"], str(v["detail"])) for v in res["violations"]]
    assert keys == sorted(keys)
    assert len(res["violations"]) == 4


# ------------------------------------------------------------ CLI laws


def test_empty_pairs_rc2(tmp_path, capsys):
    p = tmp_path / "e.json"
    p.write_text(json.dumps({"pairs": []}), encoding="utf-8")
    assert main(["--json", str(p)]) == 2
    out = capsys.readouterr().out
    assert "No pairs" in out
    assert "Cohen kappa" not in out


def test_no_json_uses_default_pair(capsys):
    assert main([]) == 0
    out = capsys.readouterr().out
    assert "Items: 12" in out


def test_unreadable_json_rc1(tmp_path):
    assert main(["--json", str(tmp_path / "nope.json")]) == 1


def test_bad_json_rc1(tmp_path):
    p = tmp_path / "b.json"
    p.write_text("{oops", encoding="utf-8")
    assert main(["--json", str(p)]) == 1


def test_bad_shape_rc1(tmp_path):
    p = tmp_path / "s.json"
    p.write_text("[1,2]", encoding="utf-8")
    assert main(["--json", str(p)]) == 1  # top level not an object
    p2 = tmp_path / "s2.json"
    p2.write_text(json.dumps({"pairs": "x"}), encoding="utf-8")
    assert main(["--json", str(p2)]) == 1  # pairs not a list
    p3 = tmp_path / "s3.json"
    p3.write_text("{}", encoding="utf-8")
    assert main(["--json", str(p3)]) == 1  # pairs missing


def test_out_file_law(tmp_path, capsys):
    p = tmp_path / "k.md"
    assert main(["--out", str(p)]) == 0
    assert capsys.readouterr().out == ""
    text = p.read_text(encoding="utf-8")
    assert text.startswith("# Judge agreement")
    assert "0.471" in text


def test_title_law(tmp_path, capsys):
    p = tmp_path / "t.json"
    p.write_text(json.dumps({"title": "My k",
                             "pairs": ckm.DEFAULT_PAIRS}), encoding="utf-8")
    assert main(["--json", str(p), "--title", "Flagship"]) == 0
    assert "Flagship" in capsys.readouterr().out


def test_default_title_law(capsys):
    main([])
    out = capsys.readouterr().out
    assert "judge-a" in out and "judge-b" in out


def test_raters_payload_law(tmp_path, capsys):
    p = tmp_path / "r.json"
    p.write_text(json.dumps({"raters": ["gpt-x", "claude-y"],
                             "pairs": ckm.DEFAULT_PAIRS}), encoding="utf-8")
    assert main(["--json", str(p)]) == 0
    out = capsys.readouterr().out
    assert "gpt-x" in out and "claude-y" in out


def test_report_payload(tmp_path, capsys):
    p = tmp_path / "k.md"
    assert main(["--out", str(p), "--report"]) == 0
    cap = capsys.readouterr()
    payload = json.loads(cap.err)
    assert payload["schema"] == "l3-portfolio/cohen-kappa-md/v1"
    assert payload["n"] == 12 and payload["kappa"] == 0.471
    assert payload["md_sha256"] == hashlib.sha256(
        p.read_bytes()).hexdigest()


def test_determinism(capsys):
    main([])
    first = capsys.readouterr().out
    main([])
    assert first == capsys.readouterr().out


def test_importable_api_shape():
    res = compute({"pairs": [{"a": "x", "b": "x"}]})
    assert set(res) >= {"n", "agreements", "disagreements",
                        "percent_agreement", "kappa", "interpretation",
                        "labels", "confusion", "violations"}
    assert isinstance(render_md(res), str)
