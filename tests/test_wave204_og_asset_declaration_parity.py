"""W204 pins: check_og_asset_declaration_parity.py per-asset og:image parity.

Five pins, tmp_path fixtures only, zero network:
  pin1 negative control — E1 type-vs-magic, E2 hint conflict + type conflict,
       A1 split pair, on shared assets; unknown sniff never judged.
  pin2 agreement + case/parameter-folded MIME stays clean; single-page
       assets exempt from E2/A1/A2 by definition.
  pin3 --strict-advisories promotes A1/A2 into rc 1 (advisories empty).
  pin4 rc ladder: missing root / zero pages / top<1 -> 2; SFW asset name -> 3
       with nothing written; unquoted/name= og:image meta harvested.
  pin5 live site: rc 0, byte-deterministic JSON, page.html excluded, census
       matches the W185 inventory run (142 instances / 97 assets / 9 reused).
"""
import json
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_og_asset_declaration_parity as m  # noqa: E402

PNG = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 4 + struct.pack(">II", 1200, 630)
       + b"\x08\x06\x00\x00\x00" + b"\x00" * 40)
WEBP = (b"RIFF" + struct.pack("<I", 40) + b"WEBPVP8 "
        + struct.pack("<I", 20) + b"\x30\x01\x00\x9d\x01\x2a\x05\x05"
        + b"\x84\x00\x00" + b"\x00" * 20)


def page(root: Path, name: str, asset: str, w=None, h=None, typ=None
         ) -> None:
    hints = ""
    if w:
        hints += f'<meta property="og:image:width" content="{w}">'
    if h:
        hints += f'<meta property="og:image:height" content="{h}">'
    if typ:
        hints += f'<meta property="og:image:type" content="{typ}">'
    (root / name).write_text(
        f"<html><head>"
        f'<meta property="og:image" content="{asset}">{hints}'
        "</head><body>x</body></html>", encoding="utf-8")


def make_site(tmp: Path) -> Path:
    (tmp / "media").mkdir(parents=True, exist_ok=True)
    (tmp / "media" / "card.png").write_bytes(PNG)
    (tmp / "media" / "clip.webp").write_bytes(WEBP)
    (tmp / "media" / "mystery.bin").write_bytes(b"\x00\x01\x02\x03" * 8)
    return tmp


# ------------------------------------------------------------------ pin1
def test_negative_control_all_laws(tmp_path):
    make_site(tmp_path)
    page(tmp_path, "a.html", "media/card.png", 1200, 630, "image/png")
    page(tmp_path, "b.html", "media/card.png", 1200, 630, "IMAGE/WEBP ")
    page(tmp_path, "c.html", "media/card.png", 1280, 720, "image/png")
    page(tmp_path, "d.html", "media/clip.webp", 1280, 720)
    page(tmp_path, "e.html", "media/clip.webp")           # A1 split
    page(tmp_path, "f.html", "media/mystery.bin", 640, 640, "image/png")
    rc = m.main(["--root", str(tmp_path), "--quiet",
                 "--json-out", str(tmp_path / "out.json")])
    assert rc == 1
    payload = json.loads((tmp_path / "out.json").read_text())
    kinds = {(f["law"], f["anchor"]) for f in payload["findings"]}
    # E1: b declares webp, magic says png (page-anchored)
    assert ("E1", "b.html") in kinds
    # f declares png but sniff is unknown -> never judged
    assert ("E1", "f.html") not in kinds
    e2s = [f for f in payload["findings"] if f["law"] == "E2"]
    # E2 hint conflict AND type conflict anchored at shared card.png
    assert any(f["anchor"] == "media/card.png" and "pairs" in f["detail"]
               for f in e2s)
    assert any(f["anchor"] == "media/card.png" and "types" in f["detail"]
               for f in e2s)
    # A1 split on clip.webp (d has pair, e has none)
    assert any(f["law"] == "A1" and f["anchor"] == "media/clip.webp"
               for f in payload["advisories"])
    # no A2 for clip: its pages never declare a type (uniform absence = B1)
    assert not any(f["law"] == "A2" and f["anchor"] == "media/clip.webp"
                   for f in payload["advisories"])
    # single-page asset f is never in E2/A1/A2
    assert all(f["anchor"] != "media/mystery.bin"
               for f in e2s + payload["advisories"])
    assert payload["rc"] == 1
    assert payload["census"]["page_html_excluded"] is True


# ------------------------------------------------------------------ pin2
def test_agreement_and_case_fold_clean(tmp_path):
    make_site(tmp_path)
    page(tmp_path, "a.html", "media/card.png", 1200, 630, "image/png")
    page(tmp_path, "b.html", "media/card.png", 1200, 630, "image/PNG;charset=x")
    page(tmp_path, "c.html", "media/card.png", 1200, 630, "IMAGE/PNG")
    rc = m.main(["--root", str(tmp_path), "--quiet",
                 "--json-out", str(tmp_path / "out.json")])
    assert rc == 0
    payload = json.loads((tmp_path / "out.json").read_text())
    assert payload["findings"] == [] and payload["advisories"] == []
    assert payload["assets"]["reused_ge2_pages"] == 1
    assert payload["by_law"] == {}


# ------------------------------------------------------------------ pin3
def test_strict_promotes_advisories(tmp_path):
    make_site(tmp_path)
    page(tmp_path, "d.html", "media/clip.webp", 1280, 720)
    page(tmp_path, "e.html", "media/clip.webp")                    # A1
    page(tmp_path, "g.html", "media/card.png", 1200, 630, "image/png")
    page(tmp_path, "h.html", "media/card.png", 1200, 630)          # A1+A2
    rc = m.main(["--root", str(tmp_path), "--quiet",
                 "--json-out", str(tmp_path / "plain.json")])
    assert rc == 0  # A laws only -> errors stay empty, rc neutral
    plain = json.loads((tmp_path / "plain.json").read_text())
    assert {f["law"] for f in plain["advisories"]} == {"A1", "A2"}
    rc = m.main(["--root", str(tmp_path), "--strict-advisories", "--quiet",
                 "--json-out", str(tmp_path / "strict.json")])
    assert rc == 1
    strict = json.loads((tmp_path / "strict.json").read_text())
    assert strict["advisories"] == []
    assert strict["by_law"]["A1"] == 1 and strict["by_law"]["A2"] == 1


# ------------------------------------------------------------------ pin4
def test_rc_ladder_sfw_never_echoes(tmp_path):
    assert m.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2
    (tmp_path / "empty").mkdir()
    assert m.main(["--root", str(tmp_path / "empty"), "--quiet"]) == 2
    make_site(tmp_path)
    page(tmp_path, "a.html", "media/card.png")
    assert m.main(["--root", str(tmp_path), "--top", "0", "--quiet"]) == 2
    nsfw = tmp_path / "nsfw"
    (nsfw / "media").mkdir(parents=True)
    (nsfw / "media" / "porn-card.png").write_bytes(PNG)
    page(nsfw, "a.html", "media/porn-card.png")
    md = nsfw / "out.md"
    js = nsfw / "out.json"
    rc = m.main(["--root", str(nsfw), "--quiet",
                 "--md-out", str(md), "--json-out", str(js)])
    assert rc == 3
    assert not md.exists() and not js.exists()


def test_unquoted_and_name_attr_harvested(tmp_path):
    make_site(tmp_path)
    (tmp_path / "u.html").write_text(
        "<html><head>"
        "<meta property=og:image content=media/card.png>"
        '<meta NAME="OG:IMAGE:TYPE" content="image/png">'
        "<meta property=og:image:width content=1200>"
        '<meta property="og:image:height" content="630">'
        "</head><body></body></html>", encoding="utf-8")
    rc = m.main(["--root", str(tmp_path), "--quiet",
                 "--json-out", str(tmp_path / "out.json")])
    assert rc == 0
    payload = json.loads((tmp_path / "out.json").read_text())
    assert payload["census"]["og_image_instances"] == 1
    assert payload["census"]["declared_type_total"] == 1
    assert payload["census"]["declared_hint_pairs_total"] == 1


# ------------------------------------------------------------------ pin5
def test_live_site_deterministic(tmp_path):
    site = REPO / "site"
    if not site.is_dir():
        import pytest
        pytest.skip("site/ absent")
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    assert m.main(["--root", str(site), "--quiet", "--json-out", str(a)]) == 0
    assert m.main(["--root", str(site), "--quiet", "--json-out", str(b)]) == 0
    assert a.read_bytes() == b.read_bytes()
    payload = json.loads(a.read_text())
    c = payload["census"]
    assert c["og_image_instances"] == 147       # W185 run cross-check (+live-search-eval-explainer)
    assert payload["assets"]["total_local"] == 101
    assert payload["assets"]["reused_ge2_pages"] == 10
    assert c["instances_external"] == 0 and c["instances_missing_local"] == 0
    assert c["declared_type_total"] == 75
    text = a.read_text()
    assert "page.html" not in text
    assert not payload["findings"] and not payload["advisories"]
