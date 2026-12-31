"""W328 — pins for scripts/css_var_typo_pair_cli.py
(l3-portfolio/css-var-typo-pair/v1).

Five offline tests on the pairing axis the set-diff siblings (W176/W269/W306/
W458/W451) never compute:

1. Distance primitives: an adjacent swap costs 1, a rotation costs 2, the
   length-band bail returns cap+1, `is_transposition` separates swap/rotate.
2. N1 pairs a dead declaration with its unique misspelled reference and
   suggests the RENAME; a partnerless dead declaration stays N2 and the paired
   name is never double-reported.
3. N3 convicts a second spelling only when the correct token is exactly
   referenced (alive); equally-near dead candidates TIE -> A1 census records
   nearest_ties and never guesses a rename.
4. Case-variants are deferred (W269 owns that axis; w3.org css-variables-1 is
   case-sensitive), comment bytes are blanked without inventing lines, and
   <style> blocks / inline style attrs / .js setProperty+var() all scan.
5. CLI rc ladder 0/1/2/3, -q/--quiet alias, JSON+MD outputs carry the schema.

Pure strings plus tiny tmp_path fixtures; no network, no clock.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "css_var_typo_pair_cli.py"

_spec = importlib.util.spec_from_file_location("w328", SCRIPT)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def laws(report) -> dict:
    out: dict = {}
    for f in report["findings"]:
        out.setdefault(f["law"], []).append(f)
    return out


def test_distance_primitives():
    assert mod.osa("abc", "bac", 2) == 1              # adjacent swap
    assert mod.osa("ccj", "jcc", 2) == 2              # rotation = 2, not 1
    assert mod.osa("acitve", "brand-xyz-alpha", 2) == 3   # bail = cap+1
    assert mod.is_transposition("acitve", "active") is True
    assert mod.is_transposition("ccj", "jcc") is False
    assert mod.bare("--brand-x") == "brand-x"


def test_n1_pairs_dead_declaration_with_unique_typo(tmp_path):
    (tmp_path / "a.css").write_text(
        ":root{--acitve:#f00;--gap:1px;--gapp:2px;--brand-x:9;}\n"
        ".p{border:var(--gap);padding:var(--gapp);}\n"
        ".t{color:var(--active);}\n", encoding="utf-8")
    rep = mod.build_report(tmp_path, mod.collect_files(tmp_path, []), 2, True)
    L = laws(rep)
    n1 = L["N1"]
    assert len(n1) == 1 and n1[0]["severity"] == "error"
    d = n1[0]["details"]
    assert d["declared"] == "--acitve"
    assert d["referenced_as"] == "--active"
    assert d["distance"] == 1 and d["kind"] == "transposition"
    assert d["reference_count"] == 1
    assert "rename --active -> --acitve" in d["fix"]
    assert "do not delete" in d["fix"]          # the set-diff inverse avoided
    n2 = {f["details"]["declared"] for f in L["N2"]}
    assert n2 == {"--brand-x"}                  # partnerless dead only
    assert "--acitve" not in n2                 # never double-reported


def test_n3_alive_token_vs_ambiguous_tie(tmp_path):
    (tmp_path / "b.css").write_text(          # --gap alive, --gapp orphan twin
        ":root{--gap:1px;}\n.p{border:var(--gap);color:var(--gapp);}\n",
        encoding="utf-8")
    (tmp_path / "c.css").write_text(          # two dead tokens tie at dist 1
        ":root{--aa-line:1;--ab-line:2;--orphan:3;}\n"
        ".x{color:var(--ac-line);}\n", encoding="utf-8")
    rep = mod.build_report(tmp_path, mod.collect_files(tmp_path, []), 2, True)
    L = laws(rep)
    assert len(L["N3"]) == 1
    d = L["N3"][0]["details"]
    assert d["undefined"] == "--gapp" and d["nearest_declared"] == "--gap"
    assert "correct spelling also used" in d["fix"]
    tie = [f for f in L["A1"] if f["subject"] == "--ac-line"]
    assert len(tie) == 1 and tie[0]["severity"] == "advisory"
    assert sorted(tie[0]["details"]["nearest_ties"]) == [
        "--aa-line@1", "--ab-line@1"]
    assert "never a guessed rename" in tie[0]["message"]
    n2 = {f["details"]["declared"] for f in L["N2"]}
    assert {"--aa-line", "--ab-line", "--orphan"} <= n2   # tied dead stay N2


def test_case_deferred_and_comments_blanked(tmp_path):
    (tmp_path / "d.css").write_text(
        ":root{--Main:1;--dead-noted:2;}\n"
        "/* --ghost:3; .z{color:var(--noted-ghost);} */\n"
        ".h{color:var(--main);}\n", encoding="utf-8")
    (tmp_path / "e.html").write_text(
        "<html><head><style>\n"
        "  /* var(--hidden-1) and --hidden-2 never see daylight */\n"
        "  .s{--blk-1:4px;color:var(--blk-1);}\n"
        "  .t{--blk-1:5px;color:var(--BLK-1);}\n"
        "</style></head>\n"
        '<body><p style="--inl-1:2px;color:var(--inl-1)">x</p>\n'
        '<p style="width:var(--inl-2)">y</p></body></html>', encoding="utf-8")
    (tmp_path / "f.js").write_text(
        "// var(--commented-out) stays dead\n"
        "el.style.setProperty('--jsd-1','3px');\n"
        "el.style.color = 'var(--jsd-1)';\n"
        "el.style.width = 'var(--jsd-9)';\n", encoding="utf-8")
    rep = mod.build_report(tmp_path, mod.collect_files(tmp_path, []), 2, True)
    c = rep["census"]
    assert c["case_variant_deferred"] == 2          # --main, --BLK-1
    subjects = {f["subject"] for f in rep["findings"]}
    assert not ({"--main", "--BLK-1"} & subjects)   # deferred, never judged
    blob = json.dumps(rep["findings"])
    for ghost in ("--ghost", "--noted-ghost", "--hidden-1", "--commented-out"):
        assert ghost not in blob
    assert c["sites_by_kind"]["style_block"] >= 4   # <style> scanned
    assert c["sites_by_kind"]["style_attr"] >= 3    # inline style="" scanned
    assert c["sites_by_kind"]["js"] >= 2            # .js setProperty + var()
    n2 = {f["details"]["declared"] for f in laws(rep).get("N2", [])}
    assert "--dead-noted" in n2                     # ref lived in a comment
    assert "--inl-2" in subjects and "--jsd-9" in subjects
    assert "--Main" not in subjects and "--jsd-1" not in n2
    assert c["case_variant_dead_declarations"] == 1   # --Main mirror of --main


def test_cli_rc_ladder_and_outputs(tmp_path):
    good = tmp_path / "good.css"
    good.write_text(":root{--v1:1;}\n.a{color:var(--v1);}\n", encoding="utf-8")
    bad = tmp_path / "bad.css"
    bad.write_text(":root{--acitve:1;}\n.a{color:var(--active);}\n",
                   encoding="utf-8")
    empty = tmp_path / "empty"
    empty.mkdir()
    jo, mo = tmp_path / "r.json", tmp_path / "r.md"
    assert mod.main(["--file", str(good), "-q"]) == 0
    assert mod.main(["--file", str(bad), "--quiet",
                     "--json-out", str(jo), "--md-out", str(mo)]) == 1
    rep = json.loads(jo.read_text(encoding="utf-8"))
    assert rep["schema"] == "l3-portfolio/css-var-typo-pair/v1"
    assert rep["laws"]["N1"] == "dead_declaration_paired_typo"
    assert rep["findings"][0]["law"] == "N1"
    assert mo.read_text(encoding="utf-8").startswith("#")
    assert mod.main([]) == 2                            # no scope
    assert mod.main(["--file", str(good), "--root", str(tmp_path)]) == 2
    assert mod.main(["--root", str(empty)]) == 2        # vacuous run
    assert mod.main(["--file", str(good), "--max-distance", "9"]) == 2
    assert mod.main(["--root", str(tmp_path), "--max-distance", "0"]) == 2
    assert mod.main(["--file", str(tmp_path / "nope.scss")]) == 2
    assert mod.main(["--root", "/home/jonathon/ZWork"]) == 3
    assert mod.main(["--root", "192.168.1.20"]) == 3
