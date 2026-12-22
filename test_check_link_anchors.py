#!/usr/bin/env python3
"""Behavior tests for tools/check_link_anchors.py (wave 318).

tmp_path fixture-driven tests of the multi-page link/anchor audit contract:
broken relative links (``link_file_missing``), the directory-index law
(``dir_index_missing`` vs a real ``index.html``), missing heading anchors
(``anchor_unresolved``) versus the soft ``anchor_not_heading`` WARNING when a
fragment lands on a non-heading id, ``duplicate_anchor``, the ``orphan_page``
reachability law (self-edges excluded, ``index.html`` not exempt, page-level
findings carry line 0 and so sort first), resolution laws (page-relative vs
root-relative, ``..`` normalization, ``?query`` stripping, percent-decoded
paths and fragments), skip classes, the ``html.parser``-not-regex laws
(uppercase tags/attrs, single + unquoted attributes, entity-unescaped values,
``src``/``poster``/``data-*`` NOT collected), 1-based line accuracy,
deterministic sort, Markdown pipe-escape and zero-violation notice, rc laws
0/2/1, warnings-never-gate-rc, and ``--out``/``--json``/``--report``/
``--pattern``. Importlib unique-spec convention per
test_check_anchor_fragments.py; no sys.path binding. NO live-census pin — the
live corpus is verified via the CLI.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Dict, List, Tuple

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_link_anchors_wave318",
    HERE / "tools" / "check_link_anchors.py",
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

audit = mod.audit
render_md = mod.render_md
resolve_ref = mod.resolve_ref
parse_page = mod.parse_page
main = mod.main
FIXTURE = HERE / "tools" / "link_anchor_site"


def write_site(tmp_path: Path, pages: Dict[str, str], name: str = "site") -> Path:
    root = tmp_path / name
    for rel, text in pages.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def rows(result: dict, kind: str) -> List[Tuple[str, int, str]]:
    """(page, line, ref) of every finding of one kind — violations or warnings."""
    pool = list(result["violations"]) + list(result["warnings"])
    return sorted(
        (f["page"], f["line"], f["ref"]) for f in pool if f["kind"] == kind
    )


def counts(result: dict) -> Dict[str, int]:
    merged: Dict[str, int] = {}
    for key, value in result["by_kind"].items():
        merged[key] = merged.get(key, 0) + value
    for key, value in result["warning_kinds"].items():
        merged[key] = merged.get(key, 0) + value
    return merged


# --------------------------------------------------------------------------
# committed fixture
# --------------------------------------------------------------------------


def test_committed_fixture_has_no_violations() -> None:
    result = audit(FIXTURE)
    assert result["violations"] == []
    assert result["no_pages"] is False
    assert len(result["pages"]) == 3


def test_committed_fixture_inventory_counts() -> None:
    inventory = {p["path"]: p for p in audit(FIXTURE)["pages"]}
    # Anchor counts are the id/name census of each committed page, NOT a
    # heading count: index.html owns `main` (skip-link target), `overview` and
    # `start-here` = 3; guide.html owns `setup`, `install`, `configure` = 3;
    # sub/deep.html owns `methods`, `results` = 2. A future fixture edit that
    # adds or drops an id must update these numbers.
    assert inventory["index.html"]["anchors"] == 3
    assert inventory["guide.html"]["anchors"] == 3
    assert inventory["sub/deep.html"]["anchors"] == 2
    # Every page is reachable: index <- guide/deep, guide <- index/deep,
    # deep <- index/guide, so the orphan law reports nothing.
    assert all(p["inbound"] > 0 for p in inventory.values())
    assert audit(FIXTURE)["orphan_pages"] == []


def test_committed_fixture_skip_link_is_a_warning_witness() -> None:
    result = audit(FIXTURE)
    # `<a href="#main">` sits on line 7 of tools/link_anchor_site/index.html.
    assert rows(result, "anchor_not_heading") == [("index.html", 7, "#main")]
    assert result["warning_kinds"] == {"anchor_not_heading": 1}


def test_committed_fixture_exit_code_zero(capsys: pytest.CaptureFixture) -> None:
    assert main(["--root", str(FIXTURE)]) == 0
    out = capsys.readouterr().out
    assert out.startswith("# Link & anchor audit — 3 page(s)")
    assert "_No violations —" in out
    assert "## Warnings" in out


# --------------------------------------------------------------------------
# broken links
# --------------------------------------------------------------------------


def test_link_file_missing_law(tmp_path: Path) -> None:
    root = write_site(tmp_path, {"a.html": '<p><a href="gone.html">x</a></p>'})
    result = audit(root)
    assert rows(result, "link_file_missing") == [("a.html", 1, "gone.html")]
    assert "anchor_unresolved" not in counts(result)


def test_dir_index_missing_law(tmp_path: Path) -> None:
    root = write_site(tmp_path, {"a.html": '<p><a href="docs/">x</a></p>'})
    assert rows(audit(root), "dir_index_missing") == [("a.html", 1, "docs/")]


def test_dir_index_present_resolves(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {
            "a.html": '<p><a href="docs/">x</a></p>',
            "docs/index.html": "<h1>Docs</h1>",
        },
    )
    result = audit(root)
    assert rows(result, "dir_index_missing") == []
    # docs/index.html IS referenced, so only the unreferenced hub is orphaned.
    assert rows(result, "orphan_page") == [("a.html", 0, "")]


def test_parent_traversal_normalizes_target(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {
            "hub.html": '<p><a href="sub/deep.html#sec">deep</a></p><h2 id="hub-sec">H</h2>',
            "sub/deep.html": '<p><a href="../sub/../hub.html#hub-sec">up</a></p>'
            '<h2 id="sec">S</h2>',
        },
    )
    result = audit(root)
    # `sub/../hub.html` normalizes (os.path.normpath) to hub.html: the file
    # resolves, hub.html is inbound-referenced by deep.html, and it owns
    # #hub-sec. All three laws hold through a `..` traversal.
    assert rows(result, "link_file_missing") == []
    assert rows(result, "orphan_page") == []
    assert rows(result, "anchor_unresolved") == []


def test_root_relative_ref_resolves_against_root(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": '<p><a href="/child.html">x</a></p>', "child.html": "<h1>c</h1>"},
    )
    assert rows(audit(root), "link_file_missing") == []


def test_root_slash_ref_maps_to_root_index(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": '<p><a href="/">x</a></p>', "index.html": "<h1>Index</h1>"},
    )
    assert rows(audit(root), "link_file_missing") == []


def test_query_stripped_before_resolution(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": '<p><a href="child.html?x=1#sec">x</a></p>', "child.html": '<h2 id="sec">S</h2>'},
    )
    result = audit(root)
    assert rows(result, "link_file_missing") == []
    assert rows(result, "anchor_unresolved") == []


def test_percent_decoded_path_and_fragment(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {
            "a.html": '<p><a href="two%20words.html#my%20sec">x</a></p>',
            "two words.html": '<h2 id="my sec">S</h2>',
        },
    )
    result = audit(root)
    assert rows(result, "link_file_missing") == []
    assert rows(result, "anchor_unresolved") == []


# --------------------------------------------------------------------------
# anchors
# --------------------------------------------------------------------------


def test_anchor_unresolved_cross_file_law(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": '<p><a href="b.html#nope">x</a></p>', "b.html": '<h2 id="yes">Y</h2>'},
    )
    assert rows(audit(root), "anchor_unresolved") == [("a.html", 1, "b.html#nope")]


def test_anchor_unresolved_same_page_law(tmp_path: Path) -> None:
    root = write_site(tmp_path, {"a.html": '<p><a href="#ghost">x</a></p>'})
    assert rows(audit(root), "anchor_unresolved") == [("a.html", 1, "#ghost")]


def test_heading_id_resolves_without_warning(tmp_path: Path) -> None:
    root = write_site(tmp_path, {"a.html": '<p><a href="#sec">x</a></p><h2 id="sec">S</h2>'})
    result = audit(root)
    assert rows(result, "anchor_unresolved") == []
    assert rows(result, "anchor_not_heading") == []


def test_anchor_not_heading_is_a_warning_not_a_violation(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": '<p><a href="#main">skip</a></p><main id="main"><h1>T</h1></main>'},
    )
    result = audit(root)
    assert result["violations"] == [] or rows(result, "anchor_unresolved") == []
    assert rows(result, "anchor_not_heading") == [("a.html", 1, "#main")]
    assert result["warning_kinds"] == {"anchor_not_heading": 1}


def test_legacy_anchor_name_resolves_clean(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": '<p><a href="#old">x</a></p><a name="old">legacy</a>'},
    )
    result = audit(root)
    assert rows(result, "anchor_unresolved") == []
    assert rows(result, "anchor_not_heading") == []


def test_duplicate_anchor_law(tmp_path: Path) -> None:
    root = write_site(tmp_path, {"a.html": '<h2 id="dup">A</h2>\n<h3 id="dup">B</h3>\n'})
    assert rows(audit(root), "duplicate_anchor") == [("a.html", 2, "#dup")]


def test_duplicate_anchor_id_vs_name_collision(tmp_path: Path) -> None:
    root = write_site(tmp_path, {"a.html": '<h2 id="x">A</h2><a name="x">B</a>'})
    assert rows(audit(root), "duplicate_anchor") == [("a.html", 1, "#x")]


def test_anchor_forward_reference_across_sort_order(tmp_path: Path) -> None:
    """Pass A parses EVERY page before any ref resolves, so a fragment
    pointing at a page that sorts later still resolves."""
    root = write_site(
        tmp_path,
        {
            "z.html": '<p><a href="a.html#sec">x</a></p>',
            "a.html": '<h2 id="sec">S</h2><p><a href="z.html">back</a></p>',
        },
    )
    result = audit(root)
    assert rows(result, "anchor_unresolved") == []


# --------------------------------------------------------------------------
# reachability
# --------------------------------------------------------------------------


def test_referenced_page_is_not_orphan(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": "<h1>a</h1>", "b.html": '<h1>b</h1><p><a href="a.html">a</a></p>'},
    )
    assert rows(audit(root), "orphan_page") == [("b.html", 0, "")]


def test_unreferenced_page_is_orphan(tmp_path: Path) -> None:
    root = write_site(tmp_path, {"a.html": "<h1>a</h1>", "lonely.html": "<h1>lonely</h1>"})
    result = audit(root)
    assert rows(result, "orphan_page") == [("a.html", 0, ""), ("lonely.html", 0, "")]
    assert result["orphan_pages"] == ["a.html", "lonely.html"]


def test_self_edge_does_not_count_as_inbound(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {
            "a.html": '<h1>a</h1><p><a href="a.html">self</a></p>',
            "b.html": '<h1>b</h1><p><a href="a.html">to a</a></p>',
        },
    )
    # a.html's only inbound edge besides b.html is its own self-link, which is
    # dropped; the real edge from b.html keeps a.html off the orphan list, and
    # b.html (no inbound) is reported.
    assert audit(root)["orphan_pages"] == ["b.html"]


def test_index_without_inbound_is_orphan(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"index.html": "<h1>index</h1>", "b.html": '<h1>b</h1><p><a href="b.html">s</a></p>'},
    )
    # `index.html` is NOT exempt: b.html's self-edge is dropped, so BOTH pages
    # have zero inbound edges and both are reported.
    assert audit(root)["orphan_pages"] == ["b.html", "index.html"]


def test_inbound_count_ignores_self_and_external(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {
            "a.html": '<h1>a</h1><p><a href="a.html">s</a>'
            '<a href="https://x.example/a.html">e</a></p>',
            "b.html": '<h1>b</h1><p><a href="a.html">1</a><a href="a.html">2</a></p>',
        },
    )
    inventory = {p["path"]: p for p in audit(root)["pages"]}
    assert inventory["a.html"]["inbound"] == 2


# --------------------------------------------------------------------------
# skip classes + parser laws
# --------------------------------------------------------------------------


def test_skip_classes_are_not_violations(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {
            "a.html": (
                "<p>"
                '<a href="">e</a><a href="#">s</a>'
                '<a href="data:x/y">d</a><a href="mailto:a@b.c">m</a>'
                '<a href="tel:+1">t</a><a href="javascript:void(0)">j</a>'
                '<a href="http://x.example">h</a><a href="https://x.example">H</a>'
                '<a href="//cdn.example">p</a>'
                "</p>"
            )
        },
    )
    result = audit(root)
    assert result["refs_checked"] == 0
    assert result["violations"] == []
    assert result["refs_skipped"] == {
        "data": 1,
        "empty": 1,
        "http": 1,
        "https": 1,
        "javascript": 1,
        "mailto": 1,
        "protocol-relative": 1,
        "scroll-top": 1,
        "tel": 1,
    }


def test_uppercase_tag_and_attribute_law(tmp_path: Path) -> None:
    root = write_site(tmp_path, {"a.html": '<p><A HREF="#SEC">x</A></p><H2 ID="SEC">S</H2>'})
    result = audit(root)
    assert rows(result, "anchor_unresolved") == []
    assert rows(result, "anchor_not_heading") == []


def test_single_and_unquoted_attribute_law(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {
            "a.html": "<p><a href='b.html'>s</a><a href=c.html>u</a></p>",
            "b.html": "<h1>b</h1>",
            "c.html": "<h1>c</h1>",
        },
    )
    result = audit(root)
    assert result["refs_checked"] == 2
    assert rows(result, "link_file_missing") == []


def test_entity_unescaped_href_law(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": '<p><a href="b.html?q=1&amp;2">x</a></p>', "b.html": "<h1>b</h1>"},
    )
    assert rows(audit(root), "link_file_missing") == []


def test_src_poster_and_data_attrs_not_collected(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {
            "a.html": '<p><img src="missing.png" poster="missing.jpg">'
            '<span data-href="missing.html">x</span>'
            '<a data-intro-href="missing2.html">y</a></p>'
        },
    )
    result = audit(root)
    assert result["refs_checked"] == 0
    assert result["violations"] == []


def test_line_numbers_are_one_based(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": '<h1>a</h1>\n<h1>b</h1>\n<p><a href="gone.html">x</a></p>\n'},
    )
    assert rows(audit(root), "link_file_missing") == [("a.html", 3, "gone.html")]


def test_read_error_law(tmp_path: Path) -> None:
    root = tmp_path / "site"
    root.mkdir()
    (root / "bad.html").write_bytes(b"\xff\xfe\xfd not utf-8")
    (root / "good.html").write_text("<h1>g</h1>", encoding="utf-8")
    result = audit(root)
    # bad.html is also an orphan (2-page corpus, no inbound edge); `orphan_page`
    # sorts before `read_error` at the same line 0.
    assert [v["kind"] for v in result["violations"] if v["page"] == "bad.html"] == [
        "orphan_page",
        "read_error",
    ]
    assert all(v["line"] == 0 for v in result["violations"] if v["kind"] == "read_error")


# --------------------------------------------------------------------------
# resolve_ref unit laws
# --------------------------------------------------------------------------


def test_resolve_ref_skip_and_target_shape() -> None:
    page = Path("/r/sub/p.html")
    root = Path("/r")
    assert resolve_ref(page, root, "") == (None, None, "empty")
    assert resolve_ref(page, root, "   ") == (None, None, "empty")
    assert resolve_ref(page, root, "#") == (None, None, "scroll-top")
    assert resolve_ref(page, root, "#a%20b") == (page, "a b", None)
    assert resolve_ref(page, root, "q.html#f") == (Path("/r/sub/q.html"), "f", None)
    assert resolve_ref(page, root, "/q.html#f") == (Path("/r/q.html"), "f", None)
    assert resolve_ref(page, root, "d/") == (Path("/r/sub/d/index.html"), None, None)
    assert resolve_ref(page, root, "../q.html") == (Path("/r/q.html"), None, None)


# --------------------------------------------------------------------------
# Markdown rendering
# --------------------------------------------------------------------------


def test_markdown_head_and_inventory_laws() -> None:
    md = render_md(audit(FIXTURE))
    assert md.startswith("# Link & anchor audit — 3 page(s)\n")
    assert "- Pages scanned: 3" in md
    assert "- Internal refs checked: " in md
    assert "- Refs skipped by class: https=1, mailto=1, scroll-top=1" in md
    assert "## Page inventory" in md
    assert "| Page | Anchors | Outbound refs | Inbound links |" in md
    assert "`sub/deep.html`" in md
    assert md.endswith("\n")


def test_markdown_zero_violation_notice_law() -> None:
    md = render_md(audit(FIXTURE))
    assert "_No violations —" in md
    assert "## Violations\n\n| #" not in md


def test_markdown_violation_table_numbering(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {
            "a.html": '<p><a href="b.html">link</a><a href="x.html">1</a></p>',
            "b.html": '<p><a href="y.html">2</a></p>',
        },
    )
    md = render_md(audit(root))
    assert "| # | Page | Ref | Line | Kind | Detail |" in md
    body = [ln for ln in md.splitlines() if ln.startswith("| ") and "`" in ln and "Page" not in ln]
    assert any("| `x.html` |" in ln for ln in body)
    assert any("| `y.html` |" in ln for ln in body)
    # page-level findings carry line 0 and therefore sort before line-1 rows
    assert body[0].index("orphan_page") < body[1].index("link_file_missing")


def test_markdown_pipe_escape_law(tmp_path: Path) -> None:
    root = write_site(tmp_path, {"a.html": '<p><a href="a|b.html">x</a></p>'})
    md = render_md(audit(root))
    row = [ln for ln in md.splitlines() if "`a\\|b.html`" in ln][0]
    assert row.count("|") - row.count("\\|") == 7


def test_markdown_warnings_table_law(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": '<p><a href="#main">s</a></p><main id="main"><h1>T</h1></main>'},
    )
    md = render_md(audit(root))
    assert "## Warnings" in md
    assert "`anchor_not_heading`" in md
    assert "- Warnings: 1" in md
    assert "- Warning kinds: anchor_not_heading=1" in md


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def test_rc_laws(tmp_path: Path) -> None:
    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "a.html").write_text("<h1>a</h1>", encoding="utf-8")
    assert main(["--root", str(clean)]) == 0
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / "a.html").write_text('<p><a href="z.html">x</a></p>', encoding="utf-8")
    assert main(["--root", str(broken)]) == 2
    assert main(["--root", str(tmp_path / "nope")]) == 1


def test_no_pages_rc_two_and_notice(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    assert main(["--root", str(empty)]) == 2
    assert "No HTML pages" in capsys.readouterr().err


def test_warnings_never_gate_rc(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": '<p><a href="#main">s</a></p><main id="main"><h1>T</h1></main>'},
    )
    assert main(["--root", str(root)]) == 0


def test_pattern_law(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"a.html": "<h1>a</h1>", "b.htm": '<h1>b</h1><p><a href="z.html">x</a></p>'},
    )
    assert len(audit(root, "*.html")["pages"]) == 1
    assert len(audit(root, "*.htm")["pages"]) == 1
    assert len(audit(root, "*.*")["pages"]) == 2


def test_out_file_law(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    assert main(["--root", str(FIXTURE), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == render_md(audit(FIXTURE))


def test_json_payload_law(capsys: pytest.CaptureFixture) -> None:
    assert main(["--root", str(FIXTURE), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == "l3-portfolio/link-anchor-report/v1"
    assert payload["pages"] == 3
    assert payload["violations"] == []
    assert payload["warning_kinds"] == {"anchor_not_heading": 1}
    assert payload["md_sha256"] == hashlib.sha256(
        render_md(audit(FIXTURE)).encode("utf-8")
    ).hexdigest()


def test_report_payload_law(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    assert main(["--root", str(FIXTURE), "--out", str(tmp_path / "r.md"), "--report"]) == 0
    report = json.loads(capsys.readouterr().err)
    assert report["n_violations"] == 0
    assert report["n_warnings"] == 1
    assert report["pages"] == 3
    assert "violations" not in report
    assert "warnings" not in report


def test_determinism_law(tmp_path: Path) -> None:
    assert render_md(audit(FIXTURE)) == render_md(audit(FIXTURE))
    root = write_site(
        tmp_path,
        {"z.html": '<p><a href="a.html#sec">z</a></p>', "a.html": '<h2 id="sec">S</h2><p><a href="z.html">a</a></p>'},
    )
    assert render_md(audit(root)) == render_md(audit(root))


def test_violations_sorted_law(tmp_path: Path) -> None:
    root = write_site(
        tmp_path,
        {"b.html": '<p><a href="y.html">1</a><a href="x.html">2</a></p>', "a.html": '<p><a href="y.html">3</a></p>'},
    )
    keys = [
        (v["page"], v["line"], v["kind"], v["ref"]) for v in audit(root)["violations"]
    ]
    assert keys == sorted(keys)


def test_parse_page_api_shape() -> None:
    links, ids, heading_ids, names, error = parse_page(FIXTURE / "index.html")
    assert error is None
    assert any(v == "overview" for v, _ in ids)
    assert any(v == "overview" for v, _ in heading_ids)
    assert any(v == "main" for v, _ in ids)
    assert not any(v == "main" for v, _ in heading_ids)
    assert all(isinstance(line, int) and line >= 1 for _, line in links)


def test_importable_api_surface() -> None:
    for name in ("audit", "render_md", "resolve_ref", "parse_page", "main", "build_parser"):
        assert callable(getattr(mod, name))
    assert mod.SCHEMA == "l3-portfolio/link-anchor-report/v1"
    assert mod.WARNING_KINDS == ("anchor_not_heading",)
    assert "link_file_missing" in mod.VIOLATION_KINDS
    assert "orphan_page" in mod.VIOLATION_KINDS