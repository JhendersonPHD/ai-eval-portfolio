"""W172 — check_third_party_origins.py behavior pins.

Pure-behavior tests: importlib unique-spec, tmp_path only. No live-census pins
(the live site audit is run by the CLI, not asserted here).
"""
import importlib.util
import json
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "scripts" / "check_third_party_origins.py"


def _load():
    spec = importlib.util.spec_from_file_location("third_party_origins_w172", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


tpo = _load()
audit_html, audit, render_md, main = tpo.audit_html, tpo.audit, tpo.render_md, tpo.main

CSP = '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'">'


def _page(head="", body=""):
    return f"<html><head>{CSP}{head}</head><body>{body}</body></html>"


def _codes(src, allow=None):
    return sorted(f.split()[0] for f in audit_html(src, "p.html", allow)["findings"])


# ------------------------------------------------------------ boundary laws


def test_self_hosted_page_is_clean():
    src = _page('<link rel="stylesheet" href="style.css">'
                '<script src="js/app.js"></script>')
    res = audit_html(src, "p.html")
    assert res["findings"] == [] and res["origins"] == [] and res["advisories"] == []


def test_self_origin_absolute_url_is_allowed():
    src = _page('<link rel="canonical" href="https://jonathonhendersonphd.com/x">'
                '<link rel="stylesheet" href="https://www.jonathonhendersonphd.com/a.css">')
    assert _codes(src) == []


def test_outbound_links_images_and_jsonld_are_never_flagged():
    src = _page('<script type="application/ld+json">'
                '{"url":"https://github.com/x","sameAs":"https://linkedin.com/y"}'
                '</script>',
                '<a href="https://github.com/x">repo</a>'
                '<img src="https://cdn.example.com/i.png" alt="i">'
                '<iframe src="https://youtube.com/embed/z"></iframe>')
    assert _codes(src) == []


def test_comment_content_never_counts():
    src = _page('<!-- <script src="https://cdn.example.com/x.js"></script> -->')
    assert _codes(src) == []


def test_non_http_schemes_are_ignored():
    src = _page('<script src="data:text/javascript,1"></script>')
    assert _codes(src) == []


# ------------------------------------------------------------ load laws


def test_x1_external_script_src():
    src = _page('<script src="https://cdn.jsdelivr.net/npm/x.js"></script>')
    assert _codes(src) == ["X1"]
    assert audit_html(src, "p.html")["origins"] == ["cdn.jsdelivr.net"]


def test_protocol_relative_is_third_party():
    assert _codes(_page('<script src="//cdn.example.com/x.js"></script>')) == ["X1"]


def test_x2_external_stylesheet():
    src = _page('<link rel="stylesheet" href="https://fonts.googleapis.com/a.css">')
    assert _codes(src) == ["X2"]


def test_x2_preload_as_style_is_a_stylesheet_load():
    src = _page('<link rel="preload" as="style" href="https://cdn.example.com/a.css">')
    assert _codes(src) == ["X2"]


def test_x3_external_font():
    src = _page('<link rel="preload" as="font" type="font/woff2" '
                'href="https://fonts.gstatic.com/f.woff2">')
    assert _codes(src) == ["X3"]


def test_x4_external_css_url_in_style_block_and_attribute():
    assert _codes(_page("<style>@font-face{src:url(https://f.example.com/a.woff2)}"
                        "</style>")) == ["X4"]
    assert _codes(_page("", '<div style="background:url(\'https://i.example.com/b.png\')">'
                         "</div>")) == ["X4"]


def test_x4_css_import():
    assert _codes(_page('<style>@import "https://cdn.example.com/a.css";</style>')) == ["X4"]


def test_x5_preconnect_and_dns_prefetch():
    for rel in ("preconnect", "dns-prefetch", "modulepreload"):
        src = _page(f'<link rel="{rel}" href="https://www.google-analytics.com">')
        assert _codes(src) == ["X5"], rel


def test_port_is_reported_with_origin():
    src = _page('<script src="https://cdn.example.com:8443/x.js"></script>')
    assert audit_html(src, "p.html")["origins"] == ["cdn.example.com:8443"]


def test_laws_compose_and_each_load_reported_once():
    src = _page('<script src="https://a.example.com/x.js"></script>'
                '<script src="https://a.example.com/y.js"></script>'
                '<link rel="stylesheet" href="https://b.example.com/a.css">')
    res = audit_html(src, "p.html")
    assert _codes(src) == ["X1", "X1", "X2"]
    assert res["origins"] == ["a.example.com", "b.example.com"]


def test_allow_argument_extends_self_origin():
    src = _page('<script src="https://cdn.example.com/x.js"></script>')
    assert _codes(src, allow=tpo.DEFAULT_ALLOW + ("cdn.example.com",)) == []


# ------------------------------------------------------------ CSP advisory


def test_c1_is_advisory_not_a_finding():
    res = audit_html("<html><body><p>x</p></body></html>", "p.html")
    assert res["findings"] == []
    assert res["advisories"] == ["C1 csp_meta_missing"]
    assert res["csp_meta"] is False


def test_csp_meta_detection_is_case_insensitive():
    res = audit_html('<html><head><META HTTP-EQUIV="Content-Security-Policy" '
                     'content="default-src \'self\'"></head></html>', "p.html")
    assert res["advisories"] == [] and res["csp_meta"] is True


def test_advisory_does_not_change_rc(tmp_path):
    root = tmp_path / "site"
    root.mkdir(parents=True)
    (root / "a.html").write_text("<html><body>x</body></html>", encoding="utf-8")
    assert main(["--root", str(root), "--quiet"]) == 0


def test_fragment_without_html_tag_is_skipped():
    res = audit_html("<style>i{a:b}</style>", "scratch.html")
    assert res["skipped"] is True and res["findings"] == [] and res["advisories"] == []


# ------------------------------------------------------------ audit + CLI


def _site(tmp_path, pages):
    root = tmp_path / "site"
    root.mkdir(parents=True)
    for name, src in pages.items():
        (root / name).write_text(src, encoding="utf-8")
    return root


def test_audit_aggregates_origins_and_skips(tmp_path):
    root = _site(tmp_path, {
        "a.html": _page('<script src="https://cdn.example.com/x.js"></script>'),
        "b.html": _page('<script src="https://cdn.example.com/y.js"></script>'),
        "frag.html": "<p>x</p>",
    })
    res = audit(root)
    assert res["schema"] == "l3-portfolio/third-party-origins/v1"
    assert res["scanned"] == 2 and res["skipped"] == ["frag.html"]
    assert res["by_law"] == {"X1": 2}
    assert res["origins"] == {"cdn.example.com": ["a.html", "b.html"]}
    assert len(res["advisories"]) == 0


def test_audit_is_deterministic(tmp_path):
    root = _site(tmp_path, {"b.html": _page('<link rel="preconnect" href="https://x.io">')})
    assert audit(root) == audit(root)


def test_render_md_shape(tmp_path):
    root = _site(tmp_path, {
        "b.html": _page('<script src="https://cdn.example.com/x.js"></script>'),
        "f.html": "<p>x</p>",
    })
    md = render_md(audit(root))
    assert md.startswith("# Third-party script / font / stylesheet origin audit")
    assert "Boundary: resource loads only" in md
    assert "| origin | pages |" in md and "X1 external_script_src" in md
    assert "Advisories (do not affect rc)" in md
    assert "Skipped (no `<html>` tag)" in md
    assert md.endswith("\n") and not md.endswith("\n\n")


def test_cli_rc_and_outputs(tmp_path, capsys):
    clean = _site(tmp_path / "c", {"a.html": _page()})
    assert main(["--root", str(clean), "--quiet"]) == 0
    dirty = _site(tmp_path / "d", {"a.html": _page('<script src="https://c.io/x.js"></script>')})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    assert main(["--root", str(dirty), "--md", str(md),
                 "--json", str(js), "--quiet"]) == 2
    assert "X1 external_script_src" in md.read_text(encoding="utf-8")
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/third-party-origins/v1"
    assert payload["origins"] == {"c.io": ["a.html"]}
    assert capsys.readouterr().out == ""


def test_cli_bad_root_rc1(tmp_path, capsys):
    assert main(["--root", str(tmp_path / "nope")]) == 1
    assert "root not a directory" in capsys.readouterr().err
