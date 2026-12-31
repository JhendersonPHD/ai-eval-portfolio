"""W180 mm2_visual_media_qa — LIVE fieldset/legend accessibility gate (SFW).

The fieldset/legend auditor already exists and is canonical:
``l3-portfolio/scripts/html_fieldset_legend_audit_cli.py`` (W314, schema
``l3-portfolio/html-fieldset-legend-pairing/v1``, laws L1-L7). W180 does NOT
write a second auditor — a same-basename copy inside this submodule would
create two divergent "canonical" CLIs, which is exactly the maintenance trap
the no-duplication contract exists to prevent.

The genuinely unowned piece is the LIVE half. The incumbent's own suite
(``l3-portfolio/tests/test_w314mm4_fieldset_legend_cli.py``) states in its
docstring that it uses "Synthetic tmp_path fixtures ONLY -- never the live
site". Meanwhile ``site/responsive-srcset-fieldset-lab-data.js`` publishes the
live census as hand-written evidence (``skip_fieldset.w314_live``:
35 fieldsets, 35 named, 8 orphan legends) and
``test_wave89_responsive_srcset_fieldset_lab.py`` asserts those numbers — but
only against that static JSON, never against the CLI that produced them. The
live accessibility invariant is therefore unpinned: a silent regression in the
live ``site/`` tree, or a CLI refactor that changes the census, would not fail
any test.

This module closes that by driving the REAL canonical CLI, at the process
boundary, over the REAL ``ai-eval-portfolio/site`` tree (read-only) plus one
tiny ``tmp_path`` fixture that supplies the defects the clean live tree lacks.

Spec basis (live-cited 2026-12-26 via search_hub):
  * W3C HTML-AAM ``fieldset`` mapping — the accessible name comes from "the
    first instance of a rendered child ``legend`` element", and "If a
    ``legend`` element is hidden from the accessibility tree, then it will not
    provide an accessible name to its parent ``fieldset`` element."
    https://w3c.github.io/html-aam/
  * WAI APG "Naming Fieldsets with the Legend Element" — the ``legend`` names
    the group; using it satisfies "Prefer Visible Text" and "Prefer Native
    Techniques". https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/
  * WHATWG HTML issue #12485 tracks relaxing the "legend must be the first
    child of fieldset" requirement, so first-child position (L3) is an
    advisory, not an error, until that lands.
    https://github.com/whatwg/html/issues/12485

Run: python3 -m pytest tests/test_wave180_fieldset_legend_live_gate.py -q
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = ROOT / "site"
# Canonical auditor lives in the PARENT suite; W89 already reaches across this
# boundary read-only (ROOT.parent / "scripts"), so the precedent is in-repo.
CLI = ROOT.parent / "scripts" / "html_fieldset_legend_audit_cli.py"

SCHEMA = "l3-portfolio/html-fieldset-legend-pairing/v1"
# The census published as evidence in site/responsive-srcset-fieldset-lab-data.js
# (skip_fieldset.w314_live). This gate is what makes that evidence falsifiable.
LIVE_FIELDSETS = 35
LIVE_NAMED = 35
LIVE_ORPHAN_LEGENDS = 8
LIVE_ORPHAN_PAGES = {"h3-seam-lipsync-explorer.html", "oss-tools-hub.html"}
# Naming laws: the group has no accessible name at all (L1/L2), the naming
# legend is not a direct child (L5), or it is hidden from the a11y tree (L6).
NAMING_ERROR_LAWS = {"L1", "L2", "L5", "L6"}


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=120)


def audit(root: Path, *extra: str, out: str = "j.json"):
    """Run the CLI over ``root``; return (CompletedProcess, parsed payload)."""
    dest = Path(out)
    r = run("--root", str(root), "--json-out", str(dest), "--quiet", *extra)
    payload = json.loads(dest.read_text(encoding="utf-8")) if dest.exists() \
        else None
    return r, payload


def test_live_site_census_matches_published_evidence(tmp_path: Path) -> None:
    r, d = audit(SITE, out=str(tmp_path / "live.json"))
    assert r.returncode == 0, r.stdout + r.stderr
    assert d["schema"] == SCHEMA
    assert d["rc"] == 0 and d["verdict"] == "REVIEW"
    assert d["fieldsets"] == LIVE_FIELDSETS
    assert d["named_fieldsets"] == LIVE_NAMED
    assert d["errors"] == 0
    assert d["advisories"] == LIVE_ORPHAN_LEGENDS
    assert d["findings_by_code"] == {"L7": LIVE_ORPHAN_LEGENDS}
    assert {f["page"] for f in d["findings"]} == LIVE_ORPHAN_PAGES
    # Accessibility-critical invariant, asserted off ``census`` rather than the
    # misnamed ``named_fieldsets`` headline (see the misnomer test below).
    c = d["census"]
    assert c["legend_named"] + c["aria_named_only"] == LIVE_NAMED == c["fieldsets"]
    assert c["anonymous"] == 0 and c["unsemantic"] == 0
    assert c["hidden_legend"] == 0 and c["nested_legend"] == 0
    assert c["orphan_legends"] == LIVE_ORPHAN_LEGENDS
    assert c["controls"] == 110


def test_live_findings_are_advisory_only_and_fully_evidenced(
        tmp_path: Path) -> None:
    """No naming law fires on the live tree, and every finding the CLI does
    emit carries the columns a reviewer needs to act on it without re-reading
    the HTML (page + line + excerpt + law text)."""
    _r, d = audit(SITE, out=str(tmp_path / "live2.json"))
    bad = [f for f in d["findings"] if f["code"] in NAMING_ERROR_LAWS]
    assert bad == [], bad
    assert d["findings"], "live tree is expected to carry L7 orphan legends"
    for f in d["findings"]:
        assert f["severity"] == "advisory", f
        assert set(f) >= {"code", "law", "detail", "page", "line", "severity",
                          "excerpt", "aria_named", "controls"}, f
        assert isinstance(f["line"], int) and f["line"] > 0
        assert f["page"].endswith(".html")


def test_strict_advisories_gates_the_live_tree(tmp_path: Path) -> None:
    """Default rc is errors-only; --strict-advisories makes the 8 orphan
    legends fail the gate, proving they are real findings and not noise."""
    loose, _ = audit(SITE, out=str(tmp_path / "loose.json"))
    strict, _ = audit(SITE, "--strict-advisories",
                      out=str(tmp_path / "strict.json"))
    assert loose.returncode == 0
    assert strict.returncode == 1


def test_fixture_proves_the_gate_has_teeth(tmp_path: Path) -> None:
    """The live tree is clean, so the naming laws need a manufactured subject:
    an anonymous fieldset (L1) must be an error and must fail the gate."""
    root = tmp_path / "site"
    root.mkdir()
    (root / "anon.html").write_text(
        "<!doctype html><html lang=en><body>"
        "<fieldset><input name=q></fieldset>"
        "<fieldset><legend>Named</legend><input name=r></fieldset>"
        "</body></html>", encoding="utf-8")
    r, d = audit(root, out=str(tmp_path / "fx.json"))
    assert r.returncode == 1, r.stdout + r.stderr
    assert d["errors"] >= 1 and d["verdict"] == "FAIL"
    codes = {f["code"] for f in d["findings"]}
    assert "L1" in codes, d["findings"]
    c = d["census"]
    assert c["fieldsets"] == 2 and c["legend_named"] == 1
    assert c["anonymous"] == 1
    assert d["fieldsets"] == 2


def test_named_fieldsets_field_is_not_a_naming_invariant(tmp_path: Path) -> None:
    """The CLI's top-level ``named_fieldsets`` sums legend_named +
    aria_named_only + **anonymous**, so an anonymous group still inflates it to
    "named". Any dashboard reading that field would report 100 % naming while an
    unnamed group exists. The gate therefore asserts naming off ``census``,
    never off ``named_fieldsets`` — this pins the defect so a future fix to the
    CLI is a deliberate, visible change rather than a silent one."""
    root = tmp_path / "site"
    root.mkdir()
    (root / "anon.html").write_text(
        "<!doctype html><html lang=en><body>"
        "<fieldset><input name=q></fieldset>"
        "<fieldset><legend>Named</legend><input name=r></fieldset>"
        "</body></html>", encoding="utf-8")
    _r, d = audit(root, out=str(tmp_path / "mis.json"))
    c = d["census"]
    # The real naming count is 1 of 2 ...
    assert c["legend_named"] + c["aria_named_only"] == 1
    assert c["anonymous"] == 1
    # ... yet the headline field claims 2 of 2.
    assert d["named_fieldsets"] == 2 == d["fieldsets"]
