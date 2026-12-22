"""Wave 94 pins — tools/csv_pareto_scatter_html.py (CSV -> HTML snippet
of the latency-vs-accuracy Pareto frontier). Laws pinned: CSV header
exactly {model, latency_ms, accuracy_pct} order/case-insensitive; row
laws (plain float, ranges, uniqueness) with 1-based row numbers;
Pareto dominance (identical duplicates BOTH on frontier); geometry
(5% pad, degenerate +-0.55, 5+5 ticks x-first, cx-ascending, cy-
inverted, round-linejoin polyline only >= 2 frontier, muted before
accent); snippet document (figure/figcaption, role=img, aria-label,
root title, per-point titles, cps- prefix, zero CDN, escapes);
determinism; CLI rc 0/1/2 + --json/--out/--title/--width/--height.
"""
from __future__ import annotations

import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from csv_pareto_scatter_html import (
    DEFAULT_TITLE,
    DEFAULT_X_AXIS,
    X_AXES,
    _fmt_x,
    _padded,
    frontier_segments,
    pareto,
    read_csv,
    render,
    required_cols,
)

TOOL = Path(__file__).with_name("csv_pareto_scatter_html.py")
EXAMPLE = Path(__file__).with_name("csv_pareto_scatter_example.csv")


def write_csv(tmp_path: Path, body: str, name: str = "d.csv") -> Path:
    p = tmp_path / name
    p.write_text(body, encoding="utf-8")
    return p


# ---------------------------------------------------------------- parser
class Cap(HTMLParser):
    """Capture elements in document order + figcaption/title text.
    Per-context depth trackers (wave-93 lesson: shared depth collides)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.elements: list[tuple[str, dict]] = []
        self.figcaptions: list[str] = []
        self.all_titles: list[str] = []
        self._fc_depth = 0
        self._fc_buf: list[str] = []
        self._t_depth = 0
        self._t_buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))
        if tag == "figcaption":
            self._fc_depth = 1
            self._fc_buf = []
        elif self._fc_depth:
            self._fc_buf.append(tag)
        if tag == "title":
            self._t_depth = 1
            self._t_buf = []
        elif self._t_depth:
            self._t_buf.append(tag)

    def handle_endtag(self, tag):
        if tag == "figcaption" and self._fc_depth:
            self._fc_depth = 0
            self.figcaptions.append("".join(self._fc_buf))
        if tag == "title" and self._t_depth:
            self._t_depth -= 1
            if self._t_depth == 0:
                self.all_titles.append("".join(self._t_buf))

    def handle_data(self, data):
        if self._fc_depth:
            self._fc_buf.append(data)
        if self._t_depth:
            self._t_buf.append(data)


def parse(html_text: str) -> Cap:
    c = Cap()
    c.feed(html_text)
    c.close()
    return c


def circles(html_text: str) -> list[dict]:
    return [a for t, a in parse(html_text).elements if t == "circle"]


def texts(html_text: str, cls: str) -> list[dict]:
    return [a for t, a in parse(html_text).elements
            if t == "text" and cls in (a.get("class") or "")]


# ---------------------------------------------------------------- header
def test_example_csv_frontier_law():
    rows, errs = read_csv(EXAMPLE)
    assert errs == []
    assert [r["model"] for r in rows] == [
        "alpha", "beta", "gamma", "delta", "epsilon", "zeta"]
    fr, dom = pareto(rows)
    assert fr == {"alpha", "epsilon", "zeta"}
    assert dom == {"beta", "gamma", "delta"}


def test_header_order_insensitive(tmp_path):
    p = write_csv(tmp_path, "accuracy_pct,model,latency_ms\n9,a,5\n")
    rows, errs = read_csv(p)
    assert errs == [] and rows[0]["model"] == "a"


def test_header_case_insensitive(tmp_path):
    p = write_csv(tmp_path, "MODEL,Latency_MS,ACCURACY_PCT\na,5,9\n")
    rows, errs = read_csv(p)
    assert errs == [] and rows[0]["model"] == "a"


def test_header_whitespace_tolerated(tmp_path):
    p = write_csv(tmp_path, " model , latency_ms , accuracy_pct \na,5,9\n")
    rows, errs = read_csv(p)
    assert errs == []


def test_header_missing_column(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms\na,5\n")
    rows, errs = read_csv(p)
    assert rows == [] and "header must contain exactly" in errs[0]


def test_header_extra_column(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct,extra\na,5,9,x\n")
    rows, errs = read_csv(p)
    assert "header must contain exactly" in errs[0]


def test_header_duplicate_column(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,model\na,5,b\n")
    rows, errs = read_csv(p)
    assert "header must contain exactly" in errs[0]


def test_empty_file_no_header(tmp_path):
    p = write_csv(tmp_path, "")
    rows, errs = read_csv(p)
    assert errs and "empty CSV" in errs[0]


# ------------------------------------------------------------------ rows
def test_row_bad_latency(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct\na,fast,9\n")
    rows, errs = read_csv(p)
    assert rows == [] and errs == ["row 1: latency_ms 'fast' not a plain float"]


def test_row_negative_latency(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct\na,-5,9\n")
    rows, errs = read_csv(p)
    assert "latency_ms -5 < 0" in errs[0]


def test_row_accuracy_out_of_range(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct\na,5,101\n")
    rows, errs = read_csv(p)
    assert "outside [0, 100]" in errs[0]
    p2 = write_csv(tmp_path, "model,latency_ms,accuracy_pct\na,5,-1\n")
    _, errs2 = read_csv(p2)
    assert "outside [0, 100]" in errs2[0]


def test_row_empty_model(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct\n,5,9\n")
    rows, errs = read_csv(p)
    assert errs == ["row 1: empty model name"]


def test_row_duplicate_model(tmp_path):
    p = write_csv(tmp_path,
                  "model,latency_ms,accuracy_pct\na,5,9\na,6,8\n")
    rows, errs = read_csv(p)
    assert len(rows) == 1 and "duplicate model 'a'" in errs[0]


def test_row_number_is_data_relative(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct\na,5,9\nb,x,8\n")
    _, errs = read_csv(p)
    assert errs == ["row 2: latency_ms 'x' not a plain float"]


def test_row_comma_thousands_rejected(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct\na,\"1,234\",9\n")
    rows, errs = read_csv(p)
    assert "not a plain float" in errs[0]


def test_row_bom_tolerated(tmp_path):
    p = tmp_path / "bom.csv"
    p.write_bytes(("model,latency_ms,accuracy_pct\na,5,9\n")
                  .encode("utf-8-sig"))
    rows, errs = read_csv(p)
    assert errs == [] and rows[0]["model"] == "a"


def test_missing_file(tmp_path):
    rows, errs = read_csv(tmp_path / "nope.csv")
    assert "not a file" in errs[0]


# ------------------------------------------------------------- pareto law
def test_pareto_identical_duplicates_both_frontier():
    rows = [{"model": "a", "latency_ms": 5.0, "accuracy_pct": 90.0},
            {"model": "b", "latency_ms": 5.0, "accuracy_pct": 90.0},
            {"model": "c", "latency_ms": 9.0, "accuracy_pct": 50.0}]
    fr, dom = pareto(rows)
    assert fr == {"a", "b"} and dom == {"c"}


def test_pareto_single_model_on_frontier():
    rows = [{"model": "solo", "latency_ms": 1.0, "accuracy_pct": 1.0}]
    fr, dom = pareto(rows)
    assert fr == {"solo"} and dom == set()


def test_pareto_empty():
    fr, dom = pareto([])
    assert fr == set() and dom == set()


def test_pareto_equal_accuracy_lower_latency_dominates():
    rows = [{"model": "slow", "latency_ms": 9.0, "accuracy_pct": 80.0},
            {"model": "fast", "latency_ms": 2.0, "accuracy_pct": 80.0}]
    fr, dom = pareto(rows)
    assert fr == {"fast"} and dom == {"slow"}


# -------------------------------------------------------------- geometry
def test_pad_law_normal_and_degenerate():
    assert _padded(0, 10) == pytest.approx((-0.5, 10.5))
    lo, hi = _padded(7, 7)
    assert lo == pytest.approx(6.45) and hi == pytest.approx(7.55)


def test_svg_a11y_and_document_laws():
    rows, _ = read_csv(EXAMPLE)
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
    c = parse(svg)
    svgs = [a for t, a in c.elements if t == "svg"]
    assert len(svgs) == 1
    assert svgs[0].get("role") == "img"
    assert DEFAULT_TITLE in svgs[0].get("aria-label")
    assert "6 models" in svgs[0].get("aria-label")
    assert svgs[0].get("viewbox") == "0 0 800 500"   # parser lowercases
    assert c.all_titles and DEFAULT_TITLE in c.all_titles[0]
    assert svg.startswith('<figure class="cps-wrap">')


def test_figcaption_law():
    rows, _ = read_csv(EXAMPLE)
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
    c = parse(svg)
    assert len(c.figcaptions) == 1
    fc = c.figcaptions[0]
    assert DEFAULT_TITLE in fc
    assert "6 models" in fc
    assert "alpha, epsilon, zeta" in fc
    assert "dominated: 3" in fc


def test_tick_laws_x_first_then_y():
    rows, _ = read_csv(EXAMPLE)
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
    xt = texts(svg, "cps-tick")
    assert len(xt) == 10
    assert all(t.get("text-anchor") == "middle" for t in xt[:5])
    assert all(t.get("text-anchor") == "end" for t in xt[5:])


def test_axis_label_laws():
    rows, _ = read_csv(EXAMPLE)
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
    assert len(texts(svg, "cps-alabel")) == 2
    assert "rotate(-90" in svg       # y label rotated (law)
    assert "latency (ms)" in svg and "accuracy (%)" in svg


def test_circle_laws():
    rows, _ = read_csv(EXAMPLE)
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
    cs = circles(svg)
    assert len(cs) == 6
    assert all(c.get("r") == "6" for c in cs)
    tips = [t for t in parse(svg).all_titles
            if ": " in t and t.endswith(" acc")]
    assert any(t.startswith("alpha: 100 ms, 90% acc") for t in tips)


def test_muted_before_accent_law():
    rows, _ = read_csv(EXAMPLE)
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
    seq = ["dom" if "cps-pt-dom" in c["class"] else "front"
           for c in circles(svg)]
    assert seq == ["dom", "dom", "dom", "front", "front", "front"]


def test_cx_ascending_and_cy_inverted():
    rows = [{"model": "lo", "latency_ms": 10.0, "accuracy_pct": 20.0},
            {"model": "hi", "latency_ms": 90.0, "accuracy_pct": 80.0}]
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
    cs = circles(svg)
    assert len(cs) == 2
    lo_c = min(cs, key=lambda c: float(c["cx"]))   # low latency -> min cx
    hi_c = max(cs, key=lambda c: float(c["cx"]))
    assert float(lo_c["cy"]) > float(hi_c["cy"])   # cy inverted (law)


def test_polyline_laws():
    rows, _ = read_csv(EXAMPLE)
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
    pls = [a for t, a in parse(svg).elements if t == "polyline"]
    assert len(pls) == 1
    pts = [tuple(map(float, p.split(",")))
           for p in pls[0]["points"].split()]
    xs = [p[0] for p in pts]
    assert xs == sorted(xs)                 # latency-ascending (law)
    assert "stroke-linejoin:round" in svg   # in the <style> block
    assert 'class="cps-line"' in svg


def test_no_polyline_with_single_or_zero_frontier():
    rows = [{"model": "solo", "latency_ms": 5.0, "accuracy_pct": 50.0}]
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
    assert "<polyline" not in svg
    svg0 = render([], set(), set(), DEFAULT_TITLE, 800, 500)
    assert "<polyline" not in svg0 and "<circle" not in svg0
    assert "0 models" in svg0 and "frontier: none" in svg0


def test_escape_law():
    rows = [{"model": "a&b<c", "latency_ms": 5.0, "accuracy_pct": 9.0}]
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, "T&<>", 800, 500)
    assert "a&amp;b&lt;c" in svg
    assert "T&amp;&lt;&gt;" in svg
    assert "<script" not in svg and "<link" not in svg
    assert "src=" not in svg


# ------------------------------------------------------------------- CLI
def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, timeout=60)


def test_cli_rc0_stdout_snippet():
    r = run_cli(str(EXAMPLE))
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith("<figure") and "</figure>" in r.stdout


def test_cli_out_file(tmp_path):
    out = tmp_path / "sub" / "s.html"
    r = run_cli(str(EXAMPLE), "--out", str(out))
    assert r.returncode == 0 and r.stdout == ""
    assert out.read_text(encoding="utf-8").startswith("<figure")


def test_cli_json_payload():
    r = run_cli(str(EXAMPLE), "--json")
    assert r.returncode == 0
    d = json.loads(r.stdout)
    assert d["n_models"] == 6
    assert d["frontier"] == ["alpha", "epsilon", "zeta"]
    assert d["dominated"] == ["beta", "delta", "gamma"]
    assert d["n_frontier"] == 3 and d["n_dominated"] == 3
    m = {x["model"]: x for x in d["models"]}
    assert m["alpha"]["on_frontier"] is True
    assert m["beta"]["on_frontier"] is False


def test_cli_title_and_size_overrides():
    r = run_cli(str(EXAMPLE), "--title", "Custom T", "--width", "640",
                "--height", "400")
    assert r.returncode == 0
    assert "Custom T" in r.stdout
    assert 'viewBox="0 0 640 400"' in r.stdout
    assert DEFAULT_TITLE not in r.stdout


def test_cli_rc1_violations(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct\na,x,9\n")
    r = run_cli(str(p))
    assert r.returncode == 1 and "row 1" in r.stderr
    r2 = run_cli(str(tmp_path / "missing.csv"))
    assert r2.returncode == 1 and "not a file" in r2.stderr


def test_cli_rc2_missing_arg():
    r = run_cli()
    assert r.returncode == 2


def test_cli_empty_csv_valid(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct\n")
    r = run_cli(str(p))
    assert r.returncode == 0
    assert "0 models" in r.stdout and "frontier: none" in r.stdout


def test_determinism_byte_identical():
    a = run_cli(str(EXAMPLE)).stdout
    b = run_cli(str(EXAMPLE)).stdout
    assert a == b and a  # no clock -> identical


def test_determinism_render_pure():
    rows, _ = read_csv(EXAMPLE)
    fr, dom = pareto(rows)
    assert (render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
            == render(rows, fr, dom, DEFAULT_TITLE, 800, 500))


# =================================================== wave 106: cost axis
COST_EXAMPLE = Path(__file__).with_name("csv_pareto_scatter_cost_example.csv")
COST_COL = "cost_usd_per_1k"


def tick_labels(svg: str) -> list[str]:
    """Tick label text in DOM order: the first five are the x ticks."""
    body = svg.split("</style>")[1]
    return [c.split(">", 1)[1].split("<", 1)[0]
            for c in body.split('<text class="cps-tick"')[1:]]


def cost_render(tmp_path: Path, body: str, title: str | None = None) -> str:
    p = write_csv(tmp_path, body)
    rows, errs = read_csv(p, "cost")
    assert errs == [], errs
    fr, dom = pareto(rows, COST_COL)
    return render(rows, fr, dom,
                  title or X_AXES["cost"]["title"], 800, 500, "cost")


def test_axis_mode_table_law():
    assert set(X_AXES) == {"latency", "cost"}
    assert DEFAULT_X_AXIS == "latency"
    assert X_AXES["latency"]["column"] == "latency_ms"
    assert X_AXES["cost"]["column"] == COST_COL
    assert X_AXES["latency"]["money"] is False
    assert X_AXES["cost"]["money"] is True
    assert DEFAULT_TITLE == X_AXES["latency"]["title"]
    assert X_AXES["cost"]["title"] == "Model cost vs accuracy — Pareto frontier"
    assert required_cols("cost") == {"model", COST_COL, "accuracy_pct"}
    assert required_cols("latency") == {"model", "latency_ms", "accuracy_pct"}
    assert required_cols() == required_cols(DEFAULT_X_AXIS)


def test_fmt_x_money_law():
    assert _fmt_x(0.05, X_AXES["cost"]) == "$0.05"
    assert _fmt_x(0, X_AXES["cost"]) == "$0"
    assert _fmt_x(100.0, X_AXES["latency"]) == "100"


def test_cost_mode_header_law(tmp_path):
    p = write_csv(tmp_path, f"model,{COST_COL},accuracy_pct\na,1,9\n")
    rows, errs = read_csv(p, "cost")
    assert errs == []
    assert rows == [{"model": "a", COST_COL: 1.0, "accuracy_pct": 9.0}]


def test_latency_header_rejected_in_cost_mode(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct\na,100,9\n")
    _, errs = read_csv(p, "cost")
    assert len(errs) == 1
    assert COST_COL in errs[0] and "latency_ms" in errs[0]


def test_cost_header_order_and_case_insensitive(tmp_path):
    p = write_csv(tmp_path,
                  f" Accuracy_Pct , MODEL ,{COST_COL.upper()}\n9,a,1\n")
    rows, errs = read_csv(p, "cost")
    assert errs == []
    assert rows == [{"model": "a", COST_COL: 1.0, "accuracy_pct": 9.0}]


def test_cost_row_laws_with_row_numbers(tmp_path):
    p = write_csv(tmp_path,
                  f"model,{COST_COL},accuracy_pct\na,1,9\nb,-0.5,9\nc,x,9\n")
    _, errs = read_csv(p, "cost")
    assert errs == [f"row 2: {COST_COL} -0.5 < 0",
                    f"row 3: {COST_COL} 'x' not a plain float"]


@pytest.mark.parametrize("bad,expect", [("inf", "not finite"),
                                        ("nan", "not finite"),
                                        ("Infinity", "not finite"),
                                        ("-inf", "< 0")])
def test_cost_non_finite_and_negative_laws(tmp_path, bad, expect):
    p = write_csv(tmp_path, f"model,{COST_COL},accuracy_pct\na,{bad},9\n")
    _, errs = read_csv(p, "cost")
    assert len(errs) == 1 and expect in errs[0]


def test_finiteness_law_applies_to_latency_mode_too(tmp_path):
    p = write_csv(tmp_path, "model,latency_ms,accuracy_pct\na,inf,9\n")
    _, errs = read_csv(p)
    assert errs == ["row 1: latency_ms 'inf' not finite"]


def test_cost_zero_is_legal_and_can_dominate(tmp_path):
    p = write_csv(tmp_path,
                  f"model,{COST_COL},accuracy_pct\na,0,90\nb,5,10\n")
    rows, errs = read_csv(p, "cost")
    assert errs == [] and rows[0][COST_COL] == 0.0
    fr, dom = pareto(rows, COST_COL)
    assert fr == {"a"} and dom == {"b"}


def test_cost_pareto_dominance_chain():
    rows = [{"model": m, COST_COL: c, "accuracy_pct": a} for m, c, a in
            [("cheap", 1, 60), ("mid", 2, 80), ("rich", 5, 85),
             ("slow", 9, 70), ("dear", 4, 60)]]
    fr, dom = pareto(rows, COST_COL)
    assert fr == {"cheap", "mid", "rich"}
    assert dom == {"slow", "dear"}


def test_cost_identical_duplicates_both_on_frontier():
    rows = [{"model": m, COST_COL: c, "accuracy_pct": a} for m, c, a in
            [("a", 1, 80), ("b", 1, 80), ("c", 3, 90)]]
    fr, dom = pareto(rows, COST_COL)
    assert fr == {"a", "b", "c"} and dom == set()


def test_frontier_segments_marginal_price():
    rows = [{"model": m, COST_COL: c, "accuracy_pct": a} for m, c, a in
            [("a", 1, 60), ("b", 2, 80), ("c", 5, 85), ("d", 9, 70)]]
    fr, _ = pareto(rows, COST_COL)
    segs = frontier_segments(rows, fr, COST_COL)
    assert len(segs) == len(fr) - 1 == 2
    assert [(s["from"], s["to"]) for s in segs] == [("a", "b"), ("b", "c")]
    assert segs[0]["d_x"] == 1.0 and segs[0]["d_accuracy_pct"] == 20.0
    assert segs[0]["x_per_accuracy_point"] == 0.05
    assert segs[1]["x_per_accuracy_point"] == 0.6


def test_frontier_segments_none_without_accuracy_gain():
    rows = [{"model": m, COST_COL: c, "accuracy_pct": a}
            for m, c, a in [("a", 1, 80), ("b", 1, 80)]]
    fr, _ = pareto(rows, COST_COL)
    segs = frontier_segments(rows, fr, COST_COL)
    assert len(segs) == 1
    assert segs[0]["d_x"] == 0.0 and segs[0]["d_accuracy_pct"] == 0.0
    assert segs[0]["x_per_accuracy_point"] is None


def test_frontier_segments_degenerate_inputs():
    one = [{"model": "a", COST_COL: 1.0, "accuracy_pct": 5.0}]
    assert frontier_segments(one, {"a"}, COST_COL) == []
    assert frontier_segments([], set(), COST_COL) == []


def test_cost_example_fixture_laws():
    rows, errs = read_csv(COST_EXAMPLE, "cost")
    assert errs == [] and len(rows) == 6
    fr, dom = pareto(rows, COST_COL)
    assert fr == {"free-tier", "frontier-cheap", "frontier-mid",
                  "frontier-rich"}
    assert dom == {"dominated-slow", "dominated-dear"}
    segs = frontier_segments(rows, fr, COST_COL)
    assert [s["from"] for s in segs] == ["free-tier", "frontier-cheap",
                                         "frontier-mid"]
    assert all(s["d_x"] > 0 and s["d_accuracy_pct"] > 0 for s in segs)


def test_cost_render_axis_labels_and_money_ticks():
    svg = cost_render(Path("/tmp"), "model,cost_usd_per_1k,accuracy_pct\n"
                        "a,1,60\nb,9,80\n")
    assert "cost (USD per 1k tasks)" in svg
    assert "latency (ms)" not in svg
    assert "accuracy (%)" in svg
    labels = tick_labels(svg)
    assert len(labels) == 10                       # 5 x + 5 y (law)
    assert all(t.startswith("$") for t in labels[:5])
    assert all(not t.startswith("$") for t in labels[5:])


def test_cost_render_aria_and_caption():
    svg = cost_render(Path("/tmp"), "model,cost_usd_per_1k,accuracy_pct\n"
                      "a,1,60\nb,9,80\n")
    cap = parse(svg)
    assert cap.figcaptions[0].startswith(
        "Model cost vs accuracy — Pareto frontier — 2 models")
    assert "cost in US dollars per 1,000 tasks on the x axis" in cap.elements[
        [i for i, (t, _) in enumerate(cap.elements) if t == "svg"][0]][1][
            "aria-label"]


def test_cost_render_point_titles_carry_money_and_unit():
    svg = cost_render(Path("/tmp"), "model,cost_usd_per_1k,accuracy_pct\n"
                      "cheap,1,60\nslow,9,70\n")
    titles = parse(svg).all_titles
    assert any("cheap: $1/1k, 60% acc" == t for t in titles)
    assert any("slow: $9/1k, 70% acc" == t for t in titles)


def test_latency_render_point_titles_unchanged():
    rows, _ = read_csv(EXAMPLE)
    fr, dom = pareto(rows)
    svg = render(rows, fr, dom, DEFAULT_TITLE, 800, 500)
    assert any("alpha: 100 ms, 90% acc" == t
               for t in parse(svg).all_titles)


def test_cost_render_muted_before_accent_and_x_ascending_line():
    svg = cost_render(Path("/tmp"), "model,cost_usd_per_1k,accuracy_pct\n"
                      "cheap,1,60\nmid,2,80\nrich,5,85\nslow,9,70\n")
    classes = [a.get("class") for t, a in parse(svg).elements
               if t == "circle"]
    assert classes == ["cps-pt-dom"] * 1 + ["cps-pt-front"] * 3
    line = [a for t, a in parse(svg).elements if t == "polyline"][0]
    xs = [float(p.split(",")[0]) for p in line["points"].split()]
    assert xs == sorted(xs) and len(xs) == 3


def test_cost_render_no_polyline_below_two_frontier():
    # b(2,50) is DOMINATED by a(1,60) -> one frontier point -> no line
    svg = cost_render(Path("/tmp"), "model,cost_usd_per_1k,accuracy_pct\n"
                      "a,1,60\nb,2,50\n")
    assert "polyline" not in svg
    assert len([1 for t, _ in parse(svg).elements if t == "circle"]) == 2


def test_cost_render_zero_cdn():
    svg = cost_render(Path("/tmp"), "model,cost_usd_per_1k,accuracy_pct\n"
                      "a,1,60\nb,2,50\n")
    assert "<script" not in svg and "<link" not in svg
    assert "src=" not in svg
    assert svg.count("http") == 1                  # the xmlns only
    assert 'xmlns="http://www.w3.org/2000/svg"' in svg


def test_cost_render_determinism():
    body = ("model,cost_usd_per_1k,accuracy_pct\n"
            "cheap,0.05,62\nmid,0.40,84\nrich,1.20,88\nslow,3.00,80\n")
    assert cost_render(Path("/tmp"), body) == cost_render(Path("/tmp"), body)


def test_cli_cost_mode_rc0_and_default_title():
    r = run_cli(str(COST_EXAMPLE), "--x-axis", "cost")
    assert r.returncode == 0, r.stderr
    assert "Model cost vs accuracy — Pareto frontier" in r.stdout
    assert "<figure" in r.stdout and "</figure>" in r.stdout


def test_cli_cost_example_needs_the_flag():
    r = run_cli(str(COST_EXAMPLE))          # latency mode -> header law
    assert r.returncode == 1 and COST_COL in r.stderr


def test_cli_cost_json_payload():
    r = run_cli(str(COST_EXAMPLE), "--x-axis", "cost", "--json")
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    assert d["x_axis"] == "cost" and d["x_column"] == COST_COL
    assert d["x_label"] == "cost (USD per 1k tasks)"
    assert d["n_models"] == 6 and d["n_frontier"] == 4 and d["n_dominated"] == 2
    assert len(d["frontier_segments"]) == 3
    assert all(m[COST_COL] is not None for m in d["models"])
    assert all("latency_ms" not in m for m in d["models"])


def test_cli_latency_json_payload_keeps_latency_key():
    r = run_cli(str(EXAMPLE), "--json")
    d = json.loads(r.stdout)
    assert d["x_axis"] == "latency" and d["x_column"] == "latency_ms"
    assert all("latency_ms" in m for m in d["models"])
    assert len(d["frontier_segments"]) == d["n_frontier"] - 1


def test_cli_bad_axis_is_rc2():
    r = run_cli(str(COST_EXAMPLE), "--x-axis", "price")
    assert r.returncode == 2


def test_cli_cost_title_override_and_out(tmp_path):
    out = tmp_path / "sub" / "cost.html"
    r = run_cli(str(COST_EXAMPLE), "--x-axis", "cost", "--title", "Pareto",
                "--out", str(out))
    assert r.returncode == 0, r.stderr
    text = out.read_text(encoding="utf-8")
    assert "<figcaption>Pareto — 6 models" in text
