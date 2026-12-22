"""Pins for tools/context_cache_explorer.py (wave 53, mm2_visual_media_qa).

Behavioral laws, not snapshots: determinism, curve monotonicity, hand-derived
anchors, savings consistency, SVG accessibility (role/title/desc/aria ids,
shape-coded markers), dark-mode WCAG contrast, the offline law, the
disclosure law, the slider law, --check/--json CLI laws, and the schema law.

Run from the portfolio root::

    python3 -m pytest -q test_context_cache_explorer.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "context_cache_explorer.py"

_spec = importlib.util.spec_from_file_location("context_cache_explorer", TOOL)
assert _spec is not None and _spec.loader is not None
cce = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cce)


def _run(tmp_path: Path) -> dict[str, str]:
    """Render into tmp_path via the CLI; return name -> bytes-as-text."""
    rc = cce.main(["--out", str(tmp_path)])
    assert rc == 0
    return {n: (tmp_path / n).read_text(encoding="utf-8")
            for n in ("chart.svg", "index.html", "results.json")}


def _results(files: dict[str, str]) -> dict:
    return json.loads(files["results.json"])


def _lum(hexrgb: str) -> float:
    r, g, b = (int(hexrgb[i:i + 2], 16) / 255 for i in (1, 3, 5))

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _contrast(fg: str, bg: str) -> float:
    hi, lo = sorted((_lum(fg), _lum(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# --------------------------------------------------------------------------
# 1. generation law
# --------------------------------------------------------------------------
def test_generator_writes_three_artifacts(tmp_path):
    files = _run(tmp_path)
    assert sorted(files) == ["chart.svg", "index.html", "results.json"]
    assert all(len(t) > 1000 for t in files.values())


# --------------------------------------------------------------------------
# 2. determinism law (byte-identical across renders)
# --------------------------------------------------------------------------
def test_determinism_sha256_identical(tmp_path):
    a = _run(tmp_path / "a")
    b = _run(tmp_path / "b")
    for name in a:
        assert hashlib.sha256(a[name].encode()).hexdigest() == \
            hashlib.sha256(b[name].encode()).hexdigest(), name


# --------------------------------------------------------------------------
# 3. curve law: 20 grid points, both series strictly decreasing
# --------------------------------------------------------------------------
def test_curve_law(tmp_path):
    curve = _results(_run(tmp_path))["curve"]
    assert len(curve) == 20
    assert [r["hit_ratio_pct"] for r in curve] == list(range(0, 100, 5))
    assert all(curve[i]["cost_usd"] > curve[i + 1]["cost_usd"]
               for i in range(19)), "cost must strictly decrease"
    assert all(curve[i]["ttft_ms"] > curve[i + 1]["ttft_ms"]
               for i in range(19)), "ttft must strictly decrease"


# --------------------------------------------------------------------------
# 4. hand-derived anchors (formula checked independently of the module)
# --------------------------------------------------------------------------
def test_hand_anchors(tmp_path):
    a = _results(_run(tmp_path))["anchors"]
    # cost(0)   = 1000*(8000*3.00 + 500*15.00)/1e6 = (24.00 + 7.50) = 31.50
    # cost(.95) = 1000*(400*3.00 + 7600*0.75 + 7500)/1e6 = (1.20+5.70+7.50) = 14.40
    assert a["cost_usd_at_0"] == pytest.approx(31.50, abs=1e-9)
    assert a["cost_usd_at_095"] == pytest.approx(14.40, abs=1e-9)
    assert a["ttft_ms_at_0"] == pytest.approx(1000.0, abs=1e-9)
    # ttft(.95) = 150 + 850*0.05 = 192.5
    assert a["ttft_ms_at_095"] == pytest.approx(192.5, abs=1e-9)


# --------------------------------------------------------------------------
# 5. savings law (consistency with the curve, monotone growth)
# --------------------------------------------------------------------------
def test_savings_law(tmp_path):
    curve = _results(_run(tmp_path))["curve"]
    base_cost, base_ttft = curve[0]["cost_usd"], curve[0]["ttft_ms"]
    for r in curve:
        assert r["cost_saved_usd"] == pytest.approx(base_cost - r["cost_usd"], abs=1e-6)
        assert r["ttft_saved_ms"] == pytest.approx(base_ttft - r["ttft_ms"], abs=1e-6)
        assert 0.0 <= r["cost_saved_pct"] <= 100.0
        assert 0.0 <= r["ttft_saved_pct"] <= 100.0
    assert curve[0]["cost_saved_pct"] == 0.0 and curve[0]["ttft_saved_pct"] == 0.0
    assert all(curve[i]["cost_saved_pct"] < curve[i + 1]["cost_saved_pct"]
               for i in range(19))
    assert all(curve[i]["ttft_saved_pct"] < curve[i + 1]["ttft_saved_pct"]
               for i in range(19))
    assert curve[-1]["cost_saved_pct"] == pytest.approx(54.2857, abs=1e-3)
    assert curve[-1]["ttft_saved_pct"] == pytest.approx(80.75, abs=1e-6)


# --------------------------------------------------------------------------
# 6. SVG accessibility law
# --------------------------------------------------------------------------
def test_svg_accessibility(tmp_path):
    svg = _run(tmp_path)["chart.svg"]
    assert 'role="img"' in svg
    assert '<title id="cce-title">' in svg
    assert '<desc id="cce-desc">' in svg
    labelled = re.search(r'aria-labelledby="([^"]+)"', svg)
    assert labelled
    ids = set(re.findall(r'\bid="([^"]+)"', svg))
    for ref in labelled.group(1).split():
        assert ref in ids, f"aria-labelledby references missing id {ref}"
    # shape-coded, not colour-only: 20 circle markers + 20 square markers
    assert svg.count('r="3.5"') == 20
    assert svg.count('width="7" height="7"') == 20
    assert "circle markers" in svg and "square markers" in svg


# --------------------------------------------------------------------------
# 7. dark-mode contrast law (WCAG AA >= 4.5 for every text fill)
# --------------------------------------------------------------------------
def test_dark_mode_contrast(tmp_path):
    svg = _run(tmp_path)["chart.svg"]
    bg = re.search(r'<rect x="0" y="0"[^>]*fill="(#[0-9a-fA-F]{6})"', svg)
    assert bg, "no background rect found"
    fills = set(re.findall(r'<text[^>]*fill="(#[0-9a-fA-F]{6})"', svg))
    assert fills, "no text elements found"
    for fill in fills:
        assert _contrast(fill, bg.group(1)) >= 4.5, f"{fill} fails AA on {bg.group(1)}"


# --------------------------------------------------------------------------
# 8. offline law (zero external resources anywhere)
# --------------------------------------------------------------------------
def test_offline_law(tmp_path):
    files = _run(tmp_path)
    html, svg = files["index.html"], files["chart.svg"]
    assert "<script src" not in html
    assert "<link " not in html
    assert "url(" not in html
    assert "@import" not in html
    assert "xlink:href" not in svg
    assert "<image" not in svg
    assert "<script" not in svg


# --------------------------------------------------------------------------
# 9. disclosure law (formulas, anchors, synthetic nature, citations)
# --------------------------------------------------------------------------
def test_disclosure_law(tmp_path):
    files = _run(tmp_path)
    html = files["index.html"]
    assert "synthetic" in html.lower()
    for token in ("3.00", "0.75", "15.00", "8000", "500", "1000"):
        assert token in html, f"undisclosed constant {token}"
    assert "150 + 850 x (1 - h)" in html
    assert "$31.50" in html and "$14.40" in html
    cites = re.findall(r'href="(https://[^"]+)"', html)
    assert len(cites) >= 4
    assert any("tianpan.co" in u for u in cites)
    assert any("llm-track.com" in u for u in cites)
    assert any("onesourcecloud.net" in u for u in cites)
    res = _results(files)
    assert res["nature"].startswith("SYNTHETIC")
    assert len(res["citations"]) >= 4


# --------------------------------------------------------------------------
# 10. slider / interactivity law
# --------------------------------------------------------------------------
def test_slider_law(tmp_path):
    html = _run(tmp_path)["index.html"]
    slider = re.search(
        r'<input type="range" id="cce-slider" min="(\d+)" max="(\d+)" '
        r'step="(\d+)" value="(\d+)"', html)
    assert slider, "no slider found"
    assert (slider.group(1), slider.group(2), slider.group(3)) == ("0", "95", "5")
    assert slider.group(4) == "50"
    for out_id in ("cce-h", "cce-cost", "cce-ttft",
                   "cce-cost-saved", "cce-ttft-saved"):
        assert f'id="{out_id}"' in html, f"missing readout {out_id}"
    assert 'id="cce-cursor-cost"' in html and 'id="cce-cursor-ttft"' in html
    model = re.search(
        r'<script type="application/json" id="cce-model">(.*?)</script>',
        html, re.S)
    assert model, "no embedded model block"
    parsed = json.loads(model.group(1))
    assert len(parsed["curve"]) == 20
    # the JS must recompute from the formula, not merely index the curve
    assert "function cost(h)" in html and "function ttft(h)" in html
    assert 'addEventListener("input"' in html


# --------------------------------------------------------------------------
# 11. --check law (rc 0 clean, rc 1 tampered)
# --------------------------------------------------------------------------
def test_check_mode(tmp_path):
    out = tmp_path / "out"
    assert cce.main(["--out", str(out)]) == 0
    assert cce.main(["--check", str(out)]) == 0
    victim = out / "chart.svg"
    victim.write_text(victim.read_text(encoding="utf-8").replace(
        'role="img"', 'role="presentation"', 1), encoding="utf-8")
    assert cce.main(["--check", str(out)]) == 1


# --------------------------------------------------------------------------
# 12. schema law + --json CLI law
# --------------------------------------------------------------------------
def test_schema_and_json_flag(tmp_path, capsys):
    out = tmp_path / "out"
    files = _run(out)
    res = _results(files)
    assert res["schema"] == "l3-portfolio/context-cache-explorer/v1"
    for key in ("workload", "pricing_usd_per_mtok", "ttft_model",
                "cost_formula", "ttft_formula", "anchors", "citations",
                "curve", "hit_ratio_grid_pct"):
        assert key in res, f"missing results.json key {key}"
    row_keys = {"i", "hit_ratio_pct", "hit_ratio", "cost_usd", "ttft_ms",
                "cost_saved_usd", "cost_saved_pct", "ttft_saved_ms",
                "ttft_saved_pct"}
    assert all(set(r) == row_keys for r in res["curve"])
    capsys.readouterr()  # drain the "wrote ..." line from the earlier run
    assert cce.main(["--out", str(tmp_path / "j"), "--json"]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["schema"] == res["schema"]
    assert summary["anchors"]["cost_usd_at_0"] == res["anchors"]["cost_usd_at_0"]