"""W171 — check_heading_skip_links.py behavior pins.

Pure-behavior tests: importlib unique-spec, tmp_path only. No live-census pins
(the live site audit is run by the CLI, not asserted here).
"""
import importlib.util
import json
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "scripts" / "check_heading_skip_links.py"


def _load():
    spec = importlib.util.spec_from_file_location("heading_skip_links_w171", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


hsl = _load()
audit_html, audit, render_md, main = hsl.audit_html, hsl.audit, hsl.render_md, hsl.main


def _page(headings=("h1", "h2", "h3"), skip=True, skip_href="#main",
          skip_class="skip-link", skip_text="Skip to content",
          main_id="main", main_tag="main", main_role=None,
          pre_anchor=False, hidden=False):
    body = []
    if pre_anchor:
        body.append('<a href="#x">Nav</a>')
    if skip:
        extra = ""
        if hidden:
            extra = ' aria-hidden="true"'
        body.append(f'<a class="{skip_class}" href="{skip_href}"{extra}>{skip_text}</a>')
    body.append("".join(f"<{h}>T</{h}>" for h in headings))
    if main_id:
        role = f' role="{main_role}"' if main_role else ""
        body.append(f'<{main_tag} id="{main_id}"{role}></{main_tag}>')
    return "<html><body>" + "".join(body) + "</body></html>"


def _codes(src):
    return sorted(f.split()[0] for f in audit_html(src, "p.html")["findings"])


# ------------------------------------------------------------ heading laws


def test_clean_page_has_no_findings():
    assert audit_html(_page(), "p.html")["findings"] == []


def test_h1_missing_and_multiple():
    assert _codes(_page(headings=("h2", "h3"))) == ["H1"]
    assert _codes(_page(headings=("h1", "h2", "h1"))) == ["H2"]


def test_h1_missing_suppresses_h3():
    # h2 -> h4 is a 2-level jump, but with no h1 the root is unresolvable.
    assert "H3" not in _codes(_page(headings=("h2", "h4")))


def test_h3_fires_on_two_level_jump_only():
    assert _codes(_page(headings=("h1", "h3"))) == ["H3"]
    assert _codes(_page(headings=("h1", "h2", "h2", "h3"))) == []
    assert _codes(_page(headings=("h1", "h4", "h2", "h1"))) == ["H2", "H3"]


def test_rises_are_legal():
    assert _codes(_page(headings=("h1", "h2", "h3", "h4", "h2"))) == []


def test_headings_in_script_or_style_never_count():
    src = ('<html><body><a class="skip-link" href="#main">Skip to content</a><h1>A</h1>'
           '<script>var s = "<h2>x</h2><h4>y</h4>";</script>'
           '<style>.a::after{content:"<h3>z</h3>"}</style>'
           '<h2>B</h2><main id="main"></main></body></html>')
    res = audit_html(src, "p.html")
    assert res["outline"] == ["h1", "h2"]
    assert res["findings"] == []


# ------------------------------------------------------------ skip-link laws


def test_s1_skip_link_missing():
    assert _codes(_page(skip=False)) == ["S1"]


def test_skip_link_recognized_by_text_without_class():
    res = audit_html(_page(skip_class="", skip_text="Skip to main content"), "p.html")
    assert res["findings"] == []


def test_non_fragment_href_is_not_a_skip_link():
    assert _codes(_page(skip_href="/other.html")) == ["S1"]


def test_s2_skip_link_not_first():
    assert _codes(_page(pre_anchor=True)) == ["S2"]


def test_s3_skip_link_hidden_variants():
    for extra in ('hidden', 'aria-hidden="true"',
                  'style="display:none"', 'style="visibility: hidden"'):
        src = _page().replace('class="skip-link"', f'class="skip-link" {extra}')
        assert _codes(src) == ["S3"], extra


def test_s4_skip_target_missing():
    assert _codes(_page(skip_href="#nope")) == ["S4"]


def test_s5_skip_target_not_main():
    assert _codes(_page(main_tag="div", skip_href="#main")) == ["S5"]


def test_role_main_satisfies_s5():
    assert _codes(_page(main_tag="div", main_role="main", skip_href="#main")) == []


def test_laws_compose_and_sort():
    src = _page(headings=("h1", "h1", "h3"), pre_anchor=True, skip_href="#nope")
    assert _codes(src) == ["H2", "H3", "S2", "S4"]


def test_fragment_without_html_tag_is_skipped():
    res = audit_html("<style>i{a:b}</style>", "scratch.html")
    assert res["skipped"] is True and res["findings"] == []


# ------------------------------------------------------------ audit + CLI


def _site(tmp_path, pages):
    root = tmp_path / "site"
    root.mkdir(parents=True)
    for name, src in pages.items():
        (root / name).write_text(src, encoding="utf-8")
    return root


def test_audit_aggregates_and_skips(tmp_path):
    root = _site(tmp_path, {
        "a.html": _page(),
        "b.html": _page(skip=False),
        "frag.html": "<p>x</p>",
    })
    res = audit(root)
    assert res["schema"] == "l3-portfolio/heading-skip-links/v1"
    assert res["scanned"] == 2 and res["skipped"] == ["frag.html"]
    assert res["by_law"] == {"S1": 1}
    assert [r["page"] for r in res["findings"]] == ["b.html"]


def test_audit_is_deterministic(tmp_path):
    root = _site(tmp_path, {"b.html": _page(headings=("h1", "h3"), skip=False)})
    assert audit(root) == audit(root)


def test_render_md_shape(tmp_path):
    root = _site(tmp_path, {"b.html": _page(skip=False), "f.html": "<p>x</p>"})
    md = render_md(audit(root))
    assert md.startswith("# Heading hierarchy & skip-link audit")
    assert "| page | finding |" in md and "S1 skip_link_missing" in md
    assert "Skipped (no `<html>` tag)" in md
    assert md.endswith("\n") and not md.endswith("\n\n")


def test_cli_rc_and_outputs(tmp_path, capsys):
    clean = _site(tmp_path / "c", {"a.html": _page()})
    assert main(["--root", str(clean), "--quiet"]) == 0
    dirty = _site(tmp_path / "d", {"a.html": _page(skip=False)})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    assert main(["--root", str(dirty), "--md", str(md),
                 "--json", str(js), "--quiet"]) == 2
    assert "S1 skip_link_missing" in md.read_text(encoding="utf-8")
    assert json.loads(js.read_text(encoding="utf-8"))["schema"] == \
        "l3-portfolio/heading-skip-links/v1"
    assert capsys.readouterr().out == ""


def test_cli_bad_root_rc1(tmp_path, capsys):
    assert main(["--root", str(tmp_path / "nope")]) == 1
    assert "root not a directory" in capsys.readouterr().err
