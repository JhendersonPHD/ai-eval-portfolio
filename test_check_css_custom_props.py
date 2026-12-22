"""W176 pins for scripts/check_css_custom_props.py — tmp_path fixtures only."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "scripts"))

import check_css_custom_props as m  # noqa: E402


def _site(tmp_path: Path, css: dict[str, str], html: dict[str, str] | None = None) -> Path:
    root = tmp_path / "site"
    root.mkdir()
    for name, text in css.items():
        (root / name).write_text(text, encoding="utf-8")
    for name, text in (html or {}).items():
        (root / name).write_text(text, encoding="utf-8")
    return root


def _audit(root: Path) -> dict:
    return m.audit(root)


def _rc(root: Path, **kw) -> int:
    argv = ["--root", str(root), "--quiet"]
    if kw.get("json"):
        argv += ["--json", str(kw["json"])]
    return m.main(argv)


# --- laws -----------------------------------------------------------------

def test_declared_and_referenced_is_clean(tmp_path):
    root = _site(tmp_path, {"style.css": ":root{--fg:#111}\nbody{color:var(--fg)}\n"})
    r = _audit(root)
    assert r["findings"] == [] and r["advisories"] == []
    assert r["distinct_declared"] == 1 and r["var_refs_total"] == 1
    assert _rc(root) == 0


def test_unused_declaration_flags_u1_with_lines(tmp_path):
    root = _site(
        tmp_path,
        {"style.css": ":root{\n  --fg:#111;\n  --dead:2px;\n}\nbody{color:var(--fg)}\n"},
    )
    r = _audit(root)
    assert [f["name"] for f in r["findings"]] == ["--dead"]
    f = r["findings"][0]
    assert f["declared_in"] == {"style.css": [3]} and f["ref_count"] == 0
    assert r["by_law"] == {"U1": 1}
    assert _rc(root) == 2


def test_var_with_fallback_counts_as_reference(tmp_path):
    root = _site(tmp_path, {"style.css": ":root{--pad:4px}\n.a{padding:var(--pad, 8px)}\n"})
    assert _audit(root)["findings"] == []


def test_whitespace_inside_var_counts(tmp_path):
    root = _site(tmp_path, {"style.css": ":root{--x:1px}\n.a{top:var( --x , 0 )}\n"})
    assert _audit(root)["findings"] == []


def test_commented_declaration_is_not_a_declaration(tmp_path):
    root = _site(
        tmp_path,
        {"style.css": ":root{--fg:#111}\n/* --ghost:1px;\n   more */\n.a{color:var(--fg)}\n"},
    )
    r = _audit(root)
    assert r["distinct_declared"] == 1
    assert r["findings"] == []  # --ghost lives only in a comment


def test_commented_reference_is_not_a_reference(tmp_path):
    root = _site(
        tmp_path,
        {"style.css": ":root{--x:1px}\n.a{top:calc(var(--x))}\n/* .b{margin:var(--x)} */\n"},
    )
    r = _audit(root)
    assert r["var_refs_total"] == 1
    assert r["findings"] == []


def test_html_style_attribute_reference_counts(tmp_path):
    root = _site(
        tmp_path,
        {"style.css": ":root{--accent:red}\n"},
        {"index.html": '<p style="color:var(--accent)">x</p>'},
    )
    assert _audit(root)["findings"] == []


def test_html_style_block_declaration_is_in_scope(tmp_path):
    root = _site(
        tmp_path,
        {"style.css": ":root{--fg:#111}\nbody{color:var(--fg)}\n"},
        {
            "page.html": (
                "<html><head><style>\n:root{--page-dead:1px}\n</style></head>"
                "<body><p>x</p></body></html>"
            )
        },
    )
    r = _audit(root)
    assert [f["name"] for f in r["findings"]] == ["--page-dead"]
    assert r["findings"][0]["declared_in"] == {"page.html (html <style>)": [2]}


def test_case_sensitive_var_does_not_satisfy(tmp_path):
    root = _site(tmp_path, {"style.css": ":root{--fg:#111}\nbody{color:var(--FG)}\n"})
    r = _audit(root)
    assert [f["name"] for f in r["findings"]] == ["--fg"]


def test_reference_from_token_value_credits_target_only(tmp_path):
    root = _site(
        tmp_path,
        {"style.css": ":root{--a:0 0 var(--b);\n--b:0 0 1px red}\n.x{box-shadow:var(--a)}\n"},
    )
    assert _audit(root)["findings"] == []  # --b credited from --a's value; --a used
    root2 = tmp_path / "s2"
    root2.mkdir()
    (root2 / "style.css").write_text(":root{--a:0 0 var(--b);\n--b:0 0 1px red}\n", encoding="utf-8")
    r2 = _audit(root2)
    assert [f["name"] for f in r2["findings"]] == ["--a"]


def test_cross_file_duplicate_is_advisory_a1(tmp_path):
    root = _site(
        tmp_path,
        {
            "style.css": ":root{--brand:red}\n.a{color:var(--brand)}\n",
            "landing.css": ":root{--brand:blue}\n",
        },
    )
    r = _audit(root)
    assert r["findings"] == []
    assert r["advisories"] == [{"name": "--brand", "css_files": ["landing.css", "style.css"]}]
    assert _rc(root) == 0  # advisory does not drive rc


def test_same_file_theme_blocks_are_not_advisory(tmp_path):
    root = _site(
        tmp_path,
        {
            "style.css": (
                ":root{--fg:#111}\n@media (prefers-color-scheme:dark){:root{--fg:#eee}}\n"
                "@media print{:root{--fg:#000}}\nbody{color:var(--fg)}\n"
            )
        },
    )
    r = _audit(root)
    assert r["advisories"] == [] and r["findings"] == []


def test_subtree_css_files_are_scanned(tmp_path):
    root = _site(tmp_path, {"style.css": ":root{--fg:#111}\nbody{color:var(--fg)}\n"})
    sub = root / "sub"
    sub.mkdir()
    (sub / "deep.css").write_text(":root{--deep-dead:1px}\n", encoding="utf-8")
    r = _audit(root)
    assert [f["name"] for f in r["findings"]] == ["--deep-dead"]


# --- CLI surface ----------------------------------------------------------

def test_bad_root_rc1(tmp_path):
    assert m.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 1


def test_json_and_md_written_and_deterministic(tmp_path):
    root = _site(tmp_path, {"style.css": ":root{--dead:1px}\n.x{color:red}\n"})
    j1, j2 = tmp_path / "a.json", tmp_path / "b.json"
    md = tmp_path / "a.md"
    assert _rc(root, json=j1) == 2
    assert m.main(["--root", str(root), "--json", str(j2), "--md", str(md), "--quiet"]) == 2
    assert j1.read_bytes() == j2.read_bytes()
    report = json.loads(j1.read_text())
    assert report["schema"] == "l3-portfolio/css-custom-props/v1"
    assert report["css_files"] == ["style.css"] and report["by_law"] == {"U1": 1}
    text = md.read_text()
    assert "--dead" in text and "U1 custom_prop_unused" in text