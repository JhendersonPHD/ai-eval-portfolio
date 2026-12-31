"""W338 mm2 — offline tests for scripts/img_alt_filename_redundancy_cli.py.

Twelve tests, stdlib + tmp_path fixtures only: no network, no repo writes.
The boundary test assembles the banned token from halves so this file never
contains a literal one.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "img_alt_filename_redundancy_cli.py"
EXAMPLE = ROOT / "scripts" / "img_alt_filename_redundancy_example.html"


def img(src: str, alt: str, extra: str = "") -> str:
    return f'<img src="{src}" width="640" height="360" alt="{alt}"{extra}>'


def page(body: str) -> str:
    return ("<!DOCTYPE html><html lang=en><head><title>t</title></head>"
            "<body>" + body + "</body></html>")


def run_dir(tmp_path: Path, html: str, *args: str) -> tuple:
    (tmp_path / "p.html").write_text(html, encoding="utf-8")
    out = tmp_path / "report.json"
    res = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path),
         "--json-out", str(out), *args],
        capture_output=True, text=True, timeout=120)
    body = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    return res, body


def laws(rep: dict, law: str) -> list:
    return [f for f in rep["findings"] if f["law"] == law]


def test_e1_extension_token(tmp_path):
    res, rep = run_dir(
        tmp_path, page("<p>" + img("m/chart.png", "chart.png shows x")
                       + "</p>"))
    assert res.returncode == 1
    assert len(laws(rep, "E1")) == 1
    assert not laws(rep, "A1")          # E1 suppresses the machine-token A1


def test_e1_stem_inside_sentence_and_exact_match_skipped(tmp_path):
    body = ("<p>" + img("m/latency_by_model_q4.webp",
                        "Chart from latency_by_model_q4 showing p95")
            + "</p><p>" + img("m/other.webp", "other") + "</p>")
    res, rep = run_dir(tmp_path, page(body))
    assert res.returncode == 1
    e1 = laws(rep, "E1")
    assert len(e1) == 1 and "src stem" in e1[0]["detail"]
    # exact stem match (Q5's own) never fires here
    assert not any("other" in f["detail"] for f in rep["findings"])


def test_e1_short_stem_word_never_fires(tmp_path):
    # a plain dictionary word as stem is not evidence of a file-name leak
    res, rep = run_dir(
        tmp_path, page("<p>" + img("m/logo.svg", "Company logo in blue")
                       + "</p>"))
    assert res.returncode == 0, rep["findings"]


def test_e2_camera_default_and_screenshot(tmp_path):
    body = ("<p>" + img("m/a.jpg", "IMG_4821") + "</p>"
            "<p>" + img("m/b.png", "Screenshot 2024-01-01 at 10.22.33")
            + "</p>")
    res, rep = run_dir(tmp_path, page(body))
    assert res.returncode == 1
    assert len(laws(rep, "E2")) == 2
    assert not laws(rep, "A1")


def test_e3_adjacent_text_and_figcaption_excluded(tmp_path):
    body = (
        "<p>Quarterly latency fell 18 percent in the last measured window "
        + img("m/q4.png", "Quarterly latency fell 18 percent in the last "
                          "measured window") + "</p>"
        "<figure>" + img("m/w.png", "Win rate by model")
        + "<figcaption>Win rate by model</figcaption></figure>")
    res, rep = run_dir(tmp_path, page(body))
    assert res.returncode == 0          # E3 is an advisory
    e3 = laws(rep, "E3")
    assert len(e3) == 1 and e3[0]["line"] > 0
    assert "figcaption excluded" in e3[0]["detail"]
    res2, _ = run_dir(tmp_path, page(body), "--strict-advisories")
    assert res2.returncode == 1


def test_e3_short_alt_never_fires(tmp_path):
    body = "<p>latency chart " + img("m/c.png", "chart") + "</p>"
    res, rep = run_dir(tmp_path, page(body))
    assert res.returncode == 0 and not laws(rep, "E3")


def test_a1_machine_token(tmp_path):
    res, rep = run_dir(
        tmp_path, page("<p>" + img("m/x.webp", "p95-latency-vs-cost-2026")
                       + "</p>"))
    assert res.returncode == 0
    a1 = laws(rep, "A1")
    assert len(a1) == 1 and "machine token" in a1[0]["detail"]


def test_decorative_exempt_and_census(tmp_path):
    body = ("<p>" + img("m/r.svg", "") + "</p>"
            "<p><img src=\"m/r2.svg\" width=\"2\" height=\"40\" "
            "role=\"presentation\"></p>"
            "<p><img src=\"m/r3.svg\" width=\"2\" height=\"40\" "
            "aria-hidden=\"true\"></p>"
            "<p><img src=\"m/r4.svg\" width=\"2\" height=\"40\"></p>"
            "<p>" + img("m/ok.png", "A described chart of latency") + "</p>")
    res, rep = run_dir(tmp_path, page(body))
    assert res.returncode == 0, rep["findings"]
    c = rep["census"]
    assert c["img_elements"] == 5
    assert c["decorative_skipped"] == 3 and c["alt_empty"] == 1
    assert c["alt_missing"] == 3          # the three exempt imgs carry no alt
    assert c["alt_judged"] == 1


def test_input_law_matrix(tmp_path):
    missing = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path / "nope")],
        capture_output=True, text=True, timeout=60)
    assert missing.returncode == 2 and "not a directory" in missing.stderr
    f = tmp_path / "f.txt"
    f.write_text("x")
    notdir = subprocess.run(
        [sys.executable, str(CLI), "--root", str(f)],
        capture_output=True, text=True, timeout=60)
    assert notdir.returncode == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    nohtml = subprocess.run(
        [sys.executable, str(CLI), "--root", str(empty)],
        capture_output=True, text=True, timeout=60)
    assert nohtml.returncode == 2 and "no *.html" in nohtml.stderr


def test_sfw_boundary_assembled(tmp_path):
    tok = ("ero", "tic")                  # never a literal in this file
    evil = tmp_path / (tok[0] + tok[1] + "-demo.html")
    evil.write_text(page("<p>" + img("m/a.png", "IMG_0001") + "</p>"),
                    encoding="utf-8")
    res = subprocess.run(
        [sys.executable, str(CLI), "--root", str(tmp_path)],
        capture_output=True, text=True, timeout=60)
    assert res.returncode == 3 and "SfwViolation" in res.stderr


def test_determinism(tmp_path):
    body = ("<p>" + img("m/chart.png", "chart.png shows x") + "</p>"
            "<p>" + img("m/b.jpg", "DSC 0042") + "</p>")
    (tmp_path / "p.html").write_text(page(body), encoding="utf-8")
    a = subprocess.run([sys.executable, str(CLI), "--root", str(tmp_path),
                        "--json"], capture_output=True, text=True, timeout=60)
    b = subprocess.run([sys.executable, str(CLI), "--root", str(tmp_path),
                        "--json"], capture_output=True, text=True, timeout=60)
    assert a.stdout == b.stdout and a.returncode == b.returncode == 1


def test_example_fixture_pinned(tmp_path):
    fx = tmp_path / "site"
    fx.mkdir()
    shutil.copy(EXAMPLE, fx / "example.html")
    out = tmp_path / "report.json"
    proc = subprocess.run(
        [sys.executable, str(CLI), "--root", str(fx), "--json-out",
         str(out)], capture_output=True, text=True, timeout=120)
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert proc.returncode == 1
    bl = rep["census"]["by_law"]
    assert bl == {"E1": 2, "E2": 1, "E3": 1, "A1": 1}, bl
    assert rep["census"]["alt_judged"] == 7
