"""Wave 80 pins — tools/reliability_diagram_svg.py.

Targeted coverage for the calibration reliability-diagram generator:
the equal-width bin law (including the p == 1.0 last-bin absorption), per-bin
accuracy/confidence/gap hand-checkables, empty-bin exclusion, the ECE and MCE
formulas, the Brier score (and its binning-independence), the perfect-
calibration iff law, the uniform-direction ECE == mean_conf - accuracy law,
the worst-bin tie-break, the MCE/ECE bounds, dataset validation defects, SVG
accessibility laws (role=img + aria-labelledby + <title>/<desc>, 45-degree
ideal line drawn as a dashed pattern, shape/label encoding rather than colour
alone, metrics as text), deterministic bytes, tmp_path roundtrip and the CLI
contract (rc 0 / 2 / 1).
"""
import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "reliability_diagram_svg.py"


def _load():
    spec = importlib.util.spec_from_file_location("reliability_diagram_svg",
                                                  TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RD = _load()
DATASET = RD.synthetic_dataset()
CONFS, LABELS = RD.validate_dataset(DATASET)
SUMMARY = RD.build_summary(CONFS, LABELS, RD.DEFAULT_BINS)
SVG = RD.render_svg(SUMMARY)
BY_INDEX = {r["index"]: r for r in SUMMARY["bin_records"]}
POPULATED = [r for r in SUMMARY["bin_records"] if r["n"]]


# ----------------------------------------------------------------- dataset


def test_synthetic_dataset_is_deterministic_and_group_exact():
    again = RD.synthetic_dataset()
    assert again == DATASET
    assert len(again["confidences"]) == len(again["labels"]) == 204
    assert sum(again["labels"]) == 129
    # group expansion law: positives first, counts exactly as declared
    for conf, n, pos in RD.SYNTHETIC_GROUPS:
        idx = [i for i, p in enumerate(again["confidences"]) if p == conf]
        assert len(idx) == n
        assert sum(again["labels"][i] for i in idx) == pos


def test_validate_dataset_rejects_every_defect():
    good = {"confidences": [0.1, 0.9], "labels": [1, 0]}
    assert RD.validate_dataset(good) == ([0.1, 0.9], [1, 0])
    with pytest.raises(ValueError, match="must be a JSON object"):
        RD.validate_dataset([1, 2])
    with pytest.raises(ValueError, match="missing required key 'labels'"):
        RD.validate_dataset({"confidences": [0.5]})
    with pytest.raises(ValueError, match="must be a list"):
        RD.validate_dataset({"confidences": "0.5", "labels": [1]})
    with pytest.raises(ValueError, match="length mismatch"):
        RD.validate_dataset({"confidences": [0.5], "labels": [1, 0]})
    with pytest.raises(ValueError, match="dataset is empty"):
        RD.validate_dataset({"confidences": [], "labels": []})
    with pytest.raises(ValueError, match=r"confidences\[1\] out of \[0, 1\]"):
        RD.validate_dataset({"confidences": [0.5, 1.2], "labels": [1, 0]})
    with pytest.raises(ValueError, match="not finite"):
        RD.validate_dataset({"confidences": [0.5, float("nan")],
                             "labels": [1, 0]})
    with pytest.raises(ValueError, match="is not a number"):
        RD.validate_dataset({"confidences": [0.5, "x"], "labels": [1, 0]})
    with pytest.raises(ValueError, match=r"labels\[0\] must be 0 or 1"):
        RD.validate_dataset({"confidences": [0.5], "labels": [2]})
    with pytest.raises(ValueError, match=r"labels\[0\] must be 0 or 1"):
        RD.validate_dataset({"confidences": [0.5], "labels": [True]})


# ------------------------------------------------------------------- maths


def test_bin_index_equal_width_law():
    assert RD.bin_index(0.0, 10) == 0
    assert RD.bin_index(0.0999, 10) == 0
    assert RD.bin_index(0.1, 10) == 1          # boundary belongs to upper bin
    assert RD.bin_index(0.5, 10) == 5
    assert RD.bin_index(0.9999, 10) == 9
    assert RD.bin_index(1.0, 10) == 9          # last bin absorbs p == 1.0
    assert RD.bin_index(1.0, 1) == 0


def test_bin_records_hand_checkable_fixture():
    confs = [0.1, 0.9, 0.95]
    labels = [1, 0, 1]
    recs = RD.bin_records(confs, labels, 2)
    lo, hi = recs
    assert lo["n"] == 1 and lo["positives"] == 1
    assert lo["accuracy"] == 1.0
    assert lo["mean_confidence"] == pytest.approx(0.1)
    assert lo["gap"] == pytest.approx(0.9)
    assert lo["direction"] == "underconfident"
    assert hi["n"] == 2 and hi["positives"] == 1
    assert hi["accuracy"] == pytest.approx(0.5)
    assert hi["mean_confidence"] == pytest.approx(0.925)
    assert hi["gap"] == pytest.approx(-0.425)
    assert hi["direction"] == "overconfident"
    assert (lo["lower"], lo["upper"]) == (0.0, 0.5)
    assert (hi["lower"], hi["upper"]) == (0.5, 1.0)
    assert [r["index"] for r in recs] == [0, 1]


def test_empty_bins_carried_but_excluded():
    empties = [r for r in SUMMARY["bin_records"] if not r["n"]]
    assert [r["index"] for r in empties] == [0, 1, 3]
    for r in empties:
        assert r["accuracy"] is None and r["gap"] is None
        assert r["abs_gap"] is None and r["direction"] == "empty"
        assert r["positives"] == 0
    assert SUMMARY["nonempty_bins"] == len(POPULATED) == 7
    assert len(SUMMARY["bin_records"]) == SUMMARY["bins"] == 10
    # ECE weights sum over populated bins only, and total to N
    assert sum(r["n"] for r in POPULATED) == SUMMARY["n"] == 204


def test_ece_and_mce_hand_computable():
    confs = [0.1, 0.9, 0.95]
    labels = [1, 0, 1]
    s = RD.build_summary(confs, labels, 2)
    expected = (1 / 3) * 0.9 + (2 / 3) * 0.425
    assert s["ece"] == pytest.approx(expected)
    assert s["mce"] == pytest.approx(0.9)
    assert s["brier"] == pytest.approx((0.81 + 0.81 + 0.0025) / 3)


def test_brier_is_binning_independent_ece_is_not():
    # mixed-direction fixture: one bin per item under M=2, everything pooled
    # under M=1 — ECE moves, Brier does not.
    confs, labels = [0.1, 0.9, 0.95], [1, 0, 1]
    s2 = RD.build_summary(confs, labels, 2)
    s1 = RD.build_summary(confs, labels, 1)
    assert s2["brier"] == s1["brier"] == RD.brier_score(confs, labels)
    assert s2["ece"] == pytest.approx((1 / 3) * 0.9 + (2 / 3) * 0.425)
    assert s1["ece"] == pytest.approx(abs(2 / 3 - 0.65))
    assert s1["ece"] < 0.05 < s2["ece"]            # binning sensitivity
    # the census is uniformly overconfident, so its ECE is binning-INVARIANT
    # (weighted |gap| collapses to mean_conf - accuracy for any M)
    assert RD.build_summary(CONFS, LABELS, 10)["ece"] == pytest.approx(
        RD.build_summary(CONFS, LABELS, 5)["ece"])


def test_brier_hand_checkable_on_census():
    total = 0.0
    for conf, n, pos in RD.SYNTHETIC_GROUPS:
        total += pos * (1.0 - conf) ** 2 + (n - pos) * conf ** 2
    assert SUMMARY["brier"] == pytest.approx(total / 204)
    assert SUMMARY["brier"] == pytest.approx(0.19808823529411768)


def test_ece_hand_checkable_on_census():
    expected = sum(
        r["n"] / 204 * abs(r["accuracy"] - r["mean_confidence"])
        for r in POPULATED)
    assert SUMMARY["ece"] == pytest.approx(expected)
    assert SUMMARY["ece"] == pytest.approx(0.10882352941176512)
    assert SUMMARY["mce"] == pytest.approx(0.15)


def test_perfect_calibration_iff_law():
    # every item at p=0.25 with exactly a quarter positive -> zero gap
    confs = [0.25] * 4
    labels = [1, 0, 0, 0]
    s = RD.build_summary(confs, labels, 4)
    assert s["ece"] == pytest.approx(0.0)
    assert s["mce"] == pytest.approx(0.0)
    assert s["bin_records"][1]["direction"] == "calibrated"
    # one flipped label breaks it
    s2 = RD.build_summary(confs, [1, 1, 0, 0], 4)
    assert s2["ece"] > 0.0 and s2["mce"] > 0.0
    assert s2["bin_records"][1]["direction"] == "underconfident"


def test_uniform_direction_law_on_census():
    # every populated bin is overconfident, so the weighted |gap| sum equals
    # the signed mean-confidence-minus-accuracy gap exactly
    assert {r["direction"] for r in POPULATED} == {"overconfident"}
    assert all(r["gap"] < 0 for r in POPULATED)
    assert SUMMARY["ece"] == pytest.approx(SUMMARY["signed_overconfidence"])
    assert SUMMARY["mean_confidence"] == pytest.approx(0.7411764705882352)
    assert SUMMARY["accuracy"] == pytest.approx(129 / 204)


def test_bounds_laws():
    assert 0.0 <= SUMMARY["ece"] <= SUMMARY["mce"] <= 1.0
    assert 0.0 <= SUMMARY["brier"] <= 1.0
    # worst bin is the argmax |gap|, lowest index on an exact tie
    assert SUMMARY["worst_bin"] == {"index": 6, "abs_gap": pytest.approx(0.15),
                                    "direction": "overconfident"}
    tie = RD.build_summary([0.25, 0.75], [1, 0], 2)
    assert tie["bin_records"][0]["abs_gap"] == tie["bin_records"][1]["abs_gap"]
    assert tie["worst_bin"]["index"] == 0


def test_bin_count_validation():
    for bad in (0, -3, 2.5, True):
        with pytest.raises(ValueError, match="bins must be a positive int"):
            RD.bin_records([0.5], [1], bad)


def test_envelope_schema_and_determinism():
    assert SUMMARY["schema"] == RD.SCHEMA
    assert set(SUMMARY) >= {"schema", "source", "n", "bins", "nonempty_bins",
                            "ece", "mce", "brier", "mean_confidence",
                            "accuracy", "signed_overconfidence", "worst_bin",
                            "bin_records", "laws"}
    assert len(SUMMARY["laws"]) == 7
    assert SUMMARY["source"] == "synthetic"
    a = json.dumps(RD.build_summary(CONFS, LABELS, 10), indent=2,
                   sort_keys=True, ensure_ascii=False)
    b = json.dumps(RD.build_summary(CONFS, LABELS, 10), indent=2,
                   sort_keys=True, ensure_ascii=False)
    assert a == b                          # no clock, no RNG


# --------------------------------------------------------------------- SVG


def test_svg_accessibility_laws():
    assert 'role="img"' in SVG
    assert 'aria-labelledby="rd-title rd-desc"' in SVG
    assert '<title id="rd-title">' in SVG
    assert '<desc id="rd-desc">' in SVG
    desc = SVG.split('<desc id="rd-desc">')[1].split("</desc>")[0]
    assert "ECE 0.1088" in desc and "MCE 0.1500" in desc
    assert "Brier 0.1981" in desc
    for r in POPULATED:
        assert f"n={r['n']}:" in desc
        assert f"bin {r['index']} " in desc
    assert "45-degree line is perfect calibration" in desc


def test_svg_ideal_line_is_a_dashed_diagonal():
    line = [ln for ln in SVG.splitlines()
            if 'stroke-dasharray="6 5"' in ln and "x1=" in ln]
    assert len(line) == 2                    # plot line + legend sample
    plot = line[0]
    assert 'x1="96.0" y1="536.0"' in plot and 'x2="536.0" y2="96.0"' in plot
    assert "perfect calibration" in SVG


def test_svg_shape_and_label_encoding_not_colour_alone():
    assert SVG.count("<circle ") == len(POPULATED) + 1        # + legend
    assert SVG.count('stroke-width="3"') == len(POPULATED) + 1  # gap bars
    assert SVG.count("<title>") == len(POPULATED)
    assert SVG.count("<polyline ") == 1
    for word in ("perfect calibration", "reliability curve",
                 "bin (mean conf, acc)", "calibration gap"):
        assert word in SVG
    assert "mean stated confidence" in SVG
    assert "empirical accuracy" in SVG
    for tick in ("0%", "25%", "50%", "75%", "100%"):
        assert f">{tick}</text>" in SVG


def test_svg_metrics_block_is_text():
    assert "ECE = 0.1088" in SVG
    assert "MCE = 0.1500" in SVG
    assert "Brier = 0.1981" in SVG
    assert "n = 204" in SVG
    assert "bins = 10 (7 populated)" in SVG
    assert "worst bin = 6 (overconfident)" in SVG
    assert "source: synthetic" in SVG
    assert RD.render_svg(RD.build_summary(CONFS, LABELS, 10)) == SVG


# -------------------------------------------------------------- artifacts


def test_write_artifacts_roundtrip(tmp_path):
    svg = RD.render_svg(SUMMARY)
    paths = RD.write_artifacts(tmp_path / "run", DATASET, SUMMARY, svg)
    assert paths["json"].exists() and paths["svg"].exists()
    assert paths["predictions"].exists()
    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert payload["schema"] == RD.SCHEMA
    assert paths["svg"].read_text(encoding="utf-8") == svg
    # predictions.json is the exact scored input, re-loadable byte-identically
    reloaded = json.loads(paths["predictions"].read_text(encoding="utf-8"))
    assert reloaded == DATASET
    assert RD.validate_dataset(reloaded) == (CONFS, LABELS)
    again = RD.write_artifacts(tmp_path / "run", DATASET, SUMMARY, svg)
    for key in ("json", "svg", "predictions"):
        assert again[key].read_bytes() == paths[key].read_bytes()


def test_input_loader_and_source_tag(tmp_path):
    src = tmp_path / "measured.json"
    src.write_text(json.dumps({"confidences": [0.2, 0.8], "labels": [0, 1]}),
                   encoding="utf-8")
    dataset, source = RD.load_dataset(src)
    assert source == "input:measured.json"
    s = RD.build_summary(*RD.validate_dataset(dataset), 2, source=source)
    assert s["source"] == "input:measured.json"
    assert s["n"] == 2 and s["ece"] == pytest.approx(0.2)
    assert s["mce"] == pytest.approx(0.2)
    assert "source: input:measured.json" in RD.render_svg(s)
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="invalid JSON"):
        RD.load_dataset(bad)


def test_main_cli_contract(tmp_path, capsys):
    out = tmp_path / "cli"
    rc = RD.main(["--out-dir", str(out)])
    assert rc == 2                                   # ECE 0.1088 > 0.10
    assert (out / "reliability_diagram.svg").exists()
    assert (out / "reliability_summary.json").exists()
    assert (out / "predictions.json").exists()
    line = capsys.readouterr().out
    assert "RELIABILITY: n=204 bins=10 populated=7" in line
    assert "ECE 0.1088 MCE 0.1500 Brier 0.1981" in line
    assert "worst_bin=6 (overconfident)" in line

    rc = RD.main(["--out-dir", str(out), "--ece-max", "0.2"])
    assert rc == 0
    capsys.readouterr()

    rc = RD.main(["--out-dir", str(out), "--json"])
    assert rc == 2
    printed = json.loads(capsys.readouterr().out)
    assert printed["schema"] == RD.SCHEMA
    assert printed["ece"] == pytest.approx(0.10882352941176512)

    # rc 1 on unusable input, with the defect named on stderr
    broken = tmp_path / "broken.json"
    broken.write_text(json.dumps({"confidences": [0.5], "labels": [1, 0]}),
                      encoding="utf-8")
    rc = RD.main(["--input", str(broken), "--out-dir", str(out)])
    assert rc == 1
    assert "length mismatch" in capsys.readouterr().err

    rc = RD.main(["--input", str(tmp_path / "nope.json"),
                  "--out-dir", str(out)])
    assert rc == 1
    assert "reliability_diagram_svg:" in capsys.readouterr().err
    assert RD.RUN_DIR == REPO / "runs" / "calibration-reliability"
