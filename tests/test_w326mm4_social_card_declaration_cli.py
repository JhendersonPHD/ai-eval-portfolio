"""Pins for scripts/social_card_declaration_integrity_cli.py (Wave 326).

Seven pins, each targeting a law the CLI claims. Every fixture is a tiny
``tmp_path`` site: no repo scan, no network, no writes outside tmp. The W405
dims probe (``check_og_image_dims.dims_of``) is the only imported neighbour,
exercised through real synthetic PNG headers.

T1 E1 hint truth: a declared 1200x630 pair against an 800x400 asset is
   ``hint_stale``; a non-integer hint is ``hint_invalid``; the matching pair
   is silent; a missing/undecodable asset degrades to ``asset_unjudged``
   instead of inventing a mismatch.
T2 E2 dangling hints: a width hint with no og:image, an alt hint ALONE with
   no image (no w/h pair present), and an EMPTY og:image (whitespace content)
   all fire; the inverse (og:image present) stays silent; a lone
   twitter:image:alt never double-reports with E2.
T3 E3 placeholder declarations: template tokens in og:title/og:description,
   example.com hosts in canonical and og:image; ordinary marketing prose
   must NOT fire (the W325 loose-rule lesson).
T4 A1/A2/A3 advisory bounds: same-value title/description pair, orphan
   twitter alt, and the 420-char og:image:alt cap at 420 vs 421.
T5 A4 placement + phantom census: og: meta after </head> fires; body
   meta name="description" (WHATWG-allowed) never fires; script-literal
   social tags are counted as phantoms, judged by nothing, and the W325
   line-numbering fix pins getpos() 1-based lines exactly.
T6 sitemap scoping: pages absent from the sitemap are excluded from all
   law judgment and census rows, ``non_public_pages`` counts them, and no
   sitemap falls back to judging every page.
T7 exit-code ladder + determinism: rc 0 clean, rc 1 with findings, rc 1
   under --strict with advisories only, rc 2 usage (missing root, zero
   matches, outputs inside --root), rc 3 banned tree read-nothing, and
   byte-identical md+json across runs.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import social_card_declaration_integrity_cli as cli  # noqa: E402


def _png(root: Path, name: str, w: int, h: int) -> Path:
    """Minimal real PNG header (24 bytes) that dims_of decodes."""
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0d" + b"IHDR"
                     + struct.pack(">II", w, h) + b"\x08\x06\x00\x00\x00")
    return path


def _site(tmp_path: Path, pages: dict[str, str]) -> Path:
    root = tmp_path / "site"
    root.mkdir(parents=True, exist_ok=True)
    for name, body in pages.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return root


def _page(title: str, image: str = "", w: str = "", h: str = "",
          alt: str = "", canonical: str = "https://x.test/a",
          extra: str = "") -> str:
    rows = [f'<meta property="og:title" content="{title}">',
            '<meta property="og:description" content="real copy">',
            '<meta name="twitter:card" content="summary_large_image">']
    if image:
        rows.append(f'<meta property="og:image" content="{image}">')
    if w:
        rows.append(f'<meta property="og:image:width" content="{w}">')
    if h:
        rows.append(f'<meta property="og:image:height" content="{h}">')
    if alt:
        rows.append(f'<meta property="og:image:alt" content="{alt}">')
    body = extra
    return ("<html><head>" + "".join(rows) +
            f'<link rel="canonical" href="{canonical}">' + "</head><body>"
            + body + "</body></html>")


def _laws(rows):
    """Sorted 'law:kind' keys for a list of findings/advisories."""
    return sorted(f"{f['law']}:{f['kind']}" for f in rows)


def _by_page(rows):
    """page -> sorted law:kind list, grouped (dict literal would overwrite)."""
    out = {}
    for f in rows:
        out.setdefault(f["page"], []).append(f"{f['law']}:{f['kind']}")
    for v in out.values():
        v.sort()
    return out


# --------------------------------------------------------------- T1 E1 truth

def test_t1_hint_vs_actual(tmp_path):
    root = _site(tmp_path, {})
    _png(root, "media/og/stale.png", 800, 400)
    (root / "stale.html").write_text(
        _page("Stale", "media/og/stale.png", "1200", "630"), encoding="utf-8")
    (root / "good.html").write_text(
        _page("Good", "media/og/stale.png", "800", "400"), encoding="utf-8")
    (root / "invalid.html").write_text(
        _page("Invalid", "media/og/stale.png", "12ab", "630"),
        encoding="utf-8")
    (root / "missing.html").write_text(
        _page("Missing", "media/og/absent.png", "1200", "630"),
        encoding="utf-8")
    out = cli.scan(root)
    laws = _by_page(out["findings"])
    assert laws.get("stale.html") == ["E1 declared_dims_mismatch:hint_stale"]
    assert "declares" not in json.dumps(out["findings"])  # no E2 noise
    assert "good.html" not in laws
    assert laws.get("invalid.html") == ["E1 declared_dims_mismatch:hint_invalid"]
    stale = next(f for f in out["findings"] if f["page"] == "stale.html")
    assert "800x400" in stale["detail"] and "1200x630" in stale["detail"]
    assert "missing.html" not in laws  # undecodable asset degrades, never lies
    c = out["census"]
    assert c["asset_judged"] == 3 and c["asset_unjudged"] == 1
    assert c["declared_pairs"] == 4


# ------------------------------------------------------------ T2 E2 dangling

def test_t2_dangling_hints(tmp_path):
    root = _site(tmp_path, {})
    (root / "wonly.html").write_text(
        _page("W only", "", "1200", ""), encoding="utf-8")
    (root / "alonly.html").write_text(
        _page("Alt only", "", "", "", alt="a lone alt"), encoding="utf-8")
    (root / "emptyimg.html").write_text(
        _page("Empty image", "   ", "1200", "630"), encoding="utf-8")
    (root / "fine.html").write_text(
        _page("Fine", "media/x.png", "1200", "630", alt="ok"),
        encoding="utf-8")
    (root / "twalt.html").write_text(
        '<html><head><meta name="twitter:image:alt" content="orphan">'
        "<link rel=\"canonical\" href=\"https://x.test/t\"></head>"
        "<body>b</body></html>", encoding="utf-8")
    out = cli.scan(root)
    laws = _by_page(out["findings"])
    adv = _by_page(out["advisories"])
    assert laws["wonly.html"] == ["E2 dangling_social_hint:dangling_hint"]
    assert laws["alonly.html"] == ["E2 dangling_social_hint:dangling_hint"]
    assert laws["emptyimg.html"] == [
        "E2 dangling_social_hint:dangling_hint",
        "E2 dangling_social_hint:dangling_hint"]  # width AND alt, empty subject
    assert "fine.html" not in laws  # inverse: subject present, hints silent
    # lone twitter alt: A2 only (no image surfaces at all), never E2
    assert "twalt.html" not in laws
    assert adv["twalt.html"] == ["A2 orphan_alt:orphan_alt"]
    assert out["census"]["hint_no_image"] == 4  # wonly1 + alonly1 + emptyimg2


# --------------------------------------------------------- T3 E3 placeholders

def test_t3_placeholder_lies(tmp_path):
    root = _site(tmp_path, {})
    (root / "residue.html").write_text(
        _page("TODO: write title", "https://example.com/og.png",
              canonical="https://example.com/residue"), encoding="utf-8")
    (root / "curly.html").write_text(
        '<html><head><meta property="og:description" content="{{ site.desc }}">'
        "<link rel=\"canonical\" href=\"https://x.test/c\"></head>"
        "<body>b</body></html>", encoding="utf-8")
    (root / "prose.html").write_text(
        _page("Benchmarks: your custom retrieval stack",
              "media/og/p.png", extra="<p>Your pipeline scored xxx-tolerant "
              "thresholds; the template loop inserts rows.</p>"),
        encoding="utf-8")
    out = cli.scan(root)
    laws = _by_page(out["findings"])
    assert laws["residue.html"] == [
        "E3 placeholder_declaration:placeholder",
        "E3 placeholder_declaration:placeholder",
        "E3 placeholder_declaration:placeholder"]  # title, image host, canon host
    assert laws["curly.html"] == ["E3 placeholder_declaration:placeholder"]
    # prose is never judged: the token set fired only on the VALUE surfaces;
    # "xxx"/"insert"/"your custom" live in body text only
    assert "prose.html" not in laws
    assert out["census"]["placeholder_hits"] == 4


# ------------------------------------------------------- T4 advisory bounds

def test_t4_advisory_bounds(tmp_path):
    root = _site(tmp_path, {})
    (root / "same.html").write_text(
        '<html><head><meta property="og:title" content="Identical row">'
        '<meta property="og:description" content="Identical&nbsp;row">'
        '<link rel="canonical" href="https://x.test/s"></head><body>b</body></html>',
        encoding="utf-8")
    (root / "diff.html").write_text(
        _page("Title here", "", extra=""), encoding="utf-8")
    a420, a421 = "a" * 420, "b" * 421
    _png(root, "media/og/a.png", 1200, 630)
    (root / "alt420.html").write_text(
        _page("Boundary", "media/og/a.png", "1200", "630", alt=a420),
        encoding="utf-8")
    (root / "alt421.html").write_text(
        _page("Over", "media/og/a.png", "1200", "630", alt=a421),
        encoding="utf-8")
    out = cli.scan(root)
    adv = _by_page(out["advisories"])
    assert adv["same.html"] == ["A1 same_value_pair:dup_value"]  # nbsp decodes
    assert "diff.html" not in adv
    assert "alt420.html" not in adv  # cap is 420 MAXIMUM, inclusive
    assert adv["alt421.html"] == ["A3 og_image_alt_oversized:alt_oversized"]
    row = next(f for f in out["advisories"] if f["page"] == "alt421.html")
    assert "421 chars" in row["detail"]
    assert out["census"]["alt_surfaces"] == 2


# -------------------------------------------- T5 placement + phantom census

def test_t5_placement_and_phantoms(tmp_path):
    root = _site(tmp_path, {})
    body_meta = ('<html><head><meta property="og:title" content="T">'
                 '<link rel="canonical" href="https://x.test/p"></head>\n'
                 '<body>\n<meta property="og:description" content="late">\n'
                 '<meta name="keywords" content="WHATWG body-allowed">\n'
                 '<script>const tpl = '
                 "'<meta property=\"og:image\" content=\"x\">' + "
                 "'<link rel=\"canonical\" href=\"y\">';</script>\n"
                 "</body></html>")
    (root / "late.html").write_text(body_meta, encoding="utf-8")
    out = cli.scan(root)
    adv = [f for f in out["advisories"] if f["page"] == "late.html"]
    placement = sorted(f for f in adv if f["law"] == "A4 meta_outside_head")
    assert len(placement) == 1  # og: late only; keywords is body-allowed
    assert placement[0]["line"] == 3  # the og:description sits on line 3
    assert "og:description" in placement[0]["detail"]
    assert sum(f["law"] == "A0 phantom_social_tags" for f in adv) == 1
    c = out["census"]
    assert c["phantom_social_tags"] == 2  # og:image + canonical literals
    assert c["body_meta_tags"] == 1
    # the late og:description was COLLECTED (real node, judged as absent
    # value pair by incumbents, censused here), while the script literals
    # were phantom-counted only: no law fired on their content values
    assert not any(f["law"].startswith(("E1", "E2", "E3", "A1", "A2", "A3"))
                   for f in out["findings"] + adv)


# ------------------------------------------------------- T6 sitemap scoping

def test_t6_sitemap_scoping(tmp_path):
    root = _site(tmp_path, {})
    (root / "public.html").write_text(
        _page("Public", "", "", "", alt=""), encoding="utf-8")
    (root / "draft.html").write_text(  # full of E3 junk, must not be judged
        _page("TODO changeme", "https://example.com/x.png",
              canonical="https://example.com/d"), encoding="utf-8")
    (root / "sitemap.xml").write_text(
        '<?xml version="1.0"?><urlset>'
        "<url><loc>https://x.test/public.html</loc></url>"
        "<url><loc>https://x.test/</loc></url>"  # -> index.html, absent here
        "</urlset>", encoding="utf-8")
    out = cli.scan(root)
    assert out["findings"] == [] and out["advisories"] == []
    c = out["census"]
    assert c["sitemap_used"] is True
    assert (c["pages_scanned"], c["public_pages"], c["non_public_pages"]) \
        == (2, 1, 1)
    assert c["placeholder_hits"] == 0  # draft junk excluded
    out2 = cli.scan(root, sitemap=Path("/nonexistent/sitemap.xml"))
    c2 = out2["census"]
    assert c2["sitemap_used"] is False
    assert (c2["public_pages"], c2["non_public_pages"]) == (2, 0)
    assert _laws(out2["findings"])[:1] == ["E3 placeholder_declaration:placeholder"]


# ---------------------------------------------------- T7 ladder + determinism

def test_t7_ladder_and_determinism(tmp_path, capsys):
    root = _site(tmp_path, {"clean.html": _page("Clean")})
    assert cli.main(["--root", str(root), "--quiet"]) == 0
    dirty = _site(tmp_path / "d",
                  {"d.html": _page("TODO", "https://example.com/x.png")})
    assert cli.main(["--root", str(dirty), "--quiet"]) == 1
    warn = _site(tmp_path / "w", {})
    (warn / "w.html").write_text(
        '<html><head><meta name="twitter:image:alt" content="orphan">'
        "<link rel=\"canonical\" href=\"https://x.test/w\"></head><body>b"
        "</body></html>", encoding="utf-8")
    assert cli.main(["--root", str(warn), "--quiet"]) == 0
    assert cli.main(["--root", str(warn), "--quiet", "--strict"]) == 1
    assert cli.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2
    assert cli.main(["--root", str(root), "--pattern", "*.zzz",
                     "--quiet"]) == 2
    assert cli.main(["--root", str(root), "--out", str(root / "o.md"),
                     "--quiet"]) == 2
    assert cli.main(["--root", str(root), "--json-out", str(root / "o.json"),
                     "--quiet"]) == 2
    assert cli.main(["--root", "/home/jonathon/ZWork/x", "--quiet"]) == 3
    assert "REFUSED" in capsys.readouterr().err
    a = cli.scan(root)
    b = cli.scan(root)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert cli.render_md(a) == cli.render_md(b)
    j1, j2 = tmp_path / "j1.json", tmp_path / "j2.json"
    cli.main(["--root", str(root), "--quiet", "--json-out", str(j1)])
    cli.main(["--root", str(root), "--quiet", "--json-out", str(j2)])
    assert j1.read_bytes() == j2.read_bytes()
    assert a["schema"] == "l3-portfolio/social-card-declaration-integrity/v1"

