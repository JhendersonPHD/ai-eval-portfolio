#!/usr/bin/env python3
"""W487 offline tests for scripts/img_intrinsic_dim_mismatch_cli.py (no network)."""
import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "scripts" / "img_intrinsic_dim_mismatch_cli.py"


def load():
    spec = importlib.util.spec_from_file_location("idm_w487", CLI)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["idm_w487"] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = load()


# ---------------------------------------------------------------- fixtures

def png(w: int, h: int) -> bytes:
    def chunk(t: bytes, d: bytes) -> bytes:
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00" * (w * 3))) + chunk(b"IEND", b""))


def avif(w: int, h: int) -> bytes:
    """Minimal avif-ish container: ftyp + meta{iprp{ipco{ispe}}}.

    Box sizes are built from the inside out; `meta` carries the 4-byte
    version/flags the real format has, which the walker must skip.
    """
    def box(t: bytes, body: bytes) -> bytes:
        return struct.pack(">I", 8 + len(body)) + t + body
    ispe = box(b"ispe", b"\x00\x00\x00\x00" + struct.pack(">II", w, h))
    ipco = box(b"ipco", ispe)
    iprp = box(b"iprp", ipco)
    meta = box(b"meta", b"\x00\x00\x00\x00" + iprp)
    ftyp = box(b"ftyp", b"avif" + b"\x00\x00\x00\x00" + b"mif1avif")
    return ftyp + meta


def build(tmp: Path, files: dict, html: str, page: str = "p.html") -> Path:
    """Write asset files (bytes) + one page; returns the page path."""
    site = tmp / "site"
    (site / "img").mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (site / "img" / name).write_bytes(data)
    (site / page).write_text(
        f"<!doctype html><html><head><title>t</title></head><body>{html}</body></html>",
        encoding="utf-8")
    return site


def run(tmp: Path, *extra: str):
    return subprocess.run([sys.executable, str(CLI), "--base", str(tmp), *extra],
                          capture_output=True, text=True)


def laws(rep):
    return sorted(r["law"] for r in rep["findings"])


# ------------------------------------------------------------ parse_srcset

def test_parse_srcset_plain_and_descriptors():
    got = MOD.parse_srcset("a.png 1x, b.png 2x")
    assert [(c["url"], c["w"], c["d"]) for c in got] == [("a.png", None, 1.0), ("b.png", None, 2.0)]
    assert [c["url"] for c in MOD.parse_srcset("s.png 320w, m.png 640w 1x")] == ["s.png", "m.png"]


def test_parse_srcset_comma_in_url_terminates_candidate():
    # spec: a URL ending in a comma closes the candidate (internal commas are fine
    # only when the URL token itself ends with one)
    got = MOD.parse_srcset("with,comma.png, x.png 200w")
    assert [c["url"] for c in got] == ["with,comma.png", "x.png"]
    assert got[1]["w"] == 200


def test_parse_srcset_commas_inside_parens_are_not_separators():
    got = MOD.parse_srcset("p(a,b).png 640w, q.png 1280w")
    assert [(c["url"], c["w"]) for c in got] == [("p(a,b).png", 640), ("q.png", 1280)]


def test_parse_srcset_last_descriptor_wins_and_junk_dropped():
    got = MOD.parse_srcset("x.png 100w 400w bogus 2x")[0]
    assert got["w"] == 400 and got["d"] == 2.0


def test_parse_srcset_empty_and_whitespace_only():
    assert MOD.parse_srcset("") == [] and MOD.parse_srcset("  ,, ") == []


def test_parse_srcset_url_without_descriptor():
    assert MOD.parse_srcset("solo.png") == [{"url": "solo.png", "w": None, "d": None, "raw": "solo.png"}]


# ---------------------------------------------------------------- N1

def test_N1_overstated_descriptor():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"big.png": png(640, 320)},
              '<img src="img/big.png" srcset="img/big.png 2000w" width="640" height="320">')
        rep = MOD.audit(["site"], t, 0.02, 0.02, [])
        assert laws(rep) == ["N1"]
        r = rep["findings"][0]
        assert r["descriptor"] == 2000 and r["intrinsic_width"] == 640
        assert r["direction"] == "overstated" and r["delta_pct"] > 200
        assert rep["summary"]["errors"] == 1


def test_N1_understated_descriptor_signed():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"o.png": png(1200, 600)}, '<img srcset="img/o.png 400w">')
        r = MOD.audit(["site"], t, 0.02, 0.02, [])["findings"][0]
        assert r["direction"] == "understated" and r["delta_pct"] < 0


def test_N1_within_tolerance_is_silent():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"o.png": png(1000, 500)}, '<img srcset="img/o.png 1010w">')  # +1.0%
        rep = MOD.audit(["site"], t, 0.02, 0.02, [])
        assert rep["findings"] == [] and rep["summary"]["decoded"] == 1


def test_N1_tolerance_is_configurable():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"o.png": png(1000, 500)}, '<img srcset="img/o.png 1100w">')  # +10%
        assert laws(MOD.audit(["site"], t, 0.02, 0.02, [])) == ["N1"]
        assert MOD.audit(["site"], t, 0.20, 0.20, [])["findings"] == []

# ---------------------------------------------------------------- N2

def test_N2_candidate_aspect_split():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"a.png": png(600, 300), "b.png": png(600, 600)},
              '<img srcset="img/a.png 600w, img/b.png 600w">')
        rep = MOD.audit(["site"], t, 0.02, 0.02, [])
        assert laws(rep) == ["N2"]
        assert rep["findings"][0]["spread_pct"] == 50.0


def test_N2_same_aspect_across_widths_passes():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"s.png": png(320, 160), "l.png": png(1280, 640)},
              '<img srcset="img/s.png 320w, img/l.png 1280w">')
        assert MOD.audit(["site"], t, 0.02, 0.02, [])["findings"] == []


def test_N2_counts_pairs_not_transitively():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"a.png": png(100, 50), "b.png": png(200, 120), "c.png": png(300, 150)},
              '<img srcset="img/a.png 100w, img/b.png 200w, img/c.png 300w">')
        got = [f for f in MOD.audit(["site"], t, 0.02, 0.02, [])["findings"] if f["law"] == "N2"]
        # pairwise rows (no transitive closure): a/b differ, b/c differ, a/c match
        assert {(f["url"], f["other"]) for f in got} == {("img/a.png", "img/b.png"), ("img/b.png", "img/c.png")}


# ------------------------------------------------------- N3 / N5 census

def test_N3_missing_candidate_is_advisory_only():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {}, '<img srcset="img/gone.png 800w">')
        rep = MOD.audit(["site"], t, 0.02, 0.02, [])
        assert laws(rep) == ["N3"]
        assert rep["findings"][0]["severity"] == "advisory"
        assert rep["summary"]["missing"] == 1 and rep["summary"]["errors"] == 0


def test_N5_undecodable_header_counted_not_passed():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"x.png": b"not really a png at all"},
              '<img srcset="img/x.png 900w">')
        rep = MOD.audit(["site"], t, 0.02, 0.02, [])
        assert laws(rep) == ["N5"]
        assert rep["summary"]["undecodable"] == 1 and rep["summary"]["checked"] == 1


def test_remote_and_data_urls_are_skipped():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {}, '<img srcset="https://cdn/x.png 9999w, data:image/png;base64,AAA 5w">//')
        rep = MOD.audit(["site"], t, 0.02, 0.02, [])
        assert rep["findings"] == [] and rep["summary"]["missing"] == 0


# ---------------------------------------------------------------- N4

def test_N4_ratio_matching_but_absolutely_upscaled():
    """The W58-R4 blind spot: declared pair agrees in RATIO, loses on PIXELS."""
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"sm.png": png(600, 300)}, '<img src="img/sm.png" width="1200" height="600">')
        rep = MOD.audit(["site"], t, 0.02, 0.02, [])
        assert laws(rep) == ["N4"]
        r = rep["findings"][0]
        assert r["declared_width"] == 1200 and r["intrinsic_width"] == 600 and r["upscale"] == 2.0
        # W58 R4 compares RATIOS only: 1200/600 == 600/300 -> incumbent blind here
        assert 1200 / 600 == 600 / 300


def test_N4_vector_asset_is_exempt():
    """A 600-wide SVG declared at 1200 blurs nothing -- the UA re-renders it."""
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="600" height="300"></svg>'
        build(t, {"chart.svg": svg}, '<img src="img/chart.svg" width="1200" height="600">')
        assert MOD.audit(["site"], t, 0.02, 0.02, [])["findings"] == []


def test_N4_suppressed_when_srcset_ships_enough_pixels():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"sm.png": png(600, 300), "lg.png": png(1200, 600)},
              '<img src="img/sm.png" srcset="img/sm.png 600w, img/lg.png 1200w" '
              'width="1200" height="600">')
        assert MOD.audit(["site"], t, 0.02, 0.02, [])["findings"] == []


def test_N4_fires_when_largest_candidate_still_short():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"sm.png": png(600, 300), "md.png": png(900, 450)},
              '<img src="img/sm.png" srcset="img/sm.png 600w, img/md.png 900w" '
              'width="1800" height="900">')
        got = [f for f in MOD.audit(["site"], t, 0.02, 0.02, [])["findings"] if f["law"] == "N4"]
        assert len(got) == 1 and got[0]["intrinsic_width"] == 900


def test_N4_percentage_and_junk_widths_ignored():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"sm.png": png(600, 300)},
              '<img src="img/sm.png" width="100%"><img src="img/sm.png" width="auto">'
              '<img src="img/sm.png" width="12in">')
        assert MOD.audit(["site"], t, 0.02, 0.02, [])["findings"] == []


# ---------------------------------------------------------------- N6

def test_N6_density_pair_buys_nothing():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"a.png": png(600, 300), "b.png": png(600, 300)},
              '<img srcset="img/a.png 1x, img/b.png 2x">')
        rep = MOD.audit(["site"], t, 0.02, 0.02, [])
        assert laws(rep) == ["N6"] and rep["findings"][0]["density"] == 2.0


def test_N6_correct_density_pair_passes():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"a.png": png(600, 300), "b.png": png(1200, 600)},
              '<img srcset="img/a.png 1x, img/b.png 2x">')
        assert MOD.audit(["site"], t, 0.02, 0.02, [])["findings"] == []


# ---------------------------------------------------------------- avif

def test_avif_ispe_decodes():
    assert MOD.intrinsic_size_ext.__doc__
    got = MOD._ispe_size(avif(1600, 900))
    assert got == (1600.0, 900.0)


def test_N1_over_avif_asset():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"f.avif": avif(800, 400)}, '<img srcset="img/f.avif 2000w">')
        got = [f for f in MOD.audit(["site"], t, 0.02, 0.02, [])["findings"] if f["law"] == "N1"]
        assert len(got) == 1 and got[0]["intrinsic_width"] == 800


# ------------------------------------------------------- structure / scope

def test_script_body_srcset_not_judged():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {}, '<script>var h = "<img srcset=\'ghost.png 9999w\'>";</script>')
        assert MOD.audit(["site"], t, 0.02, 0.02, [])["findings"] == []


def test_page_relative_asset_paths_resolve():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        (t / "site" / "deep").mkdir(parents=True)
        (t / "site" / "img").mkdir(parents=True)
        (t / "site" / "img" / "o.png").write_bytes(png(500, 250))
        (t / "site" / "deep" / "d.html").write_text(
            '<html><body><img src="../img/o.png" srcset="../img/o.png 1500w"></body></html>',
            encoding="utf-8")
        rep = MOD.audit(["site"], t, 0.02, 0.02, [])
        assert rep["findings"][0]["page"] == "site/deep/d.html"
        assert rep["findings"][0]["intrinsic_width"] == 500


def test_allow_regex_safelists_by_url():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"a.png": png(400, 200), "b.png": png(400, 200)},
              '<img srcset="img/a.png 900w"><img srcset="img/b.png 900w">')
        import re
        assert len(MOD.audit(["site"], t, 0.02, 0.02, [])["findings"]) == 2
        rep = MOD.audit(["site"], t, 0.02, 0.02, [re.compile(r"img/a\.png$")])
        assert [f["url"] for f in rep["findings"]] == ["img/b.png"]


def test_deterministic_sorted_output():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"a.png": png(400, 200), "b.png": png(300, 300)},
              '<img srcset="img/b.png 500w"><img srcset="img/a.png 900w, img/b.png 500w">',
              page="z.html")
        (t / "site" / "a.html").write_text(
            '<html><body><img srcset="img/a.png 900w"></body></html>', encoding="utf-8")
        r1 = MOD.audit(["site"], t, 0.02, 0.02, [])
        r2 = MOD.audit(["site"], t, 0.02, 0.02, [])
        assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
        keys = [(f["page"], f["line"], f["law"]) for f in r1["findings"]]
        assert keys == sorted(keys)


# ------------------------------------------------------------------ CLI

def test_cli_rc_and_writers():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"a.png": png(400, 200)}, '<img srcset="img/a.png 1200w" width="900">')
        r = run(t, "--root", "site", "--json-out", str(t / "r.json"), "--md-out", str(t / "r.md"))
        assert r.returncode == 1, r.stderr
        rep = json.loads((t / "r.json").read_text())
        assert rep["schema"] == "l3-portfolio/img-intrinsic-dim-mismatch/v1"
        assert rep["summary"]["by_law"]["N1"] == 1
        md = (t / "r.md").read_text()
        assert md.startswith("# img intrinsic-dimension mismatch") and "|N1|" in md


def test_cli_clean_root_returns_zero():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"a.png": png(400, 200)}, '<img src="img/a.png" width="400" height="200">')
        r = run(t, "--root", "site")
        assert r.returncode == 0, r.stderr
        assert "findings: none" in r.stdout


def test_cli_strict_advisories_flips_rc():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        build(t, {"a.png": png(400, 200)}, '<img src="img/a.png" width="900" height="450">')
        assert run(t, "--root", "site").returncode == 0
        assert run(t, "--root", "site", "--strict-advisories").returncode == 1


def test_input_laws_rc2():
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        assert run(t, "--root", "nope").returncode == 2
        (t / "site").mkdir()
        (t / "site" / "readme.txt").write_text("no html")
        assert run(t, "--root", "site").returncode == 2
        build(t, {"a.png": png(400, 200)}, '<img srcset="img/a.png 1200w">')
        r = run(t, "--root", "site", "--allow", "([")
        assert r.returncode == 2 and "input law" in r.stderr and "Traceback" not in r.stderr


if __name__ == "__main__":
    sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q", __file__]))
