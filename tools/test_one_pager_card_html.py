"""Targeted tests for tools/one_pager_card_html.py (schema l3-portfolio/one-pager-card/v1).

Pins the printed one-pager case-study card laws: impact row count/order,
accessible table structure, href/rel law, stack chips, ESCAPE, the
@print + print-color-adjust law, NO-JS, single-file document structure,
DETERMINISM, --title override, subtitle/note optionality, payload shape,
and CLI rc 0/2 (including bad-spec-json and usage). 15 law pins + 16
parametrized fail-closed kinds.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import one_pager_card_html as cli  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def spec(n_impact: int = 3) -> dict:
    return {
        "schema": "l3-portfolio/one-pager-card/v1",
        "title": "Verifier eval",
        "summary": "Plain-English summary of the project.",
        "impact": [
            {"label": "Accuracy", "value": "71% -> 88%", "note": "held-out"},
            {"label": "Cost", "value": "-31%", "note": ""},
            {"label": "Judge kappa", "value": "0.71", "note": "vs humans"},
        ][:n_impact] or [
            {"label": "A", "value": "1"},
            {"label": "B", "value": "2"},
            {"label": "C", "value": "3"},
        ],
    }


def html_of(n_impact: int = 3) -> str:
    return cli.render(spec(n_impact))[0]


# --- law pins -----------------------------------------------------------------


def test_impact_count_and_order_law():
    s = spec(3)
    s["impact"] = [
        {"label": "Zeta", "value": "1"},
        {"label": "Alpha", "value": "2"},
        {"label": "Mid", "value": "3"},
    ]
    out = cli.render(s)[0]
    z, a = out.index("Zeta"), out.index("Alpha")
    m = out.index("Mid")
    assert z < a < m  # input order, never sorted
    for n, ok in ((2, False), (3, True), (5, True), (6, False)):
        s2 = spec(n)
        s2["impact"] = [{"label": "L%d" % i, "value": str(i)} for i in range(n)]
        if ok:
            assert cli.render(s2)[0].count('<tr><th scope="row">') == n
        else:
            with pytest.raises(cli.Fail) as ei:
                cli.render(s2)
            assert ei.value.kind == "impact-count"


def test_table_accessibility_law():
    out = html_of()
    assert '<table class="opc-impact">' in out
    assert "<caption>Impact</caption>" in out
    assert out.count('<th scope="row">') == 3
    assert "<tbody>" in out and "</tbody>" in out


def test_href_and_rel_law():
    s = spec()
    s["links"] = [
        {"label": "Repo", "href": "https://github.com/x/y"},
        {"label": "Case", "href": "#cs"},
    ]
    out = cli.render(s)[0]
    assert '<a href="https://github.com/x/y" rel="noopener">Repo</a>' in out
    assert '<a href="#cs">Case</a>' in out  # fragment: no rel


def test_stack_chips_law():
    s = spec()
    s["stack"] = ["python", "vllm"]
    out = cli.render(s)[0]
    assert '<ul class="opc-stack">' in out
    assert "<li>python</li>" in out and "<li>vllm</li>" in out
    s2 = spec()
    assert '<ul class="opc-stack">' not in cli.render(s2)[0]


def test_escape_law():
    s = spec()
    s["title"] = "A & B <c>"
    s["summary"] = "5 > 3 && \"quoted\""
    s["impact"][0]["label"] = "L <x> &y"
    out = cli.render(s)[0]
    assert "<h1>A &amp; B &lt;c&gt;</h1>" in out
    assert '5 &gt; 3 &amp;&amp; "quoted"' in out  # quotes unescaped in TEXT nodes
    assert "L &lt;x&gt; &amp;y" in out
    assert "&" not in out.replace("&amp;", "").replace("&lt;", "").replace(
        "&gt;", "").replace("&quot;", "")


def test_print_law():
    out = html_of()
    assert "@media print{" in out
    assert "print-color-adjust:exact" in out
    assert "-webkit-print-color-adjust:exact" in out
    assert "max-width:46rem" in out  # one-pager column on screen


def test_no_js_law():
    assert "<script" not in html_of()


def test_document_law():
    out = html_of()
    assert out.startswith("<!doctype html>")
    assert '<html lang="en">' in out
    assert '<meta charset="utf-8">' in out
    assert "<main" in out and "<h1>Verifier eval</h1>" in out
    assert "<title>Verifier eval</title>" in out
    assert out.rstrip().endswith("</html>")


def test_determinism_law():
    a = html_of()
    b = html_of()
    assert a == b


def test_title_override_law():
    s = spec()
    out, payload = cli.render(s, title_override="Custom Title")
    assert "<h1>Custom Title</h1>" in out
    assert payload["title"] == "Custom Title"


def test_subtitle_and_note_law():
    s = spec()
    assert '<p class="opc-sub">Hook &amp; more</p>' in cli.render(
        {**s, "subtitle": "Hook & more"})[0]
    s2 = spec()
    assert '<p class="opc-sub">' not in cli.render(s2)[0]
    # empty-note row -> empty td, not a missing cell
    out = html_of()
    assert '<td class="opc-note"></td>' in out


def test_payload_law():
    s = spec()
    s["links"] = [{"label": "R", "href": "https://x"}]
    _, payload = cli.render(s)
    assert payload["schema"] == "l3-portfolio/one-pager-card/v1"
    assert payload["impact_rows"] == 3
    assert payload["links"] == [{"label": "R", "href": "https://x"}]
    assert payload["bytes"] > 500


def test_cli_rc_law(tmp_path):
    p = tmp_path / "card.json"
    p.write_text(json.dumps(spec()))
    r = subprocess.run(
        [sys.executable, str(cli.__file__), str(p)],
        capture_output=True, text=True, check=False)
    assert r.returncode == 0 and "<!doctype html>" in r.stdout
    rj = subprocess.run(
        [sys.executable, str(cli.__file__), str(p), "--json"],
        capture_output=True, text=True, check=False)
    assert rj.returncode == 0 and json.loads(rj.stdout)["impact_rows"] == 3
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
    ex = REPO / "tools" / "one_pager_card_example.json"
    if not ex.exists():
        pytest.skip("example not yet added")
    out = cli.render(json.loads(ex.read_text()))[0]
    assert "<h1>Test-time compute verifier eval</h1>" in out
    assert '<a href="#case-study-28">' in out
    assert "rel=\"noopener\"" in out
    assert "<script" not in out and "@media print" in out


def test_example_dogfood_law():
    dog = REPO / "runs" / "one-pager-card" / "card.html"
    if not dog.exists():
        pytest.skip("dogfood not yet written")
    text = dog.read_text(encoding="utf-8")
    assert text.startswith("<!doctype html>")
    assert "<h1>Test-time compute verifier eval</h1>" in text
    assert '@media print{' in text
    assert "<script" not in text


# --- fail-closed kinds --------------------------------------------------------


@pytest.mark.parametrize("mut,kind", [
    ({"schema": "wrong"}, "bad-schema"),
    ({"schema": "l3-portfolio/one-pager-card/v2"}, "bad-schema"),
    ({"title": ""}, "bad-title"),
    ({"title": "   "}, "bad-title"),
    ({"subtitle": 5}, "bad-subtitle"),
    ({"impact": "x"}, "bad-impact"),
    ({"impact": []}, "impact-count"),
    ({"summary": ""}, "bad-summary"),
    ({"summary": None}, "bad-summary"),
])
def test_fail_closed_kinds(mut, kind):
    s = spec()
    s.update(mut)
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == kind


@pytest.mark.parametrize("mut,kind", [
    ({"impact": [{"label": "a", "value": 1}, {"label": "b", "value": "2"}, {"label": "c", "value": "3"}]}, "bad-value"),
    ({"impact": [{"label": "", "value": "1"}, {"label": "b", "value": "2"}, {"label": "c", "value": "3"}]}, "bad-label"),
    ({"impact": ["x", {"label": "b", "value": "2"}, {"label": "c", "value": "3"}]}, "bad-entry"),
    ({"impact": [{"label": "a", "value": "1", "note": 7}, {"label": "b", "value": "2"}, {"label": "c", "value": "3"}]}, "bad-note"),
    ({"stack": "python"}, "bad-stack"),
    ({"links": [{"label": "R", "href": "ftp://x"}]}, "bad-href"),
    ({"links": [{"label": "R", "href": ""}]}, "bad-href"),
])
def test_fail_closed_kinds2(mut, kind):
    s = spec()
    s.update(mut)
    with pytest.raises(cli.Fail) as ei:
        cli.render(s)
    assert ei.value.kind == kind