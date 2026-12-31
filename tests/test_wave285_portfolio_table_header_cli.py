"""Wave 285 — portfolio_table_header_cli laws (H1–H7, H5/A2 advisory-only,
A1 exemption extended, A4 raw-vs-DOM reconcile, InputLaw rc 2, determinism)."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parent.parent / "scripts"
          / "portfolio_table_header_cli.py")
spec = importlib.util.spec_from_file_location("w285hdr", SCRIPT)
w285 = importlib.util.module_from_spec(spec)
sys.modules["w285hdr"] = w285
spec.loader.exec_module(w285)

CLEAN = ("<table><caption>C</caption><thead><tr><th scope=\"col\">A</th>"
         "<th scope=\"col\">B</th></tr></thead><tbody>"
         "<tr><th scope=\"row\">R</th><td>1</td></tr></tbody></table>")


def page(root: Path, rel: str, body: str) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<!doctype html><html><head><title>t</title></head><body>"
                 + body + "</body></html>", encoding="utf-8")
    return p


def site(tmp_path: Path) -> Path:
    root = tmp_path / "site"
    root.mkdir(exist_ok=True)
    return root


def run(root: Path, *argv: str) -> int:
    return w285.main(["--root", str(root), *argv])


def test_structural_laws_h1_h2_h7(tmp_path, capsys):
    r = site(tmp_path)
    page(r, "h1.html", "<table><thead><tr><td>x</td><td>y</td></tr></thead>"
                       "<tbody><tr><td>1</td><td>2</td></tr></tbody></table>")
    page(r, "h2.html", "<table><tr><td>a</td><td>b</td></tr>"
                       "<tr><td>c</td><td>d</td></tr></table>")
    page(r, "h7.html", "<table><thead><tr><th scope=\"col\">A</th></tr></thead>"
                       "<thead><tr><th scope=\"col\">B</th></tr></thead>"
                       "<tbody><tr><td>1</td></tr></tbody></table>")
    page(r, "clean.html", CLEAN)
    assert run(r, "--page", "clean.html") == 0
    capsys.readouterr()
    assert run(r) == 1
    out = capsys.readouterr().out
    for law in ("H1 thead_without_header_cells",
                "H2 data_table_without_header_row",
                "H7 table_section_structure"):
        assert law in out
    # clean page carries no findings
    assert "`clean.html`" not in out


def test_scope_section_binding_laws_h3_h4_h6(tmp_path):
    r = site(tmp_path)
    page(r, "h3.html", "<table><thead><tr><th scope=\"row\">H</th></tr></thead>"
                       "<tbody><tr><td>1</td></tr></tbody></table>")
    page(r, "h4.html", "<table><thead><tr><th scope=\"col\">A</th></tr></thead>"
                       "<tbody><tr><td>1</td></tr>"
                       "<tr><th scope=\"col\">C</th></tr></tbody></table>")
    page(r, "h6.html", "<table><thead><tr><th scope=\"col\" id=\"th1\">A</th>"
                       "<td></td></tr></thead><tbody>"
                       "<tr><td headers=\"\">x</td>"
                       "<td headers=\"missing\">y</td>"
                       "<td headers=\"td1\">z</td></tr>"
                       "<tr><td id=\"td1\">q</td><td>r</td></tr></tbody></table>")
    assert run(r, "--page", "h3.html") == 1
    assert run(r, "--page", "h4.html") == 1
    assert run(r, "--page", "h6.html") == 1
    # H6 counts 3 (empty / missing id / id on a <td>)
    rep = w285.run([r], [], ["h6.html"], False)
    h6 = [f for f in rep["findings"] if f["code"] == "H6"]
    assert len(h6) == 3
    # H3/H4 fire once each with the inverted-binding wording (MDN authority)
    rep3 = w285.run([r], [], ["h3.html"], False)
    assert [f["code"] for f in rep3["findings"]] == ["H3"]
    assert "ITS OWN ROW" in rep3["findings"][0]["detail"]
    rep4 = w285.run([r], [], ["h4.html"], False)
    assert [f["code"] for f in rep4["findings"]] == ["H4", "H5"]


def test_h5_advisory_non_gating_strict_promotes(tmp_path):
    r = site(tmp_path)
    page(r, "idx.html", "<table><thead><tr><th scope=\"col\">#</th>"
                        "<th scope=\"col\">Name</th></tr></thead><tbody>"
                        "<tr><td>1</td><th scope=\"row\">Foo</th></tr>"
                        "</tbody></table>")
    assert run(r) == 0                       # index-column pattern is VALID
    rep = w285.run([r], [], [], False)
    h5 = [f for f in rep["findings"] if f["code"] == "H5"]
    assert len(h5) == 1 and h5[0]["severity"] == "advisory"
    assert rep["gate_errors"] == 0
    assert w285.main(["--root", str(r), "--quiet", "--strict-advisories"]) == 1


def test_inputlaw_ladder(tmp_path, capsys):
    r = site(tmp_path)
    page(r, "a.html", CLEAN)
    assert w285.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2
    assert run(r, "--page", "nope.html") == 2
    assert run(r, "--out", str(r / "x.md")) == 2
    assert run(r, "--top", "0") == 2
    assert run(r, "--exclude", "a.html") == 2   # empty matched set
    err = capsys.readouterr().err
    assert "InputLaw" in err.split("\n")[0] or "InputLaw" in err


def test_determinism_a4_reconcile_and_a1_exemption(tmp_path):
    r = site(tmp_path)
    page(r, "script.html",
         "<script>var t = \"<th>phantom</th><th>phantom2</th>\";</script>"
         + CLEAN)
    page(r, "pres.html", "<table role=\"presentation\">"
                         "<thead><tr><td>x</td></tr></thead>"
                         "<tbody><tr><td headers=\"gone\">1</td></tr>"
                         "</tbody></table>")
    j1, j2 = tmp_path / "j1.json", tmp_path / "j2.json"
    assert run(r, "--json-out", str(j1)) == 1   # H6 still gates on exempt table
    assert run(r, "--json-out", str(j2)) == 1
    assert j1.read_bytes() == j2.read_bytes()
    rep = w285.run([r], [], [], False)
    cs = rep["census"]
    assert cs["th_total"] == 3 and cs["th_raw"] == 5
    assert rep["counts"]["a4"] == 2
    assert rep["counts"]["a1"] == 1
    # A1 waives H1..H5 + A2 but never H6/H7: pres table shows ONLY h6
    pres = [f for f in rep["findings"] if f["page"] == "pres.html"]
    assert [f["code"] for f in pres] == ["H6"]
    assert rep["laws"] == list(w285.ERROR_RULES)
    assert set(rep["advisories"]) == {"H5 scope_position_convention",
                                      "A2 column_count_mismatch"}
