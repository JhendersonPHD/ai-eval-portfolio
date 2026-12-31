"""Pins for tools/svg_aria_enhancer.py — wave 198 (wt4_cua_grounding_v2).

18 pins over the SVG-to-ARIA accessibility enhancer laws: triad audit
(role/title/desc), title source priority (aria-label > figcaption >
fallback), desc synthesis + truncation, role preservation, ORDER/TOTALS,
idempotence, clean pass-through, rc 0/2/3 gates, --out atomic + stderr
receipt, --json, --check override, determinism, marker law, w100 leak law.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "svg_aria_enhancer.py"
PY = sys.executable


def _load():
    spec = importlib.util.spec_from_file_location("sae", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sae = _load()


def _run(path, *args):
    r = subprocess.run([PY, str(TOOL), str(path), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def _write(tmp_path, text, name="in.html"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


H_CLEAN = ('<figure id="f1"><svg id="c1" role="img" aria-label="Sales">'
           "<title>Sales</title><desc>Sales by month</desc>"
           '<rect width="1" height="1"/></svg>'
           "<figcaption>Sales by month</figcaption></figure>\n")
H_BARE = ('<p>pre</p><svg viewBox="0 0 10 10">'
          '<rect width="2" height="2"/></svg><p>post</p>\n')
H_ARIA = '<svg id="c2" aria-label="Traffic chart"><rect/></svg>\n'
H_FIG = ('<figure><svg id="c3"></svg>'
         "<figcaption>Revenue &amp; growth</figcaption></figure>\n")
H_ROLE = '<svg role="none"><title>T</title></svg>\n'
H_LONG = ("<figure><svg id=\"c4\"></svg><figcaption>" + "x" * 300 +
          "</figcaption></figure>\n")
H_MULTI = H_BARE + H_ARIA + H_FIG
H_NOSVG = "<p>nothing here</p>\n"


def _patched(tmp_path, text):
    """Bare-mode patched document (after the marker)."""
    p = _write(tmp_path, text)
    rc, out, _ = _run(p)
    assert rc == 0
    return out.split(sae.MARKER + "\n", 1)[1]


def test_01_constants():
    assert sae.SCHEMA == "l3-portfolio/svg-aria-enhancer/v1"
    assert sae.DESC_CAP == 240
    assert sae.AUTO_SUFFIX == " (auto description)"
    assert sae.MARKER == "--- patched html ---"
    assert len(sae.SVG_RE.findall("<svg></svg><svg><title>x</title></svg>")) == 2


def test_02_clean_passes_through(tmp_path):
    p = _write(tmp_path, H_CLEAN)
    rc, out, err = _run(p)
    assert rc == 0 and err == ""
    assert "svg #1 id=c1: clean" in out
    assert "TOTAL: 1 svgs, 0 violations (role=0 title=0 desc=0), 0 patched" in out
    assert _patched(tmp_path, H_CLEAN) == H_CLEAN  # byte-identical


def test_03_bare_svg_full_synthesis(tmp_path):
    p = _write(tmp_path, H_BARE)
    rc, out, _ = _run(p)
    assert rc == 0
    assert "svg #1 id=-: +role +title(fallback) +desc(auto)" in out
    assert ("TOTAL: 1 svgs, 3 violations "
            "(role=1 title=1 desc=1), 1 patched") in out
    html = _patched(tmp_path, H_BARE)
    assert '<svg viewBox="0 0 10 10" role="img">' in html
    assert "<title>Chart 1</title>" in html
    assert "<desc>Chart 1 (auto description)</desc>" in html
    assert html.startswith("<p>pre</p>") and html.endswith("<p>post</p>\n")


def test_04_aria_label_priority(tmp_path):
    p = _write(tmp_path, H_ARIA)
    rc, out, _ = _run(p)
    assert rc == 0
    assert "+title(aria-label)" in out and "+desc(auto)" in out
    html = _patched(tmp_path, H_ARIA)
    assert "<title>Traffic chart</title>" in html
    assert "<desc>Traffic chart (auto description)</desc>" in html


def test_05_figcaption_association(tmp_path):
    p = _write(tmp_path, H_FIG)
    rc, out, _ = _run(p)
    assert rc == 0
    assert "+title(figcaption) +desc(figcaption)" in out
    html = _patched(tmp_path, H_FIG)
    # entity-unescaped then re-escaped exactly once (law)
    assert "<title>Revenue &amp; growth</title>" in html
    assert "<desc>Revenue &amp; growth</desc>" in html
    assert "&amp;amp;" not in html  # no double-escape


def test_06_existing_role_preserved(tmp_path):
    p = _write(tmp_path, H_ROLE)
    rc, out, _ = _run(p)
    assert rc == 0
    assert "svg #1 id=-: +desc(auto)" in out  # NO +role
    html = _patched(tmp_path, H_ROLE)
    assert 'role="none"' in html and 'role="img"' not in html
    # desc fallback uses the EXISTING title text
    assert "<desc>T (auto description)</desc>" in html


def test_07_desc_truncation_law(tmp_path):
    p = _write(tmp_path, H_LONG)
    rc, out, _ = _run(p)
    assert rc == 0
    html = _patched(tmp_path, H_LONG)
    d = html.split("<desc>", 1)[1].split("</desc>", 1)[0]
    assert d == "x" * 240 + "\u2026"  # cap + ellipsis, exact length


def test_08_order_and_totals(tmp_path):
    p = _write(tmp_path, H_MULTI)
    rc, out, _ = _run(p)
    assert rc == 0
    lines = [l for l in out.splitlines() if l.startswith("svg #")]
    assert [l.split()[1] for l in lines] == ["#1", "#2", "#3"]  # document order
    assert "svg #1 id=-: +role +title(fallback) +desc(auto)" in out
    assert "svg #2 id=c2: +role +title(aria-label) +desc(auto)" in out
    assert "svg #3 id=c3: +role +title(figcaption) +desc(figcaption)" in out
    assert ("TOTAL: 3 svgs, 9 violations "
            "(role=3 title=3 desc=3), 3 patched") in out


def test_09_idempotence(tmp_path):
    once = _patched(tmp_path, H_BARE)
    twice = _patched(tmp_path, once)
    assert twice == once  # byte-identical
    p = _write(tmp_path, once, name="second.html")
    rc, out, _ = _run(p)
    assert rc == 0 and "svg #1 id=-: clean" in out
    assert "TOTAL: 1 svgs, 0 violations" in out


def test_10_rc2_kinds(tmp_path):
    missing = tmp_path / "nope.html"
    rc, _, err = _run(missing)
    assert rc == 2 and "bad_input" in err
    p = _write(tmp_path, H_NOSVG)
    rc2, _, err2 = _run(p)
    assert rc2 == 2 and "empty_html" in err2


def test_11_check_gate(tmp_path):
    p = _write(tmp_path, H_BARE)
    rc, out, _ = _run(p, "--check")
    assert rc == 3 and "+role" in out and sae.MARKER not in out
    p2 = _write(tmp_path, H_CLEAN, name="clean.html")
    rc2, out2, _ = _run(p2, "--check")
    assert rc2 == 0 and "clean" in out2
    outp = tmp_path / "never.html"
    rc3, _, _ = _run(p, "--check", "--out", str(outp))
    assert rc3 == 3 and not outp.exists()  # --check overrides --out


def test_12_out_atomic_and_stderr_receipt(tmp_path):
    expected = _patched(tmp_path, H_BARE)
    p = _write(tmp_path, H_BARE)
    outp = tmp_path / "sub" / "patched.html"
    rc, out, err = _run(p, "--out", str(outp))
    assert rc == 0
    assert outp.read_text(encoding="utf-8") == expected
    assert err.startswith("wrote ") and "wrote " not in out  # receipt on STDERR
    assert not (tmp_path / "sub" / "patched.html.tmp").exists()


def test_13_json_law(tmp_path):
    p = _write(tmp_path, H_FIG)
    rc, out, _ = _run(p, "--json")
    assert rc == 0
    d = json.loads(out)
    assert d["schema"] == sae.SCHEMA
    assert d["n_svgs"] == 1 and d["total_violations"] == 3
    assert d["violations"] == {"role": 1, "title": 1, "desc": 1}
    assert d["patched_svgs"] == 1
    assert d["per_svg"][0]["id"] == "c3"
    assert d["per_svg"][0]["title_source"] == "figcaption"
    assert d["per_svg"][0]["desc_source"] == "figcaption"
    expected = _patched(tmp_path, H_FIG)
    assert d["bytes"] == len(expected.encode("utf-8"))


def test_14_json_and_out_combined(tmp_path):
    p = _write(tmp_path, H_ARIA)
    outp = tmp_path / "both.html"
    rc, out, err = _run(p, "--json", "--out", str(outp))
    assert rc == 0
    d = json.loads(out)  # stdout stays JSON-pure
    assert d["per_svg"][0]["title_source"] == "aria-label"
    assert err.startswith("wrote ")
    assert outp.read_text(encoding="utf-8").count("<title>") == 1


def test_15_determinism(tmp_path):
    p = _write(tmp_path, H_MULTI)
    _, a, _ = _run(p)
    _, b, _ = _run(p)
    assert a == b  # byte-identical report
    o1, o2 = tmp_path / "d1.html", tmp_path / "d2.html"
    _run(p, "--out", str(o1))
    _run(p, "--out", str(o2))
    assert o1.read_bytes() == o2.read_bytes()


def test_16_marker_law(tmp_path):
    p = _write(tmp_path, H_BARE)
    _, out, _ = _run(p)
    assert out.count(sae.MARKER + "\n") == 1
    head, html = out.split(sae.MARKER + "\n", 1)
    assert head.endswith("1 patched\n")
    assert html.startswith("<p>pre</p>")


def test_17_no_leak_literals():
    src = TOOL.read_text(encoding="utf-8")
    assert "/home/jonathon" not in src  # w100 leak scanner law


def test_18_untouched_outside_svg(tmp_path):
    doc = ("<html><body><h1>Keep me</h1>" + H_BARE + "<footer>Also keep</footer>"
           "</body></html>\n")
    html = _patched(tmp_path, doc)
    assert html.startswith("<html><body><h1>Keep me</h1>")
    assert html.endswith("<footer>Also keep</footer></body></html>\n")
