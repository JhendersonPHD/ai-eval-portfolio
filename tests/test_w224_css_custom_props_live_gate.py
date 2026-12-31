#!/usr/bin/env python3
"""test_w224_css_custom_props_live_gate.py — W224 LIVE gate for the
custom-property ledger CLI (tools/check_css_custom_properties.py).

The incumbent ships 34 tmp_path pins (test_check_css_custom_properties.py,
W207) and NEVER reads the live site: its published report (Dec 23) audits the
EXAMPLE css only. No shipped test runs it over site/. This wave follows the
W179/W180 precedent — when the axis is owned, ship the missing PROCESS-level
live gate, not a duplicate CLI. The gate re-derives its claims from the raw
corpus independently of the tool, so a tool regression fails the gate rather
than agreeing with itself:

  pin 1  live rc 2 + schema + byte-identical determinism across two scans
  pin 2  internal consistency: counts == the arrays, law names closed set
  pin 3  the CSS-only corpus limit proved live: --cyan is D1-dead in .css yet
         var()-referenced inside <style>/style= in exactly 3 HTML pages — the
         documented FP class; membership pinned, drift must be re-reconciled
  pin 4  INDEPENDENT recheck: every reported D1 token truly has zero var()
         references in every site/*.css file (raw regex, not the tool)
  pin 5  D3 census shape: one finding per token with declaration_count>=2,
         and the landing.css duplicate storm still dominant
  pin 6  read-only law: a live scan mutates no site/*.css mtime/size
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import Counter

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TOOL = os.path.join(ROOT, "tools", "check_css_custom_properties.py")
SITE = os.path.join(ROOT, "site")


def _scan() -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, TOOL, "--root", SITE, "--json", "--quiet"],
        capture_output=True, text=True, cwd=ROOT, timeout=120,
    )


@pytest.fixture(scope="module")
def live():
    cp = _scan()
    assert cp.returncode == 2, f"live scan must exit 2 (findings), got {cp.returncode}"
    return json.loads(cp.stdout)


def _css_text() -> str:
    return "\n".join(
        open(os.path.join(SITE, n), encoding="utf-8", errors="ignore").read()
        for n in sorted(os.listdir(SITE)) if n.endswith(".css"))


def _html_style_refs(tok: str) -> list[str]:
    """HTML files where tok is var()-referenced inside a <style> block or a
    style= attribute — real consumption the CSS-only incumbent cannot see."""
    pat = re.compile(r"var\(\s*" + re.escape(tok) + r"\s*[,)]")
    hits = []
    for name in sorted(os.listdir(SITE)):
        if not name.endswith(".html"):
            continue
        text = open(os.path.join(SITE, name), encoding="utf-8",
                    errors="ignore").read()
        regions = re.findall(r"<style[^>]*>(.*?)</style>", text, re.S)
        regions += re.findall(r'style="([^"]*var\([^"]*)"', text)
        if any(pat.search(r) for r in regions):
            hits.append(name)
    return hits


def test_pin1_live_rc_schema_determinism():
    cp1, cp2 = _scan(), _scan()
    assert cp1.returncode == 2 == cp2.returncode, "live rc must stay 2 (findings)"
    assert cp1.stdout == cp2.stdout, "live scan not byte-identical across runs"
    env = json.loads(cp1.stdout)
    assert env["schema"] == "l3-portfolio/css-custom-property-audit/v1"
    assert env["counts"]["files"] == sum(
        1 for n in os.listdir(SITE) if n.endswith(".css"))


def test_pin2_internal_consistency(live):
    c = live["counts"]
    assert c["findings"] == len(live["findings"])
    assert c["advisories"] == len(live["advisories"])
    assert c["tokens"] == len(live["tokens"])
    assert c["declared_tokens"] + c["referenced_tokens"] >= c["tokens"]
    laws = {f["law"] for f in live["findings"]}
    assert laws <= {"D1_unused_declared_token",
                    "D2_undefined_reference_no_fallback",
                    "D3_duplicate_declaration"}
    assert laws == {"D1_unused_declared_token",
                    "D2_undefined_reference_no_fallback",
                    "D3_duplicate_declaration"}, (
        "live corpus must keep every finding law exercised (2026-12-26 truth)")
    for f in live["findings"]:
        assert os.sep + "site" + os.sep in f["file"] and f["line"] >= 1


def test_pin3_css_only_fp_class_proved_live(live):
    d1 = [f for f in live["findings"] if f["law"] == "D1_unused_declared_token"]
    toks = [re.search(r"--[A-Za-z0-9_-]+", f["detail"]).group(0) for f in d1]
    fp = {t for t in toks if _html_style_refs(t)}
    assert fp == {"--cyan"}, (
        f"HTML-style-consumed D1 FP class drifted: {sorted(fp)} — "
        "re-reconcile against the live corpus, do not silently widen")
    assert len(_html_style_refs("--cyan")) == 3


def test_pin4_d1_recheck_against_raw_css(live):
    """Independent of the tool: D1 tokens must have zero var() refs in any
    site/*.css — if the tool ever mis-reports a live CSS reference as dead,
    this fails."""
    css = _css_text()
    d1 = [f for f in live["findings"] if f["law"] == "D1_unused_declared_token"]
    assert d1, "D1 law must stay exercised on the live corpus"
    for f in d1:
        tok = re.search(r"--[A-Za-z0-9_-]+", f["detail"]).group(0)
        assert not re.search(r"var\(\s*" + re.escape(tok) + r"\s*[,)]", css), (
            f"tool reported {tok} dead but raw CSS references it")


def test_pin5_d3_census_shape(live):
    d3 = [f for f in live["findings"] if f["law"] == "D3_duplicate_declaration"]
    dups = [t for t in live["tokens"] if t["declaration_count"] >= 2]
    # LAW PRECEDENCE (measured live, not assumed): an unreferenced duplicate
    # is verdict 'unused' (D1), never 'duplicate' (D3) — one verdict per
    # token. D3 fires once per duplicate token that IS referenced.
    dup_referenced = [t for t in dups if t["verdict"] == "duplicate"]
    dup_unused = [t for t in dups if t["verdict"] == "unused"]
    assert len(d3) == len(dup_referenced), (
        "D3 must fire exactly once per referenced duplicate token")
    d1toks = {re.search(r"--[A-Za-z0-9_-]+", f["detail"]).group(0)
              for f in live["findings"]
              if f["law"] == "D1_unused_declared_token"}
    assert {t["token"] for t in dup_unused} <= d1toks, (
        "unreferenced duplicates must surface via D1, never vanish")
    top_file, top_n = Counter(f["file"] for f in d3).most_common(1)[0]
    assert top_file.endswith("landing.css") and top_n >= 20, (
        "landing.css duplicate storm (28 at gate authoring) drifted")


def test_pin6_zero_site_writes():
    def snap():
        return {n: (os.stat(os.path.join(SITE, n)).st_mtime_ns,
                    os.stat(os.path.join(SITE, n)).st_size)
                for n in os.listdir(SITE) if n.endswith(".css")}
    before = snap()
    _scan()
    assert snap() == before, "live scan mutated site/ — read-only law broken"
