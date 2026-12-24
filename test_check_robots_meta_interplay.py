#!/usr/bin/env python3
"""W257 pins for scripts/check_robots_meta_interplay.py (stdlib, tmp fixtures)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
import check_robots_meta_interplay as mod  # noqa: E402


def site(tmp: Path, *, sitemap_locs, robots="User-agent: *\nAllow: /\n",
         headers=None, pages=None):
    """pages: list of rels OR dict rel -> robots-meta content."""
    root = tmp / "site"
    root.mkdir(parents=True, exist_ok=True)
    items = pages.items() if isinstance(pages, dict) else \
        [(p, "") for p in (pages or [])]
    for rel, tag in items:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        meta = (f'<meta name="robots" content="{tag}">' if tag else "")
        p.write_text(f"<html><head>{meta}</head><body>x</body></html>\n",
                     encoding="utf-8")
    locs = "\n".join(f"<url><loc>https://e.x/{lg}</loc></url>"
                     for lg in sitemap_locs)
    (root / "sitemap.xml").write_text(f"<urlset>{locs}</urlset>",
                                      encoding="utf-8")
    (root / "robots.txt").write_text(robots, encoding="utf-8")
    if headers is not None:
        (root / "_headers").write_text(headers, encoding="utf-8")
    return root


def capture(capsys, root, *extra):
    rc = mod.main(["--site", str(root), "--json", *extra])
    return rc, json.loads(capsys.readouterr().out)


# 1. directive parsing + loc normalization + _headers block split
def test_parsers():
    ds, unk = mod.parse_directives("INDEX, No-Index , max-image-preview:Large")
    assert [d for d, _ in ds] == ["index", "no-index", "max-image-preview"]
    assert dict(ds)["max-image-preview"] == "large"
    assert unk == ["no-index"]
    assert mod.loc_to_rel("https://e.com/a/b.html?x=1#f") == "a/b.html"
    assert mod.loc_to_rel("https://e.com/caf%C3%A9/") == "café/index.html"
    assert mod.loc_to_rel("ftp://e.com/x") is None
    blocks = mod.split_header_blocks(
        "/*\n  X-Frame-Options: SAMEORIGIN\n  X-Robots-Tag: noindex\n"
        "/draft.html\n  X-Robots-Tag: nofollow, noindex\n")
    tags, pats = mod.header_tags_for("/draft.html", blocks)
    assert pats == ["/*", "/draft.html"] and len(tags) == 2


# 2. robots.txt group parser: UA-after-rule resets; empty Disallow ignored;
#    longest-path wins with allow-on-tie
def test_robots_groups():
    g = mod.robots_groups("User-agent: *\nDisallow: /private/\n"
                          "User-agent: GPTBot\nAllow: /\n")
    assert g["*"] == [("disallow", "/private/")]
    assert g["gptbot"] == [("allow", "/")]
    g2 = mod.robots_groups("User-agent: *\nDisallow:\nDisallow: /x\n")
    assert g2["*"] == [("disallow", "/x")]  # RFC 9309: empty -> ignored
    g3 = mod.robots_groups("User-agent: *\nAllow: /a/b\n"
                           "Disallow: /a\n")
    assert mod.blocked_for_star("/a/b/c", g3) is None       # longer allow wins
    assert mod.blocked_for_star("/a/d", g3) == "/a"
    g4 = mod.robots_groups("User-agent: *\nDisallow: /t\nAllow: /t\n")
    assert mod.blocked_for_star("/t/1", g4) is None          # allow on tie


# 3. F1 noindex-in-sitemap + F2 header/meta conflict + A4 coherent absence
def test_f1_f2_facts(tmp_path, capsys):
    root = site(tmp_path,
                sitemap_locs=["secret.html", "listed.html"],
                headers="/*\n  X-Robots-Tag: noindex\n",
                pages={"secret.html": "", "listed.html": "index, follow",
                       "draft.html": "index, follow"})
    rc, rep = capture(capsys, root)
    laws = {f["law"] for f in rep["findings"]}
    assert {"F1", "F2"} <= laws and rc == 1
    f1 = [f for f in rep["findings"] if f["law"] == "F1"]
    assert {f["path"] for f in f1} == {"secret.html", "listed.html"}
    assert all("X-Robots-Tag" in f["detail"] for f in f1)  # header neg beats
    f2 = [f for f in rep["findings"] if f["law"] == "F2"]
    assert {f["path"] for f in f2} == {"listed.html", "draft.html"}
    assert rep["stats"]["noindex_pages"] == ["draft.html", "listed.html",
                                             "secret.html"]
    assert rep["census"].get("A4") == 1  # only draft: neg + coherent absence


# 4. F3: robots.txt blocks the fetch of a META-ONLY noindex (incl. 3-way)
def test_f3_hidden_noindex(tmp_path, capsys):
    root = site(tmp_path,
                sitemap_locs=["gone.html"],
                robots="User-agent: *\nAllow: /\n"
                       "Disallow: /secret.html\nDisallow: /gone.html\n",
                pages={"secret.html": "noindex,nofollow",
                       "gone.html": "noindex"})
    rc, rep = capture(capsys, root)
    f3 = [f for f in rep["findings"] if f["law"] == "F3"]
    assert {f["path"] for f in f3} == {"secret.html", "gone.html"}
    assert any("three-way" in f["detail"] for f in f3)
    # a header noindex on the same blocked page is NOT F3 (escape hatch):
    (root / "_headers").write_text("/secret.html\n"
                                   "  X-Robots-Tag: noindex\n",
                                   encoding="utf-8")
    rc2, rep2 = capture(capsys, root)
    assert {f["path"] for f in rep2["findings"]
            if f["law"] == "F3"} == {"gone.html"}


# 5. P1 stale loc (query/percent-decode) + A2 typo token + A1 after-</head>
def test_p1_advisories(tmp_path, capsys):
    root = site(tmp_path,
                sitemap_locs=["gone?q=1#f", "caf%C3%A9.html", "café.html"],
                pages={"café.html": ""})
    (root / "late.html").write_text(
        "<html><head></head><body>y"
        '<meta name="robots" content="noindex, no-index">'
        "</body></html>\n", encoding="utf-8")
    rc, rep = capture(capsys, root)
    assert rc == 1                      # P1 stale loc is a finding
    assert rep["census"]["P1"] == 1
    assert [f["law"] for f in rep["findings"]] == ["P1"]
    assert [f["path"] for f in rep["findings"]] == ["gone"] or \
        rep["findings"][0]["path"].startswith("gone")
    laws = {a["law"] for a in rep["advisories"]}
    assert laws == {"A1", "A2", "A4"}   # late.html: outside head + typo token
    #                                     + noindexed absent = coherent A4
    rc2 = run_strict(root)
    assert rc2 == 1


def run_strict(root):
    return mod.main(["--site", str(root), "--quiet", "--strict-advisories"])


# 6. CLI contract: rc2 inputs, clean site rc0, artifact writes, live repo site
def test_cli_contract(tmp_path, capsys):
    assert mod.main(["--site", str(tmp_path / "nope")]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert mod.main(["--site", str(empty)]) == 2          # no sitemap
    root = site(tmp_path, sitemap_locs=["a.html"], pages={"a.html": ""})
    rc, rep = capture(capsys, root)
    assert rc == 0 and rep["verdict"] == "PASS"
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    assert mod.main(["--site", str(root), "--md", str(md),
                     "--out-json", str(js), "--quiet"]) == 0
    assert capsys.readouterr().out == ""
    json.loads(js.read_text())
    assert "| law |" in md.read_text()      # header row always present
    assert "Verdict: **PASS**" in md.read_text()
    # live repo site: coherence snapshot (81 locs, 1 meta, no X-Robots yet)
    real = mod.REPO / "site"
    if real.is_dir():
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc3 = mod.main(["--json"])
        rep3 = json.loads(buf.getvalue())
        assert rc3 == 0 and rep3["stats"]["pages_scanned"] >= 89
        assert rep3["stats"]["sitemap_locs"] == \
            rep3["stats"]["sitemap_pages_on_disk"]
        assert rep3["findings"] == [] and rep3["advisories"] == []
