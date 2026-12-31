"""Wave 503 offline tests for print_parity_cli.py (tmp_path fixtures only)."""

import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).resolve().parents[1] / "scripts" / "print_parity_cli.py"


def run(root, *extra):
    return subprocess.run(
        [sys.executable, str(CLI), "--root", str(root),
         "--json-out", str(root / "out.json"), *extra],
        capture_output=True, text=True)


def mk(root, name, html):
    p = Path(root) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, encoding="utf-8")
    return p


def load(root):
    return json.loads((Path(root) / "out.json").read_text())


def laws(rep, law=None):
    fs = rep["findings"]
    if law:
        fs = [f for f in fs if f["law"] == law]
    return fs


CLEAN = """<html><head><style>
nav { display: flex; }
h1 { color: black; }
@media print {
  nav { display: none; }
  h1 { break-after: avoid; }
}
</style></head><body><nav>menu</nav><h1>Report</h1></body></html>"""


def test_clean_page_rc0(tmp_path):
    mk(tmp_path, "clean.html", CLEAN)
    r = run(tmp_path)
    assert r.returncode == 0, r.stderr
    rep = load(tmp_path)
    assert rep["census"]["errors"] == 0 and rep["census"]["advisories"] == 0


def test_nav_leaks_without_print_hide(tmp_path):
    mk(tmp_path, "leak.html", """<html><head><style>
nav { display: flex; }
@media print { .hero { display: none; } }
</style></head><body><nav>menu</nav><div class="hero">x</div></body></html>""")
    r = run(tmp_path)
    assert r.returncode == 1
    p1 = laws(load(tmp_path), "P1")
    assert len(p1) == 1 and p1[0]["name"] == "nav"
    assert p1[0]["severity"] == "ERROR"


def test_nav_hidden_by_visibility_counts(tmp_path):
    mk(tmp_path, "vis.html", """<html><head><style>
.navbar { display: flex; }
@media print { .navbar { visibility: hidden; } }
</style></head><body><div class="navbar">m</div></body></html>""")
    assert run(tmp_path).returncode == 0


def test_no_print_block_markup_nav_fires(tmp_path):
    mk(tmp_path, "bare.html",
       "<html><head></head><body><nav>menu</nav><header>h</header></body></html>")
    r = run(tmp_path)
    assert r.returncode == 1
    names = {f["name"] for f in laws(load(tmp_path), "P1")}
    assert {"nav", "header"} <= names


def test_print_only_dead_when_markup_absent(tmp_path):
    mk(tmp_path, "dead.html", """<html><head><style>
.print-only { display: none; }
@media print { .print-only { display: block; } }
</style></head><body><p>no print-only element here</p></body></html>""")
    r = run(tmp_path)
    assert r.returncode == 1
    p2 = laws(load(tmp_path), "P2")
    assert len(p2) == 1 and p2[0]["name"] == ".print-only"


def test_print_only_ok_when_markup_present(tmp_path):
    mk(tmp_path, "ok.html", """<html><head><style>
.print-only { display: none; }
@media print { .print-only { display: block; } }
</style></head><body><div class="print-only">contact</div></body></html>""")
    assert run(tmp_path).returncode == 0


def test_heading_break_orphan_advisory(tmp_path):
    mk(tmp_path, "orphan.html", """<html><head><style>
h2 { color: black; }
@media print { nav { display: none; } }
</style></head><body><h2>Section</h2></body></html>""")
    r = run(tmp_path)
    assert r.returncode == 0  # advisory only
    p4 = laws(load(tmp_path), "P4")
    assert len(p4) == 1 and p4[0]["severity"] == "ADVISORY"
    r2 = run(tmp_path, "--strict-advisories")
    assert r2.returncode == 1


def test_heading_break_after_global_guard(tmp_path):
    mk(tmp_path, "guard.html", """<html><head><style>
h2 { color: black; }
@media print { h1, h2 { break-after: avoid; } }
</style></head><body><h2>Section</h2></body></html>""")
    assert run(tmp_path).returncode == 0


def test_print_hides_ghost_advisory(tmp_path):
    mk(tmp_path, "ghost.html", """<html><head><style>
@media print { .promo-banner { display: none; } }
</style></head><body><p>plain</p></body></html>""")
    r = run(tmp_path)
    assert r.returncode == 0
    p5 = laws(load(tmp_path), "P5")
    assert len(p5) == 1 and p5[0]["name"] == ".promo-banner"


def test_external_sheet_print_rules_count(tmp_path):
    mk(tmp_path, "ext.css", """nav { display: flex; }
@media print { nav { display: none; } }""")
    mk(tmp_path, "ext.html",
       '<html><head><link rel="stylesheet" href="ext.css"></head>'
       "<body><nav>menu</nav></body></html>")
    assert run(tmp_path).returncode == 0


def test_media_print_link_attribute_counts(tmp_path):
    mk(tmp_path, "only-print.css", "nav { display: none; }")
    mk(tmp_path, "mp.html",
       '<html><head><link rel="stylesheet" href="only-print.css" '
       'media="print"></head><body><nav>menu</nav></body></html>')
    assert run(tmp_path).returncode == 0


def test_media_list_containing_print_applies(tmp_path):
    mk(tmp_path, "list.html", """<html><head><style>
nav { display: flex; }
@media screen, print { nav { display: none; } }
</style></head><body><nav>menu</nav></body></html>""")
    assert run(tmp_path).returncode == 0


def test_commented_display_none_does_not_count(tmp_path):
    mk(tmp_path, "comment.html", """<html><head><style>
nav { display: flex; }
/* @media print { nav { display: none; } } */
</style></head><body><nav>menu</nav></body></html>""")
    r = run(tmp_path)
    assert r.returncode == 1
    assert laws(load(tmp_path), "P1")


def test_bad_root_rc2(tmp_path):
    r = run(tmp_path / "nope")
    assert r.returncode == 2


def test_banned_path_rc3(tmp_path):
    root = tmp_path / "ZWork"
    root.mkdir()
    mk(root, "x.html", CLEAN)
    assert run(root).returncode == 3


def test_determinism(tmp_path):
    mk(tmp_path, "leak.html", """<html><head><style>
nav { display: flex; }
@media print { .hero { display: none; } }
</style></head><body><nav>menu</nav></body></html>""")
    run(tmp_path)
    first = (tmp_path / "out.json").read_bytes()
    run(tmp_path)
    assert (tmp_path / "out.json").read_bytes() == first


def test_census_arithmetic(tmp_path):
    mk(tmp_path, "leak.html", """<html><head><style>
nav { display: flex; }
@media print { .hero { display: none; } }
</style></head><body><nav>menu</nav></body></html>""")
    mk(tmp_path, "clean.html", CLEAN)
    run(tmp_path)
    rep = load(tmp_path)
    c = rep["census"]
    assert rep["pages_audited"] == 2
    assert c["errors"] == len([f for f in rep["findings"]
                               if f["severity"] == "ERROR"])
    assert c["advisories"] == len([f for f in rep["findings"]
                                   if f["severity"] == "ADVISORY"])
    assert sum(c["by_law"].values()) == len(rep["findings"])
