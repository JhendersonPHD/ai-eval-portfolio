"""Behaviour tests for scripts/check_chart_data_consistency.py.

Laws pinned:

  * GEOMETRY-TRACKS-LABEL — a bar's drawn width must be the width its own
    label implies. This is non-vacuous because the label (`data-cs-value`) and
    the `<rect width>` are separate authored strings: a hand edit to one does
    not move the other.
  * PLOTTED-EQUALS-SOURCE — a bar's plotted number must equal the leaf its
    declared JSON Pointer resolves to, in the unit the chart prints.
  * NO-SILENT-UNBACKED — a chart with no source must declare
    `data-cs-source-state="unverified"` with a reason naming where the number
    came from. Declaring nothing is a violation; declaring it is an advisory,
    so the gap stays visible instead of hiding behind a clean run.
  * NO-CIRCULAR-PROVENANCE — a source generated FROM the site pages cannot
    back a chart on those pages.
  * LIVE — the six published charts pass, and exactly one of them is backed by
    a result JSON while the other five declare themselves unverified.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
CHECKER = REPO / "scripts" / "check_chart_data_consistency.py"
TEMPLATE = REPO / "tools" / "case_study_template.py"
CASE_STUDY_DIR = REPO / "site" / "case-studies"
REAL_SOURCE = "runs/moe-kv-slo-eval/results.json"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CD = _load("check_chart_data_consistency", CHECKER)
TPL = _load("case_study_template", TEMPLATE)


def _svg(before="1,327 ms", after="123.8 ms", wb=300.0, wa=28.0,
         source=None, pointers=None, state=None, reason=None) -> str:
    """A two-bar chart with independently authored labels and widths."""
    extra = ""
    if source:
        extra += f' data-cs-source="{source}"'
    if pointers:
        extra += f' data-cs-source-pointers="{pointers}"'
    if state:
        extra += f' data-cs-source-state="{state}"'
    if reason:
        extra += f' data-cs-unverified-reason="{reason}"'
    return (
        f'<svg role="img" aria-label="t" viewBox="0 0 480 132" '
        f'data-cs-chart="before-after"{extra}>'
        f'<rect x="64" y="30" width="{wb}" height="14" data-cs-bar="before" '
        f'data-cs-value="{before}"/>'
        f'<rect x="64" y="74" width="{wa}" height="14" data-cs-bar="after" '
        f'data-cs-value="{after}"/>'
        f'</svg>'
    )


def _rules(violations):
    return {v["rule"] for v in violations}


def _page(tmp_path: Path, svg: str, name: str = "p.html") -> Path:
    p = tmp_path / name
    p.write_text(f"<html><body><main>{svg}</main></body></html>", encoding="utf-8")
    return p


def _source_json(tmp_path: Path, payload: dict) -> Path:
    """A repo-shaped tree holding one results.json."""
    runs = tmp_path / "runs" / "demo"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / "results.json").write_text(json.dumps(payload), encoding="utf-8")
    return tmp_path


# ------------------------------------------------------------- happy path

def test_backed_chart_passes(tmp_path):
    repo = _source_json(tmp_path, {"long_context": {"b": 1327.0, "a": 123.8}})
    svg = _svg(source="runs/demo/results.json",
               pointers="before=/long_context/b@ms;after=/long_context/a@ms")
    assert CD.check_svg(svg, "p.html", repo) == []


def test_unverified_declaration_is_an_advisory_not_a_violation(tmp_path):
    reason = ("Measured on a host this repository does not contain and no "
              "results.json here records the number.")
    findings = CD.check_svg(_svg(state="unverified", reason=reason), "p.html", tmp_path)
    assert _rules(findings) == {"chart_source_unverified"}
    assert findings[0]["rule"] in CD.ADVISORY_RULES


# ---------------------------------------------------------- geometry law

def test_label_edited_without_the_width_fails(tmp_path):
    """The label moves; the rect does not. This is the drift the law exists for."""
    svg = _svg(source=REAL_SOURCE, pointers="before=/x;after=/y")
    svg = svg.replace('width="300.0" height="14" data-cs-bar="before" '
                      'data-cs-value="1,327 ms"',
                      'width="300.0" height="14" data-cs-bar="before" '
                      'data-cs-value="2,654 ms"')
    repo = _source_json(tmp_path, {"x": 1327.0, "y": 123.8})
    findings = CD.check_svg(svg, "p.html", repo)
    assert "chart_geometry_mismatch" in _rules(findings)


def test_width_edited_without_the_label_fails(tmp_path):
    svg = _svg(wa=250.0, source=REAL_SOURCE, pointers="before=/x;after=/y")
    repo = _source_json(tmp_path, {"x": 1327.0, "y": 123.8})
    assert "chart_geometry_mismatch" in _rules(CD.check_svg(svg, "p.html", repo))


def test_non_numeric_width_fails(tmp_path):
    svg = _svg(wa="auto", source=REAL_SOURCE, pointers="before=/x;after=/y")
    repo = _source_json(tmp_path, {"x": 1327.0, "y": 123.8})
    assert "chart_geometry_mismatch" in _rules(CD.check_svg(svg, "p.html", repo))


def test_small_bar_keeps_the_minimum_width(tmp_path):
    """A near-zero ratio must still draw MIN_BAR_PX, not vanish."""
    repo = _source_json(tmp_path, {"x": 1e9, "y": 1.0})
    svg = _svg(before="1,000,000,000 ms", after="1 ms", wb=300.0, wa=4.0,
               source="runs/demo/results.json",
               pointers="before=/x@ms;after=/y@ms")
    assert CD.check_svg(svg, "p.html", repo) == []


# ------------------------------------------------------------- value law

def test_source_disagreement_fails(tmp_path):
    repo = _source_json(tmp_path, {"x": 1327.0, "y": 999.0})
    svg = _svg(source="runs/demo/results.json",
               pointers="before=/x@ms;after=/y@ms")
    findings = CD.check_svg(svg, "p.html", repo)
    assert "chart_value_mismatch" in _rules(findings)
    assert any("999" in v["detail"] for v in findings)


def test_source_unit_suffix_converts(tmp_path):
    """Source stores seconds; chart prints milliseconds."""
    repo = _source_json(tmp_path, {"x": 1.327, "y": 0.1238})
    svg = _svg(source="runs/demo/results.json",
               pointers="before=/x@s;after=/y@s")
    assert CD.check_svg(svg, "p.html", repo) == []


def test_gib_and_mib_are_commensurable(tmp_path):
    repo = _source_json(tmp_path, {"x": 19.8, "y": 970.0})
    svg = _svg(before="19.8 GiB", after="970 MiB", wb=300.0, wa=14.4,
               source="runs/demo/results.json", pointers="before=/x@GiB;after=/y@MiB")
    assert CD.check_svg(svg, "p.html", repo) == []


def test_incommensurable_units_fail(tmp_path):
    svg = _svg(before="19.8 GiB", after="970 ms", source=REAL_SOURCE,
               pointers="before=/x;after=/y")
    assert "chart_unit_incompatible" in _rules(CD.check_svg(svg, "p.html", tmp_path))


def test_unknown_unit_fails(tmp_path):
    svg = _svg(before="5 furlongs", after="1 furlong", source=REAL_SOURCE,
               pointers="before=/x;after=/y")
    assert "chart_unit_unknown" in _rules(CD.check_svg(svg, "p.html", tmp_path))


def test_unparseable_label_fails(tmp_path):
    svg = _svg(before="about a second", source=REAL_SOURCE,
               pointers="before=/x;after=/y")
    assert "chart_value_unparseable" in _rules(CD.check_svg(svg, "p.html", tmp_path))


def test_numeric_string_leaf_is_accepted(tmp_path):
    repo = _source_json(tmp_path, {"x": "1,327", "y": "123.8"})
    svg = _svg(source="runs/demo/results.json", pointers="before=/x@ms;after=/y@ms")
    assert CD.check_svg(svg, "p.html", repo) == []


def test_boolean_leaf_is_not_a_number(tmp_path):
    repo = _source_json(tmp_path, {"x": True, "y": 123.8})
    svg = _svg(source="runs/demo/results.json", pointers="before=/x;after=/y")
    assert "chart_pointer_not_scalar" in _rules(CD.check_svg(svg, "p.html", repo))


def test_relative_tolerance_suppresses_only_small_deltas(tmp_path, capsys):
    repo = _source_json(tmp_path, {"x": 1327.0, "y": 124.0})
    svg = _svg(source="runs/demo/results.json", pointers="before=/x@ms;after=/y@ms")
    page = _page(tmp_path, svg)
    root = ["--files", str(page), "--repo", str(repo)]
    assert CD.main(root + ["--json"]) == 1
    assert CD.main(root + ["--rel-tol", "0.01", "--json"]) == 0
    # A large delta survives even a loose tolerance.
    repo_y = tmp_path / "runs" / "demo" / "results.json"
    repo_y.write_text(json.dumps({"x": 1327.0, "y": 5000.0}), encoding="utf-8")
    assert CD.main(root + ["--rel-tol", "0.5", "--json"]) == 1


# ------------------------------------------- declared display rounding law

def _rounded_svg(before: float, after: float, rounds: str | None = None) -> str:
    """A percentage chart whose labels round a 4-decimal source.

    Widths are the geometry the labels imply, so these cases exercise the value
    law alone instead of also tripping the geometry law.
    """
    top = max(before, after)
    wb = max(4.0, round(300.0 * before / top, 1))
    wa = max(4.0, round(300.0 * after / top, 1))
    extra = f' data-cs-source-round="{rounds}"' if rounds else ""
    return (
        f'<svg role="img" aria-label="t" viewBox="0 0 480 132" '
        f'data-cs-chart="before-after" data-cs-source="runs/demo/results.json" '
        f'data-cs-source-pointers="before=/c/0/mean@%;after=/c/1/mean@%"{extra}>'
        f'<rect x="64" y="30" width="{wb}" height="14" data-cs-bar="before" '
        f'data-cs-value="{before}%"/>'
        f'<rect x="64" y="74" width="{wa}" height="14" data-cs-bar="after" '
        f'data-cs-value="{after}%"/>'
        f'</svg>'
    )


_ROUNDED_REPO = {"c": [{"mean": 58.3333}, {"mean": 98.9941}]}


def test_a_label_may_round_its_source_only_when_it_declares_the_places(tmp_path):
    repo = _source_json(tmp_path, _ROUNDED_REPO)
    svg = _rounded_svg(58.3, 99.0, "before=1;after=1")
    assert CD.check_svg(svg, "p.html", repo) == []


def test_an_undeclared_round_still_demands_an_exact_match(tmp_path):
    repo = _source_json(tmp_path, _ROUNDED_REPO)
    svg = _rounded_svg(58.3, 99.0)
    assert _rules(CD.check_svg(svg, "p.html", repo)) == {"chart_value_mismatch"}


def test_declared_rounding_does_not_license_a_wrong_digit(tmp_path):
    repo = _source_json(tmp_path, _ROUNDED_REPO)
    svg = _rounded_svg(58.4, 99.0, "before=1;after=1")
    assert "chart_value_mismatch" in _rules(CD.check_svg(svg, "p.html", repo))


def test_declaring_more_places_than_the_label_prints_does_not_widen_it(tmp_path):
    repo = _source_json(tmp_path, _ROUNDED_REPO)
    svg = _rounded_svg(58.3, 99.0, "before=3;after=3")
    assert "chart_value_mismatch" in _rules(CD.check_svg(svg, "p.html", repo))


def test_a_zero_place_round_allows_only_whole_units(tmp_path):
    repo = _source_json(tmp_path, _ROUNDED_REPO)
    assert CD.check_svg(_rounded_svg(58, 99, "before=0;after=0"),
                        "p.html", repo) == []
    assert "chart_value_mismatch" in _rules(
        CD.check_svg(_rounded_svg(59, 99, "before=0;after=0"), "p.html", repo))


# ------------------------------------------------------- unbacked honesty

def test_chart_with_no_source_and_no_state_fails(tmp_path):
    assert _rules(CD.check_svg(_svg(), "p.html", tmp_path)) == {"chart_source_missing"}


def test_unverified_without_a_reason_fails(tmp_path):
    assert "chart_unverified_reason_missing" in _rules(
        CD.check_svg(_svg(state="unverified"), "p.html", tmp_path))


def test_unverified_with_a_thin_reason_fails(tmp_path):
    assert "chart_unverified_reason_missing" in _rules(
        CD.check_svg(_svg(state="unverified", reason="trust me"), "p.html", tmp_path))


def test_source_and_unverified_state_together_fail(tmp_path):
    repo = _source_json(tmp_path, {"x": 1327.0, "y": 123.8})
    svg = _svg(source="runs/demo/results.json", pointers="before=/x@ms;after=/y@ms",
               state="unverified", reason="a reason long enough to pass the floor")
    assert "chart_source_state_conflict" in _rules(CD.check_svg(svg, "p.html", repo))


def test_missing_source_file_fails(tmp_path):
    svg = _svg(source="runs/absent/results.json", pointers="before=/x;after=/y")
    assert "chart_source_not_found" in _rules(CD.check_svg(svg, "p.html", tmp_path))


def test_unreadable_source_fails(tmp_path):
    runs = tmp_path / "runs" / "demo"
    runs.mkdir(parents=True)
    (runs / "results.json").write_text("{not json", encoding="utf-8")
    svg = _svg(source="runs/demo/results.json", pointers="before=/x;after=/y")
    assert "chart_source_unreadable" in _rules(CD.check_svg(svg, "p.html", tmp_path))


def test_pointers_are_required_for_every_bar(tmp_path):
    repo = _source_json(tmp_path, {"x": 1327.0, "y": 123.8})
    svg = _svg(source="runs/demo/results.json", pointers="before=/x@ms")
    assert "chart_source_pointers_missing" in _rules(CD.check_svg(svg, "p.html", repo))


def test_unresolvable_pointer_fails(tmp_path):
    repo = _source_json(tmp_path, {"x": 1327.0})
    svg = _svg(source="runs/demo/results.json", pointers="before=/x@ms;after=/nope@ms")
    assert "chart_pointer_unresolvable" in _rules(CD.check_svg(svg, "p.html", repo))


# ------------------------------------------------------ no circular source

@pytest.mark.parametrize("source", [
    "runs/case-study-index/case_study_index.json",
    "notes/video-storyboards-30s.json",
])
def test_source_derived_from_the_pages_is_rejected(tmp_path, source):
    repo = _source_json(tmp_path, {"x": 1327.0, "y": 123.8})
    svg = _svg(source=source, pointers="before=/x@ms;after=/y@ms")
    assert "chart_source_circular" in _rules(CD.check_svg(svg, "p.html", repo))


# ------------------------------------------------------------ structure law

def test_chart_with_no_bars_fails(tmp_path):
    svg = ('<svg data-cs-chart="before-after"><rect x="1" y="1" width="2" '
           'height="2"/></svg>')
    assert _rules(CD.check_svg(svg, "p.html", tmp_path)) == {"chart_bars_missing"}


def test_duplicate_bar_names_fail(tmp_path):
    svg = _svg(source=REAL_SOURCE, pointers="before=/x;after=/y").replace(
        'data-cs-bar="after"', 'data-cs-bar="before"')
    assert "chart_bar_duplicate" in _rules(CD.check_svg(svg, "p.html", tmp_path))


def test_unescaped_entities_in_labels_parse(tmp_path):
    repo = _source_json(tmp_path, {"x": 3072.0, "y": 196608.0})
    svg = _svg(before="3,072 tok", after="196,608 tok", wb=4.7, wa=300.0,
               source="runs/demo/results.json", pointers="before=/x@tok;after=/y@tok")
    assert CD.check_svg(svg, "p.html", repo) == []


def test_pointer_escapes_resolve(tmp_path):
    repo = _source_json(tmp_path, {"a/b": {"c~d": 1327.0}, "y": 123.8})
    svg = _svg(source="runs/demo/results.json",
               pointers="before=/a~1b/c~0d@ms;after=/y@ms")
    assert CD.check_svg(svg, "p.html", repo) == []


# ------------------------------------------------------------------ live law

def test_every_published_chart_has_no_violations():
    pages = sorted(CASE_STUDY_DIR.glob("*.html"))
    assert pages
    for page in pages:
        findings = CD.check_page(page)
        violations = [v for v in findings if v["rule"] not in CD.ADVISORY_RULES]
        assert violations == [], f"{page.name}: {violations}"


def test_exactly_one_published_chart_is_backed():
    backed = unverified = 0
    for page in sorted(CASE_STUDY_DIR.glob("*.html")):
        html = page.read_text(encoding="utf-8")
        for svg in CD.CHART_RE.findall(html):
            if 'data-cs-source="' in svg:
                backed += 1
            elif 'data-cs-source-state="unverified"' in svg:
                unverified += 1
    assert backed == 1, f"{backed} charts declare a source"
    assert unverified == 5, f"{unverified} charts declare themselves unverified"


def test_the_backed_chart_points_at_a_real_leaf():
    page = CASE_STUDY_DIR / "qwen4-3toad-mtp-cache-agent914.html"
    svg = CD.CHART_RE.findall(page.read_text(encoding="utf-8"))[0]
    doc = json.loads((REPO / REAL_SOURCE).read_text(encoding="utf-8"))
    for name, (pointer, unit) in CD._pointers(svg).items():
        leaf = CD.resolve_pointer(doc, pointer)
        assert unit == "ms"
        assert CD._scalar(leaf) is not None, name


def test_every_unverified_chart_names_its_provenance():
    for page in sorted(CASE_STUDY_DIR.glob("*.html")):
        html = page.read_text(encoding="utf-8")
        for svg in CD.CHART_RE.findall(html):
            if 'data-cs-source-state="unverified"' not in svg:
                continue
            reason = CD._attrs(svg).get("data-cs-unverified-reason", "")
            assert len(reason) >= CD.MIN_REASON_CHARS, page.name


def test_template_declares_provenance_for_every_study():
    for slug, spec in TPL.STUDIES.items():
        source = spec.get("source")
        assert source, slug
        assert bool(source.get("path")) ^ bool(source.get("unverified_reason")), slug


def test_coverage_gap_is_reported():
    cov = CD.census()
    assert cov["declared_charts"] == 7
    assert cov["inline_svgs"] > cov["declared_charts"]
    assert cov["undeclared_svgs"] == cov["inline_svgs"] - cov["declared_charts"]


# ------------------------------------------------------------------- CLI law

def test_cli_exit_codes_and_json(tmp_path, capsys):
    assert CD.main(["--list-rules"]) == 0
    out = capsys.readouterr().out
    for rule in CD.RULES:
        assert rule in out

    assert CD.main(["--files", str(tmp_path / "nope.html")]) == 2
    assert "usage error" in capsys.readouterr().err
    assert CD.main(["--root", str(tmp_path / "nodir")]) == 2
    capsys.readouterr()

    bad = _page(tmp_path, _svg())
    assert CD.main(["--files", str(bad)]) == 1
    assert "chart_source_missing" in capsys.readouterr().out

    good = _page(tmp_path, _svg(
        state="unverified",
        reason="measured on a host this repository does not contain, no json here"))
    assert CD.main(["--files", str(good), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["violations"] == []
    assert len(payload["advisories"]) == 1
    assert payload["coverage"]["declared_charts"] == 7
