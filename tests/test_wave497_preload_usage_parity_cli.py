"""Wave 497 — port_preload_usage_parity_cli laws (E1, E2, A1, A2, census,
rc semantics, determinism, read-only guarantee). Offline tmp_path fixtures."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parent.parent / "scripts"
          / "port_preload_usage_parity_cli.py")
spec = importlib.util.spec_from_file_location("pup", SCRIPT)
pup = importlib.util.module_from_spec(spec)
sys.modules["pup"] = pup
spec.loader.exec_module(pup)


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def page(root, name, head, body=""):
    return write(root, name,
                 "<!doctype html><html><head>%s</head><body>%s</body></html>"
                 % (head, body))


def pl(href, as_="font", extra=""):
    return '<link rel="preload" href="%s" as="%s" %s>' % (href, as_, extra)


def run(root, *argv):
    return pup.main(["--repo", str(root), "--root", str(root), *argv])


def payload(root, *argv):
    out = root / "r.json"
    rc = run(root, "--json-out", str(out), "--quiet", *argv)
    return rc, json.loads(out.read_text(encoding="utf-8"))


def laws(items):
    return sorted((f["law"], f["page"], f["line"]) for f in items)


# ---------------------------------------------------------------- E1


def test_e1_dead_preload_same_document(tmp_path):
    page(tmp_path, "p.html", pl("fonts/orphan.woff2"))
    rc, d = payload(tmp_path)
    assert rc == 1 and d["rc"] == 1
    assert laws(d["findings"]) == [("E1", "p.html", 1)]
    assert d["census"]["preloads_error"] == 1


def test_e1_clean_when_css_url_consumes_font(tmp_path):
    """The owned axis: consumer lives in a LINKED stylesheet. W466 U1 reads
    this dead (same-document only); here the graph join saves it."""
    page(tmp_path, "p.html",
         pl("fonts/body.woff2") + '<link rel="stylesheet" href="c.css">')
    write(tmp_path, "c.css",
          "@font-face{font-family:B;src:url(fonts/body.woff2) format('woff2')}")
    rc, d = payload(tmp_path)
    assert rc == 0
    assert d["findings"] == []
    assert d["census"]["preloads_clean"] == 1


def test_e1_imported_sheet_counts_one_level(tmp_path):
    page(tmp_path, "p.html",
         pl("fonts/deep.woff2") + '<link rel="stylesheet" href="a.css">')
    write(tmp_path, "a.css", '@import url("b.css");')
    write(tmp_path, "b.css",
          "@font-face{font-family:D;src:url(fonts/deep.woff2)}")
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1


def test_e1_second_level_import_not_reachable(tmp_path):
    page(tmp_path, "p.html",
         pl("fonts/deeper.woff2") + '<link rel="stylesheet" href="a.css">')
    write(tmp_path, "a.css", '@import url("b.css");')
    write(tmp_path, "b.css", '@import url("c.css");')
    write(tmp_path, "c.css",
          "@font-face{font-family:E;src:url(fonts/deeper.woff2)}")
    rc, d = payload(tmp_path)
    assert rc == 1 and laws(d["findings"]) == [("E1", "p.html", 1)]


def test_e1_css_url_resolves_against_sheet_dir(tmp_path):
    """css/s/sub.css + url(fonts/x.woff2) → key css/s/fonts/x.woff2. The
    preload must carry the SHEET's directory, not the page's."""
    page(tmp_path, "p.html",
         pl("css/s/fonts/x.woff2") +
         '<link rel="stylesheet" href="css/s/sub.css">')
    write(tmp_path, "css/s/sub.css", "@font-face{src:url(fonts/x.woff2)}")
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1


def test_e1_linked_js_literal_demotes_to_a2(tmp_path):
    page(tmp_path, "p.html",
         pl("data/blob.js", as_="script") +
         '<script src="js/app.js"></script>')
    write(tmp_path, "js/app.js", 'fetch("data/blob.js");')
    rc, d = payload(tmp_path)
    assert rc == 0  # advisory only
    assert laws(d["findings"]) == [("A2", "p.html", 1)]
    assert d["census"]["preloads_advisories"] == 1


def test_e1_element_consumers_same_document(tmp_path):
    page(tmp_path, "p.html",
         pl("img/hero.png", as_="image"),
         '<img src="img/hero.png">')
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1


def test_e1_srcset_candidate_joins(tmp_path):
    page(tmp_path, "p.html",
         pl("img/2x.png", as_="image"),
         '<img srcset="img/1x.png 1x, img/2x.png 2x" src="img/1x.png">')
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1


def test_e1_script_src_consumes(tmp_path):
    page(tmp_path, "p.html",
         pl("js/app.js", as_="script") + '<script src="js/app.js"></script>')
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1


def test_e1_stylesheet_link_consumes_style(tmp_path):
    page(tmp_path, "p.html",
         pl("css/main.css", as_="style") +
         '<link rel="stylesheet" href="css/main.css">')
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1


def test_e1_import_consumes_style(tmp_path):
    """preload as=style whose consumer is an @import inside a linked sheet."""
    page(tmp_path, "p.html",
         pl("css/part.css", as_="style") +
         '<link rel="stylesheet" href="css/main.css">')
    write(tmp_path, "css/main.css", '@import url("part.css");')
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1


def test_e1_icon_link_consumes_image(tmp_path):
    page(tmp_path, "p.html",
         pl("favicon.ico", as_="image") +
         '<link rel="icon" href="favicon.ico">')
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1


def test_e1_query_and_fragment_stripped_for_join(tmp_path):
    page(tmp_path, "p.html",
         pl("fonts/b.woff2?v=2") + '<link rel="stylesheet" href="c.css">',)
    write(tmp_path, "c.css", "@font-face{src:url(fonts/b.woff2)}")
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1


def test_e1_url_in_css_comment_is_not_consumer(tmp_path):
    page(tmp_path, "p.html",
         pl("fonts/x.woff2") + '<link rel="stylesheet" href="c.css">')
    write(tmp_path, "c.css", "/* @font-face{src:url(fonts/x.woff2)} */")
    rc, d = payload(tmp_path)
    assert rc == 1 and laws(d["findings"]) == [("E1", "p.html", 1)]


def test_e1_url_in_html_comment_is_not_preload(tmp_path):
    page(tmp_path, "p.html", "<!-- " + pl("fonts/x.woff2") + " -->")
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_total"] == 0


# ---------------------------------------------------------------- E2


def test_e2_style_consumer_vs_script_token(tmp_path):
    page(tmp_path, "p.html",
         pl("css/main.css", as_="script") +
         '<link rel="stylesheet" href="css/main.css">')
    rc, d = payload(tmp_path)
    assert rc == 1
    assert laws(d["findings"]) == [("E2", "p.html", 1)]
    assert "destination" in d["findings"][0]["detail"]


def test_e2_font_consumer_vs_image_token(tmp_path):
    page(tmp_path, "p.html",
         pl("fonts/b.woff2", as_="image") +
         '<link rel="stylesheet" href="c.css">')
    write(tmp_path, "c.css", "@font-face{src:url(fonts/b.woff2)}")
    rc, d = payload(tmp_path)
    assert rc == 1 and laws(d["findings"]) == [("E2", "p.html", 1)]


def test_e2_css_background_url_is_image_destination(tmp_path):
    page(tmp_path, "p.html",
         pl("img/bg.png", as_="font") +
         '<link rel="stylesheet" href="c.css">')
    write(tmp_path, "c.css", "body{background:url(img/bg.png)}")
    rc, d = payload(tmp_path)
    assert rc == 1 and laws(d["findings"]) == [("E2", "p.html", 1)]


def test_e2_modulepreload_script_matches_module(tmp_path):
    page(tmp_path, "p.html",
         '<link rel="modulepreload" href="js/boot.mjs">'
         '<script type="module" src="js/boot.mjs"></script>')
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1
    assert d["findings"][0:1] == []


def test_e2_modulepreload_vs_plain_script_still_clean(tmp_path):
    """modulepreload implies destination script; a classic <script src> is
    also destination script — cache entry matches."""
    page(tmp_path, "p.html",
         '<link rel="modulepreload" href="js/a.js">'
         '<script src="js/a.js"></script>')
    rc, d = payload(tmp_path)
    assert rc == 0 and d["census"]["preloads_clean"] == 1


# ---------------------------------------------------------------- A1 / A2


def test_a1_split_destinations_clean_token(tmp_path):
    page(tmp_path, "p.html",
         pl("fonts/d.woff2") +
         '<img src="fonts/d.woff2">'
         '<link rel="stylesheet" href="c.css">')
    write(tmp_path, "c.css", "@font-face{src:url(fonts/d.woff2)}")
    rc, d = payload(tmp_path)
    assert rc == 0
    assert laws(d["findings"]) == [("A1", "p.html", 1)]
    assert "font,image" in d["findings"][0]["detail"]


def test_a2_strict_advisories_moves_rc(tmp_path):
    page(tmp_path, "p.html",
         pl("data/blob.js", as_="script") +
         '<script src="js/app.js"></script>')
    write(tmp_path, "js/app.js", 'const s = "data/blob.js";')
    rc, _ = payload(tmp_path)
    assert rc == 0
    rc2, d2 = payload(tmp_path, "--strict-advisories")
    assert rc2 == 1 and d2["rc"] == 1 and d2["strict_advisories"] is True


# ---------------------------------------------------------------- census


def test_census_skips(tmp_path):
    # bad_as / no_as_token skips apply only when consumers exist (E1 is
    # token-independent and fires first — a dead preload is dead either way)
    write(tmp_path, "css/m.css", "")
    write(tmp_path, "js/app.js", "")
    page(tmp_path, "p.html",
         pl("https://cdn.example/f.woff2") +
         '<link rel="preload" href="" as="font">' +
         pl("../outside.woff2") +
         pl("js/app.js", as_="notatoken") +
         '<link rel="preload" href="css/m.css">'
         '<script src="js/app.js"></script>'
         '<link rel="stylesheet" href="css/m.css">')
    rc, d = payload(tmp_path)
    c = d["census"]
    assert rc == 0
    assert (c["skipped_external"], c["skipped_empty"], c["skipped_escaped"],
            c["skipped_bad_as"], c["skipped_no_as_token"]) == (1, 1, 1, 1, 1)
    assert c["preloads_total"] == 5
    assert c["preloads_local_judged"] == 0
    assert d["findings"] == []


def test_census_data_uri_url_not_consumer(tmp_path):
    page(tmp_path, "p.html",
         pl("img/i.png", as_="image") +
         '<link rel="stylesheet" href="c.css">')
    write(tmp_path, "c.css", "body{background:url(data:image/png;base64,xx)}")
    rc, d = payload(tmp_path)
    assert rc == 1 and laws(d["findings"]) == [("E1", "p.html", 1)]


# ---------------------------------------------------------------- rc / input


def test_rc2_missing_root(tmp_path):
    assert run(tmp_path, "--root", str(tmp_path / "nope"),
               "--quiet") == 2


def test_rc2_zero_pages(tmp_path):
    (tmp_path / "empty").mkdir()
    assert run(tmp_path, "--root", str(tmp_path / "empty"),
               "--quiet") == 2


def test_rc2_bad_page_arg(tmp_path):
    page(tmp_path, "p.html", "")
    assert run(tmp_path, "--page", str(tmp_path / "ghost.html"),
               "--quiet") == 2


def test_page_selector_overrides_root_scan(tmp_path):
    page(tmp_path, "bad.html", pl("fonts/orphan.woff2"))
    page(tmp_path, "sub/ok.html",
         pl("img/o.png", as_="image") + '<img src="img/o.png">')
    rc, d = payload(tmp_path, "--page", str(tmp_path / "sub/ok.html"))
    assert rc == 0 and d["census"]["pages"] == 1


# ---------------------------------------------------------------- invariants


def test_deterministic_byte_identical(tmp_path):
    page(tmp_path, "p.html",
         pl("css/main.css", as_="script") +
         '<link rel="stylesheet" href="css/main.css">' +
         pl("fonts/x.woff2"))
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    run(tmp_path, "--json-out", str(a), "--quiet")
    run(tmp_path, "--json-out", str(b), "--quiet")
    assert a.read_bytes() == b.read_bytes()


def test_read_only_no_writes(tmp_path):
    page(tmp_path, "p.html",
         pl("fonts/x.woff2") + '<link rel="stylesheet" href="c.css">')
    write(tmp_path, "c.css", "@font-face{src:url(fonts/x.woff2)}")
    before = sorted(
        (str(p.relative_to(tmp_path)),
         hashlib.sha256(p.read_bytes()).hexdigest())
        for p in tmp_path.rglob("*") if p.is_file())
    run(tmp_path, "--quiet")
    after = sorted(
        (str(p.relative_to(tmp_path)),
         hashlib.sha256(p.read_bytes()).hexdigest())
        for p in tmp_path.rglob("*") if p.is_file())
    assert before == after


def test_subprocess_end_to_end(tmp_path):
    page(tmp_path, "p.html", pl("fonts/orphan.woff2"))
    md = tmp_path / "out.md"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path),
         "--md-out", str(md), "--quiet"],
        capture_output=True, text=True, timeout=60)
    assert proc.returncode == 1
    body = md.read_text(encoding="utf-8")
    assert "l3-portfolio/preload-usage-parity/v1" in body
    assert "E1" in body and "fonts/orphan.woff2" in body


def test_no_pages_no_findings_rc0(tmp_path):
    page(tmp_path, "plain.html", "<title>nothing</title>", "<p>text</p>")
    rc, d = payload(tmp_path)
    assert rc == 0
    assert d["census"]["pages"] == 1
    assert d["census"]["preloads_total"] == 0
