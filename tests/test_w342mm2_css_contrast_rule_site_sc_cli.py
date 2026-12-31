"""W342 — tests for css_contrast_rule_site_sc_cli.py (rule-site SC routing).

Behaviour-first via importlib path-load (W340/341 convention): exact ratio
math, SC routing by painted property, per-theme var() resolution, alpha
compositing, determinism, and every rc gate. Fixtures live in tmp_path/src so
--json-out stays OUTSIDE the scanned root (the tool's own gate forbids it
inside). No LAN IPs, no secrets, no protected trees.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "css_contrast_rule_site_sc_cli.py"


def load_mod():
    spec = importlib.util.spec_from_file_location("w342mod", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = load_mod()


def stats0():
    return {k: 0 for k in ("skipped_keyword", "skipped_syntax",
                           "skipped_unknown", "missing_var",
                           "var_fallback_used", "gradient_bg", "image_bg")}


def run(args):
    return subprocess.run([sys.executable, str(SCRIPT)] + args,
                          capture_output=True, text=True)


def src(tmp_path: Path) -> Path:
    d = tmp_path / "src"
    d.mkdir(exist_ok=True)
    return d


def write_css(tmp_path: Path, body: str, name: str = "a.css"):
    (src(tmp_path) / name).write_text(body, encoding="utf-8")


def report(tmp_path, extra=()):
    r = run(["--root", str(src(tmp_path)), "--json-out",
             str(tmp_path / "o.json"), *extra])
    return r, json.loads((tmp_path / "o.json").read_text())


# ---- ratio math (relative luminance, WCAG 2.2) --------------------------

def test_black_on_white_is_21():
    s = stats0()
    assert round(M.ratio(M.parse_color("#000000", s),
                         M.parse_color("#ffffff", s)), 2) == 21.0


def test_767676_passes_45_on_white():
    s = stats0()
    r = M.ratio(M.parse_color("#767676", s), M.parse_color("#ffffff", s))
    assert 4.53 <= r <= 4.56  # 4.54: the classic AA boundary


def test_777_fails_45_on_white():
    s = stats0()
    r = M.ratio(M.parse_color("#777777", s), M.parse_color("#ffffff", s))
    assert 4.47 < r < 4.5  # 4.48 just misses AA


def test_named_and_hsl_parse():
    s = stats0()
    assert M.hexof(M.parse_color("red", s)) == "#ff0000"
    assert M.hexof(M.parse_color("hsl(0, 100%, 50%)", s)) == "#ff0000"
    assert M.hexof(M.parse_color("hsl(120, 100%, 50%)", s)) == "#00ff00"


# ---- SC routing: the whole point ----------------------------------------

def test_nontext_border_below_3_is_C2(tmp_path):
    write_css(tmp_path, ".b { border-color: #dddddd; background:#fff; }\n")
    _, rep = report(tmp_path, ("--max-examples", "50"))
    c2 = [f for f in rep["findings"] if f["law"] == "C2"]
    assert c2 and c2[0]["threshold"] == 3.0 and c2[0]["sc"] == "1.4.11"
    assert c2[0]["severity"] == "error"


def test_same_ratio_different_property_different_fate(tmp_path):
    # 4.48:1 pair: text FAILS AA (C1), border PASSES 1.4.11 (>=3). A
    # fixed-4.5 auditor convicts or misses one; routing is the law here.
    write_css(tmp_path,
              ".t { color:#777777; background:#ffffff; }\n"
              ".n { border-color:#777777; background:#ffffff; }\n")
    _, rep = report(tmp_path)
    laws = {f["property"]: f["law"] for f in rep["findings"]}
    assert laws.get("color") == "C1"
    assert "border-color" not in laws


def test_large_text_uses_3_bar(tmp_path):
    # #888 = 3.55:1: fails normal 4.5, passes large 3.0, misses AAA-large
    # (4.5) -> C3 advisory tagged large_text, never C1.
    write_css(tmp_path,
              ".big { color:#888888; background:#fff; font-size:26px; }\n")
    _, rep = report(tmp_path)
    assert all(f["law"] != "C1" for f in rep["findings"])
    assert any(f["law"] == "C3" and f["large_text"] for f in rep["findings"])


def test_bold_1866_is_large(tmp_path):
    # #616161 ~6.2:1; as 20px bold (=large) it clears every bar -> clean
    write_css(tmp_path,
              ".bd { color:#616161; background:#fff; font-size:20px;"
              " font-weight:700; }\n")
    _, rep = report(tmp_path)
    assert not any(f["law"] == "C1" for f in rep["findings"])


def test_aaa_advisory_band(tmp_path):
    write_css(tmp_path, ".m { color:#6a6a6a; background:#ffffff; }\n")
    _, rep = report(tmp_path)
    c3 = [f for f in rep["findings"] if f["law"] == "C3"]
    assert c3 and c3[0]["severity"] == "advisory"
    assert 4.5 <= c3[0]["ratio"] < 7.0  # passes AA, misses AAA


def test_alpha_wash_detail(tmp_path):
    # black @0.30 on white composites ~#b3b3b3 (2.11) vs opaque ~21
    write_css(tmp_path,
              ".w { color: rgba(0,0,0,0.30); background:#ffffff; }\n")
    _, rep = report(tmp_path)
    hit = [f for f in rep["findings"] if "washed" in f["detail"]]
    assert hit and hit[0]["fg_alpha"] == 0.3 and hit[0]["law"] == "C1"


# ---- var() + theme dimension --------------------------------------------

def test_var_resolves_across_themes(tmp_path):
    write_css(tmp_path,
              ":root{--ink:#111;--paper:#fff;}\n"
              "[data-theme=dark]{--ink:#eee;--paper:#111;}\n"
              "body{background:var(--paper);color:var(--ink);}\n")
    _, rep = report(tmp_path)
    assert "dark" in rep["themes"] and "default" in rep["themes"]
    assert rep["census"]["text_graded"] >= 2  # body graded per theme


def test_theme_flip_same_rule(tmp_path):
    # ONE rule: fails AA under :root, 21:1 clean under the attr theme.
    write_css(tmp_path,
              ":root{--fg:#777777;--bg:#ffffff;}\n"
              "[data-theme=ink]{--fg:#ffffff;--bg:#000000;}\n"
              "p{color:var(--fg);background:var(--bg);}\n")
    _, rep = report(tmp_path)
    per = {f["theme"]: f["law"] for f in rep["findings"]}
    assert per.get("default") == "C1"   # 4.48 on white fails AA
    assert "ink" not in per             # 21:1 clears AA and AAA
    assert rep["census"]["text_graded"] >= 2  # ink WAS graded, just clean


def test_missing_var_counted_not_guessed(tmp_path):
    write_css(tmp_path,
              ".g { color: var(--nope); background:#fff; }\n"
              ".ok { color:#000; background:#fff; }\n")  # keep non-vacuous
    _, rep = report(tmp_path)
    assert rep["census"]["missing_var"] >= 1
    assert not any(f["selector"] == ".g" for f in rep["findings"])


def test_var_fallback_used(tmp_path):
    write_css(tmp_path,
              ".f { color: var(--nothere, #000000); background:#fff; }\n")
    _, rep = report(tmp_path)
    assert rep["census"]["var_fallback_used"] >= 1


def test_gradient_bg_ungraded_counted(tmp_path):
    write_css(tmp_path,
              ".gr { background: linear-gradient(#fff,#eee); color:#333; }\n")
    _, rep = report(tmp_path)
    assert rep["census"]["gradient_bg"] >= 1


def test_media_prefers_color_scheme_theme(tmp_path):
    write_css(tmp_path,
              ":root{--ink:#111;--paper:#fff;}\n"
              "@media (prefers-color-scheme: dark){:root{--ink:#fff;"
              "--paper:#000;}}\nbody{background:var(--paper);"
              "color:var(--ink);}\n")
    _, rep = report(tmp_path)
    assert "media-dark" in rep["themes"]


def test_html_style_and_inline_scanned(tmp_path):
    (src(tmp_path) / "p.html").write_text(
        "<html><head><style>.s{color:#777;background:#fff;}</style></head>"
        '<body><div style="border-color:#dddddd;background:#ffffff;'
        'padding:2px">x</div></body></html>\n', encoding="utf-8")
    _, rep = report(tmp_path)
    props = {f["property"] for f in rep["findings"]}
    assert "color" in props
    sels = {f["selector"] for f in rep["findings"]}
    assert "[inline]" in sels and ".s" in sels


# ---- rc gates -----------------------------------------------------------

def test_rc2_no_args():
    assert run([]).returncode == 2


def test_rc2_vacuous_zero_gradable(tmp_path):
    write_css(tmp_path, ".x { text-decoration: underline; }\n")
    r = run(["--root", str(src(tmp_path))])
    assert r.returncode == 2 and "zero gradable" in r.stderr


def test_rc2_output_inside_root(tmp_path):
    write_css(tmp_path, ".b{color:#000;background:#fff;}\n")
    r = run(["--root", str(src(tmp_path)), "--md-out",
             str(src(tmp_path) / "o.md")])
    assert r.returncode == 2


def test_rc2_bad_extension(tmp_path):
    p = tmp_path / "a.json"
    p.write_text("{}", encoding="utf-8")
    assert run(["--file", str(p)]).returncode == 2


def test_rc3_protected_tree():
    r = run(["--root", "/home/jonathon/ZWork"])
    assert r.returncode == 3
    assert "ZWork" not in r.stderr  # value not echoed


def test_rc3_lan_address(tmp_path):
    r = run(["--root", str(src(tmp_path)), "--file",
             "http://192.168.1.5/x.css"])
    assert r.returncode == 3
    assert "192.168" not in r.stderr


def test_rc1_on_error_rc0_when_clean(tmp_path):
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "b.css").write_text(".b{color:#777;background:#fff;}\n")
    good = tmp_path / "good"
    good.mkdir()
    (good / "g.css").write_text(".o{color:#000;background:#fff;}\n")
    assert run(["--root", str(bad)]).returncode == 1
    assert run(["--root", str(good)]).returncode == 0


def test_strict_advisories_flip(tmp_path):
    write_css(tmp_path, ".m{color:#6a6a6a;background:#fff;}\n")
    assert run(["--root", str(src(tmp_path))]).returncode == 0
    assert run(["--root", str(src(tmp_path)), "--strict-advisories"]
               ).returncode == 1


# ---- determinism --------------------------------------------------------

def test_output_deterministic_bytes(tmp_path):
    write_css(tmp_path,
              ":root{--i:#111;}\n.b{color:var(--i);background:#fff;}\n"
              ".c{border-color:#eee;background:#fff;}\n")
    for tag in ("1", "2"):
        run(["--root", str(src(tmp_path)),
             "--json-out", str(tmp_path / f"j{tag}.json"),
             "--md-out", str(tmp_path / f"m{tag}.md")])
    assert (tmp_path / "j1.json").read_bytes() == \
        (tmp_path / "j2.json").read_bytes()
    assert (tmp_path / "m1.md").read_text() == \
        (tmp_path / "m2.md").read_text()
