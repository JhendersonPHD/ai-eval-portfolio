"""tests for the W410 .tw cell-break fix (mm2 wave 410) — 5 pins.

Grounding (MDN overflow-wrap, fetched live 2026-12-30 via search_hub):
`overflow-wrap: anywhere` counts its soft-wrap opportunities toward
min-content intrinsic sizes; `break-word` deliberately does not (CSS Text 3).
A 40-58 char run id / path / sha inside a <td> therefore sets the column's
min-content width and stretches the table past a 390 px phone viewport
(WCAG 2.2 SC 1.4.10) until a break declaration cascades into the cell.

Fix under test: `overflow-wrap:anywhere` added to the `.tw` scroll-wrapper
rule in site/style.css and in the two lab sheets that carry their own `.tw`
rule (calibration-pareto-safety-eval-lab.css, cwv-csp-print-hygiene-lab.css -
verified those two pages never link style.css, so one sheet cannot fix all).

Pins: (1) every .tw rule declares anywhere; (2) the W199 auditor reports zero
A3 over the real site; (3) the W367 auditor reports zero A1 over the real
site; (4) the neighbours that make .tw a scroll region stay intact (W404 min
clamp, overscroll containment, focus ring, exec-summary code break);
(5) tmp_path negative control - the SAME fixture fires A3/A1 while the sheet
lacks the declaration and goes clean once it carries it, proving the pin is
load-bearing and not a vacuous zero.

stdlib + importlib only, tmp_path fixtures only. No repo copy, no network,
no browser.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import re
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
W199 = ROOT / "scripts" / "check_table_scroll_wrap.py"
W367 = ROOT / "tools" / "check_table_overflow_wrap.py"

TW_SHEETS = ("style.css", "calibration-pareto-safety-eval-lab.css",
             "cwv-csp-print-hygiene-lab.css")


def _load(path: Path, name: str):
    spec = _ilu.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(mod, argv: List[str]) -> Tuple[int, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue()


def _laws(mod, name: str, root: Path, tmp_path: Path) -> List[str]:
    j = tmp_path / f"{name}.json"
    rc, out = _run(mod, ["--root", str(root), "--json-out", str(j)])
    assert rc in (0, 1), f"{name} rc={rc}: {out[-400:]}"
    return [f["law"] for f in json.loads(j.read_text(encoding="utf-8"))["findings"]]


def _tw_rules(css: str) -> List[str]:
    return [body for body in re.findall(
        r"(?:^|[}\s])\.tw\s*\{([^}]*)\}", css)]


def test_pin1_tw_rules_declare_anywhere() -> None:
    for name in TW_SHEETS:
        css = (SITE / name).read_text(encoding="utf-8", errors="replace")
        bodies = _tw_rules(css)
        assert bodies, f"{name}: no .tw rule found"
        assert any(re.search(r"\boverflow-wrap\s*:\s*anywhere\b", b)
                   for b in bodies), (
            f"{name}: no .tw rule declares overflow-wrap:anywhere -> "
            f"{[b[:90] for b in bodies]}")
        # a later .tw rule must not revert the cascade to a value that leaves
        # min-content unchanged (style.css carries two .tw rules).
        for b in bodies:
            assert not re.search(
                r"\boverflow-wrap\s*:\s*(?:normal|break-word|break-all)\b", b), (
                f"{name}: a .tw rule overrides anywhere -> {b[:120]}")
            assert not re.search(r"\bword-break\s*:\s*keep-all\b", b), (
                f"{name}: keep-all forbids the break -> {b[:120]}")


def test_pin2_w199_a3_zero_site_wide(tmp_path: Path) -> None:
    laws = _laws(_load(W199, "w410_w199"), "w199", SITE, tmp_path)
    assert "A3" not in laws, f"A3 unbreakable-cell-token still fires: {laws}"
    assert "W1" not in laws, f"W1 unwrapped wide table fired: {laws}"


def test_pin3_w367_a1_zero_site_wide(tmp_path: Path) -> None:
    laws = _laws(_load(W367, "w410_w367"), "w367", SITE, tmp_path)
    assert "A1" not in laws, f"A1 unbreakable-run-no-break-rule: {laws}"
    assert "A2" not in laws, f"A2 break-word-only regression: {laws}"
    assert "E1" not in laws and "E2" not in laws, f"W367 error law: {laws}"


def test_pin4_scroll_region_internals_untouched() -> None:
    style = (SITE / "style.css").read_text(encoding="utf-8", errors="replace")
    assert ".tw table{min-width:min(560px,100%)}" in style, (
        "W404 width clamp removed - bare tables re-pad and wide ones swipe")
    assert ".tw:focus-visible{outline:2px solid var(--accent);outline-offset:2px}" in style, (
        "focus ring gone")
    assert re.search(r"\.exec-summary code\{[^}]*overflow-wrap:anywhere", style), (
        "exec-summary code break rule gone")
    for name in TW_SHEETS:
        css = (SITE / name).read_text(encoding="utf-8", errors="replace")
        body = _tw_rules(css)[0]
        assert "overflow-x:auto" in body, f"{name}: lost the scroll itself"
        assert "overscroll-behavior-x:contain" in body, (
            f"{name}: lost W409 overscroll containment")


def test_pin5_negative_control_declaration_is_load_bearing(tmp_path: Path) -> None:
    """Same fixture: fires A3+A1 without the declaration, clean with it.

    Without this pin, pins 2-3 are vacuous: any refactor that merely made the
    auditors stop seeing the token (a renamed class, a dropped link tag) would
    also 'pass'.
    """
    tok = "gatewayrot" + "q3canaryfailovernode" + "sevenseven" + "0123456789abcdef"
    assert len(tok) == 56 and not re.search(r"[\s\-/]", tok)
    head = ('<!doctype html><html><head><link rel="stylesheet" href="x.css">'
            "</head><body>")
    six = ("<tr>" + "".join(f"<th>C{i}</th>" for i in range(6)) + "</tr>"
           f"<tr><td>{tok}</td>" + "".join("<td>v</td>" for _ in range(5))
           + "</tr>")
    page = ('<div class="tw" tabindex="0" role="region" '
            f'aria-label="Scrollable table"><table style="min-width:700px">'
            f"{six}</table></div></body></html>")
    site = tmp_path / "site"
    site.mkdir()
    (site / "p.html").write_text(head + page, encoding="utf-8")

    (site / "x.css").write_text(".tw{overflow-x:auto}", encoding="utf-8")
    assert "A3" in _laws(_load(W199, "w410_neg199"), "n199", site, tmp_path)
    assert "A1" in _laws(_load(W367, "w410_neg367"), "n367", site, tmp_path)

    (site / "x.css").write_text(".tw{overflow-x:auto;overflow-wrap:anywhere}",
                                encoding="utf-8")
    assert _laws(_load(W199, "w410_pos199"), "p199", site, tmp_path) == []
    assert _laws(_load(W367, "w410_pos367"), "p367", site, tmp_path) == []
