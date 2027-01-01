import pytest

from ablation_delta_tbl import build_table, render_html, render_markdown


def _data(**overrides):
    data = {"baseline": {"value": 0.90},
            "ablations": [
                {"component": "retrieval", "value": 0.80},
                {"component": "reranker", "value": 0.85},
                {"component": "cache", "value": 0.90}]}
    data.update(overrides)
    return data


def test_deltas_and_shares_known_values():
    report = build_table(_data())
    rows = {r["component"]: r for r in report["rows"]}
    assert rows["retrieval"]["delta"] == pytest.approx(-0.10)
    assert rows["retrieval"]["relative_pct"] == pytest.approx(-100 / 9)
    assert rows["reranker"]["delta"] == pytest.approx(-0.05)
    assert rows["cache"]["delta"] == pytest.approx(0.0)
    assert rows["cache"]["direction"] == "no_change"
    # Shares: 0.10 and 0.05 of 0.15 total absolute impact.
    assert rows["retrieval"]["share_pct"] == pytest.approx(200 / 3)
    assert rows["reranker"]["share_pct"] == pytest.approx(100 / 3)
    assert rows["cache"]["share_pct"] == pytest.approx(0.0)
    assert sum(r["share_pct"] for r in report["rows"]) == pytest.approx(100.0)


def test_sorted_by_impact_by_default():
    report = build_table(_data())
    assert [r["component"] for r in report["rows"]] == [
        "retrieval", "reranker", "cache"]
    report = build_table(_data(), sort="input")
    assert [r["component"] for r in report["rows"]] == [
        "retrieval", "reranker", "cache"]


def test_lower_is_better_flips_direction():
    report = build_table(_data(), higher_is_better=False)
    rows = {r["component"]: r for r in report["rows"]}
    assert rows["retrieval"]["direction"] == "gain"
    assert rows["retrieval"]["impact"] == pytest.approx(-0.10)


def test_zero_baseline_relative_is_none():
    report = build_table({"baseline": {"value": 0.0},
                          "ablations": [{"component": "x", "value": 1.0}]})
    assert report["rows"][0]["relative_pct"] is None
    assert report["rows"][0]["share_pct"] == pytest.approx(100.0)


def test_validation_errors():
    with pytest.raises(ValueError):
        build_table({"baseline": {"value": "high"}, "ablations": []})
    with pytest.raises(ValueError):
        build_table(_data(ablations=[]))
    with pytest.raises(ValueError):
        build_table(_data(ablations=[{"component": "a", "value": 0.5},
                                     {"component": "a", "value": 0.6}]))
    with pytest.raises(ValueError):
        build_table(_data(ablations=[{"component": "GlassThorn", "value": 0.5}]))
    with pytest.raises(ValueError):
        build_table(_data(ablations=[{"component": "a", "value": float("inf")}]))
    with pytest.raises(ValueError):
        build_table(_data(), sort="name")


def test_render_markdown_and_html():
    report = build_table(_data())
    md = render_markdown(report)
    assert "| Component | Ablated | Delta | Relative % | Share % |" in md
    assert "| retrieval | 0.8000 | -0.1000 | -11.11 | 66.67 |" in md
    html_out = render_html(report)
    assert "<table>" in html_out and "<td>retrieval</td>" in html_out
    assert html_out.count("<tr>") == 4  # header + 3 rows
