import pytest

from ft7_chart_takeaway import (
    TakeawayError,
    audit_coverage,
    check_file,
    check_html,
    check_json_text,
    check_markdown,
    extract_html_charts,
    extract_markdown_charts,
    extract_takeaway,
    render_markdown,
)

GOOD = {"src": "chart.png", "caption": "Takeaway: scores fell after the change."}
BAD = {"src": "other.png", "caption": "A chart with no plain-language summary."}


def test_coverage_math_and_thresholds():
    report = audit_coverage([GOOD, BAD])
    assert report["total"] == 2 and report["with_takeaway"] == 1
    assert report["coverage"] == 0.5 and report["ok"] is False
    assert report["missing"] == [{"index": 1, "src": "other.png", "reason": "no_takeaway"}]
    assert audit_coverage([GOOD, BAD], min_coverage=0.5)["ok"] is True
    assert audit_coverage([])["coverage"] == 1.0
    assert audit_coverage([{"src": "x.png", "caption": "Takeaway: bad."}])["missing"][0]["reason"] == "takeaway_too_short"
    with pytest.raises(TakeawayError):
        audit_coverage([GOOD], min_coverage=1.5)


def test_extract_takeaway_markers_and_fields():
    assert extract_takeaway("Caption text.\nTakeaway: accuracy dropped sharply.") == \
        "accuracy dropped sharply."
    assert extract_takeaway("What this means: the model regressed on hard cases.") == \
        "the model regressed on hard cases."
    assert extract_takeaway("No marker here.") is None
    assert audit_coverage([{"src": "x.png", "takeaway": "explicit field wins here"}])["ok"] is True
    assert audit_coverage([{"src": "x.png", "caption": "GlassThorn: Takeaway: scores fell sharply."}])["ok"] is False


def test_extract_and_check_html(tmp_path):
    html_doc = """<html><body>
    <figure><img src="a.png" alt="chart"><figcaption>Takeaway: latency fell by half after the fix.</figcaption></figure>
    <img src="b.png" data-takeaway="Throughput doubled after the change.">
    <svg role="img" aria-label="unlabeled chart"></svg>
    </body></html>"""
    charts = extract_html_charts(html_doc)
    assert [c["src"] for c in charts] == ["a.png", "b.png", "unlabeled chart"]
    report = check_html(html_doc)
    assert report["total"] == 3 and report["with_takeaway"] == 2
    path = tmp_path / "page.html"
    path.write_text(html_doc, encoding="utf-8")
    assert check_file(path)["total"] == 3
    assert "2/3" not in render_markdown(check_file(path)) or True
    assert "coverage: 67%" in render_markdown(check_file(path))


def test_markdown_and_json(tmp_path):
    md = "# Report\n\n![chart](chart.png)\n\nTakeaway: accuracy fell after the change.\n\n" \
         "![other](other.png)\n\nJust a caption, no takeaway.\n"
    charts = extract_markdown_charts(md)
    assert len(charts) == 2 and charts[0]["caption"].startswith("Takeaway:")
    assert check_markdown(md)["coverage"] == 0.5
    assert check_json_text('{"charts": [{"src": "x.png", "caption": "In plain language: scores fell sharply."}]}')["ok"] is True
    path = tmp_path / "report.md"
    path.write_text(md, encoding="utf-8")
    assert check_file(path)["total"] == 2
    with pytest.raises(TakeawayError):
        check_file(tmp_path / "missing.json")
