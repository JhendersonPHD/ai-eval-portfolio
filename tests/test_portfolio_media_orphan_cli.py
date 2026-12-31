"""Wave 131 — tests for scripts/portfolio_media_orphan_cli.py.

Five targeted pins, in the order the law ladder is built:
  1. path resolution: ../, %20, ?query, #frag, srcset, url(), canonical-origin
     absolutes, external-scheme immunity, and the `..`-escape rule.
  2. the two ERROR laws exactly: M1 orphan (with bytes) and M2 dead reference
     (with file + referencer + line), and nothing else.
  3. the ADVISORY ladder: A1 basename ghost, A2 outside-corpus consumer,
     A3 variant orphan — plus --strict flipping A1/A3 into errors but never A2.
  4. the EXIT CODE CONTRACT: 0 clean, 1 findings, 2 InputLaw, and the
     SFW fail-closed writing NOTHING at rc 3.
  5. LIVE determinism + the SOUNDNESS CLAIM: two runs on the real site are
     byte-identical, and our M1 set is a subset of W260's orphan set (the
     path-resolved tool may find fewer orphans than the basename tool, never
     one it under-references).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "portfolio_media_orphan_cli.py"
sys.path.insert(0, str(SCRIPT.parent))

import portfolio_media_orphan_cli as mo  # noqa: E402


def run(argv):
    return subprocess.run([sys.executable, str(SCRIPT)] + argv,
                          capture_output=True, text=True)


def site(root: Path) -> None:
    """A tiny but honest deployed tree: site/index.html + a JSON island one
    level down (site/pages/deep.js), site/css/site.css, site/sitemap.xml.
    dead-target.mp4 is deliberately ABSENT: a reference that resolves inside
    the asset tree to a non-existent file is the M2 law."""
    (root / "site").mkdir(parents=True)
    (root / "site" / "css").mkdir(parents=True)
    (root / "site" / "pages").mkdir(parents=True)
    (root / "site" / "media" / "videos").mkdir(parents=True)
    (root / "site" / "media" / "charts").mkdir(parents=True)
    for rel in ("site/media/videos/hero.mp4", "site/media/videos/hero.webp",
                "site/media/videos/orphan clip.mp4",
                "site/media/charts/score-radar.svg",
                "site/media/charts/leftover.png"):
        (root / rel).write_bytes(b"x" * 10)
    (root / "site" / "index.html").write_text(
        '<html><body>'
        '<video poster="media/videos/hero.webp" preload="none">'
        '<source src="media/videos/hero.mp4"></video>'
        '<img srcset="media/charts/score-radar.svg?rev=3 1x, '
        'media/charts/score-radar.svg#t 2x" alt="radar">'
        '<img src="https://cdn.example.com/media/videos/hero.mp4" alt="x">'
        '<img src="mailto:spam.png" alt="x">'
        '<img src="media/videos/orphan%20clip.mp4" alt="c">'
        '</body></html>', encoding="utf-8")
    (root / "site" / "css" / "site.css").write_text(
        ".bg { background: url('../media/charts/score-radar.svg'); }\n",
        encoding="utf-8")
    (root / "site" / "pages" / "deep.js").write_text(
        'window.DATA = [{"mp4": "../media/videos/dead-target.mp4"}];\n',
        encoding="utf-8")
    (root / "site" / "sitemap.xml").write_text(
        "<urlset><url><loc>https://jonathonhendersonphd.com/index.html"
        "</loc></url></urlset>\n", encoding="utf-8")


def payload(root: Path, extra=None):
    out = root / "p.json"
    # absolute paths: main() resolves relative ones against REPO, and the
    # fixture tree lives under tmp_path
    args = ["--root", str(root / "site" / "media"), "--corpus",
            str(root / "site"), "--json-out", str(out)] + (extra or [])
    r = run(args + ["--quiet"])
    assert out.is_file(), r.stderr
    return json.loads(out.read_text(encoding="utf-8")), r.returncode


def test_1_path_resolution_semantics(tmp_path):
    site(tmp_path)
    d = tmp_path / "site"
    doc = d / "index.html"
    origins = {"jonathonhendersonphd.com"}
    roots = [d.resolve()]
    cases = [
        ("../media/x.mp4", "out", None),               # escapes the tree
        ("media/videos/hero.mp4", "path", "media/videos/hero.mp4"),
        ("media/videos/hero.mp4?t=3#frag", "path", "media/videos/hero.mp4"),
        ("media/videos/orphan%20clip.mp4", "path", "media/videos/orphan clip.mp4"),
        ("/media/charts/score-radar.svg", "path", "media/charts/score-radar.svg"),
        ("https://jonathonhendersonphd.com/media/charts/score-radar.svg",
         "path", "media/charts/score-radar.svg"),      # canonical origin
        ("https://cdn.example.com/media/videos/hero.mp4", "external", None),
        ("mailto:a.mp4", "external", None),
        ("data:image/png;base64,AAAA", "external", None),
    ]
    for tok, want_kind, want_path in cases:
        kind, got = mo.resolve_token(tok, doc, roots, origins)
        assert kind == want_kind, (tok, kind, got)
        assert got == want_path, (tok, got)
    # CSS one level down: ../media resolves against the DOCUMENT dir, not root
    css = d / "css" / "site.css"
    kind, got = mo.resolve_token("../media/charts/score-radar.svg", css,
                                 roots, origins)
    assert (kind, got) == ("path", "media/charts/score-radar.svg")


def test_2_error_laws_m1_and_m2(tmp_path):
    site(tmp_path)
    (tmp_path / "site" / "media" / "charts" / "leftover.png").write_bytes(
        b"y" * 7)          # orphan: neither path nor basename referenced
    pay, rc = payload(tmp_path)
    assert rc == 1
    assert pay["schema"] == "l3-portfolio/media-orphan/v1"
    assert pay["orphans"] == ["charts/leftover.png"], pay["orphans"]
    assert pay["bytes"]["charts/leftover.png"] == 7
    assert pay["census"]["assets"] == 5
    # referenced by path: hero.mp4, hero.webp, score-radar.svg, orphan clip
    assert pay["census"]["referenced"] == 4, pay["census"]
    dead = pay["dead"]
    assert len(dead) == 1, dead
    assert dead[0]["file"] == "videos/dead-target.mp4"
    assert dead[0]["referenced_by"].endswith("site/pages/deep.js")
    assert dead[0]["line"] >= 1
    assert dead[0]["token"] == "../media/videos/dead-target.mp4"
    # no basename ghosts here; canonical origin picked up from <loc>
    assert pay["a1_ghosts"] == []
    assert "jonathonhendersonphd.com" in pay["origins"]


def test_3_advisory_ladder_and_strict(tmp_path):
    site(tmp_path)
    # A1 ghost: path never used, but the basename is pasted into a page
    (tmp_path / "site" / "media" / "videos" / "renamed-old.mp4").write_bytes(
        b"z" * 11)
    (tmp_path / "site" / "index.html").write_text(
        (tmp_path / "site" / "index.html").read_text(
            encoding="utf-8").replace(
            "</body>", '<p>old file renamed-old.mp4 lives here now</p></body>'),
        encoding="utf-8")
    # A3 variant: stem `hero` IS referenced; the .mov is not
    (tmp_path / "site" / "media" / "videos" / "hero.mov").write_bytes(b"q")
    # A2 consumer outside the corpus: basename only in a build script
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "gen.py").write_text(
        'print("renamed-older.mp4")\n', encoding="utf-8")
    (tmp_path / "site" / "media" / "videos" / "renamed-older.mp4"
     ).write_bytes(b"w" * 5)
    pay, rc = payload(tmp_path)
    assert rc == 1
    assert pay["a1_ghosts"] == ["videos/renamed-old.mp4"], pay["a1_ghosts"]
    assert "videos/renamed-older.mp4" in pay["a2_outside"], pay["a2_outside"]
    assert pay["a3_variants"] == ["videos/hero.mov"], pay["a3_variants"]
    assert pay["orphans"] == ["charts/leftover.png"], pay["orphans"]
    # strict promotes A1 + A3, never A2
    pay_s, rc_s = payload(tmp_path, ["--strict"])
    assert rc_s == 1
    assert pay["census"]["errors"] == 2          # M1 leftover + M2 dead
    assert pay_s["census"]["errors"] == 4        # + A1 + A3
    assert pay_s["census"]["advisories"] == pay["census"]["advisories"] == 3
    assert pay_s["a2_outside"] == pay["a2_outside"]


def test_4_exit_contract_and_sfw_failclosed(tmp_path):
    # rc 2 — no corpus at all
    (tmp_path / "site" / "media").mkdir(parents=True)
    (tmp_path / "site" / "media" / "a.png").write_bytes(b"1")
    r = run(["--root", str(tmp_path / "site/media"), "--corpus",
             str(tmp_path / "nope")])
    assert r.returncode == 2, r.stderr
    # rc 2 — no media under root
    (tmp_path / "empty").mkdir()
    r = run(["--root", str(tmp_path / "empty"), "--corpus",
             str(tmp_path / "site")])
    assert r.returncode == 2, r.stderr
    # rc 3 — SFW token in an asset name: fail closed, wrote NOTHING
    (tmp_path / "site" / "media" / "nude-beach.mp4").write_bytes(b"2")
    (tmp_path / "site" / "index.html").write_text(
        "<html><body></body></html>", encoding="utf-8")
    md = tmp_path / "out.md"
    js = tmp_path / "out.json"
    r = run(["--root", str(tmp_path / "site/media"), "--corpus",
             str(tmp_path / "site"), "--md-out", str(md), "--json-out",
             str(js)])
    assert r.returncode == 3, (r.stdout, r.stderr)
    assert not md.exists() and not js.exists()
    assert "nude" in r.stderr
    # rc 0 — clean tree: every asset referenced by path, nothing dead
    clean = tmp_path / "clean"
    site(clean)
    (clean / "site" / "media" / "videos" / "orphan clip.mp4").unlink()
    (clean / "site" / "media" / "charts" / "leftover.png").unlink()
    (clean / "site" / "pages" / "deep.js").write_text("var x=1;\n",
                                                      encoding="utf-8")
    (clean / "site" / "index.html").write_text(
        '<video poster="media/videos/hero.webp"><source src='
        '"media/videos/hero.mp4"></video>', encoding="utf-8")
    pay0, rc0 = payload(clean)
    assert rc0 == 0, pay0["dead"] + pay0["orphans"] + pay0["a1_ghosts"]


def test_5_live_determinism_and_w260_superset(tmp_path):
    """Real corpus: two runs byte-identical, and every M1 path-orphan is also
    a W260 basename-orphan (subset property — path resolution may save an
    asset W260 would wrongly blame, never invent one W260 cannot see)."""
    md, js = tmp_path / "live.md", tmp_path / "live.json"
    a = run(["--quiet", "--md-out", str(md), "--json-out", str(js)])
    assert a.returncode in (0, 1), a.stderr
    run(["--quiet", "--md-out", str(tmp_path / "live2.md"),
         "--json-out", str(tmp_path / "live2.json")])
    assert md.read_bytes() == (tmp_path / "live2.md").read_bytes()
    assert js.read_bytes() == (tmp_path / "live2.json").read_bytes()
    pay = json.loads(js.read_text(encoding="utf-8"))
    c = pay["census"]
    assert c["assets"] >= 100 and c["corpus_files"] >= 50
    assert pay["schema"] == "l3-portfolio/media-orphan/v1"
    for rel in pay["orphans"]:
        assert "/" in rel or rel.endswith(tuple(mo.MEDIA_EXTS))
    # W260 on the same repo, same skip-dirs law
    w260 = subprocess.run([sys.executable,
                           str(REPO / "scripts" / "portfolio_asset_orphan_cli.py"),
                           "--json"], capture_output=True, text=True, cwd=REPO)
    assert w260.returncode in (0, 1), w260.stderr
    ref = {x["asset"] for x in json.loads(w260.stdout)["findings"]}
    for o in pay["orphans"]:
        assert f"site/media/{o}" in ref, (o, sorted(ref)[:5])
