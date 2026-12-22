"""W312 — build_og_meta.py behavior pins.

Pure-behavior tests: importlib unique-spec, tmp_path only, no live-census
pins. 25 tests over the compute + render + CLI laws.
"""
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "tools" / "build_og_meta.py"
sys.path.insert(0, str(TOOL.parent))


def _load():
    spec = importlib.util.spec_from_file_location("og_meta_w312", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ec = _load()
compute, render, main = ec.compute, ec.render, ec.main

FULL = {"title": "Pass@k Decay", "description": "eval notebook",
        "url": "https://ex.com/a", "image": "https://ex.com/i.png",
        "site_name": "Portfolio"}


def _rows(desc):
    rows, viols = compute(desc)
    return rows, viols


# ------------------------------------------------------------ default laws


def test_default_descriptor_law():
    rows, viols = _rows(FULL)
    assert viols == []
    assert [(r["kind"], r["key"]) for r in rows] == [
        ("og", "title"), ("og", "description"), ("og", "type"),
        ("og", "url"), ("og", "image"), ("og", "site_name"),
        ("tw", "card"), ("tw", "title"), ("tw", "description"),
        ("tw", "image")]
    assert len(rows) == 10


def test_default_type_and_card_law():
    rows, _ = _rows(FULL)
    og = {r["key"]: r["value"] for r in rows if r["kind"] == "og"}
    tw = {r["key"]: r["value"] for r in rows if r["kind"] == "tw"}
    assert og["type"] == "website"
    assert tw["card"] == "summary_large_image"  # image present


def test_render_exact_first_rows_law():
    body = render(_rows(FULL)[0])
    lines = body.splitlines()
    assert lines[0] == '<meta property="og:title" content="Pass@k Decay">'
    assert lines[6] == ('<meta name="twitter:card"'
                        ' content="summary_large_image">')


def test_trailing_newline_law():
    body = render(_rows(FULL)[0])
    assert body.endswith(">\n") and not body.endswith("\n\n")


def test_empty_render_law():
    assert render([]) == ""


# ------------------------------------------------------------ escape laws


def test_escape_law():
    rows, _ = _rows({**FULL, "title": '<b>"A&Z"</b>'})
    body = render(rows)
    assert ('content="&lt;b&gt;&quot;A&amp;Z&quot;&lt;/b&gt;"') in body
    assert "<b>" not in body


def test_attribute_law():
    body = render(_rows(FULL)[0])
    og_lines = [ln for ln in body.splitlines() if 'property="og:' in ln]
    tw_lines = [ln for ln in body.splitlines() if 'name="twitter:' in ln]
    assert len(og_lines) == 6 and len(tw_lines) == 4
    assert all(ln.startswith("<meta property=") for ln in og_lines)
    assert all(ln.startswith("<meta name=") for ln in tw_lines)


# ------------------------------------------------------------ required law


def test_title_missing_law():
    desc = {k: v for k, v in FULL.items() if k != "title"}
    rows, viols = _rows(desc)
    assert viols == [{"kind": "title_missing", "detail": ""}]
    keys = [(r["kind"], r["key"]) for r in rows]
    assert ("og", "title") not in keys and ("tw", "title") not in keys


def test_url_missing_law():
    desc = {k: v for k, v in FULL.items() if k != "url"}
    rows, viols = _rows(desc)
    assert viols == [{"kind": "url_missing", "detail": ""}]
    assert ("og", "url") not in [(r["kind"], r["key"]) for r in rows]


def test_both_missing_sort_law():
    _, viols = _rows({"site_name": "x"})
    assert [v["kind"] for v in viols] == ["title_missing", "url_missing"]


def test_whitespace_title_counts_missing_law():
    _, viols = _rows({**FULL, "title": "   "})
    assert viols == [{"kind": "title_missing", "detail": ""}]


# ------------------------------------------------------------ type law


def test_type_article_passes_law():
    rows, viols = _rows({**FULL, "type": "article"})
    assert viols == []
    assert [r["value"] for r in rows
            if r["kind"] == "og" and r["key"] == "type"] == ["article"]


def test_type_invalid_defaults_law():
    rows, viols = _rows({**FULL, "type": "banana"})
    assert viols == [{"kind": "type_invalid", "detail": "banana"}]
    assert [r["value"] for r in rows
            if r["kind"] == "og" and r["key"] == "type"] == ["website"]


# ------------------------------------------------------------ card laws


def test_card_derivation_no_image_law():
    desc = {k: v for k, v in FULL.items() if k != "image"}
    rows, viols = _rows(desc)
    assert viols == []
    tw = {r["key"]: r["value"] for r in rows if r["kind"] == "tw"}
    assert tw["card"] == "summary"
    assert "image" not in tw


def test_card_explicit_override_law():
    rows, viols = _rows({**FULL, "twitter_card": "player"})
    assert viols == []
    tw = {r["key"]: r["value"] for r in rows if r["kind"] == "tw"}
    assert tw["card"] == "player"


def test_fallback_mirrors_og_law():
    rows, _ = _rows(FULL)
    og = {r["key"]: r["value"] for r in rows if r["kind"] == "og"}
    tw = {r["key"]: r["value"] for r in rows if r["kind"] == "tw"}
    assert tw["title"] == og["title"]
    assert tw["description"] == og["description"]
    assert tw["image"] == og["image"]


def test_missing_description_omits_both_law():
    desc = {k: v for k, v in FULL.items() if k != "description"}
    rows, viols = _rows(desc)
    assert viols == []
    keys = [(r["kind"], r["key"]) for r in rows]
    assert ("og", "description") not in keys
    assert ("tw", "description") not in keys
    assert len(rows) == 8


# ------------------------------------------------------------ rc laws


def test_rc_happy_path(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps(FULL))
    assert main([str(p)]) == 0


def test_rc_required_fail(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps({"url": "https://ex.com"}))
    assert main([str(p), "--out", str(tmp_path / "o.html")]) == 1


def test_rc_not_object(tmp_path):
    p = tmp_path / "d.json"
    p.write_text('"scalar"')
    assert main([str(p)]) == 2


def test_rc_unreadable(tmp_path):
    assert main([str(tmp_path / "nope.json")]) == 2


def test_rc_no_descriptor(tmp_path):
    assert main([]) == 2


# ------------------------------------------------------------ CLI laws


def test_out_file_and_report_law(tmp_path):
    p = tmp_path / "d.json"
    p.write_text(json.dumps(FULL))
    out = tmp_path / "o.html"
    rc = main([str(p), "--out", str(out), "--report"])
    assert rc == 0
    body = out.read_text()
    payload = json.loads(
        __import__("io").StringIO(
            _capture_stderr(lambda: main([str(p), "--out", str(out),
                                          "--report"]))).read())
    assert payload["schema"] == "l3-portfolio/og-meta-html/v1"
    assert payload["n_meta"] == 10
    assert payload["violations"] == []
    assert payload["html_sha256"] == \
        hashlib.sha256(body.encode("utf-8")).hexdigest()


def _capture_stderr(fn):
    import io
    buf = io.StringIO()
    old = sys.stderr
    sys.stderr = buf
    try:
        fn()
    finally:
        sys.stderr = old
    return buf.getvalue()


def test_determinism_law():
    b1 = render(_rows(FULL)[0])
    b2 = render(_rows(FULL)[0])
    assert b1 == b2


def test_importable_api_shape_law():
    for name in ("compute", "render", "main"):
        assert callable(getattr(ec, name))
