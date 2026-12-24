"""Wave 271 — html_lang_attr_audit_cli laws (BCP47 matrix, L1-L5, A1-A3, CLI rc)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "html_lang_attr_audit_cli.py"
spec = importlib.util.spec_from_file_location("hla", SCRIPT)
hla = importlib.util.module_from_spec(spec)
sys.modules["hla"] = hla
spec.loader.exec_module(hla)


def page(tmp_path, name, html_open, extra=""):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<!DOCTYPE html>" + html_open +
                 "<head><title>t</title></head><body>" + extra +
                 "</body></html>", encoding="utf-8")
    return p


def run(tmp_path, *argv):
    return hla.main(["--root", str(tmp_path), *argv])


def kinds(payload):
    return {(f["page"], f["rule"]) for f in payload["findings"]}


# ---------------------------------------------------------------- P1
def test_bcp47_matrix():
    """RFC 5646 syntax: shapes the ABNF admits vs the ones it forbids."""
    ok = ["en", "EN", "en-US", "zh-Hans", "zh-Hans-CN", "de-DE-1996",
          "sl-rozaj-biske", "de-ch-1901", "i-klingon", "x-hactib",
          "zh-guoyu", "en-GB-oed", "sgn-BE-FR", "art-x-eo",
          "en-a-bbb-x-a", "cmn-Hans-CN", "en-Latn-US-fonipa-1234567",
          "und", "de-de"]
    bad = ["english",            # 5-8 ALPHA primaries reserved: none registered
           "e", "1", "abcd1",    # wrong primary lengths/charset
           "en-", "en--US",      # empty subtag
           "en_US", "EN- ",      # underscore / trailing space
           "en x-a", "en.x",     # punctuation
           "i-unknownproto",     # i-form not grandfathered
           "x", "x-", "en-x",    # private-use without a 1-8ALNUM tail
           "en-a",               # singleton with no extension value
           "en-a-b",             # singleton value shorter than 3
           "en-Latn-x", "1234"]
    for tag in ok:
        assert hla.is_bcp47_tag(tag), f"expected valid: {tag}"
    for tag in bad:
        assert not hla.is_bcp47_tag(tag), f"expected invalid: {tag}"


# ---------------------------------------------------------------- P2
def test_root_declaration_laws(tmp_path):
    """L1 missing / L2 empty / L4 lang-vs-xml:lang / L5 duplicate <html>."""
    page(tmp_path, "missing.html", "<html>")
    page(tmp_path, "empty.html", '<html lang="">')
    page(tmp_path, "bare.html", "<html lang>")          # value-less = empty
    page(tmp_path, "conflict.html", '<html lang="en" xml:lang="fr">')
    page(tmp_path, "same.html", '<html lang="EN" xml:lang="en">')  # case-equal
    page(tmp_path, "twice.html", '<html lang="en"><html lang="fr">')
    page(tmp_path, "clean.html", '<html lang="en-GB">')
    assert run(tmp_path) == 1
    out = tmp_path.parent / "p2.json"
    assert run(tmp_path, "--json-out", str(out)) == 1
    rep = json.loads(out.read_text())
    ks = kinds(rep)
    assert ("missing.html", "missing_page_lang") in ks
    assert ("empty.html", "empty_page_lang") in ks
    assert ("bare.html", "empty_page_lang") in ks
    assert ("conflict.html", "xmllang_conflict") in ks
    assert ("twice.html", "multiple_html_elements") in ks
    assert ("same.html", "xmllang_conflict") not in ks
    assert ("clean.html", "missing_page_lang") not in ks
    assert rep["pages_judged"] == 7 and rep["pages_clean"] == 2
    assert rep["findings_by_code"]["L1"] == 1
    assert rep["findings_by_code"]["L2"] == 2


# ---------------------------------------------------------------- P3
def test_l3_covers_every_element(tmp_path):
    """H58: inner lang/xml:lang values are BCP 47 too; empty inner = reset."""
    page(tmp_path, "span.html", '<html lang="en">',
         extra='<span lang="en_US">x</span><p xml:lang="fr">y</p>')
    page(tmp_path, "reset.html", '<html lang="en">',
         extra='<span lang="">inherited</span>')
    page(tmp_path, "root-bad.html", '<html lang="english">')
    assert run(tmp_path) == 1
    out = tmp_path.parent / "p3.json"
    run(tmp_path, "--json-out", str(out))
    rep = json.loads(out.read_text())
    details = {f["page"]: f["detail"] for f in rep["findings"]
               if f["code"] == "L3"}
    assert "span.html" in details and "en_US" in details["span.html"]
    assert "reset.html" not in kinds(rep)          # lang="" inherits legally
    assert ("root-bad.html", "invalid_bcp47_tag") in kinds(rep)
    assert rep["errors"] == 2 and rep["advisories"] == 0


# ---------------------------------------------------------------- P4
def test_advisories_fragment_body_und(tmp_path):
    """A1 fragments unjudged; A2 body hint rides with L1; A3 und default."""
    frag = tmp_path / "partials"
    frag.mkdir()
    (frag / "card.html").write_text(
        '<div lang="de-de"><span lang="bad_tag">x</span></div>',
        encoding="utf-8")
    (tmp_path / "bodyhint.html").write_text(
        '<!DOCTYPE html><html><head></head><body lang="fr">z</body></html>',
        encoding="utf-8")
    page(tmp_path, "und.html", '<html lang="und">')
    assert run(tmp_path) == 1
    out = tmp_path.parent / "p4.json"
    run(tmp_path, "--json-out", str(out))
    rep = json.loads(out.read_text())
    ks = kinds(rep)
    assert ("partials/card.html", "fragment_not_judged") in ks
    assert ("partials/card.html", "invalid_bcp47_tag") in ks  # L3 still applies
    assert ("bodyhint.html", "missing_page_lang") in ks
    assert ("bodyhint.html", "body_lang_hint") in ks
    assert ("und.html", "undefined_language_default") in ks
    assert rep["fragments_skipped"] == 1 and rep["pages_judged"] == 2
    # A body-level lang never becomes the page default (L1 owns that page),
    # so only the und page lands in the census.
    assert rep["lang_census"] == {"und": 1}


# ---------------------------------------------------------------- P5
def test_cli_input_laws_and_strict(tmp_path):
    """rc 2 bad root / output inside root; --strict-advisories; --exclude."""
    page(tmp_path, "a.html", '<html lang="en">')
    frag = tmp_path / "partials"
    frag.mkdir()
    (frag / "card.html").write_text("<div>x</div>", encoding="utf-8")
    assert hla.main(["--root", str(tmp_path / "nope")]) == 2
    assert run(tmp_path, "--md-out", str(tmp_path / "in.md")) == 2
    assert not (tmp_path / "in.md").exists()
    # clean tree except fragment: rc 0; strict promotes A1 to rc 1
    md = tmp_path.parent / "p5.md"
    js = tmp_path.parent / "p5.json"
    assert run(tmp_path, "--md-out", str(md), "--json-out", str(js)) == 0
    assert md.read_text().startswith("# HTML")
    rep = json.loads(js.read_text())
    assert rep["findings_by_code"]["A1"] == 1
    assert run(tmp_path, "--strict-advisories") == 1
    # excluding the fragment leaves a pure clean run, rc 0 even strict
    ex = tmp_path.parent / "p5ex.json"
    assert run(tmp_path, "--exclude", "partials/*", "--strict-advisories",
               "--json-out", str(ex)) == 0
    rep = json.loads(ex.read_text())
    assert rep["pages_scanned"] == 1 and rep["errors"] == 0
    assert rep["advisories"] == 0
