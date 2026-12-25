"""Wave 129 - portfolio_img_alt_quality_cli laws (E1-E3, A1-A3, CLI rc).

Five tests, each pinned to a consumer-visible behaviour a regression would
silently break: an accessibility failure missed, or a false positive filed
against markup that is actually correct. The negative guards matter most
here - an anchor with visible text and an anchor rescued by aria-label are
both clean under WCAG 2.4.4, and pinning them is what stops the next edit
from re-widening E1 into a firehose.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parent.parent / "scripts"
          / "portfolio_img_alt_quality_cli.py")
spec = importlib.util.spec_from_file_location("piqa", SCRIPT)
piqa = importlib.util.module_from_spec(spec)
sys.modules["piqa"] = piqa
spec.loader.exec_module(piqa)

DOC = "<!doctype html><html lang=\"en\"><body>%s</body></html>\n"


def tree(tmp_path, name, body):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(DOC % body, encoding="utf-8")
    return tmp_path


def laws(findings):
    return {(f.law, f.path, f.line) for f in findings}


def test_decorative_only_link_fails_and_named_links_stay_clean(tmp_path):
    """E1 must fire on an <a> whose only content is an alt=\"\" image, and
    must NOT fire on the three legal ways the same link can be named."""
    tree(tmp_path, "links.html",
         '<a href="/w"><img src="a.svg" alt=""></a>\n'
         '<a href="/t"><span>Read the report</span>'
         '<img src="b.svg" alt=""></a>\n'
         '<a href="/l" aria-label="Download CSV"><img src="c.svg" alt=""></a>\n'
         '<a href="/r"><img src="d.svg" alt="Quarterly revenue by region">'
         "</a>\n")
    findings, census = piqa.scan(tmp_path, [])
    assert census["img_only_anchors"] == 3, "lines 1/3/4 have no visible " \
                                            "text; only line 1 stays nameless"
    assert [f for f in findings if f.level == "error"] == [
        f for f in findings if f.law == "E1_link_unnamed_by_image_only"]
    for line in (2, 3, 4):
        assert not [f for f in findings
                    if f.line == line and f.level == "error"], (
            f"line {line} is named by text / aria-label / real alt")
    assert census["e1_link_unnamed"] == 1


def test_aria_label_beating_alt_and_hidden_with_name(tmp_path):
    """E2 is an error only when aria-label and alt DISAGREE; a matching pair
    and a bare aria-label with no alt are both fine. A1 fires on the
    self-contradictory aria-hidden + non-empty alt."""
    tree(tmp_path, "aria.html",
         '<img src="a.svg" alt="Deploy timeline" aria-label="Team roster">\n'
         '<img src="b.svg" alt="Deploy timeline" aria-label="Deploy '
         'Timeline">\n'
         '<img src="c.svg" aria-label="Deploy timeline">\n'
         '<img src="d.svg" alt="Quarterly revenue" aria-hidden="true">\n'
         '<img src="e.svg" alt="Team roster" role="presentation">\n')
    findings, census = piqa.scan(tmp_path, [])
    assert ("E2_img_aria_label_conflicts_with_alt", "aria.html", 1) \
        in laws(findings)
    assert census["e2_aria_label_conflict"] == 1, "case-fold/punctuation must " \
                                                 "not count as a conflict"
    assert not [f for f in findings if f.line in (2, 3)]
    assert census["a1_hidden_with_name"] == 2
    assert {f.line for f in findings
            if f.law == "A1_img_aria_hidden_carries_name"} == {4, 5}


def test_figcaption_restated_in_alt_and_runtime_markup_ignored(tmp_path):
    """A2 fires when alt restates its own figcaption; a complementary caption
    stays clean. <img> shipped as a JS string is counted as skipped and never
    judged - no finding may come out of a <script> or an HTML comment."""
    tree(tmp_path, "fig.html",
         '<figure><img src="a.svg" alt="Latency distribution">'
         "<figcaption>Latency distribution across 12 hosts, p50 and "
         "p99.</figcaption></figure>\n"
         '<figure><img src="b.svg" alt="Latency distribution">'
         "<figcaption>Measured on the 3-toad pool, October run.</figcaption>"
         "</figure>\n"
         '<script>el.innerHTML = \'<img src="c.svg">\';</script>\n'
         '<!-- <a href="/x"><img src="d.svg" alt=""></a> -->\n')
    findings, census = piqa.scan(tmp_path, [])
    assert ("A2_alt_duplicates_figcaption", "fig.html", 1) in laws(findings)
    assert not [f for f in findings if f.line == 2]
    assert census["img_in_script_skipped"] == 1
    assert census["img_elements"] == 2, "script/comment markup is not judged"
    assert census["anchors"] == 0 and census["e1_link_unnamed"] == 0, \
        "the commented-out link never reaches the anchor pass"


def test_generic_alt_in_link_and_title_only_fallback(tmp_path):
    """E3 is the link-purpose consequence of a filename/placeholder alt that
    check_alt_text_quality.py already flags on content; A3 fires on the title
    attribute as the only name. Both are advisories, never errors."""
    tree(tmp_path, "gen.html",
         '<a href="/y"><img src="thumb.png" alt="image"></a>\n'
         '<a href="/z"><img src="chart.png" alt="chart.png"></a>\n'
         '<a href="/q"><img src="e.svg" title="Open the dashboard"></a>\n'
         '<a href="/k"><img src="f.svg" alt="Quarterly revenue by '
         'region"></a>\n')
    findings, census = piqa.scan(tmp_path, [])
    assert census["e3_generic_in_link"] == 1, "alt=chart.png is a real word, " \
                                              "so that link is named"
    assert {f.line for f in findings
            if f.law == "E3_link_named_by_generic_alt"} == {1}
    assert census["a3_title_only"] == 1
    assert ("A3_title_only_image_name", "gen.html", 3) in laws(findings)
    assert not [f for f in findings if f.line == 4]
    assert not [f for f in findings if f.level == "error"], \
        "E3/A3 stay advisory so this CLI never competes with the content laws"


def test_cli_rc_contract_json_shape_and_sfw_fail_closed(tmp_path):
    """rc 0 when only advisories exist, 1 when an E-law fires, 1 under
    --strict-advisories, 2 on a root that is not a directory, and 3 with
    NOTHING written when an L2 token appears on a path."""
    tree(tmp_path, "adv.html",
         '<a href="/q"><img src="e.svg" title="Open the dashboard"></a>\n')
    out = tmp_path / "out.json"
    assert piqa.main(["--root", str(tmp_path), "--quiet",
                      "--json-out", str(out)]) == 0
    blob = json.loads(out.read_text())
    assert blob["schema"] == piqa.SCHEMA
    assert blob["census"]["files_with_img"] == 1
    assert blob["findings"][0]["law"] == "A3_title_only_image_name"
    assert blob["findings"][0]["level"] == "advisory"
    assert "line" in blob["findings"][0] and "path" in blob["findings"][0]
    assert piqa.main(["--root", str(tmp_path), "--quiet",
                      "--strict-advisories"]) == 1

    tree(tmp_path, "err.html",
         '<a href="/w"><img src="a.svg" alt=""></a>\n')
    assert piqa.main(["--root", str(tmp_path), "--quiet"]) == 1
    assert piqa.main(["--root", str(tmp_path / "nope"), "--quiet"]) == 2
    assert piqa.main(["--root", str(tmp_path / "err.html"), "--quiet"]) == 2

    tree(tmp_path, "nude/icon.html", '<img src="x.svg" alt="ok">\n')
    gate = tmp_path / "gate.json"
    gate_md = tmp_path / "gate.md"
    assert piqa.main(["--root", str(tmp_path), "--quiet",
                      "--json-out", str(gate), "--md-out", str(gate_md)]) == 3
    assert not gate.exists() and not gate_md.exists(), \
        "SFW law must write nothing at all"
