"""W210 pins — check_canonical_https_consistency.py (canonical identity parity).

5 tests: cross-channel origin fork + feed-syndication A2 routing; slash fork
with channel-count law; census never-fired + rc stays 0; parser robustness
(attr order / quotes / comment+script-blanked fakes / relative resolution /
index collapse); CLI rc ladder + determinism + read-only proof.
"""
import hashlib
import importlib.util
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "w210", ROOT / "scripts" / "check_canonical_https_consistency.py")
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)

BASE = "https://jonathonhendersonphd.com"


def _site(root, pages, sitemap=None, feed=None):
    d = pathlib.Path(root) / "site"
    d.mkdir(parents=True, exist_ok=True)
    for name, html in pages.items():
        (d / name).write_text(html, encoding="utf-8")
    if sitemap is not None:
        (d / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    if feed is not None:
        (d / "feed.xml").write_text(feed, encoding="utf-8")
    return d


def _sm(urls):
    return ('<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/'
            'schemas/sitemap/0.9">'
            + "".join("<url><loc>%s</loc></url>" % u for u in urls)
            + "</urlset>")


def _page(canon, og=None):
    og_tag = ('<meta property="og:url" content="%s">' % og) if og else ""
    return ('<!doctype html><html><head><link rel="canonical" href="%s">%s'
            "</head><body>x</body></html>" % (canon, og_tag))


def test_c1_origin_fork_and_feed_syndication_exempt(tmp_path):
    d = _site(tmp_path, {
        "a.html": _page("%s/a.html" % BASE, "%s/a.html" % BASE),
        "b.html": _page("http://old.example.com/b.html", "https://evil.test/b.html"),
    }, _sm(["%s/a.html" % BASE, "%s/b.html" % BASE]),
        feed=('<feed><link rel="self" href="%s/feed.xml"/>'
              '<entry><link rel="alternate" type="text/html" '
              'href="https://github.com/o/r/blob/main/notes.md"/></entry>'
              "</feed>" % BASE))
    ident, findings, advisories, census = mod.scan(str(d), False)
    assert census["dominant_origin"] == BASE
    assert sorted((f["code"], f["channel"]) for f in findings) == [
        ("C1", "canonical"), ("C1", "og:url")]
    assert {f["stat"] for f in findings} == {
        "http://old.example.com/b.html", "https://evil.test/b.html"}
    # off-origin feed alternate is legitimate syndication -> A2, never C1
    assert [a["code"] for a in advisories] == ["A2"]
    assert len(ident) == 7  # 4 page + 2 loc + 1 feed alternate


def test_c2_slash_fork_channel_count_law(tmp_path):
    d = _site(tmp_path, {
        "x.html": _page("%s/x.html" % BASE, "%s/x.html" % BASE),
        "y.html": _page("%s/y.html/" % BASE, "%s/y.html/" % BASE),
    }, _sm(["%s/x.html/" % BASE, "%s/y.html/" % BASE]))
    _ident, findings, _adv, _c = mod.scan(str(d), False)
    c2 = [f for f in findings if f["code"] == "C2"]
    assert len(c2) == 3 and {f["logical_path"] for f in c2} == {"/x.html"}
    assert all(f["logical_path"] != "/y.html" for f in findings)
    # agreeing single-channel style across all pages -> zero C2
    d2 = _site(tmp_path / "s2", {"x.html": _page("%s/x.html" % BASE,
                                                 "%s/x.html" % BASE)},
               _sm(["%s/x.html" % BASE]))
    _, f2, _, _ = mod.scan(str(d2), False)
    assert f2 == []


def test_census_never_fires_and_rc_zero(tmp_path):
    d = _site(tmp_path, {
        "a.html": _page("%s/a.html" % BASE),  # og:url missing (W282's finding)
        "b.html": _page("%s/b.html" % BASE, "%s/b.html" % BASE),
    }, _sm(["%s/b.html" % BASE, "%s/ghost.html" % BASE]))
    _i, findings, _adv, census = mod.scan(str(d), False)
    assert findings == []
    assert census["og_missing"] == ["/a.html"]
    assert census["canonical_orphans"] == ["/a.html"]
    assert census["sitemap_ghost_locs"] == ["/ghost.html"]
    assert census["channel_counts"] == {"canonical": 2, "og:url": 1,
                                        "sitemap": 2, "feed": 0}
    assert mod.main(["--site-dir", str(d)]) == 0  # census gaps do NOT fail rc


def test_parser_robustness_order_quotes_comment_script_relative_index(tmp_path):
    html = ('<!doctype html><html><head>'
            '<!-- <link rel="canonical" href="https://FAKE.test/fake"> -->'
            "<script>var s = '<link rel=\"canonical\" href=\"https://JS.test\">';"
            "</script>"
            '<link href="/rel-path.html" rel="canonical">'
            "<meta content='%s/q.html' property='og:url'>"
            "</head><body></body></html>" % BASE)
    idx = ('<!doctype html><html><head>'
           '<link rel="canonical" href="%s/sub/index.html">'
           "</head><body></body></html>" % BASE)
    d = _site(tmp_path, {"r.html": html, "sub.html": idx},
              _sm(["%s/rel-path.html" % BASE]))
    ident, findings, advisories, census = mod.scan(str(d), False)
    assert findings == []
    assert census["relative_resolved"] == 1
    stats = {r["raw"] for r in ident}
    assert "https://FAKE.test/fake" not in stats and "https://JS.test" not in stats
    assert "/rel-path.html" in stats
    a1 = [a for a in advisories if a["code"] == "A1"]
    assert len(a1) == 1 and "/sub/index.html" in a1[0]["detail"]
    collapsed = {r["path"] for r in ident
                 if r["raw"] == "%s/sub/index.html" % BASE}
    assert collapsed == {"/sub/"}


def test_cli_rc_ladder_determinism_readonly(tmp_path):
    bad = _site(tmp_path / "bad", {
        "a.html": _page("http://plain.test/a.html", "%s/a.html" % BASE)},
        _sm(["%s/a.html" % BASE]))
    good = _site(tmp_path / "good", {
        "a.html": _page("%s/a.html" % BASE, "%s/a.html" % BASE)},
        _sm(["%s/a.html" % BASE]))
    nosm = _site(tmp_path / "nosm", {
        "a.html": _page("%s/a.html" % BASE, "%s/a.html" % BASE)})
    script = ROOT / "scripts" / "check_canonical_https_consistency.py"

    def run(args):
        return subprocess.run([sys.executable, str(script)] + args,
                              capture_output=True, text=True, cwd=str(tmp_path))

    assert run(["--site-dir", str(bad)]).returncode == 1
    assert "C1=1" in run(["--site-dir", str(bad)]).stdout
    assert run(["--site-dir", str(good)]).returncode == 0
    assert run(["--site-dir", str(tmp_path / "nope")]).returncode == 2
    assert run(["--site-dir", str(good), "--max-examples", "0"]).returncode == 2
    assert run(["--site-dir", str(nosm), "--require-sitemap"]).returncode == 2
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest()
              for p in bad.rglob("*")}
    j1, m1 = tmp_path / "r1.json", tmp_path / "r1.md"
    run(["--site-dir", str(bad), "--json-out", str(j1), "--out", str(m1)])
    hj, hm = (hashlib.sha256(j1.read_bytes()).hexdigest(),
              hashlib.sha256(m1.read_bytes()).hexdigest())
    run(["--site-dir", str(bad), "--json-out", str(j1), "--out", str(m1)])
    assert hashlib.sha256(j1.read_bytes()).hexdigest() == hj
    assert hashlib.sha256(m1.read_bytes()).hexdigest() == hm
    assert "**Findings:** 1" in m1.read_text(encoding="utf-8")
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest()
             for p in bad.rglob("*")}
    assert before == after  # zero writes into the scanned tree
