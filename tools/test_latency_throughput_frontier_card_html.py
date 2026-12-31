#!/usr/bin/env python3
"""test_latency_throughput_frontier_card_html.py — behaviour pins for the
wave-124 latency/throughput frontier cards under a latency SLO.

House conventions: importlib spec load (unique module name), tmp_path + capsys
for CLI pins, no network, no clock. Every pin states a consumer-visible fact:
an axis direction, a dominance set, an SLO verdict, a rank, a contrast floor,
an offline guarantee — never a re-statement of the implementation.
"""
from __future__ import annotations

import importlib.util
import json
import re
from fractions import Fraction
from pathlib import Path

import pytest

TOOL = (Path(__file__).resolve().parent
        / "latency_throughput_frontier_card_html.py")
FIXTURE = (Path(__file__).resolve().parent
           / "latency_throughput_frontier_card_example.csv")

_spec = importlib.util.spec_from_file_location(
    "latency_throughput_frontier_card_under_test", TOOL)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

CSV = """model,config,latency_ms,throughput_tok_s
frontier-xl,bs1,412,96
frontier-xl,bs8,268,214
frontier-xl,bs32,251,318
frontier-xl,bs64,389,352
mid-moe,bs1,188,142
mid-moe,bs8,141,318
mid-moe,bs32,196,441
mid-moe,bs64,274,512
edge-nano,bs1,96,58
edge-nano,bs8,71,121
edge-nano,bs32,84,163
open-32b,bs1,318,88
open-32b,bs8,205,196
open-32b,bs32,171,287
open-32b,bs64,250,331
"""


def write_csv(tmp_path, text, name="runs.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def env_for(tmp_path, text=CSV, slo="250"):
    path = write_csv(tmp_path, text)
    runs = mod.parse_csv(str(path))
    result = mod.analyse(runs, Fraction(slo))
    return mod.build_envelope(runs, path.name, Fraction(slo), result), result


def page_for(tmp_path, text=CSV, slo="250"):
    env, result = env_for(tmp_path, text, slo)
    return mod.render(env, result["models"], "t"), env, result


def by_model(env):
    return {m["model"]: m for m in env["models"]}


# --- envelope / arithmetic ----------------------------------------------------

def test_fixture_csv_matches_the_shared_fixture():
    assert FIXTURE.read_text(encoding="utf-8") == CSV


def test_envelope_shape():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d))
    assert env["schema"] == "l3-portfolio/latency-throughput-frontier-card/v1"
    assert env["n_runs"] == 15
    assert env["n_models"] == 4
    assert env["slo_ms"] == 250.0
    assert env["csv"] == "runs.csv"


def test_models_keep_csv_first_appearance_order():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d))
    assert [m["model"] for m in env["models"]] == [
        "frontier-xl", "mid-moe", "edge-nano", "open-32b"]


def test_frontier_is_exactly_the_non_dominated_set():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d))
    frontier = {
        "frontier-xl": ["bs32", "bs64"],
        "mid-moe": ["bs8", "bs32", "bs64"],
        "edge-nano": ["bs8", "bs32"],
        "open-32b": ["bs32", "bs64"],
    }
    for name, expected in frontier.items():
        got = [c["config"] for c in by_model(env)[name]["configs"]
               if c["on_frontier"]]
        assert got == expected, name


def test_slo_verdicts_are_inclusive_at_the_budget():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d))
    open32 = by_model(env)["open-32b"]
    assert open32["slo_config"] == "bs64"
    assert open32["slo_latency_ms"] == 250.0
    assert open32["headroom_ms"] == 0.0, "a config at the budget has zero headroom"
    assert open32["n_within_slo"] == 3


def test_slo_throughput_picks_best_within_budget_not_global_best():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d))
    mid = by_model(env)["mid-moe"]
    assert mid["slo_throughput"] == 441.0, "bs64 is faster but over budget"
    assert mid["slo_config"] == "bs32"
    assert mid["headroom_ms"] == 54.0
    assert mid["tok_per_ms"] == pytest.approx(441 / 196, abs=1e-6)


def test_unmet_model_reports_nothing_and_still_renders():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        page, env, _ = page_for(Path(d))
    xl = by_model(env)["frontier-xl"]
    assert xl["meets_slo"] is False
    assert xl["n_within_slo"] == 0
    for key in ("slo_config", "slo_throughput", "slo_latency_ms",
                "headroom_ms", "tok_per_ms", "rank"):
        assert xl[key] is None, key
    assert '<h2>frontier-xl</h2>' in page
    assert "unmet" in page


def test_ranks_and_champion():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d))
    ranks = {m["model"]: m["rank"] for m in env["models"]}
    assert ranks == {"frontier-xl": None, "mid-moe": 1, "edge-nano": 3,
                     "open-32b": 2}
    assert env["champion"] == "mid-moe"


def test_competition_rank_skips_after_a_tie_and_champion_breaks_on_latency():
    import tempfile
    text = """model,config,latency_ms,throughput_tok_s
zeta,fast,100,300
zeta,slow,180,300
alpha,mid,120,300
beta,only,90,200
"""
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d), text)
    ranks = {m["model"]: m["rank"] for m in env["models"]}
    assert ranks == {"zeta": 1, "alpha": 1, "beta": 3}
    assert by_model(env)["zeta"]["slo_config"] == "fast"
    assert env["champion"] == "zeta", "tie resolves to the lower slo latency"
    assert "champion_tie" in env["findings"]


def test_champion_tie_falls_through_to_the_model_name():
    import tempfile
    text = """model,config,latency_ms,throughput_tok_s
zeta,only,100,300
alpha,only,100,300
"""
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d), text)
    assert env["champion"] == "alpha"


def test_identical_coordinates_never_dominate_each_other():
    import tempfile
    text = """model,config,latency_ms,throughput_tok_s
a,one,100,200
a,two,100,200
b,one,100,200
"""
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d), text)
    assert [c["on_frontier"] for c in by_model(env)["a"]["configs"]] == [True, True]


def test_dominance_uses_exact_rationals_not_floats():
    """Two runs a hair apart collapse to the same float; exact rationals do not."""
    eps = Fraction(1, 10 ** 30)
    a = {"latency": Fraction(1, 3), "throughput": Fraction(2, 3)}
    b = {"latency": Fraction(1, 3) + eps, "throughput": Fraction(2, 3) - eps}
    assert float(a["latency"]) == float(b["latency"])
    assert mod.dominates(a, b), "a is strictly better on both axes"
    assert not mod.dominates(b, a)


def test_slo_throughput_tie_breaks_on_lowest_latency():
    import tempfile
    text = """model,config,latency_ms,throughput_tok_s
a,slow,200,300
a,fast,120,300
b,only,100,150
"""
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d), text)
    assert by_model(env)["a"]["slo_config"] == "fast"
    assert by_model(env)["a"]["headroom_ms"] == 130.0


def test_findings_flag_dominated_and_unmet_models():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        env, _ = env_for(Path(d))
    assert env["findings"] == ["dominated_configs_present",
                               "unmet_models_present"]


def test_laws_and_sources_are_present_in_the_envelope_only():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        page, env, _ = page_for(Path(d))
    assert len(env["laws"]) == 21
    assert all(law.split(":")[0].endswith("LAW") for law in env["laws"])
    assert len(env["sources"]) == 6
    assert "evaltude.com" not in page


# --- geometry / rendering ----------------------------------------------------

def test_page_is_offline_and_dark():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        page, _, _ = page_for(Path(d))
    for banned in ("http", "<script", "src=", "@import", "url(", "xmlns",
                   "<link"):
        assert banned not in page, banned
    assert "<svg" in page and "</svg>" in page
    assert mod.BG in page and mod.CARD in page


def test_one_card_per_model_with_a_table_twin():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        page, env, _ = page_for(Path(d))
    assert page.count('<article class="card">') == env["n_models"]
    assert page.count("<svg") == env["n_models"]
    assert page.count("<table>") == env["n_models"] + 1, "one summary table"
    rows = re.findall(r"<tr><td>([^<]+)</td><td>[\d.]+</td><td>[\d.]+</td>"
                      r"<td class=\"(?:front|dom)\">", page)
    assert len(rows) == env["n_runs"]


def test_summary_table_has_one_row_per_model():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        page, env, _ = page_for(Path(d))
    summary = page.split("Cross-model summary", 1)[1].split("</table>", 1)[0]
    assert summary.count("<tr>") == env["n_models"] + 1, "header plus models"
    assert summary.count("—") >= 5, "the unmet model renders em dashes"


def test_axis_direction_throughput_right_latency_up():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        page, env, result = page_for(Path(d))
    card = page.split('<h2>open-32b</h2>', 1)[1].split("</article>", 1)[0]
    points = re.findall(r'<circle class="pt (?:front|dom)" cx="([\d.]+)" '
                        r'cy="([\d.]+)" r="4"><title>([^<]+)</title>', card)
    assert len(points) == 4
    placed = {p[2].split(":")[0]: (float(p[0]), float(p[1])) for p in points}
    measured = {c["config"]: (c["latency_ms"], c["throughput_tok_s"])
                for c in by_model(env)["open-32b"]["configs"]}
    assert set(placed) == set(measured)
    for name, (lat, thr) in measured.items():
        for other, (lat2, thr2) in measured.items():
            if name == other:
                continue
            if thr > thr2:
                assert placed[name][0] > placed[other][0], (name, other)
            if lat > lat2:
                assert placed[name][1] < placed[other][1], "higher latency sits higher"
    xs = [p[0] for p in placed.values()]
    ys = [p[1] for p in placed.values()]
    assert mod.L <= min(xs) and max(xs) <= mod.L + mod.PLOTW
    assert mod.T <= min(ys) and max(ys) <= mod.T + mod.PLOTH


def test_slo_line_is_inside_the_plot_even_when_every_config_is_slower():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        page, _, _ = page_for(Path(d))
    card = page.split('<h2>frontier-xl</h2>', 1)[1].split("</article>", 1)[0]
    slo_y = float(re.search(r'<line class="slo" x1="\d+" y1="([\d.]+)"', card)
                  .group(1))
    assert mod.T <= slo_y <= mod.T + mod.PLOTH
    assert "SLO 250 ms" in card


def test_paint_order_dominated_before_frontier_and_ring_once():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        page, _, _ = page_for(Path(d))
    for card in page.split('<article class="card">')[1:]:
        card = card.split("</article>", 1)[0]
        assert card.index('class="slo"') < card.index('class="pt ')
        if 'class="pt dom"' in card and 'class="pt front"' in card:
            assert card.index('class="pt dom"') < card.index('class="pt front"')
    met_cards = [c for c in page.split('<article class="card">')[1:]
                 if "unmet" not in c.split("</p>", 1)[0]]
    assert len(met_cards) == 3
    for card in met_cards:
        assert card.count('class="ring"') == 1
        assert card.count('class="pt-label"') == 1


def test_unmet_card_has_no_ring():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        page, _, _ = page_for(Path(d))
    card = page.split('<h2>frontier-xl</h2>', 1)[1].split("</article>", 1)[0]
    assert 'class="ring"' not in card


def test_frontier_curve_is_ordered_by_latency_ascending():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        page, _, _ = page_for(Path(d))
    card = page.split('<h2>mid-moe</h2>', 1)[1].split("</article>", 1)[0]
    pts = re.search(r'<polyline class="curve" points="([^"]+)"', card).group(1)
    ys = [float(p.split(",")[1]) for p in pts.split()]
    assert ys == sorted(ys, reverse=True), "latency asc means y descends"
    assert len(ys) == 3


def test_labels_are_escaped():
    import tempfile
    text = """model,config,latency_ms,throughput_tok_s
a<b>,c&d,100,200
a<b>,e,150,300
zz,only,90,100
"""
    with tempfile.TemporaryDirectory() as d:
        page, _, _ = page_for(Path(d), text)
    assert "<b>" not in page.replace("<body>", "")
    assert "&lt;b&gt;" in page and "&amp;d" in page


def test_render_is_deterministic():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        first, _, _ = page_for(Path(d))
        second, _, _ = page_for(Path(d))
    assert first == second


def test_dark_ink_clears_wcag_aa_on_the_card():
    for ink in (mod.FG, mod.MUTED, mod.ACCENT, mod.GOOD, mod.BAD, mod.SLO):
        assert mod.contrast_ratio(ink, mod.CARD) >= 4.5, ink
        assert mod.contrast_ratio(ink, mod.BG) >= 4.5, ink


def test_print_block_inverts_and_every_print_ink_clears_aa_on_white():
    css = mod.CSS
    assert "@media print" in css
    block = css.split("@media print", 1)[1]
    assert mod.PRINT_BG in block
    for ink in (mod.PRINT_FG, mod.PRINT_MUTED, mod.PRINT_ACCENT,
                mod.PRINT_GOOD, mod.PRINT_BAD, mod.PRINT_DOM,
                mod.PRINT_SLO):
        assert mod.contrast_ratio(ink, mod.PRINT_BG) >= 4.5, ink


# --- CLI ----------------------------------------------------------------------

def run(tmp_path, text, *extra, slo="250"):
    path = write_csv(tmp_path, text)
    return mod.main([str(path), "--slo-ms", slo, *extra])


def test_cli_writes_html_and_envelope(tmp_path, capsys):
    out = tmp_path / "a" / "card.html"
    res = tmp_path / "a" / "results.json"
    assert run(tmp_path, CSV, "--out", str(out), "--results", str(res)) == 0
    assert out.read_text(encoding="utf-8").startswith("<!DOCTYPE html>")
    env = json.loads(res.read_text(encoding="utf-8"))
    assert env["schema"] == "l3-portfolio/latency-throughput-frontier-card/v1"
    assert env["champion"] == "mid-moe"
    assert capsys.readouterr().out == "", "stdout stays pure"


def test_cli_json_prints_only_the_envelope(tmp_path, capsys):
    assert run(tmp_path, CSV, "--json") == 0
    out = capsys.readouterr().out
    assert json.loads(out)["n_models"] == 4
    assert "<svg" not in out


def test_cli_without_out_writes_html_to_stdout(tmp_path, capsys):
    assert run(tmp_path, CSV) == 0
    assert capsys.readouterr().out.startswith("<!DOCTYPE html>")


def test_check_accepts_a_fresh_render(tmp_path, capsys):
    out = tmp_path / "card.html"
    assert run(tmp_path, CSV, "--out", str(out)) == 0
    capsys.readouterr()
    assert run(tmp_path, CSV, "--check", str(out)) == 0
    assert "lt:check_ok" in capsys.readouterr().err


def test_check_reports_drift_on_a_edited_artefact(tmp_path, capsys):
    out = tmp_path / "card.html"
    assert run(tmp_path, CSV, "--out", str(out)) == 0
    out.write_text(out.read_text(encoding="utf-8").replace("mid-moe", "mid"),
                   encoding="utf-8")
    capsys.readouterr()
    assert run(tmp_path, CSV, "--check", str(out)) == 1
    assert "lt:check_drift" in capsys.readouterr().err


def test_check_reports_a_missing_artefact(tmp_path, capsys):
    assert run(tmp_path, CSV, "--check", str(tmp_path / "nope.html")) == 1
    assert "lt:io" in capsys.readouterr().err


@pytest.mark.parametrize("slo", ["0", "-5", "nan", "inf"])
def test_bad_slo_is_a_violation(tmp_path, capsys, slo):
    assert run(tmp_path, CSV, slo=slo) == 1
    assert "lt:bad_slo_ms" in capsys.readouterr().err


def test_gate_when_nothing_is_within_the_budget(tmp_path, capsys):
    assert run(tmp_path, CSV, slo="10") == 3
    err = capsys.readouterr().err
    assert err.startswith("lt:no_run_within_slo")
    assert capsys.readouterr().out == ""


def test_missing_file_is_a_violation(tmp_path, capsys):
    assert mod.main([str(tmp_path / "absent.csv")]) == 1
    assert "lt:io" in capsys.readouterr().err


@pytest.mark.parametrize("text,token", [
    ("", "header_missing"),
    ("model,config,latency_ms\n", "header_missing"),
    ("model,config,latency_ms,latency_ms,throughput_tok_s\na,b,1,1,1\n"
     "c,d,1,1,1\n", "duplicate_column"),
    ("model,config,latency_ms,throughput_tok_s\na,b,1\nc,d,1,1\n", "short_row"),
    ("model,config,latency_ms,throughput_tok_s\n,b,1,1\nc,d,1,1\n", "blank_model"),
    ("model,config,latency_ms,throughput_tok_s\na,,1,1\nc,d,1,1\n",
     "blank_config"),
    ("model,config,latency_ms,throughput_tok_s\na,b,1,1\na,b,2,2\nc,d,1,1\n",
     "duplicate_run"),
    ("model,config,latency_ms,throughput_tok_s\na,b,x,1\nc,d,1,1\n",
     "bad_latency"),
    ("model,config,latency_ms,throughput_tok_s\na,b,1,y\nc,d,1,1\n",
     "bad_throughput"),
    ("model,config,latency_ms,throughput_tok_s\na,b,nan,1\nc,d,1,1\n",
     "bad_latency"),
    ("model,config,latency_ms,throughput_tok_s\na,b,inf,1\nc,d,1,1\n",
     "bad_latency"),
    ("model,config,latency_ms,throughput_tok_s\na,b,1/0,1\nc,d,1,1\n",
     "bad_latency"),
    ("model,config,latency_ms,throughput_tok_s\na,b,0,1\nc,d,1,1\n",
     "latency_not_positive"),
    ("model,config,latency_ms,throughput_tok_s\na,b,1,-2\nc,d,1,1\n",
     "throughput_not_positive"),
    ("model,config,latency_ms,throughput_tok_s\na,b,1,1\na,c,2,2\n",
     "model_count"),
])
def test_input_violations(tmp_path, capsys, text, token):
    assert run(tmp_path, text) == 1
    err = capsys.readouterr().err
    assert err.startswith("lt:" + token), err


def test_header_is_case_and_whitespace_insensitive_with_extras(tmp_path):
    text = ("Model , CONFIG,Latency_MS , Throughput_Tok_S,notes\n"
            "a,b,100,200,x\nc,d,90,150,y\n")
    assert run(tmp_path, text) == 0


def test_committed_artefact_matches_a_fresh_render():
    page = (TOOL.parent.parent / "runs" / "latency-throughput-frontier-card"
            / "card.html").read_text(encoding="utf-8")
    runs = mod.parse_csv(str(FIXTURE))
    result = mod.analyse(runs, Fraction("250"))
    env = mod.build_envelope(runs, FIXTURE.name, Fraction("250"), result)
    assert mod.render(env, result["models"], mod.DEFAULT_TITLE) == page
