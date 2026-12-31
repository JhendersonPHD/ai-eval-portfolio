"""Unit tests: schema validation, the three metrics, decision logic, report, CLI."""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from judge_drift_check import (  # noqa: E402
    BASELINE_CHECKPOINT,
    DECISION_BLOCK,
    DECISION_PASS,
    DECISION_WARN,
    JudgmentSetError,
    canonical_labels,
    calibration_drift,
    evaluate,
    krippendorff_alpha,
    load_fixture,
    load_fixture_parsed,
    parse_judgment_set,
    position_bias,
    reliability,
    render_html,
    render_json,
    verbosity_bias,
)
from judge_drift_check.cli import run  # noqa: E402

FIXTURE_ALPHA = -17.0 / 107.0  # hand-computed coincidence matrix for the demo fixture (baseline checkpoint)
FIXTURE_ALPHA_OVERALL = 45.0 / 107.0  # hand-computed: baseline + run-2 rows pooled (canonical labels)


def make_doc(items, judgments):
    return {"items": items, "judgments": judgments}


def item(item_id, ra="short answer", rb="a much longer second answer"):
    return {"id": item_id, "prompt": f"prompt {item_id}", "response_a": ra, "response_b": rb}


def judgment(item_id, rater, order, choice):
    return {"item_id": item_id, "rater": rater, "presented_first": order, "choice": choice}


def both_orders(item_id, rater, first, second):
    return [
        judgment(item_id, rater, "response_a", first),
        judgment(item_id, rater, "response_b", second),
    ]


# -- schema ----------------------------------------------------------------


def test_fixture_parses():
    items, judgments = load_fixture_parsed()
    assert len(items) == 6
    assert len(judgments) == 43
    assert len(load_fixture()["items"]) == 6


@pytest.mark.parametrize(
    "doc",
    [
        [],
        "string",
        {"items": {}, "judgments": []},
        {"items": [], "judgments": {}},
    ],
)
def test_parse_rejects_bad_shape(doc):
    with pytest.raises(JudgmentSetError):
        parse_judgment_set(doc)


def test_parse_rejects_duplicate_item_id():
    with pytest.raises(JudgmentSetError, match="duplicate item id"):
        parse_judgment_set(make_doc([item("q1"), item("q1")], []))


def test_parse_rejects_unknown_item_ref():
    with pytest.raises(JudgmentSetError, match="unknown item_id"):
        parse_judgment_set(make_doc([item("q1")], [judgment("q9", "r", "response_a", "tie")]))


def test_parse_rejects_bad_enums():
    with pytest.raises(JudgmentSetError, match="presented_first"):
        parse_judgment_set(make_doc([item("q1")], [judgment("q1", "r", "first", "tie")]))
    with pytest.raises(JudgmentSetError, match="choice"):
        parse_judgment_set(make_doc([item("q1")], [judgment("q1", "r", "response_a", "winner")]))


def test_parse_rejects_blank_strings():
    with pytest.raises(JudgmentSetError, match="rater"):
        parse_judgment_set(make_doc([item("q1")], [judgment("q1", "  ", "response_a", "tie")]))


# -- Krippendorff alpha ----------------------------------------------------


def test_alpha_perfect_agreement_is_one():
    labels = {("r1", "i1"): "a", ("r2", "i1"): "a", ("r1", "i2"): "b", ("r2", "i2"): "b"}
    assert krippendorff_alpha(labels) == pytest.approx(1.0)


def test_alpha_hand_computed_example():
    # 2 raters, 3 items: agree on i1/i2, disagree on i3 -> alpha = 4/9.
    labels = {
        ("r1", "i1"): "a", ("r2", "i1"): "a",
        ("r1", "i2"): "b", ("r2", "i2"): "b",
        ("r1", "i3"): "a", ("r2", "i3"): "b",
    }
    assert krippendorff_alpha(labels) == pytest.approx(4.0 / 9.0)


def test_alpha_total_disagreement():
    labels = {("r1", "i1"): "a", ("r2", "i1"): "b", ("r1", "i2"): "b", ("r2", "i2"): "a"}
    assert krippendorff_alpha(labels) == pytest.approx(-0.5)


def test_alpha_single_category_is_one():
    labels = {("r1", "i1"): "tie", ("r2", "i1"): "tie"}
    assert krippendorff_alpha(labels) == pytest.approx(1.0)


def test_alpha_none_for_single_rater():
    assert krippendorff_alpha({("r1", "i1"): "a"}) is None
    assert krippendorff_alpha({}) is None


def test_alpha_skips_items_with_one_coder():
    labels = {("r1", "i1"): "a", ("r2", "i1"): "b", ("r1", "i2"): "a"}
    # i2 has a single coder -> not pairable; i1 alone gives alpha 0.0.
    assert krippendorff_alpha(labels) == pytest.approx(0.0)
    result = reliability(labels)
    assert result.pairable_items == 1
    assert result.raters == 2


def test_reliability_bands():
    assert reliability({("r1", "i1"): "a", ("r2", "i1"): "a"}).band == "reliable"
    assert reliability({("r1", "i1"): "a", ("r2", "i1"): "b"}).band == "unreliable"
    assert reliability({("r1", "i1"): "a"}).band == "insufficient-raters"


# -- position bias ---------------------------------------------------------


def test_fixture_position_bias():
    items, judgments = load_fixture_parsed()
    result = position_bias(items, judgments)
    # run-2 rows merge into the SAME (rater, item) swap pairs (first occurrence
    # per presentation order wins), so the pooled position numbers are unchanged.
    assert result.pairs == 11
    assert result.flips == 4
    assert result.flip_rate == pytest.approx(4.0 / 11.0)
    flipped = {(row.rater, row.item_id) for row in result.rows if row.flipped}
    assert flipped == {
        ("judge-alpha", "q02"),
        ("judge-alpha", "q04"),
        ("judge-alpha", "q05"),
        ("judge-beta", "q06"),
    }


def test_tie_transition_counts_as_flip():
    items, judgments = parse_judgment_set(
        make_doc([item("q1")], both_orders("q1", "solo", "tie", "response_a"))
    )
    result = position_bias(items, judgments)
    assert result.pairs == 1
    assert result.flips == 1
    assert result.rows[0].first_order_choice == "tie"
    assert result.rows[0].second_order_choice == "response_a"


def test_duplicate_order_first_occurrence_wins():
    items, judgments = parse_judgment_set(
        make_doc(
            [item("q1")],
            [
                judgment("q1", "r", "response_a", "response_a"),
                judgment("q1", "r", "response_a", "response_b"),
                judgment("q1", "r", "response_b", "response_a"),
            ],
        )
    )
    result = position_bias(items, judgments)
    assert result.pairs == 1
    assert result.flips == 0


def test_single_order_pair_excluded():
    items, judgments = parse_judgment_set(
        make_doc([item("q1")], [judgment("q1", "r", "response_a", "response_a")])
    )
    result = position_bias(items, judgments)
    assert result.pairs == 0
    assert result.flip_rate is None


# -- verbosity bias --------------------------------------------------------


def test_fixture_verbosity_rates():
    items, judgments = load_fixture_parsed()
    by_rater = {v.rater: v for v in verbosity_bias(items, judgments)}
    assert by_rater["human-marco"].judged == 7
    assert by_rater["human-marco"].longer_win_rate == pytest.approx(1.0)
    assert by_rater["human-marco"].verdict == "longer-favoring"
    assert by_rater["judge-alpha"].judged == 15
    assert by_rater["judge-alpha"].longer_win_rate == pytest.approx(9.0 / 15.0)
    assert by_rater["judge-alpha"].verdict == "balanced"
    assert by_rater["judge-beta"].judged == 18
    assert by_rater["judge-beta"].longer_win_rate == pytest.approx(11.0 / 18.0)
    assert by_rater["judge-beta"].verdict == "balanced"


def test_verbosity_tie_only_rater_is_no_data():
    items, judgments = parse_judgment_set(
        make_doc([item("q1")], [judgment("q1", "ties-only", "response_a", "tie")])
    )
    entry = verbosity_bias(items, judgments)[0]
    assert entry.verdict == "no-data"
    assert entry.judged == 0
    assert entry.longer_win_rate is None


def test_verbosity_mean_len_delta_sign():
    items, judgments = parse_judgment_set(
        make_doc([item("q1", ra="12345", rb="abcdefgh")], both_orders("q1", "r", "response_b", "response_b"))
    )
    entry = verbosity_bias(items, judgments)[0]
    assert entry.mean_len_delta == pytest.approx(3.0)  # 8 - 5


# -- canonical labels ------------------------------------------------------


def test_canonical_labels_prefer_ab_order():
    from judge_drift_check.model import Judgment

    judgments = [
        Judgment("q1", "r", "response_b", "response_b"),  # BA first in file
        Judgment("q1", "r", "response_a", "response_a"),  # AB wins the tie-break
    ]
    assert canonical_labels(judgments) == {("r", "q1"): "response_a"}


def test_canonical_labels_single_order_used():
    from judge_drift_check.model import Judgment

    judgments = [Judgment("q1", "r", "response_b", "response_b")]
    assert canonical_labels(judgments) == {("r", "q1"): "response_b"}


# -- evaluate / decision ---------------------------------------------------


def test_evaluate_fixture_blocks():
    items, judgments = load_fixture_parsed()
    report = evaluate(items, judgments)
    assert report.decision == DECISION_BLOCK
    assert report.reliability.alpha == pytest.approx(FIXTURE_ALPHA_OVERALL)
    assert report.reliability.band == "unreliable"
    assert report.reliability.pairable_items == 6
    assert {s.code for s in report.signals} == {"POS-001", "REL-001", "VERB-001", "CAL-001", "RUB-001"}
    baseline_cp, run2_cp = report.checkpoints
    assert (baseline_cp.name, baseline_cp.alpha) == ("baseline", pytest.approx(FIXTURE_ALPHA))
    assert baseline_cp.alpha_drift is None
    assert run2_cp.name == "run-2"
    assert run2_cp.alpha == pytest.approx(1.0)
    assert run2_cp.flips == 0 and run2_cp.flip_pairs == 6
    assert run2_cp.alpha_drift == pytest.approx(1.0 - FIXTURE_ALPHA)
    assert run2_cp.mean_longer_win_rate == pytest.approx(1.0)
    assert report.counts == {
        "items": 6,
        "judgments": 43,
        "raters": 3,
        "flip_pairs": 11,
        "flips": 4,
        "signals_block": 5,
        "signals_warn": 0,
        "checkpoints": 2,
    }
    assert report.score == 40 * 5 + 0 * 10 + 4 == 204


def test_evaluate_clean_panel_passes():
    doc = make_doc(
        [item("q1"), item("q2")],
        sum(
            [both_orders(qid, rater, "tie", "tie") for qid in ("q1", "q2") for rater in ("r1", "r2")],
            [],
        ),
    )
    items, judgments = parse_judgment_set(doc)
    report = evaluate(items, judgments)
    assert report.decision == DECISION_PASS
    assert report.signals == []
    assert report.reliability.alpha == pytest.approx(1.0)
    assert report.score == 0


def test_evaluate_warn_path():
    doc = make_doc(
        [item(f"q{i}", ra="same", rb="same") for i in range(1, 7)],
        both_orders("q1", "solo", "response_a", "response_a")
        + both_orders("q2", "solo", "response_a", "response_a")
        + both_orders("q3", "solo", "response_a", "response_a")
        + both_orders("q4", "solo", "response_a", "response_a")
        + both_orders("q5", "solo", "response_a", "response_a")
        + both_orders("q6", "solo", "tie", "response_a"),
    )
    items, judgments = parse_judgment_set(doc)
    report = evaluate(items, judgments)
    assert report.decision == DECISION_WARN
    assert [s.code for s in report.signals] == ["POS-002"]
    assert report.score == 10 + 1


# -- report renderers ------------------------------------------------------


def test_html_is_zero_cdn_and_interactive():
    items, judgments = load_fixture_parsed()
    html = render_html(evaluate(items, judgments))
    assert "<link" not in html
    assert 'src="http' not in html
    assert 'href="http' not in html
    assert "<style>" in html
    assert "<script>" in html
    assert "BLOCK" in html
    assert 'id="swap-search"' in html
    assert 'data-filter="flips"' in html
    assert "FLIP" in html
    assert "<svg" in html
    assert "Position bias per rater" in html
    assert "Calibration drift across judge checkpoints" in html
    assert 'id="calibration-chart"' in html
    assert "Pairwise agreement (rater pairs)" in html
    assert "Rubric-swap sensitivity" in html
    assert render_html(evaluate(items, judgments)) == html  # deterministic


def test_render_json_roundtrips():
    items, judgments = load_fixture_parsed()
    report = evaluate(items, judgments)
    data = json.loads(render_json(report))
    assert data["decision"] == "block"
    assert data["reliability"]["alpha"] == pytest.approx(FIXTURE_ALPHA_OVERALL)
    assert len(data["position"]["rows"]) == 11
    assert {s["code"] for s in data["signals"]} == {"POS-001", "REL-001", "VERB-001", "CAL-001", "RUB-001"}
    assert data["counts"]["checkpoints"] == 2
    assert [c["name"] for c in data["checkpoints"]] == ["baseline", "run-2"]
    assert data["checkpoints"][1]["alpha"] == pytest.approx(1.0)
    assert data["checkpoints"][1]["alpha_drift"] == pytest.approx(1.0 - FIXTURE_ALPHA)
    assert len(data["agreement"]) == 3
    assert len(data["rubrics"]) == 4
    assert data["bootstrap"] is None  # bootstraps=0 disables the interval


# -- CLI -------------------------------------------------------------------


def test_cli_fixture_writes_reports_and_blocks(tmp_path, capsys):
    out = tmp_path / "report.html"
    summary = tmp_path / "summary.json"
    code = run(["--fixture", "--out", str(out), "--json-out", str(summary)])
    assert code == 2
    assert "BLOCK" in out.read_text(encoding="utf-8")
    assert json.loads(summary.read_text(encoding="utf-8"))["decision"] == "block"
    assert "swap pairs" in capsys.readouterr().out


def test_cli_usage_error_rc64(tmp_path, capsys):
    assert run([]) == 64
    assert "error" in capsys.readouterr().err


def test_cli_stdin_clean_passes(tmp_path, monkeypatch):
    doc = make_doc([item("q1")], both_orders("q1", "r", "tie", "tie"))
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(doc)))
    assert run(["-"]) == 0


def test_cli_missing_file_rc64(tmp_path):
    assert run([str(tmp_path / "nope.json")]) == 64


def test_cli_bad_json_rc64(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert run([str(bad)]) == 64


def test_cli_schema_error_rc64(tmp_path):
    doc = tmp_path / "doc.json"
    doc.write_text(json.dumps(make_doc([item("q1")], [judgment("qX", "r", "response_a", "tie")])), encoding="utf-8")
    assert run([str(doc)]) == 64


# -- checkpoints / calibration drift ---------------------------------------


def test_checkpoint_defaults_to_baseline():
    _items, judgments = parse_judgment_set(make_doc([item("q1")], [judgment("q1", "r", "response_a", "tie")]))
    assert judgments[0].checkpoint == "baseline"


def test_checkpoint_ordered_by_first_appearance():
    doc = make_doc(
        [item("q1")],
        [
            judgment("q1", "r", "response_a", "tie"),
            {**judgment("q1", "r", "response_b", "tie"), "checkpoint": "run-9"},
            {**judgment("q1", "s", "response_a", "tie"), "checkpoint": "run-2"},
        ],
    )
    items, judgments = parse_judgment_set(doc)
    assert [j.checkpoint for j in judgments] == ["baseline", "run-9", "run-2"]
    drift = calibration_drift(items, judgments)
    assert [entry.name for entry in drift] == ["baseline", "run-9", "run-2"]
    assert drift[0].alpha_drift is None


def test_parse_rejects_blank_or_nonstring_checkpoint():
    with pytest.raises(JudgmentSetError, match="checkpoint"):
        parse_judgment_set(
            make_doc([item("q1")], [{**judgment("q1", "r", "response_a", "tie"), "checkpoint": "  "}])
        )
    with pytest.raises(JudgmentSetError, match="checkpoint"):
        parse_judgment_set(
            make_doc([item("q1")], [{**judgment("q1", "r", "response_a", "tie"), "checkpoint": 5}])
        )


def test_single_checkpoint_has_no_drift_and_no_cal_signal():
    doc = make_doc(
        [item("q1"), item("q2")],
        both_orders("q1", "r", "tie", "tie") + both_orders("q1", "s", "tie", "tie"),
    )
    items, judgments = parse_judgment_set(doc)
    drift = calibration_drift(items, judgments)
    assert len(drift) == 1
    assert drift[0].name == "baseline" and drift[0].alpha_drift is None
    report = evaluate(items, judgments)
    assert [s.code for s in report.signals if s.code.startswith("CAL")] == []
    assert report.counts["checkpoints"] == 1


def test_calibration_drift_delta_vs_first_checkpoint():
    # baseline: raters r/s agree on q1/q3, disagree on q2 -> alpha 4/9.
    # run-2: both pick response_b everywhere -> alpha 1.0 -> drift 5/9 (block).
    baseline = []
    for qid, r_choice, s_choice in (
        ("q1", "response_a", "response_a"),
        ("q2", "response_a", "response_b"),
        ("q3", "response_b", "response_b"),
    ):
        baseline.append(judgment(qid, "r", "response_a", r_choice))
        baseline.append(judgment(qid, "s", "response_a", s_choice))
    rerun = [
        {**judgment(qid, rater, "response_a", "response_b"), "checkpoint": "run-2"}
        for qid in ("q1", "q2", "q3")
        for rater in ("r", "s")
    ]
    items, judgments = parse_judgment_set(
        make_doc([item("q1"), item("q2"), item("q3")], baseline + rerun)
    )
    drift = calibration_drift(items, judgments)
    assert [entry.name for entry in drift] == ["baseline", "run-2"]
    assert drift[0].alpha == pytest.approx(4.0 / 9.0)
    assert drift[0].alpha_drift is None
    assert drift[0].mean_longer_win_rate == pytest.approx(0.5)  # r 1/3, s 2/3
    assert drift[1].alpha == pytest.approx(1.0)
    assert drift[1].alpha_drift == pytest.approx(1.0 - 4.0 / 9.0)
    assert drift[1].flip_rate is None  # single-order judgments: no swap pairs
    report = evaluate(items, judgments)
    assert "CAL-001" in {s.code for s in report.signals}


def test_tutorial_documents_verified_commands():
    tutorial = (Path(__file__).resolve().parents[1] / "TUTORIAL.md").read_text(encoding="utf-8")
    assert "--fixture" in tutorial
    assert "checkpoint" in tutorial
    assert "exit" in tutorial.lower()


# -- bootstrap CLI flags ----------------------------------------------------


def test_cli_bootstrap_flag_prints_ci(tmp_path, capsys):
    doc = tmp_path / "panel.json"
    doc.write_text(
        json.dumps(
            make_doc(
                [item("q1"), item("q2")],
                sum(
                    [both_orders(qid, rater, "tie", "tie") for qid in ("q1", "q2") for rater in ("r1", "r2")],
                    [],
                ),
            )
        ),
        encoding="utf-8",
    )
    assert run([str(doc), "--bootstrap", "50", "--seed", "7"]) == 0
    out = capsys.readouterr().out
    assert "CI [1.000, 1.000]" in out
    assert "mean kappa 1.000" in out
    assert "rubric max-delta 0.000" in out


def test_cli_negative_bootstrap_rc64(capsys):
    assert run(["-", "--bootstrap", "-1"]) == 64
    assert "--bootstrap must be >= 0" in capsys.readouterr().err


# -- w450: multi-judge rubric tie-break determinism + NaN/missing-score guards --


def test_canonical_labels_multi_judge_is_order_invariant():
    # Two judges flip opposite ways; the AB-order judgment must win for each
    # (rater, item) key no matter how the file interleaves them, and one
    # rater's judgment never overwrites another's (keyed per (rater, item)).
    doc = make_doc([item("q1")], [
        judgment("q1", "r1", "response_a", "response_a"),
        judgment("q1", "r1", "response_b", "response_b"),
        judgment("q1", "r2", "response_a", "response_b"),
        judgment("q1", "r2", "response_b", "response_a"),
    ])
    _items, judgments = parse_judgment_set(doc)
    expected = {("r1", "q1"): "response_a", ("r2", "q1"): "response_b"}
    assert canonical_labels(judgments) == expected
    assert canonical_labels(list(reversed(judgments))) == expected
    assert canonical_labels([judgments[2], judgments[0], judgments[3], judgments[1]]) == expected


def test_canonical_labels_duplicate_order_tiebreak():
    # Same rank twice: the AB branch overwrites, so the LAST occurrence wins.
    doc = make_doc([item("q1")], [
        judgment("q1", "r", "response_a", "response_a"),
        judgment("q1", "r", "response_a", "response_b"),
    ])
    _items, judgments = parse_judgment_set(doc)
    assert canonical_labels(judgments) == {("r", "q1"): "response_b"}

    # BA-only duplicates never trigger the overwrite branch: FIRST occurrence wins.
    doc = make_doc([item("q1")], [
        judgment("q1", "r", "response_b", "response_a"),
        judgment("q1", "r", "response_b", "response_b"),
    ])
    _items, judgments = parse_judgment_set(doc)
    assert canonical_labels(judgments) == {("r", "q1"): "response_a"}


def test_position_bias_duplicate_first_order_wins():
    # A duplicated presentation order is resolved by FIRST occurrence in file
    # order (metrics.position_bias law), so the flip is deterministic.
    doc = make_doc([item("q1")], [
        judgment("q1", "r", "response_a", "response_a"),
        judgment("q1", "r", "response_a", "response_b"),  # duplicate AB: ignored
        judgment("q1", "r", "response_b", "response_b"),
    ])
    items, judgments = parse_judgment_set(doc)
    bias = position_bias(items, judgments)
    assert bias.pairs == 1 and bias.flips == 1
    assert bias.rows[0].first_order_choice == "response_a"
    assert bias.rows[0].second_order_choice == "response_b"


def test_krippendorff_alpha_disjoint_raters_is_none():
    # Several raters, but no item is coded by two of them: nothing pairable,
    # so alpha is None (the NaN guard) instead of a leaky float.
    assert krippendorff_alpha({("r1", "i1"): "a", ("r2", "i2"): "b"}) is None


def test_reliability_single_rater_nan_guard():
    rel = reliability({("r1", "i1"): "a", ("r1", "i2"): "b"})
    assert rel.alpha is None
    assert rel.band == "insufficient-raters"
    assert rel.pairable_items == 0
    assert rel.raters == 1


@pytest.mark.parametrize(
    "judgment_raw, match",
    [
        ({"item_id": "q1", "rater": "r", "presented_first": "response_a", "choice": ""},
         "choice must be a non-empty string"),
        ({"item_id": "q1", "rater": "r", "presented_first": "response_a", "choice": 42},
         "choice must be a non-empty string"),
        ({"item_id": "q1", "rater": "r", "presented_first": "response_a", "choice": "maybe"},
         "choice must be one of"),
        ({"item_id": "q1", "rater": "r", "presented_first": "response_a", "choice": "tie",
          "checkpoint": ""}, "checkpoint must be a non-empty string"),
        ({"item_id": "q1", "rater": "r", "presented_first": "response_a", "choice": "tie",
          "checkpoint": "   "}, "checkpoint must be a non-empty string"),
    ],
)
def test_parse_missing_score_guards(judgment_raw, match):
    with pytest.raises(JudgmentSetError, match=match):
        parse_judgment_set(make_doc([item("q1")], [judgment_raw]))


def test_parse_missing_checkpoint_defaults_to_baseline():
    _items, judgments = parse_judgment_set(
        make_doc([item("q1")], [
            {"item_id": "q1", "rater": "r", "presented_first": "response_a", "choice": "tie"},
        ])
    )
    assert judgments[0].checkpoint == BASELINE_CHECKPOINT
