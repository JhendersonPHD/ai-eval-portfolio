import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from citation_card_gen import CitationError, citation_key, format_apa, format_bibtex, render_card_html, validate_citation  # noqa: E402

GOOD = {"title": "EvalBench: Reproducible LLM Evaluation Harness",
        "authors": ["Henderson, J."], "year": 2026,
        "url": "https://example.org/evalbench", "commit": "69c90f28",
        "dataset": "evalbench-v1", "version": "1.2.0",
        "accessed": "2027-01-01", "license": "MIT"}


def test_bibtex_and_key():
    bib = format_bibtex(GOOD)
    assert bib.startswith("@misc{evalbench-reproducible-llm-evaluation-harness2026,")
    assert "Commit 69c90f28" in bib
    assert "author = {Henderson, J.}" in bib
    assert citation_key(GOOD) == "evalbench-reproducible-llm-evaluation-harness2026"


def test_apa_line():
    apa = format_apa(GOOD)
    assert apa.startswith("Henderson, J. (2026). EvalBench")
    assert "(commit 69c90f28)" in apa and "(accessed 2027-01-01)" in apa


def test_card_html_escaped_and_linked():
    html_out = render_card_html(GOOD)
    assert "<article" in html_out and 'data-schema="l3-portfolio/citation-card/v1"' in html_out
    assert '<a href="https://example.org/evalbench">' in html_out
    assert "<code>69c90f28</code>" in html_out
    escaped = render_card_html({"title": "A <B> & C", "authors": ["X <Y>"]})
    assert "A &lt;B&gt; &amp; C" in escaped and "X &lt;Y&gt;" in escaped


def test_validation_errors():
    for bad in ({"authors": ["A"]}, {"title": "T", "authors": []},
                {"title": "T", "authors": ["A"], "year": 1800},
                {"title": "T", "authors": ["A"], "commit": "xyz!"},
                {"title": "T", "authors": ["A"], "url": "ftp://x"},
                {"title": "T", "authors": ["A"], "accessed": "2027-02-30"},
                {"title": "GlassThorn eval", "authors": ["A"]},
                {"title": "T", "authors": ["A"], "dataset": "L2 set"},
                "nope"):
        with pytest.raises(CitationError):
            validate_citation(bad)
    assert validate_citation({"title": "T", "authors": [" A "]}) == \
        {"title": "T", "authors": ["A"]}
