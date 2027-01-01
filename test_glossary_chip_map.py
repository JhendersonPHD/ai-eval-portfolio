import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from glossary_chip_map import (  # noqa: E402
    DEFAULT_GLOSSARY, GlossaryError, annotate_text, build_chip,
    build_glossary_map, lookup, render_chip, validate_definition,
)


def test_default_glossary_definitions_are_concise():
    assert len(DEFAULT_GLOSSARY) >= 15
    for term, definition in DEFAULT_GLOSSARY.items():
        assert validate_definition(definition) == definition
        assert "\n" not in definition and len(definition) <= 240


def test_lookup_and_aliases():
    assert lookup("pass@k")["term"] == "pass@k"
    assert lookup("pass at k")["term"] == "pass@k"
    assert lookup("LLM AS JUDGE")["term"] == "LLM-as-judge"
    assert lookup("rag")["term"] == "RAG"
    assert lookup("unknown term") is None
    assert lookup("") is None and lookup(42) is None
    custom = {"Widget": "A small test widget."}
    assert lookup("widget", glossary=custom)["definition"] == "A small test widget."
    assert lookup("BLEU", glossary=custom) is None


def test_definition_validation():
    for bad in ("", "two\nlines", "x" * 241, "has <b>tag</b>", "GlassThorn term", 42):
        with pytest.raises(GlossaryError):
            validate_definition(bad)
    assert validate_definition("  ok definition  ") == "ok definition"


def test_build_glossary_map_duplicates_and_shapes():
    assert build_glossary_map([{"term": "A", "definition": "d"}]) == {"A": "d"}
    with pytest.raises(GlossaryError):
        build_glossary_map({"A": "one", "a": "two"})
    with pytest.raises(GlossaryError):
        build_glossary_map([{"term": "A"}])
    with pytest.raises(GlossaryError):
        build_glossary_map("nope")


def test_render_chip_escaped_and_unknown():
    out = render_chip("BLEU")
    assert '<button type="button" class="glossary-chip" data-term="BLEU"' in out
    assert 'aria-label="BLEU: ' in out and "An automatic score" in out
    assert render_chip("not a term") == "not a term"
    assert render_chip('a <b> & "c"') == "a &lt;b&gt; &amp; &quot;c&quot;"
    assert build_chip("nope") is None
    assert build_chip("BLEU")["aria_label"].startswith("BLEU: ")


def test_annotate_text_first_occurrence_only():
    out = annotate_text("BLEU scores measure text. BLEU again, and <script> tags.")
    assert out.count('class="glossary-chip"') == 1
    assert "BLEU scores" not in out  # first occurrence became the chip
    assert "&lt;script&gt;" in out
    out = annotate_text("pass@k and pass@k", max_chips=0)
    assert 'class="glossary-chip"' not in out
    out = annotate_text("token counts and latency matter", max_chips=1)
    assert out.count('class="glossary-chip"') == 1
    with pytest.raises(GlossaryError):
        annotate_text(42)
    with pytest.raises(GlossaryError):
        annotate_text("x", max_chips=-1)
