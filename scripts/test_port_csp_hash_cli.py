#!/usr/bin/env python3
"""Offline tests for port_csp_hash_cli (W465). tmp_path fixtures only.
No network, no clock, no site writes. 5 tests per the wave contract."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import port_csp_hash_cli as m  # noqa: E402


def _write(root: Path, name: str, html: str) -> Path:
    p = root / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(html, encoding="utf-8")
    return p


def test_hash_vectors_known_good():
    # MDN/devtools published vector: sha256 base64 of exact inner text.
    assert m.csp_hash("alert(1)") == "bhHHL3z2vDgxUt0W3dWQOrprscmda2Y5pLsLg4GF+pI="
    assert m.hash_token("alert(1)") == ("sha256-bhHHL3z2vDgxUt0W3dWQOrprscmda2Y"
                                        "5pLsLg4GF+pI=")
    # whitespace is content: a reformat changes the hash (drift source).
    assert m.csp_hash("alert(1) ") != m.csp_hash("alert(1)")
    # base64(32 bytes) = 44 chars.
    assert len(m.csp_hash("x")) == 44
    # sha384/sha512 selectable, longer digests.
    assert len(m.csp_hash("x", "sha384")) == 64
    assert len(m.csp_hash("x", "sha512")) == 88


def test_parse_and_policy_laws():
    pol = m.parse_policy("default-src 'self'; script-src 'sha256-abc=' "
                         "'unsafe-inline'; style-src 'self'")
    assert pol["script-src"] == ["'sha256-abc='", "'unsafe-inline'"]
    # family falls back to default-src when no -src exists.
    assert m.effective_tokens(pol, "style") == ["'self'"]
    assert m.effective_tokens(m.parse_policy("default-src 'none'"),
                              "script") == ["'none'"]
    assert m.is_hash_token("'sha256-abc='") is True
    assert m.is_hash_token("'unsafe-inline'") is False
    assert m.hash_of_token("'sha384-xyz='") == "xyz="


def test_census_skips_src_json_ld_and_emits_sorted(tmp_path):
    ok = m.csp_hash("console.log(1)")
    _write(tmp_path, "index.html", """<!doctype html><html><head>
<style>p{color:red}</style>
<script type="application/ld+json">{"@id": "x y"}</script>
<script src="/app.js"></script>
<script>console.log(1)</script>
<script>   </script>
</head><body><script src="b.js" nonce="n1"></script></body></html>""")
    result, err = m.run(tmp_path, [])
    assert err is None and result["exit"] == 0  # census only, no policy
    c = result["census"]
    assert c["pages_scanned"] == 1
    assert c["inline_scripts"] == 2          # ld+json + src= excluded
    assert c["inline_styles"] == 1
    assert c["external_script_tags"] == 2
    assert c["data_script_tags"] == 1
    laws = {f["law"] for f in result["findings"]}
    assert laws == set()                      # no policy => no H1..H3
    assert "A2" in {a["law"] for a in result["advisories"]}  # ws-only block
    pg = result["pages"][0]
    toks = [b["token"] for b in pg["blocks"]]
    assert f"'sha256-{ok}'" in toks
    # emitted tokens are unique per family and deterministic
    assert len(pg["script_src"]) == len(set(pg["script_src"]))
    again, _ = m.run(tmp_path, [])
    assert again["pages"] == result["pages"]  # byte-identical rerun


def test_h1_h2_h3_all_fire_with_precise_laws(tmp_path):
    live = "doTheThing()"
    tok_live = m.hash_token(live)
    # p1: strict meta (no unsafe-inline) -> live covered, neverListed H3,
    # unlisted style block H3.
    _write(tmp_path, "p1.html", f"""<html><head>
<meta http-equiv="Content-Security-Policy" content="script-src '{tok_live}'; style-src 'self'">
</head><body>
<script>{live}</script>
<script>neverListed()</script>
<style>.a{{color:blue}}</style>
</body></html>""")
    result, err = m.run(tmp_path, [])
    assert err is None and result["exit"] == 1
    h3 = [f for f in result["findings"] if f["law"] == "H3"]
    assert h3 and all("p1.html" == f["page"] for f in h3)
    assert m.hash_token("neverListed()") in {f["value"].strip("'")
                                             for f in h3}
    # p2: meta mixes a valid hash token with 'unsafe-inline' -> H2 only
    _write(tmp_path, "p2.html", f"""<html><head>
<meta http-equiv="Content-Security-Policy" content="script-src '{tok_live}' 'unsafe-inline'">
</head><body><script>{live}</script></body></html>""")
    r2, _ = m.run(tmp_path, [])
    h2 = [f for f in r2["findings"] if f["law"] == "H2"]
    assert h2 and h2[0]["page"] == "p2.html"
    # corpus H1: deployed policy names a hash NO block anywhere matches
    stale = "sha256-" + "A" * 43 + "="
    r3, e3 = m.run(tmp_path, ["--policy", f"script-src '{stale}'"])
    assert e3 is None
    h1 = [f for f in r3["findings"] if f["law"] == "H1"]
    assert h1 and stale in h1[0]["value"] and h1[0]["page"] == "*"
    # live token never flagged as stale or unlisted-when-listed:
    assert all(tok_live not in f["value"] for f in h1)


def test_input_laws_rc2_and_policy_file_shapes(tmp_path):
    # rc2: missing root
    _, err = m.run(tmp_path / "nope", [])
    assert err and "root missing" in err
    # rc2: zero pages
    empty = tmp_path / "empty"
    empty.mkdir()
    _, err = m.run(empty, [])
    assert err and "no pages" in err
    # rc2: missing policy file
    _write(empty, "a.html", "<script>x()</script>")
    _, err = m.run(empty, ["--policy-file", str(tmp_path / "ghost.json")])
    assert err and "policy file missing" in err

    # --policy-file W460 shape: {sites:[{headers:{'Content-Security-Policy'}}]}
    hdr = {"schema": "x", "sites": [{"name": "s", "url": "https://e.test",
                                     "headers": {"Content-Security-Policy":
                                                 "script-src 'self'"}}]}
    pf = tmp_path / "hdr.json"
    pf.write_text(json.dumps(hdr), encoding="utf-8")
    result, err = m.run(empty, ["--policy-file", str(pf)])
    assert err is None
    # x() is inline, policy is 'self' only => H3, rc1
    assert result["exit"] == 1 and any(f["law"] == "H3"
                                       for f in result["findings"])
    # bare header map shape
    pf2 = tmp_path / "bare.json"
    pf2.write_text(json.dumps({"Content-Security-Policy":
                               "script-src 'unsafe-inline'"}),
                   encoding="utf-8")
    r2, e2 = m.run(empty, ["--policy-file", str(pf2)])
    assert e2 is None and r2["exit"] == 0  # unsafe-inline covers the block
    # strict: advisories move rc
    _write(tmp_path / "ws", "w.html", "<html><script>  </script></html>")
    r3, e3 = m.run(tmp_path / "ws", ["--strict"])
    assert e3 is None and r3["exit"] == 1  # A2 whitespace advisory
    r4, _ = m.run(tmp_path / "ws", [])
    assert r4["exit"] == 0                 # same run, non-strict
