"""tests for scripts/css_breakpoint_summary_cli.py (mm2 wave 115) — 6 pins.

Loaded in-process with an importlib spec (the sibling W112/W114 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "css_breakpoint_summary_cli.py"


def _load():
    spec = _ilu.spec_from_file_location("w115_cbp", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cbp = _load()


def run(argv: List[str]) -> Tuple[int, str, str]:
    out, err, buf_out, buf_err = io.StringIO(), io.StringIO(), sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        rc = cbp.main(argv)
    finally:
        sys.stdout, sys.stderr = buf_out, buf_err
    return rc, out.getvalue(), err.getvalue()


def payload(argv: List[str]) -> Tuple[int, Dict[str, Any]]:
    rc, out, _ = run(argv)
    return rc, json.loads(out)


def codes(doc: Dict[str, Any]) -> List[str]:
    return [f["code"] for f in doc["findings"]]


def rows(doc: Dict[str, Any], code: str) -> List[Dict[str, Any]]:
    return [f for f in doc["findings"] if f["code"] == code]


def css(root: Path, name: str, text: str) -> None:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


# 1 — colon syntax, line numbers, unit capture, comment stripping
def test_colon_syntax_lines_and_comments(tmp_path: Path) -> None:
    text = ("@media (max-width: 640px) {\n  .a{color:red}\n}\n"
            "/* @media (max-width: 1px){.ghost{}} */\n"
            "@media(min-width:1200px){.b{}}\n")
    css(tmp_path, "a.css", text)
    ms = cbp.parse_media_conditions("a.css", text)
    assert [(m.kind, m.value, m.unit, m.line) for m in ms] == [
        ("max-width", 640.0, "px", 1), ("min-width", 1200.0, "px", 5)]
    rc, doc = payload(["--root", str(tmp_path), "--json"])
    assert rc == 0
    assert doc["schema"] == "l3-portfolio/css-breakpoint-summary/v1"
    assert doc["census"]["measures"] == 2
    assert doc["census"]["sources_css"] == 1
    assert doc["census"]["px_span"] == [640, 1200]
    assert [h["width"] for h in doc["census"]["histogram"]] == ["1200px", "640px"]


# 2 — CSS-4 range syntax in BOTH operand orders (direction law)
def test_css4_range_direction(tmp_path: Path) -> None:
    text = ("@media (640px <= width) { .a{} }\n"
            "@media (width <= 48rem) { .b{} }\n"
            "@media (768px > width) { .c{} }\n"
            "@media (width >= 1024px) { .d{} }\n")
    css(tmp_path, "r.css", text)
    ms = cbp.parse_media_conditions("r.css", text)
    assert [(m.kind, m.value, m.unit) for m in ms] == [
        ("min-width", 640.0, "px"), ("max-width", 48.0, "rem"),
        ("max-width", 768.0, "px"), ("min-width", 1024.0, "px")]
    _, doc = payload(["--root", str(tmp_path), "--json"])
    assert doc["census"]["min_width_queries"] == 2
    assert doc["census"]["max_width_queries"] == 2
    assert "rem" in doc["census"]["units"]


# 3 — E1 cross-file vs A1 same-file, seam exclusion, --tolerance-px knob
def test_near_duplicate_law(tmp_path: Path) -> None:
    css(tmp_path, "a.css", "@media (max-width:640px){.x{}}")
    css(tmp_path, "b.css", "@media (max-width:660px){.y{}}")
    _, doc = payload(["--root", str(tmp_path), "--json"])
    e1 = rows(doc, "E1")
    assert len(e1) == 1 and e1[0]["values"] == [640, 660]
    assert e1[0]["delta_px"] == 20
    assert e1[0]["files_a"] == ["a.css"] and e1[0]["files_b"] == ["b.css"]
    assert set(e1[0]["queries"]) == {"a.css:1", "b.css:1"}
    # same file -> advisory, not error
    same = tmp_path / "s"
    css(same, "a.css", "@media (max-width:640px){.x{}}\n@media (max-width:660px){.y{}}")
    _, d2 = payload(["--root", str(same), "--json"])
    assert codes(d2).count("E1") == 0 and len(rows(d2, "A1")) == 1
    # 1px seam complement (1180 / 1179) is intentional -> excluded
    seam = tmp_path / "z"
    css(seam, "a.css", "@media (max-width:1179px){.x{}}\n@media (min-width:1180px){.y{}}")
    _, d3 = payload(["--root", str(seam), "--json"])
    assert codes(d3).count("A1") == 0 and codes(d3).count("E1") == 0
    # 640 / 700 is outside the default 20px bound, inside a 100px bound
    far = tmp_path / "f"
    css(far, "a.css", "@media (max-width:640px){.x{}}\n@media (max-width:700px){.y{}}")
    _, d4 = payload(["--root", str(far), "--json"])
    assert codes(d4).count("A1") == 0
    _, d5 = payload(["--root", str(far), "--tolerance-px", "100", "--json"])
    assert len(rows(d5, "A1")) == 1 and d5["options"]["tolerance_px"] == 100


# 4 — A2 desktop-first ratio, A3 mixed units, A5 singletons (measured)
def test_ratio_units_singletons(tmp_path: Path) -> None:
    css(tmp_path, "a.css",
        "@media (max-width:640px){.a{}}\n@media (max-width:980px){.b{}}\n"
        "@media (max-width:1200px){.c{}}\n@media (min-width:48rem){.d{}}\n")
    _, doc = payload(["--root", str(tmp_path), "--json"])
    a2 = rows(doc, "A2")
    assert len(a2) == 1 and a2[0] == {"code": "A2", "min_width_queries": 1,
                                      "max_width_queries": 3}
    a3 = rows(doc, "A3")
    assert len(a3) == 1 and a3[0]["units"] == ["px", "rem"]
    assert a3[0]["rem_rows"] == ["a.css:4"]
    # every value here is used exactly once -> four A5 singletons
    assert len(rows(doc, "A5")) == 4
    a5 = [r for r in rows(doc, "A5") if r["unit"] == "rem"]
    assert a5 == [{"code": "A5", "value": 48, "unit": "rem", "at": "a.css:4"}]


# 5 — A4 band overlap across queries only (a designed band is not overlap)
def test_band_overlap_across_queries(tmp_path: Path) -> None:
    css(tmp_path, "band.css", "@media (min-width:900px) and (max-width:1179px){.x{}}")
    _, doc = payload(["--root", str(tmp_path), "--json"])
    assert codes(doc).count("A4") == 0
    overlap = tmp_path / "o"
    css(overlap, "o.css",
        "@media (min-width:640px){.a{}}\n@media (max-width:980px){.b{}}\n")
    _, d2 = payload(["--root", str(overlap), "--json"])
    a4 = rows(d2, "A4")
    assert len(a4) == 1 and a4[0]["min_px"] == 640 and a4[0]["max_px"] == 980
    assert a4[0]["overlap_px"] == 341
    assert a4[0]["min_at"] == "o.css:1" and a4[0]["max_at"] == "o.css:2"
    # clean corpus: balanced counts, one value twice, no near-dup, no overlap
    clean = tmp_path / "c"
    css(clean, "c.css",
        "@media (max-width:640px){.a{}}\n@media (min-width:640px){.b{}}")
    rc, d3 = payload(["--root", str(clean), "--json"])
    assert rc == 0 and d3["findings"] == []


# 6 — exit codes, inline <style>, SFW fail-closed zero writes, determinism
def test_exit_codes_sfw_determinism(tmp_path: Path) -> None:
    # rc 0 clean; A1 alone exits 0 unless --strict-advisories
    clean = tmp_path / "c"
    css(clean, "c.css",
        "@media (max-width:640px){.a{}}\n@media (min-width:640px){.b{}}")
    assert run(["--root", str(clean), "--quiet"])[0] == 0
    adv = tmp_path / "adv"
    css(adv, "a.css",
        "@media (max-width:640px){.x{}}\n@media (max-width:660px){.y{}}\n"
        "@media (min-width:640px){.z{}}\n@media (min-width:660px){.w{}}")
    rc, out, _ = run(["--root", str(adv)])
    assert rc == 0 and "# CSS Breakpoint Summary" in out and "## Advisories" in out
    assert "## Errors" not in out
    assert run(["--root", str(adv), "--strict-advisories", "--quiet"])[0] == 1
    # E1 cross-file -> exit 1 regardless of strictness
    css(adv, "b.css", "@media (max-width:650px){.n{}}")
    assert run(["--root", str(adv), "--quiet"])[0] == 1

    # inline <style> blocks are scanned and named per block
    html = tmp_path / "h"
    css(html, "s.css", "@media (max-width:640px){.a{}}")
    (html / "p.html").write_text(
        "<html><head><style>\n@media (max-width:640px){.h{}}\n</style>"
        "<style>\n@media (min-width:333px){.i{}}\n</style></head><body></body></html>",
        encoding="utf-8")
    _, doc = payload(["--root", str(html), "--json"])
    assert doc["census"]["sources_css"] == 1 and doc["census"]["sources_inline"] == 2
    srcs = {r["at"] for r in rows(doc, "A5")}
    assert any("<style#1>" in s for s in srcs), srcs
    assert not any("<style#0>" in s for s in srcs)  # 640 duplicates css, not singleton

    # rc 2 InputLaw: missing root, and a root with zero stylesheets
    assert run(["--root", str(tmp_path / "nope"), "--quiet"])[0] == 2
    empty = tmp_path / "e"
    empty.mkdir()
    (empty / "only.html").write_text("<p>x</p>", encoding="utf-8")
    assert run(["--root", str(empty), "--quiet"])[0] == 2

    # rc 4 usage: negative tolerance
    assert run(["--root", str(clean), "--tolerance-px", "-1", "--quiet"])[0] == 4

    # rc 3 SFW: banned word in a CSS body -> nothing written
    nsfw = tmp_path / "n"
    css(nsfw, "n.css", "@media (max-width:640px){." + "nu" + "de" + "{}}")
    j, m = nsfw / "out.json", nsfw / "out.md"
    rc, _, err = run(["--root", str(nsfw), "--quiet", "--json-out", str(j),
                      "--md-out", str(m)])
    assert rc == 3 and "SFW fail-closed" in err
    assert not j.exists() and not m.exists()
    # byte-determinism across two runs
    d1, d2 = tmp_path / "d1.json", tmp_path / "d2.json"
    m1, m2 = tmp_path / "d1.md", tmp_path / "d2.md"
    run(["--root", str(clean), "--quiet", "--json-out", str(d1), "--md-out", str(m1)])
    run(["--root", str(clean), "--quiet", "--json-out", str(d2), "--md-out", str(m2)])
    assert d1.read_bytes() == d2.read_bytes()
    assert m1.read_bytes() == m2.read_bytes()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
