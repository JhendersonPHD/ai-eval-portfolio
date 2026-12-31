"""tests for scripts/responsive_srcset_sizes_cli.py (mm2 wave 197) — 5 pins.

Loaded in-process with an importlib spec (the sibling W112-W117 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser. W104 is imported by the CLI itself; these pins assert
the two axes W104 does not own (density/bare candidate under `sizes`, and
the `auto` preconditions) plus the rc law and determinism.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "responsive_srcset_sizes_cli.py"


def _load():
    spec = _ilu.spec_from_file_location("w197_responsive_srcset_sizes",
                                       SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(argv: List[str]) -> Tuple[int, str, str]:
    mod = _load()
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _page(root: Path, body: str, name: str = "p.html") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    p = root / name
    p.write_text(f"<!doctype html><html><body>{body}</body></html>",
                 encoding="utf-8")
    return p


def _rep(root: Path) -> Dict[str, Any]:
    rc, out, _ = _run(["--root", str(root), "--json"])
    assert out, "no json payload"
    rep = json.loads(out)
    rep["_rc"] = rc
    return rep


def _laws(rep: Dict[str, Any]) -> List[str]:
    return sorted(f["law"] for f in rep["findings"])


def test_r1_sizes_with_density_or_bare_candidates_is_an_error(tmp_path):
    """W104 passes this page with only advisory Y1; R1 is the error."""
    _page(tmp_path,
          '<img srcset="a.png 1x, b.png 2x" sizes="100vw" alt="d">')
    rep = _rep(tmp_path)
    assert rep["_rc"] == 1
    assert _laws(rep) == ["R1"]
    assert rep["summary"]["errors"] == 1
    # The bare candidate inside a width list is the same violation.
    _page(tmp_path, '<img srcset="c.png 480w, d.png" sizes="50vw" alt="b">',
          name="q.html")
    rep2 = _rep(tmp_path)
    assert "R1" in _laws(rep2)
    assert rep2["_rc"] == 1
    # Control: width descriptors under sizes are clean.
    other = tmp_path / "ok"
    _page(other, '<img srcset="a.png 480w, b.png 800w" sizes="50vw" alt="w">')
    assert _rep(other)["_rc"] == 0


def test_r2_auto_requires_lazy_loading(tmp_path):
    """W104's sizes_error accepts bare `auto` unconditionally."""
    _page(tmp_path, '<img srcset="a.png 480w" sizes="auto" width="200" '
                    'height="100" alt="eager">')
    rep = _rep(tmp_path)
    assert rep["_rc"] == 1
    assert "R2" in _laws(rep)
    assert rep["auto_sizes_tags"] == 1
    # loading="lazy" clears R2 (width/height also suppress R5).
    other = tmp_path / "lazy"
    _page(other, '<img srcset="a.png 480w" sizes="auto" loading="lazy" '
                 'width="200" height="100" alt="lazy">')
    rep2 = _rep(other)
    assert rep2["_rc"] == 0
    assert rep2["findings"] == []


def test_r3_auto_must_lead_the_value(tmp_path):
    """`(min-width: 0px) auto` is invalid per WPT; only `auto`/`auto,` lead."""
    _page(tmp_path, '<picture><source srcset="a.png 480w" sizes="auto">'
                    '<img srcset="b.png 800w" sizes="auto" loading="lazy" '
                    'width="200" height="100" alt="ok"></picture>'
                    '<img srcset="c.png 480w" loading="lazy" width="200" '
                    'height="100" sizes="(min-width: 0px) auto" alt="late">'
                    '<img srcset="d.png 480w" loading="lazy" width="200" '
                    'height="100" sizes=" auto" alt="lead-space">')
    rep = _rep(tmp_path)
    laws = _laws(rep)
    assert laws.count("R3") == 2, laws
    assert rep["_rc"] == 1
    # A leading `auto,` list is accepted.
    other = tmp_path / "lead"
    _page(other, '<img srcset="a.png 480w, b.png 800w" loading="lazy" '
                 'width="200" height="100" sizes="auto, (max-width: 30em) '
                 '100vw" alt="good">')
    assert _rep(other)["_rc"] == 0


def test_r4_source_auto_needs_img_sizes_and_picture_parent(tmp_path):
    _page(tmp_path,
          '<picture><source srcset="a.png 480w" sizes="auto">'
          '<img src="b.png" loading="lazy" alt="no-sizes"></picture>'
          '<source srcset="c.png 480w" sizes="auto">'
          '<img src="d.png" loading="lazy" sizes="auto" width="200" '
          'height="100" alt="orphan">')
    rep = _rep(tmp_path)
    laws = _laws(rep)
    assert "R4" in laws, laws
    assert "R3" in laws, laws  # the <source> with no <picture> parent
    assert rep["_rc"] == 1
    # Control: matching auto on both sides of a real <picture>.
    other = tmp_path / "pair"
    _page(other, '<picture><source srcset="a.png 480w" sizes="auto">'
                 '<img src="b.png" loading="lazy" sizes="auto" width="200" '
                 'height="100" alt="pair"></picture>')
    assert _rep(other)["_rc"] == 0


def test_rc_law_sfw_and_determinism(tmp_path):
    _page(tmp_path, '<img srcset="a.png 480w" sizes="auto" alt="eager">',
          name="bad.html")
    clean = tmp_path / "clean"
    _page(clean, '<img srcset="a.png 480w, b.png 800w" sizes="50vw" alt="c">')

    # rc 2: missing root.
    rc, _, err = _run(["--root", str(tmp_path / "nope"), "--json"])
    assert rc == 2 and "not a directory" in err

    # rc 3: SFW fail-closed, and NO artifact is written.
    sfw = tmp_path / "sfw"
    _page(sfw, '<img srcset="nude.png 480w" sizes="50vw" alt="x">')
    jout = tmp_path / "sfw.json"
    rc, out, err = _run(["--root", str(sfw), "--json",
                         "--json-out", str(jout)])
    assert rc == 3 and "SFW violation" in err
    assert out == "" and not jout.exists()

    # advisory-only is rc 0, --strict-advisories flips it to 1.
    adv = tmp_path / "adv"
    _page(adv, '<img srcset="a.png 480w" sizes="auto" loading="lazy" '
                'alt="nodims">')
    assert _rep(adv)["_rc"] == 0
    assert _laws(_rep(adv)) == ["R5"]
    rc, _, _ = _run(["--root", str(adv), "--json", "--strict-advisories"])
    assert rc == 1

    # byte-equal determinism of --json-out and --md-out across runs.
    det = tmp_path / "det"
    _page(det, '<img srcset="a.png 480w" sizes="auto" alt="eager">',
          name="bad.html")
    _page(det, '<img srcset="b.png 480w, c.png 800w" sizes="50vw" alt="c">',
          name="good.html")
    for name in ("a", "b"):
        rc, _, _ = _run(["--root", str(det), "--json",
                         "--json-out", str(det / f"{name}.json"),
                         "--md-out", str(det / f"{name}.md")])
        assert rc == 1
    assert (det / "a.json").read_bytes() == (det / "b.json").read_bytes()
    assert (det / "a.md").read_bytes() == (det / "b.md").read_bytes()
    assert json.loads((det / "a.json").read_text())["schema"] == \
        "l3-portfolio/responsive-srcset-sizes/v1"
