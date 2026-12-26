"""tests for scripts/img_asset_policy_drift_cli.py (mm2 wave 207) — 12 pins.

Loaded in-process with an importlib spec (the sibling W112-W206 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser, no real site read.

Pins:
1. F3+F4 cross-page drift fires on one asset with two loading/decoding
   states, and a UNIFORM corpus (every image eager, box-less) stays CLEAN —
   the per-image presence laws belong to W100/W113/W345/W438/W200, not here.
2. F1 box-reservation drift: one occurrence with width+height, one without.
3. F2 fires on RATIO drift (1280x720 vs 800x800) and NOT on pure scale
   drift (1280x720 vs 640x360), which is advisory A6 instead — the
   false-positive trap the ratio comparison exists to avoid.
4. A7 ratio_unverifiable when only one occurrence carries numeric dims;
   no F2 and no A6 in that case.
5. Invalid values are their own state: loading="" is NOT the same as an
   absent loading attribute, so absent-vs-invalid drifts while
   absent-vs-absent does not.
6. A1 hero_zone_override only when the asset occurs both inside and past
   the fold zone; raising --fold-imgs past the last ordinal silences it.
7. A2 drift_in_single_page when all conflicting occurrences share one page.
8. Keying: data:/blob:/remote/absolute/root-escaping srcs are unkeyed (A3)
   and never produce drift; query+fragment are stripped so the same file is
   ONE key.
9. hidden / aria-hidden / <template> / <noscript> occurrences are exempt and
   cannot create drift; duplicate attributes keep the FIRST value.
10. rc contract: 2 on missing root, non-directory root, zero HTML pages,
    --fold-imgs < 0, --max-occurrences == 1, --ratio-tol out of range.
11. rc 3 when an asset exceeds --max-occurrences; rc 0 -> 1 under
    --strict-advisories on an advisory-only corpus.
12. Determinism + receipt shape: two runs are byte-identical, --json stdout
    parses (the human line goes to stderr), and --json-out / --md-out write
    atomically without creating a directory.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "img_asset_policy_drift_cli.py"


def _load():
    spec = _ilu.spec_from_file_location("w207_img_asset_policy_drift", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load()


def _write(root: Path, name: str, body: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return p


def _run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = MOD.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _json(argv):
    rc, out, _err = _run(argv + ["--json"])
    return rc, json.loads(out)


# --- 1 ---------------------------------------------------------------------
def test_cross_page_drift_fires_and_uniform_corpus_is_clean(tmp_path):
    a = _write(tmp_path, "a.html",
               '<img src="m/x.webp" loading="eager" decoding="sync" '
               'width="1280" height="720" alt="x">')
    _write(tmp_path, "b.html",
           '<img src="m/x.webp" width="1280" height="720" alt="x">')
    rc, payload = _json(["--root", str(tmp_path)])
    assert rc == 1
    laws = sorted(f["law"] for f in payload["findings"])
    assert laws == ["F3", "F4"]
    assert {f["key"] for f in payload["findings"]} == {"m/x.webp"}
    assert payload["summary"]["multi_occurrence_assets"] == 1

    # Same corpus shape but UNIFORMLY eager and box-less: clean here.
    uni = tmp_path / "uniform"
    _write(uni, "a.html", '<img src="m/y.webp" loading="eager" alt="y">')
    _write(uni, "b.html", '<img src="m/y.webp" loading="eager" alt="y">')
    rc_u, p_u = _json(["--root", str(uni)])
    assert rc_u == 0
    assert p_u["summary"]["findings"] == 0
    assert p_u["summary"]["clean"] is True
    assert a.is_file()


# --- 2 ---------------------------------------------------------------------
def test_box_reservation_drift(tmp_path):
    _write(tmp_path, "a.html",
           '<img src="m/z.png" width="64" height="64" alt="z">')
    _write(tmp_path, "b.html", '<img src="m/z.png" alt="z">')
    rc, payload = _json(["--root", str(tmp_path)])
    assert rc == 1
    assert [f["law"] for f in payload["findings"]] == ["F1"]
    f = payload["findings"][0]
    assert f["kind"] == "box_reservation_drift"
    assert f["states"]["reserved"] == ["False", "True"]
    # inline aspect-ratio also counts as a reservation
    uni = tmp_path / "ar"
    _write(uni, "a.html",
           '<img src="m/z.png" width="64" height="64" alt="z">')
    _write(uni, "b.html",
           '<img src="m/z.png" style="aspect-ratio: 1 / 1" alt="z">')
    rc_ar, p_ar = _json(["--root", str(uni)])
    assert rc_ar == 0
    assert p_ar["summary"]["findings"] == 0


# --- 3 ---------------------------------------------------------------------
def test_ratio_drift_errors_but_scale_drift_is_advisory_only(tmp_path):
    ratio = tmp_path / "ratio"
    _write(ratio, "a.html",
           '<img src="m/r.png" width="1280" height="720" alt="r">')
    _write(ratio, "b.html",
           '<img src="m/r.png" width="800" height="800" alt="r">')
    rc, payload = _json(["--root", str(ratio)])
    assert rc == 1
    assert [f["law"] for f in payload["findings"]] == ["F2"]
    assert payload["findings"][0]["kind"] == "aspect_ratio_drift"

    scale = tmp_path / "scale"
    _write(scale, "a.html",
           '<img src="m/s.png" width="1280" height="720" alt="s">')
    _write(scale, "b.html",
           '<img src="m/s.png" width="640" height="360" alt="s">')
    rc_s, p_s = _json(["--root", str(scale)])
    assert rc_s == 0
    assert p_s["summary"]["findings"] == 0
    kinds = {a["law"]: a["kind"] for a in p_s["advisories"]}
    assert kinds.get("A6") == "dimension_scale_drift"
    assert "F2" not in p_s["summary"]["by_law"]


# --- 4 ---------------------------------------------------------------------
def test_ratio_unverifiable_is_advisory_never_a_finding(tmp_path):
    _write(tmp_path, "a.html", '<img src="m/u.png" alt="u">')
    _write(tmp_path, "b.html", '<img src="m/u.png" width="10" height="5" alt="u">')
    rc, payload = _json(["--root", str(tmp_path)])
    assert payload["summary"]["by_law"].get("F2") is None
    kinds = {a["law"] for a in payload["advisories"]}
    assert "A7" in kinds
    assert "A6" not in kinds


# --- 5 ---------------------------------------------------------------------
def test_invalid_value_is_its_own_state(tmp_path):
    _write(tmp_path, "a.html", '<img src="m/v.webp" alt="v">')
    _write(tmp_path, "b.html", '<img src="m/v.webp" loading="" alt="v">')
    rc, payload = _json(["--root", str(tmp_path)])
    assert rc == 1
    f3 = next(f for f in payload["findings"] if f["law"] == "F3")
    assert f3["states"]["loading"] == ["auto", "invalid:(empty)"]

    same = tmp_path / "same"
    _write(same, "a.html", '<img src="m/v.webp" alt="v">')
    _write(same, "b.html", '<img src="m/v.webp" alt="v">')
    rc_s, p_s = _json(["--root", str(same)])
    assert rc_s == 0
    assert p_s["summary"]["findings"] == 0


# --- 6 ---------------------------------------------------------------------
def test_hero_zone_override_advisory_and_fold_knob(tmp_path):
    body = ('<img src="m/h.webp" loading="eager" decoding="sync" alt="h">'
            + '<img src="m/f.webp" alt="f">' * 3
            + '<img src="m/h.webp" alt="h">')
    _write(tmp_path, "a.html", body)
    rc, payload = _json(["--root", str(tmp_path)])
    assert rc == 1
    a1 = [a for a in payload["advisories"] if a["law"] == "A1"]
    assert len(a1) == 1 and a1[0]["key"] == "m/h.webp"
    # fold-imgs 99 puts every occurrence in the hero zone -> no A1
    rc_big, p_big = _json(["--root", str(tmp_path), "--fold-imgs", "99"])
    assert not [a for a in p_big["advisories"] if a["law"] == "A1"]
    assert rc_big == 1


# --- 7 ---------------------------------------------------------------------
def test_drift_in_single_page_advisory(tmp_path):
    _write(tmp_path, "a.html",
           '<img src="m/p.webp" loading="lazy" alt="p">'
           '<img src="m/p.webp" loading="eager" alt="p">')
    rc, payload = _json(["--root", str(tmp_path)])
    assert rc == 1
    a2 = [a for a in payload["advisories"] if a["law"] == "A2"]
    assert len(a2) == 1
    assert a2[0]["pages"] == ["a.html"]


# --- 8 ---------------------------------------------------------------------
def test_unkeyable_srcs_never_drift_and_query_fragment_is_one_key(tmp_path):
    _write(tmp_path, "a.html",
           '<img src="data:image/gif;base64,R0lGOD" loading="lazy" alt="d">'
           '<img src="https://example.invalid/x.webp" alt="r">'
           '<img src="/m/abs.webp" loading="lazy" alt="abs">'
           '<img src="../../outside.webp" loading="lazy" alt="out">')
    _write(tmp_path, "b.html",
           '<img src="data:image/gif;base64,R0lGOD" loading="eager" alt="d">'
           '<img src="https://example.invalid/x.webp" loading="lazy" alt="r">'
           '<img src="/m/abs.webp" alt="abs">'
           '<img src="../../outside.webp" alt="out">')
    rc, payload = _json(["--root", str(tmp_path)])
    assert rc == 0
    assert payload["summary"]["findings"] == 0
    assert payload["summary"]["unresolvable_src_imgs"] == 8
    a3 = [a for a in payload["advisories"] if a["law"] == "A3"]
    assert len(a3) == 1 and a3[0]["count"] == 8

    q = tmp_path / "q"
    _write(q, "a.html", '<img src="m/k.webp?v=2" loading="lazy" alt="k">')
    _write(q, "b.html", '<img src="m/k.webp#frag" loading="lazy" alt="k">')
    rc_q, p_q = _json(["--root", str(q)])
    assert rc_q == 0
    assert p_q["summary"]["keyed_assets"] == 1
    assert p_q["summary"]["multi_occurrence_assets"] == 1


# --- 9 ---------------------------------------------------------------------
def test_exempt_occurrences_and_duplicate_attributes(tmp_path):
    _write(tmp_path, "a.html",
           '<img src="m/e.webp" loading="lazy" alt="e">'
           '<template><img src="m/e.webp" loading="eager" alt="e"></template>'
           '<noscript><img src="m/e.webp" alt="e"></noscript>'
           '<img src="m/e.webp" loading="eager" hidden alt="e">'
           '<img src="m/e.webp" loading="eager" aria-hidden="true" alt="e">')
    _write(tmp_path, "b.html", '<img src="m/e.webp" loading="lazy" alt="e">')
    rc, payload = _json(["--root", str(tmp_path)])
    assert rc == 0
    assert payload["summary"]["findings"] == 0
    assert payload["summary"]["keyed_assets"] == 1

    # duplicate attribute: FIRST occurrence wins (browser tokenizer law)
    d = tmp_path / "dup"
    _write(d, "a.html",
           '<img src="m/d.webp" loading="lazy" loading="eager" alt="d">')
    _write(d, "b.html", '<img src="m/d.webp" loading="lazy" alt="d">')
    rc_d, p_d = _json(["--root", str(d)])
    assert rc_d == 0
    assert p_d["summary"]["findings"] == 0


# --- 10 --------------------------------------------------------------------
@pytest.mark.parametrize("argv,label", [
    (["--root", "definitely-missing-root"], "missing root"),
    (["--root", "a.html"], "root not a directory"),
    (["--fold-imgs", "-1"], "negative fold"),
    (["--max-occurrences", "1"], "max-occurrences below 2"),
    (["--ratio-tol", "1.0"], "ratio-tol out of range"),
    (["--ratio-tol", "-0.1"], "negative ratio-tol"),
])
def test_input_laws_rc2(tmp_path, argv, label):
    _write(tmp_path, "a.html", '<img src="m/i.webp" alt="i">')
    full = ["--root", str(tmp_path)] + argv
    if argv[0] == "--root":
        full = argv
    rc, _out, err = _run(full)
    assert rc == 2, label
    assert "InputLaw" in err


def test_zero_pages_rc2(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    rc, _out, err = _run(["--root", str(empty)])
    assert rc == 2
    assert "zero HTML pages" in err


# --- 11 --------------------------------------------------------------------
def test_rc3_budget_and_strict_advisories(tmp_path):
    body = '<img src="m/b.webp" alt="b">' * 4
    body += '<img src="m/once.webp" alt="once">'
    body += '<img src="data:image/gif;base64,R0lGOD" alt="inline">'
    _write(tmp_path, "a.html", body)
    rc, payload = _json(["--root", str(tmp_path), "--max-occurrences", "3"])
    assert rc == 3
    assert payload["summary"]["over_budget_assets"] == 1
    assert payload["over_budget"][0]["occurrences"] == 4

    rc_ok, p_ok = _json(["--root", str(tmp_path), "--max-occurrences", "4"])
    assert rc_ok == 0
    assert p_ok["summary"]["findings"] == 0
    assert p_ok["summary"]["advisories"] >= 1
    # advisory-only corpus (A3 unresolvable + A4 single-occurrence): 0
    # normally, 1 under --strict-advisories
    rc_s, _p2 = _json(["--root", str(tmp_path), "--strict-advisories"])
    assert rc_s == 1


# --- 12 --------------------------------------------------------------------
def test_determinism_receipt_and_atomic_outputs(tmp_path):
    _write(tmp_path, "a.html",
           '<img src="m/t.webp" loading="lazy" width="16" height="9" alt="t">')
    _write(tmp_path, "b.html",
           '<img src="m/t.webp" loading="eager" width="16" height="9" alt="t">')
    rc1, out1, _ = _run(["--root", str(tmp_path), "--json"])
    rc2, out2, _ = _run(["--root", str(tmp_path), "--json"])
    assert rc1 == rc2 == 1
    assert out1 == out2                      # byte-identical receipts
    payload = json.loads(out1)               # stdout is pure JSON
    assert payload["schema"] == "l3-portfolio/img-asset-policy-drift/v1"
    assert payload["summary"]["pages"] == 2
    assert "ownership_note" in payload
    assert payload["findings"][0]["sites_detail"]

    # receipt never creates a directory: a missing parent is rc 2
    missing_dir = tmp_path / "never"
    rc_missing, _o, err_missing = _run(
        ["--root", str(tmp_path), "--json",
         "--json-out", str(missing_dir / "r.json")])
    assert rc_missing == 2
    assert "InputLaw" in err_missing
    assert not missing_dir.exists()

    jout = tmp_path / "r.json"
    mout = tmp_path / "r.md"
    _run(["--root", str(tmp_path), "--json-out", str(jout),
          "--md-out", str(mout)])
    assert json.loads(jout.read_text(encoding="utf-8"))["schema"] == \
        "l3-portfolio/img-asset-policy-drift/v1"
    assert "Img asset-keyed policy drift audit" in mout.read_text(
        encoding="utf-8")
    assert not list(tmp_path.glob("*.tmp"))
