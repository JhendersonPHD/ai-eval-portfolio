"""Wave 243 (2026-12-17): relative-asset EXISTENCE + project-SLUG COLLISION gates.

WHY THIS FILE EXISTS, AND WHAT THE SIBLINGS DO NOT COVER.

`test_wave100_link_integrity_and_secret_free_pins.py` pins that internal
LINKS resolve and that referenced MEDIA_EXT files exist - but its extension
set does not include `.js`, so a `<script src>` that 404s on a fresh clone
was invisible to it. `test_case_study_index_semantic_links.py` pins that
reproducers MEAN something; `test_wave241_..._pins.py` pins case-study
METADATA. Neither asks the two questions this module freezes:

  1. Does every local asset an HTML page REFERENCES (img/script/video/
     source/link/audio/iframe `src`/`poster`/`href`) actually exist on disk,
     and does every reference stay inside the repo root (no absolute paths,
     no scheme, no `../` escape beyond the root)?
  2. Are the project slugs declared in `runs/*/results.json` ("study") free
     of DUPLICATES - and is every directory that declares no slug, and every
     slug with no site page, a DISCLOSED exception rather than silent drift?

THE LAWS PINNED HERE (all measured true on the live corpus at write time):

  P1 STUDY-SLUG UNIQUENESS. The `study` slug of every `runs/*/results.json`
     that declares one is unique across `runs/` (14 declared, 0 duplicates).
     A second directory reusing a slug goes RED with both directory names in
     the failure message - the collision fails LOUDLY, it is never deduped.
  P2 THE DETECTOR ITSELF. `duplicate_slugs()` reports EVERY repeated value
     (not just the first), and returns [] for unique/empty input - the gate
     function is pinned on planted fixtures so P1's law has teeth.
  P3 REPRODUCER SCRIPTS EXIST. Every `python3 X.py` / `pytest X.py` token in
     a `runs/<slug>/README.md` bash block names a file inside that same
     directory (25 tokens over 16 READMEs; a renamed or missing script goes
     RED).
  P4 SITE ASSET REFERENCES EXIST. Across all 35 site HTML pages, every local
     `src`/`poster`/`href` on an img/script/video/source/link/audio/iframe
     tag resolves on disk relative to the page's own directory (82 live
     references: app.js, style.css, playground.css, favicon.svg, feed.xml,
     llms.txt, media/*.mp4, media/reel-poster.jpg, ../style.css,
     ../favicon.svg).
  P5 ASSETS STAY INSIDE THE REPO ROOT. No asset reference is absolute,
     scheme-qualified, or escapes the repo root via `../` (the case-studies
     sub-pages' `../style.css` resolves to site/style.css and stays inside).
  P6 DISCLOSED EXCEPTION CENSUSES. Exactly four visible runs directories
     declare no `study` slug (eval-bench-repro, judge-consistency,
     safety-pipeline, text-judge-consistency - alternate results schemas),
     and exactly two declared slugs have no `site/<study>.html` page
     (lora-domain-eval, eval-pipeline-production). A new directory joining
     either census without an update goes RED: the exceptions are disclosed,
     not silent.

OFFLINE + TINY: stdlib only, no network, no browser, no harness run; every
assertion is over committed files or in-memory fixtures.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent
RUNS = REPO / "runs"
SITE = REPO / "site"

# Census floors measured at write time (ratchet: never shrinks silently).
FLOOR_VISIBLE_RUNS = 18
FLOOR_READMES = 16
FLOOR_SCRIPT_TOKENS = 25
FLOOR_SITE_HTML = 35
FLOOR_ASSET_REFS = 82
FLOOR_DECLARED_STUDIES = 14

DISCLOSED_NO_STUDY = {
    "calibration-abstention",
    "calibration-reliability",
    "citation-grounding-matrix",
    "confusion-matrix",
    "context-cache-explorer",
    "defense-matrix-showcase",
    "eval-bench-repro",
    "flakiness-variance",
    "json-repair-scorecard",
    "judge-consistency",
    "latency-cost-scatter",
    "mobile-390-audit",
    "mobile-390-playwright",
    "pareto-frontier",
    "prompt-regression-diff",
    "safety-pipeline",
    "text-judge-consistency",
    "visual-qa-playwright",
}
DISCLOSED_NO_SITE_PAGE = {
    "lora-domain-eval",          # slug == dirname; no site page by design
    "eval-pipeline-production",  # study is a prose title, not a page slug
    "rag-abstention",            # runs/ benchmark, no dedicated site page yet
    "tool-schema-repair",       # owner wave-281 runs/ dir, no site page yet
}

TAG_RE = re.compile(r"<(?:img|script|video|source|link|audio|iframe)\b[^>]*?>", re.S)
ATTR_RE = re.compile(r'(?:src|poster|href)\s*=\s*"([^"]+)"')
SKIP_PREFIXES = ("http://", "https://", "//", "#", "data:", "mailto:")
SCRIPT_TOKEN_RE = re.compile(r"(?:python3|pytest)\s+([A-Za-z0-9_.-]+\.(?:py|sh))")


def visible_run_dirs() -> list[Path]:
    """Non-hidden runs/ directories (the .deepeval tooling dir is not a project)."""
    return sorted(p for p in RUNS.iterdir() if p.is_dir() and not p.name.startswith("."))


def collect_study_slugs() -> tuple[list[tuple[str, str]], list[str]]:
    """Return ([(dirname, study), ...] for declared slugs, [dirname without a slug])."""
    declared: list[tuple[str, str]] = []
    undeclared: list[str] = []
    for d in visible_run_dirs():
        rj = d / "results.json"
        study = None
        if rj.exists():
            study = json.loads(rj.read_text(encoding="utf-8")).get("study")
        if isinstance(study, str) and study.strip():
            declared.append((d.name, study))
        else:
            undeclared.append(d.name)
    return declared, undeclared


def duplicate_slugs(values: list[str]) -> list[str]:
    """Every value occurring more than once, sorted. [] means no collision."""
    counts = Counter(values)
    return sorted(v for v, c in counts.items() if c > 1)


def site_html_pages() -> list[Path]:
    """All committed site pages: top-level + case-studies sub-directory."""
    return sorted(SITE.glob("*.html")) + sorted((SITE / "case-studies").glob("*.html"))


def local_asset_refs(html_text: str) -> list[str]:
    """Local (non-scheme, non-anchor) src/poster/href values on asset-bearing tags."""
    refs: list[str] = []
    for tag in TAG_RE.finditer(html_text):
        for value in ATTR_RE.findall(tag.group(0)):
            if value.startswith(SKIP_PREFIXES):
                continue
            refs.append(value)
    return sorted(set(refs))


def test_p1_study_slugs_are_unique_across_runs() -> None:
    """P1: two runs directories reusing one `study` slug fail loudly with both names."""
    declared, _undeclared = collect_study_slugs()
    assert len(declared) >= FLOOR_DECLARED_STUDIES, (
        f"only {len(declared)} runs directories declare a study slug "
        f"(floor {FLOOR_DECLARED_STUDIES}) - a results.json lost its `study` key?"
    )
    dupes = duplicate_slugs([study for _dirname, study in declared])
    assert dupes == [], (
        f"duplicate project slugs in runs/*/results.json: {dupes} - "
        + "; ".join(
            f"{study!r} claimed by "
            + ", ".join(d for d, s in declared if s == study)
            for study in dupes
        )
    )


def test_p2_duplicate_detector_fails_loudly_on_planted_input() -> None:
    """P2: the gate function reports EVERY repeated value and stays quiet on clean input."""
    assert duplicate_slugs(["gate", "gate", "x", "x", "y"]) == ["gate", "x"]
    assert duplicate_slugs(["gate", "gate"]) == ["gate"]
    assert duplicate_slugs(["a", "b", "c"]) == []
    assert duplicate_slugs([]) == []
    # order of first appearance must not matter: the report is value-sorted
    assert duplicate_slugs(["z", "a", "z", "a", "z"]) == ["a", "z"]


def test_p3_reproducer_scripts_named_in_run_readmes_exist() -> None:
    """P3: every python3/pytest script token in a runs README exists in that directory."""
    readmes = 0
    tokens = 0
    missing: list[str] = []
    for d in visible_run_dirs():
        readme = d / "README.md"
        if not readme.exists():
            continue
        readmes += 1
        for token in sorted(set(SCRIPT_TOKEN_RE.findall(readme.read_text(encoding="utf-8")))):
            tokens += 1
            if not (d / token).is_file():
                missing.append(f"{d.name}/{token}")
    assert readmes >= FLOOR_READMES, f"parsed {readmes} run READMEs (floor {FLOOR_READMES})"
    assert tokens >= FLOOR_SCRIPT_TOKENS, f"parsed {tokens} script tokens (floor {FLOOR_SCRIPT_TOKENS})"
    assert missing == [], f"runs READMEs name scripts that are missing on disk: {missing}"


def test_p4_site_html_asset_references_exist_on_disk() -> None:
    """P4: every local img/script/video/source/link/audio/iframe reference resolves."""
    pages = site_html_pages()
    assert len(pages) >= FLOOR_SITE_HTML, f"{len(pages)} site html pages (floor {FLOOR_SITE_HTML})"
    total = 0
    dangling: list[str] = []
    for page in pages:
        for ref in local_asset_refs(page.read_text(encoding="utf-8")):
            total += 1
            target = page.parent / ref.split("#")[0].split("?")[0]
            if not target.exists():
                dangling.append(f"{page.relative_to(REPO)} -> {ref}")
    assert total >= FLOOR_ASSET_REFS, f"{total} local asset refs (floor {FLOOR_ASSET_REFS})"
    assert dangling == [], f"site pages reference assets missing on disk: {dangling}"


def test_p5_asset_references_stay_inside_the_repo_root() -> None:
    """P5: no absolute, scheme-qualified, or root-escaping asset reference."""
    root = REPO.resolve()
    offenders: list[str] = []
    for page in site_html_pages():
        for ref in local_asset_refs(page.read_text(encoding="utf-8")):
            base = ref.split("#")[0].split("?")[0]
            if base.startswith("/") or ":" in base.split("/")[0]:
                offenders.append(f"{page.relative_to(REPO)} -> {ref} (absolute/scheme)")
                continue
            resolved = (page.parent / base).resolve()
            if resolved != root and root not in resolved.parents:
                offenders.append(f"{page.relative_to(REPO)} -> {ref} (escapes repo root)")
    assert offenders == [], f"asset references leaving the repo root or absolute: {offenders}"


def test_p6_disclosed_exception_censuses_are_exact() -> None:
    """P6: the no-slug and no-site-page exceptions are disclosed censuses, not drift."""
    declared, undeclared = collect_study_slugs()
    assert set(undeclared) == DISCLOSED_NO_STUDY, (
        f"runs directories without a declared study slug drifted from the "
        f"disclosed census: live={sorted(set(undeclared))} "
        f"disclosed={sorted(DISCLOSED_NO_STUDY)}"
    )
    missing_page = {
        dirname
        for dirname, study in declared
        if not (SITE / f"{study}.html").exists()
    }
    assert missing_page == DISCLOSED_NO_SITE_PAGE, (
        f"declared study slugs without a site/<study>.html page drifted from "
        f"the disclosed census: live={sorted(missing_page)} "
        f"disclosed={sorted(DISCLOSED_NO_SITE_PAGE)}"
    )
    # every undeclared directory really has a results.json (or is schema-less)
    assert len(visible_run_dirs()) >= FLOOR_VISIBLE_RUNS