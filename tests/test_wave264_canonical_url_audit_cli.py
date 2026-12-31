"""Wave 264 — canonical_url_audit_cli laws (K1-K7, census, InputLaw)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "canonical_url_audit_cli.py"
spec = importlib.util.spec_from_file_location("cua", SCRIPT)
cua = importlib.util.module_from_spec(spec)
sys.modules["cua"] = cua
spec.loader.exec_module(cua)

BASE = "https://example.com/"


def page(tmp_path, name, head):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<html><head>" + head + "</head><body>x</body></html>",
                 encoding="utf-8")
    return p


def link(href, rel="canonical"):
    return '<link rel="%s" href="%s">' % (rel, href)


def run(tmp_path, *argv):
    return cua.main(["--repo", str(tmp_path), "--base", BASE, *argv])


def kinds(payload):
    return {(f["page"], f["rule"]) for f in payload["findings"]}


def test_laws_k1_k7(tmp_path):
    """missing / not-https / multiple / collision / mismatch / target / query."""
    page(tmp_path, "site/missing.html", "")
    page(tmp_path, "site/http.html", link("http://example.com/http.html"))
    page(tmp_path, "site/rel.html", link("/rel.html"))
    page(tmp_path, "site/multi.html",
         link(BASE + "multi.html") + link(BASE + "other.html"))
    page(tmp_path, "site/query.html", link(BASE + "query.html?utm=1#frag"))
    # two pages claiming ONE canonical -> the de-indexing collision
    page(tmp_path, "site/a.html", link(BASE + "shared.html"))
    page(tmp_path, "site/b.html", link(BASE + "shared.html"))
    # commented-out canonical must not count
    page(tmp_path, "site/comment.html",
         '<!-- %s -->' % link(BASE + "comment.html"))
    # rel token list: "canonical alternate" still counts
    page(tmp_path, "site/token.html",
         link(BASE + "token.html", rel="canonical alternate"))
    assert run(tmp_path, "--root", "site") == 1
    out = tmp_path / "r.json"
    assert run(tmp_path, "--root", "site", "--json-out", str(out)) == 1
    payload = json.loads(out.read_text())
    k = kinds(payload)
    assert ("site/missing.html", "K1") in k
    assert ("site/http.html", "K2") in k
    assert ("site/rel.html", "K2") in k
    assert ("site/multi.html", "K3") in k
    assert ("site/a.html", "K4") in k and ("site/b.html", "K4") in k
    assert ("site/a.html", "K5") in k          # canonical != own path
    assert ("site/query.html", "K7") in k
    assert ("site/a.html", "K6") in k          # shared.html not in corpus
    assert ("site/comment.html", "K1") in k    # comment stripped
    assert ("site/token.html", "K1") not in k  # rel token list matched
    rows = {p["page"]: p for p in payload["pages"]}
    assert rows["site/multi.html"]["tags"] == 2
    assert rows["site/token.html"]["canonical"] == BASE + "token.html"
    assert payload["schema"] == "l3-portfolio/canonical-url-audit/v1"
    assert payload["census"]["pages"] == 9
    assert payload["census"]["with_canonical"] == 7  # 2 of 9 have none


def test_clean_corpus_is_zero_and_deterministic(tmp_path):
    page(tmp_path, "site/index.html", link(BASE))
    page(tmp_path, "site/ok.html", link(BASE + "ok.html"))
    assert run(tmp_path, "--root", "site") == 0
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    assert run(tmp_path, "--root", "site", "--md-out", str(a)) == 0
    assert run(tmp_path, "--root", "site", "--md-out", str(b)) == 0
    assert a.read_text() == b.read_text()
    assert "| page | canonical | tags | findings |" in a.read_text()


def test_index_maps_to_root_and_nested_paths(tmp_path):
    page(tmp_path, "site/index.html", link(BASE))
    page(tmp_path, "site/case-studies/x.html", link(BASE + "case-studies/x.html"))
    page(tmp_path, "site/dir/index.html", link(BASE + "dir/"))
    out = tmp_path / "r.json"
    assert run(tmp_path, "--root", "site", "--json-out", str(out)) == 0
    payload = json.loads(out.read_text())
    assert payload["findings"] == []
    assert payload["census"]["distinct_canonicals"] == 3


def test_extraction_and_normalisation():
    assert cua.extract_canonicals('<!-- <link rel="canonical" href="/x"> -->') == []
    assert cua.extract_canonicals('<link rel="CANONICAL" href="/x">') == ["/x"]
    assert cua.extract_canonicals('<link rel="canonical">') == [None]
    assert cua.extract_canonicals('<link rel="alternate" href="/x">') == []
    assert cua.extract_canonicals('<link rel="canonical" href="/a&amp;b">') == ["/a&b"]
    assert cua.normalise_url("HTTPS://Example.COM:443/p") == "https://example.com/p"
    assert cua.normalise_url("http://Example.com:80/p") == "http://example.com/p"
    assert cua.normalise_url("/rel") == "/rel"
    assert cua.normalise_url("") == ""
    assert cua.canonical_path("https://e.com/a/b.html") == "/a/b.html"
    assert cua.canonical_path("/rel") is None


@pytest.mark.parametrize("argv", [
    ["--root", "nope"],
    ["--page", "site/absent.html"],
    ["--root", "site_empty"],
])
def test_input_law_rc2(tmp_path, argv):
    (tmp_path / "site_empty").mkdir()
    assert run(tmp_path, *argv) == 2


def test_input_law_base_must_be_https(tmp_path):
    page(tmp_path, "site/ok.html", link(BASE + "ok.html"))
    assert cua.main(["--repo", str(tmp_path), "--root", "site",
                     "--base", "http://example.com/"]) == 2
