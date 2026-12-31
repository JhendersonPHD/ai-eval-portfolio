"""Targeted tests for tools/case_study_stats.py (run with --noconftest)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
from case_study_stats import (  # noqa: E402
    analyze_file,
    classify_links,
    analyze_html,
    analyze_markdown,
)


def test_markdown_counts(tmp_path: Path) -> None:
    p = tmp_path / "cs.md"
    p.write_text(
        "# Title\n\n"
        "Intro words here.\n\n"
        "See [ext](https://example.com/x) and [rel](other.md).\n\n"
        "## Sub heading\n\n"
        "Body `code` words.\n",
        encoding="utf-8",
    )
    r = analyze_file(p)
    assert r["heading_count"] == 2
    assert r["headings"][0] == {"level": 1, "text": "Title"}
    assert r["headings"][1] == {"level": 2, "text": "Sub heading"}
    assert r["outbound_links"] == 1   # https://example.com
    assert r["internal_links"] == 1   # other.md
    assert r["words"] > 0


def test_html_counts_and_headings(tmp_path: Path) -> None:
    p = tmp_path / "cs.html"
    p.write_text(
        "<html><body><h1>Page</h1><p>Hello world text.</p>"
        "<h2>Sec</h2><a href='https://ex.com'>e</a>"
        "<a href='/local'>i</a><a href='#frag'>f</a>"
        "</body></html>",
        encoding="utf-8",
    )
    r = analyze_file(p)
    assert r["words"] >= 3
    assert r["heading_count"] == 2
    assert {"level": 1, "text": "Page"} in r["headings"]
    assert {"level": 2, "text": "Sec"} in r["headings"]
    assert r["outbound_links"] == 1
    assert r["internal_links"] == 2  # root-absolute + fragment


def test_classify_links_edge_cases() -> None:
    counts = classify_links(
        ["https://a.com/", "https://a.com/x", "#anchor", "rel/path",
         "/abs", "mailto:x@y.z", "tel:+1", ""],
        Path("x.md"),
    )
    assert counts == {"outbound": 4, "internal": 3}


def test_markdown_fenced_code_ignored() -> None:
    res = analyze_markdown(
        "Real words.\n\n```\n# not a heading\n[link](https://x.com)\n```\n"
    )
    assert len(res["headings"]) == 0
    assert res["links"] == []


def test_real_repo_pages_analyze(tmp_path: Path) -> None:
    repo = Path(__file__).resolve().parent
    md = sorted((repo / "case-studies").glob("*.md"))
    html = sorted((repo / "site/case-studies").glob("*.html"))
    assert md and html, "expected real case-study pages in repo"
    for p in md[:3]:
        r = analyze_file(p)
        assert r["words"] > 0 and r["heading_count"] >= 1
    for p in html[:3]:
        r = analyze_file(p)
        assert r["words"] > 0


def test_html_parser_words_match_markdown_analyzer() -> None:
    h = analyze_html("<h1>T</h1><p>one two three</p>")
    m = analyze_markdown("# T\n\none two three\n")
    assert h["words"] == m["words"] == 4