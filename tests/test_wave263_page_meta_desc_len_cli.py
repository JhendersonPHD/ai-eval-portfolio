"""Wave 263 — page_meta_desc_len_cli laws (L1-L5, band census, InputLaw)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "page_meta_desc_len_cli.py"
spec = importlib.util.spec_from_file_location("pmdl", SCRIPT)
pmdl = importlib.util.module_from_spec(spec)
sys.modules["pmdl"] = pmdl
spec.loader.exec_module(pmdl)


def page(tmp_path, name, desc_tags):
    body = "<html><head>" + "".join(desc_tags) + "</head><body>x</body></html>"
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body, encoding="utf-8")
    return p


def meta(content, name="description"):
    return '<meta name="%s" content="%s">' % (name, content)


def run(tmp_path, *argv):
    return pmdl.main(["--repo", str(tmp_path), *argv])


def test_laws_l1_l5(tmp_path):
    """missing / under-min / over-max / mid-word cut / duplicate tags."""
    page(tmp_path, "site/missing.html", [])
    page(tmp_path, "site/stub.html", [meta("too short")])
    page(tmp_path, "site/long.html", [meta("x" * 200)])
    # >120 chars and the 120-char cut lands inside the leading word run
    front = "a" * 121 + " b" * 40
    assert pmdl.cuts_mid_word(front, 120) is True
    page(tmp_path, "site/front.html", [meta(front)])
    page(tmp_path, "site/dup.html", [meta("y" * 80), meta("z" * 90)])
    # og:description must never be picked up as a description tag
    page(tmp_path, "site/ogonly.html",
         [meta("w" * 80, name="og:description")])
    assert run(tmp_path, "--root", "site") == 1
    out = tmp_path / "r.json"
    assert run(tmp_path, "--root", "site", "--json-out", str(out)) == 1
    payload = json.loads(out.read_text())
    kinds = {(f["page"], f["rule"]) for f in payload["findings"]}
    assert ("site/missing.html", "L1") in kinds
    assert ("site/stub.html", "L2") in kinds
    assert ("site/long.html", "L3") in kinds
    assert ("site/front.html", "L4") in kinds
    assert ("site/dup.html", "L5") in kinds
    assert ("site/ogonly.html", "L1") in kinds
    rows = {p["page"]: p for p in payload["pages"]}
    assert rows["site/dup.html"]["tags"] == 2
    assert rows["site/long.html"]["chars"] == 200
    assert rows["site/long.html"]["band"] == "161-300"
    assert rows["site/missing.html"]["chars"] is None
    assert payload["census"]["pages"] == 6
    assert payload["census"]["with_description"] == 4  # 2 of 6 have none
    assert payload["schema"] == "l3-portfolio/page-meta-desc-len/v1"


def test_clean_page_is_zero_and_md_deterministic(tmp_path):
    page(tmp_path, "site/ok.html", [meta("word " * 20)])  # 100 chars, spaces
    assert run(tmp_path, "--root", "site") == 0
    a, b = tmp_path / "a.md", tmp_path / "b.md"
    assert run(tmp_path, "--root", "site", "--md-out", str(a)) == 0
    assert run(tmp_path, "--root", "site", "--md-out", str(b)) == 0
    assert a.read_text() == b.read_text()
    assert "| band | pages |" in a.read_text()


def test_normalisation_and_bands():
    assert pmdl.normalise("  a&amp;b\n  c ") == "a&b c"
    assert pmdl.band_of(49) == "<50"
    assert pmdl.band_of(50) == "50-120"
    assert pmdl.band_of(120) == "50-120"
    assert pmdl.band_of(121) == "121-160"
    assert pmdl.band_of(160) == "121-160"
    assert pmdl.band_of(161) == "161-300"
    assert pmdl.band_of(301) == ">300"
    # exact-boundary cut on a space is not mid-word
    assert pmdl.cuts_mid_word("a" * 120 + " tail", 120) is False
    assert pmdl.cuts_mid_word("a" * 100, 120) is False


def test_comment_stripped_and_explicit_pages(tmp_path):
    page(tmp_path, "site/a.html", [])
    p = tmp_path / "site/a.html"
    p.write_text('<!-- <meta name="description" content="' + "c" * 90
                 + '"> --><html><head>' + meta("d" * 80) + "</head></html>",
                 encoding="utf-8")
    assert run(tmp_path, "--page", "site/a.html") == 0
    assert run(tmp_path, "--root", "site", "--root", "site") == 0


@pytest.mark.parametrize("argv", [
    ["--root", "nope"],
    ["--page", "site/absent.html"],
    ["--root", "site_empty"],
    ["--min-chars", "200", "--max-chars", "100"],
])
def test_input_law_rc2(tmp_path, argv):
    (tmp_path / "site_empty").mkdir()
    assert run(tmp_path, *argv) == 2
