import pytest

from ft7_chart_caption_ok import (
    ChartCaptionError,
    check_chart,
    check_charts,
    check_file,
    check_html,
    check_markdown,
    extract_html_charts,
    extract_markdown_charts,
    extract_takeaway,
    render_figure_html,
    render_markdown,
    validate_takeaway,
)

GOOD_TAKEAWAY = ("The new judge agrees with human raters far more often "
                 "than the old one, so scores are more trustworthy now.")
GOOD = {
    "title": "Judge agreement benchmark",
    "src": "charts/judge-agreement.png",
    "alt": "Bar chart comparing judge agreement before and after the fix",
    "caption": "Judge agreement with human raters, unit: agreement rate. "
               "(n=400). Source: judge-agreement.json.",
    "takeaway": GOOD_TAKEAWAY,
}


def codes(result):
    return {i["code"] for i in result["issues"]}


def test_good_chart_passes_and_batch_wrapper():
    assert check_chart(GOOD)["ok"] is True
    report = check_charts({"charts": [GOOD]})
    assert report["checked"] == 1 and report["ok"] is True


def test_missing_short_and_long_takeaway():
    no_takeaway = {k: v for k, v in GOOD.items() if k != "takeaway"}
    assert "missing_takeaway" in codes(check_chart(no_takeaway))
    assert "takeaway_too_short" in codes(
        check_chart({**GOOD, "takeaway": "It got better."}))
    assert "takeaway_too_long" in codes(
        check_chart({**GOOD, "takeaway": "word " * 41}))
    assert validate_takeaway("") [0]["code"] == "missing_takeaway"
    with pytest.raises(ChartCaptionError):
        validate_takeaway("x " * 10, min_words=20, max_words=10)


def test_takeaway_from_caption_marker_and_acronym_warning():
    chart = {k: v for k, v in GOOD.items() if k != "takeaway"}
    chart["caption"] = GOOD["caption"] + (
        " Takeaway: The new judge agrees with human raters far more "
        "often than the old one, so scores are more trustworthy now.")
    result = check_chart(chart)
    assert result["ok"] is True
    assert result["normalized"]["takeaway"].startswith("The new judge")
    assert extract_takeaway("Caption text.\nTakeaway: Do the thing now.") == \
        "Do the thing now."
    assert extract_takeaway("No marker here.") is None
    acronym = check_chart({**GOOD, "takeaway":
        "The AUC score rose sharply after the fix, which means the "
        "ranking quality improved for every slice tested here."})
    assert acronym["ok"] is True  # warning only
    assert "unexplained_acronym" in codes(acronym)
    glossed = check_chart({**GOOD, "takeaway":
        "The AUC (area under the curve) score rose sharply after the "
        "fix, which means ranking quality improved for every slice."})
    assert "unexplained_acronym" not in codes(glossed)


def test_alt_caption_and_airgap_checks():
    assert "missing_caption" in codes(check_chart({k: v for k, v in GOOD.items()
                                                   if k != "caption"}))
    assert "generic_alt" in codes(check_chart({**GOOD, "alt": "chart"}))
    assert "alt_is_filename" in codes(
        check_chart({**GOOD, "alt": "judge-agreement.png"}))
    assert "missing_alt" in codes(check_chart({k: v for k, v in GOOD.items()
                                               if k != "alt"}))
    assert "air_gap" in codes(check_chart({**GOOD, "title": "GlassThorn demo"}))
    assert "takeaway_mirrors_title" in codes(
        check_chart({**GOOD, "takeaway": "Judge agreement benchmark"}))


def test_html_extraction_and_render():
    html_doc = """<figure><img src="charts/judge-agreement.png"
      alt="Bar chart comparing judge agreement before and after the fix">
      <figcaption>Judge agreement with human raters. (n=400).
      Takeaway: The new judge agrees with human raters far more often
      than the old one, so scores are more trustworthy now.</figcaption>
      </figure>"""
    extracted = extract_html_charts(html_doc)
    assert len(extracted) == 1 and extracted[0]["src"].endswith(".png")
    assert check_html(html_doc)["ok"] is True
    rendered = render_figure_html(GOOD)
    assert "<figcaption>" in rendered and "Takeaway:" in rendered
    assert "judge-agreement.png" in rendered
    with pytest.raises(ChartCaptionError):
        render_figure_html({k: v for k, v in GOOD.items() if k != "takeaway"})


def test_markdown_extraction_and_file(tmp_path):
    doc = """# Showcase

![Bar chart comparing judge agreement](charts/judge-agreement.png)

Judge agreement with human raters. (n=400).
Takeaway: The new judge agrees with human raters far more often than
the old one, so scores are more trustworthy now.

```md
![fenced example](charts/skip.png)
```
"""
    extracted = extract_markdown_charts(doc)
    assert len(extracted) == 1
    assert extracted[0]["takeaway"].startswith("The new judge")
    assert check_markdown(doc)["ok"] is True
    path = tmp_path / "page.md"
    path.write_text(doc, encoding="utf-8")
    assert check_file(path)["ok"] is True
    assert "judge-agreement.png" in render_markdown(check_file(path))
    with pytest.raises(ChartCaptionError):
        check_file(tmp_path / "missing.md")
    with pytest.raises(ChartCaptionError):
        check_chart("not a dict")
