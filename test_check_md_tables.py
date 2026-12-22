"""Wave-295 pins: scripts/check_md_tables.py — Markdown pipe-table
column-count & header linter (GFM / cmark-gfm table extension laws).

Behavior under test (each item is a behavior, not an implementation echo):
  * clean tables pass — including the README's empty-header ``| | |`` trap,
    pipe-less tables, alignment colons, one-side edge pipes;
  * even-backslash law: ``\\|`` is a separator, ``\\|`` (odd) is cell content;
  * column_mismatch on short/long body rows (line = offending row);
  * delimiter_mismatch on count mismatch and pipe-less ``---`` under a
    multi-column header;
  * header without delimiter = paragraph (no violation);
  * fenced tables ignored; fence toggles end tables;
  * table ends at blank/non-pipe line; two tables scored independently;
  * read_error, include/exclude + payload echo, rc laws 0/2/1,
    --json keys, deterministic sorted violations, hidden-dir skip,
    importable split_cells/is_delimiter_row/scan_text API.

Run: /usr/bin/python3 -m pytest test_check_md_tables.py -q
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent
_mod_path = ROOT / "scripts" / "check_md_tables.py"
_spec = importlib.util.spec_from_file_location("check_md_tables", _mod_path)
mt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mt)


def _doc(tmp_path: Path, text: str, name: str = "doc.md") -> Path:
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    (root / name).write_text(text, encoding="utf-8")
    return root


def _scan(root: Path, **kw):
    return mt.scan(root, kw.get("includes"), kw.get("excludes"))


def _kinds(res):
    return sorted(v["kind"] for v in res["violations"])


CLEAN = """# Title

| | |
|---|---|
| **Live site** | <https://example.com/> |
| **Proof** | [`site/x.html`](site/x.html) |

Text after.
"""


# ---- happy path ----------------------------------------------------------

def test_clean_table_with_empty_header_passes(tmp_path):
    res = _scan(_doc(tmp_path, CLEAN))
    assert res["violations"] == []
    assert res["tables"] == 1
    assert res["rows"] == 2


def test_pipeless_table_passes(tmp_path):
    res = _scan(_doc(tmp_path, "a | b\n--- | ---\n1 | 2\n"))
    assert res["violations"] == []
    assert res["tables"] == 1


def test_alignment_colons_pass(tmp_path):
    res = _scan(_doc(tmp_path, "| l | c | r |\n|:---|:--:|---:|\n| a | b | c |\n"))
    assert res["violations"] == []


def test_one_side_edge_pipes_pass(tmp_path):
    res = _scan(_doc(tmp_path, "| a | b\n|---|---|\na | b |\n| x | y |\n"))
    assert res["violations"] == []
    assert res["rows"] == 2


# ---- split_cells laws ----------------------------------------------------

def test_escaped_pipe_does_not_split():
    assert mt.split_cells(r"| a \| b | c |") == ["a | b", "c"]


def test_even_backslash_pipe_is_separator():
    assert mt.split_cells(r"a \\| b") == ["a \\", "b"]


def test_trailing_escaped_pipe_is_cell_content():
    assert mt.split_cells(r"| a \|") == ["a |"]


def test_no_pipe_returns_none():
    assert mt.split_cells("plain text") is None


def test_is_delimiter_row():
    assert mt.is_delimiter_row("|---|:--:|")
    assert not mt.is_delimiter_row("| a | b |")
    assert not mt.is_delimiter_row("no pipes ---")


# ---- column mismatch -----------------------------------------------------

def test_short_body_row_is_column_mismatch(tmp_path):
    res = _scan(_doc(tmp_path, "| a | b | c |\n|---|---|---|\n| x | y |\n"))
    v = next(v for v in res["violations"] if v["kind"] == "column_mismatch")
    assert v["line"] == 3  # the offending row
    assert "2 cells" in v["detail"] and "3" in v["detail"]


def test_long_body_row_is_column_mismatch(tmp_path):
    res = _scan(_doc(tmp_path, "| a | b |\n|---|---|\n| x | y | z |\n"))
    assert "column_mismatch" in _kinds(res)


def test_two_tables_scored_independently(tmp_path):
    res = _scan(_doc(tmp_path,
                     "| a | b |\n|---|---|\n| 1 | 2 |\n\n"
                     "| c | d |\n|---|---|\n| 3 |\n"))
    assert res["tables"] == 2
    assert res["rows"] == 2
    assert len(res["violations"]) == 1


def test_blank_line_ends_table(tmp_path):
    res = _scan(_doc(tmp_path, "| a | b |\n|---|---|\n| 1 | 2 |\n\n| orphan |\n"))
    # the orphan pipe row is NOT part of the table -> no violation
    assert res["violations"] == []
    assert res["tables"] == 1


# ---- delimiter laws ------------------------------------------------------

def test_delimiter_count_mismatch(tmp_path):
    res = _scan(_doc(tmp_path, "| a | b | c |\n|---|---|\n| 1 | 2 | 3 |\n"))
    kinds = _kinds(res)
    assert "delimiter_mismatch" in kinds
    dm = next(v for v in res["violations"] if v["kind"] == "delimiter_mismatch")
    assert dm["line"] == 2


def test_pipeless_dashes_under_multi_column_header(tmp_path):
    res = _scan(_doc(tmp_path, "| a | b |\n---\n"))
    assert "delimiter_mismatch" in _kinds(res)


def test_header_without_delimiter_is_paragraph(tmp_path):
    res = _scan(_doc(tmp_path, "| a | b |\nsome text\n| x |\n"))
    assert res["violations"] == []
    assert res["tables"] == 0


# ---- fences --------------------------------------------------------------

def test_fenced_table_ignored(tmp_path):
    res = _scan(_doc(tmp_path, "```markdown\n| a | b |\n|---|\n| 1 |\n```\n"))
    assert res["violations"] == []
    assert res["tables"] == 0


def test_fence_toggles_end_table(tmp_path):
    text = ("| a | b |\n|---|---|\n```\n| 1 |\n```\n| x | y |\n")
    res = _scan(_doc(tmp_path, text))
    assert res["tables"] == 1
    assert res["rows"] == 0  # fence right after delimiter ends the table


# ---- CLI plumbing --------------------------------------------------------

def test_read_error(tmp_path):
    root = _doc(tmp_path, CLEAN)
    (root / "doc.md").chmod(0o000)
    res = _scan(root)
    assert "read_error" in _kinds(res)
    (root / "doc.md").chmod(0o644)


def test_include_exclude_and_echo(tmp_path):
    root = _doc(tmp_path, CLEAN, "a.md")
    (root / "b.md").write_text("| a |\n|---|\n| 1 | 2 |\n", encoding="utf-8")
    res = _scan(root, includes=["a.md"])
    assert res["files"] == 1
    assert res["includes"] == ["a.md"]
    res2 = _scan(root, excludes=["a.md"])
    assert res2["files"] == 1
    assert res2["excludes"] == ["a.md"]


def test_hidden_dir_skipped(tmp_path):
    root = _doc(tmp_path, CLEAN)
    hid = root / ".git"
    hid.mkdir()
    (hid / "x.md").write_text("| a |\n|---|\n", encoding="utf-8")
    res = _scan(root)
    assert res["files"] == 1


def test_rc_laws(tmp_path):
    root = _doc(tmp_path, CLEAN)
    assert mt.main(["--root", str(root)]) == 0
    (root / "doc.md").write_text("| a | b |\n|---|\n", encoding="utf-8")
    assert mt.main(["--root", str(root)]) == 2
    assert mt.main(["--root", str(root / "nope")]) == 1


def test_cli_json_flag(tmp_path, capsys):
    root = _doc(tmp_path, CLEAN)
    rc = mt.main(["--root", str(root), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert rc == 0
    assert set(payload) == {"root", "includes", "excludes", "files",
                            "tables", "rows", "violations", "by_kind"}


def test_violations_sorted_deterministically(tmp_path):
    root = _doc(tmp_path, "| a | b |\n|---|---|\n| 1 |\n| 2 | 3 | 4 |\n")
    a = _scan(root)["violations"]
    b = _scan(root)["violations"]
    assert a == b
    assert a == sorted(a, key=lambda v: (v["file"], v["line"], v["kind"]))
    assert len(a) == 2


def test_scan_text_importable_api():
    vs, t, r = mt.scan_text(CLEAN, "x.md")
    assert vs == [] and t == 1 and r == 2
