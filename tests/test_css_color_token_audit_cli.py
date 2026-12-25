"""Pins for scripts/css_color_token_audit_cli.py (Wave 119).

Five pins, each targeting a claim the CLI makes: the false-positive guards
(selector vs hex, `url(#frag)`, comments, script regions), the error/advisory
split (E1 raw hex vs A3 token spelling vs A1 var() fallback vs A5 inline
surface), the declaration splitter's parenthesis and at-rule handling, live
corpus determinism plus the SFW fail-closed contract, and the exit-code gate.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import css_color_token_audit_cli as cc  # noqa: E402

ROOT = SCRIPTS.parent


def _run(root: Path, tmp_path: Path, *extra: str) -> dict:
    """Run main() writing JSON + Markdown, and return rc plus the payload."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    jout = tmp_path / "p.json"
    mout = tmp_path / "p.md"
    rc = cc.main(["--root", str(root), "--quiet", "--json-out", str(jout),
                  "--md-out", str(mout), *extra])
    return {"rc": rc, "json": json.loads(jout.read_text()),
            "md": mout.read_text(), "md_bytes": mout.stat().st_size}


def _css(tmp_path: Path, name: str, body: str) -> Path:
    root = tmp_path / name
    (root / "site").mkdir(parents=True, exist_ok=True)
    (root / "site" / "x.css").write_text(body, encoding="utf-8")
    return root


def test_id_selector_url_fragment_and_comments_are_never_colors(tmp_path: Path):
    """The four false-positive sources produce ZERO findings, not zero noise."""
    root = _css(tmp_path, "fp", """
:root { --x: #f09; }                         /* sanctioned token home */
/* #fff and #f09 inside a comment */
#abc { color: #000000; }
[href="#frag"] { background: url(#gaussian-blur); }
.icon { mask-image: url("data:image/svg+xml,%3Csvg/%3E"); }
/* a multi-line
   comment still open here */
.bad { content: "#ff0000"; font-family: "Times New Roman"; }
""")
    out = _run(root, tmp_path / "fp")
    errs = out["json"]["errors"]
    # Exactly one real finding: the raw `#000000` in a rule body. The id
    # selector `#abc`, the `url(#gaussian-blur)` fragment, the string
    # `"#ff0000"`, and both comments (one of them multi-line) contributed
    # nothing — that is the false-positive contract.
    assert [(e["law"], e["detail"]) for e in errs] == [
        ("E1", "#000000 on `color` outside any custom property")]
    assert out["json"]["advisories"] == []
    assert out["rc"] == 1
    c = out["json"]["census"]
    assert c["hex_total"] == 2 and c["hex_outside_token"] == 1
    assert c["hex_inside_token"] == 1
    assert out["json"]["raw_hex_values"] == {"000000": 1}
    assert out["md_bytes"] > 0


def test_script_regions_and_style_blocks_in_markup_are_separated(tmp_path: Path):
    """A `<script>` JSON literal is skipped; a `<style>` body is judged."""
    root = tmp_path / "sep"
    (root / "site").mkdir(parents=True)
    (root / "site" / "p.html").write_text(
        "<html><head><style>"
        ".x { color: #abcdef; } /* inside a style block: judged */"
        "</style></head><body>"
        '<script>const cfg = {"tint": "#123456", "n": 1};</script>'
        '<p style="color:#abcdef">hi</p>'
        "</body></html>", encoding="utf-8")
    out = _run(root, tmp_path / "sep")
    c = out["json"]["census"]
    assert c["script_regions_skipped"] == 1
    assert c["style_blocks"] == 1
    assert c["inline_attrs"] == 1
    assert c["html_files"] == 1
    assert c["hex_outside_token"] == 2
    assert c["hex_total"] == 2
    # #123456 lives in script JSON and must never appear as a literal.
    assert "#123456" not in out["json"]["raw_hex_values"]
    assert {e["law"] for e in out["json"]["errors"]} == {"E1"}


def test_token_home_is_clean_inline_and_fallbacks_are_advisories(tmp_path: Path):
    """E1 raw hex / E2 broken hex; A1 fallback, A2 named, A3 spelling, A5 inline."""
    root = _css(tmp_path, "laws", """
:root { --brand: #ff0099; --shout: #ABCDEF; --fine: #f09; }
.a { color: var(--brand, #ffffff); }           /* A1 var() fallback */
.b { color: #ff0099; }                         /* E1 raw hex, duplicates token */
.c { color: #ffgg; }                           /* E2 invalid hex, dropped */
.d { background: crimson; }                    /* A2 named colour */
.e { grid-area: crimson; }                     /* not a colour prop: silent */
.f { box-shadow: 0 0 4px rgba(0, 0, 0, .5); }  /* A4 functional notation */
""")
    (root / "site" / "y.html").write_text(
        '<div style="color: #abcdef">x</div>'
        '<svg><stop offset="0" stop-color="rgba(0,0,0,.5)"/></svg>',
        encoding="utf-8")
    out = _run(root, tmp_path / "laws")
    by_law = out["json"]["errors_by_law"]
    adv = out["json"]["advisories_by_law"]
    # E1 x2 (rule body + inline style attribute), E2 x1 (the broken hex).
    assert by_law == {"E1": 2, "E2": 1}
    assert all(f["line"] >= 1 for f in out["json"]["errors"])
    assert adv["A1"] == 1 and adv["A2"] == 1 and adv["A4"] == 1
    # A5 x1 = the SVG presentation attribute. Hex in an inline style is E1, so
    # A5 deliberately excludes hex and the two laws never double-count.
    assert adv["A5"] == 1
    # A3 x2: `#ABCDEF` is uppercase, `#ff0099` is short-formable. `#f09` is
    # already canonical and stays silent.
    assert adv["A3"] == 2
    assert out["rc"] == 1
    # grid-area: crimson is layout, not a palette statement.
    assert all(f["property"] != "grid-area" for f in out["json"]["advisories"])
    # --strict-advisories flips the gate, never the payload shape.
    strict = _run(root, tmp_path / "laws", "--strict-advisories")
    assert strict["rc"] == 1 and strict["json"]["strict_advisories"] is True
    # A corpus with an advisory but no error passes normally and fails under
    # --strict-advisories: the flag flips the gate, never the payload.
    fallback = _css(tmp_path, "clean",
                    ":root { --ok: #f09; }\n.a{color:var(--ok, #fff)}\n")
    plain = _run(fallback, tmp_path / "clean")
    assert plain["rc"] == 0 and plain["json"]["advisories_by_law"] == {"A1": 1}
    assert _run(fallback, tmp_path / "clean",
                "--strict-advisories")["rc"] == 1


def test_declaration_splitter_and_hex_canonicalisation_units():
    """Unit pins on the two helpers every other law rests on."""
    css = (".a, #b { color: red; } "
           "@media (min-width: 900px) { .c { color: blue } }")
    segs = cc.split_declaration_segments(css)
    pvs = [cc.prop_and_value(s) for s, _ in segs]
    assert [pv[0] for pv in pvs if pv] == ["color", "color"]
    # The `#b` selector and the `@media` prelude yield no declaration.
    assert len(segs) == 2

    # Parenthesis interiors never split a segment.
    nested = cc.split_declaration_segments(".a { background: rgba(0, 0, 0, .5); }")
    assert len(nested) == 1
    assert cc.prop_and_value(nested[0][0])[0] == "background"

    # Canonical form (MDN hex-colour): 3/4/6/8 digits, case-insensitive,
    # single digits duplicated so `#f09` == `#ff0099`.
    assert cc.hex_validity("f09") and cc.hex_validity("FF0099AA")
    assert not cc.hex_validity("f0") and not cc.hex_validity("ff0099a")
    assert cc.canonical_defect("ABCDEF") == "uppercase"
    assert cc.canonical_defect("ff0099") == "short-formable"
    assert cc.canonical_defect("f09") is None
    assert cc.canonical_defect("9aa4b2") is None

    # A <style> body is judged at its real document offset: line numbers point
    # into the HTML file, not into the block.
    html = "<html>\n<head><style>\n.x { color: #abcdef; }\n</style></head>\n</html>"
    rep = cc.Report()
    cc.audit_html_doc(html, "doc.html", rep)
    assert [f.line for f in rep.findings] == [3]


def test_live_corpus_is_deterministic_and_sfw_fails_closed(tmp_path: Path):
    """The real tree audits deterministically; a banned token writes nothing."""
    first = _run(ROOT / "site", tmp_path / "a")
    second = _run(ROOT / "site", tmp_path / "b")
    assert first["rc"] in (0, 1)
    assert first["json"] == second["json"], "JSON payload must be stable"
    assert first["md"] == second["md"], "Markdown report must be stable"
    assert first["md_bytes"] == second["md_bytes"]
    assert first["json"]["schema"] == cc.SCHEMA
    c = first["json"]["census"]
    # Lower bounds, not exact sizes: the corpus grows with every case study
    # (PF-4 took it 24/89 -> 25/90), and this test is about determinism.
    assert c["css_files"] >= 24 and c["html_files"] >= 89, c
    assert c["declarations_judged"] > 1000
    assert (c["hex_inside_token"] + c["hex_in_var_fallback"]
            + c["hex_outside_token"]) == c["hex_total"]
    for f in first["json"]["errors"] + first["json"]["advisories"]:
        assert f["law"] in cc.LAWS and f["name"] == cc.LAWS[f["law"]]
        assert f["line"] >= 1 and f["source"] and f["property"]
    # Determinism at process level: byte-identical JSON across two runs.
    j1, j2 = tmp_path / "1.json", tmp_path / "2.json"
    for dest in (j1, j2):
        rc = subprocess.run(
            [sys.executable, str(SCRIPTS / "css_color_token_audit_cli.py"),
             "--root", str(ROOT / "site"), "--quiet", "--json-out", str(dest)],
            capture_output=True, text=True).returncode
        assert rc in (0, 1)
    assert j1.read_bytes() == j2.read_bytes()

    # SFW fail-closed: a banned token in a source path aborts before any write.
    bad = tmp_path / "sfw"
    (bad / "site").mkdir(parents=True)
    (bad / "site" / "nude.css").write_text(".a{color:#fff}", encoding="utf-8")
    jout, mout = tmp_path / "sfw.json", tmp_path / "sfw.md"
    assert cc.main(["--root", str(bad), "--quiet", "--json-out", str(jout),
                    "--md-out", str(mout)]) == 3
    assert not jout.exists() and not mout.exists()

    # Bad invocation is rc 2, never a crash.
    assert cc.main(["--root", str(tmp_path / "nope")]) == 2
    assert cc.main(["--root", str(ROOT / "site"), "--limit", "-1"]) == 2
    assert cc.main(["--root", str(ROOT / "site"), "--file", "zzz-no-match"]) == 2


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
