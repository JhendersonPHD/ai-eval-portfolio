"""Wave 266 — font_preload_coverage_cli laws (F1-F5, A1-A3, resolution, InputLaw)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parent.parent / "scripts"
          / "font_preload_coverage_cli.py")
spec = importlib.util.spec_from_file_location("fpc", SCRIPT)
fpc = importlib.util.module_from_spec(spec)
sys.modules["fpc"] = fpc
spec.loader.exec_module(fpc)


def write(tmp_path, rel, text):
    p = tmp_path / "site" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def page(tmp_path, name, head, body=""):
    return write(tmp_path, name,
                 "<html><head>%s</head><body>%s</body></html>" % (head, body))


def preload(href, extra=""):
    return '<link rel="preload" as="font" href="%s" %s>' % (href, extra)


def face(url, family="Inter"):
    return ("@font-face{font-family:'%s';src:local('X'),url('%s') "
            "format('woff2');}" % (family, url))


def run(tmp_path, *argv):
    return fpc.main(["--repo", str(tmp_path), *argv])


def payload(tmp_path, *argv):
    out = tmp_path / "r.json"
    rc = run(tmp_path, "--json-out", str(out), *argv)
    return rc, json.loads(out.read_text())


def rules(items):
    return sorted((f["rule"], f["page"]) for f in items)


def test_laws_f1_to_f5(tmp_path):
    """orphan preload, missing preload, crossorigin, type, unresolved href."""
    write(tmp_path, "fonts.css",
          face("fonts/ok.woff2") + face("fonts/b.woff2")
          + face("fonts/never-preloaded.woff2"))
    for rel in ("fonts/ok.woff2", "fonts/b.woff2",
                "fonts/never-preloaded.woff2"):
        write(tmp_path, rel, "not-a-real-font")
    page(tmp_path, "index.html",
         '<link rel="stylesheet" href="fonts.css">'
         + preload("fonts/ok.woff2", 'crossorigin type="font/woff2"')
         # F1: preloaded, but no @font-face declares it
         + preload("fonts/ghost.woff2", 'crossorigin type="font/woff2"')
         # F3 + F4: no crossorigin, and a non-font MIME type
         + preload("fonts/b.woff2", 'type="image/png"')
         # F5: local href that resolves to nothing
         + preload("fonts/absent.woff2", "crossorigin"))
    rc, data = payload(tmp_path)
    assert rc == 1
    got = rules(data["findings"])
    assert ("F1 preload_without_face", "index.html") in got
    assert ("F3 crossorigin_missing", "index.html") in got
    assert ("F4 type_mismatch", "index.html") in got
    assert ("F5 preload_unresolved", "index.html") in got
    # F5 and F1 are independent: an unresolvable href is ALSO unmatched
    assert any(f["rule"] == "F1 preload_without_face"
               and "absent.woff2" in f["detail"] for f in data["findings"])
    # F1/F5 details name the offending href, so two F1-class rows are separable
    assert any("ghost.woff2" in f["detail"] for f in data["findings"])
    assert any("absent.woff2" in f["detail"] for f in data["findings"])
    # the correctly-preloaded face raises nothing
    assert not any("ok.woff2" in f["detail"] for f in data["findings"])
    # F2 fires only for a face with NO preload tag at all; b.woff2 IS
    # preloaded (its tag is unhealthy, but the join is on URL, not tag health)
    assert not any("fonts/b.woff2" in f["detail"] for f in data["advisories"])
    assert any(f["rule"] == "F2 face_without_preload"
               and "never-preloaded.woff2" in f["detail"]
               for f in data["advisories"])
    # the join is lexical, so a MISSING asset still joins and does not
    # manufacture a phantom F1 beyond the real F5 pair
    assert data["census"]["font_preloads"] == 4
    assert data["census"]["face_urls"] == 3
    assert data["census"]["face_local_names"] == 3
    # F5 fires only for the two preloads whose file is absent (ghost, absent);
    # b.woff2 exists, so its unhealthy tag costs F3+F4 and nothing else
    assert sum(1 for f in data["findings"]
               if f["rule"] == "F5 preload_unresolved") == 2


def test_crossorigin_valueless_and_token_rel(tmp_path):
    """A bare crossorigin attribute counts; rel is a token list."""
    write(tmp_path, "f.css", face("f.woff2"))
    write(tmp_path, "f.woff2", "not-a-real-font")
    page(tmp_path, "index.html",
         '<link rel="stylesheet" href="f.css">'
         + '<link rel="preload stylesheet" as="font" href="f.woff2" '
           'type="font/woff2" crossorigin>')
    # the face url resolved against f.css's own directory -> site root here,
    # which is also where the page's relative preload href lands
    rc, data = payload(tmp_path)
    assert rc == 0
    assert data["findings"] == []
    assert data["pages"][0]["preloads"][0]["crossorigin"] is True
    # a commented-out preload is not live
    page(tmp_path, "commented.html",
         '<link rel="stylesheet" href="f.css">'
         + "<!-- %s -->" % preload("f.woff2", "crossorigin"))
    rc, data = payload(tmp_path, "--page", "commented.html")
    assert rc == 0
    assert data["census"]["font_preloads"] == 0
    assert data["pages"][0]["faces"]


def test_css_sources_inline_import_and_external(tmp_path):
    """inline <style>, one @import level, external src, non-font preloads."""
    write(tmp_path, "base.css", "@import url('deep.css');")
    write(tmp_path, "deep.css",
          "@font-face{font-family:'D';src:local('DejaVu'),url('deep.woff2');}"
          "@font-face{font-family:'E';"
          "src:url('https://cdn.example.com/e.woff2');}")
    page(tmp_path, "index.html",
         '<link rel="stylesheet" href="base.css">'
         + "<style>%s</style>" % face("inline.woff2")
         + preload("inline.woff2", 'crossorigin type="font/woff2"')
         + '<link rel="preload" as="image" href="poster.webp">')
    rc, data = payload(tmp_path)
    row = data["pages"][0]
    assert {"base.css", "deep.css"} <= set(row["css_sources"])
    assert any(lbl.startswith("inline@") for lbl in row["css_sources"])
    kinds = {f["key"]: f["kind"] for f in row["faces"]}
    assert kinds["deep.woff2"] == "local"
    # a face url resolves against ITS stylesheet's directory, not the page's:
    # deep.css sits at the root here, so both land on the same key
    deep = next(f for f in row["faces"] if f["key"] == "deep.woff2")
    assert deep["source"] == "deep.css"
    assert kinds["https://cdn.example.com/e.woff2"] == "external"
    assert data["census"]["non_font_preloads"] == 1
    # one local() name per @font-face block: deep.css's and the inline block's
    assert data["census"]["face_local_names"] == 2
    assert {f["source"] for f in row["faces"]
            if f["kind"] == "local-name"} == {"deep.css", "inline@1"}
    adv = rules(data["advisories"])
    assert ("A1 as_font_absent", "index.html") in adv
    assert ("A3 external_font_ref", "index.html") in adv
    # an external face with no preload is never F2 (it is an A3 census row)
    assert not any(f["rule"] == "F2 face_without_preload"
                   and "cdn.example.com" in f["detail"]
                   for f in data["advisories"])
    # local() sources are counted as faces but can never be preloaded
    assert any(f["kind"] == "local-name" for f in row["faces"])


def test_input_law_and_strict_advisories(tmp_path):
    """rc 2 for bad repo/root/page/empty corpus; advisories alone stay rc 0."""
    assert fpc.main(["--repo", str(tmp_path / "missing")]) == 2
    assert run(tmp_path, "--root", "nope") == 2
    assert run(tmp_path) == 2                       # zero HTML pages
    page(tmp_path, "index.html", "")
    assert run(tmp_path, "--page", "absent.html") == 2
    assert run(tmp_path) == 0                        # A2 advisory is rc-neutral
    assert run(tmp_path, "--strict-advisories") == 1


def test_live_corpus_is_font_free_and_deterministic(tmp_path):
    """Live site/: zero faces and zero preloads, one A2 row, byte-identical."""
    live = fpc.REPO / "site"
    assert (live / "index.html").is_file()
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    rc = fpc.main(["--json-out", str(a)])
    fpc.main(["--json-out", str(b)])
    assert a.read_bytes() == b.read_bytes()
    data = json.loads(a.read_text())
    assert rc == 0
    assert data["census"]["pages"] == len(list(live.rglob("*.html")))
    assert data["census"]["font_preloads"] == 0
    assert data["findings"] == []
    assert [f["rule"] for f in data["advisories"]] == ["A2 no_web_fonts"]
    # the per-page reachability scan really ran: pages link real stylesheets
    row = next(r for r in data["pages"] if r["page"] == "index.html")
    assert "style.css" in row["css_sources"]
    assert row["unresolved_stylesheets"] == 0
