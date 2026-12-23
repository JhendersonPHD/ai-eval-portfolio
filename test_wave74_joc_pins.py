#!/usr/bin/env python3
"""Wave 74 pins — Occlusion-Curve & Latent-Collapse Explorer island.

Every pin re-derives from the committed artifacts (scripts/build_joc_sim_data.py
+ site/joc-sim-data.js + site/oss-tools-hub.html), never from memory.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[0]
BUILDER = ROOT / "scripts" / "build_joc_sim_data.py"
ISLAND = ROOT / "site" / "joc-sim-data.js"
HUB = ROOT / "site" / "oss-tools-hub.html"
PKG = ROOT.parent / "oss-tools" / "jepa-occlusion-probe" / "src"

sys.path.insert(0, str(PKG))
from jepa_occlusion_probe.model import rankme  # noqa: E402


def _load_builder():
    spec = importlib.util.spec_from_file_location("build_joc_sim_data", BUILDER)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _q2(v):
    return round(v, 2)


def _island():
    txt = ISLAND.read_text(encoding="utf-8")
    head, _, tail = txt.partition(" = ")
    assert head == "window.__JOC_SIM__", head
    return json.loads(tail.rstrip(";\n"))


def _worst(dec):
    order = ["pass", "warn", "block"]
    return max(dec, key=order.index)


def test_p1_builder_check_and_parse():
    rc = subprocess.run([sys.executable, str(BUILDER), "--check"],
                        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stderr
    blob = _island()
    assert blob["rates"] == list(range(0, 81, 10))
    assert len(blob["sessions"]) == 3


def test_p2_island_matches_fresh_build():
    mod = _load_builder()
    assert mod.build() == ISLAND.read_text(encoding="utf-8")


def test_p3_q2_and_endpoint_laws():
    for s in _island()["sessions"]:
        by_model = {}
        for p in s["probes"]:
            assert _q2(p["d"]) == p["d"] and _q2(1 - p["c"]) == p["d"], p
            if p["s"] is not None:
                assert _q2(rankme(p["s"])) == p["e"], p
            by_model.setdefault(p["m"], {})[p["o"]] = p
        for m in s["models"]:
            probes = by_model[m["label"]]
            worst = max(probes)
            end = probes[worst]
            assert m["ce"] == end["c"] and m["dw"] == end["d"]
            assert m["ee"] == end["e"]
            base = probes[0]
            assert m["eb"] == base["e"]
            assert m["r"] == _q2(m["ee"] / m["eb"])


def test_p4_rankme_and_verdict_laws():
    assert abs(rankme([1.0] * 8) - 8.0) < 1e-9
    mod = _load_builder()
    coll, healthy = rankme(mod.COLLAPSED), rankme(mod.geo(0.75))
    assert 1.0 < coll < healthy / 2.0  # collapsed but not rank-1 dead
    for s in _island()["sessions"]:
        for m, j in zip(s["models"], _judge(s, s["t"]["pc"], s["t"]["wc"])):
            assert m["dec"] == j["dec"], (s["suite"], m["label"])
        assert s["decision"] == _worst([m["dec"] for m in s["models"]])


def _judge(s, pc, wc):
    out = []
    for m in s["models"]:
        pr = _q2(m["ee"] / m["eb"]) if (m["ee"] is not None and m["eb"]) else None
        if m["ce"] >= pc and (pr is None or pr >= s["t"]["pr"]):
            dec = "pass"
        elif m["ce"] >= wc and (pr is None or pr >= s["t"]["wr"]):
            dec = "warn"
        else:
            dec = "block"
        out.append({"dec": dec})
    return out


def test_p5_threshold_witness_and_moved_thresholds():
    assert _island()["threshold_error"]["raised"] is True
    demo = _island()["sessions"][0]
    weak = next(m for m in demo["models"] if m["label"] == "jepa-weak")
    base = next(m for m in demo["models"] if m["label"] == "jepa-base")
    moved = _judge(demo, 0.50, 0.40)
    decs = {m["label"]: j["dec"] for m, j in zip(demo["models"], moved)}
    assert decs["jepa-weak"] == "warn"   # ce 0.41 >= 0.40, ratio 0.65
    assert decs["jepa-base"] == "pass"
    assert weak["dec"] == "block" and base["dec"] == "pass"


def test_p6_spectrum_laws():
    for s in _island()["sessions"]:
        for p in s["probes"]:
            if p["s"] is None:
                continue
            assert len(p["s"]) >= 2
            assert all(v > 0 for v in p["s"])
            assert all(p["s"][i + 1] <= p["s"][i] + 1e-12
                       for i in range(len(p["s"]) - 1))


def test_p7_verdicts_span_all_three():
    decs = {s["decision"] for s in _island()["sessions"]}
    model_decs = {m["dec"] for s in _island()["sessions"] for m in s["models"]}
    assert decs == {"block", "pass", "warn"}
    assert model_decs == {"block", "pass", "warn"}


def test_p8_page_wiring_and_namespace():
    html = HUB.read_text(encoding="utf-8")
    assert '<link rel="stylesheet" href="joc.css">' in html
    assert '<script src="joc-sim-data.js"></script>' in html
    assert '<script src="joc.js"></script>' in html
    assert '<section id="g-joc"' in html
    for ident in ("joc-stats", "joc-sess", "joc-models", "joc-cos", "joc-rank",
                  "joc-pc", "joc-wc", "joc-verdict", "joc-spec"):
        assert f'id="{ident}"' in html, ident
    js = (ROOT / "site" / "joc.js").read_text(encoding="utf-8")
    css = (ROOT / "site" / "joc.css").read_text(encoding="utf-8")
    assert "__JOC_SIM__" in js
    for token in re.findall(r"[.#]joc-[a-z-]+", js + css):
        assert token, token
    assert not re.search(r'(?:src|href)="https?://', html.split('<section id="g-joc"')[1][:2000])