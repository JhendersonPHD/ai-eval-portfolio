"""W322: css_dark_mode_token_parity_cli.py — static CSS token theme-parity.

5 offline subprocess tests on tiny tmp_path fixtures. No network, no LAN IPs.
"""
import json
import subprocess
import sys
from pathlib import Path

CLI = (Path(__file__).resolve().parents[1] / "scripts"
       / "css_dark_mode_token_parity_cli.py")


def run(*extra):
    return subprocess.run([sys.executable, str(CLI), *extra],
                          capture_output=True, text=True, timeout=60)


def payload(*extra):
    r = run(*extra)
    assert r.returncode in (0, 1), r.stderr
    return r, json.loads(r.stdout)


def by_code(p, code):
    return [f for f in p["findings"] if f["code"] == code]


def write(tmp_path, name, text):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_t1_missing_color_override_and_exemptions(tmp_path):
    # dark theme overrides --bg only; --ink (color) is forgotten -> T1;
    # --gap (non-color) intentionally shared; --accent uses light-dark().
    css = write(tmp_path, "a.css", """
:root { --bg: #ffffff; --ink: #111111; --gap: 8px;
        --accent: light-dark(red, blue); }
@media (prefers-color-scheme: dark) {
  :root { --bg: #05070d; }
}
""")
    r, p = payload("--file", str(css), "--json")
    assert r.returncode == 1
    t1 = by_code(p, "T1")
    assert [f["token"] for f in t1] == ["--ink"]
    assert t1[0]["severity"] == "error"
    assert by_code(p, "A1") == []
    assert p["census"]["lightdark_tokens"] == 1
    assert p["census"]["noncolor_missing"] == 1
    assert p["census"]["files_with_media_pcs"] == 1


def test_t2_t3_fallback_and_crossfile(tmp_path):
    # T2: var(--missing) nowhere in corpus, no fallback. fallback_ok: has
    # fallback. cross_file_defined: --z lives only in the other file.
    # T3: --glow theme-only (no file defines it at base) consumed in a base
    # rule without a fallback.
    write(tmp_path, "x.css", """
:root { --a: #fff; }
.box { color: var(--missing); }
.y { color: var(--a, #eee); }
.g { box-shadow: 0 0 4px var(--z); }
.f { color: var(--lonely, #eee); }
.k { border-color: var(--glow); }
""")
    write(tmp_path, "z.css", """
[data-theme="dark"] { --glow: #00ff00; }
:root { --z: #123456; }
""")
    r, p = payload("--root", str(tmp_path), "--json")
    assert r.returncode == 1
    t2 = by_code(p, "T2")
    assert [f["token"] for f in t2] == ["--missing"]
    assert p["census"]["cross_file_defined"] == 1
    assert p["census"]["fallback_ok"] == 1
    t3 = by_code(p, "T3")
    assert [f["token"] for f in t3] == ["--glow"]
    assert t3[0]["severity"] == "advisory"
    assert p["summary"]["advisories"] == 1


def test_a1_verbatim_dead_weight_and_shared_scope(tmp_path):
    # ':root, [data-theme=dark]' shared rule: neither A1 nor T1.
    # [data-theme=dark]{--tint:#eee} repeats base verbatim -> A1 only.
    css = write(tmp_path, "s.css", """
:root { --bg: #ffffff; --tint: #eeeeee; }
:root, [data-theme="dark"] { --shared: #123123; }
[data-theme="dark"] { --bg: #000000; --tint: #eeeeee; }
""")
    r, p = payload("--file", str(css), "--json")
    assert r.returncode == 0            # advisory-only without --strict
    assert by_code(p, "T1") == []          # --bg overridden; shared exempt
    a1 = by_code(p, "A1")
    assert [f["token"] for f in a1] == ["--tint"]
    assert p["census"]["files_with_dark_scope"] == 1


def test_knobs_vacuous_and_protected_guard(tmp_path):
    r = run("--file", str(tmp_path / "nope.css"), "--json")
    assert r.returncode == 2                       # not a file
    css = write(tmp_path, "plain.css", ".x { color: red; }\n")
    r = run("--file", str(css), "--json")
    assert r.returncode == 2                       # zero custom props
    r = run("--root", str(tmp_path), "--max-examples", "-1")
    assert r.returncode == 2                       # bad knob
    r = run("--file", "/home/jonathon/ZWork/PLAN.md", "--json")
    assert r.returncode == 3                       # protected tree


def test_html_style_blocks_and_absolute_lines(tmp_path):
    # token defs inside <style> get ABSOLUTE file lines; --no-html makes the
    # run vacuous (rc 2).
    html = write(tmp_path, "d.html", """<!doctype html>
<html><head><style>
:root { --bg: #ffffff; --ink: #222; }
@media (prefers-color-scheme: dark) { :root { --bg: #000; } }
</style></head><body><p style="color:#333">hi</p></body></html>
""")
    r, p = payload("--file", str(html), "--json")
    assert r.returncode == 1
    t1 = by_code(p, "T1")
    assert [f["token"] for f in t1] == ["--ink"]
    assert t1[0]["line"] == 3                       # absolute, not block-rel
    r2 = run("--file", str(html), "--json", "--no-html")
    assert r2.returncode == 2
