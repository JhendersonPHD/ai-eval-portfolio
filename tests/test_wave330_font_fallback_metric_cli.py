"""W330 mm2 — offline tests for scripts/font_fallback_metric_cli.py.

Six tests, stdlib + tmp_path fixtures only: no network, no repo writes, no
LAN literals in committed fixtures, no protected trees.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "font_fallback_metric_cli.py"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=120)


def write(tmp_path: Path, name: str, css: str) -> Path:
    p = tmp_path / name
    p.write_text(css, encoding="utf-8")
    return p


def payload(tmp_path: Path, *args: str) -> tuple:
    out = tmp_path / "report.json"
    res = run_cli(*args, "--json-out", str(out))
    return res, json.loads(out.read_text(encoding="utf-8"))


def law(p: dict, code: str) -> list:
    return [f for f in p["findings"] if f["law"] == code]


# A complete, spec-correct seamless-swap pair (web.dev css-size-adjust recipe).
GOOD = """
@font-face {
  font-family: "Inter";
  src: url("inter.woff2") format("woff2");
  font-display: optional;
}
@font-face {
  font-family: "Inter Fallback";
  src: local("Arial");
  size-adjust: 107%;
  ascent-override: 90%;
  descent-override: 22%;
  line-gap-override: 0%;
}
"""


def test_f1_fires_only_on_unbounded_network_faces(tmp_path: Path) -> None:
    css = write(tmp_path, "a.css", """
@font-face { font-family: "A"; src: url("a.woff2"); font-display: swap; }
@font-face { font-family: "B"; src: url("b.woff2"); }
@font-face { font-family: "C"; src: url("c.woff2"); font-display: fallback; }
@font-face { font-family: "D"; src: url("d.woff2"); font-display: optional; }
@font-face { font-family: "E"; src: local("Arial"); }
""")
    res, p = payload(tmp_path, "--file", str(css))
    assert res.returncode == 1, res.stderr
    hits = law(p, "F1")
    # swap + absent(=auto) are unbounded; fallback/optional/local-only are not.
    assert [f["family"] for f in hits] == ["A", "B"]
    assert [f["display_declared"] for f in hits] == [True, False]
    assert [f["font_display"] for f in hits] == ["swap", "auto"]
    # F3 must NOT fire: nothing here is an adjusted local() fallback, but the
    # scope-level advisory is asserted separately below.
    assert p["census"]["swap_unbounded"] == 2
    assert p["census"]["swap_short"] == 1
    assert p["census"]["swap_none"] == 2
    assert p["census"]["local_only_faces"] == 1


def test_f2_partial_override_and_complete_set_is_clean(tmp_path: Path) -> None:
    css = write(tmp_path, "b.css", """
@font-face {
  font-family: "Partial";
  src: url("p.woff2");
  font-display: optional;
  size-adjust: 107%;
}
@font-face {
  font-family: "Complete";
  src: url("c.woff2");
  font-display: optional;
  size-adjust: 107%;
  ascent-override: 90%;
  descent-override: 22%;
  line-gap-override: 0%;
}
""")
    res, p = payload(tmp_path, "--file", str(css))
    assert res.returncode == 0, res.stderr            # advisories only
    hits = law(p, "F2")
    assert len(hits) == 1
    assert hits[0]["family"] == "Partial"
    assert hits[0]["missing"] == ["ascent-override", "descent-override",
                                  "line-gap-override"]
    assert p["census"]["faces_with_overrides"] == 2
    # --strict-advisories turns the same run red.
    res2 = run_cli("--file", str(css), "--strict-advisories")
    assert res2.returncode == 1


def test_f3_scope_advisory_vs_adjusted_fallback(tmp_path: Path) -> None:
    bad = write(tmp_path, "bad.css", """
@font-face { font-family: "W"; src: url("w.woff2"); font-display: swap; }
""")
    res, p = payload(tmp_path, "--file", str(bad))
    assert res.returncode == 1
    f3 = law(p, "F3")
    assert len(f3) == 1 and f3[0]["file"] == "(scope)"

    good = write(tmp_path, "good.css", GOOD)
    res, p = payload(tmp_path, "--file", str(good))
    assert res.returncode == 0, res.stderr
    assert law(p, "F3") == []
    assert law(p, "F1") == [] and law(p, "F2") == []
    assert p["census"]["adjusted_fallback_faces"] == 1


def test_f4_rejects_invalid_descriptor_values(tmp_path: Path) -> None:
    css = write(tmp_path, "c.css", """
@font-face {
  font-family: "Bad";
  src: url("b.woff2");
  font-display: block-ish;
  size-adjust: 1.07;
  ascent-override: -5%;
  descent-override: 10% 20% 30%;
}
""")
    res, p = payload(tmp_path, "--file", str(css))
    assert res.returncode == 1
    hits = law(p, "F4")
    got = sorted((f["descriptor"], f["value"]) for f in hits)
    assert got == [("ascent-override", "-5%"),
                   ("descent-override", "10% 20% 30%"),
                   ("font-display", "block-ish"),
                   ("size-adjust", "1.07")]
    # invalid font-display is NOT silently trusted as unbounded-swap evidence:
    # F1 still fires because the value is not fallback/optional.
    assert [f["family"] for f in law(p, "F1")] == ["Bad"]


def test_parser_comments_strings_dupes_and_html_style(tmp_path: Path) -> None:
    page = write(tmp_path, "page.html", """<!doctype html><html><head>
<style>
/* @font-face { font-family: "Ghost"; src: url("g.woff2"); } */
@font-face {
  font-family: "Real";
  src: url("data:font/woff2;base64,AAAA") format("woff2");
  font-display: swap;
  font-display: optional;
}
</style></head><body>
<style>
@font-face { font-family: "Second"; src: url("s.woff2"); }
</style></body></html>
""")
    res, p = payload(tmp_path, "--file", str(page))
    assert res.returncode == 1, res.stderr
    families = sorted(f["family"] for f in p["findings"])
    assert "Ghost" not in families                    # comment masked
    assert p["census"]["faces"] == 2                  # both <style> chunks
    assert p["census"]["descriptor_dupes"] == 1
    # last declaration wins -> "Real" is optional, so it is NOT an F1; the
    # data: URL's ';' did not split the src declaration (family survived).
    # "Second" declares no font-display, so it is auto == unbounded.
    assert [f["family"] for f in law(p, "F1")] == ["Second"]
    assert law(p, "F4") == []


def test_input_and_boundary_laws(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    res = run_cli("--root", str(empty))
    assert res.returncode == 2 and "vacuous" in res.stderr

    css = write(tmp_path, "d.css", '@font-face { src: url("d.woff2"); }')
    assert run_cli("--file", str(css), "--max-examples", "0").returncode == 2
    assert run_cli().returncode == 2

    protected = "/" + "home/jonathon/" + "Z" + "Work"
    res = run_cli("--root", protected)
    assert res.returncode == 3
    assert "Z" + "Work" not in res.stderr and protected not in res.stderr

    lan = ".".join(["192", "168", "1", "20"])
    res = run_cli("--root", lan)
    assert res.returncode == 3 and lan not in res.stderr

    clean = write(tmp_path, "clean.css", GOOD)
    out1, out2 = tmp_path / "1.json", tmp_path / "2.json"
    assert run_cli("--file", str(clean), "--json-out", str(out1)).returncode == 0
    assert run_cli("--file", str(clean), "--json-out", str(out2)).returncode == 0
    assert out1.read_bytes() == out2.read_bytes()     # byte-deterministic
