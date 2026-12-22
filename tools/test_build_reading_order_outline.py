#!/usr/bin/env python3
"""Targeted tests for build_reading_order_outline.py (wave 328).

Every law of the tool is pinned: heading capture (document order, noise,
entities, whitespace), landmark mapping (tag roles, nested header/footer,
named section/form, role attributes, names), findings (empty text, first
heading not h1, skipped levels, name too long, multiple main), md escaping,
Markdown render format + indentation + document-order interleaving, JSON
payload shape, rc laws live through main(), CLI (--out parity, --format,
--report), determinism, and fixture parity. Self-contained builders; no
shared fixtures.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parent / "build_reading_order_outline.py"
FIXTURE = Path(__file__).resolve().parent / "reading_order_example.html"

_SPEC = importlib.util.spec_from_file_location(
    "reading_order_outline_under_test_w328", TOOL
)
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)


# ------------------------------------------------------------- builders


def page(*body: str) -> str:
    return (
        "<!DOCTYPE html><html><head><title>T</title></head><body>"
        + "".join(body)
        + "</body></html>"
    )


def h(level: int, text: str) -> str:
    return f"<h{level}>{text}</h{level}>"


def compute(text: str, source: str = "t.html") -> dict:
    return mod.compute(text, source)


# ------------------------------------------------------- law 1: headings


def test_headings_captured_in_document_order():
    st = compute(page(h(1, "A"), h(2, "B"), h(3, "C")))
    assert [x["level"] for x in st["headings"]] == [1, 2, 3]
    assert [x["text"] for x in st["headings"]] == ["A", "B", "C"]
    assert [x["index"] for x in st["headings"]] == [0, 1, 2]
    assert [x["order"] for x in st["headings"]] == sorted(
        x["order"] for x in st["headings"]
    )


def test_script_and_style_noise_never_become_headings():
    st = compute(page(
        '<script>var s = "<h1>fake</h1>";</script>',
        "<style>h2 { color: red; }</style>",
        h(1, "Real"),
    ))
    assert [x["text"] for x in st["headings"]] == ["Real"]


def test_comment_never_becomes_heading():
    st = compute(page("<!-- <h1>commented</h1> -->", h(1, "Real")))
    assert [x["text"] for x in st["headings"]] == ["Real"]


def test_charrefs_decoded_then_whitespace_collapsed():
    st = compute(page("<h1>&#65;&lt;b&gt;  multi\n   line  </h1>"))
    assert st["headings"][0]["text"] == "A<b> multi line"


def test_inline_elements_inside_heading_join_text():
    st = compute(page("<h1>Hello <em>World</em> <code>x_y</code></h1>"))
    assert st["headings"][0]["text"] == "Hello World x_y"


def test_heading_depth_counts_ancestors():
    st = compute(page("<main>" + h(1, "A") + "</main>"))
    # html(0) body(1) main(2) -> h1 opens with 3 ancestors on the stack
    assert st["headings"][0]["depth"] == 3


# ------------------------------------------------------ law 2: landmarks


def test_plain_tag_landmarks():
    st = compute(page(
        "<nav>n</nav>", "<aside>a</aside>", "<article>ar</article>",
        "<main>m</main>",
    ))
    roles = [(lm["tag"], lm["role"]) for lm in st["landmarks"]]
    assert roles == [
        ("nav", "navigation"), ("aside", "complementary"),
        ("article", "article"), ("main", "main"),
    ]


def test_header_footer_become_banner_contentinfo_at_top_level():
    st = compute(page("<header>hd</header>", "<footer>ft</footer>"))
    roles = [(lm["tag"], lm["role"]) for lm in st["landmarks"]]
    assert roles == [("header", "banner"), ("footer", "contentinfo")]


def test_nested_header_footer_are_not_landmarks():
    st = compute(page(
        "<article><header>in-article</header></article>",
        "<section><footer>in-section</footer></section>",
    ))
    # article + section(named? no) -> only the article landmark survives
    assert [(lm["tag"], lm["role"]) for lm in st["landmarks"]] == [
        ("article", "article")
    ]


def test_section_and_form_landmark_only_when_named():
    st = compute(page(
        "<section>unnamed</section>",
        '<section aria-label="Named">x</section>',
        "<form>unnamed</form>",
        '<form aria-label="Login">x</form>',
    ))
    assert [(lm["tag"], lm["role"]) for lm in st["landmarks"]] == [
        ("section", "region"), ("form", "form"),
    ]


def test_role_attribute_makes_any_element_a_landmark():
    st = compute(page(
        '<div role="region">r</div>',
        '<div role="search">s</div>',
        '<div role="button">not a landmark</div>',
    ))
    assert [(lm["tag"], lm["role"]) for lm in st["landmarks"]] == [
        ("div", "region"), ("div", "search"),
    ]


def test_role_normalised_lowercase_strip():
    st = compute(page('<div role=" BANNER ">x</div>'))
    assert st["landmarks"][0]["role"] == "banner"


# --------------------------------------------------- law 3: landmark names


def test_aria_label_becomes_trimmed_name():
    st = compute(page('<nav aria-label="  Main nav  ">n</nav>'))
    assert st["landmarks"][0]["name"] == "Main nav"


def test_whitespace_only_label_is_unnamed():
    st = compute(page('<nav aria-label="   ">n</nav>'))
    assert st["landmarks"][0]["name"] is None


def test_unnamed_landmark_has_no_violation():
    st = compute(page("<main>m</main>"))
    assert st["findings"] == []
    assert st["landmarks"][0]["name"] is None


def test_name_too_long_finding():
    st = compute(page(f'<nav aria-label="{"x" * 121}">n</nav>'))
    assert st["findings"] == ["landmarks[0].name_too_long"]


def test_name_exactly_120_is_clean():
    st = compute(page(f'<nav aria-label="{"x" * 120}">n</nav>'))
    assert st["findings"] == []
    assert st["rc"] == 0


# -------------------------------------------- laws 4-7: findings + rc


def test_empty_heading_finding():
    st = compute(page(h(1, "A"), "<h2>   </h2>"))
    assert st["findings"] == ["heading[1].empty_text"]
    assert st["rc"] == 1


def test_first_heading_not_h1_finding():
    st = compute(page(h(2, "Starts at h2")))
    assert st["findings"] == ["first_heading.not_h1"]


def test_skipped_level_finding_on_downward_jump():
    st = compute(page(h(1, "A"), h(2, "B"), h(4, "D")))
    assert st["findings"] == ["heading[2].skipped_level"]


def test_skipped_level_from_first_heading():
    st = compute(page(h(1, "A"), h(3, "C")))
    assert st["findings"] == ["heading[1].skipped_level"]


def test_upward_jump_and_flat_never_violate():
    # h1->h2->h3 then jumping back UP to h1 and staying flat: no skips.
    st = compute(page(h(1, "A"), h(2, "B"), h(3, "C"), h(1, "D"), h(1, "E")))
    assert st["findings"] == []
    assert st["rc"] == 0


def test_consecutive_plus_one_never_violates():
    st = compute(page(h(1, "A"), h(2, "B"), h(3, "C"), h(4, "D"),
                      h(5, "E"), h(6, "F")))
    assert st["findings"] == []


def test_multiple_main_finding():
    st = compute(page("<main>a</main>", "<main>b</main>"))
    assert st["findings"] == ["landmarks.multiple_main"]


def test_role_main_counts_toward_multiple_main():
    st = compute(page('<div role="main">a</div>', "<main>b</main>"))
    assert st["findings"] == ["landmarks.multiple_main"]


def test_findings_order_document_first():
    st = compute(page(h(2, "A"), h(4, "B"), "<main>x</main>", "<main>y</main>"))
    assert st["findings"] == [
        "first_heading.not_h1",
        "heading[1].skipped_level",
        "landmarks.multiple_main",
    ]


def test_clean_page_rc_zero():
    st = compute(page("<main>" + h(1, "A") + "</main>"))
    assert st["rc"] == 0
    assert st["findings"] == []


# ------------------------------------------------------ law 8: md escape
@pytest.mark.parametrize("raw,expected", [
    (r"a\b", r"a\\b"),
    ("a`b", "a\\`b"),
    ("a*b", "a\\*b"),
    ("a_b", "a\\_b"),
    ("a[b]", "a\\[b\\]"),
])
def test_md_escape_metachars(raw, expected):
    assert mod.md_escape(raw) == expected


def test_md_escape_collapses_whitespace_first():
    assert mod.md_escape("  a \n\t b  ") == "a b"


def test_md_escape_leaves_plain_text_untouched():
    assert mod.md_escape("plain text 123") == "plain text 123"


# ------------------------------------------------- laws 9-10: markdown


def test_render_header_lines():
    md = mod.render(compute(page("<main>" + h(1, "A") + "</main>")))
    assert md.startswith(
        "# Reading-order outline\n\n- source: t.html\n"
        "- headings: 1\n- landmarks: 1\n\n## Outline\n\n"
    )


def test_render_heading_line_format_and_indent():
    md = mod.render(compute(page("<main>" + h(1, "A") + "</main>")))
    assert "- h1: A" in md
    # h1 sits inside html>body>main -> depth 3 -> 6-space indent
    assert "\n      - h1: A\n" in md


def test_render_landmark_line_with_and_without_name():
    md = mod.render(compute(page(
        '<nav aria-label="Main nav">n</nav>', "<main>m</main>",
    )))
    assert "- navigation: Main nav" in md
    # main is a direct child of body -> depth 2 -> 4-space indent
    assert "\n    - main\n" in md


def test_render_escapes_heading_text():
    md = mod.render(compute(page(h(1, "a * b [c]"))))
    assert "- h1: a \\* b \\[c\\]" in md


def test_render_interleaves_in_document_order():
    md = mod.render(compute(page(
        "<main>", h(1, "Title"), '<section aria-label="S">', h(2, "Sub"),
        "</section>", "</main>",
    )))
    outline = md.split("## Outline")[1].split("## Findings")[0]
    pos_main = outline.index("- main")
    pos_h1 = outline.index("- h1: Title")
    pos_region = outline.index("- region: S")
    pos_h2 = outline.index("- h2: Sub")
    assert pos_main < pos_h1 < pos_region < pos_h2


def test_render_findings_section_only_when_violations():
    clean = mod.render(compute(page(h(1, "A"))))
    assert "## Findings" not in clean
    dirty = mod.render(compute(page(h(3, "A"))))
    assert "## Findings\n\n- first_heading.not_h1\n" in dirty


def test_render_empty_document_placeholder():
    md = mod.render(compute("<p>nothing structural</p>"))
    assert "- (no headings or landmarks found)" in md


# ------------------------------------------------------ law 12: JSON


def test_json_payload_shape_and_schema():
    st = compute(page("<main>" + h(1, "A") + "</main>"))
    payload = mod.json_payload(st)
    assert payload["schema"] == "l3-portfolio/reading-order-outline/v1"
    assert payload["source"] == "t.html"
    assert payload["rc"] == 0
    assert set(payload.keys()) == {
        "schema", "source", "rc", "headings", "landmarks", "findings",
    }
    assert set(payload["headings"][0].keys()) == {
        "index", "level", "text", "depth",
    }
    assert set(payload["landmarks"][0].keys()) == {
        "index", "tag", "role", "name", "depth",
    }


def test_json_payload_drops_internal_order_field():
    st = compute(page(h(1, "A"), "<nav>n</nav>"))
    payload = mod.json_payload(st)
    assert "order" not in payload["headings"][0]
    assert "order" not in payload["landmarks"][0]


def test_state_has_no_clock_keys():
    st = compute(page(h(1, "A")))
    assert set(st.keys()) == {
        "schema", "source", "rc", "headings", "landmarks", "findings",
    }


# --------------------------------------------------- laws 10-13: main()


def _write(tmp_path: Path, text: str, name: str = "p.html") -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_main_rc_zero_clean(tmp_path, capsys):
    p = _write(tmp_path, page("<main>" + h(1, "A") + "</main>"))
    rc = mod.main([str(p)])
    assert rc == 0
    assert "- h1: A" in capsys.readouterr().out


def test_main_rc_one_with_findings(tmp_path, capsys):
    p = _write(tmp_path, page(h(3, "A")))
    rc = mod.main([str(p)])
    assert rc == 1
    assert "first_heading.not_h1" in capsys.readouterr().out


def test_main_rc_two_unreadable(tmp_path, capsys):
    rc = mod.main([str(tmp_path / "missing.html")])
    assert rc == 2
    out = capsys.readouterr().out
    assert "file_unreadable" in out


def test_main_out_byte_parity_and_parent_created(tmp_path, capsys):
    p = _write(tmp_path, page(h(1, "A")))
    out_path = tmp_path / "deep" / "nested" / "outline.md"
    rc = mod.main([str(p), "--out", str(out_path)])
    captured = capsys.readouterr().out
    assert rc == 0
    assert out_path.read_text(encoding="utf-8") == captured


def test_main_format_json_parses(tmp_path, capsys):
    p = _write(tmp_path, page(h(1, "A")))
    mod.main([str(p), "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == mod.SCHEMA
    assert payload["headings"][0]["text"] == "A"


def test_main_format_both_is_md_then_json(tmp_path, capsys):
    p = _write(tmp_path, page(h(1, "A")))
    mod.main([str(p), "--format", "both"])
    out = capsys.readouterr().out
    assert out.startswith("# Reading-order outline")
    md_part, json_part = out.split("\n\n{", 1)
    payload = json.loads("{" + json_part)
    assert payload["rc"] == 0


def test_main_report_stderr_keys(tmp_path, capsys):
    p = _write(tmp_path, page(h(3, "A")))
    mod.main([str(p), "--report"])
    err = json.loads(capsys.readouterr().err)
    assert set(err.keys()) == {
        "schema", "rc", "headings", "landmarks", "findings", "out",
    }
    assert err["rc"] == 1
    assert err["findings"] == ["first_heading.not_h1"]
    assert err["out"] is None


# ------------------------------------------- law 11: determinism + fixture


def test_determinism_same_bytes_same_output():
    text = FIXTURE.read_text(encoding="utf-8")
    a = mod.render(compute(text, "fixture.html"))
    b = mod.render(compute(text, "fixture.html"))
    ja = json.dumps(mod.json_payload(compute(text, "f.html")), indent=2)
    jb = json.dumps(mod.json_payload(compute(text, "f.html")), indent=2)
    assert a == b
    assert hashlib.sha256(a.encode()).hexdigest() == \
        hashlib.sha256(b.encode()).hexdigest()
    assert ja == jb


def test_fixture_parity():
    st = compute(FIXTURE.read_text(encoding="utf-8"), "reading_order_example.html")
    assert [x["level"] for x in st["headings"]] == [1, 2, 4, 3, 2, 2, 2, 2, 6]
    assert [x["text"] for x in st["headings"]] == [
        "Fixture page", "Introduction", "Skipped subsection", "",
        "Article header", "Another h2", "Region heading", "Footer note",
        "Deep skip",
    ]
    assert [(lm["tag"], lm["role"], lm["name"]) for lm in st["landmarks"]] == [
        ("header", "banner", "Site header"),
        ("nav", "navigation", "Main navigation"),
        ("main", "main", None),
        ("section", "region", "Intro"),
        ("article", "article", None),
        ("div", "region", "Extra region"),
        ("footer", "contentinfo", None),
        ("aside", "complementary", None),
    ]
    assert st["findings"] == [
        "heading[2].skipped_level",
        "heading[3].empty_text",
        "heading[8].skipped_level",
    ]
    assert st["rc"] == 1


def test_fixture_article_header_not_banner():
    st = compute(FIXTURE.read_text(encoding="utf-8"), "f.html")
    assert "banner" not in [lm["role"] for lm in st["landmarks"][1:]]
