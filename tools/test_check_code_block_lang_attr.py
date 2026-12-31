#!/usr/bin/env python3
"""W370 (mm4) — targeted unit tests for check_code_block_lang_attr.py.

Covers each law (K1-K4 FAIL, A1-A3 advisory), the scope boundary (only
pre>code pairs audited), the parser's post-<pre> newline rule, and the CLI
contract (rc ladder, json schema, --out/--quiet, determinism, directory
expansion, missing path).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_code_block_lang_attr as mod  # noqa: E402

TOOLS = HERE


def laws(html: str) -> list[str]:
    return [f["law"] for f in mod.audit_text(html)]


def one(html: str, law: str) -> dict:
    hits = [f for f in mod.audit_text(html) if f["law"] == law]
    assert len(hits) == 1, f"{law} expected once, got {hits}"
    return hits[0]


# ---------------------------------------------------------------- clean docs

def test_clean_language_on_pre():
    assert laws('<pre class="language-bash"><code>ls -la</code></pre>') == []


def test_clean_language_on_code():
    assert laws('<pre><code class="language-python">x = 1</code></pre>') == []


def test_clean_escape_token():
    assert laws('<pre class="nohighlight"><code>raw ascii art</code></pre>') == []
    assert laws('<pre><code class="plaintext">x</code></pre>') == []


def test_clean_bare_alias_is_advisory_only():
    # class="bash" resolves (registry) so no K1; A1 asks to normalize
    assert laws('<pre class="bash"><code>echo hi</code></pre>') == ["A1"]


# ------------------------------------------------------------------------ K1

def test_k1_no_class():
    f = one("<pre><code>npm ci</code></pre>", "K1")
    assert f["kind"] == "no_class"


def test_k1_css_only_classes():
    # 'code'/'v-viol' are CSS hooks, not languages: still K1
    f = one('<pre class="code v-viol"><code>SELECT 1</code></pre>', "K1")
    assert f["kind"] == "css_only_classes"


def test_k1_unrecognised_bare_token():
    # a bare token outside the registry does not count as a language
    assert "K1" in laws('<pre class="zznotalanguage"><code>hi</code></pre>')


# ------------------------------------------------------------------------ K2

def test_k2_conflict_case_insensitive():
    # pre says PYTHON, code says bash -> conflict after normalization
    f = one('<pre class="Language-PYTHON"><code class="language-bash">'
            "pip install x</code></pre>", "K2")
    assert "python" in f["detail"] and "bash" in f["detail"]


def test_k2_bare_vs_prefixed_conflict():
    assert "K2" in laws('<pre class="yaml"><code class="language-json">'
                        "a: 1</code></pre>")


def test_k3_duplicate_on_one_element():
    f = one('<pre><code class="language-python language-bash">x</code></pre>',
            "K3")
    assert "language-python language-bash" in f["detail"]


# ------------------------------------------------------------------------ K4

def test_k4_double_newline():
    assert "K4" in laws("<pre><code>echo one\n\n</code></pre>")


def test_k4_newline_plus_spaces():
    assert "K4" in laws("<pre><code>echo one\n  </code></pre>")


def test_a2_single_trailing_newline_census():
    assert laws('<pre class="language-bash"><code>echo hi\n</code></pre>') \
        == ["A2"]


def test_a3_whitespace_only_block():
    assert laws('<pre class="language-bash"><code>   \n </code></pre>') == ["A3"]


# -------------------------------------------------------------------- scope

def test_pre_without_code_not_audited():
    assert laws("<pre>just a panel of text</pre>") == []


def test_inline_code_without_pre_not_audited():
    assert laws("<p>run <code>git status</code> now</p>") == []

def test_k4_after_pre_strip():
    # source "</code>\n</pre>" is safe: the trailing \n belongs to the pre,
    # not the code content -> no K4, no A2
    assert laws('<pre class="language-bash">\n<code>ok</code>\n</pre>') == []
    # content genuinely ends with a single \n -> A2 only
    assert laws('<pre class="language-bash">\n<code>ok\n</code>\n</pre>') == ["A2"]


def test_parser_strips_one_newline_after_pre():
    # leading \n after <pre> never reaches the DOM: content is "a\n\n" -> K4
    f = one('<pre>\n<code class="language-bash">a\n\n</code></pre>', "K4")
    assert "2 newline" in f["detail"]

def test_code_in_script_ignored():
    assert laws("<script>var s = '<pre><code>x</code></pre>';</script>") == []


def test_nested_spans_inside_code_bucket():
    # hljs markup inside code: text still buckets, language still on code
    assert laws('<pre><code class="language-python">'
                '<span class="hljs-keyword">def</span> f(): pass'
                "</code></pre>") == []


def test_registry_loads_expected_aliases():
    reg = mod.load_registry()
    assert {"bash", "python", "yaml", "sql", "console"} <= reg
    assert len(reg) > 400


def _run(args, cwd=None):
    return subprocess.run([sys.executable, str(TOOLS / "check_code_block_lang_attr.py")]
                          + args, capture_output=True, text=True, cwd=cwd)

def test_cli_rc0_on_clean(tmp_path):
    d = tmp_path / "a.html"
    d.write_text('<pre class="language-bash"><code>ls</code></pre>',
                 encoding="utf-8")
    r = _run([str(d)])
    assert r.returncode == 0, r.stdout


def test_cli_rc1_on_fail(tmp_path):
    d = tmp_path / "a.html"
    d.write_text("<pre><code>ls</code></pre>", encoding="utf-8")
    r = _run([str(d), "--format", "json"])
    assert r.returncode == 1
    rep = json.loads(r.stdout)
    assert rep["schema"] == "l3-portfolio/check-code-block-lang-attr/v1"
    assert rep["census"]["k1"] == 1
    assert rep["findings"][0]["law"] == "K1"


def test_cli_rc2_missing_path(tmp_path):
    r = _run([str(tmp_path / "nope.html")])
    assert r.returncode == 2
    assert "no such file" in r.stderr


def test_cli_dir_expansion_and_quiet_out(tmp_path):
    sub = tmp_path / "site"
    sub.mkdir()
    (sub / "x.html").write_text("<pre><code>a</code></pre>", encoding="utf-8")
    (sub / "y.htm").write_text('<pre class="text"><code>ok</code></pre>',
                               encoding="utf-8")
    (sub / "z.txt").write_text("<pre><code>ignore me</code></pre>",
                               encoding="utf-8")
    out = tmp_path / "rep.md"
    r = _run([str(sub), "--quiet", "--out", str(out)])
    assert r.returncode == 1
    assert r.stdout == ""
    txt = out.read_text(encoding="utf-8")
    assert "x.html" in txt and "y.htm" not in txt and "z.txt" not in txt
    assert "| K1 missing language | 1 |" in txt


def test_cli_deterministic(tmp_path):
    d = tmp_path / "a.html"
    d.write_text("<pre><code>one</code></pre><pre><code class=zz>two</code></pre>",
                 encoding="utf-8")
    a = _run([str(d), "--format", "json"]).stdout
    b = _run([str(d), "--format", "json"]).stdout
    assert a == b


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q"]))
