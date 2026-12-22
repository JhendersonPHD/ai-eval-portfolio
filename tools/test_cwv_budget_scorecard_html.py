"""Targeted tests for tools/cwv_budget_scorecard_html.py (schema l3-portfolio/cwv-budget-scorecard/v1).

Pins the multi-snapshot Core Web Vitals budget scorecard laws: snapshot
count/order, the boundary-inclusive STATUS law (value <= budget), per-row
verdict, accessible table structure (caption budgets, th scope=row, text
badges never color-alone), value FORMAT laws, ESCAPE, dark house palette,
NO-JS, single-file document structure, DETERMINISM, --title override,
payload counts, and CLI rc 0/2. 15 law pins + 16 parametrized fail-closed
kinds.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cwv_budget_scorecard_html as cli  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def spec(n_snapshots: int = 3) -> dict:
    snaps = [
        {"label": "desktop", "lcp_ms": 1800, "cls": 0.04, "inp_ms": 120, "bytes": 412000},
        {"label": "mobile", "lcp_ms": 2400, "cls": 0.08, "inp_ms": 190, "bytes": 480000},
        {"label": "slow", "lcp_ms": 3100, "cls": 0.05, "inp_ms": 150, "bytes": 300000},
    ]
    return {
        "schema": "l3-portfolio/cwv-budget-scorecard/v1",
        "title": "Site scorecard",
        "origin": "example.com",
        "budgets": {"lcp_ms": 2500, "cls": 0.1, "inp_ms": 200, "bytes": 500000},
        "snapshots": snaps[:n_snapshots],
    }


def html_of(n_snapshots: int = 3) -> str:
    return cli.render(spec(n_snapshots))[0]


# --- law pins -----------------------------------------------------------------


def test_snapshot_count_and_order_law():
    for n, ok in ((0, False), (1, True), (12, True), (13, False)):
        s = spec()
        s["snapshots"] = [
            {"label": "S%d" % i, "lcp_ms": 1000, "cls": 0.01, "inp_ms": 50, "bytes": 1000}
            for i in range(n)
        ]
        if ok:
            assert cli.render(s)[0].count('<th scope="row">') == n
        else:
            with pytest.raises(cli.Fail) as ei:
                cli.render(s)
            assert ei.value.kind == "snapshot-count"
    s = spec()
    s["snapshots"] = [
        {"label": "Zeta", "lcp_ms": 100, "cls": 0.01, "inp_ms": 10, "bytes": 100},
        {"label": "Alpha", "lcp_ms": 100, "cls": 0.01, "inp_ms": 10, "bytes": 100},
        {"label": "Mid", "lcp_ms": 100, "cls": 0.01, "inp_ms": 10, "bytes": 100},
    ]
    out = cli.render(s)[0]
    assert out.index("Zeta") < out.index("Alpha") < out.index("Mid")  # input order


def test_table_accessibility_law():
    out = html_of()
    assert '<th scope="col">Snapshot</th>' in out
    assert "<caption>Budgets: LCP &lt;= 2500 ms - CLS &lt;= 0.1 - INP &lt;= 200 ms - Bytes &lt;= 500,000 B</caption>" in out
    assert '<span class="b b-pass">PASS</span>' in out
    assert '<span class="b b-fail">FAIL</span>' in out
    # text badges, never color-alone: PASS/FAIL words present in markup
    assert ">PASS<" in out and ">FAIL<" in out


def test_status_boundary_law():
    s = spec(1)
    s["snapshots"] = [{"label": "exact", "lcp_ms": 2500, "cls": 0.1, "inp_ms": 200, "bytes": 500000}]
    out, payload = cli.render(s)
    assert payload["on_budget"] == 1 and payload["over"] == 0
    assert payload["pass_cells"] == 4  # boundary-INCLUSIVE: equal counts as PASS
    s["snapshots"][0]["cls"] = 0.1000001
    _, payload2 = cli.render(s)
    assert payload2["on_budget"] == 0 and payload2["over"] == 1
    assert payload2["pass_cells"] == 3


def test_verdict_law():
    out = html_of()
    # desktop+mobile all-pass -> ON-BUDGET; slow has lcp 3100 > 2500 -> OVER
    assert out.count(">ON-BUDGET<") == 2
    assert out.count(">OVER<") == 1


def test_format_law():
    out = html_of()
    assert "1800 ms" in out  # fmt_ms: plain integer + " ms" (no separators)
    assert "412,000 B" in out  # thousands separators
    s = spec(1)
    s["snapshots"] = [{"label": "x", "lcp_ms": 1800, "cls": 0.040, "inp_ms": 120, "bytes": 100}]
    out2 = cli.render(s)[0]
    assert ">0.04<" in out2  # %g trim, no trailing zeros
    assert "100 B" in out2


def test_escape_law():
    s = spec(1)
    s["title"] = "A & B <c>"
    s["origin"] = "ex &ample.com"
    s["snapshots"] = [{"label": "L <x> &y", "lcp_ms": 100, "cls": 0.01, "inp_ms": 10, "bytes": 100}]
    out = cli.render(s)[0]
    assert "<h1>A &amp; B &lt;c&gt;</h1>" in out
    assert '<p class="cs-origin">ex &amp;ample.com</p>' in out
    assert "L &lt;x&gt; &amp;y" in out


def test_dark_palette_law():
    out = html_of()
    for hex_ in ("#070b13", "#101828", "#e6edf7", "#a882ff", "#38bdf8", "#fb7185"):
        assert hex_ in out


def test_no_js_law():
    assert "<script" not in html_of()


def test_document_law():
    out = html_of()
    assert out.startswith("<!doctype html>")
    assert '<html lang="en">' in out
    assert '<meta charset="utf-8">' in out
    assert "<main" in out and "<h1>Site scorecard</h1>" in out
    assert "<title>Site scorecard</title>" in out
    assert out.rstrip().endswith("</html>")


def test_determinism_law():
    assert html_of() == html_of()


def test_title_override_law():
    out, payload = cli.render(spec(1), title_override="Custom Title")
    assert "<h1>Custom Title</h1>" in out
    assert payload["title"] == "Custom Title"


def test_origin_optional_law():
    s = spec(1)
    del s["origin"]
    out = cli.render(s)[0]
    assert '<p class="cs-origin">' not in out
    s["origin"] = "  spaced.com  "
    assert '<p class="cs-origin">spaced.com</p>' in cli.render(s)[0]


def test_payload_law():
    _, payload = cli.render(spec(3))
    assert payload["schema"] == "l3-portfolio/cwv-budget-scorecard/v1"
    assert payload["snapshots"] == 3
    assert payload["total_cells"] == 12
    assert payload["pass_cells"] == 11  # slow fails lcp only -> 11/12
    assert payload["on_budget"] + payload["over"] == 3
    assert payload["bytes"] > 500


def test_cli_rc_law(tmp_path):
    p = tmp_path / "scorecard.json"
    p.write_text(json.dumps(spec()))
    r = subprocess.run(
        [sys.executable, str(cli.__file__), str(p)],
        capture_output=True, text=True, check=False)
    assert r.returncode == 0 and "<!doctype html>" in r.stdout
    rj = subprocess.run(
        [sys.executable, str(cli.__file__), str(p), "--json"],
        capture_output=True, text=True, check=False)
    assert rj.returncode == 0 and json.loads(rj.stdout)["snapshots"] == 3
    rt = subprocess.run(
        [sys.executable, str(cli.__file__), str(p), "--title", "T&x"],
        capture_output=True, text=True, check=False)
    assert rt.returncode == 0 and "<h1>T&amp;x</h1>" in rt.stdout
    # usage: no positional
    r2 = subprocess.run(
        [sys.executable, str(cli.__file__)],
        capture_output=True, text=True, check=False)
    assert r2.returncode == 2 and "usage" in r2.stderr
    # bad-spec-json
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    r3 = subprocess.run(
        [sys.executable, str(cli.__file__), str(bad)],
        capture_output=True, text=True, check=False)
    assert r3.returncode == 2 and "bad-spec-json" in r3.stderr


def test_example_render_law():
    ex = REPO / "tools" / "cwv_budget_scorecard_example.json"
    if not ex.exists():
        pytest.skip("example not yet added")
    out, payload = cli.render(json.loads(ex.read_text()))
    assert "<h1>jonathonhendersonphd.com — Core Web Vitals budget scorecard</h1>" in out
    assert payload["snapshots"] == 3 and payload["on_budget"] == 2 and payload["over"] == 1
    assert "3100 ms" in out and "612,000 B" in out
    assert "<script" not in out


def test_example_dogfood_law():
    dog = REPO / "runs" / "cwv-budget-scorecard" / "scorecard.html"
    if not dog.exists():
        pytest.skip("dogfood not yet written")
    text = dog.read_text(encoding="utf-8")
    assert text.startswith("<!doctype html>")
    assert "@media print" in text
    assert "<script" not in text


# --- fail-closed kinds --------------------------------------------------------


@pytest.mark.parametrize("mut,kind", [
    ({"schema": "wrong"}, "bad-schema"),
    ({"schema": "l3-portfolio/cwv-budget-scorecard/v2"}, "bad-schema"),
    ({"title": ""}, "bad-title"),
    ({"title": "   "}, "bad-title"),
    ({"origin": 5}, "bad-origin"),
    ({"budgets": "x"}, "bad-budgets"),
    ({"budgets": {"lcp_ms": 2500, "cls": 0.1, "inp_ms": 200}}, "missing-budget"),
    ({"budgets": {"lcp_ms": -5, "cls": 0.1, "inp_ms": 200, "bytes": 500000}}, "bad-budget"),
    ({"budgets": {"lcp_ms": True, "cls": 0.1, "inp_ms": 200, "bytes": 500000}}, "bad-budget"),
])
def test_fail_closed_kinds(mut, kind):
    s = spec(1)
    s.update(mut)
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == kind


@pytest.mark.parametrize("mut,kind", [
    ({"snapshots": "x"}, "bad-snapshots"),
    ({"snapshots": []}, "snapshot-count"),
    ({"snapshots": [{"label": "S%d" % i, "lcp_ms": 1, "cls": 0.01, "inp_ms": 1, "bytes": 1} for i in range(13)]}, "snapshot-count"),
    ({"snapshots": ["x", {"label": "b", "lcp_ms": 1, "cls": 0.01, "inp_ms": 1, "bytes": 1}, {"label": "c", "lcp_ms": 1, "cls": 0.01, "inp_ms": 1, "bytes": 1}]}, "bad-snapshot-entry"),
    ({"snapshots": [{"label": "", "lcp_ms": 1, "cls": 0.01, "inp_ms": 1, "bytes": 1}, {"label": "b", "lcp_ms": 1, "cls": 0.01, "inp_ms": 1, "bytes": 1}, {"label": "c", "lcp_ms": 1, "cls": 0.01, "inp_ms": 1, "bytes": 1}]}, "bad-snap-label"),
    ({"snapshots": [{"label": "a", "cls": 0.01, "inp_ms": 1, "bytes": 1}, {"label": "b", "lcp_ms": 1, "cls": 0.01, "inp_ms": 1, "bytes": 1}, {"label": "c", "lcp_ms": 1, "cls": 0.01, "inp_ms": 1, "bytes": 1}]}, "bad-metric"),
    ({"snapshots": [{"label": "a", "lcp_ms": -1, "cls": 0.01, "inp_ms": 1, "bytes": 1}, {"label": "b", "lcp_ms": 1, "cls": 0.01, "inp_ms": 1, "bytes": 1}, {"label": "c", "lcp_ms": 1, "cls": 0.01, "inp_ms": 1, "bytes": 1}]}, "bad-metric"),
])
def test_fail_closed_kinds2(mut, kind):
    s = spec(3)
    s.update(mut)
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == kind