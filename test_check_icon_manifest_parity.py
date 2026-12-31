"""W106 pins for scripts/check_icon_manifest_parity.py.

Behavioural pins only: the live site census is re-derived from the CLI's own
JSON (never frozen), and every defect law is exercised through a tmp_path
fixture so the pins do not depend on shipped site state.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
CLI = HERE / "scripts" / "check_icon_manifest_parity.py"
SITE = HERE / "site"



def _load():
    spec = importlib.util.spec_from_file_location(
        "check_icon_manifest_parity_w106", CLI)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


imp = _load()

PNG = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 40)
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 40
ICO = b"\x00\x00\x01\x00" + b"\x00" * 40
SVG = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
       b'<rect width="32" height="32"/></svg>')


def run(root, *extra):
    return subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), "--json", *extra],
        capture_output=True, text=True)


def build(tmp_path, pages, files=None):
    """pages: {relpath: html}; files: {relpath: bytes}"""
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    for rel, body in (files or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)
    for rel, html in pages.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    return root


def codes(rep):
    return {f["code"] for f in rep["findings"]}


# --------------------------------------------------------------- live census

def test_live_site_census_is_self_consistent():
    proc = run(SITE)
    assert proc.returncode in (0, 1), proc.stderr
    rep = json.loads(proc.stdout)
    assert rep["schema"] == imp.SCHEMA
    assert rep["pages"] == len(list(SITE.rglob("*.html")))
    assert rep["errors"] == 0, [f for f in rep["findings"] if f["severity"] == "error"]
    counted = {}
    for f in rep["findings"]:
        counted[f["law"]] = counted.get(f["law"], 0) + 1
    assert counted == rep["finding_codes"]
    # every page lands in exactly one icon set
    assert sum(s["pages"] for s in rep["icon_sets"]) == rep["pages"]
    for s in rep["icon_sets"]:
        for rel, page in s["refs"]:
            assert (SITE / page).is_file(), (rel, page)


def test_live_site_icon_refs_are_real_images():
    rep = json.loads(run(SITE).stdout)
    refs = {page for s in rep["icon_sets"] for _, page in s["refs"]}
    assert refs, "no icon references found at all"
    for rel in sorted(refs):
        path = SITE / rel
        assert path.stat().st_size > 0
        mime, err = imp.sniff_mime(path.read_bytes()[:4096], path)
        assert err is None and mime is not None, (rel, err)


# ------------------------------------------------------------- error laws

def test_missing_icon_file_is_I1(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="nope.svg">'})
    rep = json.loads(run(root).stdout)
    assert "I1" in codes(rep) and rep["rc"] == 1


def test_empty_icon_file_is_I2(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.png">'},
                 {"f.png": b""})
    rep = json.loads(run(root).stdout)
    assert "I2" in codes(rep) and "I3" not in codes(rep)


def test_html_masquerading_as_png_is_I3(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.png">'},
                 {"f.png": b"<!doctype html><title>404 Not Found</title>"})
    rep = json.loads(run(root).stdout)
    assert "I3" in codes(rep)


def test_declared_type_contradicting_bytes_is_I4(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.png" type="image/svg+xml">'},
                 {"f.png": PNG})
    rep = json.loads(run(root).stdout)
    assert "I4" in codes(rep)


def test_extension_contradicting_bytes_is_I4(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.ico">'},
                 {"f.ico": PNG})
    rep = json.loads(run(root).stdout)
    assert "I4" in codes(rep)


@pytest.mark.parametrize("sizes", ["32", "32x", "0x32", "any any", "32x32 32x32"])
def test_invalid_sizes_is_I5(tmp_path, sizes):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.png" sizes="%s">' % sizes},
                 {"f.png": PNG})
    rep = json.loads(run(root).stdout)
    assert "I5" in codes(rep), sizes


@pytest.mark.parametrize("sizes", ["32x32", "any", "16x16 32x32", "192x192 any"])
def test_valid_sizes_is_not_I5(tmp_path, sizes):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.png" sizes="%s">' % sizes},
                 {"f.png": PNG})
    rep = json.loads(run(root).stdout)
    assert "I5" not in codes(rep), sizes


def test_unparseable_manifest_is_I6(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="manifest" href="m.json">'},
                 {"m.json": b"{not json"})
    rep = json.loads(run(root).stdout)
    assert "I6" in codes(rep)


def test_manifest_icons_wrong_shape_is_I6(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="manifest" href="m.json">'},
                 {"m.json": json.dumps({"icons": ["a.png"]}).encode()})
    rep = json.loads(run(root).stdout)
    assert "I6" in codes(rep)


def test_icon_outside_root_is_I7(tmp_path):
    outside = tmp_path / "outside.png"
    outside.write_bytes(PNG)
    root = build(tmp_path, {"a.html": '<link rel="icon" href="../outside.png">'})
    rep = json.loads(run(root).stdout)
    assert "I7" in codes(rep)


# ------------------------------------------------------------- advisories

def test_raster_without_sizes_is_A3(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.png">'}, {"f.png": PNG})
    assert "A3" in codes(json.loads(run(root).stdout))


def test_svg_with_fixed_size_is_A4(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.svg" sizes="32x32">'},
                 {"f.svg": SVG})
    assert "A4" in codes(json.loads(run(root).stdout))


def test_svg_with_any_is_clean(tmp_path):
    """A fully-specified vector icon fires nothing but the site-level gaps."""
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.svg" sizes="any">'},
                 {"f.svg": SVG})
    rep = json.loads(run(root).stdout)
    assert codes(rep) == {"A1", "A2"} and rep["rc"] == 0


def test_no_apple_touch_and_no_manifest_are_A1_A2(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.svg">'}, {"f.svg": SVG})
    assert {"A1", "A2"} <= codes(json.loads(run(root).stdout))


def test_apple_touch_icon_clears_A1(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.svg">'
                                    '<link rel="apple-touch-icon" href="t.png" sizes="180x180">'},
                 {"f.svg": SVG, "t.png": PNG})
    assert "A1" not in codes(json.loads(run(root).stdout))


def test_manifest_link_clears_A2_and_counts_icons(tmp_path):
    root = build(
        tmp_path,
        {"a.html": '<link rel="icon" href="f.svg"><link rel="manifest" href="m.json">'},
        {"f.svg": SVG,
         "m.json": json.dumps({"icons": [{"src": "t.png", "sizes": "180x180",
                                          "type": "image/png"}]}).encode(),
         "t.png": PNG})
    rep = json.loads(run(root).stdout)
    assert "A2" not in codes(rep) and rep["manifest_icons"] == 1


def test_manifest_bad_purpose_is_A6(tmp_path):
    root = build(
        tmp_path,
        {"a.html": '<link rel="manifest" href="m.json">'},
        {"m.json": json.dumps({"icons": [{"src": "t.png", "purpose": "fizzbuzz"}]}).encode(),
         "t.png": PNG})
    assert "A6" in codes(json.loads(run(root).stdout))


def test_manifest_dead_icon_src_is_I1(tmp_path):
    root = build(
        tmp_path,
        {"a.html": '<link rel="manifest" href="m.json">'},
        {"m.json": json.dumps({"icons": [{"src": "gone.png"}]}).encode()})
    rep = json.loads(run(root).stdout)
    assert "I1" in codes(rep) and rep["rc"] == 1


def test_icon_set_mismatch_names_the_minority(tmp_path):
    root = build(tmp_path,
                 {"a.html": '<link rel="icon" href="f.svg">',
                  "b.html": '<link rel="icon" href="f.svg">',
                  "c.html": "<title>no icon</title>"},
                 {"f.svg": SVG})
    rep = json.loads(run(root).stdout)
    a5 = [f for f in rep["findings"] if f["code"] == "A5"]
    assert {f["page"] for f in a5} == {"c.html"}


def test_remote_and_inline_refs_are_advisory_only(tmp_path):
    root = build(tmp_path,
                 {"a.html": '<link rel="icon" href="https://cdn.example/f.png">'
                            '<link rel="apple-touch-icon" href="data:image/png;base64,AAAA">'})
    rep = json.loads(run(root).stdout)
    assert {"A7", "A8"} <= codes(rep) and rep["errors"] == 0


def test_strict_advisories_flips_rc(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.svg">'}, {"f.svg": SVG})
    assert run(root).returncode == 0
    assert run(root, "--strict-advisories").returncode == 1

# ------------------------------------------------------- W110 strict gates

def test_require_manifest_flips_rc_when_A2_fires(tmp_path):
    """No manifest: rc 0 by default, 1 under the gate, A2 promoted."""
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.svg">'
                                       '<link rel="apple-touch-icon" href="t.png" sizes="180x180">'},
                 {"f.svg": SVG, "t.png": PNG})
    assert run(root).returncode == 0
    proc = run(root, "--require-manifest")
    rep = json.loads(proc.stdout)
    assert proc.returncode == 1
    assert rep["strict_gates"]["active"] == ["--require-manifest"]
    assert rep["strict_gates"]["promoted"] == 1
    assert rep["strict_gates"]["promoted_codes"] == ["A2"]
    # A2 stays an advisory in the findings list; only rc is promoted
    a2 = [f for f in rep["findings"] if f["code"] == "A2"]
    assert len(a2) == 1 and a2[0]["severity"] == "advisory"
    assert rep["errors"] == 0


def test_require_apple_touch_icon_flips_rc_when_A1_fires(tmp_path):
    root = build(
        tmp_path,
        {"a.html": '<link rel="icon" href="f.svg"><link rel="manifest" href="m.json">'},
        {"f.svg": SVG,
         "m.json": json.dumps({"icons": [{"src": "t.png", "sizes": "180x180",
                                          "type": "image/png"}]}).encode(),
         "t.png": PNG})
    assert run(root).returncode == 0
    proc = run(root, "--require-apple-touch-icon")
    rep = json.loads(proc.stdout)
    assert proc.returncode == 1
    assert rep["strict_gates"]["promoted_codes"] == ["A1"]


def test_gates_pass_when_both_present(tmp_path):
    """Satisfied gates report active-but-zero-promoted and leave rc 0."""
    root = build(
        tmp_path,
        {"a.html": '<link rel="icon" href="f.svg">'
                   '<link rel="apple-touch-icon" href="t.png" sizes="180x180">'
                   '<link rel="manifest" href="m.json">'},
        {"f.svg": SVG, "t.png": PNG,
         "m.json": json.dumps({"icons": [{"src": "t.png", "sizes": "180x180",
                                          "type": "image/png"}]}).encode()})
    proc = run(root, "--require-manifest", "--require-apple-touch-icon")
    rep = json.loads(proc.stdout)
    assert proc.returncode == 0
    assert rep["strict_gates"] == {
        "active": ["--require-apple-touch-icon", "--require-manifest"],
        "promoted": 0, "promoted_codes": []}
    assert {"A1", "A2"}.isdisjoint(codes(rep))


def test_both_gates_promote_two_site_advisories(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.svg">'}, {"f.svg": SVG})
    proc = run(root, "--require-manifest", "--require-apple-touch-icon")
    rep = json.loads(proc.stdout)
    assert proc.returncode == 1
    assert rep["strict_gates"]["promoted"] == 2
    assert rep["strict_gates"]["promoted_codes"] == ["A1", "A2"]


def test_gates_promote_only_A1_A2_not_other_advisories(tmp_path):
    """A3..A8 stay rc-neutral under the gates (unlike --strict-advisories)."""
    root = build(
        tmp_path,
        {"a.html": '<link rel="icon" href="f.png">'          # A3 raster, no sizes
                   '<link rel="apple-touch-icon" href="t.png" sizes="180x180">'
                   '<link rel="manifest" href="m.json">'},
        {"f.png": PNG, "t.png": PNG,
         "m.json": json.dumps({"icons": [{"src": "t.png"}]}).encode()})
    rep = json.loads(run(root).stdout)
    assert "A3" in codes(rep)
    assert run(root, "--require-manifest",
               "--require-apple-touch-icon").returncode == 0
    assert run(root, "--strict-advisories").returncode == 1


def test_gate_shaped_report_without_flags(tmp_path):
    """Key is always present so JSON consumers never KeyError; defaults no-op."""
    root = build(tmp_path, {"a.html": '<link rel="icon" href="f.svg">'}, {"f.svg": SVG})
    rep = json.loads(run(root).stdout)
    assert rep["strict_gates"] == {"active": [], "promoted": 0, "promoted_codes": []}
    assert rep["rc"] == 0
    assert imp.build_report.__defaults__ == (False, False)
    out = tmp_path / "r.md"
    subprocess.run([sys.executable, str(CLI), "--root", str(root), "--md-out", str(out)],
                   capture_output=True, text=True, check=True)
    text = out.read_text(encoding="utf-8")
    assert "strict gates" not in text          # line omitted when no gate is active
    subprocess.run([sys.executable, str(CLI), "--root", str(root), "--md-out", str(out),
                    "--require-manifest"], capture_output=True, text=True)
    assert "- strict gates: --require-manifest (1 promoted)" in out.read_text(encoding="utf-8")


# ----------------------------------------------------------------- rc law

def test_sfw_violation_returns_3_and_writes_nothing(tmp_path):
    root = build(tmp_path, {"a.html": '<link rel="icon" href="erotic.svg">'},
                 {"erotic.svg": SVG})
    out = tmp_path / "r.json"
    proc = run(root, "--json-out", str(out))
    assert proc.returncode == 3 and not out.exists()


def test_bad_root_returns_2(tmp_path):
    proc = run(tmp_path / "nope")
    assert proc.returncode == 2


def test_sniff_covers_every_signature():
    assert imp.sniff_mime(PNG, Path("x"))[0] == "image/png"
    assert imp.sniff_mime(JPEG, Path("x"))[0] == "image/jpeg"
    assert imp.sniff_mime(ICO, Path("x"))[0] == "image/x-icon"
    assert imp.sniff_mime(b"RIFF\x00\x00\x00\x00WEBPVP8 ", Path("x"))[0] == "image/webp"
    assert imp.sniff_mime(b"GIF89a" + b"\x00" * 20, Path("x"))[0] == "image/gif"
    assert imp.sniff_mime(b"BM" + b"\x00" * 20, Path("x"))[0] == "image/bmp"


def test_sniff_rejects_non_svg_xml(tmp_path):
    p = tmp_path / "x.svg"
    p.write_bytes(b"<html><body/></html>")
    mime, err = imp.sniff_mime(p.read_bytes(), p)
    assert mime is None and "not <svg>" in err
