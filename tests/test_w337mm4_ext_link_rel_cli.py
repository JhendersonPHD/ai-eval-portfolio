"""W337 — pins for scripts/check_ext_link_rel.py (l3-portfolio/ext-link-rel/v1).

Five tests, each on an axis no sibling auditor covers:

1. the rel_class matrix: both / noopener_only / noreferrer_only / neither /
   conflict, with ASCII case-insensitive token matching, plus the duplicate
   and bad-case token detectors (link_target_rel_audit_cli has no pair
   classification at all — noreferrer-only fires its R1 finding; here it is
   A2, spec-safe).
2. E1 blank_neither_keyword fires on missing rel, rel="", whitespace rel,
   and other-tokens-only rel; noopener OR noreferrer suppresses it; any
   non-blank target is never judged.
3. E2 rel_duplicate_token fires only on blank anchors, beats A1/A2 in the
   precedence, and a conflict rel (noopener+opener) is deferred to W107
   N3/N4 (verdict None) unless duplication also applies.
4. A1/A2/A3 advisory classes on a mixed tmp_path fixture: noopener_only,
   noreferrer_only, and non-lowercase tokens; the by_advisory census sums
   to len(advisories) and pages rank worst-first in the Markdown.
5. the CLI end to end: rc ladder (0 clean / 1 E-findings / 2 InputLaw for
   missing root, file root, and a dir with zero HTML), and two consecutive
   runs produce cmp-identical Markdown + JSON bytes.

Pure in-memory strings plus tiny tmp_path fixtures; no network, no clock,
nothing under site/ is read or written.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "check_ext_link_rel.py"


def load():
    import importlib.util
    spec = importlib.util.spec_from_file_location("w337", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = load()


def run(*argv: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *argv],
                          capture_output=True, text=True)


def verdicts(payload) -> list[str]:
    return sorted(f["verdict"] for f in payload["findings"])


def test_rel_class_matrix_and_case_insensitive_tokens():
    assert mod.classify("noopener noreferrer")[0] == "both"
    assert mod.classify("noopener")[0] == "noopener_only"
    # link_target_rel R1 calls this a finding; the spec says noreferrer
    # severs opener, so this CLI classifies it A2-safe instead.
    assert mod.classify("noreferrer")[0] == "noreferrer_only"
    assert mod.classify("")[0] == "neither"
    assert mod.classify(None)[0] == "neither"
    assert mod.classify("me nofollow")[0] == "neither"
    # case-insensitive per html.spec, but bad-case is disclosed
    cls, toks, bad, dup = mod.classify("NoOpener NoReferrer")
    assert (cls, toks, bad, dup) == (
        "both", ["NoOpener", "NoReferrer"], ["NoOpener", "NoReferrer"],
        False)
    # a severance keyword alongside opener = W107 N4 territory
    assert mod.classify("noopener opener")[0] == "conflict"
    assert mod.classify("noreferrer OPENER")[0] == "conflict"
    # opener ALONE is not a severance keyword -> neither (E1 eligible)
    assert mod.classify("opener")[0] == "neither"
    assert mod.classify("noopener noopener")[3] is True
    assert mod.classify("noopener noreferrer")[3] is False


def test_e1_neither_keyword_ladder_and_target_gates():
    mk = mod.judge_anchor
    assert mk({"target": "_blank", "rel": None}) == "blank_neither_keyword"
    assert mk({"target": "_blank", "rel": ""}) == "blank_neither_keyword"
    assert mk({"target": "  _BLANK ",
               "rel": "   "}) == "blank_neither_keyword"
    assert mk({"target": "_blank",
               "rel": "me nofollow"}) == "blank_neither_keyword"
    # either keyword suppresses E1 (as A1/A2 instead)
    assert mk({"target": "_blank", "rel": "noopener"}) == "noopener_only"
    assert mk({"target": "_blank", "rel": "noreferrer"}) == "noreferrer_only"
    assert mk({"target": "_blank",
               "rel": "noopener noreferrer"}) is None
    # non-blank targets are census, never judged
    for tgt in (None, "", "_self", "_top", "_parent", "myframe"):
        assert mk({"target": tgt, "rel": None}) is None


def test_e2_duplicate_precedence_and_conflict_deferral():
    # E2 fires only on blank anchors, and beats the A-classes
    assert mod.judge_anchor({"target": "_self",
                             "rel": "noopener noopener"}) is None
    assert mod.judge_anchor({"target": "_blank",
                             "rel": "noopener noopener"}
                             ) == "rel_duplicate_token"
    assert mod.judge_anchor({"target": "_blank",
                             "rel": "NoReferrer noreferrer"}
                             ) == "rel_duplicate_token"
    # conflict defers to W107 N3/N4: counted, never double-charged
    assert mod.judge_anchor({"target": "_blank",
                             "rel": "noopener opener"}) is None
    assert mod.judge_anchor({"target": "_blank",
                             "rel": "noreferrer opener"}) is None
    # …but duplication stays an error even inside a conflict
    assert mod.judge_anchor({"target": "_blank",
                             "rel": "opener noopener noopener"}
                             ) == "rel_duplicate_token"


def test_advisory_classes_and_page_ranking(tmp_path):
    (tmp_path / "a.html").write_text(
        '<a href="https://x.test/1" target="_blank" rel="noopener">1</a>'
        '<a href="https://x.test/2" target="_blank" rel="noopener '
        'noreferrer">2</a>'
        '<a href="https://x.test/3" target="_blank" rel="noopener '
        'Noreferrer">3</a>'
        '<a href="https://x.test/4" target="_blank">4</a>',
        encoding="utf-8")
    (tmp_path / "b.html").write_text(
        '<a href="https://y.test/5" target="_blank" rel="noreferrer">5</a>'
        '<a href="https://y.test/6">6</a>', encoding="utf-8")
    payload = mod.summarize(tmp_path)
    s = payload["summary"]
    assert s["pages"] == 2 and s["blank_links"] == 5
    assert s["anchors"] == 6
    assert s["findings"] == 1
    assert verdicts(payload) == ["blank_neither_keyword"]
    assert s["external_plain_links"] == 1
    assert s["rel_class"] == {"both": 2, "conflict": 0, "neither": 1,
                              "noopener_only": 1, "noreferrer_only": 1}
    adv = sorted(a["verdict"] for a in payload["advisories"])
    assert adv == ["noopener_only", "noreferrer_only", "rel_token_case"]
    assert sum(s["by_advisory"].values()) == len(payload["advisories"])
    assert s["advisories"] == 3
    # Markdown ranks the advisory-heavy page first
    md = mod.render_md(payload, "t")
    assert md.index("|a.html|") < md.index("|b.html|")


def test_cli_rc_ladder_and_byte_determinism(tmp_path):
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "p.html").write_text(
        '<a href="https://x.test" target="_blank" rel="noopener '
        'noopener">bad</a>', encoding="utf-8")
    good = tmp_path / "good"
    good.mkdir()
    (good / "p.html").write_text(
        '<a href="https://x.test" target="_blank" rel="noopener '
        'noreferrer">ok</a>', encoding="utf-8")
    empty = tmp_path / "empty"
    empty.mkdir()
    assert run("--root", str(bad)).returncode == 1
    assert run("--root", str(good)).returncode == 0
    assert run("--root", str(tmp_path / "nope")).returncode == 2
    assert run("--root", str(bad / "p.html")).returncode == 2
    assert run("--root", str(empty)).returncode == 2

    md1, md2 = tmp_path / "1.md", tmp_path / "2.md"
    j1, j2 = tmp_path / "1.json", tmp_path / "2.json"
    for md, js in ((md1, j1), (md2, j2)):
        res = run("--root", str(bad), "--md-out", str(md),
                  "--json-out", str(js))
        assert res.returncode == 1
        assert res.stdout.startswith("ext-link-rel: pages=1")
    assert md1.read_bytes() == md2.read_bytes()
    assert j1.read_bytes() == j2.read_bytes()
    payload = json.loads(j1.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/ext-link-rel/v1"
    assert payload["findings"][0]["rel_duplicate"] is True
    assert payload["findings"][0]["page"] == "p.html"
    # --md-out suppresses the report on stdout; the census line stays
    assert "# External-link rel audit" not in res.stdout
