#!/usr/bin/env python3
"""W432 pins — svg_aria_label_audit_cli.py (per-page inline-SVG census)."""
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location(
    "svg_aria_label_audit_cli",
    REPO / "scripts" / "svg_aria_label_audit_cli.py")
m = importlib.util.module_from_spec(SPEC)
sys.modules["svg_aria_label_audit_cli"] = m
SPEC.loader.exec_module(m)

PASS_PAGE = """<!doctype html><html><body>
<svg viewBox="0 0 8 8"><title>Named by title element</title></svg>
<svg role="img" aria-label="Named by aria-label"></svg>
<svg role="img" aria-labelledby="lbl"></svg><span id="lbl">Named by labelledby</span>
<svg aria-hidden="true"><path d="M0 0"/></svg>
<svg role="presentation"><path d="M0 0"/></svg>
<svg role="group" aria-label="Named group role per mission contract"></svg>
</body></html>"""

FAIL_PAGE = """<!doctype html><html><body>
<svg viewBox="0 0 8 8"><path d="M0 0"/></svg>
<svg role="img"><path d="M0 0"/></svg>
<svg aria-label="  "><title> </title></svg>
<svg aria-hidden="true" role="img" aria-label="contradictory"></svg>
</body></html>"""


def _write(tmp_path, name, body):
    f = tmp_path / name
    f.write_text(body, encoding="utf-8")
    return f


def test_inputlaw_family(tmp_path):
    assert m.main(["--root", str(tmp_path / "nope")]) == 2
    f = tmp_path / "plain"
    f.write_text("x", encoding="utf-8")
    assert m.main(["--root", str(f)]) == 2  # not a dir
    empty = tmp_path / "empty"
    empty.mkdir()
    assert m.main(["--root", str(empty)]) == 2  # zero html pages


def test_pass_shapes_rc0(tmp_path):
    _write(tmp_path, "pass.html", PASS_PAGE)
    rc = m.main(["--root", str(tmp_path)])
    assert rc == 0
    s = m.summarize([tmp_path / "pass.html"])
    r = s["results"][0]
    assert r["svgs"] == 6 and r["named"] == 4 and r["decorative"] == 2
    assert r["violations"] == {} and s["violations"] == 0


def test_violation_kinds_and_advisory(tmp_path):
    _write(tmp_path, "fail.html", FAIL_PAGE)
    rc = m.main(["--root", str(tmp_path)])
    assert rc == 1
    s = m.summarize([tmp_path / "fail.html"])
    r = s["results"][0]
    assert r["violations"] == {"undeclared_svg": 1, "role_img_unnamed": 1,
                               "name_empty_or_dangling": 1}
    # advisory hidden_and_role recorded, rc-neutral (4th svg)
    assert r["advisories"] == 1 and r["svgs"] == 4


def test_nested_svg_and_determinism(tmp_path):
    body = ('<!doctype html><html><body>'
            '<svg viewBox="0 0 8 8"><title>Outer chart</title>'
            '<svg viewBox="0 0 4 4"><path d="M0 0"/></svg></svg>'
            '</body></html>')
    _write(tmp_path, "nest.html", body)
    s = m.summarize([tmp_path / "nest.html"])
    r = s["results"][0]
    # outer named by <title>; inner bare svg = undeclared (depth tracking)
    assert r["svgs"] == 2 and r["named"] == 1
    assert r["violations"] == {"undeclared_svg": 1}
    # determinism: two sweeps byte-identical, pages sorted by path
    _write(tmp_path, "aaa.html", PASS_PAGE)
    s1 = m.summarize(sorted(tmp_path.rglob("*.html")))
    s2 = m.summarize(sorted(tmp_path.rglob("*.html")))
    assert m.render_md(s1, "t") == m.render_md(s2, "t")
    pages = [x["page"] for x in s1["results"]]
    assert pages == sorted(pages)


def test_live_sweep_site(tmp_path):
    summary = m.summarize(sorted((REPO / "site").rglob("*.html")))
    assert summary["schema"] == "l3-portfolio/svg-aria-label-audit/v1"
    assert summary["pages"] == 89 and summary["svgs"] == 153
    assert summary["named"] == 66 and summary["decorative"] == 79
    assert summary["violations"] == 8 and summary["advisories"] == 0
    # every violation is an undeclared_svg in site/index.html (verified live)
    offenders = [r for r in summary["results"] if r["violations"]]
    assert len(offenders) == 1
    assert offenders[0]["page"].endswith("index.html")
    assert offenders[0]["violations"] == {"undeclared_svg": 8}
    # rollup invariant: named + decorative + violations == svgs per page
    for r in summary["results"]:
        assert r["named"] + r["decorative"] + sum(
            r["violations"].values()) == r["svgs"]
    js = json.loads(json.dumps(summary))
    assert js["pages"] == 89
