#!/usr/bin/env python3
"""test_port_robots_route_sync_cli.py — offline tmp_path tests for the W463
robots.txt <-> route-manifest sync CLI. No network, no clock, no repo reads."""
from __future__ import annotations

import json
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import port_robots_route_sync_cli as cli  # noqa: E402

ROBOTS_CLEAN = """\
User-agent: *
Allow: /

User-agent: CCBot
Disallow: /

Sitemap: https://jonathonhendersonphd.com/sitemap.xml
"""

MANIFEST = {
    "base_url": "https://jonathonhendersonphd.com",
    "routes": [
        {"path": "/index.html"},
        {"path": "/case-studies/rag-faithfulness-lab.html"},
        {"path": "/agent-index.html"},
    ],
}


def _write(tmp_path: Path, robots: str = ROBOTS_CLEAN,
           manifest: dict | None = None) -> tuple[Path, Path]:
    r = tmp_path / "robots.txt"
    r.write_text(robots, encoding="utf-8")
    m = tmp_path / "routes.json"
    m.write_text(json.dumps(manifest if manifest is not None else MANIFEST),
                 encoding="utf-8")
    return r, m


def test_clean_site_passes_rc0(tmp_path):
    robots, manifest = _write(tmp_path)
    (tmp_path / "sitemap.xml").write_text("<urlset/>", encoding="utf-8")
    rc = cli.main(["--robots", str(robots), "--manifest", str(manifest),
                   "--site-root", str(tmp_path)])
    assert rc == 0


def test_dangling_glob_and_case_variant(tmp_path):
    # G1: rule matches zero routes; A2: it WOULD match if case folded.
    robots, manifest = _write(
        tmp_path,
        "User-agent: *\nDisallow: /Case-Studies/RAG-Faithfulness-Lab.html\n")
    rc = cli.main(["--robots", str(robots), "--manifest", str(manifest)])
    assert rc == 1
    result = cli.audit(
        (tmp_path / "robots.txt").read_text(), "https://jonathonhendersonphd.com",
        ["/index.html", "/case-studies/rag-faithfulness-lab.html"], None)
    laws = {f["law"] for f in result["findings"]}
    assert "G1 glob_matches_no_route" in laws
    assert any(a["law"] == "A2 case_variant_dangling" for a in result["advisories"])


def test_regex_lookalike_and_malformed_path(tmp_path):
    robots, manifest = _write(
        tmp_path,
        "User-agent: *\nDisallow: ^/secret.*\nDisallow: case-studies/\n")
    # the malformed non-'/' path is also a G1/G2-free G3; the ^ glob G2s.
    rc = cli.main(["--robots", str(robots), "--manifest", str(manifest)])
    assert rc == 1
    result = cli.audit((robots).read_text(), "https://jonathonhendersonphd.com",
                       list(MANIFEST["routes"][i]["path"] for i in range(3)), None)
    laws = {f["law"] for f in result["findings"]}
    assert {"G2 regex_lookalike", "G3 malformed_rule_path"} <= laws


def test_wildcard_block_vs_named_group(tmp_path):
    # K1: '*' group blocks a real route (finding); CCBot block is A1 only.
    result = cli.audit(
        "User-agent: *\nDisallow: /agent-index.html\n\n"
        "User-agent: CCBot\nDisallow: /case-studies/\n",
        "https://jonathonhendersonphd.com",
        ["/index.html", "/case-studies/rag-faithfulness-lab.html",
         "/agent-index.html"], None)
    laws = {f["law"] for f in result["findings"]}
    assert "K1 wildcard_group_blocks" in laws
    a1 = [a for a in result["advisories"] if a["law"] == "A1 named_group_blocks"]
    assert a1 and a1[0]["group"] == "CCBot"


def test_sitemap_lines_and_input_laws(tmp_path):
    # S1 non-https + missing same-host file; S2 duplicate; rc 2 inputs.
    r, m = _write(tmp_path, "User-agent: *\nAllow: /\n"
                  "Sitemap: ftp://jonathonhendersonphd.com/sitemap.xml\n"
                  "Sitemap: https://jonathonhendersonphd.com/absent.xml\n"
                  "Sitemap: https://jonathonhendersonphd.com/absent.xml\n")
    rc = cli.main(["--robots", str(r), "--manifest", str(m),
                   "--site-root", str(tmp_path)])
    assert rc == 1
    result = cli.audit(r.read_text(), "https://jonathonhendersonphd.com",
                       ["/index.html"], tmp_path)
    laws = [f["law"] for f in result["findings"]]
    assert laws.count("S1 sitemap_line_unusable") == 2
    assert "S2 sitemap_line_duplicate" in laws
    assert cli.main(["--robots", str(tmp_path / "nope.txt"),
                     "--manifest", str(m)]) == 2
    bad = tmp_path / "empty.json"
    bad.write_text(json.dumps({"routes": []}), encoding="utf-8")
    assert cli.main(["--robots", str(r), "--manifest", str(bad)]) == 2
