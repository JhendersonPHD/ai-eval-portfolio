"""Behaviour tests for scripts/check_case_study_sections.py and
tools/case_study_template.py.

Convention per test_check_json_precision.py: root-level test file, importlib
unique-spec, tmp_path fixtures, no live-census pin.

Laws pinned:
  * MANDATORY-SECTION law — a page with no evidence block, or missing any of
    method / results / limitations / reproduce, fails.
  * HOLLOW-SECTION law — a present-but-empty section fails: thin method prose,
    unordered method steps, a limitations list with no items or a too-short
    item, a results section with no chart, a blank reproduce command.
  * TRACEABILITY law — a chart `data-cs-value` that the page's own text never
    states fails, so the chart can never quietly disagree with the prose.
  * SCOPE-HONESTY law — a reproduce section must declare a known scope, and an
    `artifact-only` scope must carry the disclosure sentence; a command naming
    a repo path that is not on disk fails.
  * LANDMARK law — the block must sit inside `<main>`.
  * TEMPLATE law — rendering is deterministic, the chart stays under the
    inline-SVG byte budget scripts/check_html_media.py enforces, and injection
    is idempotent (re-injecting an injected page is a no-op).
  * LIVE law — every published case-study page passes the validator, and the
    registry covers every published page (no silent gaps).
"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
VALIDATOR = REPO / "scripts" / "check_case_study_sections.py"
TEMPLATE = REPO / "tools" / "case_study_template.py"
CASE_STUDY_DIR = REPO / "site" / "case-studies"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CS = _load("check_case_study_sections", VALIDATOR)
TPL = _load("case_study_template", TEMPLATE)

SLUG = "unified-kv-vulkan-inference-recovery"

PAGE_SHELL = """<!DOCTYPE html>
<html lang="en"><head><title>t</title></head>
<body>
<main id="main">
<article><h1>Study</h1>
<p>Headline: usable context went from 3,072 tok per slot to a 196,608 tok shared pool.</p>
</article>
{body}
</main>
<footer>x</footer>
</body></html>
"""


def _page(tmp_path: Path, body: str, name: str = "p.html") -> Path:
    p = tmp_path / name
    p.write_text(PAGE_SHELL.format(body=body), encoding="utf-8")
    return p


def _good_body() -> str:
    """A block whose chart values are traceable to PAGE_SHELL's prose."""
    spec = dict(TPL.STUDIES[SLUG])
    return TPL.render_block(SLUG, spec)


def _rules(violations: list[dict]) -> set[str]:
    return {v["rule"] for v in violations}


# --------------------------------------------------------------- happy path

def test_rendered_block_passes(tmp_path):
    assert CS.check_page(_page(tmp_path, _good_body())) == []


def test_every_registered_study_renders_a_passing_block(tmp_path):
    for slug in TPL.STUDIES:
        body = TPL.render_block(slug)
        shell = PAGE_SHELL.replace(
            "usable context went from 3,072 tok per slot to a 196,608 tok shared pool.",
            " ".join(f"{s['before']['label']} and {s['after']['label']}"
                     for s in [TPL.STUDIES[slug]]))
        p = tmp_path / f"{slug}.html"
        p.write_text(shell.format(body=body), encoding="utf-8")
        assert CS.check_page(p) == [], slug


# ------------------------------------------------------- mandatory-section law

def test_page_without_a_block_fails(tmp_path):
    p = _page(tmp_path, "")
    assert _rules(CS.check_page(p)) == {"block_missing"}


def test_missing_page_is_reported_not_raised(tmp_path):
    assert _rules(CS.check_page(tmp_path / "absent.html")) == {"block_missing"}


@pytest.mark.parametrize("section", ["method", "results", "limitations", "reproduce"])
def test_each_missing_section_fails(tmp_path, section):
    body = re.sub(rf'<section data-cs-section="{section}".*?</section>',
                  "", _good_body(), flags=re.S)
    assert body != _good_body(), "fixture must actually drop the section"
    assert _rules(CS.check_page(_page(tmp_path, body))) == {"section_missing"}


def test_duplicated_block_fails(tmp_path):
    body = _good_body() + "\n" + _good_body()
    assert "block_duplicated" in _rules(CS.check_page(_page(tmp_path, body)))


def test_unterminated_block_fails(tmp_path):
    body = _good_body().replace(CS.END, "")
    assert "block_unterminated" in _rules(CS.check_page(_page(tmp_path, body)))


def test_block_outside_main_fails(tmp_path):
    page = tmp_path / "outside.html"
    page.write_text(
        '<html><body><main id="main"><p>3,072 tok and 196,608 tok</p></main>'
        + _good_body() + "</body></html>", encoding="utf-8")
    assert "block_outside_main" in _rules(CS.check_page(page))


# ---------------------------------------------------------- hollow-section law

def test_empty_section_fails(tmp_path):
    body = re.sub(r'(<section data-cs-section="method"[^>]*>).*?(</section>)',
                  r"\1\2", _good_body(), flags=re.S)
    rules = _rules(CS.check_page(_page(tmp_path, body)))
    assert "section_empty" in rules, \
        "a section with no content must be reported empty, not merely thin"


def test_thin_method_fails(tmp_path):
    body = re.sub(r'(<section data-cs-section="method"[^>]*>).*?(</section>)',
                  r'\1<h2>Method</h2><ol><li>we looked.</li></ol>\2',
                  _good_body(), flags=re.S)
    assert "method_too_thin" in _rules(CS.check_page(_page(tmp_path, body)))


def test_unordered_method_fails(tmp_path):
    body = _good_body().replace("<ol>", "<ul>", 1).replace("</ol>", "</ul>", 1)
    assert "method_not_ordered" in _rules(CS.check_page(_page(tmp_path, body)))


def test_results_without_a_chart_fails(tmp_path):
    body = re.sub(r'(<section data-cs-section="results"[^>]*>).*?(</section>)',
                  r"\1<h2>Results</h2><p>3,072 tok and 196,608 tok.</p>\2",
                  _good_body(), flags=re.S)
    assert "results_chart_missing" in _rules(CS.check_page(_page(tmp_path, body)))


def test_limitations_with_no_items_fails(tmp_path):
    body = re.sub(r'(<section data-cs-section="limitations"[^>]*>).*?(</section>)',
                  r"\1<h2>Limitations</h2><p>See above.</p>\2",
                  _good_body(), flags=re.S)
    assert "limitations_too_few" in _rules(CS.check_page(_page(tmp_path, body)))


def test_too_short_limitation_item_fails(tmp_path):
    body = re.sub(r'<section data-cs-section="limitations".*?</section>',
                  '<section data-cs-section="limitations"><h2>Limitations</h2>'
                  "<ul><li>small.</li></ul></section>",
                  _good_body(), flags=re.S)
    assert "limitations_item_too_thin" in _rules(CS.check_page(_page(tmp_path, body)))


def test_missing_and_empty_reproduce_command_fail(tmp_path):
    body = re.sub(r'<section data-cs-section="reproduce".*?</section>',
                  '<section data-cs-section="reproduce" data-cs-repro-scope="full">'
                  "<h2>Reproduce</h2><p>cannot be re-derived here</p></section>",
                  _good_body(), flags=re.S)
    assert "reproduce_command_missing" in _rules(CS.check_page(_page(tmp_path, body)))

    blank = _good_body().replace(
        re.search(r"<code[^>]*>(.*?)</code>", _good_body(), re.S).group(1), "  ")
    assert "reproduce_command_empty" in _rules(CS.check_page(_page(tmp_path, blank)))


# ------------------------------------------------------------- traceability law

def test_chart_value_absent_from_the_page_text_fails(tmp_path):
    body = _good_body().replace('data-cs-value="196,608 tok"',
                                'data-cs-value="999,999 tok"')
    assert "results_value_untraceable" in _rules(CS.check_page(_page(tmp_path, body)))


def test_chart_value_present_only_inside_the_block_does_not_count(tmp_path):
    """The value must appear in the page's own prose, not only in the chart."""
    shell = PAGE_SHELL.replace(
        "usable context went from 3,072 tok per slot to a 196,608 tok shared pool.",
        "no numbers here")
    p = tmp_path / "untraceable.html"
    p.write_text(shell.format(body=_good_body()), encoding="utf-8")
    assert "results_value_untraceable" in _rules(CS.check_page(p))


# ----------------------------------------------------------- scope-honesty law

def test_scope_declaration_is_required_and_must_be_known(tmp_path):
    body = _good_body().replace(' data-cs-repro-scope="artifact-only"', "")
    assert "reproduce_scope_missing" in _rules(CS.check_page(_page(tmp_path, body)))
    body = _good_body().replace('data-cs-repro-scope="artifact-only"',
                                'data-cs-repro-scope="sort-of"')
    assert "reproduce_scope_unknown" in _rules(CS.check_page(_page(tmp_path, body)))


def test_artifact_only_scope_must_disclose(tmp_path):
    body = _good_body().replace("cannot be re-derived here", "everything is fine")
    assert "reproduce_scope_undisclosed" in _rules(CS.check_page(_page(tmp_path, body)))


def test_full_scope_needs_no_disclosure(tmp_path):
    body = _good_body().replace('data-cs-repro-scope="artifact-only"',
                                'data-cs-repro-scope="full"')
    body = body.replace("cannot be re-derived here", "everything re-runs in-tree")
    assert CS.check_page(_page(tmp_path, body)) == []


def test_command_naming_a_missing_repo_path_fails(tmp_path):
    body = _good_body().replace("scripts/check_case_study_sections.py",
                                "scripts/does_not_exist.py")
    assert "reproduce_path_missing" in _rules(CS.check_page(_page(tmp_path, body)))


# --------------------------------------------------------------- template law

def test_render_is_deterministic():
    assert TPL.render_block(SLUG) == TPL.render_block(SLUG)


def test_chart_stays_under_the_inline_svg_budget():
    for slug, spec in TPL.STUDIES.items():
        svg = TPL.render_chart(spec["metric"], spec["before"], spec["after"])
        assert len(svg.encode()) < TPL.MAX_INLINE_SVG_BYTES, slug


def test_inject_is_idempotent_and_keeps_the_block_inside_main():
    page = PAGE_SHELL.format(body="")
    once = TPL.inject(page, SLUG)
    twice = TPL.inject(once, SLUG)
    assert once == twice
    assert once.count(TPL.START) == 1
    assert once.index(TPL.START) < once.index("</main>")


def test_inject_replaces_a_stale_block():
    stale = PAGE_SHELL.format(body=TPL.START + "\n<p>old</p>\n" + TPL.END)
    out = TPL.inject(stale, SLUG)
    assert "old" not in out
    assert out.count(TPL.START) == 1


def test_inject_without_a_main_landmark_raises():
    with pytest.raises(ValueError):
        TPL.inject("<html><body><p>no landmark</p></body></html>", SLUG)


# ------------------------------------------------------------------ live law

def test_every_published_case_study_passes():
    pages = sorted(CASE_STUDY_DIR.glob("*.html"))
    assert pages, "no published case-study pages found"
    for page in pages:
        assert CS.check_page(page) == [], f"{page.name}: {CS.check_page(page)}"


def test_registry_covers_every_published_case_study():
    """Every page that ships an evidence block is in the registry.

    The law is about the block, not the directory: a study published at
    ``site/<slug>.html`` (CS 29/36/37 style) carries the same block and must be
    registered too, or its chart/method/limitations would be un-owned.
    """
    published = {
        p.stem
        for p in sorted((REPO / "site").rglob("*.html"))
        if TPL.START in p.read_text(encoding="utf-8")
    }
    assert published, "no published pages carry an evidence block"
    assert published == set(TPL.STUDIES), \
        f"registry/published mismatch: {published ^ set(TPL.STUDIES)}"


def test_live_block_declares_its_scope_and_command(tmp_path):
    page = CASE_STUDY_DIR / f"{SLUG}.html"
    html = page.read_text(encoding="utf-8")
    assert 'data-cs-repro-scope="artifact-only"' in html
    assert "scripts/check_case_study_sections.py" in html
    assert CS.DISCLOSURE in html


# ------------------------------------------------------------------- CLI law

def test_cli_exit_codes(tmp_path, capsys):
    assert CS.main(["--files", str(CASE_STUDY_DIR / f"{SLUG}.html")]) == 0
    capsys.readouterr()
    bad = _page(tmp_path, "")
    assert CS.main(["--files", str(bad)]) == 1
    assert "block_missing" in capsys.readouterr().out
    assert CS.main(["--files", str(tmp_path / "nope.html")]) == 2
    assert "usage error" in capsys.readouterr().err
    assert CS.main(["--dir", str(tmp_path / "nodir")]) == 2
    capsys.readouterr()
    assert CS.main(["--list-rules"]) == 0
    out = capsys.readouterr().out
    for rule in CS.RULES:
        assert rule in out
