"""Wave 118 pins for scripts/heading_outline_depth_cli.py.

Five targeted tests, one per claim that separates this CLI from the two
standing heading auditors (W177 `check_a11y_headings.py`, W171
`check_heading_skip_links.py`): depth beyond the budget, level reachability
on outlines W177 refuses to judge, AT-invisible entries, aria-level
agreement, and the exit-code / determinism / SFW contract.

Fixtures are tiny strings written under pytest's tmp_path only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import heading_outline_depth_cli as mod  # noqa: E402


def _site(base: Path, pages: dict) -> Path:
    root = base / "site"
    root.mkdir(parents=True, exist_ok=True)
    for name, body in pages.items():
        (root / name).write_text(body, encoding="utf-8")
    return root


def _run(root: Path, *args: str) -> int:
    return mod.main(["--root", str(root), *args])


def _rep(root: Path, tmp_path: Path, *args: str) -> dict:
    out = tmp_path / ("rep-%s.json" % len(list(tmp_path.glob("rep-*.json"))))
    rc = _run(root, "--json-out", str(out), "--quiet", *args)
    assert out.exists(), f"no artifact written (rc={rc})"
    return json.loads(out.read_text(encoding="utf-8"))


def _codes(rep: dict) -> dict:
    tally: dict = {}
    for f in rep["findings"]:
        tally[f["code"]] = tally.get(f["code"], 0) + 1
    return tally


def _page(rep: dict, name: str) -> dict:
    return next(p for p in rep["pages"] if p["page"] == name)


def _page_codes(rep: dict, name: str) -> list:
    return sorted(f["code"] for f in rep["findings"] if f["page"] == name)


# 1. E1 depth: h4 -> h5 is ADJACENCY-LEGAL, so W177's law stays silent while
#    the page outgrows an H1-H4 budget. --max-depth moves the budget.
def test_depth_budget_fires_where_adjacency_cannot(tmp_path: Path) -> None:
    body = ("<html><body><h1>A</h1><h2>B</h2><h3>C</h3><h4>D</h4>"
            "<h5>E</h5><h5>F</h5></body></html>")
    root = _site(tmp_path, {"deep.html": body})
    rep = _rep(root, tmp_path)
    assert rep["census"]["adjacency_skips"] == 0        # W177 stays quiet
    assert _codes(rep) == {"E1": 2}
    assert rep["census"]["max_level"] == 5
    assert rep["summary"]["errors"] == 2
    assert _run(root, "--quiet") == 1
    wide = _rep(root, tmp_path, "--max-depth", "5")
    assert wide["findings"] == []                       # chain intact at 5
    assert _run(root, "--quiet", "--max-depth", "5") == 0


# 2. E2 reachability is independent of adjacency, in both directions.
#    (a) h2,h3 with NO h1: W177 gates its skip law on `if h1_count:` and so
#        never judges this outline at all -- yet h2 has no parent.
#    (b) h1,h2,h4,h3,h4: adjacency fires (h2->h4) but h3 exists somewhere,
#        so every level is reachable -- E2 correctly stays silent.
def test_level_reachability_is_not_adjacency(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "no-root.html": "<html><body><h2>A</h2><h3>B</h3></body></html>",
        "chain-ok.html": ("<html><body><h1>A</h1><h2>B</h2><h4>D</h4>"
                          "<h3>C</h3><h4>E</h4></body></html>"),
    })
    rep = _rep(root, tmp_path)
    nr = _page(rep, "no-root.html")
    assert nr["census"]["adjacency_skips"] == 0         # W177 judges nothing
    assert _page_codes(rep, "no-root.html") == ["E2"]   # h2 is unreachable
    ok = _page(rep, "chain-ok.html")
    assert ok["census"]["adjacency_skips"] == 1         # h2->h4 is W177's hit
    assert _page_codes(rep, "chain-ok.html") == []      # E2 silent: h3 exists
    e2 = [f for f in rep["findings"] if f["code"] == "E2"]
    assert len(e2) == 1 and "h1" in e2[0]["detail"]
    # census counters: the h1 census key is a string, and the no-h1 page must
    # be counted exactly once (a live bug this pin catches).
    c = rep["census"]
    assert c["documents"] == 2 and c["fragment_pages"] == 0
    assert c["pages_with_outline"] == 2
    assert c["pages_without_h1"] == 1
    assert c["by_level"] == {"h1": 1, "h2": 2, "h3": 2, "h4": 2}
    assert c["deepest_hist"] == {"3": 1, "4": 1}   # bare level keys
    assert c["max_level"] == 4
    assert c["errors"] == 1 and c["advisories"] == 0
    assert _page_codes(rep, "no-root.html") == ["E2"]


# 3. A1 visibility: an entry in a <dialog> or a hidden region never reaches
#    an AT user, so it is EXCLUDED from the outline the E-laws run on -- and
#    that exclusion changes the error outcome. W177 counts it either way.
def test_invisible_entries_are_excluded_and_reported(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "modal.html": ("<html><body><h1>A</h1><dialog><h2>M</h2></dialog>"
                       "<h4>D</h4></body></html>"),
        "tabs.html": ("<html><body><h1>A</h1><h2>B</h2>"
                      "<div hidden><h5>panel</h5></div></body></html>"),
    })
    rep = _rep(root, tmp_path)
    assert _codes(rep)["A1"] == 2
    modal = _page(rep, "modal.html")
    assert modal["census"]["entries_total"] == 3
    assert modal["census"]["entries_visible"] == 2
    assert modal["census"]["levels"] == {"h1": 1, "h4": 1}
    assert modal["census"]["adjacency_skips"] == 1      # h1->h4 once h2 drops
    assert _page_codes(rep, "modal.html") == ["A1", "E2"]
    tabs = _page(rep, "tabs.html")
    assert tabs["census"]["max_level"] == 2             # AT never sees the h5
    assert _page_codes(rep, "tabs.html") == ["A1"]      # so no E1 breach


# 4. A2 aria-level: the EXPOSED level is what the outline is measured on, so
#    <h2 aria-level="4"> breaches reachability even though the source reads
#    h2; role="heading" without aria-level leaves the level uncontrolled.
def test_aria_level_overrides_the_tag_level(tmp_path: Path) -> None:
    root = _site(tmp_path, {
        "aria.html": ('<html><body><h1>A</h1>'
                      '<h2 aria-level="4">B</h2></body></html>'),
        "role.html": ('<html><body><h1>A</h1>'
                      '<div role="heading">B</div></body></html>'),
    })
    rep = _rep(root, tmp_path)
    assert _codes(rep)["A2"] == 2
    aria = _page(rep, "aria.html")
    assert aria["census"]["levels"] == {"h1": 1, "h4": 1}   # exposed, not written
    assert _page_codes(rep, "aria.html") == ["A2", "E2"]
    role = _page(rep, "role.html")
    assert role["census"]["levels"] == {"h1": 1}
    assert role["census"]["entries_visible"] == 2
    a2 = [f["detail"] for f in rep["findings"] if f["code"] == "A2"]
    assert any('aria-level="4"' in d for d in a2)
    assert any("browser default" in d for d in a2)


# 5. The contract: exit codes, E1/E2 independence, determinism, faults, and
#    SFW fail-closed with nothing written.
def test_exit_codes_determinism_and_sfw_fail_closed(tmp_path: Path) -> None:
    clean = _site(tmp_path, {"a.html": (
        "<html><body><h1>A</h1><h2>B</h2><h3>C</h3></body></html>")})
    assert _run(clean, "--quiet") == 0
    dirty = _site(tmp_path / "d", {"b.html": (
        "<html><body><h1>A</h1><h2>B</h2><h5>D</h5></body></html>")})
    assert _run(dirty, "--quiet") == 1
    # Widening the budget kills E1 but h4 exists nowhere, so E2 survives:
    # the two depth laws are not one law with a dial.
    assert _run(dirty, "--quiet", "--max-depth", "5") == 1
    assert _codes(_rep(dirty, tmp_path / "d", "--max-depth", "5")) == {"E2": 1}
    advisory_only = _site(tmp_path / "a2", {"c.html": (
        "<html><body><h1>A</h1><h2>B</h2>"
        "<template><h3>T</h3></template></body></html>")})
    assert _codes(_rep(advisory_only, tmp_path / "a2")) == {"A1": 1}
    assert _run(advisory_only, "--quiet") == 0           # advisory is not rc 1
    assert _run(advisory_only, "--quiet", "--strict-advisories") == 1

    first = tmp_path / "r1.json"
    second = tmp_path / "r2.json"
    assert _run(dirty, "--json-out", str(first), "--quiet") == 1
    assert _run(dirty, "--json-out", str(second), "--quiet") == 1
    assert first.read_bytes() == second.read_bytes()      # deterministic

    assert _run(tmp_path / "missing", "--quiet") == 2     # bad root
    assert _run(dirty, "--quiet", "--max-depth", "9") == 2  # bad budget

    nsfw = _site(tmp_path / "s", {"x.html": (
        "<html><body><h1>A nude title</h1></body></html>")})
    md = tmp_path / "s.md"
    js = tmp_path / "s.json"
    assert _run(nsfw, "--quiet", "--md-out", str(md),
                "--json-out", str(js)) == 3
    assert not md.exists() and not js.exists()            # nothing written
    with pytest.raises(mod.SfwViolation):
        mod.audit(nsfw, 4, [], 0)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
