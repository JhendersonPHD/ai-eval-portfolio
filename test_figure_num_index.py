import pytest

from figure_num_index import (
    FigureError,
    build_index,
    check_references,
    extract_html_figures,
    find_references,
    number_figures,
    render_caption,
    render_figure_html,
    render_index_markdown,
    resolve_reference,
)


def test_numbers_sequentially_across_sections():
    records = number_figures([
        {"caption": "Calibration curve", "section": "Method"},
        {"caption": "Calibration curve", "section": "Results"},
        {"caption": "Error breakdown", "section": "Results"},
    ])
    assert [(r["number"], r["label"], r["anchor"]) for r in records] == [
        (1, "Figure 1", "fig-calibration-curve"),
        (2, "Figure 2", "fig-calibration-curve-2"),
        (3, "Figure 3", "fig-error-breakdown"),
    ]
    assert records[0]["section"] == "Method"


def test_explicit_anchor_kept_and_deduped():
    records = number_figures([
        {"caption": "Latency histogram", "id": "Latency_Hist"},
        {"caption": "Latency histogram", "id": "latency_hist"},
        {"caption": "Latency histogram", "id": "not valid!"},
    ])
    assert [r["anchor"] for r in records] == [
        "latency_hist", "latency_hist-2", "fig-latency-histogram",
    ]


def test_validate_caption_required_and_air_gap():
    with pytest.raises(FigureError):
        number_figures([{"section": "Results"}])
    with pytest.raises(FigureError):
        number_figures([{"caption": "GlassThorn consulting overview"}])
    with pytest.raises(FigureError):
        number_figures([{"caption": "Ok"}, ], start=0)


def test_resolve_by_number_label_and_anchor():
    records = number_figures([
        {"caption": "Calibration curve"},
        {"caption": "Error breakdown"},
    ])
    index = build_index(records)
    assert resolve_reference(2, index)["anchor"] == "fig-error-breakdown"
    assert resolve_reference("Figure 1", index)["number"] == 1
    assert resolve_reference("Fig. 2", index)["number"] == 2
    assert resolve_reference("fig-calibration-curve", index)["number"] == 1
    with pytest.raises(FigureError):
        resolve_reference("Figure 9", index)
    with pytest.raises(FigureError):
        resolve_reference("fig-missing", index)


def test_check_references_dangling_and_unreferenced():
    records = number_figures([
        {"caption": "Calibration curve"},
        {"caption": "Error breakdown"},
    ])
    audit = check_references(
        "See Figure 1 and [fig-error-breakdown]; Figure 7 is missing.",
        records,
    )
    assert audit == {"dangling": ["Figure 7"], "unreferenced": []}
    audit = check_references("No references here.", records)
    assert audit["unreferenced"] == ["fig-calibration-curve", "fig-error-breakdown"]
    assert find_references("Fig. 3 then Figure 1") == [
        {"raw": "Fig. 3", "kind": "number", "number": 3},
        {"raw": "Figure 1", "kind": "number", "number": 1},
    ]


def test_render_caption_html_and_index_markdown():
    record = number_figures(
        [{"caption": "A <b>bold</b> claim | pipe", "src": "chart.png", "alt": "chart"}]
    )[0]
    assert render_caption(record) == "Figure 1. A bold claim | pipe"
    html_out = render_figure_html(record)
    assert '<figure id="fig-a-bold-claim-pipe">' in html_out
    assert "Figure 1. A &lt;b&gt;bold&lt;/b&gt; claim | pipe" not in html_out
    assert "Figure 1. A bold claim | pipe" in html_out
    table = render_index_markdown([record])
    assert "| 1 | Figure 1 | `fig-a-bold-claim-pipe` | general | A bold claim \\| pipe |" in table


def test_extract_html_figures_strips_number_prefix():
    source = (
        '<figure id="old"><img src="x.png"><figcaption>Figure 4. Calibration curve</figcaption></figure>'
        "<figure><figcaption>Error breakdown</figcaption></figure>"
    )
    extracted = extract_html_figures(source)
    assert extracted == [
        {"caption": "Calibration curve", "id": "old"},
        {"caption": "Error breakdown", "id": None},
    ]
    records = number_figures(extracted)
    assert [(r["number"], r["anchor"]) for r in records] == [
        (1, "old"), (2, "fig-error-breakdown"),
    ]
