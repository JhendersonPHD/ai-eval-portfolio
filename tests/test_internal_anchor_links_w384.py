#!/usr/bin/env python3
"""Wave 384: every internal #hash anchor in site/ resolves to an element id."""
from __future__ import annotations

import json, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLI = REPO / "scripts" / "check_internal_anchors.py"
sys.path.insert(0, str(REPO / "scripts"))
import check_internal_anchors as cai  # noqa: E402


def _site(tmp_path, pages):
    for name, body in pages.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return tmp_path


def test_same_page_and_cross_page_resolve(tmp_path):
    root = _site(tmp_path, {
        "a.html": '<a href="#ok">x</a><a href="b.html#there">y</a>'
                  '<a href="b.html?x=1#there">z</a><h2 id="ok">ok</h2>',
        "b.html": '<h2 id="there">there</h2>',
    })
    assert cai.audit_site(root)["clean"]


def test_missing_id_and_missing_file_flagged(tmp_path):
    root = _site(tmp_path, {
        "a.html": '<a href="#nope">x</a><a href="ghost.html#x">y</a>'
                  '<a href="b.html#nope">z</a>',
        "b.html": '<h2 id="real">real</h2>',
    })
    out = cai.audit_site(root)
    assert not out["clean"]
    assert {(b["href"], b["reason"]) for b in out["broken"]} == {
        ("#nope", "missing-id"), ("ghost.html#x", "missing-file"),
        ("b.html#nope", "missing-id")}


def test_percent_decoded_and_legacy_name_and_skips(tmp_path):
    root = _site(tmp_path, {
        "a.html": '<a href="#my%20section">x</a><a href="#old">y</a>'
                  '<a href="https://example.com/#ext">z</a>'
                  '<a href="mailto:a@b.c">m</a><a href="#">top</a>'
                  '<h2 id="my section">s</h2><a name="old">old</a>',
    })
    assert cai.audit_site(root)["clean"]


def test_real_site_all_anchors_resolve():
    r = subprocess.run([sys.executable, str(CLI), "--json"],
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    report = json.loads(r.stdout)
    assert report["pages"] >= 140 and report["broken"] == [] and report["clean"]
