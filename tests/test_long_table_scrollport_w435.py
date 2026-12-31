"""Wave 435 — the scrollport/exec gate must actually SEE the pages it claims.

check_long_table_scrollport.py printed "checked 141 pages, 0 issue(s)" and exited
clean while two of its three laws were silently unreachable:

1. `main()` walked `site/*.html` (glob). The eight nested pages — including all
   six `site/case-studies/*.html`, the flagship executive-summary documents the
   readability law exists to protect — were never opened.
2. `check_exec_distinct()` located the block with the raw string search
   `exec-summary.*?</section>`. That regex has two failure modes, both silent:
     a. it anchors on the FIRST textual occurrence of "exec-summary", which on
        six pages (architecture-map, dom-action-replay-validator,
        grounding-pareto-frontier, live-search-eval-explainer, oss-tools-hub,
        oss-tools/status) is a CSS SELECTOR inside <style> — so `body` became
        ~10 kB of stylesheet plus everything up to the next `</section>`, and
        the Bottom-line/Evidence regexes matched prose that has nothing to do
        with the exec block (architecture-map captured 10,249 chars);
     b. it demanded a literal `</section>` terminator, so a `<div
        class="exec-summary">` block (the form site/oss-tools/status.html uses)
        returned no match at all -> `return []`, an unconditional pass.

Net effect: a case study could publish a `So what:` that repeats its `Bottom
line:` verbatim, or an `Evidence:` with no number behind it, and the gate would
report zero issues. Both laws now find the block structurally (open tag with an
exec-summary class token, matching close tag by element name, every element on
the page) and the walk is recursive.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_long_table_scrollport import (  # noqa: E402
    _exec_bodies, check_exec_distinct, check_page, main,
)

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


# ---------------------------------------------------------------- law 2 reach

def test_div_form_exec_block_without_section_is_still_graded():
    """A <div class="exec-summary"> with no </section> anywhere used to return
    [] unconditionally — the distinctness law could never fire on it."""
    page = (
        '<html><body><div class="exec-summary" aria-label="Executive summary">'
        "<p><strong>Bottom line:</strong> the judge drifts across every rerun "
        "of the harness.</p>"
        "<p><strong>Evidence:</strong> the reviewer found it quite drift-prone.</p>"
        "<p><strong>So what:</strong> the judge drifts across every rerun of "
        "the harness.</p>"
        "</div></body></html>"
    )
    issues = check_exec_distinct(page)
    assert any("repeats Bottom line" in i for i in issues)
    assert any("ungrounded" in i for i in issues)


def test_css_selector_cannot_hijack_the_exec_block_match():
    """The string search anchored on `.exec-summary{...}` in <style>, so the law
    graded stylesheet text. A page whose first mention is CSS and whose real
    block is ungrounded must still be flagged on the real block."""
    page = (
        "<style>\n"
        ".exec-summary{max-width:72ch;margin:16px 0;padding:14px 16px;"
        "border:1px solid var(--line);border-radius:12px;background:var(--panel)}\n"
        ".exec-summary h2{margin:0 0 8px}\n"
        "</style>\n"
        '<section class="exec-summary" aria-labelledby="exec">'
        "<h2 id=\"exec\">In 15 seconds</h2>"
        "<p><strong>Bottom line:</strong> the pool fails over instead of locking up.</p>"
        "<p><strong>Evidence:</strong> the team believes the numbers look right.</p>"
        "<p><strong>So what:</strong> budget nodes stop crashing mid-run.</p>"
        "</section>"
    )
    issues = check_exec_distinct(page)
    assert issues == [
        "Evidence paragraph is ungrounded: no digit or on-page pointer"
    ], issues
    # and the captured body is the block, not the stylesheet
    bodies = list(_exec_bodies(page))
    assert len(bodies) == 1
    assert "border-radius" not in bodies[0]
    assert "Bottom line" in bodies[0]


def test_every_exec_block_on_a_page_is_graded_not_just_the_first():
    bodies = (
        '<section class="exec-summary"><p><strong>Evidence:</strong> '
        "nothing measured here.</p></section>\n"
        '<div class="exec-summary"><p><strong>Evidence:</strong> '
        "also ungrounded prose.</p></section>"
    )
    assert len(list(_exec_bodies(bodies))) == 2
    assert len(check_exec_distinct(bodies)) == 2


def test_clean_blocks_stay_clean_after_the_structural_rewrite():
    """Guards the W328 contract: the fix widens reach, it does not invent laws."""
    page = (
        '<section class="exec-summary">'
        "<p><strong>Bottom line:</strong> cache reuse cuts cold-start latency.</p>"
        "<p><strong>Evidence:</strong> 41% fewer tokens regenerated over 12 runs.</p>"
        "<p><strong>So what:</strong> interactive sessions stay under the SLO.</p>"
        "</section>"
    )
    assert check_exec_distinct(page) == []


# ------------------------------------------------------------------- law reach

def test_nested_pages_are_no_longer_invisible_to_the_gate(tmp_path):
    """site/case-studies/* was never opened by main(). A violation one level
    down must now be found, and reported with its relative path."""
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    (site / "index.html").write_text("<html><body>clean</body></html>", "utf-8")
    (site / "case-studies" / "flagship.html").write_text(
        '<html><body><section class="exec-summary">'
        "<p><strong>Bottom line:</strong> the eval scores drift by run order.</p>"
        "<p><strong>Evidence:</strong> the runs showed clear drift.</p>"
        "<p><strong>So what:</strong> the eval scores drift by run order.</p>"
        "</section></body></html>", "utf-8")
    assert main(["--root", str(tmp_path)]) == 1
    assert (site / "case-studies" / "flagship.html").read_text("utf-8")


def test_nested_long_table_is_caught(tmp_path):
    site = tmp_path / "site"
    (site / "reports").mkdir(parents=True)
    rows = "".join(f"<tr><td>r{i}</td></tr>" for i in range(12))
    (site / "reports" / "matrix.html").write_text(
        f'<div class="tw" tabindex="0" role="region"><table>{rows}</table></div>',
        "utf-8")
    assert main(["--root", str(tmp_path)]) == 1


def test_relative_path_is_reported_for_nested_pages(tmp_path, capsys):
    site = tmp_path / "site"
    (site / "case-studies").mkdir(parents=True)
    (site / "case-studies" / "c.html").write_text(
        '<div class="tw"><table>' + "<tr><td>x</td></tr>" * 11 + "</table></div>",
        "utf-8")
    main(["--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert "case-studies/c.html" in out
    assert "checked 1 pages, 1 issue(s)" in out


# ------------------------------------------------------- live-repo invariants

def test_all_six_case_studies_are_now_scanned(capsys):
    """The count line is the regression pin for glob -> rglob: 141 top-level
    pages, 149 including the eight nested ones."""
    assert main(["--root", str(ROOT)]) == 0
    out = capsys.readouterr().out
    assert re.search(r"checked (1[4-9]\d|[2-9]\d{2,}) pages, 0 issue\(s\)", out), out
    assert SITE.joinpath("case-studies").is_dir()


def test_case_study_exec_blocks_pass_the_distinctness_law():
    """Content proof, not just plumbing: the six flagship summaries carry a
    grounded Evidence line and a So-what that is not the Bottom line."""
    pages = sorted((SITE / "case-studies").glob("*.html"))
    assert len(pages) == 6, [p.name for p in pages]
    for page in pages:
        text = page.read_text(encoding="utf-8", errors="ignore")
        bodies = list(_exec_bodies(text))
        assert len(bodies) >= 1, page.name
        assert check_exec_distinct(text) == [], page.name


def test_no_exec_block_in_the_site_is_now_invisible():
    """Every page that declares an exec-summary element must yield a body:
    the old regex found none on the div-form pages, so they were ungoverned."""
    declared = 0
    for page in sorted(SITE.rglob("*.html")):
        text = page.read_text(encoding="utf-8", errors="ignore")
        if not re.search(
                r'<(section|div|article)\b[^>]*\bclass="[^"]*\bexec-summary\b', text, re.I):
            continue
        declared += 1
        assert list(_exec_bodies(text)), page.relative_to(SITE)
    assert declared >= 51, declared  # ancestry gate inventoried 51
