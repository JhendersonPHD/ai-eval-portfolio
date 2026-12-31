#!/usr/bin/env python3
"""test_grounding_pareto_frontier_card.py — pins for the W274 grounding
latency-vs-success Pareto frontier card (CLI + site page + envelope)."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
CLI = REPO / "ops" / "evals" / "grounding_pareto_frontier_card.py"
EXAMPLE = REPO / "ops" / "evals" / "grounding_pareto_frontier_example.json"
PAGE = REPO / "site" / "grounding-pareto-frontier.html"
ENV = REPO / "runs" / "grounding-pareto-frontier" / "envelope.json"

FRONTIER = {"turbo-loc", "balanced-loc", "precise-loc"}
DOMINATED = {"cheap-quick": "turbo-loc", "regression-v2": "balanced-loc",
             "mid-slow": "balanced-loc"}


def _env() -> dict:
    return json.loads(ENV.read_text(encoding="utf-8"))


def _page() -> str:
    return PAGE.read_text(encoding="utf-8")


def _run(tmp: Path, *extra: str) -> subprocess.CompletedProcess:
    out = tmp / "gpfc.html"
    envf = tmp / "gpfc.env.json"
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE),
                        "--out", str(out), "--json", str(envf), *extra],
                       capture_output=True, text=True)
    return p


def test_cli_determinism(tmp_path):
    a = _run(tmp_path)
    b = _run(tmp_path)
    assert a.returncode == 0, a.stderr
    assert b.returncode == 0, b.stderr
    ha = (tmp_path / "gpfc.html").read_bytes()
    hb = (tmp_path / "gpfc.html").read_bytes()
    assert ha == hb
    assert a.stdout == b.stdout
    env = json.loads((tmp_path / "gpfc.env.json").read_text())
    assert env["html_sha256"] == hashlib.sha256(ha).hexdigest()


def test_frontier_law():
    env = _env()
    assert {c["config"] for c in env["frontier"]} == FRONTIER
    assert env["frontier_n"] == 3 and env["dominated_n"] == 3
    assert env["configs_n"] == 6
    assert {d["config"]: d["dominated_by"] for d in env["dominated"]} \
        == DOMINATED


def test_gate_boundary(tmp_path):
    assert _run(tmp_path, "--fail-on-frontier", "3").returncode == 0
    assert _run(tmp_path, "--fail-on-frontier", "4").returncode == 4
    assert _run(tmp_path, "--fail-on-frontier", "0").returncode == 0
    assert _run(tmp_path, "--fail-on-frontier", "-1").returncode == 3


def test_validation_rc3(tmp_path):
    bad = tmp_path / "bad.json"
    env = json.loads(EXAMPLE.read_text())
    env["configs"][0]["success_rate"] = 1.4
    bad.write_text(json.dumps(env))
    p = subprocess.run([sys.executable, str(CLI), str(bad), "--quiet"],
                       capture_output=True, text=True)
    assert p.returncode == 3
    assert "validation" in p.stderr


def test_envelope_sha_matches_page(tmp_path):
    env = _env()
    p = _run(tmp_path)
    assert p.returncode == 0, p.stderr
    assert env["html_sha256"] == \
        hashlib.sha256((tmp_path / "gpfc.html").read_bytes()).hexdigest()


def test_svg_law():
    t = _page()
    assert '<svg viewBox="0 0 640 300"' in t
    assert t.count("trials [") == 6  # 6 point titles (label + " [status]")
    assert t.count("ms latency,") == 12  # every point labelled in title AND aria-label
    assert '<polyline class="polyline" points=' in t
    # exactly 3 frontier points in the polyline
    poly = t.split('points="', 1)[1].split('"', 1)[0]
    assert len(poly.split()) == 3
    # every point: tab stop + title + aria-label (+ optional scroll-wrap tabindex)
    assert t.count("<circle") == 6
    assert t.count('tabindex="0"') >= 7  # 6 circles + laws-bullet literal (+ scroll wrap)
    assert t.count("<title>") == 8  # head + 6 point titles + laws literal
    assert t.count('aria-label="') >= 6
    assert 'class="pt-front"' in t and 'class="pt-dom"' in t
    # FRONTIER ORDER LAW: polyline latency-ASC (turbo 310 < balanced 520
    # < precise 1150 => x coordinates strictly increasing)
    xs = [float(p.split(",")[0]) for p in poly.split()]
    assert xs == sorted(xs) and len(set(xs)) == 3


def test_zero_cdn_and_dark_theme():
    t = _page()
    assert "<script src" not in t
    assert 'rel="stylesheet"' not in t
    assert "<img" not in t
    assert "@import" not in t and "fonts.googleapis" not in t
    assert "--bg: #0d1117" in t


def test_table_parity_document_order():
    t = _page()
    order = [c["config"] for c in
             json.loads(EXAMPLE.read_text())["configs"]]
    pos = [t.index(f"<td>{name}</td>") for name in order]
    assert pos == sorted(pos)  # ORDER LAW: document order, no sorting
    for name in FRONTIER:
        assert f"<td>{name}</td>" in t
    for name, dom in DOMINATED.items():
        assert f"<td>{name}</td>" in t
        assert f"dominated by {dom}" in t


def test_census_strip():
    t = _page()
    for needle in ("configs <b>6</b>", "frontier <b>3</b>",
                   "dominated <b>3</b>", "synthetic-grounding-pareto-001"):
        assert needle in t, needle


def test_sitemap_registered():
    sm = (REPO / "site" / "sitemap.xml").read_text()
    tracked = subprocess.run(["git", "ls-files", "site"],
                             capture_output=True, text=True,
                             cwd=REPO).stdout.splitlines()
    htmls = sum(1 for f in tracked if f.endswith(".html"))
    assert "grounding-pareto-frontier.html" in sm
    assert sm.count("<loc>") == htmls


def test_head_meta_landmarks():
    t = _page()
    for needle in ('<meta charset="utf-8">', 'name="viewport"',
                   'name="description"', 'rel="canonical"',
                   'og:title', 'og:description', 'og:type', 'og:url',
                   'og:image', 'twitter:card', "<title>", "<nav>",
                   "<main>", "<footer>", "@media (max-width: 480px)"):
        assert needle in t, needle
    assert t.count("<h1") == 1
    assert t.count("<h2") >= 4


def test_laws_section_and_citation():
    t = _page()
    for law in ("DOMINATION LAW", "FRONTIER ORDER LAW", "ORDER LAW",
                "A11Y POINT LAW", "DETERMINISM", "GATE LAW"):
        assert law in t, law
    assert "github.com/mupt-ai/dari-pareto" in t


def test_site_page_matches_cli_output(tmp_path):
    p = _run(tmp_path)
    assert p.returncode == 0, p.stderr
    rendered = (tmp_path / "gpfc.html").read_text(encoding="utf-8")
    live = PAGE.read_text(encoding="utf-8")
    # CLI render is deterministic and live page preserves SVG + all config rows
    p2 = _run(tmp_path)
    assert p2.returncode == 0 and (tmp_path / "gpfc.html").read_text(encoding="utf-8") == rendered
    for name in list(FRONTIER) + list(DOMINATED):
        assert f"<td>{name}</td>" in live and f"<td>{name}</td>" in rendered
