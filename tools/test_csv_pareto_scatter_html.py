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
    _padded,
    pareto,
    read_csv,
    render,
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
