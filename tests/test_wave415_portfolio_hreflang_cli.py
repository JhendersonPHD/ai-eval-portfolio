"""Wave 415 — portfolio_hreflang_cli laws (R1-R7, X1-X5, census, InputLaw)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = (Path(__file__).resolve().parent.parent / "scripts"
          / "portfolio_hreflang_cli.py")
spec = importlib.util.spec_from_file_location("phl", SCRIPT)
phl = importlib.util.module_from_spec(spec)
sys.modules["phl"] = phl
spec.loader.exec_module(phl)

BASE = "https://example.com/"


def page(tmp_path, name, head):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("<html><head>" + head + "</head><body>x</body></html>",
                 encoding="utf-8")
    return p


def alt(code, href):
    return '<link rel="alternate" hreflang="%s" href="%s">' % (code, href)


def canon(href):
    return '<link rel="canonical" href="%s">' % href


def run(tmp_path, *argv):
    return phl.main(["--repo", str(tmp_path), "--base", BASE, "--root", ".",
                     *argv])


def payload(tmp_path, *argv):
    """audit() result for a corpus written under tmp_path."""
    roots = [a for a in argv if a.startswith("root:")]
    pages = [a[5:] for a in argv if a.startswith("page:")]
    return phl.audit(Path(str(tmp_path)),
                     [r[5:] for r in roots], pages, BASE)


def rules(items):
    return sorted({i["rule"] for i in items})


def kinds_by_page(items):
    out = {}
    for it in items:
        out.setdefault(it["page"], set()).add(it["rule"])
    return out


def test_clean_reciprocal_cluster(tmp_path):
    """Self-referencing, fully reciprocal en/fr pair with a shared x-default."""
    page(tmp_path, "en.html", canon(BASE + "en.html")
         + alt("en", BASE + "en.html")
         + alt("fr", BASE + "fr.html")
         + alt("x-default", BASE + "en.html"))
    page(tmp_path, "fr.html", canon(BASE + "fr.html")
         + alt("en", BASE + "en.html")
         + alt("fr", BASE + "fr.html")
         + alt("x-default", BASE + "en.html"))
    res = payload(tmp_path, "root:.")
    assert res["findings"] == []
    assert res["advisories"] == []
    c = res["census"]
    assert c["pages"] == 2
    assert c["clusters"] == 1
    # language edges only: x-default is a fallback pointer, not a version
    assert c["resolved_edges"] == 4
    assert c["reciprocal_edges"] == 4
    assert c["distinct_codes"] == 6
    assert run(tmp_path) == 0


def test_return_tag_missing_and_code_mismatch(tmp_path):
    """R3 when the target links back to nobody; R4 when it links under another
    code — the case a symmetric-looking cluster hides."""
    page(tmp_path, "a.html", canon(BASE + "a.html")
         + alt("en", BASE + "a.html")
         + alt("fr", BASE + "b.html")
         + alt("x-default", BASE + "a.html"))
    page(tmp_path, "b.html", canon(BASE + "b.html")
         + alt("fr", BASE + "b.html")
         + alt("de", BASE + "a.html")
         + alt("x-default", BASE + "a.html"))
    res = payload(tmp_path, "root:.")
    # a -> b under "fr"; b returns a under "de". The pair EXISTS, so this is
    # not a broken pair: it is an alternate-set disagreement (advisory R4).
    assert kinds_by_page(res["findings"]) == {}
    assert kinds_by_page(res["advisories"])["a.html"] == {"R4"}
    assert run(tmp_path) == 0

    # Drop b's back-link entirely: a -> b is now an ignored pair (R3, rc 1).
    page(tmp_path, "b.html", canon(BASE + "b.html")
         + alt("fr", BASE + "b.html")
         + alt("x-default", BASE + "a.html"))
    res = payload(tmp_path, "root:.")
    assert kinds_by_page(res["findings"])["a.html"] == {"R3"}
    assert run(tmp_path) == 1


def test_self_reference_missing(tmp_path):
    """Google requires each version to list itself; R2 fires on both sides."""
    page(tmp_path, "a.html", canon(BASE + "a.html") + alt("fr", BASE + "b.html"))
    page(tmp_path, "b.html", canon(BASE + "b.html") + alt("fr", BASE + "b.html")
         + alt("en", BASE + "a.html"))
    res = payload(tmp_path, "root:.")
    got = kinds_by_page(res["findings"])
    assert got["a.html"] == {"R2"}
    assert "b.html" not in got  # b lists itself


def test_not_absolute_and_unresolved_and_duplicate_and_bad_code(tmp_path):
    page(tmp_path, "a.html",
         canon(BASE + "a.html")
         + alt("en", "/relative.html")            # R1 relative
         + alt("fr", "//example.com/b.html")      # R1 protocol-relative
         + alt("de", "")                          # R1 empty
         + alt("en", BASE + "gone.html")          # R5 unresolved
         + alt("en", BASE + "gone.html")          # R6 duplicate
         + alt("english", BASE + "a.html")        # R7 bad code
         + alt("x-default", BASE + "a.html"))
    res = payload(tmp_path, "root:.")
    assert rules(res["findings"]) == ["R1", "R5", "R6", "R7"]
    r1 = [f for f in res["findings"] if f["rule"] == "R1"]
    assert len(r1) == 3


def test_valid_codes(tmp_path):
    """BCP-47-shaped codes pass; x-default is exempt from the shape rule."""
    assert phl.valid_code("en")
    assert phl.valid_code("en-GB")
    assert phl.valid_code("zh-Hant-TW")
    assert phl.valid_code("x-default")
    assert not phl.valid_code("e")
    assert not phl.valid_code("english")
    assert not phl.valid_code("en-")
    assert not phl.valid_code("en_GB")


def test_xdefault_laws(tmp_path):
    """X1 missing (advisory), X2 unresolved, X3 outside own set (advisory),
    X4 split inside one cluster."""
    page(tmp_path, "a.html", canon(BASE + "a.html")
         + alt("en", BASE + "a.html")
         + alt("fr", BASE + "b.html")
         + alt("x-default", BASE + "a.html"))
    page(tmp_path, "b.html", canon(BASE + "b.html")
         + alt("en", BASE + "a.html")
         + alt("fr", BASE + "b.html")
         + alt("x-default", BASE + "b.html"))       # split vs a's x-default
    page(tmp_path, "c.html", canon(BASE + "c.html")
         + alt("en", BASE + "c.html")
         + alt("x-default", BASE + "ghost.html"))   # X2 unresolved
    page(tmp_path, "d.html", canon(BASE + "d.html")
         + alt("en", BASE + "d.html")
         + alt("x-default", BASE + "a.html"))       # X3 outside own set
    page(tmp_path, "e.html", canon(BASE + "e.html")
         + alt("en", BASE + "e.html"))              # X1
    res = payload(tmp_path, "root:.")
    # c is a singleton cluster (its only alternate is itself), so the X2
    # fallback target is reported once, not as R5 and not as a cluster split.
    assert kinds_by_page(res["findings"]) == {
        "c.html": {"X2"}, "a.html": {"X4"}, "b.html": {"X4"}}
    adv = kinds_by_page(res["advisories"])
    assert adv == {"e.html": {"X1"}, "d.html": {"X3"}}
    # a/b declare the same link set and differ only in x-default, which X4 owns
    assert "X5" not in rules(res["advisories"])


def test_identity_falls_back_to_path_and_normalises(tmp_path):
    """No canonical: identity is base + relpath, index.html -> directory URL,
    and trailing-slash / query / fragment / file-style variants of one page
    still resolve to it (so none of them may fake an R5 or an R3)."""
    (tmp_path / "dir").mkdir()
    page(tmp_path, "dir/index.html",
         alt("en", BASE + "dir/?utm=1#top")   # self, normalised to /dir
         + alt("fr", BASE + "other.html")
         + alt("x-default", BASE + "dir/"))
    page(tmp_path, "other.html",
         alt("fr", BASE + "other.html")
         + alt("en", BASE + "dir/index.html")  # file-style alias of /dir/
         + alt("x-default", BASE + "dir/"))
    res = payload(tmp_path, "root:.")
    ids = {p["page"]: p["identity"] for p in res["pages"]}
    assert ids["dir/index.html"] == "https://example.com/dir"
    assert ids["other.html"] == "https://example.com/other.html"
    assert res["findings"] == []
    assert res["advisories"] == []
    # 4 language edges (2 self + 2 cross), all resolved and all returned
    assert res["census"]["resolved_edges"] == 4
    assert res["census"]["reciprocal_edges"] == 4
    assert res["census"]["clusters"] == 1


def test_non_alternate_and_commented_tags_are_ignored(tmp_path):
    """rel must contain the alternate token, and comments are stripped."""
    page(tmp_path, "a.html",
         canon(BASE + "a.html")
         + alt("en", BASE + "a.html")
         + alt("x-default", BASE + "a.html")
         + '<!-- ' + alt("fr", BASE + "b.html") + ' -->'
         + '<link rel="stylesheet" hreflang="fr" href="%sb.html">' % BASE)
    res = payload(tmp_path, "root:.")
    assert res["findings"] == []
    assert res["pages"][0]["codes"] == ["en", "x-default"]


def test_alternate_set_drift_is_advisory(tmp_path):
    """Google asks for an identical link set on every version, but also allows
    omitting languages on some pages — so drift is reported, never gated."""
    page(tmp_path, "a.html", canon(BASE + "a.html")
         + alt("en", BASE + "a.html")
         + alt("fr", BASE + "b.html")
         + alt("x-default", BASE + "a.html"))
    page(tmp_path, "b.html", canon(BASE + "b.html")
         + alt("en", BASE + "a.html")
         + alt("fr", BASE + "b.html")
         + alt("de", BASE + "d.html")     # b alone names the German version
         + alt("x-default", BASE + "a.html"))
    page(tmp_path, "d.html", canon(BASE + "d.html")
         + alt("de", BASE + "d.html")
         + alt("fr", BASE + "b.html")     # d returns b under b's own code
         + alt("x-default", BASE + "a.html"))
    res = payload(tmp_path, "root:.")
    assert res["findings"] == []          # every edge is still reciprocal
    adv = kinds_by_page(res["advisories"])
    # a and b carry the identical link set; d alone names the German version,
    # and d's shared x-default (a) is outside d's own alternate set.
    assert adv["a.html"] == {"X5"}
    assert adv["b.html"] == {"X5"}
    assert adv["d.html"] == {"X3", "X5"}
    assert res["census"]["clusters"] == 1
    assert run(tmp_path) == 0             # advisories never move rc


def test_output_is_byte_stable_and_json_matches_md(tmp_path):
    page(tmp_path, "a.html", canon(BASE + "a.html") + alt("fr", BASE + "b.html"))
    page(tmp_path, "b.html", canon(BASE + "b.html") + alt("fr", BASE + "b.html"))
    md1 = tmp_path / "r1.md"
    js1 = tmp_path / "r1.json"
    md2 = tmp_path / "r2.md"
    js2 = tmp_path / "r2.json"
    assert phl.main(["--repo", str(tmp_path), "--base", BASE, "--root", ".",
                     "--md-out", str(md1), "--json-out", str(js1)]) == 1
    assert phl.main(["--repo", str(tmp_path), "--base", BASE, "--root", ".",
                     "--md-out", str(md2), "--json-out", str(js2)]) == 1
    assert md1.read_bytes() == md2.read_bytes()
    assert js1.read_bytes() == js2.read_bytes()
    data = json.loads(js1.read_text())
    assert data["schema"] == "l3-portfolio/portfolio-hreflang/v1"
    assert "R2" in md1.read_text()


@pytest.mark.parametrize("argv,needle", [
    (["--repo", "/nonexistent-415"], "repo root is not a directory"),
    (["--root", "nope"], "--root is not a directory"),
    (["--page", "nope.html"], "--page is not a file"),
    (["--root", "empty"], "zero HTML pages selected"),
    (["--base", "http://example.com/"], "--base must be an https:// URL"),
])
def test_input_law_rc2(tmp_path, capsys, argv, needle):
    (tmp_path / "empty").mkdir()
    assert phl.main(["--repo", str(tmp_path), *argv]) == 2
    assert needle in capsys.readouterr().err
