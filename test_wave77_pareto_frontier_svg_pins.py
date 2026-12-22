"""Wave 77 pins — tools/pareto_frontier_svg.py.

Targeted pytest coverage for the dark-mode accessible Pareto frontier SVG
generator: dominance math (strictness, ties, best-dominator), the synthetic
census, JSON summary schema + determinism, SVG accessibility laws
(role/aria-labelledby/title/desc, shape+label non-colour encoding, WCAG
contrast recomputed with the 0.04045 luminance law), and the CLI/artifact
contract on tmp_path.
"""
import importlib.util
import json
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "pareto_frontier_svg.py"


def _load():
    spec = importlib.util.spec_from_file_location("pareto_frontier_svg", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PF = _load()
MODELS = PF.SYNTHETIC_MODELS
SUMMARY = PF.build_summary()
SVG = PF.render_svg()


def _model(name, lat, qual):
    return {"name": name, "latency_ms": lat, "quality": qual}


# ------------------------------------------------------------- dominance


def test_dominates_requires_at_least_one_strict():
    fast_good = _model("a", 100, 0.9)
    slow_bad = _model("b", 200, 0.8)
    assert PF.dominates(fast_good, slow_bad)
    # faster but WORSE quality -> no domination
    assert not PF.dominates(_model("c", 100, 0.7), _model("d", 200, 0.8))


def test_identical_points_both_on_frontier():
    twin = _model("twin", 500, 0.8)
    other = _model("other", 500, 0.8)
    assert PF.best_dominator(twin, [twin, other]) is None
    assert PF.best_dominator(other, [twin, other]) is None


def test_single_and_empty_frontiers():
    solo = _model("solo", 1, 1.0)
    assert PF.pareto_frontier([solo]) == ["solo"]
    assert PF.pareto_frontier([]) == []


def test_frontier_sorted_by_latency_then_name():
    front = SUMMARY["frontier"]
    lat = {m["name"]: m["latency_ms"] for m in MODELS}
    assert front == sorted(front, key=lambda n: (lat[n], n))
    # the 900 ms tie: atlas-bench-clone precedes mid-13b by name
    assert front.index("atlas-bench-clone") < front.index("mid-13b")


def test_best_dominator_is_max_quality_among_dominators():
    # cloud-max (4000, 0.88) is dominated by several; the BEST is
    # cloud-ultra (2800, 0.935) — max quality beats prime-70b (0.930).
    row = next(r for r in SUMMARY["models"] if r["name"] == "cloud-max")
    assert row["dominated_by"] == "cloud-ultra"


# ---------------------------------------------------------------- census


def test_census_counts_and_frontier_members():
    assert SUMMARY["counts"] == {"models": 12, "frontier": 8, "dominated": 4}
    assert SUMMARY["frontier"] == [
        "edge-nano", "swift-3b", "swift-8b", "atlas-bench-clone", "mid-13b",
        "mid-31b", "prime-moe", "cloud-ultra"]
    assert SUMMARY["counts"]["frontier"] == len(PF.pareto_frontier(MODELS))


def test_summary_schema_and_dominance_map():
    assert SUMMARY["schema"] == "l3-portfolio/pareto-frontier-svg/v1"
    assert set(SUMMARY) >= {"axes", "counts", "frontier", "models", "palette",
                            "laws"}
    dom = {r["name"]: r["dominated_by"] for r in SUMMARY["models"]
           if not r["on_frontier"]}
    assert dom == {"edge-turbo": "edge-nano", "mid-13b-slow": "mid-13b",
                   "prime-70b": "cloud-ultra", "cloud-max": "cloud-ultra"}


def test_summary_is_deterministic_json():
    a = json.dumps(PF.build_summary(), indent=2, sort_keys=True,
                   ensure_ascii=False)
    b = json.dumps(PF.build_summary(), indent=2, sort_keys=True,
                   ensure_ascii=False)
    assert a == b  # no clock, no RNG in the envelope


# ------------------------------------------------------------ WCAG maths


def test_luminance_and_ratio_hand_checkables():
    assert PF.rel_luminance("#000000") == pytest.approx(0.0)
    assert PF.rel_luminance("#ffffff") == pytest.approx(1.0)
    assert PF.contrast_ratio("#ffffff", "#000000") == pytest.approx(21.0)


def test_palette_contrast_laws():
    # text on background: WCAG AA 4.5:1
    assert PF.contrast_ratio(PF.TEXT, PF.BG) >= 4.5
    assert PF.contrast_ratio(PF.MUTED, PF.BG) >= 4.5
    # non-text marks: 3:1
    assert PF.contrast_ratio(PF.GOOD, PF.BG) >= 3.0
    assert PF.contrast_ratio(PF.ACCENT, PF.PANEL) >= 3.0
    assert PF.contrast_ratio(PF.MUTED, PF.BG) >= 3.0


# ------------------------------------------------------------------- SVG


def test_svg_accessibility_laws():
    assert 'role="img"' in SVG
    assert 'aria-labelledby="pareto-title pareto-desc"' in SVG
    assert '<title id="pareto-title">' in SVG
    assert '<desc id="pareto-desc">' in SVG
    for name in SUMMARY["frontier"]:
        assert name in re.search(r'<desc id="pareto-desc">(.*?)</desc>',
                                 SVG, re.S).group(1)


def test_svg_encodes_shape_and_label_not_colour_alone():
    # frontier marks: r=6 circles — 8 data + 1 legend swatch
    assert SVG.count('<circle') == len(SUMMARY["frontier"]) + 1
    # dominated marks: 9x9 rects — 4 data + 1 legend swatch
    assert SVG.count('width="9"') == SUMMARY["counts"]["dominated"] + 1
    # every frontier name is directly labelled on the plot
    for name in SUMMARY["frontier"]:
        assert re.search(r'text-anchor="middle">' + re.escape(name) +
                         r'</text>', SVG)


def test_svg_tooltips_name_dominators():
    assert "dominated by edge-nano" in SVG   # edge-turbo
    assert "dominated by cloud-ultra" in SVG  # prime-70b, cloud-max


def test_svg_render_is_deterministic():
    assert PF.render_svg() == PF.render_svg()
    assert PF.render_svg(MODELS) == SVG


# ------------------------------------------------------------- artifacts


def test_write_artifacts_roundtrip(tmp_path):
    paths = PF.write_artifacts(tmp_path / "run")
    assert paths["json"].exists() and paths["svg"].exists()
    payload = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert payload["schema"] == PF.SCHEMA
    assert paths["svg"].read_text(encoding="utf-8") == SVG
    # idempotent: rewriting yields identical bytes
    again = PF.write_artifacts(tmp_path / "run")
    assert again["svg"].read_bytes() == paths["svg"].read_bytes()
    assert again["json"].read_bytes() == paths["json"].read_bytes()


def test_main_cli(tmp_path, capsys):
    rc = PF.main(["--out-dir", str(tmp_path / "cli")])
    assert rc == 0
    assert (tmp_path / "cli" / "pareto_summary.json").exists()
    assert (tmp_path / "cli" / "pareto_frontier.svg").exists()
    assert "PARETO: models=12 frontier=8 dominated=4" in capsys.readouterr().out

    rc = PF.main(["--out-dir", str(tmp_path / "cli"), "--json"])
    assert rc == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["schema"] == PF.SCHEMA
    assert PF.RUN_DIR == REPO / "runs" / "pareto-frontier"