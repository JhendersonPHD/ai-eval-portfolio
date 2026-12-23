#!/usr/bin/env python3
"""test_token_burn_sparkline_svg.py — pins for the per-iteration token-burn
sparkline SVG CLI (schema l3-portfolio/token-burn-sparkline/v1).

15 pins over tools/token_burn_sparkline_svg.py: schema contract,
fail-closed violations, rc laws, derive law (burn = input + output, never
typed), zombie law (>= 3 iterations, zero outputs -> ACCENT + explicit
ZOMBIE TEXT tag), shared-scale law, budget dashed law, direct end labels
(name + Σtotal), a11y (title/desc first two children, per-band tooltips),
zero-CDN, determinism, --out/--json, title override + escape, dogfood drift.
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
TOOL = REPO / "tools" / "token_burn_sparkline_svg.py"
EXAMPLE = REPO / "tools" / "token-burn-sparkline-example.json"
DOGFOOD = REPO / "runs" / "token-burn-sparkline" / "token_burn_sparkline_svg.svg"

SCHEMA = "l3-portfolio/token-burn-sparkline/v1"
GOOD = "#34d399"
ACCENT = "#5b9dff"

BAND_RE = re.compile(r'<g class="tbs-band" tabindex="0">\s*<title>(.*?)</title>', re.S)
LINE_RE = re.compile(r'<polyline class="tbs-line"[^>]*stroke="(#[0-9a-f]{6})"')
URL_RE = re.compile(r'https?://[^"\s>]+')


def _run(args, cwd=REPO):
    return subprocess.run([sys.executable, str(TOOL)] + args,
                          capture_output=True, text=True, cwd=str(cwd))


def _mod():
    sys.path.insert(0, str(TOOL.parent))
    import token_burn_sparkline_svg
    return token_burn_sparkline_svg


def _example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _doc(series, **kw):
    doc = {"schema": SCHEMA, "series": series}
    doc.update(kw)
    return doc


def _s(name, ins, outs):
    return {"name": name, "input_tokens": ins, "output_tokens": outs}


def test_example_renders_and_is_accessible():
    r = _run(["--input", str(EXAMPLE)])
    assert r.returncode == 0, r.stderr
    svg = r.stdout
    assert 'aria-labelledby="tbs-title tbs-desc"' in svg
    body = svg[svg.index(">") + 1:]
    kids = re.findall(r"<(title|desc|rect|text|g|line|style|circle|polyline)\b", body)
    assert kids[0] == "title" and kids[1] == "desc", kids[:4]
    desc = re.search(r'<desc id="tbs-desc">(.*?)</desc>', svg, re.S).group(1)
    assert "t-zombie" in desc and "t-clean" in desc
    assert "silent zombie" in desc and "in 3200, out 0" in desc


@pytest.mark.parametrize("payload,kind", [
    ({"schema": "wrong/v9", "series": []}, "bad_schema"),
    ({"schema": SCHEMA}, "series_missing"),
    ({"schema": SCHEMA, "series": {}}, "series_not_list"),
    ({"schema": SCHEMA, "series": []}, "empty_series"),
    (_doc([_s("a", [1], [1])], budget=-1), "bad_budget"),
    ({"schema": SCHEMA, "series": ["x"]}, "series_missing_name"),
    ({"schema": SCHEMA, "series": [{"name": "a"}]}, "series_tokens_missing"),
    ({"schema": SCHEMA, "series": [{"name": "a", "input_tokens": 5,
                                    "output_tokens": [1]}]},
     "series_tokens_not_list"),
    ({"schema": SCHEMA, "series": [{"name": "a", "input_tokens": [-1],
                                    "output_tokens": [1]}]},
     "series_token_not_numeric"),
    ({"schema": SCHEMA, "series": [{"name": "a", "input_tokens": [True],
                                    "output_tokens": [1]}]},
     "series_token_not_numeric"),
    ({"schema": SCHEMA, "series": [{"name": "a", "input_tokens": [1, 2],
                                    "output_tokens": [1]}]},
     "series_lengths_mismatch"),
    ({"schema": SCHEMA, "series": [{"name": "a", "input_tokens": [],
                                    "output_tokens": []}]},
     "series_tokens_not_list"),
])
def test_fail_closed_violations(payload, kind):
    svg, violations = _mod().build_svg(payload)
    assert svg == ""
    assert any(v["kind"] == kind for v in violations), violations
    assert violations == sorted(violations, key=lambda v: (v["row"], v["kind"]))


def test_derive_law_burn_is_input_plus_output():
    svg, _ = _mod().build_svg(_doc([_s("loop", [100, 200], [50, 0])]))
    # Σ450 derived: 150 + 200 + ... = (100+50) + (200+0) = 350
    assert "\u03a3350" in svg
    desc = re.search(r'<desc id="tbs-desc">(.*?)</desc>', svg, re.S).group(1)
    assert "total 350 tokens (in 300, out 50)" in desc


def test_zombie_law_accent_and_text_tag():
    svg, _ = _mod().build_svg(_example())
    strokes = LINE_RE.findall(svg)
    assert strokes == [ACCENT, GOOD, GOOD]   # t-zombie silent, others produce
    m = re.search(r"<text[^>]*>([^<]*\u03a33200\s+ZOMBIE)</text>", svg)
    assert m, "ZOMBIE text tag missing at the end label"
    assert "\u2026" in m.group(1)            # long name truncated with ellipsis


def test_short_all_zero_run_is_not_zombie():
    svg, _ = _mod().build_svg(_doc([_s("two", [10, 10], [0, 0])]))
    strokes = LINE_RE.findall(svg)
    assert strokes == [GOOD]                 # < 3 iterations -> not a zombie
    assert "ZOMBIE" not in re.search(r"<g class=\"tbs-band\".*?</g>", svg, re.S).group(0) \
        or svg.count("ZOMBIE") == 1          # only the footer legend mentions it


def test_shared_scale_and_budget_law():
    svg, _ = _mod().build_svg(_example())   # budget 500
    assert svg.count('stroke-dasharray="5 4"') == 3   # one dashed line per band
    assert "budget line 500/iter" in svg
    assert "max burn 800 tokens/iteration" in svg     # data max, budget not leaked in


def test_band_titles_carry_in_out_split():
    svg, _ = _mod().build_svg(_example())
    titles = BAND_RE.findall(svg)
    assert len(titles) == 3
    assert "total 3200 tokens over 4 iterations (in 3200, out 0)" in titles[0]
    assert "ZOMBIE" in titles[0]
    assert "total 460 tokens over 1 iterations (in 120, out 340)" in titles[2]


def test_interactivity_and_zero_cdn():
    svg, _ = _mod().build_svg(_example())
    assert "<style>" in svg and ":hover" in svg and ":focus" in svg
    assert "<script" not in svg and "<link" not in svg and "xlink:" not in svg
    assert "url(" not in svg
    urls = set(URL_RE.findall(svg))
    assert urls == {"http://www.w3.org/2000/svg"}, urls


def test_determinism():
    m = _mod()
    a, _ = m.build_svg(_example())
    b, _ = m.build_svg(_example())
    assert a == b


def test_rc_laws_and_out_json(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    assert _run(["--input", str(bad)]).returncode == 1
    out = tmp_path / "chart.svg"
    r = _run(["--input", str(EXAMPLE), "--out", str(out), "--json"])
    assert r.returncode == 0, r.stderr
    payload = json.loads(r.stdout)
    data = out.read_text(encoding="utf-8")
    assert payload["bytes"] == len(data.encode("utf-8"))
    assert payload["sha256"] == hashlib.sha256(data.encode("utf-8")).hexdigest()
    assert payload["rows"] == 3
    assert not list(tmp_path.glob("*.svg.tmp"))


def test_title_override_and_escape(tmp_path):
    out = tmp_path / "chart.svg"
    r = _run(["--input", str(EXAMPLE), "--out", str(out), "--title", "T&<t>"])
    assert r.returncode == 0, r.stderr
    data = out.read_text(encoding="utf-8")
    assert "T&amp;&lt;t&gt;" in data


def test_escape_in_series_names():
    svg, _ = _mod().build_svg(_doc([_s("a<b>&c", [1], [2])]))
    assert "a&lt;b&gt;&amp;c" in svg


def test_dogfood_byte_equality():
    assert DOGFOOD.exists(), "dogfood render missing — run the CLI on the example"
    r = _run(["--input", str(EXAMPLE)])
    assert r.returncode == 0
    assert r.stdout == DOGFOOD.read_text(encoding="utf-8")
