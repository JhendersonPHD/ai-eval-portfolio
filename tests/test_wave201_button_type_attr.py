"""tests for scripts/check_button_type_attr.py (mm2 wave 201) — 5 pins.

Loaded in-process with an importlib spec (the sibling W112-W200 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser. Pins: a missing-type button inside a form fires B1 and
never A1, the same button outside any form fires B1+A1, a form= that
resolves to a real <form id=..> (declared AFTER the button) re-owns it (B1
only, no A2), and a ghost form= fires B1+A1+A2; explicit button/submit/reset
in any casing stay clean while a typo or junk token fires B2 plus (when
formless) A1 — A2 stays reserved for form= references; <template>/<noscript>
buttons are censused but exempt from every law, a self-closing <button/> and
a nested <form> (browsers ignore it, so the outer form still owns) are
counted correctly, and duplicate type attributes land in A3 (the only
finding, non-strict) instead of silence; input laws rc=2 on a missing root
and --top < 1 with no traceback, a fully explicit page returns rc 0, and
--strict-advisories promotes a formless type="submit" to rc 1; a banned
token (built from the shared list, never literal here) refuses with rc 3
without echoing text, site/page.html is never read, and byte output is
deterministic.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import math
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_button_type_attr.py"


def _load():
    spec = _ilu.spec_from_file_location("w201_button_type_attr", SCRIPT)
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


def test_pin1_form_scope_and_form_attribute(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _site(site,
          "<form><button>save</button></form>"                      # B1
          "<button>menu</button>"                                   # B1 A1
          '<button form="f1">join</button><form id="f1"></form>'    # B1
          '<button form="ghost">x</button>')                        # B1 A1 A2
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 1                                    # B1 is an error law
    # non-strict ships error findings only; census still counts advisories
    assert _laws(rep) == ["B1", "B1", "B1", "B1"]
    assert rep["law_counts"] == {"B1": 4, "B2": 0, "A1": 2, "A2": 1, "A3": 0}
    assert rep["errors"] == 4 and rep["advisories"] == 3
    c = rep["census"]
    assert c["buttons_total"] == 4 and c["buttons_live"] == 4
    assert c["buttons_in_form"] == 2      # ancestor form + resolved form=f1
    assert rep["sfw_pages"] == []
    d2 = [f["detail"] for f in rep["findings"] if f["law"] == "B1"]
    assert sum("inside <form>" in d for d in d2) == 2
    assert sum("outside any form" in d for d in d2) == 2
    js = tmp_path / "rs.json"
    rcs, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(js),
                      "--strict-advisories", "--quiet"])
    reps = _report(js)
    assert rcs == 1 and _laws(reps) == ["A1", "A1", "A2", "B1", "B1",
                                        "B1", "B1"]
    a2 = [f for f in reps["findings"] if f["law"] == "A2"][0]
    assert "matches no" in a2["detail"] and "not specified" in a2["detail"]


def test_pin2_invalid_type_tokens(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _site(site,
          '<button type="button">a</button>'
          '<form><button type="SUBMIT">b</button></form>'
          '<form><button type="reset">c</button></form>'
          '<button type="sumbit">d</button>'
          '<button type="normal">e</button>')
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 1
    assert rep["law_counts"] == {"B1": 0, "B2": 2, "A1": 2, "A2": 0, "A3": 0}
    b2 = sorted(f["detail"] for f in rep["findings"] if f["law"] == "B2")
    assert any("sumbit" in d for d in b2) and any("normal" in d for d in b2)
    assert all("falls back to submit" in d for d in b2)
    # casing / surrounding space are normalised, never flagged as implicit
    assert all(f["law"] != "B1" for f in rep["findings"])

def test_pin3_exempt_scope_and_duplicates(tmp_path: Path) -> None:
    site = tmp_path / "site"
    _site(site,
          "<template><button>t</button></template>"
          "<noscript><button>n</button></noscript>"
          "<button/>"                                        # B1 + A1
          '<form><form><button type="button">x</button></form></form>'
          '<button type="submit" type="button">d</button>')   # A1 + A3
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 1
    c = rep["census"]
    assert c["buttons_total"] == 5
    assert c["buttons_exempt_template_noscript"] == 2
    assert c["buttons_live"] == 3
    assert c["buttons_in_form"] == 1      # x owned by the OUTER form
    assert c["nested_forms_ignored"] == 1
    assert rep["law_counts"] == {"B1": 1, "B2": 0, "A1": 2, "A2": 0, "A3": 1}
    assert _laws(rep) == ["B1"]           # non-strict ships errors only
    j2 = tmp_path / "s.json"
    rc2, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j2),
                      "--strict-advisories", "--quiet"])
    rep2 = _report(j2)
    assert rc2 == 1 and _laws(rep2) == ["A1", "A1", "A3", "B1"]
    a3 = [f["detail"] for f in rep2["findings"] if f["law"] == "A3"][0]
    assert "FIRST" in a3 and "effective type submit" in a3


def test_pin4_input_laws_and_clean_page(tmp_path: Path) -> None:
    rc, _, err = _run([str(SCRIPT), "--root", str(tmp_path / "nope")])
    assert rc == 2 and "not a directory" in err
    assert "Traceback" not in err
    site = tmp_path / "site"
    _site(site, '<form><button type="submit">go</button>'
                '<button type="button">cancel</button></form>')
    j = tmp_path / "c.json"
    rc2, out2, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j)])
    rep = _report(j)
    assert rc2 == 0 and rep["errors"] == 0 and rep["advisories"] == 0
    assert rep["findings"] == [] and rep["pages_ranked"] == []
    assert "buttons=2" in out2
    rc3, _, e3 = _run([str(SCRIPT), "--root", str(site), "--top", "0"])
    assert rc3 == 2 and "--top" in e3
    _site(site, '<button type="submit">js</button>', name="adv.html")
    rc4, _, _ = _run([str(SCRIPT), "--root", str(site), "--quiet"])
    assert rc4 == 0                       # advisory stays rc-neutral
    rc5, _, _ = _run([str(SCRIPT), "--root", str(site), "--quiet",
                      "--strict-advisories"])
    assert rc5 == 1


def test_pin5_sfw_pagehtml_and_determinism(tmp_path: Path) -> None:
    mod = _load()
    site = tmp_path / "site"
    _site(site, "<button>x</button>")
    tok = sorted(mod.BANNED_SFW_TOKENS)[math.floor(
        len(mod.BANNED_SFW_TOKENS) / 2)]
    _site(site, f"<p>text with {tok.upper()} inside</p>", name="dirty.html")
    j = tmp_path / "r.json"
    rc, _, _ = _run([str(SCRIPT), "--root", str(site), "--json", str(j),
                     "--quiet"])
    rep = _report(j)
    assert rc == 3 and rep["sfw_pages"] == ["dirty.html"]
    assert tok not in json.dumps(rep)          # refusal never echoes the text
    # page.html is NEVER READ: its debt is invisible, real.html carries it
    site2 = tmp_path / "site2"
    _site(site2, "<button>x</button>" * 4, name="page.html")
    _site(site2, "<button>x</button>" * 2, name="real.html")
    j2 = tmp_path / "r2.json"
    rc2, _, _ = _run([str(SCRIPT), "--root", str(site2), "--json", str(j2),
                      "--quiet"])
    rep2 = _report(j2)
    assert rc2 == 1 and rep2["census"]["files_scanned"] == 1
    assert all(f["page"] != "page.html" for f in rep2["findings"])
    assert rep2["census"]["buttons_total"] == 2
    assert rep2["law_counts"]["B1"] == 2
    # determinism: byte-identical JSON across two runs
    j3 = tmp_path / "r3.json"
    _run([str(SCRIPT), "--root", str(site2), "--json", str(j3), "--quiet"])
    assert j2.read_bytes() == j3.read_bytes()
