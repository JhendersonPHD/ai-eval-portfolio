"""W104 — pins for scripts/check_srcset_width_audit.py.

srcset candidate existence (X1/X7), descriptor validity (X2), width ordering
(X3), sizes pairing and grammar (X4/X5), advisories (Y1-Y5), SFW fail-closed
gate, rc laws. Synthetic tmp_path fixtures only — no network, no image libs.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_srcset_width_audit_w104",
        REPO / "scripts" / "check_srcset_width_audit.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SV = _load()


def _mk(tmp_path: Path, files: dict, root: str = "site") -> Path:
    base = tmp_path / root
    base.mkdir(exist_ok=True)
    for rel, data in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            p.write_bytes(data)
        else:
            p.write_text(data, encoding="utf-8")
    return base


def _page(body: str) -> str:
    return f"<!doctype html><html><body>{body}</body></html>"


def _codes(root: Path, **kw):
    return [f["code"] for f in SV.judge_root(root, **kw)["findings"]]


# --------------------------------------------------------------- parse_srcset

def test_parse_srcset_basic_and_trailing_comma():
    got = SV.parse_srcset("a.jpg 640w, b.jpg 1280w")
    assert got == [("a.jpg", "640w"), ("b.jpg", "1280w")]
    assert SV.parse_srcset("a.jpg,") == [("a.jpg", "")]


def test_parse_srcset_keeps_parenthesized_commas():
    got = SV.parse_srcset("a.jpg (min-width: 10em) 100vw, b.jpg 50vw")
    assert got == [("a.jpg", "(min-width: 10em) 100vw"), ("b.jpg", "50vw")]


def test_parse_srcset_empty():
    assert SV.parse_srcset("") == []
    assert SV.parse_srcset("  , ,  ") == []


# ---------------------------------------------------------------- sizes grammar

def test_sizes_error_accepts_valid():
    for v in ("100vw", "50vw", "33.3vw", "(min-width: 60em) 100vw, 50vw",
              "20rem", "(max-width: 600px) 480px, 100vw"):
        assert SV.sizes_error(v) is None, v


def test_sizes_error_rejects_invalid():
    for v, frag in (("", "empty sizes"),
                    ("(min-width: 60em)", "without a length"),
                    ("(min-width 60em) 100vw", "no feature colon"),
                    ("100", "not a length"),
                    ("100vw, ", "empty item"),
                    ("(min-width: 60em 100vw", "unclosed")):
        err = SV.sizes_error(v)
        assert err is not None and frag in err, (v, err)


def test_sizes_accepts_bare_media_type_and_not():
    for v in ("(screen) 100vw", "(not screen) 100vw", "(print) 50vw"):
        assert SV.sizes_error(v) is None, v


def test_sizes_auto_keyword_is_valid():
    assert SV.sizes_error("auto") is None
    assert SV.sizes_error("(min-width: 60em) 100vw, auto") is None


def test_sizes_rejects_calc():
    err = SV.sizes_error("calc(100vw - 2rem)")
    assert err is not None and "not a length" in err


# ------------------------------------------------------------------ X1 / X7

def test_clean_srcset_page(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG",
        "b.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" srcset="a.png 640w, b.png 1280w" '
                        'sizes="(min-width: 60em) 100vw, 50vw" alt="x">')})
    rep = SV.judge_root(root)
    assert rep["clean"] and rep["clean_strict"]
    assert rep["srcset_tags"] == 1 and rep["candidates"] == 2
    assert rep["local_candidates"] == 2


def test_x1_dead_candidate(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" srcset="a.png 640w, '
                        'gone.png 1280w" sizes="100vw">')})
    rep = SV.judge_root(root)
    assert [f["code"] for f in rep["findings"]] == ["X1"]
    assert "gone.png" in rep["findings"][0]["detail"]
    assert not rep["clean"]


def test_x7_dead_plain_src(tmp_path):
    root = _mk(tmp_path, {"p.html": _page('<img src="nope.png" alt="x">')})
    assert _codes(root) == ["X7"]


def test_query_and_fragment_stripped_before_existence(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG",
        "p.html": _page('<img src="a.png?v=2#top" alt="x">')})
    assert SV.judge_root(root)["clean_strict"]


def test_percent_encoded_and_root_absolute_ref(tmp_path):
    root = _mk(tmp_path, {
        "media/my chart.png": b"\x89PNG",
        "p.html": _page('<img src="/media/my%20chart.png" alt="x">')})
    assert SV.judge_root(root)["clean_strict"]


# ---------------------------------------------------------------------- X2

def test_x2_bad_descriptor_forms(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG", "b.png": b"\x89PNG", "c.png": b"\x89PNG",
        "d.png": b"\x89PNG",
        "p.html": _page(
            '<img src="a.png" srcset="a.png 640px, b.png 1280w" '
            'sizes="100vw">'
            '<img src="c.png" srcset="c.png 0w, d.png 1280w" '
            'sizes="100vw">')})
    rep = SV.judge_root(root)
    errs = [f for f in rep["findings"] if f["code"] == "X2"]
    assert len(errs) == 2, rep["findings"]
    assert not rep["clean"]


def test_x2_mixed_width_and_density(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG", "b.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" srcset="a.png 640w, b.png 2x" '
                        'sizes="100vw">')})
    assert "X2" in _codes(root)


def test_x2_descriptorless_candidate_inside_width_list(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG", "b.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" srcset="a.png, b.png 1280w" '
                        'sizes="100vw">')})
    assert "X2" in _codes(root)


def test_x2_empty_candidate_url(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" srcset=" 640w" sizes="100vw">')})
    assert "X2" in _codes(root)


# ------------------------------------------------------------------ X3 / X4

def test_x3_non_ascending_widths(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG", "b.png": b"\x89PNG", "c.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" srcset="a.png 1280w, b.png 640w, '
                        'c.png 640w" sizes="100vw">')})
    rep = SV.judge_root(root)
    x3 = [f for f in rep["findings"] if f["code"] == "X3"]
    assert len(x3) == 1 and "[1280, 640, 640]" in x3[0]["detail"]


def test_x4_srcset_without_sizes(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG", "b.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" srcset="a.png 640w, b.png 1280w">')})
    assert _codes(root) == ["X4"]


def test_x5_invalid_sizes_on_srcset(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG", "b.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" srcset="a.png 640w, b.png 1280w" '
                        'sizes="(min-width: 60em)">')})
    assert _codes(root) == ["X5"]


# ------------------------------------------------------------------ advisories

def test_y1_density_only_srcset(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG", "b.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" srcset="a.png 1x, b.png 2x">')})
    rep = SV.judge_root(root)
    assert [f["code"] for f in rep["findings"]] == ["Y1"]
    assert rep["clean"] and not rep["clean_strict"]


def test_y2_sizes_without_srcset(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" sizes="100vw" alt="x">')})
    assert _codes(root) == ["Y2"]


def test_y3_large_raster_without_srcset(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" width="1800" height="900" '
                        'alt="x">')})
    assert _codes(root) == ["Y3"]
    assert _codes(root, min_fluid_width=5000) == []


def test_y3_ignores_svg_and_small_rasters(tmp_path):
    root = _mk(tmp_path, {
        "a.svg": '<svg viewBox="0 0 1 1"/>',
        "b.png": b"\x89PNG",
        "p.html": _page('<img src="a.svg" width="4000" alt="s">'
                        '<img src="b.png" width="320" alt="p">')})
    assert SV.judge_root(root)["clean_strict"]


def test_y4_remote_and_y5_outside_root(tmp_path):
    root = _mk(tmp_path, {
        "p.html": _page('<img src="https://cdn.example/a.png" alt="x">'
                        '<img src="../../escape.png" alt="y">')})
    assert sorted(_codes(root)) == ["Y4", "Y5"]


def test_source_tag_is_audited(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG",
        "p.html": _page('<picture><source srcset="a.png 640w" sizes="100vw">'
                        '<img src="a.png" alt="x"></picture>')})
    rep = SV.judge_root(root)
    assert rep["image_tags"] == 2 and rep["srcset_tags"] == 1
    assert rep["clean"]


def test_exclude_glob_skips_subtree(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG",
        "vendor/p.html": _page('<img src="gone.png">'),
        "keep.html": _page('<img src="a.png" alt="x">')})
    rep = SV.judge_root(root, excludes=("vendor/*",))
    assert rep["html_files"] == 1 and rep["clean_strict"]


# ------------------------------------------------------------------- sfw gate

def test_sfw_token_helper():
    assert SV.sfw_scan("media/erotic_card.png") == "erotic"
    assert SV.sfw_scan("charts/kv-slo-curve.png") is None


def test_sfw_path_violation_raises(tmp_path):
    root = _mk(tmp_path, {"nude_card.html": _page("<p>x</p>")})
    with pytest.raises(SV.SfwViolation):
        SV.judge_root(root)


def test_sfw_candidate_url_violation_raises(tmp_path):
    root = _mk(tmp_path, {"p.html": _page('<img src="porn.png" alt="x">')})
    with pytest.raises(SV.SfwViolation):
        SV.judge_root(root)


def test_sfw_alt_violation_raises(tmp_path):
    root = _mk(tmp_path, {
        "a.png": b"\x89PNG",
        "p.html": _page('<img src="a.png" alt="a nude figure">')})
    with pytest.raises(SV.SfwViolation):
        SV.judge_root(root)


# ------------------------------------------------------------------- main / rc

def test_main_rc0_and_artifacts(tmp_path):
    root = _mk(tmp_path, {"a.png": b"\x89PNG",
                          "p.html": _page('<img src="a.png" alt="x">')})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    assert SV.main(["--root", str(root), "--md-out", str(md),
                    "--json-out", str(js)]) == 0
    assert json.loads(js.read_text())["schema"] == SV.SCHEMA
    assert "Clean" in md.read_text()


def test_main_rc1_on_error(tmp_path):
    root = _mk(tmp_path, {"p.html": _page('<img src="gone.png">')})
    assert SV.main(["--root", str(root)]) == 1


def test_main_advisory_zero_strict_one(tmp_path):
    root = _mk(tmp_path, {"a.png": b"\x89PNG",
                          "p.html": _page('<img src="a.png" sizes="100vw">')})
    assert SV.main(["--root", str(root)]) == 0
    assert SV.main(["--root", str(root), "--strict-advisories"]) == 1


def test_main_rc2_bad_invocation(tmp_path):
    assert SV.main(["--root", str(tmp_path / "nope")]) == 2
    root = _mk(tmp_path, {"a.png": b"\x89PNG",
                          "p.html": _page('<img src="a.png" alt="x">')})
    assert SV.main(["--root", str(root), "--min-fluid-width", "0"]) == 2


def test_main_rc3_sfw_writes_nothing(tmp_path):
    root = _mk(tmp_path, {"a.png": b"\x89PNG",
                          "p.html": _page('<img src="a.png" alt="erotic">')})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    rc = SV.main(["--root", str(root), "--md-out", str(md),
                  "--json-out", str(js)])
    assert rc == 3 and not md.exists() and not js.exists()


# ------------------------------------------------------------------- live pin

def test_live_site_ships_zero_errors():
    rep = SV.judge_root(REPO / "site")
    assert rep["schema"] == SV.SCHEMA
    assert rep["html_files"] >= 80 and rep["image_tags"] >= 100
    assert rep["summary"]["errors"] == 0, rep["findings"][:5]
    assert rep["clean"]


def test_determinism(tmp_path):
    root = _mk(tmp_path, {"p.html": _page('<img src="gone.png">')})
    a, b = SV.judge_root(root), SV.judge_root(root)
    assert json.dumps(a, indent=1, sort_keys=True) == \
        json.dumps(b, indent=1, sort_keys=True)
    assert str(tmp_path) not in json.dumps(a["findings"], sort_keys=True)
