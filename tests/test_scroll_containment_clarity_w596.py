"""W596: the scroll-containment ratchet + exec plainness floor are live and honest.

This wave makes NO visual-brokenness claim: a static scan cannot prove a wrapper
overflows at a given viewport, and chaining only fires at the scroll boundary
(adversary pass 2026-12-31, verdict SUSPECT — hence ratchet, not defect law).
What it pins:

1. The real site must pass, and the LEDGER must equal a live re-measurement.
   Copied too high is a silent loosening; too low is a false red. Only the
   measured ledger is an honest ledger.
2. The ratchet is one-way: a new uncontained scroller fails, a regression past
   a recorded ceiling fails, an improvement FAILS until the entry is deleted,
   a stale zero entry fails, and --strict fails on any gap at all.
3. Containment is recognised however it is declared (overscroll-behavior,
   -x, -y) and on both axes (x, y, and the overflow:auto shorthand = xy).
4. The Flesch floor separates plain prose from a jargon dump, fires on real
   violations, and SKIPS prose-less exec zones instead of zeroing them (a
   table-only summary must not red-lock the site).
5. The CSS parser invents nothing: keyframes/@font-face bodies are skipped,
   string braces are poisoned away, comments never become rules, @media bodies
   unwrap with correct 1-based selector lines, inline <style> is attributed to
   the page, and `@import` preludes never swallow the next selector.
6. Advisories (A1 non-table scrollers, A2 table pages with no exec zone) never
   flip the exit code.

Zone extraction is not re-implemented: S3 runs through the incumbent
`check_all_tables_scroll.exec_zones` (W413) via the gate's own `exec_scores`,
so the three exec gates can never disagree about what an exec summary is.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_scroll_containment_clarity_w596 as gate  # noqa: E402

SITE = ROOT / "site"


def write_site(tmp_path, css=None, pages=None):
    """A tiny throwaway site/ tree; fixtures only, never the real site."""
    site = tmp_path / "site"
    site.mkdir(parents=True, exist_ok=True)
    for name, body in {**(css or {}), **(pages or {})}.items():
        p = site / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
    return site


def table_rows(root):
    return [r for r in gate.scan_sources(root) if r["family"] == "table"]


# ------------------------------------------------------------ 1. live-site truth


def test_real_site_is_green():
    assert gate.main(["--root", str(SITE)]) == 0


def test_ledger_equals_live_measurement():
    rows = gate.scan_sources(SITE)
    measured = {}
    for r in rows:
        if r["family"] == "table" and not r["contained"]:
            key = (r["source"], r["axis"])
            measured[key] = measured.get(key, 0) + 1
    assert gate.LEDGER == measured


def test_style_css_ceiling_is_zero():
    """style.css is fully contained today, so it is ABSENT from the LEDGER: any
    new uncontained scroller there is red on arrival (the W1563/W584 lane owns
    that file; this gate is its containment tripwire)."""
    rows = [r for r in table_rows(SITE) if r["source"] == "style.css"]
    assert rows and all(r["contained"] for r in rows)
    assert not any(k[0] == "style.css" for k in gate.LEDGER)


def test_floor_sits_just_under_live_minimum():
    scored, _ = gate.exec_scores(SITE, 8)
    live_min = min(s["flesch"] for s in scored)
    assert 44.0 <= live_min < 46.0, live_min


def test_json_output_is_deterministic(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    assert gate.main(["--root", str(SITE), "--json-out", str(a)]) == 0
    assert gate.main(["--root", str(SITE), "--json-out", str(b)]) == 0
    assert a.read_bytes() == b.read_bytes()


def test_uses_incumbent_exec_zones():
    """S3 must share zone extraction with the W915/W291 gates, not fork it."""
    src = (Path(__file__).resolve().parents[1] / "scripts" /
           "check_scroll_containment_clarity_w596.py").read_text()
    assert "from check_all_tables_scroll import exec_zones" in src


# --------------------------------------------------------- 2. ratchet direction


def test_new_uncontained_scroller_is_red(tmp_path):
    site = write_site(tmp_path, {"new-lab.css": ".x-table-wrap{overflow-x:auto}"})
    _, violations = gate.ratchet(gate.scan_sources(site), {}, strict=False)
    assert any("axis=x" in v and "ceiling 0" in v for v in violations)


def test_contained_scroller_is_clean(tmp_path):
    site = write_site(tmp_path, {"l.css": ".x-table-wrap{overflow-x:auto;overscroll-behavior-x:contain}"})
    _, violations = gate.ratchet(gate.scan_sources(site), {}, strict=False)
    assert violations == []


def test_ledger_entry_for_missing_file_is_pruned(tmp_path):
    """A real LEDGER entry (a live lab sheet) must not be enforced against a
    tiny fixture root, and a genuinely vanished sheet must not haunt the run."""
    live = next(iter(gate.LEDGER))
    assert live[0] != "ghost.css"
    assert gate.ratchet([], gate.LEDGER, strict=False, root=tmp_path)[1] == []
    # no root => every real ledger entry still counts
    assert gate.ratchet([], gate.LEDGER, strict=False)[1]


def test_stale_ceiling_is_red_until_entry_deleted():
    """An entry whose ceiling is above the live count (a vanished file reports
    0) is an 'improvement' red: delete the entry, never leave it stale."""
    _, violations = gate.ratchet([], {("a.css", "x"): 1}, strict=False)
    assert any("improved to 0" in v and "delete the LEDGER entry" in v for v in violations)



def test_regression_past_ceiling_is_red():
    rows = [{"family": "table", "contained": False, "source": "a.css", "axis": "x"}] * 2
    _, violations = gate.ratchet(rows, {("a.css", "x"): 1}, strict=False)
    assert any("2 uncontained" in v and "ceiling 1" in v for v in violations)


def test_improvement_stays_red_until_entry_deleted():
    rows = [{"family": "table", "contained": False, "source": "a.css", "axis": "x"}]
    _, violations = gate.ratchet(rows, {("a.css", "x"): 2}, strict=False)
    assert any("delete the LEDGER entry" in v for v in violations)
    assert gate.ratchet(rows, {("a.css", "x"): 1}, strict=False)[1] == []


def test_strict_ignores_ledger(tmp_path):
    site = write_site(tmp_path, {"l.css": ".x-table-wrap{overflow-x:auto}"})
    rows = gate.scan_sources(site)
    _, lax = gate.ratchet(rows, {("l.css", "x"): 1}, strict=False)
    assert lax == []  # at ceiling: green
    _, strict = gate.ratchet(rows, {("l.css", "x"): 1}, strict=True)
    assert any(v.startswith("STRICT") for v in strict)


def test_cli_strict_flag_flips_site(tmp_path):
    assert gate.main(["--root", str(SITE)]) == 0
    assert gate.main(["--root", str(SITE), "--strict"]) == 1


# ------------------------------------------------------ 3. detection semantics


def test_any_overscroll_form_counts_as_contained(tmp_path):
    for i, decl in enumerate(("overscroll-behavior:contain",
                              "overscroll-behavior-x:contain",
                              "overscroll-behavior-y:contain")):
        site = write_site(tmp_path / f"s{i}", {"l.css": f".tw{{overflow-x:auto;{decl}}}"})
        rows = table_rows(site)
        assert len(rows) == 1 and rows[0]["contained"], decl


def test_y_only_cap_without_containment_is_a_finding(tmp_path):
    site = write_site(tmp_path, {"l.css": ".tw[data-long-table]{max-height:480px;overflow-y:auto}"})
    rows = table_rows(site)
    assert len(rows) == 1 and rows[0]["axis"] == "y" and not rows[0]["contained"]


def test_shorthand_overflow_is_both_axes(tmp_path):
    site = write_site(tmp_path, {"l.css": ".tw{overflow:auto}"})
    rows = table_rows(site)
    assert rows[0]["axis"] == "xy"


def test_overflow_hidden_is_not_a_scroller(tmp_path):
    site = write_site(tmp_path, {"l.css": ".tw{overflow-x:hidden}"})
    assert table_rows(site) == []


def test_print_uncap_is_not_a_scroller(tmp_path):
    site = write_site(tmp_path, {"l.css": "@media print{.tw[data-long-table]{max-height:none;overflow:visible}}"})
    assert gate.scan_sources(site) == []


# --------------------------------------------------- 4. Flesch floor semantics


PLAIN = ("<p>The model was tested. It passed most runs. "
         "A few runs failed and were fixed.</p>")
JARGON = ("<p>Multimodal adversarial prompt-injection guardrail "
          "precision-recall characterization utilizing heterogeneous "
          "latent-space tokenized embeddings demonstrated "
          "counterintuitive non-deterministic heteroscedasticity.</p>")


def test_flesch_separates_plain_from_jargon(tmp_path):
    site = write_site(tmp_path, pages={
        "plain.html": f'<section class="exec-summary">{PLAIN}</section>',
        "jargon.html": f'<section class="exec-summary">{JARGON}</section>',
    })
    scored, skipped = gate.exec_scores(site, 8)
    assert skipped == 0
    by = {s["page"]: s["flesch"] for s in scored}
    assert by["plain.html"] > 70, by
    assert by["jargon.html"] < 30, by
    assert by["plain.html"] - by["jargon.html"] > 40


def test_floor_violation_flips_exit(tmp_path):
    site = write_site(tmp_path, pages={
        "hard.html": f'<section class="exec-summary">{JARGON}</section>'})
    assert gate.main(["--root", str(site), "--floor", "44.0"]) == 1
    assert gate.main(["--root", str(site), "--floor", "-200"]) == 0


def test_prose_less_exec_zone_skipped_not_zeroed(tmp_path):
    site = write_site(tmp_path, pages={
        "t.html": '<section class="exec-summary"><table><tr><td>1</td></tr></table></section>'})
    scored, skipped = gate.exec_scores(site, 8)
    assert scored == [] and skipped == 1
    assert gate.main(["--root", str(site)]) == 0  # never a false violation


def test_non_latin_prose_never_crashes(tmp_path):
    site = write_site(tmp_path, pages={
        "j.html": '<section class="exec-summary"><p>\u3053\u308c\u306f\u30c6\u30b9\u30c8\u3067\u3059\u3002</p></section>'})
    scored, skipped = gate.exec_scores(site, 8)
    assert scored == [] and skipped == 1


def test_syllables_known_values():
    """Pin the vowel-run heuristic. It merges adjacent runs (`ua`, `io`), so
    `evaluation` counts 4 here, not the dictionary 5 — the floor grades this
    deterministic scorer, not an external dictionary."""
    assert gate.syllables("cat") == 1
    assert gate.syllables("table") == 2
    assert gate.syllables("readability") == 5
    assert gate.syllables("evaluation") == 4
    assert gate.syllables("the") == 1
    assert gate.syllables("a") == 1  # never below one


def test_flesch_hand_check():
    # 10 words, 2 sentences (ASL 5.0), 12 syllables (ASW 1.2):
    # 206.835 - 1.015*5.0 - 84.6*1.2 = 206.835 - 5.075 - 101.52 = 100.24
    assert gate.flesch(10, 2, 12) == 100.2
    assert gate.flesch(0, 2, 12) == 0.0  # degenerate: zero score, no crash
    assert gate.flesch(10, 0, 12) == 0.0


# --------------------------------------------------------- 5. parser integrity


def test_keyframes_and_font_face_never_rules(tmp_path):
    site = write_site(tmp_path, {"l.css": (
        "@keyframes slide{0%{overflow:auto}100%{overflow-x:auto}}\n"
        "@font-face{font-family:x;src:url(a.woff2)}\n"
        ".real-table-wrap{overflow-x:auto}\n"
    )})
    rows = gate.scan_sources(site)
    assert len(rows) == 1 and rows[0]["selector"] == ".real-table-wrap"


def test_string_braces_and_colons_poisoned(tmp_path):
    site = write_site(tmp_path, {"l.css": (
        ".a{content:'}';color:blue}\n"
        '.b{content:"{overflow-x:auto}"}\n'
    )})
    assert gate.scan_sources(site) == []


def test_comments_never_rules(tmp_path):
    site = write_site(tmp_path, {"l.css": (
        "/* .fake-table-wrap{overflow-x:auto} */\n"
        ".real{color:red} /* overflow:auto */\n"
    )})
    assert gate.scan_sources(site) == []


def test_media_unwrap_reports_selector_line_not_media_line(tmp_path):
    site = write_site(tmp_path, {"l.css": (
        ".a{color:red}\n"
        "@media (max-width:640px){\n"
        "  main table:not(.tw table){display:block;overflow-x:auto}\n"
        "}\n"
    )})
    rows = gate.scan_sources(site)
    assert len(rows) == 1
    assert rows[0]["line"] == 3, rows[0]
    assert rows[0]["family"] == "table"
    assert "main table" in rows[0]["selector"]


def test_first_line_rule_is_line_one(tmp_path):
    site = write_site(tmp_path, {"l.css": ".tw{overflow-x:auto}\n.x{overflow-y:auto}"})
    by = {r["selector"]: r for r in gate.scan_sources(site)}
    assert by[".tw"]["line"] == 1
    assert by[".x"]["line"] == 2


def test_inline_style_attributed_to_page(tmp_path):
    site = write_site(tmp_path, pages={
        "p.html": "<html>\n<head><style>\n.x-scrollport{overflow-x:auto}\n</style></head></html>"})
    rows = gate.scan_sources(site)
    assert len(rows) == 1
    assert rows[0]["source"] == "p.html"
    assert rows[0]["line"] == 3, rows[0]
    assert rows[0]["family"] == "table"


def test_import_prelude_does_not_swallow_next_selector(tmp_path):
    site = write_site(tmp_path, {"l.css": (
        '@import url("a.css");\n'
        "@charset \"utf-8\";\n"
        ".table-shell{overflow-x:auto}\n"
    )})
    rows = gate.scan_sources(site)
    assert len(rows) == 1 and rows[0]["selector"] == ".table-shell"


def test_family_split_table_vs_chrome(tmp_path):
    site = write_site(tmp_path, {"l.css": (
        ".tw{overflow-x:auto}\n"
        ".nav-links{overflow-x:auto;white-space:nowrap}\n"
        "pre{overflow-x:auto}\n"
        ".y-table-scroll{overflow-y:auto}\n"
    )})
    fam = {r["selector"]: r["family"] for r in gate.scan_sources(site)}
    assert fam[".tw"] == fam[".y-table-scroll"] == "table"
    assert fam[".nav-links"] == fam["pre"] == "other"


# ------------------------------------------------------------- 6. advisories


def test_advisories_never_fail_the_gate(tmp_path):
    """Uncontained chrome scrollers (A1) and table pages with no exec zone (A2)
    are printed as advisories only — containment there is a design call."""
    site = write_site(tmp_path,
                      {"l.css": ".nav-links{overflow-x:auto;white-space:nowrap}"},
                      pages={"n.html": "<html><body><table><tr><td>x</td></tr></table></body></html>"})
    assert gate.main(["--root", str(site)]) == 0
    # but they must be REPORTED, or the advisory channel is a lie
    rows = gate.scan_sources(site)
    assert [r for r in rows if r["family"] == "other" and not r["contained"]]
    assert not gate.exec_zones((site / "n.html").read_text())


def test_unknown_root_is_usage_error(tmp_path):
    assert gate.main(["--root", str(tmp_path / "nope")]) == 2
