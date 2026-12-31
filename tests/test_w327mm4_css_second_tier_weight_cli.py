"""W327 — css_second_tier_weight_cli: bytes a page pulls from INSIDE css.

Seven synthetic tmp_path corpora; no site/* dependency. Pins the ownership
boundary (HTML-tag-only weight is W249's; this ledger is @import + url()), the
strict-> budget boundary, per-page dedup, cycle/depth laws, and the rc ladder.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import css_second_tier_weight_cli as cli  # noqa: E402


def _w(root: Path, rel: str, data) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return p


# ---------------------------------------------------------------- T1 clean
def test_t1_clean_chain_census(tmp_path: Path) -> None:
    """Small css chain + small font: bytes counted, zero findings."""
    _w(tmp_path, "index.html",
       '<html><head><link rel="stylesheet" href="a.css">'
       "</head><body>x</body></html>")
    _w(tmp_path, "a.css", '@import url("b.css");\nbody{color:red}\n')
    _w(tmp_path, "b.css", "@font-face{src:url('/f.woff2')}\n")
    _w(tmp_path, "f.woff2", b"z" * 1000)
    payload = cli.scan(tmp_path)
    assert payload["summary"]["clean"], payload["findings"]
    c = payload["census"]
    b = (tmp_path / "b.css").stat().st_size
    # second-tier total = imported sheet + font; a.css itself is first-tier
    # (HTML-visible, already in W249's ledger) and never re-counted here
    assert c["second_tier_bytes_total"] == b + 1000
    assert c["chain_max_depth"] == 2
    assert payload["kinds_bytes"] == {"css": b, "font": 1000}


# ------------------------------------------------------- T2 E1 budget law
def test_t2_strict_boundary_e1(tmp_path: Path) -> None:
    """Equal-to-limit PASSES; one byte over fails (W249 boundary precedent)."""
    _w(tmp_path, "p.html", '<link rel="stylesheet" href="s.css">')
    _w(tmp_path, "s.css", "img{background:url(bg.png)}")
    edge = 250 * 1024
    _w(tmp_path, "bg.png", b"y" * edge)          # exactly 250 KiB -> pass
    assert cli.scan(tmp_path)["summary"]["clean"]
    _w(tmp_path, "bg.png", b"y" * (edge + 1))    # 1 byte over -> E1
    payload = cli.scan(tmp_path)
    laws = [f["law"] for f in payload["findings"]]
    assert laws == ["E1"], payload["findings"]
    f = payload["findings"][0]
    assert f["severity"] == "error" and f["target"].endswith("bg.png")
    # custom ceiling moves the boundary
    assert cli.scan(tmp_path, max_asset_kb=300)["summary"]["clean"]


# --------------------------------------------- T3 depth E2 + cycle E3
def test_t3_depth_and_cycle(tmp_path: Path) -> None:
    # 5-deep chain: seeds a(1)->b(2)->c(3)->d(4)->e(5) with max_depth 4
    nxt = {"a": "b", "b": "c", "c": "d", "d": "e"}
    for name in "abcde":
        body = f'@import "{nxt[name]}.css";' if name in nxt else "body{color:blue}"
        _w(tmp_path, f"{name}.css", body)
    _w(tmp_path, "deep.html", '<link rel="stylesheet" href="a.css">')
    payload = cli.scan(tmp_path)
    e2 = [f for f in payload["findings"] if f["law"] == "E2"]
    assert len(e2) == 1 and e2[0]["severity"] == "error"
    assert "--max-depth 4" in e2[0]["detail"]
    assert payload["census"]["chain_max_depth"] == 5
    # relaxing depth clears it
    assert not [f for f in cli.scan(tmp_path, max_depth=9)["findings"]
                if f["law"] == "E2"]
    # cycle x<->y
    _w(tmp_path, "x.css", '@import "y.css";')
    _w(tmp_path, "y.css", '@import "x.css";')
    _w(tmp_path, "cyc.html", '<link rel="stylesheet" href="x.css">')
    payload = cli.scan(tmp_path)
    e3 = [f for f in payload["findings"] if f["law"] == "E3"]
    assert e3, payload["findings"]
    assert any(f["severity"] == "error" for f in e3)
    assert "cycle" in e3[0]["detail"]


# ------------------------------------------------ T4 A1 css-scope 404s
def test_t4_unresolved_css_scope(tmp_path: Path) -> None:
    """url()/@import targets missing on disk -> A1 advisory; data:, external,
    #fragment stay census-only; HTML-visible dead link is W249's, not ours."""
    _w(tmp_path, "p.html", '<link rel="stylesheet" href="s.css">')
    _w(tmp_path, "s.css",
       '@import "gone.css";\n'
       '@import url("also_gone.css");\n'
       ".a{background:url(/images/none.png)}\n"
       ".b{background:url('data:image/png;base64,AAA')}\n"
       ".c{background:url(https://cdn.example/x.woff2)}\n"
       ".d{mask:url(#clip)}\n")
    payload = cli.scan(tmp_path)
    a1 = [f for f in payload["findings"] if f["law"] == "A1"]
    targets = sorted(f["target"] for f in a1)
    assert targets == ["/images/none.png", "also_gone.css", "gone.css"], targets
    assert all(f["severity"] == "advisory" for f in a1)
    c = payload["census"]
    assert c["data"] == 1 and c["external"] == 1 and c["fragment"] == 1
    # dead <link> href = first-tier problem: census, NOT an A1 finding
    _w(tmp_path, "q.html", '<link rel="stylesheet" href="missing.css">')
    payload = cli.scan(tmp_path)
    assert not any(f["target"] == "missing.css" for f in payload["findings"])


# --------------------------------------------------- T5 A2 ignored import
def test_t5_late_import_ignored(tmp_path: Path) -> None:
    """@import after a real rule -> A2; after @charset/@layer/comments -> clean."""
    _w(tmp_path, "bad.css",
       "/* leading comment */\n"       # line 1
       "h1{color:red}\n"               # line 2 — boundary
       '@import "late.css";\n')        # line 3 — browser IGNORES this
    _w(tmp_path, "late.css", "body{margin:0}")
    _w(tmp_path, "bad.html", '<link rel="stylesheet" href="bad.css">')
    payload = cli.scan(tmp_path)
    a2 = [f for f in payload["findings"] if f["law"] == "A2"]
    assert len(a2) == 1 and a2[0]["severity"] == "advisory"
    assert a2[0]["line"] == 3, a2[0]
    # legal precedents: @charset + comments
    _w(tmp_path, "ok1.css",
       '@charset "utf-8";\n/* c */\n@import "late.css";\nh1{color:red}\n')
    _w(tmp_path, "ok1.html", '<link rel="stylesheet" href="ok1.css">')
    # @layer statement before @import is legal (CSS Cascade 5)
    _w(tmp_path, "ok2.css", '@layer base;\n@import "late.css";\n')
    _w(tmp_path, "ok2.html", '<link rel="stylesheet" href="ok2.css">')
    # @layer block opener before @import is ALSO legal (block-scoped import
    # at the top of the block — conservative: we treat the block as exempt)
    _w(tmp_path, "ok4.css", '@layer base {\n@import "late.css";\n}\n')
    _w(tmp_path, "ok4.html", '<link rel="stylesheet" href="ok4.css">')
    payload = cli.scan(tmp_path)
    a2_lines = {(f["target"], f["line"]) for f in payload["findings"]
                if f["law"] == "A2"}
    assert a2_lines == {("bad.css", 3)}, a2_lines
    # a media-feature @import (before rules) must not be flagged either
    _w(tmp_path, "ok3.css", '@import "late.css" media="print";\n')
    _w(tmp_path, "ok3.html", '<link rel="stylesheet" href="ok3.css">')
    payload = cli.scan(tmp_path)
    assert not any(f["law"] == "A2" and f["target"] == "ok3.css"
                   for f in payload["findings"])
    # rule INSIDE a layer block still bounds later imports
    _w(tmp_path, "bd.css",
       '@layer base {\nh1{color:red}\n}\n@import "late.css";\n')
    _w(tmp_path, "bd.html", '<link rel="stylesheet" href="bd.css">')
    payload = cli.scan(tmp_path)
    assert any(f["law"] == "A2" and f["target"] == "bd.css"
               for f in payload["findings"])


# --------------------------------------- T6 dedup, inline style, determinism
def test_t6_dedup_and_determinism(tmp_path: Path) -> None:
    """Same font via two sheets + inline <style> = counted ONCE per page;
    two scans byte-identical."""
    font = b"F" * 5000
    _w(tmp_path, "f.woff2", font)
    _w(tmp_path, "one.css", ".a{src:url(f.woff2)}")
    _w(tmp_path, "two.css", ".b{url('f.woff2')}")   # quoted form
    _w(tmp_path, "p.html",
       '<link rel="stylesheet" href="one.css">'
       '<link rel="stylesheet" href="two.css">'
       "<style>.c{background:url(f.woff2)}</style>")
    p1 = cli.scan(tmp_path)
    assert p1["summary"]["clean"]
    # one.css/two.css are LINKED (first-tier) — the second-tier total is the
    # font alone, deduped across three references
    assert p1["census"]["second_tier_bytes_total"] == 5000, p1["census"]
    assert p1["kinds_bytes"] == {"font": 5000}
    md1 = cli.render_md(p1)
    json1 = json.dumps(p1, sort_keys=True)
    assert cli.render_md(cli.scan(tmp_path)) == md1
    assert json.dumps(cli.scan(tmp_path), sort_keys=True) == json1


# ---------------------------------------------------- T7 rc ladder (main)
def test_t7_rc_ladder(tmp_path: Path, capsys) -> None:
    site = tmp_path / "site"
    _w(site, "ok.html", "<p>hi</p>")
    assert cli.main(["--root", str(site), "--quiet"]) == 0
    _w(site, "big.html", '<link rel="stylesheet" href="b.css">')
    _w(site, "b.css", ".a{background:url(big.png)}")
    _w(site, "big.png", b"P" * (250 * 1024 + 7))
    assert cli.main(["--root", str(site), "--quiet"]) == 1   # E1 present
    # advisories: rc 0 unless --strict
    adv = tmp_path / "adv"
    _w(adv, "p.html", '<link rel="stylesheet" href="s.css">')
    _w(adv, "s.css", '@import "nope.css";')
    assert cli.main(["--root", str(adv), "--quiet"]) == 0
    assert cli.main(["--root", str(adv), "--quiet", "--strict"]) == 1
    # rc 2: missing root, zero pages, --out inside root
    assert cli.main(["--root", str(tmp_path / "nope")]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert cli.main(["--root", str(empty)]) == 2
    assert cli.main(["--root", str(site), "--out", str(site / "r.md")]) == 2
    # rc 3: banned trees
    assert cli.main(["--root", "/home/jonathon/ZWork"]) == 3
    assert cli.main(["--root", "/home/jonathon/Probate/x"]) == 3
    # json-out writes valid payload with schema
    jout = tmp_path / "out.json"
    cli.main(["--root", str(adv), "--quiet", "--json-out", str(jout)])
    payload = json.loads(jout.read_text())
    assert payload["schema"] == "l3-portfolio/css-second-tier-weight/v1"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
