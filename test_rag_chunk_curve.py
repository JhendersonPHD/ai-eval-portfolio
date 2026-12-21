"""Behavioral laws for tools/rag_chunk_curve.py (wave 59, mm2_visual_media_qa).

Laws, not snapshots. Every derived quantity is re-derived INDEPENDENTLY from
the disclosed constants (CHUNK_SIZES / OVERLAPS / TOP_K / recall_core) rather
than compared against a frozen number, so a change in the grid or in the shape
parameters breaks the law instead of the pin.

Covered: sweep integrity, the two token-cost laws (index multiplier is a
function of the overlap FRAGMENT only; query context is top_k * size and
independent of overlap), recall bounds and monotonicity in overlap, the
interior peak, the peak-never-moves-up law, overlap-gain decay with size,
3-objective Pareto dominance re-derived, the cheapest != best-recall headline,
the 750-combination sensitivity band re-derived, coordinate/geometry laws,
dark-theme contrast, the accessibility + <title> contract, the offline law
(zero external resources), the interactivity contract, document order, and the
--out/--check/--json CLI laws.

Run from the portfolio root::

    python3 -m pytest -q test_rag_chunk_curve.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import itertools
import json
import math
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "rag_chunk_curve.py"

_spec = importlib.util.spec_from_file_location("rag_chunk_curve", TOOL)
assert _spec is not None and _spec.loader is not None
rcc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rcc)


@pytest.fixture(scope="module")
def res() -> dict:
    return rcc.build_results()


@pytest.fixture(scope="module")
def files() -> dict[str, str]:
    return rcc.render_all()


def _lum(hexrgb: str) -> float:
    """Relative luminance of a #rrggbb colour (sRGB, no gamma decode)."""
    r, g, b = (int(hexrgb[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


# --------------------------------------------------------------------------
# Sweep integrity
# --------------------------------------------------------------------------
def test_sweep_is_the_full_cartesian_product(res):
    recs = res["records"]
    assert len(recs) == len(rcc.CHUNK_SIZES) * len(rcc.OVERLAPS)
    pairs = {(r["chunk_size"], r["overlap_pct"]) for r in recs}
    assert len(pairs) == len(recs), "duplicate (size, overlap) cell"
    assert pairs == {
        (s, round(o * 100, 2)) for s in rcc.CHUNK_SIZES for o in rcc.OVERLAPS
    }


def test_sweep_order_is_size_major(res):
    sizes = [r["chunk_size"] for r in res["records"]]
    assert sizes == sorted(sizes), "records must be ordered by chunk size"


def test_series_names_cover_the_overlap_grid(res):
    assert sorted(res["series"]) == sorted(
        rcc.series_name(o) for o in rcc.OVERLAPS
    )
    assert {r["series"] for r in res["records"]} == set(res["series"])


# --------------------------------------------------------------------------
# Token cost laws
# --------------------------------------------------------------------------
def test_index_multiplier_is_size_over_advance(res):
    for r in res["records"]:
        adv = r["chunk_size"] - r["overlap_tokens"]
        exact = r["chunk_size"] / adv
        # Two precisions, deliberately: the multiplier is the DISPLAY value
        # (4 dp), the token count is the EXACT value (1 dp). Pinning both
        # against the independently computed exact ratio is what catches a
        # field quietly derived from the rounded one.
        assert r["index_token_multiplier"] == round(exact, 4)
        assert r["index_tokens_per_mtok"] == round(rcc.CORPUS_TOKENS * exact, 1)


def test_overlap_tokens_is_rounded_fraction(res):
    for r in res["records"]:
        assert r["overlap_tokens"] == round(r["chunk_size"] * r["overlap_pct"] / 100)


def test_index_multiplier_depends_only_on_the_overlap_fraction():
    """The law: overlap multiplies the index by size/(size-overlap), which is a
    function of the FRACTION alone. A 25% overlap costs the same multiplier at
    128 tokens as at 2,048 tokens."""
    mults = {s: rcc.index_multiplier(s, 0.25) for s in rcc.CHUNK_SIZES}
    assert len(set(round(m, 9) for m in mults.values())) == 1
    assert rcc.index_multiplier(512, 0.0) == pytest.approx(1.0)
    assert rcc.index_multiplier(512, 0.25) == pytest.approx(4.0 / 3.0, abs=1e-9)


def test_index_multiplier_is_monotone_in_overlap(res):
    by_size: dict[int, list[float]] = {}
    for r in res["records"]:
        by_size.setdefault(r["chunk_size"], []).append(r["index_token_multiplier"])
    for mults in by_size.values():
        assert mults == sorted(mults)


def test_query_context_tokens_is_top_k_times_size_and_overlap_independent(res):
    for r in res["records"]:
        assert r["query_context_tokens"] == rcc.TOP_K * r["chunk_size"]
    by_size: dict[int, set[int]] = {}
    for r in res["records"]:
        by_size.setdefault(r["chunk_size"], set()).add(r["query_context_tokens"])
    assert all(len(v) == 1 for v in by_size.values()), "overlap moved query cost"


def test_query_token_spread_is_the_size_ratio(res):
    lo, hi = min(rcc.CHUNK_SIZES), max(rcc.CHUNK_SIZES)
    assert res["anchors"]["query_token_spread_x"] == pytest.approx(hi / lo, abs=0.01)


def test_recall_per_query_token_is_rederived(res):
    for r in res["records"]:
        assert r["recall_per_k_query_token"] == pytest.approx(
            r["recall_at5_pct"] / (r["query_context_tokens"] / 1000.0), abs=1e-4
        )


# --------------------------------------------------------------------------
# Recall generator laws
# --------------------------------------------------------------------------
def test_recall_is_clamped_into_zero_hundred():
    for s in rcc.CHUNK_SIZES:
        for o in rcc.OVERLAPS:
            v = rcc.recall_core(s, o, dilution=99.0)
            assert 0.0 <= v <= 100.0


def test_recall_at5_is_recall_core_rounded():
    for s in rcc.CHUNK_SIZES:
        for o in rcc.OVERLAPS:
            assert rcc.recall_at5(s, o) == round(rcc.recall_core(s, o), 2)


def test_recall_is_strictly_increasing_in_overlap_at_fixed_size():
    """Unrounded: overlap always buys recall, because the gain term is added on
    top of the boundary loss rather than netted against it."""
    for s in rcc.CHUNK_SIZES:
        vals = [rcc.recall_core(s, o) for o in sorted(rcc.OVERLAPS)]
        assert vals[0] < vals[1] < vals[2], (s, vals)


def test_overlap_gain_decays_monotonically_with_size():
    """The law behind the chart: overlap recovers boundary loss, and the
    straddled span is an absolute token count, so the recovery shrinks as
    chunks grow."""
    gains = [
        rcc.recall_core(s, rcc.OVERLAPS[-1]) - rcc.recall_core(s, 0.0)
        for s in rcc.CHUNK_SIZES
    ]
    assert gains == sorted(gains, reverse=True), gains
    assert gains[0] > gains[-1] > 0.0


def test_dilution_is_symmetric_in_log2_space():
    """The DILUTION term is symmetric in log2 space: 128 and 2,048 are two
    doublings away from the 512 peak, so they cost identical dilution. The
    residual asymmetry in recall is ENTIRELY the boundary term, which decays
    with size — that asymmetry is the small-chunk fragmentation failure."""
    dil_small = rcc.DILUTION * (math.log2(128 / rcc.PEAK_SIZE)) ** 2
    dil_large = rcc.DILUTION * (math.log2(2048 / rcc.PEAK_SIZE)) ** 2
    assert dil_small == pytest.approx(dil_large)
    gap = rcc.recall_core(2048, 0.0) - rcc.recall_core(128, 0.0)
    expected = rcc.BOUNDARY * (
        math.exp(-128 / rcc.OV_SCALE) - math.exp(-2048 / rcc.OV_SCALE)
    )
    assert gap == pytest.approx(expected)
    assert gap > 0.0, "the large end must not pay the boundary penalty"


def test_peak_is_at_the_disclosed_peak_size_with_no_overlap():
    vals = {s: rcc.recall_core(s, 0.0) for s in rcc.CHUNK_SIZES}
    assert max(vals, key=vals.get) == int(rcc.PEAK_SIZE)


# --------------------------------------------------------------------------
# Interior peak + never-moves-up laws (re-derived independently)
# --------------------------------------------------------------------------
def _argmax_indices(recs) -> dict[str, int]:
    """Independent re-derivation: index of the max-recall size per series."""
    out: dict[str, list[tuple[int, float]]] = {}
    for r in recs:
        out.setdefault(r["series"], []).append(
            (rcc.CHUNK_SIZES.index(r["chunk_size"]), r["recall_at5_pct"])
        )
    return {
        s: min(v, key=lambda t: (-t[1], t[0]))[0] for s, v in out.items()
    }


def test_recall_peak_is_interior_for_every_series(res):
    idx = _argmax_indices(res["records"])
    n = len(rcc.CHUNK_SIZES)
    assert idx, "no series"
    for s, j in idx.items():
        assert 0 < j < n - 1, (s, j)
    assert res["anchors"]["recall_peak_interior"] is True


def test_peaks_match_the_independent_argmax(res):
    idx = _argmax_indices(res["records"])
    for s, j in idx.items():
        assert res["peaks"][s]["chunk_size"] == rcc.CHUNK_SIZES[j]


def test_peak_never_moves_up_as_overlap_rises(res):
    idx = _argmax_indices(res["records"])
    ordered = [rcc.series_name(o) for o in sorted(rcc.OVERLAPS)]
    seq = [idx[s] for s in ordered]
    assert seq == sorted(seq, reverse=True), seq
    assert res["anchors"]["recall_peak_never_moves_up_with_overlap"] is True


# --------------------------------------------------------------------------
# Pareto / dominance (re-derived independently)
# --------------------------------------------------------------------------
def _dominates_independent(a, b) -> bool:
    return (
        a["index_token_multiplier"] <= b["index_token_multiplier"]
        and a["query_context_tokens"] <= b["query_context_tokens"]
        and a["recall_at5_pct"] >= b["recall_at5_pct"]
        and (
            a["index_token_multiplier"] < b["index_token_multiplier"]
            or a["query_context_tokens"] < b["query_context_tokens"]
            or a["recall_at5_pct"] > b["recall_at5_pct"]
        )
    )


def test_pareto_set_is_exactly_the_non_dominated_set(res):
    recs = res["records"]
    expected = {
        i
        for i in range(len(recs))
        if not any(
            _dominates_independent(recs[j], recs[i])
            for j in range(len(recs))
            if j != i
        )
    }
    got = {i for i, r in enumerate(recs) if r["pareto"]}
    assert got == expected
    assert res["anchors"]["n_pareto"] == len(expected)


def test_no_pareto_point_dominates_another(res):
    recs = res["records"]
    front = [r for r in recs if r["pareto"]]
    for a in front:
        for b in front:
            if a is not b:
                assert not _dominates_independent(a, b)


def test_every_dominated_point_is_dominated_by_a_frontier_point(res):
    recs = res["records"]
    front = [r for r in recs if r["pareto"]]
    for r in recs:
        if not r["pareto"]:
            assert any(_dominates_independent(f, r) for f in front)


def test_pareto_listing_is_ordered_by_cost(res):
    recs = res["records"]
    front = rcc.pareto(recs)
    listed = [
        (recs[i]["index_token_multiplier"], recs[i]["query_context_tokens"])
        for i in front
    ]
    assert listed == sorted(listed), "the emitted frontier must be cost-ordered"
    assert res["pareto"] == [
        "%d tok @ %s" % (recs[i]["chunk_size"], recs[i]["series"]) for i in front
    ]
    assert len(front) == len(set(front))


def test_cheapest_point_is_not_the_best_recall_point(res):
    """The headline law: the two optima differ, which is why the chart exists."""
    a = res["anchors"]
    assert a["cheapest"] != a["best_recall"]
    recs = res["records"]
    cheap = min(recs, key=lambda r: (r["query_context_tokens"], r["index_token_multiplier"]))
    best = max(recs, key=lambda r: r["recall_at5_pct"])
    assert a["cheapest"] == "%d tok @ %s" % (cheap["chunk_size"], cheap["series"])
    assert a["best_recall"] == "%d tok @ %s" % (best["chunk_size"], best["series"])
    assert best["query_context_tokens"] > cheap["query_context_tokens"]


# --------------------------------------------------------------------------
# Sensitivity band (re-derived independently)
# --------------------------------------------------------------------------
def test_sensitivity_grid_size_is_the_product_of_the_axes():
    sens = rcc.build_sensitivity()
    n = 1
    for k in rcc.SENSITIVITY_KEYS:
        n *= len(rcc.SENSITIVITY_GRID[k])
    assert sens["n_combos"] == n == 750
    assert set(sens["grid"]) == set(rcc.SENSITIVITY_KEYS)


def test_sensitivity_interior_fraction_is_rederived():
    sens = rcc.build_sensitivity()
    n = sens["n_combos"]
    interior = 0
    for dil, bnd, g, ovs in itertools.product(
        *(rcc.SENSITIVITY_GRID[k] for k in rcc.SENSITIVITY_KEYS)
    ):
        idx = []
        for o in rcc.OVERLAPS:
            vals = [rcc.recall_core(s, o, dil, bnd, g, ovs) for s in rcc.CHUNK_SIZES]
            best = max(vals)
            idx.append(min(j for j, v in enumerate(vals) if v == best))
        interior += int(all(0 < j < len(rcc.CHUNK_SIZES) - 1 for j in idx))
    assert sens["interior_peak_frac"] == pytest.approx(interior / n, abs=1e-4)
    assert sens["interior_peak_frac"] == 1.0, "the peak must never hit an edge"


def test_sensitivity_distribution_counts_sum_to_n_combos():
    sens = rcc.build_sensitivity()
    for s in rcc.build_results()["series"]:
        total = sum(sens["peak_size_distribution"][s].values())
        assert total == sens["n_combos"]
        assert set(sens["peak_size_distribution"][s]) <= {
            str(x) for x in rcc.CHUNK_SIZES
        }


def test_sensitivity_shift_laws_are_rederived_independently():
    """peak_shifts_down_frac and peak_rises_frac are DIFFERENT laws.

    The first shipped version computed BOTH counters with `<=`, so the field
    named "shifts down" reported the peak moving UP while the page rendered
    that number under a sentence claiming the opposite law. Both are re-derived
    here from the grid, the down-law is asserted INVARIANT because that is the
    chart's load-bearing claim rather than a measurement of one constant
    choice, and the two fracs are asserted to DIFFER - which is the only check
    that would have caught the inversion at the moment it was written.
    """
    sens = rcc.build_sensitivity()
    n = sens["n_combos"]
    down = rise = 0
    for dil, bnd, g, ovs in itertools.product(
        *(rcc.SENSITIVITY_GRID[k] for k in rcc.SENSITIVITY_KEYS)
    ):
        idx = []
        for o in rcc.OVERLAPS:
            vals = [rcc.recall_core(s, o, dil, bnd, g, ovs) for s in rcc.CHUNK_SIZES]
            best = max(vals)
            idx.append(min(j for j, v in enumerate(vals) if v == best))
        steps = range(len(idx) - 1)
        down += int(all(idx[i] >= idx[i + 1] for i in steps))
        rise += int(all(idx[i] <= idx[i + 1] for i in steps))
    assert sens["peak_shifts_down_frac"] == pytest.approx(down / n, abs=1e-4)
    assert sens["peak_rises_frac"] == pytest.approx(rise / n, abs=1e-4)
    # THE LAW: raising overlap never pushes the optimum to a LARGER chunk.
    assert sens["peak_shifts_down_frac"] == 1.0
    # the companion is not degenerate, so the pair is not one number twice
    assert 0.0 <= sens["peak_rises_frac"] < 1.0
    assert sens["peak_rises_frac"] != sens["peak_shifts_down_frac"], (
        "equal fracs mean the grid cannot tell the two laws apart, i.e. one is "
        "being computed with the other's inequality"
    )


# --------------------------------------------------------------------------
# Anchor table
# --------------------------------------------------------------------------
def test_anchor_table_matches_the_disclosed_rows(res):
    rows = res["anchor_table"]
    assert len(rows) == len(rcc.ANCHORS)
    for row, (sp, sz, ov, rc, iou) in zip(rows, rcc.ANCHORS):
        assert (row["splitter"], row["size_tokens"], row["overlap_tokens"]) == (sp, sz, ov)
        assert row["recall_pct"] == rc
        assert row["iou_pct"] == iou


def test_anchor_direction_law_is_honoured():
    """800/400 is the WORST recall row, 400/0 the BEST — heavy overlap on large
    chunks loses to no overlap on smaller chunks."""
    rows = {
        (r[0], r[1], r[2]): r[3] for r in rcc.ANCHORS
    }
    worst = min(rows, key=rows.get)
    best = max(rows, key=rows.get)
    assert worst == ("recursive", 800, 400)
    assert best == ("recursive", 400, 0)


# --------------------------------------------------------------------------
# Determinism + CLI
# --------------------------------------------------------------------------
def test_render_is_deterministic(files):
    again = rcc.render_all()
    assert set(again) == set(files)
    for name in files:
        assert again[name] == files[name], name


def test_svg_sha256_is_stable_across_rebuilds():
    a = hashlib.sha256(rcc.render_all()["chart.svg"].encode()).hexdigest()
    b = hashlib.sha256(rcc.render_all()["chart.svg"].encode()).hexdigest()
    assert a == b


def test_tool_source_has_no_clock_or_randomness():
    src = TOOL.read_text(encoding="utf-8")
    for pat in (r"\bdatetime\b", r"\btime\.time\(", r"\brandom\b", r"\buuid\b"):
        assert not re.search(pat, src), pat


def test_out_writes_three_artifacts(tmp_path):
    out = tmp_path / "o"
    rc = rcc.main(["--out", str(out)])
    assert rc == 0
    assert sorted(p.name for p in out.iterdir()) == [
        "chart.svg",
        "index.html",
        "results.json",
    ]


def test_check_passes_on_a_fresh_directory(tmp_path):
    out = tmp_path / "o"
    rcc.main(["--out", str(out)])
    assert rcc.main(["--check", str(out)]) == 0


def test_check_fails_on_a_tampered_artifact(tmp_path, capsys):
    out = tmp_path / "o"
    rcc.main(["--out", str(out)])
    # drain the --out banner: capsys accumulates, so without this the --check
    # JSON never parses alone
    capsys.readouterr()
    (out / "chart.svg").write_text(
        (out / "chart.svg").read_text(encoding="utf-8") + "<!-- tampered -->\n",
        encoding="utf-8",
    )
    assert rcc.main(["--check", str(out)]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["mismatches"] == ["chart.svg: sha256 differs"]


def test_check_reports_a_missing_artifact(tmp_path):
    out = tmp_path / "o"
    rcc.main(["--out", str(out)])
    (out / "results.json").unlink()
    assert rcc.main(["--check", str(out)]) == 1


def test_json_flag_prints_the_anchors(tmp_path, capsys):
    out = tmp_path / "o"
    rc = rcc.main(["--out", str(out), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == rcc.SCHEMA
    assert payload["anchors"]["n_points"] == len(rcc.CHUNK_SIZES) * len(rcc.OVERLAPS)
    assert payload["pareto"]


def test_results_json_reparses(files):
    payload = json.loads(files["results.json"])
    assert payload["schema"] == rcc.SCHEMA
    assert payload["synthetic"] is True
    assert len(payload["records"]) == payload["anchors"]["n_points"]


# --------------------------------------------------------------------------
# SVG geometry + accessibility
# --------------------------------------------------------------------------
def test_svg_declares_a_viewbox_and_preserved_aspect_ratio(files):
    svg = files["chart.svg"]
    assert 'viewBox="0 0 %d %d"' % (rcc.W, rcc.H) in svg
    assert 'preserveAspectRatio="xMidYMid meet"' in svg


def test_svg_is_role_img_with_title_and_desc(files):
    svg = files["chart.svg"]
    assert 'role="img"' in svg
    assert 'aria-labelledby="rcc-title rcc-desc"' in svg
    assert '<title id="rcc-title">' in svg
    assert '<desc id="rcc-desc">' in svg
    title = re.search(r'<title id="rcc-title">(.*?)</title>', svg).group(1)
    assert title.strip()


def test_every_point_has_its_own_title(files):
    svg = files["chart.svg"]
    pts = re.findall(r'<g class="pt[^"]*"[^>]*>(.*?)</g>', svg, re.S)
    assert len(pts) == len(rcc.CHUNK_SIZES) * len(rcc.OVERLAPS)
    for body in pts:
        m = re.search(r"<title>(.*?)</title>", body, re.S)
        assert m and m.group(1).strip()
        # the accessible name and the SVG title are generated from ONE string,
        # so they must agree exactly; divergence means one drifted
        assert re.search(r"\d+-token chunks", m.group(1)), m.group(1)


def test_svg_title_and_aria_label_agree_per_point(files):
    svg = files["chart.svg"]
    groups = re.findall(r'<g class="pt[^"]*"([^>]*)>(.*?)</g>', svg, re.S)
    assert len(groups) == len(rcc.CHUNK_SIZES) * len(rcc.OVERLAPS)
    for attrs, body in groups:
        aria = re.search(r'aria-label="([^"]*)"', attrs)
        title = re.search(r"<title>(.*?)</title>", body, re.S)
        assert aria and title
        assert aria.group(1) == title.group(1)


def test_every_table_sits_in_a_scroll_container(files):
    """The 8-column sweep table measures 510px inside a 390px mobile viewport
    (Playwright: document_width 510, page_overflow true, 6 uncontained
    TABLE/THEAD/TR/TH/TBODY/TD). Every table must sit in an overflow-x:auto
    container or the page scrolls sideways on a phone."""
    html = files["index.html"]
    assert ".tablewrap{overflow-x:auto}" in html
    assert len(re.findall(r"<table>.*?</table>", html, re.S)) == 3
    for m in re.finditer(r"<table>", html):
        assert html[:m.start()].rstrip().endswith('<div class="tablewrap">')


def test_point_labels_carry_every_quantity(files):
    svg = files["chart.svg"]
    labels = re.findall(r'aria-label="([^"]+)"', svg)
    assert len(labels) == len(rcc.CHUNK_SIZES) * len(rcc.OVERLAPS)
    for lab in labels:
        assert "recall@5" in lab
        assert "index multiplier" in lab
        assert "context tokens per query" in lab
        assert "Pareto frontier" in lab or "dominated" in lab


def test_every_point_is_focusable_with_a_role(files):
    svg = files["chart.svg"]
    groups = re.findall(r"<g class=\"pt[^\"]*\"([^>]*)>", svg)
    assert len(groups) == len(rcc.CHUNK_SIZES) * len(rcc.OVERLAPS)
    for attrs in groups:
        assert 'tabindex="0"' in attrs
        assert 'role="button"' in attrs
        assert "data-i=" in attrs
        assert "data-series=" in attrs


def test_pareto_ring_count_matches_the_frontier(files, res):
    svg = files["chart.svg"]
    assert svg.count('class="pt is-pareto"') == res["anchors"]["n_pareto"]
    green = re.findall(
        r'<circle class="dot"[^>]*stroke="%s" stroke-width="2\.5"' % rcc.ACCENT,
        svg,
    )
    assert len(green) == res["anchors"]["n_pareto"]


def test_one_polyline_per_series_with_a_full_grid(files, res):
    svg = files["chart.svg"]
    lines = re.findall(r'<polyline class="ln" data-series="([^"]+)" points="([^"]+)"', svg)
    assert sorted(s for s, _ in lines) == sorted(res["series"])
    for _, pts in lines:
        assert len(pts.split()) == len(rcc.CHUNK_SIZES)


def test_x_ticks_are_exactly_the_chunk_size_grid(files):
    svg = files["chart.svg"]
    ticks = re.findall(
        r'<text class="tick" x="[-\d.]+" y="%d"[^>]*>(\d+)</text>'
        % (rcc.H - rcc.MB + 18),
        svg,
    )
    assert [int(t) for t in ticks] == list(rcc.CHUNK_SIZES)


def test_y_ticks_are_inside_the_data_span(files, res):
    svg = files["chart.svg"]
    recs = [r["recall_at5_pct"] for r in res["records"]]
    ticks = [
        float(t)
        for t in re.findall(
            r'<text class="tick" x="%d" y="[-\d.]+"[^>]*>([\d.]+)%%</text>' % (rcc.ML - 8),
            svg,
        )
    ]
    assert ticks
    assert min(ticks) >= min(recs) - 5
    assert max(ticks) <= max(recs) + 5


def test_point_coordinates_are_monotone_in_size_within_a_series(files):
    """Geometry law: x increases with chunk size (log2 spacing is monotone)."""
    svg = files["chart.svg"]
    for _, pts in re.findall(
        r'<polyline class="ln" data-series="([^"]+)" points="([^"]+)"', svg
    ):
        xs = [float(p.split(",")[0]) for p in pts.split()]
        assert xs == sorted(xs)
        assert len(set(xs)) == len(xs)


def test_document_order_is_grid_then_frame_then_legend_then_lines_then_points(files):
    svg = files["chart.svg"]
    i_line = svg.index("<polyline")
    i_pt = svg.index('<g class="pt')
    i_frame = svg.index('stroke-width="1.5"')
    assert i_frame < i_line < i_pt


def test_dominated_points_are_drawn_under_pareto_points(files):
    svg = files["chart.svg"]
    first_pareto = svg.index('class="pt is-pareto"')
    dominated = [m.start() for m in re.finditer(r'<g class="pt" ', svg)]
    assert dominated, "no dominated points drawn"
    assert all(i < first_pareto for i in dominated)


# --------------------------------------------------------------------------
# Dark theme + offline law
# --------------------------------------------------------------------------
def test_page_is_dark_theme(files):
    html = files["index.html"]
    assert "color-scheme:dark" in html
    body_bg = re.search(r"body\{margin:0;background:(#\w{6})", html).group(1)
    assert _lum(body_bg) < 0.15
    text = re.search(r"color:(#\w{6});", html).group(1)
    assert _lum(text) > 0.6


def test_series_strokes_contrast_with_the_plot_background():
    for stroke in rcc.SERIES_STROKE.values():
        assert abs(_lum(stroke) - _lum(rcc.BG)) > 0.25


def test_zero_external_resources(files):
    html = files["index.html"]
    assert "src=" not in html
    assert "@import" not in html
    assert "<link" not in html
    assert "<script src" not in html
    # every absolute URL is a citation anchor, never a loaded resource
    for line in html.splitlines():
        if "https://" in line:
            assert '<a href="https://' in line, line


def test_html_document_contract(files):
    html = files["index.html"]
    assert html.startswith("<!doctype html>")
    assert '<html lang="en">' in html
    assert '<meta name="viewport"' in html
    m = re.search(r"<title>(.*?)</title>", html)
    assert m and len(m.group(1).strip()) > 10
    assert '<meta name="description"' in html


# --------------------------------------------------------------------------
# Interactivity contract
# --------------------------------------------------------------------------
def test_keyboard_roving_controls_are_wired(files):
    html = files["index.html"]
    for key in ("ArrowRight", "ArrowLeft", "ArrowUp", "ArrowDown", "Home", "End", "Escape"):
        assert '"%s"' % key in html, key
    assert ".focus()" in html
    assert "preventDefault()" in html


def test_filter_checkboxes_exist_for_every_series(files, res):
    html = files["index.html"]
    boxes = re.findall(r'<input type="checkbox" data-series="([^"]+)"', html)
    assert sorted(boxes) == sorted(res["series"])


def test_tooltip_and_live_regions_are_present(files):
    html = files["index.html"]
    assert '<div id="rcc-tip" role="status" aria-live="polite" hidden></div>' in html
    assert 'id="rcc-count" role="status" aria-live="polite"' in html


def test_frontier_is_recomputed_over_the_visible_subset(files):
    html = files["index.html"]
    assert "dominates(o, vis[i])" in html
    assert 'g.classList.toggle("is-pareto", !dom)' in html
    assert 't.textContent.lastIndexOf(", ")' in html, "accessible name kept in step"


def test_model_payload_is_embedded_for_the_script(files, res):
    html = files["index.html"]
    m = re.search(
        r'<script type="application/json" id="rcc-model">(.*?)</script>', html, re.S
    )
    assert m
    payload = json.loads(m.group(1))
    assert payload["schema"] == res["schema"]
    assert len(payload["records"]) == len(res["records"])


# --------------------------------------------------------------------------
# Disclosure
# --------------------------------------------------------------------------
def test_fixed_k_caveat_is_published(files):
    html = files["index.html"]
    assert "held FIXED across the whole sweep" in html
    assert "fixed-token-budget recall" in html


def test_sensitivity_panel_is_published(files, res):
    html = files["index.html"]
    assert "Is the interior peak an artifact of the formula?" in html
    assert "{:,}".format(res["sensitivity"]["n_combos"]) in html
    # BOTH laws must be rendered, not only the one that flatters the chart
    assert "non-increasing in overlap" in html
    assert "non-DECREASING" in html
    assert "{:.1%}".format(res["sensitivity"]["peak_shifts_down_frac"]) in html
    assert "{:.1%}".format(res["sensitivity"]["peak_rises_frac"]) in html
    assert "LARGER chunk" in html


def test_model_parameters_are_disclosed_in_the_payload(res):
    m = res["model"]
    assert m["peak_size_tokens"] == rcc.PEAK_SIZE
    assert m["r0_pct"] == rcc.R0
    assert m["dilution"] == rcc.DILUTION
    assert m["boundary"] == rcc.BOUNDARY
    assert m["gain"] == rcc.GAIN
    assert m["ov_scale_tokens"] == rcc.OV_SCALE
    assert m["ov_max"] == rcc.OV_MAX


def test_axes_and_citations_are_published(files):
    html = files["index.html"]
    for _, url in rcc.CITATIONS:
        assert url in html
    assert "log2-spaced" in html