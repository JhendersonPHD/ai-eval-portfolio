import json, subprocess, sys
from pathlib import Path

CLI = Path(__file__).with_name("showcase_img_alt_generic_cli.py")


def run(tmp_path, html, *extra):
    p = tmp_path / "page.html"
    p.write_text(html, encoding="utf-8")
    r = subprocess.run([sys.executable, str(CLI), str(p), "--json", *extra],
                       capture_output=True, text=True)
    return r, json.loads(r.stdout)[0] if r.stdout else None


def test_clean_descriptive_alt_passes(tmp_path):
    r, d = run(tmp_path, '<img src="charts/kappa-agreement.png" alt="Cohen kappa agreement chart for two annotators">')
    assert r.returncode == 0 and d["errors"] == []


def test_missing_empty_and_short(tmp_path):
    r, d = run(tmp_path, '<img src="a.png">\n<img src="b.png" alt="  ">\n<img src="c.png" alt="ok">')
    laws = [(e["law"], e["line"]) for e in d["errors"]]
    assert r.returncode == 1
    assert ("A1", 1) in laws and ("A2", 2) in laws and ("A3", 3) in laws


def test_filename_derived_alt(tmp_path):
    html = ('<img src="assets/IMG_2041.jpg" alt="IMG_2041.jpg">\n'
            '<img src="assets/kappa-chart.png" alt="kappa-chart">\n'
            '<img src="assets/rag-fuzz.png" alt="the rag-fuzz playground demo">')
    r, d = run(tmp_path, html)
    laws = [(e["law"], e["line"]) for e in d["errors"]]
    assert ("A6", 1) in laws and ("A9", 1) in laws and ("A11", 1) in laws
    assert ("A7", 2) in laws and ("A8", 3) in laws


def test_generic_alt_and_duplicate(tmp_path):
    html = ('<img src="x/chart.png" alt="image">\n'
            '<img src="y/other.png" alt="image">\n'
            '<img src="z/Screenshot 2026-12-28.png" alt="Screenshot 2026-12-28 at 10.00.png">')
    r, d = run(tmp_path, html)
    laws = [(e["law"], e["line"]) for e in d["errors"]]
    assert ("A10", 1) in laws and ("A12", 2) in laws and ("A9", 3) in laws


def test_decorative_exempt_and_length_bounds(tmp_path):
    html = ('<img src="IMG_1.jpg" alt="" role="presentation">\n'
            '<img src="a.png" alt="' + "word " * 31 + '">')
    r, d = run(tmp_path, html)
    assert all(e["line"] != 1 for e in d["errors"])
    assert any(e["law"] == "A5" and e["line"] == 2 for e in d["errors"])
    r, d = run(tmp_path, '<img src="a.png" alt="' + "x" * 201 + '">')
    assert any(e["law"] == "A4" for e in d["errors"])


def test_missing_file_rc2_and_bad_bounds(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "nope.html")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "error:" in r.stderr
    r, d = run(tmp_path, '<img src="a.png" alt="descriptive alt text here">', "--max-len", "5")
    assert r.returncode == 2 or any(e["law"] == "A4" for e in d["errors"])
