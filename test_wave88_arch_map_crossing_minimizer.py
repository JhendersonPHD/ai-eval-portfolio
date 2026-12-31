#!/usr/bin/env python3
"""Wave 88 (mm2, 2026-12-23) — architecture-map edge-crossing minimizer.

Laws measured on the generated page and on synthetic fixtures, never on
builder source text:

  M1  minimizer is a pure function of (anchor, key set): any permutation of
      the same input yields the same output, and re-running it on its own
      output is a fixed point.
  M2  monotone: crossings after <= crossings before, for every scrambled
      input of a fixture with non-trivial crossings.
  M3  it actually minimizes: a fixture whose anchors are distinct and whose
      input order is fully reversed reaches zero crossings (median heuristic
      is exact when anchors are distinct), and an exhaustive check over
      every permutation of a small fixture confirms no ordering beats the
      result.
  M4  rendered geometry: island nodes never overlap, DOM order equals
      painted order, every node fits inside the viewBox.
  M5  rendered crossings: crossings recomputed independently from the
      emitted path endpoints equal the data-crossings-after the builder
      advertises, and are <= data-crossings-before.
"""
from __future__ import annotations

import itertools
import random
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = SITE / "architecture-map.html"

sys.path.insert(0, str(REPO / "scripts"))
import build_architecture_map as bam  # noqa: E402

ISLAND_RE = re.compile(
    r'class="am-island" data-owner="([^"]+)" '
    r'transform="translate\((\d+),(\d+)\)"')
NODE_RE = re.compile(
    r'class="am-(?:tool|island|hook)"[^>]*transform="translate\((\d+),([\d.]+)\)"')
EDGE_RE = re.compile(
    r'<path class="am-edge[^"]*" data-from="([^"]+)" data-to="([^"]+)" '
    r'd="M([\d.]+) ([\d.]+) C[^"]*?([\d.]+) ([\d.]+)"')
VIEWBOX_RE = re.compile(r'viewBox="0 0 (\d+) (\d+)"')
CROSS_RE = re.compile(r'data-crossings-(before|after)="(\d+)"')

NH = 58  # node height emitted by the builder
NW = 250  # node width emitted by the builder


def fixture():
    """Anchors on the fixed side, scrambled free-side order, 4 crossings."""
    anchor = {"a": 0, "b": 10, "c": 20, "d": 30}
    return anchor, ["d", "c", "b", "a"]


def test_m1_pure_and_idempotent():
    anchor, order = fixture()
    out, _b, _a = bam.minimize_order(anchor, order)
    rng = random.Random(88)
    for _ in range(20):
        shuffled = order[:]
        rng.shuffle(shuffled)
        assert bam.minimize_order(anchor, shuffled)[0] == out
    again, before2, after2 = bam.minimize_order(anchor, out)
    assert again == out
    assert before2 == after2 == 0


def test_m2_never_increases_crossings():
    anchor = {f"k{i}": (i * 7) % 11 for i in range(9)}
    keys = list(anchor)
    rng = random.Random(188)
    for _ in range(60):
        order = keys[:]
        rng.shuffle(order)
        _out, before, after = bam.minimize_order(anchor, order)
        assert after <= before, (order, before, after)
        assert after == bam.order_crossings(anchor, _out)


def test_m3_reaches_zero_and_is_optimal_on_fixture():
    anchor, order = fixture()
    out, before, after = bam.minimize_order(anchor, order)
    assert before == 6, before          # fully reversed 4-key order
    assert after == 0, after
    best = min(bam.order_crossings(anchor, list(p))
               for p in itertools.permutations(order))
    assert after == best, (after, best)


def test_m4_rendered_islands_do_not_overlap():
    html = PAGE.read_text(encoding="utf-8")
    rows = [(m.group(1), int(m.group(3))) for m in ISLAND_RE.finditer(html)]
    assert len(rows) == sum(len(t["explorers"]) for t in bam.load_suite()["tools"])
    ys = [y for _o, y in rows]
    assert ys == sorted(ys), "DOM order must equal painted order"
    gaps = [b - (a + NH) for a, b in zip(ys, ys[1:])]
    assert min(gaps) >= 0, f"island nodes overlap by {-min(gaps)}px"
    vb = VIEWBOX_RE.search(html)
    assert vb, "no viewBox on the diagram svg"
    w, h = int(vb.group(1)), int(vb.group(2))
    nodes = [(float(x), float(y)) for x, y in NODE_RE.findall(html)]
    assert nodes, "no nodes parsed"
    for x, y in nodes:
        assert 0 <= x and x + NW <= w, (x, w)
        assert 0 <= y and y + NH <= h, (y, h)


def test_m5_rendered_crossings_match_advertised_counts():
    html = PAGE.read_text(encoding="utf-8")
    n_isles = sum(len(t["explorers"]) for t in bam.load_suite()["tools"])
    gaps: dict[float, list[tuple[float, float]]] = {}
    for m in EDGE_RE.finditer(html):
        gaps.setdefault(float(m.group(3)), []).append(
            (float(m.group(4)), float(m.group(6))))
    assert sum(len(v) for v in gaps.values()) == n_isles + 4
    assert len(gaps) == 2, f"expected tool->island and island->hook gaps, got {gaps}"
    # crossings only exist inside a gap; edges in different gaps cannot cross
    measured = sum(bam.count_crossings(v) for v in gaps.values())
    advertised = {k: int(v) for k, v in CROSS_RE.findall(html)}
    assert measured == advertised["after"], (measured, advertised)
    assert advertised["after"] <= advertised["before"], advertised
