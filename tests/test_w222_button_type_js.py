"""tests for tools/check_button_type_js.py (mm2 wave 222) — 6 pins.

Loaded in-process with an importlib spec (the sibling W112-W221 idiom) so
main(argv) runs against tmp_path fixtures only. No repo tree copied, no
network, no browser. Pins: (1) an injected <button> literal with no type
fires J1, inside a function named updateSearchForm it upgrades to J1F,
and type="button" stays clean; (2) type="" or type=sumbit inside a
literal fires J2 while a duplicate type attr is counted, first token
wins, no crash; (3) createElement('button') never typed fires J3,
b.type='button' clears it, b.type = kind (dynamic) guards at A2 — and a
guard written only inside a comment or a string must NOT clear J3 (the
masking law); (4) a created button interpolated into a <form template
literal fires A1 and a template-literal type="${t}" fires A3 not J2,
--strict-advisories promotes rc 0->1; (5) html scoping: inline <script>
bodies scanned, <!-- comments --> and <script type="text/template">
exempt, page.html never read even when it is the only file in a root;
(6) CLI laws: rc 2 missing root and --top 0 without traceback,
byte-identical reruns, and the shared banned token (imported from the
list, never literal here) refuses rc 3 naming only the path.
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
SCRIPT = ROOT / "tools" / "check_button_type_js.py"


def _load_script(path: Path, modname: str):
    spec = _ilu.spec_from_file_location(modname, path)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    return mod


_mod = _load_script(SCRIPT, "w222_button_type_js")
# shared banned-token list comes from the W-series source of truth, never a copy
_shared = _load_script(ROOT / "scripts" / "check_srcset_width_audit.py",
                       "w222_shared_tokens")
BANNED = list(_shared.BANNED_SFW_TOKENS)
assert BANNED, "shared token list must be non-empty"


def _runx(argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        rc = _mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _js(root: Path, name: str, body: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return p


def _json(rc_expected: int, root: Path, *extra: str) -> dict:
    rc, out, err = _runx([str(root), "--json", *extra])
    assert rc == rc_expected, (rc, err)
    return json.loads(out)


def test_pin1_injection_missing_type_and_formish_upgrade(tmp_path):
    _js(tmp_path, "a.js", "function render(){ el.innerHTML = `<button class=x>go</button>`; }\n")
    _js(tmp_path, "b.js", "function updateSearchForm(){ s += '<button>Search</button>'; }\n")
    _js(tmp_path, "c.js", 'function ok(){ s += `<button type="button">fine</button>`; }\n')
    d = _json(1, tmp_path)
    laws = {(r["file"].split("/")[-1], f["law"]) for r in d["reports"] for f in r["findings"]}
    assert laws == {("a.js", "J1"), ("b.js", "J1F")}, laws
    assert d["counters"]["clean_typed"] == 1


def test_pin2_invalid_token_empty_and_dupe_attr(tmp_path):
    _js(tmp_path, "d.js", "var t = \"<button type=''>e</button>\";\n")
    _js(tmp_path, "e.js", "var t = \"<button type=sumbit>g</button>\";\n")
    _js(tmp_path, "f.js", "var t = \"<button type=button type=submit>h</button>\";\n")
    d = _json(1, tmp_path)
    laws = [f["law"] for r in d["reports"] for f in r["findings"]]
    assert laws.count("J2") == 2, laws  # empty and 'sumbit'
    assert d["counters"]["duplicate_type_attrs"] == 1
    assert d["counters"]["clean_typed"] == 1  # f.js first token button wins


def test_pin3_created_guard_masking(tmp_path):
    _js(tmp_path, "u.js", "const b = document.createElement('button');\nb.onclick = f;\n")
    _js(tmp_path, "g.js", "const b = document.createElement('button');\nb.type = 'button';\n")
    _js(tmp_path, "dyn.js", "let k = 'button';\nconst b = document.createElement('button');\nb.type = k;\n")
    _js(tmp_path, "fake.js", "// b.type = 'button';\nconst b = document.createElement('button');\n")
    _js(tmp_path, "fake2.js", "var note = \"b.type='button'\";\nconst b = document.createElement('button');\n")
    d = _json(1, tmp_path)
    by = {r["file"].split("/")[-1]: [f["law"] for f in r["findings"]] for r in d["reports"]}
    adv = {r["file"].split("/")[-1]: [a["law"] for a in r["advisories"]] for r in d["reports"]}
    assert by["u.js"] == ["J3"]
    assert "J3" not in by["g.js"] and not adv["g.js"]
    assert "J3" not in by["dyn.js"] and adv["dyn.js"] == ["A2"]
    assert by["fake.js"] == ["J3"], "comment guard must not count"
    assert by["fake2.js"] == ["J3"], "string guard must not count"
    assert d["counters"]["created_buttons"] == 5 and d["counters"]["guarded"] == 2


def test_pin4_form_interpolation_and_template_token(tmp_path):
    _js(tmp_path, "h.js",
        "const b = document.createElement('button');\nb.type='button';\n"
        "form.innerHTML = `<div>${b}</div><form>x</form>`;\n")
    _js(tmp_path, "i.js", 'function x(t){ return `<button type="${t}">i</button>`; }\n')
    d = _json(0, tmp_path)
    laws = {a["law"] for r in d["reports"] for a in r["advisories"]}
    assert laws == {"A1", "A3"}, laws
    rc2, _out2, _err2 = _runx([str(tmp_path), "--json", "--strict-advisories"])
    assert rc2 == 1, "strict promotes advisories"


def test_pin5_html_scoping(tmp_path):
    _js(tmp_path, "p.html", "<html><body><script>"
          "x.innerHTML='<button>plain</button>';\n"
          "</script><!-- <button>hidden</button> -->"
          "<script type=\"text/template\"><button>tpl</button></script>"
          "<script type=\"application/json\">{\"k\":\"<button>data</button>\"}</script>"
          "</body></html>")
    d = _json(1, tmp_path)
    rep = d["reports"][0]
    assert [f["law"] for f in rep["findings"]] == ["J1"], rep["findings"]
    assert rep["counters"]["script_spans"] == 1  # template + json bodies excluded
    assert d["counters"]["buttons_seen"] == 1    # comment inert
    # page.html hard exclusion: the only file present => nothing scanned
    sub = tmp_path / "sub"
    _js(sub, "page.html", "<script>x='<button>na</button>'</script>")
    d2 = _json(0, sub)
    assert d2["files"] == 0, d2


def test_pin6_cli_laws_determinism_sfw(tmp_path):
    _js(tmp_path, "z.js", "const b=document.createElement('button');\n")
    d1 = _json(1, tmp_path)
    rc, out, err = _runx([str(tmp_path / "nope"), "--json"])
    assert rc == 2 and "not found" in err and "Traceback" not in err
    rc, out, err = _runx([str(tmp_path), "--top", "0"])
    assert rc == 2 and "Traceback" not in err
    rc, out, err = _runx([str(tmp_path), "--json"])
    assert out == json.dumps(d1, sort_keys=True, indent=1) + "\n", "byte-identical"
    _js(tmp_path, "bad.js", "var s = '%s <button>x</button>';\n" % BANNED[0])
    rc, out, err = _runx([str(tmp_path), "--json"])
    assert rc == 3, rc
    assert "bad.js" in err, err
    assert BANNED[0] not in err and BANNED[0] not in out, "never echo matched text"
