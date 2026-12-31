"""tests for scripts/check_landmark_roles_unique.py (mm2 wave 202) — 5 pins.

Loaded in-process with an importlib spec (the sibling W112-W201 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser. Pins: two SAME-ROLE non-nav landmarks whose labels
differ in bytes but speak identically fire E1 once per collision group, while
the byte-identical twin (W268 L7's case) and the nav-role byte-differing twin
(W145 U1's case) stay census-only shadows and NEVER re-judge here; a single
landmark per role, distinct spoken labels and cross-page reuse stay clean at
rc 0; <section>/<form> without an accessible name stay generic (unnamed
section is NOT a region per HTML-AAM) and named ones become region, with an
aria-labelledby pointing at a present id counting as named and a MISSING id
firing A2; a label that only restates its role vocabulary fires A1 while a
purpose label with an extra word ("Primary navigation") never does;
template/noscript contents are censused exempt, the input laws give rc 2 on
a missing root and --top < 1 with no traceback, --strict-advisories promotes
A1/A2 to rc 1, site/page.html is never read, a banned token (built from the
shared list, never literal here) refuses with rc 3 without echoing text, and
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
SCRIPT = ROOT / "scripts" / "check_landmark_roles_unique.py"


def _load():
    spec = _ilu.spec_from_file_location("w202_landmark_roles_unique", SCRIPT)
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


def _site(root: Path, body: str, name: str = "index.html") -> None:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(f"<!doctype html><html><body>{body}</body></html>",
                 encoding="utf-8")


def _report(j: Path) -> dict:
    assert j.exists(), "report json missing"
    return json.loads(j.read_text(encoding="utf-8"))


def _laws(rep: dict) -> List[str]:
    return sorted(f["law"] for f in rep["findings"])


def test_pin1_e1_spoken_collision_and_owner_shadows(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _site(site,
          # region x2 byte-differ, speak identically  -> E1 (one finding)
          '<section aria-label="Case Forms">a</section>'
          '<section aria-label="case  FORMS">b</section>'
          # complementary x2 exact bytes -> L7 shadow census, NOT E1
          '<aside aria-label="Related links">c</aside>'
          '<aside aria-label="Related links">d</aside>'
          # nav x2 byte-differ spoken-same -> U1 shadow census, NOT E1
          '<nav aria-label="Site menu">e</nav>'
          '<nav aria-label="site  MENU">f</nav>'
          # region x2 spoken-distinct -> clean
          '<section aria-label="Pricing table">g</section>'
          '<section aria-label="Method notes">h</section>')
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 1
    assert _laws(rep) == ["E1"]
    e1 = rep["findings"][0]
    assert e1["page"] == "index.html"
    assert 'role "region"' in e1["detail"] and "case forms" in e1["detail"]
    assert rep["law_counts"] == {"E1": 1, "A1": 0, "A2": 0}
    # shadows counted, never judged
    c = rep["census"]
    assert c["exact_byte_duplicate_pairs_w268_l7"] == 1
    assert c["nav_spoken_pairs_w145_u1"] == 1
    assert c["pages_with_repeated_role"] == 1
    assert c["roles"]["region"] == 4 and c["roles"]["navigation"] == 2
    assert c["roles"]["complementary"] == 2


def test_pin2_clean_corpus_singletons_and_scoping(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _site(site,
          "<header><p>brand</p></header>"                 # banner
          "<nav aria-label=\"Primary\">e</nav>"           # navigation
          "<main><section aria-label=\"One\">s</section>"
          "<aside aria-label=\"Two\">a</aside>"           # complementary in main
          "<section aria-label=\"Three\">t</section>"     # region in main
          "<article><h2>x</h2></article>"
          "</main>"
          "<footer><p>by</p></footer>"                    # contentinfo
          # same label on another page is NOT a per-page violation
          )
    _site(site, "<nav aria-label=\"Primary\">e</nav>", "second.html")
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 0 and rep["findings"] == []
    assert rep["errors"] == 0 and rep["advisories"] == 0
    c = rep["census"]
    # aside inside <main> demotes to generic (scoping, never recorded); a
    # NAMED <section> is a region regardless of nesting (HTML-AAM); two
    # regions on one page with distinct spoken labels are legal; cross-page
    # identical labels stay legal (the rule is per-page)
    assert c["roles"]["banner"] == 1 and c["roles"]["navigation"] == 2
    assert c["roles"]["complementary"] == 0
    assert c["roles"]["region"] == 2
    assert c["landmarks_generic_unnamed_section_form"] == 0
    assert c["pages_with_repeated_role"] == 1


def test_pin3_naming_labelledby_and_generic_shapes(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _site(site,
          "<section>no name -> generic</section>"
          "<form>no name -> generic</form>"
          '<p id="t1">Results</p><section aria-labelledby="t1">'
          'named via ref</section>'
          '<section aria-labelledby="ghost">dangling ref</section>'   # A2
          '<aside aria-label="   ">whitespace -> unnamed</aside>'
          '<div role="region" aria-label="Explicit region">d</div>'
          '<div role="tablist" aria-label="Tabs">generic wrapper</div>'
          '<section aria-label="Dup"><span aria-label="Dup">inner</span>'
          '</section>'   # aria-label on a span: not a landmark at all
          )
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--strict-advisories", "--quiet"])
    rep = _report(j)
    assert rc == 1                                   # A2 promoted
    assert _laws(rep) == ["A2"]
    assert rep["law_counts"]["A2"] == 1
    assert "ghost" in rep["findings"][0]["detail"]
    c = rep["census"]
    assert c["roles"]["region"] == 4                 # labelledby x2 + div + Dup
    assert c["named_region_landmarks"] == 4
    assert c["roles"]["form"] == 0                   # unnamed form generic
    assert c["roles"]["complementary"] == 1          # whitespace label: none
    assert c["landmarks_generic_unnamed_section_form"] == 2
    # 1 unnamed section + 1 unnamed form; span label / tablist div never enter
    assert c["landmarks_judged"] + c["landmarks_generic_unnamed_section_form"]\
        == c["landmarks_total"]                      # no template/noscript here


def test_pin4_generic_restatement_and_template_exempt(
        tmp_path: Path) -> None:
    site = tmp_path / "site"
    _site(site,
          '<nav aria-label="Navigation">a</nav>'      # A1 restates role
          '<nav aria-label="primary nav">b</nav>'     # clean
          '<aside aria-label="Sidebar">c</aside>'     # A1
          '<section aria-label="Section 2">d</section>'  # digit -> clean
          '<template><aside aria-label="Aside">'
          'x</aside></template>'                      # exempt, censused
          '<noscript><nav aria-label="Menu">'
          'y</nav></noscript>')                       # exempt, censused
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 0                                   # A1 advisory, non-strict
    assert rep["findings"] == []
    assert rep["law_counts"] == {"E1": 0, "A1": 2, "A2": 0}
    assert rep["advisories"] == 2
    rc2, _, _ = _run([str(SCRIPT), "--root", str(site), "--quiet",
                      "--strict-advisories"])
    assert rc2 == 1
    assert rep["census"]["landmarks_exempt_template_noscript"] == 2


def test_pin5_input_sfw_pagehtml_determinism(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _site(site, '<nav aria-label="Primary">e</nav>')
    j1, j2 = tmp_path / "a.json", tmp_path / "b.json"
    rc, _, err = _run([str(SCRIPT), "--root", str(tmp_path / "nope")])
    assert rc == 2 and "not a directory" in err
    rc, _, err = _run([str(SCRIPT), "--root", str(site), "--top", "0"])
    assert rc == 2 and "--top" in err
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j1),
                     "--quiet"])
    rep = _report(j1)
    assert rc == 0
    assert rep["census"]["files_scanned"] == 1
    assert rep["law_counts"]["A1"] == 0              # page.html never judged
    assert "page.html" not in json.dumps(rep)
    # banned token (built, never literal) refuses rc 3, text not echoed
    tok = sorted(_load().BANNED_SFW_TOKENS)[0]
    (site / "dirty.html").write_text(
        f"<p>{tok} word</p>", encoding="utf-8")
    errbuf = io.StringIO()
    mod = _load()
    with redirect_stderr(errbuf):
        rc3 = mod.main(["--root", str(site)])
    assert rc3 == 3 and "dirty.html" in errbuf.getvalue()
    assert tok not in errbuf.getvalue()
    # determinism: same bytes on repeated runs (and after an rc-3 sweep the
    # clean tree still reproduces)
    (site / "dirty.html").unlink()
    _run([str(SCRIPT), "--root", str(site), "--json", str(j2), "--quiet"])
    assert j1.read_bytes() == j2.read_bytes()
