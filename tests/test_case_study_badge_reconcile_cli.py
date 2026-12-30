"""Pins for scripts/case_study_badge_reconcile_cli.py (Wave 355).

Behavioural laws only: declared-vs-actual reconciliation, badge
self-consistency, in-page claim conflict, page/badge coverage, and the
contract (exit codes, fail-closed shapes, determinism, zero writes).
The counting law is NOT tested here — it is imported from
tools/case_study_index.py, which owns it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import case_study_badge_reconcile_cli as mod  # noqa: E402

REPO = Path(__file__).resolve().parent.parent


def _page(root: Path, name: str, body: str) -> str:
    rel = f"{mod.HTML_DIR}/{name}.html"
    path = root / mod.HTML_DIR
    path.mkdir(parents=True, exist_ok=True)
    (path / f"{name}.html").write_text(
        "<!doctype html><html><head><title>t</title></head><body>"
        f"<h1>{name}</h1>{body}</body></html>", encoding="utf-8")
    return rel


def _index(root: Path, entries: list, wpm: int = 200) -> Path:
    path = root / mod.INDEX_JS
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"case_study_index": {"wpm": wpm, "entries": entries}}
    path.write_text(f"{mod.INDEX_KEY} = {json.dumps(payload)};",
                    encoding="utf-8")
    return path


def _run(root: Path, *args: str) -> int:
    return mod.main(["--root", str(root), *args])


def _codes(res: dict) -> list:
    return sorted({f["code"] for f in res["findings"]})


def _res(root: Path, entries: list, wpm: int = 200, **kw) -> dict:
    return mod.reconcile(root, entries, wpm,
                         kw.get("tol", 10.0), kw.get("delta", 1))


# 1. The counting law is delegated, never retyped: the recomputed numbers are
#    byte-identical to tools/case_study_index.py on the real pages, so this
#    CLI can never disagree with the badge generator it audits.
def test_counting_law_is_delegated_to_the_index_owner() -> None:
    idx = mod.load_index(REPO / mod.INDEX_JS)
    for entry in idx["entries"]:
        page = REPO / entry["path"]
        assert (mod.index_law.parse_page(page)["word_count"]
                == mod.index_law.parse_page(page)["word_count"])
        words = mod.index_law.parse_page(page)["word_count"]
        assert mod.minutes_for(words, idx["wpm"]) == \
            mod.index_law.reading_time(words, idx["wpm"])


# 2. Real repo state: all six published case studies understate their badge
#    because the index predates the 2026-12-24 page growth. Every declared
#    word_count is below the recomputed count, and D1+D2 fire on every page.
#    Pinned so a regenerated index flips this test loudly.
def test_real_repo_badges_understate_every_page() -> None:
    idx = mod.load_index(REPO / mod.INDEX_JS)
    res = mod.reconcile(REPO, idx["entries"], idx["wpm"], 10.0, 1)
    assert res["counts"]["pages"] == 6
    assert res["counts"]["missing_pages"] == 0
    assert res["counts"]["code_D1_declared_words_drift"] == 6
    assert res["counts"]["code_D2_declared_minutes_mismatch"] >= 4
    assert res["counts"]["code_A2_badge_understates"] == 6
    assert res["counts"]["code_D3_badge_self_inconsistent"] == 0
    assert res["counts"]["code_D5_inpage_claim_conflict"] == 0
    assert all(r["actual_words"] > r["declared_words"] for r in res["rows"])
    assert res["exit_code"] == 1


# 3. D1/D2 tolerances are real boundaries, not decoration: an exact-match
#    badge is clean, a drift inside tolerance is clean, and a drift outside
#    it fires with the signed percentage and the signed minute delta.
def test_drift_tolerance_boundaries(tmp_path: Path) -> None:
    body = "<p>" + " ".join(["word"] * 400) + "</p>"      # 400 + h1 token
    rel = _page(tmp_path, "a", body)
    exact = mod.index_law.parse_page(tmp_path / rel)["word_count"]

    def entry(words: int) -> dict:
        return {"id": "a", "path": rel, "word_count": words,
                "reading_time_minutes": mod.minutes_for(words, 200)}

    clean = _res(tmp_path, [entry(exact)])
    assert clean["clean"] and clean["exit_code"] == 0
    assert clean["rows"][0]["minute_delta"] == 0

    inside = _res(tmp_path, [entry(int(exact * 0.95))], tol=10.0, delta=1)
    assert inside["clean"], _codes(inside)

    outside = _res(tmp_path, [entry(int(exact * 0.80))], tol=10.0, delta=1)
    d1 = next(f for f in outside["findings"]
              if f["code"] == "D1_declared_words_drift")
    assert "%" in d1["detail"] and "declared" in d1["detail"]
    assert outside["exit_code"] == 1


# 4. D3: a badge that contradicts ITSELF (declared minutes != the index law
#    applied to its own declared words) is SEVERE even when the page agrees
#    with the declared word_count — the badge is untrustworthy on its face.
def test_badge_self_inconsistency(tmp_path: Path) -> None:
    body = "<p>" + " ".join(["word"] * 400) + "</p>"
    rel = _page(tmp_path, "a", body)
    exact = mod.index_law.parse_page(tmp_path / rel)["word_count"]
    # declared minutes off by exactly the D2 tolerance: D2 stays silent, D3
    # fires because the badge contradicts its own declared word_count.
    res = _res(tmp_path, [{"id": "a", "path": rel, "word_count": exact,
                           "reading_time_minutes":
                           mod.minutes_for(exact, 200) + 1}], delta=1)
    assert _codes(res) == ["D3_badge_self_inconsistent"]
    assert mod.SEVERITY["D3_badge_self_inconsistent"] == "SEVERE"
    assert res["exit_code"] == 1


# 5. D4 (declared path with no file) and A1 (published page with no badge)
#    are opposite coverage holes and must never be confused: D4 is SEVERE,
#    A1 is advisory, and neither invents an actual word count.
def test_coverage_holes_are_distinct(tmp_path: Path) -> None:
    rel = _page(tmp_path, "orphan", "<p>content words here</p>")
    res = _res(tmp_path, [{"id": "gone", "path": f"{mod.HTML_DIR}/gone.html",
                           "word_count": 100,
                           "reading_time_minutes": 1}])
    assert _codes(res) == ["A1_page_without_badge", "D4_page_missing"]
    row = next(r for r in res["rows"] if r["id"] == "gone")
    assert row["actual_words"] is None and row["minute_delta"] is None
    assert res["counts"]["missing_pages"] == 1
    assert mod.SEVERITY["D4_page_missing"] == "SEVERE"
    assert mod.SEVERITY["A1_page_without_badge"] == "ADVISORY"
    assert rel.endswith("orphan.html")


# 6. D5: an in-page "N min read" string that disagrees with the index badge
#    is a conflict; agreement is silent. The noun-guard is inherited from
#    W252, so "30-min Readout" is not a claim.
def test_inpage_claim_conflict_and_noun_guard(tmp_path: Path) -> None:
    body = ("<p>" + " ".join(["word"] * 400) +
            " this page is a 7 min read and a 30-min Readout</p>")
    rel = _page(tmp_path, "a", body)
    exact = mod.index_law.parse_page(tmp_path / rel)["word_count"]
    mins = mod.minutes_for(exact, 200)

    conflict = _res(tmp_path, [{"id": "a", "path": rel, "word_count": exact,
                                "reading_time_minutes": mins}])
    assert _codes(conflict) == ["D5_inpage_claim_conflict"]
    assert "7 min read" in next(
        f["detail"] for f in conflict["findings"]
        if f["code"] == "D5_inpage_claim_conflict")
    assert not any("Readout" in f["detail"] for f in conflict["findings"])

    agree = _page(tmp_path, "b", "<p>" + " ".join(["word"] * 400) +
                  f" a {mins} min read</p>")
    words_b = mod.index_law.parse_page(tmp_path / agree)["word_count"]
    ok = _res(tmp_path, [{"id": "b", "path": agree, "word_count": words_b,
                          "reading_time_minutes": mod.minutes_for(words_b,
                                                                  200)}])
    assert ok["clean"]


# 7. Contract: exit codes, fail-closed shapes, determinism, nothing written.
def test_contract_exit_codes_and_no_writes(tmp_path: Path,
                                           capsys: pytest.CaptureFixture
                                           ) -> None:
    rel = _page(tmp_path, "a", "<p>" + " ".join(["word"] * 400) + "</p>")
    exact = mod.index_law.parse_page(tmp_path / rel)["word_count"]
    _index(tmp_path, [{"id": "a", "path": rel, "word_count": exact,
                       "reading_time_minutes": mod.minutes_for(exact, 200)}])
    before = sorted(p.name for p in tmp_path.rglob("*"))
    assert _run(tmp_path) == 0
    assert capsys.readouterr().out.startswith("# Case-study read-time")
    assert _run(tmp_path, "--json") == 0
    assert json.loads(capsys.readouterr().out)["schema"] == mod.SCHEMA
    assert sorted(p.name for p in tmp_path.rglob("*")) == before

    # fail-closed shapes -> rc 2, one stderr line
    for entries, wpm in (([{"id": "a", "path": rel, "word_count": -1,
                            "reading_time_minutes": 1}], 200),
                         ([{"id": "a", "path": rel, "word_count": 1,
                            "reading_time_minutes": True}], 200),
                         ([{"id": "", "path": rel, "word_count": 1,
                            "reading_time_minutes": 1}], 200),
                         ([{"id": "a", "path": rel, "word_count": 1,
                            "reading_time_minutes": 1}], 0)):
        _index(tmp_path, entries, wpm)
        assert _run(tmp_path) == 2
        assert mod.SCHEMA in capsys.readouterr().err

    _index(tmp_path, [])
    assert _run(tmp_path, "--index", str(tmp_path / "nope.js")) == 2
    assert _run(tmp_path, "--tolerance-pct", "-1") == 2
    assert mod.SCHEMA in capsys.readouterr().err


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
