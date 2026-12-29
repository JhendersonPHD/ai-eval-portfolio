#!/usr/bin/env python3
"""Targeted offline tests for port_alt_length_cli.py (W373 mm2).

Fixtures are tiny tmp_path trees — no repo files are read, no network.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

CLI = Path(__file__).resolve().parents[1] / "scripts" / "port_alt_length_cli.py"

HTML = """<!doctype html><html><body>
<img src="charts/latency-v3.png" alt="latency-v3.png">
<img src="charts/throughput.png" alt="Bar chart of throughput per model, \
lower is better">
<img src="charts/cost.png">
<img src="charts/empty.png" alt="   ">
<img src="charts/deco.png" alt="" role="presentation">
<img src="charts/contradiction.png" alt="a real description" \
aria-hidden="true">
<img src="charts/verbose.png" alt="%s">
<img src="charts/huge.png" alt="%s">
<img src="charts/slow.png" alt="%s">
</body></html>
""" % ("word " * 40,                    # 200 chars, 40 words -> V1 + V3
       "A long sentence describing the chart in detail. " * 8,  # >250 -> V2
       "tiny " * 32)                    # 160 chars, 32 words, 10.67s -> V4

MD = """# case study

![](figures/blank.png)

![figures/named.png](figures/named.png)

![Latency by model, p95 milliseconds](figures/latency.png)
"""

JSON = json.dumps({"entries": [
    {"image": "gallery/a.png", "alt": "a.png"},
    {"image": "gallery/b.png", "alt": "Bar chart of throughput per model, "
                                      "lower is better"},
    {"image": "gallery/c.png", "caption": "Cost per thousand tokens",
     "alt": "Cost per thousand tokens"},
    {"image": "gallery/d.png"},
    {"image": "gallery/e.png", "alt": "", "decorative": True},
    {"image": "", "alt": "A screenshot of the leaderboard table"},
]})


def fixture(tmp_path: Path, html=HTML, md=MD, payload=JSON) -> Path:
    root = tmp_path / "fx"
    root.mkdir()
    (root / "page.html").write_text(html, encoding="utf-8")
    (root / "study.md").write_text(md, encoding="utf-8")
    (root / "manifest.json").write_text(payload, encoding="utf-8")
    return root


def run(*args):
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True)


def test_every_law_fires_on_the_three_surface_fixture(tmp_path):
    root = fixture(tmp_path)
    out = tmp_path / "r.json"
    res = run("--root", str(root), "--json-out", str(out))
    assert res.returncode == 1, res.stderr
    report = json.loads(out.read_text())
    assert report["schema"] == "l3-portfolio/port-alt-length/v1"
    assert report["census"]["records"] == 18
    assert report["census"]["by_kind"] == {"html": 9, "md": 3, "json": 6}
    assert set(report["by_law"]) == set(report["laws"]), report["by_law"]
    assert all(count > 0 for count in report["by_law"].values())
    # errors: M1 html+json (2), M2 html blank (1), M3 md (1), F1 html+md+json
    # (3), V2 over --hard-chars (1)
    assert report["by_law"]["M1"] == 2
    assert report["by_law"]["M2"] == 1
    assert report["by_law"]["M3"] == 1
    assert report["by_law"]["F1"] == 3
    assert report["by_law"]["V2"] == 1
    assert report["counts"]["errors"] == 8
    # decorative records never raise the missing/blank laws: html
    # role=presentation, html aria-hidden, json decorative=true
    assert report["census"]["decorative"] == 3
    assert report["by_law"]["D1"] == 1
    # X2 needs one alt, >=2 distinct srcs, >=2 kinds
    assert report["by_law"]["X2"] == 2
    assert report["by_law"]["X3"] == 1
    assert report["by_law"]["X1"] == 1
    severities = {f["law"]: f["severity"] for f in report["findings"]}
    assert severities["V1"] == "advisory" and severities["V2"] == "error"


def test_clean_tree_exits_zero_and_strict_flips_advisories(tmp_path):
    clean = fixture(
        tmp_path,
        html='<img src="a.png" alt="Latency by model">',
        md="![Throughput chart](b.png)\n",
        payload=json.dumps([{"image": "c.png", "alt": "Cost per query"}]))
    assert run("--root", str(clean)).returncode == 0

    advisory = tmp_path / "adv"
    advisory.mkdir()
    (advisory / "p.html").write_text(
        '<img src="a.png" alt="%s">' % ("word " * 40), encoding="utf-8")
    assert run("--root", str(advisory)).returncode == 0
    strict = run("--root", str(advisory), "--strict-advisories")
    assert strict.returncode == 1
    assert "V3" in strict.stdout


def test_filename_only_is_equality_not_substring(tmp_path):
    root = tmp_path / "fn"
    root.mkdir()
    (root / "p.html").write_text(
        '<img src="charts/latency-v3.png" alt="latency-v3">'
        '<img src="charts/latency-v3.png" alt="latency-v3.png">'
        '<img src="charts/latency-v3.png" alt="charts/latency-v3.png">'
        '<img src="charts/latency-v3.png" alt="Latency v3 results by model">',
        encoding="utf-8")
    out = tmp_path / "r.json"
    assert run("--root", str(root), "--json-out", str(out)).returncode == 1
    report = json.loads(out.read_text())
    assert report["by_law"] == {"F1": 3}


def test_input_laws_exit_two(tmp_path):
    assert run().returncode == 2
    root = fixture(tmp_path)
    assert run("--root", str(root), "--hard-chars", "10").returncode == 2
    assert run("--root", str(root), "--soft-chars", "0").returncode == 2
    assert run("--root", str(root), "--kinds", "pdf").returncode == 2
    assert run("--root", str(tmp_path / "missing")).returncode == 2
    (root / "broken.json").write_text("{nope", encoding="utf-8")
    assert run("--root", str(root)).returncode == 2
    (root / "broken.json").write_text('{"entries": [3]}', encoding="utf-8")
    assert run("--root", str(root)).returncode == 2
    # a JSON object with no image-entry list is an input law only when the
    # caller named the file; a walk records it as a skip and keeps grading
    (root / "broken.json").write_text('{"schema": "x", "matrix": []}',
                                      encoding="utf-8")
    assert run("--root", str(root)).returncode == 1        # walked: skipped
    assert run("--root", str(root / "broken.json")).returncode == 2
    out = tmp_path / "skip.json"
    assert run("--root", str(root), "--json-out", str(out)).returncode == 1
    reasons = {s["file"]: s["reason"] for s in
               json.loads(out.read_text())["skipped"]}
    assert reasons["broken.json"] == "no image-entry list"


def test_boundary_laws_exit_three_without_echoing_the_value(tmp_path):
    protected = tmp_path / "ZWork" / "site"
    protected.mkdir(parents=True)
    (protected / "p.html").write_text('<img src="a.png" alt="ok">',
                                      encoding="utf-8")
    res = run("--root", str(protected))
    assert res.returncode == 3
    assert "zwork" not in res.stderr.lower()

    lan = tmp_path / "lan"
    lan.mkdir()
    secret = "192.168.4.17"
    (lan / "p.html").write_text('<img src="a.png" alt="host %s">' % secret,
                                encoding="utf-8")
    res = run("--root", str(lan))
    assert res.returncode == 3
    assert secret not in res.stderr and secret not in res.stdout


def test_reports_are_deterministic(tmp_path):
    root = fixture(tmp_path)
    a, b, md = (tmp_path / n for n in ("a.json", "b.json", "r.md"))
    assert run("--root", str(root), "--json-out", str(a),
               "--md-out", str(md)).returncode == 1
    assert run("--root", str(root), "--json-out", str(b)).returncode == 1
    assert a.read_bytes() == b.read_bytes()
    text = md.read_text()
    assert text.startswith("# Image alt-length")
    assert "| law | severity | count |" in text
    assert text.endswith("\n")


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
