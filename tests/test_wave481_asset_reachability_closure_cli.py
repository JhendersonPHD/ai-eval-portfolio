"""Wave 481 — asset_reachability_closure_cli.py law pins (6 tests).

Fixtures are tiny tmp_path trees; test 6 reads the live repo READ-ONLY.
Pins: A1/A2/A3 + C1/C2 separation (the closure axis W260/W131 never walk),
the four reference forms (page-relative, deployed-root `/x`, absolute
https://host/x og:image, root-name media/x), CSS @import + JS url() chains,
comment-ignored refs, InputLaw family, --strict-advisories, byte-determinism.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "arc", ROOT / "scripts" / "asset_reachability_closure_cli.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def _w(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _fixture(tmp_path: Path) -> Path:
    """site/ + media/ tree with one of every law.

      index.html -> ../media/used.png, site.css (linked, reached)
      site.css   -> @import sub.css + url(img/chart.svg)   (CSS-hop reach)
      island.css -> ../media/island-only.png               (C1 + A2)
      archive/parked.css                                    (C2 advisory island)
      media/orphan.png                                      (A1)
      media/archive/dep.mp4                                 (A3 derelict)
      site/img/gone.svg                                     (A1 — only ref is a comment)
    """
    repo = tmp_path / "repo"
    _w(repo / "site" / "index.html",
       '<img src="../media/used.png" alt="u">'
       '<link rel="stylesheet" href="site.css">')
    _w(repo / "site" / "site.css",
       '/* url(gone.svg) */ @import "sub.css";\n.a{background:url(img/chart.svg)}')
    _w(repo / "site" / "sub.css", '.b{background:url(../media/used.png)}')
    _w(repo / "site" / "island.css", 'x{background:url(../media/island-only.png)}')
    _w(repo / "site" / "archive" / "parked.css", 'y{background:red}')
    _w(repo / "site" / "img" / "chart.svg", "<svg/>")
    _w(repo / "site" / "img" / "gone.svg", "<svg/>")
    for name in ("used.png", "island-only.png", "orphan.png"):
        _w(repo / "media" / name, "PNG" * 8)
    _w(repo / "media" / "archive" / "dep.mp4", "FTYP" * 16)
    return repo


def _run(repo: Path, *extra: str) -> dict:
    j = repo / "out.json"
    rc = mod.main(["--repo", str(repo), "--json-out", str(j), *extra])
    return {"rc": rc, "rep": json.loads(j.read_text(encoding="utf-8"))}


def test_1_laws(tmp_path):
    repo = _fixture(tmp_path)
    r = _run(repo)
    rep = r["rep"]
    by = {(x["law"], x["rel"]) for x in rep["findings"]}
    adv = {(x["law"], x["rel"]) for x in rep["advisories"]}
    assert ("A1", "media/orphan.png") in by
    assert ("A3", "media/archive/dep.mp4") in by
    assert ("C1", "site/island.css") in by
    assert ("C2", "site/archive/parked.css") in adv
    assert ("C1", "site/archive/parked.css") not in by
    # the island-referenced asset is A2 advisory, NOT A1: deleting island.css
    # is what would make it A1; reporting both would double-count the chain.
    assert ("A2", "media/island-only.png") in adv
    assert all(x.get("rel") != "media/island-only.png" for x in rep["findings"])
    # reached via page rel / css hop / @import chain — never a finding
    for gone in ("media/used.png", "site/img/chart.svg", "site/site.css",
                 "site/sub.css"):
        assert all(x.get("rel") != gone for x in rep["findings"] + rep["advisories"])
    # a url() inside /* */ is not an edge: gone.svg stays a real A1
    assert ("A1", "site/img/gone.svg") in by
    assert r["rc"] == 1
    c = rep["summary"]["counts"]
    assert (c["A1"], c["A2"], c["A3"], c["C1"], c["C2"]) == (2, 1, 1, 1, 1)
    # reclaim counts A1+A3 bytes only (orphan.png + dep.mp4 + gone.svg)
    assert rep["summary"]["reclaim_bytes_unreached"] == (
        len("PNG" * 8) + len("FTYP" * 16) + len("<svg/>"))


def test_2_reference_forms(tmp_path):
    """Page-rel, /deployed-root, https://host/x og:image, root-name media/x."""
    repo = tmp_path / "repo"
    _w(repo / "site" / "index.html",
       '<meta property="og:image" content="https://jonathonhendersonphd.com/media/social/og.png">'
       '<img src="/abs/deep.png" srcset="/abs/deep.png 1x, media/wide.png 2x">'
       '<video poster="media/clip-poster.jpg"></video>'
       '<a href="mailto:x@y.z">m</a><img src="data:image/png;base64,AA==">'
       '<link rel="stylesheet" href="s.css">')
    _w(repo / "site" / "s.css", 'a{background:url("/abs/cssroot.png")}')
    _w(repo / "site" / "abs" / "deep.png", "P")
    _w(repo / "site" / "abs" / "cssroot.png", "P")
    _w(repo / "site" / "media" / "wide.png", "P")
    _w(repo / "site" / "media" / "clip-poster.jpg", "P")
    _w(repo / "site" / "media" / "social" / "og.png", "P")
    _w(repo / "media" / "stagewide.png", "P")   # never referenced anywhere
    r = _run(repo)
    rels = {x.get("rel") for x in r["rep"]["findings"]}
    # og:image host path resolves against the DEPLOYED tree (site/…): the
    # alternative reading would manufacture an orphan on a live file.
    assert "site/media/social/og.png" not in rels
    assert "site/abs/deep.png" not in rels
    assert "site/media/wide.png" not in rels
    assert "site/media/clip-poster.jpg" not in rels
    assert "site/abs/cssroot.png" not in rels
    assert "media/stagewide.png" in rels        # the one true orphan
    assert r["rc"] == 1


def test_3_js_island_chain(tmp_path):
    """Reached JS seeds url()+string refs; unreached JS is C1 and its assets
    are A2, never A1."""
    repo = _fixture(tmp_path)
    idx = repo / "site" / "index.html"
    _w(idx, idx.read_text(encoding="utf-8") + '<script src="app.js"></script>')
    _w(repo / "site" / "app.js",
       'const a = url("img/fromjs.svg"); fetch("media/staged.json");'
       'const b = "blob"; const c = "no match here";')
    _w(repo / "site" / "img" / "fromjs.svg", "<svg/>")
    _w(repo / "site" / "media" / "staged.json", "{}")
    _w(repo / "media" / "widget-only.png", "P")
    _w(repo / "site" / "widget.js", 'x = "media/widget-only.png";')
    rep = _run(repo)["rep"]
    by = {(x["law"], x["rel"]) for x in rep["findings"]}
    adv = {(x["law"], x["rel"]) for x in rep["advisories"]}
    assert ("C1", "site/widget.js") in by
    assert ("A2", "media/widget-only.png") in adv
    assert ("A1", "site/img/fromjs.svg") not in by   # reached through JS
    assert ("A1", "site/media/staged.json") not in by  # JS string ref reached
    assert all("blob" not in str(x) and "no match" not in str(x)
               for x in rep["findings"] + rep["advisories"])


def test_4_inputlaw_and_strict_advisories(tmp_path):
    repo = _fixture(tmp_path)
    assert mod.main(["--repo", str(tmp_path / "ghost")]) == 2
    assert mod.main(["--repo", str(repo), "--root", "nowhere"]) == 2
    # zero entry pages
    bare = tmp_path / "bare"
    _w(bare / "site" / "x.css", "a{}")
    _w(bare / "media" / "y.png", "P")
    assert mod.main(["--repo", str(bare)]) == 2
    # clean tree -> rc 0
    clean = tmp_path / "clean"
    _w(clean / "site" / "index.html", '<img src="../media/u.png">')
    _w(clean / "media" / "u.png", "P")
    assert mod.main(["--repo", str(clean)]) == 0
    # island-only tree: C1 finding -> rc 1; naming the island derelict makes
    # it C2+A2 advisory -> rc 0, and --strict-advisories promotes it -> rc 1
    advonly = tmp_path / "adv"
    _w(advonly / "site" / "index.html", "<p>x</p>")
    _w(advonly / "site" / "i.css", 'a{background:url(../media/z.png)}')
    _w(advonly / "media" / "z.png", "P")
    assert mod.main(["--repo", str(advonly)]) == 1
    assert mod.main(["--repo", str(advonly), "--derelict", "site"]) == 0
    assert mod.main(["--repo", str(advonly), "--derelict", "site",
                     "--strict-advisories"]) == 1


def test_5_determinism(tmp_path):
    repo = _fixture(tmp_path)
    hashes = []
    for k in ("a", "b"):
        j = tmp_path / f"{k}.json"
        m = tmp_path / f"{k}.md"
        mod.main(["--repo", str(repo), "--json-out", str(j), "--md-out", str(m)])
        hashes.append((hashlib.md5(j.read_bytes()).hexdigest(),
                       hashlib.md5(m.read_bytes()).hexdigest()))
    assert hashes[0] == hashes[1]
    rep = json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))
    assert rep["schema"] == "l3-portfolio/asset-reachability-closure/v1"
    blob = json.dumps(rep)
    assert str(tmp_path) not in blob          # no absolute-path leakage


def test_6_live_corpus_readonly():
    repo = ROOT
    j = repo / "reports" / "_w481_live.json"
    rc = mod.main(["--repo", str(repo), "--json-out", str(j)])
    rep = json.loads(j.read_text(encoding="utf-8"))
    j.unlink()
    assert rc == 1
    s = rep["summary"]
    assert s["entry_pages"] >= 100 and s["assets"] >= 200
    n_unreached = sum(1 for x in rep["findings"] + rep["advisories"]
                      if x["law"] in ("A1", "A2", "A3"))
    assert s["reached"] + n_unreached == s["assets"]
    laws = {x["law"] for x in rep["findings"] + rep["advisories"]}
    assert "A1" in laws
    # CSS/JS are judged on C1 only — never double-reported as A1/A3, and
    # every asset finding is a real file under a root
    for x in rep["findings"]:
        if x["law"] in ("A1", "A3"):
            assert Path(x["rel"]).suffix.lower() not in (".css", ".js", ".mjs")
            assert (repo / x["rel"]).is_file()
