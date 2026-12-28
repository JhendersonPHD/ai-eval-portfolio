#!/usr/bin/env python3
"""test_port_share_surface_cli.py — W455 share-surface conflict gate (offline, tmp_path only)."""
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import port_share_surface_cli as cli  # noqa: E402

HEAD = ('<!doctype html><html><head><title>t</title>'
        '<meta charset="utf-8">')
TAIL = "</head><body><p>body</p></body></html>"

FULL = ('<link rel="canonical" href="https://jonathonhenderson.com/eval.html">'
        '<meta property="og:url" content="https://jonathonhenderson.com/eval.html">'
        '<meta property="og:title" content="Eval Report">'
        '<meta property="og:description" content="What the eval found.">'
        '<meta property="og:image" content="https://jonathonhenderson.com/og.png">'
        '<meta name="twitter:card" content="summary_large_image">')


def site(tmp_path: Path, slug: str, body: str, name: str = "index.html"):
    """One isolated fixture directory -> (dir, page path)."""
    d = tmp_path / slug
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_text(HEAD + body + TAIL, encoding="utf-8")
    return d, p


def laws(tmp_path: Path, slug: str, body: str, name: str = "index.html"):
    """Gate one fixture page, return {law: [detail]} (empty dict when clean)."""
    d, _ = site(tmp_path, slug, body, name)
    rows, _ = cli.scan(sorted(d.rglob("*.html")))
    out = {}
    for _, f in rows:
        out.setdefault(f.law, []).append(f.detail)
    return out


def test_clean_page_has_no_findings(tmp_path):
    assert laws(tmp_path, "clean", FULL) == {}


def test_conflicting_duplicate_og_title_is_error(tmp_path):
    """THE gap the standing gates miss: two og:title declarations. Presence gates
    (W293/W343) read the first match and pass; parity (W327) never runs because
    no surface is absent. Which card a platform renders is then up to its parser."""
    d = ('<link rel="canonical" href="https://jh.test/a.html">'
         '<meta property="og:url" content="https://jh.test/a.html">'
         '<meta property="og:title" content="Case Study A">'
         '<meta property="og:title" content="Case Study B, Revised">')
    got = laws(tmp_path, "dup", d)
    assert list(got) == ["E1_duplicate_surface_conflict"]
    assert "og:title" in got["E1_duplicate_surface_conflict"][0]


def test_alias_split_placeholder_and_blank_values(tmp_path):
    """Three ways a declaration exists yet cannot be honoured: the same surface
    split across both attribute spellings, an unresolved template expression,
    and an entity-only value (present-but-blank, which presence gates miss)."""
    alias = laws(tmp_path, "alias", '<meta property="og:image" content="https://x.test/a.png">'
                                    '<meta name="og:image" content="https://x.test/b.png">')
    assert "E2_alias_split" in alias
    assert "property=" in alias["E2_alias_split"][0] and "name=" in alias["E2_alias_split"][0]
    got = laws(tmp_path, "leak", FULL
               + '<meta property="og:image" content="{{SITE_BASE}}/og.png">'
               + '<meta property="og:description" content="&#160;&#32;">')
    assert "E3_placeholder_leak" in got
    assert any("{{SITE_BASE}}" in x for x in got["E3_placeholder_leak"])
    assert "E4_value_blank" in got                       # entity-only != absent
    assert "entity/whitespace only" in got["E4_value_blank"][0]


def test_normalisation_splits_advisory_from_conflict(tmp_path):
    same = laws(tmp_path, "same", '<meta property="og:url" content="https://JH.test/x/index.html">'
                                  '<meta property="og:url" content="https://jh.test/x/">')
    assert list(same) == ["A3_near_equivalent_urls"]     # one resource, two spellings
    ident = laws(tmp_path, "ident", '<meta property="og:site_name" content="S">'
                                    '<meta property="og:site_name" content="S">')
    assert list(ident) == ["A1_duplicate_surface_identical"]
    diff = laws(tmp_path, "diff", '<meta property="og:url" content="https://jh.test/x/">'
                                  '<meta property="og:url" content="https://jh.test/y/">')
    assert list(diff) == ["E1_duplicate_surface_conflict"]   # two resources
    d = tmp_path / "outside"
    d.mkdir()
    (d / "late.html").write_text(HEAD + FULL.replace("eval.html", "p.html")
                                 + "</head><body>"
                                 '<meta property="og:title" content="late">'
                                 "</body></html>", encoding="utf-8")
    rows, _ = cli.scan(sorted(d.rglob("*.html")))
    assert any(f.law == "A2_surface_outside_head" for _, f in rows)


def test_cli_rc_matrix_determinism_and_json(tmp_path, capsys):
    bad, bad_page = site(tmp_path, "cli", '<meta property="og:title" content="A">'
                                          '<meta property="og:title" content="B">')
    out = tmp_path / "report.md"
    assert cli.main(["--root", str(bad), "--md", str(out)]) == 1
    good, _ = site(tmp_path, "cliok", FULL, "ok.html")
    assert cli.main(["--root", str(good)]) == 0
    assert cli.main(["--page", str(bad_page)]) == 1       # single page path
    adv, _ = site(tmp_path, "cliadv", '<meta property="og:site_name" content="S">'
                                      '<meta property="og:site_name" content="S">', "a.html")
    assert cli.main(["--root", str(adv)]) == 0             # advisory alone passes
    assert cli.main(["--root", str(adv), "--strict"]) == 1  # ... fails --strict
    assert cli.main(["--root", str(tmp_path / "absent")]) == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    assert cli.main(["--root", str(empty)]) == 2           # no *.html
    text = out.read_text(encoding="utf-8")
    assert "E1_duplicate_surface_conflict" in text and "og:title" in text
    assert "|E1_duplicate_surface_conflict|error|1|" in text
    assert cli.SCHEMA in text
    assert cli.main(["--root", str(bad), "--json"]) == 1
    printed = capsys.readouterr().out.splitlines()[-1]
    assert printed.startswith("{") and '"errors": 1' in printed
