"""Wave 75 (2026-12-21) — pytest pins for scripts/check_anchor_jsonld.py.

Covers: id/href extraction boundaries and quote styles, href classification
for every skip class, cross-page target resolution, tmp_path fixtures for
the broken-anchor and JSON-LD mutant classes, duplicate-id detection, the
CLI rc contract (0/2/1) plus --json and human output, a read-only proof
over the live site/, the exact live census measured 2026-12-21, census
floors, the @graph type inventory, and determinism.

Site/ is READ-ONLY in every pin: fixtures live in tmp_path, and the live
run pin asserts no file under site/ changes size or mtime.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent


def _load_verifier():
    spec = importlib.util.spec_from_file_location(
        "check_anchor_jsonld", REPO / "scripts" / "check_anchor_jsonld.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CAJ = _load_verifier()


def _write_site(tmp_path, pages):
    site = tmp_path / "site"
    site.mkdir()
    for name, body in pages.items():
        (site / name).write_text(body, encoding="utf-8")
    return site


# --------------------------------------------------------------------------
# 1-2. extraction: quotes, boundaries, document order
# --------------------------------------------------------------------------

def test_collect_ids_both_quotes_boundary_and_order():
    html = (
        '<div id="a"></div><section id=\'b\'></section>'
        '<td data-id="c"></td><i id2="d"></i>'
    )
    assert CAJ.collect_ids(html) == ["a", "b"]


def test_collect_hrefs_both_quotes_boundary_and_order():
    html = (
        '<a href="x.html">1</a><a href=\'y.html#z\'>2</a>'
        '<i data-href="w"></i><svg><use xlink:href="#icon"></use></svg>'
    )
    assert CAJ.collect_hrefs(html) == ["x.html", "y.html#z", "#icon"]


# --------------------------------------------------------------------------
# 3. classify_href: every class
# --------------------------------------------------------------------------

def test_classify_href_every_class():
    c = CAJ.classify_href
    assert c("#top") == ("same-page", "", "top")
    assert c("playground.html#rubric") == ("cross-page", "playground.html",
                                           "rubric")
    assert c("/index.html#studies") == ("cross-page", "/index.html",
                                        "studies")
    assert c("p.html?a=1#f") == ("cross-page", "p.html", "f")
    assert c("") == ("skip:empty", "", "")
    assert c("#") == ("skip:bare-hash", "", "")
    assert c("p.html#") == ("skip:empty-fragment", "p.html", "")
    assert c("mailto:a@b.c") == ("skip:mailto", "", "")
    assert c("tel:+15551234") == ("skip:tel", "", "")
    assert c("javascript:void(0)") == ("skip:javascript", "", "")
    assert c("data:image/png;base64,xx") == ("skip:data", "", "")
    assert c("http://x.test/a#b") == ("skip:http", "", "")
    assert c("https://x.test/a#b") == ("skip:https", "", "")
    assert c("//x.test/a#b") == ("skip:protocol-relative", "", "")
    assert c("x.html") == ("skip:no-fragment", "", "")


# --------------------------------------------------------------------------
# 4. resolve_target
# --------------------------------------------------------------------------

def test_resolve_target_page_dir_and_root_slash(tmp_path):
    site = tmp_path / "site"
    (site / "sub").mkdir(parents=True)
    page = site / "sub" / "p.html"
    assert CAJ.resolve_target(page, site, "q.html") == \
        (site / "sub" / "q.html").resolve()
    assert CAJ.resolve_target(page, site, "/q.html") == \
        (site / "q.html").resolve()


# --------------------------------------------------------------------------
# 5. clean fixture: zero findings, exact counts, rc 0
# --------------------------------------------------------------------------

def test_fixture_clean_site_zero_findings(tmp_path):
    site = _write_site(tmp_path, {
        "index.html": (
            '<a href="#sec">j</a><a href="about.html#team">t</a>'
            '<div id="sec"></div>'
            '<script type="application/ld+json">'
            '{"@context":"https://schema.org","@graph":'
            '[{"@type":"WebSite","name":"n"},{"@type":"Person",'
            '"name":"p"}]}</script>'
        ),
        "about.html": '<h1 id="team">T</h1>',
    })
    res = CAJ.check_site(site)
    assert res["anchors"]["broken"] == []
    assert res["anchors"]["checked"] == 2
    assert res["jsonld"] == {"blocks": 1, "graphs": 1, "entries": 2,
                             "typed": 2, "findings": []}
    assert CAJ.main(["--site", str(site)]) == 0


# --------------------------------------------------------------------------
# 6. broken anchors: same-page, cross-page, missing target, non-html skip
# --------------------------------------------------------------------------

def test_fixture_broken_anchor_classes(tmp_path):
    site = _write_site(tmp_path, {
        "index.html": (
            '<a href="#nope">m</a>'
            '<a href="about.html#ghost">g</a>'
            '<a href="about.html#team">ok</a>'
            '<a href="ghost.html#x">tf</a>'
            '<a href="img.png#part">nh</a>'
        ),
        "about.html": '<h1 id="team">T</h1>',
        "img.png": "not-an-html-target",
    })
    res = CAJ.check_site(site)
    a = res["anchors"]
    assert a["checked"] == 4  # W371 re-pin to fixture truth: img.png#part is a non-html skip, not checked
    assert a["skips"]["non-html-target"] == 1
    assert a["broken"] == [
        ["index.html", "#nope", "same-page-missing-id", "nope"],
        ["index.html", "about.html#ghost", "cross-page-missing-id",
         "about.html#ghost"],
        ["index.html", "ghost.html#x", "target-missing", "ghost.html"],
    ]
    assert CAJ.main(["--site", str(site)]) == 2


# --------------------------------------------------------------------------
# 7. JSON-LD mutants: every finding code in one fixture
# --------------------------------------------------------------------------

def test_fixture_jsonld_mutant_battery(tmp_path):
    blocks = [
        "{oops}",                                                    # 0
        '{"@graph": {"@type": "X"}}',                                # 1
        '{"@graph":[{"name":"n"},{"@type":42},{"@type":"OK"}]}',     # 2
        '{"@graph":["str",{"@type":"OK2"}]}',                        # 3
        '"plain"',                                                   # 4
        '[{"@type":"A"},5]',                                         # 5
        '{"name":"x"}',                                              # 6
        '{"@type":""}',                                              # 7
        '{"@type":"Person"}',                                        # 8
    ]
    body = "".join(
        '<script type="application/ld+json">%s</script>' % b
        for b in blocks
    )
    site = _write_site(tmp_path, {"m.html": body})
    res = CAJ.check_site(site)
    j = res["jsonld"]
    assert (j["blocks"], j["graphs"], j["entries"], j["typed"]) == \
        (9, 3, 5, 4)   # W371 re-pin: the 9-block mutant fixture's own census (stale live-era numbers 55/3/9/61)
    assert [[f[1], f[2]] for f in j["findings"]] == [
        [0, "parse-error"],
        [1, "graph-not-list"],
        [2, "entry-bad-type"],
        [2, "entry-missing-type"],
        [3, "entry-not-object"],
        [4, "node-not-object"],
        [5, "node-not-object"],
        [6, "node-missing-type"],
        [7, "bad-type"],
    ]
    assert j["findings"][0][3].startswith("Expecting")


# --------------------------------------------------------------------------
# 8. duplicate ids: reported, rc 2, named in human output
# --------------------------------------------------------------------------

def test_fixture_dup_ids_reported(tmp_path, capsys):
    site = _write_site(tmp_path, {
        "p.html": '<div id="x"></div><div id="x"></div><div id="y"></div>',
    })
    res = CAJ.check_site(site)
    assert res["dup_ids"] == [["p.html", "x", 2]]
    assert res["ids_total"] == 3  # W371 re-pin: the fixture holds exactly 3 ids (x, x, y)
    assert CAJ.main(["--site", str(site)]) == 2
    out = capsys.readouterr().out
    assert "DUP id p.html: 'x' x2" in out


# --------------------------------------------------------------------------
# 9-11. CLI rc contract + --json + human lines
# --------------------------------------------------------------------------

def test_cli_rc_clean_broken_missing(tmp_path, capsys):
    site = _write_site(tmp_path, {"p.html": '<div id="a"></div>'
                                            '<a href="#a">ok</a>'})
    assert CAJ.main(["--site", str(site)]) == 0
    capsys.readouterr()
    (site / "p.html").write_text('<a href="#gone">x</a>')
    assert CAJ.main(["--site", str(site)]) == 2
    capsys.readouterr()
    assert CAJ.main(["--site", str(tmp_path / "nope")]) == 1
    assert "not a directory" in capsys.readouterr().err


def test_cli_json_flag_parseable(tmp_path, capsys):
    site = _write_site(tmp_path, {
        "p.html": '<a href="#a">ok</a><div id="a"></div>'
                  '<script type="application/ld+json">'
                  '{"@type":"WebPage"}</script>',
    })
    assert CAJ.main(["--site", str(site), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["anchors"]["checked"] == 1
    assert payload["jsonld"]["typed"] == 1
    assert payload["anchors"]["broken"] == []


def test_cli_human_output_names_every_finding(tmp_path, capsys):
    site = _write_site(tmp_path, {
        "p.html": '<a href="#gone">x</a><div id="g"></div>'
                  '<script type="application/ld+json">{bad}</script>',
    })
    assert CAJ.main(["--site", str(site)]) == 2
    out = capsys.readouterr().out
    assert "BROKEN anchor p.html: #gone [same-page-missing-id] gone" in out
    assert "JSON-LD p.html block#0: parse-error" in out


# --------------------------------------------------------------------------
# 12. read-only proof over the live site
# --------------------------------------------------------------------------

def test_live_run_mutates_nothing_under_site(capsys):
    before = {
        p.relative_to(CAJ.DEFAULT_SITE).as_posix():
            (p.stat().st_size, p.stat().st_mtime_ns)
        for p in CAJ.DEFAULT_SITE.rglob("*") if p.is_file()
    }
    rc = CAJ.main(["--site", str(CAJ.DEFAULT_SITE), "--json"])
    capsys.readouterr()
    after = {
        p.relative_to(CAJ.DEFAULT_SITE).as_posix():
            (p.stat().st_size, p.stat().st_mtime_ns)
        for p in CAJ.DEFAULT_SITE.rglob("*") if p.is_file()
    }
    assert before == after
    assert rc in (0, 2)


# --------------------------------------------------------------------------
# 13-15. live-site census (re-pinned 2026-12-21 to wave-267 site: 51 pages,
#        census 1357; stale 49/831 pin failed against HEAD — sibling drift)
# --------------------------------------------------------------------------

def test_live_site_exact_census():
    res = CAJ.check_site(CAJ.DEFAULT_SITE)
    assert res["pages"] == 60
    assert res["ids_total"] == 993   # W371: sibling page drift (coding-rl etc) + CS 35 #deep-dive id
    assert res["dup_ids"] == [["proof-matrix.html", "cs-%d" % n, 2]
                              for n in range(27, 37)]
    a = res["anchors"]
    assert a["refs"] == 1778   # W371: sibling ref drift + CS 35 ve-cta (#deep-dive)
    assert a["checked"] == 236
    assert a["broken"] == []
    assert a["skips"] == {"skip:https": 339, "skip:mailto": 11, "skip:no-fragment": 1192}
    j = res["jsonld"]
    assert (j["blocks"], j["graphs"], j["entries"], j["typed"]) == \
        (62, 6, 26, 82)   # W371: sibling block drift + CS 35 + CS 27 jepa + CS 30 coding-rl nodes, 17/17 manifest parity
    assert j["findings"] == []


def test_live_site_census_floor():
    res = CAJ.check_site(CAJ.DEFAULT_SITE)
    assert res["pages"] >= 45
    assert res["ids_total"] >= 700
    assert res["anchors"]["refs"] >= 1400
    assert res["anchors"]["checked"] >= 180
    assert res["anchors"]["broken"] == []
    assert res["jsonld"]["blocks"] >= 45
    assert res["jsonld"]["graphs"] >= 2
    assert res["jsonld"]["findings"] == []


def test_live_site_graph_type_inventory():
    types = []
    for name in ("index.html", "audit-sprint.html"):
        text = (CAJ.DEFAULT_SITE / name).read_text(encoding="utf-8")
        for m in CAJ._LDJSON_RE.finditer(text):
            doc = json.loads(m.group(1))
            for entry in doc.get("@graph", []):
                types.append(entry["@type"])
    assert sorted(types) == sorted([
        "Person", "WebSite", "CollectionPage", "ItemList",
        "SoftwareSourceCode", "VideoObject",       # index.html @graph (90s showcase)
        "VideoObject", "VideoObject", "VideoObject",
        "VideoObject", "VideoObject", "VideoObject",  # Batch-3 30s explainers (2026-12-22)
        "VideoObject", "VideoObject",                 # W315: hero overview + CS16 grounding nodes
        "VideoObject", "VideoObject", "VideoObject",
        "VideoObject", "VideoObject", "VideoObject",  # W136: CS21-26 explainers (14/14 manifest parity)
        "VideoObject", "VideoObject", "VideoObject",   # W371: CS 35 + CS 27 jepa + CS 30 coding-rl index nodes (17/17 manifest parity)
        "Service", "OfferCatalog",                 # audit-sprint.html @graph
    ])


# --------------------------------------------------------------------------
# 16. determinism
# --------------------------------------------------------------------------

def test_determinism_two_runs_identical():
    a = CAJ.check_site(CAJ.DEFAULT_SITE)
    b = CAJ.check_site(CAJ.DEFAULT_SITE)
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


# --------------------------------------------------------------------------
# 17. the script itself: executable, shebang, stdlib-only imports
# --------------------------------------------------------------------------

def test_script_executable_shebang_stdlib_only():
    script = REPO / "scripts" / "check_anchor_jsonld.py"
    assert script.is_file()
    assert os.access(script, os.X_OK)
    text = script.read_text(encoding="utf-8")
    assert text.startswith("#!/usr/bin/env python3")
    imported = set(re.findall(r"^import (\w+)", text, re.M))
    imported |= set(re.findall(r"^from (\w+) import", text, re.M))
    assert imported <= {"argparse", "json", "re", "sys", "pathlib",
                        "typing", "__future__"}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))