"""W174 — check_breadcrumb_jsonld.py behavior pins.

Pure-behavior tests: importlib unique-spec, tmp_path fixtures only (tiny
synthetic HTML pages + inline JSON-LD). No live-census pins.
"""
import importlib.util
import json
import sys
from pathlib import Path
TOOL = Path(__file__).resolve().parent / "scripts" / "check_breadcrumb_jsonld.py"


def _load():
    spec = importlib.util.spec_from_file_location("breadcrumb_jsonld_w174", TOOL)
    mod = importlib.util.module_from_spec(spec)
    # dataclasses introspects sys.modules[cls.__module__]; an unregistered
    # unique-spec module makes that None, so register before exec.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


bcj = _load()
audit_site, judge_page, render_md, main = (bcj.audit_site, bcj.judge_page,
                                           bcj.render_md, bcj.main)
canonical_key = bcj.canonical_key
ALLOW = ("example.com", "www.example.com")


# --------------------------------------------------------------------------
# fixtures
# --------------------------------------------------------------------------
def _site(tmp_path, pages):
    """Write ``{relpath: html}`` under ``tmp_path/site`` and return the root."""
    root = tmp_path / "site"
    for rel, body in pages.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return root


def _nav(crumbs):
    """A live-shaped breadcrumb nav: <nav aria-label=Breadcrumb><ol><li> with
    aria-hidden separators and a link-free aria-current last crumb."""
    lis = []
    for i, c in enumerate(crumbs):
        sep = '<span class="cs-crumb-sep" aria-hidden="true">/</span>' if i else ""
        inner = (f'<span aria-current="page">{c["name"]}</span>'
                 if c.get("href") is None else
                 f'<a href="{c["href"]}">{c["name"]}</a>')
        lis.append(f"<li>{sep}{inner}</li>")
    return ('<nav class="cs-crumb" aria-label="Breadcrumb"><div class="wrap"><ol>'
            + "".join(lis) + "</ol></div></nav>")


def _ld(items, *, at_graph=False, type_="BreadcrumbList", raw=None):
    """A BreadcrumbList <script> block. ``items`` are dicts with name/url and
    optional position/item/object_form overrides."""
    if raw is not None:
        return f'<script type="application/ld+json">{raw}</script>'
    elements = []
    for i, it in enumerate(items):
        el = {"position": it.get("position", i + 1)}
        url = it.get("url")
        if it.get("object_form"):
            el["item"] = {"@id": url, "name": it.get("name", "")}
        elif url is not None:
            el["item"] = url
        if it.get("name") is not None and not it.get("object_form"):
            el["name"] = it["name"]
        if it.get("extra"):
            el.update(it["extra"])
        elements.append(el)
    node = {"@context": "https://schema.org", "@type": type_,
            "itemListElement": elements}
    doc = {"@graph": [node]} if at_graph else node
    return '<script type="application/ld+json">' + json.dumps(doc) + "</script>"


def _codes(rows):
    return sorted(r["code"] for r in rows)


def _row(rep, page):
    return next(r for r in rep["page_rows"] if r["page"] == page)


def _advisories_for(rep, page):
    return [a for a in rep["advisories"] if a["page"] == page]


def _report(tmp_path, pages, ensure=("index.html",), **kw):
    """Write ``pages`` plus ``ensure`` stub pages under tmp_path/site, then
    audit. A real site always has an index, so crumb targets resolve."""
    merged = {p: "<html><body>stub</body></html>" for p in ensure}
    merged.update(pages)
    root = _site(tmp_path, merged)
    return audit_site(root, kw.get("glob", "**/*.html"),
                      tuple(kw.get("allow", ALLOW)))


# --------------------------------------------------------------------------
# B1 — visible nav without JSON-LD (the live shape)
# --------------------------------------------------------------------------
def test_nav_without_jsonld_is_b1(tmp_path):
    rep = _report(tmp_path, {"case-studies/cs25.html": (
        "<html><body>"
        + _nav([{"name": "Home", "href": "../index.html"},
                {"name": "Case Studies", "href": "../index.html#studies"},
                {"name": "CS 25"}])
        + "</body></html>")})
    assert rep["pages_with_nav"] == 1
    assert rep["pages_with_breadcrumb_jsonld"] == 0
    assert _codes(rep["findings"]) == ["breadcrumb_jsonld_missing"]
    assert rep["by_law"] == {"B1": 1}
    assert "CS 25" in rep["findings"][0]["detail"]


def test_nav_plus_matching_jsonld_is_clean(tmp_path):
    rep = _report(tmp_path, {"cs25.html": (
        "<html><body>"
        + _nav([{"name": "Home", "href": "/index.html"},
                {"name": "CS 25", "href": None}])
        + _ld([{"name": "Home", "url": "/index.html"},
               {"name": "CS 25", "url": "/cs25.html"}])
        + "</body></html>")})
    assert _row(rep, "cs25.html")["findings"] == 0
    assert _row(rep, "cs25.html")["advisories"] == 0
    assert rep["pages_with_breadcrumb_jsonld"] == 1
    assert rep["crumbs_total"] == 4          # 2 nav + 2 jsonld


def test_object_form_item_is_accepted(tmp_path):
    rep = _report(tmp_path, {"cs25.html": (
        "<html><body>"
        + _ld([{"name": "Home", "url": "/index.html", "object_form": True},
               {"name": "CS 25", "url": "/cs25.html", "object_form": True}])
        + "</body></html>")})
    assert _row(rep, "cs25.html")["findings"] == 0
    assert rep["crumbs_total"] == 2


# --------------------------------------------------------------------------
# A4 — nav / JSON-LD parity
# --------------------------------------------------------------------------
def test_nav_jsonld_name_mismatch_is_a4(tmp_path):
    rep = _report(tmp_path, {"cs25.html": (
        "<html><body>"
        + _nav([{"name": "Home", "href": "/index.html"},
                {"name": "CS 25", "href": None}])
        + _ld([{"name": "Home", "url": "/index.html"},
               {"name": "Case Study 25", "url": "/cs25.html"}])
        + "</body></html>")})
    assert _row(rep, "cs25.html")["findings"] == 0
    adv = _advisories_for(rep, "cs25.html")
    assert _codes(adv) == ["nav_jsonld_crumb_mismatch"]
    assert adv[0]["nav"] == ["Home", "CS 25"]
    assert adv[0]["jsonld"] == ["Home", "Case Study 25"]


def test_nav_jsonld_count_mismatch_is_a4(tmp_path):
    rep = _report(tmp_path, {"cs25.html": (
        "<html><body>"
        + _nav([{"name": "Home", "href": "/index.html"},
                {"name": "Middle", "href": "/middle.html"},
                {"name": "CS 25", "href": None}])
        + _ld([{"name": "Home", "url": "/index.html"},
               {"name": "CS 25", "url": "/cs25.html"}])
        + "</body></html>")})
    assert "nav_jsonld_crumb_mismatch" in _codes(rep["advisories"])


def test_name_parity_is_case_and_space_insensitive(tmp_path):
    rep = _report(tmp_path, {"cs25.html": (
        "<html><body>"
        + _nav([{"name": "Home", "href": "/index.html"},
                {"name": "CS  25", "href": None}])
        + _ld([{"name": "home", "url": "/index.html"},
               {"name": "cs 25", "url": "/cs25.html"}])
        + "</body></html>")})
    assert _row(rep, "cs25.html")["advisories"] == 0


# --------------------------------------------------------------------------
# B2 / B3 / B4 — itemListElement shape and position ordering
# --------------------------------------------------------------------------
def test_itemListElement_missing_is_b2(tmp_path):
    body = ('<script type="application/ld+json">{"@context":"https://schema.org",'
            '"@type":"BreadcrumbList"}</script>')
    rep = _report(tmp_path, {"cs25.html": "<html><body>" + body + "</body></html>"})
    assert _codes(rep["findings"]) == ["itemListElement_invalid"]
    assert rep["findings"][0]["observed"] == "absent"


def test_itemListElement_empty_is_b2(tmp_path):
    rep = _report(tmp_path, {"cs25.html": _ld([])})
    assert _codes(rep["findings"]) == ["itemListElement_invalid"]
    assert rep["findings"][0]["observed"] == "empty"


def test_itemListElement_not_a_list_is_b2(tmp_path):
    body = ('<script type="application/ld+json">{"@type":"BreadcrumbList",'
            '"itemListElement":{"position":1}}</script>')
    rep = _report(tmp_path, {"cs25.html": "<html><body>" + body + "</body></html>"})
    assert _codes(rep["findings"]) == ["itemListElement_invalid"]
    assert rep["findings"][0]["observed"] == "dict"


def test_position_gap_and_duplicate_is_b3(tmp_path):
    rep = _report(tmp_path, {"cs25.html": _ld([
        {"name": "Home", "url": "/index.html", "position": 1},
        {"name": "Mid", "url": "/index.html", "position": 1},
        {"name": "CS 25", "url": "/cs25.html", "position": 3}])})
    assert "position_not_1_based" in _codes(rep["findings"])
    assert rep["findings"][0]["positions"] == [1, 1, 3]


def test_position_missing_or_non_integer_is_b3(tmp_path):
    body = ('<script type="application/ld+json">{"@type":"BreadcrumbList",'
            '"itemListElement":[{"name":"Home","item":"/index.html"},'
            '{"name":"CS 25","item":"/cs25.html","position":"two"}]}</script>')
    rep = _report(tmp_path, {"cs25.html": "<html><body>" + body + "</body></html>"})
    assert "position_not_1_based" in _codes(rep["findings"])


def test_numeric_string_position_is_accepted(tmp_path):
    body = ('<script type="application/ld+json">{"@type":"BreadcrumbList",'
            '"itemListElement":[{"name":"Home","item":"/index.html","position":"1"},'
            '{"name":"CS 25","item":"/cs25.html","position":"2"}]}</script>')
    rep = _report(tmp_path, {"cs25.html": "<html><body>" + body + "</body></html>"})
    assert _row(rep, "cs25.html")["findings"] == 0
    rows = [r for r in rep["crumb_rows"] if r["page"] == "cs25.html"]
    assert rows[0]["position"] == 1


def test_element_order_vs_declared_position_is_b4(tmp_path):
    rep = _report(tmp_path, {"cs25.html": _ld([
        {"name": "CS 25", "url": "/cs25.html", "position": 2},
        {"name": "Home", "url": "/index.html", "position": 1}])})
    assert "position_order_mismatch" in _codes(rep["findings"])
    assert "position_not_1_based" not in _codes(rep["findings"])


# --------------------------------------------------------------------------
# B5 / B6 / B7 — crumb URLs and names
# --------------------------------------------------------------------------
def test_item_url_missing_is_b5(tmp_path):
    body = ('<script type="application/ld+json">{"@type":"BreadcrumbList",'
            '"itemListElement":[{"name":"Home","position":1},'
            '{"name":"CS 25","item":"/cs25.html","position":2}]}</script>')
    rep = _report(tmp_path, {"cs25.html": "<html><body>" + body + "</body></html>"})
    b5 = [f for f in rep["findings"] if f["law"] == "B5"]
    assert len(b5) == 1 and b5[0]["crumb_index"] == 0


def test_non_http_scheme_is_b5(tmp_path):
    rep = _report(tmp_path, {"cs25.html": _ld([
        {"name": "Mail", "url": "mailto:me@example.com"},
        {"name": "CS 25", "url": "/cs25.html"}])})
    b5 = [f for f in rep["findings"] if f["law"] == "B5"]
    assert len(b5) == 1 and b5[0]["crumb_index"] == 0
    assert not [f for f in rep["findings"] if f["law"] == "B6"]


def test_protocol_relative_url_is_b5(tmp_path):
    rep = _report(tmp_path, {"cs25.html": _ld([
        {"name": "CDN", "url": "//cdn.example.com/x.html"},
        {"name": "CS 25", "url": "/cs25.html"}])})
    assert [f["law"] for f in rep["findings"] if f["law"] == "B5"] == ["B5"]


def test_dead_crumb_is_b6(tmp_path):
    rep = _report(tmp_path, {"cs25.html": _ld([
        {"name": "Home", "url": "/index.html"},
        {"name": "Ghost", "url": "/nowhere/ghost.html"},
        {"name": "CS 25", "url": "/cs25.html"}])})
    b6 = [f for f in rep["findings"] if f["law"] == "B6"]
    assert len(b6) == 1 and b6[0]["url"] == "/nowhere/ghost.html"


def test_every_url_form_resolves(tmp_path):
    """Root-relative, page-relative, directory, extensionless, absolute
    self-host and index.html equivalence all resolve to a real file."""
    root = _site(tmp_path, {
        "index.html": "<html><body>home</body></html>",
        "cases/index.html": "<html><body>cases</body></html>",
        "cases/h3.html": "<html><body>h3</body></html>",
        "cs25.html": "<html><body>x</body></html>",
    })
    forms = {
        "/index.html": "index.html",
        "/": "index.html",
        "index.html": "index.html",
        "/cases/": "cases/index.html",
        "/cases/h3": "cases/h3.html",
        "https://example.com/cases/h3.html": "cases/h3.html",
        "https://example.com/cases/h3.html#top": "cases/h3.html",
        "/cs25.html": "cs25.html",
    }
    for value, expect in forms.items():
        key, off = canonical_key(value, "cs25.html", root, ALLOW)
        assert key == expect, (value, key, expect)
        assert off is False


def test_page_relative_crumb_resolves(tmp_path):
    root = _site(tmp_path, {"index.html": "<html></html>",
                            "case-studies/cs25.html": "<html></html>"})
    key, _ = canonical_key("../index.html", "case-studies/cs25.html", root, ALLOW)
    assert key == "index.html"


def test_off_origin_crumb_is_recorded_not_flagged(tmp_path):
    rep = _report(tmp_path, {"cs25.html": _ld([
        {"name": "Partner", "url": "https://other.example.org/x.html"},
        {"name": "CS 25", "url": "/cs25.html"}])})
    assert not [f for f in rep["findings"] if f["law"] in ("B5", "B6")]
    row = [r for r in rep["crumb_rows"] if r["off_origin"]]
    assert len(row) == 1 and row[0]["canonical"] == "x.html"


def test_crumb_name_missing_is_b7(tmp_path):
    body = ('<script type="application/ld+json">{"@type":"BreadcrumbList",'
            '"itemListElement":[{"name":"Home","item":"/index.html","position":1},'
            '{"item":"/cs25.html","position":2}]}</script>')
    rep = _report(tmp_path, {"cs25.html": "<html><body>" + body + "</body></html>"})
    b7 = [f for f in rep["findings"] if f["law"] == "B7"]
    assert len(b7) == 1 and b7[0]["crumb_index"] == 1


# --------------------------------------------------------------------------
# B8 — the trail ends on the current page
# --------------------------------------------------------------------------
def test_last_crumb_not_current_page_is_b8(tmp_path):
    rep = _report(tmp_path, {"cs25.html": _ld([
        {"name": "Home", "url": "/index.html"},
        {"name": "Case Studies", "url": "/cases/index.html"}])},
        ensure=("index.html", "cases/index.html"))
    b8 = [f for f in rep["findings"] if f["law"] == "B8"]
    assert len(b8) == 1
    assert b8[0]["resolved"] == "cases/index.html"


def test_last_crumb_self_reference_forms_are_clean(tmp_path):
    for value in ("/cs25.html", "cs25.html", "./cs25.html",
                  "https://example.com/cs25.html", "/cs25.html#deep"):
        rep = _report(tmp_path, {"cs25.html": _ld([
            {"name": "Home", "url": "/index.html"},
            {"name": "CS 25", "url": value}])})
        assert _row(rep, "cs25.html")["findings"] == 0, (value, rep["findings"])


def test_last_crumb_without_url_is_b8(tmp_path):
    body = ('<script type="application/ld+json">{"@type":"BreadcrumbList",'
            '"itemListElement":[{"name":"Home","item":"/index.html","position":1},'
            '{"name":"CS 25","position":2}]}</script>')
    rep = _report(tmp_path, {"cs25.html": "<html><body>" + body + "</body></html>"})
    b8 = [f for f in rep["findings"] if f["law"] == "B8"]
    assert len(b8) == 1 and "carries no URL" in b8[0]["detail"]


# --------------------------------------------------------------------------
# A1 / A2 / A3 / A5 — advisories
# --------------------------------------------------------------------------
def test_hierarchy_not_nested_is_a1(tmp_path):
    rep = _report(tmp_path, {"cs25.html": _ld([
        {"name": "Cases", "url": "/cases/index.html"},
        {"name": "Tools", "url": "/tools/index.html"},
        {"name": "CS 25", "url": "/cs25.html"}])},
        ensure=("index.html", "cases/index.html", "tools/index.html"))
    a1 = [a for a in rep["advisories"] if a["law"] == "A1"]
    assert [(a["child"], a["parent"]) for a in a1] == [
        ("tools/index.html", "cases/index.html"),
        ("cs25.html", "tools/index.html")]
    assert _row(rep, "cs25.html")["findings"] == 0


def test_nested_hierarchy_is_silent(tmp_path):
    rep = _report(tmp_path, {"cases/h3/index.html": _ld([
        {"name": "Home", "url": "/index.html"},
        {"name": "Cases", "url": "/cases/index.html"},
        {"name": "H3", "url": "/cases/h3/index.html"}])},
        ensure=("index.html", "cases/index.html"))
    row = _row(rep, "cases/h3/index.html")
    assert row["advisories"] == 0
    assert row["findings"] == 0


def test_root_parent_never_triggers_a1(tmp_path):
    trail = [{"name": "Home", "url": "/"},
             {"name": "Anything", "url": "/thing.html"},
             {"name": "CS 25", "url": "/cs25.html"}]
    rep = _report(tmp_path, {"cs25.html": _ld(trail)})
    assert not [a for a in rep["advisories"] if a["law"] == "A1"]


def test_duplicated_breadcrumb_list_is_a2(tmp_path):
    rep = _report(tmp_path, {"cs25.html": (
        _ld([{"name": "Home", "url": "/index.html"},
             {"name": "CS 25", "url": "/cs25.html"}])
        + _ld([{"name": "Home", "url": "/index.html"},
               {"name": "CS 25", "url": "/cs25.html"}]))})
    assert _codes(_advisories_for(rep, "cs25.html")) == ["breadcrumb_list_duplicated"]
    assert rep["pages_with_breadcrumb_jsonld"] == 1


def test_no_breadcrumb_signal_is_a3(tmp_path):
    rep = _report(tmp_path, {"plain.html": "<html><body><p>no trail</p></body></html>"})
    assert _codes(_advisories_for(rep, "plain.html")) == ["no_breadcrumb_signal"]
    assert rep["findings_total"] == 0


def test_invalid_ldjson_is_a5(tmp_path):
    rep = _report(tmp_path, {"cs25.html": _ld(None, raw='{"@type": ')})
    assert "ld_json_parse_error" in _codes(_advisories_for(rep, "cs25.html"))
    assert rep["pages_with_breadcrumb_jsonld"] == 0


def test_graph_recursion_finds_nested_breadcrumb(tmp_path):
    rep = _report(tmp_path, {"cs25.html": (
        '<script type="application/ld+json">' + json.dumps({
            "@context": "https://schema.org",
            "@graph": [
                {"@type": "TechArticle", "headline": "x"},
                {"@type": "BreadcrumbList", "itemListElement": [
                    {"position": 1, "name": "Home", "item": "/index.html"},
                    {"position": 2, "name": "CS 25", "item": "/cs25.html"}]}]})
        + "</script>")})
    assert rep["pages_with_breadcrumb_jsonld"] == 1
    assert _row(rep, "cs25.html")["findings"] == 0


def test_type_list_form_is_matched(tmp_path):
    body = ('<script type="application/ld+json">{"@type":["BreadcrumbList",'
            '"Thing"],"itemListElement":[{"position":1,"name":"Home",'
            '"item":"/index.html"}]}</script>')
    rep = _report(tmp_path, {"index.html": "<html><body>" + body + "</body></html>"})
    assert rep["pages_with_breadcrumb_jsonld"] == 1


# --------------------------------------------------------------------------
# nav extraction detail
# --------------------------------------------------------------------------
def test_aria_hidden_separator_is_not_a_crumb_name(tmp_path):
    """The live nav renders '<span aria-hidden="true">/</span>' between crumbs;
    its glyph must not leak into the crumb name."""
    rep = _report(tmp_path, {"cs25.html": (
        "<html><body>"
        + _nav([{"name": "Home", "href": "/index.html"},
                {"name": "CS 25", "href": None}])
        + "</body></html>")})
    names = [r["name"] for r in rep["crumb_rows"] if r["source"] == "nav"]
    assert names == ["Home", "CS 25"]
    assert rep["findings"][0]["nav_crumbs"] == 2


def test_entities_in_crumb_names_are_decoded(tmp_path):
    rep = _report(tmp_path, {"cs25.html": (
        "<html><body>"
        + _nav([{"name": "CS 25 &mdash; Local Pool", "href": None}])
        + "</body></html>")})
    assert rep["crumb_rows"][0]["name"] == "CS 25 — Local Pool"


def test_nav_outside_breadcrumb_label_is_ignored(tmp_path):
    rep = _report(tmp_path, {"cs25.html": (
        '<nav aria-label="Sections"><ol><li><a href="/x.html">X</a></li></ol></nav>'
        "<html><body></body></html>")})
    assert rep["pages_with_nav"] == 0
    assert _codes(_advisories_for(rep, "cs25.html")) == ["no_breadcrumb_signal"]


# --------------------------------------------------------------------------
# report / CLI contract
# --------------------------------------------------------------------------
def test_scope_breakdown_and_glob_default(tmp_path):
    root = _site(tmp_path, {"index.html": "<html></html>",
                            "case-studies/cs25.html": "<html></html>"})
    rep = audit_site(root, "**/*.html", ALLOW)
    assert rep["pages"] == 2 and rep["pages_root"] == 1 and rep["pages_subtree"] == 1
    assert [r["page"] for r in rep["page_rows"]] == [
        "case-studies/cs25.html", "index.html"]      # sorted, subtree included
    root_only = audit_site(root, "*.html", ALLOW)
    assert root_only["pages_subtree"] == 0 and root_only["pages_root"] == 1


def test_exit_codes(tmp_path):
    root = _site(tmp_path, {"index.html": "<html></html>"})
    assert main(["--root", str(root), "--quiet"]) == 0        # A3 advisory only
    findings_root = _site(tmp_path / "f", {"cs25.html": _nav(
        [{"name": "Home", "href": "/index.html"}, {"name": "CS 25"}])})
    assert main(["--root", str(findings_root), "--quiet"]) == 2
    assert main(["--root", str(tmp_path / "missing"), "--quiet"]) == 1


def test_reports_are_written_and_deterministic(tmp_path):
    root = _site(tmp_path, {"cs25.html": _nav(
        [{"name": "Home", "href": "/index.html"}, {"name": "CS 25"}])})
    md_a, js_a = tmp_path / "a.md", tmp_path / "a.json"
    md_b, js_b = tmp_path / "b.md", tmp_path / "b.json"
    main(["--root", str(root), "--quiet", "--md", str(md_a), "--json", str(js_a)])
    main(["--root", str(root), "--quiet", "--md", str(md_b), "--json", str(js_b)])
    assert md_a.read_text() == md_b.read_text()
    assert js_a.read_text() == js_b.read_text()
    doc = json.loads(js_a.read_text())
    assert doc["schema"] == "l3-portfolio/breadcrumb-jsonld/v1"
    assert doc["allow_hosts"] == list(ALLOW) or doc["allow_hosts"] == list(
        bcj.DEFAULT_ALLOW)
    md = render_md(doc)
    assert "BreadcrumbList hierarchy audit" in md
    assert "breadcrumb_jsonld_missing" in md
    assert "Pages carrying a visible breadcrumb nav" in md


def test_custom_allow_host_is_honoured(tmp_path):
    root = _site(tmp_path, {"cs25.html": _ld([
        {"name": "Partner", "url": "https://other.example.org/x.html"},
        {"name": "CS 25", "url": "/cs25.html"}])})
    strict = audit_site(root, "**/*.html", ("example.com",))
    loose = audit_site(root, "**/*.html", ("example.com", "other.example.org"))
    assert strict["crumb_rows"][0]["off_origin"] is True
    assert loose["crumb_rows"][0]["off_origin"] is False
