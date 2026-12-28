#!/usr/bin/env python3
"""Offline tests for scripts/portfolio_link_graph_cli.py (W475).

Tiny tmp_path fixtures only — no live site, no network, no wall clock.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import portfolio_link_graph_cli as plc  # noqa: E402


def page(root: Path, rel: str, hrefs: list[str], ids: str = "") -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    anchors = "".join(f'<a href="{h}">{h}</a>' for h in hrefs)
    p.write_text(f"<html><head><title>t</title></head><body>{ids}{anchors}</body></html>", encoding="utf-8")


def audit(root: Path, *argv: str) -> tuple[int, dict]:
    import io
    from contextlib import redirect_stdout

    buf = io.StringIO()
    with redirect_stdout(buf):
        code = plc.main(["--site-root", str(root), "--json", *argv])
    return code, json.loads(buf.getvalue()) if buf.getvalue().strip() else {}


# ---------------------------------------------------------------- clean


def test_clean_mini_site_rc0(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["a.html", "b.html"])
    page(tmp_path, "a.html", ["index.html", "b.html"])
    page(tmp_path, "b.html", ["index.html", "a.html"])
    code, payload = audit(tmp_path)
    assert code == 0
    assert payload["findings"] == []
    assert payload["stats"]["pages"] == 3
    assert payload["stats"]["orphans"] == 0
    assert payload["schema"] == plc.SCHEMA


# ---------------------------------------------------------------- G1


def test_g1_dead_target_is_error(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["nope.html"])
    code, payload = audit(tmp_path)
    assert code == 1
    laws = [f["law"] for f in payload["findings"]]
    assert "G1_dead_target" in laws
    assert payload["stats"]["dead_targets"] == 1


def test_g1_dead_edge_does_not_rescue_orphan(tmp_path: Path) -> None:
    # b.html exists but the only reference to it is mis-pathed -> dead
    page(tmp_path, "index.html", ["wrong/b.html"])
    page(tmp_path, "b.html", ["index.html"])
    code, payload = audit(tmp_path)
    g2 = [f for f in payload["findings"] if f["law"] == "G2_orphan_page"]
    assert [f["page"] for f in g2] == ["b.html"]


def test_query_and_fragment_stripped_before_existence(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["a.html?x=1#frag"])
    page(tmp_path, "a.html", ["index.html"])
    code, payload = audit(tmp_path)
    assert code == 0
    assert payload["stats"]["live_edges"] == 2


def test_percent_decoded_fallback_live_edge(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["my%20page.html"])
    page(tmp_path, "my page.html", ["index.html"])
    code, payload = audit(tmp_path)
    assert code == 0
    assert payload["stats"]["dead_targets"] == 0


def test_root_escape_census_not_g1(tmp_path: Path) -> None:
    page(tmp_path, "sub/deep/index2.html", ["../../../../outside.html"])
    page(tmp_path, "index.html", ["sub/deep/index2.html"])
    (tmp_path.parent / "outside.html").write_text("<html></html>", encoding="utf-8")
    code, payload = audit(tmp_path)
    assert payload["stats"]["root_escape_census"] == 1
    assert payload["stats"]["dead_targets"] == 0  # W247 owns the escape law


def test_dir_link_with_index_resolves_page(tmp_path: Path) -> None:
    (tmp_path / "oss-tools" / "tool").mkdir(parents=True)
    (tmp_path / "oss-tools" / "tool" / "index.html").write_text(
        "<html><body><a href='../../index.html'>back</a></body></html>", encoding="utf-8"
    )
    page(tmp_path, "index.html", ["oss-tools/tool/"])
    code, payload = audit(tmp_path)
    assert code == 0  # dir link resolved: no G1; only G3/G4 warns, which stay rc0
    assert payload["stats"]["pages"] == 2
    assert payload["stats"]["dead_targets"] == 0


def test_dir_link_readme_only_is_dead_with_census(tmp_path: Path) -> None:
    # Raw Pages artifact + .nojekyll: /dir/ with only README.md 404s
    # (live-probed 2026-12-28) -> G1, plus a portability census.
    d = tmp_path / "oss-tools" / "tool"
    d.mkdir(parents=True)
    (d / "README.md").write_text("# tool", encoding="utf-8")
    page(tmp_path, "index.html", ["oss-tools/tool/"])
    code, payload = audit(tmp_path)
    assert code == 1
    assert payload["stats"]["dead_targets"] == 1
    assert payload["stats"]["dir_readme_no_index_census"] == 1
    g1 = [f for f in payload["findings"] if f["law"] == "G1_dead_target"]
    assert g1 and "dir without index.html" in g1[0]["detail"]


def test_dir_link_no_index_no_readme_is_dead(tmp_path: Path) -> None:
    (tmp_path / "emptydir").mkdir()
    page(tmp_path, "index.html", ["emptydir/"])
    code, payload = audit(tmp_path)
    assert code == 1
    assert payload["stats"]["dead_targets"] == 1
    assert payload["stats"]["dir_readme_no_index_census"] == 0


# ---------------------------------------------------------------- G2


def test_g2_orphan_page(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["a.html"])
    page(tmp_path, "a.html", ["index.html"])
    page(tmp_path, "lonely.html", ["index.html"])  # out-edges don't count inbound
    code, payload = audit(tmp_path)
    assert code == 1
    assert [f["page"] for f in payload["findings"] if f["law"] == "G2_orphan_page"] == ["lonely.html"]


def test_entry_zero_inbound_exempt(tmp_path: Path) -> None:
    page(tmp_path, "index.html", [])
    code, payload = audit(tmp_path)
    assert not [f for f in payload["findings"] if f["law"] == "G2_orphan_page"]
    # index has zero out edges but is the entry: G3 exempts it too
    assert not [f for f in payload["findings"] if f["law"] == "G3_sink_page"]


def test_self_edge_excluded_from_inbound(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["index.html", "a.html"])
    page(tmp_path, "a.html", ["a.html", "index.html"])
    code, payload = audit(tmp_path)
    assert code == 0
    assert payload["stats"]["live_edges"] == 2  # only cross edges


# ---------------------------------------------------------------- G3/G4/G5


def test_g3_sink_page(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["a.html", "b.html"])
    page(tmp_path, "a.html", ["index.html", "b.html"])
    page(tmp_path, "b.html", [])  # reachable dead-end
    code, payload = audit(tmp_path)
    assert code == 0  # warns don't fail by default
    g3 = [f for f in payload["findings"] if f["law"] == "G3_sink_page"]
    assert [f["page"] for f in g3] == ["b.html"]


def test_g4_single_source(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["a.html", "b.html"])
    page(tmp_path, "a.html", ["index.html", "b.html"])
    page(tmp_path, "b.html", ["index.html"])  # a inbound: index only; b inbound: index+a
    code, payload = audit(tmp_path)
    g4 = [f for f in payload["findings"] if f["law"] == "G4_single_source_page"]
    assert len(g4) == 1 and g4[0]["page"] == "a.html" and g4[0]["target"] == "index.html"


def test_g5_deep_page_and_max_depth_flag(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["a.html"])
    page(tmp_path, "a.html", ["index.html", "b.html"])
    page(tmp_path, "b.html", ["a.html", "c.html"])
    page(tmp_path, "c.html", ["b.html", "d.html"])
    page(tmp_path, "d.html", ["c.html"])  # depth 4
    code, payload = audit(tmp_path, "--max-depth", "3")
    g5 = [f for f in payload["findings"] if f["law"] == "G5_deep_page"]
    assert [f["page"] for f in g5] == ["d.html"]
    code2, payload2 = audit(tmp_path, "--max-depth", "5")
    assert not [f for f in payload2["findings"] if f["law"] == "G5_deep_page"]
    assert code2 == 0


def test_orphans_unreachable_get_no_g3_g4(tmp_path: Path) -> None:
    # orphan component: x<->y, never reachable from index -> G2 only, no G3/G4
    page(tmp_path, "index.html", ["a.html"])
    page(tmp_path, "a.html", ["index.html"])
    page(tmp_path, "x.html", ["y.html"])
    page(tmp_path, "y.html", ["x.html"])  # mutual island: each indeg 1 but unreachable
    code, payload = audit(tmp_path)
    g2 = {f["page"] for f in payload["findings"] if f["law"] == "G2_orphan_page"}
    assert g2 == {"x.html", "y.html"}
    # a.html legitimately fires G4 (indeg 1 from index); the ISLAND pages must not
    island = [f for f in payload["findings"] if f["page"] in ("x.html", "y.html")]
    assert {f["law"] for f in island} == {"G2_orphan_page"}
    assert payload["stats"]["components"] == 2


# ---------------------------------------------------------------- CLI laws


def test_strict_promotes_warns_to_rc1(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["a.html"])
    page(tmp_path, "a.html", ["index.html"])  # a.html is G4 single-source (indeg 1)
    code, _ = audit(tmp_path)
    assert code == 0
    code_s, _ = audit(tmp_path, "--strict")
    assert code_s == 1


def test_rc2_missing_root(tmp_path: Path) -> None:
    code = plc.main(["--site-root", str(tmp_path / "nope"), "--json"])
    assert code == 2


def test_rc2_max_depth_below_one(tmp_path: Path) -> None:
    page(tmp_path, "index.html", [])
    assert plc.main(["--site-root", str(tmp_path), "--max-depth", "0", "--json"]) == 2


def test_rc2_bad_entry(tmp_path: Path) -> None:
    page(tmp_path, "index.html", [])
    code, payload = audit(tmp_path, "--entry", "missing.html")
    assert code == 1  # G1 law fires: entry not found
    assert any("entry page not found" in f["detail"] for f in payload["findings"])


def test_external_and_fragment_refs_never_edges(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["https://example.com/x.html", "mailto:a@b.c", "#top", "a.html"])
    page(tmp_path, "a.html", ["index.html"])
    code, payload = audit(tmp_path)
    assert code == 0
    assert payload["stats"]["dead_targets"] == 0
    assert payload["stats"]["live_edges"] == 2


def test_nonhtml_live_edge_no_graph(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["style.css"])
    (tmp_path / "style.css").write_text("body{}", encoding="utf-8")
    code, payload = audit(tmp_path)
    assert code == 0  # css is a live file edge, not an orphan HTML page
    assert payload["stats"]["live_edges"] == 0


def test_json_determinism(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["a.html", "b.html"])
    page(tmp_path, "a.html", ["index.html", "b.html"])
    page(tmp_path, "b.html", ["index.html"])
    _, p1 = audit(tmp_path)
    _, p2 = audit(tmp_path)
    assert json.dumps(p1, sort_keys=True) == json.dumps(p2, sort_keys=True)


def test_findings_sorted_deterministically(tmp_path: Path) -> None:
    for n in "edcba":
        page(tmp_path, f"{n}.html", ["index.html"])
    page(tmp_path, "index.html", [f"{c}.html" for c in "abcde"])
    _, payload = audit(tmp_path)
    keys = [(f["law"], f["page"], f["target"]) for f in payload["findings"]]
    assert keys == sorted(keys)


def test_out_file_written(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["a.html"])
    page(tmp_path, "a.html", ["index.html"])
    out = tmp_path / "reports" / "lg.md"
    code = plc.main(["--site-root", str(tmp_path), "--out", str(out)])
    assert code == 0
    assert out.read_text(encoding="utf-8").startswith("# Portfolio link graph audit")


def test_depth_histogram_and_top_lists(tmp_path: Path) -> None:
    page(tmp_path, "index.html", ["a.html", "a.html"])
    page(tmp_path, "a.html", ["index.html"])
    _, payload = audit(tmp_path)
    st = payload["stats"]
    assert st["depth_histogram"] == {"0": 1, "1": 1}
    # 1-1 tie: lists sort by (-degree, name) — deterministic name order
    assert st["top_inbound"][0] == {"page": "a.html", "in": 1}
    assert st["top_outbound"][0] == {"page": "a.html", "out": 1}
