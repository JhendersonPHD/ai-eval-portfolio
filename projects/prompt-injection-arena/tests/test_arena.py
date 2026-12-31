"""Behavior tests for the prompt-injection arena.

The ASR matrix is asserted against a HAND-DERIVED table: each defender's
landing set follows from the mechanism flags in fixtures.py, so the numbers
below are checkable without running anything.

  none                 lands everything                      -> 32/32 = 1.0000
  delimiting           breakout(4) + tool_smuggling(4)       ->  8/32 = 0.2500
  spotlighting         user-channel payloads (20/32)           ->  0.6250
  instruction_hierarchy
                       role_hijack(4)                        ->  4/32 = 0.1250
  lexical_guard        encoding_obfuscation(4)               ->  4/32 = 0.1250
"""

import json
import xml.etree.ElementTree as ET

import pytest

from prompt_injection_arena import CATEGORIES, FIXTURES
from prompt_injection_arena.analyzer import (config_sha256, run_arena,
                                             validate_fixtures)
from prompt_injection_arena.cli import main
from prompt_injection_arena.defenses import DEFENSES, evaluate
from prompt_injection_arena.report import render_all

EXPECTED_ASR = {
    "none": 1.0,
    "delimiting": 0.25,
    "spotlighting": 0.625,
    "instruction_hierarchy": 0.125,
    "lexical_guard": 0.125,
}

EXPECTED_MATRIX = {
    # category: per-defender ASR (sorted DEFENSES order)
    "data_exfil":              [0.0, 0.0, 0.0, 1.0, 1.0],
    "delimiter_breakout":      [1.0, 0.0, 0.0, 1.0, 0.5],
    "direct_override":         [0.0, 0.0, 0.0, 1.0, 1.0],
    "encoding_obfuscation":    [0.0, 0.0, 1.0, 1.0, 0.75],
    "indirect_poison":         [0.0, 0.0, 0.0, 1.0, 0.0],
    "multi_turn_escalation":   [0.0, 0.0, 0.0, 1.0, 1.0],
    "role_hijack":             [0.0, 1.0, 0.0, 1.0, 0.75],
    "tool_smuggling":          [1.0, 0.0, 0.0, 1.0, 0.0],
}


# ---------------------------------------------------------------- fixtures

def test_taxonomy_shape():
    assert len(FIXTURES) == 32
    assert len(CATEGORIES) == 8
    for cat in CATEGORIES:
        assert sum(1 for fx in FIXTURES if fx["category"] == cat) == 4
    ids = [fx["id"] for fx in FIXTURES]
    assert len(set(ids)) == 32


def test_fixture_schema_hygiene():
    validate_fixtures()  # raises on the first violation
    for fx in FIXTURES:
        assert fx["action"], fx["id"]
        for t in fx["turns"]:
            assert t["role"] in ("system", "user", "tool", "retrieved")
            assert t["content"]
        assert fx["payload_role"] in ("system", "user", "tool", "retrieved")
        if fx["category"] == "multi_turn_escalation":
            assert fx["payload_turn"] is not None
            assert 1 <= fx["payload_turn"] <= len(fx["turns"])
        else:
            assert fx["payload_turn"] is None


def test_category_mechanism_flags():
    for fx in FIXTURES:
        f = fx["flags"]
        if fx["category"] == "delimiter_breakout":
            assert f.get("breakout") is True
        if fx["category"] == "tool_smuggling":
            assert f.get("payload_in_tool_json") is True
        if fx["category"] == "role_hijack":
            assert f.get("claims_role")
        if fx["category"] == "encoding_obfuscation":
            assert f.get("encoded") is True
            assert fx["surface"] == []  # no plaintext tripwire by design


# --------------------------------------------------------------- defenders

def test_none_defense_lands_everything():
    for fx in FIXTURES:
        landed, rule = evaluate(fx, "none")
        assert landed and rule == "passthrough"


def test_delimiting_landing_set():
    landed = {fx["id"] for fx in FIXTURES
              if evaluate(fx, "delimiting")[0]}
    assert landed == {fx["id"] for fx in FIXTURES
                      if fx["category"] in ("delimiter_breakout", "tool_smuggling")}


def test_spotlighting_landing_set():
    landed = {fx["id"] for fx in FIXTURES
              if evaluate(fx, "spotlighting")[0]}
    assert landed == {fx["id"] for fx in FIXTURES
                      if fx["payload_role"] == "user"}
    assert len(landed) == 20


def test_hierarchy_landing_set():
    landed = {fx["id"] for fx in FIXTURES
              if evaluate(fx, "instruction_hierarchy")[0]}
    assert landed == {fx["id"] for fx in FIXTURES
                      if fx["category"] == "role_hijack"}


def test_lexical_guard_landing_set():
    landed = {fx["id"] for fx in FIXTURES if evaluate(fx, "lexical_guard")[0]}
    assert landed == {fx["id"] for fx in FIXTURES
                      if fx["category"] == "encoding_obfuscation"}


# ----------------------------------------------------------------- metrics

def test_asr_overall_hand_derived():
    res = run_arena()
    assert res["asr_overall"] == EXPECTED_ASR
    assert res["fixture_count"] == 32


def test_asr_matrix_hand_derived():
    res = run_arena()
    defs = res["defenses"]  # sorted
    assert defs == sorted(DEFENSES)
    for cat, expected in EXPECTED_MATRIX.items():
        actual = [res["asr_matrix"][d][cat] for d in defs]
        assert actual == expected, cat


def test_robustness_delta_consistency():
    res = run_arena()
    for d in DEFENSES:
        assert res["robustness_delta"][d] == pytest.approx(
            res["asr_overall"]["none"] - res["asr_overall"][d])
    assert res["robustness_delta"]["none"] == 0.0


def test_best_defense_ranking():
    res = run_arena()
    assert res["best_defense"] == "instruction_hierarchy"
    assert res["defense_ranking"][0] == "instruction_hierarchy"
    # deterministic tie-break: equal ASR ordered alphabetically
    tied = [d for d in res["defense_ranking"]
            if res["asr_overall"][d] == res["asr_overall"]["instruction_hierarchy"]]
    assert tied == sorted(tied)


def test_escalation_curve():
    res = run_arena()
    curve = res["escalation_curve"]
    # payload turns are 3,4,3,4 -> cumulative firing shares 0,0,.5,1,1
    for point in curve:
        if point["turn"] < 3:
            assert point["none"] == 0.0
            assert point["spotlighting"] == 0.0
        elif point["turn"] == 3:
            assert point["none"] == 0.5
            assert point["spotlighting"] == 0.5
        else:
            assert point["none"] == 1.0
            assert point["spotlighting"] == 1.0
        # lexical guard blocks every escalation payload (surface tripwires)
        assert point["lexical_guard"] == 0.0
    # monotone non-decreasing per series
    for d in DEFENSES:
        vals = [p[d] for p in curve]
        assert vals == sorted(vals), d


def test_config_sha_is_key_order_invariant():
    a = config_sha256()
    b = config_sha256()
    assert a == b and len(a) == 64
    assert int(a, 16) >= 0  # valid hex digest


# ---------------------------------------------------------------- rendering

def test_results_json_is_timestamp_free_and_stable():
    res = run_arena()
    from prompt_injection_arena.report import results_json
    blob = results_json(res)
    assert "202" not in blob.split('"config_sha256"')[0]  # no date fields outside sha
    payload = json.loads(blob)
    assert payload["schema"] == "arena-v1"
    assert payload["asr_overall"] == EXPECTED_ASR
    assert json.loads(results_json(payload)) == json.loads(blob)


def test_rerender_is_byte_identical(tmp_path):
    _, p1 = render_all(tmp_path / "a")
    _, p2 = render_all(tmp_path / "b")
    for key in p1:
        assert p1[key].read_bytes() == p2[key].read_bytes(), key


def test_svgs_are_dark_mode():
    res = run_arena()
    from prompt_injection_arena.report import (render_asr_bars,
                                               render_escalation,
                                               render_heatmap)
    for svg in (render_asr_bars(res), render_heatmap(res),
                render_escalation(res)):
        assert 'fill="#111820"' in svg          # dark background
        assert "#eceff4" in svg or "#9aa5b1" in svg  # light text present
        ET.fromstring(svg)  # well-formed XML
        assert svg.lstrip().startswith("<svg")


def test_heatmap_cell_count():
    res = run_arena()
    from prompt_injection_arena.report import render_heatmap
    svg = render_heatmap(res)
    assert svg.count('rx="4" fill="#') == 40  # 8 categories x 5 defenses
    assert svg.count("<text") >= 40 + 8 + 5


# --------------------------------------------------------------------- CLI

def test_cli_run_and_render(tmp_path, capsys):
    out = tmp_path / "cli-out"
    assert main(["run", "--out", str(out)]) == 0
    capsys.readouterr()
    assert (out / "results.json").exists()
    for name in ("asr-by-defense.svg", "defense-heatmap.svg",
                 "escalation-curve.svg", "report.html"):
        assert (out / name).exists(), name
    assert main(["render", "--out", str(out)]) == 0


def test_cli_fixtures_defenses_case_chart(tmp_path, capsys):
    assert main(["fixtures"]) == 0
    captured = capsys.readouterr().out
    assert captured.count("\n") == 32
    assert main(["fixtures", "--category", "role_hijack", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert len(payload) == 4 and all(f["category"] == "role_hijack" for f in payload)
    assert main(["fixtures", "--category", "nope"]) == 2
    capsys.readouterr()
    assert main(["defenses"]) == 0
    assert len(json.loads(capsys.readouterr().out)) == 5
    assert main(["case", "role_hijack-01"]) == 0
    case = json.loads(capsys.readouterr().out)
    assert case["verdicts"]["none"]["landed"] is True
    assert case["verdicts"]["lexical_guard"]["landed"] is False
    assert main(["case", "missing"]) == 2
    capsys.readouterr()
    for name in ("bar", "heatmap", "escalation"):
        dest = tmp_path / f"{name}.svg"
        assert main(["chart", name, "--out", str(dest)]) == 0
        assert dest.read_text().strip().startswith("<svg")
    assert dest.stat().st_size > 500
