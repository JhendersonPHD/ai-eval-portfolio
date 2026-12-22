"""Wave 325 (2026-12-22, parent wave 145) — pass@k CI threshold summary card.

Pins for ``tools/pass_at_k_threshold_card_html.py``: one pin per
load-bearing law. The card reads the COMMITTED
``runs/pass-at-k-confidence/results.json`` envelope (k=1..20 curve with
mean/lo/hi/se/contributors + elbow_k=4) and renders the k=1/4/8/16
threshold summary as a zero-CDN, zero-JS inline-SVG HTML card.

Laws pinned: schema/k-set/ci-order rc-2 gates, unknown-k rc-2, gate rc-3
and --fail-on-verdict rc-4 with the inclusive boundary, unreadable-input
rc-1, byte determinism + html_sha256 parity, zero-CDN/zero-JS, a11y
(role=img aria census, caption+scope table, CSS-only hover/details
interactivity), elbow display-not-recompute, repo-relative input (leak
law), ks dedup+sort, and rows carrying the fixture's RAW values.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "pass_at_k_threshold_card_html.py"
FIXTURE = REPO / "runs" / "pass-at-k-confidence" / "results.json"


def run_tool(tmp_path: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), "--out", str(tmp_path), *extra],
        capture_output=True, text=True)


def envelope(tmp_path: Path) -> dict:
    return json.loads((tmp_path / "results.json").read_text(encoding="utf-8"))


def card(tmp_path: Path) -> str:
    return (tmp_path / "card.html").read_text(encoding="utf-8")


# ------------------------------------------------------------- happy path ----

def test_dogfood_rc0_rows_carry_raw_fixture_values(tmp_path):
    proc = run_tool(tmp_path)
    assert proc.returncode == 0, proc.stderr
    env = envelope(tmp_path)
    assert env["schema"] == "l3-portfolio/pass-at-k-threshold-card/v1"
    assert env["ks"] == [1, 4, 8, 16]
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    by_k = {row["k"]: row for row in fixture["curve"]}
    assert len(env["rows"]) == 4
    for row in env["rows"]:
        src = by_k[row["k"]]
        # COVERAGE/ENVELOPE law: raw envelope values, unrounded.
        for field in ("mean", "lo", "hi", "se", "contributors"):
            assert row[field] == src[field], (row["k"], field)
    assert env["elbow_k"] == 4  # DISPLAYED, never recomputed
    assert env["gate"]["verdict"] == "PASS"
    assert env["gate"]["top_k"] == 16


def test_html_sha256_matches_card_bytes(tmp_path):
    assert run_tool(tmp_path).returncode == 0
    sha = hashlib.sha256(
        (tmp_path / "card.html").read_bytes()).hexdigest()
    assert envelope(tmp_path)["html_sha256"] == sha


# ------------------------------------------------------------- rc-2 gates ----

def test_unknown_k_is_rc2(tmp_path):
    proc = run_tool(tmp_path, "--ks", "1,4,8,21")
    assert proc.returncode == 2
    assert "unknown_k:21" in proc.stderr
    assert not (tmp_path / "card.html").exists()  # no artefacts on rc 2


def test_bad_schema_is_rc2(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"curve": []}', encoding="utf-8")
    proc = run_tool(tmp_path, "--input", str(bad))
    assert proc.returncode == 2
    assert "bad_schema" in proc.stderr


def test_ci_order_violation_is_rc2(tmp_path):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for row in fixture["curve"]:
        if row["k"] == 4:
            row["lo"], row["hi"] = row["hi"], row["lo"]  # lo > mean now
    tampered = tmp_path / "tampered.json"
    tampered.write_text(json.dumps(fixture), encoding="utf-8")
    proc = run_tool(tmp_path, "--input", str(tampered))
    assert proc.returncode == 2
    assert "ci_order:4" in proc.stderr


def test_unreadable_input_is_rc1(tmp_path):
    proc = run_tool(tmp_path, "--input", str(tmp_path / "absent.json"))
    assert proc.returncode == 1
    assert "unreadable input" in proc.stderr


# ------------------------------------------------------------- rc-3/rc-4 ----

def test_gate_fail_rc3_and_fail_on_verdict_rc4(tmp_path):
    proc = run_tool(tmp_path, "--min-hi-at-top", "101")
    assert proc.returncode == 3
    assert envelope(tmp_path)["gate"]["verdict"] == "FAIL"
    proc2 = run_tool(tmp_path, "--min-hi-at-top", "101", "--fail-on-verdict")
    assert proc2.returncode == 4


def test_gate_boundary_is_inclusive(tmp_path):
    env0 = json.loads((REPO / "runs" / "pass-at-k-confidence" /
                       "results.json").read_text(encoding="utf-8"))
    top_hi = max(r["hi"] for r in env0["curve"] if r["k"] == 16)
    proc = run_tool(tmp_path, "--min-hi-at-top", str(top_hi))
    assert proc.returncode == 0  # hi >= threshold - 1e-12 -> PASS
    assert envelope(tmp_path)["gate"]["verdict"] == "PASS"


# ------------------------------------------------------------- determinism ---

def test_two_runs_are_byte_identical(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    assert run_tool(a).returncode == 0
    assert run_tool(b).returncode == 0
    assert (a / "card.html").read_bytes() == (b / "card.html").read_bytes()
    assert (a / "results.json").read_text() == (b / "results.json").read_text()


# ------------------------------------------------- zero-CDN / a11y / interactivity

def test_zero_cdn_zero_js(_dogfood_dir):
    text = card(_dogfood_dir)
    # the SVG namespace URI is metadata, not a fetch: strip it, then no URL
    no_ns = text.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert "http://" not in no_ns and "https://" not in no_ns
    assert "<script" not in text       # zero JS
    assert "@import" not in text       # zero font/import fetches
    assert "url(" not in text          # zero CSS url() fetches
    assert "<link" not in text         # zero stylesheet links
    # bare-domain citation text is allowed (leak/CDN law targets URLs only)
    assert "arxiv.org/abs/2111.08267" in text


def test_a11y_and_css_only_interactivity(_dogfood_dir):
    text = card(_dogfood_dir)
    assert 'role="img"' in text
    assert "aria-label=" in text
    assert "<caption>" in text
    assert 'scope="col"' in text and 'scope="row"' in text
    assert ":hover" in text          # row + band hover highlight
    assert "<details>" in text       # zero-JS disclosure
    assert "<title>" in text         # native SVG tooltips


def test_ks_are_deduped_and_sorted(tmp_path):
    proc = run_tool(tmp_path, "--ks", "16,4,1,4")
    assert proc.returncode == 0
    assert envelope(tmp_path)["ks"] == [1, 4, 16]


def test_input_is_repo_relative(tmp_path):
    proc = run_tool(tmp_path)
    assert proc.returncode == 0
    assert envelope(tmp_path)["input"] == \
        "runs/pass-at-k-confidence/results.json"


@pytest.fixture(scope="module")
def _dogfood_dir(tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("dogfood325")
    proc = run_tool(d)
    assert proc.returncode == 0, proc.stderr
    return d