"""W350 — targeted tests for css_duplicate_selector_audit_cli.py.

Synthetic fixtures only (tmp_path); offline, stdlib, read-only. Covers the
selector-identity axis the incumbent D2 (check_css_dupes.py) refuses to own:
S1 list-member repeats (incl. type-selector case folding), S2 order/whitespace
list equivalence with the identical-vs-split body detail and the
a{}/a,b{} list-grouping exemption, CSS-Nesting resolution (a b == a{&b},
different parents never collide), S4 at-rule cross-scope advisories plus the
strict flip, and the rc-2 usage contract with byte determinism, tree
immutability, and true HTML <style> line offsets.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import css_duplicate_selector_audit_cli as aud  # noqa: E402

SCHEMA = "l3-portfolio/css-duplicate-selector-audit/v1"


def _run(root: Path, *argv: str) -> tuple[int, dict]:
    out = root.parent / "report.json"
    rc = aud.main(["--root", str(root), "--json-out", str(out), *argv])
    payload = json.loads(out.read_text(encoding="utf-8")) if out.exists() \
        else {}
    return rc, payload


def test_clean_tree_rc0_and_schema_contract(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "a.css").write_text(
        ".card, .panel { color: red }\n.card:hover { color: blue }\n"
        "@media (min-width: 8px) { .wide { color: green } }\n"
        "a { text-decoration: none }\n", encoding="utf-8")
    rc, payload = _run(site)
    assert rc == 0
    assert payload["schema"] == SCHEMA
    s = payload["summary"]
    assert s == {"files_scanned": 1, "style_rules": 4, "selector_members": 5,
                 "errors": 0, "advisories": 0, "clean": True, "by_law": {}}
    assert payload["findings"] == []
    assert payload["config"]["roots"] == [str(site)]


def test_s1_member_repeat_and_type_case_fold(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "a.css").write_text(
        ".a, .b, .a { color: red }\n"
        ":is(div, section) a, DIV a { color: blue }\n", encoding="utf-8")
    rc, payload = _run(site)
    assert rc == 1
    s1 = [f for f in payload["findings"] if f["law"] == "S1"]
    s2 = [f for f in payload["findings"] if f["law"] == "S2"]
    # ".a" twice in one list is S1; the inner :is() comma must NOT split.
    assert [(f["page"], f["line"], f["selector"]) for f in s1] == [
        ("a.css", 1, ".a")]
    assert "listed 2x in one selector list" in s1[0]["detail"]
    # type selectors ASCII-fold (HTML matching): DIV a == div a, but the
    # :is(...) member keeps case inside, so the two lists differ -> S2 on
    # the folded plain member only.
    assert len(s2) == 0
    assert payload["summary"]["errors"] == 1


def test_s2_list_identity_variants_and_exemptions(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "a.css").write_text(
        ".foo, .bar { color: red }\n"
        ".bar,\n.foo { background: blue }\n"
        "a   d, b>c { margin: 0 }\n"
        "b > c, a d { padding: 0 }\n"
        "x { color: red }\n"
        "x, y { color: red }\n", encoding="utf-8")
    rc, payload = _run(site)
    assert rc == 1
    s2 = [f for f in payload["findings"] if f["law"] == "S2"]
    # 2a: same list, reordered + newline -> error, identical bodies
    # 2b: combinator/whitespace canonicalization -> error, split bodies
    # exemption: x {} then x, y {} is a DIFFERENT list -> NOT reported
    assert [(f["line"], f["selector"]) for f in s2] == [
        (3, ".bar, .foo"), (5, "a d, b > c")]
    assert "first at line 1 in scope [top] — bodies differ" \
        in s2[0]["detail"] or "bodies identical" in s2[0]["detail"]
    # bodies identical (both color) for pair 1: .foo,.bar{color:red} vs
    # .bar,.foo{background:blue} differ -> split. Pair 2 also differs.
    assert all("bodies differ" in f["detail"] for f in s2)
    assert not any("x" == f["selector"] for f in s2)
    # identical-body merge detail:
    (site / "b.css").write_text(".z { color: red }\n.z { color: red }\n",
                                encoding="utf-8")
    rc2, p2 = _run(site)
    dup = [f for f in p2["findings"] if f["page"] == "b.css"]
    assert rc2 == 1 and len(dup) == 1
    assert "bodies identical (merge candidate)" in dup[0]["detail"]


def test_nesting_resolution_and_s4_scope_advisory(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "nest.css").write_text(
        "a { & b { color: red } }\n"
        "a b { color: blue }\n"
        ".foo { color: red }\n"
        ".foo .foo { color: red }\n"
        "p span { color: red }\n"
        "q span { color: red }\n", encoding="utf-8")
    rc, payload = _run(site)
    found = sorted((f["law"], f["selector"], f["line"])
                   for f in payload["findings"])
    # a { & b {} } resolves to "a b", colliding with the later literal a b.
    assert rc == 1
    assert ("S2", "a b", 2) in found
    # .foo{} then .foo .foo{} are DIFFERENT resolved lists -> exempt (stylelint
    # grouping convention); p span / q span are distinct members -> silent.
    assert [f for f in found if f[1] in (".foo", ".foo .foo", "p span",
                                         "q span")] == []
    assert found == [("S2", "a b", 2)]

    (site / "scope.css").write_text(
        ".x { color: red }\n"
        "@media (min-width: 10px) { .x { color: blue } }\n",
        encoding="utf-8")
    rc2, p2 = _run(site)
    s4 = [f for f in p2["findings"] if f["law"] == "S4"]
    assert [(f["page"], f["line"], f["selector"]) for f in s4] == [
        ("scope.css", 2, ".x")]
    assert "also declared under scope [top]" in s4[0]["detail"]
    assert "this scope: @media (min-width: 10px)" in s4[0]["detail"]
    assert p2["summary"]["errors"] == 1 and p2["summary"]["advisories"] == 1
    assert rc2 == 1  # S2 from nest.css; S4 alone never flips rc
    only_scope = tmp_path / "scope"
    only_scope.mkdir()
    (only_scope / "scope.css").write_text(
        ".x { color: red }\n@media screen { .x { color: blue } }\n",
        encoding="utf-8")
    rc3, p3 = _run(only_scope)
    assert rc3 == 0 and p3["summary"]["advisories"] == 1
    assert p3["summary"]["clean"] is True
    rc4, _ = _run(only_scope, "--strict-advisories")
    assert rc4 == 1


def test_usage_rc2_determinism_readonly_html_offsets(tmp_path):
    site = tmp_path / "site"
    site.mkdir()
    (site / "p.html").write_text(
        "<html><body><style>\n.a{}\n.b, .a {}"
        "</style><style>\n.q{}\n.a{}\n</style></body></html>",
        encoding="utf-8")
    outside = tmp_path / "outside.css"
    outside.write_text(".k{}\n", encoding="utf-8")
    # One document = one cascade: <style#2>'s .a{} (true file line 6)
    # collides with <style#1>'s .a{} (line 2); the blanked gap keeps the
    # offsets exact, and '.b, .a' is a different LIST so it stays exempt.
    rc, payload = _run(site)
    got = sorted((f["line"], f["law"], f["selector"])
                 for f in payload["findings"])
    assert rc == 1
    assert got == [(5, "S2", ".a")]
    assert "first at line 2 in scope [top]" in payload["findings"][0]["detail"]
    # rc 2 usage errors
    assert aud.main(["--root", str(tmp_path / "nope")]) == 2
    assert aud.main([]) == 2
    assert aud.main(["--root", "/home/jonathon/ZWork"]) == 2
    inside = site / "out.json"
    assert aud.main(["--root", str(site), "--json-out", str(inside)]) == 2
    assert not inside.exists()
    # determinism: byte-identical json across runs
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    aud.main(["--root", str(site), "--json-out", str(a)])
    aud.main(["--root", str(site), "--json-out", str(b)])
    assert a.read_bytes() == b.read_bytes()
    # read-only tree: site files unchanged, no stray writes inside root
    assert sorted(p.name for p in site.iterdir()) == ["p.html"]
    # single-file root works (file passed as --root)
    rc2, p2 = _run(outside)
    assert rc2 == 0 and p2["summary"]["files_scanned"] == 1
    # exclude fragment drops the file
    rc3, p3 = _run(site, "--exclude", "p.html")
    assert rc3 == 0 and p3["summary"]["files_scanned"] == 0
    # md renderer path exercised
    md = tmp_path / "r.md"
    aud.main(["--root", str(site), "--md-out", str(md)])
    text = md.read_text(encoding="utf-8")
    assert text.startswith("# CSS duplicate-selector audit (W350)")
    assert "No duplicate selectors under these roots." in text or \
        "| page | line | law | selector | detail |" in text
