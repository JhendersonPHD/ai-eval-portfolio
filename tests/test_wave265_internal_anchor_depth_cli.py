"""Wave 265 — internal_anchor_depth_cli laws (D1, A1-A3, edge model, InputLaw)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parent.parent / "scripts"
          / "internal_anchor_depth_cli.py")
spec = importlib.util.spec_from_file_location("iad", SCRIPT)
iad = importlib.util.module_from_spec(spec)
sys.modules["iad"] = iad
spec.loader.exec_module(iad)


def page(tmp_path, name, body):
    p = tmp_path / "site" / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<html><body>%s</body></html>" % body, encoding="utf-8")
    return p


def a(href):
    return '<a href="%s">x</a>' % href


def run(tmp_path, *argv):
    return iad.main(["--repo", str(tmp_path), *argv])


def payload(tmp_path, *argv):
    out = tmp_path / "r.json"
    rc = run(tmp_path, "--json-out", str(out), *argv)
    return rc, json.loads(out.read_text())


def test_depth_laws_d1_a1_a2(tmp_path):
    """BFS shortest depth, D1 ceiling, A1 orphan, A2 single-inbound."""
    page(tmp_path, "index.html", a("one.html") + a("one.html"))
    page(tmp_path, "one.html", a("two.html"))
    page(tmp_path, "two.html", a("three.html"))
    page(tmp_path, "three.html", a("four.html"))
    page(tmp_path, "four.html", "")            # depth 4 -> D1
    page(tmp_path, "orphan.html", "")          # A1
    rc, data = payload(tmp_path)
    assert rc == 1
    depth = {r["page"]: r["depth"] for r in data["pages"]}
    assert depth == {"index.html": 0, "one.html": 1, "two.html": 2,
                     "three.html": 3, "four.html": 4, "orphan.html": None}
    assert [f["page"] for f in data["findings"]] == ["four.html"]
    assert data["findings"][0]["rule"] == "D1 depth_exceeded"
    adv = {(f["rule"], f["page"]) for f in data["advisories"]}
    assert ("A1 orphan_page", "orphan.html") in adv
    # duplicate anchors collapse to one edge but keep the raw inbound count
    one = next(r for r in data["pages"] if r["page"] == "one.html")
    assert one["inbound"] == 2
    assert one["out_edges"] == 1
    assert data["census"]["edges"] == 4  # index->one, one->two, two->three, three->four
    assert data["histogram"]["unreachable"] == 1
    # --max-depth is a policy knob, not a fixed law
    rc, data = payload(tmp_path, "--max-depth", "4")
    assert rc == 0
    assert data["findings"] == []
    # advisories alone stay rc-neutral unless asked otherwise
    rc, _ = payload(tmp_path, "--max-depth", "9", "--strict-advisories")
    assert rc == 1


def test_edge_model_resolution_and_skips(tmp_path):
    """suffixes, dir-index, percent-decode, root-escape, comments, classes."""
    page(tmp_path, "index.html",
         a("sub/index.html#frag") + a("sp%20ace.html?q=1")
         + a("sub/") + a("../outside.html") + a("#top")
         + a("mailto:x@y.z") + a("https://example.com/")
         + a("' + tool.walk + '") + a("data:text/html,x")
         + "<!-- %s -->" % a("commented.html") + a("self.html"))
    page(tmp_path, "sub/index.html", "")
    page(tmp_path, "sp ace.html", "")
    page(tmp_path, "self.html", "")
    rc, data = payload(tmp_path)
    assert rc == 0
    depth = {r["page"]: r["depth"] for r in data["pages"]}
    assert depth["sub/index.html"] == 1      # '#frag' stripped + dir-index
    assert depth["sp ace.html"] == 1         # %20 decoded, ?query stripped
    assert depth["self.html"] == 1
    assert "commented.html" not in depth     # commented-out anchor is no edge
    assert data["skipped"]["self"] == 1
    assert data["skipped"]["mailto"] == 1
    assert data["skipped"]["https"] == 1
    assert data["skipped"]["data"] == 1
    assert data["skipped"]["js-expression"] == 1
    assert data["skipped"]["unresolved_or_escaped"] == 1  # ../outside.html


def test_input_law_rc2(tmp_path):
    """bad repo / root / entry / max-depth / empty corpus all return 2."""
    assert run(tmp_path, "--root", "nope") == 2
    assert iad.main(["--repo", str(tmp_path / "missing")]) == 2
    assert run(tmp_path) == 2                              # zero HTML pages
    page(tmp_path, "index.html", "")
    assert run(tmp_path, "--entry", "absent.html") == 2
    assert run(tmp_path, "--max-depth", "-1") == 2
    assert run(tmp_path) == 0


def test_live_corpus_and_determinism(tmp_path):
    """Live site/: entry exists, edge/skip counts positive, byte-identical runs."""
    live = iad.REPO / "site"
    assert (live / "index.html").is_file()
    out1, out2 = tmp_path / "a.json", tmp_path / "b.json"
    rc = iad.main(["--json-out", str(out1)])
    iad.main(["--json-out", str(out2)])
    assert out1.read_bytes() == out2.read_bytes()
    data = json.loads(out1.read_text())
    assert rc in (0, 1)
    assert data["census"]["pages"] == len(list(live.rglob("*.html")))
    assert data["census"]["reachable"] > 0
    assert data["census"]["edges"] > 0
    # every reachable page's depth is the BFS-consistent minimum over its inbound
    edges, _skipped, _inbound = iad.build_graph(iad.select_pages(live), live)
    depths = iad.bfs_depths(edges, "index.html")
    for row in data["pages"]:
        assert row["depth"] == depths.get(row["page"])


def test_markdown_render_shape(tmp_path):
    """--md-out is written and carries the census/histogram/pages sections."""
    page(tmp_path, "index.html", a("one.html"))
    page(tmp_path, "one.html", "")
    md = tmp_path / "r.md"
    assert run(tmp_path, "--md-out", str(md)) == 0
    text = md.read_text()
    for heading in ("## Census", "## Depth histogram", "## Pages by depth",
                    "## Findings", "## Advisories",
                    "## Skipped anchors by class"):
        assert heading in text
    assert "`one.html`" in text
