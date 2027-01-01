import pytest

from metric_claim_checker import (
    MetricClaimError,
    check_blurb,
    check_blurbs,
    find_source_tags,
    render_markdown,
    scan_text,
)


def test_percent_claim_cited_and_missing():
    report = check_blurb("Cut errors by 42% [source: eval-run-2026-12]. "
                         "Also improved accuracy by 12 percent.")
    assert report["total"] == 2
    assert report["cited"] == 1
    assert report["coverage_pct"] == 50.0
    assert report["ok"] is False
    assert report["missing"][0]["kind"] == "percent"
    assert report["missing"][0]["value"] == 12.0

def test_latency_ms_and_seconds_with_context():
    claims = scan_text("p95 latency is 240ms (src: bench). Response time "
                       "dropped to 1.5s (src: bench).")
    assert [(c["kind"], c["unit"], c["value_ms"], c["cited"]) for c in claims] == [
        ("latency", "ms", 240.0, True), ("latency", "s", 1500.0, True)]
    # Bare durations without latency context are not latency claims.
    assert scan_text("It took 3 seconds to boot.") == []


def test_source_tag_forms_and_window():
    assert [t["name"] for t in find_source_tags(
        "[source: run-a] (src: bench-b) source: run-c")] == ["run-a", "bench-b", "run-c"]
    assert check_blurb("42% faster [source: run-a]", source_window=8)["ok"] is True
    assert check_blurb("42% faster [source: run-a]", source_window=7)["ok"] is False
    assert check_blurb("42% faster, with lots of padding text here [source: run-a]",
                       source_window=10)["ok"] is False


def test_no_claims_and_validation():
    report = check_blurb("A qualitative showcase project.")
    assert report == {"schema": "l3-portfolio/metric-claim-checker/v1", "total": 0,
                      "cited": 0, "missing": [], "claims": [],
                      "coverage_pct": None, "ok": True}
    with pytest.raises(MetricClaimError):
        check_blurb("GlassThorn demo, 10% better.")
    with pytest.raises(MetricClaimError):
        check_blurb(42)


def test_check_blurbs_aggregate_and_render():
    report = check_blurbs([
        {"id": "good", "blurb": "10% faster [source: run-a]"},
        {"id": "bad", "text": "p99 500ms"},
    ])
    assert report["total"] == 2 and report["cited"] == 1
    assert report["coverage_pct"] == 50.0 and report["ok"] is False
    md = render_markdown(report)
    assert "| good | 1 | 1 | 100.0 | yes |" in md
    assert "| **Total** | 2 | 1 | 50.0 | no |" in md
    single = render_markdown(check_blurb("10% faster"))
    assert "MISSING percent: `10%`" in single
