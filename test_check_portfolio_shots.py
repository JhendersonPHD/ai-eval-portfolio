#!/usr/bin/env python3
"""test_check_portfolio_shots.py — targeted tests for the wave-97 portfolio
screenshot aspect-ratio & contrast report CLI
(scripts/check_portfolio_shots.py).

One test per law: F1 byte budget (including the exact ``>= max_kb*1024``
boundary), F2 dimension cap, F3 aspect strip, F4 WCAG contrast floor, F5
non-PNG; one per advisory: A1 near-budget, A2 palette-flat, A4 colour-census
overflow. Plus scanline filter-type equivalence, alpha exclusion from the
census, audit determinism, ``collect()`` scoping, and the ``main()`` exit
codes 0/1/2.

Fixtures are real PNGs written by the module's own stdlib writer, so the
decoder paths (colour types 0/2/6, filters 0-4) are exercised end-to-end
without a third-party encoder. STRICTLY SFW synthetic pixels, all under
``tmp_path`` (no repo writes, no heavy media).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent


def _load():
    path = REPO / "scripts" / "check_portfolio_shots.py"
    spec = importlib.util.spec_from_file_location(
        "check_portfolio_shots_mod", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


def _twotone(path: Path, w: int, h: int, level: int = 9) -> Path:
    """Gray PNG, dark top half / light bottom half: 2 colours, 21:1.

    Two tones keep the neutral fixtures clear of the F4 floor, so each test
    asserts on exactly one law.
    """
    half = h // 2
    MOD._write_png(path, w, h, 0,
                   [b"\x00" * w for _ in range(half)]
                   + [b"\xff" * w for _ in range(h - half)], level=level)
    return path


def _rgb(path: Path, w: int, h: int, rows: list[bytes]) -> Path:
    MOD._write_png(path, w, h, 2, rows)
    return path


def _dark(path: Path, w: int = 8, h: int = 8) -> Path:
    """One flat dark colour: contrast 1:1, under any sane floor."""
    return _rgb(path, w, h, [bytes([10, 10, 12] * w) for _ in range(h)])


def _codes(rep) -> list[str]:
    return [f["code"] for f in rep["findings"]]


# ------------------------------------------------------------- finding laws
def test_f1_fires_at_exact_cap_boundary(tmp_path):
    big = _twotone(tmp_path / "big.png", 80, 80, level=0)
    small = _twotone(tmp_path / "small.png", 20, 20, level=0)
    cap_kb = big.stat().st_size // 1024
    assert small.stat().st_size < cap_kb * 1024 <= big.stat().st_size
    rep = MOD.audit([big, small], max_kb=cap_kb)
    assert {(f["code"], Path(f["path"]).name) for f in rep["findings"]} \
        == {("F1", "big.png")}, rep["findings"]
    # one KiB of headroom clears the law
    assert _codes(MOD.audit([big], max_kb=cap_kb + 1)) == []


def test_f2_dimension_cap(tmp_path):
    # 1921x100 keeps the aspect at 19.21:1 so only the dimension cap fires
    p = _twotone(tmp_path / "wide.png", 1921, 100)
    rep = MOD.audit([p], max_kb=512, max_dim=1920)
    assert _codes(rep) == ["F2"], rep["findings"]
    assert rep["rows"][0]["width"] == 1921 and rep["rows"][0]["height"] == 100
    # the same file inside a raised cap is clean
    assert _codes(MOD.audit([p], max_dim=2000)) == []


def test_f3_aspect_strip_law(tmp_path):
    p = _twotone(tmp_path / "strip.png", 3, 120)
    assert _codes(MOD.audit([p], ratio=20)) == ["F3"], "40:1 strip must trip"
    assert _codes(MOD.audit([p], ratio=50)) == []  # under a raised limit


def test_f4_contrast_floor(tmp_path):
    # two close dark tones: a real fg/bg pair below the floor -> F4
    p = _rgb(tmp_path / "mud.png", 4, 2,
             [bytes([12, 12, 14] * 4), bytes([30, 30, 34] * 4)])
    rep = MOD.audit([p])
    assert _codes(rep) == ["F4"], rep["findings"]
    assert rep["rows"][0]["contrast"] < 3.0
    clean = _twotone(tmp_path / "clean.png", 8, 8)
    rep = MOD.audit([clean])
    assert _codes(rep) == [] and rep["rows"][0]["contrast"] == 21.0


def test_monochrome_swatch_is_advisory_not_finding(tmp_path):
    # W60 viewport contact sheets: one flat colour, no fg/bg pair to measure
    dark = _dark(tmp_path / "swatch.png")
    rep = MOD.audit([dark])
    assert _codes(rep) == [], rep["findings"]
    assert {a["code"] for a in rep["advisories"]} == {"A2", "A5"}, rep["advisories"]
    # strict ratchet restores the law
    assert _codes(MOD.audit([dark], exempt_mono=False)) == ["F4"]
    assert MOD.main([str(dark), "--no-exempt-mono"]) == 2


def test_f4_sits_on_the_floor_not_above(tmp_path):
    # #767676 on white is the canonical ~4.54:1 AA pair
    p = _rgb(tmp_path / "aa.png", 4, 2,
             [bytes([0x76, 0x76, 0x76] * 4), bytes([255, 255, 255] * 4)])
    cr = MOD.audit([p])["rows"][0]["contrast"]
    assert 4.4 < cr < 4.6, cr
    assert _codes(MOD.audit([p], min_contrast=3.0)) == []
    assert _codes(MOD.audit([p], min_contrast=4.6)) == ["F4"]


def test_f5_non_png_skips_the_geometry_laws(tmp_path):
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"\x89PNG\r\n\x1a\n" + b"junk")
    rep = MOD.audit([bad], max_kb=1, max_dim=1)
    assert _codes(rep) == ["F5"], rep["findings"]
    assert rep["rows"][0]["width"] is None and rep["rows"][0]["aspect"] is None


# ------------------------------------------------------------- advisories
def test_a1_near_budget_and_a2_palette_flat(tmp_path):
    big = _twotone(tmp_path / "big.png", 80, 80, level=0)
    rep = MOD.audit([big], max_kb=(big.stat().st_size + 2048) // 1024)
    assert _codes(rep) == []
    assert {a["code"] for a in rep["advisories"]} == {"A1", "A2"}, rep["advisories"]


def test_a4_colour_census_overflow(tmp_path):
    # 65x65 RGBA, every pixel unique -> past MAX_COLORS_TRACKED, contrast unknown
    px = bytearray()
    for i in range(65 * 65):
        px += bytes((i % 256, (i // 256) % 256, (i * 7) % 256, 255))
    p = tmp_path / "many.png"
    MOD._write_png(p, 65, 65, 6,
                   [bytes(px[y * 260:(y + 1) * 260]) for y in range(65)])
    rep = MOD.audit([p])
    assert "F4" not in _codes(rep), rep["findings"]
    assert any(a["code"] == "A4" for a in rep["advisories"]), rep["advisories"]
    assert rep["rows"][0]["contrast"] is None


def test_rgba_transparent_pixels_leave_the_census(tmp_path):
    # opaque dark + fully transparent light: only the dark colour is counted
    row = bytes([10, 10, 12, 255] * 4) + bytes([250, 250, 250, 0] * 4)
    p = tmp_path / "semi.png"
    MOD._write_png(p, 8, 4, 6, [row] * 4)
    rep = MOD.audit([p], exempt_mono=False)
    assert rep["rows"][0]["colors"] == 1, rep["rows"][0]
    assert _codes(rep) == ["F4"], rep["findings"]


def test_all_scanline_filter_types_decode_alike(tmp_path):
    rows = [bytes([v]) * 6 for v in (8, 8, 90, 90, 200)]
    seen = []
    for ft in range(5):
        p = tmp_path / f"filter{ft}.png"
        MOD._write_png(p, 6, 5, 0, rows, filter_byte=ft)
        rep = MOD.audit([p])["rows"][0]
        assert rep["colors"] == 3 and rep["contrast"] is not None, (ft, rep)
        seen.append((rep["colors"], rep["contrast"]))
    assert len(set(seen)) == 1, seen


# ------------------------------------------------------------- plumbing
def test_audit_is_deterministic_and_path_sorted(tmp_path):
    a = _twotone(tmp_path / "a.png", 8, 8)
    b = _dark(tmp_path / "b.png")
    r1 = json.dumps(MOD.audit([a, b]), sort_keys=True)
    assert r1 == json.dumps(MOD.audit([b, a]), sort_keys=True)
    assert r1 == json.dumps(MOD.audit([a, b]), sort_keys=True)
    assert [Path(r["path"]).name for r in MOD.audit([b, a])["rows"]] \
        == ["a.png", "b.png"]


def test_collect_filters_extensions_and_scopes(tmp_path):
    _twotone(tmp_path / "z.png", 4, 4)
    _twotone(tmp_path / "a.png", 4, 4)
    (tmp_path / "note.txt").write_text("not an image")
    sub = tmp_path / "sub"
    sub.mkdir()
    _twotone(sub / "deep.PNG", 4, 4)
    assert [p.name for p in MOD.collect([tmp_path], tmp_path)] \
        == ["a.png", "deep.PNG", "z.png"]  # recursive, case-insensitive, sorted
    assert MOD.collect([tmp_path / "a.png"], tmp_path) == [tmp_path / "a.png"]
    # no explicit paths and no runs/assets next to cwd -> cwd itself scanned
    assert MOD.collect([], sub) == [sub / "deep.PNG"]


def test_collect_raises_on_missing_path(tmp_path):
    try:
        MOD.collect([tmp_path / "nope"], tmp_path)
    except OSError as exc:
        assert "nope" in str(exc)
    else:
        raise AssertionError("missing path must raise OSError")


def test_main_exit_codes(tmp_path, capsys):
    clean = _twotone(tmp_path / "clean.png", 8, 8)
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"GIF89a" + b"\x00" * 40)
    assert MOD.main([str(clean)]) == 0
    assert MOD.main([str(bad)]) == 2
    assert MOD.main([str(tmp_path / "nope")]) == 1
    assert MOD.main([str(tmp_path / "nope"), "--json"]) == 1
    assert MOD.main([str(clean / "inside-a-file.png")]) == 1  # ENOTDIR
    assert MOD.main([str(clean), "--max-kb", "0"]) == 1  # rejected budget
    assert MOD.main([str(clean), "--ratio", "1"]) == 1
    capsys.readouterr()
    assert MOD.main([str(clean), "--json"]) == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["schema"] == "l3-portfolio/portfolio-shots/v1"
    assert rep["budget"] == {"max_kb": 512, "max_dim": 1920,
                             "ratio": 20.0, "min_contrast": 3.0}
    assert rep["rows"][0]["bytes"] == clean.stat().st_size
    assert rep["findings"] == [] and rep["advisories"]


def test_cli_flags_tighten_the_laws(tmp_path, capsys):
    p = _twotone(tmp_path / "shot.png", 64, 128)
    assert MOD.main([str(p)]) == 0  # inside every default budget
    capsys.readouterr()
    assert MOD.main([str(p), "--max-dim", "32", "--ratio", "1.5",
                     "--json"]) == 2
    rep = json.loads(capsys.readouterr().out)
    assert {"F2", "F3"} == {f["code"] for f in rep["findings"]}, rep["findings"]
    assert rep["budget"]["max_dim"] == 32 and rep["budget"]["ratio"] == 1.5
