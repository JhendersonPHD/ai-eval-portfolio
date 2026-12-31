"""W569: capped-scrollport UNITS gate + bottom-line CLI repair.

Two readability defects measured on 2026-12-30, neither judged by any
incumbent:

1. The 36 capped `.tw` scrollports (max-h / data-long-table, style.css caps
   them at min(480px,70vh)) pin their HEADER ROW on scroll, but nothing on
   the site judged whether the label that survives (or should survive) the
   scroll actually NAMES A SCALE: `RC` over 18 bare numbers is ambiguous once
   the caption scrolls out of the 480px box. table_caption_a11y_cli (W267)
   proves the caption is COMPUTABLE; table_scroll_caption_cli (W504) judges
   caption survival on horizontal scrollers only. This wave adds
   scripts/check_long_table_caption_units_w569.py (laws U1/U2/U3) and pins
   its measured baseline green, with non-vacuity fixtures.
   A sticky-<caption> CSS fix was evaluated and REJECTED: Chromium
   issues.chromium.org/40779503 (open) — a sticky element inside a table
   resolves its containing block to the table wrapper, not the scrollport —
   and CSS Position leaves table-caption sticky behaviour undefined
   (Firefox bug 1472602). So the law judges the label, not a sticky trick.

2. scripts/check_exec_bottom_line.py crashed with
   FileNotFoundError '--root/site/style.css' when invoked as
   `--root site` (argv[1] read as a positional), and its exact-string CSS pin
   `.tw{max-width:100%;touch-action:pan-x pan-y}` had been RED at HEAD since
   9c54852d appended box-shadow to that rule (W610) — test_wave312 was
   failing before this wave touched anything. Both repaired: argparse with
   --root (repo root OR site/ dir), legacy positional honoured, and the touch
   law matched as DECLARATIONS inside the 640px block, not one literal.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "check_long_table_caption_units_w569.py"
BL = ROOT / "scripts" / "check_exec_bottom_line.py"
SITE = ROOT / "site"


def _run(script, *args):
    return subprocess.run([sys.executable, str(script), *args],
                          capture_output=True, text=True)


def test_site_baseline_units_gate_green(tmp_path):
    """Site-wide: 0 errors, exactly the 16 measured U1 advisories, and no
    FEWER than the 36 capped wrappers this wave measured. A NEW
    uncaptioned/unnamed capped scrollport (U2/U3 = ERROR) fails here, and so
    does silently dropping a cap. The count is a floor, not an equality: the
    36 was already stale at HEAD (37) and every wave that caps another long
    table would otherwise have to edit this pin. Errors and the U1 drain
    queue stay exact."""
    out = tmp_path / "site.json"
    r = _run(GATE, "--root", str(SITE), "--json-out", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["schema"] == "l3-portfolio/long-table-caption-units/v1"
    assert d["errors"] == 0 and d["by_law"]["U2"] == 0 and d["by_law"]["U3"] == 0
    assert d["capped_wrappers"] >= 36
    assert d["by_law"]["U1"] == 16  # drain queue; pin so fixes are visible


def test_units_gate_deterministic_bytes(tmp_path):
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    assert _run(GATE, "--root", str(SITE), "--json-out", str(a)).returncode == 0
    assert _run(GATE, "--root", str(SITE), "--json-out", str(b)).returncode == 0
    assert hashlib.md5(a.read_bytes()).hexdigest() == hashlib.md5(b.read_bytes()).hexdigest()



def test_units_gate_nonvacuity_uncaptioned_unnamed(tmp_path):
    """A capped wrapper with NO caption and NO region attrs MUST produce a
    U2 and a U3 ERROR (exit 1). If the gate ever matches nothing, this is the
    test that says so."""
    page = tmp_path / "bad.html"
    page.write_text(
        '<div class="tw max-h" tabindex="0"><table><thead><tr><th>Seed</th>'
        '<th>RC</th></tr></thead><tbody>'
        '<tr><td>1</td><td>3</td></tr><tr><td>2</td><td>4</td></tr>'
        '<tr><td>3</td><td>5</td></tr></tbody></table></div>', encoding="utf-8")
    r = _run(GATE, "--root", str(tmp_path))
    assert r.returncode == 1
    assert "U2" in r.stdout and "U3" in r.stdout
    assert "2 error(s)" in r.stdout  # one per law: uncaptioned AND unnamed


def test_units_gate_u1_fires_and_caption_unit_clears(tmp_path):
    """U1 is real: a numeric column named 'RC' with a unitless caption fires;
    adding '%' to the caption clears it (caption-level scale exemption)."""
    tpl = ('<div class="tw" data-long-table="1" tabindex="0" role="region" '
           'aria-label="Scrollable data table: results"><table>'
           '<caption>{cap}</caption><thead><tr><th>Seed</th><th>RC</th></tr>'
           '</thead><tbody><tr><td>1</td><td>7</td></tr>'
           '<tr><td>2</td><td>8</td></tr><tr><td>3</td><td>9</td></tr>'
           '</tbody></table></div>')
    d1 = tmp_path / "u1"
    d1.mkdir()
    (d1 / "p.html").write_text(tpl.format(cap="Reproduction runs"), encoding="utf-8")
    r = _run(GATE, "--root", str(d1))
    # both numeric columns (Seed, RC) are unitless: 2 advisories
    assert r.returncode == 0 and "U1" in r.stdout and "2 advisory(s)" in r.stdout
    d2 = tmp_path / "ok"
    d2.mkdir()
    (d2 / "p.html").write_text(tpl.format(cap="Pass rate, % of tasks"), encoding="utf-8")
    r2 = _run(GATE, "--root", str(d2))
    assert r2.returncode == 0 and "0 advisory(s)" in r2.stdout


def test_bottom_line_cli_accepts_root_site():
    """W569 regression: `--root site` used to crash (FileNotFoundError
    '--root/site/style.css') and the touch-action pin was RED at HEAD since
    9c54852d. Both forms now exit 0."""
    for args in ([], ["--root", "site"], ["--root", "."], ["site"]):
        r = subprocess.run([sys.executable, str(BL), *args], capture_output=True,
                           text=True, cwd=ROOT)
        assert r.returncode == 0, f"{args}: {r.stdout}{r.stderr}"
        assert "0 issue(s)" in r.stdout
