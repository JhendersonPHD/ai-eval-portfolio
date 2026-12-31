"""W489 offline tests for scripts/html_role_semantics_lint_cli.py.

Pure stdlib + pytest tmp_path fixtures; no network, no clock, no repo state.
Non-vacuity: every law (R1-R6) fires on a crafted fixture here, and every
false-positive class the design rejects is pinned as a NON-fire.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import html_role_semantics_lint_cli as M  # noqa: E402

CLI = ROOT / "scripts" / "html_role_semantics_lint_cli.py"


def page(tmp_path: Path, name: str, body: str) -> Path:
    d = tmp_path / "a"
    d.mkdir(exist_ok=True)
    (d / name).write_text("<!doctype html><html><body>" + body + "</body></html>",
                          encoding="utf-8")
    return d


def laws(rep):
    return sorted((f["law"], f["page"], f["token"]) for f in rep["findings"])


def rows(rep, law):
    return [f for f in rep["findings"] if f["law"] == law]


# ------------------------------------------------------------------ vocabulary
def test_vocab_matches_aria12_concrete_set():
    """complementary/tabpanel were the two silent omissions caught live — pin."""
    assert "complementary" in M.VALID_ROLES
    assert "tabpanel" in M.VALID_ROLES
    assert "gridcell" in M.VALID_ROLES
    assert "treegrid" in M.VALID_ROLES


def test_abstract_roles_excluded_from_concrete():
    for a in ("command", "composite", "input", "landmark", "range", "roletype",
              "structure", "widget", "window"):
        assert a in M.ABSTRACT_ROLES
        assert a not in M.VALID_ROLES


# ------------------------------------------------------------------ R1 unknown
def test_R1_unknown_token_fires(tmp_path):
    d = page(tmp_path, "a.html", '<div role="wiget">x</div>')
    rep = M.audit(["a"], d.parent, [], False)
    r = rows(rep, "R1")
    assert len(r) == 1 and r[0]["token"] == "wiget"
    assert r[0]["severity"] == "error"


def test_R1_image_for_img_typo(tmp_path):
    d = page(tmp_path, "a.html", '<span role="image">i</span>')
    rep = M.audit(["a"], d.parent, [], False)
    assert [f["token"] for f in rows(rep, "R1")] == ["image"]


def test_R1_all_tokens_unknown_reports_joined(tmp_path):
    d = page(tmp_path, "a.html", '<div role="nonsense bogus">x</div>')
    rep = M.audit(["a"], d.parent, [], False)
    assert rows(rep, "R1")[0]["token"] == "nonsense,bogus"


def test_R6_dpub_extension_not_unknown(tmp_path):
    """DPUB-ARIA 1.1 is a registered extension vocabulary: doc-toc must NOT
    be reported as an unknown token (R1), but IS flagged as web-inappropriate
    extension semantics (R6)."""
    d = page(tmp_path, "a.html", '<nav role="doc-toc">t</nav>')
    rep = M.audit(["a"], d.parent, [], False)
    assert not rows(rep, "R1")
    assert [f["token"] for f in rows(rep, "R6")] == ["doc-toc"]


def test_R1_doc_preamble_suggests_real_role(tmp_path):
    """Live site finding: doc-preamble is NOT a DPUB role; the advice must
    name near neighbours instead of a bare 'not a role'."""
    d = page(tmp_path, "a.html", '<div role="doc-preamble">x</div>')
    rep = M.audit(["a"], d.parent, [], False)
    r = rows(rep, "R1")
    assert len(r) == 1 and r[0]["token"] == "doc-preamble"
    assert "did you mean" in r[0]["detail"]
    assert "doc-" in r[0]["detail"].split("did you mean")[1]


# ------------------------------------------------------------------ R2 abstract
def test_R2_abstract_alone(tmp_path):
    d = page(tmp_path, "a.html", '<div role="landmark">x</div>')
    rep = M.audit(["a"], d.parent, [], False)
    assert [f["token"] for f in rows(rep, "R2")] == ["landmark"]
    assert rows(rep, "R2")[0]["severity"] == "error"


def test_R2_abstract_with_concrete_fallback(tmp_path):
    d = page(tmp_path, "a.html", '<div role="widget button">x</div>')
    rep = M.audit(["a"], d.parent, [], False)
    r2 = rows(rep, "R2")
    assert len(r2) == 1 and r2[0]["token"] == "widget"
    # the concrete token still wins -> element exposed as button; no R3 on a div
    assert not rows(rep, "R3")


# ---------------------------------------------------------------- R3 redundant
@pytest.mark.parametrize("tag,role", [
    ("main", "main"), ("nav", "navigation"), ("button", "button"),
    ("header", "banner"), ("footer", "contentinfo"),
    ("aside", "complementary"), ("ul", "list"), ("li", "listitem"),
])
def test_R3_redundant_matrix(tmp_path, tag, role):
    if tag == "li":
        body = '<ul><li role="listitem">x</li></ul>'
    else:
        body = f'<{tag} role="{role}">x</{tag}>'
    d = page(tmp_path, "a.html", body)
    rep = M.audit(["a"], d.parent, [], False)
    assert [f["token"] for f in rows(rep, "R3")] == [role]
    assert rows(rep, "R3")[0]["severity"] == "advisory"


def test_R3_header_inside_main_not_redundant(tmp_path):
    """scoped header is implicit generic, so role=banner CHANGES exposure."""
    d = page(tmp_path, "a.html", '<main><header role="banner">h</header></main>')
    rep = M.audit(["a"], d.parent, [], False)
    assert not rows(rep, "R3")


def test_R3_anchor_without_href_not_redundant(tmp_path):
    d = page(tmp_path, "a.html", '<a role="link">no href</a>')
    rep = M.audit(["a"], d.parent, [], False)
    assert not rows(rep, "R3")


def test_R3_empty_alt_img_presentation(tmp_path):
    d = page(tmp_path, "a.html", '<img alt="" role="presentation">')
    rep = M.audit(["a"], d.parent, [], False)
    r = rows(rep, "R3")
    assert len(r) == 1 and "empty alt" in r[0]["detail"]


def test_R3_section_region_needs_name(tmp_path):
    d = page(tmp_path, "a.html",
             '<section role="region" aria-label="Sales">named</section>'
             '<section role="region">unnamed</section>')
    rep = M.audit(["a"], d.parent, [], False)
    r = rows(rep, "R3")
    # ONE fire: named section's implicit role IS region (redundant);
    # unnamed section is implicit generic, so role=region CHANGES exposure.
    assert len(r) == 1 and r[0]["token"] == "region"


def test_R3_form_only_redundant_when_named(tmp_path):
    # HTML-AAM: <form> is implicit 'form' ONLY with an accessible name;
    # bare <form role="form"> CHANGES exposure (generic -> form) — no R3.
    page(tmp_path, "bare.html", '<form role="form">x</form>')
    page(tmp_path, "named.html", '<form aria-label="q" role="form">x</form>')
    rep = M.audit(["a"], tmp_path, [], False)
    r = rows(rep, "R3")
    assert len(r) == 1 and r[0]["page"].endswith("named.html")


# ------------------------------------------------------------------- R4 conflict
def test_R4_button_presentation(tmp_path):
    d = page(tmp_path, "a.html", '<button role="presentation">b</button>')
    rep = M.audit(["a"], d.parent, [], False)
    assert len(rows(rep, "R4")) == 1
    assert rows(rep, "R4")[0]["severity"] == "error"


def test_R4_anchor_href_and_tabindex_div(tmp_path):
    d = page(tmp_path, "a.html",
             '<a href="/x" role="none">l</a>'
             '<div role="presentation" tabindex="0">t</div>')
    rep = M.audit(["a"], d.parent, [], False)
    assert len(rows(rep, "R4")) == 2


def test_R4_hidden_input_exempt(tmp_path):
    d = page(tmp_path, "a.html",
             '<input type="hidden" role="presentation">')
    rep = M.audit(["a"], d.parent, [], False)
    assert not rows(rep, "R4")


def test_R4_contenteditable_div(tmp_path):
    d = page(tmp_path, "a.html", '<div role="none" contenteditable="true">c</div>')
    rep = M.audit(["a"], d.parent, [], False)
    assert len(rows(rep, "R4")) == 1


# ------------------------------------------------------------------ R5 nonrendered
def test_R5_style_script_roles(tmp_path):
    page(tmp_path, "a.html",
         '</body><style role="main">x</style><script role="button">y</script>')
    page(tmp_path, "c.html",
         '<head><title role="banner">t</title><meta role="note">')
    rep = M.audit(["a"], tmp_path, [], False)
    toks = sorted(f["tag"] for f in rows(rep, "R5"))
    assert toks == ["meta", "script", "style", "title"]
    # nonrendered short-circuit: R5 rows carry no R3/R6 double-report
    assert all(f["law"] == "R5" for f in rows(rep, "R5"))
    assert not [f for f in rep["findings"]
                if f["tag"] in ("style", "title", "meta", "script")
                and f["law"] != "R5"]


# ------------------------------------------------------------------ R6 hygiene
def test_R6_empty_role(tmp_path):
    d = page(tmp_path, "a.html", '<div role="">x</div><div role="   ">y</div>')
    rep = M.audit(["a"], d.parent, [], False)
    assert len(rows(rep, "R6")) == 2


def test_R6_case_and_space_spelling(tmp_path):
    d = page(tmp_path, "a.html", '<span role="Button">b</span>'
             '<span role=" main ">m</span>')
    rep = M.audit(["a"], d.parent, [], False)
    r = rows(rep, "R6")
    assert sorted(f["token"] for f in r) == [" main ", "Button"]
    assert not rows(rep, "R3")  # span has no implicit main/button role


def test_R6_fallback_two_valid_tokens(tmp_path):
    d = page(tmp_path, "a.html", '<span role="button link">bl</span>')
    rep = M.audit(["a"], d.parent, [], False)
    r = rows(rep, "R6")
    assert len(r) == 1 and "button link" == r[0]["token"]
    assert "button" in r[0]["detail"] and "link" in r[0]["detail"]


def test_R6_fallback_dead_unknown_token(tmp_path):
    d = page(tmp_path, "a.html", '<div role="tooltip balloon">t</div>')
    rep = M.audit(["a"], d.parent, [], False)
    assert len(rows(rep, "R6")) == 1
    assert "(not a role)" in rows(rep, "R6")[0]["detail"]
    assert not rows(rep, "R1")  # tooltip IS valid — attribute not ignored


# --------------------------------------------------------------------- SVG axis
def test_svg_subtree_roles_skipped(tmp_path):
    d = page(tmp_path, "a.html",
             '<svg role="img" aria-label="v"><g role="graphics-document">x'
             '</g></svg>')
    rep = M.audit(["a"], d.parent, [], False)
    assert rep["census"]["role_elements"] == 0
    assert rep["census"]["svg_role_skipped"] == 2  # svg root + g (W195's axis)
    assert not rep["findings"]


def test_svg_close_restores_scanning(tmp_path):
    d = page(tmp_path, "a.html",
             '<svg><g role="none"></g></svg><button role="presentation">b</button>')
    rep = M.audit(["a"], d.parent, [], False)
    assert len(rows(rep, "R4")) == 1


# ---------------------------------------------------------- parser / context edge
def test_auto_close_keeps_header_context_rule(tmp_path):
    """<p> before <header> must not corrupt the ancestor stack."""
    d = page(tmp_path, "a.html", '<main><p>x<header role="banner">h</header>')
    rep = M.audit(["a"], d.parent, [], False)
    assert not rows(rep, "R3")  # header scoped in main => generic, banner != generic


def test_input_type_variants(tmp_path):
    d = page(tmp_path, "a.html",
             '<input type="search" role="searchbox">'
             '<input type="range" role="slider">'
             '<input type="checkbox" role="checkbox">')
    rep = M.audit(["a"], d.parent, [], False)
    assert len(rows(rep, "R3")) == 3


def test_select_multiple_is_listbox(tmp_path):
    d = page(tmp_path, "a.html", '<select multiple role="listbox"></select>'
             '<select role="combobox"></select>')
    rep = M.audit(["a"], d.parent, [], False)
    assert len(rows(rep, "R3")) == 2


def test_malformed_unclosed_still_scans(tmp_path):
    d = page(tmp_path, "a.html", '<div role="widget"><span role="wiget">x')
    rep = M.audit(["a"], d.parent, [], False)
    assert len(rows(rep, "R2")) == 1 and len(rows(rep, "R1")) == 1


# ------------------------------------------------------------------ allow / strict
def test_allow_suppresses_by_key(tmp_path):
    d = page(tmp_path, "a.html", '<div role="wiget">x</div>')
    import re
    rep = M.audit(["a"], d.parent, [re.compile(r"R1\|")], False)
    assert not rep["findings"]
    assert rep["rc"] == 0


def test_strict_advisories_flips_rc(tmp_path):
    d = page(tmp_path, "a.html", '<main role="main">x</main>')
    rep = M.audit(["a"], d.parent, [], False)
    assert rep["rc"] == 0 and rep["summary"]["advisories"] == 1
    rep2 = M.audit(["a"], d.parent, [], True)
    assert rep2["rc"] == 1


def test_clean_page_rc0(tmp_path):
    d = page(tmp_path, "a.html",
             '<div role="dialog" aria-label="d">x</div>'
             '<span role="status">s</span>')
    rep = M.audit(["a"], d.parent, [], True)
    assert rep["rc"] == 0 and not rep["findings"]


# -------------------------------------------------------------------- determinism
def test_deterministic_across_runs(tmp_path):
    d = page(tmp_path, "a.html", '<main role="main"></main>'
             '<div role="wiget"></div><button role="none"></button>')
    r1 = M.audit(["a"], d.parent, [], False)
    r2 = M.audit(["a"], d.parent, [], False)
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)
    pages = [f["page"] for f in r1["findings"]]
    assert pages == sorted(pages)


# ------------------------------------------------------------------------- CLI
def test_cli_rc_and_files(tmp_path):
    d = page(tmp_path, "a.html", '<div role="wiget">x</div>'
             '<main role="main">m</main>')
    jo = tmp_path / "o.json"
    mo = tmp_path / "o.md"
    r = subprocess.run([sys.executable, str(CLI), "--root", str(d),
                        "--base", str(tmp_path), "--json-out", str(jo),
                        "--md-out", str(mo)],
                       capture_output=True, text=True)
    assert r.returncode == 1
    rep = json.loads(jo.read_text())
    assert rep["schema"] == M.SCHEMA
    assert rep["summary"]["errors"] == 1
    md = mo.read_text()
    assert md.startswith("# ARIA role semantics lint")
    assert "|R1 err|" in md


def test_cli_requires_root():
    r = subprocess.run([sys.executable, str(CLI)], capture_output=True, text=True)
    assert r.returncode == 2
    assert "at least one --root" in r.stderr


def test_cli_bad_root(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), "--root",
                        str(tmp_path / "nope")], capture_output=True, text=True)
    assert r.returncode == 2
    assert "not a directory" in r.stderr


def test_cli_bad_allow_regex(tmp_path):
    d = page(tmp_path, "a.html", '<div role="wiget">x</div>')
    r = subprocess.run([sys.executable, str(CLI), "--root", str(d),
                        "--allow", "["], capture_output=True, text=True)
    assert r.returncode == 2
    assert "bad --allow" in r.stderr


def test_cli_json_stdout(tmp_path, capsys):
    d = page(tmp_path, "a.html", '<main role="main">m</main>')
    rc = M.main(["--root", str(d), "--base", str(tmp_path), "--json"])
    assert rc == 0


# -------------------------------------------------------------- census shape
def test_census_fields(tmp_path):
    d = page(tmp_path, "a.html", '<main role="main">m</main>')
    rep = M.audit(["a"], d.parent, [], False)
    c = rep["census"]
    assert c["pages"] == 1 and c["role_elements"] == 1
    assert c["redundant_by_tag"] == {"main": 1}
    assert c["tokens"] == {"main": 1}
    assert rep["summary"]["by_law"]["R3"] == 1
