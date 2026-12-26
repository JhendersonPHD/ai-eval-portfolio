"""tests for scripts/check_font_preload_parity.py (mm2 wave 203) — 5 pins.

Loaded in-process with an importlib spec (the sibling W112-W202 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser. Pins: a dead local src url fires E1 while a present
file whose format() hint contradicts its extension fires E2, and data:,
local()-only, external and ..-escaping urls are censused but NEVER judged as
missing files (a leading local() before a dead url must not exempt it); two
same-family/same-key faces with intersecting unicode-ranges fire A1 anchored
at the LATER declaration (spec last-wins) while disjoint ranges and wildcard
ranges stay clean; the sole face of a family declaring a non-default
weight/style fires A2 because normal text never selects it, and pairing it
with a default face silences the law; a rel=preload as=font whose href no
@font-face declares lands in advisory_findings as the W266 F1 shadow (with
unquoted HTML5 attributes harvested too) and stays rc 0 until
--strict-advisories promotes F/A laws to rc 1; missing --root and --top 0
refuse with rc 2, site/page.html is never read, a banned token (built from
the shared list, never literal here) refuses rc 3 without echoing text, and
byte output is deterministic.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_font_preload_parity.py"


def _load():
    spec = _ilu.spec_from_file_location("w203_font_preload_parity", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _run(argv: List[str]) -> Tuple[int, str, str]:
    mod = _load()
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = mod.main(argv[1:])  # call sites mimic a shell line
    return rc, out.getvalue(), err.getvalue()


def _report(j: Path) -> dict:
    assert j.exists(), "report json missing"
    return json.loads(j.read_text(encoding="utf-8"))


def _laws(rep: dict) -> List[str]:
    return sorted(f["law"] for f in rep["findings"])


def _alaws(rep: dict) -> List[str]:
    return sorted(f["law"] for f in rep["advisory_findings"])


def test_pin1_e1_dead_url_e2_hint_and_escapes(tmp_path: Path) -> None:
    site = tmp_path / "site"
    (site / "fonts").mkdir(parents=True)
    (site / "fonts" / "real.woff").write_bytes(b"woff-bytes")
    (site / "a.css").write_text(
        '@font-face{font-family:Ghost;src:url("fonts/ghost.woff2") '
        'format("woff2");}\n'
        '@font-face{font-family:Real;src:URL( "fonts/real.woff" ) '
        'format("woff2");}\n'
        '@font-face{font-family:Lead;src:local("Arial"),'
        'url("fonts/ghost.woff2");}\n'
        "@font-face{font-family:Data;src:url(data:font/woff2;base64,AAA) "
        'format("woff2");}\n'
        '@font-face{font-family:Loc;src:local("Arial");}\n'
        '@font-face{font-family:Esc;src:url("../outside.woff2");}\n'
        '@font-face{font-family:Abs;src:url("/etc/passwd");}',
        encoding="utf-8")
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 1
    assert _laws(rep) == ["E1", "E1", "E1", "E2"]
    assert rep["law_counts"] == {"E1": 3, "E2": 1, "F1": 0, "F2": 0,
                                 "A1": 0, "A2": 0}
    e2 = [f for f in rep["findings"] if f["law"] == "E2"][0]
    assert e2["family"] == "Real" and "format('woff2')" in e2["detail"]
    lead = [f for f in rep["findings"]
            if f["law"] == "E1" and f["family"] == "Lead"]
    assert lead, "a leading local() must not exempt the dead url"
    c = rep["census"]
    assert c["font_faces_total"] == 7
    assert c["faces_local_src"] == 5
    assert c["faces_local_src_missing"] == 3   # Ghost, Lead, Abs
    assert c["faces_data_src"] == 1
    assert c["faces_local_only_src"] == 1
    assert c["out_of_root_abs_urls"] == 1      # ../outside.woff2 escapes
    assert c["faces_with_format_hint"] == 3
    assert c["page_html_excluded"] is True


def test_pin2_a1_overlap_anchor_and_disjoint_clean(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    (site / "a.css").write_text(
        "@font-face{font-family:Ov;unicode-range:U+00-7F;"
        'src:local("Ov");}\n'
        "@font-face{font-family:Ov;unicode-range:U+41-5A;"
        'src:local("Ov2");}\n'        # later, intersects -> A1 at line 3
        "@font-face{font-family:Di;unicode-range:U+0020-0040;"
        'src:local("D1");}\n'
        "@font-face{font-family:Di;unicode-range:U+41-5A;"
        'src:local("D2");}\n'         # disjoint -> clean
        "@font-face{font-family:Wi;unicode-range:U+4??;"
        'src:local("W1");}\n'
        "@font-face{font-family:Wi;unicode-range:U+0-20;"
        'src:local("W2");}',          # wildcard 0x400+ vs 0-0x20 clean
        encoding="utf-8")
    j = tmp_path / "r.json"
    rc, out, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j)])
    rep = _report(j)
    assert rc == 0                                  # A laws advisory, not strict
    assert rep["findings"] == [] and _alaws(rep) == ["A1"]
    a1 = rep["advisory_findings"][0]
    assert a1["line"] == 2 and a1["family"] == "Ov"  # anchored at the LATER face
    assert "LATER" in a1["detail"]
    assert rep["law_counts"] == {"E1": 0, "E2": 0, "F1": 0, "F2": 0,
                                 "A1": 1, "A2": 0}
    assert rep["census"]["faces_with_unicode_range"] == 6
    assert rep["census"]["families"] == 3
    # default style/weight keys pair across faces; a bold twin would split them
    rc2, _, _ = _run([str(SCRIPT), "--root", str(site), "--quiet",
                      "--strict-advisories"])
    assert rc2 == 1


def test_pin3_a2_sole_nondefault_pairing_silences(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    (site / "solo.css").write_text(
        '@font-face{font-family:Solo;font-weight:700;'
        'src:local("S");}',
        encoding="utf-8")
    (site / "pair.css").write_text(
        '@font-face{font-family:Pair;font-weight:700;src:local("B");}\n'
        '@font-face{font-family:Pair;src:local("N");}',
        encoding="utf-8")
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 0
    assert _alaws(rep) == ["A2"]
    a2 = rep["advisory_findings"][0]
    assert a2["file"] == "solo.css" and "font-weight: 700" in a2["detail"]
    assert rep["law_counts"]["A2"] == 1             # Pair has a default twin
    assert rep["census"]["families"] == 2
    # style variant is the same law with a different reason
    (site / "solo.css").write_text(
        '@font-face{font-family:Solo;font-style:italic;src:local("S");}',
        encoding="utf-8")
    j2 = tmp_path / "r2.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j2),
                     "--quiet"])
    rep2 = _report(j2)
    assert _alaws(rep2) == ["A2"]
    assert "font-style: italic" in rep2["advisory_findings"][0]["detail"]


def test_pin4_f2_shadow_preload_and_f1_external(tmp_path: Path) -> None:
    site = tmp_path / "site"
    (site / "sub").mkdir(parents=True)
    (site / "fonts").mkdir()
    (site / "fonts" / "declared.woff2").write_bytes(b"ok")
    (site / "index.html").write_text(
        "<!doctype html><html><head>"
        '<link rel="preload" as="font" href="fonts/declared.woff2">'
        "<link rel=PRELOAD as=font href=fonts/orphan.woff2>"   # unquoted HTML5
        '<link rel="preload" as="style" href="a.css">'         # not font
        "<style>@font-face{font-family:Inline;"
        'src:url("fonts/declared.woff2") format("woff2");}'
        '@font-face{font-family:Ext;src:url(https://cdn.example/x.woff2) '
        'format("woff2");}</style></head><body><p>hi</p></html></body></html>',
        encoding="utf-8")
    (site / "sub" / "deep.html").write_text(
        '<html><head><link rel="preload" as="font" '
        'href="../fonts/orphan2.woff2"></head></html>',
        encoding="utf-8")
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 0                       # shadows only -> non-strict stays 0
    assert rep["findings"] == []
    assert _alaws(rep) == ["F1", "F2", "F2"]
    f2 = sorted((f["file"], f["src"]) for f in rep["advisory_findings"]
                if f["law"] == "F2")
    assert f2 == [("index.html", "fonts/orphan.woff2"),
                  ("sub/deep.html", "../fonts/orphan2.woff2")]
    declared = [f for f in rep["advisory_findings"] if f["law"] == "F2"
                and "declared" in f["src"]]
    assert declared == []                # matched preload is NOT orphan
    f1 = [f for f in rep["advisory_findings"] if f["law"] == "F1"][0]
    assert f1["shadow_owner"] == "check_third_party_origins.py"
    for f in rep["advisory_findings"]:
        if f["law"] == "F2":
            assert f["shadow_owner"] == "font_preload_coverage_cli.py"
    c = rep["census"]
    assert c["preload_tags_total"] == 4 and c["preload_font_tags"] == 3
    assert c["preload_orphans_w266_f1"] == 2
    assert c["external_src_faces_w_third_party"] == 1
    assert c["font_faces_total"] == 2          # inline <style> parsed
    assert c["faces_local_src_missing"] == 0   # declared.woff2 exists
    # both families carry default weight/style -> no A2; Ext is external
    assert rep["law_counts"]["A2"] == 0
    rc2, _, _ = _run([str(SCRIPT), "--root", str(site), "--quiet",
                      "--strict-advisories"])
    assert rc2 == 1


def test_pin5_inputs_pagehtml_sfw_determinism(tmp_path: Path) -> None:
    site = tmp_path / "site"
    site.mkdir()
    (site / "a.css").write_text(
        '@font-face{font-family:Ok;src:local("Ok");}', encoding="utf-8")
    # page.html holds a face that MUST never be counted (owner directive)
    (site / "page.html").write_text(
        "<html><style>@font-face{font-family:Hidden;"
        'src:url("ghost.woff2");}</style></html>', encoding="utf-8")
    j1, j2 = tmp_path / "a.json", tmp_path / "b.json"
    rc, _, err = _run([str(SCRIPT), "--root", str(tmp_path / "nope")])
    assert rc == 2 and "not a directory" in err
    rc, _, err = _run([str(SCRIPT), "--root", str(site), "--top", "0"])
    assert rc == 2 and "--top" in err
    rc, out, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j1),
                       "--md", str(tmp_path / "r.md")])
    rep = _report(j1)
    assert rc == 0
    assert rep["census"]["font_faces_total"] == 1   # Hidden never read
    assert rep["census"]["html_files_scanned"] == 0
    assert "page.html" not in json.dumps(rep)
    assert "page.html" not in out
    # determinism: byte-identical json and md on a re-run
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j2),
                     "--md", str(tmp_path / "r2.md"), "--quiet"])
    assert j1.read_bytes() == j2.read_bytes()
    assert (tmp_path / "r.md").read_bytes() == (tmp_path / "r2.md").read_bytes()
    assert '"root":' in j1.read_text(encoding="utf-8")
    # banned token (built, never literal) refuses rc 3, text not echoed
    tok = sorted(_load().BANNED_SFW_TOKENS)[0]
    (site / "dirty.css").write_text(
        f"/* {tok} word */", encoding="utf-8")
    errbuf = io.StringIO()
    mod = _load()
    with redirect_stderr(errbuf):
        rc3 = mod.main(["--root", str(site)])
    assert rc3 == 3 and "dirty.css" in errbuf.getvalue()
    assert tok not in errbuf.getvalue()
    (site / "dirty.css").unlink()
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j2),
                     "--quiet"])
    assert rc == 0 and j1.read_bytes() == j2.read_bytes()
