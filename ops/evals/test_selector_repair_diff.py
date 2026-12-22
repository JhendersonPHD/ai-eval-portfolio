"""Targeted unit tests for selector_repair_diff.py (wave 219).

Laws pinned: CENSUS / VERDICT (inclusive boundaries) / UNCHANGED / TIER /
ORDER / SCHEMA error codes / DETERMINISM (subprocess byte-compare) /
MD-FORMAT / CLI rc. Determinism is LIVE-proven via two subprocess runs
compared byte-for-byte.
"""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import selector_repair_diff as srd  # noqa: E402

CLI = HERE / "selector_repair_diff.py"
EXAMPLE = HERE / "selector_repair_example.json"


def load_example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def _rec(rid, before, before_strategy, after, after_strategy, conf,
         element="e", page="/p"):
    return {
        "id": rid,
        "element": element,
        "page": page,
        "before": before,
        "before_strategy": before_strategy,
        "after": after,
        "after_strategy": after_strategy,
        "confidence": conf,
    }


def _doc(*recs, title="t"):
    return {"title": title, "repairs": list(recs)}


def _rc(doc):
    try:
        srd.run(doc)
        return None
    except srd.SrdError as exc:
        return exc.code


# ------------------------------------------------------------ census laws


def test_example_census():
    env, _ = srd.run(load_example())
    assert env["census"] == {
        "repairs": 8,
        "adopted": 4,
        "review": 2,
        "rejected": 1,
        "unchanged": 1,
        "tier_upgrades": 5,
        "by_strategy": {"role": 3, "label": 1, "text": 0, "testid": 2,
                        "css": 1, "xpath": 1},
    }


def test_by_strategy_sums_to_repairs():
    env, _ = srd.run(load_example())
    total = sum(env["census"]["by_strategy"].values())
    assert total == env["census"]["repairs"] == 8


# ------------------------------------------------------------ verdict laws


def test_verdict_boundaries_inclusive():
    # 0.85 adopt (inclusive), 0.849 review, 0.60 review (inclusive),
    # 0.599 reject.
    doc = _doc(
        _rec("a", "x", "css", "y", "role", 0.85),
        _rec("b", "x", "css", "y", "role", 0.849),
        _rec("c", "x", "css", "y", "role", 0.60),
        _rec("d", "x", "css", "y", "role", 0.599),
    )
    env, _ = srd.run(doc)
    verdicts = {r["id"]: r["verdict"] for r in env["repairs"]}
    assert verdicts == {"a": "adopt", "b": "review", "c": "review",
                        "d": "reject"}


def test_unchanged_law_beats_confidence():
    doc = _doc(_rec("u", "same", "testid", "same", "testid", 0.10))
    env, _ = srd.run(doc)
    assert env["repairs"][0]["verdict"] == "unchanged"
    assert env["census"]["unchanged"] == 1
    assert env["census"]["adopted"] == env["census"]["review"] == 0


# ------------------------------------------------------------ tier laws


def test_tier_delta_law():
    doc = _doc(
        _rec("up", "a", "xpath", "b", "role", 0.9),      # 6 - 1 = +5
        _rec("same", "a", "css", "b", "css", 0.9),        # 0
        _rec("down", "a", "role", "b", "css", 0.9),       # 1 - 5 = -4
    )
    env, _ = srd.run(doc)
    deltas = {r["id"]: r["tier_delta"] for r in env["repairs"]}
    assert deltas == {"up": 5, "same": 0, "down": -4}
    assert env["census"]["tier_upgrades"] == 1


# ------------------------------------------------------------ order laws


def test_order_law_preserves_document_order():
    doc = _doc(
        _rec("z", "a", "css", "b", "role", 0.99),
        _rec("a", "a", "css", "b", "role", 0.10),
        _rec("m", "a", "css", "b", "role", 0.70),
    )
    env, _ = srd.run(doc)
    assert [r["id"] for r in env["repairs"]] == ["z", "a", "m"]


# ------------------------------------------------------------ schema laws


def test_schema_error_codes():
    assert _rc("not-a-dict") == "bad_schema"
    assert _rc({"title": "t", "repairs": []}) == "empty"
    bad_key = _rec("s1", "a", "css", "b", "role", 0.9)
    del bad_key["page"]
    assert _rc(_doc(bad_key)) == "bad_record_line_1"
    assert _rc(_doc(_rec("s1", "a", "css", "b", "role", 0.9),
                         _rec("s1", "a", "css", "b", "role", 0.5))) == \
        "dup_id_line_2"
    assert _rc(_doc(_rec("s1", "a", "css", "b", "geo", 0.9))) == \
        "bad_strategy_line_1"
    assert _rc(_doc(_rec("s1", "a", "css", "b", "role", 1.5))) == \
        "bad_confidence_line_1"
    assert _rc(_doc(_rec("s1", "a", "css", "b", "role", "0.9"))) == \
        "bad_confidence_line_1"
    # line numbers are 1-based over the repairs list
    assert _rc(_doc(_rec("s1", "a", "css", "b", "role", 0.9),
                    _rec("s2", "a", "css", "b", "role", 2.0))) == \
        "bad_confidence_line_2"


# ------------------------------------------------------------ determinism


def test_determinism_subprocess_and_sha(tmp_path):
    outs = []
    for i in (1, 2):
        p = tmp_path / f"repair{i}.md"
        rc = subprocess.run(
            [sys.executable, str(CLI), str(EXAMPLE), "--out", str(p),
             "--json", "--quiet"],
            capture_output=True, text=True,
        )
        assert rc.returncode == 0, rc.stderr
        outs.append(p.read_bytes())
        env = json.loads(rc.stdout)
        assert env["markdown_sha256"] == \
            hashlib.sha256(outs[-1]).hexdigest()
    assert outs[0] == outs[1]


def test_markdown_sha_matches_render():
    env, md = srd.run(load_example())
    assert env["markdown_sha256"] == \
        hashlib.sha256(md.encode("utf-8")).hexdigest()


# ------------------------------------------------------------ md format


def test_md_format_laws():
    _, md = srd.run(load_example())
    assert md.startswith("# Selector Repair Diff — ")
    assert "- repairs: 8 · adopted: 4 · review: 2 · rejected: 1 · " \
           "unchanged: 1 · tier upgrades: 5" in md
    for rid in ("s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8"):
        assert f"### {rid} — " in md
    # before/after code spans + tier + confidence + verdict per repair
    assert "- before: `div.cta-btn > span:nth-child(2)` (css, rank 5)" in md
    assert "- after: `page.getByRole('button', { name: 'Complete order' })`" \
           " (role, rank 1)" in md
    assert "- tier Δ: +4 (upgrade)" in md
    assert "- confidence: 93.0%" in md
    assert "- verdict: **adopt**" in md
    assert "| s7 | Cart badge | / | testid(4) | testid(4) | +0 | 100.0% |" \
           " unchanged |" in md
    assert md.endswith("\n") and "\n\n" not in md[-3:]


# ------------------------------------------------------------ CLI rc laws


def test_cli_rc_laws(tmp_path):
    p = subprocess.run([sys.executable, str(CLI), str(EXAMPLE)],
                       capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.startswith("# Selector Repair Diff")
    missing = subprocess.run([sys.executable, str(CLI), str(tmp_path / "no.json")],
                             capture_output=True, text=True)
    assert missing.returncode == 3 and missing.stderr.startswith("srd: bad_input")
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"title": "t", "repairs": [
        {"id": "s1", "element": "e", "page": "/", "before": "a",
         "before_strategy": "css", "after": "b", "after_strategy": "role",
         "confidence": 9.0}]}), encoding="utf-8")
    badrun = subprocess.run([sys.executable, str(CLI), str(bad)],
                            capture_output=True, text=True)
    assert badrun.returncode == 3 and "srd: bad_confidence_line_1" in badrun.stderr
