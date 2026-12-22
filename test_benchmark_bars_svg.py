#!/usr/bin/env python3
"""test_benchmark_bars_svg.py — pins for the benchmark-comparison bar SVG CLI.

16 pins over tools/benchmark_bars_svg.py (schema l3-portfolio/benchmark-bars/v1):
schema contract, fail-closed violations, rc laws, bar/comparison/target
laws, group input-order law, truncation laws, a11y laws (title/desc
first two children, per-row tooltips, text alternative), interactivity
laws (CSS-only hover/focus, no <script>), zero-CDN law, determinism,
--out/--json payload laws, title override, escape law, dogfood drift.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "benchmark_bars_svg.py"
EXAMPLE = REPO / "tools" / "benchmark-bars-example.json"
DOGFOOD = REPO / "runs" / "benchmark-bars" / "benchmark_bars.svg"

SCHEMA = "l3-portfolio/benchmark-bars/v1"
MAX_W = 440
BAR_X = 226
GOOD = "#34d399"
ACCENT = "#5b9dff"

ROW_RE = re.compile(r'<g class="bb-row" tabindex="0"><title>(.*?)</title>', re.S)
BAR_RE = re.compile(r'<rect class="bb-bar" x="' + str(BAR_X) + r'" y="\d+" width="(\d+)"')
FILL_RE = re.compile(r'<rect class="bb-bar"[^>]*fill="(#[0-9a-f]{6})"')


def _run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


def _mod():
    sys.path.insert(0, str(TOOL.parent))
    import benchmark_bars_svg
    return benchmark_bars_svg


def _bench(name, models):
    return {"name": name, "models": models}


def _doc(benchmarks, **kw):
    doc = {"schema": SCHEMA, "benchmarks": benchmarks}
    doc.update(kw)
    return doc


def _example():
    return json.loads(EXAMPLE.read_text())


# L1 — schema contract.
def test_schema_contract():
    mod = _mod()
    assert mod.SCHEMA == SCHEMA
    assert callable(mod.build_svg)
    assert _example()["schema"] == SCHEMA
    svg, violations = mod.build_svg(_example())
    assert violations == []
    assert f'aria-labelledby="bb-title bb-desc"' in svg


# L2 — fail-closed violations (rc 2, reasons on stderr, nothing on stdout).
@pytest.mark.parametrize("doc,kind", [
    ({"benchmarks": []}, "bad_schema"),
    ({"schema": "other/v9", "benchmarks": []}, "bad_schema"),
    ({"schema": SCHEMA}, "benchmarks_missing"),
    ({"schema": SCHEMA, "benchmarks": []}, "empty_rows"),
    ({"schema": SCHEMA, "benchmarks": [{"name": "b"}]}, "benchmark_models_missing"),
    (_doc([_bench("b", [{"name": "m", "pass_rate": 1.4}])]), "row_pass_rate_out_of_range"),
    (_doc([_bench("b", [{"name": "m", "pass_rate": "hi"}])]), "row_pass_rate_not_numeric"),
    (_doc([_bench("b", [{"name": "m", "pass_rate": 0.5, "n": "x"}])]), "row_n_not_numeric"),
    (_doc([_bench("b", ["nope"])]), "row_not_object"),
    (_doc([{"models": [{"name": "m", "pass_rate": 0.5}]}]), "benchmark_missing_name"),
])
def test_fail_closed(doc, kind, tmp_path):
    mod = _mod()
    svg, violations = mod.build_svg(doc)
    assert svg == ""
    assert any(v["kind"] == kind for v in violations), violations
    assert violations == sorted(violations, key=lambda v: (v["row"], v["kind"]))
    src = tmp_path / "in.json"
    src.write_text(json.dumps(doc))
    p = _run(["--input", str(src)])
    assert p.returncode == 2
    assert p.stdout == ""
    assert kind in p.stderr


# L3 — rc laws: 0 render, 1 usage/IO.
def test_rc_laws(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(_example()))
    assert _run(["--input", str(src)]).returncode == 0
    assert _run(["--input", str(tmp_path / "missing.json")]).returncode == 1
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    assert _run(["--input", str(bad)]).returncode == 1
    assert _run(["--input", str(src), "--target", "notnum"]).returncode == 1
    assert _run(["--input", str(src), "--target", "1.4"]).returncode == 2


# L4 — bar law: width proportional, direct value label at bar end.
def test_bar_and_label_laws():
    mod = _mod()
    svg, _ = mod.build_svg(_example())
    bars = [int(w) for w in BAR_RE.findall(svg)]
    rates = [m["pass_rate"] for b in _example()["benchmarks"] for m in b["models"]]
    assert bars == [round(MAX_W * r) for r in rates]
    for r in rates:
        bw = round(MAX_W * r)
        label = re.search(
            rf'<text x="{BAR_X + bw + 8}" y="\d+" font-size="11" fill="#e9edf4">'
            rf"{r * 100:.1f}%</text>", svg)
        assert label, f"missing direct label for {r * 100:.1f}%"


# L5 — comparison law: best per benchmark GOOD (ties all GOOD), rest ACCENT.
def test_comparison_law():
    mod = _mod()
    svg, _ = mod.build_svg(_example())
    fills = FILL_RE.findall(svg)
    # example: gsm8k best kimi(0.91); humaneval TIE glm+qwen 0.74; longctx best kimi(1.0)
    assert fills == [ACCENT, ACCENT, GOOD,   # gsm8k: qwen, glm, kimi(best)
                     GOOD, GOOD, ACCENT,     # humaneval: tie 0.74, 0.74, mimo
                     GOOD, ACCENT, ACCENT]   # longctx: kimi 1.0 best
    assert fills.count(GOOD) == 4


# L6 — target law: dashed line + label, colors target-independent.
def test_target_law():
    mod = _mod()
    doc = _example()
    plain, _ = mod.build_svg(doc)
    tgt, _ = mod.build_svg(doc, target=0.85)
    t_x = BAR_X + round(MAX_W * 0.85)
    assert f'<line x1="{t_x}" y1="{82}" x2="{t_x}"' in tgt
    assert 'stroke-dasharray="5 4"' in tgt
    assert ">target 85%</text>" in tgt
    assert FILL_RE.findall(tgt) == FILL_RE.findall(plain)


# L7 — group law: input order preserved everywhere, never re-sorted.
def test_group_input_order_law():
    mod = _mod()
    doc = _doc([
        _bench("second-bench", [{"name": "z-model", "pass_rate": 0.1},
                                {"name": "a-model", "pass_rate": 0.9}]),
        _bench("first-bench", [{"name": "m", "pass_rate": 0.5}]),
    ])
    svg, _ = mod.build_svg(doc)
    titles = [t.split(":")[0] for t in ROW_RE.findall(svg)]
    assert titles == ["z-model", "a-model", "m"]
    assert svg.index("second-bench") < svg.index("first-bench")


# L8 — truncation law: axis labels truncate, tooltips keep full names.
def test_truncation_laws():
    mod = _mod()
    long_model = "x" * 40
    long_bench = "benchmark-name-" + "y" * 40
    doc = _doc([_bench(long_bench, [{"name": long_model, "pass_rate": 0.5}])])
    svg, _ = mod.build_svg(doc)
    assert long_model not in re.sub(r"<title>.*?</title>|<desc.*?</desc>", "", svg, flags=re.S)
    assert f"{long_model[:27]}\u2026" in svg          # model label truncated
    assert f"{long_bench[:31]}\u2026" in svg          # group header truncated
    assert f"<title>{long_model}: pass rate 50.0%</title>" in svg  # full name in tooltip


# L9 — a11y law: title/desc first two children, per-row tooltips, text alternative.
def test_a11y_laws():
    mod = _mod()
    svg, _ = mod.build_svg(_example())
    i_title = svg.index('<title id="bb-title">')
    i_desc = svg.index('<desc id="bb-desc">')
    i_style = svg.index("<style>")
    i_first_rect = svg.index("<rect")
    assert i_title < i_desc < i_style < i_first_rect
    assert svg.count('<title id="bb-title">') == 1
    assert svg.count('<desc id="bb-desc">') == 1
    rows = ROW_RE.findall(svg)
    assert len(rows) == 9
    for tip in rows:
        assert ": pass rate" in tip
    # root desc enumerates every run and names the winners.
    desc = svg[i_desc:svg.index("</desc>", i_desc)]
    for b in _example()["benchmarks"]:
        for m in b["models"]:
            assert f"{m['name']} {m['pass_rate'] * 100:.1f}%" in desc
    assert "best on GSM8K math: kimi-k3.1-pro at 91.0%" in desc
    assert "best on HumanEval code generation: qwen-27b-uncensored, glm-5.3-flash at 74.0%" in desc


# L10 — interactivity law: CSS-only hover/focus emphasis, tabindex, no <script>.
def test_interactivity_laws():
    mod = _mod()
    svg, _ = mod.build_svg(_example())
    assert "<style>" in svg
    style = svg[svg.index("<style>"):svg.index("</style>")]
    assert ":hover" in style and ":focus" in style
    assert "rect.bb-bar" in style
    assert svg.count('tabindex="0"') == 9
    assert "<script" not in svg


# L11 — zero-CDN law: no script/image/link/url(); xmlns is the only http.
def test_zero_cdn_laws():
    mod = _mod()
    svg, _ = mod.build_svg(_example())
    for banned in ("<script", "<image", "<link", "xlink:href", "url("):
        assert banned not in svg, banned
    urls = re.findall(r"https?://[^\s\"')]+", svg)
    assert urls == ["http://www.w3.org/2000/svg"]


# L12 — determinism: same input -> byte-identical SVG.
def test_determinism_law(tmp_path):
    mod = _mod()
    doc = _example()
    a, _ = mod.build_svg(doc)
    b, _ = mod.build_svg(doc)
    assert a == b
    src = tmp_path / "in.json"
    src.write_text(json.dumps(doc))
    h = set()
    for _ in range(2):
        p = _run(["--input", str(src), "--json"])
        assert p.returncode == 0
        h.add(json.loads(p.stdout)["sha256"])
    assert len(h) == 1


# L13 — --out writes the render; --json payload is sha256/bytes/rows.
def test_out_and_json_laws(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(_example()))
    out = tmp_path / "sub" / "chart.svg"
    p = _run(["--input", str(src), "--out", str(out), "--json"])
    assert p.returncode == 0
    text = out.read_text()
    payload = json.loads(p.stdout)
    assert set(payload) == {"sha256", "bytes", "rows"}
    assert payload["rows"] == 9
    assert payload["bytes"] == len(text.encode("utf-8"))
    assert payload["sha256"] == hashlib.sha256(text.encode("utf-8")).hexdigest()
    q = _run(["--input", str(src)])
    assert q.stdout == text


# L14 — title override law.
def test_title_override_law(tmp_path):
    src = tmp_path / "in.json"
    src.write_text(json.dumps(_example()))
    p = _run(["--input", str(src), "--title", "Owner's call"])
    assert p.returncode == 0
    assert '<title id="bb-title">Owner\'s call</title>' in p.stdout
    assert "Synthetic model-eval pass rates by benchmark" not in p.stdout


# L15 — escape law: markup-significant names survive both label and tooltip.
def test_escape_laws():
    mod = _mod()
    doc = _doc([_bench("b&c<d>", [{"name": "m&x<y>z", "pass_rate": 0.5}])])
    svg, _ = mod.build_svg(doc)
    assert "m&amp;x&lt;y&gt;z" in svg
    assert "b&amp;c&lt;d&gt;" in svg
    assert svg.count("<title>") == 1  # row tooltip; root title carries id="bb-title"


# L16 — dogfood drift: committed render == fresh render of the example.
def test_dogfood_drift(tmp_path):
    assert DOGFOOD.exists(), f"missing {DOGFOOD}"
    out = tmp_path / "fresh.svg"
    p = _run(["--input", str(EXAMPLE), "--out", str(out)])
    assert p.returncode == 0
    assert out.read_text() == DOGFOOD.read_text()