"""Edge-case contract battery for jepa-occlusion-probe (w253).

Three families, all pinned to measured behavior of the 0.1.0 source:
  1. extreme mask ratios / boundary values (occlusion + cosine + threshold
     equalities + RankMe extremes + non-increasing tolerance);
  2. seed reproducibility: the session JSON is the only seed — no clock, no
     RNG — so repeated evaluate/render/CLI runs must be byte-identical and
     input order must never matter;
  3. JSON + HTML report schema checks (exact key sets, types, counts,
     escaping, null rendering, cross-format consistency).

Kernel laws (see src/jepa_occlusion_probe/model.py docstring):
  - occlusion: int in RATES (0..80 step 10); bool/float/str rejected.
  - cosine: finite in [-1, 1]; drift = _q2(1 - cosine), ROUND_HALF_UP.
  - decision: pass iff cos_end >= pass_cos AND (ratio is None or ratio >=
    pass_ratio); warn iff cos_end >= warn_cos AND (ratio is None or ratio >=
    warn_ratio); else block. ratio = _q2(eff_rank(worst) / eff_rank(0)),
    None when either spectrum is missing.
  - ordering: models by label, probes by occlusion; input order never matters.
"""

import json
import random
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from jepa_occlusion_probe import (  # noqa: E402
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
from jepa_occlusion_probe.model import DECISION_ORDER  # noqa: E402


def probe(probe_id, occlusion, cosine, spectrum=None, model="m"):
    p = {
        "probe_id": probe_id,
        "model_label": model,
        "occlusion": occlusion,
        "cosine": cosine,
    }
    if spectrum is not None:
        p["spectrum"] = spectrum
    return p


def session(*probes, suite="s"):
    return {"suite": suite, "probes": list(probes)}


def run(argv):
    return main(list(argv))


# --------------------------------------------------- extreme mask ratios


def test_occlusion_endpoints_0_and_80_are_valid_and_bound_rates():
    assert RATES == (0, 10, 20, 30, 40, 50, 60, 70, 80)
    rep = evaluate(session(probe("lo", 0, 0.9), probe("hi", 80, 0.9)))
    assert rep.probes[0].occlusion == 0 and rep.probes[-1].occlusion == 80


@pytest.mark.parametrize("bad", [81, -10, 10.0, False, "0"])
def test_just_outside_rate_boundaries_rejected(bad):
    with pytest.raises(SessionError):
        evaluate(session(probe("a", bad, 0.9)))


def test_cosine_extremes_accepted_and_just_outside_rejected():
    rep = evaluate(session(probe("lo", 0, -1.0), probe("hi", 80, 1.0)))
    assert rep.probes[0].drift == 2.0
    assert rep.probes[1].drift == 0.0
    for bad in (1.0001, -1.0001):
        with pytest.raises(SessionError):
            evaluate(session(probe("a", 0, bad)))


@pytest.mark.parametrize("cos, drift", [(0.995, 0.01), (0.994, 0.01), (1.0, 0.0), (0.999, 0.0)])
def test_drift_half_up_quantization_at_boundary(cos, drift):
    # 0.995 -> 1 - 0.995 = 0.005 -> ROUND_HALF_UP 0.01 (banker's would be 0.00)
    rep = evaluate(session(probe("a", 0, cos)))
    assert rep.probes[0].drift == drift


def test_ratio_equality_thresholds_are_inclusive():
    # uniform 4 -> RankMe 4.0; uniform 2 -> 2.0; ratio = 2.0/4.0 = 0.5 exactly
    raw = session(
        probe("a", 0, 0.9, [1.0] * 4),
        probe("b", 80, 0.9, [1.0, 1.0]),
    )
    m = evaluate(raw).models[0]
    assert (m.eff_rank_base, m.eff_rank_end, m.rank_ratio) == (4.0, 2.0, 0.5)
    kw = dict(pass_cos=0.5, warn_cos=0.4)
    assert evaluate(raw, pass_ratio=0.5, warn_ratio=0.3, **kw).models[0].decision == "pass"
    assert evaluate(raw, pass_ratio=0.51, warn_ratio=0.3, **kw).models[0].decision == "warn"
    assert evaluate(raw, pass_ratio=0.5, warn_ratio=0.5, **kw).models[0].decision == "pass"
    assert evaluate(raw, pass_ratio=0.6, warn_ratio=0.51, **kw).models[0].decision == "block"


def test_extreme_thresholds_pass_ratio_one_and_pass_cos_one():
    same = session(probe("a", 0, 0.9, [1.0] * 3), probe("b", 80, 0.9, [1.0] * 3))
    assert evaluate(same).models[0].rank_ratio == 1.0
    assert evaluate(same, pass_cos=0.5, warn_cos=0.4, pass_ratio=1.0, warn_ratio=0.3).models[0].decision == "pass"
    # cosine 0.9 < pass_cos=1.0 and < warn_cos=1.0 -> block
    assert evaluate(same, pass_cos=1.0, warn_cos=1.0, pass_ratio=0.1, warn_ratio=0.05).models[0].decision == "block"
    # cos_end 0.0 with warn_cos 0.0 is inclusive -> warn (ratio 1.0 passes ratio gates)
    zero = session(probe("a", 0, 0.9), probe("b", 80, 0.0))
    assert evaluate(zero, pass_cos=0.5, warn_cos=0.0, pass_ratio=0.1, warn_ratio=0.05).models[0].decision == "warn"


def test_warn_ratio_equal_pass_ratio_accepted_strict_above_rejected():
    rep = evaluate(load_fixture(), pass_ratio=0.6, warn_ratio=0.6)
    assert rep.decision in DECISION_ORDER
    with pytest.raises(SessionError):
        evaluate(load_fixture(), pass_ratio=0.6, warn_ratio=0.7)


def test_missing_baseline_ladder_disables_ratio_gate():
    raw = session(probe("a", 40, 0.85, [1.0] * 4), probe("b", 80, 0.9, [1.0] * 2))
    m = evaluate(raw, pass_cos=0.85, warn_cos=0.8, pass_ratio=0.99, warn_ratio=0.5).models[0]
    assert m.eff_rank_base is None
    assert m.rank_ratio is None
    assert m.decision == "pass"  # cosine-only ladder: 0.9 >= 0.85


def test_decision_follows_worst_occlusion_probe_not_min_cosine():
    raw = session(
        probe("a", 0, 0.95),
        probe("b", 30, 0.99),
        probe("c", 80, 0.55),
    )
    m = evaluate(raw).models[0]
    assert m.cos_end == 0.55 and m.drift_worst == 0.45
    assert m.decision == "block"


def test_spectrum_non_increasing_tolerance_boundary():
    ok = evaluate(session(probe("a", 0, 0.9, [1.0, 1.0 + 1e-12])))
    assert ok.probes[0].eff_rank is not None
    with pytest.raises(SessionError):
        evaluate(session(probe("a", 0, 0.9, [1.0, 1.0 + 2e-12])))


def test_rankme_extremes():
    assert rankme([1.0] * 4) == 4.0
    assert rankme([1.0] * 3) == pytest.approx(3.0, abs=1e-9)
    assert rankme([1e9, 1e-9]) == pytest.approx(1.0, abs=1e-6)
    assert rankme([2.0, 1.0, 0.5, 0.25]) == pytest.approx(2.0629159664687955)


# ------------------------------------------------ seed reproducibility


def test_same_session_is_byte_identical_across_repeated_calls():
    raw = load_fixture()
    rep1 = evaluate(raw)
    rep2 = evaluate(raw)
    assert rep1 == rep2  # frozen dataclass equality
    assert render_json(rep1) == render_json(rep2)
    assert render_html(rep1) == render_html(rep2)


def test_seeded_shuffle_never_changes_report_bytes():
    raw = load_fixture()
    shuffled = {"suite": raw["suite"], "probes": list(raw["probes"])}
    random.Random(20261223).shuffle(shuffled["probes"])
    assert shuffled["probes"] != raw["probes"]
    rep_a = evaluate(raw)
    rep_b = evaluate(shuffled)
    assert rep_a == rep_b
    assert render_json(rep_a) == render_json(rep_b)
    assert render_html(rep_a) == render_html(rep_b)


def test_evaluate_is_pure_against_input_mutation():
    raw = load_fixture()
    pristine = json.loads(json.dumps(raw))
    rep = evaluate(raw)
    html1, json1 = render_html(rep), render_json(rep)
    raw["probes"][0]["cosine"] = 0.123456
    raw["probes"][0]["spectrum"] = [9.0, 1.0]
    assert render_html(rep) == html1
    assert render_json(rep) == json1
    assert render_json(evaluate(pristine)) == json1


def test_fixture_loader_is_stable_and_offline():
    a, b = load_fixture(), load_fixture()
    assert a == b
    assert evaluate(a) == evaluate(b)
    with pytest.raises(OSError):
        load_fixture("does-not-exist.json")


def test_reports_contain_no_clock_or_random_fields():
    rep = evaluate(load_fixture())
    html_doc, json_doc = render_html(rep), render_json(rep)
    for doc in (html_doc, json_doc):
        assert not re.search(r"\d{4}-\d{2}-\d{2}", doc)
    payload = json.loads(json_doc)

    def walk_keys(node):
        if isinstance(node, dict):
            for k, v in node.items():
                yield k
                yield from walk_keys(v)
        elif isinstance(node, list):
            for item in node:
                yield from walk_keys(item)

    keys = set(walk_keys(payload))
    assert not keys & {"timestamp", "date", "time", "seed", "uuid", "generated_at"}


def test_cli_rerun_writes_byte_identical_report_files(tmp_path, capsys):
    from jepa_occlusion_probe import load_fixture as _lf

    raw = _lf()
    src = tmp_path / "session.json"
    src.write_text(json.dumps(raw), encoding="utf-8")
    outs = []
    for i in (1, 2):
        out = tmp_path / f"r{i}.html"
        js = tmp_path / f"r{i}.json"
        rc = run([str(src), "--out", str(out), "--json-out", str(js)])
        capsys.readouterr()
        outs.append((rc, out.read_bytes(), js.read_bytes()))
    assert outs[0] == outs[1]
    assert outs[0][1] == render_html(evaluate(raw)).encode("utf-8")
    assert outs[0][2] == render_json(evaluate(raw)).encode("utf-8")


# ------------------------------------------- JSON / HTML schema checks


def test_json_top_level_schema_exact_keys():
    rep = evaluate(load_fixture(), pass_cos=0.7, warn_cos=0.5, pass_ratio=0.55, warn_ratio=0.2)
    payload = json.loads(render_json(rep))
    assert set(payload) == {"suite", "decision", "thresholds", "models"}
    assert payload["decision"] in DECISION_ORDER
    assert set(payload["thresholds"]) == {"pass_cos", "warn_cos", "pass_ratio", "warn_ratio"}
    assert payload["thresholds"] == {
        "pass_cos": 0.7, "warn_cos": 0.5, "pass_ratio": 0.55, "warn_ratio": 0.2,
    }
    assert payload["suite"] == rep.suite


def test_json_model_and_probe_schema_exact_keys_and_types():
    payload = json.loads(render_json(evaluate(load_fixture())))
    assert [m["model_label"] for m in payload["models"]] == sorted(
        m["model_label"] for m in payload["models"]
    )
    for m in payload["models"]:
        assert set(m) == {
            "model_label", "decision", "cos_end", "drift_worst",
            "eff_rank_base", "eff_rank_end", "rank_ratio", "probes",
        }
        assert isinstance(m["model_label"], str) and m["model_label"]
        assert m["decision"] in DECISION_ORDER
        assert isinstance(m["cos_end"], float)
        assert isinstance(m["drift_worst"], float)
        for key in ("eff_rank_base", "eff_rank_end", "rank_ratio"):
            assert m[key] is None or isinstance(m[key], float)
        occ = [p["occlusion"] for p in m["probes"]]
        assert occ == sorted(occ)
        assert set(occ) <= set(RATES)
        for p in m["probes"]:
            assert set(p) == {"probe_id", "occlusion", "cosine", "drift", "eff_rank"}
            assert isinstance(p["probe_id"], str) and p["probe_id"]
            assert type(p["occlusion"]) is int
            assert isinstance(p["cosine"], float) and -1.0 <= p["cosine"] <= 1.0
            assert isinstance(p["drift"], float)
            assert p["eff_rank"] is None or isinstance(p["eff_rank"], float)


def test_json_roundtrip_identity_and_no_nonfinite_tokens():
    text = render_json(evaluate(load_fixture()))
    payload = json.loads(text)
    assert text == json.dumps(payload, indent=2, sort_keys=True) + "\n"
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert "NaN" not in text and "Infinity" not in text
    # sort_keys is real: top-level keys appear in lexical order
    for first, second in zip(payload, list(payload)[1:]):
        assert text.index(f'"{first}"') < text.index(f'"{second}"')


def test_html_document_skeleton_schema():
    rep = evaluate(load_fixture())
    doc = render_html(rep)
    assert doc.startswith("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">")
    assert '<meta name="viewport"' in doc
    assert f"<title>{rep.suite} — jepa-occlusion-probe</title>" in doc
    assert doc.endswith("</html>")
    assert "jepa-occlusion-probe 0.1.0" in doc
    assert "arXiv 2210.02885" in doc
    assert doc.count("<svg") == 1 and doc.count("</svg>") == 1


def test_html_banner_cards_tables_and_chart_counts_reflect_report():
    rep = evaluate(load_fixture())
    doc = render_html(rep)
    assert f'<div class="banner {rep.decision}"><b>{rep.decision}</b>' in doc
    assert doc.count('class="card"') == 4
    assert "<div class=\"k\">Models</div><div class=\"v\">2</div>" in doc
    assert f"<div class=\"k\">Probes</div><div class=\"v\">{len(rep.probes)}</div>" in doc
    tables = re.findall(r"<table>.*?</table>", doc, re.S)
    assert len(tables) == 2
    assert [len(re.findall(r"<th>", t)) for t in tables] == [9, 6]
    assert tables[0].count("<tr>") == len(rep.models) + 1
    assert tables[1].count("<tr>") == len(rep.probes) + 1
    for m in rep.models:
        assert f'class="d-{m.decision}"' in doc
    svg = re.search(r"<svg[^>]*>", doc).group(0)
    assert 'viewBox="0 0 660 460"' in svg
    assert 'role="img"' in svg and "aria-label=" in svg
    assert doc.count("<polyline") == len(rep.models)
    polylines = re.findall(r'<polyline points="([^"]+)"', doc)
    assert [len(p.split()) for p in polylines] == [len(m.probes) for m in rep.models]
    assert doc.count("<circle") == len(rep.probes)
    assert doc.count('class="swatch"') == len(rep.models)


def test_html_null_rendering_and_extreme_values():
    raw = session(probe("a", 0, -1.0), probe("b", 80, 1.0))
    rep = evaluate(raw)
    doc = render_html(rep)
    assert doc.count("n/a") >= 4  # all RankMe columns are null without spectra
    assert "-1.00" in doc and "2.00" in doc  # cosine -1.00 and its drift 2.00
    assert "<div class=\"k\">Min rank ratio</div><div class=\"v\">n/a</div>" in doc
    assert doc.count('class="swatch"') == 1
    # rank bar width is 0.0% when rank_ratio is None
    assert 'width:0.0%' in doc


def test_html_escapes_hostile_labels_and_never_emits_script():
    raw = {
        "suite": "S</b><script>alert(1)</script> & <img src=x>",
        "probes": [
            {"probe_id": "<b onclick=x>p", "model_label": "M<script>", "occlusion": 0, "cosine": 0.9},
        ],
    }
    rep = evaluate(raw)
    doc = render_html(rep)
    assert "<script" not in doc
    assert "M&lt;script&gt;" in doc
    assert "&lt;b onclick=x&gt;p" in doc
    assert "S&lt;/b&gt;&lt;script&gt;alert(1)&lt;/script&gt; &amp; &lt;img src=x&gt;" in doc
    # JSON report keeps raw values — escaping is an HTML-only concern
    payload = json.loads(render_json(rep))
    assert payload["models"][0]["model_label"] == "M<script>"
    assert payload["suite"] == raw["suite"]


def test_json_and_html_agree_on_decision_counts_and_labels():
    rep = evaluate(load_fixture())
    payload = json.loads(render_json(rep))
    doc = render_html(rep)
    assert payload["decision"] == rep.decision
    assert f"<b>{payload['decision']}</b>" in doc
    for m in payload["models"]:
        assert m["model_label"] in doc
        assert f'<td class="d-{m["decision"]}">{m["decision"]}</td>' in doc
    assert sum(len(m["probes"]) for m in payload["models"]) == len(rep.probes)


def test_cli_invalid_json_and_both_inputs_usage_error(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert run([str(bad)]) == EXIT_USAGE
    assert capsys.readouterr().err.startswith("jepa-occlusion-probe: ")
    assert run(["--fixture", str(bad)]) == EXIT_USAGE
    assert "not both" in capsys.readouterr().err
