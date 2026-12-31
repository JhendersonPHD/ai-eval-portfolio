"""mm2 wave 422 — pins for scripts/check_scrollport_keyboard_parity.py.

The gate closes the gap the sibling `.tw` gates leave open: scroll ports that
are NOT `.tw` wrappers (chart panels, <pre> blocks, svg slots). Laws:
K1 error = unfocusable non-.tw port containing a <table> (provable clipped
data); K2 advisory = other unfocusable ports (static analysis cannot prove
rendered clipping — axe does — so census, not build failure); K3 advisory =
focusable-but-nameless port.

Pins prove: the gate is NOT vacuous (each law has a red fixture), each
exemption is deliberate (.tw ownership handoff, focusable-descendant axe
exemption, overflow:hidden), the wt-panel fix actually shipped, and the
367-port backlog never fails a build without --strict-advisories.

tmp_path fixtures only; no site/* file is written and nothing is copied.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
GATE = ROOT / "scripts" / "check_scrollport_keyboard_parity.py"
SITE = ROOT / "site"


def _load(name: str = "w422_gate"):
    spec = _ilu.spec_from_file_location(name, GATE)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(argv: List[str], name: str = "w422_gate") -> Tuple[int, str, str]:
    mod = _load(name)
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


PAGE_CSS = ("<style>.panel{overflow-x:auto}</style>")


def _site(tmp_path: Path, name: str, body: str,
          css: str = PAGE_CSS) -> Path:
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    (root / name).write_text(
        f"<html><head>{css}</head><body>{body}</body></html>",
        encoding="utf-8")
    return root


# ---------------------------------------------------------------- law tiers

def test_k1_table_port_without_tabindex_is_error(tmp_path):
    """A <table> in its own unfocusable scroll port is provable clipped data."""
    root = _site(tmp_path, "k1.html",
                 '<div class="panel"><table><tr><td>x</td></tr></table></div>')
    rc, out, _ = _run(["--root", str(root), "--json"])
    assert rc == 1  # K1 is an error, not an advisory
    payload = json.loads(out)
    assert payload["summary"]["errors"] == 1
    f = next(d for d in payload["findings"] if d["law"] == "K1")
    assert f["severity"] == "error" and "table" in f["detail"]


def test_k2_non_table_port_is_advisory_and_green_build(tmp_path):
    """Static analysis cannot prove a chart port clips; axe is dynamic.

    This is the deliberate design decision: the site has 367 non-table
    unfocusable ports (2026-12-30 census). Failing the build on them would
    be unfalsifiable noise; the census ships as backlog instead.
    """
    root = _site(tmp_path, "k2.html",
                 '<div class="panel"><svg viewBox="0 0 10 10"></svg></div>')
    rc, out, _ = _run(["--root", str(root), "--json"])
    assert rc == 0
    payload = json.loads(out)
    assert payload["summary"] == {"errors": 0, "advisories": 1}
    assert payload["findings"][0]["law"] == "K2"


def test_k3_focusable_nameless_port_is_advisory(tmp_path):
    """tabindex without an accessible name = unlabelled region for SR users."""
    root = _site(tmp_path, "k3.html",
                 '<div class="panel" tabindex="0">'
                 '<table><tr><td>x</td></tr></table></div>')
    rc, out, _ = _run(["--root", str(root), "--json"])
    assert rc == 0
    payload = json.loads(out)
    assert payload["findings"][0]["law"] == "K3"
    assert "name" in payload["findings"][0]["detail"]


def test_tabindex_plus_name_on_table_port_is_clean(tmp_path):
    root = _site(tmp_path, "fix.html",
                 '<div class="panel" tabindex="0" role="region" '
                 'aria-label="Scrollable scores"><table><tr><td>x</td>'
                 "</tr></table></div>")
    rc, out, _ = _run(["--root", str(root), "--json"])
    assert rc == 0
    assert json.loads(out)["summary"] == {"errors": 0, "advisories": 0}


# ------------------------------------------------------------- exemptions

def test_tw_wrapper_is_owned_by_sibling_gate(tmp_path):
    """A .tw table port is reported by check_tw_single_wrapper, never twice."""
    root = _site(tmp_path, "tw.html",
                 '<div class="tw"><table><tr><td>x</td></tr></table></div>')
    rc, out, _ = _run(["--root", str(root), "--json"])
    assert rc == 0
    payload = json.loads(out)
    assert payload["summary"] == {"errors": 0, "advisories": 0}


def test_focusable_descendant_exempts_table_port(tmp_path):
    """axe's own exemption: Tab lands inside, so the clip is reachable."""
    root = _site(tmp_path, "desc.html",
                 '<div class="panel"><table><tr><td>'
                 '<a href="#x">row link</a></td></tr></table></div>')
    rc, out, _ = _run(["--root", str(root), "--json"])
    assert rc == 0
    assert json.loads(out)["summary"]["advisories"] == 0


def test_overflow_hidden_is_not_a_port(tmp_path):
    """A clipped-only container has no scroll axis, so nothing to reach."""
    root = _site(tmp_path, "clip.html",
                 '<div class="clipper" style="overflow:hidden">'
                 "<table><tr><td>x</td></tr></table></div>",
                 css="<style>.clipper{max-height:100px}</style>")
    rc, out, _ = _run(["--root", str(root), "--json"])
    assert rc == 0
    assert json.loads(out)["non_tw_scroll_ports"] == 0


def test_inline_style_declares_port_without_any_css_class(tmp_path):
    root = _site(tmp_path, "inl.html",
                 '<div style="overflow-x:auto"><table><tr><td>x</td>'
                 "</tr></table></div>", css="")
    rc, out, _ = _run(["--root", str(root), "--json"])
    assert rc == 1
    assert json.loads(out)["findings"][0]["law"] == "K1"


def test_remote_stylesheet_never_declares_a_port(tmp_path):
    """Offline gate: an unreachable CSS URL is not evidence."""
    root = _site(tmp_path, "rem.html",
                 '<div class="panel"><table><tr><td>x</td></tr></table></div>',
                 css="")
    (root / "rem.html").write_text(
        '<html><head><link rel="stylesheet" '
        'href="https://cdn.example/x.css"></head><body>'
        '<div class="panel"><table><tr><td>x</td></tr></table></div>'
        "</body></html>", encoding="utf-8")
    rc, out, _ = _run(["--root", str(root), "--json"])
    assert rc == 0
    assert json.loads(out)["non_tw_scroll_ports"] == 0


# ------------------------------------------------------------------ CLI

def test_strict_advisories_fails_the_census(tmp_path):
    """--strict-advisories exists so the backlog can be gated when fixed."""
    root = _site(tmp_path, "k2.html",
                 '<div class="panel"><svg viewBox="0 0 10 10"></svg></div>')
    rc, _, _ = _run(["--root", str(root), "--quiet", "--strict-advisories"])
    assert rc == 1


def test_missing_root_fails_closed_rc2(tmp_path):
    rc, _, err = _run(["--root", str(tmp_path / "nope"), "--quiet"])
    assert rc == 2
    assert "INPUT LAW" in err


# ------------------------------------------------------------------- live

def test_live_site_zero_table_ports_and_wt_panels_shipped():
    """The real corpus: no K1, and the 10 wt-panel ports shipped focusable.

    Pins the W422 fix itself — a silent revert of a walkthrough panel would
    re-open a WCAG 2.1.1 error on chart content behind a clip.
    """
    rc, out, _ = _run(["--root", str(SITE), "--json"])
    assert rc == 0
    payload = json.loads(out)
    assert payload["summary"]["errors"] == 0
    assert payload["schema"] == "l3-portfolio/scrollport-keyboard-parity/v1"
    for page, panels in (
        ("h3-video-eval-walkthrough.html",
         ["audio", "motion", "neg", "zero", "pos", "temporal_flicker",
          "frame_freeze", "mouth_seam"]),
        ("cua-ruler-bench-walkthrough.html", ["som", "ruler"]),
    ):
        html = (SITE / page).read_text(encoding="utf-8")
        for p in panels:
            needle = f'data-panel="{p}" tabindex="0" role="region" '
            assert needle in html, f"{page} lost keyboard parity on {p}"
