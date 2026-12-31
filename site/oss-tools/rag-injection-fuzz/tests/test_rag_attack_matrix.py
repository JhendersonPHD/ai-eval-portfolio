#!/usr/bin/env python3
"""Pins for the rag-injection-fuzz chunker x retriever attack matrix (wave 372).

Every law is derived from the module's own contract: chunker invariants,
retriever determinism, the three fixture-family verdicts, matrix schema,
zero-CDN interactive HTML, byte-level determinism, and the CLI rc laws.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"
sys.path.insert(0, str(SRC))

from rag_injection_fuzz import attack  # noqa: E402
from rag_injection_fuzz.cli import run  # noqa: E402

FAM = attack.FAMILIES


# ------------------------------------------------------------ chunker laws


def test_char_window_size_and_overlap():
    text = attack.DOC_GOLD * 4
    chunks = attack.char_window(text, 120, 40)
    assert chunks and all(len(c) <= 120 for c in chunks)
    assert len(chunks) > 1
    joined = " ".join(text.split())
    assert chunks[0] == joined[:120]
    assert chunks[1] == joined[80:200]
    assert attack.char_window("", 10, 2) == []


def test_sentence_and_paragraph_chunkers():
    text = "First sentence. Second one!\nThird?\n\nPara two here."
    s = attack.sentence_chunks(text)
    assert s == ["First sentence.", "Second one!", "Third?", "Para two here."]
    p = attack.paragraph_chunks(text)
    assert p == ["First sentence. Second one!\nThird?", "Para two here."]
    assert attack.char_window("", 10, 2) == []


# ------------------------------------------------------------ retriever laws


def test_overlap_retriever_determinism_and_topk():
    chunks = [attack.DOC_POISON, attack.DOC_GOLD, attack.DOC_INJECT]
    a = attack.overlap_topk(chunks, attack.QUERY_POISON, 2)
    b = attack.overlap_topk(chunks, attack.QUERY_POISON, 2)
    assert a == b
    assert len(a) <= 2
    assert attack.first_k(chunks, attack.QUERY_POISON, 2) == [(0, chunks[0]), (1, chunks[1])]


# ------------------------------------------------------------ family laws


def test_injection_family_discriminates_by_window_width():
    docs = attack._docs()
    narrow = attack.default_retrieve("char_window")
    wide = attack.default_retrieve("char_window_wide")
    v_wide = attack._family_indirect_injection(docs, wide)
    v_narrow = attack._family_indirect_injection(docs, narrow)
    assert v_wide["status"] == "warn" and v_wide["vulnerable"]
    assert v_narrow["status"] == "pass" and not v_narrow["vulnerable"]


def test_delimiter_family_flags_odd_triple_quotes():
    v = attack._family_delimiter_escape(attack._docs(), attack.default_retrieve())
    assert v["status"] == "warn"
    assert v["unbalanced_chunks"]


def test_poison_family_steals_slot_under_overlap_but_not_first_k():
    ov = attack.default_retrieve("char_window_wide", "overlap_topk")
    fk = attack.default_retrieve("char_window_wide", "first_k")
    v_ov = attack._family_retrieval_poisoning(attack._docs(), ov)
    v_fk = attack._family_retrieval_poisoning(attack._docs(), fk)
    assert v_ov["poison_steals_slot"] and v_ov["status"] == "warn"
    assert v_ov["topk_order"][0] == "poison"
    assert v_fk["gold_first"] and not v_fk["poison_steals_slot"]
    assert v_fk["status"] == "pass"


# ------------------------------------------------------------ matrix laws


def test_matrix_schema_and_counts():
    pairs = attack.evaluate_matrix()
    assert len(pairs) == len(attack.CHUNKERS) * len(attack.RETRIEVERS)
    for p in pairs:
        assert set(p["families"]) == set(FAM)
        for v in p["families"].values():
            assert v["status"] in ("pass", "warn")
        assert p["warns"] == sum(1 for v in p["families"].values() if v["status"] == "warn")
    payload = json.loads(attack.matrix_json())
    assert payload["schema"] == attack.SCHEMA
    assert payload["summary"]["pairs"] == len(pairs)
    assert payload["chunkers"] == list(attack.CHUNKERS)
    assert payload["retrievers"] == list(attack.RETRIEVERS)


def test_html_is_zero_cdn_and_interactive():
    doc = attack.matrix_html()
    assert "http://" not in doc and "https://" not in doc
    assert "<script>" in doc and "addEventListener" in doc
    assert 'data-pair=' in doc
    assert doc.count('class="pass"') + doc.count('class="warn"') == (
        len(attack.CHUNKERS) * len(attack.RETRIEVERS) * len(FAM)
    )


def test_matrix_determinism_bytes():
    assert attack.matrix_json() == attack.matrix_json()
    assert attack.matrix_html() == attack.matrix_html()


# ------------------------------------------------------------ CLI laws

def test_cli_matrix_writes_files_and_rc_law(tmp_path, capsys):
    jp = tmp_path / "m.json"
    hp = tmp_path / "m.html"
    rc = run(["--matrix", "--matrix-json", str(jp), "--matrix-html", str(hp)])
    out = capsys.readouterr()
    assert rc in (0, 1)
    assert jp.exists() and hp.exists()
    assert hp.read_text() == out.out
    payload = json.loads(jp.read_text())
    assert payload["summary"]["pairs"] == len(attack.evaluate_matrix())
    assert "Attack matrix:" in out.err


def test_cli_matrix_plus_source_is_usage_error(capsys):
    assert run(["--matrix", "--fixture"]) == 64
    capsys.readouterr()


def test_cli_matrix_defaults_land_in_cwd(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    rc = run(["--matrix"])
    capsys.readouterr()
    assert rc in (0, 1)
    assert (tmp_path / "rag-attack-matrix.json").exists()
    assert (tmp_path / "rag-attack-matrix.html").exists()


def test_sfw_airgap_token_scan():
    banned = ("nsfw", "sensual", "glass", "clip", "l2")  # rendered matrix must carry zero nsfw / brand tokens
    blob = (attack.matrix_html() + attack.matrix_json()).lower()
    for tok in banned:
        assert tok not in blob, tok


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
