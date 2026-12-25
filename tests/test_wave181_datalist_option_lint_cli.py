"""W181 mm2_visual_media_qa — datalist/option/list lint laws (D1-D9).

Builds ``scripts/html_datalist_option_lint_cli.py`` (schema
``l3-portfolio/html-datalist-option/v1``) and pins its laws over tiny synthetic
``tmp_path`` fixtures only, plus one read-only pass over the live ``site/`` tree.

Why this axis and not another: the parent suite ``l3-portfolio/scripts/`` owns
duplicate-``id`` (``html_dup_id_audit_cli.py``) and label/``for`` wiring
(``html_form_label_for_*_cli.py``), but nothing anywhere greps ``datalist`` —
verified by grep over both ``scripts/`` trees and both ``tests/`` trees before
writing. So this module is scoped to the autocomplete binding only and never
re-implements those axes.

Spec basis (live-cited 2026-12-25 via search_hub):
  * WHATWG HTML "The datalist element" — "datalist is hooked up to an input
    using the list attribute", and "Each option element that is a descendant of
    the datalist element, that is not disabled, and whose value is a string that
    isn't the empty string" is a suggestion. Disabled and empty-value options
    therefore contribute nothing (D4/D5).
    https://html.spec.whatwg.org/multipage/form-elements.html#the-datalist-element
  * MDN ``<datalist>`` — "Each <option> element should have a value attribute";
    implicit role is ``listbox`` and "No role permits or overrides" it; the
    content model is phrasing content or zero-or-more ``option``.
    https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/datalist
  * MDN ``input/list`` — supported states are text, search, url, tel, email,
    number, month, week, date, time, datetime-local, range, color. The rest
    accept the attribute in source and ignore it (D8).
    https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/list

Run: python3 -m pytest tests/test_wave181_datalist_option_lint_cli.py -q
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "html_datalist_option_lint_cli.py"
SITE = ROOT / "site"

spec = importlib.util.spec_from_file_location("dlint", SCRIPT)
dlint = importlib.util.module_from_spec(spec)
sys.modules["dlint"] = dlint
spec.loader.exec_module(dlint)


def page(tmp_path: Path, name: str, body: str) -> Path:
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<!DOCTYPE html><html lang=\"en\"><head><title>t</title>"
                 "</head><body>" + body + "</body></html>", encoding="utf-8")
    return p


def run(tmp_path: Path, *argv: str) -> int:
    return dlint.main(["--root", str(tmp_path), *argv])


def report(root: Path, tag: str, *argv: str) -> dict:
    """Run the CLI at the process boundary, read back the JSON it wrote."""
    out = root.parent / f"w181-{tag}.json"
    rc = dlint.main(["--root", str(root), "--json-out", str(out), *argv])
    payload = json.loads(out.read_text(encoding="utf-8"))
    payload["_rc"] = rc
    return payload


def codes(payload: dict) -> set:
    return {(f["page"], f["code"]) for f in payload["findings"]}


# ---------------------------------------------------------------- P1 binding
def test_binding_laws_d1_d2_d3(tmp_path: Path) -> None:
    """D1 unnamed datalist, D2 dangling/empty list, D3 orphan datalist."""
    page(tmp_path, "d1.html",
         "<datalist><option value='x'>X</option></datalist>")
    page(tmp_path, "d1b.html",
         "<datalist id='   '><option value='q'>Q</option></datalist>")
    page(tmp_path, "d2.html", "<input type='text' list='nope'>")
    page(tmp_path, "d2b.html", "<input type='text' list>")        # value-less
    page(tmp_path, "d3.html", "<datalist id='unused'>"
                              "<option value='a'>A</option></datalist>")
    page(tmp_path, "clean.html", "<datalist id='ok'>"
                                 "<option value='a'>A</option>"
                                 "<option>B</option></datalist>"
                                 "<input type='search' list='ok'>")
    payload = report(tmp_path, "p1")
    got = codes(payload)
    assert ("d1.html", "D1") in got and ("d1b.html", "D1") in got, \
        "missing and whitespace-only id are both unreachable"
    assert ("d2.html", "D2") in got and ("d2b.html", "D2") in got
    assert ("d3.html", "D3") in got
    assert not any(p == "clean.html" for p, _ in got), \
        f"clean page must raise nothing, got {sorted(got)}"
    assert payload["_rc"] == 1
    s = payload["summary"]
    assert s["datalists"] == 4 and s["options"] == 5
    assert s["pages_with_datalists"] == 4 and s["pages_with_list_refs"] == 3
    assert s["by_code"] == {"D1": 2, "D2": 2, "D3": 1}
    assert s["pages"] == 6

    # D3 alone is advisory: clean rc unless --strict-advisories is asked for.
    only = tmp_path.parent / f"{tmp_path.name}-onlyd3"
    page(only, "orphan.html",
         "<datalist id='o'><option value='v'>V</option></datalist>")
    assert run(only) == 0
    assert report(only, "p1b")["summary"]["clean"] is True
    assert run(only, "--strict-advisories") == 1


# --------------------------------------------------------- D8 host inertness
def test_list_attribute_inert_on_wrong_host(tmp_path: Path) -> None:
    """D8: list resolves to a real datalist, but the host ignores it."""
    page(tmp_path, "ta.html", "<datalist id='c'><option value='Oslo'>"
                              "<textarea list='c'></textarea>")
    page(tmp_path, "pw.html", "<datalist id='c2'><option value='Riga'>"
                              "<input list='c2' type='password'>")
    page(tmp_path, "cb.html", "<datalist id='c3'><option value='Riga'>"
                              "<input list='c3' type='checkbox'>")
    page(tmp_path, "div.html", "<datalist id='c6'><option value='Riga'>"
                               "<div list='c6'></div>")
    page(tmp_path, "noattr.html", "<datalist id='c4'><option value='Riga'>"
                                  "<input list='c4'>")   # default state = text
    page(tmp_path, "num.html", "<datalist id='c5'><option value='1'>"
                               "<input list='c5' type='number'>")
    page(tmp_path, "date.html", "<datalist id='c7'><option value='2026-01'>"
                                "<input list='c7' type='datetime-local'>")
    payload = report(tmp_path, "p2")
    got = codes(payload)
    assert {("ta.html", "D8"), ("pw.html", "D8"), ("cb.html", "D8"),
            ("div.html", "D8")} <= got
    assert not any(p in ("noattr.html", "num.html", "date.html")
                   for p, _ in got), \
        "text-default, number and datetime-local all support list"
    assert payload["_rc"] == 1
    assert payload["summary"]["by_code"] == {"D8": 4}
    details = " ".join(f["detail"] for f in payload["findings"])
    assert "textarea" in details and "<div>" in details
    assert "password" in details and "checkbox" in details


# --------------------------------------------- D4/D5/D6 dead-suggestion laws
def test_option_value_laws_fire_in_orphans_too(tmp_path: Path) -> None:
    """Empty / disabled / duplicate suggestions. W181 regression guard: the
    option scan must NOT be gated on the datalist being referenced."""
    page(tmp_path, "dead.html", "<datalist id='orphan'>"
                                "<option value=''></option>"           # D4 attr
                                "<option>   </option>"                 # D4 text
                                "<option disabled value='Old'>Old</option>"  # D5
                                "<option value='Riga'>Riga</option>"
                                "<option value='Riga'>again</option>"  # D6
                                "</datalist>")
    payload = report(tmp_path, "p3")
    triples = {(f["page"], f["code"], f["detail"]) for f in payload["findings"]}
    assert any("value attribute is empty" in d for _, _, d in triples), \
        f"explicit empty value not distinguished: {sorted(triples)}"
    assert any("no value attribute and no text" in d for _, _, d in triples)
    assert ("dead.html", "D5", "disabled option is filtered from the "
            "suggestion set") in triples
    assert payload["summary"]["advisories"] == 3   # D3 + D5 + D6
    assert sum(1 for _, c, _ in triples if c == "D6") == 1, \
        "a repeated value reports once, not once per repeat"
    assert payload["summary"]["by_code"] == {"D3": 1, "D4": 2, "D5": 1, "D6": 1}
    assert payload["summary"]["errors"] == 2      # the two D4 rows

    # Same defects inside a REFERENCED datalist: options still reported, D3 gone.
    page(tmp_path, "dead.html", "<datalist id='orphan'>"
                                "<option value=''></option></datalist>"
                                "<input type='text' list='orphan'>")
    second = report(tmp_path, "p3b")
    assert ("dead.html", "D4") in codes(second)
    assert ("dead.html", "D3") not in codes(second)
    assert second["summary"]["by_code"] == {"D4": 1}
    assert second["summary"]["errors"] == 1 and second["summary"]["advisories"] == 0
    assert second["_rc"] == 1


# ------------------------------------------------- D7/D9 + tolerant parsing
def test_role_and_no_option_laws_with_tolerant_parse(tmp_path: Path) -> None:
    """D7 role override, D9 empty bound datalist, plus the parser traps: an
    omitted </option> must keep options as siblings (else every descendant walk
    double-counts), options nested in wrappers are still descendants, and an
    id-less optionless datalist raises both D1 and D9."""
    page(tmp_path, "role.html", "<datalist id='r' role='list'>"
                                "<option value='a'>A</option></datalist>"
                                "<input list='r' type='text'>")
    page(tmp_path, "role2.html", "<datalist role='presentation'></datalist>")
    page(tmp_path, "empty.html", "<datalist id='e'></datalist>"
                                 "<input list='e' type='text'>")
    page(tmp_path, "tight.html", "<datalist id='t'>"        # no </option> tags
                                 "<option value='Oslo'>"
                                 "<option value='Riga'>"
                                 "</datalist><input list='t'>")
    page(tmp_path, "nested.html", "<datalist id='n'><div><span>"
                                  "<option value='x'>X</option></span></div>"
                                  "</datalist><input list='n'>")
    payload = report(tmp_path, "p4")
    got = codes(payload)
    assert ("role.html", "D7") in got and ("role2.html", "D7") in got
    assert ("empty.html", "D9") in got
    assert {("role2.html", "D1"), ("role2.html", "D9")} <= got
    assert ("tight.html", "D6") not in got, \
        "omitted </option> must not nest options into duplicate descendants"
    assert not any(p == "nested.html" for p, _ in got), \
        "options inside wrapper elements are valid descendants"
    assert payload["summary"]["options"] == 4
    assert payload["_rc"] == 1
    assert {f["code"] for f in payload["errors"]} == {"D1", "D7", "D9"}
    assert payload["advisories"] == []
    law = {f["code"]: f["law"] for f in payload["findings"]}
    assert law["D7"] == dlint.LAWS["D7"], "each finding carries its law text"


# ------------------------------------------------- live tree + CLI contract
def test_live_site_is_clean_and_cli_contract_holds() -> None:
    """The live tree is datalist-free today: that is the regression pin. Plus
    the CLI contract: InputLaw rc=2, stdout purity, determinism, no path leak,
    --md-out/--exclude behaviour."""
    payload = report(SITE, "p5")
    assert payload["_rc"] == 0, payload["findings"]
    s = payload["summary"]
    assert s["clean"] is True and s["errors"] == 0 and s["advisories"] == 0
    assert s["pages"] >= 100 and s["datalists"] == 0 and s["list_refs"] == 0
    assert payload["findings"] == [] and s["pages_with_findings"] == []
    # The lone 'list="0"' grep hit in site/index.html is data-list, not list=.
    idx = (SITE / "index.html").read_text(encoding="utf-8", errors="replace")
    assert 'list="' not in idx.replace('data-list="', "DATA-")

    # --json alone: stdout is exactly one JSON document, status on stderr.
    proc = subprocess.run([sys.executable, str(SCRIPT), "--root", str(SITE),
                           "--json"], capture_output=True, text=True,
                          check=False)
    assert proc.returncode == 0
    assert json.loads(proc.stdout)["schema"] == dlint.SCHEMA
    assert "datalist-option-lint:" in proc.stderr

    # Determinism across runs; sorted findings; no absolute path in the payload.
    assert json.dumps(report(SITE, "p5b"), sort_keys=True) == \
        json.dumps(payload, sort_keys=True)
    blob = json.dumps({k: v for k, v in payload.items() if k != "root"})
    assert str(SITE.parent) not in blob and "/home/" not in blob

    # InputLaw: rc 2, stderr message, nothing written.
    out = SITE.parent / "w181-never-written.json"
    if out.exists():
        out.unlink()
    assert dlint.main(["--root", "/definitely/not/here"]) == 2
    assert dlint.main(["--root", str(SITE / "index.html")]) == 2
    with tempfile.TemporaryDirectory() as td:
        assert dlint.main(["--root", td, "--json-out", str(out)]) == 2
    assert not out.exists()

    # Markdown rendering: laws table complete; clean tree says so.
    md = dlint.render_md(payload, "title-check")
    assert md.startswith("# title-check") and "No findings" in md
    for code in dlint.LAWS:
        assert f"|{code}|{dlint.SEVERITY[code]}|" in md

    # --exclude drops a page from the census entirely.
    with tempfile.TemporaryDirectory() as td:
        box = Path(td)
        page(box, "a.html", "<datalist id='x'></datalist><input list='x'>")
        page(box, "sub/b.html", "<datalist id='y'></datalist><input list='y'>")
        both = report(box, "p5c")
        assert both["summary"]["pages"] == 2
        assert both["summary"]["by_code"] == {"D9": 2}
        kept = report(box, "p5d", "--exclude", "sub/*.html")
        assert kept["summary"]["pages"] == 1
        assert [p["page"] for p in kept["pages"]] == ["a.html"]
