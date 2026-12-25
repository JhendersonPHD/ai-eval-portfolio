"""Pins for scripts/jsonld_node_summary_cli.py (Wave 324).

Five pins, each targeting a claim the CLI makes:

T1 depth-aware per-page node table: an ``@graph`` member stays depth 1
   (transparent container), an ``author``/``mainEntity`` property node is
   depth 2 — the rows W246's root+@graph walker never emits — with exact
   census, per-node json path, @id, name excerpt and property keys.
T2 the S1 identity law: one @id declared with DIFFERING @type sets across
   nodes/pages is an ERROR (JSON-LD 1.1 merges same-@id nodes), and the
   type-less node under a bare reference does not dilute it.
T3 the S2 advisory: a same-page redeclaration with an IDENTICAL type set
   is advisory-only (rc 0), and --strict turns it into rc 1.
T4 census-only boundaries: unparseable blocks, fragments, non-ld+json
   scripts and rawtext bodies never become rows or findings.
T5 exit-code ladder + determinism: rc 0 clean, rc 2 usage (missing root,
   no page matched, output inside the scanned root), rc 3 banned tree with
   nothing read, byte-identical md+json across runs.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import jsonld_node_summary_cli as cli  # noqa: E402


def _page(root: Path, name: str, blocks: str) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "<!doctype html>\n<html lang=\"en\">\n<head><title>t</title>\n"
        f"{blocks}\n</head>\n<body><h1>x</h1></body>\n</html>\n",
        encoding="utf-8")
    return path


def _ld(payload: object) -> str:
    body = payload if isinstance(payload, str) else json.dumps(payload)
    return f'<script type="application/ld+json">{body}</script>'


def _run(tmp: Path, name: str, blocks: str, argv=()):
    root = tmp / name
    _page(root, "index.html", blocks)
    return cli.main(["--root", str(root), "--quiet", *argv])


def test_t1_depth_aware_node_table(tmp_path: Path) -> None:
    root = tmp_path / "site"
    _page(root, "index.html", _ld({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "WebPage", "@id": "#page", "name": "Home",
             "url": "https://example.test/",
             "author": {"@type": "Person", "@id": "#me",
                        "name": "Ada Lovelace", "jobTitle": "Engineer"}},
            {"@type": "VideoObject", "name": "Explainer",
             "contentUrl": "https://example.test/v.mp4",
             "mainEntity": {"@type": "Question", "text": "Why?"}},
        ],
    }))
    payload = cli.scan(root)
    assert payload["schema"] == "ai-eval-portfolio/jsonld-node-summary/v1"
    assert payload["pages_scanned"] == 1
    assert payload["blocks"] == 1
    assert payload["nodes"] == 4
    assert (payload["declared"], payload["embedded"]) == (2, 2)
    rows = payload["pages"][0]["rows"]
    by_path = {r["path"]: r for r in rows}
    assert by_path["$.@graph[0]"]["depth"] == 1
    assert by_path["$.@graph[0].author"]["depth"] == 2
    assert by_path["$.@graph[0].author"]["types"] == ["Person"]
    assert by_path["$.@graph[0].author"]["id"] == "#me"
    assert by_path["$.@graph[0].author"]["name"] == "Ada Lovelace"
    assert by_path["$.@graph[0].author"]["props"] == ["jobTitle", "name"]
    assert by_path["$.@graph[1].mainEntity"]["depth"] == 2
    rollup = {e["type"]: e for e in payload["type_rollup"]}
    assert rollup["Person"]["nodes"] == 1
    assert rollup["Person"]["embedded"] == 1
    assert rollup["Person"]["declared"] == 0
    assert ["name", 1] in rollup["Person"]["properties"]
    assert cli.main(["--root", str(root), "--quiet"]) == 0


def test_t2_s1_id_type_conflict_is_error(tmp_path: Path) -> None:
    blocks = (
        _ld({"@context": "https://schema.org",
             "@type": "Person", "@id": "#me", "name": "Ada"})
        + _ld({"@context": "https://schema.org",
               "@type": "Organization", "@id": "#me", "name": "Ada Inc"})
        + _ld({"@context": "https://schema.org",
               "@type": "WebPage", "about": {"@id": "#me"}})
    )
    root = tmp_path / "site"
    _page(root, "index.html", blocks)
    _page(root, "other.html", blocks)
    rc = cli.main(["--root", str(root), "--quiet"])
    assert rc == 1
    payload = cli.scan(root)
    s1 = [f for f in payload["findings"] if f["law"] == "S1"]
    assert len(s1) == 1
    assert s1[0]["severity"] == "error"
    assert s1[0]["id"] == "#me"
    assert len(s1[0]["where"]) == 4
    assert not [f for f in payload["findings"] if f["law"] == "S2"]


def test_t3_s2_same_page_redeclaration_is_advisory(tmp_path: Path) -> None:
    block = _ld({"@context": "https://schema.org",
                 "@type": "Person", "@id": "#me", "name": "Ada"})
    root = tmp_path / "site"
    _page(root, "index.html", block + "\n" + block)
    payload = cli.scan(root)
    findings = payload["findings"]
    assert [f["law"] for f in findings] == ["S2"]
    assert findings[0]["severity"] == "advisory"
    assert findings[0]["where"] == ["index.html:4", "index.html:5"]
    assert cli.main(["--root", str(root), "--quiet"]) == 0
    assert cli.main(["--root", str(root), "--quiet", "--strict"]) == 1


def test_t4_census_only_boundaries(tmp_path: Path) -> None:
    root = tmp_path / "site"
    _page(root, "index.html",
          _ld("{not json")
          + '<script type="text/javascript">{"@type":"Person"}</script>'
          + _ld({"@context": "https://schema.org", "@type": "WebPage",
                 "name": "ok"})
          + _ld({"@context": "https://schema.org", "@type": "Person",
                 "name": "inert"}))
    (root / "partial.html").write_text('<div><script type="application/ld+json">'
                                       '{"@type":"Person"}</script></div>\n',
                                       encoding="utf-8")
    payload = cli.scan(root)
    assert payload["pages_scanned"] == 1
    assert payload["fragments_skipped"] == 1
    assert payload["blocks"] == 3
    assert payload["blocks_unparseable"] == 1
    assert payload["nodes"] == 2
    assert payload["findings"] == []
    assert cli.main(["--root", str(root), "--quiet"]) == 0


def test_t5_exit_codes_and_determinism(tmp_path: Path) -> None:
    root = tmp_path / "site"
    _page(root, "index.html", _ld({"@context": "https://schema.org",
                                   "@type": "Person", "name": "Ada"}))
    out_md = tmp_path / "out" / "summary.md"
    out_json = tmp_path / "out" / "summary.json"
    args = ["--root", str(root), "--quiet", "--out", str(out_md),
            "--json-out", str(out_json)]
    assert cli.main(args) == 0
    first_md, first_json = out_md.read_bytes(), out_json.read_bytes()
    assert cli.main(args) == 0
    assert out_md.read_bytes() == first_md
    assert out_json.read_bytes() == first_json
    assert json.loads(first_json)["nodes"] == 1
    assert b"## Verdict: **PASS**" in first_md

    assert cli.main(["--root", str(tmp_path / "missing"), "--quiet"]) == 2
    assert cli.main(["--root", str(root), "--pattern", "**/*.htm",
                     "--quiet"]) == 2
    inside = root / "report.md"
    assert cli.main(["--root", str(root), "--quiet", "--out",
                     str(inside)]) == 2
    assert not inside.exists()
    assert cli.main(["--root", "/home/jonathon/ZWork", "--quiet"]) == 3
