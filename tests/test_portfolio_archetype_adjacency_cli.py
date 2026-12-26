"""Pins for scripts/portfolio_archetype_adjacency_cli.py (Wave 354).

Behavioural laws only: adjacency (spec §3 / §6.1 gate 1), the A5 H3 ban
(§2), the declared-claim cross-check (§3), section isolation, exit codes,
and spec-table parsing against the real draft.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import portfolio_archetype_adjacency_cli as mod  # noqa: E402

SPEC = (Path(__file__).resolve().parent.parent.parent / "docs" /
        "PORTFOLIO-DIVERSE-H3-VIDEO-UPGRADE-2026-12-26.md")


def _codes(res: dict) -> list:
    return sorted(f["code"] for f in res["findings"])


def _sec(res: dict, name: str) -> dict:
    return next(s for s in res["sections"] if s["section"] == name)


# 1. The real §3 draft: 24 videos + 8 hooks, 0 adjacent repeats, and TWO
#    genuine defects the draft ships -- kv-slo-bench-hook-12s is mapped to
#    A5 in an H3-rendered section (§2 bans that), and the declared
#    distribution says A4x7 while its own table has 5. Pinned so a future
#    draft edit that silently repairs either one is visible.
def test_real_spec_draft_findings() -> None:
    sections, declared = mod.parse_spec(SPEC.read_text(encoding="utf-8"))
    res = mod.build(sections, declared)
    assert _sec(res, "videos")["clips"] == 24
    assert _sec(res, "hooks")["clips"] == 8
    assert res["counts"]["adjacent_repeats"] == 0
    assert res["counts"]["adjacent_pairs"] == 30
    assert _codes(res) == ["declared_distribution_mismatch",
                           "h3_banned_archetype"]
    assert _sec(res, "videos")["census"]["A4"] == 5
    assert declared["distribution"]["A4"] == 7
    assert res["exit_code"] == 1


# 2. Adjacency is display order, both directions: a repeat in the MIDDLE
#    of a deck fires once and reports the two neighbours, while the same
#    archetype at the two ENDS of a deck is not adjacency at all.
def test_adjacency_is_middle_only_and_bidirectional() -> None:
    mid = mod.build({"videos": [
        {"slug": "a", "archetype": "A1"},
        {"slug": "b", "archetype": "A2"},
        {"slug": "c", "archetype": "A2"},
        {"slug": "d", "archetype": "A3"},
    ]})
    assert mid["counts"]["code_adjacent_repeat"] == 1
    assert _sec(mid, "videos")["max_run"] == 2
    detail = next(f["detail"] for f in mid["findings"]
                  if f["code"] == "adjacent_repeat")
    assert "'b'" in detail and "'c'" in detail and "A2" in detail

    ends = mod.build({"videos": [
        {"slug": "a", "archetype": "A1"},
        {"slug": "b", "archetype": "A2"},
        {"slug": "c", "archetype": "A1"},
    ]})
    assert ends["clean"] and ends["exit_code"] == 0


# 3. A5 law (§2): SEVERE in an H3/hook section, legal in a videos section.
#    The hook map's "all 8 archetypes once each" claim is exactly what the
#    ban catches.
def test_a5_banned_in_h3_sections_only() -> None:
    hook = mod.build({"hooks": [{"slug": "x", "archetype": "A5"}]})
    assert _codes(hook) == ["h3_banned_archetype"]
    assert hook["exit_code"] == 1

    vid = mod.build({"videos": [{"slug": "x", "archetype": "A5"}]})
    assert vid["clean"] and vid["exit_code"] == 0


# 4. Sections are audited independently: identical archetypes across
#    section boundaries are never adjacency (spec §6.1 gate 1 runs each
#    list on its own).
def test_sections_are_isolated() -> None:
    res = mod.build({"videos": [{"slug": "a", "archetype": "A4"}],
                     "hooks": [{"slug": "b", "archetype": "A4"}]})
    assert res["counts"]["adjacent_repeats"] == 0
    assert res["counts"]["adjacent_pairs"] == 0
    assert res["clean"]


# 5. Declared claims are cross-checked against the deck's own rows: a
#    sequence drift reports the FIRST diverging position, and a
#    distribution drift names the archetype and both counts.
def test_declared_sequence_and_distribution_drift() -> None:
    deck = {"videos": [{"slug": "a", "archetype": "A1"},
                       {"slug": "b", "archetype": "A2"},
                       {"slug": "c", "archetype": "A3"}]}
    res = mod.build(deck, {"sequence": ["A1", "A2", "A6"],
                           "distribution": {"A1": 1, "A2": 2}})
    seq = next(f for f in res["findings"]
               if f["code"] == "declared_sequence_mismatch")
    dist = next(f for f in res["findings"]
                if f["code"] == "declared_distribution_mismatch")
    assert "position 2" in seq["detail"] and "A6" in seq["detail"]
    assert "A2 declared 2 vs table 1" in dist["detail"]
    assert mod.SEVERITY["declared_sequence_mismatch"] == "SEVERE"
    assert mod.SEVERITY["declared_distribution_mismatch"] == "MILD"

    ok = mod.build(deck, {"sequence": ["A1", "A2", "A3"],
                          "distribution": {"A1": 1, "A2": 1, "A3": 1}})
    assert ok["clean"]


# 6. Content laws: unknown archetype outside A1..A8, missing archetype, and
#    duplicate slug are each SEVERE, and a missing archetype never also
#    fires an adjacency repeat (nothing to compare).
def test_content_laws() -> None:
    res = mod.build({"videos": [
        {"slug": "a", "archetype": "A9"},
        {"slug": "b"},
        {"slug": "b", "archetype": "A1"},
    ]})
    assert _codes(res) == ["duplicate_slug", "missing_archetype",
                           "unknown_archetype"]
    assert res["counts"]["adjacent_repeats"] == 0
    assert res["exit_code"] == 1


# 7. Contract: exit codes, fail-closed shape errors, determinism, and
#    nothing written to disk without --out.
def test_contract_exit_codes_and_no_writes(tmp_path: Path,
                                           capsys: pytest.CaptureFixture
                                           ) -> None:
    manifest = tmp_path / "m.json"
    manifest.write_text(json.dumps({"videos": [
        {"slug": "a", "archetype": "A1"},
        {"slug": "b", "archetype": "A2"}]}), encoding="utf-8")
    assert mod.main(["--manifest", str(manifest)]) == 0
    assert capsys.readouterr().out.startswith("# Portfolio Archetype")

    bad = tmp_path / "bad.json"
    bad.write_text('{"videos": {"a": 1}}', encoding="utf-8")
    assert mod.main(["--manifest", str(bad)]) == 2
    assert mod.MARKER in capsys.readouterr().err

    assert mod.main(["--manifest", str(tmp_path / "nope.json")]) == 2
    assert mod.main([]) == 2
    assert sorted(tmp_path.iterdir()) == sorted([manifest, bad])

    a = mod.build(mod.parse_manifest(json.loads(json.dumps(mod.BUILTIN))))
    b = mod.build(mod.parse_manifest(json.loads(json.dumps(mod.BUILTIN))))
    assert a == b
    assert mod.main(["--selfcheck"]) == 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
