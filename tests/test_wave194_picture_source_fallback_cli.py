"""tests for scripts/picture_source_fallback_cli.py (mm2 wave 194) — 5 pins.

Loaded in-process with an importlib spec (the sibling W117 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import subprocess
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "picture_source_fallback_cli.py"


def _load():
    spec = _ilu.spec_from_file_location("w194_psf", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


psf = _load()


def _run(argv: List[str]) -> Tuple[int, Dict[str, Any]]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = psf.main(argv)
    return rc, json.loads(out.getvalue())


def _page(lines: List[str]) -> str:
    return "\n".join(["<html><body>"] + lines + ["</body></html>"]) + "\n"


def _site(tmp_path: Path, pages: Dict[str, str],
          sub: str = "site") -> Path:
    root = tmp_path / sub
    root.mkdir(parents=True, exist_ok=True)
    for name, html in pages.items():
        (root / name).write_text(html, encoding="utf-8")
    return root


def _laws(rep: Dict[str, Any]) -> List[str]:
    return sorted(f["law"] for f in rep["findings"])


# 1. a canonical modern-first ladder with a fully-declared fallback img is
#    clean: rc 0, 0 findings, census counts every element.
def test_canonical_ladder_clean(tmp_path: Path) -> None:
    root = _site(tmp_path, {"a.html": _page([
        "<picture>",
        "<source srcset='p.avif' type='image/avif'>",
        "<source srcset='p.webp' type='image/webp'>",
        "<source srcset='p.png 2x' type='image/png' "
        "media='(min-width: 800px)'>",
        "<img src='p.png' alt='p' width='800' height='600'>",
        "</picture>"])})
    rc, rep = _run(["--root", str(root), "--json"])
    assert rc == 0, rep["findings"]
    assert rep["findings"] == []
    assert rep["clean"] and rep["clean_strict"]
    assert rep["census"]["pictures"] == 1
    assert rep["census"]["sources"] == 3
    assert rep["census"]["fallback_imgs"] == 1
    assert rep["census"]["ordered_picture_pct"] == 100.0


# 2. O1: an inverted format ladder (webp listed before avif) is an error —
#    first-match browsers never reach the better codec — rc 1.
def test_o1_inverted_ladder(tmp_path: Path) -> None:
    root = _site(tmp_path, {"b.html": _page([
        "<picture>",                                   # line 2
        "<source srcset='p.webp' type='image/webp'>",   # line 3
        "<source srcset='p.avif' type='image/avif'>",   # line 4
        "<img src='p.png' alt='p' width='400' height='300'>",
        "</picture>"])})
    rc, rep = _run(["--root", str(root), "--json"])
    assert rc == 1
    assert _laws(rep) == ["modern_source_ladder_inverted"]
    f = rep["findings"][0]
    assert f["severity"] == "error" and f["line"] == 4  # avif line
    assert "avif" in f["detail"] and "webp" in f["detail"]
    assert rep["census"]["ordered_picture_pct"] == 0.0


# 3. O2 + O5: a generic (type-less) source shadowing a later modern format,
#    and a resource-less source, are both errors; an unknown image subtype
#    is advisory-only A2 (browsers skip unsupported types).
def test_o2_generic_shadow_and_o5_no_resource(tmp_path: Path) -> None:
    root = _site(tmp_path, {"c.html": _page([
        "<picture>",
        "<source srcset='p.png'>",                      # generic first
        "<source srcset='p.avif' type='image/avif'>",   # shadowed
        "<source type='image/vnd.mystery'>",             # O5 + A2
        "<img src='p.png' alt='p' width='320' height='240'>",
        "</picture>"])})
    rc, rep = _run(["--root", str(root), "--json"])
    assert rc == 1
    laws = _laws(rep)
    assert "generic_source_precedes_modern" in laws
    assert "source_without_resource" in laws
    assert "source_type_unranked" in laws
    sev = {f["law"]: f["severity"] for f in rep["findings"]}
    assert sev["source_type_unranked"] == "advisory"
    assert sev["generic_source_precedes_modern"] == "error"
    a2 = [f for f in rep["findings"] if f["law"] == "source_type_unranked"]
    assert len(a2) == 1 and "vnd.mystery" in a2[0]["detail"]


# 4. O3 + O4: fallback img before the source tail, and a picture with no
#    img, are errors; missing explicit width/height is O4; missing alt is
#    advisory A1. Order must hold even when everything is on ONE line.
def test_o3_img_not_last_and_o4_dimensions(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "d.html": _page([
            "<picture>",
            "<source srcset='p.avif' type='image/avif'>",
            "<img src='p.png'>",                            # O4, A1
            "<source srcset='p.webp' type='image/webp'>",   # O3 after img
            "</picture>",
            "<picture><source srcset='x.avif' type='image/avif'>"
            "</picture>"])})                                # O3 no img
    rc, rep = _run(["--root", str(root), "--json"])
    assert rc == 1
    laws = _laws(rep)
    assert laws.count("img_fallback_not_last") == 2
    assert "img_missing_explicit_dimensions" in laws
    assert "img_missing_alt" in laws
    assert rep["census"]["fallback_imgs"] == 1
    o3 = [f for f in rep["findings"] if f["law"] == "img_fallback_not_last"]
    assert any("no fallback" in f["detail"] for f in o3)
    assert any("follow the fallback" in f["detail"] for f in o3)
    # minified single-line equivalent still catches img-before-tail
    mini = _site(tmp_path, {"m.html": "<html><body><picture>"
                         "<source srcset='a.avif' type='image/avif'>"
                         "<img src='a.png' alt='a' width='1' height='1'>"
                         "<source srcset='b.webp' type='image/webp'>"
                         "</picture></body></html>"}, sub="mini")
    rc2, rep2 = _run(["--root", str(mini), "--json"])
    assert rc2 == 1
    assert "img_fallback_not_last" in _laws(rep2)


# 5. rc semantics + determinism: missing root → rc 2 with no stdout JSON;
#    --strict-advisories promotes the A-only page to rc 1; two runs of the
#    same corpus emit byte-identical JSON.
def test_rc_semantics_and_determinism(tmp_path: Path) -> None:
    missing = tmp_path / "nope"
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        assert psf.main(["--root", str(missing)]) == 2
    assert out.getvalue() == ""

    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(missing)],
        capture_output=True, text=True)
    assert proc.returncode == 2 and "not a directory" in proc.stderr

    root = _site(tmp_path, {"e.html": _page([
        "<picture>",
        "<source srcset='p.avif' type='image/avif'>",
        "<img src='p.png' width='10' height='10'>",   # A1 only
        "</picture>"])})
    rc, rep = _run(["--root", str(root), "--json"])
    assert rc == 0 and rep["clean"] and not rep["clean_strict"]
    rc2, _ = _run(["--root", str(root), "--json", "--strict-advisories"])
    assert rc2 == 1
    assert _laws(rep) == ["img_missing_alt"]

    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    _run(["--root", str(root), "--json", "--json-out", str(a)])
    _run(["--root", str(root), "--json", "--json-out", str(b)])
    assert a.read_bytes() == b.read_bytes()
    assert json.loads(a.read_text())["schema"] == \
        "l3-portfolio/picture-source-fallback/v1"
