"""Wave 108 (2026-12-24) — pins for scripts/check_color_token_contrast.py.

Offline and deterministic: stdlib only, no network, no browser, tiny
``tmp_path`` fixtures. WCAG 2.1 math ground truths come from
https://www.w3.org/TR/WCAG21/#contrast-minimum (ratio (L1+0.05)/(L2+0.05),
SC 1.4.3 4.5:1 / 3:1 large, SC 1.4.11 3:1 non-text).
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_REPO = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "color_token_contrast_mod",
    _REPO / "scripts" / "check_color_token_contrast.py")
assert _SPEC is not None and _SPEC.loader is not None
MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MOD)


def _site(tmp: Path, css: dict[str, str], pages: dict[str, str] | None = None):
    site = tmp / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, text in css.items():
        (site / name).write_text(text, encoding="utf-8")
    for name, text in (pages or {}).items():
        (site / name).write_text(text, encoding="utf-8")
    return site


def _run(site: Path, *extra: str) -> tuple[int, dict]:
    out = site.parent / "rep.json"
    rc = MOD.main(["--root", str(site), "--json-out", str(out), *extra])
    rep = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    return rc, rep


# ------------------------------------------------------------- pure maths

def test_parse_rgba_plain_hex6():
    rgba, why = MOD.parse_rgba("#16a34a")
    assert why == "" and rgba is not None
    assert round(rgba[0] * 255) == 0x16 and rgba[3] == 1.0


def test_parse_rgba_important_keeps_trailing_hex_letters():
    # regression: rstrip("!important") is a CHAR-SET strip — it ate the
    # trailing 'a' of #16a34a and produced 4474 false malformed-hex skips.
    rgba, why = MOD.parse_rgba("#16a34a !important")
    assert why == "" and rgba is not None
    assert rgba[:3] == MOD.parse_rgba("#16a34a")[0][:3]
    bad, _ = MOD.parse_rgba("#16a34 !impotan")  # genuinely malformed still bad
    assert bad is None


def test_parse_rgba_hex_lengths_3_4_6_8():
    for v in ("#abc", "#abcd", "#16a34a", "#16a34aff"):
        rgba, why = MOD.parse_rgba(v)
        assert rgba is not None and why == "", v
    assert MOD.parse_rgba("#abcd")[0][3] == 0xdd / 255.0  # 4-digit duplicates nibbles
    assert MOD.parse_rgba("#16a34aff")[0][3] == 1.0


def test_parse_rgba_rejects_keywords_and_functions():
    assert MOD.parse_rgba("inherit")[1] == "keyword:inherit"
    assert MOD.parse_rgba("none")[1] == "keyword:none"
    assert MOD.parse_rgba("transparent")[0][3] == 0.0
    assert MOD.parse_rgba("color-mix(in srgb, #fff, #000)")[1] == \
        "unsupported-function:color-mix"


def test_luminance_endpoints():
    assert MOD.relative_luminance((0.0, 0.0, 0.0)) == 0.0
    assert abs(MOD.relative_luminance((1.0, 1.0, 1.0)) - 1.0) < 1e-9


def test_ratio_black_white_is_21():
    assert abs(MOD.contrast_ratio((0, 0, 0, 1), (1, 1, 1, 1)) - 21.0) < 1e-9


def test_ratio_known_aa_boundary():
    white = (1, 1, 1, 1)
    g76 = MOD.parse_rgba("#767676")[0]
    g77 = MOD.parse_rgba("#777777")[0]
    assert MOD.contrast_ratio(g76, white) >= 4.5   # canonical AA-passing grey
    assert MOD.contrast_ratio(g77, white) < 4.5    # canonical AA-failing grey


def test_composite_source_over():
    fg = (0.5, 0.5, 0.5, 0.5)
    out = MOD.composite(fg, (0.0, 0.0, 0.0, 1.0))
    assert abs(out[0] - 0.25) < 1e-9 and out[3] == 1.0
    assert MOD.composite((0.2, 0.3, 0.4, 1.0), (0, 0, 0, 1)) == (0.2, 0.3, 0.4, 1.0)


# ------------------------------------------------------------ E1 text laws

def test_e1_pair_below_aa(tmp_path):
    site = _site(tmp_path, {"a.css": ".x{background:#ffffff;color:#777777}"})
    rc, rep = _run(site)
    assert rc == 1 and rep["finding_codes"].get("E1") == 1
    assert "4.48:1" in rep["error_list"][0]["detail"]


def test_large_text_uses_3_floor(tmp_path):
    css = (".h{font-size:24px;background:#ffffff;color:#777777}"
           ".n{background:#ffffff;color:#777777}")
    site = _site(tmp_path, {"a.css": css})
    rc, rep = _run(site)
    codes = [f["code"] for f in rep["error_list"]]
    assert codes == ["E1"]  # only the non-large block errors
    adv = [f for f in rep["advisory_list"] if f["code"] == "A1"]
    assert len(adv) == 1 and "large-scale" in adv[0]["detail"]


def test_bold_18_66pt_counts_large(tmp_path):
    css = ".b{font-size:18.66px;font-weight:bold;background:#fff;color:#777777}"
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rc == 0 and rep["errors"] == 0


def test_e2_ui_border_below_31(tmp_path):
    css = ".u{background:#ffffff;border-color:#aaaaaa}"
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rc == 1 and rep["finding_codes"].get("E2") == 1


# ---------------------------------------------------- token-resolution laws

def test_e3_undefined_without_fallback_vs_fallback_ok(tmp_path):
    css = (":root{--bg:#000}"
           ".a{background:var(--bg);color:var(--nope)}"
           ".b{background:var(--bg);color:var(--nope2,#111111)}")
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rep["finding_codes"].get("E3") == 1        # only the bare var
    assert "undefined:--nope" in rep["error_list"][0]["detail"]
    assert rep["pairs_measured"] == 1   # .b fallback pair; .a color is IACVT


def test_var_depth_cap_unresolved_not_error(tmp_path):
    # 32 expansions in one value, then stop: never guess the remainder.
    chain = " ".join("var(--c)" for _ in range(40))
    css = f":root{{--c:#ffffff}}.d{{background:#000000;color:{chain}}}"
    site = _site(tmp_path, {"a.css": css})
    rc, rep = _run(site)
    assert rc == 0
    assert any(k.startswith("unresolved:var:") for k in rep["unresolved_reasons"])
    site2 = _site(tmp_path / "b2", {"a.css": css})
    rc2, rep2 = _run(site2, "--strict-unresolved")
    assert rc2 == 1 and any("--strict-unresolved" in e["detail"]
                            for e in rep2["error_list"])


def test_recursive_chain_resolves(tmp_path):
    n = 34
    chain = "".join(f"--t{i}:var(--t{i + 1});" for i in range(n)) + f"--t{n}:#ffffff"
    css = f":root{{{chain}}}.d{{background:#000000;color:var(--t0)}}"
    rc, rep = _run(_site(tmp_path / "r", {"a.css": css}))
    assert rc == 0 and rep["pairs_measured"] == 1

def test_e5_token_not_a_color(tmp_path):
    css = ":root{--pad:12px}.p{background:#ffffff;color:var(--pad)}"
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rc == 1 and rep["finding_codes"].get("E5") == 1


def test_no_malformed_hex_unresolved_anymore(tmp_path):
    css = ".x{background:#fff;color:#16a34a !important}"
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert "malformed-hex" not in rep["unresolved_reasons"]



def test_later_sheet_wins(tmp_path):
    pages = {
        "p1.html": '<link rel="stylesheet" href="a.css">'
                   '<link rel="stylesheet" href="b.css">',
        "p2.html": '<link rel="stylesheet" href="b.css">'
                   '<link rel="stylesheet" href="a.css">',
    }
    a = ":root{--c:#777777}.x{background:#ffffff;color:var(--c)}"
    b = ":root{--c:#111111}"
    site = _site(tmp_path, {"a.css": a, "b.css": b}, pages)
    rc, rep = _run(site)
    # p1: b defines --c last -> #111 passes; p2: a last -> #777 E1.
    assert rc == 1 and rep["finding_codes"].get("E1") == 1


def test_data_theme_scope_and_census(tmp_path):
    css = (":root{--c:#111111}"
           "[data-theme=dark]{--c:#333333}"
           ".x{background:#ffffff;color:var(--c)}")
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rc == 0 and "data-theme:dark" in rep["themes"]
    rc2, rep2 = _run(_site(tmp_path / "t2", {"a.css": css}), "--themes-only")
    # themes-only skips base-theme blocks; the scoped token block alone is clean
    assert rc2 == 0 and rep2["pages"] == 0


def test_a3_cross_theme_drift(tmp_path):
    css = (":root{--c:#111111}"
           ".card{background:#ffffff;color:var(--c)}"
           "@media (prefers-color-scheme: dark){:root{--c:#aaaaaa}"
           ".card{background:#ffffff;color:var(--c)}}")
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rc == 1 and rep["finding_codes"].get("A3") == 1
    assert rep["drift_pairs"] == 1


# ------------------------------------------------------------ transparency

def test_a2_translucent_pass_advises(tmp_path):
    css = ".t{background:#000000;color:rgba(255,255,255,0.55)}"
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rc == 0
    codes = sorted(f["code"] for f in rep["advisory_list"])
    assert codes == ["A1", "A2"] and rep["advisories"] == 2


def test_transparent_bg_never_guessed(tmp_path):
    css = ".w{background:transparent;color:#111111}"
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rc == 0 and rep["unresolved_reasons"].get("transparent") == 1


def test_gradient_background_unresolved(tmp_path):
    css = ".g{color:#ffffff;background:linear-gradient(90deg,#f00,#00f)}"
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rc == 0 and rep["unresolved_reasons"].get("gradient") == 1


def test_no_background_in_block_skipped(tmp_path):
    css = ".n{color:#111111}"
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rc == 0 and rep["unresolved_reasons"].get("no_background_in_block") == 1


# ---------------------------------------------------------------- harness

def test_dedup_across_pages(tmp_path):
    css = ".x{background:#ffffff;color:#777777}"
    pages = {f"p{i}.html": '<link rel="stylesheet" href="a.css">'
             for i in range(3)}
    rc, rep = _run(_site(tmp_path, {"a.css": css}, pages))
    assert rep["pages"] == 3
    assert rep["pairs_measured"] == 1 and rep["errors"] == 1


def test_same_prop_twice_in_block_measured_once(tmp_path):
    css = ".d{background:#ffffff;color:#777777;color:#777777}"
    rc, rep = _run(_site(tmp_path, {"a.css": css}))
    assert rep["pairs_measured"] == 1 and rep["errors"] == 1


def test_exclude_glob(tmp_path):
    css = ".x{background:#ffffff;color:#777777}"
    site = _site(tmp_path, {"a.css": css, "z.min.css": css})
    rc, rep = _run(site, "--exclude", "*.min.css")
    assert rep["sheets"] == 1 and rc == 1
    rc0, rep0 = _run(site, "--exclude", "*.min.css", "--exclude", "a.css")
    assert rep0["sheets"] == 0 and rc0 == 0


def test_sfw_fail_closed_no_reports(tmp_path):
    site = _site(tmp_path, {"a.css": ".x{color:#fff;background:#000}"})
    (site / "erotic.html").write_text("<html></html>", encoding="utf-8")
    md = site.parent / "r.md"
    js = site.parent / "r.json"
    rc = MOD.main(["--root", str(site), "--md-out", str(md), "--json-out", str(js)])
    assert rc == 3 and not md.exists() and not js.exists()


def test_rc2_bad_root(tmp_path):
    assert MOD.main(["--root", str(tmp_path / "nope")]) == 2


def test_determinism_and_md_render(tmp_path):
    css = ":root{--c:#777777}.x{background:#ffffff;color:var(--c)}"
    site = _site(tmp_path, {"a.css": css})
    a, b = site.parent / "a.json", site.parent / "b.json"
    ma = site.parent / "a.md"
    rc1 = MOD.main(["--root", str(site), "--json-out", str(a), "--md-out", str(ma)])
    rc2 = MOD.main(["--root", str(site), "--json-out", str(b)])
    assert rc1 == rc2 == 1
    assert a.read_bytes() == b.read_bytes()
    md = ma.read_text(encoding="utf-8")
    assert "## Finding codes" in md and "| `E1` | pair_below_aa |" in md
    assert rep_root_abs(str(site)) == json.loads(a.read_text())["root"]


def rep_root_abs(p: str) -> str:
    return str(Path(p).resolve())
