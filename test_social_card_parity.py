"""W170 — check_social_card_parity.py behavior pins.

Pure-behavior tests: importlib unique-spec, tmp_path only. No live-census
pins (the live site audit is run by the CLI, not asserted here).
"""
import importlib.util
import json
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "scripts" / "check_social_card_parity.py"


def _load():
    spec = importlib.util.spec_from_file_location("social_card_parity_w170", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


scp = _load()
extract_meta, normalize, audit_text = scp.extract_meta, scp.normalize, scp.audit_text
audit, render_md, main = scp.audit, scp.render_md, scp.main


def _page(og_title="T", og_desc="D", og_image="https://x/i.png",
          tw_title="T", tw_desc="D", tw_image="https://x/i.png",
          card="summary_large_image"):
    tags = []
    for k, v in (("og:title", og_title), ("og:description", og_desc),
                 ("og:image", og_image)):
        if v is not None:
            tags.append(f'<meta property="{k}" content="{v}">')
    for k, v in (("twitter:card", card), ("twitter:title", tw_title),
                 ("twitter:description", tw_desc), ("twitter:image", tw_image)):
        if v is not None:
            tags.append(f'<meta name="{k}" content="{v}">')
    return "<html><head>" + "".join(tags) + "</head><body>hi</body></html>"


def _laws(src):
    return sorted(f.split()[0] for f in audit_text(src, "p.html")["findings"])


# ------------------------------------------------------------ primitives


def test_extract_meta_both_attribute_orders():
    src = ('<meta content="A" property="og:title">'
           '<meta name="twitter:card" content="summary">'
           '<meta name="description" content="ignored">')
    assert extract_meta(src) == {"og:title": "A", "twitter:card": "summary"}


def test_extract_meta_first_occurrence_wins():
    src = ('<meta property="og:title" content="first">'
           '<meta property="og:title" content="second">')
    assert extract_meta(src)["og:title"] == "first"


def test_normalize_entity_and_whitespace_law():
    assert normalize("a &amp;  b\n") == "a & b"
    assert normalize("   ") is None
    assert normalize(None) is None


# ------------------------------------------------------------ law negatives


def test_clean_page_has_no_findings():
    assert audit_text(_page(), "p.html")["findings"] == []


def test_entity_difference_is_not_a_mismatch():
    src = _page(og_title="A &amp; B", tw_title="A & B")
    assert _laws(src) == []


def test_t1_and_t2_are_mutually_exclusive():
    assert _laws(_page(tw_title=None)) == ["T1"]
    assert _laws(_page(tw_title="other")) == ["T2"]


def test_t3_only_when_both_descriptions_present():
    assert "T3" in _laws(_page(tw_desc="other"))
    assert _laws(_page(tw_desc=None)) == []


def test_t4_and_t5_are_mutually_exclusive():
    assert _laws(_page(tw_image=None)) == ["T4"]
    assert _laws(_page(tw_image="https://x/other.png")) == ["T5"]


def test_t6_t7_t8_card_laws():
    assert "T6" in _laws(_page(card=None))
    assert "T7" in _laws(_page(card="gallery"))
    assert "T8" in _laws(_page(og_image=None, tw_image=None,
                               card="summary_large_image"))
    assert _laws(_page(og_image=None, tw_image=None, card="summary")) == ["T10"]


def test_t9_t10_missing_og_laws():
    assert "T9" in _laws(_page(og_title=None, tw_title=None))
    assert "T10" in _laws(_page(og_image=None, tw_image=None))


def test_fragment_without_html_tag_is_skipped():
    res = audit_text("<style>i{a:b}</style>", "scratch.html")
    assert res["skipped"] is True and res["findings"] == []


def test_findings_sorted_deterministically():
    src = _page(tw_title="other", tw_desc="other", tw_image=None)
    assert audit_text(src, "p.html")["findings"] == sorted(
        audit_text(src, "p.html")["findings"])


# ------------------------------------------------------------ audit + CLI


def _site(tmp_path, pages):
    root = tmp_path / "site"
    root.mkdir(parents=True)
    for name, src in pages.items():
        (root / name).write_text(src, encoding="utf-8")
    return root


def test_audit_aggregates_and_skips(tmp_path):
    root = _site(tmp_path, {
        "a.html": _page(),
        "b.html": _page(tw_image=None),
        "frag.html": "<style>i{a:b}</style>",
    })
    res = audit(root)
    assert res["schema"] == "l3-portfolio/social-card-parity/v1"
    assert res["scanned"] == 2
    assert res["skipped"] == ["frag.html"]
    assert res["by_law"] == {"T4 twitter_image_missing": 1}
    assert [r["page"] for r in res["findings"]] == ["b.html"]


def test_audit_is_deterministic(tmp_path):
    root = _site(tmp_path, {"b.html": _page(tw_title="x", tw_desc="y")})
    assert audit(root) == audit(root)


def test_render_md_shape(tmp_path):
    root = _site(tmp_path, {"b.html": _page(tw_title="x"), "f.html": "<p>x</p>"})
    md = render_md(audit(root))
    assert md.startswith("# Social card parity")
    assert "| page | finding |" in md
    assert "T2 twitter_title_mismatch" in md
    assert "Skipped (no `<html>` tag)" in md
    assert md.endswith("\n") and not md.endswith("\n\n")


def test_cli_rc_and_outputs(tmp_path, capsys):
    clean = _site(tmp_path / "c", {"a.html": _page()})
    assert main(["--root", str(clean), "--quiet"]) == 0
    dirty = _site(tmp_path / "d", {"a.html": _page(tw_image=None)})
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    rc = main(["--root", str(dirty), "--md", str(md), "--json", str(js), "--quiet"])
    assert rc == 2
    assert "T4 twitter_image_missing" in md.read_text(encoding="utf-8")
    payload = json.loads(js.read_text(encoding="utf-8"))
    assert payload["schema"] == "l3-portfolio/social-card-parity/v1"
    assert capsys.readouterr().out == ""


def test_cli_bad_root_rc1(tmp_path, capsys):
    assert main(["--root", str(tmp_path / "nope")]) == 1
    assert "root not a directory" in capsys.readouterr().err
