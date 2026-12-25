"""W184 mm2_visual_media_qa — HTML <output> for-binding lint laws O1-O8.

The class of bug this pins is the result field that silently stops being a
result: `<output for="qty">` where the input's id is `quantity` binds nothing
(for uses element IDS, not name values — whatwg/html#3312), `for=""` binds the
empty set, an `<output>` outside every form is not form-associated so the
omitted-for default resolves to nothing and reset() never touches it, and a
`<button>` nested inside the output violates the content model while every
browser renders it happily. None of these produce a console error; axe-core
is silent; the calculator just quietly stops updating.

Pinned behaviours:
  1. O1 dangling token / O2 present-but-empty for / O3 interactive or
     tabindex descendant: each error law has teeth, a well-formed in-form
     output raises nothing, exact by_code census, rc 1.
  2. O4 non-labelable target / O5 no form owner / O6 aria-muted status /
     O7 named-but-not-submittable / O8 duplicate token: advisory-only is
     rc 0, --strict-advisories flips to rc 1 with verdict REVIEW.
  3. The legal-but-surprising set: form= attribute association, hidden
     inputs and application/json script islands inside an output (NOT
     interactive), bare <a> without href, <audio> without controls.
  4. Live-site invariants (30 shipped outputs, zero errors) plus the
     read-only proof (mtime_ns before/after, no artefact inside --root).
  5. InputLaw rc 2 on stderr (bad root, artefact inside root), byte
     determinism, _rc never leaking, complete O1..O8 law index in Markdown.

Spec basis: https://html.spec.whatwg.org/multipage/forms.html#the-output-element ,
https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/output ,
https://github.com/whatwg/html/issues/3312 , https://www.w3.org/TR/html-aria/
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "html_output_for_binding_lint_cli.py"
SITE = ROOT / "site"


def page(root: Path, name: str, body: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(
        f"<!doctype html><html><head><title>T</title></head><body>{body}"
        "</body></html>", encoding="utf-8")
    return root


def run(root: Path, *flags: str) -> int:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), *flags],
        capture_output=True, text=True).returncode


def report(root: Path, scratch: Path, stamp: str = "r", *flags: str) -> dict:
    """Run the CLI over `root`, reading the JSON it writes into `scratch`.

    The artefact destination is always a scratch dir, never the audited tree:
    the live-site call must not be able to leave a file inside site/.
    """
    dest = scratch / f"{stamp}.json"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--quiet",
         "--json-out", str(dest), *flags],
        capture_output=True, text=True)
    # rc 1 means findings, which is a normal report; rc 2 is an InputLaw.
    assert proc.returncode in (0, 1), proc.stderr
    return json.loads(dest.read_text(encoding="utf-8"))


def codes(payload: dict) -> set:
    return {(row["page"], row["law"]) for row in payload["findings"]}


def test_error_laws_o1_o2_o3(tmp_path: Path) -> None:
    """Every error law has teeth, and a bound in-form output is silent."""
    fix = tmp_path / "err"
    # O1: the token names nothing — for uses ids, not name values.
    page(fix, "o1.html", "<input name='qty'><output for='qty'>42</output>")
    # O2: present-but-empty binds zero elements; distinct from omitting for.
    page(fix, "o2.html", "<output for=''>3</output>")
    page(fix, "o2b.html", "<output for='   '>3</output>")
    # O3: interactive descendant, and a tabindex descendant (both forbidden
    # by the content model; browsers render both happily).
    page(fix, "o3.html", "<output><button>go</button></output>")
    page(fix, "o3b.html", "<output><span tabindex='0'>x</span></output>")
    # Clean: in-form, for points at a real labelable id.
    page(fix, "clean.html",
         "<form><input id='a' type='range'><output for='a'>0</output></form>")

    payload = report(fix, tmp_path, "p1")
    got = codes(payload)
    assert {("o1.html", "O1"), ("o2.html", "O2"), ("o2b.html", "O2")} <= got
    assert {("o3.html", "O3"), ("o3b.html", "O3")} <= got
    assert not any(p == "clean.html" for p, _ in got), \
        f"a bound in-form output must raise nothing, got {sorted(got)}"
    # every broken output is also outside a form -> O5 rides along
    assert payload["summary"]["by_code"] == {
        "O1": 1, "O2": 2, "O3": 2, "O5": 5}
    assert payload["summary"]["errors"] == 5
    assert payload["summary"]["advisories"] == 5
    assert payload["summary"]["verdict"] == "FAIL"
    assert run(fix) == 1


def test_advisory_laws_o4_o5_o6_o7_o8(tmp_path: Path) -> None:
    """Advisories stay rc 0 until --strict-advisories flips the gate."""
    fix = tmp_path / "adv"
    # O4: target exists but is not labelable (a div is a plausible mistake
    # copied from label/for thinking).
    page(fix, "o4.html", "<div id='d'>x</div><output for='d'>3</output>")
    # O5: no form ancestor, no form attr: default for is empty, reset no-op.
    page(fix, "o5.html", "<output>9</output>")
    # O6: role=status silenced.
    page(fix, "o6.html",
         "<output role='alert' aria-hidden='true'>1</output>")
    # O7: labelable/resetable but NOT submittable: name never posts.
    page(fix, "o7.html", "<form><output name='total'>5</output></form>")
    # O8: same token twice in one list.
    page(fix, "o8.html", "<input id='q'><output for='q q'>2</output>")

    payload = report(fix, tmp_path, "p2")
    got = codes(payload)
    assert {("o4.html", "O4"), ("o5.html", "O5"), ("o6.html", "O6"),
            ("o7.html", "O7"), ("o8.html", "O8")} <= got
    assert payload["summary"]["errors"] == 0
    assert payload["summary"]["verdict"] == "REVIEW"
    assert run(fix) == 0, "advisories must not fail the default gate"
    assert run(fix, "--strict-advisories") == 1
    # o7 is in a form: it must NOT also draw O5.
    assert ("o7.html", "O5") not in got
    # by_code is exact: every output is a formless result field except o7.
    assert payload["summary"]["by_code"] == {
        "O4": 1, "O5": 4, "O6": 1, "O7": 1, "O8": 1}


def test_legal_surprises_do_not_fire(tmp_path: Path) -> None:
    """The cases a hand-rolled rule gets wrong; each must stay silent.

    A naive "any input inside output is a violation" rule would flag the
    hidden input (spec: hidden inputs are NOT interactive content); a naive
    "any script is interactive" rule would flag a data island; a naive
    "any <a> is interactive" rule would flag a bare anchor; and output@for
    plus form= is association done RIGHT. Pinning all of them stops a future
    "improvement" from turning correct markup into noise.
    """
    fix = tmp_path / "sur"
    page(fix, "formattr.html",
         "<form id='f'></form><output form='f'>3</output>")
    page(fix, "hidden.html",
         "<output><input type='hidden' id='h'>7</output>")
    page(fix, "jsonscript.html",
         "<output><script type='application/json'>{\"a\": 1}</script>2"
         "</output>")
    page(fix, "bareanchor.html", "<output><a>x</a> 8</output>")
    page(fix, "audioctl.html",
         "<output><audio src='x.mp3'>t</audio>4</output>")
    page(fix, "imgchart.html", "<output><img src='c.png' alt='chart'>6"
         "</output>")

    payload = report(fix, tmp_path, "p3")
    got = codes(payload)
    assert not any(law in ("O1", "O2", "O3", "O4") for _, law in got), \
        f"none of these violate the binding or content model: {sorted(got)}"
    # formattr is associated by the form= attribute: no O5 there.
    assert got == {("hidden.html", "O5"), ("jsonscript.html", "O5"),
                   ("bareanchor.html", "O5"), ("audioctl.html", "O5"),
                   ("imgchart.html", "O5")}, f"census drifted: {sorted(got)}"
    assert payload["summary"]["form_associated"] == 1
    assert payload["summary"]["outputs"] == 6
    assert run(fix) == 0


def test_live_site_invariants_read_only(tmp_path: Path) -> None:
    """The live tree is the point: 30 shipped outputs, zero hard errors.

    Pinned from the first live run (2026-12-25): site/ carries 30 <output>
    elements on 7 pages, 17 with a for list whose 17 tokens all resolve to
    real labelable ids — but ZERO of the outputs is form-associated (the
    calculators ship them outside <form>), so every one is an O5: frozen at
    whatever JS last wrote, never touched by reset(). The CLI must stay rc 0
    while --strict-advisories makes that backlog visible as rc 1.
    """
    assert SITE.is_dir()
    before = {p: p.stat().st_mtime_ns for p in SITE.rglob("*.html")}

    payload = report(SITE, tmp_path, "live")
    s = payload["summary"]
    assert s["pages"] >= 130
    assert s["unparsable"] == []
    assert s["errors"] == 0, \
        f"live output bindings must be clean: {payload['findings']}"
    assert s["outputs"] == 30 and s["pages_with_output"] == 7
    assert s["with_for"] == 17 and s["for_tokens"] == 17
    assert s["form_associated"] == 0, \
        "the calculators still ship every output outside a form"
    assert s["by_code"] == {"O5": 30}
    assert run(SITE) == 0
    assert run(SITE, "--strict-advisories") == 1

    after = {p: p.stat().st_mtime_ns for p in SITE.rglob("*.html")}
    assert before == after, "the audit is read-only: no site file may change"
    assert not list(SITE.rglob("output-for*")), "no artefact inside --root"


def test_inputlaw_determinism_and_markdown(tmp_path: Path) -> None:
    """Bad input is rc 2 on stderr; repeat runs are byte-identical; the
    artefact-inside-root guard actually fires."""
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path / "nope")],
        capture_output=True, text=True)
    assert proc.returncode == 2
    assert "output-for-lint InputLaw:" in proc.stderr, proc.stderr
    (tmp_path / "file.html").write_text("<output for='x'>1</output>",
                                        encoding="utf-8")
    assert subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path / "file.html")],
        capture_output=True, text=True).returncode == 2

    fix = tmp_path / "det"
    page(fix, "a.html", "<output for='ghost'>1</output>")
    # the read-only law: refuse to write a report inside the audited tree
    inside = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(fix), "--quiet",
         "--json-out", str(fix / "report.json")],
        capture_output=True, text=True)
    assert inside.returncode == 2 and "read-only root" in inside.stderr, \
        inside.stderr
    assert not (fix / "report.json").exists()

    j1, j2 = tmp_path / "r1.json", tmp_path / "r2.json"
    for dest in (j1, j2):
        assert subprocess.run([sys.executable, str(SCRIPT), "--root", str(fix),
                               "--quiet", "--json-out", str(dest)]).returncode == 1
    first = json.loads(j1.read_text(encoding="utf-8"))
    second = json.loads(j2.read_text(encoding="utf-8"))
    assert first["findings"] == second["findings"]
    assert first["summary"] == second["summary"]
    assert first["schema"] == "l3-portfolio/html-output-for-binding/v1"
    assert "_rc" not in first, "the internal rc key must not leak into artefacts"

    md = tmp_path / "r.md"
    assert subprocess.run([sys.executable, str(SCRIPT), "--root", str(fix),
                           "--quiet", "--md-out", str(md)]).returncode == 1
    text = md.read_text(encoding="utf-8")
    assert "| a.html | O1 | error |" in text
    assert all(code in text for code in
               ("O1", "O2", "O3", "O4", "O5", "O6", "O7", "O8")), \
        "law index complete"
