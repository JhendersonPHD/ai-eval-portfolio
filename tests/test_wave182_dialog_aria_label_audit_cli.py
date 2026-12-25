"""W182 mm2_visual_media_qa — dialog name/description COMPUTABILITY laws N1-N9.

Pins ``scripts/html_dialog_aria_label_audit_cli.py`` (schema
``l3-portfolio/dialog-aria-name-computation/v1``) over tiny synthetic
``tmp_path`` fixtures, plus one read-only pass over the live ``site/`` tree.

Why computability and not presence: the axis is already partly owned, and the
ownership was mapped before writing.
  * ``scripts/check_dialog_focus_trap.py`` (W184) owns the dialog's static
    modal contract, X1 + F1-F7 + A1-A2. Its F3 is literally
    ``if not labelledby and not aria_label`` — a PRESENCE test — its F4
    resolves ``aria-labelledby`` ids for existence only, its F6 names the close
    control rather than the surface, and it never reads ``aria-describedby``
    (``grep -c describedby`` on that file returns 0). That CLI also has no test
    anywhere in either suite.
  * ``../scripts/html_aria_label_empty_cli.py`` (W148) flags blank
    ``aria-label`` page-wide, with no dialog scope and no reference resolution.
Neither can see the defect this module pins: a surface that HAS a name
attribute, passes every presence test, and still announces as a bare
"dialog", because the name source resolves to no annunciable text.

Spec basis (live-cited 2026-12-26 via search_hub):
  * W3C AccName 1.2 — name from ``aria-labelledby`` before ``aria-label``
    before content; a source that computes to the empty string contributes
    nothing. A node referenced by ``aria-labelledby``/``aria-describedby`` is
    included in the computation even when hidden, which is why "hidden
    reference target" is deliberately NOT a law here.
    https://www.w3.org/TR/accname-1.2/
  * WAI-ARIA 1.2 alertdialog — "Authors SHOULD use aria-describedby on an
    alertdialog to reference the alert message element".
    https://www.w3.org/TR/wai-aria-1.2/
  * MDN ``<dialog>`` — ``showModal()`` supplies modality, so ``aria-modal`` on
    a native dialog is redundant.
    https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/dialog

Run: python3 -m pytest tests/test_wave182_dialog_aria_label_audit_cli.py -q
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "html_dialog_aria_label_audit_cli.py"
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


def report(root: Path, scratch: Path, stamp: str, *flags: str) -> dict:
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


def test_error_laws_n1_n2_n4_and_clean_surface(tmp_path: Path) -> None:
    """A named-looking dialog whose name computes to nothing is an error.

    N2 is the law the incumbent cannot express: its F4 only asks whether the
    referenced id EXISTS, so ``aria-labelledby`` pointing at an empty heading
    passes F4 and announces nothing.
    """
    fix = tmp_path / "err"
    page(fix, "n1.html",
         "<div role='dialog' aria-modal='true' aria-label='   '><p>x</p></div>")
    page(fix, "n1b.html",
         "<div role='dialog' aria-modal='true' aria-label='&nbsp;'></div>")
    page(fix, "n2.html",
         "<div role='dialog' aria-modal='true' aria-labelledby='t'>"
         "<h2 id='t'>&nbsp;</h2></div>")
    page(fix, "n4.html",
         "<div role='alertdialog' aria-modal='true' aria-label='Confirm' "
         "aria-describedby='gone'>y</div>")
    page(fix, "clean.html",
         "<dialog aria-labelledby='ok'><h2 id='ok'>Lightbox</h2>"
         "<button>Close</button></dialog>")
    page(fix, "n9.html",
         "<div role='dialog' aria-modal='true' aria-label='Prefs' "
         "aria-details='vanished'>x</div>")

    payload = report(fix, tmp_path, "p1")
    got = codes(payload)
    assert ("n1.html", "N1") in got and ("n1b.html", "N1") in got, \
        "whitespace-only and &nbsp;-only aria-label both compute to no name"
    assert ("n2.html", "N2") in got, \
        "an existing-but-empty label target must be N2, not silent"
    assert ("n4.html", "N4") in got
    assert ("n9.html", "N9") in got
    assert not any(p == "clean.html" for p, _ in got), \
        f"clean page must raise nothing, got {sorted(got)}"
    assert payload["summary"]["errors"] == 5
    assert payload["summary"]["advisories"] == 0
    assert payload["summary"]["by_code"] == {"N1": 2, "N2": 1, "N4": 1, "N9": 1}
    assert run(fix) == 1


def test_advisory_laws_n3_n5_n6_n7_n8(tmp_path: Path) -> None:
    """The softer class: redundant, duplicated and dangling-but-harmless."""
    fix = tmp_path / "adv"
    page(fix, "n3.html",
         "<div role='dialog' aria-modal='true' aria-label='Dialog'><p>x</p></div>")
    page(fix, "n5.html",
         "<div role='alertdialog' aria-modal='true' aria-label='Save work'>"
         "<p>x</p></div>")
    page(fix, "n6.html",
         "<div role='dialog' aria-modal='true' aria-label='Backup' "
         "aria-labelledby='t6'><h2 id='t6'>Restore</h2></div>")
    page(fix, "n7.html",
         "<div role='dialog' aria-modal='true' aria-labelledby='shared' "
         "aria-describedby='shared'><h2 id='shared'>Copy</h2></div>")
    page(fix, "n8.html",
         "<dialog aria-modal='true' aria-label='Editor'><p>x</p></dialog>")

    payload = report(fix, tmp_path, "p2")
    got = {law for _, law in codes(payload)}
    assert got == {"N3", "N5", "N6", "N7", "N8"}, f"got {sorted(got)}"
    assert payload["summary"]["errors"] == 0
    assert payload["summary"]["advisories"] == 5

    # Advisories alone stay rc 0, and --strict-advisories flips them.
    assert run(fix) == 0
    assert run(fix, "--strict-advisories") == 1
    assert payload["summary"]["verdict"] == "REVIEW"


def test_hidden_reference_target_is_not_a_defect(tmp_path: Path) -> None:
    """AccName includes a node named by aria-labelledby even when hidden.

    Without this pin a future 'improvement' would start flagging the
    ``hidden`` drawers the live site actually ships, which would be wrong.
    """
    fix = tmp_path / "hidden"
    page(fix, "h.html",
         "<div role='dialog' aria-modal='true' aria-labelledby='t' hidden>"
         "<h2 id='t' hidden>Drawer title</h2></div>")
    payload = report(fix, tmp_path, "p3")
    assert payload["findings"] == []
    assert payload["summary"]["clean"] is True
    assert run(fix, "--strict-advisories") == 0
    assert payload["summary"]["surfaces"] == 1


def test_live_site_invariants_read_only(tmp_path: Path) -> None:
    """The live tree is the point: no dialog may ship an unnameable surface.

    Every finding the CLI can raise on the real site is pinned as an
    invariant, so a future drawer that drops its heading or reuses its title
    id in aria-describedby fails here rather than shipping.
    """
    assert SITE.is_dir()
    before = {p: p.stat().st_mtime_ns for p in SITE.rglob("*.html")}

    payload = report(SITE, tmp_path, "live")
    s = payload["summary"]
    assert s["pages"] >= 130
    assert s["surfaces"] >= 5, "index.html, videos.html carry real drawers/lightbox"
    assert s["native_dialog"] >= 1 and s["role_dialog"] >= 3
    assert s["errors"] == 0, \
        f"live dialog surfaces must all compute a name: {payload['findings']}"
    assert s["unparsable"] == []
    # The live site names every surface by reference, never by aria-label.
    assert s["labelledby"] == s["surfaces"]
    assert s["aria_label"] == 0
    assert run(SITE) == 0
    assert run(SITE, "--strict-advisories") == 1, \
        "videos.html:97 puts aria-modal on a native <dialog>: N8 must be live"
    assert ("videos.html", "N8") in codes(payload)

    after = {p: p.stat().st_mtime_ns for p in SITE.rglob("*.html")}
    assert before == after, "the audit is read-only: no site file may change"
    assert not list(SITE.rglob("dialog-aria*")), "no artefact inside --root"


def test_inputlaw_rc2_and_byte_determinism(tmp_path: Path) -> None:
    """Bad input is rc 2 on stderr, and repeat runs are byte-identical."""
    assert subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path / "nope")],
        capture_output=True, text=True).returncode == 2
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path / "nope")],
        capture_output=True, text=True)
    assert "dialog-aria-audit InputLaw:" in proc.stderr, proc.stderr

    fix = tmp_path / "det"
    page(fix, "a.html",
         "<div role='dialog' aria-modal='true' aria-label='   '><p>y</p></div>")
    j1, j2 = tmp_path / "r1.json", tmp_path / "r2.json"
    for dest in (j1, j2):
        assert subprocess.run([sys.executable, str(SCRIPT), "--root", str(fix),
                               "--quiet", "--json-out", str(dest)]).returncode == 1
    first = json.loads(j1.read_text(encoding="utf-8"))
    second = json.loads(j2.read_text(encoding="utf-8"))
    assert first["findings"] == second["findings"]
    assert first["summary"] == second["summary"]
    assert first["schema"] == "l3-portfolio/dialog-aria-name-computation/v1"
    assert "_rc" not in first, "the internal rc key must not leak into artefacts"

    md = tmp_path / "r.md"
    assert subprocess.run([sys.executable, str(SCRIPT), "--root", str(fix),
                           "--quiet", "--md-out", str(md)]).returncode == 1
    text = md.read_text(encoding="utf-8")
    assert "| a.html | N1 | error |" in text
    assert all(code in text for code in ("N1", "N5", "N9")), "law index complete"
