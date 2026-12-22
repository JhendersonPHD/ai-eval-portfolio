"""Wave 89 pins — tools/eval_budget_widget.py (offline eval-budget widget).

Hand-computed anchors, no RNG/clock. Key anchors:

  monthly_spend(120, 4, 0.015) = 120*4*0.015 = 7.2 USD
  cum12[0] = 1 * 7.2 = 7.2 ; cum12[11] = 12 * 7.2 = 86.4
  grid max = 320*30*0.015 = 144.0 ; grid min = 40*1*0.015 = 0.6
  zero-CDN: no src/href attribute may contain http(s) — only the
    SVG/HTML namespace strings are allowed (this widget has none at all).
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "eval_budget_widget.py"


def _load():
    spec = importlib.util.spec_from_file_location("w89_eval_budget_widget", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


csi = _load()


@pytest.fixture()
def envelope():
    return csi.build_envelope(csi.build_grid(csi.SIZES, csi.CADENCES,
                                             csi.DEFAULT_COST))


def _render(envelope) -> str:
    return csi.render_html(envelope)


def test_zero_cdn_law(envelope):
    html = _render(envelope)
    refs = re.findall(r'(?:src|href)\s*=\s*"(https?://[^"]+)"', html)
    assert refs == []  # zero external references of any kind
    assert "<link" not in html
    assert "@import" not in html


def test_inline_style_and_script(envelope):
    html = _render(envelope)
    assert "<style>" in html and "</style>" in html
    assert "<script>" in html and "</script>" in html
    assert html.startswith("<!doctype html>")
    assert 'lang="en"' in html


def test_js_law_string_present(envelope):
    html = _render(envelope)
    assert "function monthlySpend(size, cadence, cost) {" in html
    assert "return size * cadence * cost;" in html
    assert "function projectCumulative(size, cadence, cost) {" in html


def test_embedded_data_parses(envelope):
    html = _render(envelope)
    m = re.search(r"const DATA = (\{.*?\});\nconst MONTHS",
                  html, re.DOTALL)
    assert m, "DATA block must sit directly above const MONTHS"
    data = json.loads(m.group(1))
    assert data["schema"] == "l3-portfolio/eval-budget-widget/v1"
    assert data == envelope  # embedded envelope == python envelope


def test_monthly_spend_anchor():
    assert csi.monthly_spend(120, 4, 0.015) == pytest.approx(7.2)
    assert csi.monthly_spend(40, 1, 0.015) == pytest.approx(0.6)
    assert csi.monthly_spend(320, 30, 0.015) == pytest.approx(144.0)
    assert csi.monthly_spend(0, 5, 1.0) == 0.0


def test_grid_monotonicity(envelope):
    g = envelope["grid"]
    for i in range(len(g["sizes"]) - 1):
        for c in g["cadences"]:
            lo = g["spend"][str(g["sizes"][i])][str(c)]
            hi = g["spend"][str(g["sizes"][i + 1])][str(c)]
            assert hi > lo  # strictly increasing in suite size
    for s in g["sizes"]:
        for j in range(len(g["cadences"]) - 1):
            lo = g["spend"][str(s)][str(g["cadences"][j])]
            hi = g["spend"][str(s)][str(g["cadences"][j + 1])]
            assert hi > lo  # strictly increasing in cadence


def test_grid_mirrors_python_law(envelope):
    g = envelope["grid"]
    for s in g["sizes"]:
        for c in g["cadences"]:
            assert g["spend"][str(s)][str(c)] == pytest.approx(
                csi.monthly_spend(s, c, g["cost"]))
    top = max(g["spend"][str(s)][str(c)]
              for s in g["sizes"] for c in g["cadences"])
    assert top == pytest.approx(144.0)


def test_cum12_law(envelope):
    cum = envelope["grid"]["cum12_defaults"]
    monthly = csi.monthly_spend(csi.DEFAULT_SIZE, csi.DEFAULT_CADENCE,
                                csi.DEFAULT_COST)
    assert len(cum) == csi.MONTHS == 12
    assert cum[0] == pytest.approx(monthly)          # 7.2
    assert cum[-1] == pytest.approx(12 * monthly)    # 86.4
    assert cum == sorted(cum) and all(b > a for a, b in zip(cum, cum[1:]))


def test_defaults_exact(envelope):
    d = envelope["defaults"]
    assert (d["suite_size"], d["cadence"],
            d["cost_per_test_run"], d["months"]) == (120, 4, 0.015, 12)


def test_input_defaults_rendered(envelope):
    html = _render(envelope)
    assert 'id="in-size" type="number" value="120"' in html
    assert 'id="in-cadence" type="number" value="4"' in html
    assert 'id="in-cost" type="number" value="0.015"' in html
    assert "__SIZE__" not in html and "__CADENCE__" not in html
    assert "__COST__" not in html and "__SCHEMA__" not in html
    assert "__DATA__" not in html


def test_schema_in_footer(envelope):
    html = _render(envelope)
    assert "<code>l3-portfolio/eval-budget-widget/v1</code>" in html
    assert "wave 89" in html


def test_determinism(envelope):
    assert _render(envelope) == _render(envelope)
    a = json.dumps(envelope, indent=2, ensure_ascii=False)
    b = json.dumps(envelope, indent=2, ensure_ascii=False)
    assert a == b
    assert "PENDING" not in a  # no clock/placeholder leak


def test_grid_fail_closed():
    with pytest.raises(ValueError):
        csi.build_grid([], [4], 0.015)
    with pytest.raises(ValueError):
        csi.build_grid([120], [], 0.015)
    with pytest.raises(ValueError):
        csi.build_grid([0], [4], 0.015)
    with pytest.raises(ValueError):
        csi.build_grid([-5], [4], 0.015)
    with pytest.raises(ValueError):
        csi.build_grid([120], [4], -0.015)


def test_write_artifacts_and_parity(tmp_path, envelope):
    html_p, json_p, env = csi.write_artifacts(tmp_path, 0.015)
    assert env == envelope
    assert html_p.name == "eval_budget_widget.html"
    assert json_p.name == "results.json"
    html = html_p.read_text(encoding="utf-8")
    assert "<script>" in html
    on_disk = json_p.read_text(encoding="utf-8")
    assert json.loads(on_disk) == envelope
    assert on_disk.endswith("}\n")
    # --json stdout byte-parity with the written file
    out = subprocess.run(
        [sys.executable, str(TOOL), "--out-dir", str(tmp_path / "o2"),
         "--json"], capture_output=True, text=True, check=True)
    assert out.stdout == (tmp_path / "o2" / "results.json").read_text(
        encoding="utf-8")
    assert out.stdout.startswith("{\n  \"schema\"")


def test_main_rc0_census(tmp_path):
    out = subprocess.run(
        [sys.executable, str(TOOL), "--out-dir", str(tmp_path)],
        capture_output=True, text=True)
    assert out.returncode == 0
    assert "EVAL-BUDGET-WIDGET: files=2 sizes=5 cadences=4" in out.stdout
    assert "$144.00 @320x30" in out.stdout
    assert (tmp_path / "eval_budget_widget.html").exists()
    assert (tmp_path / "results.json").exists()


def test_main_rc2_bad_cost(tmp_path):
    out = subprocess.run(
        [sys.executable, str(TOOL), "--out-dir", str(tmp_path),
         "--cost", "-1"], capture_output=True, text=True)
    assert out.returncode == 2
    assert "EVAL-BUDGET-WIDGET:" in out.stderr


def test_real_repo_artifacts():
    """The committed dogfood artifacts exist and satisfy every law."""
    d = REPO / "runs" / "eval-budget-widget"
    html = (d / "eval_budget_widget.html").read_text(encoding="utf-8")
    env = json.loads((d / "results.json").read_text(encoding="utf-8"))
    assert env["schema"] == "l3-portfolio/eval-budget-widget/v1"
    assert env["grid"]["sizes"] == [40, 80, 120, 200, 320]
    assert env["grid"]["cadences"] == [1, 4, 12, 30]
    assert env["grid"]["cost"] == 0.015
    assert re.findall(r'(?:src|href)\s*=\s*"(https?://[^"]+)"', html) == []
    assert "const DATA = {" in html
    assert len(env["laws"]) == 5 and len(env["provenance"]) == 3
