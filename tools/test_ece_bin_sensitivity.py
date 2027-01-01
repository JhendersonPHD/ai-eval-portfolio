import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ece_bin_sensitivity import (  # noqa: E402
    build_report, compute, equal_mass_groups, equal_width_groups,
    main, parse_records,
)

# 6 records: two 0.9 (1 pass/1 fail), 0.3 fail, 0.7 pass, 1.0 pass, 0.0 fail.
SAMPLE = [
    {"confidence": 0.9, "correct": True},
    {"confidence": 0.9, "correct": False},
    {"confidence": 0.3, "correct": False},
    {"confidence": 0.7, "correct": True},
    {"confidence": 1.0, "correct": True},
    {"confidence": 0.0, "correct": False},
]
LINES = [json.dumps(r) for r in SAMPLE]


def test_parse_records_validation():
    assert parse_records(LINES) == [(0.9, 1), (0.9, 0), (0.3, 0), (0.7, 1), (1.0, 1), (0.0, 0)]
    assert parse_records(["", *LINES]) == parse_records(LINES)  # blank skipped
    for bad in ([{"confidence": 1.2, "correct": True}], [{"confidence": True, "correct": True}],
                [{"confidence": 0.5, "correct": 2}], [{"confidence": 0.5}], ["not json"]):
        try:
            parse_records([json.dumps(b) if not isinstance(b, str) else b for b in bad])
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")
    try:
        parse_records(LINES[:1])
    except ValueError:
        pass
    else:
        raise AssertionError("need at least 2 records")


def test_equal_width_bins_absorb_one():
    groups = equal_width_groups(parse_records(LINES), 2)
    assert [len(g) for g in groups] == [2, 4]  # 0.0, 0.3 in bin 0; 1.0 in last bin
    assert any(p == 1.0 for p, _ in groups[1])


def test_equal_mass_tail_absorbs_remainder():
    groups = equal_mass_groups(parse_records(LINES), 4)  # floor(6/4)=1, last takes 3
    assert [len(g) for g in groups] == [1, 1, 1, 3]
    assert groups[0][0][0] == 0.0 and groups[-1][-1][0] == 1.0  # sorted by confidence


def test_compute_perfect_and_sweep_shape():
    perfect = [(0.0, 0), (0.0, 0), (1.0, 1), (1.0, 1)]
    rows, summary = compute(perfect, [2])
    assert all(row["ece"] == 0.0 and row["mce"] == 0.0 for row in rows)
    assert summary["equal_width"]["range"] == 0.0
    rows, _ = compute(parse_records(LINES), [2, 3, 99])
    assert {row["bins"] for row in rows} == {2, 3}  # 99 > N skipped
    assert {row["scheme"] for row in rows} == {"equal_width", "equal_mass"}


def test_build_report_summary_keys():
    report = build_report(parse_records(LINES), [2, 3])
    assert report["schema"] == "l3-portfolio/ece-bin-sensitivity/v1" and report["n"] == 6
    for scheme in ("equal_width", "equal_mass"):
        assert set(report["summary"][scheme]) == {
            "min_ece", "max_ece", "range", "argmin_bins", "monotonic_decreasing"}


def _write(tmp_path, lines):
    src = tmp_path / "records.jsonl"
    src.write_text("\n".join(lines) + "\n")
    return src


def test_main_exit_codes_and_out(tmp_path):
    src = _write(tmp_path, LINES)
    dest = tmp_path / "nested" / "report.json"
    assert main([str(src), "--bins", "2,3", "--out", str(dest)]) == 0
    report = json.loads(dest.read_text())
    assert report["bin_counts"] == [2, 3] and len(report["rows"]) == 4
    assert main([str(src), "--bins", "99"]) == 2  # all counts exceed N
    assert main([str(tmp_path / "missing.jsonl")]) == 2
