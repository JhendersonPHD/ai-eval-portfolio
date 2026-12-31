#!/usr/bin/env python3
"""Offline tests for scripts/local_href_contract_cli.py (wave 496).

tmp_path fixtures only; no network, no browser, no wall clock. The live
corpus (site/) is exercised by the report, not here: these tests pin the
laws, the resolution order, the skip semantics, the exit-code contract
(0/1/2/3 + crash-never-returns-1), and byte-determinism.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CLI = REPO / "scripts" / "local_href_contract_cli.py"
sys.path.insert(0, str(REPO))


def run(root: Path, *args: str, expect_rc=None):
    proc = subprocess.run(
        [sys.executable, str(CLI), "--root", str(root), *args],
        capture_output=True, text=True, timeout=60)
    if expect_rc is not None:
        assert proc.returncode == expect_rc, (
            f"rc={proc.returncode} stderr={proc.stderr[:400]}")
    return proc


def audit(root: Path, *args: str) -> dict:
    proc = run(root, "--json", *args)
    assert proc.stderr == "", proc.stderr
    return json.loads(proc.stdout)


def page(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


# --------------------------------------------------------------- Q1

def test_q1_page_ignores_query(tmp_path):
    """Target exists, link resolves, but the page never reads the query."""
    page(tmp_path / "index.html",
         '<a href="plain.html?case=cs26">go</a>')
    page(tmp_path / "plain.html", "<h1>no scripts here</h1>")
    d = audit(tmp_path)
    q1 = [f for f in d["findings"] if f["law"] == "Q1"]
    assert len(q1) == 1
    assert q1[0]["file"] == "index.html"
    assert q1[0]["value"] == "plain.html?case"
    assert q1[0]["kind"] == "page-ignores-query"
    assert d["counts"]["errors"] == 1
    assert run(tmp_path).returncode == 1


def test_q1_param_not_read(tmp_path):
    """Target parses the query string but never names this key."""
    page(tmp_path / "index.html",
         '<a href="reader.html?other=1">go</a>')
    page(tmp_path / "reader.html", """
    <script>
      const sp = new URLSearchParams(location.search);
      const known = sp.get('known');
    </script>""")
    d = audit(tmp_path)
    q1 = [f for f in d["findings"] if f["law"] == "Q1"]
    assert len(q1) == 1
    assert q1[0]["kind"] == "param-not-read"
    assert q1[0]["value"] == "reader.html?other"


def test_consumed_key_is_clean(tmp_path):
    page(tmp_path / "index.html",
         '<a href="reader.html?case=cs9">go</a>')
    page(tmp_path / "reader.html", """
    <script>
      const sp = new URLSearchParams(location.search);
      const c = sp.get('case');
    </script>""")
    d = audit(tmp_path)
    assert [f for f in d["findings"] if f["law"] == "Q1"] == []
    assert d["counts"]["errors"] == 0
    assert run(tmp_path).returncode == 0


def test_usage_via_bracket_and_query_literal(tmp_path):
    """params['case'] and a '?case=' literal both count as consumption."""
    page(tmp_path / "a.html", '<a href="t1.html?case=x">1</a>'
                              '<a href="t2.html?mode=y">2</a>')
    page(tmp_path / "t1.html",
         "<script>const sp=new URLSearchParams(location.search);"
         "var p={};p['case']='z';</script>")
    page(tmp_path / "t2.html",
         "<script>location.search;if (location.href.indexOf('?mode=') >= 0) "
         "{}</script>")
    d = audit(tmp_path)
    assert [f for f in d["findings"] if f["law"] == "Q1"] == []


def test_prose_mention_does_not_silence_q1(tmp_path):
    """Body copy that merely contains the word 'case' is not consumption."""
    page(tmp_path / "index.html", '<a href="story.html?case=cs1">go</a>')
    page(tmp_path / "story.html",
         "<p>We examined every case carefully.</p>")
    d = audit(tmp_path)
    q1 = [f for f in d["findings"] if f["law"] == "Q1"]
    assert len(q1) == 1
    assert q1[0]["kind"] == "page-ignores-query"


def test_subdirectory_relative_resolution(tmp_path):
    page(tmp_path / "sub" / "deep.html",
         '<a href="../tools/player.html?case=cs3">go</a>')
    page(tmp_path / "tools" / "player.html", "<p>static</p>")
    d = audit(tmp_path)
    q1 = [f for f in d["findings"] if f["law"] == "Q1"]
    assert len(q1) == 1
    assert q1[0]["file"] == "sub/deep.html"
    assert q1[0]["value"] == "tools/player.html?case"


# --------------------------------------------------------------- Q2

def test_q2_data_attr_registry(tmp_path):
    page(tmp_path / "index.html",
         '<a href="matrix.html?study=cs-01">good</a>\n'
         '<a href="matrix.html?study=cs-99">bad</a>')
    page(tmp_path / "matrix.html", """
    <script>
      const sp = new URLSearchParams(location.search);
      const s = sp.get('study');
    </script>
    <div data-study="cs-01">one</div>
    <div data-study="cs-02">two</div>""")
    d = audit(tmp_path)
    q2 = [f for f in d["findings"] if f["law"] == "Q2"]
    assert len(q2) == 1
    assert q2[0]["value"] == "matrix.html?study=cs-99"
    assert q2[0]["file"] == "index.html"
    assert q2[0]["line"] == 2


def test_q2_object_literal_registry(tmp_path):
    page(tmp_path / "index.html",
         '<a href="sow.html?preset=nope">x</a>'
         '<a href="sow.html?preset=ok-p">y</a>')
    page(tmp_path / "sow.html", """
    <script>
      const PRESETS = {
        'ok-p': { label: 'fine' },
        'second': { label: 'also fine' }
      };
      const sp = new URLSearchParams(location.search);
      const preset = sp.get('preset');
      const chosen = PRESETS[preset];
    </script>""")
    d = audit(tmp_path)
    q2 = [f for f in d["findings"] if f["law"] == "Q2"]
    assert len(q2) == 1
    assert q2[0]["value"] == "sow.html?preset=nope"


def test_q2_requires_discoverable_registry(tmp_path):
    """Consumed param, no registry anywhere: V1 census only, never Q2."""
    page(tmp_path / "index.html", '<a href="t.html?x=whatever">go</a>')
    page(tmp_path / "t.html", """
    <script>
      const sp = new URLSearchParams(location.search);
      const x = sp.get('x');
      doSomething(x);
    </script>""")
    d = audit(tmp_path)
    assert [f for f in d["findings"] if f["law"] == "Q2"] == []
    assert [f for f in d["findings"] if f["law"] == "Q1"] == []
    v1 = [f for f in d["findings"] if f["law"] == "V1"]
    assert len(v1) == 1
    assert run(tmp_path).returncode == 0


def test_plus_and_percent_values_decoded_before_registry_check(tmp_path):
    page(tmp_path / "index.html",
         '<a href="s.html?preset=a+b">plus</a>'
         '<a href="s.html?preset=c%20d">pct</a>')
    page(tmp_path / "s.html", """
    <script>
      const PRESETS = { 'a b': 1, 'c d': 2 };
      const sp = new URLSearchParams(location.search);
      const preset = sp.get('preset');
    </script>""")
    d = audit(tmp_path)
    assert [f for f in d["findings"] if f["law"] == "Q2"] == []


def test_percent_encoded_filename_resolves(tmp_path):
    page(tmp_path / "index.html", '<a href="my%20page.html?x=1">go</a>')
    page(tmp_path / "my page.html", "<p>static</p>")
    d = audit(tmp_path)
    assert d["counts"]["target_missing"] == 0
    q1 = [f for f in d["findings"] if f["law"] == "Q1"]
    assert len(q1) == 1


# ------------------------------------------------------- H1 / H2 inert

def test_h2_bare_hash_error(tmp_path):
    page(tmp_path / "index.html",
         '<a href="#" onclick="openPanel()">menu</a>')
    d = audit(tmp_path)
    h2 = [f for f in d["findings"] if f["law"] == "H2"]
    assert len(h2) == 1
    assert d["counts"]["inert_href"] == 1
    assert run(tmp_path).returncode == 1


def test_h2_empty_href_error(tmp_path):
    page(tmp_path / "index.html", '<a href="">oops</a>')
    d = audit(tmp_path)
    assert [f for f in d["findings"] if f["law"] == "H2"]


def test_h1_javascript_href_error(tmp_path):
    page(tmp_path / "index.html",
         '<a href="javascript:void(0)">js</a>')
    d = audit(tmp_path)
    h1 = [f for f in d["findings"] if f["law"] == "H1"]
    assert len(h1) == 1
    assert run(tmp_path).returncode == 1


def test_bare_hash_is_not_counted_as_fragment(tmp_path):
    """Regression: href='#' must reach H2, not the skip_fragment bucket."""
    page(tmp_path / "index.html", '<a href="#">x</a><a href="#sec">y</a>')
    page(tmp_path / "sec.html", "<p>boring</p>")
    d = audit(tmp_path)
    assert d["counts"]["skip_fragment"] == 1   # only #sec
    assert d["counts"]["inert_href"] == 1      # the bare '#'


# ------------------------------------------------------- skips/census

def test_mailto_subject_not_treated_as_query(tmp_path):
    page(tmp_path / "index.html",
         '<a href="mailto:x@y.z?subject=Hello%20there">mail</a>')
    d = audit(tmp_path)
    assert d["counts"]["skip_external"] == 1
    assert d["counts"]["query_refs"] == 0
    assert run(tmp_path).returncode == 0


def test_external_and_protocol_relative_skipped(tmp_path):
    page(tmp_path / "index.html",
         '<a href="https://example.com/a?b=1">ext</a>'
         '<a href="//cdn.example.com/x?y=1">rel</a>')
    d = audit(tmp_path)
    assert d["counts"]["skip_external"] == 1
    assert d["counts"]["skip_protocol_relative"] == 1
    assert d["counts"]["query_refs"] == 0
    assert run(tmp_path).returncode == 0


def test_missing_target_not_query_counted(tmp_path):
    page(tmp_path / "index.html", '<a href="gone.html?x=1">go</a>')
    d = audit(tmp_path)
    assert d["counts"]["target_missing"] == 1
    assert d["counts"]["query_refs"] == 0
    assert run(tmp_path).returncode == 0


def test_fragment_bearing_query_ref(tmp_path):
    """t.html?p=v#frag — file resolution uses path only; fragment is W340."""
    page(tmp_path / "index.html", '<a href="t.html?case=9#top">go</a>')
    page(tmp_path / "t.html", "<p>static</p>")
    d = audit(tmp_path)
    q1 = [f for f in d["findings"] if f["law"] == "Q1"]
    assert len(q1) == 1
    assert q1[0]["value"] == "t.html?case"


def test_script_body_fake_href_not_collected(tmp_path):
    """W325 ref-authenticity: href inside <script> rawtext is not a live ref."""
    page(tmp_path / "index.html", """
    <script>var tpl = '<a href="ghost.html?case=1">';</script>
    <a href="real.html?case=1">real</a>""")
    page(tmp_path / "ghost.html", "<p>never linked for real</p>")
    page(tmp_path / "real.html", "<p>static</p>")
    d = audit(tmp_path)
    q1 = [f for f in d["findings"] if f["law"] == "Q1"]
    assert len(q1) == 1
    assert q1[0]["value"] == "real.html?case"


# ------------------------------------------------- exit-code contract

def test_rc_never_advisory_only_case(tmp_path):
    """V1+N1 without any ERROR: rc 0 normally, 1 under --strict."""
    page(tmp_path / "index.html", '<a href="r.html?case=a">1</a>'
                                  '<a href="r.html?case=b">2</a>')
    page(tmp_path / "r.html", """
    <script>
      const sp = new URLSearchParams(location.search);
      const caseV = sp.get('case');
    </script>""")
    d = audit(tmp_path)
    assert d["counts"]["errors"] == 0
    assert d["counts"]["advisories"] == 2   # 2x V1; r.html reads query, no N1
    assert run(tmp_path).returncode == 0
    p = run(tmp_path, "--strict")
    assert p.returncode == 1


def test_rc2_missing_root(tmp_path):
    run(tmp_path / "nope", expect_rc=2)


def test_rc2_beyond_max_int(tmp_path):
    proc = run(tmp_path, "--root", "x" * 5000, expect_rc=None)
    assert proc.returncode == 2


def test_rc3_banned_tree(tmp_path):
    """A root inside a banned prefix returns 3 and reads nothing."""
    fake = tmp_path / "ZWork"
    fake.mkdir()
    import scripts.local_href_contract_cli as m
    m.BANNED = (str(fake),)
    rc = m.main(["--root", str(fake / "site")])
    assert rc == 3


def test_fail_on_never_downgrades_only_verdict(tmp_path):
    page(tmp_path / "index.html", '<a href="#" >x</a>')
    p = run(tmp_path, "--fail-on", "never", "--json")
    assert p.returncode == 0
    d = json.loads(p.stdout)
    assert d["counts"]["errors"] == 1   # finding still reported


def test_out_json_written_and_fixed_point(tmp_path):
    root = tmp_path / "site"
    page(root / "index.html", '<a href="t.html?case=1">go</a>')
    page(root / "t.html", "<p>static</p>")
    out1, out2 = tmp_path / "r1.json", tmp_path / "r1b.json"
    run(root, "--out", str(out1), "--json", expect_rc=1)
    run(root, "--out", str(out2), "--json", expect_rc=1)
    a, b = out1.read_bytes(), out2.read_bytes()
    assert a == b
    json.loads(a.decode())


def test_out_md_deterministic(tmp_path):
    root = tmp_path / "site"
    page(root / "index.html", '<a href="t.html?case=1">go</a>'
                             '<a href="#" >x</a>')
    page(root / "t.html", "<p>static</p>")
    o1, o2 = tmp_path / "r.md", tmp_path / "r2.md"
    run(root, "--out", str(o1))
    run(root, "--out", str(o2))
    assert o1.read_bytes() == o2.read_bytes()
    assert "Q1" in o1.read_text()


def test_out_inside_root_refused(tmp_path):
    page(tmp_path / "index.html", "<p>boring</p>")
    run(tmp_path, "--out", str(tmp_path / "inner.json"), expect_rc=2)


def test_vendor_dirs_skipped(tmp_path):
    page(tmp_path / "index.html", '<a href="vendor/lib/p.html?case=1">go</a>')
    page(tmp_path / "vendor" / "lib" / "p.html", "<p>vendored</p>")
    d = audit(tmp_path)
    assert d["counts"]["html_pages"] == 1
    assert d["counts"]["query_refs"] == 0
    assert run(tmp_path).returncode == 0


def test_quoted_key_colon_not_usage(tmp_path):
    """A config literal {case: ...} does not prove the QUERY param is read."""
    page(tmp_path / "index.html", '<a href="t.html?case=1">go</a>')
    page(tmp_path / "t.html", """
    <script>
      const sp = new URLSearchParams(location.search);
      const cfg = {other: 1, thing: 2};
      sp.get('other');
    </script>""")
    d = audit(tmp_path)
    q1 = [f for f in d["findings"] if f["law"] == "Q1"]
    assert len(q1) == 1
    assert q1[0]["value"] == "t.html?case"


def test_area_href_included(tmp_path):
    page(tmp_path / "index.html",
         '<map><area href="z.html?case=1" alt="a"></map>')
    page(tmp_path / "z.html", "<p>static</p>")
    d = audit(tmp_path)
    assert any(f["law"] == "Q1" for f in d["findings"])


def test_case_insensitive_scheme_and_uppercase_a(tmp_path):
    page(tmp_path / "index.html",
         '<A HREF="HTTP://EX.COM/p?x=1">up</A>')
    d = audit(tmp_path)
    assert d["counts"]["skip_external"] == 1


def test_empty_root(tmp_path):
    (tmp_path / "empty").mkdir()
    run(tmp_path / "empty", expect_rc=2)
