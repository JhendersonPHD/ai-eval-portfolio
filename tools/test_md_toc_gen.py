import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from md_toc_gen import extract_headings, github_slug, main, render_toc  # noqa: E402

DOC = """# Title

## Getting Started!

### Install & Setup

## Getting Started!

```md
## Fake Heading
```

## API: Reference (v2)
"""


def test_github_slug_rules():
    seen = {}
    assert github_slug("Hello, World!", seen) == "hello-world"
    assert github_slug("Hello, World!", seen) == "hello-world-1"
    assert github_slug("C++ & Rust: A Guide", seen) == "c-rust-a-guide"
    assert github_slug("snake_case stays", seen) == "snake_case-stays"


def test_extract_skips_fences_and_h1():
    headings = extract_headings(DOC)
    assert [(h["text"], h["slug"]) for h in headings] == [
        ("Getting Started!", "getting-started"),
        ("Install & Setup", "install-setup"),
        ("Getting Started!", "getting-started-1"),
        ("API: Reference (v2)", "api-reference-v2"),
    ]


def test_render_toc_indentation():
    toc = render_toc(extract_headings(DOC))
    assert "- [Getting Started!](#getting-started)" in toc
    assert "  - [Install & Setup](#install-setup)" in toc


def test_check_and_write_drift(tmp_path):
    doc = tmp_path / "d.md"
    doc.write_text("## Alpha\n\n<!-- TOC -->\n- [Stale](#stale)\n<!-- /TOC -->\n")
    assert main([str(doc), "--check"]) == 1
    assert main([str(doc), "--write"]) == 0
    assert "- [Alpha](#alpha)" in doc.read_text()
    assert main([str(doc), "--check"]) == 0
    assert main([str(doc), "--check", "--min-level", "1"]) == 0  # H1 absent anyway


def test_no_block_and_missing_file(tmp_path, capsys):
    doc = tmp_path / "d.md"
    doc.write_text("## Alpha\n")
    assert main([str(doc)]) == 0
    assert "- [Alpha](#alpha)" in capsys.readouterr().out
    assert main([str(doc), "--check"]) == 2
    assert main([str(tmp_path / "nope.md")]) == 2
