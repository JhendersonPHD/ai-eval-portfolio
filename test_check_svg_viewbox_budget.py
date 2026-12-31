"""W103 — pins for scripts/check_svg_viewbox_budget.py.

viewBox validity (V1/V2/V4/R1), byte/chars budget (V3), SFW fail-closed
gate. Synthetic tmp_path fixtures only; stdlib string fixtures, no network,
no XML/image libraries.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "check_svg_viewbox_budget_w103",
        REPO / "scripts" / "check_svg_viewbox_budget.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SV = _load()

GOOD_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
            '<rect width="32" height="32"/></svg>')
GOOD_INLINE = '<svg viewBox="0 0 10 20"><circle r="3"/></svg>'


def _mk(tmp_path: Path, files: dict) -> Path:
    root = tmp_path / "root"
    root.mkdir(exist_ok=True)
    for rel, data in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data, encoding="utf-8")
    return root


def _laws(root: Path, **kw):
    rep = SV.judge_root(root, **kw)
    return [(f["where"], f["law"], f["severity"]) for f in rep["findings"]]


# ------------------------------------------------------------ parse_viewbox

def test_parse_viewbox_accepts_valid_forms():
    for v in ("0 0 32 32", "0,0,32,32", " -1.5  0  1e2 2.5E+1 ", "0 0 .5 4"):
        ok, why = SV.parse_viewbox(v)
        assert ok and why == "", v


def test_parse_viewbox_rejects_bad_forms():
    for v, frag in (("0 0 32", "3 components"),
                    ("0 0 32 32 32", "5 components"),
                    ("0 0 32px 32", "non-numeric"),
                    ("0 0 0 32", "non-positive"),
                    ("0 0 32 -1", "non-positive"),
                    ("", "0 components")):
        ok, why = SV.parse_viewbox(v)
        assert not ok and frag in why, (v, why)


# ---------------------------------------------------------------- file laws

def test_clean_file_and_inline(tmp_path):
    root = _mk(tmp_path, {"a.svg": GOOD_SVG,
                          "b.html": f"<html><body>{GOOD_INLINE}</body></html>"})
    rep = SV.judge_root(root)
    assert rep["clean"] and rep["clean_strict"]
    assert rep["svg_files"] == 1 and rep["inline_blocks"] == 1


def test_v1_missing_viewbox_file(tmp_path):
    root = _mk(tmp_path, {"a.svg": '<svg xmlns="x"><rect/></svg>'})
    assert _laws(root) == [("a.svg", "viewbox_missing", "error")]


def test_v1_missing_viewbox_inline(tmp_path):
    root = _mk(tmp_path, {"p.html": '<p><svg width="8"><rect/></svg></p>'})
    rep = SV.judge_root(root)
    assert rep["findings"][0]["law"] == "viewbox_missing"
    assert rep["findings"][0]["where"] == "p.html:1"
    assert not rep["clean"]


def test_v2_malformed_viewbox(tmp_path):
    root = _mk(tmp_path, {"a.svg": '<svg viewBox="0 0 32">x</svg>',
                          "b.svg": '<svg viewBox="0 0 0 9">x</svg>'})
    laws = sorted(f["law"] for f in SV.judge_root(root)["findings"])
    assert laws == ["viewbox_malformed"] * 2


def test_v4_unparsable_svg_file(tmp_path):
    root = _mk(tmp_path, {"a.svg": "not an svg at all"})
    rep = SV.judge_root(root)
    assert rep["findings"][0]["law"] == "svg_unparsable"
    assert rep["svg_files"] == 1


def test_r1_runtime_viewbox_is_advisory(tmp_path):
    page = ('<svg class="c"><rect/></svg>'
            '<script>el.setAttribute("viewBox", "0 0 10 10");</script>')
    root = _mk(tmp_path, {"p.html": page})
    rep = SV.judge_root(root)
    assert [f["law"] for f in rep["findings"]] == ["viewbox_runtime"]
    assert rep["clean"] and not rep["clean_strict"]


def test_runtime_setter_does_not_rescue_static_error(tmp_path):
    # file with runtime setter AND a static bad viewBox -> V2, not R1
    page = ('<svg viewBox="1 2 3"><rect/></svg>'
            '<script>el.viewBox = "0 0 10 10";</script>')
    root = _mk(tmp_path, {"p.html": page})
    assert _laws(root) == [("p.html:1", "viewbox_malformed", "error")]


def test_r2_templated_viewbox_is_advisory(tmp_path):
    page = ("<svg viewBox=\"0 0 '+W+' '+(rowH*3+16)+'\"><rect/></svg>"
            "<svg viewBox=\"0 0 ${W} ${H}\"><rect/></svg>")
    root = _mk(tmp_path, {"p.html": page})
    rep = SV.judge_root(root)
    assert [f["law"] for f in rep["findings"]] == \
        ["viewbox_templated", "viewbox_templated"]
    assert rep["clean"] and not rep["clean_strict"]


# ------------------------------------------------------------------- budget

def test_v3_file_over_budget(tmp_path):
    root = _mk(tmp_path, {"big.svg": GOOD_SVG + "<!--" + "x" * 5000 + "-->"})
    rep = SV.judge_root(root, max_file_bytes=1000)
    assert [f["law"] for f in rep["findings"]] == ["over_budget"]
    assert rep["clean"]                                  # advisory tier


def test_v3_inline_over_budget(tmp_path):
    block = '<svg viewBox="0 0 1 1">' + "<g/>" * 400 + "</svg>"
    root = _mk(tmp_path, {"p.html": block})
    rep = SV.judge_root(root, max_inline_chars=500)
    assert [f["law"] for f in rep["findings"]] == ["over_budget"]
    assert rep["inline_blocks"] == 1


def test_budget_boundaries_are_inclusive(tmp_path):
    root = _mk(tmp_path, {"p.html": GOOD_INLINE})        # 37 chars
    n = len(GOOD_INLINE)
    assert SV.judge_root(root, max_inline_chars=n)["clean_strict"]
    assert [f["law"] for f in
            SV.judge_root(root, max_inline_chars=n - 1)["findings"]] == \
        ["over_budget"]


# ------------------------------------------------------------------ exclude

def test_exclude_globs_skip_subtrees(tmp_path):
    root = _mk(tmp_path, {"ops/qa/bad.svg": '<svg><rect/></svg>',
                          "keep.svg": GOOD_SVG})
    rep = SV.judge_root(root, excludes=("ops/qa/*",))
    assert rep["svg_files"] == 1 and rep["clean_strict"]


def test_non_svg_html_skipped(tmp_path):
    root = _mk(tmp_path, {"a.txt": "<svg><rect/></svg>", "b.md": "x"})
    rep = SV.judge_root(root)
    assert rep["svg_files"] == 0 and rep["inline_blocks"] == 0


def test_self_closing_inline_svg(tmp_path):
    root = _mk(tmp_path, {"p.html": '<p><svg viewBox="0 0 4 4"/></p>'})
    rep = SV.judge_root(root)
    assert rep["inline_blocks"] == 1 and rep["clean_strict"]


# ---------------------------------------------------------------- sfw gate

def test_sfw_path_token():
    assert SV.sfw_scan("media/erotic_card.svg") == "erotic"
    assert SV.sfw_scan("charts/kv-slo-curve.svg") is None


def test_sfw_path_violation_raises(tmp_path):
    root = _mk(tmp_path, {"nude_chart.svg": GOOD_SVG})
    with pytest.raises(SV.SfwViolation):
        SV.judge_root(root)


def test_sfw_inline_block_violation_raises(tmp_path):
    root = _mk(tmp_path, {"p.html": '<svg viewBox="0 0 1 1"><title>porn'
                                    '</title></svg>'})
    with pytest.raises(SV.SfwViolation):
        SV.judge_root(root)


def test_sfw_standalone_svg_body_violation_raises(tmp_path):
    root = _mk(tmp_path, {"chart.svg": '<svg viewBox="0 0 1 1"><title>erotic'
                                     '</title></svg>'})
    with pytest.raises(SV.SfwViolation):
        SV.judge_root(root)


# ---------------------------------------------------------------- main / rc

def test_main_rc0_and_outputs(tmp_path):
    root = _mk(tmp_path, {"a.svg": GOOD_SVG})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    assert SV.main(["--root", str(root), "--md-out", str(md),
                    "--json-out", str(js)]) == 0
    assert json.loads(js.read_text())["schema"] == SV.SCHEMA
    assert "Clean" in md.read_text()


def test_main_rc1_on_error(tmp_path):
    root = _mk(tmp_path, {"a.svg": '<svg><rect/></svg>'})
    assert SV.main(["--root", str(root)]) == 1


def test_main_advisory_zero_strict_one(tmp_path):
    root = _mk(tmp_path, {"big.svg": GOOD_SVG + "<!--" + "x" * 5000 + "-->"})
    assert SV.main(["--root", str(root), "--max-file-bytes", "1000"]) == 0
    assert SV.main(["--root", str(root), "--max-file-bytes", "1000",
                    "--strict-advisories"]) == 1


def test_main_rc2_bad_invocation(tmp_path):
    assert SV.main(["--root", str(tmp_path / "nope")]) == 2
    root = _mk(tmp_path, {"a.svg": GOOD_SVG})
    assert SV.main(["--root", str(root), "--max-file-bytes", "10"]) == 2
    assert SV.main(["--root", str(root), "--max-inline-chars", "1"]) == 2


def test_main_rc3_sfw_writes_nothing(tmp_path):
    root = _mk(tmp_path, {"erotic.svg": GOOD_SVG})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    rc = SV.main(["--root", str(root), "--md-out", str(md),
                  "--json-out", str(js)])
    assert rc == 3 and not md.exists() and not js.exists()


# ----------------------------------------------------------------- live pin

LIVE_EXCLUDES = ("ops/qa/*", "tools/inline_svg_budget_examples/*",
                 "scripts/*_example.html", ".git/*")


def test_live_repo_ships_zero_errors():
    rep = SV.judge_root(REPO, excludes=LIVE_EXCLUDES)
    assert rep["schema"] == SV.SCHEMA
    assert rep["svg_files"] >= 80 and rep["inline_blocks"] >= 250
    assert rep["summary"]["errors"] == 0, rep["findings"][:5]
    assert rep["clean"]


def test_determinism(tmp_path):
    root = _mk(tmp_path, {"a.svg": '<svg><rect/></svg>',
                          "p.html": f"<p>{GOOD_INLINE}</p>"})
    x = json.dumps(SV.judge_root(root), indent=1, sort_keys=True)
    y = json.dumps(SV.judge_root(root), indent=1, sort_keys=True)
    assert x == y and str(tmp_path) not in x
