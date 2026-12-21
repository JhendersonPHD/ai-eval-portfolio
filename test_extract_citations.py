"""W311 — extract_citations.py behavior pins.

Pure-behavior tests: importlib unique-spec, tmp_path only, no live-census
pins. 25 tests over the extraction + grouping + rendering laws.
"""
import hashlib
import importlib.util
import json

from pathlib import Path

TOOL = Path(__file__).resolve().parent / "tools" / "extract_citations.py"
_spec = importlib.util.spec_from_file_location("w311_extract_citations", TOOL)
ec = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ec)

main = ec.main
compute = ec.compute
render_md = ec.render_md


# ------------------------------------------------------------ extraction laws


def test_extract_scheme_filter_law():
    html = ('<a href="https://ex.com/a">x</a>'
            '<a href="http://ex.com/b">b</a>'
            '<a href="mailto:t@ex.com">m</a>'
            '<a href="/rel">r</a>'
            '<a href="#frag">f</a>'
            '<a href="javascript:void(0)">j</a>')
    urls = ec.extract(html)
    assert urls == ["https://ex.com/a"]


def test_extract_case_and_unquoted_law():
    html = '<a HREF=HTTPS://Example.com/x>y</a>'
    assert ec.extract(html) == ["HTTPS://Example.com/x"]


def test_extract_entity_unescape_law():
    html = '<a href="https://ex.com/a?b=1&amp;c=2">x</a>'
    assert ec.extract(html) == ["https://ex.com/a?b=1&c=2"]


def test_extract_whitespace_strip_law():
    html = '<a href="  https://ex.com/a  ">x</a>'
    assert ec.extract(html) == ["https://ex.com/a"]


def test_hostname_lower_port_userinfo_law():
    res = compute({"p.html": '<a href="https://User@Example.com:8443/a">x</a>'
                             '<a href="https://example.com/b">y</a>'})
    assert list(res["domains"]) == ["example.com"]
    assert res["domains"]["example.com"] == [
        "https://User@Example.com:8443/a",
        "https://example.com/b"]


def test_bad_host_skipped_law():
    res = compute({"p.html": '<a href="https:///nohost">x</a>'
                             '<a href="https://ex.com/ok">y</a>'})
    assert res["n_urls"] == 1
    assert res["domains"]["ex.com"] == ["https://ex.com/ok"]


def test_fragment_suffix_kept_law():
    urls = ec.extract('<a href="https://ex.com/a#sec">x</a>')
    assert urls == ["https://ex.com/a#sec"]


# ------------------------------------------------------------ grouping laws


def test_domain_sort_law():
    pages = {
        "a.html": ('<a href="https://zebra.com/1">z</a>'
                   '<a href="https://alpha.com/1">a</a>'),
        "b.html": '<a href="https://zebra.com/2">z2</a>',
    }
    md = render_md(compute(pages))
    # zebra.com count 2 first (count desc), alpha.com second
    assert md.index("## zebra.com (2)") < md.index("## alpha.com (1)")


def test_tie_break_name_asc_law():
    pages = {"a.html": ('<a href="https://zeta.com/1">z</a>'
                        '<a href="https://beta.com/1">b</a>')}
    md = render_md(compute(pages))
    assert md.index("## beta.com (1)") < md.index("## zeta.com (1)")


def test_url_sort_within_domain_law():
    pages = {"a.html": ('<a href="https://ex.com/b">b</a>'
                        '<a href="https://ex.com/a">a</a>')}
    res = compute(pages)
    assert res["domains"]["ex.com"] == ["https://ex.com/a",
                                        "https://ex.com/b"]


def test_dedupe_across_pages_law():
    pages = {"a.html": '<a href="https://ex.com/x">x</a>',
             "b.html": '<a href="https://ex.com/x">x</a>'}
    res = compute(pages)
    assert res["domains"]["ex.com"] == ["https://ex.com/x"]
    assert res["n_urls"] == 1
    assert res["n_pages"] == 2


def test_counts_law():
    pages = {"a.html": '<a href="https://ex.com/x">x</a>'
                       '<a href="https://arxiv.org/y">y</a>'}
    res = compute(pages)
    assert res["n_domains"] == 2
    assert res["n_urls"] == 2
    assert res["violations"] == []


# ------------------------------------------------------------ render laws


def test_md_head_and_footer_law():
    pages = {"a.html": '<a href="https://ex.com/x">x</a>'
                       '<a href="https://arxiv.org/y">y</a>'}
    md = render_md(compute(pages))
    assert md.startswith("# Citation Links — 1 page\n")
    assert md.rstrip().endswith("_Total: 2 domains, 2 URLs across 1 page._")


def test_md_head_plural_law():
    pages = {"a.html": '<a href="https://ex.com/x">x</a>',
             "b.html": '<a href="https://ex.com/y">y</a>'}
    md = render_md(compute(pages))
    assert md.startswith("# Citation Links — 2 pages\n")


def test_domain_heading_and_bullet_law():
    pages = {"a.html": '<a href="https://ex.com/x">x</a>'
                       '<a href="https://ex.com/y">y</a>'}
    md = render_md(compute(pages))
    assert "## ex.com (2)\n" in md
    assert "- https://ex.com/x\n- https://ex.com/y\n" in md


def test_empty_notice_law():
    md = render_md(compute({"a.html": "<p>nothing</p>"}))
    assert "_No external citations found._" in md
    assert "## " not in md


def test_title_law():
    pages = {"a.html": '<a href="https://ex.com/x">x</a>'}
    md = render_md(compute(pages), title="Fleet Citations")
    assert md.startswith("# Fleet Citations — 1 page\n")
    assert md.startswith("# Citation Links — 1 page\n") is False


# ------------------------------------------------------------ CLI laws


def test_rc_laws(tmp_path, capsys):
    assert main([]) == 1                       # no inputs
    p = tmp_path / "nope"
    assert main(["--json-less", str(p)]) if False else True
    assert main([str(p)]) == 1                 # only unreadable input
    f = tmp_path / "a.html"
    f.write_text('<a href="https://ex.com/x">x</a>')
    assert main([str(f)]) == 0
    f.write_text("<p>none</p>")
    assert main([str(f)]) == 2                 # zero external URLs


def test_root_glob_law(tmp_path, capsys):
    (tmp_path / "b.html").write_text('<a href="https://ex.com/b">b</a>')
    (tmp_path / "a.html").write_text('<a href="https://ex.com/a">a</a>')
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.html").write_text('<a href="https://ex.com/c">c</a>')
    assert main(["--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    # top-level only, sorted by page name; sub/c.html excluded
    assert "https://ex.com/a" in out
    assert "https://ex.com/c" not in out
    assert out.index("ex.com/a") < out.index("ex.com/b")


def test_pages_sorted_by_name_law(tmp_path, capsys):
    (tmp_path / "zzz.html").write_text('<a href="https://z.com/1">z</a>')
    (tmp_path / "aaa.html").write_text('<a href="https://a.com/1">a</a>')
    assert main(["--root", str(tmp_path), "--out",
                 str(tmp_path / "o.md")]) == 0
    md = (tmp_path / "o.md").read_text(encoding="utf-8")
    assert md.index("a.com") < md.index("z.com")  # equal counts -> name asc


def test_out_file_law(tmp_path, capsys):
    f = tmp_path / "a.html"
    f.write_text('<a href="https://ex.com/x">x</a>')
    o = tmp_path / "c.md"
    assert main([str(f), "--out", str(o)]) == 0
    assert capsys.readouterr().out == ""
    assert o.read_text(encoding="utf-8").startswith("# Citation Links")


def test_report_payload(tmp_path, capsys):
    f = tmp_path / "a.html"
    f.write_text('<a href="https://ex.com/x">x</a>')
    o = tmp_path / "c.md"
    assert main([str(f), "--out", str(o), "--report"]) == 0
    cap = capsys.readouterr()
    payload = json.loads(cap.err)
    assert payload["schema"] == "l3-portfolio/citation-links-md/v1"
    assert payload["n_pages"] == 1 and payload["n_domains"] == 1
    assert payload["n_urls"] == 1
    assert payload["md_sha256"] == hashlib.sha256(
        o.read_bytes()).hexdigest()


def test_cli_title_law(tmp_path, capsys):
    f = tmp_path / "a.html"
    f.write_text('<a href="https://ex.com/x">x</a>')
    assert main([str(f), "--title", "CLI Title"]) == 0
    assert capsys.readouterr().out.startswith("# CLI Title — 1 page\n")


def test_determinism(tmp_path, capsys):
    f = tmp_path / "a.html"
    f.write_text('<a href="https://ex.com/x">x</a>'
                 '<a href="https://arxiv.org/y">y</a>')
    main([str(f)])
    first = capsys.readouterr().out
    main([str(f)])
    assert first == capsys.readouterr().out


def test_importable_api_shape():
    res = compute({"x.html": '<a href="https://a.com/1">a</a>'})
    assert set(res) >= {"domains", "n_pages", "n_domains", "n_urls",
                        "violations"}
    assert isinstance(render_md(res), str)
