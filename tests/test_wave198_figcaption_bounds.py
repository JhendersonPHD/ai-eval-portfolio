"""tests for scripts/check_figcaption_bounds.py (mm2 wave 198) — 5 pins.

Loaded in-process with an importlib spec (the sibling W112-W197 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser. Placement laws are proven against fixtures AND the live
corpus is asserted clean on them, since site/ has 0 F1/F2/F3/F4 breaches.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_figcaption_bounds.py"


def _load():
    spec = _ilu.spec_from_file_location("w198_figcaption_bounds", SCRIPT)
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


def _rep(root: Path, *extra: str) -> Dict[str, Any]:
    rc, out, _ = _run(["--root", str(root), "--json", *extra])
    assert out, "no json payload"
    rep = json.loads(out)
    rep["_rc"] = rc
    return rep


def _laws(rep: Dict[str, Any]) -> List[str]:
    return sorted(f["law"] for f in rep["findings"])


def test_placement_laws_f1_f2_f3(tmp_path):
    """Content model: one caption, first or last child, parent is <figure>."""
    _page(tmp_path,
          '<div><figcaption>orphan caption text</figcaption></div>'
          '<figure><img src="a.png"><figcaption>one</figcaption>'
          '<figcaption>two</figcaption></figure>'
          '<figure><p>x</p><figcaption>middle</figcaption><p>y</p></figure>',
          name="bad.html")
    rep = _rep(tmp_path)
    assert rep["_rc"] == 1
    assert {"F1", "F2", "F3"} <= set(_laws(rep)), rep["summary"]

    good = tmp_path / "good"
    _page(good, '<figure><figcaption>first child</figcaption>'
                '<img src="a.png"></figure>'
                '<figure><img src="b.png">'
                '<figcaption>last child</figcaption></figure>')
    assert _rep(good)["_rc"] == 0


def test_f4_empty_and_a1_figure_without_caption(tmp_path):
    _page(tmp_path,
          '<figure><img src="a.png"><figcaption>   </figcaption></figure>'
          '<figure><img src="b.png"></figure>')
    rep = _rep(tmp_path)
    assert rep["_rc"] == 1
    assert "F4" in _laws(rep)
    assert "A1" in _laws(rep)
    assert rep["figures"] == 2 and rep["captions"] == 1
    # A1 alone is advisory -> rc 0, --strict-advisories flips to 1.
    adv = tmp_path / "adv"
    _page(adv, '<figure><img src="b.png"></figure>')
    assert _rep(adv)["_rc"] == 0
    assert _laws(_rep(adv)) == ["A1"]
    assert _rep(adv, "--strict-advisories")["_rc"] == 1


def test_c1_glued_words_across_element_boundary(tmp_path):
    """The live defect: <span>a</span><span>b</span> reads as 'ab'."""
    _page(tmp_path,
          '<figure><figcaption><span>OpenTelemetry GenAI traces</span>'
          '<span>12 seconds long</span></figcaption></figure>',
          name="glued.html")
    rep = _rep(tmp_path)
    assert rep["_rc"] == 1
    assert _laws(rep) == ["C1"]

    padded = tmp_path / "padded"
    _page(padded, '<figure><figcaption><span>OpenTelemetry GenAI traces</span>'
                  ' <span>12 seconds long</span></figcaption></figure>')
    assert _rep(padded)["_rc"] == 0
    assert _rep(padded)["findings"] == []
    # A punctuation join is not a glued word.
    punct = tmp_path / "punct"
    _page(punct, '<figure><figcaption><span>Reconstruction study</span>'
                 '<span> &rarr; done already</span></figcaption></figure>')
    assert "C1" not in _laws(_rep(punct))


def test_length_bounds_are_flags_not_spec_law(tmp_path):
    body = '<figure><figcaption>%s</figcaption></figure>'
    long_text = "x" * 40
    _page(tmp_path, body % long_text, name="len.html")
    rep = _rep(tmp_path)
    assert rep["_rc"] == 0
    assert rep["length"]["max"] == 40
    # Raise the ceiling and the finding disappears; lower it and it appears.
    assert _laws(_rep(tmp_path, "--max-chars", "50")) == []
    assert "L1" in _laws(_rep(tmp_path, "--max-chars", "30"))
    assert rep["max_chars"] == 300 and rep["min_chars"] == 20
    # Floor is advisory.
    short = tmp_path / "short"
    _page(short, body % "tiny")
    rep2 = _rep(short)
    assert rep2["_rc"] == 0
    assert _laws(rep2) == ["L2"]
    # Inverted bounds are a bad invocation.
    rc, _, err = _run(["--root", str(tmp_path), "--min-chars", "50",
                       "--max-chars", "10"])
    assert rc == 2 and "min-chars" in err


def test_rc_law_sfw_duplicates_and_live_corpus(tmp_path):
    _page(tmp_path,
          '<figure><figcaption>Same caption text here</figcaption></figure>'
          '<figure><figcaption>Same caption text here</figcaption></figure>')
    rep = _rep(tmp_path)
    assert _laws(rep) == ["C2"] and rep["_rc"] == 0

    rc, _, err = _run(["--root", str(tmp_path / "nope"), "--json"])
    assert rc == 2 and "not a directory" in err

    sfw = tmp_path / "sfw"
    _page(sfw, '<figure><figcaption>nude framing</figcaption></figure>')
    jout = tmp_path / "sfw.json"
    rc, out, err = _run(["--root", str(sfw), "--json", "--json-out", str(jout)])
    assert rc == 3 and "SFW violation" in err
    assert out == "" and not jout.exists()

    # Determinism of both artifacts.
    det = tmp_path / "det"
    _page(det, '<figure><figcaption><span>ab</span><span>cd</span>'
               '</figcaption></figure>')
    for name in ("a", "b"):
        rc, _, _ = _run(["--root", str(det), "--json",
                         "--json-out", str(det / f"{name}.json"),
                         "--md-out", str(det / f"{name}.md")])
        assert rc == 1
    assert (det / "a.json").read_bytes() == (det / "b.json").read_bytes()
    assert (det / "a.md").read_bytes() == (det / "b.md").read_bytes()

    # Live corpus: placement laws hold on all 287 figures.
    live = ROOT / "site"
    if live.is_dir():
        rep3 = _rep(live)
        assert rep3["figures"] > 0
        placement = {"F1", "F2", "F3", "F4"} & set(_laws(rep3))
        assert placement == set(), f"live placement breach: {placement}"
