"""test_build_toc_nav.py — 29 behavior pins for tools/build_toc_nav.py (et6 wave 314).

tmp_path fixtures only; importlib unique-spec load; no network; no live-census pin
(the one committed-fixture law pins tools/toc_article_example.html, a committed artifact).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "tools" / "build_toc_nav.py"
FIXTURE = Path(__file__).resolve().parent / "tools" / "toc_article_example.html"


def _mod():
    spec = importlib.util.spec_from_file_location("build_toc_nav_w314", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write(tmp_path, html_text, name="article.html"):
    path = tmp_path / name
    path.write_text(html_text, encoding="utf-8")
    return str(path)


ARTICLE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Study</title></head>
<body><article>
<h1>Study</h1>
<h2 id="overview">Overview</h2>
<p>Body text.</p>
<h2>Method: Pass@k &amp; "CI" curves</h2>
<h3>Dataset <code>GSM8K</code></h3>
<h3>Prompt budget</h3>
<h2>Results</h2>
<h3>Scoring</h3>
<h3>Scoring</h3>
<h2>Limitations</h2>
</article></body></html>
"""


def test_default_nav_landmark_law():
    mod = _mod()
    entries, violations = mod.compute(ARTICLE)
    body = mod.render(entries)
    lines = body.splitlines()
    assert violations == []
    assert lines[0] == '<nav class="toc" aria-labelledby="toc-heading">'
    assert lines[1] == '  <h2 class="toc-heading" id="toc-heading">Contents</h2>'
    assert lines[2] == "  <ul>"
    assert lines[-2] == "  </ul>"
    assert lines[-1] == "</nav>"


def test_document_trailing_newline_law():
    mod = _mod()
    entries, _ = mod.compute(ARTICLE)
    body = mod.render(entries)
    assert body.endswith("</nav>\n")
    assert "\n\n" not in body


def test_h2_top_level_li_law():
    mod = _mod()
    entries, _ = mod.compute(ARTICLE)
    body = mod.render(entries)
    assert '    <li><a href="#overview">Overview</a></li>' in body
    assert '    <li><a href="#limitations">Limitations</a></li>' in body


def test_h3_nesting_law():
    mod = _mod()
    entries, _ = mod.compute(ARTICLE)
    body = mod.render(entries)
    block = (
        '    <li><a href="#method-pass-k-ci-curves">Method: Pass@k &amp; &quot;CI&quot; curves</a>\n'
        "      <ul>\n"
        '        <li><a href="#dataset-gsm8k">Dataset GSM8K</a></li>\n'
        '        <li><a href="#prompt-budget">Prompt budget</a></li>\n'
        "      </ul>\n"
        "    </li>"
    )
    assert block in body


def test_document_order_law():
    mod = _mod()
    entries, _ = mod.compute(ARTICLE)
    body = mod.render(entries)
    positions = [body.index(f'href="#{slug}"')
                 for slug in ("overview", "method-pass-k-ci-curves",
                              "results", "limitations")]
    assert positions == sorted(positions)


def test_orphan_h3_law():
    mod = _mod()
    entries, violations = mod.compute("<h3>Early</h3><h2>Late</h2>")
    assert violations == [{"kind": "orphan_h3", "detail": "Early"}]
    assert entries[0]["orphan"] is True
    body = mod.render(entries)
    assert '    <li><a href="#early">Early</a></li>' in body


def test_consecutive_h3_group_law():
    mod = _mod()
    entries, violations = mod.compute(
        "<h2>A</h2><h3>B</h3><h3>C</h3><h2>D</h2>")
    assert violations == []
    body = mod.render(entries)
    block = (
        '    <li><a href="#a">A</a>\n'
        "      <ul>\n"
        '        <li><a href="#b">B</a></li>\n'
        '        <li><a href="#c">C</a></li>\n'
        "      </ul>\n"
        "    </li>\n"
        '    <li><a href="#d">D</a></li>'
    )
    assert block in body


def test_slug_law():
    mod = _mod()
    entries, _ = mod.compute(ARTICLE)
    slugs = {entry["text"]: entry["slug"] for entry in entries}
    assert slugs['Method: Pass@k & "CI" curves'] == "method-pass-k-ci-curves"
    assert slugs["Dataset GSM8K"] == "dataset-gsm8k"
    assert slugs["Overview"] == "overview"


def test_collision_suffix_law():
    mod = _mod()
    entries, _ = mod.compute("<h2>R</h2><h3>Scoring</h3><h3>Scoring</h3>")
    h3_slugs = [entry["slug"] for entry in entries if entry["level"] == 3]
    assert h3_slugs == ["scoring", "scoring-2"]


def test_triple_collision_law():
    mod = _mod()
    entries, _ = mod.compute(
        "<h2>R</h2><h3>X</h3><h3>X</h3><h3>X</h3>")
    h3_slugs = [entry["slug"] for entry in entries if entry["level"] == 3]
    assert h3_slugs == ["x", "x-2", "x-3"]


def test_empty_heading_skip_law():
    mod = _mod()
    entries, violations = mod.compute("<h2>   </h2><h2>Real</h2>")
    assert [entry["text"] for entry in entries] == ["Real"]
    assert violations == [{"kind": "empty_heading", "detail": "h2"}]


def test_empty_slug_fallback_law():
    mod = _mod()
    entries, violations = mod.compute("<h2>***</h2>")
    assert violations == [{"kind": "empty_slug", "detail": "***"}]
    assert entries[0]["slug"] == "section-1"
    assert 'href="#section-1"' in mod.render(entries)


def test_escape_law():
    mod = _mod()
    entries, _ = mod.compute('<h2>A &lt;B&gt; &amp; "C"</h2>')
    assert entries[0]["text"] == 'A <B> & "C"'
    label = mod.render(entries)
    assert "&lt;B&gt; &amp; &quot;C&quot;" in label
    assert "<B>" not in label


def test_entity_decode_roundtrip_law():
    mod = _mod()
    entries, _ = mod.compute("<h2>Pass@k &amp; curve</h2>")
    body = mod.render(entries)
    assert entries[0]["text"] == "Pass@k & curve"
    assert "Pass@k &amp; curve" in body


def test_inline_tag_text_law():
    mod = _mod()
    entries, _ = mod.compute("<h3>Dataset <code>GSM8K</code> v2</h3>")
    assert entries[0]["text"] == "Dataset GSM8K v2"
    assert entries[0]["level"] == 3


def test_h4_h5_ignored_law():
    mod = _mod()
    entries, _ = mod.compute("<h4>Four</h4><h5>Five</h5><h2>Two</h2>")
    assert [(entry["level"], entry["text"]) for entry in entries] == [(2, "Two")]


def test_tag_case_law():
    mod = _mod()
    entries, _ = mod.compute("<H2>Upper</H2><H3 CLASS='x'>Lower</H3>")
    assert [(entry["level"], entry["text"]) for entry in entries] == [
        (2, "Upper"), (3, "Lower")]


def test_heading_attrs_ignored_law():
    mod = _mod()
    entries, _ = mod.compute('<h2 id="custom" class="x" data-y="z">Text</h2>')
    assert entries[0]["slug"] == "text"


def test_title_override_law(tmp_path, capsys):
    mod = _mod()
    article = _write(tmp_path, ARTICLE)
    out = tmp_path / "toc.html"
    rc = mod.main([article, "--title", "On this page", "--out", str(out)])
    assert rc == 0
    assert '<h2 class="toc-heading" id="toc-heading">On this page</h2>' \
        in out.read_text(encoding="utf-8")


def test_title_escape_law(tmp_path, capsys):
    mod = _mod()
    article = _write(tmp_path, ARTICLE)
    out = tmp_path / "toc.html"
    rc = mod.main([article, "--title", "<b>&</b>", "--out", str(out)])
    assert rc == 0
    assert "&lt;b&gt;&amp;&lt;/b&gt;" in out.read_text(encoding="utf-8")


def test_no_headings_rc2_law(tmp_path, capsys):
    mod = _mod()
    article = _write(tmp_path, "<html><body><p>no headings</p></body></html>")
    rc = mod.main([article])
    assert rc == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "no H2/H3 headings found" in captured.err


def test_unreadable_rc1_law(tmp_path, capsys):
    mod = _mod()
    rc = mod.main([str(tmp_path / "missing.html")])
    assert rc == 1
    assert "unreadable article" in capsys.readouterr().err


def test_missing_arg_rc2_law(capsys):
    mod = _mod()
    rc = mod.main([])
    assert rc == 2
    assert "usage: build_toc_nav.py" in capsys.readouterr().err


def test_out_file_law(tmp_path, capsys):
    mod = _mod()
    article = _write(tmp_path, ARTICLE)
    out = tmp_path / "toc.html"
    rc = mod.main([article, "--out", str(out)])
    captured = capsys.readouterr()
    assert rc == 0
    assert captured.out == ""
    assert out.read_text(encoding="utf-8").startswith(
        '<nav class="toc" aria-labelledby="toc-heading">')


def test_report_payload_law(tmp_path, capsys):
    mod = _mod()
    article = _write(tmp_path, ARTICLE)
    out = tmp_path / "toc.html"
    rc = mod.main([article, "--out", str(out), "--report"])
    captured = capsys.readouterr()
    assert rc == 0
    payload = json.loads(captured.err)
    assert payload["schema"] == "l3-portfolio/toc-nav-html/v1"
    assert payload["n_headings"] == 8
    assert payload["n_h2"] == 4
    assert payload["n_h3"] == 4
    assert payload["violations"] == []
    body = out.read_bytes()
    assert payload["html_sha256"] == hashlib.sha256(body).hexdigest()


def test_violations_sorted_law():
    mod = _mod()
    _, violations = mod.compute(
        "<h3>Zebra</h3><h2></h2><h3>alpha</h3><h2>***</h2>")
    kinds = [(item["kind"], item["detail"]) for item in violations]
    assert kinds == [("empty_heading", "h2"), ("empty_slug", "***"),
                     ("orphan_h3", "Zebra"), ("orphan_h3", "alpha")]


def test_determinism_law():
    mod = _mod()
    entries_a, _ = mod.compute(ARTICLE)
    entries_b, _ = mod.compute(ARTICLE)
    assert mod.render(entries_a) == mod.render(entries_b)


def test_committed_fixture_law(tmp_path, capsys):
    mod = _mod()
    out = tmp_path / "toc.html"
    rc = mod.main([str(FIXTURE), "--out", str(out), "--report"])
    captured = capsys.readouterr()
    assert rc == 0
    payload = json.loads(captured.err)
    assert payload["n_headings"] == 8
    assert payload["n_h2"] == 4
    assert payload["n_h3"] == 4
    assert payload["violations"] == []
    assert "scoring-2" in out.read_text(encoding="utf-8")


def test_importable_api_shape():
    mod = _mod()
    entries, violations = mod.compute(ARTICLE)
    assert isinstance(entries, list) and isinstance(violations, list)
    for entry in entries:
        assert set(entry) == {"level", "text", "slug", "orphan"}
        assert entry["level"] in (2, 3)
        assert isinstance(entry["orphan"], bool)
    assert isinstance(mod.render(entries), str)
    assert callable(mod.main)
