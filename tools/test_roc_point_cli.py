import json
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from roc_point_cli import (  # noqa: E402
    EmptyData, InputError, analyze, build_grid, decimate, main, mann_whitney_auc,
    parse_records, parse_rule, percentile, point_dict, select_point, self_audit,
    stratified_bootstrap, wilson, z_for,
)

# Positives 0.9, 0.7; negatives 0.8, 0.1. Thresholds desc: flag-none, .9, .8, .7, .1.
SAMPLE = [(0.9, 1, "all"), (0.7, 1, "all"), (0.8, 0, "all"), (0.1, 0, "all")]


def test_build_grid_endpoints_and_cells():
    grid = build_grid(SAMPLE)
    assert grid[0].threshold is None          # synthetic flag-none
    assert (grid[0].tp, grid[0].fp, grid[0].tn, grid[0].fn) == (0, 0, 2, 2)
    assert grid[-1].threshold == 0.1
    assert (grid[-1].tp, grid[0].fp) == (2, 0)  # lowest threshold flags everything
    assert mann_whitney_auc(SAMPLE) == Fraction(3, 4)


def test_single_class_is_rejected():
    with pytest.raises(EmptyData):
        build_grid([(0.9, 1, "all"), (0.8, 1, "all")])


def test_youden_hand_checked():
    # J per point: flag-none 0-? -> sens 0 spec 1 J=0; .9 -> 1/2+2/2-1=0.5;
    # .8 -> 0.5+0.5-1=0; .7 -> 1+0.5-1=0.5; .1 -> 1+0-1=0.
    # Tie .9 vs .7: fewer flags wins (.9 flags 1 record, .7 flags 3).
    grid = build_grid(SAMPLE)
    point, reachable, achieved = select_point(grid, "youden", None)
    assert reachable and point.threshold == 0.9
    assert point.j == Fraction(1, 2) and point.sens == Fraction(1, 2)
    assert point.spec == 1


def test_tiebreak_higher_threshold_when_flags_equal():
    # symmetric scores -> two optima with equal flag counts -> higher threshold.
    data = [(0.8, 1, "all"), (0.6, 1, "all"), (0.7, 0, "all"), (0.5, 0, "all")]
    grid = build_grid(data)
    point, _, _ = select_point(grid, "youden", None)
    assert point.threshold == 0.8


def test_fpr_target_is_exact_fraction_not_float():
    # Positives 0.05..0.14 vs negatives 0.00..0.09: at fpr<=1/10 the best cut
    # is t=0.09 (fp=1 of 10 negatives -> fpr exactly 1/10, sens 6/10), beating
    # the fp=0 cut at t=0.10 (sens 5/10). Fraction compare keeps the fp=1 point;
    # float slop decides its fate on rounding, which is the trap.
    data = [(0.05 + i / 100, 1, "all") for i in range(10)]
    data += [(float(i) / 100, 0, "all") for i in range(10)]
    grid = build_grid(data)
    point, reachable, achieved = select_point(grid, "fpr", Fraction(1, 10))
    assert reachable and point.fp == 1 and point.fpr == Fraction(1, 10)
    assert point.sens == Fraction(6, 10) and achieved == Fraction(1, 10)


def test_unreachable_target_reports_closest_and_fails_gate():
    # Negative 0.95 above every positive: any cut that detects something also
    # flags it, so spec never exceeds 1/2 at a real threshold; 9/10 is infeasible.
    data = [(0.9, 1, "all"), (0.85, 1, "all"), (0.95, 0, "all"), (0.4, 0, "all")]
    grid = build_grid(data)
    point, reachable, achieved = select_point(grid, "spec", Fraction(9, 10))
    assert not reachable
    assert achieved == Fraction(1, 2) and point.spec == Fraction(1, 2)
    # fpr targets below the best achievable also fail with closest reported:
    # negative 0.95 is above BOTH positives, so any real cut flags it -> fp/neg=1.
    data2 = [(0.9, 1, "all"), (0.8, 1, "all"), (0.95, 0, "all")]
    grid2 = build_grid(data2)
    _, reachable, achieved = select_point(grid2, "fpr", Fraction(1, 8))
    assert not reachable and achieved == Fraction(1, 1)  # every cut hits the neg
    # spec target above 1 refused at parse time.
    with pytest.raises(InputError):
        parse_rule("spec=1.5")


def test_fpr_zero_only_when_no_negative_reaches_top_score():
    grid = build_grid(SAMPLE)  # top score 0.9 is a positive -> t=0.9 gives fp=0
    point, reachable, _ = select_point(grid, "fpr", Fraction(0))
    assert reachable and point.threshold == 0.9 and point.fp == 0
    grid2 = build_grid([(0.9, 1, "all"), (0.95, 0, "all")])  # neg above top pos
    _, reachable, _ = select_point(grid2, "fpr", Fraction(0))
    assert not reachable


def test_sens_and_spec_and_close_rules():
    grid = build_grid(SAMPLE)
    p1, _, _ = select_point(grid, "sens", Fraction(1, 2))
    assert p1.spec == 1                       # maximize spec at sens>=1/2
    p2, _, _ = select_point(grid, "spec", Fraction(1, 2))
    assert p2.sens == 1 and p2.spec == Fraction(1, 2)   # t=0.7 keeps 1/2 spec
    p3, _, _ = select_point(grid, "close", None)
    # t=0.9 and t=0.7 tie at dist 1/4 from corner (0,1); fewer flags -> t=0.9.
    assert p3.threshold == 0.9 and p3.fpr == 0 and p3.sens == Fraction(1, 2)


def test_wilson_interval_properties():
    z = z_for("0.95")
    assert abs(z - 1.959963985) < 1e-6
    lo, hi = wilson(38, 40, z)
    assert 0 < lo < 38 / 40 < hi <= 1
    lo0, hi0 = wilson(0, 10, z)
    assert lo0 <= 1e-15 and 0 < hi0 < 1        # 0 hits clamps to (near) zero
    assert wilson(0, 0, z) == (None, None)
    with pytest.raises(InputError):
        z_for("1.0")


def test_parse_records_wrappers_and_errors():
    text = ('{"score": 0.9, "label": 1, "group": "hard"}\n'
            '{"probability": 0.2, "true": false}\n')
    assert parse_records(text) == [(0.9, 1, "hard"), (0.2, 0, "all")]
    assert parse_records('[{"pred": 0.5, "y": true}]') == [(0.5, 1, "all")]
    assert parse_records('{"records": [{"score": 0.1, "label": 0}]}') \
        == [(0.1, 0, "all")]
    with pytest.raises(InputError):
        parse_records("garbage\n")
    with pytest.raises(InputError):
        parse_records('{"score": 0.1, "label": 2}')
    with pytest.raises(EmptyData):
        parse_records("")
    with pytest.raises(InputError):
        parse_rule("fpr=abc")
    with pytest.raises(InputError):
        parse_rule("nope")


def test_percentile_matches_numpy_linear():
    # numpy.percentile([1,2,3,4], [2.5,50,97.5]) == [1.075, 2.5, 3.925]
    assert percentile([1, 2, 3, 4], 0.025) == pytest.approx(1.075)
    assert percentile([1, 2, 3, 4], 0.5) == pytest.approx(2.5)
    assert percentile([1, 2, 3, 4], 0.975) == pytest.approx(3.925)
    assert percentile([7], 0.5) == 7
    assert percentile([], 0.5) is None


def test_bootstrap_deterministic_and_class_stratified():
    data = [(0.5 + i / 100, 1, "all") for i in range(30)]
    data += [(i / 100, 0, "all") for i in range(30)]
    rules = [("youden", None), ("fpr", Fraction(1, 10))]
    a, _, sk_a = stratified_bootstrap(data, rules, 60, 7)
    b, _, sk_b = stratified_bootstrap(data, rules, 60, 7)
    for label in a:
        assert [p.threshold for p in a[label]] == [p.threshold for p in b[label]]
        assert sk_a[label] == sk_b[label]
    for label, samples in a.items():
        for p in samples:                      # class sizes fixed by strata
            assert p.npos == 30 and p.nneg == 30
            assert p.tp >= 1 and p.tn >= 1     # degenerate reps were skipped


def test_analyze_shape_and_audit_clean():
    result = analyze(SAMPLE, [("youden", None), ("fpr", Fraction(1, 2))],
                     z_for("0.95"), 0.95, 200, 3, 2000)
    assert result["schema"] == "l3-portfolio/roc-point/v1"
    assert result["n"] == 4 and result["grid_points"] == 5  # 4 scores + flag-none
    assert result["auc"] == 0.75
    assert [e["rule"] for e in result["rules"]] == ["youden", "fpr<=1/2"]
    assert result["rules"][0]["point"]["threshold"] == 0.9
    assert result["grid"][0]["flag_none"] is True
    assert not self_audit(SAMPLE, result, z_for("0.95"), 0.95)


def test_self_audit_catches_tampering():
    z = z_for("0.95")
    result = analyze(SAMPLE, [("youden", None)], z, 0.95, 0, 3, 2000)
    result["rules"][0]["point"]["tp"] += 1
    assert any("brute force" in d for d in self_audit(SAMPLE, result, z, 0.95))
    result2 = analyze(SAMPLE, [("youden", None)], z, 0.95, 0, 3, 2000)
    result2["rules"][0]["point"]["sens_ci"] = [0.0, 0.1]   # excludes estimate
    assert any("contain" in d or "bounds" in d
               for d in self_audit(SAMPLE, result2, z, 0.95))


def test_decimate_keeps_endpoints_and_flag_none():
    data = [(i / 4000, i % 2, "all") for i in range(1, 4001)]
    grid = build_grid(data)
    kept = decimate(grid, 50)
    assert len(kept) <= 52 and kept[0] is grid[0] and kept[-1] is grid[-1]
    assert kept[1].threshold == grid[1].threshold
    assert decimate(grid[:10], 50) == grid[:10]


def test_grouped_strata_reported(tmp_path):
    easy = [{"score": 0.9, "label": 1, "group": "easy"},
            {"score": 0.1, "label": 0, "group": "easy"}]
    hard = [{"score": 0.4, "label": 1, "group": "hard"},
            {"score": 0.6, "label": 0, "group": "hard"}]
    src = tmp_path / "in.jsonl"
    src.write_text("\n".join(json.dumps(r) for r in easy + hard))
    out = tmp_path / "out.json"
    rc = main([str(src), "--group", "--reps", "0", "--format", "json",
               "--out", str(out)])
    assert rc == 0
    doc = json.loads(out.read_text())
    names = [s["group"] for s in doc["strata"]]
    assert names == ["easy", "hard"]
    hard_row = doc["strata"][1]
    assert hard_row["auc"] == 0.0              # inverted stratum
    assert "grid" not in hard_row              # strata stay small


def test_protected_archive_refused_for_read_and_write(tmp_path):
    src = tmp_path / "in.jsonl"
    src.write_text('{"score": 0.1, "label": 0}\n{"score": 0.9, "label": 1}\n')
    assert main([str(src), "--reps", "0"]) == 0
    assert main(["/home/jonathon/ZWork/x.jsonl"]) == 2
    assert main([str(src), "--out", "/home/jonathon/Probate/o.txt"]) == 2
    assert main([str(src), "--svg", "koopa:/mnt/backup/r.svg"]) == 2


def test_cli_gate_failure_and_rc_codes(tmp_path, capsys):
    # 0.95 negative above every positive -> spec never exceeds 1/2 at a real
    # threshold, so spec=0.9 is infeasible and the gate must fail.
    data = [{"score": 0.9, "label": 1}, {"score": 0.85, "label": 1},
            {"score": 0.95, "label": 0}, {"score": 0.4, "label": 0}]
    src = tmp_path / "in.jsonl"
    src.write_text("\n".join(json.dumps(r) for r in data))
    assert main([str(src), "--rule", "spec=0.9", "--reps", "0"]) == 1  # gate
    assert "FAIL" in capsys.readouterr().out
    single = tmp_path / "s.jsonl"
    single.write_text('{"score": 1, "label": 1}')
    assert main([str(single)]) == 3
    bad = tmp_path / "b.jsonl"
    bad.write_text("garbage\n")
    assert main([str(bad)]) == 2
    assert main([str(tmp_path / "missing.jsonl")]) == 2
    assert main([str(src), "--level", "1.5", "--reps", "0"]) == 2


def test_cli_formats_and_artifacts(tmp_path):
    src = tmp_path / "in.jsonl"
    src.write_text("\n".join(json.dumps({"score": s, "label": l, "group": g})
                             for s, l, g in SAMPLE))
    out, sweep, svg = tmp_path / "o.md", tmp_path / "s.csv", tmp_path / "r.svg"
    assert main([str(src), "--format", "md", "--reps", "50",
                 "--sweep", str(sweep), "--svg", str(svg), "--out", str(out)]) == 0
    assert "l3-portfolio/roc-point/v1" in out.read_text()
    rows = sweep.read_text().strip().splitlines()
    assert rows[0].startswith("threshold,flag_none,tp")
    assert len(rows) == 6                       # header + 4 scores + flag-none
    ET.fromstring(svg.read_text())              # parses as XML
    j = tmp_path / "o.json"
    assert main([str(src), "--format", "json", "--reps", "0",
                 "--out", str(j)]) == 0
    doc = json.loads(j.read_text())
    assert doc["audit"]["checked"] and doc["audit"]["defects"] == []


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_sklearn_cross_check(seed):
    sklearn_metrics = pytest.importorskip("sklearn.metrics")
    import random
    rng = random.Random(seed)
    data = [(min(max(rng.gauss(0.75, 0.2), 0), 1), 1, "all") for _ in range(80)]
    data += [(min(max(rng.gauss(0.35, 0.2), 0), 1), 0, "all") for _ in range(80)]
    y = [l for _, l, _ in data]
    s = [v for v, _, _ in data]
    fpr, tpr, thr = sklearn_metrics.roc_curve(y, s)
    auc = sklearn_metrics.roc_auc_score(y, s)
    z = z_for("0.95")
    result = analyze(data, [("youden", None), ("fpr", Fraction(1, 10)),
                            ("sens", Fraction(9, 10))], z, 0.95, 0, 1, 2000)
    assert result["auc"] == pytest.approx(float(auc), abs=1e-12)
    grid = build_grid(data)
    you, _, _ = select_point(grid, "youden", None)
    j_sk = (tpr - fpr).max()
    assert float(you.j) == pytest.approx(float(j_sk), abs=1e-12)
    f, _, _ = select_point(grid, "fpr", Fraction(1, 10))
    ok = fpr <= 0.1000000001
    assert float(f.sens) == pytest.approx(float(tpr[ok].max()), abs=1e-12)
