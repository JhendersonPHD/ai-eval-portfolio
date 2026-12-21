#!/usr/bin/env python3
"""Behavior tests for scripts/check_md_code_blocks.py (wave 290).

tmp_path fixture-driven behavior tests of the fenced-block contract:
python (ast.parse) and json (json.loads) classes only; info-token
variants; line-accurate violations; unclosed fences; single-level fence
law; tilde fences are plain text; scoped --include/--exclude mode; rc
contract; --json payload; deterministic sort; hidden/non-md exclusion;
read-only pin. Importlib unique-spec convention per
test_validate_eval_runs.py; no sys.path binding. NO live-census pin —
the live corpus is verified via the CLI (anti-busywork gate).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_md_code_blocks_wave290",
    HERE / "scripts" / "check_md_code_blocks.py",
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

scan = mod.scan
main = mod.main
scan_text = mod.scan_text


def mk(root: Path, rel: str, text: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


CLEAN_MD = (
    "# Demo\n\n"
    "```python\n"
    "def f():\n"
    "    return 1\n"
    "```\n\n"
    "```json\n"
    '{"a": [1, 2], "b": null}\n'
    "```\n"
)


def test_clean_python_and_json_blocks(tmp_path):
    root = tmp_path / "site"
    mk(root, "README.md", CLEAN_MD)
    r = scan(root)
    assert r["files"] == 1
    assert r["blocks"] == 2 and r["checked"] == 2
    assert r["violations"] == [] and r["by_kind"] == {}


def test_python_syntax_error(tmp_path):
    root = tmp_path / "site"
    mk(root, "README.md", "# x\n\ntext\n\n```python\n" "def f(:\n" "```\n")
    vs = scan(root)["violations"]
    assert len(vs) == 1
    assert vs[0]["kind"] == "python_error"
    assert vs[0]["line"] == 5  # opening-fence line, 1-based
    assert vs[0]["file"] == "README.md" and vs[0]["detail"]


def test_json_parse_error(tmp_path):
    root = tmp_path / "site"
    mk(root, "README.md", "```json\n" '{"a": }\n' "```\n")
    vs = scan(root)["violations"]
    assert [v["kind"] for v in vs] == ["json_error"]
    assert vs[0]["line"] == 1 and vs[0]["detail"]


@pytest.mark.parametrize("token", ["python", "py", "python3", "py3"])
def test_python_info_token_variants_checked(tmp_path, token):
    root = tmp_path / "site"
    mk(root, "a.md", f"```{token}\n" "def f(:\n" "```\n")
    assert [v["kind"] for v in scan(root)["violations"]] == ["python_error"]


def test_python_info_token_with_attributes(tmp_path):
    root = tmp_path / "site"
    mk(root, "a.md", '```python title="demo.py"\n' "def f(:\n" "```\n")
    assert [v["kind"] for v in scan(root)["violations"]] == ["python_error"]


def test_other_langs_and_bare_fences_skipped(tmp_path):
    root = tmp_path / "site"
    mk(root, "a.md", "```bash\n" "def f(:\n" "```\n\n" "```\n" "{{{ not json\n" "```\n")
    r = scan(root)
    assert r["violations"] == []
    assert r["blocks"] == 2 and r["checked"] == 0
    assert r["by_lang"] == {"bash": 1, "": 1}


def test_empty_python_block_parses(tmp_path):
    root = tmp_path / "site"
    mk(root, "a.md", "```python\n```\n")
    assert scan(root)["violations"] == []


def test_multi_block_line_accuracy(tmp_path):
    root = tmp_path / "site"
    mk(
        root,
        "a.md",
        "# t\n\n```python\ndef f(:\n```\n\nmid\n\n```json\n"
        '{"x": }\n```\n',
    )
    got = [(v["kind"], v["line"]) for v in scan(root)["violations"]]
    assert got == [("python_error", 3), ("json_error", 9)]


def test_unclosed_fence(tmp_path):
    root = tmp_path / "site"
    mk(root, "a.md", "```python\ndef f(:\n")
    vs = scan(root)["violations"]
    kinds = sorted(v["kind"] for v in vs)
    assert kinds == ["python_error", "unclosed_fence"]  # body checked AND unclosed
    unc = [v for v in vs if v["kind"] == "unclosed_fence"][0]
    assert unc["line"] == 1 and "python" in unc["detail"]


def test_single_level_fence_law(tmp_path):
    # a ```bash line INSIDE an open block is content, not a new fence
    root = tmp_path / "site"
    mk(
        root,
        "a.md",
        "```bash\n"
        "echo hi\n"
        "```python\n"          # content (open block has info)
        "```\n",
    )
    r = scan(root)
    assert r["blocks"] == 1 and r["checked"] == 0 and r["violations"] == []


def test_two_tick_fence_line_is_content(tmp_path):
    # a `` line never opens or closes (needs 3+ backticks) → fence stays open
    root = tmp_path / "site"
    mk(root, "a.md", "````python\n" "def f(:\n" "``\n")
    vs = scan(root)["violations"]
    assert sorted(v["kind"] for v in vs) == ["python_error", "unclosed_fence"]


def test_tilde_fences_are_plain_text(tmp_path):
    root = tmp_path / "site"
    mk(root, "a.md", "~~~python\ndef f(:\n~~~\n")
    r = scan(root)
    assert r["files"] == 1 and r["blocks"] == 0 and r["violations"] == []


def test_include_exclude_filters(tmp_path):
    root = tmp_path / "site"
    mk(root, "docs/bad.md", "```python\n" "def f(:\n" "```\n")
    mk(root, "keep/bad.md", "```python\n" "def f(:\n" "```\n")
    r = scan(root, includes=["keep/*.md"])
    assert r["files"] == 1
    assert r["violations"][0]["file"] == "keep/bad.md"
    assert r["includes"] == ["keep/*.md"] and r["excludes"] == []
    r2 = scan(root, includes=["*.md"], excludes=["keep/*"])
    assert r2["files"] == 1 and r2["excludes"] == ["keep/*"]


def test_rc_contract(tmp_path):
    root = tmp_path / "site"
    mk(root, "a.md", CLEAN_MD)
    assert main(["--root", str(root)]) == 0
    mk(root, "b.md", "```json\n" '{"a": }\n' "```\n")
    assert main(["--root", str(root)]) == 2
    assert main(["--root", str(tmp_path / "nope")]) == 1


def test_json_payload(capsys, tmp_path):
    root = tmp_path / "site"
    mk(root, "a.md", "```python\n" "def f(:\n" "```\n")
    main(["--root", str(root), "--json", "--include", "a.md"])
    d = json.loads(capsys.readouterr().out)
    assert d["includes"] == ["a.md"] and d["excludes"] == []
    assert d["files"] == 1 and d["blocks"] == 1 and d["checked"] == 1
    assert d["by_lang"] == {"python": 1}
    assert d["by_kind"] == {"python_error": 1}
    v = d["violations"][0]
    assert v["file"] == "a.md" and v["line"] == 1 and v["kind"] == "python_error"


def test_deterministic_sort(tmp_path):
    root = tmp_path / "site"
    for name in ("z.md", "a.md"):
        mk(root, name, "```json\n" '{"a": }\n' "```\n")
    r1 = scan(root)
    r2 = scan(root)
    assert r1 == r2
    assert [(v["file"], v["line"], v["kind"]) for v in r1["violations"]] == [
        ("a.md", 1, "json_error"),
        ("z.md", 1, "json_error"),
    ]


def test_hidden_and_non_md_ignored(tmp_path):
    root = tmp_path / "site"
    mk(root, ".hidden/a.md", "```python\n" "def f(:\n" "```\n")
    mk(root, "node_modules/a.md", "```python\n" "def f(:\n" "```\n")
    mk(root, "page.txt", "```python\n" "def f(:\n" "```\n")
    mk(root, "a.md", CLEAN_MD)
    r = scan(root)
    assert r["files"] == 1 and r["violations"] == []


def test_readonly_mtime(tmp_path):
    root = tmp_path / "site"
    p = mk(root, "a.md", "```python\n" "def f(:\n" "```\n")
    before = p.stat().st_mtime_ns
    scan(root)
    assert p.stat().st_mtime_ns == before


def test_scan_text_api():
    vs, bl = scan_text("```json\n" '{"a": }\n' "```\n", "x.md")
    assert [v["kind"] for v in vs] == ["json_error"] and vs[0]["file"] == "x.md"
    assert bl == {"json": 1}
