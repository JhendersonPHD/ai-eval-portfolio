#!/usr/bin/env python3
"""test_check_og_image_dimensions.py — unit pins for tools/check_og_image_dimensions.py (wave 363).

Pins, over tmp_path fixtures only (the lane's real metadata files are never
mutated): clean declared-vs-header pass; every finding kind F1-F6 incl. the
W362 numeric-string-accepts and bool-refused laws; F1 via escaping/missing
paths; dims probes delegated to the W405 module (PNG IHDR / WebP VP8X decode,
garbage undecodable); HTML positional hint pairing (2nd og:image binds its own
hint), orphan/duplicate census; advisory rc-neutrality vs --strict-advisories;
every InputLaw rc 2; byte-identical JSON determinism; --md-out/--json-out writes.

Stdlib + pytest only. Imports the module by unique importlib spec (tools/
convention, test_video_asset_validator.py precedent).
"""

from __future__ import annotations

import importlib.util
import json
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("w363_og_dims_check", HERE / "check_og_image_dimensions.py")
assert spec and spec.loader
cli = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cli)


# ------------------------------------------------------------ asset builders

def make_png(path: Path, w: int, h: int) -> None:
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + b"\x00\x00\x00\x0dIHDR"
        + struct.pack(">II", w, h)
        + b"\x08\x06\x00\x00\x00"
    )

def make_webp_vp8x(path: Path, w: int, h: int) -> None:
    # probe law (check_og_image_dims.webp_dims): file b[24:27]/b[27:30] = canvas
    # w-1/h-1 little-endian. File layout: RIFF+size+WEBP = 12, chunk id 12:16,
    # chunk size 16:20, flags 20:24, dims 24:30 -> body = 4+4+3+3 = 14 bytes...
    # body counted from chunk id, pad is FOUR flag bytes.
    body = b"VP8X" + struct.pack("<I", 10) + b"\x00\x00\x00\x00" + (w - 1).to_bytes(3, "little") + (h - 1).to_bytes(3, "little")
    assert len(body) == 18  # chunk id 4 + size 4 + flags 4 + dims 6
    path.write_bytes(b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WEBP" + body)


def write_html(path: Path, metas: list) -> None:
    head = "\n".join(metas)
    path.write_text(
        "<!doctype html>\n<html><head>\n" + head + "\n</head><body><p>x</p></body></html>\n",
        encoding="utf-8",
    )


def meta(prop: str, content: str) -> str:
    return f'<meta property="{prop}" content="{content}">'


# ---------------------------------------------------------------- F-pass / F-mismatch

def test_clean_declaration_passes_and_every_finding_kind_fires(tmp_path: Path) -> None:
    make_png(tmp_path / "good.png", 1200, 630)
    make_png(tmp_path / "real.png", 640, 360)
    doc = [
        {"slug": "ok", "poster": "good.png", "width": 1200, "height": 630},
        {"slug": "wrong", "poster": "real.png", "width": 1280, "height": 720},
        {"slug": "width-only", "poster": "good.png", "width": 1200},
        {"slug": "junk", "poster": "good.png", "width": "abc", "height": 630},
        {"slug": "bool", "poster": "good.png", "width": True, "height": 630},
        {"slug": "zero", "poster": "good.png", "width": 0, "height": 630},
        {"slug": "numstr", "poster": "good.png", "width": "1200", "height": "630"},
    ]
    fx = tmp_path / "manifest.json"
    fx.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp_path / "r.json"

    rc = cli.main(["--fixture", str(fx), "--json-out", str(out)])
    assert rc == 1  # findings exist
    report = json.loads(out.read_text())
    rows = {r["subject"]: r for r in report["records"]}
    assert rows["ok"]["findings"] == [] and rows["ok"]["advisories"] == []
    assert rows["wrong"]["findings"] == ["height_mismatch", "width_mismatch"]
    assert rows["wrong"]["actual_width"] == 640 and rows["wrong"]["actual_height"] == 360
    assert rows["width-only"]["findings"] == ["hint_incomplete"]
    assert rows["junk"]["findings"] == ["hint_invalid"]
    assert rows["bool"]["findings"] == ["hint_invalid"]  # bool is an int in Python; refused
    assert rows["zero"]["findings"] == ["hint_invalid"]  # zero is not a positive hint
    assert rows["numstr"]["findings"] == []  # W362 law: numeric STRING is valid markup
    kinds = report["findings_by_kind"]
    assert kinds["width_mismatch"] == 1 and kinds["height_mismatch"] == 1
    assert kinds["hint_incomplete"] == 1 and kinds["hint_invalid"] == 3
    assert report["advisories_total"] == 0


# ------------------------------------------------------- F1 / F2 resolution + probes

def test_unresolved_escapes_and_undecodable(tmp_path: Path) -> None:
    site = tmp_path / "site"
    (site / "media").mkdir(parents=True)
    (tmp_path / "elsewhere.png").write_bytes(b"x")
    make_png(site / "media" / "card.png", 300, 200)

    doc = {
        "images": [
            {"id": "escape", "poster": "../elsewhere.png"},          # '..' refuses every base
            {"id": "gone", "poster": "media/nope.png"},              # no file anywhere
            {"id": "host-abs", "image": "https://example.org/media/card.png"},  # needs --asset-root
        ]
    }
    fx = tmp_path / "m.json"
    fx.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp_path / "r.json"

    rc = cli.main(["--fixture", str(fx), "--json-out", str(out)])  # no --asset-root yet
    assert rc == 1
    rows = {r["subject"]: r for r in json.loads(out.read_text())["records"]}
    assert rows["escape"]["findings"] == ["asset_unresolved"]
    assert rows["gone"]["findings"] == ["asset_unresolved"]
    assert rows["host-abs"]["findings"] == ["asset_unresolved"]

    # with site/ as asset root the host-independent mapping resolves; a headerless
    # payload then decodes to F2 instead of silently passing, and the PNG page
    # pair passes via the delegated W405 IHDR probe
    (site / "media" / "junk.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBPXXXX junk bytes here!!")
    write_html(
        site / "page.html",
        [
            meta("og:image", "media/junk.webp"),
            meta("og:image", "media/card.png"),
            meta("og:image:width", "300"),
            meta("og:image:height", "200"),
        ],
    )
    rc = cli.main(["--fixture", str(fx), "--fixture", str(site / "page.html"),
                   "--asset-root", str(site), "--json-out", str(out)])
    assert rc == 1
    rows = {r["subject"]: r for r in json.loads(out.read_text())["records"]}
    assert rows["host-abs"]["findings"] == []          # resolves to a decodable PNG now
    assert rows["host-abs"]["advisories"] == ["hint_absent"]
    assert rows["host-abs"]["resolved"].endswith("media/card.png")
    assert rows["host-abs"]["actual_width"] == 300 and rows["host-abs"]["actual_height"] == 200
    junk_row = rows["page.html#1"]
    card_row = rows["page.html#2"]
    assert junk_row["findings"] == ["dims_undecodable"]
    assert card_row["findings"] == [] and card_row["actual_width"] == 300


# ----------------------------------------- HTML positional pairing + advisory rc

def test_html_positional_pairing_and_advisory_rc(tmp_path: Path) -> None:
    make_webp_vp8x(tmp_path / "a.webp", 1200, 628)   # VP8X stores w-1: probe must read 1200x628
    make_png(tmp_path / "b.png", 800, 418)
    write_html(
        tmp_path / "two.html",
        [
            meta("og:image", "a.webp"),
            meta("og:image:width", "1200"),
            meta("og:image:height", "630"),           # height lies by 2 px
            meta("og:image:width", "999"),            # duplicate hint -> census only
            meta("og:image", "b.png"),                # second image, NO hints -> advisory
        ],
    )
    out = tmp_path / "r.json"
    rc = cli.main(["--fixture", str(tmp_path / "two.html"), "--json-out", str(out)])
    assert rc == 1  # the height lie is a finding
    report = json.loads(out.read_text())
    rows = {r["subject"]: r for r in report["records"]}
    assert rows["two.html#1"]["findings"] == ["height_mismatch"]
    assert rows["two.html#1"]["actual_width"] == 1200 and rows["two.html#1"]["actual_height"] == 628
    assert rows["two.html#2"]["findings"] == []
    assert rows["two.html#2"]["advisories"] == ["hint_absent"]
    assert report["advisories_total"] == 1
    assert report["census"]["duplicate_hints"] == 1

    # orphan hints (height before any og:image) are census, never judged
    write_html(
        tmp_path / "orphan.html",
        [meta("og:image:height", "720"), meta("og:image", "a.webp"),
         meta("og:image:width", "1200"), meta("og:image:height", "628")],
    )
    rc = cli.main(["--fixture", str(tmp_path / "orphan.html"), "--json-out", str(out)])
    assert rc == 0
    report = json.loads(out.read_text())
    assert report["census"]["orphan_hints"] == 1
    assert report["records"][0]["findings"] == []
    assert report["records"][0]["declared_height"] == 628  # the bound hint, not the orphan

    # advisory-only corpus: rc 0 by default, rc 1 only under --strict-advisories
    write_html(tmp_path / "bare.html", [meta("og:image", "b.png")])
    assert cli.main(["--fixture", str(tmp_path / "bare.html"),
                     "--md-out", str(tmp_path / "m.md")]) == 0
    assert cli.main(["--fixture", str(tmp_path / "bare.html"), "--strict-advisories"]) == 1
    md = (tmp_path / "m.md").read_text(encoding="utf-8")
    assert "## Advisories" in md and "800x418" in md
    # absent hints render as em-dash, never "None"
    write_html(tmp_path / "gone.html", [meta("og:image", "missing.png")])
    assert cli.main(["--fixture", str(tmp_path / "gone.html"),
                     "--md-out", str(tmp_path / "g.md")]) == 1
    gmd = (tmp_path / "g.md").read_text(encoding="utf-8")
    assert "| —x— | undecodable | asset_unresolved |" in gmd and "None" not in gmd


def test_dict_value_manifests_and_no_asset_skip(tmp_path: Path) -> None:
    make_png(tmp_path / "x.png", 100, 50)
    doc = {
        "entry-a": {"image": "x.png", "og_image_width": 100, "og_image_height": 50},
        "entry-b": {"title": "no asset key here"},
        "entry-c": {"file": "x.png", "declared_width": 100, "declared_height": 51},
    }
    fx = tmp_path / "dict.json"
    fx.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp_path / "r.json"
    rc = cli.main(["--fixture", str(fx), "--json-out", str(out)])
    assert rc == 1
    report = json.loads(out.read_text())
    rows = {r["subject"]: r for r in report["records"]}
    assert rows["entry-a"]["findings"] == []          # og_image_width alias + dict-values shape
    assert rows["entry-c"]["findings"] == ["height_mismatch"]
    assert report["census"]["records"] == 3            # entry-b counted in census
    assert report["census"]["skipped_no_asset"] == 1   # ... skipped in judgment


# ------------------------------------------------------------------ InputLaw rc 2
def test_input_laws_fail_closed(tmp_path: Path, capsys) -> None:
    good = tmp_path / "g.png"
    make_png(good, 10, 10)
    write_html(tmp_path / "ok.html", [meta("og:image", "g.png"),
                                      meta("og:image:width", "10"),
                                      meta("og:image:height", "10")])
    base = ["--fixture", str(tmp_path / "ok.html")]
    assert cli.main(base) == 0  # control

    assert cli.main(["--root", str(tmp_path / "nope")]) == 2            # root not a dir
    assert cli.main([]) == 2                                            # zero fixtures
    assert cli.main(["--fixture", str(tmp_path / "ghost.html")]) == 2   # not a file
    (tmp_path / "x.txt").write_text("hi")
    assert cli.main(["--fixture", str(tmp_path / "x.txt")]) == 2        # bad extension
    (tmp_path / "broken.json").write_text("{ not json")
    assert cli.main(["--fixture", str(tmp_path / "broken.json")]) == 2  # unparsable manifest
    (tmp_path / "scalar.json").write_text('"just a string"')
    assert cli.main(["--fixture", str(tmp_path / "scalar.json")]) == 2  # root not list/dict
    assert cli.main(base + ["--asset-root", str(tmp_path / "nowhere")]) == 2
    err = capsys.readouterr().err
    assert err.count("input-law:") == 7


def test_determinism_and_root_glob(tmp_path: Path) -> None:
    root = tmp_path / "root"
    (root / "sub").mkdir(parents=True)
    make_png(root / "p.png", 200, 105)
    make_png(root / "sub" / "q.png", 200, 105)
    # each fixture resolves assets against its OWN directory: data.json finds
    # root/p.png, sub/deep.html finds sub/q.png -- proves the own-dir base.
    write_html(root / "sub" / "deep.html", [meta("og:image", "q.png"),
                                            meta("og:image:width", "200"),
                                            meta("og:image:height", "105")])
    (root / "data.json").write_text(
        json.dumps({"file": "p.png", "width": 200, "height": 105}), encoding="utf-8")
    out1, out2 = tmp_path / "1.json", tmp_path / "2.json"   # outside the glob root
    assert cli.main(["--root", str(root), "--json-out", str(out1)]) == 0
    assert cli.main(["--root", str(root), "--json-out", str(out2)]) == 0
    assert out1.read_bytes() == out2.read_bytes()
    report = json.loads(out1.read_text())
    assert report["census"]["fixtures"] == 2          # sorted glob: data.json + sub/deep.html
    assert report["findings_total"] == 0
