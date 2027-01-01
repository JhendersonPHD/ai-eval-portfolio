"""Behaviour tests for img_dim_budget_cli.

Every case builds header-valid fixtures in ``tmp_path``; no network, no
clock, no repo files. The assertions are on the CLI's own contract —
verdict laws, exit codes, and the published report — never on internal
call wiring.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import img_dim_budget_cli as T  # noqa: E402


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def write_case(tmp_path, images, audit=None, files=None, name="manifest.json"):
    """Write fixture images plus a manifest; return the manifest path."""
    for fname, blob in (files or {}).items():
        (tmp_path / fname).write_bytes(blob)
    doc = {"images": images}
    if audit is not None:
        doc["audit"] = audit
    mf = tmp_path / name
    mf.write_text(json.dumps(doc), encoding="utf-8")
    return mf


def cli(*argv):
    return T.run([str(a) for a in argv])


def make_jpeg(w, h, size):
    """A header-valid baseline JPEG of roughly ``size`` bytes."""
    app0 = (b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00"
            + b"\x00\x01\x00\x01\x00\x00")
    sof0 = (b"\xff\xc0" + struct.pack(">H", 11) + b"\x08"
            + struct.pack(">HH", h, w) + b"\x01\x01\x11\x00")
    blob = b"\xff\xd8" + app0 + sof0 + b"\xff\xd9"
    return blob + b"\x00" * max(0, size - len(blob))


def laws_of(out):
    """Finding/advisory law ids from a --json envelope."""
    doc = json.loads(out)
    return ({f["law"] for f in doc["findings"]},
            {a["law"] for a in doc["advisories"]})


def finding_laws(tmp_path, images, audit=None, files=None, *extra):
    mf = write_case(tmp_path, images, audit, files)
    rc, out = cli(mf, "--json", *extra)
    assert out, "expected a JSON envelope"
    return rc, laws_of(out)[0], laws_of(out)[1], json.loads(out)


# --------------------------------------------------------------------------
# fixture builders produce files both parsers agree on
# --------------------------------------------------------------------------


@pytest.mark.parametrize("maker,ext", [
    (T.make_png_sized, "png"),
    (T.make_webp_sized, "webp"),
    (T.make_avif_sized, "avif"),
])
def test_fixture_builders_decode_identically_in_both_parsers(
        tmp_path, maker, ext):
    p = tmp_path / f"probe.{ext}"
    p.write_bytes(maker(640, 480, 20_000))
    primary = T.G.read_header(p)[0]
    independent = T.independent_read(p)
    assert primary == (640, 480, ext)
    assert independent == primary


@pytest.mark.parametrize("w,h", [(1, 1), (1, 4000), (4000, 1), (1999, 3)])
def test_independent_avif_reads_ispe_fullbox_fields(tmp_path, w, h):
    """ispe is a FullBox: width/height sit 8 bytes past the fourcc.

    Reading them at +4 yields the version/flags word as the width, which
    made every AVIF look 0xN and broke --check on real alternate files.
    """
    p = tmp_path / "dims.avif"
    p.write_bytes(T.make_avif_sized(w, h, 8_000))
    assert T.independent_read(p) == (w, h, "avif")


def test_independent_avif_skips_a_decoy_ispe_byte_run(tmp_path):
    """A stray ``ispe`` inside a payload is not the property box."""
    ftyp = (struct.pack(">I", 24) + b"ftyp" + b"avif"
            + b"\x00\x00\x00\x00" + b"avifmif1")
    decoy = struct.pack(">I", 8) + b"ispe"          # size 8 -> not a FullBox
    real = (struct.pack(">I", 20) + b"ispe"
            + b"\x00\x00\x00\x00" + struct.pack(">II", 300, 200))
    blob = ftyp + decoy + real
    p = tmp_path / "decoy.avif"
    p.write_bytes(blob)
    assert T.independent_read(p) == (300, 200, "avif")


def test_independent_avif_rejects_non_avif_brands():
    assert T.independent_dims(b"\x00\x00\x00\x10ftypqt  \x00\x00\x00\x00") is None


# --------------------------------------------------------------------------
# exit-code contract
# --------------------------------------------------------------------------


def test_clean_manifest_exits_zero(tmp_path):
    mf = write_case(tmp_path,
                    [{"id": "a", "src": "a.png", "role": "icon"}],
                    files={"a.png": T.make_png_sized(64, 64, 2_000)})
    rc, out = cli(mf, "--json")
    assert rc == 0
    assert json.loads(out)["findings"] == []


def test_findings_exit_one(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(4000, 100, 2_000)})
    rc, _ = cli(mf)
    assert rc == 1


@pytest.mark.parametrize("argv,match", [
    ([], "required"),
    (["--json", "--markdown"], "exclusive"),
])
def test_usage_errors_exit_two(tmp_path, argv, match):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(8, 8, 900)})
    rc, out = cli(mf, *argv) if argv else cli()
    assert rc == 2
    assert match in out


@pytest.mark.parametrize("doc,match", [
    ("", "empty manifest"),
    ("{", "bad JSON"),
    ("[]", "no images"),
    ('{"nope": []}', "no images key"),
    ('{"images": {}}', "must be a list"),
    ('{"images": [{"src": "a.png"}]}', "missing non-empty string id"),
    ('{"images": [{"id": "a"}]}', "missing non-empty string src"),
    ('{"images": [{"id": "a", "src": "/etc/passwd"}]}', "must be relative"),
    ('{"images": [{"id": "a", "src": "../a.png"}]}', "must not escape"),
    ('{"images": [{"id": "a", "src": "a.png"}, {"id": "a", "src": "b.png"}]}',
     "duplicate id"),
    ('{"images": [{"id": "a", "src": "a.png", "width": -1}]}',
     "non-negative int"),
    ('{"images": [{"id": "a", "src": "a.png", "alternates": "x"}]}',
     "must be a list"),
    ('{"images": [{"id": "a", "src": "a.png", "role": ""}]}',
     "role must be a non-empty string"),
])
def test_manifest_contract_violations_exit_two(tmp_path, doc, match):
    mf = tmp_path / "manifest.json"
    mf.write_text(doc, encoding="utf-8")
    rc, out = cli(mf)
    assert rc == 2
    assert match in out


@pytest.mark.parametrize("audit", [
    {"max_bytes": 0},
    {"max_bytes": "big"},
    {"max_width": True},
    {"formats": "tiff"},
    {"formats": ""},
    {"formats": 7},
    {"exempt_roles": "og"},
])
def test_invalid_audit_config_exits_two(tmp_path, audit):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}], audit,
                    files={"a.png": T.make_png_sized(8, 8, 900)})
    rc, out = cli(mf)
    assert rc == 2
    assert out.startswith("error: ")


def test_protected_archive_paths_are_refused(tmp_path):
    for root in T.PROTECTED_ROOTS:
        d = tmp_path / root
        d.mkdir()
        mf = write_case(d, [{"id": "a", "src": "a.png"}],
                        files={"a.png": T.make_png_sized(8, 8, 900)})
        rc, out = cli(mf)
        assert rc == 2
        assert "protected archive" in out


# --------------------------------------------------------------------------
# manifest containers
# --------------------------------------------------------------------------


@pytest.mark.parametrize("key", T.IMAGE_KEYS)
def test_every_container_key_is_accepted(tmp_path, key):
    (tmp_path / "a.png").write_bytes(T.make_png_sized(8, 8, 900))
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps({key: [{"id": "a", "src": "a.png"}]}),
                  encoding="utf-8")
    rc, out = cli(mf, "--json")
    assert rc == 0
    assert json.loads(out)["totals"]["images"] == 1


def test_bare_top_level_array_is_accepted(tmp_path):
    (tmp_path / "a.png").write_bytes(T.make_png_sized(8, 8, 900))
    mf = tmp_path / "m.json"
    mf.write_text(json.dumps([{"id": "a", "src": "a.png"}]), encoding="utf-8")
    rc, out = cli(mf, "--json")
    assert rc == 0
    assert json.loads(out)["manifest_kind"] == "json"


def test_jsonl_stream_merges_the_audit_line(tmp_path):
    (tmp_path / "a.png").write_bytes(T.make_png_sized(4000, 10, 900))
    mf = tmp_path / "m.jsonl"
    mf.write_text(
        "# comment\n"
        "\n"
        '{"audit": {"max_width": 9999}}\n'
        '{"id": "a", "src": "a.png"}\n',
        encoding="utf-8")
    rc, out = cli(mf, "--json")
    assert rc == 0
    doc = json.loads(out)
    assert doc["manifest_kind"] == "jsonl"
    assert doc["config"]["max_width"] == 9999


def test_jsonl_without_records_exits_two(tmp_path):
    """A single JSONL line still parses as a document, so the stream needs a
    second line before the empty-rows branch is reachable."""
    mf = tmp_path / "m.jsonl"
    mf.write_text('# stream\n{"audit": {"max_width": 10}}\n', encoding="utf-8")
    rc, out = cli(mf)
    assert rc == 2
    assert "no image records" in out


@pytest.mark.parametrize("src,role", [
    ("media/social/og/status.png", "og"),
    ("assets/og-image.png", "og"),
    ("assets/status-og.png", "og"),
    ("assets/og_banner.png", "og"),
    ("video/hero-poster.png", "poster"),
    ("assets/favicon.png", "icon"),
    ("assets/apple-touch-icon.png", "icon"),
    ("assets/icon-16.png", "icon"),
    ("assets/hero.png", "content"),
])
def test_role_inference_from_path(src, role):
    assert T.infer_role(src) == role


def test_declared_role_overrides_inference(tmp_path):
    (tmp_path / "og-image.png").write_bytes(T.make_png_sized(8, 8, 900))
    mf = write_case(tmp_path, [{"id": "a", "src": "og-image.png",
                                "role": "content"}])
    rc, out = cli(mf, "--json")
    assert rc == 0
    assert json.loads(out)["images"][0]["role"] == "content"


# --------------------------------------------------------------------------
# the laws
# --------------------------------------------------------------------------


def test_d2_src_escaping_root_is_a_finding(tmp_path):
    """A symlink is the only way past the manifest's ``..`` rejection."""
    root = tmp_path / "root"
    root.mkdir()
    (tmp_path / "outside.png").write_bytes(T.make_png_sized(8, 8, 900))
    (root / "link.png").symlink_to(tmp_path / "outside.png")
    mf = write_case(root, [{"id": "a", "src": "link.png"}])
    rc, out = cli(mf, "--json")
    assert rc == 1
    assert laws_of(out)[0] == {"D2"}


def test_d3_missing_file_is_a_finding(tmp_path):
    rc, findings, _, doc = finding_laws(tmp_path, [{"id": "a", "src": "gone.png"}])
    assert rc == 1
    assert findings == {"D3"}
    assert doc["totals"]["unprobed"] == 1


def test_d4_undecodable_header_is_a_finding(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": b"not an image at all"})
    rc, out = cli(mf, "--json")
    assert rc == 1
    assert laws_of(out)[0] == {"D4"}


def test_d4_format_outside_the_allowlist_is_a_finding(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.webp"}],
                    files={"a.webp": T.make_webp_sized(64, 64, 4_000)})
    rc, out = cli(mf, "--json", "--formats", "png")
    assert rc == 1
    assert laws_of(out)[0] == {"D4"}
    assert "allowlist" in json.loads(out)["findings"][0]["detail"]


def test_d5_declared_dimensions_must_match_the_probe(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "width": 100,
                                "height": 60}],
                    files={"a.png": T.make_png_sized(64, 64, 900)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    assert laws_of(out)[0] == {"D5"}
    detail = json.loads(out)["findings"][0]["detail"]
    assert "100" in detail and "64" in detail


def test_d6_declared_bytes_must_match_the_file(tmp_path):
    blob = T.make_png_sized(64, 64, 4_000)
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png",
                                "bytes": len(blob) + 1}],
                    files={"a.png": blob})
    rc, out = cli(mf, "--json")
    assert rc == 1
    assert laws_of(out)[0] == {"D6"}


@pytest.mark.parametrize("dims,flag", [
    ((2401, 10), "--max-width"),
    ((10, 2401), "--max-height"),
])
def test_d7_dimension_ceiling(tmp_path, dims, flag):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(*dims, 900)})
    rc, out = cli(mf, "--json", flag, "2400")
    assert rc == 1
    assert laws_of(out)[0] == {"D7"}


def test_d7_pixel_ceiling_fires_when_each_side_passes(tmp_path):
    """2000x2000 clears both 2400 side ceilings but is 4M px over a 1M cap."""
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(2000, 2000, 2_000)})
    rc, out = cli(mf, "--json", "--max-pixels", "1000000")
    assert rc == 1
    assert laws_of(out)[0] == {"D7"}
    assert "max_pixels" in json.loads(out)["findings"][0]["detail"]


def test_d8_oversized_png(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(400, 400, 200_000)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    assert "D8" in laws_of(out)[0]


def test_d8_does_not_apply_to_lossy_legacy_raster(tmp_path):
    """JPEG is lossy: png_max_bytes is a lossless-only ceiling."""
    mf = write_case(tmp_path, [{"id": "a", "src": "a.jpg", "role": "icon"}],
                    files={"a.jpg": make_jpeg(400, 400, 200_000)})
    rc, out = cli(mf, "--json")
    assert rc == 0
    assert laws_of(out)[0] == set()


def test_d9_missing_alternate_names_the_rejected_candidates(tmp_path):
    mf = write_case(
        tmp_path, [{"id": "a", "src": "a.png", "role": "content"}],
        files={"a.png": T.make_png_sized(400, 400, 90_000),
               "a.webp": T.make_webp_sized(400, 400, 120_000)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    doc = json.loads(out)
    d9 = [f for f in doc["findings"] if f["law"] == "D9"]
    assert len(d9) == 1
    assert "a.webp" in d9[0]["detail"]


def test_d9_is_silent_below_the_alternate_min_bytes(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "content"}],
                    files={"a.png": T.make_png_sized(64, 64, 4_000)})
    rc, out = cli(mf, "--json")
    assert rc == 0
    assert laws_of(out)[0] == set()


def test_d9_is_silent_for_an_exempt_role(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "og"}],
                    files={"a.png": T.make_png_sized(1200, 630, 90_000)})
    rc, out = cli(mf, "--json")
    assert rc == 0


def test_d9_exemption_is_configurable(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "og"}],
                    files={"a.png": T.make_png_sized(1200, 630, 90_000)})
    rc, out = cli(mf, "--json", "--exempt-roles", "icon")
    assert rc == 1
    assert "D9" in laws_of(out)[0]


def test_d9_accepts_a_usable_sibling_the_manifest_never_declared(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "content"}],
                    files={"a.png": T.make_png_sized(400, 400, 90_000),
                           "a.avif": T.make_avif_sized(400, 400, 20_000)})
    rc, out = cli(mf, "--json")
    assert rc == 0
    doc = json.loads(out)
    assert doc["totals"]["with_usable_alternate"] == 1
    assert doc["images"][0]["alternates"][0]["declared"] is False


def test_d10_declared_alternate_that_does_not_exist(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "content",
                                "alternates": ["a.webp"]}],
                    files={"a.png": T.make_png_sized(400, 400, 90_000)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    doc = json.loads(out)
    d10 = [f for f in doc["findings"] if f["law"] == "D10"]
    assert len(d10) == 1
    assert d10[0]["src"] == "a.webp"


def test_d10_absent_sibling_is_not_reported_as_a_declared_alternate(tmp_path):
    """Nobody claimed a.webp; an absent sibling must not become a D10."""
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "content"}],
                    files={"a.png": T.make_png_sized(400, 400, 90_000)})
    rc, out = cli(mf, "--json")
    assert "D10" not in laws_of(out)[0]


def test_d10_extension_claiming_the_wrong_format(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "content",
                                "alternates": ["a.webp"]}],
                    files={"a.png": T.make_png_sized(400, 400, 90_000),
                           "a.webp": T.make_png_sized(400, 400, 20_000)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    detail = [f["detail"] for f in json.loads(out)["findings"]
              if f["law"] == "D10"][0]
    assert "webp" in detail and "png" in detail


def test_d10_alternate_that_is_not_a_modern_format(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "content",
                                "alternates": ["a.gif"]}],
                    files={"a.png": T.make_png_sized(400, 400, 90_000),
                           "a.gif": b"GIF89a" + struct.pack("<HH", 400, 400)
                           + b"\x00" * 200})
    rc, out = cli(mf, "--json")
    assert rc == 1
    assert "D10" in laws_of(out)[0]


def test_d11_alternate_with_different_dimensions(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "content",
                                "alternates": ["a.webp"]}],
                    files={"a.png": T.make_png_sized(400, 400, 90_000),
                           "a.webp": T.make_webp_sized(200, 200, 20_000)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    doc = json.loads(out)
    assert "D11" in {f["law"] for f in doc["findings"]}
    assert "D9" in {f["law"] for f in doc["findings"]}
    assert doc["totals"]["with_usable_alternate"] == 0


def test_d11_alternate_that_is_not_smaller(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "content",
                                "alternates": ["a.webp"]}],
                    files={"a.png": T.make_png_sized(400, 400, 90_000),
                           "a.webp": T.make_webp_sized(400, 400, 95_000)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    assert "D11" in laws_of(out)[0]


def test_a_modern_source_is_never_its_own_alternate(tmp_path):
    """hero.webp's own path is a same-stem candidate; D11 must not fire."""
    mf = write_case(tmp_path, [{"id": "a", "src": "a.webp", "role": "content"}],
                    files={"a.webp": T.make_webp_sized(400, 400, 20_000)})
    rc, out = cli(mf, "--json")
    assert rc == 0
    assert laws_of(out)[0] == set()


def test_d12_og_in_a_format_scrapers_reject(tmp_path):
    mf = write_case(tmp_path, [{"id": "og", "src": "og.avif", "role": "og"}],
                    files={"og.avif": T.make_avif_sized(1200, 630, 20_000)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    assert "D12" in laws_of(out)[0]


def test_d12_does_not_fire_for_a_webp_og_card(tmp_path):
    """WebP og:image was accepted by all 13 platforms in the 2026-11 test."""
    mf = write_case(tmp_path, [{"id": "og", "src": "og.webp", "role": "og"}],
                    files={"og.webp": T.make_webp_sized(1200, 630, 20_000)})
    rc, out = cli(mf, "--json")
    findings, advisories = laws_of(out)
    assert rc == 0
    assert "D12" not in findings
    assert "A5" in advisories


def test_d13_byte_ceiling_applies_to_every_format(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.webp", "role": "icon"}],
                    files={"a.webp": T.make_webp_sized(64, 64, 30_000)})
    rc, out = cli(mf, "--json", "--max-bytes", "10000")
    assert rc == 1
    assert "D13" in laws_of(out)[0]


def test_overlapping_byte_laws_both_report(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "icon"}],
                    files={"a.png": T.make_png_sized(64, 64, 500_000)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    assert {"D8", "D13"} <= laws_of(out)[0]


# --------------------------------------------------------------------------
# advisories
# --------------------------------------------------------------------------


def test_a1_near_the_byte_cap(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.webp", "role": "icon"}],
                    files={"a.webp": T.make_webp_sized(64, 64, 39_000)})
    rc, out = cli(mf, "--json", "--max-bytes", "40000")
    assert rc == 0
    assert "A1" in laws_of(out)[1]


def test_a2_absent_declarations(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "icon"}],
                    files={"a.png": T.make_png_sized(8, 8, 900)})
    rc, out = cli(mf, "--json")
    assert rc == 0
    assert "A2" in laws_of(out)[1]


def test_a2_is_silent_once_anything_is_declared(tmp_path):
    blob = make_jpeg(64, 64, 4_000)
    mf = write_case(tmp_path, [{"id": "a", "src": "a.jpg", "role": "icon",
                                "width": 64, "height": 64, "bytes": len(blob)}],
                    files={"a.jpg": blob})
    rc, out = cli(mf, "--json")
    assert rc == 0
    assert laws_of(out) == (set(), set())


def test_a3_unoptimised_lossless_bytes_per_pixel(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "icon"}],
                    files={"a.png": T.make_png_sized(100, 100, 60_000)})
    rc, out = cli(mf, "--json", "--bpp", "3")
    assert rc == 0
    assert "A3" in laws_of(out)[1]


def test_a4_declared_alternate_on_an_exempt_role(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "og",
                                "alternates": ["a.webp"]}],
                    files={"a.png": T.make_png_sized(1200, 630, 90_000),
                           "a.webp": T.make_webp_sized(1200, 630, 20_000)})
    rc, out = cli(mf, "--json")
    assert rc == 0
    assert "A4" in laws_of(out)[1]


def test_strict_advisories_promote_them_to_findings(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "icon"}],
                    files={"a.png": T.make_png_sized(8, 8, 900)})
    rc, out = cli(mf, "--json", "--strict-advisories")
    assert rc == 1
    doc = json.loads(out)
    assert doc["strict_advisories"] is True
    assert "A2" in {a["law"] for a in doc["advisories"]}


def test_strict_advisories_on_a_clean_run_exits_zero(tmp_path):
    blob = make_jpeg(64, 64, 4_000)
    mf = write_case(tmp_path, [{"id": "a", "src": "a.jpg", "role": "icon",
                                "width": 64, "height": 64, "bytes": len(blob)}],
                    files={"a.jpg": blob})
    rc, _ = cli(mf, "--strict-advisories")
    assert rc == 0


# --------------------------------------------------------------------------
# report envelope, --check, --baseline
# --------------------------------------------------------------------------


def test_json_envelope_carries_the_resolved_config_and_census(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "icon"}],
                    {"max_bytes": 12345},
                    files={"a.png": T.make_png_sized(64, 48, 4_000)})
    rc, out = cli(mf, "--json")
    doc = json.loads(out)
    assert doc["schema"] == T.SCHEMA
    assert doc["version"] == T.VERSION
    assert doc["config"]["max_bytes"] == 12345
    row = doc["images"][0]
    assert (row["width"], row["height"], row["format"]) == (64, 48, "png")
    assert row["pixels"] == 64 * 48
    assert row["probed"] is True
    assert doc["totals"]["bytes"] == row["bytes"]
    assert doc["totals"]["lossless"] == 1


def test_markdown_report_lists_findings(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(4000, 10, 900)})
    rc, out = cli(mf, "--markdown")
    assert rc == 1
    assert out.startswith("# Image dimension")
    assert "| D7 |" in out


def test_out_writes_the_report_and_keeps_the_exit_code(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(4000, 10, 900)})
    dest = tmp_path / "sub" / "report.json"
    rc, out = cli(mf, "--json", "--out", dest)
    assert rc == 1
    assert out == ""
    assert json.loads(dest.read_text(encoding="utf-8"))["findings"]


def test_quiet_suppresses_text_but_not_a_requested_format(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(4000, 10, 900)})
    rc, out = cli(mf, "--quiet")
    assert (rc, out) == (1, "")
    rc, out = cli(mf, "--quiet", "--json")
    assert out.startswith("{")


def test_version_envelope(tmp_path):
    rc, out = cli("--version")
    doc = json.loads(out)
    assert rc == 0
    assert doc["version"] == T.VERSION
    assert doc["exempt_roles"] == list(T.DEFAULT_EXEMPT_ROLES)


def test_check_reproduces_its_own_report(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "content"}],
                    files={"a.png": T.make_png_sized(400, 400, 90_000),
                           "a.avif": T.make_avif_sized(400, 400, 20_000)})
    rc, out = cli(mf, "--json")
    report = tmp_path / "report.json"
    report.write_text(out, encoding="utf-8")
    rc, out = cli(report, "--check", "--root", tmp_path)
    assert rc == 0
    assert "reproduces" in out


def test_check_reproduces_a_report_with_findings_and_keeps_rc_one(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(4000, 10, 900)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    report = tmp_path / "report.json"
    report.write_text(out, encoding="utf-8")
    rc, out = cli(report, "--check", "--root", tmp_path)
    assert rc == 1
    assert "reproduces" in out


def test_check_detects_a_fabricated_finding(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "icon"}],
                    files={"a.png": T.make_png_sized(8, 8, 900)})
    rc, out = cli(mf, "--json")
    doc = json.loads(out)
    doc["findings"].append({"law": "D7", "id": "ghost", "src": "a.png",
                            "detail": "invented"})
    report = tmp_path / "report.json"
    report.write_text(json.dumps(doc), encoding="utf-8")
    rc, out = cli(report, "--check", "--root", tmp_path)
    assert rc == 2
    assert "no longer reproduces" in out


def test_check_detects_a_suppressed_finding(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(4000, 10, 900)})
    rc, out = cli(mf, "--json")
    doc = json.loads(out)
    doc["findings"] = []
    report = tmp_path / "report.json"
    report.write_text(json.dumps(doc), encoding="utf-8")
    rc, out = cli(report, "--check", "--root", tmp_path)
    assert rc == 2
    assert "missing from the report" in out


def test_check_detects_a_file_that_changed_on_disk(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "icon"}],
                    files={"a.png": T.make_png_sized(8, 8, 900)})
    rc, out = cli(mf, "--json")
    report = tmp_path / "report.json"
    report.write_text(out, encoding="utf-8")
    (tmp_path / "a.png").write_bytes(T.make_png_sized(8, 8, 5_000))
    rc, out = cli(report, "--check", "--root", tmp_path)
    assert rc == 2
    assert "disk says" in out


def test_check_rejects_a_non_report(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(8, 8, 900)})
    rc, out = cli(mf, "--check")
    assert rc == 2
    assert "not an img-dim-budget report" in out


def test_check_rejects_unparseable_input(tmp_path):
    """A one-line JSONL stream parses as a document, so it reaches the schema
    guard; only genuinely unparseable text hits the JSON-report error."""
    mf = tmp_path / "m.txt"
    mf.write_text("# not JSON at all\n", encoding="utf-8")
    rc, out = cli(mf, "--check")
    assert rc == 2
    assert "needs a JSON report" in out


def test_baseline_gates_only_new_findings(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(4000, 10, 900)})
    rc, out = cli(mf, "--json")
    assert rc == 1
    base = tmp_path / "base.json"
    base.write_text(out, encoding="utf-8")
    rc, out = cli(mf, "--json", "--baseline", base)
    doc = json.loads(out)
    assert rc == 0
    assert doc["baseline"] == {"path": str(base), "suppressed": 1, "gated": 0}
    assert len(doc["suppressed_findings"]) == 1


def test_baseline_still_fails_on_a_new_finding(tmp_path):
    (tmp_path / "a.png").write_bytes(T.make_png_sized(64, 64, 900))
    (tmp_path / "b.png").write_bytes(T.make_png_sized(4000, 10, 900))
    first = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                       name="first.json")
    rc, out = cli(first, "--json")
    base = tmp_path / "base.json"
    base.write_text(out, encoding="utf-8")
    both = write_case(tmp_path, [{"id": "a", "src": "a.png"},
                                 {"id": "b", "src": "b.png"}],
                      name="both.json")
    rc, out = cli(both, "--json", "--baseline", base)
    doc = json.loads(out)
    assert rc == 1
    assert [f["id"] for f in doc["findings"]] == ["b"]


def test_baseline_rejects_a_non_object(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png", "role": "icon"}],
                    files={"a.png": T.make_png_sized(8, 8, 900)})
    base = tmp_path / "base.json"
    base.write_text("[]", encoding="utf-8")
    rc, out = cli(mf, "--baseline", base)
    assert rc == 2
    assert "must be a JSON object" in out


def test_cli_overrides_beat_the_manifest_audit_block(tmp_path):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    {"max_width": 10},
                    files={"a.png": T.make_png_sized(100, 10, 900)})
    rc, out = cli(mf, "--json", "--max-width", "500")
    assert rc == 0
    assert json.loads(out)["config"]["max_width"] == 500


# --------------------------------------------------------------------------
# demo fixture
# --------------------------------------------------------------------------


def test_demo_fixture_is_clean(tmp_path):
    rc, out = cli("--demo-fixture", tmp_path)
    assert rc == 0
    rc, out = cli(tmp_path / "manifest.json")
    assert rc == 0
    assert "CLEAN" in out


def test_demo_fixture_report_reproduces_under_check(tmp_path):
    cli("--demo-fixture", tmp_path)
    rc, out = cli(tmp_path / "manifest.json", "--json")
    report = tmp_path / "report.json"
    report.write_text(out, encoding="utf-8")
    rc, out = cli(report, "--check", "--root", tmp_path)
    assert rc == 0


def test_main_returns_the_exit_code(tmp_path, capsys):
    mf = write_case(tmp_path, [{"id": "a", "src": "a.png"}],
                    files={"a.png": T.make_png_sized(4000, 10, 900)})
    assert T.main([str(mf), "--quiet"]) == 1
    assert capsys.readouterr().out == ""
