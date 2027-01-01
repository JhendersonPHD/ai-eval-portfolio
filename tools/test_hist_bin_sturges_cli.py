import importlib.util
import json
import math
import pathlib
import subprocess
import sys

import pytest

SPEC = importlib.util.spec_from_file_location(
    "hbs", pathlib.Path(__file__).parent / "hist_bin_sturges_cli.py")
H = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(H)


def _write_jsonl(tmp_path, rows, name="scores.jsonl"):
    path = tmp_path / name
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return path


# ------------------------------------------------------------- is_number

def test_is_number_bool_and_garbage_rejected():
    assert H.is_number(1) and H.is_number(0.5) and H.is_number(-3)
    assert not H.is_number(True)
    assert not H.is_number(False)
    assert not H.is_number("0.5")
    assert not H.is_number(None)
    assert not H.is_number(float("nan"))
    assert not H.is_number(float("inf"))
    assert not H.is_number([1])


# ------------------------------------------------------------- load_values

def test_load_values_dict_bare_and_skips(tmp_path):
    p = _write_jsonl(tmp_path, [
        {"score": 0.1}, {"score": 0.9}, {"score": True}, {"score": "x"},
        {"score": None}, {"other": 0.5}, [1, 2], {"score": float("nan")},
        0.42, -1, 1e9,
    ])
    p.write_text(p.read_text() + "\n   \nnot json\n")
    values, used, skipped = H.load_values([p])
    assert values == [0.1, 0.9, 0.42, -1.0, 1e9]
    assert skipped == 7  # True,"x",None,other,nan,list,unparseable; blank ignored
    assert used == [str(p)]


def test_load_values_skipped_count_exact(tmp_path):
    p = _write_jsonl(tmp_path, [{"score": 0.5}, {"score": 2}, 3, "junk"])
    p.write_text(p.read_text() + "{}\n")  # dict missing field -> skip
    values, _, skipped = H.load_values([p])
    assert values == [0.5, 2.0, 3.0]
    assert skipped == 2  # junk line, {} missing field


def test_load_values_custom_field(tmp_path):
    p = _write_jsonl(tmp_path, [{"latency_ms": 5}, {"score": 9}])
    values, _, _ = H.load_values([p], field="latency_ms")
    assert values == [5.0]


def test_load_values_multiple_files(tmp_path):
    a = _write_jsonl(tmp_path, [{"score": 1}], "a.jsonl")
    b = _write_jsonl(tmp_path, [{"score": 2}], "b.jsonl")
    values, used, _ = H.load_values([a, b])
    assert values == [1.0, 2.0]
    assert used == [str(a), str(b)]


# ------------------------------------------------------------- percentile

def test_percentile_matches_linear_interpolation():
    s = list(range(1, 11))  # 1..10
    assert H.percentile(s, 0) == 1
    assert H.percentile(s, 100) == 10
    assert H.percentile(s, 50) == 5.5
    assert H.percentile(s, 25) == 3.25
    assert H.percentile(s, 75) == 7.75
    assert H.percentile([42], 37) == 42


def test_percentile_validation():
    with pytest.raises(ValueError):
        H.percentile([], 50)
    with pytest.raises(ValueError):
        H.percentile([1, 2], 101)
    with pytest.raises(ValueError):
        H.percentile([1, 2], -0.1)


# ------------------------------------------------------------- data_stats

def test_data_stats_fields():
    st = H.data_stats([4.0, 1.0, 3.0, 2.0])
    assert st["n"] == 4
    assert st["min"] == 1.0 and st["max"] == 4.0 and st["ptp"] == 3.0
    assert st["mean"] == 2.5
    assert st["median"] == 2.5
    assert st["q25"] == 1.75 and st["q75"] == 3.25
    assert st["iqr"] == 1.5


# ------------------------------------------------------------- sturges_k

def test_sturges_k_values():
    assert H.sturges_k(1) == 1
    assert H.sturges_k(2) == 2
    assert H.sturges_k(3) == 3      # 1+ceil(1.585)
    assert H.sturges_k(4) == 3      # 1+ceil(2)=3, boundary n=4 exact power
    assert H.sturges_k(5) == 4
    assert H.sturges_k(8) == 4
    assert H.sturges_k(9) == 5
    assert H.sturges_k(100) == 8
    assert H.sturges_k(1000) == 11
    with pytest.raises(ValueError):
        H.sturges_k(0)


def test_sturges_k_power_of_two_boundaries():
    # n=2^p -> k=p+1 ; n=2^p+1 -> k=p+2
    for p in range(1, 10):
        assert H.sturges_k(2 ** p) == p + 1
        assert H.sturges_k(2 ** p + 1) == p + 2


# ------------------------------------------------------------- fd_k

def test_fd_k_formula():
    st = H.data_stats([float(i) for i in range(1, 13)])  # n=12, iqr=5.5
    k, guards = H.fd_k(st)
    width = 2.0 * 5.5 * 12 ** (-1.0 / 3.0)
    assert k == math.ceil(11.0 / width)
    assert guards == []


def test_fd_k_iqr_zero_falls_back_to_sturges():
    st = H.data_stats([0.0] * 90 + [1.0] * 10)
    k, guards = H.fd_k(st)
    assert st["iqr"] == 0.0
    assert k == H.sturges_k(100)
    assert guards == ["fd_iqr_zero"]


def test_fd_k_constant_data():
    st = H.data_stats([0.5] * 9)
    k, guards = H.fd_k(st)
    assert k == H.sturges_k(9)
    assert "fd_iqr_zero" in guards


def test_fd_k_clamped_to_max_bins():
    st = H.data_stats([0.0, 1e-9, 1.0])
    k, guards = H.fd_k(st, max_bins=1)
    assert k == 1
    assert guards == ["fd_clamped_to_max_bins"]


def test_fd_k_single_value_never_zero():
    st = H.data_stats([7.0, 7.0, 7.0])
    st = dict(st, iqr=0.0)
    k, guards = H.fd_k(st)
    assert k >= 1


# ------------------------------------------------------------- edges

def test_outer_edges_constant_expands():
    st = H.data_stats([2.0, 2.0])
    lo, hi, deg = H.outer_edges(st)
    assert (lo, hi, deg) == (1.5, 2.5, True)


def test_outer_edges_normal():
    st = H.data_stats([1.0, 2.0, 5.0])
    lo, hi, deg = H.outer_edges(st)
    assert (lo, hi, deg) == (1.0, 5.0, False)


def test_build_edges_monotonic_and_endpoints():
    for k in (1, 2, 7, 100):
        e = H.build_edges(0.0, 1.0, k)
        assert len(e) == k + 1
        assert e[0] == 0.0 and e[-1] == 1.0
        assert all(b > a for a, b in zip(e, e[1:]))


def test_build_edges_validation():
    with pytest.raises(ValueError):
        H.build_edges(1.0, 0.0, 4)
    with pytest.raises(ValueError):
        H.build_edges(0.0, 1.0, 0)


# ------------------------------------------------------------- count_bins

def test_count_bins_half_open_top_closed():
    e = [0.0, 0.5, 1.0]
    counts, out = H.count_bins([0.0, 0.5, 1.0], e)
    assert counts == [1, 2]
    assert out == 0


def test_count_bins_top_edge_isolated_value():
    # regression: v == top gives bisect index len(counts); must land last
    counts, out = H.count_bins([1.0], [0.0, 0.5, 1.0])
    assert counts == [0, 1] and out == 0


def test_count_bins_outside_both_sides():
    counts, out = H.count_bins([-0.01, 1.01], [0.0, 0.5, 1.0])
    assert out == 2 and sum(counts) == 0


def test_count_bins_conservation():
    vals = [0.1 * i for i in range(31)]
    e = H.build_edges(0.0, 3.0, 7)
    counts, out = H.count_bins(vals, e)
    assert sum(counts) + out == len(vals)


# ------------------------------------------------------------- analyze

def test_analyze_empty_raises():
    with pytest.raises(ValueError):
        H.analyze([])


def test_analyze_single_value_guards():
    rep = H.analyze([0.5])
    assert "single_value" in rep["guards"]
    assert "degenerate_range" in rep["guards"]
    for r in H.RULES:
        assert sum(rep["reports"][r]["counts"]) == 1


def test_analyze_constant_data():
    rep = H.analyze([0.5] * 9)
    assert "degenerate_range" in rep["guards"]
    assert "fd_iqr_zero" in rep["guards"]
    for r in H.RULES:
        rep_r = rep["reports"][r]
        assert sum(rep_r["counts"]) == 9
        assert rep_r["edges"][0] == 0.0 and rep_r["edges"][-1] == 1.0


def test_analyze_iqr_zero_majority_tie():
    vals = [0.0] * 90 + [0.6, 0.7, 0.8, 0.9, 1.0] * 2
    rep = H.analyze(vals)
    assert rep["stats"]["iqr"] == 0.0
    assert "fd_iqr_zero" in rep["guards"]
    assert rep["reports"]["fd"]["k"] == rep["reports"]["sturges"]["k"]
    assert sum(rep["reports"]["fd"]["counts"]) == 100


def test_analyze_overflow_range_rejected():
    with pytest.raises(ValueError):
        H.analyze([1e308, -1e308])


def test_analyze_counts_conserved_random():
    vals = [(i * 37 % 101) / 100.0 for i in range(137)]
    rep = H.analyze(vals)
    for r in rep["reports"]:
        assert sum(rep["reports"][r]["counts"]) == 137
        assert rep["reports"][r]["outside_range"] == 0


def test_analyze_bins_override():
    vals = [0.0] * 90 + [0.6, 0.7, 0.8, 0.9, 1.0] * 2
    rep = H.analyze(vals, bins_override=3)
    assert "bins_override" in rep["guards"]
    for r in H.RULES:
        assert rep["reports"][r]["k"] == 3
        assert len(rep["reports"][r]["edges"]) == 4
        assert sum(rep["reports"][r]["counts"]) == 100


def test_analyze_bins_override_constant():
    rep = H.analyze([0.5, 0.5], bins_override=2)
    assert set(rep["guards"]) >= {"bins_override", "degenerate_range"}
    assert sum(rep["reports"]["sturges"]["counts"]) == 2


def test_analyze_unknown_rule_raises():
    with pytest.raises(ValueError):
        H.analyze([1.0, 2.0], rules=("scott",))


def test_analyze_bad_params():
    with pytest.raises(ValueError):
        H.analyze([1.0], max_bins=0)
    with pytest.raises(ValueError):
        H.analyze([1.0], bins_override=0)


def test_analyze_empty_rules_list():
    rep = H.analyze([1.0, 2.0, 3.0], rules=())
    assert rep["reports"] == {}
    assert rep["stats"]["n"] == 3


def test_analyze_fd_clamp_propagates_guard():
    rep = H.analyze([0.0, 1e-9, 1.0], max_bins=1)
    assert "fd_clamped_to_max_bins" in rep["guards"]
    assert rep["reports"]["fd"]["k"] == 1


def test_analyze_schema_and_shape():
    rep = H.analyze([1.0, 2.0, 3.0, 4.0])
    assert rep["schema"] == "l3-portfolio/hist-bin-sturges/v1"
    assert rep["rules_requested"] == ["sturges", "fd"]
    assert sorted(rep["reports"]) == ["fd", "sturges"]
    for r in rep["reports"].values():
        assert len(r["edges"]) == r["k"] + 1
        assert r["width"] == pytest.approx(
            (r["hi"] - r["lo"]) / r["k"])


# ------------------------------------------------------------- render

def test_render_text_sections():
    rep = H.analyze([0.1, 0.2, 0.9, 1.0])
    txt = H.render_text(rep)
    assert "n=4" in txt
    assert "sturges: k=" in txt
    assert "fd: k=" in txt
    assert "#" in txt


def test_render_text_constant_guard_line():
    txt = H.render_text(H.analyze([0.5] * 5))
    assert "degenerate_range" in txt


def test_bar_zero_vs_nonzero():
    assert H._bar(0, 10) == ""
    assert H._bar(1, 100) == "#"       # smallest non-zero -> 1 filled bar
    assert H._bar(1, 10) == "####"
    assert len(H._bar(10, 10)) == 40


# ------------------------------------------------------------- numpy xcheck

def test_edges_match_numpy_when_available():
    np = pytest.importorskip("numpy")
    rng = np.random.RandomState(7)
    datasets = [
        [0.1, 0.2, 0.3, 0.9, 1.0],
        [float(i) for i in range(50)],
        list(rng.normal(0, 1, 211)),
        list(rng.exponential(2.0, 300)),
    ]
    for vals in datasets:
        arr = np.array(vals, dtype=float)
        rep = H.analyze([float(v) for v in vals])
        for rule, method in (("sturges", "sturges"), ("fd", "fd")):
            np_edges = np.histogram_bin_edges(arr, bins=method)
            mine = rep["reports"][rule]["edges"]
            note = f"{rule} on {vals[:3]}..."
            assert len(mine) == len(np_edges), note
            for a, b in zip(mine, np_edges.tolist()):
                assert abs(a - b) <= 1e-9 * max(1.0, abs(b)), (note, a, b)
            np_counts = np.histogram(arr, bins=np_edges)[0].tolist()
            assert rep["reports"][rule]["counts"] == np_counts, note


# ------------------------------------------------------------- cli

def test_cli_text_and_json(tmp_path, capsys):
    p = _write_jsonl(tmp_path, [{"score": s} for s in
                                (0.1, 0.2, 0.4, 0.55, 0.9, 1.0)])
    assert H.main([str(p)]) == 0
    out = capsys.readouterr().out
    assert "sturges: k=" in out and "fd: k=" in out
    assert H.main([str(p), "--format", "json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["schema"] == "l3-portfolio/hist-bin-sturges/v1"
    assert rep["values_skipped"] == 0
    assert rep["field"] == "score"
    assert rep["inputs"] == [str(p)]
    for r in rep["reports"].values():
        assert sum(r["counts"]) == 6


def test_cli_out_file(tmp_path):
    p = _write_jsonl(tmp_path, [{"score": 1}, {"score": 2}, {"score": 3}])
    o = tmp_path / "rep.json"
    assert H.main([str(p), "--format", "json", "--out", str(o)]) == 0
    rep = json.loads(o.read_text())
    assert rep["stats"]["n"] == 3


def test_cli_bad_rules_exit2(tmp_path, capsys):
    p = _write_jsonl(tmp_path, [{"score": 1}])
    assert H.main([str(p), "--rules", "scott"]) == 2
    assert "error" in capsys.readouterr().err
    assert H.main([str(p), "--rules", " , "]) == 2


def test_cli_all_rows_bad_exit2(tmp_path, capsys):
    p = _write_jsonl(tmp_path, [{"score": "x"}, {"score": True}])
    assert H.main([str(p)]) == 2
    assert "no finite values" in capsys.readouterr().err


def test_cli_missing_file_exit2(capsys):
    assert H.main(["/nonexistent/nope.jsonl"]) == 2
    assert "error" in capsys.readouterr().err


def test_cli_custom_field_and_bins(tmp_path, capsys):
    p = _write_jsonl(tmp_path, [{"acc": 0.5}, {"acc": 0.7}, {"acc": 0.9}])
    assert H.main([str(p), "--field", "acc", "--bins", "2",
                   "--format", "json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["field"] == "acc"
    assert "bins_override" in rep["guards"]
    assert rep["reports"]["fd"]["k"] == 2


def test_cli_rules_subset(tmp_path, capsys):
    p = _write_jsonl(tmp_path, [{"score": 0.5}, {"score": 0.5}])
    assert H.main([str(p), "--rules", "fd", "--format", "json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert list(rep["reports"]) == ["fd"]
    assert rep["rules_requested"] == ["fd"]


def test_cli_subprocess_real_corpus():
    root = pathlib.Path(__file__).resolve().parents[1]
    src = root / "runs" / "pr-auc" / "scores.jsonl"
    if not src.exists():
        pytest.skip("real corpus not present")
    r = subprocess.run(
        [sys.executable, str(root / "tools" / "hist_bin_sturges_cli.py"),
         str(src), "--format", "json"],
        capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    rep = json.loads(r.stdout)
    assert rep["stats"]["n"] >= 2
    for rule in rep["reports"].values():
        assert sum(rule["counts"]) == rep["stats"]["n"]
