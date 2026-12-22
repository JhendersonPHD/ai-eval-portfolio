#!/usr/bin/env python3
"""Pins for tools/benchmark_delta_waterfall_html.py (wave 118).

Every law in the tool's LAWS list is pinned here against the REAL CLI output
(subprocess) or the loaded module — never against a re-implementation.
Geometry is asserted by regexing the painted SVG, so a law that only holds in
the model but not on the canvas fails.
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "benchmark_delta_waterfall_html.py"
EXAMPLE = HERE / "benchmark_delta_waterfall_example.csv"
COMMITTED = HERE.parent / "runs" / "benchmark-delta-waterfall" / (
    "benchmark_delta_waterfall.html")

spec = importlib.util.spec_from_file_location("dw", TOOL)
MOD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MOD)

# --- fixtures (CSV text, written to tmp_path; never a repo copy) ------------

MIXED = """task,baseline,candidate,lower_is_better
retrieval_f1,0.71,0.84,no
citation_recall,0.62,0.58,yes
refusal_rate,0.04,0.03,yes
hallucination_rate,0.09,0.11,yes
latency_score,0.55,0.55,no
"""

# A lower-is-better task that IMPROVES (down glyph, improve colour) and a
# higher-is-better task that REGRESSES (down glyph, regress colour): the two
# channels must not be conflated.
GLYPH = """task,baseline,candidate,lower_is_better
latency_ms,120,90,yes
f1,0.8,0.7,no
flat,0.3,0.3,no
"""

# A running total that dips below zero -> the zero line must be painted.
NEG = """task,baseline,candidate,lower_is_better
penalty_a,1.0,0.2,no
penalty_b,0.5,-0.4,no
"""

# baseline 0 -> "percent of baseline" is undefined and must be an em dash.
ZERO_BASE = """task,baseline,candidate,lower_is_better
z,0.0,0.5,no
a,0.5,0.5,no
"""

# Sorting by delta magnitude would reorder these; CSV order must win.
ORDER = """task,baseline,candidate,lower_is_better
zzz_big_move,0.10,0.90,no
aaa_small_move,0.50,0.55,no
mmm_mid_move,0.20,0.30,no
"""

# All ties -> net 0, so "share of net" is undefined everywhere.
ALL_TIE = """task,baseline,candidate,lower_is_better
a,0.4,0.4,no
b,0.6,0.6,no
"""


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        capture_output=True, text=True, check=False,
        env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"},
    )


def write_csv(tmp_path: Path, text: str, name: str = "dw.csv") -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def envelope(csv_text: str, tmp_path: Path, *extra: str) -> dict:
    out = run(str(write_csv(tmp_path, csv_text)), "--json", *extra)
    assert out.returncode in (0, 3), out.stderr
    return json.loads(out.stdout)


def page(csv_text: str, tmp_path: Path) -> str:
    out = run(str(write_csv(tmp_path, csv_text)))
    assert out.returncode in (0, 3), out.stderr
    return out.stdout


BAR_RE = re.compile(
    r'<g><title>([^<]*)</title><rect x="([-\d.]+)" y="([-\d.]+)" width="(\d+)"'
    r' height="([-\d.]+)" fill="(#[0-9a-f]{6})" stroke="#5c6e88"')
TEXT_RE = re.compile(
    r'<text x="([-\d.]+)" y="([-\d.]+)" font-size="(\d+)" fill="(#[0-9a-f]{6})"'
    r' font-weight="(\w+)" text-anchor="(\w+)"[^>]*>([^<]*)</text>')
CONN_RE = re.compile(
    r'<line x1="([-\d.]+)" y1="([-\d.]+)" x2="([-\d.]+)" y2="([-\d.]+)" '
    r'stroke="#5c6e88" stroke-width="1" stroke-dasharray="3 3"/>')


def bars(page_text: str) -> list:
    return [(m.group(1), float(m.group(2)), float(m.group(3)),
             int(m.group(4)), float(m.group(5)), m.group(6))
            for m in BAR_RE.finditer(page_text)]


def texts(page_text: str) -> list:
    return [(float(m.group(1)), float(m.group(2)), int(m.group(3)),
             m.group(4), m.group(5), m.group(6), m.group(7))
            for m in TEXT_RE.finditer(page_text)]


def cell_order(page_text: str) -> list:
    """First-column task cells of the per-task table, in document order."""
    body = page_text.split('<tbody>')[1].split("</tbody>")[0]
    rows = re.findall(r"<tr>(.*?)</tr>", body, re.S)
    out = []
    for r in rows:
        first = re.search(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)
        if first:
            out.append(first.group(1))
    return out


# --- CSV LAW ---------------------------------------------------------------

def test_example_parses_in_csv_order():
    parsed = MOD.parse_rows(EXAMPLE)
    assert [t["task"] for t in parsed["tasks"]] == [
        "retrieval_f1", "citation_recall", "refusal_rate",
        "hallucination_rate", "latency_score"]


def test_example_has_no_unknown_or_missing_column():
    parsed = MOD.parse_rows(EXAMPLE)
    assert parsed["columns"] == ["task", "baseline", "candidate",
                                 "lower_is_better"]


@pytest.mark.parametrize("csv_text,needle", [
    (MIXED.replace(",lower_is_better\n", ",lower_is_better,note\n")
     .replace("no\n", "no,x\n"), "dw:unknown_columns note"),
    ("task,baseline\na,1\nb,2\n", "dw:missing_columns candidate"),
    ("task,baseline,candidate\na,1,2,no\nb,1\n", "dw:ragged_row 2"),
    ("task,baseline,candidate,lower_is_better\n,1,2,no\nb,1,2,no\n",
     "dw:empty_task row 2"),
    ("task,baseline,candidate,lower_is_better\na,1,2,no\na,3,4,no\n",
     "dw:duplicate_task a"),
    ("task,baseline,candidate,lower_is_better\na,abc,2,no\nb,1,2,no\n",
     "dw:bad_number row 2 baseline"),
    ("task,baseline,candidate,lower_is_better\na,1,,no\nb,1,2,no\n",
     "dw:bad_number row 2 candidate (empty)"),
    ("task,baseline,candidate,lower_is_better\na,1,nan,no\nb,1,2,no\n",
     "dw:bad_number row 2 candidate (not finite)"),
    ("task,baseline,candidate,lower_is_better\na,1,2,maybe\nb,1,2,no\n",
     "dw:bad_direction 'maybe' (row 2)"),
    ("task,baseline,candidate\na,1,2\n", "dw:too_few_rows 1 (need >= 2)"),
    ("task,baseline,candidate\n" + "".join("t%d,1,2\n" % i for i in range(13)),
     "dw:too_many_rows 13 (need <= 12)"),
    ("\n\n", "dw:empty_file"),
])
def test_csv_violations_fail_closed(tmp_path, csv_text, needle):
    out = run(str(write_csv(tmp_path, csv_text)))
    assert out.returncode == 1
    assert needle in out.stderr
    assert out.stdout == ""


def test_blank_lines_are_skipped_not_rows(tmp_path):
    text = "task,baseline,candidate\n\na,1,2\n\nb,1,3\n\n"
    env = envelope(text, tmp_path)
    assert env["n_tasks"] == 2


def test_column_order_is_permutation_safe(tmp_path):
    plain = MOD.parse_rows(write_csv(tmp_path, MIXED))
    shuffled = ("candidate,lower_is_better,task,baseline\n"
                "0.84,no,retrieval_f1,0.71\n"
                "0.58,yes,citation_recall,0.62\n"
                "0.03,yes,refusal_rate,0.04\n"
                "0.11,yes,hallucination_rate,0.09\n"
                "0.55,no,latency_score,0.55\n")
    perm = MOD.parse_rows(write_csv(tmp_path, shuffled, "p.csv"))
    assert [t["task"] for t in perm["tasks"]] == [
        t["task"] for t in plain["tasks"]]
    assert [t["baseline"] for t in perm["tasks"]] == [
        t["baseline"] for t in plain["tasks"]]
    assert [t["candidate"] for t in perm["tasks"]] == [
        t["candidate"] for t in plain["tasks"]]


def test_lower_is_better_defaults_to_higher_is_better(tmp_path):
    env = envelope("task,baseline,candidate\na,1,2\nb,2,1\n", tmp_path)
    assert [r["direction"] for r in env["tasks"]] == ["improvement",
                                                      "regression"]


@pytest.mark.parametrize("word", ["yes", "YES", "true", "True", "1", "0",
                                  "no", "false"])
def test_direction_words_accepted(tmp_path, word):
    env = envelope("task,baseline,candidate,lower_is_better\n"
                   "a,1,2,%s\nb,1,3,%s\n" % (word, word), tmp_path)
    assert env["n_tasks"] == 2


# --- DIRECTION LAW ---------------------------------------------------------

@pytest.mark.parametrize("delta,hib,want", [
    (0.0, True, "tie"), (0.0, False, "tie"),
    (0.5, True, "improvement"), (-0.5, True, "regression"),
    (0.5, False, "regression"), (-0.5, False, "improvement"),
])
def test_direction_of(delta, hib, want):
    assert MOD.direction_of(delta, hib) == want


def test_direction_is_per_task_not_global(tmp_path):
    env = envelope(GLYPH, tmp_path)
    by = {r["task"]: r for r in env["tasks"]}
    assert by["latency_ms"]["direction"] == "improvement"   # 120 -> 90, lower
    assert by["f1"]["direction"] == "regression"            # 0.8 -> 0.7, higher
    assert by["flat"]["direction"] == "tie"


# --- GLYPH-FROM-DELTA LAW --------------------------------------------------

@pytest.mark.parametrize("delta,want", [(1.0, "up"), (-1.0, "down"),
                                        (0.0, "tie")])
def test_glyph_of(delta, want):
    assert MOD.glyph_of(delta) == want


def test_glyph_and_colour_are_independent(tmp_path):
    """A lower-is-better improvement paints a DOWN glyph in the IMPROVE
    colour: change and goodness must not be the same channel."""
    env = envelope(GLYPH, tmp_path)
    by = {r["task"]: r for r in env["tasks"]}
    assert by["latency_ms"]["glyph"] == "down"
    assert by["latency_ms"]["direction"] == "improvement"
    assert by["f1"]["glyph"] == "down"
    assert by["f1"]["direction"] == "regression"
    pg = page(GLYPH, tmp_path)
    lat = [b for b in bars(pg) if b[0].startswith("latency_ms")][0]
    f1 = [b for b in bars(pg) if b[0].startswith("f1:")][0]
    assert lat[5] == MOD.IMPROVE            # same glyph channel, different fill
    assert f1[5] == MOD.REGRESS


# --- CUMULATIVE LAW --------------------------------------------------------

def test_running_total_starts_at_the_baseline_anchor(tmp_path):
    env = envelope(MIXED, tmp_path)
    assert env["tasks"][0]["cum_before_raw"] == pytest.approx(
        env["baseline_total"])
    assert env["baseline_total"] == pytest.approx(
        sum(r["baseline"] for r in env["tasks"]))


def test_running_total_ends_at_the_candidate_anchor(tmp_path):
    env = envelope(MIXED, tmp_path)
    assert env["tasks"][-1]["cum_after_raw"] == pytest.approx(
        env["candidate_total"])
    assert env["candidate_total"] == pytest.approx(
        sum(r["candidate"] for r in env["tasks"]))


def test_net_identity_and_chain(tmp_path):
    env = envelope(MIXED, tmp_path)
    assert env["net_identity_holds"] is True
    assert env["net_delta_raw"] == pytest.approx(
        env["candidate_total"] - env["baseline_total"])
    assert env["net_delta_raw"] == pytest.approx(
        sum(r["delta_raw"] for r in env["tasks"]))
    for a, b in zip(env["tasks"], env["tasks"][1:]):
        assert b["cum_before_raw"] == pytest.approx(a["cum_after_raw"])
    assert env["totals_identity"] is True
    assert env["n_improved"] + env["n_regressed"] + env["n_tie"] == (
        env["n_tasks"])


def test_every_delta_bar_floats_between_its_two_totals(tmp_path):
    env = envelope(MIXED, tmp_path)
    lay = MOD.layout(env)
    painted = bars(page(MIXED, tmp_path))
    assert len(painted) == env["n_tasks"] + 2
    for i, (row, p) in enumerate(zip(env["tasks"], painted[1:-1])):
        _t, x, y, _w, h, _fill = p
        y_before = lay["y"](row["cum_before_raw"])
        y_after = lay["y"](row["cum_after_raw"])
        bar = lay["bars"][i + 1]
        assert x == pytest.approx(bar["x"])
        assert y == pytest.approx(min(y_before, y_after), abs=0.06)
        assert h == pytest.approx(max(2.0, abs(y_before - y_after)), abs=0.06)


# --- ANCHOR LAW ------------------------------------------------------------

def test_anchors_are_full_bars_from_the_floor(tmp_path):
    env = envelope(MIXED, tmp_path)
    lay = MOD.layout(env)
    painted = bars(page(MIXED, tmp_path))
    floor = lay["y"](lay["lo"])
    for p, value in ((painted[0], env["baseline_total"]),
                     (painted[-1], env["candidate_total"])):
        _t, _x, y, _w, h, _fill = p
        assert y == pytest.approx(lay["y"](value), abs=2.06)
        assert y + h == pytest.approx(floor, abs=0.06)
    assert painted[0][0].startswith("BASELINE anchor")
    assert painted[-1][0].startswith("CANDIDATE anchor")


def test_anchor_titles_name_the_totals_in_words(tmp_path):
    env = envelope(MIXED, tmp_path)
    painted = bars(page(MIXED, tmp_path))
    assert "%.3f" % env["baseline_total"] in painted[0][0]
    assert "net move of %+.3f" % env["net_delta_raw"] in painted[-1][0]
    assert "not a variance" in painted[0][0]


def test_delta_bar_titles_carry_numbers_and_direction(tmp_path):
    env = envelope(MIXED, tmp_path)
    painted = bars(page(MIXED, tmp_path))
    for row, p in zip(env["tasks"], painted[1:-1]):
        title = p[0]
        assert row["task"] in title
        assert "%+.3f" % row["delta_raw"] in title
        assert row["direction"] in title
        assert MOD.esc("running total %.3f -> %.3f"
                       % (row["cum_before_raw"], row["cum_after_raw"])) in title


# --- ZERO-AXIS LAW ---------------------------------------------------------

def test_negative_running_total_forces_the_zero_line(tmp_path):
    env = envelope(NEG, tmp_path)
    runs = [env["baseline_total"]] + [r["cum_after_raw"] for r in env["tasks"]]
    assert env["axis"]["zero_in_range"] is True
    assert env["axis"]["lo"] == pytest.approx(min(runs))
    assert 0.0 in env["axis"]["ticks"]


def test_positive_range_is_padded_at_both_ends(tmp_path):
    env = envelope(MIXED, tmp_path)
    runs = [env["baseline_total"]] + [r["cum_after_raw"] for r in env["tasks"]]
    lo, hi = env["axis"]["lo"], env["axis"]["hi"]
    assert lo < min(runs) and hi > max(runs)


def test_no_bar_is_ever_clipped_by_the_frame(tmp_path):
    for csv_text in (MIXED, NEG, GLYPH, ZERO_BASE):
        env = envelope(csv_text, tmp_path)
        pg = page(csv_text, tmp_path)
        lay = MOD.layout(env)
        top_limit = MOD.TOP - 1e-6
        bottom_limit = MOD.TOP + MOD.PLOT_H + 1e-6
        for _t, _x, y, _w, h, _f in bars(pg):
            assert y >= top_limit, csv_text
            assert y + h <= bottom_limit, csv_text
        # and the headroom is real: the bar reaching the data maximum is not
        # flush with the top of the plot area
        assert lay["y"](max(runs_of(env))) > MOD.TOP


def runs_of(env: dict) -> list:
    return ([env["baseline_total"]] + [r["cum_after_raw"] for r in env["tasks"]]
            + [env["candidate_total"]])


# --- CONNECTOR LAW ---------------------------------------------------------

def test_one_connector_per_neighbour_pair_at_the_running_total_level(tmp_path):
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    conns = CONN_RE.findall(pg)
    assert len(conns) == env["n_tasks"] + 1     # n+2 bars -> n+1 joins
    lay = MOD.layout(env)
    levels = [b["y"] for b in lay["bars"]]
    for i, c in enumerate(conns):
        x1, y1, x2, y2 = (float(c[0]), float(c[1]), float(c[2]), float(c[3]))
        assert y1 == pytest.approx(levels[i], abs=0.06)
        assert y2 == pytest.approx(levels[i + 1], abs=0.06)
        assert x1 == pytest.approx(lay["bars"][i]["x"] + MOD.BAR_W, abs=0.06)
        assert x2 == pytest.approx(lay["bars"][i + 1]["x"], abs=0.06)


# --- VALUE-TWIN LAW --------------------------------------------------------

def test_every_bar_paints_its_numbers_as_text(tmp_path):
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    painted = [t[6] for t in texts(pg)]
    for row in env["tasks"]:
        assert "%s %+.3f" % (MOD.GLYPH[row["glyph"]], row["delta_raw"]) in (
            painted)
        assert "→ %.3f" % row["cum_after_raw"] in painted
    assert "%.3f" % env["baseline_total"] in painted
    assert "%.3f" % env["candidate_total"] in painted


def _label_at(ts, content, cx):
    """The one text painted with `content` at this bar's centre x."""
    hits = [t for t in ts if t[6] == content and abs(float(t[0]) - cx) < 1.0]
    assert len(hits) == 1, (content, hits)
    return hits[0]


def test_labels_sit_above_the_delta_and_below_the_total(tmp_path):
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    lay = MOD.layout(env)
    ts = texts(pg)
    for row, bar in zip(env["tasks"], lay["bars"][1:-1]):
        delta_label = "%s %+.3f" % (MOD.GLYPH[row["glyph"]], row["delta_raw"])
        cum_label = "→ %.3f" % row["cum_after_raw"]
        top = min(bar["y"], bar["y_before"])
        bottom = top + max(2.0, abs(bar["y"] - bar["y_before"]))
        cx = bar["x"] + MOD.BAR_W / 2.0
        d = _label_at(ts, delta_label, cx)
        c = _label_at(ts, cum_label, cx)
        assert d[1] == pytest.approx(top - 8, abs=0.06)      # delta ABOVE
        assert c[1] == pytest.approx(bottom + 15, abs=0.06)  # total BELOW


def test_running_total_label_flips_above_when_the_bar_reaches_the_band(
        tmp_path):
    """LABEL-PLACEMENT sub-law: a bar whose bottom hits the axis-label band
    moves its running-total label ABOVE the bar instead of colliding."""
    env = envelope(NEG, tmp_path)
    pg = page(NEG, tmp_path)
    lay = MOD.layout(env)
    last = lay["bars"][-2]                 # the task bar attaining the floor
    row = env["tasks"][-1]
    cum_label = "→ %.3f" % row["cum_after_raw"]
    ts = texts(pg)
    hits = [t for t in ts if t[6] == cum_label]
    assert len(hits) == 1
    top = min(last["y"], last["y_before"])
    assert hits[0][1] == pytest.approx(top - 24, abs=0.06)   # flipped above
    assert hits[0][1] < MOD.LABEL_BAND


def test_task_labels_are_truncated_with_an_ellipsis(tmp_path):
    long_name = "x" * 40
    env = envelope("task,baseline,candidate\n%s,1,2\nb,1,3\n" % long_name,
                   tmp_path)
    assert len(env["tasks"][0]["task"]) == 40
    pg = page("task,baseline,candidate\n%s,1,2\nb,1,3\n" % long_name,
              tmp_path)
    assert MOD.trunc(long_name) in pg       # the AXIS label truncates
    assert long_name in cell_order(pg)      # the table keeps it whole


# --- CONTRAST LAW ----------------------------------------------------------

def _local_lum(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    ch = []
    for i in (0, 2, 4):
        v = int(h[i:i + 2], 16) / 255.0
        ch.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def _local_contrast(a: str, b: str) -> float:
    la, lb = _local_lum(a), _local_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


@pytest.mark.parametrize("name", ["improve_vs_bg", "regress_vs_bg",
                                  "tie_vs_bg", "anchor_base_vs_bg",
                                  "anchor_cand_vs_bg", "fg_vs_bg",
                                  "muted_vs_bg", "min_text_vs_bg"])
def test_text_colours_clear_4_5(tmp_path, name):
    env = envelope(MIXED, tmp_path)
    assert env["contrast"][name] >= 4.5


@pytest.mark.parametrize("name", ["grid_vs_bg", "border_vs_bg",
                                  "min_mark_vs_bg"])
def test_marks_clear_3(tmp_path, name):
    env = envelope(MIXED, tmp_path)
    assert env["contrast"][name] >= 3.0


def test_contrast_numbers_are_recomputed_independently(tmp_path):
    env = envelope(MIXED, tmp_path)
    assert env["contrast"]["fg_vs_bg"] == pytest.approx(
        round(_local_contrast(MOD.FG, MOD.BG), 3))
    assert env["contrast"]["regress_vs_bg"] == pytest.approx(
        round(_local_contrast(MOD.REGRESS, MOD.BG), 3))
    assert env["contrast"]["grid_vs_bg"] == pytest.approx(
        round(_local_contrast(MOD.GRID, MOD.BG), 3))


def test_every_painted_fill_is_a_declared_colour():
    declared = {MOD.BG, MOD.CARD, MOD.FG, MOD.MUTED, MOD.GRID, MOD.BORDER,
                MOD.IMPROVE, MOD.REGRESS, MOD.TIE, MOD.ANCHOR_BASE,
                MOD.ANCHOR_CAND}
    fills = set()
    for name in dir(MOD):
        v = getattr(MOD, name)
        if isinstance(v, str) and re.fullmatch(r"#[0-9a-f]{6}", v):
            fills.add(v.upper())
    assert fills <= {d.upper() for d in declared}


# --- SCALE LAW -------------------------------------------------------------

def test_ticks_are_step_multiples_with_a_readable_count(tmp_path):
    for csv_text in (MIXED, NEG, GLYPH, ORDER, ZERO_BASE):
        env = envelope(csv_text, tmp_path)
        a = env["axis"]
        assert 3 <= len(a["ticks"]) <= 7, csv_text
        for t in a["ticks"]:
            ratio = t / a["step"]
            assert abs(ratio - round(ratio)) < 1e-6, (csv_text, t)
        assert a["ticks"] == sorted(a["ticks"])
        assert a["ticks"][0] >= a["lo"] - 1e-9
        assert a["ticks"][-1] <= a["hi"] + 1e-9


@pytest.mark.parametrize("span,want", [
    (0.1378, 0.02), (2.11, 0.5), (138.0, 20.0), (1e-06, 2e-07),
])
def test_nice_step_ladder(span, want):
    assert MOD.nice_step(span) == pytest.approx(want)


def test_nice_step_always_yields_3_to_7_ticks_over_a_wide_sweep():
    for exp in range(-6, 7):
        for mult in (1.0, 1.7, 3.3, 9.9):
            span = mult * 10.0 ** exp
            step = MOD.nice_step(span)
            assert step > 0
            assert 2.9 <= span / step <= 10.5, (span, step)


def test_every_tick_is_painted_and_the_axis_is_titled(tmp_path):
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    painted = [t[6] for t in texts(pg)]
    for t in env["axis"]["ticks"]:
        assert ("%g" % t) in painted
    assert "cumulative score total</text>" in pg
    assert 'transform="rotate(-90' in pg
    assert env["axis"]["unit"] == "cumulative score total"


def test_the_axis_floor_is_disclosed_in_words(tmp_path):
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    assert "axis floor %.3f (not zero)" % env["axis"]["lo"] in pg
    env_neg = envelope(NEG, tmp_path)
    pg_neg = page(NEG, tmp_path)
    assert "axis floor %.3f (zero line painted)" % env_neg["axis"]["lo"] in (
        pg_neg)


# --- TRAP LAW --------------------------------------------------------------

def test_trap_flags_an_offsetting_net(tmp_path):
    env = envelope(MIXED, tmp_path)
    assert env["trap"]["flagged"] is True
    assert env["trap"]["n_regressed"] == 1
    assert env["trap"]["hidden_magnitude"] == pytest.approx(0.02)
    assert "hiding 0.020" in env["trap"]["note"]
    assert "Read the per-task bars" in env["trap"]["note"]


def test_trap_stays_quiet_when_net_and_parts_agree(tmp_path):
    for csv_text in (NEG, GLYPH, ZERO_BASE):
        env = envelope(csv_text, tmp_path)
        assert env["trap"]["flagged"] is False, csv_text
        assert "No offsetting mask here" in env["trap"]["note"], csv_text


def test_worst_and_best_are_named_in_words(tmp_path):
    env = envelope(MIXED, tmp_path)
    assert env["worst"]["task"] == "hallucination_rate"
    assert env["worst"]["direction"] == "regression"
    assert env["best"]["task"] == "retrieval_f1"
    assert env["best"]["direction"] == "improvement"
    pg = page(MIXED, tmp_path)
    assert "<td>worst regression</td>" in pg
    assert "<td>hallucination_rate</td>" in pg
    assert "<td>best improvement</td>" in pg
    assert "<td>retrieval_f1</td>" in pg


def test_worst_and_best_say_em_dash_when_a_slot_is_empty(tmp_path):
    env = envelope(NEG, tmp_path)
    assert env["best"] is None
    assert env["worst"]["task"] == "penalty_b"
    pg = page(NEG, tmp_path)
    assert "<td>best improvement</td><td>%s</td>" % MOD.EM_DASH in pg


def test_three_views_ship_in_one_table(tmp_path):
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    for header in ("delta", "delta % of baseline", "share of net"):
        assert header in pg
    for row in env["tasks"]:
        assert "%+.1f%%" % row["delta_pct"] in pg
        assert "%+.1f%%" % row["share_of_net"] in pg


def test_zero_baseline_percent_is_an_em_dash_not_a_crash(tmp_path):
    env = envelope(ZERO_BASE, tmp_path)
    assert env["tasks"][0]["delta_pct"] is None
    assert env["tasks"][0]["delta_pct_raw"] is None
    pg = page(ZERO_BASE, tmp_path)
    assert "<td>%s</td>" % MOD.EM_DASH in pg


def test_zero_net_share_is_an_em_dash(tmp_path):
    env = envelope(ALL_TIE, tmp_path)
    assert env["net_delta_raw"] == 0
    assert all(r["share_of_net"] is None for r in env["tasks"])
    assert env["net_pct"] == 0.0    # a zero NET is a real 0%; only a zero
                                    # BASELINE makes net_pct undefined


# --- TABLE TWIN LAW --------------------------------------------------------

def test_table_has_a_caption_and_scoped_headers(tmp_path):
    pg = page(MIXED, tmp_path)
    assert "<caption>" in pg and "</caption>" in pg
    assert 'scope="col"' in pg
    assert 'scope="row"' in pg


def test_table_row_count_matches_tasks_plus_total(tmp_path):
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    assert len(cell_order(pg)) == env["n_tasks"] + 1


def test_total_row_twins_the_envelope(tmp_path):
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    total = re.search(r'<tr><th scope="row">TOTAL</th>(.*?)</tr>', pg,
                      re.S).group(1)
    cells = re.findall(r"<th[^>]*>(.*?)</th>", total, re.S)
    assert cells[0] == "%.3f" % env["baseline_total"]
    assert cells[1] == "%.3f" % env["candidate_total"]
    assert cells[2] == "%+.3f" % env["net_delta_raw"]
    assert cells[5] == "%d imp / %d reg / %d tie" % (env["n_improved"],
                                                     env["n_regressed"],
                                                     env["n_tie"])
    assert cells[6] == "%.3f" % env["baseline_total"]
    assert cells[7] == "%.3f" % env["candidate_total"]


def test_table_cells_carry_the_raw_running_totals(tmp_path):
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    for row in env["tasks"]:
        assert "<td>%.3f</td><td>%.3f</td>" % (row["cum_before_raw"],
                                               row["cum_after_raw"]) in pg


# --- ACCESSIBILITY LAW -----------------------------------------------------

def test_svg_is_an_img_with_labelledby_and_title_desc_first(tmp_path):
    pg = page(MIXED, tmp_path)
    svg_open = pg[pg.index("<svg"):pg.index(">", pg.index("<svg")) + 1]
    assert 'role="img"' in svg_open
    m = re.search(r'aria-labelledby="([^"]+)"', svg_open)
    assert m
    ids = m.group(1).split()
    body = pg[pg.index(">", pg.index("<svg")) + 1:]
    for i in ids:
        assert '<%s id="%s">' % ("title" if i.endswith("-t") else "desc", i) \
            in body
    first = re.match(r"<(title|desc) ", body)
    assert first.group(1) == "title"
    second = re.search(r"</title><(title|desc) ", body)
    assert second.group(1) == "desc"


def test_desc_enumerates_every_task_delta_and_direction(tmp_path):
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    desc = re.search(r'<desc id="dw-d">(.*?)</desc>', pg, re.S).group(1)
    assert "Waterfall of task-by-task score deltas" in desc
    for row in env["tasks"]:
        assert "%s: %+.3f %s." % (row["task"], row["delta_raw"],
                                  row["direction"]) in desc
    assert "%d improvements" % env["n_improved"] in desc


def test_html_has_lang_charset_and_a_title(tmp_path):
    pg = page(MIXED, tmp_path)
    assert '<html lang="en">' in pg
    assert '<meta charset="utf-8">' in pg
    assert "<title>" in pg and "</title>" in pg


# --- DOCUMENT-ORDER LAW ----------------------------------------------------

def test_tasks_render_in_csv_order_never_sorted(tmp_path):
    env = envelope(ORDER, tmp_path)
    assert [r["task"] for r in env["tasks"]] == [
        "zzz_big_move", "aaa_small_move", "mmm_mid_move"]
    pg = page(ORDER, tmp_path)
    assert cell_order(pg)[:3] == ["zzz_big_move", "aaa_small_move",
                                  "mmm_mid_move"]
    svg_order = [b[0].split(":")[0] for b in bars(pg)][1:-1]
    assert svg_order == ["zzz_big_move", "aaa_small_move", "mmm_mid_move"]


def test_divergence_from_ibcs_sorting_is_disclosed(tmp_path):
    pg = page(MIXED, tmp_path)
    assert "never sorted" in pg
    assert "IBCS C06 sorts by variance" in pg


# --- ZERO-EXTERNAL-REF LAW -------------------------------------------------

@pytest.mark.parametrize("needle", ["<script", "<link", "src=", "@import",
                                    "url(", "xmlns", "http"])
def test_no_external_reference(needle, tmp_path):
    pg = page(MIXED, tmp_path)
    assert needle not in pg


def test_page_is_a_single_self_contained_document(tmp_path):
    pg = page(MIXED, tmp_path)
    assert pg.startswith("<!DOCTYPE html>")
    assert pg.rstrip().endswith("</html>")
    assert pg.count("<svg") == 1 and pg.count("</svg>") == 1
    assert pg.count("<style>") == 1


# --- PRINT LAW -------------------------------------------------------------

def test_print_block_is_always_present(tmp_path):
    pg = page(MIXED, tmp_path)
    assert "@media print" in pg
    assert "background:#fff" in pg


# --- DETERMINISM LAW -------------------------------------------------------

def test_renders_are_byte_identical(tmp_path):
    a = page(MIXED, tmp_path)
    b = page(MIXED, tmp_path)
    assert a == b
    env_a = envelope(MIXED, tmp_path)
    env_b = envelope(MIXED, tmp_path)
    assert {k: v for k, v in env_a.items()} == env_b


def test_envelope_carries_the_page_hash_and_size(tmp_path):
    pg = page(MIXED, tmp_path)
    env = envelope(MIXED, tmp_path)
    import hashlib
    assert env["html_sha256"] == hashlib.sha256(
        pg.encode("utf-8")).hexdigest()
    assert env["page_bytes"] == len(pg.encode("utf-8"))


def test_envelope_has_no_clock_or_host(tmp_path):
    env = envelope(MIXED, tmp_path)
    banned = ("generated", "timestamp", "created", "mtime", "hostname",
              "cwd", "_at", "_date", "_time", "_ts")
    for k in env:
        assert not any(b in k.lower() for b in banned), k


def test_committed_artefact_matches_a_fresh_render():
    assert COMMITTED.exists()
    committed = COMMITTED.read_text(encoding="utf-8")
    fresh = run(str(EXAMPLE)).stdout
    assert committed == fresh


def test_check_mode_detects_drift(tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    html = out_dir / "p.html"
    r1 = run(str(write_csv(tmp_path, MIXED)), "--out", str(html))
    assert r1.returncode == 3
    ok = run(str(write_csv(tmp_path, MIXED)), "--out", str(html),
             "--check", str(html))
    assert ok.returncode == 0
    assert "dw:check_ok" in ok.stdout
    html.write_text(html.read_text() + "\n", encoding="utf-8")
    drift = run(str(write_csv(tmp_path, MIXED)), "--out", str(html),
                "--check", str(html))
    assert drift.returncode == 1
    assert "dw:check_drift" in drift.stderr
    # A drift must NOT rewrite the committed artefact.
    assert html.read_text().endswith("\n")


# --- LEAK LAW --------------------------------------------------------------

def test_artefacts_never_contain_the_private_root(tmp_path):
    home = str(Path.home())
    env = envelope(MIXED, tmp_path)
    pg = page(MIXED, tmp_path)
    assert home not in pg
    assert home not in json.dumps(env)
    assert env["source_note"].startswith("relocatable: ")


def test_relocatable_falls_back_to_the_bare_name(tmp_path):
    assert MOD.relocatable("/nowhere/at/all/x.csv") == "x.csv"
    assert MOD.relocatable(EXAMPLE) == "tools/benchmark_delta_waterfall_example.csv"


# --- RC LAW ----------------------------------------------------------------

def test_rc_zero_when_nothing_regressed(tmp_path):
    out = run(str(write_csv(tmp_path, "task,baseline,candidate\na,1,2\n"
                                      "b,1,5\n")), "--json")
    assert out.returncode == 0
    assert json.loads(out.stdout)["gate_rc"] == 0


def test_rc_three_when_a_task_regressed_in_every_output_mode(tmp_path):
    csv_file = str(write_csv(tmp_path, MIXED))
    for extra in ([], ["--json"]):
        out = run(csv_file, *extra)
        assert out.returncode == 3, extra
    html = tmp_path / "o.html"
    res = tmp_path / "o.json"
    out = run(csv_file, "--out", str(html), "--results", str(res))
    assert out.returncode == 3
    assert html.exists() and res.exists()
    assert json.loads(res.read_text())["gate_rc"] == 3


def test_rc_one_on_io_error(tmp_path):
    out = run(str(tmp_path / "missing.csv"))
    assert out.returncode == 1
    assert out.stderr.startswith("dw:io ")


def test_rc_two_on_usage(tmp_path):
    assert run().returncode == 2
    assert run(str(write_csv(tmp_path, MIXED)), "--nope").returncode == 2


def test_usage_error_beats_a_regression(tmp_path):
    """Precedence: 1 (io/validation) beats 3 (gate) beats 0; 2 beats all."""
    out = run(str(tmp_path / "missing.csv"), "--json")
    assert out.returncode == 1
    assert run().returncode == 2


# --- laws metadata ---------------------------------------------------------

def test_laws_and_sources_ship_in_the_envelope(tmp_path):
    env = envelope(MIXED, tmp_path)
    assert len(env["laws"]) == 19
    assert env["schema"] == "l3-portfolio/benchmark-delta-waterfall/v1"
    assert env["sources"]
    for s in env["sources"]:
        assert s.startswith("https://")
    assert env["n_tasks"] == 5
    assert "lower_is_better" in env["columns"]


def test_example_csv_covers_the_laws_it_ships_with():
    env = envelope(EXAMPLE.read_text(), HERE)
    assert env["trap"]["flagged"] is True
    assert env["n_regressed"] == 1 and env["n_tie"] == 1
    assert env["net_delta_raw"] > 0
