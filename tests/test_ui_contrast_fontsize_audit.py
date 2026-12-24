"""tests for scripts/ui_contrast_fontsize_audit.py (mm2 wave 112) — 6 pins.

The CLI is loaded in-process with an importlib spec (the same idiom the script
uses for its W108 sibling) so main(argv) runs against tmp_path fixtures only.
No repo tree is copied, no network, no browser.
"""
from __future__ import annotations

import importlib.util as _ilu
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "ui_contrast_fontsize_audit.py"


def _load():
    spec = _ilu.spec_from_file_location("w112_uicfa", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

uicfa = _load()




def cap_run(tmp_path: Path, doc: Dict[str, Any], name: str = "t.json",
            extra: List[str] | None = None) -> Tuple[int, Dict[str, Any]]:
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    import io
    buf, sys.stdout = sys.stdout, io.StringIO()
    try:
        rc = uicfa.main([str(p), "--json", *(extra or [])])
        out = sys.stdout.getvalue()
    finally:
        sys.stdout = buf
    return rc, json.loads(out)


def codes(rows: List[Dict[str, Any]]) -> List[str]:
    return [r["code"] for r in rows]


def dtcg(**pairs: Tuple[str, Any]) -> Dict[str, Any]:
    doc: Dict[str, Any] = {}
    for path, (typ, val) in pairs.items():
        node = doc
        segs = path.split(".")
        for s in segs[:-1]:
            node = node.setdefault(s, {})
        node[segs[-1]] = {"$type": typ, "$value": val}
    return doc


def tok(name: str, fg: str, bg: str, **extra: Any) -> Dict[str, Any]:
    d: Dict[str, Any] = {"name": name, "fg": fg, "bg": bg}
    d.update(extra)
    return d


# 1 — DTCG rem unit maths + alias cycle counted exactly once ---------------
def test_dtcg_rem_floor_and_alias_cycle_not_double_counted(
        tmp_path: Path) -> None:
    """0.8125rem = 13px is under the 14px body floor (F1 error); a cyclic
    alias raises one C5 per leaf and is never also counted as F3/F4."""
    doc = dtcg(**{"size.body": ("dimension", "0.8125rem"),
                  "size.cyc-a": ("dimension", "{size.cyc-b}"),
                  "size.cyc-b": ("dimension", "{size.cyc-a}"),
                  "size.ghost": ("color", "{color.nope}")})
    rc, rep = cap_run(tmp_path, doc)
    assert rc == 1 and rep["rc"] == 1
    assert codes(rep["error_list"]) == ["F1"]
    assert rep["by_law"] == {"C5": 3, "F1": 1}
    assert rep["alias_unresolved"] == 3
    assert "F3" not in rep["by_law"]          # cycle never double-counted
    assert rep["sizes_unresolved"] == 0
    assert rep["sizes_measured"] == 1
    err = rep["error_list"][0]
    assert err["where"].endswith("size.body")
    assert "body-role text under the 14px floor" in err["detail"]


# 2 — SC 1.4.11 applies to a focus ring, not to a decorative layer ---------
def test_ui_role_focus_ring_is_error_surface_is_advisory(
        tmp_path: Path) -> None:
    doc = dtcg(**{"color.bg": ("color", "#ffffff"),
                  "color.focus-ring": ("color", "#93c5fd"),   # 1.80:1
                  "color.panel": ("color", "#fafafa")})       # 1.04:1
    rc, rep = cap_run(tmp_path, doc)
    assert rc == 1
    assert codes(rep["error_list"]) == ["C2"]
    assert "SC 1.4.11" in rep["error_list"][0]["detail"]
    assert rep["by_law"] == {"C2": 1, "C3": 1}
    assert codes(rep["advisory_list"]) == ["C3"]
    assert "outside SC 1.4.11 scope" in rep["advisory_list"][0]["detail"]


# 3 — floor compares the raw float, large scale gets the 3:1 exemption ------
def test_aa_floor_compares_unrounded_and_large_scale_exempts(
        tmp_path: Path) -> None:
    """#767676/white = 4.5422:1 passes 4.5 but fails 4.55 (no rounding before
    compare); #8a8a8a = 3.4522:1 fails normal text and is exempt at 24px."""
    doc = {"tokens": [tok("fg", "#767676", "#ffffff"),
                      tok("heading", "#8a8a8a", "#ffffff", size_px=24),
                      tok("body", "#8a8a8a", "#ffffff")]}
    rc, rep = cap_run(tmp_path, doc)
    assert rc == 1
    assert codes(rep["error_list"]) == ["C1"]
    assert rep["error_list"][0]["where"].endswith("::body")
    assert rep["by_law"] == {"C1": 1, "C4": 2}
    rc2, rep2 = cap_run(tmp_path, doc, extra=["--aa", "4.55"])
    assert rc2 == 1 and rep2["by_law"]["C1"] == 2
    assert {r["where"].split("::")[1] for r in rep2["error_list"]} == {
        "body", "fg"}


# 4 — determinism: byte-identical repeats, sorted keys, no timestamps -------
def test_output_is_byte_deterministic(tmp_path: Path) -> None:
    doc = dtcg(**{"color.bg": ("color", "#0b0d12"),
                  "color.text": ("color", "#526074"),
                  "color.dim": ("color", "#334155"),
                  "size.body": ("dimension", "12px"),
                  "size.display": ("dimension", "2rem")})
    p = tmp_path / "det.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    import io

    def once(argv: List[str]) -> str:
        buf, sys.stdout = sys.stdout, io.StringIO()
        try:
            assert uicfa.main(argv) == 1
            return sys.stdout.getvalue()
        finally:
            sys.stdout = buf

    a = once([str(p), "--json"])
    b = once([str(p), "--json"])
    assert a == b
    rep = json.loads(a)
    assert list(rep.keys()) == sorted(rep.keys())
    for row in rep["error_list"] + rep["advisory_list"]:
        assert list(sorted(row.keys())) == list(row.keys())
    md1, md2 = once([str(p)]), once([str(p)])
    assert md1 == md2 and md1.startswith("# UI contrast + font-size audit")
    assert "14px" in rep["law_note"]          # house rule, never a WCAG number


# 5 — SFW trip: rc 3, nothing written, token never echoed ------------------
def test_sfw_trip_writes_nothing_and_never_echoes_token(
        tmp_path: Path) -> None:
    pj, pm = tmp_path / "out.json", tmp_path / "out.md"
    p = tmp_path / "bad.json"
    p.write_text(json.dumps({"tokens": [
        tok("lewd.body", "#111820", "#ffffff", size_px=15)]}),
        encoding="utf-8")
    import io
    obuf, ebuf = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
    try:
        rc = uicfa.main([str(p), "--json-out", str(pj), "--md-out", str(pm)])
        err = sys.stderr.getvalue()
    finally:
        sys.stdout, sys.stderr = obuf, ebuf
    assert rc == 3
    assert not pj.exists() and not pm.exists()
    assert "SFW fail-closed" in err
    assert "lewd" not in err.lower()


# 6 — exit codes for clean / bad floors / missing / unparsable input --------
def test_exit_codes_clean_usage_and_io_faults(tmp_path: Path) -> None:
    import io

    def quiet(argv: List[str]) -> int:
        obuf, ebuf = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
        try:
            rc = uicfa.main(argv)
            return rc if "Traceback" not in sys.stderr.getvalue() else -1
        finally:
            sys.stdout, sys.stderr = obuf, ebuf

    ok = tmp_path / "ok.json"
    ok.write_text(json.dumps({"tokens": [
        tok("fg", "#111820", "#ffffff", size_px=16, weight=700)]}),
        encoding="utf-8")
    assert quiet([str(ok)]) == 0
    assert quiet([str(ok), "--aa", "0"]) == 2       # floors must be positive
    assert quiet([str(tmp_path / "nope.json")]) == 2
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert quiet([str(bad)]) == 2
    empty = tmp_path / "empty.json"
    empty.write_text('{"tokens": []}', encoding="utf-8")
    assert quiet([str(empty)]) == 0


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
