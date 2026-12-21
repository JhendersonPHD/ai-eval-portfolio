#!/usr/bin/env python3
"""Wave 194 pins — tools/iou_error_histogram.py (CEO dispatch focus).

18 pins over the grounding bounding-box IoU error histogram SVG CLI:
hand-computed IoU literals, degenerate-box law, bin edge-snap law
(float dust + inclusive upper edge), stats/median golden values,
synthetic-mode determinism + seed sensitivity + incomplete violation,
fail-closed rc-2 kinds, bool-is-not-int, snippet/CDN laws, a11y mirror
table, COCO-0.5 threshold law, zero-bin stub + every-bar count label,
--out atomic receipt, --json payload shape, CLI overrides + explicit
mode seed-ignoring, and a live smoke over the repo's example fixture.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
TOOL = REPO / "tools" / "iou_error_histogram.py"
EXAMPLE = REPO / "tools" / "iou_error_histogram_example.json"

_spec = importlib.util.spec_from_file_location("iou_error_histogram", TOOL)
ieh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ieh)


def _payload(tmp_path: Path, doc: dict, name: str = "in.json") -> Path:
    p = tmp_path / name
    p.write_text(json.dumps(doc), encoding="utf-8")
    return p


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True)


def _cli_rc2(tmp_path: Path, doc: dict, kind: str, name: str = "in.json") -> None:
    p = _payload(tmp_path, doc, name)
    r = _run(str(p))
    assert r.returncode == 2, (kind, r.returncode, r.stdout, r.stderr)
    assert f"ieh: {kind}:" in r.stderr, (kind, r.stderr)


# --- pin01: IoU golden literals (hand-computed) -------------------------
def test_pin01_iou_golden_literals():
    assert ieh.compute_iou([0, 0, 10, 10], [0, 0, 10, 10]) == 1.0
    # half overlap: inter 10*5=50, union 100+50-50=100 -> 0.5
    assert ieh.compute_iou([0, 0, 10, 10], [0, 0, 10, 5]) == 0.5
    # disjoint -> 0.0
    assert ieh.compute_iou([0, 0, 10, 10], [20, 20, 10, 10]) == 0.0


# --- pin02: partial overlap literal --------------------------------------
def test_pin02_iou_partial_overlap_literal():
    # gt [0,0,10,10] pred [5,5,10,10]: inter 5*5=25, union 100+100-25=175
    got = ieh.compute_iou([0, 0, 10, 10], [5, 5, 10, 10])
    assert abs(got - 25.0 / 175.0) < 1e-12


# --- pin03: degenerate zero-area law -------------------------------------
def test_pin03_iou_degenerate_zero_area():
    assert ieh.compute_iou([0, 0, 0, 5], [0, 0, 10, 10]) == 0.0
    assert ieh.compute_iou([0, 0, 0, 0], [0, 0, 0, 0]) == 0.0  # never div-by-zero


# --- pin04: histogram sums + edge placement -------------------------------
def test_pin04_histogram_counts_sum_and_edges():
    counts = ieh.histogram([0.0, 0.5, 0.999, 1.0], 10)
    assert sum(counts) == 4
    assert counts[0] == 1   # 0.0 -> first bin
    assert counts[9] == 2   # 0.999 and 1.0 -> LAST bin (inclusive upper edge)
    assert counts[5] == 1   # 0.5 -> bin [0.5, 0.6)


# --- pin05: epsilon edge-snap law (float dust) ----------------------------
def test_pin05_histogram_epsilon_edge_snap():
    # 0.3 * 10 == 2.9999999999999996 in IEEE754; the +1e-9 snap must land it in bin 3
    counts = ieh.histogram([0.3], 10)
    assert counts[3] == 1 and sum(counts) == 1


# --- pin06: stats golden values -------------------------------------------
def test_pin06_stats_golden():
    st = ieh.summarize([0.0, 0.5, 1.0])
    assert st["n"] == 3
    assert abs(st["mean"] - 0.5) < 1e-12
    assert abs(st["median"] - 0.5) < 1e-12
    assert abs(st["ge50"] - 100.0 * 2 / 3) < 1e-9   # boundary INCLUSIVE
    assert abs(st["ge75"] - 100.0 / 3) < 1e-9


# --- pin07: median even-n law ----------------------------------------------
def test_pin07_median_even_n_is_mean_of_middles():
    st = ieh.summarize([0.2, 0.4, 0.6, 0.8])
    assert abs(st["median"] - 0.5) < 1e-9


# --- pin08: synthetic determinism (byte-identical) --------------------------
def test_pin08_synthetic_determinism_byte_identical(tmp_path):
    doc = {"title": "det", "seed": 7, "n_samples": 60, "bins": 10}
    a = _run(str(_payload(tmp_path, doc, "a.json")))
    b = _run(str(_payload(tmp_path, doc, "b.json")))
    assert a.returncode == 0 and b.returncode == 0
    assert a.stdout == b.stdout
    assert a.stdout.startswith('<div class="ieh">')


# --- pin09: synthetic seed sensitivity --------------------------------------
def test_pin09_synthetic_seed_sensitivity():
    d1 = {"seed": 1, "n_samples": 80}
    d2 = {"seed": 2, "n_samples": 80}
    s1 = ieh.synth_samples(1, 80)
    s2 = ieh.synth_samples(2, 80)
    assert s1 != s2
    i1 = [ieh.compute_iou(g, p) for g, p in ((s["gt"], s["pred"]) for s in s1)]
    i2 = [ieh.compute_iou(g, p) for g, p in ((s["gt"], s["pred"]) for s in s2)]
    assert i1 != i2


# --- pin10: synthetic_incomplete violation ----------------------------------
def test_pin10_synthetic_incomplete(tmp_path):
    _cli_rc2(tmp_path, {"seed": 3}, "synthetic_incomplete")
    _cli_rc2(tmp_path, {"n_samples": 3}, "synthetic_incomplete")


# --- pin11: fail-closed kinds (rc 2 + named kind) ---------------------------
def test_pin11_fail_closed_kinds(tmp_path):
    p = tmp_path / "garbage.json"
    p.write_text("{not json", encoding="utf-8")
    r = _run(str(p))
    assert r.returncode == 2 and "ieh: bad_json:" in r.stderr

    _cli_rc2(tmp_path, [1, 2], "not_object", "obj.json")
    _cli_rc2(tmp_path, {"samples": []}, "empty_samples", "es.json")
    _cli_rc2(tmp_path, {"samples": [{"gt": [0, 0, "a", 1], "pred": [0, 0, 1, 1]}]},
             "bad_box", "bb.json")
    _cli_rc2(tmp_path, {"samples": [{"gt": [0, 0, -1, 1], "pred": [0, 0, 1, 1]}]},
             "bad_box_dims", "bd.json")
    _cli_rc2(tmp_path, {"seed": 1, "n_samples": 5, "bins": 0}, "bad_bins", "b0.json")
    _cli_rc2(tmp_path, {"seed": 1, "n_samples": 5, "bins": 51}, "bad_bins", "b51.json")
    _cli_rc2(tmp_path, {"seed": -1, "n_samples": 5}, "bad_seed", "bs.json")
    _cli_rc2(tmp_path, {"seed": 1, "n_samples": 0}, "bad_n_samples", "bn.json")
    _cli_rc2(tmp_path, {"title": "  "}, "bad_title", "bt.json")
    _cli_rc2(tmp_path, {"bins": 10}, "empty_samples", "em.json")


# --- pin12: bool-is-not-int law ----------------------------------------------
def test_pin12_bool_is_not_int(tmp_path):
    _cli_rc2(tmp_path, {"seed": True, "n_samples": 5}, "bad_seed", "sb.json")
    _cli_rc2(tmp_path, {"seed": 1, "n_samples": 5, "bins": True}, "bad_bins", "bb.json")


# --- pin13: snippet + zero-CDN laws ------------------------------------------
def test_pin13_snippet_laws(tmp_path):
    doc = {"title": '<b>&"x"</b>', "seed": 5, "n_samples": 40, "bins": 10}
    r = _run(str(_payload(tmp_path, doc)))
    assert r.returncode == 0
    frag = r.stdout
    assert frag.startswith('<div class="ieh">')
    assert frag.rstrip().endswith("</div>")
    assert 'role="img"' in frag
    assert "<title>" in frag and "<desc>" in frag
    for banned in ("<!DOCTYPE", "<script", "<link", "@import"):
        assert banned not in frag, banned
    # title escaped everywhere it appears raw
    assert "<b>&\"x\"</b>" not in frag
    assert "&lt;b&gt;&amp;" in frag
    # zero external fetches: only the SVG namespace URL is allowed
    assert not re.search(r'(src|href)\s*=\s*"http', frag)


# --- pin14: a11y mirror table law ---------------------------------------------
def test_pin14_a11y_mirror_table(tmp_path):
    doc = {"title": "t", "seed": 9, "n_samples": 50, "bins": 8}
    frag = _run(str(_payload(tmp_path, doc))).stdout
    assert "<caption>" in frag and 'class="ieh-sr"' in frag
    assert '<th scope="col">IoU bin</th>' in frag
    body = frag.split("<tbody>")[1].split("</tbody>")[0]
    assert body.count('<th scope="row">') == 8       # one row per bin
    assert body.count("<td>") == 8
    assert "[0.0, 0.1" in body and "[0.9, 1.0]" in body  # last bin inclusive "]"
    foot = frag.split("<tfoot>")[1].split("</tfoot>")[0]
    for law in ("Total", "Mean IoU", "Median IoU", "Share &gt;= 0.50", "Share &gt;= 0.75"):
        assert law in foot


# --- pin15: COCO 0.5 threshold law ---------------------------------------------
def test_pin15_threshold_law(tmp_path):
    doc = {"title": "t", "seed": 11, "n_samples": 30}
    frag = _run(str(_payload(tmp_path, doc))).stdout
    assert "COCO 0.5" in frag
    assert 'stroke-dasharray="5 4"' in frag
    assert "#e3b341" in frag


# --- pin16: zero-bin stub + every-bar count label -------------------------------
def test_pin16_zero_bin_stub_and_labels(tmp_path):
    # explicit ious: all 0.0 -> every bin zero except first; plus one 1.0
    doc = {"title": "t", "bins": 10,
           "samples": [{"gt": [0, 0, 10, 10], "pred": [0, 0, 10, 10]},
                       {"gt": [0, 0, 10, 10], "pred": [99, 99, 10, 10]}]}
    frag = _run(str(_payload(tmp_path, doc))).stdout
    assert frag.count(">1</text>") >= 2          # count 1 rendered on both non-zero bars
    assert ">0</text>" in frag                    # zero bars still labelled
    assert 'stroke-dasharray="3 2"' in frag       # zero-bin dashed stub law


# --- pin17: --out atomic receipt + --json payload shape --------------------------
def test_pin17_out_receipt_and_json_payload(tmp_path):
    doc = {"title": "t", "seed": 13, "n_samples": 45, "bins": 10}
    src = _payload(tmp_path, doc)
    out = tmp_path / "frag.html"
    r = _run(str(src), "--out", str(out))
    assert r.returncode == 0
    m = re.fullmatch(r"wrote (\S+) \((\d+) bytes\)", r.stdout.strip())
    assert m, r.stdout
    data = out.read_text(encoding="utf-8")
    assert int(m.group(2)) == len(data.encode("utf-8"))
    assert not list(tmp_path.glob("*.tmp"))       # atomic: no leftover tmp

    rj = _run(str(src), "--json")
    payload = json.loads(rj.stdout)
    assert payload["schema"] == "l3-portfolio/iou-error-histogram/v1"
    assert payload["mode"] == "synthetic"
    assert payload["n"] == 45 and payload["total"] == 45
    assert sum(b["count"] for b in payload["bins"]) == 45
    assert len(payload["bins"]) == 10
    for key in ("title", "mean_iou", "median_iou", "pct_ge_0_50",
                "pct_ge_0_75", "bytes"):
        assert key in payload


# --- pin18: CLI overrides + explicit-mode seed-ignoring + example smoke ----------
def test_pin18_overrides_modes_and_example_smoke(tmp_path):
    doc = {"title": "orig", "seed": 21, "n_samples": 40, "bins": 10}
    base = _run(str(_payload(tmp_path, doc, "o.json"))).stdout
    ov = _run(str(_payload(tmp_path, doc, "o.json")), "--title", "NEW", "--bins", "5").stdout
    assert "NEW" in ov and "orig —" not in ov
    assert ov.count("<rect") < base.count("<rect")   # 5 bins -> fewer bars/stubs

    # explicit mode ignores seed: samples + seed == samples alone
    samples = [{"gt": [0, 0, 10, 10], "pred": [0, 0, 10, 10]},
               {"gt": [0, 0, 10, 10], "pred": [5, 5, 10, 10]}]
    a = _run(str(_payload(tmp_path, {"samples": samples, "seed": 3}, "s1.json"))).stdout
    b = _run(str(_payload(tmp_path, {"samples": samples}, "s2.json"))).stdout
    assert a == b
    rj = json.loads(_run(str(_payload(tmp_path, {"samples": samples}, "s3.json")), "--json").stdout)
    assert rj["mode"] == "explicit"

    # live smoke over the repo's example fixture
    ex = _run(str(EXAMPLE))
    assert ex.returncode == 0, ex.stderr
    assert ex.stdout.startswith('<div class="ieh">')
    assert ex.stdout.rstrip().endswith("</div>")
