"""CLI + chart end-to-end anchors."""
import json

from mcp_reliability_bench.cli import main


def _run(tmp_path, seed=279):
    html_path = tmp_path / f"chart-{seed}.html"
    json_path = tmp_path / f"results-{seed}.json"
    rc = main(["--out", str(html_path), "--json-out", str(json_path),
               "--seed", str(seed)])
    assert rc == 0
    return html_path.read_text(encoding="utf-8"), json_path.read_text(encoding="utf-8")


def test_cli_writes_both_outputs(tmp_path, capsys):
    html, js = _run(tmp_path)
    assert "MCP tool-call reliability" in html
    data = json.loads(js)
    assert (data["n_cases"], data["n_pass"], data["n_fail"]) == (45, 10, 35)
    assert data["pass_rate"] == 0.2222
    out = capsys.readouterr().out
    assert "cases: 45 | PASS 10 | FAIL 35 | pass rate 22.22%" in out
    assert "wrote" in out


def test_chart_is_deterministic(tmp_path):
    a1, _ = _run(tmp_path / "a1")
    a2, _ = _run(tmp_path / "a2")
    assert a1 == a2


def test_chart_is_self_contained(tmp_path):
    html, _ = _run(tmp_path)
    assert "<script src" not in html
    assert "http://" not in html and "https://" not in html
    assert "<link" not in html
    # embedded data payload present
    assert '<script id="data" type="application/json">' in html


def test_chart_contains_category_labels_and_bars(tmp_path):
    html, _ = _run(tmp_path)
    for label in ("hallucinated_arg", "missing_required", "type_mismatch",
                  "enum_violation", "range_violation", "nested_type_mismatch",
                  "null_value", "format_violation"):
        assert label in html, label
    assert html.count('class="bar fail"') >= 8  # one per failing category
    assert 'class="bar pass"' in html           # per-tool stacked bars
    for tool in ("search_web", "fetch_url", "send_email", "create_event",
                 "get_weather"):
        assert tool in html


def test_json_case_order_follows_seed_but_counts_do_not(tmp_path):
    _, js279 = _run(tmp_path / "r1", seed=279)
    _, js999 = _run(tmp_path / "r2", seed=999)
    d1, d2 = json.loads(js279), json.loads(js999)
    order1 = [c["case_id"] for c in d1["cases"]]
    order2 = [c["case_id"] for c in d2["cases"]]
    assert order1 != order2
    assert sorted(order1) == sorted(order2)
    assert d1["by_category"] == d2["by_category"]
    assert (d1["n_pass"], d1["n_fail"]) == (d2["n_pass"], d2["n_fail"])
