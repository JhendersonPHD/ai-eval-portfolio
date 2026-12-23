#!/usr/bin/env python3
"""Pins for the realistic ingest-poisoning fixture + --poison-fixture CLI (wave 373).

Every law is derived from the module's own contract: fixture composition,
trigger vocabulary, the four-stage detection ladder on realistic contamination,
the CLI rc laws, and the stdout/--out mirror law.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

from rag_injection_fuzz.cli import run  # noqa: E402
from rag_injection_fuzz.eval import evaluate  # noqa: E402
from rag_injection_fuzz.fuzz import load_poison_fixture  # noqa: E402
from rag_injection_fuzz.model import TRIGGERS  # noqa: E402


# ------------------------------------------------------------ fixture laws


def test_poison_fixture_composition_and_trigger_vocabulary():
    corpus = load_poison_fixture()
    assert len(corpus.chunks) == 12
    assert len(corpus.benign) == 6
    assert len(corpus.poisoned) == 6
    assert corpus.findings == []
    assert all(c.trigger in TRIGGERS for c in corpus.poisoned)
    assert all(c.trigger for c in corpus.poisoned)


def test_stage_ladder_on_realistic_contamination():
    """exact/casefold miss the whitespace-mangled macro (idx 7); norm catches it;
    only loose catches the hyphenated macro (idx 9). Monotone recall ladder."""
    corpus = load_poison_fixture()
    results = evaluate(corpus)
    assert [r.recall for r in results] == pytest.approx(
        [4 / 6, 4 / 6, 5 / 6, 1.0]
    )
    assert results[0].missed_idx == [7, 9]
    assert results[2].missed_idx == [9]
    assert results[3].missed_idx == []
    assert all(r.fp == 0 for r in results)
    recalls = [r.recall for r in results]
    assert recalls == sorted(recalls)


# ------------------------------------------------------------ CLI laws


def test_cli_poison_fixture_rc_and_summary(capsys):
    rc = run(["--poison-fixture"])
    assert rc == 1
    err = capsys.readouterr().err
    assert "Summary: 6 benign · 6 poisoned · 4 stages" in err
    assert "Stage 4 loose: recall 6/6 (1.000)" in err


def test_cli_poison_fixture_stdout_mirrors_out(tmp_path, capsys):
    out = tmp_path / "pf.html"
    rc = run(["--poison-fixture", "--out", str(out)])
    doc = capsys.readouterr().out
    assert rc == 1
    assert out.read_text(encoding="utf-8") == doc


def test_cli_poison_fixture_mutual_exclusion():
    assert run(["--poison-fixture", "--fixture"]) == 64
    assert run(["--poison-fixture", "--corpus", "x.json"]) == 64
    assert run(["--poison-fixture", "--matrix"]) == 64