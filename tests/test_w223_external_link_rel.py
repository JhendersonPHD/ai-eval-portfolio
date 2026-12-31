"""tests for tools/check_external_link_rel.py (mm2 wave 223) — 6 pins.

importlib-loaded like the sibling W222/W201 suites; main(argv) runs against
tmp_path fixtures only. No repo tree copied, no network, no browser. Pins:
(1) injected <a target=_blank> with no rel fires L1, a named window fires L1
too, rel="noopener noreferrer" is safe, target=_self/_top is inert; (2) rel
carrying opener fires L2 even beside noopener, rel token duplicate counted,
NoOpener-only fires A3 advisory not a finding; (3) noopener-without-
noreferrer is advisory A1 (rc 0, promoted by --strict-advisories), and
target="${t}" is A2 never L1; (4) inline <script> laws: window.open without
a noopener feature string fires L3, .target='_blank' + rel line guards,
a guard written ONLY in a comment cannot fake it, and text/template +
application/json bodies are exempt; (5) axis split: the SAME creation
shapes in a STANDALONE .js file stay silent here (W107 J1/J2 own them —
proved by running W107 on the same fixture), while injected <a literals
fire in .js; (6) CLI laws: rc 2 missing root / --top 0 without traceback,
byte-identical reruns, page.html-only root scans zero files, and the
shared banned token refuses rc 3 naming only the path.
"""
from __future__ import annotations

import importlib.util as _ilu
import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "tools" / "check_external_link_rel.py"


def _load_script(path: Path, modname: str):
    spec = _ilu.spec_from_file_location(modname, path)
    assert spec is not None and spec.loader is not None
    mod = _ilu.module_from_spec(spec)
    sys.modules[modname] = mod
    spec.loader.exec_module(mod)
    return mod


_mod = _load_script(SCRIPT, "w223_external_link_rel")
_shared = _load_script(ROOT / "scripts" / "check_srcset_width_audit.py",
                       "w223_shared_tokens")
BANNED = list(_shared.BANNED_SFW_TOKENS)
assert BANNED, "shared token list must be non-empty"


def _runx(argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out):
        # stderr passthrough would interleave; capture via contextlib too
        from contextlib import redirect_stderr
        with redirect_stderr(err):
            rc = _mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


def _w(root: Path, name: str, body: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return p


def _json(rc_expected: int, root: Path, *extra: str) -> dict:
    rc, out, err = _runx([str(root), "--json", *extra])
    assert rc == rc_expected, (rc, err, out)
    return json.loads(out)


def _laws(d: dict):
    f = [(r["file"].split("/")[-1], x["law"]) for r in d["reports"] for x in r["findings"]]
    a = [(r["file"].split("/")[-1], x["law"]) for r in d["reports"] for x in r["advisories"]]
    return f, a


def test_pin1_injected_anchor_l1_named_inert(tmp_path):
    _w(tmp_path, "a.js", 'el.innerHTML = \'<a href="https://x.example" target="_blank">go</a>\';\n')
    _w(tmp_path, "n.js", 'var s = `<a target="crm_tab" href="https://y.example">named</a>`;\n')
    _w(tmp_path, "s.js", 'var s = "<a target=\'_blank\' rel=\'noopener noreferrer\' href=\'https://z.example\'>ok</a>";\n')
    _w(tmp_path, "i.js", 'var s = "<a target=_self href=/local>i</a>";\n')
    d = _json(1, tmp_path)
    f, _a = _laws(d)
    assert sorted(f) == [("a.js", "L1"), ("n.js", "L1")], f
    assert d["counters"]["anchors_seen"] == 4
    assert d["counters"]["context_anchors"] == 3  # a, n, s (i is inert)
    assert d["counters"]["safe_injected"] == 1
    assert d["counters"]["named_target"] == 1


def test_pin2_opener_reattach_dupes_case(tmp_path):
    _w(tmp_path, "o.js", 'var s = "<a target=_blank rel=\'opener noopener\' href=https://x>o</a>";\n')
    _w(tmp_path, "p.js", 'var s = "<a target=_blank rel=noopener rel=\'noopener noopener\' href=https://x>p</a>";\n')
    _w(tmp_path, "c.js", 'var s = "<a target=_blank rel=NoOpener href=https://x>c</a>";\n')
    d = _json(1, tmp_path)
    f, a = _laws(d)
    assert f == [("o.js", "L2")], f  # opener wins over co-declared noopener
    assert d["counters"]["rel_duplicate_tokens"] == 1
    assert ("p.js", "A1") in a  # p.js safe via noopener, no noreferrer
    assert ("c.js", "A3") in a and ("c.js", "A1") in a  # case advisory + referrer
    assert not any(x[0] == "c.js" for x in f), "NoOpener is spec-valid, not a finding"


def test_pin3_advisories_strict_promotion(tmp_path):
    _w(tmp_path, "r.js", 'var s = "<a target=_blank rel=noopener href=https://x>r</a>";\n')
    _w(tmp_path, "t.js", 'function mk(t){ return `<a target="${t}" rel=noopener noreferrer href=https://x>i</a>`; }\n')
    d = _json(0, tmp_path)  # advisories only => rc 0
    f, a = _laws(d)
    assert f == []
    assert ("r.js", "A1") in a and ("t.js", "A2") in a, a
    assert d["counters"]["safe_injected"] == 1  # r.js counted safe (A1 is advisory)
    rc2, _o, _e = _runx([str(tmp_path), "--json", "--strict-advisories"])
    assert rc2 == 1


def test_pin4_inline_script_laws(tmp_path):
    html_doc = """<html><body>
<script>
function pop(){ var win = window.open('https://third.example'); win.focus(); }
function ok(){ var a = document.createElement('a');
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  document.body.appendChild(a); }
function fake(){ var b = document.createElement('a');
  // b.rel = 'noopener';
  b.target = '_blank';
  document.body.appendChild(b); }
</script>
<script type="text/template"><a target="_blank" href="https://t.example">tpl</a></script>
<script type="application/json">{"x": "window.open('https://j.example')"}</script>
</body></html>"""
    _w(tmp_path, "p.html", html_doc)
    d = _json(1, tmp_path)
    rep = d["reports"][0]
    laws = [f["law"] for f in rep["findings"]] + [a["law"] for a in rep["advisories"]]
    assert laws.count("L3") == 2, rep["findings"]  # pop() window.open + fake() comment-guard
    assert rep["counters"]["window_open_calls"] == 1, "json-script body exempt"
    assert rep["counters"]["target_assigns"] == 2, "text/template exempt"
    assert rep["counters"]["assigns_guarded"] == 1, "ok() guarded, fake() not"
    assert "A1" not in laws and d["counters"]["safe_injected"] == 0, "no anchors here"


def test_pin5_axis_split_js_silent(tmp_path):
    # same creation shapes in a STANDALONE .js: W223 silent, W107 owns them
    _w(tmp_path, "l.js", "var a = document.createElement('a');\na.target = '_blank';\ndocument.body.append(a);\n")
    _w(tmp_path, "w.js", "window.open('https://x.example');\n")
    # but injected <a> literals DO fire in .js (all four html parsers miss them)
    _w(tmp_path, "k.js", 'var s = "<a target=_blank href=https://y>y</a>";\n')
    d = _json(1, tmp_path)
    f, _a = _laws(d)
    assert f == [("k.js", "L1")], f
    assert d["counters"]["target_assigns"] == 0 and d["counters"]["window_open_calls"] == 0
    # coexistence: W107 catches exactly what we skip
    w107 = _load_script(ROOT / "scripts" / "check_anchor_rel_noopener.py", "w107_ref")
    _runx([str(tmp_path), "--json"])  # keep harness hot
    import subprocess
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_anchor_rel_noopener.py"),
                        "--root", str(tmp_path), "--json"], capture_output=True, text=True)
    assert p.returncode == 1, p.stderr
    j = json.loads(p.stdout)
    jserr = json.dumps(j)
    assert "J1" in jserr and "J2" in jserr, "W107 owns the standalone .js creation axis"
    assert w107  # loaded module symbol referenced to keep the coexistence import honest


def test_pin6_cli_laws_determinism_page_sfw(tmp_path):
    _w(tmp_path, "z.js", 'var s = "<a target=_blank href=https://x>z</a>";\n')
    d1 = _json(1, tmp_path)
    rc, out, err = _runx([str(tmp_path / "nope"), "--json"])
    assert rc == 2 and "not found" in err and "Traceback" not in err
    rc, out, err = _runx([str(tmp_path), "--top", "0"])
    assert rc == 2 and "Traceback" not in err
    rc, out, err = _runx([str(tmp_path), "--json"])
    assert out == json.dumps(d1, sort_keys=True, indent=1) + "\n", "byte-identical"
    sub = tmp_path / "sub"
    _w(sub, "page.html", '<script>window.open("https://x")</script>')
    d2 = _json(0, sub)
    assert d2["files"] == 0, d2  # page.html hard-excluded at walk time
    _w(tmp_path, "bad.js", 'var s = "<a target=_blank href=https://x>%s</a>";\n' % BANNED[0])
    rc, out, err = _runx([str(tmp_path), "--json"])
    assert rc == 3, rc
    assert "bad.js" in err, err
    assert BANNED[0] not in err and BANNED[0] not in out, "never echo matched text"
