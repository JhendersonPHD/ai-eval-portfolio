#!/usr/bin/env python3
"""W331 pins — webvitals_budget_emitter_cli (CWV budget-artifact emitter).

Synthetic tmp_path fixtures only; the live site is never touched.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import webvitals_budget_emitter_cli as w331  # noqa: E402


def site(root: Path, pages: dict[str, str]) -> Path:
    for name, html in pages.items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(html, encoding="utf-8")
    return root


def blob(n: int) -> bytes:
    return b"x" * n


# ---------------------------------------------------------------- categorising

def test_categories_map_to_lighthouse_resource_types(tmp_path):
    (tmp_path / "app.css").write_bytes(blob(20 * 1024))
    (tmp_path / "app.js").write_bytes(blob(30 * 1024))
    (tmp_path / "hero.png").write_bytes(blob(40 * 1024))
    site(tmp_path, {"index.html": (
        '<html><head><link rel="stylesheet" href="app.css">'
        '<script src="app.js"></script></head>'
        '<body><img src="hero.png" alt="h"></body></html>')})
    pl = w331.build_payload(tmp_path, {"total": 1000}, 0.1, False, False)
    kb = pl["pages"][0]["kb"]
    assert kb["stylesheet"] == 20 and kb["script"] == 30 and kb["image"] == 40
    assert kb["media"] == 0 and kb["font"] == 0 and kb["other"] == 0


def test_document_bucket_is_own_html_only(tmp_path):
    """Documented W249 limitation, pinned: its tag set is
    img/video/source/script/link — a locally embedded iframe document is
    invisible, so document == the page's own HTML bytes."""
    (tmp_path / "panel.html").write_bytes(blob(10 * 1024))
    home = ('<html><body><iframe src="panel.html"></iframe>'
            + "<p>" + "y" * (10 * 1024) + "</p></body></html>")
    site(tmp_path, {"panel.html": "", "index.html": home})
    pl = w331.build_payload(tmp_path, {"total": 1000}, 0.1, False, False)
    rows = {r["page"]: r for r in pl["pages"]}
    own = len(home.encode("utf-8"))
    assert rows["index.html"]["kb"]["document"] == w331._kb(own)
    assert rows["index.html"]["kb"]["document"] == 11  # not 21: no iframe bytes


def test_video_sources_count_as_media_bucket(tmp_path):
    (tmp_path / "explainer.mp4").write_bytes(blob(50 * 1024))
    site(tmp_path, {"index.html": (
        '<html><body><video src="explainer.mp4" controls></video>'
        "</body></html>")})
    pl = w331.build_payload(tmp_path, {"total": 1000}, 0.1, False, False)
    assert pl["pages"][0]["kb"]["media"] == 50


def test_preload_none_video_is_not_eager_total(tmp_path):
    """W249 load-class law must survive the import: preload=none -> deferred."""
    (tmp_path / "deep.mp4").write_bytes(blob(900 * 1024))
    site(tmp_path, {"index.html": (
        '<html><body><video src="deep.mp4" preload="none"></video>'
        "</body></html>")})
    pl = w331.build_payload(tmp_path, {"total": 1000}, 0.1, False, False)
    kb = pl["pages"][0]["kb"]
    assert kb["media"] == 0  # deferred: zero navigation cost
    assert kb["total"] <= 1  # only the tiny html itself


def test_kb_rounds_up_and_equal_budget_passes(tmp_path):
    (tmp_path / "app.js").write_bytes(blob(125 * 1024 + 1))  # -> 126 KiB
    site(tmp_path, {"index.html": '<html><script src="app.js"></script></html>',
                    "b.html": '<html><body><p>' + "z" * (100 * 1024)
                              + "</p></body></html>"})
    # b.html: document = 100KiB + 1 -> 101 KiB > 100 => finding
    # index.html: script 126 > 125 => finding
    pl = w331.build_payload(tmp_path, {"script": 125, "document": 100},
                           0.1, False, False)
    laws = {(f["law"], f["page"]) for f in pl["findings"]}
    assert ("script_over_budget", "index.html") in laws
    assert ("document_over_budget", "b.html") in laws
    assert pl["findings"] == sorted(pl["findings"],
                                    key=lambda f: (f["page"], f["law"]))


def test_boundary_exact_budget_is_not_a_finding(tmp_path):
    (tmp_path / "app.js").write_bytes(blob(125 * 1024))  # exactly 125 KiB
    site(tmp_path, {"index.html": '<html><script src="app.js"></script></html>'})
    pl = w331.build_payload(tmp_path, {"script": 125}, 0.1, False, False)
    assert pl["findings"] == []


# ---------------------------------------------------------------- third-party

def test_third_party_requests_dedup_per_page(tmp_path):
    site(tmp_path, {"index.html": (
        '<html><head><link rel="stylesheet" href="https://cdn.example/a.css">'
        '<link rel="stylesheet" href="https://cdn.example/a.css">'
        '</head><body>'
        '<script src="//cdn.example/b.js"></script>'
        '<img src="https://cdn.example/a.css#v" alt="same-as-first-minus-frag">'
        "</body></html>")})
    pl = w331.build_payload(tmp_path, {"total": 1000}, 0.1, False, False)
    # a.css twice (one with fragment -> same key), b.js = 2 distinct
    assert pl["pages"][0]["third_party_requests"] == 2


def test_local_refs_are_not_third_party(tmp_path):
    (tmp_path / "a.png").write_bytes(blob(1024))
    site(tmp_path, {"index.html": '<html><img src="a.png" alt="a">'
                         '<a href="https://example.com/x">out</a></html>'})
    pl = w331.build_payload(tmp_path, {"total": 1000}, 0.1, False, False)
    assert pl["pages"][0]["third_party_requests"] == 0  # anchors aren't assets


# ---------------------------------------------------------------- ratchet

def test_ratchet_budgets_are_maxima_plus_margin(tmp_path):
    (tmp_path / "app.js").write_bytes(blob(100 * 1024))
    site(tmp_path, {"index.html": '<html><script src="app.js"></script></html>'})
    pl = w331.build_payload(tmp_path, {"total": 300, "script": 125},
                           0.1, True, False)
    # script max 100 -> ceil(100*1.1)=110 ; total max = js 100KiB + the page's
    # own HTML bytes -> 101 KiB -> ceil(101*1.1)=112
    assert pl["budgets_kb"]["script"] == 110
    assert pl["budgets_kb"]["total"] == 112
    assert pl["findings"] == []  # ratchet can never fail on its own snapshot


def test_default_budgets_are_documented_not_measured(tmp_path):
    (tmp_path / "app.js").write_bytes(blob(1000 * 1024))  # way over 125
    site(tmp_path, {"index.html": '<html><script src="app.js"></script></html>'})
    pl = w331.build_payload(tmp_path, {"total": 300, "script": 125},
                           0.1, False, False)
    assert pl["budgets_kb"] == {"total": 300, "script": 125}
    assert pl["maxima_kb"]["script"] == 1000
    assert any(f["law"] == "script_over_budget" for f in pl["findings"])


def test_zero_maxima_categories_are_excluded_from_ratchet(tmp_path):
    site(tmp_path, {"index.html": "<html><body><p>plain</p></body></html>"})
    pl = w331.build_payload(tmp_path, {}, 0.1, True, False)
    assert "font" not in pl["budgets_kb"]
    assert "media" not in pl["budgets_kb"]


# ---------------------------------------------------------------- artifact

def test_emit_budget_json_matches_lighthouse_schema(tmp_path):
    (tmp_path / "app.css").write_bytes(blob(10 * 1024))
    site(tmp_path, {"index.html": '<html><link rel="stylesheet" href="app.css">'
                         '<script src="https://x.test/a.js"></script></html>'})
    pl = w331.build_payload(tmp_path, {"total": 300, "script": 125},
                           0.1, False, False)
    art = w331.emit_budget_json(pl)
    assert isinstance(art, list) and art[0]["path"] == "/*"
    types = [r["resourceType"] for r in art[0]["resourceSizes"]]
    assert "total" in types and "script" in types
    assert all(isinstance(r["budget"], int) for r in art[0]["resourceSizes"])
    cnt = art[0]["resourceCounts"]
    assert cnt == [{"resourceType": "third-party", "budget": 2}]


def test_ratchet_artifact_bakes_measured_budgets(tmp_path):
    (tmp_path / "app.js").write_bytes(blob(200 * 1024))
    site(tmp_path, {"index.html": '<html><script src="app.js"></script></html>'})
    pl = w331.build_payload(tmp_path, {"total": 300, "script": 125},
                           0.1, True, False)
    art = w331.emit_budget_json(pl)
    got = {r["resourceType"]: r["budget"] for r in art[0]["resourceSizes"]}
    assert got["script"] == 220 and got["total"] == 222  # 201 KiB incl. HTML


# ---------------------------------------------------------------- determinism

def test_double_run_byte_identical(tmp_path):
    (tmp_path / "app.js").write_bytes(blob(130 * 1024))
    site(tmp_path, {"index.html": '<html><script src="app.js"></script></html>',
                    "c.html": "<html><body>x</body></html>"})
    a = w331.build_payload(tmp_path, {"script": 125}, 0.1, False, False)
    b = w331.build_payload(tmp_path, {"script": 125}, 0.1, False, False)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert w331.render_md(a) == w331.render_md(b)


def test_render_md_has_worst_first_rows_and_findings(tmp_path):
    (tmp_path / "big.js").write_bytes(blob(500 * 1024))
    site(tmp_path, {"index.html": '<html><script src="big.js"></script></html>',
                    "light.html": "<html><body>ok</body></html>"})
    pl = w331.build_payload(tmp_path, {"total": 300, "script": 125},
                           0.1, False, False)
    md = w331.render_md(pl)
    assert md.index("index.html") < md.index("light.html")
    assert "script_over_budget" in md
    assert "Findings:" in md


# ---------------------------------------------------------------- cli / rc

def test_cli_json_mode_emits_payload_and_rc(tmp_path, capsys):
    (tmp_path / "app.js").write_bytes(blob(130 * 1024))
    site(tmp_path, {"index.html": '<html><script src="app.js"></script></html>'})
    rc = w331.main(["--site", str(tmp_path), "--budget-script-kb", "125",
                    "--json"])
    out = capsys.readouterr().out
    assert rc == 1
    assert json.loads(out)["schema"] == w331.SCHEMA


def test_cli_quiet_one_liner(tmp_path, capsys):
    site(tmp_path, {"index.html": "<html><body>x</body></html>"})
    rc = w331.main(["--site", str(tmp_path), "--quiet"])
    assert rc == 0
    assert "findings=0" in capsys.readouterr().out


def test_cli_rc2_missing_site(tmp_path, capsys):
    assert w331.main(["--site", str(tmp_path / "nope")]) == 2


def test_cli_rc2_zero_pages(tmp_path):
    (tmp_path / "readme.md").write_text("no html", encoding="utf-8")
    assert w331.main(["--site", str(tmp_path)]) == 2


def test_cli_rc2_bad_margin(tmp_path):
    site(tmp_path, {"index.html": "<html></html>"})
    assert w331.main(["--site", str(tmp_path), "--margin", "-0.5"]) == 2


def test_cli_rc2_zero_budget(tmp_path):
    site(tmp_path, {"index.html": "<html></html>"})
    assert w331.main(["--site", str(tmp_path), "--budget-total-kb", "0"]) == 2


def test_cli_rc2_out_inside_site(tmp_path):
    site(tmp_path, {"index.html": "<html></html>"})
    assert w331.main(["--site", str(tmp_path), "--out",
                      str(tmp_path / "budget.json")]) == 2


def test_cli_rc3_banned_root():
    assert w331.main(["--site", "/home/jonathon/ZWork"]) == 3


def test_cli_rc3_banned_root_child():
    assert w331.main(["--site", "/home/jonathon/Probate/whatever"]) == 3


def test_cli_out_writes_artifact_outside_site(tmp_path, capsys):
    (tmp_path / "app.js").write_bytes(blob(130 * 1024))
    site(tmp_path, {"index.html": '<html><script src="app.js"></script></html>'})
    outdir = tmp_path.parent / "w331-out"
    outdir.mkdir()
    target = outdir / "budget.json"
    rc = w331.main(["--site", str(tmp_path), "--out", str(target), "--quiet"])
    assert rc == 1
    art = json.loads(target.read_text(encoding="utf-8"))
    assert art[0]["resourceSizes"]  # a real Lighthouse artifact landed
    assert (tmp_path / "budget.json").exists() is False  # site untouched


def test_cli_ratchet_clean_rc0(tmp_path):
    (tmp_path / "app.js").write_bytes(blob(130 * 1024))
    site(tmp_path, {"index.html": '<html><script src="app.js"></script></html>'})
    assert w331.main(["--site", str(tmp_path), "--ratchet", "--quiet"]) == 0


# ---------------------------------------------------------------- robustness

def test_unresolved_local_ref_is_census_not_finding(tmp_path):
    site(tmp_path, {"index.html": '<html><script src="gone.js"></script></html>'})
    pl = w331.build_payload(tmp_path, {"script": 125}, 0.1, False, False)
    assert pl["pages"][0]["kb"]["script"] == 0
    assert pl["findings"] == []


def test_srcset_candidates_bucket_as_image(tmp_path):
    (tmp_path / "a1x.png").write_bytes(blob(10 * 1024))
    (tmp_path / "a2x.png").write_bytes(blob(20 * 1024))
    site(tmp_path, {"index.html": (
        '<html><img src="a1x.png" alt="a" '
        'srcset="a1x.png 1x, a2x.png 2x"></html>')})
    pl = w331.build_payload(tmp_path, {"total": 1000}, 0.1, False, False)
    assert pl["pages"][0]["kb"]["image"] == 30  # both candidates, distinct


def test_font_faces_eager_bucket(tmp_path):
    """Documented W249 boundary: fonts inside CSS url() are W327's axis;
    only a directly-referenced font file buckets as font."""
    (tmp_path / "f.woff2").write_bytes(blob(25 * 1024))
    (tmp_path / "f.css").write_bytes(blob(10 * 1024))
    site(tmp_path, {"index.html": (
        '<html><link rel="stylesheet" href="f.css">'
        '<body><p>hi</p></body></html>')})
    pl = w331.build_payload(tmp_path, {"total": 1000}, 0.1, False, False)
    assert pl["pages"][0]["kb"]["font"] == 0       # url() bytes invisible here
    assert pl["pages"][0]["kb"]["stylesheet"] == 10
    # direct font link DOES bucket:
    (tmp_path / "direct.html").write_text(
        '<html><link rel="preload" href="f.woff2" as="font"></html>',
        encoding="utf-8")
    pl2 = w331.build_payload(tmp_path, {"total": 1000}, 0.1, False, False)
    row = next(r for r in pl2["pages"] if r["page"] == "direct.html")
    assert row["kb"]["font"] == 25
