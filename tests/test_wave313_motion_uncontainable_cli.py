"""Wave 313 — motion_uncontainable_cli tests (motion a reduce query can't reach).

Pins the three motion classes the incumbent CSS auditors are blind to, with the
boundary that separates a real finding from a count: SMIL mitigation tiers
(static_export / script_gated / begin_control -> census; none / css_only ->
error) and finite-or-non-motion never convicting; E2 firing only for an
infinite loop whose @keyframes move geometry (trivial rotate(0)/opacity-only
loops counted, not convicted), with @keyframes recovered from inside @media and
the run-wide cross-file gate suppressing E2 once any file carries a reduce
query; A1/A2 advisories that move rc only under --strict-advisories; rc 0/1/2/3
with the protected tree refused WITHOUT echoing the path; --json-out shape,
byte determinism, and the SMIL-vs-inline classification the table reports.
tmp_path fixtures only, fully offline, no network.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))

TOOL = REPO / "scripts" / "motion_uncontainable_cli.py"


def run(args, stdin=None):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          input=stdin, capture_output=True, text=True)


def rows(out):
    """(law, mitigation, severity) triples from the rendered findings table."""
    got = []
    in_tbl = False
    for line in out.splitlines():
        if line.startswith("| law | file:line"):
            in_tbl = True
            continue
        if in_tbl:
            if not line.startswith("|"):
                break
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 5 and cells[0].startswith("`"):
                got.append((cells[0].strip("`"), cells[3].strip("`"), cells[4]))
    return got


# ------------------------------------------------------------------ SMIL E1

def test_smil_mitigation_tiers_and_finite_pass(tmp_path):
    # line-by-line: defs template, live unmitigated, scale/colour that does not
    # move pixels, begin="indefinite" wait-for-event, matchMedia+pause gate.
    doc = tmp_path / "smil.svg"
    doc.write_text(
        "<svg xmlns='http://www.w3.org/2000/svg'>\n"
        "<defs><animateTransform attributeName='transform' type='rotate' "
        "values='0;360' dur='2s' repeatCount='indefinite'/></defs>\n"          # static_export
        "<rect><animate attributeName='x' from='0' to='40' dur='1s' "
        "repeatCount='indefinite'/></rect>\n"                                   # none -> error
        "<rect><animate attributeName='fill' from='#fff' to='#000' dur='1s' "
        "repeatCount='indefinite'/></rect>\n"                                   # paint, not motion
        "<rect><animate attributeName='y' from='0' to='9' dur='1s' "
        "begin='click' repeatCount='50'/></rect>\n"                            # finite -> census
        "<animateMotion path='M0 0 L10 10' dur='2s' begin='indefinite' "
        "repeatCount='indefinite'/>\n"                                          # begin_control
        "</svg>\n", encoding="utf-8")
    r = run([str(doc), "--report-clean"])
    assert r.returncode == 1, r.stderr
    got = rows(r.stdout)
    laws = [(law, mit) for law, mit, sev in got if law == "E1"]
    # only the unmitigated 'none' row is an error; the rest are census/demoted
    errors = [sev for law, mit, sev in got if law == "E1" and sev == "error"]
    assert errors == ["error"]
    assert ("E1", "static_export") in laws
    assert ("E1", "begin_control") in laws
    assert ("E1", "none") in laws
    assert "SMIL elements: 5" in r.stdout              # five animation tags counted
    assert "motion 4" in r.stdout                      # animate fill is paint, not motion
    assert "finite/one-shot 1" in r.stdout           # repeatCount=50 not endless

    import motion_uncontainable_cli as m
    assert m.smil_is_motion("animate", {"attributename": "fill"})[0] is False
    assert m.smil_is_motion("animate", {"attributename": "x"})[0] is True
    assert m.indefinite({"repeatcount": "50"}, 100.0)[0] is False
    assert m.indefinite({"repeatcount": "1000"}, 100.0)[0] is True   # endless sentinel


# ---------------------------------------------------------- CSS E2 + gate

def test_e2_infinite_nontrivial_and_trivial_counting(tmp_path):
    # spin: geometry moves -> E2 (no reduce gate anywhere). flash: colour only
    # -> counted trivial_infinite, never convicted.
    sheet = tmp_path / "a.css"
    sheet.write_text(
        "@keyframes spin { from { transform: rotate(0deg); } "
        "to { transform: rotate(360deg); } }\n"
        "@keyframes flash { from { opacity: 1; } to { opacity: .4; } }\n"
        ".spinner { animation: spin 1s linear infinite; }\n"
        ".pulse { animation-iteration-count: infinite; animation-name: flash; }\n",
        encoding="utf-8")
    r = run([str(sheet)])
    assert r.returncode == 1, r.stderr
    got = rows(r.stdout)
    assert [law for law, _mit, sev in got if sev == "error"] == ["E2"]
    assert "trivial infinite loops counted not convicted: 1" in r.stdout
    assert ".spinner" in r.stdout and ".pulse" not in r.stdout

    # a trivial transform loop moves nothing -> not convicted
    still = tmp_path / "b.css"
    still.write_text(
        "@keyframes noop { from { transform: translate(0,0); } "
        "to { transform: translate(0,0); } }\n"
        ".x { animation: noop 2s infinite; }\n", encoding="utf-8")
    r2 = run([str(still)])
    assert r2.returncode == 0, r2.stdout
    assert "counted not convicted: 1" in r2.stdout


def test_e2_keyframes_in_media_and_run_wide_gate(tmp_path):
    # @keyframes nested in @media must still resolve; the gate can live in a
    # DIFFERENT file in the same run and suppress E2 (disclosed as cross-file).
    sheet = tmp_path / "site.css"
    sheet.write_text(
        "@media (min-width: 600px) {\n"
        "  @keyframes slide { 0% { left: 0; } 100% { left: 40px; } }\n"
        "}\n"
        ".marquee { animation: slide 4s linear infinite; }\n", encoding="utf-8")
    lone = tmp_path / "lone.css"
    lone.write_text(
        "@keyframes s { to { transform: translateX(30px); } }\n"
        ".m { animation: s 2s infinite; }\n", encoding="utf-8")
    rescue = tmp_path / "reduce.css"
    rescue.write_text(
        "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }\n",
        encoding="utf-8")

    # sheet alone: nested @keyframes found -> E2 fires
    a = run([str(sheet)])
    assert a.returncode == 1
    assert any(law == "E2" for law, _m, sev in rows(a.stdout) if sev == "error")

    # run-wide: with the rescue sheet present, every E2 is suppressed
    b = run([str(sheet), str(rescue)])
    assert b.returncode == 0, b.stdout
    assert "files carrying a reduce gate: 1" in b.stdout

    import motion_uncontainable_cli as m
    preludes = [p for p, _d, _o, _a in m.walk_blocks(sheet.read_text(encoding="utf-8"))]
    assert any("keyframes slide" in p for p in preludes)      # nested in @media, still seen
    assert m.in_reduce(["@media (prefers-reduced-motion: reduce)"]) is True
    assert m.dead_query(["@media (prefers-reduced-motion: on)"]) is True
    assert m.dead_query(["@media (prefers-reduced-motion: reduce)"]) is False


# ------------------------------------------------------- A1 / A2 advisories

def test_inline_and_script_motion_are_advisories(tmp_path):
    page = tmp_path / "p.html"
    page.write_text(
        "<!doctype html><html><head><style>"
        "@keyframes spin { to { transform: rotate(360deg); } }"
        "@media (prefers-reduced-motion: reduce) { .g { animation: none; } }"
        "</style></head><body>"
        "<div style='animation: spin 3s infinite'></div>"
        "<script>el.animate([{opacity:0},{opacity:1}], {duration:300});</script>"
        "</body></html>\n", encoding="utf-8")

    # errors only from the SMIL/E2 axis: here none, so rc 0 without --strict
    r = run([str(page)])
    assert r.returncode == 0, r.stdout
    got = rows(r.stdout)
    assert ("A1", "—", "advisory") in got
    assert any(law == "A2" for law, _m, sev in got)

    strict = run([str(page), "--strict-advisories"])
    assert strict.returncode == 1
    # suppression flags remove the advisory rows
    assert "A1" not in dict((l, 1) for l, _m, s in rows(
        run([str(page), "--ignore-inline-style"]).stdout) if s == "advisory")
    r2 = run([str(page), "--ignore-script"])
    assert not any(law == "A2" for law, _m, sev in rows(r2.stdout))

    # gated script (matchMedia present) -> no A2
    gated = tmp_path / "g.html"
    gated.write_text(
        "<html><body><script>if (!matchMedia('(prefers-reduced-motion: reduce)')"
        ".matches) el.animate([{x:0},{x:1}]);</script></body></html>",
        encoding="utf-8")
    assert "A2" not in [law for law, _m, s in rows(run([str(gated)]).stdout)]

    # standalone .js asset: the loop lives outside any <script> tag, so an
    # HTML-only scan (W254) never opens it. Ungated -> A2 at the call line.
    appjs = tmp_path / "app.js"
    appjs.write_text(
        "var t;\nfunction loop(){ el.style.transform='translateX('+x+'px)';"
        " requestAnimationFrame(loop); }\nt=setInterval(loop, 50);\n",
        encoding="utf-8")
    rjs = run([str(appjs)])
    jrows = [x for x in rows(rjs.stdout) if x[0] == "A2"]
    assert jrows, rjs.stdout
    js_line = rjs.stdout  # advisory keeps rc 0
    assert rjs.returncode == 0
    assert "app.js:3" in js_line, js_line
    # a .js carrying its own matchMedia gate is clean
    gatedjs = tmp_path / "ok.js"
    gatedjs.write_text(
        "if (matchMedia('(prefers-reduced-motion: reduce)').matches) { /*skip*/ }\n"
        "setInterval(tick, 50);\n", encoding="utf-8")
    assert "A2" not in [l for l, _m, s in rows(run([str(gatedjs)]).stdout)]


# --------------------------------------------------------------- CLI contract

def test_rc_semantics_protection_json_and_determinism(tmp_path):
    doc = tmp_path / "d.svg"
    doc.write_text(
        "<svg><animate attributeName='x' from='0' to='5' dur='1s' "
        "repeatCount='indefinite'/></svg>\n", encoding="utf-8")
    clean = tmp_path / "c.css"
    clean.write_text(".a { color: red; }\n", encoding="utf-8")

    # rc 0 clean, rc 1 error, rc 2 usage (no input / missing), rc 3 protected
    assert run([str(clean)]).returncode == 0
    assert run([str(doc)]).returncode == 1
    assert run([]).returncode == 2
    assert run([str(tmp_path / "nope.svg")]).returncode == 2
    assert run(["--root", "/home/jonathon/ZWork"]).returncode == 3
    # the protected path text is NEVER echoed to stdout or stderr
    p = run(["--root", "/home/jonathon/ZWork"])
    assert "ZWork" not in p.stdout and "ZWork" not in p.stderr

    # --json-out shape + determinism (byte-identical twice)
    out = tmp_path / "r.json"
    run([str(doc), "--json-out", str(out)])
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["schema"] == "l3-portfolio/motion-uncontainable/v1"
    assert rep["counts"]["errors"] == 1 and rep["counts"]["by_law"] == {"E1": 1}
    assert rep["documents"][0]["census"]["smil_motion"] == 1
    assert rep["findings"][0]["law"] == "E1" and rep["findings"][0]["severity"] == "error"
    first = run([str(doc)]).stdout
    assert run([str(doc)]).stdout == first                  # byte-deterministic
    # --stdin and --version both work
    assert run(["--stdin"], stdin=doc.read_text(encoding="utf-8")).returncode == 1
    assert "motion-uncontainable/v1" in run(["--version"]).stdout
