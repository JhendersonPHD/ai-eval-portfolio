"""tests for scripts/svg_role_title_conformance_cli.py (mm2 wave 195) — 5 pins.

Loaded in-process with an importlib spec (the sibling W117 idiom) so
main(argv) runs against tiny tmp_path fixtures only. No repo tree copied,
no network, no browser.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "svg_role_title_conformance_cli.py"


def _load():
    spec = _ilu.spec_from_file_location("w195_svgrt", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    # @dataclass + PEP 563 annotations resolve through sys.modules
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


svgrt = _load()


def _site(tmp_path: Path, pages: Dict[str, str]) -> Path:
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, body in pages.items():
        (site / name).write_text(
            "<!doctype html><html><body>" + body + "</body></html>",
            encoding="utf-8")
    return site


def _run(root: Path, *extra: str) -> Tuple[int, Dict[str, Any], str]:
    jp = root.parent / "out.json"
    out, err = io.StringIO(), io.StringIO()
    argv = ["--root", str(root), "--glob", "**/*.html", "--json", str(jp)]
    argv += list(extra)
    with redirect_stdout(out), redirect_stderr(err):
        rc = svgrt.main(argv)
    return rc, json.loads(jp.read_text(encoding="utf-8")), out.getvalue()


def _codes(rep: Dict[str, Any]) -> List[str]:
    return sorted({f["code"] for f in rep["findings"]})


def test_pin1_clean_matrix_passes():
    """The conforming matrix: hidden decorative svg with no name, role=img
    with aria-label, role=presentation, graphics-* fallback list with its own
    label. Zero findings, rc 0."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        site = _site(tmp, {"a.html": (
            '<svg aria-hidden="true"><rect width="8" height="8"/></svg>'
            '<svg role="img" aria-label="Score gauge">'
            '<rect width="8" height="8"/></svg>'
            '<svg role="presentation"><circle r="4"/></svg>'
            '<svg role="graphics-document document" aria-label="Chart">'
            '<rect width="8" height="8"/></svg>')})
        rc, rep, _ = _run(site)
        assert rc == 0, rep["findings"]
        assert rep["totals"]["svgs"] == 4
        assert rep["totals"]["decorative"] == 2
        assert rep["totals"]["named"] == 2
        assert rep["findings"] == []


def test_pin2_contradictory_declarations_fire():
    """R1 decorative-but-named and R2 role=img + aria-hidden=true: the two
    self-contradicting declarations the incumbent audits count silently."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        site = _site(tmp, {"b.html": (
            '<svg aria-hidden="true"><title>Dead weight</title></svg>'
            '<svg role="img" aria-hidden="true" aria-label="Gone">'
            "</svg>")})
        rc, rep, _ = _run(site)
        assert rc == 1
        assert _codes(rep) == ["R1", "R2"]
        r2 = [f for f in rep["findings"] if f["code"] == "R2"][0]
        assert r2["severity"] == "advisory"
        # both svgs also carry names -> 2x R1 error; R2 stays advisory
        assert rep["totals"]["failing"] == 2
        rc_s, rep_s, _ = _run(site, "--strict")
        assert rc_s == 1 and rep_s["totals"]["failing"] == 3


def test_pin3_shadow_tree_resolutions():
    """R3 sole name inside a <use>-referenced symbol (shadow exposure is
    unreliable) and R6 dangling <use href> id — page-wide id index."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        site = _site(tmp, {"c.html": (
            '<svg aria-hidden="true"><symbol id="sp">'
            "<title>Sales line</title><path d='M0 0'/></symbol></svg>"
            '<svg role="img"><use href="#sp"/></svg>'
            '<svg role="img" aria-label="Ghost"><use href="#nope"/></svg>')})
        rc, rep, _ = _run(site)
        assert rc == 1
        assert _codes(rep) == ["R3", "R6"]
        assert rep["totals"]["named"] == 2
        assert rep["totals"]["decorative"] == 1  # sprite wrapper, no R1


def test_pin4_unregistered_and_undeclared():
    """R5 role="image" (not a registered token -> implicit role, contract
    dead), R4 bare svg with title and no declaration, A3 valid-but-odd
    casing: advisory that does not fail by default, fails under --strict."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        site = _site(tmp, {"d.html": (
            '<svg role="image" aria-label="Bar chart">'
            '<rect width="4" height="4"/></svg>'
            "<svg><title>Wasted intent</title><rect/></svg>"
            '<svg role=" IMG " aria-label="Casing"><rect/></svg>')})
        rc, rep, _ = _run(site)
        assert rc == 1
        assert _codes(rep) == ["A3", "R4", "R5"]
        a3 = [f for f in rep["findings"] if f["code"] == "A3"][0]
        assert a3["severity"] == "advisory"
        assert rep["totals"]["failing"] == 2  # R5 + R4, not A3
        rc_s, rep_s, _ = _run(site, "--strict")
        assert rc_s == 1 and rep_s["totals"]["failing"] == 3


def test_pin5_input_law_determinism_census():
    """rc 2 on a missing root; byte-identical JSON across runs; the law
    census counts every emitted finding including advisories."""
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = svgrt.main(["--root", str(tmp / "nowhere")])
        assert rc == 2 and "INPUT LAW" in err.getvalue()
        site = _site(tmp, {"e.html": (
            '<svg aria-hidden="true"><title>x</title></svg>'
            '<svg role="bogus"><rect/></svg>')})
        rc1, rep1, _ = _run(site)
        jp = tmp / "out.json"
        raw1 = jp.read_bytes()
        _run(site)
        assert jp.read_bytes() == raw1  # fully deterministic, no timestamps
        assert rep1["law_counts"]["R1"] == 1
        assert rep1["law_counts"]["R5"] == 1
        assert sum(rep1["law_counts"].values()) == (
            rep1["totals"]["errors"] + rep1["totals"]["advisories"])
        assert rc1 == 1
