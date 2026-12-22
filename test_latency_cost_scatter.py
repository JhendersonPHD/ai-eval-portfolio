"""Behavioral laws for tools/latency_cost_scatter.py (wave 56, mm2_visual_media_qa).

Laws, not snapshots: census integrity, 3-objective dominance (independently
re-derived), frontier ordering, coordinate laws (x linear, y log, radius
monotone in accuracy), dark-theme + accessibility contract, the offline law
(zero external resources), the interactivity contract (focusable markers,
keyboard roving, tier filter, live-region tooltip), determinism and the
--check/--json CLI laws.

Run from the portfolio root::

    python3 -m pytest -q test_latency_cost_scatter.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "latency_cost_scatter.py"

_spec = importlib.util.spec_from_file_location("latency_cost_scatter", TOOL)
assert _spec is not None and _spec.loader is not None
lcs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lcs)


@pytest.fixture(scope="module")
def res() -> dict:
    return lcs.build_results()


@pytest.fixture(scope="module")
def files() -> dict[str, str]:
    return lcs.render_all()


def _lum(hexrgb: str) -> float:
    r, g, b = (int(hexrgb[i:i + 2], 16) / 255 for i in (1, 3, 5))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _contrast(fg: str, bg: str) -> float:
    hi, lo = sorted((_lum(fg), _lum(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# --------------------------------------------------------------------------
# census + dominance
# --------------------------------------------------------------------------
def test_census_is_positive_unique_and_tiered(res: dict) -> None:
    recs = res["models"]
    assert len(recs) == len(lcs.MODELS) >= 12
    assert len({r["name"] for r in recs}) == len(recs), "duplicate model names"
    assert {r["tier"] for r in recs} == set(lcs.TIERS)
    for r in recs:
        assert r["throughput_tok_per_s"] > 0
        assert r["cost_usd_per_mtok"] > 0, "log axis requires cost > 0"
        assert 0 < r["accuracy_pct"] <= 100
        assert r["acc_per_usd"] == pytest.approx(
            r["accuracy_pct"] / r["cost_usd_per_mtok"], abs=1e-4
        )


def test_dominance_law_matches_independent_rederivation(res: dict) -> None:
    """Re-derive the frontier without the module's own dominates()."""
    recs = res["models"]
    for i, b in enumerate(recs):
        dominated_by = [
            a["name"]
            for j, a in enumerate(recs)
            if j != i
            and a["throughput_tok_per_s"] >= b["throughput_tok_per_s"]
            and a["cost_usd_per_mtok"] <= b["cost_usd_per_mtok"]
            and a["accuracy_pct"] >= b["accuracy_pct"]
            and (
                a["throughput_tok_per_s"] > b["throughput_tok_per_s"]
                or a["cost_usd_per_mtok"] < b["cost_usd_per_mtok"]
                or a["accuracy_pct"] > b["accuracy_pct"]
            )
        ]
        assert (not dominated_by) == b["frontier"], b["name"]
        assert (b["name"] in res["frontier"]) == (not dominated_by)
        assert (b["name"] in res["dominated"]) == bool(dominated_by)


def test_dominated_and_frontier_partition_the_census(res: dict) -> None:
    names = {r["name"] for r in res["models"]}
    assert set(res["frontier"]) | set(res["dominated"]) == names
    assert not set(res["frontier"]) & set(res["dominated"])
    assert res["anchors"]["n_frontier"] == len(res["frontier"])
    assert res["anchors"]["n_models"] == len(names)
    # the census must contain BOTH kinds, or the chart teaches nothing
    assert 0 < len(res["dominated"]) < len(names)


def test_frontier_is_cost_ascending_then_name(res: dict) -> None:
    by_name = {r["name"]: r for r in res["models"]}
    keys = [(by_name[n]["cost_usd_per_mtok"], n) for n in res["frontier"]]
    assert keys == sorted(keys)


def test_dominance_is_irreflexive_and_identical_points_do_not_dominate() -> None:
    a = {"throughput_tok_per_s": 10.0, "cost_usd_per_mtok": 1.0, "accuracy_pct": 50.0}
    b = dict(a)
    assert not lcs.dominates(a, a)
    assert not lcs.dominates(a, b), "identical records must not dominate"
    c = dict(a, accuracy_pct=50.5)
    assert lcs.dominates(c, a) and not lcs.dominates(a, c)


def test_subset_frontier_law_and_removal_monotonicity(res: dict) -> None:
    """The page recomputes the frontier over the VISIBLE tiers. Two laws must
    hold for any subset S of the census:
      1. every member of frontier(S) is non-dominated WITHIN S;
      2. removing a model can only grow the frontier, never shrink it
         (frontier(S \\ {x}) ⊇ frontier(S) \\ {x}).
    """
    recs = res["models"]
    open_only = [r for r in recs if r["tier"] == "open"]
    sub = lcs.frontier(open_only)
    assert sub, "subset frontier must be non-empty"
    for i in sub:
        assert not any(
            lcs.dominates(open_only[j], open_only[i])
            for j in range(len(open_only))
            if j != i
        )

    full = {recs[i]["name"] for i in lcs.frontier(recs)}
    for drop in recs:
        rest = [r for r in recs if r["name"] != drop["name"]]
        rest_front = {rest[i]["name"] for i in lcs.frontier(rest)}
        assert (full - {drop["name"]}) <= rest_front, drop["name"]


def test_removing_a_dominator_promotes_its_dominated_model(res: dict) -> None:
    """Concrete instance of law 2: hiding a dominator must promote the model it
    dominated — otherwise the tier filter would be cosmetic."""
    recs = res["models"]
    by_name = {r["name"]: r for r in recs}
    promoted = []
    for a in res["frontier"]:
        victims = [
            b["name"]
            for b in recs
            if b["name"] != a and lcs.dominates(by_name[a], b)
        ]
        if not victims:
            continue
        rest = [r for r in recs if r["name"] != a]
        rest_front = {rest[i]["name"] for i in lcs.frontier(rest)}
        promoted = [v for v in victims if v in rest_front]
        if promoted:
            break
    assert promoted, "no dominator removal promoted a dominated model"


# --------------------------------------------------------------------------
# SVG geometry / accessibility
# --------------------------------------------------------------------------
def test_svg_accessibility_contract(files: dict[str, str]) -> None:
    svg = files["chart.svg"]
    assert 'role="img"' in svg
    assert '<title id="lcs-title">' in svg and "<desc id=\"lcs-desc\">" in svg
    assert 'aria-labelledby="lcs-title lcs-desc"' in svg
    assert re.search(r'viewBox="0 0 \d+ \d+"', svg)
    for attr in ("lcs-title", "lcs-desc"):
        assert svg.count('id="%s"' % attr) == 1
    assert svg.rstrip().endswith("</svg>")


def test_every_point_is_focusable_labelled_and_titled(
    files: dict[str, str], res: dict
) -> None:
    svg = files["chart.svg"]
    groups = re.findall(r'<g class="(pt[^"]*)"[^>]*>', svg)
    assert len(groups) == len(res["models"])
    for cls, g in zip(groups, re.findall(r'<g class="pt[^"]*"[^>]*>', svg)):
        assert 'tabindex="0"' in g
        assert 'role="button"' in g
        assert "aria-label=" in g
        assert ("is-frontier" in cls) is res["models"][
            int(re.search(r'data-i="(\d+)"', g).group(1))
        ]["frontier"], "static class must match the derived verdict"
    root_title = re.search(r'<title id="lcs-title">([^<]+)</title>', svg)
    assert root_title and "synthetic models" in root_title.group(1)
    titles = re.findall(r"<title>([^<]+)</title>", svg)
    assert len(titles) == len(res["models"]), "one <title> per point"
    for r in res["models"]:
        assert any(t.startswith(r["name"] + " (") for t in titles), r["name"]
        assert any(("%.1f%% accuracy" % r["accuracy_pct"]) in t for t in titles)


def test_x_is_linear_and_y_is_log_and_radius_tracks_accuracy(
    files: dict[str, str], res: dict
) -> None:
    svg = files["chart.svg"]
    pts = {}
    for m in re.finditer(
        r'<g class="pt[^"]*" data-i="(\d+)"[^>]*>\s*<circle class="dot" '
        r'cx="([-\d.]+)" cy="([-\d.]+)" r="([-\d.]+)"',
        svg,
    ):
        pts[int(m.group(1))] = (float(m.group(2)), float(m.group(3)), float(m.group(4)))
    assert len(pts) == len(res["models"])

    recs = res["models"]
    idx = sorted(pts)
    # x law: linear in throughput — every pair's dx/dt is the same constant
    # (coordinates are emitted at 2dp, so compare with a relative tolerance)
    slopes_x = [
        (pts[j][0] - pts[i][0])
        / (recs[j]["throughput_tok_per_s"] - recs[i]["throughput_tok_per_s"])
        for i in idx
        for j in idx
        if recs[j]["throughput_tok_per_s"] != recs[i]["throughput_tok_per_s"]
    ]
    assert min(slopes_x) > 0, "x must increase with throughput"
    assert max(slopes_x) / min(slopes_x) < 1.01, "x is not linear in throughput"

    # y law: linear in log10(cost) and INVERTED — every pair's dy/dlogc constant
    slopes_y = [
        (pts[j][1] - pts[i][1])
        / (
            math.log10(recs[j]["cost_usd_per_mtok"])
            - math.log10(recs[i]["cost_usd_per_mtok"])
        )
        for i in idx
        for j in idx
        if recs[j]["cost_usd_per_mtok"] != recs[i]["cost_usd_per_mtok"]
    ]
    assert max(slopes_y) < 0, "costlier models must sit higher (smaller cy)"
    assert min(slopes_y) / max(slopes_y) < 1.01, "y is not log-scaled in cost"

    # radius law: monotone in accuracy, and strictly separating the extremes
    by_acc = sorted(pts, key=lambda i: recs[i]["accuracy_pct"])
    rs = [pts[i][2] for i in by_acc]
    assert all(x <= y for x, y in zip(rs, rs[1:]))
    assert rs[0] < rs[-1]


def test_axis_ticks_are_nice_and_inside_the_data_span(
    files: dict[str, str], res: dict
) -> None:
    """Tick law: no axis tick may fall outside the plotted span (the first
    version printed a negative throughput tick and a $0.1 tick below the
    cheapest model)."""
    recs = res["models"]
    xlo, xhi = lcs._span([r["throughput_tok_per_s"] for r in recs], floor=0.0)
    ylo, yhi = lcs._log_span([r["cost_usd_per_mtok"] for r in recs])
    xt = lcs._nice_ticks(xlo, xhi)
    yt = lcs._log_ticks(10.0**ylo, 10.0**yhi)
    assert len(xt) >= 3 and len(yt) >= 2
    assert all(xlo <= v <= xhi for v in xt), xt
    assert all(10.0**ylo <= v <= 10.0**yhi for v in yt), yt
    assert xlo >= 0.0, "padded throughput axis must not go negative"
    assert all(v >= 0 for v in xt), "throughput ticks must be non-negative"
    # y ticks are whole decades; x ticks are evenly spaced
    assert all(
        abs(math.log10(v) - round(math.log10(v))) < 1e-9 for v in yt
    ), yt
    steps = {round(b - a, 6) for a, b in zip(xt, xt[1:])}
    assert len(steps) == 1, xt


def test_legend_sits_outside_the_plot_area(files: dict[str, str]) -> None:
    """The legend must not be drawn on top of the frontier cluster."""
    svg = files["chart.svg"]
    legend_ys = [
        float(m.group(2))
        for m in re.finditer(
            r'<circle cx="([\d.]+)" cy="(\d+)" r="[56]" (?:fill="none"|fill="#[0-9a-f]{6}")',
            svg,
        )
    ]
    assert legend_ys, "legend markers not found"
    assert max(legend_ys) < lcs.MT, "legend overlaps the plot area"


def test_svg_dark_theme_contrast(files: dict[str, str]) -> None:
    svg = files["chart.svg"]
    assert lcs.BG in svg
    for fg in (lcs.TEXT, lcs.MUTED, lcs.ACCENT, *lcs.TIER_FILL.values()):
        assert _contrast(fg, lcs.BG) >= 4.5, fg
    assert _contrast(lcs.TEXT, lcs.PANEL) >= 4.5


def test_frontier_points_are_ringed_and_dominated_are_not(
    files: dict[str, str], res: dict
) -> None:
    svg = files["chart.svg"]
    for i, r in enumerate(res["models"]):
        m = re.search(
            r'<g class="pt[^"]*" data-i="%d"[^>]*>\s*<circle class="dot"[^>]*'
            r'stroke="(#[0-9a-f]{6})" stroke-width="([\d.]+)"' % i,
            svg,
        )
        assert m, r["name"]
        if r["frontier"]:
            assert m.group(1) == lcs.ACCENT and float(m.group(2)) > 1
        else:
            assert m.group(1) == lcs.BG


def test_legend_declares_every_tier_and_the_frontier_ring(
    files: dict[str, str]
) -> None:
    svg = files["chart.svg"]
    for tier in lcs.TIERS:
        assert ">%s</text>" % tier in svg
        assert lcs.TIER_FILL[tier] in svg
    assert "efficiency frontier" in svg


# --------------------------------------------------------------------------
# HTML: offline + interactivity contract
# --------------------------------------------------------------------------
def test_html_is_self_contained_and_offline(files: dict[str, str]) -> None:
    """Offline law: the page may LINK to citations but must LOAD nothing —
    no subresource reference of any kind (script src, link href, img src,
    CSS @import, url(http), fetch/XHR)."""
    html = files["index.html"]
    assert "<title>" in html and "latency vs cost" in html
    assert 'name="viewport"' in html
    assert "<svg" in html and "</svg>" in html
    assert not re.search(r"<script[^>]+\bsrc=", html)
    assert not re.search(r"<link\b", html)
    assert not re.search(r"<(img|iframe|video|audio|source|object|embed)\b", html)
    assert "@import" not in html
    assert not re.search(r"url\(\s*['\"]?https?:", html)
    assert "cdn" not in html.lower()
    for needle in ("fetch(", "XMLHttpRequest", "import(", "importScripts"):
        assert needle not in html, needle
    # every absolute URL on the page is a citation anchor, not a load
    external = re.findall(r'(?:href|src)="(https?://[^"]+)"', html)
    assert external == [u for _, u in lcs.CITATIONS]


def test_html_embeds_the_model_and_the_js_contract(files: dict[str, str]) -> None:
    html = files["index.html"]
    payload = re.search(
        r'<script type="application/json" id="lcs-model">(.*?)</script>', html, re.S
    )
    assert payload, "embedded model JSON missing"
    model = json.loads(payload.group(1))
    assert model["schema"] == lcs.SCHEMA
    assert len(model["models"]) == len(lcs.MODELS)
    for needle in (
        'id="lcs-tip"',
        'role="status"',
        'aria-live="polite"',
        "ArrowRight",
        "ArrowLeft",
        "Home",
        "End",
        "Escape",
        'querySelectorAll(".pt")',
        'input[data-tier]',
        "dominates",
        "is-frontier",
    ):
        assert needle in html, needle


def test_html_filter_controls_cover_every_tier(files: dict[str, str]) -> None:
    html = files["index.html"]
    boxes = re.findall(r'<input type="checkbox" data-tier="([^"]+)" checked>', html)
    assert sorted(boxes) == sorted(lcs.TIERS)


def test_html_table_matches_the_census(files: dict[str, str], res: dict) -> None:
    html = files["index.html"]
    for r in res["models"]:
        assert r["name"] in html
        assert "$%.2f" % r["cost_usd_per_mtok"] in html


def test_html_discloses_synthetic_and_cites_live_urls(files: dict[str, str]) -> None:
    html = files["index.html"]
    assert "synthetic" in html.lower()
    for _, url in lcs.CITATIONS:
        assert url in html
    assert html.count("https://") == len(lcs.CITATIONS)


def test_html_has_no_placeholder_or_todo(files: dict[str, str]) -> None:
    low = files["index.html"].lower()
    for bad in ("todo", "tbd", "lorem", "fixme", "placeholder"):
        assert bad not in low, bad


# --------------------------------------------------------------------------
# determinism + CLI
# --------------------------------------------------------------------------
def test_generation_is_byte_identical(files: dict[str, str]) -> None:
    again = lcs.render_all()
    assert {k: hashlib.sha256(v.encode()).hexdigest() for k, v in again.items()} == {
        k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()
    }


def test_cli_writes_three_artefacts_and_checks_green(tmp_path: Path) -> None:
    out = tmp_path / "out"
    assert lcs.main(["--out", str(out), "--json"]) == 0
    assert sorted(p.name for p in out.iterdir()) == [
        "chart.svg",
        "index.html",
        "results.json",
    ]
    assert lcs.main(["--check", str(out)]) == 0
    (out / "chart.svg").write_text("tampered\n", encoding="utf-8")
    assert lcs.main(["--check", str(out)]) == 1


def test_cli_check_on_missing_dir_is_rc1(tmp_path: Path) -> None:
    assert lcs.main(["--check", str(tmp_path / "nope")]) == 1


def test_results_json_round_trips(files: dict[str, str]) -> None:
    doc = json.loads(files["results.json"])
    assert doc["schema"] == lcs.SCHEMA
    assert doc["synthetic"] is True
    assert doc["frontier"] == lcs.build_results()["frontier"]
    assert doc["anchors"]["cost_spread_x"] == pytest.approx(625.0)
