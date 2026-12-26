"""tests for tools/check_img_srcset_ladder.py (mm2 wave 220) — 6 pins.

Loaded in-process with an importlib spec (the sibling W112+ idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser, no writes outside tmp_path.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "check_img_srcset_ladder.py"


def _load():
    spec = _ilu.spec_from_file_location("w220_ladder", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


lad = _load()


def _run(argv: List[str]) -> Tuple[int, Dict[str, Any]]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = lad.main(argv)
    return rc, json.loads(out.getvalue()) if out.getvalue().strip() else {}


def _site(tmp_path: Path, pages: Dict[str, str]) -> Path:
    root = tmp_path / "site"
    root.mkdir(parents=True, exist_ok=True)
    for name, html in pages.items():
        (root / name).write_text(html, encoding="utf-8")
    return root


def _laws(rep: Dict[str, Any]) -> List[str]:
    return sorted(f["law"] for f in rep["findings"])


# 1. L1 the sizes pairing law: w-srcset without sizes fires; x-only does
#    NOT (no width ladder exists); w+sizes is clean on L1.
def test_l1_sizes_pairing(tmp_path):
    root = _site(tmp_path, {
        "a.html": '<img srcset="x-300w.jpg 300w, x-600w.jpg 600w" src="x.jpg">',
        "b.html": '<img srcset="x-1x.jpg 1x, x-2x.jpg 2x" src="x.jpg">',
        "c.html": '<img sizes="(max-width: 600px) 100vw, 50vw" '
                  'srcset="x-300w.jpg 300w, x-600w.jpg 600w" src="x.jpg">',
    })
    rc, summary = _run(["--root", str(root), "--quiet"])
    # c has a 2.0 ratio exactly (600/300) -> no L2; bottom rung 300 <= 640
    # -> no L3; single gap ok. So findings sit only in a.html (L1).
    assert summary["law_counts"] == {"L1_srcset_without_sizes": 1,
                                     "L2_step_gap_excessive": 0,
                                     "L3_bottom_rung_too_wide": 0,
                                     "L4_duplicate_rung": 0}
    assert rc == 1
    assert summary["srcset_images"] == 3
    assert summary["width_srcsets"] == 2  # b is x-only: no ladder
    rep_a = next(r for r in summary["reports"] if r["file"].endswith("a.html"))
    assert rep_a["findings"][0]["law"] == "L1_srcset_without_sizes"
    rep_b = next(r for r in summary["reports"] if r["file"].endswith("b.html"))
    assert rep_b["findings"] == [] and rep_b["width_srcsets"] == 0


# 2. L2 step-gap ratio: 300->700 (2.33x) fires with the pair in detail;
#    the boundary exactly == --max-step-ratio does NOT; the knob moves it.
def test_l2_step_gap_and_boundary(tmp_path):
    html = ('<img sizes="100vw" '
            'srcset="p-300w.jpg 300w, p-600w.jpg 600w, p-700w.jpg 700w" '
            'src="p.jpg">')  # 600->700 ok; but ladder sorted 300,600,700:
    # gaps 2.0 (boundary, pass) and 1.17 (pass) -> clean at default
    root = _site(tmp_path, {"g.html": html})
    rc, s = _run(["--root", str(root), "--quiet"])
    assert s["law_counts"]["L2_step_gap_excessive"] == 0 and rc == 0
    # now 300 -> 700 without the middle rung: 2.33x fires, detail names both
    h = _site(tmp_path / "h", {"h.html": '<img sizes="100vw" '
                  'srcset="q-300w.jpg 300w, q-700w.jpg 700w" src="q.jpg">'})
    rc, s = _run(["--root", str(h), "--quiet"])
    f = s["reports"][0]["findings"][0]
    assert f["law"] == "L2_step_gap_excessive"
    assert "300w -> 700w" in f["detail"] and "2.33" in f["detail"]
    assert f["line"] == 1
    # tightening the knob to 1.5 makes the 2.0 boundary step fire too
    rc, s = _run(["--root", str(root), "--max-step-ratio", "1.5", "--quiet"])
    assert s["law_counts"]["L2_step_gap_excessive"] == 1
    # a knob <= 1 is input-law, not a judgement
    rc, _ = _run(["--root", str(root), "--max-step-ratio", "1.0"])
    assert rc == 2


# 3. L3 bottom rung: a ladder starting above --max-bottom-w fires; the
#    boundary rung == the knob passes; the detail states both numbers.
def test_l3_bottom_rung(tmp_path):
    root = _site(tmp_path, {"t.html": '<img sizes="100vw" '
                  'srcset="t-800w.jpg 800w, t-1600w.jpg 1600w" src="t.jpg">'})
    rc, s = _run(["--root", str(root), "--quiet"])
    laws = _laws(s["reports"][0])
    assert "L3_bottom_rung_too_wide" in laws
    d = next(f for f in s["reports"][0]["findings"]
             if f["law"] == "L3_bottom_rung_too_wide")["detail"]
    assert "800w" in d and "640w" in d
    # 800 == max-bottom-w passes the rung law itself (still 2.0 ratio ok)
    rc, s = _run(["--root", str(root), "--max-bottom-w", "800", "--quiet"])
    assert s["law_counts"]["L3_bottom_rung_too_wide"] == 0 and rc == 0


# 4. L4 duplicate rung: repeated descriptor fires L4, rungs DEDUPE for
#    gap math (300,300,600 must NOT fire L2 — the zero-gap is L4's job),
#    and bare/unparsable descriptors go to A2 census, never to L2.
def test_l4_dedupe_and_a2_census(tmp_path):
    root = _site(tmp_path, {"d.html": '<img sizes="100vw" '
                  'srcset="d-a.jpg 300w, d-b.jpg 300w, d-c.jpg 600w, '
                  'd-d.jpg 1.5w, d-e.jpg" src="d.jpg">'})
    rc, s = _run(["--root", str(root), "--quiet"])
    rep = s["reports"][0]
    assert _laws(rep) == ["L4_duplicate_rung"]
    assert rep["findings"][0]["detail"].count("300") >= 1
    assert rep["advisory_counts"]["A2_unparsable_width"] == 1  # 1.5w + bare
    ev = rep["ladder_evals"][0]
    assert ev["rungs"] == [300, 600]          # deduped, unparsable excluded
    assert ev["max_gap_ratio"] == 2.0         # zero-gap not counted as gap
    assert rc == 1


# 5. sampling model: worst overfetch comes from first-match-wins sizes.
#    (max-width:600px)100vw,50vw at 1024/dpr1 -> 512 needed, 800 rung,
#    1.5625x. calc() sizes -> A3 + skipped table, never a guessed demand.
def test_overfetch_model_and_a3(tmp_path):
    root = _site(tmp_path, {
        "w.html": '<img sizes="(max-width: 600px) 100vw, 50vw" '
                  'srcset="w-200w.jpg 200w, w-400w.jpg 400w, w-800w.jpg 800w, '
                  'w-1600w.jpg 1600w" src="w.jpg">',
        "calc.html": '<img sizes="calc(100vw - 40px)" '
                     'srcset="k-320w.jpg 320w, k-640w.jpg 640w, '
                     'k-1280w.jpg 1280w" src="k.jpg">',
    })
    _rc, s = _run(["--root", str(root), "--quiet"])
    rep = next(r for r in s["reports"] if r["file"].endswith("w.html"))
    worst = rep["ladder_evals"][0]["worst_overfetch"]
    assert worst == {"viewport_px": 1024, "dpr": 1.0, "required_px": 512.0,
                     "picked_rung_w": 800, "overfetch_ratio": 1.562}
    rep2 = next(r for r in s["reports"] if r["file"].endswith("calc.html"))
    assert rep2["advisory_counts"]["A3_sizes_unmodelable"] == 1
    assert rep2["ladder_evals"][0]["worst_overfetch"] is None
    assert rep2["ladder_evals"][0]["unmodelable"] is True
    assert rep2["findings"] == []  # clean 2.0 ladder, sizes present


# 6. rc ladder + determinism + input law: clean tree rc 0; --strict turns
#    an advisory-only tree to rc 1; missing root / empty root rc 2; banned
#    root refused rc 2; identical bytes on repeat runs; site bytes frozen.
def test_rc_determinism_input_law(tmp_path):
    root = _site(tmp_path, {"ok.html": '<img sizes="(max-width: 600px) 100vw, '
                  '50vw" srcset="o-300w.jpg 300w, o-600w.jpg 600w, '
                  'o-1200w.jpg 1200w" src="o.jpg">'})
    before = sorted((root / p).read_bytes() for p in ("ok.html",))
    j = tmp_path / "r.json"
    rc1, _ = _run(["--root", str(root), "--quiet"])
    assert rc1 == 0  # boundary gaps ok; overfetch exists but is not a law
    rc2, _ = _run(["--root", str(root), "--quiet", "--json-out", str(j)])
    assert rc2 == rc1
    first = j.read_bytes()
    _run(["--root", str(root), "--quiet", "--json-out", str(j)])
    assert j.read_bytes() == first          # byte-deterministic
    assert sorted((root / p).read_bytes() for p in ("ok.html",)) == before
    # advisory-only tree: single rung -> rc0 plain, rc1 strict
    onerung = _site(tmp_path / "o1", {"s.html": '<img sizes="100vw" '
                       'srcset="s-600w.jpg 600w" src="s.jpg">'})
    rc, _ = _run(["--root", str(onerung), "--quiet"])
    assert rc == 0
    rc, s = _run(["--root", str(onerung), "--quiet", "--strict"])
    assert rc == 1 and s["advisory_counts"]["A1_single_rung_srcset"] == 1
    # input laws
    rc, _ = _run(["--root", str(root / "nope")])
    assert rc == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    rc, _ = _run(["--root", str(empty)])
    assert rc == 2
    rc, _ = _run(["--root", "/home/jonathon/ZWork"])
    assert rc == 2
