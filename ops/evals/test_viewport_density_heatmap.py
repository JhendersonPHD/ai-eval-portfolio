"""Pin battery: viewport-density error heatmap card CLI (wave 279).

Laws pinned: ORDER / RATE / BAND (boundaries fall in the higher band) /
NA (zero-click + absent cells) / ZERO-HTTP / VERDICT / GATE rc codes /
CSV validation codes / ENVELOPE sha + census / CLI-out parity /
findings-table completeness / HTML structure / stdlib-only.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "ops/evals/viewport_density_heatmap.py"
FIXTURE = ROOT / "ops/evals/viewport_density_example.csv"
CARD = ROOT / "runs/viewport-density-heatmap/card.html"
ENV = ROOT / "runs/viewport-density-heatmap/envelope.json"


def run_cli(*extra, tmp_out=None, tmp_env=None, fixture=FIXTURE):
    cmd = [sys.executable, str(CLI), str(fixture), "--out",
           str(tmp_out) if tmp_out is not None else str(CARD)]
    if tmp_env is not None:
        cmd += ["--json", str(tmp_env)]
    cmd += list(extra)
    return subprocess.run(cmd, capture_output=True, text=True,
                          cwd=str(ROOT))


def card_html():
    return CARD.read_text(encoding="utf-8")


def envelope():
    return json.loads(ENV.read_text(encoding="utf-8"))


def load_cli_module():
    spec = importlib.util.spec_from_file_location("vdh", CLI)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cell(env, size, viewport):
    return next(c for c in env["cells"]
                if c["size_bucket"] == size and c["viewport_bucket"] == viewport)


# 1. DETERMINISM — same input bytes -> same output bytes, twice, and
#    both equal the committed card (default rc 3: FAIL verdict).
def test_determinism(tmp_path):
    a, b = tmp_path / "a.html", tmp_path / "b.html"
    assert run_cli(tmp_out=a).returncode == 3
    assert run_cli(tmp_out=b).returncode == 3
    assert a.read_bytes() == b.read_bytes() == CARD.read_bytes()


# 2. ORDER LAW — reversed CSV data rows render byte-identical HTML
#    (fixed SIZE_ORDER x VIEWPORT_ORDER, independent of row order).
def test_order_law(tmp_path):
    rows = FIXTURE.read_text(encoding="utf-8").splitlines()
    shuf = tmp_path / "shuffled.csv"
    shuf.write_text("\n".join([rows[0]] + rows[1:][::-1]) + "\n",
                    encoding="utf-8")
    out = tmp_path / "s.html"
    assert run_cli(tmp_out=out, fixture=shuf).returncode == 3
    # Provenance legitimately records the input path; strip it so the
    # comparison isolates ORDER LAW (grid + tables render identically).
    body = [ln for ln in out.read_text(encoding="utf-8").splitlines()
            if not ln.startswith("<li>fixture:")]
    card = [ln for ln in CARD.read_text(encoding="utf-8").splitlines()
            if not ln.startswith("<li>fixture:")]
    assert body == card


# 3. RATE LAW — hand-computed cells from the fixture, incl. the 0.25
#    boundary (15/60 -> 25.0%, orange band).
def test_rate_law():
    html = card_html()
    assert "43.3%" in html and "52/120" in html
    assert "25.0%" in html and "15/60" in html
    assert "10.0%" in html and "14/140" in html
    env = envelope()
    micro_mobile = cell(env, "micro", "mobile")
    assert micro_mobile["rate"] == 0.433 and micro_mobile["band"] == "red"


# 4. BAND LAW — boundaries fall in the HIGHER band; every band colour
#    appears in the committed card.
def test_band_law():
    mod = load_cli_module()
    assert mod.band(0.099)[0] == "green"
    assert mod.band(0.10)[0] == "amber"
    assert mod.band(0.249)[0] == "amber"
    assert mod.band(0.25)[0] == "orange"
    assert mod.band(0.399)[0] == "orange"
    assert mod.band(0.40)[0] == "red"
    assert mod.band(None)[0] == "na"
    html = card_html()
    for color in ("#3fb96a", "#d29922", "#f0883e", "#f85149", "#30363d"):
        assert color in html


# 5. NA LAW — a zero-click cell and absent cells render n/a grey.
def test_na_law(tmp_path):
    env = envelope()
    td = cell(env, "target", "desktop")
    assert td["rate"] is None and td["band"] == "na" and td["clicks"] == 0
    fx = tmp_path / "sparse.csv"
    fx.write_text("size_bucket,viewport_bucket,clicks,misses\n"
                  "micro,mobile,120,52\n", encoding="utf-8")
    out, envp = tmp_path / "sp.html", tmp_path / "sp.json"
    assert run_cli(tmp_out=out, tmp_env=envp, fixture=fx).returncode == 3
    sp = json.loads(envp.read_text(encoding="utf-8"))
    assert sp["census"]["cells_present"] == 1
    assert sum(1 for c in sp["cells"] if c["band"] == "na") == 11
    assert "n/a" in out.read_text(encoding="utf-8")


# 6. ZERO-HTTP LAW — the literal http never appears; no xmlns.
def test_zero_http():
    html = card_html()
    assert "http" not in html
    assert "xmlns" not in html


# 7. VERDICT LAW — fixture FAILs (worst 0.433 > 0.25); census totals
#    hand-computed (990 clicks / 173 misses / overall 0.175).
def test_verdict():
    env = envelope()
    cen = env["census"]
    assert cen["verdict"] == "FAIL"
    assert cen["worst_cell"] == {"size_bucket": "micro",
                                 "viewport_bucket": "mobile"}
    assert cen["worst_rate"] == 0.433
    assert cen["clicks_total"] == 990
    assert cen["misses_total"] == 173
    assert cen["overall_rate"] == 0.175
    assert cen["cells"] == 12 and cen["cells_present"] == 12


# 8. GATE LAW — rc4 when worst > N; inclusive boundary silent; N < 0
#    rc3; all-n/a census never fires (PASS rc 0).
def test_gate(tmp_path):
    assert run_cli("--fail-on-worst-rate", "0.4",
                   tmp_out=tmp_path / "g1.html").returncode == 4
    assert run_cli("--fail-on-worst-rate", "0.433",
                   tmp_out=tmp_path / "g2.html").returncode == 3
    assert run_cli("--fail-on-worst-rate", "-1",
                   tmp_out=tmp_path / "g3.html").returncode == 3
    fx = tmp_path / "allna.csv"
    fx.write_text("size_bucket,viewport_bucket,clicks,misses\n"
                  "micro,mobile,0,0\n", encoding="utf-8")
    assert run_cli("--fail-on-worst-rate", "0", tmp_out=tmp_path / "g4.html",
                   fixture=fx).returncode == 0


# 9. CSV LAW — validation codes -> rc 3; permuted header -> rc 0 PASS.
def test_csv_validation(tmp_path):
    def one(text):
        fx = tmp_path / "v.csv"
        fx.write_text(text, encoding="utf-8")
        return run_cli(tmp_out=tmp_path / "v.html", fixture=fx)

    assert one("a,b,c,d\nmicro,mobile,1,0\n").returncode == 3
    assert one("size_bucket,viewport_bucket,clicks,misses\n"
               "big,mobile,1,0\n").returncode == 3
    assert one("size_bucket,viewport_bucket,clicks,misses\n"
               "micro,mobile,-2,0\n").returncode == 3
    assert one("size_bucket,viewport_bucket,clicks,misses\n"
               "micro,mobile,2,3\n").returncode == 3
    assert one("size_bucket,viewport_bucket,clicks,misses\n"
               "micro,mobile,2,1\nmicro,mobile,3,0\n").returncode == 3
    assert one("size_bucket,viewport_bucket,clicks,misses\n").returncode == 3
    perm = tmp_path / "p.csv"
    perm.write_text("misses,size_bucket,viewport_bucket,clicks\n"
                    "0,micro,mobile,2\n", encoding="utf-8")
    assert run_cli(tmp_out=tmp_path / "p.html",
                   fixture=perm).returncode == 0


# 10. ENVELOPE — schema + html_sha256 binds the committed card.
def test_envelope():
    env = envelope()
    assert env["schema"] == "l3-portfolio/viewport-density-heatmap/v1"
    assert env["html_sha256"] == hashlib.sha256(
        CARD.read_bytes()).hexdigest()


# 11. CLI OUTPUT == COMMITTED CARD ARTIFACT.
def test_cli_out_matches_card(tmp_path):
    out = tmp_path / "c.html"
    assert run_cli(tmp_out=out).returncode == 3
    assert out.read_bytes() == CARD.read_bytes()


# 12. FINDINGS TABLE — all 12 cells in canonical order (micro before
#     small before target before large), so the summary survives
#     without the graphic.
def test_findings_table():
    env = envelope()
    pairs = [(c["size_bucket"], c["viewport_bucket"]) for c in env["cells"]]
    assert pairs == [(s, v) for s in ("micro", "small", "target", "large")
                     for v in ("mobile", "tablet", "desktop")]
    html = card_html()
    table = html.split("<table>")[1].split("</table>")[0]
    assert table.count("<tr>") == 13  # header + 12 data rows
    positions = [table.index(s) for s in
                 ("micro", "small", "target", "large")]
    assert positions == sorted(positions)


# 13. STRUCTURE — doctype, title, every law, citations, provenance.
def test_structure():
    html = card_html()
    assert html.startswith("<!DOCTYPE html>")
    assert "viewport-density error heatmap" in html
    for law in ("ORDER", "RATE", "BAND", "VERDICT", "CSV", "GATE",
                "ZERO-HTTP", "DETERMINISM"):
        assert f"<strong>{law}</strong>" in html
    assert "nngroup.com/articles/fitts-law" in html
    assert "w3.org/TR/WCAG22" in html
    assert "ops/evals/viewport_density_example.csv" in html


# 14. STDLIB-ONLY — no third-party imports in the CLI.
def test_stdlib_only():
    tree = ast.parse(CLI.read_text(encoding="utf-8"))
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    assert mods <= {"__future__", "argparse", "hashlib", "json",
                    "pathlib", "sys"}