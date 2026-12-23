"""Single-file bounded suite for jepa-occlusion-probe (w572 pins).

Run ONLY this file: /usr/bin/python3 -m pytest tests/test_jepa_occlusion_probe.py -q
"""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from jepa_occlusion_probe import (  # noqa: E402
    DEFAULT_PASS_COS,
    DEFAULT_PASS_RATIO,
    DEFAULT_WARN_COS,
    DEFAULT_WARN_RATIO,
    EXIT_USAGE,
    RATES,
    SessionError,
    evaluate,
    load_fixture,
    rankme,
    render_html,
    render_json,
)
from jepa_occlusion_probe.cli import main  # noqa: E402


def fixture_raw():
    return load_fixture()


def fixture_report(**kwargs):
    return evaluate(fixture_raw(), **kwargs)


def run(argv):
    return main(list(argv))


# ---------------------------------------------------------------- fixture shape


def test_fixture_shape_and_ordering():
    rep = fixture_report()
    assert rep.suite == "jepa-occlusion-demo"
    assert len(rep.probes) == 18
    assert [m.model_label for m in rep.models] == ["jepa-base", "jepa-weak"]
    for m in rep.models:
        assert [p.occlusion for p in m.probes] == list(RATES)
        assert len(m.probes) == 9
    # probes globally sorted by (model_label, occlusion)
    assert list(rep.probes) == sorted(rep.probes, key=lambda p: (p.model_label, p.occlusion))


# ------------------------------------------------------------------ model pins


def test_base_model_is_robust_and_passes():
    base = fixture_report().models[0]
    assert base.model_label == "jepa-base"
    assert base.cos_end == 0.86
    assert base.drift_worst == 0.14
    assert base.eff_rank_base == 5.09
    assert base.eff_rank_end == 4.71
    assert base.rank_ratio == 0.93
    assert base.decision == "pass"
    assert [p.drift for p in base.probes] == [0.01, 0.02, 0.03, 0.05, 0.07, 0.09, 0.11, 0.13, 0.14]


def test_weak_model_collapses_and_blocks():
    rep = fixture_report()
    weak = rep.models[1]
    assert rep.decision == "block"  # overall = worst per-model decision
    assert weak.model_label == "jepa-weak"
    assert weak.cos_end == 0.41
    assert weak.drift_worst == 0.59
    assert weak.eff_rank_base == 5.09
    assert weak.eff_rank_end == 3.29
    assert weak.rank_ratio == 0.65
    assert weak.decision == "block"  # 0.41 < warn_cos 0.60
    assert [p.drift for p in weak.probes] == [0.02, 0.05, 0.10, 0.17, 0.25, 0.34, 0.43, 0.52, 0.59]


def test_rankme_laws():
    assert rankme([1.0] * 8) == pytest.approx(8.0)
    assert rankme([1.0] * 4) == pytest.approx(4.0)
    assert rankme([1.0, 0.01, 0.01, 0.01, 0.01]) < 1.1  # collapsed
    assert rankme([2.0] * 3) == pytest.approx(3.0)  # scale-invariant
    with pytest.raises(SessionError):
        rankme([0.0, 0.0])


def test_drift_is_half_up_quantized():
    raw = {"suite": "d", "probes": [{"probe_id": "a", "model_label": "m", "occlusion": 0, "cosine": 0.333}]}
    probe = evaluate(raw).probes[0]
    assert probe.drift == 0.67  # 1 - 0.333 = 0.667 -> HALF_UP 0.01
    assert probe.eff_rank is None  # no spectrum


# --------------------------------------------------------------- validation laws

MUTATIONS = {
    "not-a-dict": lambda r: "x",
    "missing-suite": lambda r: {k: v for k, v in r.items() if k != "suite"},
    "empty-suite": lambda r: {**r, "suite": "  "},
    "missing-probes": lambda r: {k: v for k, v in r.items() if k != "probes"},
    "empty-probes": lambda r: {**r, "probes": []},
    "probes-not-list": lambda r: {**r, "probes": {}},
    "probe-not-dict": lambda r: {**r, "probes": [42]},
    "missing-probe-id": lambda r: {**r, "probes": [{k: v for k, v in r["probes"][0].items() if k != "probe_id"}]},
    "missing-model-label": lambda r: {**r, "probes": [{k: v for k, v in r["probes"][0].items() if k != "model_label"}]},
    "missing-occlusion": lambda r: {**r, "probes": [{k: v for k, v in r["probes"][0].items() if k != "occlusion"}]},
    "missing-cosine": lambda r: {**r, "probes": [{k: v for k, v in r["probes"][0].items() if k != "cosine"}]},
    "blank-probe-id": lambda r: {**r, "probes": [{**r["probes"][0], "probe_id": "  "}]},
    "blank-model-label": lambda r: {**r, "probes": [{**r["probes"][0], "model_label": ""}]},
    "occlusion-15": lambda r: {**r, "probes": [{**r["probes"][0], "occlusion": 15}]},
    "occlusion-90": lambda r: {**r, "probes": [{**r["probes"][0], "occlusion": 90}]},
    "occlusion-str": lambda r: {**r, "probes": [{**r["probes"][0], "occlusion": "40"}]},
    "occlusion-bool": lambda r: {**r, "probes": [{**r["probes"][0], "occlusion": True}]},
    "occlusion-float": lambda r: {**r, "probes": [{**r["probes"][0], "occlusion": 40.0}]},
    "cosine-high": lambda r: {**r, "probes": [{**r["probes"][0], "cosine": 1.5}]},
    "cosine-low": lambda r: {**r, "probes": [{**r["probes"][0], "cosine": -1.2}]},
    "cosine-str": lambda r: {**r, "probes": [{**r["probes"][0], "cosine": "x"}]},
    "cosine-bool": lambda r: {**r, "probes": [{**r["probes"][0], "cosine": True}]},
    "spectrum-short": lambda r: {**r, "probes": [{**r["probes"][0], "spectrum": [1.0]}]},
    "spectrum-zero": lambda r: {**r, "probes": [{**r["probes"][0], "spectrum": [1.0, 0.0]}]},
    "spectrum-rising": lambda r: {**r, "probes": [{**r["probes"][0], "spectrum": [0.1, 0.9]}]},
    "spectrum-bool": lambda r: {**r, "probes": [{**r["probes"][0], "spectrum": [1.0, 0.5, True]}]},
    "spectrum-str": lambda r: {**r, "probes": [{**r["probes"][0], "spectrum": ["a", "b"]}]},
    "spectrum-not-list": lambda r: {**r, "probes": [{**r["probes"][0], "spectrum": "abc"}]},
    "dup-probe-id": lambda r: {**r, "probes": r["probes"] + [{**r["probes"][0], "occlusion": 10, "probe_id": r["probes"][0]["probe_id"]}]},
    "dup-model-rate": lambda r: {**r, "probes": r["probes"] + [{**r["probes"][0], "probe_id": "zz"}]},
}


@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_validation_battery(name):
    raw = MUTATIONS[name](fixture_raw())
    with pytest.raises(SessionError):
        evaluate(raw)


def test_extras_tolerated_and_threshold_laws():
    raw = fixture_raw()
    raw["agent"] = "probe-harness"
    raw["probes"][0]["note"] = "ignored"
    assert evaluate(raw).decision == "block"
    with pytest.raises(SessionError):
        evaluate(fixture_raw(), warn_cos=0.9)   # warn > pass
    with pytest.raises(SessionError):
        evaluate(fixture_raw(), warn_ratio=0.8)  # warn > pass
    with pytest.raises(SessionError):
        evaluate(fixture_raw(), pass_cos=1.5)    # outside [0, 1]


# ------------------------------------------------------------- decision ladder


def test_decision_ladder_follows_thresholds():
    assert fixture_report().decision == "block"
    assert fixture_report(pass_cos=0.40, warn_cos=0.30, pass_ratio=0.10, warn_ratio=0.05).decision == "pass"
    assert fixture_report(pass_cos=0.45, warn_cos=0.30, pass_ratio=0.10, warn_ratio=0.05).decision == "warn"


def test_ratio_law_can_block_a_passing_cosine():
    # cosine law alone would pass both; the ratio law demotes jepa-weak (0.65)
    rep = fixture_report(pass_cos=0.30, warn_cos=0.25, pass_ratio=0.70, warn_ratio=0.60)
    by_label = {m.model_label: m for m in rep.models}
    assert by_label["jepa-base"].decision == "pass"   # ratio 0.93 >= 0.70
    assert by_label["jepa-weak"].decision == "warn"   # cos 0.41 >= 0.25 but ratio 0.65 < 0.70, >= 0.60
    assert rep.decision == "warn"


def test_zero_state_single_baseline_probe():
    raw = {"suite": "z", "probes": [{"probe_id": "a", "model_label": "m", "occlusion": 0, "cosine": 0.9}]}
    rep = evaluate(raw)
    assert rep.decision == "pass"
    assert rep.models[0].cos_end == 0.9
    assert rep.models[0].rank_ratio is None
    assert rep.models[0].eff_rank_end is None
    assert rep.probes[0].drift == 0.1
    assert rep.probes[0].eff_rank is None


def test_ordering_and_determinism_across_permutations():
    rep = fixture_report()
    shuffled = fixture_raw()
    shuffled["probes"] = list(reversed(shuffled["probes"]))
    rep2 = evaluate(shuffled)
    assert [(p.model_label, p.occlusion, p.probe_id) for p in rep.probes] == [
        (p.model_label, p.occlusion, p.probe_id) for p in rep2.probes
    ]
    assert render_html(rep) == render_html(rep2)
    assert render_json(rep) == render_json(rep2)


# ---------------------------------------------------------------------- reports


def test_report_is_zero_cdn_and_escapes():
    rep = fixture_report()
    doc = render_html(rep)
    assert "<link" not in doc
    assert "<script" not in doc
    assert 'src="http' not in doc and "href=\"http" not in doc
    assert doc.count("<svg") == 1
    assert doc.count("<polyline") == 2
    assert doc.count("<circle") == 18
    assert '<b>block</b>' in doc
    assert "jepa-occlusion-demo" in doc
    assert "arXiv 2210.02885" in doc
    raw = {"suite": "A & B <c>", "probes": [
        {"probe_id": "x & y", "model_label": "M <1>", "occlusion": 0, "cosine": 0.9},
    ]}
    esc = render_html(evaluate(raw))
    assert "A &amp; B &lt;c&gt;" in esc
    assert "x &amp; y" in esc
    assert "M &lt;1&gt;" in esc


def test_json_report_laws():
    rep = fixture_report()
    text = render_json(rep)
    payload = json.loads(text)
    assert payload["suite"] == "jepa-occlusion-demo"
    assert payload["decision"] == "block"
    assert payload["thresholds"]["pass_cos"] == DEFAULT_PASS_COS
    assert payload["thresholds"]["warn_cos"] == DEFAULT_WARN_COS
    assert payload["thresholds"]["pass_ratio"] == DEFAULT_PASS_RATIO
    assert payload["thresholds"]["warn_ratio"] == DEFAULT_WARN_RATIO
    assert [m["model_label"] for m in payload["models"]] == ["jepa-base", "jepa-weak"]
    weak = payload["models"][1]
    assert weak["cos_end"] == 0.41 and weak["drift_worst"] == 0.59
    assert weak["rank_ratio"] == 0.65
    assert [p["occlusion"] for p in weak["probes"]] == list(RATES)
    assert text.endswith("\n")


# -------------------------------------------------------------------------- CLI


def test_cli_exit_codes_and_outputs(capsys, tmp_path):
    out = tmp_path / "report.html"
    js = tmp_path / "summary.json"
    assert run(["--fixture", "--out", str(out), "--json-out", str(js)]) == 2  # block
    captured = capsys.readouterr()
    assert "BLOCK: jepa-occlusion-demo" in captured.out
    assert "cos@80=0.41" in captured.out and "rank-ratio=0.65" in captured.out
    assert out.exists() and '<b>block</b>' in out.read_text(encoding="utf-8")
    assert js.exists() and json.loads(js.read_text(encoding="utf-8"))["decision"] == "block"


def test_cli_thresholds_flip_the_exit_code(capsys):
    assert run(["--fixture", "--pass-cos", "0.40", "--warn-cos", "0.30",
                "--pass-ratio", "0.10", "--warn-ratio", "0.05"]) == 0
    assert "PASS: jepa-occlusion-demo" in capsys.readouterr().out


def test_cli_usage_errors_and_version(capsys):
    assert run([]) == EXIT_USAGE
    assert run(["missing-file.json"]) == EXIT_USAGE
    assert run(["--fixture", "extra.json"]) == EXIT_USAGE
    bad = capsys.readouterr()
    assert "jepa-occlusion-probe:" in bad.err
    assert run(["--fixture", "--warn-cos", "0.9"]) == EXIT_USAGE
    assert run(["--version"]) == 0
    assert capsys.readouterr().out.strip() == "jepa-occlusion-probe 0.1.0"


def test_cli_stdin_session(capsys, monkeypatch):
    import io

    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(fixture_raw())))
    assert run(["-"]) == 2
    assert "jepa-occlusion-demo" in capsys.readouterr().out
