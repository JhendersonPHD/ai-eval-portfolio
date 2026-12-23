#!/usr/bin/env python3
"""Wave-80 pins for tools/palette_contrast_repair_svg.py.

Targeted unit tests for the laws stated in the module docstring: WCAG 2.2 math
parity with the sibling matrix tool, symmetry, anchors, unrounded thresholds,
PROVEN repair hexes (never a fabricated suggestion), UNREACHABLE honesty,
direct labels on every one of the N*N cells, panel self-contrast, SVG
accessibility surface, zero external references, determinism, rc law.
Stdlib only; no network; tiny tmp_path fixtures only.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "palette_contrast_repair_svg.py"
SIBLING = ROOT / "tools" / "theme_contrast_matrix_svg.py"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


pcr = _load("palette_contrast_repair_svg", TOOL)
tcm = _load("theme_contrast_matrix_svg_sibling", SIBLING)

BLACK, WHITE = (0, 0, 0), (255, 255, 255)
PALETTE = {"bg": "#0d1b2a", "panel": "#16283c", "fg": "#e6edf3",
           "muted": "#8fa3b8", "link": "#6cb6ff", "accent": "#ff9e00",
           "success": "#7ee787", "danger": "#f07178", "info": "#3ddad7"}


def doc(**extra):
    d = {"title": "pin palette", "colors": [{"name": k, "hex": v}
                                           for k, v in PALETTE.items()]}
    d.update(extra)
    return d


def run(tmp_path, payload, name="p.json", argv=None):
    src = tmp_path / name
    src.write_text(json.dumps(payload), encoding="utf-8")
    svg, js = tmp_path / "out.svg", tmp_path / "out.json"
    args = [sys.executable, str(TOOL), "--input", str(src),
            "--out-svg", str(svg), "--out-json", str(js)] + (argv or [])
    proc = subprocess.run(args, capture_output=True, text=True, timeout=90)
    data = json.loads(js.read_text(encoding="utf-8")) if js.exists() else None
    text = svg.read_text(encoding="utf-8") if svg.exists() else ""
    return proc, data, text


# --------------------------------------------------------------------- math --
def test_math_parity_with_sibling_matrix_tool():
    """Both tools must agree to 1e-9 on every ordered pair (no drift)."""
    for a in PALETTE.values():
        for b in PALETTE.values():
            ra = pcr.contrast_ratio(pcr.parse_hex(a), pcr.parse_hex(b))
            rb = tcm.contrast_ratio(tcm.parse_hex(a), tcm.parse_hex(b))
            assert abs(ra - rb) < 1e-9, (a, b, ra, rb)
            assert pcr.badge(ra) == tcm.badge_for(rb)


def test_symmetry_law():
    for a in PALETTE.values():
        for b in PALETTE.values():
            assert pcr.contrast_ratio(pcr.parse_hex(a), pcr.parse_hex(b)) == \
                pcr.contrast_ratio(pcr.parse_hex(b), pcr.parse_hex(a))


def test_anchor_values():
    """#000 vs #fff == 21:1 (AAA); a colour on itself == 1:1 (NONE)."""
    assert abs(pcr.contrast_ratio(BLACK, WHITE) - 21.0) < 1e-9
    assert pcr.badge(pcr.contrast_ratio(BLACK, WHITE)) == "AAA"
    for h in PALETTE.values():
        rgb = pcr.parse_hex(h)
        assert abs(pcr.contrast_ratio(rgb, rgb) - 1.0) < 1e-12
        assert pcr.badge(pcr.contrast_ratio(rgb, rgb)) == "NONE"


def test_known_reference_ratios():
    """WebAIM reference pairs: #767676 passes 4.5 on white, #777777 fails."""
    assert pcr.contrast_ratio(pcr.parse_hex("#767676"), WHITE) >= 4.5
    assert pcr.contrast_ratio(pcr.parse_hex("#777777"), WHITE) < 4.5
    assert abs(pcr.contrast_ratio(pcr.parse_hex("#595959"), WHITE) - 7.0) < 0.02


def test_linear_roundtrip_and_luminance_bounds():
    for rgb in [(0, 0, 0), (10, 20, 30), (128, 128, 128), (255, 255, 255)]:
        assert pcr.delinearize(pcr.linear_channels(rgb)[0]) <= 255
    assert pcr.relative_luminance(BLACK) == 0.0
    assert abs(pcr.relative_luminance(WHITE) - 1.0) < 1e-9


def test_unrounded_threshold_law():
    assert pcr.badge(4.4999) == "LARGE-AA"
    assert pcr.badge(4.5) == "AA"
    assert pcr.badge(6.9999) == "AA"
    assert pcr.badge(7.0) == "AAA"
    assert pcr.badge(2.9999) == "NONE"


# ------------------------------------------------------------------- repair --
def test_repair_is_never_a_lie():
    """Every emitted hex must RE-MEASURE >= its target on the canvas."""
    bg = pcr.parse_hex(PALETTE["bg"])
    for h in PALETTE.values():
        for target in (pcr.AA_NORMAL, pcr.AAA_NORMAL):
            out = pcr.repair_hex(pcr.parse_hex(h), bg, target)
            if out is None:
                continue
            rgb = pcr.parse_hex(out[0])
            assert pcr.contrast_ratio(rgb, bg) >= target, (h, target, out)


def test_repair_is_minimum_not_extreme():
    """A failing colour moves; a passing colour is returned untouched."""
    bg = pcr.parse_hex(PALETTE["bg"])
    ok = pcr.repair_hex(pcr.parse_hex(PALETTE["fg"]), bg, pcr.AA_NORMAL)
    assert ok[0] == PALETTE["fg"]
    bad = pcr.repair_hex(pcr.parse_hex(PALETTE["panel"]), bg, pcr.AA_NORMAL)
    assert bad[0] != PALETTE["panel"]
    assert pcr.relative_luminance(pcr.parse_hex(bad[0])) > \
        pcr.relative_luminance(pcr.parse_hex(PALETTE["panel"]))


def test_repair_darkening_preserves_hue():
    """Darkening scales linear channels: channel ratios must survive."""
    fg, bg = pcr.parse_hex("#f07178"), pcr.parse_hex("#e6edf3")
    out = pcr.repair_hex(fg, bg, pcr.AA_NORMAL)
    assert out is not None
    src, dst = pcr.linear_channels(fg), pcr.linear_channels(pcr.parse_hex(out[0]))
    scale = dst[0] / src[0]
    for i in range(3):
        assert abs(dst[i] / src[i] - scale) < 0.06, (src, dst)


def test_unreachable_is_reported_not_fabricated():
    """Target beyond the physical range -> None, never a hex."""
    assert pcr.repair_hex(BLACK, WHITE, 22.0) is None
    assert pcr.repair_hex(BLACK, BLACK, 21.0) is None
    # an already-passing colour is returned untouched, never "repaired"
    assert pcr.repair_hex(BLACK, WHITE, 0.5)[0] == "#000000"
    assert pcr.repair_hex(WHITE, WHITE, 21.0) is None


# ------------------------------------------------------------------- matrix --
def test_full_matrix_cells_and_direct_labels(tmp_path):
    proc, data, svg = run(tmp_path, doc())
    assert proc.returncode == 0, proc.stdout + proc.stderr
    n = len(PALETTE)
    assert data["counts"]["cells"] == n * n
    assert data["canvas"] == "bg"
    for row in PALETTE:
        for col in PALETTE:
            assert f"{row} on {col}:" in svg          # per-cell tooltip
    # every cell prints its ratio text (diagonal is 1.00)
    assert svg.count(">1.00<") + svg.count(">1.00*<") == n
    assert "AAA" in svg and "NONE" in svg


def test_unreadable_label_is_marked_not_hidden(tmp_path):
    """fg < 3:1 on its own cell: panel ink + '*' suffix, ratio still printed."""
    payload = doc(colors=[{"name": "bg", "hex": "#0d1b2a"},
                          {"name": "panel", "hex": "#16283c"}])
    _, _, svg = run(tmp_path, payload, name="two.json")
    assert "*" in svg
    assert "1.16" in svg


def test_badge_counts_and_matrix_agree(tmp_path):
    _, data, _ = run(tmp_path, doc())
    c = data["counts"]
    assert c["badge_AAA"] + c["badge_AA"] + c["badge_LARGE"] + c["badge_NONE"] == c["cells"]
    assert c["pass"] + c["repaired"] + c["unreachable"] == c["repairs"]
    assert c["repairs"] == len(PALETTE) - 1           # canvas excludes itself


def test_repair_table_lists_every_non_canvas_colour(tmp_path):
    _, data, svg = run(tmp_path, doc())
    for rec in data["repairs"]:
        assert rec["name"] in svg
        assert rec["aa_hex"] in svg
        assert rec["verdict"] in ("pass", "repaired", "UNREACHABLE")


# ----------------------------------------------------------------- failures --
def test_violations_are_fail_closed(tmp_path):
    bad = {"title": "bad", "colors": [
        {"name": "ok", "hex": "#0d1b2a"},
        {"name": "rgba", "hex": "#0d1b2a80"},
        {"name": "name", "hex": "red"},
        {"name": "ok", "hex": "#ffffff"},
        {"name": "BAD NAME", "hex": "#123456"},
    ]}
    proc, data, svg = run(tmp_path, bad, name="bad.json")
    kinds = {v["kind"] for v in data["violations"]}
    assert {"bad-hex", "duplicate-name", "bad-name"} <= kinds, data["violations"]
    assert proc.returncode == 2
    assert svg == "" or "role=\"img\"" in svg          # nothing partial lied about


def test_rejects_too_many_and_too_few(tmp_path):
    many = {"colors": [{"name": "c%d" % i, "hex": "#%06x" % (i * 977 % 0xffffff)}
                       for i in range(13)]}
    proc, data, _ = run(tmp_path, many, name="many.json")
    assert any(v["kind"] == "cap" for v in data["violations"])
    assert proc.returncode == 2
    one = {"colors": [{"name": "solo", "hex": "#000000"}]}
    proc, data, _ = run(tmp_path, one, name="one.json")
    assert any(v["kind"] == "cap" for v in data["violations"])


def test_bad_canvas_and_bad_json(tmp_path):
    proc, data, _ = run(tmp_path, doc(canvas="nope"), name="c.json")
    assert any(v["kind"] == "bad-canvas" for v in data["violations"])
    src = tmp_path / "broken.json"
    src.write_text("{not json", encoding="utf-8")
    p2 = subprocess.run([sys.executable, str(TOOL), "--input", str(src),
                         "--out-svg", str(tmp_path / "x.svg")],
                        capture_output=True, text=True, timeout=60)
    assert p2.returncode == 1
    p3 = subprocess.run([sys.executable, str(TOOL), "--input",
                         str(tmp_path / "missing.json"),
                         "--out-svg", str(tmp_path / "y.svg")],
                        capture_output=True, text=True, timeout=60)
    assert p3.returncode == 1


def test_canvas_override_changes_the_verdicts(tmp_path):
    _, light, _ = run(tmp_path, doc(canvas="fg"), name="light.json")
    assert light["canvas"] == "fg"
    # on a light canvas the dark bg must now be the repaired one
    bg = next(r for r in light["repairs"] if r["name"] == "bg")
    assert bg["verdict"] in ("pass", "repaired")
    assert pcr.contrast_ratio(pcr.parse_hex(bg["aa_hex"]),
                              pcr.parse_hex("#e6edf3")) >= pcr.AA_NORMAL


# ------------------------------------------------------------- svg surface --
def test_accessibility_surface(tmp_path):
    _, _, svg = run(tmp_path, doc())
    assert 'role="img"' in svg
    assert "<title>" in svg and "<desc>" in svg
    assert "aria-label=" in svg
    # every matrix cell carries a tooltip title ("<g> on <col>: r:1 = badge")
    assert svg.count(":1 = ") == len(PALETTE) * len(PALETTE)
    for word in ("AAA", "AA", "LARGE-AA", "NONE", "text \\ bg"):
        assert word in svg
    assert "rows = text colour" in svg                   # explains the axes


def test_zero_external_references(tmp_path):
    """Only the mandatory xmlns namespace URI may contain http (sibling law)."""
    _, data, svg = run(tmp_path, doc())
    stripped = svg.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert "http://" not in stripped and "https://" not in stripped
    assert "www." not in stripped
    assert "http://" not in json.dumps(data) and "https://" not in json.dumps(data)


def test_self_contrast_law(tmp_path):
    _, data, _ = run(tmp_path, doc())
    assert data["panel_self_contrast"] >= pcr.AA_NORMAL


def test_determinism_and_no_wallclock(tmp_path):
    p1, d1, s1 = run(tmp_path, doc(), name="d1.json")
    p2, d2, s2 = run(tmp_path, doc(), name="d2.json")
    src = json.dumps(doc(), sort_keys=True)
    a = run(tmp_path, json.loads(src), name="a.json")
    b = run(tmp_path, json.loads(src), name="b.json")
    assert a[2] == b[2]                                   # byte-identical SVG
    assert a[1]["source_sha256"] == b[1]["source_sha256"]
    for blob in (s1, json.dumps(d1)):
        assert "2026-" not in blob and "timestamp" not in blob.lower()


def test_title_and_canvas_cli_overrides(tmp_path):
    proc, data, svg = run(tmp_path, doc(), argv=["--title", "Override & <Tag>",
                                                "--canvas", "panel"])
    assert proc.returncode in (0, 2)
    assert data["title"] == "Override & <Tag>"
    assert "Override &amp; &lt;Tag&gt;" in svg             # escaped, not raw
    assert data["canvas"] == "panel"


def test_short_hex_is_normalised(tmp_path):
    payload = {"colors": [{"name": "bg", "hex": "#012"},
                          {"name": "fg", "hex": "#F80"}]}
    _, data, _ = run(tmp_path, payload, name="short.json")
    assert data["colors"][0]["hex"] == "#001122"
    assert data["colors"][1]["hex"] == "#ff8800"


def test_repo_example_ships_and_dogfoods(tmp_path):
    """The committed example must run and stay self-consistent."""
    ex = ROOT / "tools" / "palette_contrast_repair_example.json"
    assert ex.exists()
    payload = json.loads(ex.read_text(encoding="utf-8"))
    src = tmp_path / "ex.json"
    src.write_text(json.dumps(payload), encoding="utf-8")
    svg, js = tmp_path / "ex.svg", tmp_path / "ex.json"
    proc = subprocess.run([sys.executable, str(TOOL), "--input", str(src),
                           "--out-svg", str(svg), "--out-json", str(js)],
                          capture_output=True, text=True, timeout=90)
    data = json.loads(js.read_text(encoding="utf-8"))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    for rec in data["repairs"]:
        if rec["verdict"] == "repaired":
            assert pcr.contrast_ratio(pcr.parse_hex(rec["aa_hex"]),
                                       pcr.parse_hex(data["canvas_hex"])) >= 4.5
