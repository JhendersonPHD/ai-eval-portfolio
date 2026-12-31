import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from frontmatter_lint import check_fields, check_text, main, parse_frontmatter  # noqa: E402

GOOD = """---
title: Eval Range Sparkline
date: 2026-12-31
summary: Accessible min/median/max range-band SVG sparkline for eval latency.
tags: [svg, latency, a11y]
---
# Body
"""


def test_good_document_clean_and_parses():
    fields, body = parse_frontmatter(GOOD)
    assert fields["title"] == "Eval Range Sparkline"
    assert fields["tags"] == ["svg", "latency", "a11y"]
    assert body.startswith("# Body")
    assert check_text(GOOD) == []


def test_block_list_and_quoted_scalars():
    text = ('---\ntitle: "Quoted: Title"\ndate: 2026-01-15\n'
            'summary: A sufficiently long summary for this document.\n'
            'tags:\n  - eval\n  - svg\n---\nbody')
    fields, _ = parse_frontmatter(text)
    assert fields["title"] == "Quoted: Title"
    assert fields["tags"] == ["eval", "svg"]
    assert check_text(text) == []


def test_missing_fences_and_duplicate_key():
    assert check_text("# no fence\n") == ["missing opening --- fence"]
    assert check_text("---\ntitle: X\n") == ["missing closing --- fence"]
    assert check_text("---\ntitle: A\ntitle: B\n---\n")[0].startswith("line 3: duplicate key")


def test_field_rules():
    base = {"title": "T", "date": "2026-12-31",
            "summary": "A sufficiently long summary here.", "tags": ["a"]}
    assert check_fields(base) == []
    assert "missing required field 'tags'" in check_fields({k: v for k, v in base.items() if k != "tags"})
    assert any("placeholder" in i for i in check_fields({**base, "title": "TODO"}))
    assert any("YYYY-MM-DD" in i for i in check_fields({**base, "date": "31/12/2026"}))
    assert any("calendar" in i for i in check_fields({**base, "date": "2026-02-30"}))
    assert any("future" in i for i in check_fields({**base, "date": "2999-01-01"}))
    assert check_fields({**base, "date": "2999-01-01"}, allow_future_date=True) == []
    assert any("too short" in i for i in check_fields({**base, "summary": "short"}))
    assert any("unique" in i for i in check_fields({**base, "tags": ["Eval", "eval"]}))
    assert any("non-empty" in i for i in check_fields({**base, "tags": []}))
    assert check_fields({**base, "tags": "eval, svg"}) == []  # comma-separated scalar


def test_main_file_dir_and_json(tmp_path, capsys):
    good = tmp_path / "good.md"
    good.write_text(GOOD)
    bad = tmp_path / "bad.md"
    bad.write_text("# no frontmatter\n")
    assert main([str(good)]) == 0
    assert main([str(bad)]) == 1
    assert "missing opening" in capsys.readouterr().out
    assert main([str(tmp_path), "--json"]) == 1
    report = json.loads(capsys.readouterr().out)
    assert {r["path"].endswith("bad.md") for r in report} == {True, False}
    assert main([str(tmp_path / "missing.md")]) == 2
