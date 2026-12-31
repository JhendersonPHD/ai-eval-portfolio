import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from glossary_check import (  # noqa: E402
    check_files,
    check_text,
    collect_files,
    defined_acronyms,
    extract_acronyms,
    load_known,
    main,
)

DEFINED = """\
Retrieval-Augmented Generation (RAG) improves grounding. We also use
<abbr title="Time To First Token">TTFT</abbr> budgets. See `JSONL` files
and https://example.com/HTTP for details.
"""


def test_expansion_first_and_abbr_define_acronyms():
    assert defined_acronyms(DEFINED) == {"RAG", "TTFT"}


def test_known_and_defined_acronyms_not_flagged():
    assert check_text(DEFINED) == []


def test_undefined_acronym_first_line_and_count():
    text = "Intro.\n\nWe measured ZORP twice and ZORP again.\n"
    assert check_text(text) == [{"acronym": "ZORP", "line": 3, "count": 2}]


def test_code_urls_and_link_targets_stripped():
    text = ("```\nZORP in fence\n```\nInline `ZORP` and "
            "[text](https://x.test/ZORP) only.\n")
    assert extract_acronyms(text) == []


def test_acronym_first_expansion_counts():
    assert defined_acronyms("ZORP (zero-order retrieval pipeline) is new.") == {"ZORP"}
    # Single-word parenthetical is not an expansion.
    assert defined_acronyms("ZORP (v2) is new.") == set()


def test_min_length_filters_two_letter_tokens():
    text = "AB and ABC appear.\n"
    assert [t for t, _ in extract_acronyms(text, min_length=3)] == ["ABC"]
    assert [t for t, _ in extract_acronyms(text, min_length=2)] == ["AB", "ABC"]


def test_allow_and_known_file(tmp_path):
    known = tmp_path / "known.json"
    known.write_text(json.dumps({"terms": [{"term": "ZORP"}, "QWIK"]}))
    assert load_known(known) == {"ZORP", "QWIK"}
    assert check_text("ZORP and QWIK here.", known=load_known(known)) == []
    assert check_text("ZORP here.", known={"ZORP"}) == []


def test_check_files_and_collect_files(tmp_path):
    (tmp_path / "a.md").write_text("ZORP appears.\n")
    (tmp_path / "b.md").write_text("All known: LLM.\n")
    assert collect_files([str(tmp_path)]) == [tmp_path / "a.md", tmp_path / "b.md"]
    rows = check_files(collect_files([str(tmp_path)]))
    assert rows == [{"file": str(tmp_path / "a.md"), "acronym": "ZORP",
                     "line": 1, "count": 1}]


def test_cli_exit_codes_and_json(tmp_path, capsys):
    bad = tmp_path / "bad.md"
    bad.write_text("ZORP appears.\n")
    assert main([str(bad)]) == 1
    assert "ZORP" in capsys.readouterr().out
    assert main([str(bad), "--allow", "ZORP"]) == 0
    capsys.readouterr()
    assert main([str(bad), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)[0]["acronym"] == "ZORP"
    assert main([str(tmp_path / "missing.md")]) == 2
