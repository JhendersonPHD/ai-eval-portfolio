"""Deterministic unit tests for matcher_bench (no network, no image files)."""
import base64
import random
from pathlib import Path
from unittest.mock import patch

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import matcher_bench as mb


def test_b64_png_roundtrip(tmp_path: Path) -> None:
    p = tmp_path / "x.png"
    p.write_bytes(b"\x89PNG\r\n\x1a\n" + b"abc")
    enc = mb.b64_png(p)
    assert base64.b64decode(enc) == p.read_bytes()
    assert enc == base64.b64encode(p.read_bytes()).decode()


def test_parse_yes_no_accepts_yes() -> None:
    assert mb.parse_yes_no("Yes") is True
    assert mb.parse_yes_no("no, different person") is False
    assert mb.parse_yes_no("maybe") is None
    assert mb.parse_yes_no("") is None


def test_jaccard_edge_cases() -> None:
    assert mb.jaccard(set(), set()) == 1.0
    assert mb.jaccard({"a"}, {"a"}) == 1.0
    assert mb.jaccard({"a"}, {"b"}) == 0.0
    assert mb.jaccard({"a", "b"}, {"b", "c"}) == 1 / 3


def test_bench_direct_with_mocked_judge(tmp_path: Path) -> None:
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    for i in (1, 2, 3):
        (pairs / f"face_{i:03d}.png").write_bytes(b"f")
        (pairs / f"body_{i:03d}.png").write_bytes(b"b")
    with patch.object(mb, "PAIRS", pairs), patch.object(mb, "RESULTS", tmp_path / "results.json"):
        with patch.object(mb, "ask", side_effect=lambda imgs, prompt, max_tokens=200: "yes" if imgs[0].name == imgs[1].name.replace("body", "face") else "no"):
            res = mb.bench_direct(random.Random(1))
    assert res["n_same"] == 3
    assert res["n_cross"] <= mb.N_CROSS
    assert res["same_pair_yes_rate"] == 1.0
    assert res["overall_accuracy"] == 1.0


def test_bench_preference_with_mocked_judge(tmp_path: Path) -> None:
    pairs = tmp_path / "pairs"
    pairs.mkdir()
    for i in (1, 2, 3):
        (pairs / f"face_{i:03d}.png").write_bytes(b"f")
        (pairs / f"body_{i:03d}.png").write_bytes(b"b")

    def fake_ask(imgs, prompt, max_tokens=100):
        # always answer the slot holding the correct body
        for slot, body in ((2, imgs[1]), (3, imgs[2])):
            if body.name == imgs[0].name.replace("face", "body"):
                return str(slot)
        return "2"

    with patch.object(mb, "PAIRS", pairs), patch.object(mb, "RESULTS", tmp_path / "results.json"):
        with patch.object(mb, "ask", fake_ask):
            res = mb.bench_preference(random.Random(7))
    assert res["n_trials"] == mb.N_PREF
    assert res["accuracy"] == 1.0
    assert all(tr["correct"] for tr in res["trials"])
